"""uv run --offline --with playwright python -B tasks/site-research-2026-12-12/browser.py build/site [webkit executable]

Exercise the generated finder. No live network, clipboard writes or personal details in reports.
"""
import csv
import io
import json
import re
import sys
from collections import Counter
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

from playwright.sync_api import sync_playwright

if not __debug__:
    raise SystemExit("Run without -O")

site = Path(sys.argv[1]).resolve()
base = "https://atlas.test/polymer-atlas/"
index = json.loads((site / "experts.json").read_bytes())
insts = index["insts"]


def source(table):
    with (Path(__file__).resolve().parents[2] / "data" / (table + ".csv")).open(encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


# Independent counts include every researcher row, even where two have the same display name.
people = source("people")
programs = [p for p in source("programs") if p["status"] in ("active", "")]
ohio = {r["org_id"] for r in source("ecosystem") if r["state"] == "OH"}
assert len(insts) == 273 and len(people) == 1614 and len(programs) == 251
for rows, key, name, pos in [(people, "people", "full_name", 3), (programs, "programs", "program_name", 1)]:
    assert Counter((r["institution_org_id"], r[name]) for r in rows) == Counter((r[pos], r[0]) for r in index[key])
assert set(insts) == {r["institution_org_id"] for r in people + programs}
assert ohio & set(insts) == {k for k, v in insts.items() if v[2] == "OH"}


def topic(rows, fields):
    return [r for r in rows if any("rheology" in r[f].lower() for f in fields.split())]


rp = topic(people, "full_name role role_as_published research_specialties")
rg = topic(programs, "program_name specialty_processes specialty_materials research_areas program_type level credential_types")


def counts(p, g, regional=False):
    selected = [[r["institution_org_id"] for r in rows if not regional or r["institution_org_id"] in ohio] for rows in (p, g)]
    return len(selected[0]), len(selected[1]), len(set(selected[0] + selected[1]))


all_rows, state, rheology, both = counts(people, programs), counts(people, programs, True), counts(rp, rg), counts(rp, rg, True)
assert (all_rows, state, rheology, both) == ((1614, 251, 273), (160, 40, 24), (61, 15, 46), (8, 3, 5))


def serve(route):
    url = route.request.url
    path = (site / urlsplit(url.removeprefix(base)).path).resolve()
    if not url.startswith(base) or site not in path.parents or not path.is_file():
        errors.append("unexpected request")
        return route.abort()
    route.fulfill(path=path)


SETTLED = "() => /^(?:[0-9]|Could not)/.test(document.querySelector('#count').textContent)"


def ready(query=""):
    page.goto(base + "experts.html" + query)
    page.wait_for_function(SETTLED)


def result():
    return tuple(int(x.replace(",", "")) for x in re.findall(r"\d[\d,]*", page.locator("#count").inner_text()))


def page_error(error):
    # WebKit reports an integrity rejection as a page error even when fetch catches it.
    if (bad_index and len(sys.argv) > 2 and not error.stack and
            str(error).endswith("/atlas.test/polymer-atlas/experts.json due to access control checks.")):
        return
    errors.append("script error")


def regressions():
    global bad_index
    ready("?q=rheology+Ohio")
    good = result() == both
    broken = "**/experts.json"
    bad_index = True
    page.route(broken, lambda route: route.fulfill(json={"people": [], "programs": [], "insts": {}}))
    ready("?q=rheology&state=OH")
    refused = not result() and page.locator("#retry").is_visible()
    page.unroute(broken)
    bad_index = False
    print("rheology Ohio", good, "refused stale empty file", refused)
    assert good and refused


def recovery():
    global bad_index
    bad_index = True
    pending = []
    url = "**/experts.json"
    page.route(url, pending.append)
    with page.expect_request(url):
        page.goto(base + "experts.html?q=polymer&state=OH&view=results", wait_until="domcontentloaded")
    q = page.locator("#q")
    assert q.input_value() == "polymer"
    q.fill("rheology")
    assert not page.evaluate(SETTLED) and not result() and not page.locator("#xlist").is_visible()
    pending.pop().abort()
    retry = page.locator("#retry")
    retry.wait_for()
    q.fill("Ohio")
    valid = (site / "experts.json").read_text()
    stale = valid.replace("rheology", "xheology", 1)
    assert stale != valid
    for status, data in [(404, valid), (200, ""), (200, "{"), (200, "{}"), (200, stale)]:
        with page.expect_request(url):
            retry.click()
        pending.pop().fulfill(status=status, body=data, content_type="application/json")
        retry.wait_for()
        assert "Could not" in page.locator("#count").inner_text() and not result()
        assert page.locator("#xfallback a").count() == 273 and not page.locator("#xcsv").is_visible()
    with page.expect_request(url):
        retry.click()
    q.fill("rheology")
    pending.pop().fulfill(path=site / "experts.json")
    page.locator("#people li").first.wait_for()
    assert result() == both and page.locator("#state").input_value() == "OH"
    assert not page.locator("#xfallback").is_visible()
    page.unroute(url)
    bad_index = False
    q.fill("zzz-unmatched")
    assert result() == (0, 0, 0) and page.locator("#empty").is_visible() and not retry.is_visible()
    page.locator("#clear").click()
    assert result() == all_rows and q.evaluate("el => el === document.activeElement")
    print("PASS pending edits, missing, empty, malformed, stale, retry and genuine zero")


def download(button):
    with page.expect_download() as event:
        button.click()
    data = event.value.path().read_bytes()
    assert data.startswith(b"\xef\xbb\xbf") and data.endswith(b"\r\n")
    return list(csv.reader(io.StringIO(data.decode("utf-8-sig"))))


def expected_csv(only_oh):
    rows = []
    for key, pos, label in [("people", 3, "Researcher"), ("programs", 1, "Program")]:
        for r in index[key]:
            i = insts[r[pos]]
            if only_oh and i[2] != "OH":
                continue
            fields = r[:3] if pos == 3 else r[:1] + r[2:6]
            if "rheology" not in str(fields + i[:3]).lower():
                continue
            role, specs, url = (r[1], r[2], r[4]) if pos == 3 else (" · ".join(filter(None, r[2:5])), r[5], r[6])
            rows.append(tuple(" ".join(x.split()) for x in [label, r[0], role, "; ".join(specs), *i[:3], url]))
    return Counter(rows)


def table_rows():
    return page.locator("#insts tbody tr").evaluate_all("els => els.map(r=>Array.from(r.cells,c=>c.textContent))")


def header_padding():
    for column in (0, 1):  # active and inactive sort headings
        ready("?q=rheology+Ohio&view=browse")
        headers = page.locator("#insts thead th")
        initial = table_rows()
        headers.first.locator("button").click()
        saved, ordered = page.url, table_rows()
        assert len(ordered) == 5 and ordered != initial and ordered == sorted(initial)
        assert parse_qs(urlsplit(saved).query)["order"] == ["0-ascending"]
        cell = headers.nth(column)
        assert cell.evaluate("""el => {
            const r = el.getBoundingClientRect();
            return document.elementFromPoint(r.left + 3, r.top + 5) === el;
        }""")
        cell.click(position={"x": 3, "y": 5})
        assert page.url == saved and headers.first.get_attribute("aria-sort") == "ascending"
        drawn = table_rows()
        exported = download(page.locator("#insts .tbar button").first)[1:]
        page.reload()
        page.wait_for_function(SETTLED)
        ok = drawn == exported == ordered == table_rows() and page.url == saved
        print("header padding", column, "draw and CSV match reload", ok)
        if not ok:
            failures.append(f"padding {column}")


def institution_fragments():
    for fragment in ("browse", "browse-h", "instfold", "insts"):
        ready("?state=OH#" + fragment)
        assert page.locator("#insts").is_visible() and page.url.endswith("#" + fragment)
        page.locator("#q").fill("rheology")
        assert result() == both and page.locator("#xcsv").is_visible()
        page.locator("#xcopy").tap()
        shared = page.get_by_label("Copy this link").input_value()
        assert shared == page.url
        page.reload()
        page.wait_for_function(SETTLED)
        ok = (page.locator("#xcsv").is_visible() and result() == both and page.url == shared
              and not urlsplit(shared).fragment and page.locator("#people li").count() == 8)
        print("copied results from", fragment, "survive reload", ok)
        if not ok:
            failures.append("share " + fragment)
    ready("?state=OH#instfold")
    page.locator("#clear").tap()
    if page.url != base + "experts.html" or result() != all_rows:
        failures.append("clear fragment")
    ready("?state=OH#browse")
    saved = page.url
    page.locator("#insts .xinst").first.tap()
    assert page.locator("#xcsv").is_visible() and not urlsplit(page.url).fragment
    page.go_back()
    assert page.url == saved and page.locator("#insts").is_visible()
    page.locator("[data-view=results]").tap()
    if urlsplit(page.url).fragment:
        failures.append("results tab")
    ready("?state=CA")
    page.locator("#instfold > summary").tap()
    if "Ohio" in page.locator("#order option:checked").inner_text():
        failures.append("California sort label")


def exports():
    ready("?q=rheology&sort=name")
    assert result() == rheology
    header, *rows = download(page.locator("#xcsv"))
    assert header == ["Record type", "Name", "Role or program (as shown)", "Specialties", "Institution", "City", "State", "Link"]
    assert len(rows) == 76 and Counter(map(tuple, rows)) == expected_csv(False)
    assert page.locator("#people li").count() == 60
    page.locator("#people .xmore").press("Enter")
    assert page.locator("#people li").nth(60).evaluate("el => document.activeElement === el")
    page.reload()
    page.locator("#people li").nth(60).wait_for()
    visible = page.locator(".xrows li").evaluate_all("""els => els.map(el => [
        el.querySelector('.xn').firstChild.textContent, el.querySelector('.xn .xr a').textContent,
        el.querySelector('.xn > a')?.getAttribute('href') || ''])""")
    assert visible == [[r[1], r[4], r[7]] for r in rows]
    page.locator("#state").select_option("OH")
    assert result() == both and Counter(map(tuple, download(page.locator("#xcsv"))[1:])) == expected_csv(True)
    page.locator("[data-view=browse]").click()
    page.locator("button.sort").last.click()
    page.locator("button.sort").last.click()
    saved = page.url
    cells = table_rows()
    assert len(cells) == 5 and cells[0][-1]
    assert download(page.locator("#insts .tbar button").first)[1:] == cells
    page.reload()
    page.locator("#insts tbody tr").first.wait_for()
    assert page.url == saved and download(page.locator("#insts .tbar button").first)[1:] == cells
    page.locator("#q").fill("rheology Ohio")
    assert result() == both
    first = page.locator("#people .xn .xr a").first
    path = first.get_attribute("href")
    first.click()
    page.wait_for_url(base + path)
    print("PASS ordered CSV, complete fields, pagination, table order and reload")


def journey():
    ready()
    assert result() == all_rows and page.locator("#insts tbody tr").count() == 273
    page.locator("#q").fill("Ohio")
    assert result() == state
    page.locator("#q").fill("rheology Ohio")
    assert result() == both
    for w, h in [(320, 680), (844, 390), (768, 960), (390, 844)]:
        page.set_viewport_size({"width": w, "height": h})
        assert page.evaluate("document.body.scrollWidth <= innerWidth") and result() == both
        assert page.locator("#people h3 a").first.bounding_box()["y"] < 800
    assert page.evaluate("performance.getEntriesByType('resource').filter(r=>r.name.endsWith('experts.json')).length") == 1
    for term in ("OR", "IN", "ME"):
        page.locator("#q").fill(term)
        assert result()[2] > 24 and not page.locator("#state").input_value()
    page.locator("#q").fill("rheology Ohio")
    page.locator("#to-programs").tap()
    assert page.locator("#programs li").count() == 3
    page.go_back()
    assert result() == both
    page.locator("#xcopy").tap()
    box = page.get_by_label("Copy this link")
    box.wait_for()
    assert box.input_value() == page.url
    page.locator("[data-view=browse]").tap()
    page.locator("#order").select_option("3-descending")
    first = page.locator("#insts .xinst").first
    key = first.get_attribute("data-inst")
    saved = page.url
    first.tap()
    assert parse_qs(urlsplit(page.url).query)["inst"] == [key]
    link = page.locator(".xgroup h3 a:visible").first
    assert link.get_attribute("href") == "orgs/" + key + ".html"
    link.press("Enter")
    page.wait_for_url(base + "orgs/" + key + ".html")
    page.go_back()
    link.wait_for()
    assert link.evaluate("el => el === document.activeElement")
    page.go_back()
    first.wait_for()
    assert page.url == saved and first.evaluate("el => el === document.activeElement")
    page.locator("#clear").tap()
    page.locator("#xfilters > summary").press("Enter")
    page.locator("#kind").select_option("other")
    page.locator("#show").select_option("programs")
    page.locator("#sort").select_option("instaz")
    page.locator("#xtopics > summary").press("Enter")
    page.locator('#chips [data-q="rheology"]').press("Enter")
    assert page.locator("#q").input_value() == "rheology"
    page.reload()
    page.locator("#tabs").wait_for()
    assert [page.locator("#" + k).input_value() for k in ("kind", "show", "sort")] == ["other", "programs", "instaz"]
    institution_fragments()
    print("PASS touch, typing, one request on rotation, copy fallback, table, keyboard, Back focus, filters and fragment")


with sync_playwright() as pw:
    browser = pw.webkit.launch(executable_path=sys.argv[2]) if len(sys.argv) > 2 else pw.chromium.launch(channel="chrome")
    errors = []
    failures = []
    bad_index = False
    for js, phone in [(True, True), (True, False), (False, True)]:
        size = {"width": 390, "height": 844} if phone else {"width": 1366, "height": 860}
        page = browser.new_page(viewport=size, has_touch=phone, is_mobile=phone,
                                java_script_enabled=js, reduced_motion="reduce")
        page.set_default_timeout(5000)
        page.route("**/*", serve)
        page.on("pageerror", page_error)
        page.add_init_script("Object.defineProperty(navigator,'clipboard',{value:undefined})")
        if js and phone:
            regressions()
            recovery()
            journey()
        if not phone:
            header_padding()
            exports()
            page.close()
            continue
        for file in (["experts.js", "sortable.js", "shell.js"] if js else [""]):
            if file:
                page.route("**/" + file, lambda r: r.abort())
            page.goto(base + "experts.html")
            links = page.locator("#xfallback a")
            assert links.first.is_visible() and links.count() == len(insts)
            assert set(links.evaluate_all("els => els.map(a=>a.getAttribute('href'))")) == {"orgs/" + k + ".html" for k in insts}
            if file:
                page.unroute("**/" + file)
        page.close()
    browser.close()
    assert not errors, Counter(errors)
    assert not failures, failures
    print("PASS complete direct institution links without scripts, no script errors or unexpected requests")
