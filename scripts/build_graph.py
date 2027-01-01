#!/usr/bin/env python3
"""Build the Atlas graph explorer: an interactive, Obsidian-style network view.

    python3 scripts/build_graph.py                  # -> build/graph/index.html (published next to style.css one level up; scripts/build_pages.py)

Reads the canonical CSVs in data/ (read-only) and writes the graph and a searchable
text alternative, rendered inside the shared page shell of scripts/build_site.py (header,
menu, footer, style.css). build/ is gitignored; nothing generated here is
committed (AGENTS.md section 1). Rendering uses Sigma.js (WebGL) + Graphology
(ForceAtlas2 layout, Louvain communities), loaded from local assets.

Graph model
  nodes  organizations (non-tombstoned), ecosystem organizations, and capability
         tags (processes / materials / markets_served values, like Obsidian tags),
         plus event series.
  edges  org - tag     the org's own tags plus the union of its sites' tags
         eco - tag     an institution's polymer programs' specialty processes/materials
         org - org     parent_of (relationships.csv, generated from parent_org_id)
         org - assoc   member_of (association membership, public directory snapshots)
         event - org   event_participation.csv

Privacy (AGENTS.md section 6): only whitelisted public business fields are
written: name, kind, ring, HQ city/state/county, status, site count, website,
description_1line, and the public PIC membership flag. People records, notes,
sources, pic_relevance and every internal column are never written.
Stdlib only.
"""
import sys
import argparse
import csv
import glob
import html
import json
import subprocess
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import facts  # noqa: E402
import build_site  # noqa: E402  (the one page shell, tokens and style.css)
import value_basis  # noqa: E402  (SCHEMA 4.24: withheld values are not graph tags)

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
sys.path.insert(0, str(Path(__file__).resolve().parent))
from regions import PIC18  # noqa: E402  (AGENTS.md section 8; owner ruling 2026-11-03)
PIC12 = set(PIC18)  # the reporting region; the name is kept because the explorers' "p" flag and tests use it
TOMBSTONE = {"merged", "acquired", "closed"}
FREE_MIN = 3   # a free-text tag must be shared by this many organizations to appear
TAG_FIELDS = (("processes", "proc"), ("materials", "mat"), ("markets_served", "mkt"))
# Libraries are vendored (scripts/assets/vendor/, npm registry pins); the page loads them from <root>vendor/ on screens 720 px or wider.
GRAPH_LIBS = ("graphology/graphology.umd.min.js", "graphology-library/graphology-library.min.js", "sigma/sigma.min.js")


def read(path):
    with open(path, newline="", encoding="utf-8") as fh:
        return list(csv.DictReader(fh))


def shards(prefix):
    return [r for p in sorted(DATA.glob(f"{prefix}_*.csv")) for r in read(p)]


def vals(s):
    return [v.strip() for v in (s or "").split(";") if v.strip()]


def https(url):
    url = (url or "").strip()
    if not url or url == "none_found":
        return ""
    url = url if url.startswith(("http://", "https://")) else "https://" + url
    return "" if build_site.embeds_email(url) else url   # the site's one link policy: no email address in a published link


def vocab():
    v = json.loads((ROOT / "docs" / "schema" / "vocab.json").read_text(encoding="utf-8"))["vocabularies"]
    return {"proc": set(v["PROCESSES"]["values"]), "mat": set(v["MATERIALS"]["values"]),
            "mkt": set(v["MARKETS"]["values"])}


def public_description(text):
    """The one-line description, unless it refers to the private PIC CRM or carries build and review wording (the filter the ledes use)."""
    return "" if build_site.internal_wording(text) else text


def build_graph():
    facts.require_filled(DATA)
    VOC = vocab()  # tags come from the controlled vocabularies only; free text is skipped
    orgs = [r for r in shards("organizations") if r["status"] not in TOMBSTONE]
    eco = [r for r in read(DATA / "ecosystem.csv") if r["status"] not in TOMBSTONE]
    sites = [r for r in shards("sites") if r.get("operating_status") != "closed"]
    vb_rows = read(DATA / "value_basis.csv") if (DATA / "value_basis.csv").exists() else []
    basis = {(r["record_table"], r["record_id"], r["field"], r["value"]): r["basis"] for r in vb_rows}
    withheld = value_basis.withheld_keys(vb_rows)   # SCHEMA 4.24: a withheld value is not a graph tag
    value_basis.strip_withheld(orgs, "organizations", "org_id", withheld)
    value_basis.strip_withheld(sites, "sites", "site_id", withheld)
    rel = read(DATA / "relationships.csv")
    programs = read(DATA / "programs.csv")
    events = read(DATA / "events.csv")
    part = read(DATA / "event_participation.csv")

    nodes, index = [], {}

    def add(nid, **a):
        if nid in index:
            return index[nid]
        index[nid] = len(nodes)
        nodes.append({"id": nid, **a})
        return index[nid]

    sites_by_org = defaultdict(list)
    for s in sites:
        sites_by_org[s["org_id"]].append(s)

    for r in orgs:
        ss = sites_by_org.get(r["org_id"], [])
        oh = r["hq_state"] == "OH" or any(s["state"] == "OH" for s in ss)
        p12 = (r["hq_state"] == "OH" and r["hq_county"] in PIC12) or any(
            s["state"] == "OH" and s["county"] in PIC12 for s in ss)
        add(r["org_id"], k="org", l=r["legal_name"], r=r["ring_primary"] or "", c=r["hq_city"], s=r["hq_state"],
            n=len(ss), oh=int(oh), p=int(p12), m=int(r.get("pic_member") == "true"),
            w=https(r["website"]), d=public_description(r["description_1line"]))
    for r in eco:
        oh = r["state"] == "OH"
        add(r["org_id"], k="eco", g=r["ecosystem_subtype"] or "other", l=r["legal_name"], r="5", c=r["city"],
            s=r["state"], n=len(sites_by_org.get(r["org_id"], [])), oh=int(oh),
            p=int(oh and r["county"] in PIC12), m=int(r.get("pic_member") == "true"),
            w=https(r["website"]), d=public_description(r["description_1line"]))

    edges = set()

    def link(a, b, t, label=""):
        if a in index and b in index and a != b:
            i, j = sorted((index[a], index[b]))
            edges.add((i, j, t, label))   # label: the SCHEMA 4.24 basis of this record's value ("" when none applies)

    # capability tags: an org's own tags plus the union of its sites' tags.
    # Values are spelling-normalized (lowercase, spaces/hyphens -> "_"); a value in the
    # controlled vocabulary becomes a tag; anything else is a free-text tag (x=1), kept
    # only when at least FREE_MIN organizations share it.
    norm = lambda v: "_".join(v.lower().replace("-", " ").replace("/", " ").split())
    org_tags, org_labels, free_count = {}, {}, defaultdict(int)
    for r in orgs:
        for field, t in TAG_FIELDS:
            tags, best = set(), {}
            for table, rid, rec in [("organizations", r["org_id"], r)] + [("sites", s["site_id"], s) for s in sites_by_org.get(r["org_id"], [])]:
                for v in vals(rec.get(field)):
                    tags.add(norm(v))
                    b = basis.get((table, rid, field, v))
                    if value_basis.RANK.get(b, 0) > value_basis.RANK.get(best.get(norm(v)), 0):
                        best[norm(v)] = b   # a value several records hold shows its strongest basis
            tags.discard("")
            org_tags[(r["org_id"], t)] = tags
            org_labels[(r["org_id"], t)] = {v: value_basis.LABELS[b] for v, b in best.items()}
            for v in tags - VOC[t]:
                free_count[(t, v)] += 1
    for (oid, t), tags in org_tags.items():
        for v in tags:
            free = v not in VOC[t]
            if free and free_count[(t, v)] < FREE_MIN:
                continue
            add(f"{t}:{v}", k=t, l=build_site.vocab_label(v), **({"x": 1} if free else {}))
            link(oid, f"{t}:{v}", t + ("x" if free else ""), org_labels[(oid, t)].get(v, ""))
    # institutions -> tags they teach or research (program specialties)
    for p in programs:
        inst = p["institution_org_id"]
        for field, t in (("specialty_processes", "proc"), ("specialty_materials", "mat")):
            for v in set(vals(p.get(field))) & VOC[t]:
                add(f"{t}:{v}", k=t, l=build_site.vocab_label(v))
                link(inst, f"{t}:{v}", "prog")
    for e in rel:
        if e["relationship_type"] == "parent_of":
            link(e["from_org_id"], e["to_org_id"], "own")
        elif e["relationship_type"] == "member_of":
            link(e["from_org_id"], e["to_org_id"], "assoc")
    ev_names = {e["event_id"]: e["name"] for e in events}
    for p in part:
        if p["org_id"] in index and p["event_id"] in ev_names:
            add(p["event_id"], k="event", l=ev_names[p["event_id"]])
            link(p["event_id"], p["org_id"], "event")

    # tag / event nodes inherit geography from the orgs they touch (for scope filters)
    deg = defaultdict(int)
    for i, j, *_ in edges:
        deg[i] += 1
        deg[j] += 1
        for a, b in ((i, j), (j, i)):
            if nodes[a]["k"] in ("proc", "mat", "mkt", "event"):
                nodes[a]["oh"] = nodes[a].get("oh", 0) or nodes[b].get("oh", 0)
                nodes[a]["p"] = nodes[a].get("p", 0) or nodes[b].get("p", 0)
    return nodes, sorted(edges)


