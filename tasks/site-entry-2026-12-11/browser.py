"""After building, run uv run --offline --with playwright python -B tasks/site-entry-2026-12-11/browser.py build/site [screenshots]

Exercise the generated home and follow its links in Chrome. All requests stay local.
"""
import csv
import io
import json
import sys
from collections import Counter
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Thread

from playwright.sync_api import sync_playwright

root = Path(sys.argv[1]).resolve()
rows = json.loads((root / "directory.json").read_text())["rows"]
counts = Counter(row["co"] for row in rows)
assert len(counts) == 18
errors = []


class LocalFiles(SimpleHTTPRequestHandler):
    def __init__(self, *args):
        try:
            super().__init__(*args, directory=root)
        except (BrokenPipeError, ConnectionResetError):
            pass  # Navigation can cancel an outstanding local request.

    def log_message(self, *args):
        pass


def local_only(route):
    if route.request.url.startswith(base):
        return route.continue_()
    errors.append(route.request.url)
    route.abort()


def capture(name):
    if len(sys.argv) > 2:
        page.screenshot(path=Path(sys.argv[2]) / (name + ".png"))


def home():
    page.goto(base + "index.html")
    page.evaluate("document.fonts.ready")
    assert page.locator("#company").is_visible() == js
    assert page.evaluate("Math.max(document.documentElement.scrollWidth, document.body.scrollWidth) <= innerWidth")
    overflow = page.evaluate("""Array.from(document.querySelectorAll('.entry, .entry-field, .table-wrap, .research'))
      .filter(e => e.scrollWidth > e.clientWidth + 1).map(e => [e.className,e.scrollWidth,e.clientWidth])""")
    assert not overflow, (width, js, overflow)


def check_skip():
    link = page.locator(".skip-counties")
    # Compare actual paint with the link removed from view, including partial left-edge exposure.
    assert page.screenshot() == page.screenshot(style=".skip-counties{visibility:hidden}"), (width, "visible before Tab")
    assert link.evaluate("""a => {
      const r = a.getBoundingClientRect();
      return !document.elementsFromPoint(Math.max(0,r.x+r.width/2),r.y+r.height/2).includes(a);
    }"""), (width, "unfocused skip link takes clicks")
    page.locator(".entry-national a" if js else ".entry-links a[download]").focus()
    page.keyboard.press("Tab")
    assert link.evaluate("""a => {
      const r = a.getBoundingClientRect();
      return a.matches(':focus-visible') && getComputedStyle(a).outlineStyle !== 'none' &&
        r.left >= 0 && r.right <= innerWidth && r.top >= 0 && r.bottom <= innerHeight &&
        [r.left+1,r.right-1].every(x => [r.top+1,r.bottom-1].every(y => document.elementFromPoint(x,y) === a));
    }"""), (width, "skip link obscured")
    capture("skip-" + name)
    page.keyboard.press("Enter")
    page.wait_for_url("**#explore")
    assert page.locator("#explore").evaluate("h => h === document.activeElement")
    page.keyboard.press("Tab")
    assert page.locator(".research-links a").first.evaluate("a => a === document.activeElement")


def check_map():
    # Check both text and hit targets, including the island county and the shore callouts.
    shapes = page.locator(".county-map a")
    assert shapes.count() == len(counts)
    assert set(shapes.evaluate_all("links => links.map(a => a.dataset.county)")) == counts.keys()
    assert shapes.evaluate_all("""links => links.every(a => {
      const p = a.querySelector('path'), r = p.getBoundingClientRect(), t = a.querySelector('.total');
      return Math.min(r.width, r.height) >= 24 &&
        p.isPointInFill(new DOMPoint(+t.getAttribute('x'), +t.getAttribute('y') - 7));
    })""")
    page.locator(".county-map").evaluate("e => e.scrollIntoView({block:'center'})")
    for a in shapes.all():
        c = a.get_attribute("data-county")
        dest = f"directory.html?county={c}#find" if js else f"directory/{c.lower()}.html"
        assert a.get_attribute("href") == dest and a.get_attribute("aria-label") == f"{c} County, {counts[c]} owners"
        assert a.locator("text:visible").all_text_contents() == [c, str(counts[c])]
    bad = shapes.evaluate_all("""anchors => {
      const overlaps = (a,b) => a.left < b.right && a.right > b.left && a.top < b.bottom && a.bottom > b.top;
      const pen = document.createElement('canvas').getContext('2d');
      const seen = [document.querySelector('.map-note').getBoundingClientRect()];
      const svg = anchors[0].ownerSVGElement.getBoundingClientRect();
      return anchors.flatMap(a => Array.from(a.querySelectorAll('text')).flatMap(t => {
        if (!t.getBoundingClientRect().width) return [];
        // Browser line boxes include leading. Test the ink at the actual SVG scale.
        pen.font = getComputedStyle(t).font;
        const m = pen.measureText(t.textContent);
        const matrix = t.getScreenCTM();
        const origin = new DOMPoint(+t.getAttribute('x'), +t.getAttribute('y')).matrixTransform(matrix);
        const w = m.width * matrix.a;
        const r = new DOMRect(origin.x-w/2, origin.y-m.actualBoundingBoxAscent*matrix.d, w,
                              (m.actualBoundingBoxAscent + m.actualBoundingBoxDescent)*matrix.d);
        const clipped = r.left < svg.left || r.right > svg.right || r.top < svg.top || r.bottom > svg.bottom;
        const hits = seen.some(b => overlaps(b,r));
        seen.push(r);
        const target = document.elementFromPoint(r.x + r.width/2, r.y + r.height/2);
        return clipped || hits || target?.closest('a') !== a ? [t.textContent] : [];
      }));
    }""")
    assert not bad, (width, bad)


