#!/usr/bin/env python3
"""Industry skyline: hex-binned site counts on an Albers USA map.

Used by scripts/build_site.py; writes nothing itself. Stdlib only.

* albers_usa(lon, lat) reproduces d3.geoAlbersUsa().scale(1300).translate([487.5, 305])
  for the lower 48. That is the frame us-atlas' *-albers-10m.json files are
  pre-projected to, so site points line up with the vendored state outlines
  (scripts/assets/us-atlas/). Alaska and Hawaii insets are not reproduced, and
  points there are skipped.
* topology_lines() decodes the TopoJSON arcs into simplified polylines (state
  borders, the PIC-18 county outlines).
* hexbins() aggregates site points into pointy-top hexagons with counts, a dominant
  ring and the top cities, for the 3D columns.
Coordinates are reference data (AGENTS.md section 1): they place columns, never evidence.
"""
import json
import math
from collections import Counter, defaultdict
from pathlib import Path

GEO = Path(__file__).resolve().parent / "assets" / "us-atlas" / "counties-albers-10m.json"
W, H = 975, 610


def _conic_equal_area(phi0, phi1):
    sy0 = math.sin(phi0)
    n = (sy0 + math.sin(phi1)) / 2
    c = 1 + sy0 * (2 * n - sy0)
    r0 = math.sqrt(c) / n

    def raw(lam, phi):
        r = math.sqrt(max(0.0, c - 2 * n * math.sin(phi))) / n
        return r * math.sin(lam * n), r0 - r * math.cos(lam * n)
    return raw


_RAW = _conic_equal_area(math.radians(29.5), math.radians(45.5))
_K, _TX, _TY = 1300.0, 487.5, 305.0
_CX, _CY = _RAW(math.radians(-0.6), math.radians(38.7))       # d3 center() is applied to the raw projection


def albers_usa(lon, lat):
    """[x, y] in the 975x610 us-atlas frame, or None outside the lower-48 window."""
    if not (24.0 <= lat <= 50.0 and -125.0 <= lon <= -66.0):
        return None
    lam = math.radians(lon + 96.0)                               # rotate([96, 0])
    lam = (lam + math.pi) % (2 * math.pi) - math.pi
    x, y = _RAW(lam, math.radians(lat))
    return _TX + _K * (x - _CX), _TY - _K * (y - _CY)


def _arcs(topo):
    sx, sy = topo["transform"]["scale"]
    tx, ty = topo["transform"]["translate"]
    out = []
    for arc in topo["arcs"]:
        x = y = 0
        pts = []
        for dx, dy in arc:
            x += dx
            y += dy
            pts.append((x * sx + tx, y * sy + ty))
        out.append(pts)
    return out


def _rdp(pts, eps):
    if len(pts) < 3:
        return pts
    (x0, y0), (x1, y1) = pts[0], pts[-1]
    dx, dy = x1 - x0, y1 - y0
    L = math.hypot(dx, dy) or 1e-9
    i, d = max(((i, abs(dy * (px - x0) - dx * (py - y0)) / L) for i, (px, py) in enumerate(pts[1:-1], 1)),
               key=lambda t: t[1])
    if d <= eps:
        return [pts[0], pts[-1]]
    return _rdp(pts[:i + 1], eps)[:-1] + _rdp(pts[i:], eps)


def _arc_ids(geom):
    t, arcs = geom["type"], geom["arcs"]
    rings = arcs if t == "Polygon" else [r for poly in arcs for r in poly]
    return {a if a >= 0 else ~a for ring in rings for a in ring}


def _rings(geom, arcs):
    """Polygon rings (as point lists) of one geometry, for point-in-polygon tests."""
    t, A = geom["type"], geom["arcs"]
    polys = [A] if t == "Polygon" else A
    out = []
    for poly in polys:
        for ring in poly:
            pts = []
            for a in ring:
                seg = arcs[a] if a >= 0 else list(reversed(arcs[~a]))
                pts.extend(seg if not pts else seg[1:])
            out.append(pts)
    return out


