"""Run with uv run --with playwright python check.py <build/pages>. Requires Chrome."""
from collections import Counter
import csv
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import sys
from threading import Thread

from playwright.sync_api import expect, sync_playwright

DATA = Path(__file__).resolve().parents[2] / "data"


def read(name):
    with name.open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def check(browser, url):
    eligible = {r["org_id"] for file in [*DATA.glob("organizations_*.csv"), DATA / "ecosystem.csv"]
                for r in read(file) if r["status"] not in {"closed", "merged", "acquired"}}
    source = [r for r in read(DATA / "event_participation.csv") if r["org_id"] in eligible]
    expected = Counter((r["participation_id"], r["event_id"], r["org_id"], r["edition_year"], r["role"], r["evidence_date"])
                       for r in source)
    assert len(expected) == len(source) > 0
    pg = browser.new_page(viewport={"width": 1366, "height": 860}, reduced_motion="reduce")
    errors, requests = [], []
    pg.on("pageerror", lambda exc: errors.append(str(exc)))
    pg.on("request", lambda req: requests.append(req.url))
    pg.goto(url)
    rows = pg.locator("#list li")
    expect(rows.first).to_be_visible()
    actual = Counter()
    for _ in range(len(source)):
        records = rows.evaluate_all("""rows => rows.map(r => [r.id, r.closest('section').querySelector('h2 a').hash.slice(1),
          r.dataset.org, r.dataset.year, r.dataset.role, r.querySelector('time').textContent])""")
        actual.update(map(tuple, records))
        if pg.locator("#forward").is_disabled():
            break
        pg.locator("#forward").click()
    assert actual == expected
    assert not any("force-graph" in u or "trade-shows.json" in u for u in requests)
    pg.goto(url + "#EVT-000072")
    pg.locator("#q").fill("Sherwin-Williams")
    expect(rows).to_have_count(4)
    pg.locator("#year").select_option("2025")
    expect(rows.locator(".role")).to_have_text(["Exhibitor", "Sponsor"])
    pg.locator("#role").select_option("sponsor")
    expect(rows).to_have_count(1)
    link = pg.url
    pg.reload()
    expect(rows).to_have_count(1)
    expect(rows).to_have_attribute("id", "EVP-001589")
    expect(rows.locator(".citation a")).to_have_attribute("href", next(
        r["evidence_source_url"] for r in source if r["participation_id"] == "EVP-001589"))
    rows.locator(".firm a").first.click()
    expect(pg.locator("h1").first).to_contain_text("Sherwin-Williams")
    pg.go_back()
    expect(pg).to_have_url(link)
    expect(rows).to_have_count(1)
    pg.locator("#clear").click()
    pg.locator("#network").click()
    expect(pg.locator("#stage canvas")).to_be_visible(timeout=20000)
    pg.locator("#next").click()
    expect(pg.locator("#caption")).to_be_visible()
    pg.locator("#p12").click()
    expect(pg.locator("#p12")).to_have_attribute("aria-pressed", "true")
    pg.keyboard.press("Escape")
    expect(pg.locator("#tour")).to_be_hidden()
    assert not errors, errors
    assert all(u.startswith(url.split("/graph/")[0] + "/") for u in requests)
    phone = browser.new_page(viewport={"width": 390, "height": 844}, is_mobile=True, has_touch=True)
    phone.goto(url + "#ORG-000238")
    phone.locator("#q").fill("Adhesives & Bonding Expo")
    expect(phone.locator("#list .role")).to_have_text(["Exhibitor", "Sponsor", "Exhibitor"])
    phone.locator("#clear").tap()
    assert phone.evaluate("document.documentElement.scrollWidth <= innerWidth")
    plain = browser.new_page(java_script_enabled=False)
    plain.goto(url)
    plain.locator('#fallback a').click()
    expect(plain.locator("li[id^=EVP-]")).to_have_count(len(source))
    print(f"PASS {len(source)} eligible listings, edition roles, sources, Back, touch, 3D and no JS")


class Quiet(SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


if __name__ == "__main__":
    if not __debug__:
        sys.exit("Run without -O")
    with ThreadingHTTPServer(("127.0.0.1", 0), partial(Quiet, directory=sys.argv[1])) as server:
        Thread(target=server.serve_forever, daemon=True).start()
        with sync_playwright() as pw:
            b = pw.chromium.launch(channel="chrome", args=["--enable-unsafe-swiftshader"])
            check(b, f"http://127.0.0.1:{server.server_port}/graph/events.html")
            b.close()
        server.shutdown()
