#!/usr/bin/env python3
"""Build the Atlas map/graph hybrid: sites on a US map that morph into a network.

    python3 scripts/build_geo_graph.py                  # -> build/graph/map.html (rendered in the shared shell; scripts/build_pages.py)

Geography mode: every site with coordinates has an approximate position on an Albers USA
map (state outlines, PIC-18 counties highlighted), with optional "company network"
arcs linking each site to its parent's other sites. Network mode: the same dots fly
into a force-directed layout around the capability tags their organization carries
(see scripts/build_graph.py for the tag model), so the industry's structure and its
geography can be compared on one canvas.

Coordinates are reference data (AGENTS.md section 1): they place dots and are never
evidence. Only public fields are written (AGENTS.md section 6). Map geometry: us-atlas
counties-albers-10m (ISC licence, scripts/assets/us-atlas/). Libraries: d3 (projection,
zoom, quadtree), topojson-client, Graphology + ForceAtlas2 (network layout). Stdlib only.
"""
import argparse
import importlib.util
import json
from collections import defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
_spec = importlib.util.spec_from_file_location("build_graph", HERE / "build_graph.py")
bg = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(bg)

GEO = HERE / "assets" / "us-atlas" / "counties-albers-10m.json"
LIBS = ("d3/d3.min.js", "topojson-client/topojson-client.min.js", *bg.GRAPH_LIBS[:2])   # vendored; sigma is not used here
TAG_KINDS = {"proc", "mat", "mkt"}


def build_data():
    nodes, edges = bg.build_graph()
    idx = {n["id"]: i for i, n in enumerate(nodes)}
    sites = [s for s in bg.shards("sites") if s.get("operating_status") != "closed"]
    # org -> tag node indices (vocabulary + shared free-text tags), from the main graph
    org_tags = defaultdict(list)
    org_labels = defaultdict(dict)   # org node -> tag node -> SCHEMA 4.24 basis label of that link
    for i, j, t, label in edges:
        a, b = (i, j) if nodes[i]["k"] in ("org", "eco") else (j, i)
        if nodes[b]["k"] in TAG_KINDS and nodes[a]["k"] in ("org", "eco"):
            org_tags[a].append(b)
            if label:
                org_labels[a][b] = label
    orgs, org_pos, tags, tag_pos, out_sites = [], {}, [], {}, []

    details = []

    def org_ref(i):
        if i not in org_pos:
            n = nodes[i]
            org_pos[i] = len(orgs)
            orgs.append({k: n[k] for k in ("id", "l", "r", "c", "s", "w", "d", "m") if k in n})
        return org_pos[i]

    def tag_ref(i):
        if i not in tag_pos:
            n = nodes[i]
            tag_pos[i] = len(tags)
            tags.append({"id": n["id"], "l": n["l"], "k": n["k"], "x": n.get("x", 0)})
        return tag_pos[i]

    for s in sites:
        try:
            lat, lon = float(s["latitude"]), float(s["longitude"])
        except (TypeError, ValueError):
            continue
        oi = idx.get(s["org_id"])
        if oi is None:
            continue
        o = org_ref(oi)
        details.append([s["site_id"], s["operating_status"], s["geocode_precision"]])
        out_sites.append({"n": s["site_name"], "o": o, "c": s["city"], "s": s["state"], "y": s["county"],
                          "p": int(s["state"] == "OH" and s["county"] in bg.PIC12),
                          "la": round(lat, 4), "lo": round(lon, 4)})
    org_tag_list, org_tag_labels = {}, {}
    for i, o in org_pos.items():
        org_tag_list[o] = sorted({tag_ref(t) for t in org_tags.get(i, [])})
        labels = {tag_ref(t): label for t, label in org_labels[i].items()}
        if labels:
            org_tag_labels[o] = [labels.get(r, "") for r in org_tag_list[o]]
    for o, rec in enumerate(orgs):
        rec["t"] = org_tag_list.get(o, [])
        if o in org_tag_labels:
            rec["tl"] = org_tag_labels[o]   # aligned with t
    with_coords = 0
    for s in sites:
        try:
            float(s["latitude"]), float(s["longitude"])
            with_coords += 1
        except (TypeError, ValueError):
            pass
    return {"details": details, "status": bg.other_status(), "sites": out_sites, "orgs": orgs, "tags": tags, "held_sites": len(sites), "with_coords": with_coords}


