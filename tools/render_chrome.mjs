// Give the archive, region and methodology pages the same page as the earthquake pages.
//
// Those pages are written by tools/site_archive.py, but their head, header, styles and credits
// come from hosting/render.mjs, and their place names from the app's translations, so that the
// whole site reads as one. Input (stdin): { places: [name, …] }. Output: the page for each
// language with @@NAME@@ where Python fills in a value, the Portuguese form of each place, and
// the page shown for an address that does not exist.
import { readFileSync } from 'node:fs';
import { documentHTML, renderNotFound } from '../hosting/render.mjs';
import { translatedPlace } from '../site/js/names.js';

const { places } = JSON.parse(readFileSync(0, 'utf8'));
const reportStyles = `<style>
.local{margin:22px 0 8px}
.local svg{display:block;width:100%;background:var(--bg);border-block:1px solid var(--line);overflow:hidden}
.local figcaption{margin-top:8px}
.counts{display:grid;grid-template-columns:repeat(3,1fr);margin:24px 0 0;gap:12px}
.counts div{display:flex;flex-direction:column-reverse;justify-content:flex-end;border-left:2px solid var(--line);padding-left:12px}
.counts div:first-child{border-color:var(--red)}
.counts dt{font-size:14px;color:var(--muted)}
.counts dd{margin:0;font:600 clamp(21px,5vw,32px)/1.3 system-ui;font-variant-numeric:tabular-nums}
table{width:100%;border-collapse:collapse;font-variant-numeric:tabular-nums}
caption{text-align:left;font-size:1.15em;margin-block:20px}
th,td{text-align:right;padding:10px 0;border-bottom:1px solid var(--line)}
th:first-child{text-align:left}thead th{font-weight:500;color:var(--muted)}
.ranked{list-style:decimal inside;font-variant-numeric:tabular-nums}
.ranked li{display:flex;gap:18px;align-items:baseline;counter-increment:rank}
.ranked li::before{content:counter(rank,decimal-leading-zero);color:var(--muted);font-size:14px}
.ranked a{flex:1}
@media(max-width:420px){table{font-size:13px}.counts dt{font-size:12px}.counts{gap:4px}.counts dt{min-height:3.3em}.counts div{padding-left:6px}}
</style>`;
const shell = Object.fromEntries(['pt', 'en'].map((lang) => [lang, documentHTML({
  lang, title: '@@TITLE@@', description: '@@DESCRIPTION@@', canonical: '@@CANONICAL@@', alternate: '@@ALTERNATE@@',
  body: '@@BODY@@', head: reportStyles + '@@HEAD@@', type: 'website',
})]));
const translated = Object.fromEntries(places.map((place) => [place, translatedPlace(place, 'pt')]).filter(([place, pt]) => pt !== place));
process.stdout.write(JSON.stringify({ shell, places: translated, notFound: { pt: renderNotFound('pt'), en: renderNotFound('en') } }));