def commit():
    try:
        return subprocess.run(["git", "-C", str(ROOT), "rev-parse", "--short", "HEAD"],
                              capture_output=True, text=True, check=True).stdout.strip()
    except Exception:
        return "unknown"


# Both networks share the same reader and load the graphic once on request.
# Trade shows keeps its own summary and loader.
NETWORK_STYLE = r"""<style>
.network + .site-footer a{overflow-wrap:anywhere}
main.network{max-width:1480px;margin:auto;padding:20px 3vw;font-size:1rem;line-height:1.42;overflow-wrap:anywhere}
.network :is(h1,h2,h3,p,fieldset,details){margin:0}
.network h1{font-size:2rem;letter-spacing:-.03em}
.network .heading{display:flex;gap:8px;align-items:center;justify-content:space-between}
.network #graphic{color:var(--accent);border-color:var(--accent);white-space:nowrap}
.network #graphic[aria-pressed=false]{background:var(--accent);color:var(--accent-fg)}
.network #graphic[aria-pressed=true]{background:var(--panel);color:var(--accent)}
.network .stage,.network .stage canvas{touch-action:none}
.network .charttools{touch-action:pan-y}
.network #graphic[aria-busy=true]{cursor:progress}
.network h2{font-size:1.38rem;line-height:1.14}
.network h3,.network .eyebrow{font-weight:700;color:var(--muted);font-size:.9rem}
.network h3{margin-top:14px}
.network .tools,.network .row,.network .group,.network label{display:flex;align-items:center;gap:10px;flex-wrap:wrap}
.network .tools{justify-content:space-between;gap:12px 24px}
.network .query{flex:1;position:relative;min-width:240px;max-width:510px}
.network input[type=search]{max-width:none;border-color:var(--accent);min-height:46px}
.network button,.network summary,.network .group label{font-weight:700;min-height:44px}
.network .eyebrow{text-transform:none;letter-spacing:normal;line-height:1.4}
.network h1,.network h2{color:var(--deep);border:0;padding:0}
@media(prefers-color-scheme:dark){.network h1,.network h2{color:var(--fg)}}
.network summary{padding:10px 0;color:var(--accent)}
.network .group{gap:0;background:var(--panel-2);border-radius:6px;box-shadow:inset 0 0 0 1px var(--line)}
.network .group label{justify-content:center;cursor:pointer;position:relative;padding:0 16px;border-radius:5px}
.network .group input{position:absolute;opacity:0;width:1px;height:1px}
.network .group label:has(:checked),.network button[aria-pressed=true]{background:var(--accent);color:var(--accent-fg)}
.network .group label:has(:focus-visible),.network :focus-visible{outline:3px solid var(--accent);outline-offset:2px}
.network #sugg{position:absolute;z-index:5;top:100%;left:0;width:100%;max-height:min(45vh,25rem);overflow:auto;box-shadow:var(--shadow-md);background:var(--panel);border:1px solid var(--line);padding:4px}
.network .line{display:flex;align-items:center;justify-content:space-between;gap:10px;width:100%;text-align:left;border:0;border-bottom:1px solid var(--line);border-radius:0;color:var(--accent);background:none;padding:9px 4px;line-height:1.3}
.network .line:hover,.network .line:focus-visible{background:var(--panel-2)}
.network .line:focus-visible{outline-offset:-2px}
.network .line small{font-size:.86rem;font-weight:400;color:var(--muted);text-align:right;flex:none;max-width:44%;font-variant-numeric:tabular-nums}
.network .info{display:flex;justify-content:space-between;align-items:baseline;gap:12px;margin:10px 0}
.network #stat{font-variant-numeric:tabular-nums;font-weight:700}
.network .note,.network #legend,.network #keys,.network #modeHint{color:var(--muted);font-size:.92rem}
.network #filters{border-block:1px solid var(--line);padding:0 0 12px}
.network #filters label{min-height:40px;gap:6px}
.network input[type=checkbox]{width:20px;height:20px;accent-color:var(--accent)}
.network .board{display:grid;gap:24px;grid-template-columns:minmax(0,1fr) minmax(286px,26%);margin:8px 0}
.network .plot{position:relative;min-width:0;background:var(--panel);border:1px solid var(--line);border-radius:6px;overflow:hidden;isolation:isolate}
.network .plot,.network .list{height:clamp(420px,calc(100svh - 318px),860px)}
.network .list{overflow:auto;padding:4px 12px 8px 4px;min-width:0}
.network .list p{margin:8px 0}
.network .list h2{margin:4px 0 8px}
.network .list a{font-weight:700}
.network .list .close{float:right;min-width:44px;font-size:1.3rem;margin:0 0 4px 8px}
.network .stage{position:absolute;inset:0;width:100%;height:100%}
.network #tip{position:absolute;max-width:min(270px,100%);background:var(--panel);padding:8px;border:1px solid var(--line);pointer-events:none}
.network #tip small{display:block}
.network .charttools{display:flex;gap:4px;padding:8px;position:absolute;bottom:0;left:0;flex-wrap:wrap}
.network .charttools button{font-size:.9rem;min-width:44px}
.network .sw{flex:none;display:inline-block;width:11px;height:11px;border-radius:50%;margin-right:5px}
.network #legend,.network #keys{display:flex;flex-wrap:wrap;gap:4px 16px;margin-top:10px}
.network .viz-summary{display:block;padding:0;margin-top:10px;max-width:76ch}
.network .viz-summary p{margin-bottom:12px}
.network .viz-summary .row a{padding:10px 0}
.network .warn{padding:10px;background:var(--warn-bg);color:var(--warn-fg)}
.network .start{margin-block:16px;max-width:38rem}
.network .start button{color:var(--accent);border-color:var(--accent);margin:0 0 18px;width:100%}
.network .start h2{margin:4px 0 8px}
.network #q::placeholder{color:var(--muted);opacity:1}
.network .list a{display:inline-block;padding-block:6px}
.network .list .site-name{margin-bottom:0}
.network .list .site-info{margin:0}
.network .list .site-name,.network .list .site-info{line-height:1.3}
.network .list .site-info a{min-height:36px}
.network .info .row{margin-top:4px}
.network .info .row .row{margin-top:0}
.network:not(.drawn) .visual{display:none}
.network:not(.drawn) .board{display:block}
.network:not(.drawn) .list{height:auto;max-width:44rem}
@media(max-width:1050px){
.network .tools{gap:8px 16px}
.network .heading{width:100%}
.network h1{font-size:1.65rem}
.network .board{gap:12px}
.network .info{display:block}
}
@media(max-width:719.98px){
main.network{padding:16px}
.network .query,.network .group{flex:1 1 100%;max-width:none}
.network .group label{padding:0 6px;flex:1}
.network h1{font-size:1.5rem}
.network .plot{height:auto;overflow:visible;background:transparent;border:none}
.network .stage{position:relative;display:block;height:clamp(220px,40svh,390px);background:var(--panel);border-radius:6px;overflow:hidden}
.network .charttools{position:static;padding:6px 0 10px;justify-content:center}
.network .charttools button{padding:4px 7px}
.network .info .row{gap:6px}
.network .info button{padding:4px 10px;font-size:.93rem}
.network .info .visual{max-width:100%}
.network .board{display:block}
.network .list{height:auto;padding:4px 0;overflow:visible}
.network .line small{max-width:40%}
.network .info{font-size:.95rem}
.network .row{gap:4px 12px}
}
@media(min-width:720px) and (max-height:500px){
.network .plot,.network .list{height:75svh}
.network .charttools{padding:4px}
.network .charttools button{padding:5px 7px}
}
@media(max-width:400px){
.network #graphic{padding-inline:8px}
.network .info button{padding-inline:7px}
.network .charttools button{padding-inline:2px;font-size:.875rem}
.network .charttools{gap:3px}
}
</style>"""