SCRIPT = r"""window.atlasNetwork?.(async ({raw:D,rings:RING,pick:select,$}) => {
  __LABELS__
  const PIC12 = new Set(__REGION__);
  const cv = $("cv"), ctx = cv.getContext("2d"), S = D.sites, O = D.orgs, T = D.tags;
  if (!ctx || !window.d3 || !window.topojson || !window.graphologyLibrary) throw Error();
  const reduced = () => matchMedia("(prefers-reduced-motion: reduce)").matches;
  let view;
  const res = await fetch("us-counties.json",{integrity:"__GEOMETRY__",signal:AbortSignal.timeout(20000)});
  if (!res.ok) throw Error();
  const US = await res.json();
  let P = {};
  const readTheme = () => { const s = getComputedStyle(document.documentElement), g = (n) => s.getPropertyValue(n).trim();
    P = { land: g("--land"), border: g("--border"), p12: g("--p12"), p12line: g("--p12-line"), arc: g("--arc"), arcHi: g("--arc-hi"),
      accent: g("--accent"), fg: g("--fg"), muted: g("--muted"), panel: g("--panel"), line: g("--line"), bg: g("--bg"),
      ring: { "1": g("--r1"), "2": g("--r2"), "3": g("--r3"), "4": g("--r4"), "5": g("--r5"), "": g("--rx") },
      proc: g("--proc"), mat: g("--mat"), mkt: g("--mkt"), free: g("--free"),
      font: getComputedStyle(document.body).fontFamily }; };
  readTheme();

  // --- geography (us-atlas is pre-projected to a 975x610 Albers USA frame) -------------
  const W = 975, H = 610;
  const proj = d3.geoAlbersUsa().scale(1300).translate([487.5, 305]);
  const states = topojson.feature(US, US.objects.states).features;
  const ohioCounties = topojson.feature(US, US.objects.counties).features.filter((f) => String(f.id).startsWith("39"));
  const p12Counties = ohioCounties.filter((f) => PIC12.has(f.properties.name));
  const ohio = states.find((f) => f.properties.name === "Ohio");
  const statePaths = states.map((f) => new Path2D(d3.geoPath()(f)));
  const ohCountyPath = new Path2D(ohioCounties.map((f) => d3.geoPath()(f)).join(""));
  const p12Path = new Path2D(p12Counties.map((f) => d3.geoPath()(f)).join(""));

  const geo = new Float32Array(S.length * 2), net = new Float32Array(S.length * 2 + T.length * 2), cur = new Float32Array(S.length * 2);
  let placed = 0;
  S.forEach((s, i) => { const p = proj([s.lo, s.la]); s.ok = !!p; if (p) { geo[2 * i] = p[0]; geo[2 * i + 1] = p[1]; placed++; } });
  cur.set(geo);
  const sitesByOrg = new Map();
  S.forEach((s, i) => { if (!s.ok) return; if (!sitesByOrg.has(s.o)) sitesByOrg.set(s.o, []); sitesByOrg.get(s.o).push(i); });
  // anchor each company network on its headquarters-city site (falls back to the first site)
  for (const [o, list] of sitesByOrg) {
    const hq = list.findIndex((i) => S[i].c && O[o].c && S[i].c.toLowerCase() === O[o].c.toLowerCase() && S[i].s === O[o].s);
    if (hq > 0) list.unshift(...list.splice(hq, 1));
  }
  const state = {mode:"geo",t:0,arcs:false,hover:null,org:-1,netReady:false};
  const tagHits = [], choices = document.createElement("div");
  function clearHover() { state.hover = null; $("tip").hidden = true; }
  const color = i => P.ring[O[S[i].o].r] || P.ring[""];
  const visible = i => S[i].ok && view.sites.has(S[i].o) && (view.scope==="all" || S[i].p);
  const related = o => view.selected == null || (state.org>=0 ? o===state.org : O[o].t.includes(view.selected-O.length));
  let worker, timer, networkWidth = W, networkHeight = H;
  function computeNetwork() {
    const g = new graphology.Graph({type:"undirected"});
    S.forEach((s,i) => { if (visible(i)) g.addNode("s"+i,{x:geo[2*i],y:geo[2*i+1],size:1}); });
    S.forEach((s,i) => {
      if (!visible(i)) return;
      for (const t of O[s.o].t) { const k = "t" + t; if (!g.hasNode(k)) g.addNode(k, { x: W / 2 + Math.cos(t) * 200, y: H / 2 + Math.sin(t) * 200, size: 3 }); g.mergeEdge("s" + i, k); }
      const hub = view.sites.get(s.o).find(visible); if (hub !== i) g.mergeEdge("s" + i, "s" + hub);
    });
    const settings = Object.assign(graphologyLibrary.layoutForceAtlas2.inferSettings(g), { barnesHutOptimize: true, gravity: 0.5,
      strongGravityMode: true, scalingRatio: 12, outboundAttractionDistribution: false, slowDown: 3 });
    const finish = () => {
      let x0 = Infinity, x1 = -Infinity, y0 = Infinity, y1 = -Infinity;
      g.forEachNode((k, a) => { x0 = Math.min(x0, a.x); x1 = Math.max(x1, a.x); y0 = Math.min(y0, a.y); y1 = Math.max(y1, a.y); });
      const sc = Math.min((W - 80) / (x1 - x0 || 1), (H - 60) / (y1 - y0 || 1));
      networkWidth = (x1-x0)*sc + 34;
      networkHeight = (y1-y0)*sc + 34;
      const fx = (x) => 40 + (x - x0) * sc + ((W - 80) - (x1 - x0) * sc) / 2, fy = (y) => 30 + (y - y0) * sc + ((H - 60) - (y1 - y0) * sc) / 2;
      g.forEachNode((k, a) => {
        const n = +k.slice(1);
        if (k[0] === "s") { net[2 * n] = fx(a.x); net[2 * n + 1] = fy(a.y); }
        else { const o = 2 * S.length + 2 * n; net[o] = fx(a.x); net[o + 1] = fy(a.y); }
      });
      state.netReady = true;
      $("m-net").textContent="Network";
      if (state.mode === "net") setMode("net");
    };
    if (!g.size) { finish(); return; }
    try {
      worker = new graphologyLibrary.FA2Layout(g,{settings});
      worker.start();
      timer = setTimeout(() => { worker.stop(); worker.kill(); worker=null; finish(); }, g.order>2000 ? 2800 : 950);
    } catch { graphologyLibrary.layoutForceAtlas2.assign(g,{iterations:100,settings}); finish(); }
  }

  // --- canvas + zoom --------------------------------------------------------------------
  let dpr = 1, vw = 0, vh = 0, tf = d3.zoomIdentity, base = { k: 1, x: 0, y: 0 };
  function resize() {
    clearHover();
    dpr = window.devicePixelRatio || 1; vw = cv.clientWidth; vh = cv.clientHeight;   // the stage inside <main>, not the window
    if (vw < 10 || vh < 10) return;   // the list alone is showing
    cv.width = vw * dpr; cv.height = vh * dpr;
    const k = Math.min((vw-24)/W,(vh-24)/H);
    base = {k,x:(vw-W*k)/2,y:(vh-H*k)/2};
    draw();
  }
  const zoom = d3.zoom().scaleExtent([0.6,140]).on("zoom", e => { clearHover(); tf = e.transform; draw(); });
  const canvas = d3.select(cv).call(zoom);
  function fitNetwork() {
    const k = Math.min((vw-12)/networkWidth,(vh-12)/networkHeight)/base.k;
    return d3.zoomIdentity.translate((1-k)*vw/2,(1-k)*vh/2).scale(k);
  }
  function zoomTo(x0,y0,x1,y1,ms=350) {
    const k = Math.min(100,0.88*Math.min(vw/((x1-x0)*base.k),vh/((y1-y0)*base.k)));
    const t = d3.zoomIdentity.translate(vw/2-k*(base.x+(x0+x1)/2*base.k),vh/2-k*(base.y+(y0+y1)/2*base.k)).scale(k);
    canvas.interrupt();
    (reduced() || !ms ? canvas : canvas.transition().duration(ms)).call(zoom.transform,t);
  }
  function frame(feature,ms) {
    const [[x,y],[xx,yy]] = d3.geoPath().bounds(feature);
    zoomTo(x,y,xx,yy,ms);
  }
  const region = {type:"FeatureCollection",features:p12Counties};
  function fit(ms) {
    if (state.mode === "net" || !vw || !vh) return;
    const ids = view.focusSite != null ? [view.focusSite] : view.cityName ?
      S.map((s,i) => i).filter(i => visible(i) && [S[i].c,S[i].s].filter(Boolean).join(", ")===view.cityName) :
      state.org>=0 ? view.sites.get(state.org).filter(visible) : [];
    if (!ids.length) {
      if (view.scope==="p12") frame(region,ms);
      else zoomTo(0,0,W,H,ms);
      return;
    }
    const xs = ids.map(i => geo[2*i]), ys = ids.map(i => geo[2*i+1]);
    zoomTo(Math.min(...xs)-4,Math.min(...ys)-4,Math.max(...xs)+4,Math.max(...ys)+4,ms);
  }
  // --- draw ---------------------------------------------------------------------------
  const siteRadius = () => Math.max(1.6, Math.min(3.2, 1.6 + Math.log2(tf.k)));
  function draw() {
    if (!view || !vw || !vh) return;
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    ctx.fillStyle = P.bg; ctx.fillRect(0, 0, vw, vh);
    ctx.save();
    ctx.translate(base.x * tf.k + tf.x, base.y * tf.k + tf.y); ctx.scale(tf.k * base.k, tf.k * base.k);
    const px = 1 / (tf.k * base.k), mapA = 1 - state.t;
    if (mapA > 0.01) {
      ctx.globalAlpha = mapA;
      ctx.fillStyle = P.land; ctx.strokeStyle = P.border; ctx.lineWidth = px;
      for (const p of statePaths) { ctx.fill(p); ctx.stroke(p); }
      if (tf.k > 2.5) { ctx.lineWidth = 0.5 * px; ctx.stroke(ohCountyPath); }
      ctx.fillStyle = P.p12; ctx.fill(p12Path); ctx.strokeStyle = P.p12line; ctx.lineWidth = 1.2 * px; ctx.stroke(p12Path);
      ctx.globalAlpha = 1;
    }
    // links
    const sel = view.selected ?? -1;
    if (state.t < 0.5 && state.arcs) {
      ctx.lineWidth = 0.8 * px;
      for (const [o, list] of sitesByOrg) {
        if (list.length < 2) continue;
        const hi = sel >= 0 && related(o);
        if (sel >= 0 && !hi) continue;
        const h = list.find(visible);
        if (h == null) continue;
        ctx.strokeStyle = hi ? P.arcHi : P.arc; ctx.lineWidth = (hi ? 1.6 : 0.7) * px;
        ctx.beginPath();
        for (let m = 1; m < list.length; m++) {
          const i = list[m]; if (!visible(i) || i===h) continue;
          const x0 = cur[2 * h], y0 = cur[2 * h + 1], x1 = cur[2 * i], y1 = cur[2 * i + 1];
          const mx = (x0 + x1) / 2, my = (y0 + y1) / 2 - Math.hypot(x1 - x0, y1 - y0) * 0.18;
          ctx.moveTo(x0, y0); ctx.quadraticCurveTo(mx, my, x1, y1);
        }
        ctx.stroke();
      }
    }
    if (state.t > 0.02 && state.netReady) {
      ctx.globalAlpha = Math.min(1, state.t) * (sel >= 0 ? 0.9 : 0.5); ctx.lineWidth = 0.5 * px;
      ctx.strokeStyle = sel >= 0 ? P.arcHi : P.arc; ctx.beginPath();
      S.forEach((s, i) => { if (!visible(i) || !related(s.o)) return;
        for (const t of O[s.o].t) { const o = 2 * S.length + 2 * t; ctx.moveTo(cur[2 * i], cur[2 * i + 1]); ctx.lineTo(net[o], net[o + 1]); } });
      ctx.stroke(); ctx.globalAlpha = 1;
    }
    // sites
    const r = siteRadius() * px;
    for (let i = 0; i < S.length; i++) {
      if (!visible(i)) continue;
      const dim = !related(S[i].o);
      ctx.globalAlpha = dim ? 0.18 : 0.9; ctx.fillStyle = color(i);
      ctx.beginPath(); ctx.arc(cur[2 * i], cur[2 * i + 1], Math.max(0, dim ? r * 0.8 : r), 0, 6.2832); ctx.fill();
    }
    ctx.globalAlpha = 1;
    ctx.restore();
    const xAt = x => (x*base.k+base.x)*tf.k+tf.x, yAt = y => (y*base.k+base.y)*tf.k+tf.y;
    const label = labeler(ctx,vw,vh,P.fg,P.panel,P.font);
    tagHits.length = 0;
    if (state.t === 1 && state.netReady) {
      const tags = T.map((t,i) => i).filter(i => view.shown.has(i+O.length));
      const degree = i => view.near[O.length+i].length;
      const highlighted = n => state.org>=0 ? O[state.org].t.includes(n) : sel===n+O.length;
      tags.sort((a,b) => highlighted(a)-highlighted(b) || degree(b)-degree(a));
      const labels = [];
      for (const n of tags) {
        const t = T[n], offset = 2*(S.length+n), x=xAt(net[offset]), y=yAt(net[offset+1]);
        const hi = highlighted(n);
        const radius = 3+Math.sqrt(degree(n))*0.34;
        ctx.fillStyle = sel>=0 && !hi ? P.border : t.x ? P.free : P[t.k];
        ctx.beginPath(); ctx.arc(x,y,Math.max(0, radius),0,2*Math.PI); ctx.fill();
        tagHits.push({x,y,radius,tag:n});
        if ((hi || sel<0) && x>0 && x<vw && y>0 && y<vh) labels.push([t.l,x,y,radius,hi]);
      }
      let num = 0;
      for (const item of labels) if (label(...item) && ++num===18) break;
    }
    if (state.hover) {
      const {x,y,radius}=state.hover;
      ctx.strokeStyle=P.accent; ctx.lineWidth=2;
      ctx.beginPath(); ctx.arc(x,y,Math.max(0, radius+3),0,2*Math.PI); ctx.stroke();
    }
    if (state.org>=0 && state.t===0) {
      const ids = view.focusSite != null ? [view.focusSite] : view.sites.get(state.org);
      for (const i of ids) {
        if (!visible(i)) continue;
        const x = xAt(cur[2*i]), y = yAt(cur[2*i+1]);
        ctx.strokeStyle=P.accent; ctx.lineWidth=2;
        ctx.beginPath(); ctx.arc(x,y,Math.max(0, r/px+3),0,2*Math.PI); ctx.stroke();
        if (x>0 && x<vw && y>0 && y<vh) label(S[i].c || S[i].n,x,y,7,true);
      }
    }
    if (state.t===0) {
      const features = tf.k<3 ? states : tf.k<12 ? ohioCounties : p12Counties;
      for (const f of features) {
        const [cx,cy] = d3.geoPath().centroid(f), x=xAt(cx), y=yAt(cy);
        const text = f.properties.name;
        if (x>0 && x<vw && y>0 && y<vh) label(text,x,y,0,false,true);
      }
    }
  }

  let anim;
  function setMode(m) {
    clearHover(); choices.remove();
    state.mode = m;
    $("m-geo").setAttribute("aria-pressed",String(m==="geo"));
    $("m-net").setAttribute("aria-pressed",String(m==="net"));
    $("modeHint").textContent = m==="geo" ? "Colors show owner rings. Arcs join sites of the same owner." :
      "Lines connect sites to their owner’s tags. A tag may come from another site.";
    if (m==="net" && !state.netReady) {
      if (!worker) { $("m-net").textContent="Arranging…"; computeNetwork(); }
      return;
    }
    const from = state.t, to = m === "net" ? 1 : 0, t0 = performance.now();
    const dur = reduced() ? 0 : 450;
    cancelAnimationFrame(anim);
    const step = (now) => {
      const u = dur ? Math.min(1, (now - t0) / dur) : 1, e = u < .5 ? 4 * u * u * u : 1 - Math.pow(-2 * u + 2, 3) / 2;
      state.t = from + (to - from) * e;
      for (let i = 0; i < S.length; i++) { cur[2 * i] = geo[2 * i] + (net[2 * i] - geo[2 * i]) * state.t; cur[2 * i + 1] = geo[2 * i + 1] + (net[2 * i + 1] - geo[2 * i + 1]) * state.t; }
      clearHover(); draw();
      if (u < 1) anim = requestAnimationFrame(step);
    };
    if (dur) anim = requestAnimationFrame(step); else step(t0);
    if (m==="net" && vw && vh) {
      canvas.interrupt();
      (dur ? canvas.transition().duration(dur) : canvas).call(zoom.transform,fitNetwork());
    } else fit();
  }
  $("m-geo").onclick = () => setMode("geo");
  $("m-net").onclick = () => setMode("net");

  // --- hit testing ----------------------------------------------------------------------
  function pick(ev) {
    const rect = cv.getBoundingClientRect();
    // Drawing already uses CSS pixels. Rescaling by rounded clientHeight shifts nearby centers.
    const x = ev.clientX-rect.left, y = ev.clientY-rect.top;
    // Tags cover sites. Test the painted disks in reverse drawing order.
    const tag = tagHits.findLast(t => (t.x-x)**2+(t.y-y)**2 <= t.radius**2);
    if (tag) return tag;
    // A nearest-neighbor index loses ties at shared coordinates.
    let best = null;
    const radius = siteRadius();
    for (let i=0; i<S.length; i++) {
      const cx = (cur[2*i]*base.k+base.x)*tf.k+tf.x, cy = (cur[2*i+1]*base.k+base.y)*tf.k+tf.y;
      const d = (cx-x)**2+(cy-y)**2;
      if (d > 8**2 || !visible(i)) continue;
      if (!best || d<best.d) best = {x:cx,y:cy,radius,sites:[i],d};
      else if (best.x===cx && best.y===cy) best.sites.push(i);
    }
    if (best && best.sites.length>1) {
      // Focus breaks a tie at the same geographic point, never at a neighboring marker.
      if (state.t===0 && best.sites.includes(view.focusSite)) {
        best.sites = [view.focusSite];
        return best;
      }
      const matching = best.sites.filter(i => related(S[i].o));
      if (matching.length) best.sites = matching;
    }
    return best;
  }
  cv.addEventListener("pointermove", (ev) => {
    if (ev.pointerType==="touch") return;
    const hit = pick(ev), tip = $("tip");
    if (hit?.x !== state.hover?.x || hit?.y !== state.hover?.y) { state.hover = hit; draw(); }
    if (!hit) { tip.hidden = true; return; }
    if (hit.tag != null) tip.textContent = T[hit.tag].l;
    else if (hit.sites.length>1) tip.textContent = hit.sites.length+" sites at this point";
    else {
      const s = S[hit.sites[0]];
      tip.replaceChildren(document.createTextNode(s.n), Object.assign(document.createElement("small"), { textContent: `${O[s.o].l} · ${[s.c, s.s].filter(Boolean).join(", ")}` }));
    }
    const box = cv.getBoundingClientRect();   // the tooltip sits inside the stage, so its position is relative to the stage, not the window
    tip.hidden = false; tip.style.left = Math.min(ev.clientX - box.left + 14, vw - tip.offsetWidth) + "px"; tip.style.top = Math.min(ev.clientY - box.top + 14, vh - tip.offsetHeight) + "px";
  });
  cv.addEventListener("pointerleave", () => { clearHover(); draw(); });
  // Click rounds to whole pixels. Keep the release precision, but let D3 suppress drags.
  let release;
  cv.addEventListener("pointerup", ev => { release = ev; });
  cv.addEventListener("click", ev => {
    const hit = pick(release && Math.abs(release.clientX-ev.clientX)<1 && Math.abs(release.clientY-ev.clientY)<1 ? release : ev);
    release = null;
    if (!hit) return select(null);
    if (hit.tag != null) return select(O.length+hit.tag);
    const choose = i => {
      // Remember a network pick here too, so update doesn't treat it as a new Locate command.
      if (state.mode==="net") view.focusSite = i;
      select(S[i].o,i);
    };
    if (hit.sites.length===1) return choose(hit.sites[0]);
    choices.textContent = "Choose a site at this point";
    for (const i of hit.sites) {
      choices.append(Object.assign(document.createElement("button"), {className:"line",
        textContent: (S[i].n || O[S[i].o].l)+" · "+S[i].id, onclick:() => choose(i)}));
    }
    $("card").prepend(choices);
    choices.querySelector("button").focus();
  });

  $("arcs").onchange = e => { state.arcs = e.target.checked; draw(); };
  $("fit").onclick = () => {
    if (state.mode==="net") canvas.interrupt().call(zoom.transform,fitNetwork());
    else fit(0);
  };
  $("plus").onclick = () => canvas.interrupt().call(zoom.scaleBy,1.6);
  $("minus").onclick = () => canvas.interrupt().call(zoom.scaleBy,1/1.6);
  $("z-us").onclick = () => { setMode("geo"); zoomTo(0,0,W,H); };
  $("z-oh").onclick = () => { setMode("geo"); frame(ohio); };
  $("z-p12").onclick = () => { setMode("geo"); frame(region); };
  matchMedia("(prefers-color-scheme: dark)").addEventListener("change", () => { readTheme(); draw(); });
  new ResizeObserver(() => {
    resize();
    if (!vw || !vh) return;
    if (state.mode==="net") canvas.interrupt().call(zoom.transform,fitNetwork());
    else fit(0);
  }).observe(cv);
  for (const [r,text] of Object.entries(RING)) {
    if (!r && !O.some(o => !o.r)) continue;
    const item = document.createElement("span");
    item.append($("r"+(r||"x")).nextSibling.cloneNode(),text);
    $("legend").append(item);
  }
  function update(next) {
    const changed = view?.near !== next.near;
    const locate = (next.cityName && next.cityName !== view?.cityName) ||
      (next.focusSite != null && next.focusSite !== view?.focusSite);
    view = next;
    state.org = view.selected != null && view.selected<O.length ? view.selected : -1;
    choices.remove();
    if (changed) {
      clearTimeout(timer); worker?.kill(); worker=null;
      cancelAnimationFrame(anim); state.netReady=false; state.t=0; cur.set(geo);
      $("m-net").textContent="Network";
    }
    if (state.mode==="geo") $("modeHint").textContent = "Colors show owner rings. Arcs join sites of the same owner.";
    resize();
    if (locate) setMode("geo");
    else if (changed && state.mode==="net") setMode("net");
    else fit(0);
    draw();
  }
  return {update};
});
"""


