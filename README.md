# Terramotos Portugal

Explore recorded earthquakes in mainland Portugal, the Azores and Madeira from 1909 to the present. The seismograph shows quiet periods and clusters over time. Switch to the map to see where they happened, or filter by magnitude and distance from a Portuguese municipality. Each earthquake has a permanent page in Portuguese and English.

[Explorar em português](https://terramotos.com/) · [Explore in English](https://terramotos.com/en/) · [Browse by year](https://terramotos.com/en/archive/) · [Subscribe via RSS](https://terramotos.com/rss.xml)

[Today in Portugal](https://terramotos.com/en/earthquakes/today/) · [Local reports](https://terramotos.com/en/earthquakes/) · [Historic earthquakes](https://terramotos.com/en/history/) · [Regional comparison](https://terramotos.com/en/earthquakes/activity/) · [Largest measured earthquakes](https://terramotos.com/en/earthquakes/largest/)

## Use the data

[Download the catalogue (CSV in ZIP)](https://github.com/andredelgado/terramotos/releases/download/dataset/terramotos-portugal.zip). Each row represents one earthquake and includes its UTC time, location, available magnitude and depth, and the catalogues that reported it.

The project combines IPMA, the ISC Bulletin, EMSC and USGS. Recent reports can be revised. Early records favour larger earthquakes, and magnitudes come from several scales. For comparisons on a single scale, use the `mw` column where available. See the [column definitions, merge rules and source terms](DATA.md).

## Run locally

From a fresh clone, use Git, Python 3.9 or later, and Node.js 24 with npm. The public `data` branch contains the source records. Checking it out alongside the code lets you build the site without waiting for a historical backfill.

```sh
git worktree add --detach archive origin/data
python3 update.py export --archive archive
npm ci
npm run build
npm run dev:hosting
```

Open the local address printed by Wrangler. The export rebuilds the local SQLite database, yearly JSON files and RSS feed. The build adds the bilingual archive and the data used to render individual earthquake pages.

## How updates work

The browser polls IPMA and listens to EMSC for preliminary events between publications. GitHub Actions saves recent records hourly, checks for revisions daily, and refreshes the reviewed ISC catalogue monthly. The update workflow commits source records to the `data` branch and publishes the site to Cloudflare. Daily and monthly runs also refresh the downloadable dataset. See the [update workflow](.github/workflows/update.yml) and [watchdog setup](scheduler/README.md).

## Reports and search

The build uses the archive timestamp for daily and rolling counts. Local reports use the same rounded coordinates and 50 km surface distance as the map. The Algarve report takes the union of the 16 circles, counting each event once. The activity comparison uses two complete 365-day periods ending at midnight UTC. The ranking uses the CSV’s `mw` field, including moment magnitude variants, and skips missing measurements.

All event pages remain linked from the year archive. The [sitemap index](https://terramotos.com/sitemap.xml) points to smaller lists so their coverage can be checked separately.

- `sitemap-reports.xml` contains both homepages, the reports, guides and methodology.
- `sitemap-archive.xml` contains the archive roots and the first page of each year. Each year links to its continuation pages.
- The language-specific maps ending in `-1.xml` contain events with an editorial story, a felt or intensity report, or a displayed magnitude or Mw of at least 4. The maps ending in `-2.xml` add all other events from the last 30 days. The two sets are disjoint.

The selection affects discovery only. No permanent URL expires when a record ages out. The hourly build time and the date of an earthquake are both unsuitable for a page’s last modification date, so we omit `lastmod`.

## Work on the project

- The [Python importer](update.py) and [catalogue code](quake/) fetch, merge and export records.
- The [browser app](site/js/) draws the seismograph, map and statistics. The [Cloudflare Worker](hosting/worker.mjs) serves individual earthquake pages and their preview images.
- [Guide texts](content/guides/) use the same Markdown subset as the event stories. [Reports](tools/site_reports.py), [local pages](tools/site_places.py) and [sitemaps](tools/site_sitemaps.py) are generated at build time.
- To add a historical account in either language, follow the [earthquake story guide](content/README.md).

Run the checks from the repository root after installing the npm dependencies above.

```sh
python3 -m unittest discover -s tests -p 'test_*.py'
npm run lint
npm run test:analytics
npm run test:hosting
node --test scheduler/watchdog.test.mjs
npx playwright install chromium webkit
npm test
```

## Licence and credits

Original code and documentation use the [MIT Licence](LICENSE). The merged earthquake dataset is offered for non-commercial use with attribution. Each contributing catalogue retains its own terms. See [dataset terms and required credits](DATA.md#terms-of-use).

The maps use Natural Earth coastlines (public domain), Peter Bird’s plate boundaries as converted by Hugo Ahlenius at Nordpil (ODC Attribution), and volcano data from the Smithsonian Global Volcanism Program. The fault layer is derived from the GEM Global Active Faults Database by Styron and Pagani and retains its CC BY-SA 4.0 licence. Municipality locations come from GeoNames (CC BY 4.0). [Map sources](tools/build_map.py) · [Municipality data](tools/build_places.py)
