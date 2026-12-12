"""uv run --offline --with playwright python -B tasks/site-street-2026-12-12/browser.py build/pages

All routes are local. A uniform test tile exercises Leaflet without fetching any maps.
Optional WEBKIT_EXECUTABLE and SHOTS set the browser executable and screenshot directory.
"""
import json
import os
import sys
from pathlib import Path

from playwright.sync_api import expect, sync_playwright

root = Path(sys.argv[1]).resolve()
base = "https://atlas.test/polymer-atlas/"
sites = json.loads((root / "sites.json").read_text())["rows"]
tile = '<svg xmlns="http://www.w3.org/2000/svg" width="256" height="256"><rect width="256" height="256" fill="#edece5"/></svg>'
unexpected = []


def open_page(browser, fault="", width=390, height=844):
    page = browser.new_page(viewport=dict(width=width, height=height), is_mobile=width < 1000,
                            has_touch=width < 1000, reduced_motion="reduce", java_script_enabled=fault != "nojs")
    page.set_default_timeout(5000)

    def local(route):
        url = route.request.url
        if url.startswith("https://tile.openstreetmap.org/"):
            if fault == "tiles":
                return route.abort()
            return route.fulfill(content_type="image/svg+xml", body=tile)
        path = root / url.removeprefix(base).split("?")[0]
        if not url.startswith(base) or root not in path.resolve().parents or not path.is_file():
            unexpected.append(url)
            return route.abort()
        if fault == path.name:
            return route.abort()
        if path.name == "sites.json":
            if fault == "stale":
                return route.fulfill(json=dict(json.loads(path.read_text()), rows=sites[:-1]))
            if fault in ("malformed", "empty"):
                return route.fulfill(body="{" if fault == "malformed" else "", content_type="application/json")
        return route.fulfill(path=path)

    def script_error(error):
        # WebKit reports rejected integrity checks to the page as well as to fetch.
        if fault in ("malformed", "empty", "stale", "sites.json") and str(error).endswith("sites.json due to access control checks."):
            return
        unexpected.append((fault, str(error)))

    page.on("pageerror", script_error)
    page.route("**/*", local)
    return page


def capture(page, name):
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    if "SHOTS" in os.environ:
        page.screenshot(path=Path(os.environ["SHOTS"]) / (name + ".png"))


def initial(browser):
    page = open_page(browser)
    page.goto(base + "map.html")
    expect(page.locator("#maplist li")).to_have_count(50)
    box = page.locator("#map").bounding_box()
    print(browser.browser_type.name, "map", box, flush=True)
    assert box and box["y"] + box["height"] <= 844
    assert page.get_by_role("searchbox").is_visible()
    page.close()


target = "orgs/ORG-000001.html#SITE-001393"


