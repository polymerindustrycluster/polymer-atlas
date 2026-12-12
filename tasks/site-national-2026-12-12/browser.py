"""uv run --offline --with playwright python -B tasks/site-national-2026-12-12/browser.py build/pages [--webkit PATH] [--shots DIR]"""
import argparse
import json
import re
from pathlib import Path
from urllib.parse import urlsplit

from playwright.sync_api import expect, sync_playwright

if not __debug__:
    raise SystemExit("Run with assertions enabled")
parser = argparse.ArgumentParser(description="Check the generated national search offline")
parser.add_argument("site", type=Path)
parser.add_argument("--webkit", type=Path)
parser.add_argument("--shots", type=Path)
opts = parser.parse_args()
root = opts.site.resolve(strict=True)
base = "https://atlas.test/polymer-atlas/"
search = base + "search.html"
data = json.loads((root / "orgs.json").read_text())
rows = [dict(zip(data["cols"], r)) for r in data["rows"]]
ids = {r["id"] for r in rows}
assert len(ids) == len(rows) and ids == {f.stem for f in (root / "orgs").glob("*.html")}
ohio = [r for r in rows if r["st"] == "OH"]
ohio.sort(key=lambda r: (r["status"] != "active", re.sub("[^a-z0-9]+", " ", r["name"].lower()).strip()))
expected = ["orgs/" + r["id"] + ".html" for r in ohio]
excluded = sum(r["status"] in {"closed", "acquired", "merged"} for r in rows)
errors = []


def serve(route):
    url = route.request.url
    path = (root / urlsplit(url.removeprefix(base)).path).resolve()
    if not url.startswith(base) or root not in path.parents or not path.is_file():
        errors.append(url)
        return route.abort()
    route.fulfill(path=path)


def links(page):
    return page.locator("#results a").evaluate_all("a => a.map(x => x.getAttribute('href'))")


def census(page):
    found = []
    while True:
        current = links(page)
        assert current and len(current) <= 50, len(current)
        found.extend(current)
        if page.locator("#next").is_disabled():
            break
        assert len(found) < len(expected)
        page.locator("#next").click()
    assert found == expected, (len(found), len(expected))
    print("OH all pages in order", len(found), "unique", len(set(found)))


def check(browser, engine, width, height, js=True):
    phone = width <= 390
    page = browser.new_page(viewport=dict(width=width, height=height), is_mobile=phone, has_touch=phone,
                            reduced_motion="reduce", color_scheme="dark" if width == 320 else "light",
                            java_script_enabled=js)
    page.set_default_timeout(6000)
    page.route("**/*", serve)
    page.on("pageerror", lambda error: errors.append(str(error)))
    page.add_init_script("Object.defineProperty(navigator,'clipboard',{value:{writeText:s=>window.copied=s}})")
    status = page.locator("#count")
    results = page.locator("#results a")

    def shot(name):
        page.evaluate("document.fonts.ready")
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        if opts.shots:
            page.screenshot(path=opts.shots / f"{engine}-{width}-{name}.png")

    def activate(link):
        if phone:
            link.tap()
        else:
            link.press("Enter")

    print(engine, width, "JS", js, flush=True)
    page.goto(search)
    if not js:
        shot("static")
        activate(page.locator("#static-search a"))
        activate(page.locator('.county-names a[href="summit.html"]'))
        activate(page.locator('a[href*="#SITE-"]').first)
        page.wait_for_url("**/orgs/*.html#SITE-*")
        page.close()
        return
    expect(status).to_contain_text("Type")
    assert not links(page)
    page.locator("#state").select_option("OH")
    shot("OH")
    if width == 390:
        census(page)
    if phone:
        for control in ("#state", "#ring", "#page", "#next"):
            assert page.locator(control).bounding_box()["height"] >= 44, control
    page.locator("#page").select_option("6")
    assert links(page) == expected[250:300] and page.url == search + "?state=OH&page=6"
    page.locator("#copy").click()
    assert page.evaluate("window.copied") == page.url
    page.reload()
    expect(results).to_have_count(50)
    assert links(page) == expected[250:300]
    activate(page.locator("#more"))
    assert links(page) == expected[300:350]
    page.go_back()
    expect(page.locator("#page")).to_have_value("6")
    assert links(page) == expected[250:300]
    link = results.nth(35)
    link.scroll_into_view_if_needed()
    activate(link)
    page.wait_for_url(base + expected[285])
    page.go_back()
    expect(link).to_be_in_viewport()
    assert links(page) == expected[250:300]
    page.locator("#q").fill("Avient")
    assert links(page) == ["orgs/ORG-000001.html"] and "page=" not in page.url
    shot("Avient")
    activate(results.first)
    page.wait_for_url(base + "orgs/ORG-000001.html")
    shot("profile")
    page.go_back()
    expect(page.locator("#q")).to_have_value("Avient")
    page.locator("#q").fill("PolyOne")
    expect(page.locator("#results")).to_contain_text("Trade name match · PolyOne")
    page.locator("#q").fill("Avon Lake")
    expect(page.locator("#results")).to_contain_text("HQ match · Avon Lake")
    page.locator("#clear-search").click()
    expect(status).to_contain_text("Type")
    assert page.url == search and not links(page)
    page.locator("#tomb").uncheck()
    expect(status).to_contain_text(f"{len(rows) - excluded:,} organization records")
    expect(status).to_contain_text(f"{excluded} excluded by status")
    assert page.url == search + "?tomb=0" and links(page)
    shot("status")
    if phone:
        page.locator("#page").select_option("3")
        before = links(page)
        for w, h in ((844, 390), (width, height)):
            page.set_viewport_size(dict(width=w, height=h))
            shot(f"rotate-{w}")
            assert links(page) == before and page.url.endswith("tomb=0&page=3")
    page.locator("#q").fill("zzzz-no-such-record")
    assert not links(page) and page.locator("#pages").is_hidden() and "page=" not in page.url
    page.close()


with sync_playwright() as pw:
    for engine in (["chrome", "webkit"] if opts.webkit else ["chrome"]):
        browser = (pw.chromium.launch(channel="chrome") if engine == "chrome"
                   else pw.webkit.launch(executable_path=str(opts.webkit)))
        for size in [(390, 844), (320, 640), (768, 1024), (1366, 860), (390, 844, False)]:
            check(browser, engine, *size)
        browser.close()
assert not errors, errors
print("PASS national search")
