"""After build_pages, run uv run --offline --with playwright python -B tasks/site-profiles-2026-12-12/browser.py SITE [CAPTURES]."""
import re
import sys
from pathlib import Path
from urllib.parse import unquote, urlsplit

if not __debug__:
    raise SystemExit("Run without -O")

from playwright.sync_api import expect, sync_playwright

root = Path(sys.argv[1]).resolve(strict=True)
shots = Path(sys.argv[2]) if len(sys.argv) > 2 else None
base = "https://atlas.test/polymer-atlas/"
questions = [(855, 19018, "showroom"), (2441, 14003, "distribution"), (259, 16017, "Extrusion"),
             (2255, 16401, "servicing"), (3607, 16410, "retail"), (511, 545, "headquarters")]


def exercise(browser, engine, width, height, scripts=True):
    phone = width < 720
    errors = []
    page = browser.new_page(viewport=dict(width=width, height=height), is_mobile=phone, has_touch=phone,
                            java_script_enabled=scripts, color_scheme="dark" if width in (320, 1366) else "light",
                            reduced_motion="reduce")
    page.set_default_timeout(5000)
    page.on("pageerror", lambda _: errors.append("script error"))
    find = page.locator

    def serve(route):
        url = route.request.url
        if url.startswith("https://tile.openstreetmap.org/"):
            return route.abort()
        if url.startswith(base):
            path = (root / unquote(urlsplit(url[len(base):]).path)).resolve()
            if path.is_relative_to(root) and path.is_file():
                if width == 768 and path.name == "sortable.js":
                    return route.abort()
                return route.fulfill(path=path)
        errors.append("unexpected request")
        route.abort()

    page.route("**/*", serve)

    def inspect(label):
        assert page.evaluate("document.documentElement.scrollWidth<=innerWidth+1"), label
        assert not errors, errors
        if shots:
            shots.mkdir(exist_ok=True, parents=True)
            page.screenshot(path=shots / f"{engine}-{width}-{label}.png", scale="css")

    def activate(link):
        if phone:
            link.tap()
        else:
            link.press("Enter")

    def profile(oid, sid=None):
        page.goto(base + f"orgs/ORG-{oid:06}.html" + (f"#SITE-{sid:06}" if sid else ""))
        expect(find("main h1")).to_have_count(1)
        if sid:
            site = find(f"#SITE-{sid:06}")
            expect(site.locator(":scope > summary")).to_be_in_viewport()
            if scripts and width != 768:
                expect(site).to_have_js_property("open", True)
            elif not site.evaluate("d=>d.open"):
                activate(site.locator(":scope > summary"))
            expect(site.locator(".site-link")).to_have_text(f"SITE-{sid:06}")
            return site

    def jump(key):
        link = find(f'.profile-jumps a[href="#{key}"]')
        if not scripts:
            inspect("nojs-entry")
            link.scroll_into_view_if_needed()
        expect(link).to_be_in_viewport()
        assert link.bounding_box()["height"] >= 44
        activate(link)
        expect(page).to_have_url(re.compile("#" + key + "$"))
        expect(find("#" + key)).to_be_in_viewport()
        if not phone:
            expect(find("#" + key)).to_be_focused()

    if not scripts or width == 768:
        site = profile(1, 1393)
        activate(site.locator(".srcs summary"))
        expect(site.locator("tbody tr")).to_have_count(8)
        expect(site.locator("td a").first).to_be_visible()
        inspect("static")
        profile(158)
        jump("equipment")
        expect(find("#equipment ~ .table-wrap").first.locator("tbody tr")).to_have_count(12)
        if width == 768:
            # With the table helper unavailable, each single-word column label still fits.
            heads = find("#equipment ~ .table-wrap").first.locator("thead th")
            expect(heads).to_have_count(4)
            assert heads.evaluate_all("""cells => cells.every(cell => {
                const range = document.createRange();
                range.selectNodeContents(cell);
                return range.getClientRects().length === 1;
            })"""), "equipment header wrapped"
        inspect("equipment")
    else:
        page.goto(base + "directory.html#find")
        find("#dq").fill("Avient")
        activate(find('#dtable th a[href="orgs/ORG-000001.html"]').first)
        expect(find("h1")).to_have_text("Avient Corporation")
        inspect("entry")
        jump("sites")
        expect(find("details.site")).to_have_count(32)
        inspect("list")
        page.go_back()
        jump("evidence")
        expect(find("#evidence ~ .table-wrap tbody tr")).to_have_count(8)
        inspect("owner")
        page.go_back()
        activate(find('dd a[href="#SITE-002884"]').first)
        expect(find("#SITE-002884 .site-link")).to_be_in_viewport()
        site = profile(1, 1393)
        expect(site.locator(".srcs summary")).to_be_in_viewport()
        activate(site.locator(".srcs summary"))
        expect(site.locator("tbody tr")).to_have_count(8)
        expect(site.locator("td a").first).to_be_visible()
        expect(site.locator("table.stack")).to_be_visible()
        inspect("evidence")
        page.set_viewport_size(dict(width=height, height=width))
        expect(site.locator("table")).to_be_visible()
        inspect("rotated")
        page.set_viewport_size(dict(width=width, height=height))
        page.goto(base + "counties/summit.html")
        activate(find('a[href$="ORG-000080.html#SITE-000080"]').first)
        expect(find("#SITE-000080 .site-gap")).to_contain_text("or its owner")
        activate(find("#SITE-000080 .srcs summary"))
        expect(find("#SITE-000080 .srcs")).to_contain_text("No source link recorded")
        inspect("neither")
        activate(find(".site-gap a"))
        expect(find("#evidence")).to_be_in_viewport()
        site = profile(588, 1417)
        expect(find("#SITE-000627 .site-gap")).to_have_count(0)
        expect(site.locator(".site-gap")).to_contain_text("No site claims recorded")
        activate(site.locator(".site-gap a"))
        expect(find("#evidence")).to_contain_text("11 rows for this organization")
        for oid, sid, reason in questions:
            site = profile(oid, sid)
            expect(find(".s-badges .question")).to_have_count(1)
            ring = site.locator("dt", has_text="Ring").locator("+ dd")
            expect(ring).to_contain_text("Questioned on " + ("2026-12-11" if sid == 545 else "2026-11-06"))
            assert reason in ring.inner_text() and "Ring 1" in ring.inner_text(), sid
            code = find("dd", has_text="Code questioned")
            expect(code).to_have_count(int(sid == 545))
            if sid == 545:
                expect(code).to_contain_text("326199 (researcher inferred, confidence high)")
                inspect("dispute")
        profile(1731)
        for host in ("nissha.com", "nissha.medical"):
            expect(find(f'dd a[href="https://{host}"]')).to_have_count(1)
        expect(find('a[href*="nissha.com"][href*="nissha.medical"]')).to_have_count(0)
        profile(111)
        expect(find('a[href$="graph/map.html#ORG-000111"]')).to_have_count(0)
        profile(2814)
        jump("researchers")
        expect(find("#researchers ~ .table-wrap").first.locator("tbody tr")).to_have_count(69)
        profile(88)
        jump("sites")
        expect(find("details.site")).to_have_count(36)
        page.emulate_media(media="print")
        expect(find(".profile-jumps")).to_be_hidden()
        expect(find("details.site .fields").first).to_be_visible()
        page.emulate_media(media="screen")
        page.goto(base + "map.html")
        entry = find("#maplist li a").first
        href = entry.get_attribute("href")
        activate(entry)
        expect(page).to_have_url(base + href)
        expect(find("#" + href.split("#")[1] + " .site-link")).to_be_in_viewport()
        profile(158)
        inspect("ecosystem")
        activate(find('a[href="../graph/map.html#ORG-000158"]'))
        expect(page).to_have_url(base + "graph/map.html#ORG-000158")
        if phone:
            page.set_viewport_size(dict(width=844, height=390))
        expect(find("#card h2")).to_have_text("Cleveland State University")
        expect(find('#card a[href$="orgs/ORG-000158.html"]')).to_be_visible()
    assert not errors, errors
    page.close()
    print(engine, width, "scripts" if scripts and width != 768 else "static", "checked")


with sync_playwright() as pw:
    for engine in ("chrome", "webkit"):
        with (pw.chromium.launch(channel="chrome") if engine == "chrome" else pw.webkit.launch(
                executable_path=str(Path.home() / "Library/Caches/ms-playwright/webkit-2388/pw_run.sh"))) as browser:
            exercise(browser, engine, 390, 844)
            exercise(browser, engine, 1366, 860)
            exercise(browser, engine, 320, 640, False)
            exercise(browser, engine, 768, 1024)
print("PASS profile journeys")