def activate(county):
    link = page.locator(f'.county-map a[data-county="{county}"]')
    target = link.locator(".total")
    if mobile:
        target.tap()
    else:
        target.click()
    if js:
        page.wait_for_selector("#ddl:enabled")
        assert page.url == base + f"directory.html?county={county}#find"
        names = page.locator("#dtable tbody th a").all_text_contents()
        assert names == [r["name"] for r in rows if r["co"] == county][:50]
        assert f'of {counts[county]} (page' in page.locator("#dpos").inner_text()
    else:
        page.wait_for_url(base + f"directory/{county.lower()}.html")
        assert page.locator("tbody tr").count() == min(counts[county], 50)


with ThreadingHTTPServer(("127.0.0.1", 0), LocalFiles) as server, sync_playwright() as pw:
    base = f"http://127.0.0.1:{server.server_port}/"
    Thread(target=server.serve_forever, daemon=True).start()
    browser = pw.chromium.launch(channel="chrome")
    print("Chrome", browser.version, flush=True)
    for width, height, js in [(1920, 1080, True), (390, 844, True), (1366, 860, True), (320, 760, True),
                              (768, 1024, True), (320, 760, False), (390, 844, False), (1366, 860, False)]:
        mobile = width < 800
        page = browser.new_page(viewport={"width": width, "height": height}, java_script_enabled=js,
                                is_mobile=mobile, has_touch=mobile, reduced_motion="reduce")
        page.set_default_timeout(9000)
        page.route("**/*", local_only)
        page.on("pageerror", lambda error: errors.append(str(error)))
        page.on("console", lambda msg: errors.append(msg.text) if msg.type == "error" else None)
        home()
        name = str(width) if js else f"static-{width}"
        capture(name)
        check_skip()
        home()
        check_map()
        capture("map-" + name)
        if js and width == 1366:
            for county in sorted(counts):
                activate(county)
                home()
            print("All 18 county destinations and first pages", flush=True)
            page.locator(".entry-national a").focus()
            page.keyboard.press("Tab")
            assert page.evaluate("document.activeElement.textContent") == "Skip county links"
            for county in sorted(counts):
                page.keyboard.press("Tab")
                assert page.evaluate("document.activeElement.dataset.county") == county
                assert page.evaluate("getComputedStyle(document.activeElement).outlineStyle") != "none"
                if county == "Summit":
                    capture("focus")
            page.keyboard.press("Enter")
            page.wait_for_selector("#ddl:enabled")
            assert page.url == base + f"directory.html?county={county}#find"
            home()
            with page.expect_download() as download:
                page.locator(".entry-links a[download]").click()
            saved = download.value.path().read_text(encoding="utf-8-sig")
            assert [(r["org_id"], r["pic18_counties"]) for r in csv.DictReader(io.StringIO(saved))] == [
                (r["id"], r["co"]) for r in rows]
        else:
            activate("Summit")
        if js:
            home()
            field = page.get_by_role("searchbox", name="Company name, street, city or ZIP code")
            assert field.bounding_box()["y"] + field.bounding_box()["height"] < height
            field.fill("Avient")
            if mobile:
                page.get_by_role("button", name="Search", exact=True).tap()
            else:
                field.press("Enter")
            page.wait_for_selector("#ddl:enabled")
            assert page.url == base + "directory.html?q=Avient#find"
            result = page.locator("#dtable tbody th a").first
            if mobile:
                result.tap()
            else:
                result.click()
            page.wait_for_url("**/orgs/ORG-000001.html")
            page.go_back()
            page.wait_for_selector("#ddl:enabled")
            assert page.locator("#dq").input_value() == "Avient"
            home()
            page.locator(".entry-national a").click()
            page.wait_for_url(base + "search.html")
            page.wait_for_function("document.querySelector('#count').innerText.startsWith('Type')")
            page.locator("#q").fill("Avient")
            page.wait_for_selector('#results a[href="orgs/ORG-000001.html"]')
        print(name, "passed", flush=True)
        page.close()
    browser.close()
    server.shutdown()
assert not errors, errors
