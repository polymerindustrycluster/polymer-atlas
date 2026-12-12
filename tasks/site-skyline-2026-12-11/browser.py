"""uv run --offline --with playwright python -B tasks/site-skyline-2026-12-11/browser.py build/pages [screenshots] [--require-webkit]

Run on a fresh assembly. Only the loopback server may receive requests.
"""
import argparse
import base64
import json
import re
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Thread

from playwright.sync_api import sync_playwright

parser = argparse.ArgumentParser()
parser.add_argument("root", type=Path)
parser.add_argument("screens", type=Path, nargs="?")
parser.add_argument("--require-webkit", action="store_true")
args = parser.parse_args()
root = args.root.resolve()
data = json.loads((root / "skyline.json").read_text())
html = (root / "skyline.html").read_text()
bins = data["hex"]
records = re.search('data-records="([^"]+)"', html)[1].split()
assert html.split("<svg viewBox=\"-15")[1].split("</svg>")[0].count("v-") == len(bins) == len(records) == len(set(records))
assert sum(row[2] for row in bins) == data["n"] > 0
for record in records:
    name, fragment = record.split("#")
    assert f'id="{fragment}"' in (root / "orgs" / name).read_text(), record
print("Resolved", len(records), "site fragments for", data["n"], "plotted rows")
errors = []


class Handler(SimpleHTTPRequestHandler):
    def __init__(self, *args):
        try:
            super().__init__(*args, directory=root)
        except (BrokenPipeError, ConnectionResetError):
            pass  # Navigation can cancel a request.

    def log_message(self, *args):
        pass


def capture(page, name):
    if args.screens:
        page.screenshot(path=args.screens / (name + ".png"))


def pixels(page, surface):
    # Sample the composited screenshot. A cleared WebGL drawing buffer is not the displayed image.
    png = base64.b64encode(page.locator("#skyline " + surface).screenshot()).decode()
    stats = page.evaluate("""async png => {
      const img = new Image();
      img.src = 'data:image/png;base64,' + png;
      await img.decode();
      const c = document.createElement('canvas'), w = c.width = img.width, h = c.height = img.height;
      const ctx = c.getContext('2d');
      ctx.drawImage(img, 0, 0);
      const a = ctx.getImageData(0, 0, w, h).data;
      let bright = 0, left = w, right = 0;
      // Exclude the 10px rounded corners of the teal panel.
      for (let i=40*w; i<a.length-40*w; i+=4) if (a[i] < 195 && a[i+1] > 155 && a[i+2] > 140) {
        const x = i/4 % w;
        bright++;
        left = Math.min(left, x); right = Math.max(right, x);
      }
      return {w,h,bright,left,right};
    }""", png)
    print(surface, stats)
    assert stats["bright"] > 200 and 0 < stats["left"] < stats["right"] < stats["w"] - 1
    return png


def fit(page):
    assert page.evaluate("""() => {
      const panel = document.querySelector('.sky-panel');
      const a = panel.getBoundingClientRect(), r = document.querySelector('#skyline').getBoundingClientRect();
      return document.documentElement.scrollWidth <= innerWidth && panel.scrollWidth <= panel.clientWidth + 1 &&
        r.left >= a.left && r.right <= a.right + 1 && r.width > 200 && r.height > 140 &&
        Array.from(panel.querySelectorAll('select,button,a')).every(b => !b.offsetWidth ||
          (b.offsetWidth >= 44 && b.offsetHeight >= 44));
    }""")


def swipe(page, dx, dy):
    box = page.locator('#skyline').bounding_box()
    x, y = box["x"] + box["width"] / 2, box["y"] + box["height"] / 2
    client = page.context.new_cdp_session(page)
    for step in range(6):
        client.send("Input.dispatchTouchEvent", {
            "type": "touchMove" if step else "touchStart",
            "touchPoints": [dict(x=x + dx*step/5, y=y + dy*step/5)]})
    client.send("Input.dispatchTouchEvent", dict(type="touchEnd", touchPoints=[]))
    client.detach()


def force_lines_only(page):
    # Real WebGL1 and Three.js, with only the instancing extension removed.
    page.add_init_script("""
      const get = HTMLCanvasElement.prototype.getContext;
      HTMLCanvasElement.prototype.getContext = function(type, ...args) {
        return type === 'webgl2' ? null : get.call(this, type, ...args);
      };
      const ext = WebGLRenderingContext.prototype.getExtension;
      WebGLRenderingContext.prototype.getExtension = function(name) {
        if (name === 'ANGLE_instanced_arrays') { window.blockedANGLE = true; return null; }
        return ext.call(this, name);
      };
      document.addEventListener('load', e => {
        if (e.target.src?.endsWith('three.min.js')) {
          THREE.WebGLRenderer = class extends THREE.WebGLRenderer {
            constructor(...args) { super(...args); window.renderStats = this.info.render; }
          };
        }
      }, true);
    """)