GRAPH_FILTERS = """<div class="row">
  <label><input type="checkbox" id="L-proc" checked>Processes</label>
  <label><input type="checkbox" id="L-mat" checked>Materials</label>
  <label><input type="checkbox" id="L-mkt">Markets</label>
  <label><input type="checkbox" id="L-prog" checked>Programs</label>
  <label><input type="checkbox" id="L-own" checked>Ownership</label>
  <label><input type="checkbox" id="L-assoc" checked>Associations</label>
  <label><input type="checkbox" id="L-event">Events</label>
  <label><input type="checkbox" id="free" checked>Include free-text tags</label>
  <label><input type="checkbox" id="orph" checked>Hide unlinked organizations</label>
</div>
<div class="visual"><div class="row"><strong>Color by</strong>
<div class="group" role="radiogroup" aria-label="Color by">
<label><input type="radio" name="color" value="ring" checked>Ring</label>
<label><input type="radio" name="color" value="comm">Clusters</label>
<label><input type="radio" name="color" value="pic">Public PIC list</label>
</div></div></div>"""

MAP_FILTERS = """<div class="row" id="rings"></div>
<label class="visual"><input type="checkbox" id="arcs">Connect sites of one owner on the map</label>"""


def network_page(title, active, description, facts, examples, root, libs, boot, name):
    geo = active == "geo"
    search = "Company, city or tag" if geo else "Company, institution or tag"
    stage = ('<canvas id="cv" class="stage" role="img" aria-label="Sites by location or owner tags"></canvas><div id="tip" hidden></div>'
             if geo else '<div id="stage" class="stage" role="img" aria-label="Organizations and their connections"></div>')
    buttons = ('<button id="m-geo" aria-pressed="true">Geography</button><button id="m-net" aria-pressed="false">Network</button>'
               if geo else '<button id="relayout">Re-run layout</button>')
    controls = ('<button id="fit">Fit</button><button id="z-us" aria-label="US · United States">US</button><button id="z-oh">Ohio</button><button id="z-p12">PIC-18</button>'
                if geo else '<button id="fit">Fit view</button>')
    scope = "" if geo else '<label><input type="radio" id="sc-oh" name="scope" value="oh">Ohio</label>'
    key = "".join(f'<li><span class="sw" style="background:var(--r{r})"></span>Ring {r} · {html.escape(n)}</li>'
                  for r, n in build_site.RINGS.items())
    links = "".join(f'<a class="line" href="{root}orgs/{n["id"]}.html">{html.escape(n["l"])}</a>' for n in examples)
    body = f"""<div class="tools">
<div class="heading"><h1>{title}</h1>
<button hidden id="graphic" aria-pressed="false" aria-controls="plot">Show {"map" if geo else "graph"}</button></div>
<div class="query" hidden>
  <input id="q" type="search" placeholder="{search}" autocomplete="off" aria-label="{search}" aria-controls="sugg">
  <div id="sugg" hidden></div>
</div>
<div class="group" role="radiogroup" aria-label="Scope" id="scope" hidden>
  <label><input type="radio" name="scope" id="sc-p12" value="p12" checked>PIC-18</label>{scope}
  <label><input type="radio" name="scope" id="sc-all" value="all">National</label>
</div>
</div>
<p id="notice" role="status"></p>
<div id="reader" hidden>
  <div class="info"><div><div id="stat" role="status"></div>
  <div class="note">{"All tiers, including unknown status. Closed sites excluded. Approximate locations." if geo else "All tiers, including unknown status. Tags can come from any site of an organization."}</div></div>
  <div class="row"><button id="toggle">{"Ring filters" if geo else "Link filters"}</button>
  <div class="visual"><div class="row">{buttons}</div></div></div></div>
  <div id="filters" hidden>{MAP_FILTERS if geo else GRAPH_FILTERS}</div>
  <div class="board">
    <div class="plot visual" id="plot">{stage}<div class="charttools"><button id="plus" aria-label="Zoom in">+</button><button id="minus" aria-label="Zoom out">−</button>{controls}</div></div>
    <section class="list" id="card" aria-label="Connections"></section>
  </div>
  <div class="visual"><div id="legend"></div><p id="modeHint"></p></div>
</div>
<div id="start" class="start"><h2>Selected PIC-18 profiles</h2>{links}</div>
<section class="viz-summary">
<details><summary>Scope, counts and ring colors</summary>
<p>{description}</p>{facts}
<p>Tags describe records across an organization. Check the profile for evidence at a specific site.
The PIC mark shows only public listings. A missing mark does not rule out membership.</p>
<ul class="vlegend">{key}</ul></details>
<div class="row"><a href="{root}directory.html">Find companies in the 18 PIC counties</a>
<a href="{root}search.html">Search all states</a><a href="{root}map.html">Street map</a>
<a href="{root}counties/index.html">Counties</a></div>
</section>"""
    return explorer_page(title, active, description, body, root, libs, boot,
                         '<meta name="referrer" content="no-referrer">' + NETWORK_STYLE,
                         "network", loader=f"{name}-reader.js")


