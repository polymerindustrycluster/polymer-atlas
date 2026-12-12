"""Test the generated site's shared navigation in installed Chrome and WebKit."""
import argparse
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Thread
from urllib.parse import urlsplit

from playwright.sync_api import sync_playwright

VIEWS = ["map.html", "graph/map.html", "graph/index.html", "graph/events.html", "skyline.html"]


class Files(SimpleHTTPRequestHandler):
    # The recovery page uses root-relative links, even at a nested missing URL.
    def translate_path(self, path):
        return super().translate_path(path.removeprefix("/polymer-atlas"))

    def log_message(self, *args):
        pass

    def handle(self):
        try:
            super().handle()
        except (ConnectionResetError, BrokenPipeError):
            pass


def check_fold(page):
    links = [page.locator(f'.views a[href="{path}"], .research-links a[href="{path}"]').first for path in VIEWS]
    positions = [round(a.bounding_box()["y"]) for a in links]
    print("View links at", positions, flush=True)
    for link in links + [page.locator("#company"), page.locator(".entry-national a")]:
        assert link.evaluate("""a => {
          const r = a.getBoundingClientRect();
          return r.top >= 0 && r.left >= 0 && r.bottom <= innerHeight && r.right <= innerWidth &&
            r.height >= 44 && a.contains(document.elementFromPoint(r.x+r.width/2,r.y+r.height/2));
        }"""), (positions,link.get_attribute("href"),"offscreen, too small or covered")


def visible(link):
    return link.evaluate("""a => {
        const r = a.getBoundingClientRect();
        return r.left >= 0 && r.right <= innerWidth + 1 && r.top >= 0 && r.bottom <= innerHeight &&
            r.height >= 24 && r.width >= 24 && a.contains(document.elementFromPoint(r.x+r.width/2,r.y+r.height/2));
    }""")


def run(browser, name, width, height, js=True):
    errors = []
    touch = width < 1000
    page = browser.new_page(viewport={"width": width, "height": height}, has_touch=touch, is_mobile=touch,
                            java_script_enabled=js, reduced_motion="reduce", color_scheme="dark" if width == 768 else "light")
    page.set_default_timeout(7000)
    page.on("pageerror", lambda e: errors.append(str(e)))

    def local(route):
        if route.request.url.startswith(base):
            return route.continue_()
        if not (urlsplit(route.request.url).hostname or "").endswith("tile.openstreetmap.org"):
            errors.append(route.request.url)
        route.abort()

    page.route("**/*", local)
    prefix = f"{name}-{width}" + ("" if js else "-static")
    print(prefix, flush=True)

    def visit(path):
        page.goto(base + path)
        page.evaluate("document.fonts.ready")
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth + 1"), path

    def activate(link):
        link.tap() if touch else link.click()

    visit("index.html")
    views = page.get_by_role("navigation", name="Views")
    menu = page.locator(".menu-btn")
    main = page.locator("#site-nav")
    if js:
        check_fold(page)
    else:
        assert not menu.is_visible() and main.is_visible()
    assert all(visible(link) for link in views.locator("a").all())
    assert views.locator("a").count() == len(VIEWS)
    page.screenshot(path=args.out / f"{prefix}.png")
    if width == 390:
        toggle = page.locator(".county-list summary")
        shapes = page.locator(".county-map a")
        links = page.locator(".county-list a")
        assert shapes.count() == 18 and not links.first.is_visible()
        if js and name == "chrome":
            toggle.focus()
            page.keyboard.press("Tab")
            for link in shapes.all():
                assert link.evaluate("a => a.matches(':focus-visible')")
                page.keyboard.press("Tab")
            assert page.locator(".research-links a").first.evaluate("a => a === document.activeElement")
        activate(toggle)
        assert not shapes.first.is_visible() and links.count() == 18 and links.first.is_visible()
        for svg, text in zip(shapes.all(), links.all(), strict=True):
            for key in ("aria-label", "href"):
                assert svg.get_attribute(key) == text.get_attribute(key)
        page.screenshot(path=args.out / f"{prefix}-counties.png")
        activate(links.first)
        page.wait_for_url("**/directory.html?county=Ashland#find" if js else "**/directory/ashland.html")
        page.go_back()
        visit("index.html")
        for i, href in enumerate(VIEWS):
            activate(views.locator("a").nth(i))
            page.wait_for_url(base + href)
            current = views.locator('[aria-current="page"]')
            assert current.count() == 1 and visible(current) and current.evaluate("a => a.href") == base + href
            assert all(visible(link) for link in views.locator("a").all())
            page.go_back()
            page.wait_for_url(base + "index.html")
        page.locator(".skip").focus()
        page.keyboard.press("Enter")
        page.wait_for_url("**#main")
        assert page.locator("main:focus").count() == 1
    visit("orgs/ORG-000001.html")
    if touch and js:
        assert not main.is_visible() and not views.is_visible()
        activate(menu)
        assert menu.get_attribute("aria-expanded") == "true"
        assert all(visible(a) for a in page.locator("#site-nav a, .views a").all())
        page.screenshot(path=args.out / f"{prefix}-menu.png")
        views.locator("a").last.focus()
        page.keyboard.press("Escape")
        assert menu.evaluate("b => document.activeElement === b") and not main.is_visible() and not views.is_visible()
        page.keyboard.press("Enter")
        assert main.is_visible() and views.is_visible()
        page.set_viewport_size({"width": 844, "height": 390})
        assert main.is_visible() and views.is_visible()
        page.set_viewport_size({"width": 1100, "height": 650})
        page.wait_for_selector(".menu-btn", state="hidden")
        page.wait_for_selector(".menu-btn[aria-expanded=false]", state="attached")
        assert main.is_visible() and views.is_visible()
        page.set_viewport_size({"width": width, "height": height})
        page.wait_for_selector(".menu-btn[aria-expanded=false]")
        activate(menu)
    assert main.locator("a").count() == 5 and views.locator("a").count() == 5
    activate(views.locator("a").last)
    page.wait_for_url(base + "skyline.html")
    assert all(visible(a) for a in views.locator("a").all())
    if width in (390, 1366):
        page.screenshot(path=args.out / f"{prefix}-skyline.png")
    visit("404.html")
    if touch and js:
        activate(menu)
    activate(views.locator("a").nth(2))
    page.wait_for_url(base + "polymer-atlas/graph/index.html")
    assert views.is_visible()
    assert not errors, errors
    page.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    parser.add_argument("out", type=Path)
    parser.add_argument("--webkit", type=Path, required=True, help="path to the installed pw_run.sh")
    args = parser.parse_args()
    args.out.mkdir(exist_ok=True, parents=True)
    with ThreadingHTTPServer(("127.0.0.1", 0), partial(Files, directory=str(args.root))) as server, sync_playwright() as pw:
        base = f"http://127.0.0.1:{server.server_port}/"
        Thread(target=server.serve_forever, daemon=True).start()
        for name in ("chrome", "webkit"):
            browser = (pw.chromium.launch(channel="chrome") if name == "chrome"
                       else pw.webkit.launch(executable_path=str(args.webkit)))
            print(name, browser.version)
            for w, h in ((390, 844), (320, 740), (768, 1024), (1366, 860), (1920, 1080)):
                run(browser, name, w, h)
            run(browser, name, 390, 844, False)
            browser.close()
        server.shutdown()
    print("PASS: home, all five views, nested menus, recovery, county modes and no script.")
