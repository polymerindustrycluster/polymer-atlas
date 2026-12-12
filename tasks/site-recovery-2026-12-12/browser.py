"""uv run --offline --with playwright python -B tasks/site-recovery-2026-12-12/browser.py build/pages --webkit PATH [--old PRE_VIEWS_BUILD] [--out DIR]"""
import argparse
import csv
import json
import re
from collections import Counter
from pathlib import Path
from urllib.parse import urlsplit

from playwright.sync_api import expect, sync_playwright

if not __debug__:
    raise SystemExit("Run without -O")

parser = argparse.ArgumentParser(description="Check Atlas recovery routes on local generated files")
parser.add_argument("root", type=Path)
parser.add_argument("--webkit", type=Path, required=True)
parser.add_argument("--old", type=Path, help="Optional older site with profiles before the Views menu")
parser.add_argument("--out", type=Path)
args = parser.parse_args()
root = args.root.resolve(strict=True)
base = "https://atlas.test/polymer-atlas/"
profile = "orgs/ORG-000001.html"
missing = "archived/deep/unused-record.html"
bad = base + missing + "?q=unused-canary#unused-fragment"
routes = ["directory.html", "map.html", "counties/index.html", "experts.html", "index.html#method",
          "map.html", "graph/map.html", "graph/index.html", "graph/events.html", "skyline.html"]
with (root / "directory.csv").open(encoding="utf-8-sig", newline="") as f:
    keys = [(r["org_id"], r["pic18_counties"]) for r in csv.DictReader(f)]
assert len(keys) == len(set(keys)) > 0
assert keys == [(r["id"], r["co"]) for r in json.loads((root / "directory.json").read_text())["rows"]]
assert (root / "directory.csv").read_bytes() == (root / "prospects.csv").read_bytes()
counts = Counter(c for _, c in keys)
assert len(counts) == 18
print(len(keys), "unique owner/county rows in index order, identical CSV alias")
cached = (args.old or root).joinpath(profile).read_text()
if not args.old:
    cached = re.sub(r'<nav class="views".*?</nav>', '', cached, flags=re.S)
assert 'id="view-nav"' not in cached and 'id="site-nav"' in cached