def journey(browser):
    p = open_page(browser)
    code = browser.browser_type.name
    p.goto(base + "index.html")
    link = p.locator('a[href="map.html"]:visible').first
    if not link.is_visible():
        p.locator(".menu-btn").tap()
    link.tap()
    expect(p.locator("#maplist li")).to_have_count(50)
    expect(p.locator("#map-status")).to_contain_text("890 sites · 817 owners")
    q = p.get_by_role("searchbox")
    for w, h in [(390, 844), (320, 568), (844, 390), (768, 1024), (1366, 860), (390, 844)]:
        p.set_viewport_size(dict(width=w, height=h))
        p.evaluate("document.fonts.ready")
        p.evaluate("new Promise(done => requestAnimationFrame(() => requestAnimationFrame(done)))")
        expect(q).to_be_in_viewport()
        stage = p.locator("#map")
        expect(stage).to_be_in_viewport()
        print(code, w, "map top", round(stage.bounding_box()["y"]))
        expect(stage.locator("canvas")).to_have_count(1)
        capture(p, f"{code}-{w}")
        assert stage.bounding_box()["y"] <= h - 90
    assert p.evaluate("performance.getEntriesByType('resource').filter(e=>e.name.endsWith('/sites.json')).length") == 1
    stage = p.locator("#map")
    print(code, "initial touch action", stage.evaluate("e=>getComputedStyle(e).touchAction"))
    assert "pan-y" in stage.evaluate("e=>getComputedStyle(e).touchAction")
    p.locator("#pan").tap()
    assert stage.evaluate("e=>getComputedStyle(e).touchAction") == "none"
    p.locator("#pan").tap()
    p.locator(".leaflet-control-zoom-in").tap()
    p.locator("#fit").tap()
    p.locator("#maplist>button").press("Enter")
    expect(p.locator("#maplist li")).to_have_count(100)
    expect(p.locator("#maplist a").nth(50)).to_be_focused()
    for term in ("Avient", "680 N Rocky River", "44017"):
        q.fill(term)
        expect(p.locator(f'#maplist a[href="{target}"]')).to_be_visible()
    p.locator("#mapfilters summary").tap()
    p.locator('[name=tier][value=C]').uncheck()
    p.locator("#mapfilters summary").tap()
    p.locator(f'#maplist li:has(a[href="{target}"]) button').press("Enter")
    choice = p.locator("#selected a").first
    expect(choice).to_be_focused()
    expect(choice).to_have_attribute("href", target)
    capture(p, code + "-berea")
    choice.press("Enter")
    p.wait_for_url(base + target)
    expect(p.locator("#SITE-001393")).to_have_attribute("open", "")
    p.go_back()
    expect(q).to_have_value("44017")
    expect(p.locator('[name=tier][value=C]')).not_to_be_checked()
    expect(choice).to_have_attribute("href", target)
    p.locator("#mapreset").tap()
    q.fill("10421 industrial")
    expect(p.locator("#maplist li")).to_have_count(3)
    p.locator("#map").tap()
    expect(p.locator("#selected a")).to_have_count(3)
    actual = p.locator("#selected a").evaluate_all("aa=>aa.map(a=>a.hash).sort()")
    assert actual == ["#SITE-000318", "#SITE-000370", "#SITE-002044"]
    capture(p, code + "-shared")
    p.locator("#selected button").tap()
    p.locator("#mapfilters summary").tap()
    p.locator('[name=tier][value=U]').uncheck()
    expect(p.locator("#maplist li")).to_have_count(2)
    p.locator("#st-none").tap()
    expect(p.locator("#maplist li")).to_have_count(0)
    expect(p.locator("#map")).to_be_hidden()
    p.locator("#st-oh").tap()
    expect(p.locator("#map")).to_be_visible()
    p.locator("#mapreset").tap()
    p.locator("#f-pic18").uncheck()
    p.locator("#f-allstatus").check()
    expect(p.locator("#map-status")).to_contain_text("5,364 sites")
    for test, label in [(lambda r: r[8], "from parent"), (lambda r: not r[12], "Street not recorded")]:
        q.fill(next(r[0] for r in sites if test(r)))
        expect(p.locator("#maplist")).to_contain_text(label)
    print(code, "PASS entry, resize, filter, selection, exact anchors, Back, shared positions and all states")
    p.close()


def pin_return(browser, sid):
    # Centre the real map without filtering. The target must remain beyond the visible list.
    p = open_page(browser)
    row, = (r for r in sites if r[0] == sid)
    held = []
    p.route(base + "sites.json", lambda route: held.append(route), times=1)
    with p.expect_request(base + "sites.json"):
        p.goto(base + "map.html", wait_until="domcontentloaded")
    p.evaluate("() => { L.Map.addInitHook(function () { window.street = this }) }")
    held[0].fallback()
    expect(p.locator("#maplist li")).to_have_count(50)
    if sid == "SITE-002044":
        p.locator("#maplist>button").press("Enter")
    size = p.locator("#maplist li").count()
    link = f'a[href$="#{sid}"]'
    expect(p.locator("#maplist " + link)).to_have_count(0)
    p.evaluate("point => { street.setView(point, 18) }", row[1:3])
    p.locator("#map").tap()
    chosen = p.locator("#selected " + link)
    chosen.press("Enter")
    p.wait_for_url(base + f"orgs/{row[4]}.html#{sid}")
    p.route(base + "vendor/leaflet/leaflet.js", lambda route: route.abort())
    p.go_back()
    if p.evaluate("!!window.L"):  # A cached document may have kept its original library.
        p.reload()
    expect(p.locator("#map-error")).to_contain_text("unavailable")
    expect(chosen).to_be_focused()
    expect(p.locator("#maplist li")).to_have_count(size)
    capture(p, browser.browser_type.name + "-back-" + sid)
    p.reload()
    expect(chosen).to_be_focused()
    p.locator("a.brand").click()
    p.wait_for_url(base + "index.html")
    p.go_back()
    expect(chosen).to_be_focused()
    expect(p.locator("#maplist li")).to_have_count(size)
    p.locator("#selected button").press("Enter")
    expect(p.locator("#maplist-h")).to_be_focused()
    p.close()
    print(browser.browser_type.name, "PASS pin Back without Leaflet, reload and home", sid, size)