def write_network(out, page_html, name, script, data, light, root, geometry=None):
    """Bind the renderer to the matching data, including order-sensitive edge and site indexes."""
    import base64
    import gzip
    import hashlib

    def integrity(blob):
        return "sha256-" + base64.b64encode(hashlib.sha256(blob).digest()).decode()

    # Static hosts need not compress JSON. Keep even a national phone lookup small.
    text = gzip.compress(json.dumps(light, ensure_ascii=False, separators=(",", ":")).encode(), mtime=0)
    reader = (READER.replace("__ORGBASE__", org_base(root)).replace("__RING_NAMES__", ring_names())
              .replace("__NAME__", name).replace("__FULL__", integrity(data.encode()))
              .replace("__LIGHT__", integrity(text)))
    out.parent.mkdir(parents=True, exist_ok=True)
    out.with_name(name + "-reader.js").write_text(reader, encoding="utf-8")
    out.with_name(name + "-list.bin").write_bytes(text)
    if geometry:
        script = script.replace("__GEOMETRY__", integrity(geometry))
    write_explorer(out, page_html, name + ".js", script, name + ".json", data)


READER = r"""(() => {
  "use strict";
  const $ = id => document.getElementById(id);
  function el(tag, props, ...children) {
    const e = Object.assign(document.createElement(tag), props);
    e.append(...children);
    return e;
  }
  const name = "__NAME__", geo = name === "map-network", rings = __RING_NAMES__;
  const kinds = {proc:"Process", mat:"Material", mkt:"Market", event:"Event series"};
  const links = {own:"Ownership", assoc:"Association membership", prog:"Program specialty", event:"Event participation"};
  const graphic = $("graphic"), card = $("card"), q = $("q"), box = $("sugg");
  const count = n => n.toLocaleString("en-US");
  const note = text => el("p", {className:"note", textContent:text});
  const line = (label, info, onclick) => el("button", {className:"line", onclick},
    el("span", {textContent:label}), el("small", {textContent:info}));
  const profile = id => "__ORGBASE__" + encodeURIComponent(id) + ".html";
  const city = s => [s.c,s.s].filter(Boolean).join(", ");
  const kind = n => kinds[n.k] ? kinds[n.k] + (n.x ? " · free text" : "") : rings[n.r] || "Organization";
  const normalize = s => s.toLowerCase().replace(/[_-]+/g," ").replace(/\s+/g," ").trim();
  const main = $("main");
  let raw, nodes, edges, index, cities, selected = null, chart, create, busy, full = false;
  let shown, near, sites, scope, cityName, focusSite, selectedColor = "ring";
  function notice(text, warning = false) {
    $("notice").textContent = text;
    $("notice").className = warning ? "warn" : "";
  }
  // A phone starts with the list even in landscape. Once chosen, the
  // graphic stays mounted through orientation changes and list visits.
  let open = false, scripts;
  function display(active) {
    open = active;
    main.classList.toggle("drawn",active);
    graphic.setAttribute("aria-pressed",String(active));
    graphic.textContent = (active ? "Hide " : "Show ") + (geo ? "map" : "graph");
  }
  const graphicError = "The graphic is unavailable. Search and the connection list still work.";
  function graphicsFailure() {
    display(false);
    notice(graphicError, true);
  }
  function draw() {
    if (!open) return;
    if (!shown.size) { display(false); return; }
    try {
      chart.update({shown, near, sites, scope, selected, cityName, focusSite, color:selectedColor});
    } catch { graphicsFailure(); }
  }
  window.atlasNetwork = init => { create = init; };
  function script(src) {
    return new Promise((resolve,reject) => {
      const tag = el("script",{src,async:false,onload:resolve,onerror:reject});
      document.head.append(tag);
    });
  }
  async function toggleGraphic(event) {
    if (open) { display(false); return; }
    if (graphic.hasAttribute("aria-busy")) return;
    graphic.setAttribute("aria-busy","true");
    graphic.textContent = "Loading…";
    try {
      await load(true);
      if (!full || !shown.size) { display(false); return; }
      if (!chart) {
        scripts ??= Promise.all([...main.dataset.libs.split(" "),main.dataset.boot].map(script));
        await Promise.race([scripts,new Promise((_,reject) => setTimeout(reject,20000))])
          .catch(error => { scripts = null; throw error; });
        chart = await create({raw,nodes,rings,pick,$});
      }
      if ($("notice").textContent === graphicError) notice("");
      display(true);
      draw();
      if (event && open && matchMedia("(pointer:coarse)").matches) {
        $("plot").scrollIntoView({block:"nearest"});
      }
    } catch { graphicsFailure(); }
    finally { graphic.removeAttribute("aria-busy"); }
  }
  graphic.hidden = false;
  graphic.onclick = toggleGraphic;
  const inScope = n => scope === "all" || (scope === "oh" ? n.oh : n.p);
  const edgeOn = t => $("L-" + t.replace(/x$/, "")).checked && (!t.endsWith("x") || $("free").checked);
  const enabled = s => $("r" + (nodes[s.o].r || "x")).checked;
  function filter() {
    scope = $("sc-all").checked ? "all" : $("sc-p12").checked ? "p12" : "oh";
    const area = {all:"National", p12:"PIC-18", oh:"Ohio"}[scope];
    near = nodes.map(() => []);
    shown = new Set();
    sites = new Map();
    let total = 0;
    function connect(i,j,type,basis) {
      near[i].push({j,type,basis}); near[j].push({j:i,type,basis});
      shown.add(i); shown.add(j); total++;
    }
    if (geo) {
      let rows = 0;
      raw.sites.forEach((s,i) => {
        if (!inScope(s) || !enabled(s)) return;
        if (!sites.has(s.o)) sites.set(s.o,[]);
        sites.get(s.o).push(i); rows++;
      });
      for (const i of sites.keys()) {
        shown.add(i);
        nodes[i].t.forEach((t,k) => connect(i,raw.orgs.length+t,raw.tags[t].k,nodes[i].tl?.[k]));
      }
      $("stat").textContent = area+" · "+count(rows)+" site rows · "+count(sites.size)+" owners · "+count(total)+" owner–tag links";
    } else {
      for (const [i,j,t,b] of edges) if (edgeOn(t) && inScope(nodes[i]) && inScope(nodes[j])) connect(i,j,t,b);
      if (!$("orph").checked) nodes.forEach((n,i) => { if (!kinds[n.k] && inScope(n)) shown.add(i); });
      const num = k => [...shown].filter(i => nodes[i].k === k).length;
      const orgs = num("org"), eco = num("eco"), events = num("event");
      $("stat").textContent = area+" · "+count(orgs)+" organizations · "+eco+" institutions & groups · "+
        (shown.size-orgs-eco-events)+" tags"+(events ? " · "+events+" event series" : "")+" · "+count(total)+" links";
    }
  }
  function setAddress(id) {
    const url = new URL(location.href);
    url.hash = id ? encodeURIComponent(id) : "";
    if (url.href !== location.href) history.pushState(null,"",url);
  }
  function reveal(i) {
    const n = nodes[i];
    if (!inScope(n)) $("sc-all").checked = true;
    if (geo && !shown.has(i)) {
      if (n.t) $("r"+(n.r || "x")).checked = true;
      else nodes.slice(0,raw.orgs.length).forEach(o => {
        if (o.t.includes(i-raw.orgs.length)) $("r"+(o.r || "x")).checked = true;
      });
    } else if (!geo && !shown.has(i)) {
      if (!kinds[n.k]) $("orph").checked = false;
      else {
        $("L-"+n.k).checked = true;
        if (n.x) $("free").checked = true;
        if (edges.some(([a,b,t]) => t==="prog" && (a===i || b===i))) $("L-prog").checked = true;
      }
    }
    if (!shown.has(i)) filter();
  }
  function pick(i, site = null, push = true, focus = true) {
    box.hidden = true; cityName = null; focusSite = site;
    if (i != null) reveal(i);
    selected = i;
    q.value = nodes[i]?.l || "";
    if (push) setAddress(nodes[i]?.id);
    render(focus);
  }
  function fromHash(focus = false) {
    let id;
    try { id = decodeURIComponent(location.hash.slice(1)); } catch { id = "?"; }
    if (id === "main") id = "";
    const i = index.get(id);
    pick(i ?? null, null, false, focus && i != null);
    if (id && i == null) {
      notice(geo ? "No plotted owner or tag matches this link." : "This record is outside the industry graph.", true);
      if (/^ORG-\d{6}$/.test(id) && geo) $("notice").append(" ",el("a",{href:"index.html#"+id,textContent:"Check the industry graph"}));
    }
  }
  function render(focus = false) {
    notice("");
    graphic.disabled = !shown.size;
    card.replaceChildren();
    card.scrollTop = 0;
    const title = text => card.append(el("h2",{tabIndex:-1,textContent:text}));
    const close = () => { pick(null,null,true,false); q.focus(); };
    const heading = text => card.append(el("h3",{textContent:text}));
    if (selected != null || cityName) {
      card.append(el("button",{className:"close",ariaLabel:"Close details",textContent:"×",onclick:close}));
    }
    if (cityName) {
      title(cityName);
      const rows = cities.get(cityName).filter(i => sites.get(raw.sites[i].o)?.includes(i));
      heading("Sites · "+rows.length);
      for (const i of rows) {
        const s = raw.sites[i];
        card.append(line(s.n || nodes[s.o].l,s.status.replaceAll("_"," "),() => pick(s.o,i)));
      }
    } else if (selected == null) {
      const tags = [...shown].filter(i => kinds[nodes[i].k] && nodes[i].k !== "event")
        .sort((a,b) => near[b].length-near[a].length || nodes[a].l.localeCompare(nodes[b].l));
      title(tags.length ? "Connected tags" : "Records in view");
      if (tags.length) card.append(note(geo ? "Owners per tag, across their sites" : "Organizations and institutions per tag"));
      if (!shown.size) card.append(note("No records match these filters. Change the filters or scope."));
      for (const i of tags.length ? tags : shown)
        card.append(line(nodes[i].l, tags.length ? kinds[nodes[i].k]+" · "+count(near[i].length) : nodes[i].id, () => pick(i)));
    } else {
      const n = nodes[selected];
      card.append(el("div",{className:"eyebrow",textContent:kind(n)}));
      title(n.l);
      if (!kinds[n.k]) {
        const url = profile(n.id);
        card.append(el("a",{href:url,textContent:"Open Atlas profile →",ariaLabel:"Open "+n.l+" in the Atlas"}));
        card.append(note([n.id,city(n),n.g?.replaceAll("_"," "),raw.status[n.id]?.replaceAll("_"," ")].filter(Boolean).join(" · ")));
        if (n.m) card.append(el("strong",{textContent:"On the public PIC member list"}));
        if (n.n != null) card.append(note(count(n.n)+" nonclosed site rows across all states"));
        if (n.d || n.w) {
          const more = el("details",{},el("summary",{textContent:"About this organization"}));
          if (n.d) more.append(el("p",{textContent:n.d}));
          if (n.w) more.append(el("a",{href:n.w,target:"_blank",rel:"noopener noreferrer",textContent:n.w}));
          card.append(more);
        }
        if (geo) {
          const rows = sites.get(selected) || [];
          const all = raw.sites.filter(s => s.o===selected).length;
          heading("Sites in view · "+rows.length+(all>rows.length ? " of "+all+" nationally" : ""));
          for (const i of rows) {
            const s = raw.sites[i];
            const info = s.status.replaceAll("_"," ")+" · "+s.precision.replaceAll("_"," ");
            const label = [s.n,city(s)].filter(Boolean).join(" · ");
            const site = el("p",{className:"site-name"},el("strong",{textContent:label}));
            if (i === focusSite) site.prepend("Selected site · ");
            const zoom = el("button",{className:"visual line",textContent:"Locate "+(city(s)||s.id),onclick:() => {
              if (focusSite === i) $("m-geo").click();
              pick(selected,i);
            }});
            zoom.ariaLabel = zoom.textContent+" · "+s.id;
            card.append(site,el("p",{className:"site-info note"},info," · ",
              el("a",{href:url+"#"+s.id,textContent:s.id+" →"})),zoom);
          }
          card.append(el("p",{},el("a",{href:"index.html#"+n.id,textContent:"Industry graph →"})));
        }
      } else if (["proc","mat"].includes(n.k)) {
        card.append(el("a",{href:"../experts.html?q="+encodeURIComponent(n.l),textContent:"Research and programs →"}));
      } else if (n.k === "event") {
        card.append(el("a",{href:"events.html#"+n.id,textContent:"Trade show →"}));
      }
      const neighbors = near[selected];
      heading("Connections in view · "+count(neighbors.length));
      if (!neighbors.length) card.append(note("No links in this view. Try other filters or a wider scope."));
      else {
        card.append(note("Tags may come from other sites. Each process or market shows its strongest available basis."));
        neighbors.sort((a,b) => a.type.localeCompare(b.type) || nodes[a.j].l.localeCompare(nodes[b.j].l));
        for (const {j,type,basis} of neighbors) {
          const other = nodes[j], tag = kinds[n.k] ? n : other;
          const label = links[type] || (kinds[tag.k] + (tag.x ? " · free text" : ""));
          card.append(line(other.l, [label,basis].filter(Boolean).join(" · "),() => pick(j)));
        }
      }
    }
    draw();
    if (focus) card.querySelector("h2").focus();
  }
  function change() {
    filter();
    if (focusSite != null && !sites.get(selected)?.includes(focusSite)) focusSite = null;
    if (cityName || selected != null && !shown.has(selected)) pick(null,null,true,false);
    else render();
  }
  function chooseCity(key) {
    box.hidden = true;
    const rows = cities.get(key);
    if (!rows.some(i => inScope(raw.sites[i]))) $("sc-all").checked = true;
    for (const i of rows) $("r"+(nodes[raw.sites[i].o].r || "x")).checked = true;
    filter(); cityName = key; selected = focusSite = null;
    q.value = key; setAddress(null); render(true);
  }
  function search() {
    const term = normalize(q.value);
    box.hidden = true; box.replaceChildren();
    if (!term) return;
    const results = [];
    nodes.forEach((n,i) => {
      const label = normalize(n.l);
      if (!label.includes(term) && !normalize(n.id).includes(term)) return;
      const rank = label === term || normalize(n.id) === term ? 0 : label.startsWith(term) ? 1 : 2;
      const info = kinds[n.k] || [city(n),n.id].filter(Boolean).join(" · ");
      results.push({rank,label:n.l,info:info+(inScope(n) ? "" : " · National"),open:() => pick(i)});
    });
    for (const key of cities.keys()) if (normalize(key).startsWith(term))
      results.push({rank:normalize(key.split(",")[0]) === term ? 0 : 1,label:key,info:"City",open:() => chooseCity(key)});
    results.sort((a,b) => a.rank-b.rank || a.label.length-b.label.length || a.label.localeCompare(b.label));
    for (const r of results.slice(0,20)) box.append(line(r.label,r.info,r.open));
    if (!results.length) box.append(note("No network matches. Try another name or Atlas ID."));
    if (results.length>20) box.append(note("First 20 of "+count(results.length)+". Type more to narrow the list."));
    box.hidden = false;
  }
  async function load(graphics = false) {
    if (busy) { await busy; if (!graphics) return; }
    if (full || (raw && !graphics)) return;
    const upgrade = !!raw;
    notice("Loading connections…");
    busy = (async () => {
      try {
        const res = await fetch(name+(graphics ? ".json" : "-list.bin"),
          {integrity:graphics ? "__FULL__" : "__LIGHT__",signal:AbortSignal.timeout(20000)});
        if (!res.ok) throw Error();
        raw = graphics ? await res.json() : await new Response(res.body.pipeThrough(new DecompressionStream("gzip"))).json();
        nodes = geo ? raw.orgs.concat(raw.tags) : raw.nodes;
        if (geo) {
          raw.sites.forEach((s,i) => {
            [s.id,s.status,s.precision] = raw.details[i];
            if (s.p) nodes[s.o].p = 1;
          });
          for (const o of raw.orgs) if (o.p) for (const t of o.t) raw.tags[t].p = 1;
        }
        edges = raw.edges;
        cities = new Map();
        if (geo) raw.sites.forEach((s,i) => {
          if (!s.c) return;
          const key = city(s);
          if (!cities.has(key)) cities.set(key,[]);
          cities.get(key).push(i);
        });
        index = new Map(nodes.map((n,i) => [n.id,i]));
        full = graphics;
        $("scope").hidden = $("reader").hidden = false;
        $("start").hidden = true;
        notice("");
        filter();
        const query = q.value;
        if (upgrade && (cityName || selected != null)) render();
        else fromHash();
        if (query && q === document.activeElement) { q.value = query; search(); }
      } catch {
        if (upgrade) { graphicsFailure(); return; }
        notice("Could not load the network data. Reload to retry or open a profile below.",true);
        $("start").hidden = false;
        $("reader").hidden = $("scope").hidden = true;
        raw = null; full = false;
      } finally { busy = null; }
    })();
    await busy;
  }
  if (geo) for (const r of ["1","2","3","4","5",""]) {
    $("rings").append(el("label",{},el("input",{type:"checkbox",checked:true,id:"r"+(r||"x")}),
      el("span",{className:"sw",style:"background:var(--r"+(r||"x")+")"}),rings[r]));
  }
  $("toggle").setAttribute("aria-controls","filters");
  $("toggle").setAttribute("aria-expanded","false");
  $("toggle").onclick = () => {
    $("filters").hidden = !$("filters").hidden;
    $("toggle").setAttribute("aria-expanded",String(!$("filters").hidden));
  };
  for (const field of main.querySelectorAll("input:not([type=search])")) field.onchange = () => {
    if (field.name === "color") { selectedColor = field.value; draw(); }
    else change();
  };
  q.parentElement.hidden = false;
  q.oninput = async () => { if (!raw) await load(); if (raw) search(); };
  q.onfocus = () => q.select();
  // Safari may blur the input without focusing a tapped suggestion.
  box.onmousedown = e => e.preventDefault();
  main.addEventListener("focusin",e => { if (!q.parentElement.contains(e.target)) box.hidden = true; });
  document.addEventListener("pointerdown",e => { if (!q.parentElement.contains(e.target)) box.hidden = true; });
  q.parentElement.onkeydown = async e => {
    if (e.key === "Escape") { box.hidden = true; q.focus(); return; }
    if (e.target === q && e.key === "Enter") {
      if (busy) await busy;
      if (!box.hidden) box.querySelector("button")?.click();
    }
    if (box.hidden) return;
    if (e.key === "ArrowDown" || e.key === "ArrowUp") {
      e.preventDefault();
      const items = [q,...box.querySelectorAll("button")];
      items[(items.indexOf(e.target)+(e.key==="ArrowDown"?1:-1)+items.length)%items.length].focus();
    }
  };
  addEventListener("hashchange",() => { if (location.hash !== "#main") raw ? fromHash(true) : load(); });
  if (matchMedia("(min-width:720px) and (min-height:501px) and (pointer:fine)").matches) toggleGraphic();
  else if (location.hash && location.hash !== "#main") load();
  const browse = el("button",{textContent:"Browse connections",onclick:async () => {
    await load(); if (raw) card.querySelector("h2").focus();
  }});
  $("start").prepend(browse);
})();
"""