def edge_selection(page):
    # A non-PIC peak at the northwest edge of Ohio focus rotates out of view.
    canvas = page.locator("#skyline canvas")
    pin = page.locator("#sky-pin")
    box = canvas.bounding_box()
    page.touchscreen.tap(box["x"] + box["width"] * .075, box["y"] + box["height"] * .08)
    index = page.locator("#sky-area").evaluate("s=>s.selectedIndex")
    assert not bins[index][4] and pin.is_visible(), bins[index]
    swipe(page, -90, 0)
    top = pin.evaluate("p=>parseFloat(p.style.top)")
    print("Edge selection", bins[index], "peak y (%)", top, "visible", pin.is_visible())
    capture(page, "Chrome-390-edge")
    assert top < 0 and pin.is_hidden(), "off-stage peak marker"
    assert page.locator("#sky-record").get_attribute("href") == "orgs/" + records[index]
    page.locator("#sky-play").tap()
    page.wait_for_function("y=>parseFloat(document.querySelector('#sky-pin').style.top)!==y", arg=top)
    canvas.focus()
    page.keyboard.press("+")
    assert page.locator("#sky-play").inner_text() == "Play rotation"
    assert pin.is_visible() and page.locator("#sky-area").evaluate("s=>s.selectedIndex") == index, "zoom lost edge selection"
    page.keyboard.press("Home")
    assert pin.is_visible()
    fit(page)


def check_zoom(page, press, keyboard=False):
    canvas = page.locator("#skyline canvas")
    # Compare the plot alone. A pin or focus ring moving must not count as a zoom.
    def view():
        return canvas.screenshot(style="#sky-pin{visibility:hidden} #skyline canvas{outline:none!important}")
    def zoom(key):
        if keyboard:
            page.keyboard.press(key)
        else:
            press("#sky-in" if key == "+" else "#sky-out")
    before = view()
    zoom("+")
    assert page.locator("#sky-out").is_enabled()
    first = view()
    zoom("+")
    assert first != before and view() != first, "zoom did not change rendered columns"
    assert page.locator("#sky-pin").evaluate("""p => {
      const b = p.getBoundingClientRect(), r = p.parentElement.getBoundingClientRect();
      return Math.abs(b.x + b.width/2 - r.x - r.width/2) < 1 &&
             Math.abs(b.y + b.height/2 - r.y - r.height/2) < 1;
    }"""), "zoom did not center the selected peak"
    zoom("-")
    zoom("-")
    assert page.locator("#sky-out").is_disabled() and view() == before, "zoom out did not restore plot"