def point_in_rings(x, y, rings):
    inside = False
    for ring in rings:
        j = len(ring) - 1
        for i in range(len(ring)):
            xi, yi = ring[i]
            xj, yj = ring[j]
            if (yi > y) != (yj > y) and x < (xj - xi) * (y - yi) / (yj - yi + 1e-12) + xi:
                inside = not inside
            j = i
    return inside


def topology_lines(pic12_names, eps=0.35):
    topo = json.loads(GEO.read_text(encoding="utf-8"))
    arcs = _arcs(topo)
    state_ids = set()
    for g in topo["objects"]["states"]["geometries"]:
        if str(g.get("id")) in ("02", "15"):      # Alaska, Hawaii insets: no points are plotted there
            continue
        state_ids |= _arc_ids(g)
    pic_ids = set()
    for g in topo["objects"]["counties"]["geometries"]:
        if str(g.get("id", "")).startswith("39") and g.get("properties", {}).get("name") in pic12_names:
            pic_ids |= _arc_ids(g)

    def lines(ids):
        return [[round(v, 1) for p in _rdp(arcs[i], eps) for v in p] for i in sorted(ids)]
    ohio = next(g for g in topo["objects"]["states"]["geometries"] if g["properties"]["name"] == "Ohio")
    return {"borders": lines(state_ids), "pic12": lines(pic_ids), "ohio_rings": _rings(ohio, arcs)}


def cell(x, y, R):
    s3 = math.sqrt(3)
    q, r = (s3 / 3 * x - y / 3) / R, (2 / 3 * y) / R
    cx, cz = q, r
    cy = -cx - cz
    rx, ry, rz = round(cx), round(cy), round(cz)
    dx, dy, dz = abs(rx - cx), abs(ry - cy), abs(rz - cz)
    if dx > dy and dx > dz:
        rx = -ry - rz
    elif dy > dz:
        ry = -rx - rz
    else:
        rz = -rx - ry
    return round(R * s3 * (rx + rz / 2), 2), round(R * 1.5 * rz, 2)


def hexbins(points, R=7.0):
    """points: iterable of (x, y, ring, city, state, is_pic12). Pointy-top axial hex grid of radius R."""
    bins = defaultdict(list)
    for x, y, ring, city, st, pic in points:
        bins[cell(x, y, R)].append((ring, city, st, pic))
    out = []
    for (x, y), items in bins.items():
        rings = Counter(i[0] or "?" for i in items)
        cities = Counter(f"{i[1].title()}, {i[2]}" for i in items if i[1])
        out.append([x, y, len(items), rings.most_common(1)[0][0],
                    int(any(i[3] for i in items)), " · ".join(c for c, _ in cities.most_common(3))])
    out.sort(key=lambda h: -h[2])
    return out


def payload(sites, ring_of, pic12_names, R=7.0, examples=None):
    """JSON payload for skyline.js from active, tier A-C site dicts."""
    pts = []
    skipped = 0
    for s in sites:
        try:
            lat, lon = float(s.get("latitude") or ""), float(s.get("longitude") or "")
        except ValueError:
            continue
        p = albers_usa(lon, lat)
        if not p:
            skipped += 1
            continue
        if examples is not None:
            examples.setdefault(cell(*p, R), s)
        pts.append((p[0], p[1], ring_of(s), s.get("city") or "", s.get("state") or "",
                    s.get("state") == "OH" and s.get("county") in pic12_names))
    lines = topology_lines(pic12_names)
    akron = albers_usa(-81.519, 41.081)
    return {"w": W, "h": H, "R": R, "n": len(pts), "outside_frame": skipped, "hex": hexbins(pts, R),
            "borders": lines["borders"], "pic12": lines["pic12"], "focus": [round(akron[0], 1), round(akron[1], 1)]}


