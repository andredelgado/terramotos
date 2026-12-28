"""Public discovery lists, independent of the complete browsable catalogue."""
import xml.etree.ElementTree as ET

from site_archive import LANGS, archive_path, event_path, home_path, stamp

SITEMAP = "http://www.sitemaps.org/schemas/sitemap/0.9"
PAGE_SIZE = 45000


def event_groups(events, stories, snapshot):
    """Keep long-lived and recent URLs separate, with no duplicates across files."""
    editorial = {s["id"] for s in stories}
    featured, recent = [], []
    end = snapshot.timestamp()
    for e in events:
        if e["t"] > end:
            continue
        if (e["id"] in editorial or e["felt"] or e["inten"]
                or any(m is not None and m >= 4 for m in (e["m"], e["mw"]))):
            featured.append(e["id"])
        elif e["t"] > end - 30 * 86400:
            recent.append(e["id"])
    return featured, recent


def write_sitemaps(destination, origin, events, stories, snapshot, archives, reports):
    ET.register_namespace("", SITEMAP)
    index = ET.Element(f"{{{SITEMAP}}}sitemapindex")
    seen = set()

    def publish(name, paths):
        if not paths or len(paths) > PAGE_SIZE:
            raise ValueError(f"Invalid sitemap size for {name}")
        urls = ET.Element(f"{{{SITEMAP}}}urlset")
        for path in paths:
            if path in seen or not path.startswith("/") or "?" in path or "#" in path:
                raise ValueError(f"Invalid or duplicate sitemap path {path}")
            seen.add(path)
            url = ET.SubElement(urls, f"{{{SITEMAP}}}url")
            # A catalogue refresh or an event's origin time doesn't tell us when its page changed.
            ET.SubElement(url, f"{{{SITEMAP}}}loc").text = origin + path
        ET.ElementTree(urls).write(destination / name, encoding="utf-8", xml_declaration=True)
        item = ET.SubElement(index, f"{{{SITEMAP}}}sitemap")
        ET.SubElement(item, f"{{{SITEMAP}}}loc").text = origin + "/" + name

    publish("sitemap-reports.xml", [home_path(lang) for lang in LANGS] + reports)
    # Year indexes already link to every continuation, including by date range.
    years = sorted({stamp(e).year for e in events})
    roots = [archive_path(lang, y) for lang in LANGS for y in [None, *years]]
    if not set(roots).issubset(archives):
        raise ValueError("Missing annual archive page")
    publish("sitemap-archive.xml", roots)
    # Preserve the previously published child sitemap addresses. More parts are
    # allocated odd/even numbers if either list eventually grows beyond one file.
    for part, ids in enumerate(event_groups(events, stories, snapshot), 1):
        for lang in LANGS:
            for start in range(0, len(ids), PAGE_SIZE):
                name = f"sitemap-{lang}-{part + 2 * (start // PAGE_SIZE)}.xml"
                publish(name, [event_path(lang, eid) for eid in ids[start:start + PAGE_SIZE]])
    ET.ElementTree(index).write(destination / "sitemap.xml", encoding="utf-8", xml_declaration=True)