def script_text(root="../"):
    return SCRIPT.replace("__REGION__", json.dumps(sorted(bg.PIC12))).replace("__LABELS__", bg.LABELS)


def data_text(data):
    data = dict(data, commit=bg.commit(), built=__import__("datetime").date.today().isoformat())
    return json.dumps(data, ensure_ascii=False, separators=(",", ":"))


def page(data, root="../"):
    facts = (f'<p>Across all states, {data["held_sites"]:,} site rows have a status other than closed. '
             f'{data["with_coords"]:,} have coordinates. Of these, {len(data["sites"]):,} belong to the '
             f'{len(data["orgs"]):,} mapped owners, with {len(data["tags"]):,} tags. '
             'Owners marked closed, acquired or merged are excluded. Coordinates are reference data, never evidence.</p>')
    regional = {s["o"] for s in data["sites"] if s["p"]}
    examples = sorted((data["orgs"][i] for i in regional), key=lambda n: (-len(n["t"]), n["l"]))[:4]
    return bg.network_page("Map + network", "geo",
                           "PIC-18 covers sites in 18 Northeast Ohio counties. Colors show the owner’s ring.",
                           facts, examples, root, LIBS, "map-network.js", "map-network")


def main():
    ap = argparse.ArgumentParser(description="Build the Atlas map + network page: graph/map.html with map-network.js, .json and us-counties.json beside it.")
    ap.add_argument("--out", default=str(bg.ROOT / "build" / "graph" / "map.html"))
    ap.add_argument("--root", default="../", help="path from the page to the site root; ../ when published as graph/map.html")
    a = ap.parse_args()
    data = build_data()
    out = Path(a.out)
    text = data_text(data)
    light = dict(data, sites=[{k:v for k,v in s.items() if k not in {"la", "lo", "y"}} for s in data["sites"]],
                 orgs=[{k:v for k,v in o.items() if k not in {"d", "w"}} for o in data["orgs"]])
    bg.write_network(out, page(data, a.root), "map-network", script_text(a.root), text, light, a.root, GEO.read_bytes())
    (out.parent / "us-counties.json").write_bytes(GEO.read_bytes())   # us-atlas, ISC licence (scripts/assets/us-atlas/)
    print(f"map: {len(data['sites'])} sites with coordinates (of {data['held_sites']} non-closed), "
          f"{len(data['orgs'])} orgs, {len(data['tags'])} tags -> {out} "
          f"({out.stat().st_size / 1e3:.0f} kB page, {(out.parent / 'map-network.json').stat().st_size / 1e6:.2f} MB data)")


if __name__ == "__main__":
    main()