def other_status():
    return {r["org_id"]: r["status"] for r in shards("organizations") + read(DATA / "ecosystem.csv")
            if r["status"] not in TOMBSTONE | {"active"}}


# Both canvases place labels in screen pixels, trying either side of a
# point before dropping a label that would collide or cross the frame.
LABELS = r"""
  function labeler(ctx, width, height, ink, paper, font) {
    const boxes = [];
    return (text, x, y, radius, priority = false, centered = false) => {
      const size = priority ? 16 : 14;
      ctx.font = "700 "+size+"px "+font;
      const w = ctx.measureText(text).width+10, h = size+6;
      const positions = centered ? [[x-w/2,y]] : [[x+radius+3,y],[x-radius-3-w,y]];
      if (priority) positions.push([x-w/2,y-radius-5-h/2]);
      for (const [left,mid] of positions) {
        const top = mid-h/2;
        if (left<1 || left+w>width-1 || top<1 || top+h>height-1 || (width>=360 && top+h>height-58 && left<320)) continue;
        if (boxes.some(b => left<b.x+b.w+6 && left+w+6>b.x && top<b.y+b.h+4 && top+h+4>b.y)) continue;
        boxes.push({x:left,y:top,w,h});
        ctx.fillStyle = paper; ctx.fillRect(left,top,w,h);
        ctx.textBaseline = "middle"; ctx.fillStyle = ink; ctx.fillText(text,left+5,mid);
        return true;
      }
      return false;
    };
  }
"""