def check(browser, engine, width, height, js=True):
    touch = width < 1000
    page = browser.new_page(viewport=dict(width=width, height=height), is_mobile=touch, has_touch=touch,
                            java_script_enabled=js, reduced_motion="reduce", color_scheme="dark" if width == 768 else "light")
    page.set_default_timeout(6000)
    errors = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    prefix = f"{engine}-{width}" + ("" if js else "-static")

    def serve(route):
        req = route.request
        if "unused-" in req.headers.get("referer", ""):
            errors.append("unexpected referrer")
        if urlsplit(req.url).hostname == "tile.openstreetmap.org":
            return route.abort()
        if not req.url.startswith(base) or ("unused-" in req.url and not req.url.startswith(base + missing + "?")):
            errors.append("unexpected request")
            return route.abort()
        path = urlsplit(req.url[len(base):]).path
        if path == missing:
            return route.fulfill(path=root / "404.html", status=404, content_type="text/html")
        if path == profile and req.url.endswith("?cached"):
            return route.fulfill(body=cached, content_type="text/html")
        file = (root / path).resolve()
        if root not in file.parents or not file.is_file():
            errors.append("unresolved local file")
            return route.abort()
        route.fulfill(path=file)

    page.route("**/*", serve)
    menu = page.get_by_role("button", name="Menu", exact=True)
    main = page.get_by_role("navigation", name="Main")
    views = page.get_by_role("navigation", name="Views")
    tab = "Alt+Tab" if engine == "webkit" else "Tab"  # macOS WebKit includes links with Option-Tab.

    def shot(label):
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth + 1")
        if args.out:
            page.screenshot(path=args.out / f"{prefix}-{label}.png", full_page=True)

    def activate(link):
        link.tap() if touch else link.click()

    def rotate():
        page.set_viewport_size(dict(width=1100, height=690))
        expect(menu).to_be_hidden()
        expect(main.get_by_role("link").first).to_be_focused()
        expect(page.locator(".menu-btn")).to_have_attribute("aria-expanded", "false")
        page.set_viewport_size(dict(width=width, height=height))
        expect(menu).to_be_focused()
        expect(main).to_be_hidden()

    if width == 390 and js:
        page.goto(base + profile + "?cached")
        menu.tap()
        expect(main).to_be_visible()
        assert not errors, errors
        rotate()
        print(prefix, "cached profile and rotation")

    assert page.goto(bad).status == 404
    page.evaluate("document.fonts.ready")
    assert "unused-" not in page.content()
    expect(page.get_by_role("heading", level=1)).to_have_text("Page not found")
    expect(page.get_by_role("banner").get_by_role("link", name="Polymer Industry Atlas")).to_be_visible()
    footer = page.get_by_role("contentinfo")
    for href, label in [("directory.csv", "This site’s Northeast Ohio directory (CSV)"),
                        ("releases/latest", "Dated release on GitHub")]:
        link = footer.get_by_role("link", name=label, exact=True)
        expect(link).to_be_visible()
        assert link.get_attribute("href").endswith("/" + href) and link.bounding_box()["height"] >= 44
    links = page.get_by_role("main").get_by_role("link")
    assert links.evaluate_all("a=>a.map(x=>x.href)") == [base + x for x in
        ("directory.html", "search.html", "counties/index.html", "index.html")]
    assert all(x.bounding_box()["height"] >= 44 for x in links.all())
    shot("missing")
    if touch and js:
        expect(main).to_be_hidden()
        expect(views).to_be_hidden()
        expect(menu).to_have_attribute("aria-controls", "site-nav view-nav")
        menu.tap()
        expect(menu).to_be_focused()
    else:
        expect(menu).to_be_hidden()
    assert main.get_by_role("link").count() == views.get_by_role("link").count() == 5
    nav = page.locator("nav a")
    assert nav.evaluate_all("a=>a.map(x=>x.href)") == [base + x for x in routes]
    if touch and js:
        for a in nav.all():
            page.keyboard.press(tab)
            expect(a).to_be_focused()
        page.keyboard.press("Escape")
        expect(menu).to_be_focused()
        expect(views).to_be_hidden()
        page.keyboard.press(tab)
        expect(links.first).to_be_focused()
        page.keyboard.press("Shift+" + tab)
        expect(menu).to_be_focused()
        page.keyboard.press("Enter")
        expect(views).to_be_visible()
        rotate()
    activate(links.nth(1 if js else 2))
    if js:
        expect(page.locator("#q")).to_have_value("")
        page.locator("#q").fill("Avient")
        activate(page.locator('#results a[href="orgs/ORG-000001.html"]'))
        page.wait_for_url(base + profile)
    else:
        page.wait_for_url(base + "counties/index.html")
        activate(page.locator('main a[href="summit.html"]').first)
        page.wait_for_url(base + "counties/summit.html")

    query = "?q=Avient&county=Lorain#find"
    page.goto(base + "prospects.html" + query)
    page.wait_for_url(base + "directory.html" + (query if js else ""))
    if js:
        expect(page.locator("#dq")).to_have_value("Avient")
        expect(page.locator('#dtable tbody th a[href="orgs/ORG-000001.html"]')).to_be_visible()
    else:
        expect(page.locator("#dq")).to_be_hidden()
        activate(page.locator('main a[href="directory/summit.html"]').first)
        page.wait_for_url(base + "directory/summit.html")
    if width == 390:
        page.goto(base + "index.html")
        activate(page.locator(".county-list summary"))
        expect(page.locator(".county-map")).to_be_hidden()
        names = page.locator(".county-list a")
        expect(names).to_have_text([re.compile(rf"^{name}\s*{n:,}$") for name, n in sorted(counts.items())], use_inner_text=True)
        assert all(a.is_visible() for a in names.all())
        if js:
            for i, dest in enumerate(routes):
                page.goto(bad)
                menu.tap()
                nav.nth(i).tap()
                page.wait_for_url(base + dest)
                expect(page.get_by_role("main").get_by_role("heading", level=1)).to_be_visible()
            # A failed redirect leaves a manual link. Test a cached shell when supplied.
            page.route("**/prospects.js", lambda route: route.abort())
            if args.old:
                page.route("**/shell.js", lambda route: route.fulfill(path=args.old / "shell.js"))
            page.goto(base + "prospects.html" + query)
            if args.old:
                expect(menu).to_be_hidden()
            else:
                menu.tap()
            expect(main).to_be_visible()
            expect(views).to_be_visible()
            shot("moved")
            activate(page.get_by_role("main").get_by_role("link"))
            page.wait_for_url(base + "directory.html")
            expect(page.locator("#dq")).to_have_value("")
            expect(page.locator("#ddl")).to_be_enabled()
    assert not errors, errors
    page.close()
    print(prefix, "recovery, footer, destinations and redirect")


with sync_playwright() as pw:
    for engine in ("chrome", "webkit"):
        browser = (pw.chromium.launch(channel="chrome") if engine == "chrome"
                   else pw.webkit.launch(executable_path=str(args.webkit)))
        print(engine, browser.version)
        for size in [(390, 844), (320, 740), (768, 1024), (1366, 860), (390, 844, False)]:
            check(browser, engine, *size)
        browser.close()
print("PASS Atlas recovery")
