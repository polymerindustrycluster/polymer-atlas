"""uv run --offline --with playwright python -B tasks/site-directory-2026-12-12/browser.py build/site

Run against the December 12 public snapshot. Use WEBKIT_EXECUTABLE to add WebKit.
All requests and clipboard writes stay in the test.
"""
import csv
import json
import os
import sys
from pathlib import Path
from urllib.parse import urlsplit

if not __debug__:
    raise SystemExit("Run without -O")

from playwright.sync_api import expect, sync_playwright

root = Path(sys.argv[1]).resolve()
rows = json.loads((root / "directory.json").read_text())["rows"]
assert len(rows) == 834 and len({r["id"] for r in rows}) == 792
summit = [r for r in rows if r["co"] == "Summit" and "1" in r["tok"]["ring"]
          and "injection_molding" in r["tok"]["proc"]]
assert len(summit) == 15
names = "#dtable tbody th a"
addresses = "#dtable td a[href*='#SITE-']"


def serve(route):
    url = route.request.url
    path = (root / urlsplit(url.removeprefix(base)).path).resolve()
    if url.startswith(base) and root in path.parents and path.is_file():
        route.fulfill(path=path)
    else:
        route.abort()


def download(expected):
    with page.expect_download() as event:
        page.locator("#ddl").click()
    with event.value.path().open(encoding="utf-8-sig", newline="") as f:
        saved = list(csv.DictReader(f))
    assert [(x["County"], x["Organization"], x["Street address"], x["Process"], x["Material"], x["Market"]) for x in saved] == [
        (r["co"], r["name"], "; ".join(r["addr"]), r["show"]["proc"], r["show"]["mat"], r["show"]["mkt"]) for r in expected]


def visit(query):
    page.goto(base + "directory.html?" + query + "#find")
    page.wait_for_selector("#ddl:enabled")
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")


def first_screen(width):
    for selector in ("#dq", "#dstatus", "#ddl", "#dcopy", names, addresses):
        box = page.locator(selector).first.bounding_box()
        assert box and 0 <= box["y"] < box["y"] + box["height"] <= page.viewport_size["height"], (width, selector, box)


def market_matches():
    visit("process=extrusion_pipe_tube&market=medical_device,medical_healthcare_general")
    general = "medical & healthcare (general) (not yet checked)"
    device = "medical device (not yet checked)"
    expected = [("000117", "premise", general), ("000458", "fallback", device),
                ("000480", "fallback", "medical device (stated)"), ("001891", "premise", general),
                ("001396", "fallback", general + ", " + device),
                ("000909", "fallback", "medical & healthcare (general) (stated)")]
    assert page.locator(addresses).count() == len(expected)
    assert not page.locator("#dtable details[open]").count()
    for site, source, label in expected:
        row = page.locator(f'#dtable tr:has(.premise a[href$="SITE-{site}"])')
        assert row.locator(".mkt").count() == 1, site
        market = row.locator(f"td > .{source} > .hit.mkt")
        expect(market).to_be_visible()
        expect(market).to_have_text("Market · " + label)
        process = "fallback" if site == "000480" else "premise"
        expect(row.locator(f".{process} > .hit.proc")).to_be_visible()
    expect(page.locator("#dstatus")).to_contain_text("do not confirm a product")
    download(r for r in rows if "extrusion_pipe_tube" in r["tok"]["proc"]
             and {"medical_device", "medical_healthcare_general"}.intersection(r["tok"]["mkt"]))
    visit("process=extrusion_pipe_tube&market=_")
    assert page.locator(names).count() and not page.locator("#dtable .mkt").count()
    expect(page.locator("#dstatus")).not_to_contain_text("do not confirm a product")
    visit("process=distribution&material=polymer_additives&market=plastics_rubber_processors&county=Summit")
    hb = page.locator("#dtable tr").filter(has_text="H.B. Chemical")
    expect(hb).to_contain_text("Process and material match different site records.")
    expect(hb.locator(".fallback > .mkt")).to_be_visible()
    visit("q=Steere&process=injection_molding&material=nylon_pa&market=automotive_unspecified")
    steere = page.locator("#dtable tr").filter(has_text="Steere Enterprises")
    assert steere.locator('.premise:has(a[href$="SITE-000627"]) .hit').count() == 3
    assert steere.locator(".premise .mkt").count() == 2
    assert steere.locator('.premise:has(a[href$="SITE-001416"]) .mkt').is_visible()
    assert not steere.locator("td > strong").count()