def check(browser, width, height, *, fault="", engine="Chrome"):
    touch = width < 1000
    name = f"{engine}-{width}" + ("-" + fault if fault else "")
    print(name, flush=True)
    page = browser.new_page(viewport=dict(width=width, height=height), has_touch=touch, is_mobile=touch,
                            reduced_motion="reduce" if width != 768 else "no-preference",
                            color_scheme="dark" if width == 768 else "light", java_script_enabled=fault != "noscript")
    page.set_default_timeout(8000)
    page.on("pageerror", lambda exc: errors.append((name, str(exc))))
    requests = []

    def intercept(route):
        url = route.request.url
        if not url.startswith(base):
            errors.append((name, url))
            return route.abort()
        path = url.removeprefix(base)
        requests.append(path)
        if path == fault:
            return route.abort()
        if path == "skyline.json" and fault == "corrupt":
            return route.fulfill(json=dict(data, hex=list(reversed(bins))))
        return route.continue_()

    page.route("**/*", intercept)
    if fault == "no-instancing":
        force_lines_only(page)
    if fault == "no-gpu":
        page.add_init_script("""const get = HTMLCanvasElement.prototype.getContext;
          HTMLCanvasElement.prototype.getContext = function(type, ...args) {
            return type.includes('webgl') ? null : get.call(this, type, ...args);
          };""")
    loc = page.locator
    if engine == "Chrome" and width == 390 and not fault:
        page.goto(base + "index.html")
        loc('a[href="skyline.html"]:visible').first.tap()
        page.wait_for_url(base + "skyline.html")
    else:
        page.goto(base + "skyline.html")
    page.evaluate("document.fonts.ready")
    assert loc("#site-nav a").count() == 5 and loc(".views a").count() >= 5
    assert loc(".sky-list strong").all_text_contents() == [f"{h[2]:,}" for h in bins[:10]]
    assert loc(".sky-list a").first.get_attribute("href") == "orgs/" + records[0]
    heavy = ("skyline.json", "vendor/three.min.js")
    if touch or fault in ("noscript", "skyline.js"):
        fit(page)
        assert not set(requests).intersection(heavy)
        assert loc("#skyline svg").is_visible()
    if fault in ("noscript", "skyline.js"):
        assert not loc("#sky-open").is_visible()
        capture(page, name)
        loc(".sky-list a").first.click()
        page.wait_for_url(base + "orgs/" + records[0])
        page.close()
        return
    if touch:
        launch = loc("#sky-open")
        assert launch.evaluate("b => b.getBoundingClientRect().bottom <= innerHeight && b.offsetHeight >= 44")
        if not fault:
            capture(page, name + "-preview")
            pixels(page, "svg")
            print("initial resources (encoded bytes, local ms)", page.evaluate("""() => {
              const all = [...performance.getEntriesByType("navigation"), ...performance.getEntriesByType("resource")];
              return [all.reduce((a,b)=>a+b.encodedBodySize,0), Math.round(all[0].loadEventEnd)];
            }"""))
        page.evaluate("performance.mark('engage')")
        launch.tap()
    if fault == "context-loss":
        loc("#sky-area").wait_for()
        loc("#skyline canvas").focus()
        loc("#skyline canvas").evaluate("c => c.getContext('webgl2').getExtension('WEBGL_lose_context').loseContext()")
    if fault == "no-instancing":
        page.wait_for_function("()=>window.renderStats?.calls || document.querySelector('#sky-status').innerText.includes('unavailable')")
        stats = page.evaluate("window.renderStats")
        print("WebGL1 without ANGLE", stats)
        assert page.evaluate("window.blockedANGLE") and stats["lines"] and not stats["triangles"]
        capture(page, name)
        assert loc("#skyline svg").is_visible(), "borders without columns displaced the preview"
    if fault:
        page.get_by_text("3D unavailable").wait_for()
        fit(page)
        if touch or fault == "context-loss":
            assert loc("#sky-status").evaluate("s=>document.activeElement===s"), "lost fallback focus"
        else:
            assert page.evaluate("document.activeElement===document.body"), "auto-load stole focus"
        assert not loc("#skyline canvas").count() and loc("#skyline svg").is_visible()
        assert not loc(".sky-panel button:visible, .sky-info:visible, #sky-pin:visible").count()
        if fault == "no-instancing":
            pixels(page, "svg")
        capture(page, name.replace("/", "-"))
        page.close()
        return

    canvas = loc("#skyline canvas")
    area = loc("#sky-area")
    area.wait_for()
    assert not loc("#skyline svg").is_visible()
    assert loc("#sky-area option").count() == len(records)
    if touch:
        assert loc("[data-sky-focus=us]").evaluate("b=>document.activeElement===b")
    fit(page)
    print("ready since navigation or launch (local ms)", page.evaluate("""() =>
        Math.round(performance.now() - (performance.getEntriesByName('engage')[0]?.startTime || 0))"""))
    print("all resources (encoded bytes)", page.evaluate("""[...performance.getEntriesByType('navigation'),
      ...performance.getEntriesByType('resource')].reduce((a,b)=>a+b.encodedBodySize,0)"""))
    capture(page, name + "-us")
    still = pixels(page, "canvas")
    assert loc("#sky-play").inner_text() == "Play rotation"
    assert page.evaluate("document.querySelector('#sky-pin').getBoundingClientRect().bottom <= innerHeight")
    # A later frame must be identical even when motion is not reduced.
    page.evaluate("new Promise(done=>requestAnimationFrame(()=>requestAnimationFrame(()=>done())))")
    assert still == base64.b64encode(canvas.screenshot()).decode()
    pin = loc("#sky-pin").bounding_box()
    area.select_option(index=1)
    assert bins[1][5] in loc("#sky-detail").inner_text()
    x, y = pin["x"] + pin["width"]/2, pin["y"] + pin["height"]/2
    (page.touchscreen.tap if touch else page.mouse.click)(x, y)
    assert area.evaluate("s=>s.selectedIndex") == 0, (x, y, loc("#sky-detail").inner_text())
    assert bins[0][5] in loc("#sky-detail").inner_text()
    assert loc("#sky-record").get_attribute("href") == "orgs/" + records[0]

    def press(selector):
        (loc(selector).tap if touch else loc(selector).click)()

    press("[data-sky-focus=ohio]")
    assert loc("[data-sky-focus=ohio]").get_attribute("aria-pressed") == "true"
    assert canvas.screenshot() != base64.b64decode(still)
    assert loc("#sky-pin").evaluate("""p => {
        const b = p.getBoundingClientRect(), r = p.parentElement.getBoundingClientRect();
        return b.top >= r.top && b.left >= r.left && b.right <= r.right && b.bottom <= r.bottom;
    }""")
    capture(page, name + "-ohio")
    if engine == "Chrome" and width == 390:
        edge_selection(page)
    check_zoom(page, press)
    press("#sky-reset")
    press("[data-sky-focus=us]")
    assert loc("[data-sky-focus=us]").get_attribute("aria-pressed") == "true"
    canvas.focus()
    page.keyboard.press("ArrowLeft")
    assert canvas.evaluate("""c => document.activeElement === c &&
        getComputedStyle(c).outlineStyle !== 'none' && parseFloat(getComputedStyle(c).outlineOffset) < 0"""), "canvas focus"
    assert canvas.screenshot() != base64.b64decode(still)
    check_zoom(page, press, keyboard=True)
    page.keyboard.press("Home")
    assert loc("#sky-out").is_disabled()
    position = loc("#sky-pin").bounding_box()["x"]
    press("#sky-play")
    assert loc("#sky-play").inner_text() == "Pause rotation"
    page.wait_for_function("x=>document.querySelector('#sky-pin').getBoundingClientRect().x !== x", arg=position)
    press("#sky-play")
    assert loc("#sky-play").inner_text() == "Play rotation"
    if width == 390:
        area.select_option(index=1)
        for w, h in [(844, 390), (390, 844)]:
            page.set_viewport_size(dict(width=w, height=h))
            page.wait_for_function("()=>document.querySelector('canvas').width === document.querySelector('#skyline').clientWidth")
            fit(page)
            assert area.evaluate("s=>s.selectedIndex") == 1
        canvas.scroll_into_view_if_needed()
        before = canvas.screenshot()
        if engine == "Chrome":
            swipe(page, 90, 0)
        else:  # WebKit has no CDP touch injection. Exercise its pointer drag.
            box = canvas.bounding_box()
            x, y = box["x"] + 30, box["y"] + 80
            page.mouse.move(x, y)
            page.mouse.down()
            page.mouse.move(x + 90, y, steps=5)
            page.mouse.up()
        assert canvas.screenshot() != before
        if engine == "Chrome":
            old = page.evaluate("scrollY")
            swipe(page, 0, -90)
            page.wait_for_function("a=>scrollY>a+10", arg=old)
            page.evaluate("scrollTo(0, document.body.scrollHeight)")
            canvas.scroll_into_view_if_needed()
            assert area.evaluate("s=>s.selectedIndex") == 1
    assert all(requests.count(path) == 1 for path in heavy), requests
    record = loc("#sky-record").get_attribute("href")
    press("#sky-record")
    page.wait_for_url(base + record)
    assert loc("#" + record.split("#")[1]).is_visible()
    page.go_back()
    assert page.url == base + "skyline.html"
    page.close()
    print(name, "PASS")


