"""uv run --offline --with playwright python -B tasks/site-counties-2026-12-12/browser.py build/pages [--webkit PATH] [--shots DIR]"""
import argparse
import csv
import io
from pathlib import Path
from urllib.parse import urlsplit

from playwright.sync_api import sync_playwright

if not __debug__:
    raise SystemExit("Run with assertions enabled")

args = argparse.ArgumentParser(description="Check built Ohio county pages offline in Chrome and optionally WebKit.")
args.add_argument("site", type=Path)
args.add_argument("--webkit", type=Path)
args.add_argument("--shots", type=Path)
opts = args.parse_args()
root = opts.site.resolve(strict=True)
base = "https://atlas.test/polymer-atlas/"
summit = base + "counties/summit.html"
bar = '.tbar:has(+ .table-wrap a[href*="#SITE-"])'
first = 'a[href*="#SITE-"]'
errors = []


def serve(route):
    url = route.request.url
    path = (root / urlsplit(url.removeprefix(base)).path).resolve()
    if not url.startswith(base) or root not in path.parents or not path.is_file():
        errors.append(url)
        return route.abort()
    route.fulfill(path=path)


def visible(page, selector):
    el = page.locator(selector).first
    el.wait_for()
    # An anchor can scroll under the section links or below the viewport after table enhancement.
    assert el.evaluate("""e => {
      const r = e.getBoundingClientRect();
      return r.top >= -1 && r.bottom <= innerHeight + 1 && r.left >= 0 && r.right <= innerWidth &&
        Array.from(e.getClientRects()).some(b => e.contains(document.elementFromPoint(b.left + b.width/2, b.top + b.height/2)));
    }"""), (page.url, selector, el.bounding_box())


def visit(page, url):
    page.goto(url)
    page.evaluate("document.fonts.ready")
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")


def share(page):
    table = page.locator(bar + " + .table-wrap table")
    toolbar = page.locator(bar)
    download = toolbar.get_by_text("Download these rows (CSV)")

    def rows():
        return table.locator("tbody tr:visible").evaluate_all(
            r"rs => rs.map(r => Array.from(r.cells, c => c.innerText.trim().replace(/\s+/g, ' ')))")

    toolbar.locator("input").fill("injection molding")
    table.locator(".sort").nth(3).click(click_count=2)
    expected = rows()
    assert len(expected) == 14 and all(len(row) == 8 for row in expected)
    cities = [r[3] for r in expected]
    assert cities == sorted(cities, reverse=True)
    toolbar.get_by_text("Copy link").click()
    url = page.evaluate("window.copied")
    assert url == summit + "?sites-filter=injection+molding&sites-sort=3-descending#sites", url
    visit(page, "about:blank")
    visit(page, url)
    visible(page, "#sites")
    assert rows() == expected
    table.locator("tbody tr:visible a").first.click()
    page.go_back()
    assert rows() == expected
    with page.expect_download() as saved:
        download.click()
    assert list(csv.reader(io.StringIO(saved.value.path().read_text(encoding="utf-8-sig"))))[1:] == expected
    toolbar.locator("input").fill("NoSuchOwner123")
    assert not rows() and download.is_disabled()


def journey(browser, engine, width, height, js=True):
    phone = width <= 390
    page = browser.new_page(viewport=dict(width=width, height=height), java_script_enabled=js,
                            is_mobile=phone, has_touch=phone, reduced_motion="reduce",
                            color_scheme="dark" if width == 320 else "light")
    page.set_default_timeout(6000)
    page.on("pageerror", lambda err: errors.append(str(err)))
    page.route("**/*", serve)
    page.add_init_script("Object.defineProperty(navigator,'clipboard',{value:{writeText:text=>window.copied=text}})")

    def shot(label):
        if opts.shots:
            page.screenshot(path=opts.shots / f"{engine}-{width}-{label}.png")

    def follow(selector):
        link = page.locator(selector).first
        if phone:
            link.tap()
        else:
            link.press("Enter")

    visit(page, summit)
    print(engine, width, "JS", js, "first site y", round(page.locator(first).first.bounding_box()["y"]), flush=True)
    if js:
        shot("summit")
        for selector in (first, bar + " input", bar + " button", ".county-counts strong"):
            visible(page, selector)
        page.locator(bar + " input").fill("Ace Rubber Products")
        follow(first + ":visible")
        page.wait_for_url(base + "orgs/ORG-000018.html#SITE-000017")
        visible(page, "#SITE-000017 > summary")
        follow("#SITE-000017 details.srcs summary")
        assert page.locator("#SITE-000017 details.srcs tr").first.is_visible()
        page.go_back()
        assert page.locator(bar + " input").input_value() == "Ace Rubber Products"
    for target in ("programs", "ecosystem", "compare", "bands", "sites"):
        follow(f'a[href="#{target}"]')
        page.wait_for_url("**#" + target)
        visible(page, "#" + target)
    if width == 390:
        for target in ("programs", "ecosystem", "rings", "naics", "processes", "bands", "qcew", "sites"):
            page.goto("about:blank")
            visit(page, summit + "#" + target)
            visible(page, "#" + target)
    if width == 1366 and js:
        visit(page, summit + "?other=ignored&bands-filter=unknown#programs")
        share(page)
    visit(page, base + "counties/index.html")
    shot("index" if js else "static")
    if js and phone:
        follow('a[href="#pic18"]')
        visible(page, "#pic18 summary")
        page.locator("#pic18 input").fill("Summit")
        for w, h in [(844, 390), (width, height)]:
            page.set_viewport_size(dict(width=w, height=h))
            assert page.locator("#pic18 input").is_visible()
        assert page.locator("#pic18 tbody tr:visible").count() == 1
        follow('#pic18 a[href="summit.html"]')
    else:
        follow('.county-names a[href="summit.html"]')
    page.wait_for_url(summit)
    page.close()
    assert not errors, errors


with sync_playwright() as p:
    for engine in (["chrome", "webkit"] if opts.webkit else ["chrome"]):
        browser = (p.chromium.launch(channel="chrome") if engine == "chrome"
                   else p.webkit.launch(executable_path=str(opts.webkit)))
        for size in [(390, 844), (1366, 860), (320, 640), (768, 1024), (1920, 1080), (390, 844, False)]:
            journey(browser, engine, *size)
        browser.close()
print("PASS Ohio county pages")
