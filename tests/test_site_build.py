from pathlib import Path
from html.parser import HTMLParser
import datetime as dt
import json
import re
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import build_site
import site_archive
import site_places
import site_reports
import site_sitemaps


class Anchors(HTMLParser):
    def __init__(self, path):
        super().__init__()
        self.hrefs = []
        self.feed(path.read_text(encoding="utf-8"))

    def handle_starttag(self, tag, attrs):
        if tag == "a":
            self.hrefs.append(dict(attrs)["href"])


class SiteBuildTests(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        self.source = Path(self.folder.name) / "site"
        self.output = Path(self.folder.name) / "dist"
        (self.source / "data/years").mkdir(parents=True)
        (self.source / "js").mkdir()
        (self.source / "content").mkdir()
        (self.source / "content/index.json").write_text("[]", encoding="utf-8")
        template = Path(__file__).resolve().parents[1] / "site/index.html"
        (self.source / "index.html").write_bytes(template.read_bytes())
        for data in ("places.json", "map.json"):
            (self.source / data).write_bytes((template.parent / data).read_bytes())
        (self.source / "app.css").write_text("body{color:black}", encoding="utf-8")
        (self.source / "js/main.js").write_text("import './child.js';", encoding="utf-8")
        (self.source / "js/child.js").write_text("// child", encoding="utf-8")
        (self.source / "data/meta.json").write_text(json.dumps({"total": 1, "years": {"2020": {"n": 1}}}), encoding="utf-8")
        self.packed = {"year": 2020, "id": ["20200101-abcd"], "t": [0], "m": [23], "mt": [1], "mtypes": ["", "ML"],
                       "ma": [1], "authors": ["", "IPMA"], "r": [0], "d": [10], "lat": [3840], "lon": [-920],
                       "p": [0], "places": ["Test"], "s": [1], "k": [""], "felt": [], "intensity": []}
        (self.source / "data/years/2020.json").write_text(json.dumps(self.packed), encoding="utf-8")
        (self.source / "rss.xml").write_text('''<rss xmlns:atom="http://www.w3.org/2005/Atom"><channel>
<link>https://terramotos.com/</link><atom:link href="https://terramotos.com/rss.xml"/>
<item><link>https://terramotos.com/sismo/20200101-abcd</link><guid isPermaLink="true">https://terramotos.com/sismo/20200101-abcd</guid></item></channel></rss>''', encoding="utf-8")

    def test_daily_window_uses_utc_snapshot_and_excludes_future_reports(self):
        snapshot = dt.datetime(2026, 12, 28, 1, tzinfo=dt.timezone.utc)
        events = [dict(t=snapshot.timestamp() + offset, m=None) for offset in (1, 0, -3600, -3601, -86400)]
        summary, window = site_archive.activity_summary("en", events, snapshot)
        self.assertEqual(window, events[1:4])
        self.assertIn("2 earthquakes today and 3 earthquakes", summary)
        self.assertNotIn("Largest", summary)
        self.assertIn("0 sismos", site_archive.activity_summary("pt", [], snapshot)[0])

    def test_build_prepares_pages_and_sitemaps_without_changing_source_or_feed(self):
        source_index = (self.source / "index.html").read_bytes()
        count, assets = build_site.build(self.source, self.output)
        self.assertEqual(count, 1)
        self.assertLess(assets, 20000)
        self.assertEqual((self.source / "index.html").read_bytes(), source_index)
        index = (self.output / "index.html").read_text(encoding="utf-8")
        self.assertIn('rel="canonical" href="https://terramotos.com/"', index)
        for lang, home, method, region in [("pt", "/", "/metodologia/", "/sismos/continente/"),
                                            ("en", "/en/", "/en/methodology/", "/en/earthquakes/mainland/")]:
            page = self.output / home.strip("/") / "index.html"
            html = page.read_text()
            self.assertIn(f'<html lang="{lang}" data-home>', html)
            self.assertIn(f'rel="canonical" href="{build_site.SITE_URL}{home}"', html)
            self.assertIn('<span id="count">1</span>', html)
            self.assertIn(method, Anchors(page).hrefs)
            self.assertIn(region, Anchors(page).hrefs)
            path, title = site_archive.TODAY[lang]
            self.assertIn(path, Anchors(page).hrefs)
            daily = (self.output / path.strip("/") / "index.html").read_text()
            self.assertIn(f"<h1>{title}</h1>", daily)
            self.assertIn(f'rel="canonical" href="{build_site.SITE_URL}{path}"', daily)
            self.assertIn(build_site.SITE_URL + path, (self.output / "sitemap-reports.xml").read_text())
            self.assertIn("period=24h", daily)
            method_html = (self.output / method.strip("/") / "index.html").read_text()
            data = json.loads(re.search(r'<script type="application/ld\+json">(.*?)</script>', method_html)[1])
            self.assertEqual(data["@type"], "Dataset")
            self.assertIn(data["distribution"]["contentUrl"], method_html.split("</head>")[1])
        self.assertEqual((self.output / "rss.xml").read_bytes(), (self.source / "rss.xml").read_bytes())
        feed = ET.parse(self.output / "rss.xml").getroot()
        self.assertEqual(feed.findtext("channel/item/link"), "https://terramotos.com/sismo/20200101-abcd")
        self.assertEqual(feed.findtext("channel/item/guid"), "https://terramotos.com/sismo/20200101-abcd")
        namespace = {"s": site_sitemaps.SITEMAP}
        index = ET.parse(self.output / "sitemap.xml")
        self.assertEqual(len(index.findall("s:sitemap", namespace)), 4)
        for language, prefix in (("pt", ""), ("en", "/en")):
            page = ET.parse(self.output / f"sitemap-{language}-2.xml")
            self.assertEqual(page.findtext("s:url/s:loc", namespaces=namespace), f"https://terramotos.com{prefix}/sismo/20200101-abcd")
        self.assertIn("Sitemap: https://terramotos.com/sitemap.xml", (self.output / "robots.txt").read_text(encoding="utf-8"))
        # an unknown address gets a real page in its language, kept out of search results
        for folder, words in (("", "Página não encontrada"), ("en", "Page not found")):
            missing = (self.output / folder / "404.html").read_text(encoding="utf-8")
            self.assertIn(f"<h1>{words}</h1>", missing)
            self.assertIn('name="robots" content="noindex"', missing)
        self.assertIn("Strict-Transport-Security: max-age=31536000", (self.output / "_headers").read_text(encoding="utf-8"))
        record = json.loads((self.output / "pages/202001-5.json").read_text(encoding="utf-8"))["20200101-abcd"]
        self.assertEqual(record["event"]["m"], 2.3)
        self.assertEqual(record["nearby"], {"count": 0, "events": []})

    def test_home_links_and_year_pages_cover_the_catalogue_in_both_languages(self):
        n = site_archive.PAGE_SIZE + 1
        ids = [f"20200101-{i:04x}" for i in range(n)]
        packed = dict(self.packed)
        for key in ("m", "mt", "ma", "r", "d", "lat", "lon", "p", "s", "k"):
            packed[key] *= n
        packed.update(id=ids, t=[1] * n, places=["A & <B>"])
        (self.source / "data/years/2020.json").write_text(json.dumps(packed))
        (self.source / "data/meta.json").write_text(json.dumps({"total": n, "years": {"2020": {"n": n}}}))
        story = {"id": ids[0], "pt": {"title": "História & <texto>", "summary": ""}}
        (self.source / "content/index.json").write_text(json.dumps([story]))
        (self.source / "content" / f"{ids[0]}.pt.html").write_text("<p>História.</p>")
        build_site.build(self.source, self.output)
        home = self.output / "index.html"
        self.assertIn("História &amp; &lt;texto&gt;", home.read_text(encoding="utf-8"))
        sitemap = {x.text for x in ET.parse(self.output / "sitemap-archive.xml").iterfind(".//{*}loc")}
        for prefix, root in [("", "/arquivo/"), ("/en", "/en/archive/")]:
            home = self.output / prefix.strip("/") / "index.html"
            links = Anchors(home).hrefs
            event = prefix + "/sismo/"
            self.assertIn(root, links)
            self.assertIn(event + ids[0], links)  # story, older than the recent list
            self.assertTrue(all(event + i in links for i in ids[-6:]))
            year = root + "2020/"
            self.assertIn(year, Anchors(self.output / root.strip("/") / "index.html").hrefs)
            first = self.output / year.strip("/") / "index.html"
            second = self.output / year.strip("/") / "2/index.html"
            self.assertIn(year + "2/", Anchors(first).hrefs)
            self.assertIn(year, Anchors(second).hrefs)
            for number, path in enumerate((first, second), start=1):
                description = re.search(r'<meta name="description" content="([^"]+)">', path.read_text())[1]
                if prefix:
                    self.assertIn("on 2020-01-01", description)
                    self.assertIn(f"Page {number} of 2", description)
                else:
                    self.assertIn("em 01/01/2020", description)
                    self.assertIn(f"Página {number} de 2", description)
            event_links = [u for f in (first, second) for u in Anchors(f).hrefs if u.startswith(event)]
            self.assertEqual(set(event_links), {event + i for i in ids})
            self.assertIn("A &amp; &lt;B&gt;", first.read_text())
            # these pages share the earthquake pages' header, theme switch and styles, and write rows the same way
            page_html = first.read_text()
            self.assertIn('<button id="theme"', page_html)
            self.assertNotIn("archive.css", page_html)
            self.assertNotIn("@@", page_html)
            self.assertIn("<h1>Earthquakes in 2020</h1>" if prefix else "<h1>Sismos em 2020</h1>", page_html)
            self.assertIn("<b>M 2.3</b> · 1 January 2020 · 00:01 UTC" if prefix else "<b>M 2,3</b> · 1 de janeiro de 2020 · 00:01 UTC", page_html)
            self.assertTrue(all(build_site.SITE_URL + u in sitemap for u in (root, year)))
            self.assertNotIn(build_site.SITE_URL + year + "2/", sitemap)

    def test_reports_have_reciprocal_languages_single_canonicals_and_local_map_links(self):
        build_site.build(self.source, self.output)
        maps = [x.text for x in ET.parse(self.output / "sitemap.xml").iterfind(".//{*}loc")]
        paths = []
        for url in maps:
            source = self.output / url.split("/")[-1]
            paths.extend(x.text for x in ET.parse(source).iterfind(".//{*}loc"))
        self.assertEqual(len(paths), len(set(paths)))
        self.assertIn("https://terramotos.com/sismos/algarve/", paths)
        for url in paths:
            if "/sismo/" in url:
                continue
            def document(link):
                return (self.output / link[len(build_site.SITE_URL):].strip("/") / "index.html").read_text()
            html = document(url)
            self.assertEqual(html.count('rel="canonical"'), 1)
            self.assertIn(f'rel="canonical" href="{url}"', html)
            self.assertNotIn('content="noindex"', html)
            alts = dict(re.findall(r'hreflang="(pt|en)" href="([^"]+)"', html))
            self.assertEqual(set(alts), {"pt", "en"})
            for alternate in alts.values():
                self.assertIn(alternate, paths)
                self.assertIn(f'href="{url}"', document(alternate))
        for path in ["sismos/lisboa", "en/earthquakes/lisbon"]:
            page = self.output / path / "index.html"
            self.assertIn('near=lisboa&amp;km=50', page.read_text())
            self.assertIn('20200101-abcd', page.read_text())
            self.assertIn('<svg ', page.read_text())

    def test_overlapping_seats_count_once_and_use_the_closest_distance(self):
        seats = [("a", "One", 37, -8), ("b", "Two", 37, -8.1)]
        rows = site_places.nearby([{"lat": 37, "lon": -8.11}, {"lat": 37.5, "lon": -8}], seats)
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["town"], "Two")
        self.assertAlmostEqual(rows[0]["km"], 0.888, places=2)

    def test_discovery_lists_keep_recent_felt_large_and_editorial_events_only(self):
        now = dt.datetime(2026, 12, 28, tzinfo=dt.timezone.utc)
        base = dict(t=now.timestamp() - 30 * 86400, m=2, mw=None, felt=False, inten=None)
        events = [dict(base, id=str(i)) for i in range(9)]
        events[1]["m"] = 4
        events[2]["mw"] = 4.1
        events[3]["felt"] = True
        events[4]["inten"] = "III"
        events[6]["t"] += 1
        events[7].update(t=now.timestamp(), m=4.5)
        events[8].update(t=now.timestamp()+1, m=4.5)
        featured, recent = site_sitemaps.event_groups(events, [{"id": "5"}], now)
        self.assertEqual(featured, ["1", "2", "3", "4", "5", "7"])
        self.assertEqual(recent, ["6"])

    def test_ranking_only_uses_moment_estimates_and_breaks_ties_by_time(self):
        events = [dict(id=str(i), m=9, mw=mw, place="A", t=i, r=0)
                  for i, mw in enumerate([None, 5.3, 5.4, 5.3])]
        html = site_reports.ranking("pt", list(reversed(events)))
        self.assertEqual(re.findall(r'href="/sismo/(.)"', html), ["2", "1", "3"])
        self.assertIn("Mw 5,40", html)
        self.assertNotIn("M 9,0", html)

    def test_frequency_uses_complete_utc_days(self):
        now = dt.datetime(2026, 12, 28, 12, tzinfo=dt.timezone.utc)
        end = now.replace(hour=0).timestamp()
        rows = [dict(r=0, t=end + d * 86400, m=m) for d, m in
                [(0, 3), (-1, 3), (-365, None), (-366, 3), (-730, 2), (-731, 4)]]
        report = site_reports.frequency("en", rows, now)
        self.assertIn("<td>2</td><td>2</td><td>1</td>", report)
        self.assertIn("2026-12-27", report)

    def test_build_rejects_invalid_packed_ids_before_creating_page_shards(self):
        for bad in ['20200101-abcd" onmouseover="bad()abcd', "../bad-abcd"]:
            (self.source / "data/years/2020.json").write_text(json.dumps(dict(self.packed, id=[bad])))
            with self.assertRaisesRegex(ValueError, "Invalid permanent event ID"):
                build_site.build(self.source, self.output)
            self.assertFalse((self.output / "pages").exists())

    def test_inherited_property_name_is_displayed_as_a_place(self):
        (self.source / "data/years/2020.json").write_text(json.dumps(dict(self.packed, places=["__proto__"])))
        build_site.build(self.source, self.output)
        self.assertIn("<span>__proto__</span>", (self.output / "arquivo/2020/index.html").read_text())

    def test_a_changed_import_gets_a_new_module_directory(self):
        build_site.build(self.source, self.output)
        first = next(self.output.glob("js-*"))
        (self.source / "js/child.js").write_text("// changed", encoding="utf-8")
        build_site.build(self.source, self.output)
        second = next(self.output.glob("js-*"))
        self.assertNotEqual(first.name, second.name)
        self.assertFalse(first.exists())
        self.assertIn(f'"/{second.name}/main.js"', (self.output / "index.html").read_text(encoding="utf-8"))
        self.assertEqual((second / "main.js").read_text(encoding="utf-8"), "import './child.js';")

    def test_the_source_or_its_parent_cannot_be_used_as_build_output(self):
        for output in [self.source, self.source.parent, self.source / "inside"]:
            with self.assertRaises(ValueError):
                build_site.build(self.source, output)
        self.assertTrue((self.source / "index.html").exists())

    def test_prepared_neighbours_cross_years_and_exclude_distant_quakes(self):
        previous = dict(self.packed)
        previous.update(year=2019, id=["20191230-abcd"], t=[363 * 86400])
        (self.source / "data/years/2019.json").write_text(json.dumps(previous), encoding="utf-8")
        meta = {"total": 2, "years": {"2019": {"n": 1}, "2020": {"n": 1}}}
        (self.source / "data/meta.json").write_text(json.dumps(meta), encoding="utf-8")
        build_site.build(self.source, self.output)
        record = json.loads((self.output / "pages/202001-5.json").read_text(encoding="utf-8"))["20200101-abcd"]
        self.assertEqual(record["nearby"]["count"], 1)
        self.assertEqual(record["nearby"]["events"][0]["id"], "20191230-abcd")
        previous["lon"] = [-2700]
        (self.source / "data/years/2019.json").write_text(json.dumps(previous), encoding="utf-8")
        build_site.build(self.source, self.output)
        record = json.loads((self.output / "pages/202001-5.json").read_text(encoding="utf-8"))["20200101-abcd"]
        self.assertEqual(record["nearby"]["count"], 0)


if __name__ == "__main__":
    unittest.main()
