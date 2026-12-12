"""uv run --offline --with playwright python -B tasks/site-street-2026-12-12/check.py build/pages

Compare a complete street map build with the public shards, including every target.
Requires installed Chrome and WebKit (WEBKIT_EXECUTABLE for a nondefault launcher).
"""
import csv
import json
import os
import sys
from collections import Counter, defaultdict
from pathlib import Path

sys.path.insert(0, "scripts")
from regions import PIC18


if not __debug__:
    raise SystemExit("Run without -O to enable the checks")


# Parse inert HTML in the browser. Never attach the supplied document to the live page.
DESTINATIONS = """sources => sources.map(text => {
  const doc = new DOMParser().parseFromString(text, "text/html");
  const all = selector => Array.from(doc.querySelectorAll(selector));
  const ids = all('[id]').map(e => e.id);
  const panels = all('details.site, [id^="SITE-"]');
  const links = all('.maplist a, a[href^="orgs/"]');
  const boundary = doc.getElementById('unmapped');
  const records = all('dt').filter(e => e.textContent === 'Record ID').map(e => e.nextElementSibling?.textContent);
  const hidden = '[hidden],[inert],[aria-hidden=true i],[popover],[style],.sr-only,.skip,.skip-counties,.menu-btn,' +
                 'noscript,dialog,datalist,select,object,canvas,svg,math,button';
  function invalidPanel(panel) {
    const summary = panel.querySelector(':scope > summary');
    return !(panel instanceof HTMLDetailsElement) || panel.className !== 'site' || !panel.id ||
           !summary?.textContent.trim() || summary.matches(hidden) || !panel.textContent.includes(panel.id);
  }
  if (doc.querySelector('base,style,meta[http-equiv=refresh i]') || new Set(ids).size !== ids.length ||
      panels.some(invalidPanel) ||
      links.some(a => !(a instanceof HTMLAnchorElement) || !a.matches('li > a[href]') ||
                      a.matches('[download],[target],[tabindex]') || a.children.length) ||
      (boundary && !boundary.matches('h2')) ||
      [...panels, ...links, ...all('#unmapped')].some(e => e.closest(hidden) || e.parentElement.closest('details')))
    return null;
  const split = boundary ? links.filter(a => a.compareDocumentPosition(boundary) & Node.DOCUMENT_POSITION_FOLLOWING).length : null;
  return [records, panels.map(e => e.id), links.map(a => [a.getAttribute('href'), a.textContent]), split];
})"""


def controls(page):
    sid = "SITE-001643"
    href = "orgs/ORG-000299.html#SITE-000318"
    panel = f'<details class="site" id="{sid}"><summary>{sid}</summary></details>'
    link = f'<li><a href="{href}">Site</a></li>'
    normal, suffix, path, template, cdata, script = page.evaluate(DESTINATIONS, [
        panel + link, panel.replace(" id=", " data-id="), link.replace(".html", "/html"),
        f"<template>{panel}{link}</template>", f"<![CDATA[><template>]]>{panel}</template>",
        f'<script type="text/plain"><!--<script></script>{link}--></script>'])
    assert normal == [[], [sid], [[href, "Site"]], None]
    assert suffix is None and path[2] != normal[2]
    assert template == cdata == script == [[], [], [], None]


