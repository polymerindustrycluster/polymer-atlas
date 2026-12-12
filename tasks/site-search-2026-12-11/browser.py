"""After build_site.py, run uv run --offline --with playwright python -B tasks/site-search-2026-12-11/browser.py build/site

Chrome exercises the generated public files. All requests stay in the test. No server or system clipboard.
"""
import csv
import io
import json
import sys
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

from playwright.sync_api import TimeoutError as PlaywrightTimeout, sync_playwright

ROOT = Path(sys.argv[1]).resolve()
BASE = "https://atlas.test/polymer-atlas/"
directory = json.loads((ROOT / "directory.json").read_text())["rows"]
summit = [r for r in directory if r["co"] == "Summit"]
links = "#dtable tbody th a"
national = "#results li a"
failures = []


def check(ok, name):
    print("PASS" if ok else "FAIL", name, flush=True)
    if not ok:
        failures.append(name)


def download(button):
    with page.expect_download() as download:
        button.click()
    text = download.value.path().read_text(encoding="utf-8-sig")
    return list(csv.reader(io.StringIO(text)))[1:]


def serve(route):
    url = route.request.url
    path = (ROOT / urlsplit(url.removeprefix(BASE)).path).resolve()
    if not url.startswith(BASE) or ROOT not in path.parents or not path.is_file():
        return route.abort()
    route.fulfill(path=path)


def fresh(path, selector):
    page.goto(BASE + path)
    page.wait_for_selector(selector)


def activation(phone):
    for path, field, results in [("directory.html", "#dq", links), ("search.html", "#q", national)]:
        for keyboard in (False, True):
            fresh(path, field)
            page.wait_for_function("document.querySelector('#ddl:enabled') || document.querySelector('#count')?.innerText.startsWith('Type')")
            page.locator(field).focus()
            page.keyboard.type("Avient")
            a = page.locator(results).first
            page.wait_for_function("s => document.querySelector(s)?.textContent.includes('Avient')", arg=results)
            if keyboard:
                a.press("Enter")
            elif phone:
                a.tap()
            else:
                a.click()
            try:
                page.wait_for_url(BASE + "orgs/ORG-000001.html", timeout=1500)
            except PlaywrightTimeout:
                pass  # Check a single activation. A second click would mask a detached link.
            check(page.url == BASE + "orgs/ORG-000001.html", (path, phone, "Enter" if keyboard else "pointer"))


def loading(path, field, status, data, result):
    pending = []
    glob = "**/" + data
    page.route(glob, pending.append)
    page.goto(BASE + path + "?q=Goodyear", wait_until="domcontentloaded")
    page.wait_for_function("s => document.querySelector(s).innerText.includes('Loading')", arg=status)
    q = page.locator(field)
    report = page.locator(status)
    check(q.input_value() == "Goodyear", path + " initial query while loading")
    q.fill("Avient")
    # Give the former 120 ms timer a chance to fire while the transport is still pending.
    page.wait_for_timeout(200)
    check("Loading" in report.inner_text() and not page.locator(result).count(), path + " pending")
    pending.pop().abort()
    page.wait_for_function("s => document.querySelector(s).innerText.includes('Could not')", arg=status)
    q.fill("Goodyear")
    page.wait_for_timeout(200)
    check("Could not" in report.inner_text() and not page.locator("#ddl:enabled").count(), path + " failed")
    retry = page.get_by_role("button", name="Retry")
    if retry.count():
        valid = (ROOT / data).read_text()
        stale = valid.replace("Avient", "Broken", 1)
        assert stale != valid
        for bad in ["{", '{"rows":[]}', stale]:
            with page.expect_request(glob):
                retry.click()
            pending.pop().fulfill(body=bad, content_type="application/json")
            retry.wait_for()
            assert not page.locator(result).count() and "Could not" in report.inner_text()
        with page.expect_request(glob):
            retry.click()
        q.fill("Avient")
        pending.pop().fulfill(path=ROOT / data)
        page.wait_for_selector(result)
        check(q.input_value() == "Avient" and "Avient" in page.locator(result).first.inner_text(), path + " retry")
    else:
        check(False, path + " retry")
    page.unroute(glob)


def recovery(regional):
    # Start with a valid saved selection, edit during a stalled request, then edit again after failure.
    path, data, field, results = (("directory.html?county=Summit&page=2#find", "directory.json", "#dq", links)
                                  if regional else ("search.html?q=Avient&state=OH#main", "orgs.json", "#q", national))
    pending = []
    glob = "**/" + data
    page.route(glob, pending.append)
    with page.expect_request(glob):
        page.goto(BASE + path, wait_until="domcontentloaded")
    q = page.locator(field)
    if regional:
        check("page=2" in page.evaluate("location.search"), "saved page retained while pending")
    q.fill("Goodyear")
    if regional:
        page.locator('input[name=co][value=Stark]').check()
        wanted = {"q": ["Goodyear"], "county": ["Stark,Summit"]}
    else:
        page.locator("#ring").select_option("1")
        page.locator("#tomb").uncheck()
        wanted = {"q": ["Goodyear"], "state": ["OH"], "ring": ["1"], "tomb": ["0"]}
    check(parse_qs(page.evaluate("location.search.slice(1)")) == wanted, field + " pending selection in URL")
    pending.pop().abort()
    page.get_by_role("button", name="Retry").wait_for()
    if regional:
        page.locator('input[name=co][value=Stark]').uncheck()
        wanted = {"q": ["Cima"], "county": ["Summit"]}
    else:
        state = page.locator("#state")
        check(state.is_enabled(), "HQ editable during failure")
        if state.is_enabled():
            state.select_option("PA")
            check("state=PA" in page.evaluate("location.search"), "HQ selection in URL")
            state.select_option("OH")
        wanted["q"] = ["Goodyear Chemical"]
    q.fill(wanted["q"][0])
    check(parse_qs(page.evaluate("location.search.slice(1)")) == wanted, field + " failed selection in URL")
    page.evaluate("location.hash = 'main-result'")
    page.wait_for_url("**#main-result")
    check(q.input_value() == wanted["q"][0], field + " fragment popstate")
    page.unroute(glob)
    page.reload()
    page.wait_for_selector(results)
    expected = ["Cima Plastics Group"] if regional else ["Goodyear Chemical"]
    check(parse_qs(page.evaluate("location.search.slice(1)")) == wanted and page.locator(results).all_text_contents() == expected
          and (not regional or "page 1 of 1" in page.locator("#dpos").inner_text()), field + " real reload")


