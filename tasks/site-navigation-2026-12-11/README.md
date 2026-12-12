# Home and shared navigation · December 11

The November 23 five-item main menu stays intact. The five visual
destinations now share one list above the content. Home and the visual
pages always show the list. Elsewhere, the phone menu reveals it with
the main links. A failed or disabled script leaves the links visible.

On the original 390 × 844 home the five links began at 1,516 to 1,780
CSS pixels. They now start at 64 and 108. Both search routes still fit.
The county map and its narrow-screen list are alternatives. Open
**Show county list** to switch to the same counts and destinations
in alphabetical order. Close it to return to the map. The skip links,
static pages, methods, existing sources and download remain available.

## Reproduce

From a clean checkout with the existing browser installations, run the
site builder and all three graph builders into the same output directory.
Set WEBKIT to the installed Playwright WebKit executable.

```sh
python3 -B scripts/build_site.py --rebuild-db --out build/site
mkdir -p build/site/graph
python3 -B scripts/build_graph.py --out build/site/graph/index.html
python3 -B scripts/build_geo_graph.py --out build/site/graph/map.html
python3 -B scripts/build_events_3d.py --out build/site/graph/events.html
python3 -B -m unittest scripts/test_build_site.py
uv run --offline --with playwright python -B tasks/site-navigation-2026-12-11/browser.py build/site build/nav-shots --webkit "$WEBKIT"
uv run --offline --with playwright python -B tasks/site-entry-2026-12-11/browser.py build/site
uv run --offline --with playwright python -B tasks/site-search-2026-12-11/browser.py build/site
```

The navigation check fails if the five destinations or either search
route fall outside the first screen, lose their hit area or become
covered. It exercises live links and Back, the selected view, menu and
Escape, static county access, recovery links and a nested profile.
It blocks external requests including optional map tiles. Its browser
sizes simulate phones and desktops. It checks navigation only.
The graphics and their small-screen alternatives have separate checks.