def destinations(root, owners, by_owner, ordered, split):
    from playwright.sync_api import sync_playwright

    files = sorted((root / "orgs").glob("*.html"))
    assert {p.stem for p in files} == owners.keys() and by_owner.keys() <= owners.keys(), "missing or extra profile"
    links = [[f"orgs/{s['org_id']}.html#{s['site_id']}", f"{s['site_name']} · {s['site_id']}"] for s in ordered]
    with sync_playwright() as pw:
        for engine, options in [(pw.chromium, dict(channel="chrome")),
                                (pw.webkit, dict(executable_path=os.getenv("WEBKIT_EXECUTABLE")))]:
            browser = engine.launch(**options)
            page = browser.new_page(java_script_enabled=False, offline=True)
            page.route("**/*", lambda route: route.abort())
            controls(page)
            index = page.evaluate(DESTINATIONS, [(root / "map-sites.html").read_text()])
            assert index == [[[], [], links, split]], (engine.name, "missing, unusable or misplaced map destination")
            count = 0
            for start in range(0, len(files), 72):
                batch = files[start:start + 72]
                results = page.evaluate(DESTINATIONS, [p.read_text() for p in batch])
                for path, result in zip(batch, results, strict=True):
                    assert result == [[path.stem], by_owner[path.stem], [], None], (
                        engine.name, path.name, "wrong profile or site anchors")
                    count += len(result[1])
            assert count == sum(map(len, by_owner.values()))
            print(engine.name, len(files), "profiles,", count, "panels,", len(links), "links, boundary", split)
            browser.close()


def records(table):
    seen = set()
    for path in sorted(Path("data").glob(table + "_*.csv")):
        with path.open(encoding="utf-8-sig") as src:
            for row in csv.DictReader(src):
                key = row["site_id" if table == "sites" else "org_id"]
                assert key not in seen, key
                seen.add(key)
                yield row


def reconcile(root):
    data = json.loads((root / "sites.json").read_text())
    assert data["cols"] == "id lat lon name org city st ring inh tier status co street zip".split()
    owners = {r["org_id"]: r for r in records("organizations")}
    with open("data/ecosystem.csv", encoding="utf-8-sig") as src:
        for r in csv.DictReader(src):
            assert r["org_id"] not in owners, r["org_id"]
            owners[r["org_id"]] = dict(r, ring_primary="5")
    sites = list(records("sites"))
    expected, missing, region = {}, set(), []
    for s in sites:
        sid, oid = s["site_id"], s["org_id"]
        active = s["operating_status"] == "active" and s["state"] == "OH" and s["county"] in PIC18
        if not s["latitude"] and not s["longitude"]:
            if active:
                missing.add(sid)
            continue
        ring = s["ring_primary"] or owners[oid]["ring_primary"]
        assert data["orgs"][oid] == owners[oid]["legal_name"]
        expected[sid] = [sid, round(float(s["latitude"]), 5), round(float(s["longitude"]), 5),
                         s["site_name"], oid, s["city"], s["state"], ring, int(not s["ring_primary"] and bool(ring)),
                         s["verification_tier"], s["operating_status"], s["county"], s["street_address"].strip(), s["zip"]]
        if active:
            region.append(expected[sid])
    assert expected and region and len(expected) == len(data["rows"])
    assert {r[0]: r for r in data["rows"]} == expected
    assert set(data["orgs"]) == {r[4] for r in expected.values()}
    by_owner = defaultdict(list)
    for s in sorted(sites, key=lambda s: (s["state"], s["city"], s["site_id"])):
        by_owner[s["org_id"]].append(s["site_id"])
    ordered = sorted(sites, key=lambda s: s["site_name"].casefold())
    mapped = sorted((s for s in ordered if s["site_id"] in expected), key=lambda s: s["state"] or "Unknown")
    extra = [s for s in ordered if s["site_id"] in missing]
    destinations(root, owners, by_owner, mapped + extra, len(mapped))
    positions = Counter(tuple(r[1:3]) for r in region)
    print(len(data["rows"]), "mapped of", len(sites), "sites. Active PIC-18 mapped", len(region),
          "owners", len({r[4] for r in region}), "tiers", Counter(r[9] for r in region),
          "positions", len(positions), Counter(positions.values()), "unmapped", len(missing),
          "of which A-C", sum(s["site_id"] in missing and s["verification_tier"] in ("A", "B", "C") for s in sites))


if __name__ == "__main__":
    reconcile(Path(sys.argv[1]))
    print("All mapped IDs, data fields, profile anchors and static index links agree")