def lists():
    fresh("directory.html?county=Summit#find", links)
    page.locator("#dnext").press("Enter")
    assert page.locator(links).count() == 50
    expected = page.locator(links).all_text_contents()
    page.locator("#dcopy").click()
    saved = page.evaluate("window.copied")
    assert saved.startswith(BASE + "directory.html?")
    assert expected == [r["name"] for r in summit[50:100]]
    check([r[1] for r in download(page.locator("#ddl"))] == [r["name"] for r in summit], "all pages exported")
    page.locator(links).first.click()
    page.go_back()
    page.wait_for_selector(links)
    check(expected == page.locator(links).all_text_contents(), "Back to page two")
    page.goto("about:blank")
    fresh(saved.removeprefix(BASE), links)
    check(expected == page.locator(links).all_text_contents() and page.url.endswith("#find"), "fresh page two")
    page.locator("#dq").fill("Cima")
    check([r[1] for r in download(page.locator("#ddl"))] == ["Cima Plastics Group"], "immediate filtered CSV")
    page.locator("#dq").fill("NoSuchOwner123")
    check(not page.locator(links).count() and page.locator("#ddl").is_disabled(), "no stale download")
    fresh("prospects.html?member=no&page=-3#find", links)
    check(page.url.endswith("#find") and not page.locator("#dtable .badge").count()
          and page.locator("#dpos").inner_text().startswith("Rows 1 to 50"), "legacy public list")
    fresh("search.html?q=Goodyear", national)
    page.locator("#state").select_option("OH")
    page.locator("#ring").select_option("1")
    page.locator("#tomb").uncheck()
    page.wait_for_function("document.querySelectorAll('#results li').length === 2")
    saved = page.url
    page.goto("about:blank")
    page.goto(saved)
    page.wait_for_selector(national)
    check(page.locator(national).count() == 2 and page.locator("#state").input_value() == "OH"
          and page.locator("#ring").input_value() == "1" and not page.locator("#tomb").is_checked(), "HQ filters restored")


def visible_cells(table):
    return table.locator("tbody tr:visible").evaluate_all(
        "rows => rows.map(r => Array.from(r.cells, c => c.innerText.trim().split(/\\s+/).join(' ')))")


def county():
    fresh("counties/summit.html?other=ignored&bands-filter=unknown#programs", "#sites")
    table = page.locator('table:has(a[href*="#SITE-000072"])')
    bar = page.locator(".tbar:has(+ .table-wrap a[href*='#SITE-000072'])")
    bar.locator("input").fill("injection molding")
    table.locator("button.sort").first.click()
    table.locator("button.sort").nth(3).click(click_count=2)
    expected = visible_cells(table)
    assert len(expected) == 14 and all(len(row) == 8 for row in expected)
    export = bar.get_by_text("Download these rows (CSV)")
    check(download(export) == expected, "Summit CSV matches all visible cells in order")
    bar.get_by_text("Copy link").click()
    copied = page.evaluate("window.copied")
    assert copied.startswith(BASE + "counties/summit.html")
    page.goto("about:blank")
    page.goto(copied)
    check(page.url.endswith("#sites") and "other=" not in copied and "bands-filter=" not in copied
          and visible_cells(table) == expected, "sorted county share")
    check(download(export) == expected, "restored Summit CSV matches all visible cells in order")
    bar.locator("input").fill("NoSuchOwner123")
    check(export.is_disabled(), "empty county filter")
    fresh("directory/summit.html", ".tbar")
    addresses = [r["addr"] for r in summit[:50]]
    assert len(addresses[13]) == 2
    saved = download(page.get_by_text("Download these rows (CSV)"))
    check([r[1] for r in saved] == ["; ".join(a) for a in addresses], "static address boundaries")


with sync_playwright() as pw:
    browser = pw.chromium.launch(channel="chrome")
    print("Chrome", browser.version)
    for phone in (False, True):
        page = browser.new_page(viewport={"width": 390, "height": 844} if phone else {"width": 1366, "height": 860},
                                is_mobile=phone, has_touch=phone)
        page.set_default_timeout(6000)
        page.route("**/*", serve)
        page.on("pageerror", lambda error: failures.append(str(error)))
        page.add_init_script("Object.defineProperty(navigator,'clipboard',{value:{writeText:async s=>window.copied=s}})")
        activation(phone)
        if not phone:
            loading("directory.html", "#dq", "#dstatus", "directory.json", links)
            loading("search.html", "#q", "#count", "orgs.json", national)
            recovery(True)
            recovery(False)
            lists()
            county()
        page.close()
    browser.close()
assert not failures, failures