def exercise(width):
    for query in ("", "q=Avient"):
        visit(query)
        first_screen(width)
    sites = page.locator(addresses).evaluate_all("links => links.map(a => a.getAttribute('href'))")
    assert len(sites) == 4 and page.locator("#dtable .trade").count() == 0
    page.locator("#dq").fill("pOlYoNe")
    assert page.locator(addresses).evaluate_all("links => links.map(a => a.getAttribute('href'))") == sites
    labels = page.locator("#dtable tbody .trade")
    expect(labels).to_have_text(["Trade name · PolyOne"] * 4)
    assert all(label.is_visible() for label in labels.all())
    page.locator("#dq").fill("Plastics Hedstrom")  # spans two separate names
    assert not page.locator(names).count()
    page.locator("#dq").fill("Avient")
    assert page.locator("#dtable .trade").count() == 0
    toggle = page.locator("#counts > summary")
    if width == 390:
        toggle.tap()
    destinations = page.locator("#counts a[href*='?county=']").evaluate_all(
        "links => links.map(a => [a.textContent, a.getAttribute('href')])")
    counties = sorted({r["co"] for r in rows})
    assert len(counties) == 18 and destinations == [[c, f"directory.html?county={c}#find"] for c in counties], destinations
    if width == 390:
        toggle.tap()
    page.locator("#dq").fill("44017")
    berea = page.locator('#dtable a[href="orgs/ORG-000001.html#SITE-001393"]')
    expect(berea).to_contain_text("680 N Rocky River Dr, Berea, OH 44017")
    if width == 390:
        berea.tap()
    else:
        berea.press("Enter")
    page.wait_for_url(base + "orgs/ORG-000001.html#SITE-001393")
    page.wait_for_selector("#SITE-001393[open] .s-body")
    page.go_back()
    expect(berea).to_be_focused()
    expect(page.locator("#dq")).to_have_value("44017")
    visit("county=Summit&ring=1&process=injection_molding")
    assert page.locator(names).all_text_contents() == [r["name"] for r in summit]
    tags = page.locator("#dtable .premise .hit")
    assert tags.count() == 12 and tags.filter(has_text="(stated)").count() == 2
    assert page.locator("#dtable .fallback .hit").count() == 3
    steere = page.locator("#dtable tr").filter(has_text="Steere Enterprises")
    assert steere.locator(".premise").count() == 4
    expect(steere.locator(".hit")).to_have_text("Process · injection molding (not yet checked)")
    expect(steere.locator(".premise:has(.hit) a")).to_have_attribute("href", "orgs/ORG-000588.html#SITE-000627")
    download(summit)
    page.locator("#dsort").select_option("desc")
    page.locator("#dcopy").click()
    page.goto(page.evaluate("window.copied"))
    expect(page.locator(names)).to_have_text([r["name"] for r in reversed(summit)])
    download(reversed(summit))
    page.get_by_role("button", name="Remove process: injection molding").click()
    assert "process=" not in page.url
    page.locator("#dreset").click()
    expect(page.locator("#dstatus")).to_contain_text("792 companies")
    visit("process=distribution&material=polymer_additives&county=Summit")
    hb = page.locator("#dtable tr").filter(has_text="H.B. Chemical")
    expect(hb).to_contain_text("different site records")
    for sid, value in [("000385", "distribution"), ("004436", "polymer additives")]:
        expect(hb.locator(f'.premise:has(a[href$="SITE-{sid}"]) .hit')).to_contain_text(value)
    market_matches()
    print("PASS", browser.version, width, base, "first screen, market sources, trade name, ZIP, Back, Summit 12+3, export, share, sort, reset, split match")


with sync_playwright() as p:
    engines = [(p.chromium, dict(channel="chrome"))]
    if os.getenv("WEBKIT_EXECUTABLE"):
        engines.append((p.webkit, dict(executable_path=os.environ["WEBKIT_EXECUTABLE"])))
    for engine, options in engines:
        browser = engine.launch(**options)
        for width, base in [(1366, "https://atlas.test/"), (390, "https://atlas.test/polymer-atlas/")]:
            page = browser.new_page(viewport=dict(width=width, height=844 if width == 390 else 860),
                                    is_mobile=width == 390, has_touch=width == 390)
            errors = []
            page.set_default_timeout(5000)
            page.route("**/*", serve)
            page.on("pageerror", lambda e: errors.append(str(e)))
            page.add_init_script("Object.defineProperty(navigator,'clipboard',{value:{writeText:async s=>window.copied=s}})")
            exercise(width)
            assert not errors, errors
            page.close()
        browser.close()