if __name__ == "__main__":
    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    base = f"http://127.0.0.1:{server.server_port}/"
    Thread(target=server.serve_forever, daemon=True).start()
    with sync_playwright() as p:
        chrome = p.chromium.launch(channel="chrome", args=["--enable-unsafe-swiftshader"])
        print("Chrome", chrome.version)
        for size in [(390, 844), (320, 568), (844, 390), (568, 320), (768, 1024), (1366, 860)]:
            check(chrome, *size)
        for size in [(390, 844), (1366, 860)]:
            for fault in ("no-instancing", "no-gpu", "context-loss", "noscript", "skyline.js",
                          "vendor/three.min.js", "skyline.json", "corrupt"):
                check(chrome, *size, fault=fault)
        chrome.close()
        path = Path.home() / "Library/Caches/ms-playwright/webkit-2388/pw_run.sh"
        if path.exists() or args.require_webkit:
            webkit = p.webkit.launch(executable_path=str(path) if path.exists() else None)
            print("WebKit", webkit.version)
            check(webkit, 390, 844, engine="WebKit")
            probe = webkit.new_page()
            if probe.evaluate("!!document.createElement('canvas').getContext('webgl')"):
                for size in [(390, 844), (1366, 860)]:
                    check(webkit, *size, engine="WebKit", fault="no-instancing")
            else:
                print("WebKit has no WebGL1 context for the ANGLE test")
            webkit.close()
        else:
            print("WebKit 2388 unavailable")
    assert not errors, errors
    print("PASS skyline")
