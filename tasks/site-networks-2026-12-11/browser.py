"""uv run --offline --with playwright python -B tasks/site-networks-2026-12-11/browser.py SITE [CAPTURES]"""
import json
import sys
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Thread
from urllib.parse import unquote, urlsplit

from playwright.sync_api import expect, sync_playwright

if not __debug__:
    raise SystemExit("Run without -O")

site = Path(sys.argv[1]).resolve()
out = Path(sys.argv[2]) if len(sys.argv) > 2 else None
profile = "orgs/ORG-000001.html"
graph = json.loads((site / "graph/graph.json").read_text())
geo = json.loads((site / "graph/map-network.json").read_text())
mapped = {o["id"] for o in geo["orgs"]}
# A real graph record without plotted sites, even after stale incoming links are fixed.
absent = next(n["id"] for n in graph["nodes"] if n["k"] == "org" and n["id"] not in mapped)
assert "ORG-000001" in mapped



class Quiet(SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


def check(page, label):
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"), label
    expect(page.get_by_role("heading", level=1)).to_have_count(1)
    if out:
        page.screenshot(path=out / (label + ".png"))


def check_map_taps(p, url):
    # Read plotted centers independently of hit testing. Sites paint in row order within each scope.
    region = [detail[0] for detail, site in zip(geo["details"], geo["sites"], strict=True) if site["p"]]
    national = [detail[0] for detail in geo["details"]]
    assert len(national) == len(set(national))
    p.add_init_script("""window.Worker = undefined;
        const ctx = CanvasRenderingContext2D.prototype, arc = ctx.arc, fill = ctx.fillRect;
        ctx.fillRect = function(x,y,w,h) {
            if (this.canvas.id === 'cv' && !x && !y && w === this.canvas.clientWidth) window.points = [];
            return fill.call(this,x,y,w,h);
        };
        ctx.arc = function(x,y,r,...args) {
            const t = this.getTransform();
            if (this.canvas.id === 'cv' && t.a !== devicePixelRatio) {
                window.points.push({x:(t.a*x+t.e)/devicePixelRatio, y:(t.d*y+t.f)/devicePixelRatio});
            } else if (this.canvas.id === 'cv' && r > 3) {
                const tag = location.hash.startsWith('#mkt');
                const color = getComputedStyle(document.documentElement).getPropertyValue(tag ? '--mkt' : '--accent').trim();
                if ((tag ? this.fillStyle : this.strokeStyle) === color) window.center = {x,y};
            }
            return arc.call(this,x,y,r,...args);
        };""")
    failures = []
    for slug, first, target in [
        ("ORG-000023", "SITE-000022", "SITE-000022"),
        ("mkt%3Aappliances", None, None),
        ("ORG-000360", "SITE-004436", "SITE-000385"),
        ("ORG-001119", "SITE-001210", "SITE-001211"),
    ]:
        shared = slug == "ORG-000360"
        if slug == "ORG-001119":
            p.set_viewport_size({"width": 320, "height": 640})
        p.goto("about:blank")  # Start each deep link with a new document and canvas.
        p.goto(url + "graph/map.html#" + slug)
        expect(p.locator("#card h2")).to_be_visible()
        p.locator("#graphic").tap()
        canvas = p.locator("#cv")
        expect(canvas).to_be_visible()
        p.evaluate("window.center = null")
        tag = slug.startswith("mkt")
        selected = p.locator('#card .site-name:has-text("Selected site") + .site-info a')
        if first:
            p.locator(f'button[aria-label*="{first}"]').tap()
            expect(selected).to_have_attribute("href", f"../orgs/{slug}.html#{first}")
        if tag or shared:
            p.locator("#m-net").tap()
            expect(p.locator("#m-net")).to_have_text("Network", timeout=12000)
            expect(p.locator("#m-net")).to_have_attribute("aria-pressed", "true")
        canvas.evaluate("e => e.scrollIntoView({block:'center'})")
        if first == target:
            p.wait_for_function("window.center", timeout=5000)
            point = p.evaluate("window.center")
        else:
            points = p.evaluate("window.points")
            ids = national if p.locator("#sc-all").is_checked() else region
            assert len(points) == len(ids), (slug, len(points), len(ids))
            point = points[ids.index(target)]
            start = points[ids.index(first)]
            distance2 = (start["x"] - point["x"])**2 + (start["y"] - point["y"])**2
            assert (distance2 == 0) if shared else (0 < distance2 < 6**2)
        previous = p.locator("#card h2").element_handle()
        canvas.tap(position=point)
        if shared:
            choices = p.locator("#card > div:first-child button.line")
            expect(choices).to_have_count(2)
            expect(choices.filter(has_text=first)).to_have_count(1)
            choices.filter(has_text=target).tap()
            expect(p.locator("#m-net")).to_have_attribute("aria-pressed", "true")
        actual = unquote(urlsplit(p.url).fragment)
        href = selected.get_attribute("href") if selected.count() else None
        print("Tapped", slug, point, "got", actual, href, flush=True)
        if (actual != unquote(slug) or previous.evaluate("e => e.isConnected")
                or (target and href != f"../orgs/{slug}.html#{target}")
                or (tag and p.locator("#card h2").inner_text() != "appliances")):
            failures.append(slug)
        elif shared:
            p.locator("#m-geo").tap()
            expect(p.locator("#m-geo")).to_have_attribute("aria-pressed", "true")
            expect(selected).to_have_attribute("href", href)
    assert not failures, ("Wrong plotted selection", failures)


with ThreadingHTTPServer(("127.0.0.1", 0), lambda *a: Quiet(*a, directory=str(site))) as server, sync_playwright() as pw:
    Thread(target=server.serve_forever, daemon=True).start()
    url = "http://127.0.0.1:%d/" % server.server_port
    b = pw.chromium.launch(channel="chrome")
    errors, remote = [], []
    for width in (390, 1366, 320, 768):
        phone = width < 720
        p = b.new_page(viewport={"width": width, "height": 844 if phone else 860}, is_mobile=phone,
                       has_touch=phone, reduced_motion="reduce", color_scheme="dark" if width == 768 else "light")
        p.on("pageerror", lambda e: errors.append(str(e)))
        p.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
        requests = []
        # Graphology creates a same-origin blob worker for the network layout.
        p.on("request", lambda r: requests.append(urlsplit(r.url).path)
             if r.url.startswith((url, "blob:"+url)) else remote.append(r.url))
        for name, link in (("index", "See in the industry graph"), ("map", "See its sites on the map")):
            geo_page = name == "map"
            path = url + "graph/" + name + ".html"
            p.goto(url + profile)
            requests.clear()
            follow = p.get_by_role("link", name=link, exact=True)
            follow.tap() if phone else follow.click()
            title = p.locator("#card h2")
            expect(title).to_have_text("Avient Corporation")
            expect(p.locator("#sc-p12")).to_be_checked()
            expect(p.locator("#card")).to_contain_text("On the public PIC member list")
            if phone:
                assert not [r for r in requests if "/vendor/" in r or r.endswith(("/graph.json", "/map-network.json", "/us-counties.json"))]
            else:
                expect(p.locator("#legend")).to_be_visible()
            check(p, f"{name}-{width}-profile")
            if phone:
                toggle = p.get_by_role("button", name="Show map" if geo_page else "Show graph")
                expect(toggle).to_be_in_viewport()
                toggle.tap()
                toggle = p.locator("#graphic")
                expect(toggle).to_have_attribute("aria-pressed", "true")
                expect(p.locator("#plot canvas").first).to_be_visible()
                expect(p.locator("#legend")).to_be_visible()
                for action in ("plus", "minus", "fit"):
                    p.locator("#"+action).tap()
                if geo_page:
                    p.locator("#m-net").tap()
                    expect(p.locator("#m-net")).to_have_text("Network")
                    expect(p.locator("#m-net")).to_have_attribute("aria-pressed", "true")
                    p.locator("#m-geo").tap()
                p.locator(".stage").evaluate("e => e.scrollIntoView({block:'center'})")
                check(p, f"{name}-{width}-open")
                p.set_viewport_size({"width":844, "height":width})
                check(p, f"{name}-{width}-landscape")
                p.set_viewport_size({"width":width, "height":844})
                toggle.tap()
                expect(toggle).to_have_attribute("aria-pressed", "false")
                expect(p.locator("#plot")).to_be_hidden()
                toggle.tap()
                expect(p.locator("#plot")).to_be_visible()
                expect(title).to_have_text("Avient Corporation")
                loads = [r for r in requests if r.endswith((".js", ".json", ".bin"))]
                assert len(loads) == len(set(loads)), loads
                toggle.tap()
            if geo_page:
                expect(p.locator("#card")).to_contain_text("address interpolated")
                p.get_by_role("link", name="SITE-001393").click()
                expect(p.locator("#SITE-001393")).to_be_visible()
                assert p.url == url + profile + "#SITE-001393"
                p.go_back()
                expect(title).to_have_text("Avient Corporation")
            else:
                item = p.locator("#card button").filter(has_text="custom compounding").first
                expect(item).to_contain_text("not yet checked")
                item.focus()
                p.keyboard.press("Enter")
                expect(title).to_have_text("custom compounding")
                expect(title).to_be_focused()
                expect(p.locator("#card button").filter(has_text="Avient Corporation").first).to_contain_text("not yet checked")
                p.go_back()
                expect(title).to_have_text("Avient Corporation")
            p.locator("#card a").first.click()
            assert p.url == url + profile
            p.goto(path)
            if phone:
                p.get_by_role("button", name="Browse connections").tap()
            else:
                expect(p.locator("#legend")).to_be_visible()
            expect(title).to_have_text("Connected tags")
            check(p, f"{name}-{width}")
            stat = p.locator("#stat")
            initial = stat.inner_text()
            p.locator("label", has=p.locator("#sc-all")).click()
            expect(stat).to_contain_text("National")
            if geo_page:
                expect(stat).to_contain_text(f'{len(geo["sites"]):,} site rows')
            p.locator("label", has=p.locator("#sc-p12")).click()
            expect(stat).to_have_text(initial)
            q = p.get_by_role("searchbox")
            q.fill("Avient")
            q.press("ArrowDown")
            expect(p.locator("#sugg button").first).to_be_focused()
            p.keyboard.press("Enter")
            expect(title).to_have_text("Avient Corporation")
            expect(title).to_be_focused()
            q.fill("custom compounding")
            q.press("Enter")
            expect(title).to_have_text("custom compounding")
            if geo_page:
                p.goto(path + "#" + absent)
                expect(p.locator("#notice")).to_contain_text("No plotted owner")
                expect(title).to_have_text("Connected tags")
            print(width, name, initial, flush=True)
        if width == 390:
            check_map_taps(p, url)
        p.close()
    assert not errors and not remote, (errors, remote)
    for name, data in (("index", "graph"), ("map", "map-network")):
        path = url + "graph/" + name + ".html#ORG-000001"
        p = b.new_page(java_script_enabled=False, viewport={"width":320,"height":700})
        p.goto(path)
        expect(p.locator("#start a").first).to_be_visible()
        check(p, name+"-static")
        p.close()
        p = b.new_page(viewport={"width":390,"height":844}, is_mobile=True, has_touch=True)
        if name == "index":
            p.add_init_script("""const get = HTMLCanvasElement.prototype.getContext;
                HTMLCanvasElement.prototype.getContext = function (type, ...args) {
                    return type.startsWith("webgl") ? null : get.call(this, type, ...args);
                };""")
        else:
            p.route("**/us-counties.json", lambda r: r.abort())
        p.goto(path)
        expect(p.locator("#card h2")).to_have_text("Avient Corporation")
        p.locator("#graphic").tap()
        expect(p.locator("#notice")).to_contain_text("graphic is unavailable")
        expect(p.locator("#plot")).to_be_hidden()
        expect(p.locator("#card a").first).to_have_attribute("href", "../"+profile)
        p.close()
        for narrow in (False, True):
            p = b.new_page(viewport={"width":390 if narrow else 1366,"height":844})
            suffix = "-list.bin" if narrow else ".json"
            p.route("**/"+data+suffix, lambda r: r.fulfill(body='{"nodes":[]}', content_type="application/json"))
            p.goto(path)
            expect(p.locator("#notice")).to_contain_text("Could not load")
            expect(p.locator("#stat")).to_be_hidden()
            expect(p.locator("#start a").first).to_be_visible()
            p.close()
    b.close()
    server.shutdown()
print("Network journeys and failure checks passed")
