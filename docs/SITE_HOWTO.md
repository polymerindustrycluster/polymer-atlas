# Building and publishing the Atlas site

`scripts/build_site.py` turns the generated SQLite database into a static website for people who do not
use git: chamber staff, economic developers and members. It is stdlib-only Python (developed on 3.13)
and writes to `build/site/`, which is gitignored. The CSVs in `data/` stay canonical; the script reads
the SQLite file, `docs/denominators/qcew_county_polymer_ohio_pa_2023_2024.csv`, its own assets in `scripts/assets/` and the git revision (for the footer), and never edits `data/`.

## Build

```bash
python3 scripts/facts.py fill                # writes the facts into data/
python3 scripts/build_sqlite.py              # only needed when data/ changed (the site builder builds it if the .db is missing)
python3 scripts/build_site.py                # writes build/site/
python3 scripts/build_site.py --rebuild-db   # rebuild the .db first, then the site
python3 scripts/build_pages.py               # the whole public site: build_site.py plus the three graph pages, into build/pages/
python3 -m unittest scripts/test_build_site.py
```

**Navigation.** Every page uses `page()` in `build_site.py`, including the pages in `graph/`.
The skip link goes to the main content. Main contains Find companies, Map, Counties,
Research & programs and About the data. Views contains Street map, Map + network,
Industry graph, Trade shows and 3D skyline. At widths up to 60rem, Menu opens Main.
Home and the five views keep Views visible. On other pages Menu opens both groups.
Tab through the links or press Escape to return to Menu. Both groups remain visible
without JavaScript.

**Downloads.** Each footer links to this build’s complete Northeast Ohio directory CSV
and to a dated GitHub release. The release may be older. Check its date and license
before reuse. The footer also links to the repository, Evidence Room and PIC Open.