SCRIPT = r"""window.atlasNetwork?.(({raw, nodes:NODES, rings:RING_NAMES, pick, $}) => {
  if (!window.Sigma || !window.graphologyLibrary || !document.createElement("canvas").getContext("webgl")) throw Error();
  const lib = window.graphologyLibrary;
  __LABELS__
  const css = () => { const s = getComputedStyle(document.documentElement); const g = (n) => s.getPropertyValue(n).trim();
    return { ring: { "1": g("--r1"), "2": g("--r2"), "3": g("--r3"), "4": g("--r4"), "5": g("--r5"), "": g("--rx") },
      proc: g("--proc"), mat: g("--mat"), mkt: g("--mkt"), event: g("--event"), free: g("--free"), edge: g("--edge"), edgeHi: g("--edge-hi"),
      dim: g("--dim"), label: g("--label"), accent: g("--accent"), muted: g("--muted"), panel: g("--panel"), line: g("--line") }; };
  let P = css();

  const state = {color:"ring", hovered:null, selected:null, neigh:new Set()};
  let G, renderer, fa2, settleTimer, comm = {}, commColors = [];
  function build({shown,near}) {
    const g = new graphology.Graph({type:"undirected"});
    for (const i of shown) {
      const n = NODES[i], d = near[i].length;
      const isTag = n.k === "proc" || n.k === "mat" || n.k === "mkt" || n.k === "event";
      const size = isTag ? 3 + Math.sqrt(d) * 1.15 : 2.2 + Math.sqrt(n.n || 0) * 0.9 + (n.k === "eco" ? 1.4 : 0);
      const a = (i * 2.399963) % (2 * Math.PI), rad = isTag ? 40 + (i % 23) * 3 : 90 + (i % 211);
      g.addNode(String(i), { x: Math.cos(a) * rad, y: Math.sin(a) * rad, size: Math.min(size, isTag ? 15 : 12), label: n.l, idx: i, tag: isTag });
    }
    for (const i of shown) for (const {j,type} of near[i]) if (i<j && !g.hasEdge(i,j))
      g.addEdge(i,j,{size:type==="own" || type==="assoc" ? 1.1 : 0.45});
    return g;
  }

  function baseColor(i) {
    const n = NODES[i];
    if (n.x) return P.free;
    if (n.k === "proc" || n.k === "mat" || n.k === "mkt" || n.k === "event") return P[n.k];
    if (state.color === "comm") return commColors[comm[i] % commColors.length] || P.ring[""];
    if (state.color === "pic") return n.m ? P.accent : P.dim;
    return P.ring[n.k === "eco" ? "5" : (n.r || "")] || P.ring[""];
  }

  // Sigma's WebGL colour parser needs hex/rgb, not CSS4 hsl()
  function hex(h, s, l) {
    const f = (n) => { const k = (n + h / 30) % 12, a = s * Math.min(l, 1 - l);
      return Math.round(255 * (l - a * Math.max(-1, Math.min(k - 3, 9 - k, 1)))).toString(16).padStart(2, "0"); };
    return `#${f(0)}${f(8)}${f(4)}`;
  }
  function computeCommunities() {
    comm = {};
    try {
      const parts = lib.communitiesLouvain(G, { resolution: 1 });
      const sizes = {};
      for (const k in parts) sizes[parts[k]] = (sizes[parts[k]] || 0) + 1;
      const order = Object.keys(sizes).sort((a, b) => sizes[b] - sizes[a]);
      const rank = {}; order.forEach((c, r) => rank[c] = r);
      for (const k in parts) comm[G.getNodeAttribute(k, "idx")] = rank[parts[k]];
      const dark = matchMedia("(prefers-color-scheme: dark)").matches && document.documentElement.dataset.theme !== "light"
        || document.documentElement.dataset.theme === "dark";
      commColors = order.map((_, r) => hex((r * 137.508 + 205) % 360, dark ? 0.70 : 0.62, dark ? 0.66 : 0.42));
    } catch (e) { commColors = []; }
  }

  function legend() {
    const L = $("legend");
    let items = [];
    if (state.color === "ring") items = ["1", "2", "3", "4", "5"].map((r) => [P.ring[r], RING_NAMES[r]]);
    else if (state.color === "pic") items = [[P.accent, "On the public PIC member list"]];   // the public member list only; absence is never stated (AGENTS 5.1)
    else items = [[commColors[0] || P.muted, "Colour = cluster found by Louvain community detection"]];
    if ($("L-proc").checked || $("L-prog").checked) items.push([P.proc, "Process tag"]);
    if ($("L-mat").checked || $("L-prog").checked) items.push([P.mat, "Material tag"]);
    if ($("L-mkt").checked) items.push([P.mkt, "Market tag"]);
    if ($("L-event").checked) items.push([P.event, "Event series"]);
    if ($("free").checked) items.push([P.free, "Free-text tag"]);
    L.replaceChildren(...items.map(([c, t]) => { const d = document.createElement("div"); const s = document.createElement("span");
      s.className = "sw"; s.style.background = c; d.append(s, document.createTextNode(t)); return d; }));
  }

  function fa2Settings() {
    const s = lib.layoutForceAtlas2.inferSettings(G);
    return Object.assign(s, { barnesHutOptimize: G.order > 800, barnesHutTheta: 0.6, gravity: 0.35, strongGravityMode: true,
      scalingRatio: 14, outboundAttractionDistribution: true, linLogMode: false, adjustSizes: false, slowDown: 4 });
  }
  function startLayout(ms) {
    if (fa2) { fa2.kill(); fa2 = null; }
    clearTimeout(settleTimer);
    const settings = fa2Settings();
    const reduced = matchMedia("(prefers-reduced-motion: reduce)").matches;
    const Worker = lib.FA2Layout;
    if (Worker && !reduced) {
      try {
        fa2 = new Worker(G, { settings });
        fa2.start();
        settleTimer = setTimeout(() => { if (fa2) { fa2.stop(); } }, ms);
        return;
      } catch (e) { fa2 = null; }
    }
    lib.layoutForceAtlas2.assign(G, { iterations: 220, settings });
  }

  const stage = $("stage");
  const motion = () => matchMedia("(prefers-reduced-motion: reduce), (pointer:coarse)").matches ? 0 : 260;
  const camera = () => renderer.getCamera();
  const move = pos => motion() ? camera().animate(pos,{duration:motion()}) : camera().setState(pos);
  function init(view) {
    if (fa2) { fa2.kill(); fa2 = null; }
    if (renderer) renderer.kill();
    G = build(view);
    state.hovered = null;
    if (G.size) lib.layoutForceAtlas2.assign(G, {iterations:G.order>2000 ? 55 : 125,settings:fa2Settings()});
    computeCommunities();
    renderer = new Sigma(G, stage, {
      allowInvalidContainer:true, renderLabels:false, renderEdgeLabels:false, defaultEdgeColor:P.edge, zIndex:true,
      nodeReducer, edgeReducer, minCameraRatio:0.03, maxCameraRatio:6, hoverRenderer:()=>{}, hideEdgesOnMove:true
    });
    renderer.on("enterNode", ({node}) => setHover(node));
    renderer.on("leaveNode", () => setHover(null));
    renderer.on("clickNode", ({node}) => pick(+node));
    renderer.on("clickStage", () => pick(null));
    const ctx = renderer.getCanvases().labels.getContext("2d");
    const keys = G.nodes().sort((a,b) => G.degree(b)-G.degree(a));
    renderer.on("afterRender", () => {
      const {clientWidth:w,clientHeight:h} = stage;
      ctx.clearRect(0,0,w,h);
      const label = labeler(ctx,w,h,P.label,P.panel,getComputedStyle(document.body).fontFamily);
      const f = focusKey(), max = Math.max(6,Math.floor(w*h/26000));
      let drawn = 0;
      for (const key of f ? [f,...state.neigh] : keys) {
        if (drawn>=max) break;
        const d = renderer.getNodeDisplayData(key), {x,y} = renderer.framedGraphToViewport(d);
        if (x<0 || y<0 || x>w || y>h) continue;
        const size = renderer.scaleSize(d.size);
        if (f===key) {
          ctx.strokeStyle=P.accent; ctx.lineWidth=2; ctx.beginPath(); ctx.arc(x,y,size+3,0,Math.PI*2); ctx.stroke();
        }
        if (label(NODES[key].l,x,y,size+2,f===key)) drawn++;
      }
    });
  }
  function setHover(node) {
    state.hovered = node;
    state.neigh = node ? new Set(G.neighbors(node)) : (state.selected != null && G.hasNode(String(state.selected)) ? new Set(G.neighbors(String(state.selected))) : new Set());
    renderer.refresh({ skipIndexation: true });
  }

  function focusKey() { return state.hovered ?? (state.selected != null && G.hasNode(String(state.selected)) ? String(state.selected) : null); }

  function nodeReducer(key, a) {
    const r = { ...a, color: baseColor(a.idx) };
    const f = focusKey();
    if (f) {
      if (key === f) { r.size += 3; r.zIndex = 2; }
      else if (state.neigh.has(key)) r.zIndex = 1;
      else { r.color = P.dim; r.zIndex = 0; }
    }
    return r;
  }
  function edgeReducer(key, a) {
    const f = focusKey();
    const r = { ...a, color: P.edge };
    if (f) {
      const [s, t] = G.extremities(key);
      if (s === f || t === f) { r.color = P.edgeHi; r.size = (a.size || 0.6) + 0.6; r.zIndex = 1; }
      else r.hidden = true;
    }
    return r;
  }

  $("relayout").onclick = () => { if (G.size) startLayout(3500); };
  $("plus").onclick = () => move({ratio:camera().ratio/1.6});
  $("minus").onclick = () => move({ratio:camera().ratio*1.6});
  $("fit").onclick = () => move({x:0.5,y:0.5,ratio:1,angle:0});
  matchMedia("(prefers-color-scheme: dark)").addEventListener("change", () => {
    P=css(); computeCommunities(); legend(); renderer.refresh();
  });
  let previous;
  return {update(view) {
    const reset = previous?.near !== view.near;
    state.selected = view.selected; state.color = view.color;
    if (reset) init(view);
    else renderer.resize();
    legend(); setHover(null);
    if (view.selected != null && (reset || view.selected !== previous?.selected)) {
      const d = renderer.getNodeDisplayData(String(view.selected));
      if (d) move({x:d.x,y:d.y,ratio:0.8});
    } else if (view.selected == null && previous?.selected != null) $("fit").click();
    previous = view;
  }};
});
"""