def rapid_edits(browser):
    p = open_page(browser, "tiles", 1366, 860)
    p.goto(base + "map.html")
    expect(p.locator("#map-error")).to_contain_text("unavailable")
    q = p.get_by_role("searchbox")
    q.fill("Avient")
    expect(p.locator(f'#maplist a[href="{target}"]')).to_be_visible()
    for _ in range(57):
        q.fill("44017")
        q.fill("Akron")
    q.fill("Berea")
    link = p.locator(f'#maplist a[href="{target}"]')
    link.click()
    p.wait_for_url(base + target)
    p.go_back()
    expect(q).to_have_value("Berea")
    p.reload()
    expect(q).to_have_value("Berea")
    expect(link).to_be_focused()
    p.close()
    print(browser.browser_type.name, "PASS 115 edits, immediate profile, Back and reload")


def partial_tiles(browser):
    p = open_page(browser)
    held = []

    def delay_one(route):
        if held:
            return route.fallback()
        held.append(route)

    p.route("https://tile.openstreetmap.org/**", delay_one)
    p.goto(base + "map.html", wait_until="domcontentloaded")
    stage, message = p.locator("#map"), p.locator("#map-error")
    expect(stage.locator(".leaflet-tile-loaded").nth(2)).to_be_visible()
    locate = p.locator("#maplist li button").first
    locate.focus()
    held[0].abort()
    expect(message).to_contain_text("unavailable")
    expect(stage).to_be_visible()
    expect(locate).to_be_focused()
    expect(p.locator("#maplist li")).to_have_count(50)
    capture(p, browser.browser_type.name + "-partial")
    p.get_by_role("searchbox").fill("10421 industrial")
    expect(message).to_be_empty()
    stage.tap()
    expect(p.locator("#selected a")).to_have_count(3)
    p.close()
    print(browser.browser_type.name, "PASS partial tiles, focus, viewport recovery and shared point")


def failure(browser, fault):
    p = open_page(browser, fault)
    p.goto(base + "map.html")
    if fault in ("tiles", "leaflet.js"):
        expect(p.locator("#map-error")).to_contain_text("unavailable")
        expect(p.locator("#maplist li")).to_have_count(50)
        expect(p.locator("#maplist li button")).to_have_count(0)
        if fault == "tiles":
            p.locator("#maplist>button").press("Enter")
            row = p.locator("#maplist a").nth(50)
            url = row.get_attribute("href")
            row.press("Enter")
            p.wait_for_url(base + url)
            p.go_back()
            expect(p.locator("#map-error")).to_contain_text("unavailable")
            expect(row).to_be_focused()
        p.get_by_role("searchbox").fill("680 N Rocky River")
        expect(p.locator("#maplist a")).to_have_attribute("href", target)
    else:
        if fault not in ("nojs", "map.js"):
            expect(p.locator("#index-error")).to_contain_text("Could not load")
        expect(p.locator("#plain-sites li")).to_have_count(5)
        expect(p.locator("#filters")).to_be_hidden()
    expect(p.locator("#map")).to_be_hidden()
    capture(p, browser.browser_type.name + "-" + fault)
    if fault == "nojs":
        p.locator(".street-title a").tap()
        expect(p.locator(f'a[href="{target}"]')).to_have_count(1)
        expect(p.locator('a[href$="#SITE-001643"]')).to_have_count(1)
        for sid in ("SITE-000902", "SITE-000903"):  # Same name and address, different records.
            expect(p.locator(f'a[href$="#{sid}"]')).to_contain_text(sid)
    p.close()
    print(browser.browser_type.name, "PASS", fault)


if __name__ == "__main__":
    with sync_playwright() as pw:
        for engine, kwargs in [(pw.chromium, dict(channel="chrome")),
                               (pw.webkit, dict(executable_path=os.getenv("WEBKIT_EXECUTABLE")))]:
            with engine.launch(**kwargs) as b:
                print(b.version)
                initial(b)
                journey(b)
                partial_tiles(b)
                for sid in ("SITE-001393", "SITE-002044"):
                    pin_return(b, sid)
                rapid_edits(b)
                for kind in ("tiles", "leaflet.js", "malformed", "empty", "stale", "sites.json", "map.js", "nojs"):
                    failure(b, kind)
        assert not unexpected, unexpected[:3]