**Tokens.** Colours (one Ring 1-5 palette, `--r1` to `--r5`, and the explorers' data colours), the Lato type scale (`--t-*`) and spacing (`--s-*`) are declared once, at the top of `CSS` in `build_site.py`; the explorer scripts read them from the page with `getComputedStyle`. The graph pages declare no tokens of their own (`test_graph_pages_carry_no_second_set_of_tokens_or_chrome`). The trade-show stage is dark in both colour schemes (`.viz.dark`).

**Folds.** Sections marked `data-fold` start open without JavaScript. Below 720 px
`shell.js` collapses them. Links to sections inside a fold open it. The directory
manages its own filters and totals, including links to `#counts`.

**Table toolbar.** On eligible tables with at least two rows, `sortable.js` adds a count,
Copy link and a CSV download of the filtered rows, including columns hidden on phones.
Tables with more than 12 rows get a filter unless marked `data-nofilter`.
`data-nosort` suppresses sorting. `data-nocsv` suppresses the download and, when
there is no filter, the toolbar. The regional directory and research results have
their own downloads covering all matches. A static directory page exports its own rows.

**Labels.** Every claim type held in `data/evidence_*.csv` has a label in `EVIDENCE_CLAIM` (`test_offers_line_from_has_a_label_in_the_house_wording`). Controlled-vocabulary tokens are shown with `vocab()`: a token in `VOCAB_LABELS` (or the research-specialty list `SPEC_LABELS`) gets a readable label ("corporation_public" is "public corporation", "automotive_unspecified" is "automotive (OEM or aftermarket not stated)"), any other token has its underscores turned into spaces. Every `VOCAB_LABELS` key is checked against `docs/SCHEMA.md` (`test_vocab_labels_are_schema_tokens_and_read_as_words`): a label restates a token, it never adds a term. The county Sites tables carry Street address and ZIP columns (and so does the CSV the toolbar downloads). `directory.html` and the home page link `search.html`, the Atlas-wide search, for companies outside the 18 PIC counties. The street-map dots take their Ring colours from the same `--r1`..`--r5` tokens as the key. Evidence and source strings are published only as structured fields and links: claim type, source class, strength, observed date and the public URLs found in the citation (`source_urls` in `build_site.py`). Claim text (`claim_detail`), notes, lane ids and the prose around a source link are never rendered, in the pages or in `directory.csv`; `test_no_evidence_claim_text_on_any_organization_page` checks claim strings of at least 40 characters (leaving out values a page shows for another reason, such as an address), across the evidence rows of each organization and in a sample of two rows per record for the CSV; it is a sample, not proof that no claim text appears.

**Sharing a search.** The directory keeps its filters and one-based page in the address, for example `directory.html?county=Summit&page=2#find`. Changes to the search or filters start at page 1. National search keeps the page, name or city query, ring, HQ state or province and whether to include closed, acquired and merged records. For example, `search.html?q=Goodyear&state=OH&ring=1&tomb=0` excludes them. Omitting `tomb` includes them. On county pages, Copy link takes the selected table's filter, sort and section, for example `counties/summit.html?sites-filter=injection+molding&sites-sort=3-descending#sites`. Columns count from zero. Ties use the original row order. County filters hide whole-table totals while active. A table with no matches disables its download. These links describe a selection against the current data. Search terms appear in browser history and shared links. Search and county pages send no referrer.

**Loading.** The directory and national search check the exact JSON bytes against the SHA-256 digest in the generated HTML using Fetch integrity. Publish the files together. A failed or mismatched response leaves Retry available and preserves the typed query. Only a loaded index can report zero matches. After building, the optional Chrome check is `uv run --offline --with playwright python -B tasks/site-search-2026-12-11/browser.py build/site` with Chrome installed and Playwright cached. It uses the generated files directly and needs no server.

The site builder accepts `--db PATH`, `--out DIR`, `--qcew CSV` and `--repo-url URL`.

## What it produces

| Path | Content |
|---|---|
| `index.html` | Northeast Ohio company and address search, PIC-18 county map and links, national search, counts, ring and tier keys, methods and license. On a phone, Show county list switches from the map to the same owner counts and destinations. |
| `directory.html`, `directory.js`, `directory.json`, `directory.csv` | Northeast Ohio polymer companies. Search by company, trade name, street, city or ZIP. One row per owner and PIC-18 county with an active tier A–C site, 50 rows per page. An owner can appear in several counties. Counts beside filters are distinct owners and each lists its unknown count except the member flag. A missing PIC badge says nothing about membership. Tags on one row can come from different sites. |
| `directory/<county>.html`, `directory/<county>-2.html` and later pages | Static regional lists with addresses and profile links. Follow the county links from home or the directory without JavaScript. |
| `search.html`, `orgs.json`, `search.js` | Search organizations nationwide across all tiers, 50 results per page. Enter a name, trade name or city, or set a filter. Location refers to headquarters or the ecosystem record’s location. Use the directory for regional site addresses. |
| `counties/index.html`, `counties/<county>.html` | Ohio county profiles A–Z and separate comparisons for PIC-18 and other counties. Profiles show active sites and owners for all tiers and for tiers A–C, site links, programs, ecosystem records and comparisons. The BLS QCEW benchmark covers private NAICS 326 establishments in 2023. |
| `orgs/<record id>.html` | Organization or ecosystem profile, sites, sources, evidence, tier and verification date. Use `#SITE-…` to reach a site. A successor link requires a recorded successor. |
| `experts.html`, `experts.js`, `experts.json` | Research & programs. Find researchers and active programs by name, specialty, institution or state. Institution links remain available without JavaScript. |
| `map.html`, `sites.json`, `map.js` | Street map of sites with coordinates. Filter by ring, tier or state and opt into non-active sites. Use Show on map from the list below the map for keyboard access. |
| `graph/map.html`, `graph/index.html` | Map + network and Industry graph. Use the searchable lists and select Show map or Show graph on phones. The graphics can open automatically with a fine pointer at 720 × 501 px or larger. These pages use `map-network-reader.js` and `graph-reader.js` with the corresponding `-list.bin` files. |
| `graph/events.html`, `graph/events-list.html` | Trade shows. Filter published listings by edition, organization, role and region. Choose 3D network on a phone or desktop with graphics support. The complete list works without scripts. A listing does not confirm attendance. |
| `skyline.html`, `skyline.js`, `skyline.json` | 3D skyline of active tier A–C sites with coordinates in the lower 48 states. On coarse pointers or at widths up to 56em, choose Open 3D. The static preview and cluster links remain useful without WebGL. |
| `404.html` | Page not found. Links to regional and national search, Ohio counties and home use the configured site path even on a deeply nested missing URL. |
| `prospects.html`, `prospects.js`, `prospects.csv` | Old bookmarks redirect to `directory.html` with the query and fragment intact. Without JavaScript, the refresh and manual link open the unfiltered directory. The CSV is byte-identical to `directory.csv`. |
| `style.css`, `shell.js`, `sortable.js` | Shared styles, navigation, folds and table tools. |

External requests: the only one the site makes is OpenStreetMap tiles on `map.html` (`map.js`). Every JavaScript library is
vendored in `scripts/assets/vendor/<lib>/` and published at `vendor/<lib>/`: graphology 0.25.4, graphology-library 0.8.0,
sigma 2.4.0, d3 7.9.0, topojson-client 3.1.0, 3d-force-graph 1.73.4 (it bundles three.js) and Leaflet 1.9.4, plus three.js r128 at `vendor/three.min.js` for the skyline page, which is copied from `scripts/assets/three/` and is not one of the seven pins below. `python3 scripts/assets/vendor/vendor_libs.py` re-creates the seven packages:
it reads each pin's record from the npm registry, checks the tarball against the registry's published sha512 integrity and sha1
shasum, unpacks it in its own empty directory and copies only the dist files and the LICENSE; each folder's `SHA256SUMS` carries
the integrity line it was checked against and the sha256 of every file kept. `scripts/test_site_vendor.py` re-hashes them
offline (`vendor/three.min.js` is not covered). `test_no_page_or_script_asks_another_host_for_anything_but_osm_tiles` parses every built HTML page for a `src`, `href`, `data`, `poster` or `srcset` that names another host on a script, link, img, iframe, source, video, audio, embed or object tag, and scans our own scripts (not `vendor/`) for `fetch(`, `importScripts(`, `.src =` or `new URL(` with an absolute URL. It does not read CSS `url()`, outbound `<a>` links, or URLs a script builds from parts (the map's tile URL is one: it is passed to Leaflet as a template); that the browser asks only OpenStreetMap was checked with request logs in Chrome. Fonts load from the site (`fonts/`).

## Preview locally

`search.html`, `map.html`, `directory.html`, `experts.html`, `skyline.html` and the three
interactive graph pages load data with `fetch`, which browsers can block for pages opened from disk (`file://`).
Serve the folder instead:

```bash
python3 -m http.server -d build/pages 8000    # then open http://localhost:8000/ (the whole site; build/site, from build_site.py alone, has no graph pages)
```

The pages that do not fetch data (home, counties, organizations) also work when opened directly from disk (`style.css` loads from disk too).

## What is deliberately not published

The generator renders a whitelist of public business fields. It never writes `notes`, `created_by`,
`pic_relevance` (prospecting stages) or any other internal column. It also withholds:

- Source entries that refer to the PIC CRM or to staging/workshop paths (neither their text nor a link inside them), and one-line
  descriptions that mention the CRM or carry build and review wording (the blind audits' leak scan, `INTERNAL_RE`, plus a temporary record id such as `NEW:MJ-07`; it also withholds the odd ordinary description, such as one that names Council Bluffs), on the organization pages and in the graph pages' data (AGENTS.md section 5.1). A source list says how many
  entries were left out; the repository CSV keeps the full text. `test_crm_marked_sources_never_render_and_the_omitted_count_is_stated` fails if one renders. A source entry is withheld when it names the CRM (any capitalisation), a path under `staging/`, `workshop/`, `working/` or `internal/` in the entry's own text (a public URL that happens to contain one of those folder names, and the bare words, stay), or the folder names `crm-export`, `crm-crossref` and `pic-member-list`; a citation of PIC's public member list ("Public PIC member list") is a public source and stays.
- **In the downloadable release too.** `scripts/export_release.py` blanks, in the release's own CSVs and bundled SQLite copy only (never `data/` or `build/polymer-atlas.db`), every cell `build_site.release_withheld` names: a description with internal wording (the site's own `internal_wording` test, which also catches the process lexicon in `BUILD_PROSE_RE`: staged records, the evidence ladder, verification timing and "crawled", settling and witness words, fetch and HTTP words, workflow verdicts, tier words, "opened" for a source site; ordinary uses are listed with a reason in `PROSE_ALLOW`, and `tasks/site-lexicon-2026-11-23/scan.py` lists every hit on every surface), and a temporary record id of any shape (`NEW:` or `NEWSITE:` followed by anything) in any text cell of any table, evidence rows included. It also blanks any other cell that repeats, whole, a value of 40 characters or more that it withheld (a withheld description pasted into another record's notes). A researcher's `role_as_published` is blanked when the site would show the vocabulary role instead (`build_site.role_withheld`, the same function `published_role` uses; its `role` column keeps the vocabulary value). A withheld cell is blank, except in the evidence tables, where it reads `[withheld from this release]`, so that the row still has a claim and a source field (SCHEMA §4.13, V-22). The marker is not a claim or a source: at the 2026-11-23 export it stood in for 119 `claim_detail` cells, 1 `source_ref` cell and 54 `notes` cells (174 evidence rows), and 120 of those rows carry a `supports_*` grade whose claim or source a release reader cannot inspect. `COUNTS.md` states the counts of each export. The SQLite copy is vacuumed, and `COUNTS.md` says how many cells were withheld per table. The test is the site's, so it also blanks the odd ordinary description the site withholds (a place name such as Council Bluffs). A held value that was changed or cut before being copied elsewhere is not found. `scripts/test_site_release.py` plants held values, copies and tokens and scans every ZIP member.
- Profile and other links that embed an email address, literally or percent-encoded, including the organization and event links in the graph data (the researcher is still listed, without a link).
- Per-person pages. Professors and federal-lab research staff appear only as name, role as published, research
  specialties and public profile URL, on their institution's page and in the programs and researchers finder, `experts.html`, and the CSV that the table toolbar builds in the browser from matching records ("Download these rows (CSV)"; there is no static experts CSV file) (AGENTS.md section 6).

Coordinates are reference data and never evidence; the map and county pages say so. County benchmarks are labelled
count benchmarks, not matched coverage.

## Publishing (owner decision)

**Current setup:** the `pages` workflow (`.github/workflows/pages.yml`, live since 2026-11-02) builds the site with
`scripts/build_pages.py` and deploys it to GitHub Pages once a day (SCHEMA §4.26), with the Pages source set to GitHub
Actions (docs/ci/README.md). The two options below are alternatives. Choosing one changes the hosting configuration,
which is the repository owner's decision.
`AGENTS.md` lets only `data/`, `docs/`, `scripts/` and `tasks/` travel in commits, so the generated site must
not be committed to `main`. Review a build locally first, especially the "not published" list above.

**Option 1: GitHub Pages from a `gh-pages` branch** (the owner runs this; it overwrites that branch each time, and
switching the Pages source to a branch turns off the workflow deployment above):

```bash
python3 scripts/build_pages.py          # the whole site, graph pages included (build_site.py alone leaves out graph/)
cd build/pages
git init -b gh-pages
git add -A && git commit -m "Atlas site build $(date +%F)"
git push --force https://github.com/polymerindustrycluster/polymer-atlas gh-pages
```

Then, in the repository settings under Pages, choose "Deploy from a branch", branch `gh-pages`, folder `/ (root)`.
The output includes a `.nojekyll` marker. The site will be at
`https://polymerindustrycluster.github.io/polymer-atlas/`. Pages link relative to themselves, so a project sub-path works, except `404.html`, whose links are absolute under `/polymer-atlas/` on purpose. `404.html` takes its base from `SITE_URL` in `build_site.py` (the one constant; nothing else hardcodes the path) and works only when the site is served at that base: from another path it is unstyled and its links miss. To host the site at a different base, change `SITE_URL`.

**Option 2: Netlify drag-and-drop.** Run `python3 scripts/build_pages.py`, then drag the `build/pages` folder onto
<https://app.netlify.com/drop>. With the Netlify CLI the equivalent is `netlify deploy --dir build/pages --prod`.
For continuous deployment from git instead, set the build command to `python3 scripts/build_pages.py` and the publish directory to
`build/pages` (it builds the database first; the `404.html` caveat above applies at a site root)
(choose a Python 3.12 or newer build image).

Either route serves static files only, so there is no server to maintain. Rebuild and re-publish after data passes land;
the footer shows the commit the site was built from and flags uncommitted local data changes.

## Known limitations

- The street map's dots are not keyboard-navigable (Leaflet draws them on a canvas); the list below the map and every site's county or organization page are the keyboard routes.
- The street map needs JavaScript. Without scripts use the county pages and organization profiles.
- A site row with no recorded ring shows its parent organization's ring, marked with an asterisk.
- The regional directory and its home-page counts use active tier A–C sites. County site lists
  include active tier U candidates as well.