def shell_ctx():
    """The footer's context for pages built from the CSVs rather than from the database."""
    today = __import__("datetime").date.today().isoformat()
    return build_site.Ctx(None, None, build_site.git_info(ROOT), build_site.DEFAULT_REPO, today, None)


def org_base(root):
    """Where the Atlas organization pages live relative to an explorer page (root: path from the page to the site root)."""
    return root + "orgs/"


def ring_names():
    """JSON for the script: the site's one list of ring names, so the graph and the tables never disagree."""
    names = {r: f"Ring {r} \u00b7 {n}" for r, n in build_site.RINGS.items()}
    names[""] = "Ring not set"
    return json.dumps(names, ensure_ascii=False)


def summary(title, lede, facts, root):
    """What a phone gets instead of the canvas (explorer.js loads nothing below 720 px): the same page as text, with the way
    to the company list and the ring colours."""
    legend = "".join(f'<li><span class="sw" style="background:var(--r{r})"></span>Ring {r} \u00b7 {html.escape(n)}</li>'
                     for r, n in build_site.RINGS.items())
    return (f'<section class="viz-summary" aria-labelledby="vs-title"><h1 id="vs-title">{html.escape(title)}</h1>'
            f'<p class="lede">{lede}</p>{facts}'
            f'<p class="hint">The picture needs a screen 720 px wide or more. Find companies lists the companies in the 18 PIC counties, with street '
            f'addresses; Search finds any organization in the Atlas, in any state.</p>'
            f'<div class="btns"><a class="btn primary" href="{root}directory.html">Find companies</a> '
            f'<a class="btn" href="{root}search.html">Search all states</a> <a class="btn" href="{root}map.html">Street map</a> '
            f'<a class="btn" href="{root}counties/index.html">Counties</a></div>'
            f'<h2>Ring colours</h2><ul class="vlegend">{legend}</ul></section>')