def preview(sky):
    """A fixed oblique projection of the same bins, available without scripts."""
    def outlines(arcs):
        paths = []
        for arc in arcs:
            points = list(zip(arc[::2], arc[1::2]))
            line = " ".join(f"{round(x)},{round(y * .76)}" for x, y in _rdp(points, 1.6))
            paths.append("M" + line)
        return "".join(paths)

    colors = ("#398894", "#49abba", "#66d7de", "#b8d637", "#eef6cf")
    columns = defaultdict(list)
    peak = max((h[2] for h in sky["hex"]), default=1)
    for x, y, n, *_ in sky["hex"]:
        color = colors[round(4 * math.log1p(n) / math.log1p(peak))]
        height = round((3 + math.sqrt(n) * 9) * .65)
        columns[color].append(f"M{round(x)},{round(.76 * y)}v-{height}")
    bars = "".join(f'<path stroke="{c}" d="{"".join(columns[c])}"/>' for c in colors if c in columns)
    return (f'<svg viewBox="-15 -20 {sky["w"] + 30} {round(.76 * sky["h"]) + 40}" '
            'role="img" aria-label="Active site rows in the lower 48 states by area. Taller columns show more sites." fill="none">'
            f'<path stroke="#49818a" stroke-width="1.6" d="{outlines(sky["borders"])}"/>'
            f'<path stroke="#b8d637" stroke-width="2" d="{outlines(sky["pic12"])}"/>'
            f'<g stroke-width="8" stroke-linecap="round">{bars}</g></svg>')