def explorer_page(title, active, description, body, root, libs, boot, head_extra="", main_class="viz", loader=None):
    """Use the default explorer loader unless a page provides its own."""
    attrs = f' data-libs="{" ".join(root + "vendor/" + lib for lib in libs)}" data-boot="{boot}"'
    loader = loader or root + "explorer.js"
    return build_site.page(shell_ctx(), title, body, root, active, description, head_extra,
                           f'<script src="{loader}" defer></script>', main_class, attrs)


def write_explorer(out, html_text, boot, script_text, data_name, data_text):
    """The page, its script and its data, side by side (the data is fetched on screens 720 px or wider, never on a phone)."""
    out = Path(out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(html_text, encoding="utf-8")
    (out.parent / boot).write_text(script_text, encoding="utf-8")
    (out.parent / data_name).write_text(data_text, encoding="utf-8")


def data_text(nodes, edges):
    data = {"nodes": nodes, "status": other_status(), "edges": [[i, j, t, *([lbl] if lbl else [])] for i, j, t, lbl in edges], "commit": commit(),
            "built": __import__("datetime").date.today().isoformat()}
    return json.dumps(data, ensure_ascii=False, separators=(",", ":"))


def script_text(root="../"):
    return SCRIPT.replace("__LABELS__", LABELS)


def page(nodes, edges, root="../"):
    kinds = defaultdict(int)
    for n in nodes:
        kinds[n["k"]] += 1
    facts = (f'<p><strong>{kinds["org"]:,}</strong> organization rows, <strong>{kinds["eco"]:,}</strong> ecosystem organization rows, '
             f'<strong>{kinds["proc"] + kinds["mat"] + kinds["mkt"]:,}</strong> capability tags (processes, materials, markets) and '
             f'<strong>{kinds["event"]:,}</strong> event series, joined by <strong>{len(edges):,}</strong> links. '
             f'Filter: organizations that are not closed, acquired or merged; all states, all verification tiers.</p>')
    examples = sorted((n for n in nodes if n.get("p") and n["k"] == "org"),
                      key=lambda n: (-n["n"], n["l"]))[:4]
    return network_page("Industry graph", "graph",
                        "PIC-18 includes organizations with a headquarters or nonclosed site in the region and institutions based here.",
                        facts, examples, root, GRAPH_LIBS, "graph.js", "graph")


def main():
    ap = argparse.ArgumentParser(description="Build the Atlas graph explorer: graph/index.html with graph.js and graph.json beside it.")
    ap.add_argument("--out", default=str(ROOT / "build" / "graph" / "index.html"))
    ap.add_argument("--root", default="../", help="path from the page to the site root (style.css, brand/, orgs/); ../ when published as graph/index.html")
    a = ap.parse_args()
    nodes, edges = build_graph()
    out = Path(a.out)
    data = data_text(nodes, edges)
    light = json.loads(data)
    for n in light["nodes"]:
        n.pop("d", None)
        n.pop("w", None)
    write_network(out, page(nodes, edges, a.root), "graph", script_text(a.root), data, light, a.root)
    kinds = defaultdict(int)
    for n in nodes:
        kinds[n["k"]] += 1
    print(f"graph: {len(nodes)} nodes ({', '.join(f'{k} {v}' for k, v in sorted(kinds.items()))}), {len(edges)} edges -> {out}")
    print(f"size: {out.stat().st_size / 1e3:.0f} kB page, {(out.parent / 'graph.json').stat().st_size / 1e6:.2f} MB data")


if __name__ == "__main__":
    main()