SKYLINE_JS = r"""(function () {
  'use strict';
  var stage = document.getElementById('skyline');
  if (!stage) return;
  var RING = { '1': 'Ring 1 · producers & processors', '2': 'Ring 2 · materials', '3': 'Ring 3 · value chain', '4': 'Ring 4 · OEMs', '5': 'Ring 5 · ecosystem', '?': 'Ring not set' };

  const open = document.getElementById('sky-open');
  const status = document.getElementById('sky-status');
  const preview = stage.querySelector('svg');
  const pin = document.getElementById('sky-pin');
  const records = stage.dataset.records.split(' ');
  const controls = document.querySelectorAll('.sky-focus, .sky-tools, .sky-info');
  let timer, failed = false;

  function fail() {
    failed = true;
    clearTimeout(timer);
    const restoreFocus = stage.parentElement.contains(document.activeElement) ||
      (!open.hidden && document.activeElement.contains(open));
    stage.querySelector('canvas')?.remove();
    preview.removeAttribute('hidden');
    controls.forEach(el => el.hidden = true);
    pin.hidden = open.hidden = true;
    status.textContent = '3D unavailable. The map and largest clusters are still available.';
    if (restoreFocus) {
      status.tabIndex = -1;
      status.focus({preventScroll: true});
    }
  }

  async function load() {
    open.disabled = true;
    status.textContent = 'Loading 3D…';
    timer = setTimeout(fail, 15000);
    try {
      const library = new Promise((resolve, reject) => {
        const script = document.createElement('script');
        script.onload = resolve;
        script.onerror = reject;
        script.src = stage.dataset.lib;
        document.head.appendChild(script);
      });
      const [text] = await Promise.all([fetch(stage.dataset.src).then(r => {
        if (!r.ok) throw Error();
        return r.text();
      }), library]);
      const D = JSON.parse(text);
      if (crypto.subtle) {
        const hash = await crypto.subtle.digest('SHA-256', new TextEncoder().encode(text.trim()));
        if (Array.from(new Uint8Array(hash), b => b.toString(16).padStart(2, '0')).join('') !== stage.dataset.digest) throw Error();
      }
      if (!D.hex.length || D.hex.length !== records.length || !D.borders.length || !D.pic12.length ||
          ![D.w, D.h, D.R, ...D.focus].every(Number.isFinite) || D.focus.length !== 2 ||
          D.hex.some(h => !Number.isFinite(h[0]) || !Number.isFinite(h[1]) || !(h[2] > 0)) ||
          D.hex.reduce((n, h) => n + h[2], 0) !== D.n) throw Error();
      if (!failed) build(D);
    } catch (_) { fail(); }
  }
  if (matchMedia('(pointer: coarse), (max-width: 56em)').matches) {
    open.hidden = false;
    open.addEventListener('click', load, {once: true});
  } else load();

  function build(D) {
    var T = THREE, W2 = D.w / 2, H2 = D.h / 2;
    var renderer = new T.WebGLRenderer({ antialias: true, alpha: true });
    renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));
    stage.appendChild(renderer.domElement);
    var scene = new T.Scene();
    var camera = new T.OrthographicCamera(-1, 1, 1, -1, 1, 5000);
    scene.add(new T.HemisphereLight(0xd6f3f2, 0x05262c, 0.95));
    var sun = new T.DirectionalLight(0xffffff, 0.9); sun.position.set(-300, 600, 400); scene.add(sun);

    // state borders + PIC-18 outline
    function lines(list, color, opacity, y) {
      var pos = [];
      list.forEach(function (a) { for (var i = 0; i + 3 < a.length; i += 2) pos.push(a[i] - W2, y, a[i + 1] - H2, a[i + 2] - W2, y, a[i + 3] - H2); });
      var g = new T.BufferGeometry(); g.setAttribute('position', new T.Float32BufferAttribute(pos, 3));
      return new T.LineSegments(g, new T.LineBasicMaterial({ color: color, transparent: true, opacity: opacity }));
    }
    scene.add(lines(D.borders, 0x5298a2, 0.85, 0));
    scene.add(lines(D.pic12, 0xb8d637, 0.95, 0.3));

    // hex columns (one instanced mesh)
    var max = D.hex[0] ? D.hex[0][2] : 1, n = D.hex.length;
    var geo = new T.CylinderGeometry(D.R * 0.86, D.R * 0.86, 1, 6); geo.translate(0, 0.5, 0);
    var mat = new T.MeshLambertMaterial({ color: 0xffffff });
    var mesh = new T.InstancedMesh(geo, mat, n);
    // PIC sequential teal (data-seq) rising into brand lime at the peaks; lime is chrome on the deep-teal stage
    var stops = [[0, [0.122, 0.353, 0.388]], [0.4, [0.184, 0.498, 0.549]], [0.7, [0.310, 0.690, 0.741]], [0.88, [0.722, 0.839, 0.216]], [1, [0.933, 0.965, 0.812]]];
    function ramp(t) {
      for (var i = 1; i < stops.length; i++) if (t <= stops[i][0]) {
        var a = stops[i - 1], b = stops[i], u = (t - a[0]) / (b[0] - a[0]);
        return new T.Color(a[1][0] + (b[1][0] - a[1][0]) * u, a[1][1] + (b[1][1] - a[1][1]) * u, a[1][2] + (b[1][2] - a[1][2]) * u);
      }
      return new T.Color(1, 1, 1);
    }
    const m4 = new T.Matrix4(), q = new T.Quaternion(), scale = new T.Vector3(), p = new T.Vector3();
    const tops = D.hex.map(([x, y, count], i) => {
      const height = 3 + Math.sqrt(count) * 9;
      p.set(x - W2, 0, y - H2);
      mesh.setMatrixAt(i, m4.compose(p, q, scale.set(1, height, 1)));
      mesh.setColorAt(i, ramp(Math.log1p(count) / Math.log1p(max)));
      return new T.Vector3(p.x, height, p.z);
    });
    scene.add(mesh);

    const canvas = renderer.domElement;
    const playBtn = document.getElementById('sky-play');
    const area = document.getElementById('sky-area');
    const detail = document.getElementById('sky-detail');
    const record = document.getElementById('sky-record');
    const focus = document.querySelectorAll('[data-sky-focus]');
    const plus = document.getElementById('sky-in'), minus = document.getElementById('sky-out');
    const ray = new T.Raycaster(), mouse = new T.Vector2();
    let az = 0, tilt = .94, zoom = 1, ohio = false, selected = -1;
    let drag, pinned = false, playing = false, frame, last, onScreen = true;
    const clamp = (x, lo, hi) => Math.max(lo, Math.min(hi, x));

    // Fit the region and its highest column in camera space, including after rotation.
    const usa = new T.Box3(new T.Vector3(-W2, 0, -H2), new T.Vector3(W2, 0, H2));
    const local = new T.Box3().setFromCenterAndSize(
      new T.Vector3(D.focus[0] - W2, 0, D.focus[1] - H2), new T.Vector3(142, 0, 116));
    const bounds = [usa, local].map((ground, j) => {
      const points = [];
      for (const x of [ground.min.x, ground.max.x]) for (const z of [ground.min.z, ground.max.z])
        points.push(new T.Vector3(x, 0, z));
      return points.concat(tops.filter((_, i) => !j || D.hex[i][4]));
    });
    function draw() {
      if (failed || !onScreen) return;
      const w = stage.clientWidth, h = stage.clientHeight;
      if (!w || !h) return;
      camera.position.set(Math.cos(tilt) * Math.sin(az), Math.sin(tilt), Math.cos(tilt) * Math.cos(az)).multiplyScalar(2000);
      camera.lookAt(0, 0, 0);
      camera.updateMatrixWorld();
      const box = new T.Box3();
      for (const point of bounds[+ohio]) box.expandByPoint(p.copy(point).applyMatrix4(camera.matrixWorldInverse));
      const center = box.getCenter(new T.Vector3());
      if (zoom > 1) center.copy(tops[selected]).applyMatrix4(camera.matrixWorldInverse);
      const dx = Math.max(box.max.x - box.min.x, (box.max.y - box.min.y) * w / h) * (ohio ? .58 : .54) / zoom;
      const dy = dx * h / w;
      camera.left = center.x - dx; camera.right = center.x + dx;
      camera.top = center.y + dy; camera.bottom = center.y - dy;
      camera.updateProjectionMatrix();
      renderer.render(scene, camera);
      p.copy(tops[selected]).project(camera);
      pin.style.left = (1 + p.x) * 50 + '%';
      pin.style.top = (1 - p.y) * 50 + '%';
      pin.hidden = Math.abs(p.x) > 1 || Math.abs(p.y) > 1;
    }
    function choose(i) {
      if (selected === i) return;
      selected = area.selectedIndex = i;
      const h = D.hex[i];
      detail.firstElementChild.textContent = h[5] || 'Unnamed area';
      detail.lastElementChild.textContent = RING[h[3]] + ' most common' + (h[4] ? ' · Includes PIC-18' : '');
      record.href = 'orgs/' + records[i];
      draw();
    }
    function region(isLocal) {
      ohio = isLocal;
      az = 0; tilt = ohio ? 1.12 : .94; zoom = 1;
      focus.forEach(b => b.setAttribute('aria-pressed', String((b.dataset.skyFocus === 'ohio') === ohio)));
      if (ohio && !D.hex[selected][4]) choose(D.hex.findIndex(h => h[4]));
      setZoom(1);
    }
    function setZoom(z) {
      zoom = clamp(z, 1, 5);
      minus.disabled = zoom === 1; plus.disabled = zoom === 5;
      draw();
    }
    function rotate(now) {
      if (!playing || !onScreen || failed) return;
      az += Math.min(50, now - last) * .00015;
      last = now; draw();
      frame = requestAnimationFrame(rotate);
    }
    function setPlaying(on) {
      playing = on;
      playBtn.textContent = on ? 'Pause rotation' : 'Play rotation';
      cancelAnimationFrame(frame);
      last = performance.now();
      if (playing && onScreen) frame = requestAnimationFrame(rotate);
    }
    function resize() {
      if (failed || !stage.clientWidth || !stage.clientHeight) return;
      renderer.setSize(stage.clientWidth, stage.clientHeight, false);
      draw();
    }
    function pick(e) {
      const rect = canvas.getBoundingClientRect();
      mouse.set((e.clientX - rect.left) * 2 / rect.width - 1, 1 - (e.clientY - rect.top) * 2 / rect.height);
      ray.setFromCamera(mouse, camera);
      const hit = ray.intersectObject(mesh)[0];
      if (hit) {
        p.copy(tops[hit.instanceId]).project(camera);
        if (Math.abs(p.x) <= 1 && Math.abs(p.y) <= 1) return choose(hit.instanceId);
      }
      // Small columns share a finger-sized target. Prefer the nearest visible peak.
      let best = e.pointerType === 'mouse' ? 6 : 22, nearest = selected;
      tops.forEach((top, i) => {
        p.copy(top).project(camera);
        if (Math.abs(p.x) > 1 || Math.abs(p.y) > 1) return;
        const d = Math.hypot((p.x - mouse.x) * rect.width, (p.y - mouse.y) * rect.height) / 2;
        if (d < best) { nearest = i; best = d; }
      });
      choose(nearest);
    }

    canvas.addEventListener('pointerdown', e => {
      if (!e.isPrimary) return;
      setPlaying(false);
      drag = {id: e.pointerId, x: e.clientX, y: e.clientY, az, tilt, moved: false};
      canvas.setPointerCapture(e.pointerId);
    });
    canvas.addEventListener('pointermove', e => {
      if (!drag) {
        if (e.pointerType === 'mouse' && zoom === 1 && !playing && !pinned) pick(e);
        return;
      }
      if (e.pointerId !== drag.id) return;
      const x = e.clientX - drag.x, y = e.clientY - drag.y;
      if (Math.hypot(x, y) > 6) drag.moved = true;
      if (!drag.moved) return;
      az = drag.az - x * .009;
      tilt = clamp(drag.tilt + y * .006, .36, 1.4);
      draw();
    });
    canvas.addEventListener('pointerup', e => {
      if (drag?.id !== e.pointerId) return;
      if (!drag.moved) { pick(e); pinned = true; }
      drag = null;
    });
    canvas.addEventListener('pointerleave', () => { pinned = false; });
    canvas.addEventListener('lostpointercapture', () => { drag = null; });
    canvas.addEventListener('keydown', e => {
      if (!['ArrowLeft','ArrowRight','ArrowUp','ArrowDown','+','=','-','Home'].includes(e.key)) return;
      e.preventDefault(); setPlaying(false);
      if (e.key === 'Home') return region(ohio);
      if (e.key.length === 1) return setZoom(zoom * (e.key === '-' ? 1 / 1.5 : 1.5));
      az += e.key === 'ArrowLeft' ? -.2 : e.key === 'ArrowRight' ? .2 : 0;
      tilt = clamp(tilt + (e.key === 'ArrowUp' ? .1 : e.key === 'ArrowDown' ? -.1 : 0), .36, 1.4);
      draw();
    });
    canvas.addEventListener('webglcontextlost', fail);
    canvas.tabIndex = 0;
    canvas.setAttribute('aria-label', 'Skyline. Arrow keys rotate and tilt. Plus and minus zoom. Home resets the view.');
    for (const [,,count,,,places] of D.hex)
      area.add(new Option(count + (count === 1 ? ' site · ' : ' sites · ') + (places ? places.split(' · ')[0] + ' area' : 'Unnamed area')));
    area.onchange = () => {
      setPlaying(false);
      choose(area.selectedIndex);
      if (ohio && !D.hex[selected][4]) region(false);
    };
    playBtn.onclick = () => setPlaying(!playing);
    matchMedia('(prefers-reduced-motion: reduce)').onchange = () => setPlaying(false);
    focus[1].disabled = !D.hex.some(h => h[4]);
    focus.forEach(b => b.onclick = () => { setPlaying(false); region(b.dataset.skyFocus === 'ohio'); });
    plus.onclick = () => { setPlaying(false); setZoom(zoom * 1.5); };
    minus.onclick = () => { setPlaying(false); setZoom(zoom / 1.5); };
    document.getElementById('sky-reset').onclick = () => { setPlaying(false); region(ohio); };
    choose(0);
    resize();
    // WebGL1 without instancing can draw borders alone. Only the columns use triangles.
    if (!renderer.info.render.triangles) {
      renderer.dispose();
      throw Error();
    }
    new IntersectionObserver(([entry]) => {
      onScreen = entry.isIntersecting;
      if (onScreen) { draw(); setPlaying(playing); }
      else cancelAnimationFrame(frame);
    }).observe(stage);
    new ResizeObserver(resize).observe(stage);
    clearTimeout(timer);
    const engaged = !open.hidden;
    open.hidden = true;
    preview.setAttribute('hidden', '');
    controls.forEach(el => el.hidden = false);
    minus.disabled = true;
    status.textContent = 'Select a column for details. Drag sideways to rotate.';
    if (engaged) {
      focus[0].focus({preventScroll: true});
      stage.parentElement.scrollIntoView({block: 'nearest'});
    }
  }
})();
"""
