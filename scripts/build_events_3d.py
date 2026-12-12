#!/usr/bin/env python3
"""Build the trade-show directory, complete static roster and on-demand 3D presentation.

The organization/edition/role observation is the unit in the directory. Only the
network collapses observations onto a single edge per series and organization.
"""
import argparse
import base64
import datetime
import hashlib
import re
import html
import importlib.util
import json
from collections import defaultdict
from pathlib import Path
from urllib.parse import unquote, urlsplit

HERE = Path(__file__).resolve().parent
_spec = importlib.util.spec_from_file_location("build_graph", HERE / "build_graph.py")
bg = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(bg)
plural = bg.build_site.plural

LIBS = ("3d-force-graph/3d-force-graph.min.js",)   # vendored, three.js included
ROLE_RANK = {"organizer": 6, "sponsor": 5, "speaker": 4, "exhibitor": 3, "host": 2, "attendee": 1}


def public_url(value):
    """Use the cited HTTPS location only. A description of an app is not a URL."""
    if not value or not value.startswith("https://") or re.search(r'[\\\s<>"\x7f]', value):
        return ""
    try:
        url = urlsplit(value)
        if url.port not in (443, None) or not re.fullmatch(
                r"(?:[A-Za-z0-9][A-Za-z0-9-]*[.])+[A-Za-z]{2,}(?::443)?", url.netloc):
            return ""
    except ValueError:
        return ""
    decoded = unquote(unquote(value))
    if (not bg.build_site.public_url(value) or re.search(r"[\x00-\x1f@\\]|[?&](?:token|key|email|password|signature)=", decoded, re.I)
            or re.search(r"%(?![a-f0-9]{2})", value, re.I)):
        return ""
    return value


def public_text(value):
    if not value or re.search(r"@|\b(?:CRM|staging|PERSON-[0-9]+)\b|\d{3}[-. ]\d{3}[-. ]\d{4}|[<>]", value, re.I):
        return ""
    return value.strip()


def listing(row):
    for key, prefix in (("participation_id", "EVP"), ("org_id", "ORG"), ("event_id", "EVT")):
        if not re.fullmatch(prefix + r"-[0-9]{6}", row[key]):
            raise ValueError(f"Invalid {key}")
    if row["role"] not in ROLE_RANK or not re.fullmatch(r"[0-9]{4}", row["edition_year"]):
        raise ValueError("Invalid role or edition")
    date = row["evidence_date"]
    if datetime.date.fromisoformat(date).isoformat() != date:
        raise ValueError("Invalid evidence date")
    # No role detail, free-form sources, staging notes or contact fields.
    return dict(id=row["participation_id"], event=row["event_id"], org=row["org_id"], role=row["role"],
                year=row["edition_year"], edition=public_text(row.get("edition_name")), date=date,
                place=", ".join(filter(None, (public_text(row.get("edition_city")), public_text(row.get("edition_state"))))),
                url=public_url(row.get("evidence_source_url")),
                insecure=(row.get("evidence_source_url") or "").startswith("http://"))


def build_data():
    nodes, _ = bg.build_graph()
    idx = {n["id"]: n for n in nodes if n["k"] in ("org", "eco")}
    events = {e["event_id"]: e for e in bg.read(bg.DATA / "events.csv")}
    best, years, listings = {}, defaultdict(set), {}
    for p in bg.read(bg.DATA / "event_participation.csv"):
        if p["event_id"] not in events or p["org_id"] not in idx:
            continue
        item = listing(p)
        if item["id"] in listings:
            raise ValueError("Duplicate listing ID")
        listings[item["id"]] = item
        key = (p["event_id"], p["org_id"])
        if ROLE_RANK.get(p["role"], 0) > ROLE_RANK.get(best.get(key, ""), 0):
            best[key] = p["role"]
        if p["edition_year"]:
            years[p["event_id"]].add(p["edition_year"])
    out_nodes, links, seen_org = [], [], set()
    used_events = sorted({e for e, _ in best})
    for eid in used_events:
        e = events[eid]
        out_nodes.append({"id": eid, "k": "event", "l": e["name"], "org": e["organizer_name"],
                          "city": ", ".join(x for x in (e.get("home_city"), e.get("home_state")) if x),
                          "fmt": e.get("event_format", ""), "cad": e.get("cadence", ""),
                          "url": public_url(e.get("event_url")), "yrs": sorted(years[eid])})
    for (eid, oid), role in sorted(best.items()):
        if oid not in seen_org:
            n = idx[oid]
            seen_org.add(oid)
            out_nodes.append({"id": oid, "k": n["k"], "l": n["l"], "r": n.get("r", ""), "c": n.get("c", ""),
                              "s": n.get("s", ""), "oh": n.get("oh", 0), "p": n.get("p", 0), "w": n.get("w", "")})
        links.append({"source": eid, "target": oid, "role": role})
    return {"nodes": out_nodes, "links": links, "listings": list(listings.values())}


esc = html.escape


def source_link(item):
    url = item["url"]
    name = f'{item["year"]} {item["role"]} listing'
    if not url:
        reason = "HTTP only" if item["insecure"] else "No public link"
        return f'<span class="unlinked">{reason}</span>'
    host = urlsplit(url).hostname.removeprefix("www.")
    label = "MapYourShow" if host.endswith(".mapyourshow.com") else host
    if host.endswith((".amazonaws.com", ".usrfiles.com", ".cdn-website.com")):
        label = name.title()
    return (f'<a href="{esc(url)}" rel="noreferrer" title="{name} · {esc(host)}" '
            f'aria-label="{esc(label)} · {name}">{esc(label)} ↗</a>')


def group_listings(data):
    nodes = {n["id"]: n for n in data["nodes"]}
    groups = defaultdict(list)
    for row in data["listings"]:
        groups[row["event"]].append(row)
    order = sorted(groups, key=lambda k: (-len({p["org"] for p in groups[k]}), nodes[k]["l"]))
    return nodes, groups, order


def roster_page(data, root="../"):
    """This same script-free directory supplies the rows for the interactive page."""
    nodes, groups, order = group_listings(data)
    sections = []
    for eid in order:
        event = nodes[eid]
        name = esc(event["l"])
        url = event["url"]
        website = f'<a href="{esc(url)}" rel="noreferrer">Event website ↗</a>' if url else ""
        rows = []
        for item in sorted(groups[eid], key=lambda p: (-int(p["year"]), nodes[p["org"]]["l"].casefold(), p["role"])):
            org = nodes[item["org"]]
            pid, oid, year, role = item["id"], item["org"], item["year"], item["role"]
            place = esc(item["place"])
            edition = esc(item["edition"])
            extra = f' <small>{edition}</small>' if edition and edition != name else ""
            date = item["date"]
            rows.append(
                f'<li id="{pid}" data-org="{oid}" data-role="{role}" data-year="{year}" data-pic="{int(bool(org.get("p")))}">'
                f'<div class="firm"><a href="{esc(bg.org_base(root))}{oid}.html">{esc(org["l"])}</a></div>'
                f'<div class="edition"><b>{year}</b> {place}{extra}</div>'
                f'<span class="role">{role.title()}</span>'
                f'<div class="citation">{source_link(item)}<small>As of <time>{date}</time></small></div>'
                f'<a class="permalink" href="#{pid}" aria-label="Link to listing {pid}" title="{pid}">#</a></li>')
        sections.append(
            f'<section class="show" id="{eid}"><div class="show-title">'
            f'<h2><a href="#{eid}">{name}</a></h2>{website}</div>'
            '<div class="fields" aria-hidden="true"><span>Organization</span><span>Edition</span>'
            '<span>Listed role</span><span>Source</span></div>'
            f'<ul>{"".join(rows)}</ul></section>')
    body = ('<a href="events.html">← Search trade shows</a><h1>All trade show listings</h1>'
            '<p>One listing per recorded role and edition. Listing dates refer to the source. '
            'A roster can change before the event and does not confirm attendance.</p>'
            + "".join(sections))
    return bg.build_site.page(bg.shell_ctx(), "Trade show listings", body, root, "shows",
                              head_extra=style(), main_class="wrap shows")


def integrity(text):
    return "sha256-" + base64.b64encode(hashlib.sha256(text.encode()).digest()).decode()


def style():
    return '<meta name="referrer" content="no-referrer"><style>\n' + CSS + '</style>'


def graph_text(data):
    return json.dumps({k: data[k] for k in ("nodes", "links")}, ensure_ascii=False, separators=(",", ":"))


def page(data, root="../", roster=None):
    nodes, groups, order = group_listings(data)
    years = sorted({p["year"] for p in data["listings"]}, reverse=True)
    roles = sorted({p["role"] for p in data["listings"]})
    years_html = "".join(f"<option>{y}</option>" for y in years)
    roles_html = "".join(f'<option value="{r}">{r.title()}</option>' for r in roles)
    series = "".join(f'<option value="{k}">{esc(nodes[k]["l"])}</option>' for k in sorted(order, key=lambda k: nodes[k]["l"]))
    n = len(nodes) - len(order)
    dates = f' · {years[-1]}–{years[0]}' if years else ""
    body = f"""
<div class="wrap shows">
  <div class="opening">
    <div><p class="kicker">Event directory{dates}</p><h1>Trade shows</h1></div>
    <div id="launch" hidden>
      <button id="network" type="button"><svg width="24" height="24" viewBox="0 0 24 24" aria-hidden="true">
        <path d="M5 7L13 12L19 4M13 12L8 20M13 12L20 17" fill="none" stroke="currentColor" stroke-width="1.5"/>
        <g fill="currentColor"><circle cx="5" cy="7" r="3"/><circle cx="19" cy="4" r="2.5"/><circle cx="8" cy="20" r="2.5"/>
        <circle cx="20" cy="17" r="2"/><circle cx="13" cy="12" r="3"/></g></svg>3D network</button>
      <button type="button" id="first" aria-label="Next show" title="Next show in the 3D tour">›</button>
    </div>
  </div>
  <p class="intro">Published listings can change. They don’t confirm attendance.</p>
  <div id="fallback">
    <p>{len(order)} event series · {plural(n, "organization row")} · {len(data["listings"]):,} listings</p>
    <a href="events-list.html">Browse the complete list without JavaScript →</a>
    <p id="problem" role="alert"></p><button type="button" id="retry" hidden>Retry</button>
  </div>
  <div id="explore" hidden>
    <form id="filters" role="search">
      <label class="query">Event or organization<input id="q" type="search" placeholder="Try NPE or Sherwin-Williams" autocomplete="off"></label>
      <label>Edition<select id="year"><option value="">All years</option>{years_html}</select></label>
      <label>Role<select id="role"><option value="">All roles</option>{roles_html}</select></label>
      <label class="region"><input id="pic" type="checkbox">PIC-18 only</label>
      <button type="button" id="clear">Clear filters</button>
    </form>
    <div id="results" tabindex="-1">
      <div class="totals"><strong role="status" id="count"></strong><span id="range"></span></div>
      <div class="layout">
        <div class="series-panel">
          <div class="rail-label">Event series <span>Organizations</span></div>
          <div id="series" role="group" aria-label="Filter by event series"></div>
        </div>
        <div class="listing-area">
          <label class="compact">Event series<select id="series-select"><option value="">All series</option>{series}</select></label>
          <div id="scope"></div>
          <div id="list"></div>
          <div id="paging"><button type="button" id="back">← Previous</button><span id="page"></span><button type="button" id="forward">Next →</button></div>
        </div>
      </div>
    </div>
  </div>
  <div class="viz-summary">
    <p>Each listing covers one organization, edition and role. “As of” gives the source or retrieval date. Links may expire.</p>
    <p>PIC-18 uses the Atlas footprint in the 18 PIC counties. <a href="{root}directory.html">Find companies</a> ·
       <a href="{root}search.html">Search all states</a> · <a href="events-list.html">Full static list</a></p>
    <details><summary>Network colors</summary><ul class="vlegend">{"".join(f'<li><span class="sw" style="background:var(--r{r})"></span> Ring {r} · {esc(n)}</li>' for r, n in bg.build_site.RINGS.items())}</ul></details>
  </div>
</div>
<dialog id="tour" class="viz dark" aria-label="Trade shows in 3D">
  <div class="controls">
    <button id="leave" class="btn">← Listings</button>
    <button class="btn primary" id="play" disabled>Present</button>
    <button class="btn" id="prev" disabled aria-label="Previous show">‹</button>
    <button class="btn" id="next" disabled aria-label="Next show">›</button>
    <button class="btn" id="p12" disabled aria-pressed="false">PIC-18 spotlight</button>
    <button class="btn" id="reset" disabled>Overview</button>
    <button class="btn" id="full" hidden>Fullscreen</button>
  </div>
  <div class="scene">
    <div id="stage" role="img" aria-label="Network of event series and listed organizations"></div>
    <div class="tour-title"><b>Trade shows in 3D</b><div id="stat"></div><div id="legend"></div></div>
    <p id="notice" role="status">Opening the network…</p>
  </div>
  <section id="caption" hidden aria-live="polite"></section>
</dialog>"""
    js = script_text(root)
    attrs = (f' data-libs="{root}vendor/{LIBS[0]}" data-boot="trade-shows.js"'
             f' data-roster="{integrity(roster or roster_page(data, root))}" data-graph="{integrity(graph_text(data))}"')
    return bg.build_site.page(bg.shell_ctx(), "Trade shows in 3D", body, root, "shows",
                              "Search trade show listings by organization, edition and role. Explore the network in 3D.",
                              style(), f'<script defer src="trade-shows.js" integrity="{integrity(js)}"></script>', "events", attrs)


def script_text(root="../"):
    return SCRIPT.replace("__ORGBASE__", bg.org_base(root))


SCRIPT = r"""(() => {
  "use strict";
  const $ = id => document.getElementById(id);
  const esc = s => String(s ?? "").replace(/[&<>"']/g, c => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
  const fold = s => s.normalize("NFKD").replace(/[\u0300-\u036f]/g, "").toLowerCase().replace(/[^\p{L}\p{N}]+/gu, " ").trim();
  const meta = $("main").dataset;
  const size = 25;
  let series, listings, scope, page, pages;
  const filters = ["q", "year", "role"];
  const count = (n, word) => n.toLocaleString("en-US") + " " + word + (n === 1 ? "" : "s");

  async function read(path, integrity) {
    const r = await fetch(path, {integrity});
    if (!r.ok) throw Error("Unavailable");
    return r.text();
  }
  async function load() {
    $("retry").hidden = true;
    try {
      // Use the same rows as the static directory, including its links and dates.
      const text = await read("events-list.html", meta.roster);
      const doc = new DOMParser().parseFromString(text, "text/html");
      series = new Map();
      listings = [];
      for (const group of doc.querySelectorAll(".show")) {
        const name = group.querySelector("h2").textContent;
        const id = group.id;
        series.set(id, {group, name});
        for (const row of group.querySelectorAll("li")) {
          const firm = row.querySelector(".firm");
          const org = firm.textContent;
          const more = document.createElement("a");
          more.href = "events.html#" + row.dataset.org;
          more.textContent = "All shows";
          more.setAttribute("aria-label", "All shows for " + org);
          firm.append(more);
          const terms = fold([id, name, org, row.dataset.org, row.id, row.querySelector(".edition").textContent].join(" "));
          listings.push({row, id, terms, ...row.dataset, company:org});
        }
      }
      if (series.size !== $("series-select").length - 1 || !listings.length) throw Error("Incomplete list");
      restore();
      $("fallback").hidden = true;
      $("launch").hidden = $("explore").hidden = false;
    } catch {
      $("problem").textContent = "The searchable list could not be verified. Use the full list or reload this page.";
      $("retry").hidden = false;
    }
  }

  function render() {
    const words = fold($("q").value).split(" ");
    if (!words[0] && $("q").value.trim()) words[0] = $("q").value.trim();
    const bySeries = new Map();
    const rows = [], orgs = new Set(), shows = new Set();
    let label = "";
    for (const r of listings) {
      const match = !scope || scope === r.id || scope === r.org || scope === r.row.id;
      if (match && scope) label = scope === r.org ? r.company : scope === r.id ? series.get(r.id).name : scope;
      if (($("year").value && r.year !== $("year").value) || ($("role").value && r.role !== $("role").value) ||
          ($("pic").checked && r.pic !== "1") || !words.every(t => r.terms.includes(t))) continue;
      if (match || series.has(scope)) {
        if (!bySeries.has(r.id)) bySeries.set(r.id, new Set());
        bySeries.get(r.id).add(r.org);
      }
      if (match) { rows.push(r); orgs.add(r.org); shows.add(r.id); }
    }
    const total = rows.length;
    pages = Math.max(1, Math.ceil(total / size));
    page = Math.min(pages, Math.max(1, page || 1));
    const offset = (page - 1) * size;
    $("count").textContent = [count(total, "listing"), count(orgs.size, "organization"), shows.size + " event series"].join(" · ");
    $("range").textContent = total ? "Showing " + (offset + 1) + "–" + Math.min(offset + size, total) : "";
    $("scope").innerHTML = scope ? '<button type="button" id="remove">× &nbsp;' + esc(label || "Unknown listing") + '</button>' : "";
    if (scope) $("remove").onclick = () => select("");
    $("series-select").value = series.has(scope) ? scope : "";
    for (const opt of $("series-select").options) opt.disabled = !!opt.value && !bySeries.has(opt.value) && scope !== opt.value;
    const panel = $("series");
    const max = Math.max(1, ...Array.from(bySeries.values(), set => set.size));
    panel.innerHTML = '<button type="button" data-id="" aria-pressed="' + !scope + '">All series</button>' +
      Array.from(bySeries, ([id, set]) => '<button type="button" data-id="' + id + '" aria-pressed="' + (id === scope) +
        '"><span>' + esc(series.get(id).name) + '</span><b>' + set.size + '</b><i style="width:' + (95 * set.size / max) + '%"></i></button>').join("");
    $("list").replaceChildren();
    if (!total) $("list").textContent = scope && !label ? "That record isn’t in this directory. Clear filters to browse all listings." :
      "No listings match these filters. Try another name or clear filters.";
    let group, ul;
    for (const item of rows.slice(offset, offset + size)) {
      if (group !== item.id) {
        group = item.id;
        const source = series.get(group).group;
        const section = source.cloneNode(false);
        section.removeAttribute("id");
        ul = document.createElement("ul");
        section.append(source.querySelector(".show-title").cloneNode(true), source.querySelector(".fields").cloneNode(true), ul);
        $("list").append(section);
      }
      ul.append(item.row);
    }
    $("paging").hidden = pages < 2;
    $("back").disabled = page === 1;
    $("forward").disabled = page === pages;
    $("page").textContent = "Page " + page + " of " + pages;
  }
  function restore() {
    if (tour.open) tour.close();
    const params = new URLSearchParams(location.search);
    scope = location.hash === "#main" ? "" : location.hash.slice(1);
    for (const k of filters) {
      $(k).value = params.get(k) || "";
      if (k !== "q" && $(k).selectedIndex < 0) {
        $(k).selectedIndex = 0;
        scope = "invalid-filter";
      }
    }
    $("pic").checked = params.get("pic") === "1";
    page = Number(params.get("page"));
    if (!Number.isSafeInteger(page)) page = 1;
    render();
  }
  function update(replace=false) {
    render();
    const url = new URL(location.href);
    url.search = "";
    for (const k of filters) if ($(k).value) url.searchParams.set(k, $(k).value);
    if ($("pic").checked) url.searchParams.set("pic","1");
    if (page > 1) url.searchParams.set("page", page);
    url.hash = scope;
    if (location.href !== url.href) history[replace ? "replaceState" : "pushState"](null, "", url);
  }
  function select(id) {
    scope = id; page = 1; update();
    $("results").focus();
    $("results").scrollIntoView({block:"start"});
  }
  $("filters").onsubmit = e => {e.preventDefault(); $("results").focus();};
  $("filters").oninput = e => {
    if (scope.startsWith("EVP-") || scope === "invalid-filter") scope = "";
    page = 1; update(e.target.id === "q");
  };
  $("clear").onclick = () => { $("filters").reset(); scope = ""; page = 1; update(); $("q").focus(); };
  $("series-select").onchange = e => select(e.target.value);
  $("series").onclick = e => {
    const b = e.target.closest("button");
    if (b) select(b.dataset.id);
  };
  $("list").onclick = e => {
    const link = e.target.closest('a[href^="#"],a[href^="events.html#"]');
    if (!link || e.ctrlKey || e.metaKey || e.shiftKey || e.altKey) return;
    e.preventDefault();
    // Follow the listing across editions, even if the incoming view was filtered.
    if (link.hash.startsWith("#ORG-")) $("filters").reset();
    select(link.hash.slice(1));
  };
  for (const [id, step] of [["back",-1], ["forward",1]]) $(id).onclick = () => {
    page += step; update(); $("results").focus(); $("results").scrollIntoView({block:"start"});
  };
  document.querySelector('a[href="#main"]')?.addEventListener("click", e => {
    e.preventDefault();
    $("main").focus();
    $("main").scrollIntoView();
  });
  window.addEventListener("popstate", () => { if (series) restore(); });
  window.addEventListener("pageshow", e => { if (e.persisted && series) restore(); });
  $("retry").onclick = load;
  load();

  const tour = $("tour");
  let controls, loading, opener;
  async function openTour(first) {
    opener = $(first ? "first" : "network");
    tour.showModal();
    $("leave").focus();
    try {
      loading ||= startTour();
      controls = await loading;
      if (tour.open) controls.open(first ? "" : scope, first);
    } catch {
      loading = null;
      $("notice").textContent = "Network unavailable or out of date. Return to listings and reload to try again.";
    }
  }
  $("network").onclick = () => openTour(false);
  $("first").onclick = () => openTour(true);
  $("leave").onclick = () => tour.close();
  tour.onclose = () => {
    if (tour.open) return;
    controls?.close();
    if (document.fullscreenElement === document.documentElement) document.exitFullscreen().catch(() => {});
    opener?.focus();
  };
  $("full").hidden = !document.fullscreenEnabled;
  $("full").onclick = () => (document.fullscreenElement ? document.exitFullscreen() : document.documentElement.requestFullscreen())
    .catch(() => { $("full").textContent = "Fullscreen unavailable"; $("full").disabled = true; });
  document.addEventListener("fullscreenchange", () => {
    $("full").textContent = document.fullscreenElement ? "Exit fullscreen" : "Fullscreen";
    if (!document.fullscreenElement) controls?.pause();
  });
  async function startTour() {
    const data = JSON.parse(await read("trade-shows.json", meta.graph));
    for (const b of tour.querySelectorAll(".controls button:not(#leave):not(#full)")) b.disabled = false;
    return presentation(data);
  }
  function presentation(D) {
  const css = getComputedStyle(document.getElementById("stage")), v = (n) => css.getPropertyValue(n).trim();   // the dark stage scope (.viz.dark)
  const RING = { "1": v("--r1"), "2": v("--r2"), "3": v("--r3"), "4": v("--r4"), "5": v("--r5"), "": v("--rx") };
  const GOLD = v("--lime"), BG = v("--bg"), EVENT = v("--fg");
  const reduced = matchMedia("(prefers-reduced-motion: reduce)").matches;

  const byId = new Map(D.nodes.map((n) => [n.id, n]));
  const evLinks = new Map(), orgEvents = new Map();
  for (const l of D.links) {
    if (!evLinks.has(l.source)) evLinks.set(l.source, []);
    evLinks.get(l.source).push(l);
    orgEvents.set(l.target, (orgEvents.get(l.target) || 0) + 1);
  }
  const events = D.nodes.filter((n) => n.k === "event").sort((a, b) => evLinks.get(b.id).length - evLinks.get(a.id).length);
  const orgs = D.nodes.filter((n) => n.k !== "event");
  const bridges = orgs.filter((o) => orgEvents.get(o.id) > 1).length;
  $("stat").textContent = `${events.length} event series · ${orgs.length} listed organizations · ${bridges} listed across series`;
  $("legend").innerHTML = [["1", "Ring 1"], ["2", "Ring 2"], ["3", "Ring 3"], ["4", "Ring 4"], ["5", "Ecosystem"]]
    .map(([r, t]) => `<span><i class="sw" style="background:${RING[r]}"></i>${t}</span>`).join("") + `<span><i class="sw" style="background:${EVENT}"></i>Event series</span>`;

  const state = { current: null, org: null, p12: false, playing: false, i: -1, timer: null };
  const ORGBASE = "__ORGBASE__";
  const orgShows = new Map();
  for (const l of D.links) { if (!orgShows.has(l.target)) orgShows.set(l.target, []); orgShows.get(l.target).push(l); }
  const nodeColor = (n) => {
    if (state.p12 && n.k !== "event" && !n.p) return "#0d4a54";
    if (state.org) {
      if (n.id === state.org) return GOLD;
      if (n.k === "event") return orgShows.get(state.org).some((l) => (l.source.id || l.source) === n.id) ? EVENT : "#5f8a90";
      return "#0d4a54";
    }
    if (n.k === "event") return state.current === n.id ? GOLD : state.current ? "#5f8a90" : EVENT;
    if (state.current && !evLinks.get(state.current).some((l) => (l.target.id || l.target) === n.id)) return "#0d4a54";
    return RING[n.r || ""] || RING[""];
  };

  const isLit = (l) => (!state.p12 || byId.get(l.target.id || l.target).p) && ((state.current && (l.source.id || l.source) === state.current) || (state.org && (l.target.id || l.target) === state.org));
  let graph;
  const stage = $("stage");
  // Frame the main cluster on entry and reset. Distant outliers must not shrink the plot after a gesture.
  const fit = () => graph?.cameraPosition({x:0, y:0, z:Math.max(520, stage.clientHeight * 1.1)});
  function resize() {
    if (tour.open && graph && stage.clientWidth && stage.clientHeight) graph.width(stage.clientWidth).height(stage.clientHeight);
  }
  new ResizeObserver(resize).observe(stage);
  function fallback() {
    graph?.pauseAnimation();
    graph = null;
    stage.replaceChildren();
    $("notice").hidden = false;
    $("notice").textContent = "3D unavailable. Step through the show summaries or return to listings.";
    $("p12").disabled = true;
    if (!state.current && !state.org && tour.open) show(0);
  }
  function init() {
    try {
  graph = ForceGraph3D({ controlType: "orbit" })($("stage"))
    .backgroundColor(BG)
    .graphData(D)
    .nodeId("id")
    .nodeVal((n) => n.k === "event" ? 4 + evLinks.get(n.id).length * 0.9 : 0.6 + (orgEvents.get(n.id) || 1) * 0.6)
    .nodeRelSize(2.4)
    .showNavInfo(false)
    .nodeResolution(14)
    .nodeOpacity(0.92)
    .nodeColor(nodeColor)
    .nodeLabel((n) => n.k === "event"
      ? `<b>${esc(n.l)}</b><br><small>${evLinks.get(n.id).length} organizations · ${esc(n.city || n.org)}</small>`
      : `<b>${esc(n.l)}</b><br><small>${esc([n.c, n.s].filter(Boolean).join(", "))} · ${orgEvents.get(n.id)} show(s)</small>`)
    .linkColor((l) => isLit(l) ? "#b8d637" : "#3a8592")
    .linkOpacity(0.22)
    .linkWidth((l) => isLit(l) ? 0.6 : 0)
    .linkDirectionalParticles((l) => !reduced && isLit(l) ? 2 : 0)
    .linkDirectionalParticleWidth(1.6)
    .linkDirectionalParticleColor(() => GOLD)
    .linkDirectionalParticleSpeed(0.006)
    .enableNodeDrag(false)
    .warmupTicks(110)
    .cooldownTicks(0)
    .onNodeClick((n) => { stop(); if (n.k === "event") show(events.findIndex((e) => e.id === n.id)); else showOrg(n); });
  graph.d3Force("charge").strength(-34);
  graph.d3Force("link").distance((l) => 26 + Math.min(40, evLinks.get(l.source.id || l.source).length * 0.25));

      resize();
      graph.controls().autoRotate = false;
      stage.querySelector("canvas").addEventListener("webglcontextlost", fallback);
      const id = state.org || state.current;
      if (id) fly(byId.get(id));
      else fit();
      if (!tour.open) graph.pauseAnimation();
      $("notice").hidden = true;
    } catch { fallback(); }
  }
  function refresh() {
    graph?.nodeColor(nodeColor).linkColor(graph.linkColor()).linkWidth(graph.linkWidth()).linkDirectionalParticles(graph.linkDirectionalParticles());
  }
  function fly(n, dist = 370) {
    if (!graph || !Number.isFinite(n.x)) return;
    const k = 1 + dist / (Math.hypot(n.x, n.y, n.z) || 1);
    graph.cameraPosition({x:n.x*k, y:n.y*k, z:n.z*k}, {x:n.x, y:n.y, z:n.z},
                         reduced || matchMedia("(pointer: coarse)").matches ? 0 : 850);
  }
  function rosterLink(id) {
    const link = document.createElement("a");
    link.textContent = "View listings →";
    link.href = "events.html#" + id;
    link.onclick = e => {
      e.preventDefault(); opener = null; tour.close(); $("filters").reset(); select(id);
    };
    $("caption").prepend(link);
    $("caption").scrollTop = 0;
  }
  function show(i) {
    if (!events.length) return;
    state.i = (i + events.length) % events.length;
    const e = events[state.i], ls = evLinks.get(e.id), ps = ls.map((l) => byId.get(l.target.id || l.target));
    state.org = null; state.current = e.id; refresh(); fly(e);
    if (graph) graph.controls().autoRotate = false;
    const oh = ps.filter((p) => p.oh).length, p12 = ps.filter((p) => p.p);
    const roles = new Map();
    for (const r of listings) if (r.id === e.id) {
      if (!roles.has(r.role)) roles.set(r.role, new Set());
      roles.get(r.role).add(r.org);
    }
    const shared = ps.filter((p) => orgEvents.get(p.id) > 1).length;
    const cap = $("caption");
    cap.dataset.eventId = e.id;
    cap.innerHTML = `
      <div class="step">Show ${state.i + 1} of ${events.length}${e.yrs.length ? " · editions " + esc(e.yrs.join(", ")) : ""}</div>
      <h2>${esc(e.l)}</h2>
      <div class="sub">${esc(e.org)}${e.city ? " · " + esc(e.city) : ""}${e.cad ? " · " + esc(e.cad) : ""}</div>
      <div class="nums">
        <div><b>${ps.length}</b><small>listed organizations</small></div>
        <div><b>${oh}</b><small>with an Ohio footprint</small></div>
        <div><b>${p12.length}</b><small>in the PIC-18 counties</small></div>
      </div>
      <div class="sub">${Array.from(roles, ([r, set]) => count(set.size, esc(r))).join(" · ")} · ${shared} listed at other series</div>
      ${p12.length ? `<div class="chips participants" role="region" aria-label="PIC-18 participants" tabindex="0">
        ${p12.map((p) => `<span class="chip" data-org-id="${esc(p.id)}">${esc(p.l)}</span>`).join("")}</div>` : ""}
      ${e.url ? `<a href="${esc(e.url)}" target="_blank" rel="noopener noreferrer">Event website</a>` : ""}
      <div class="progress"><i id="prog"></i></div>`;
    cap.hidden = false;
    rosterLink(e.id);
    if (state.playing && !reduced) { const bar = $("prog"); bar.style.transition = "none"; bar.style.width = "0"; requestAnimationFrame(() => { bar.style.transition = "width 8s linear"; bar.style.width = "100%"; }); }
  }
  function showOrg(n) {
    state.current = null; state.org = n.id; refresh(); fly(n, 260);
    if (graph) graph.controls().autoRotate = false;
    const ls = orgShows.get(n.id) || [];
    const place = [n.c, n.s].filter(Boolean).join(", ");
    const ring = n.k === "eco" ? "Ecosystem organization" : (n.r ? "Ring " + n.r : "Ring not recorded");
    const cap = $("caption");
    delete cap.dataset.eventId;
    cap.innerHTML = `
      <div class="step">${esc(ring)}${n.p ? " · PIC-18 county" : n.oh ? " · Ohio footprint" : ""}</div>
      <h2>${esc(n.l)}</h2>
      ${place ? `<div class="sub">${esc(place)}</div>` : ""}
      <div class="sub">Listed in ${ls.length} event series:</div>
      <div class="chips">${ls.map((l) => { const e = byId.get(l.source.id || l.source);
        return `<button type="button" class="chip chipbtn" data-ev="${esc(e.id)}">${esc(e.l)} <small>${esc(listings.filter(r => r.id === e.id && r.org === n.id).map(r => r.year + " " + r.role).join(" · "))}</small></button>`; }).join("")}</div>
      <a href="${ORGBASE}${encodeURIComponent(n.id)}.html">Open ${esc(n.l)} in the Atlas \u2192</a>`;
    cap.hidden = false;
    cap.querySelectorAll("[data-ev]").forEach((b) => b.onclick = () => show(events.findIndex((e) => e.id === b.dataset.ev)));
    rosterLink(n.id);
  }
  function play() {
    state.playing = true; $("play").textContent = "Pause";
    show(state.i + 1);
    clearInterval(state.timer);
    state.timer = setInterval(() => show(state.i + 1), 8000);
  }
  function stop() {
    state.playing = false; clearInterval(state.timer); $("play").textContent = "Present";
  }
  function overview() {
    stop(); state.current = null; state.org = null; state.i = -1;
    state.p12 = false; $("p12").setAttribute("aria-pressed","false");
    refresh(); $("caption").hidden = true;
    fit();
  }
  $("play").onclick = () => state.playing ? stop() : play();
  $("next").onclick = () => { stop(); show(state.i + 1); };
  $("prev").onclick = () => { stop(); show(state.i < 0 ? events.length - 1 : state.i - 1); };
  $("reset").onclick = overview;
  $("p12").onclick = () => { state.p12 = !state.p12; $("p12").setAttribute("aria-pressed", String(state.p12)); refresh(); };
  tour.onkeydown = e => {
    if (e.target.closest("input, select, textarea, button, a, summary, .participants")) return;
    if (e.key === "ArrowRight") $("next").click();
    else if (e.key === "ArrowLeft") $("prev").click();
    else if (e.key === " " && !e.target.closest("button,a")) { e.preventDefault(); $("play").click(); }
  };
  document.addEventListener("visibilitychange", () => { if (document.hidden) stop(); });
  const lib = document.createElement("script");
  lib.onload = init;
  lib.onerror = fallback;
  lib.src = meta.libs;
  document.head.append(lib);
  return {
    open(id, first) {
      graph?.resumeAnimation(); resize(); overview();
      if (first || $("p12").disabled) show(0);
      const node = byId.get(id);
      if (node?.k === "event") show(events.indexOf(node));
      else if (node) showOrg(node);
    },
    close() { stop(); graph?.pauseAnimation(); },
    pause: stop
  };
  }
})();
"""

CSS = r"""
main.events { padding:0 }
.shows { padding-block:32px 54px; line-height:1.4; overflow-wrap:anywhere }
.shows h1,.shows h2,.shows p { margin:0; padding:0; border:0 }
.shows h1 { font:700 clamp(36px,4vw,52px)/1.07 var(--f-display); letter-spacing:-.035em }
.shows .kicker,.fields,.rail-label { font-size:13px; font-weight:700; letter-spacing:.055em; text-transform:uppercase }
.shows .kicker { color:var(--accent); margin-bottom:9px }
.shows .opening,.shows .totals,.show-title,#launch,#paging,#tour .controls,#legend { display:flex; flex-wrap:wrap; align-items:center; gap:12px }
.shows .opening,.shows .totals,.show-title,#paging { justify-content:space-between }
.shows .intro { margin-top:12px }
.shows button,.shows select,.shows input { font:inherit; color:inherit; margin:0; border:1px solid var(--muted); border-radius:5px; background:var(--panel); min-height:46px; padding:8px 12px; max-width:100% }
.shows button,.shows select,.shows .region { cursor:pointer }
.shows button { font-weight:700; color:var(--accent); border-color:var(--accent) }
.shows button:hover { background:var(--panel-2) }
.shows a,.shows button { text-underline-offset:3px }
.shows a { font-weight:700 }
.shows :disabled { cursor:default; opacity:.55 }
#launch { gap:1px; flex-wrap:nowrap }
#launch button { min-height:48px; background:var(--deep); color:var(--on-deep); border:0 }
#launch button:hover { background:var(--blue-dark) }
#launch #network { display:flex; align-items:center; gap:10px; border-radius:6px 0 0 6px; padding:0 18px }
#network svg { color:var(--lime) }
#launch #first { width:44px; padding:0; border-radius:0 6px 6px 0; font:700 30px/1 var(--f-body) }
#fallback { margin:30px 0 }
#fallback p { margin-block:16px }
#filters { display:grid; grid-template-columns:minmax(0,2.5fr) minmax(122px,1fr) minmax(144px,1fr) auto auto;
  gap:18px; align-items:end; margin-block:26px 24px; padding:0; border:0; background:none }
#filters label,.shows .compact { font-size:15px; font-weight:700; min-width:0 }
#filters select,#q,.shows .compact select { display:block; width:100%; margin-top:6px; font-size:16px; font-weight:400; border-color:var(--accent) }
#q { min-width:0 }
#filters .region { display:flex; align-items:center; gap:8px; min-height:46px; white-space:nowrap }
#pic { width:21px; height:21px; min-height:0; accent-color:var(--accent); padding:0 }
#clear { border:0; background:none; text-decoration:underline; padding-inline:5px }
#results { scroll-margin-block:18px }
.shows .totals { padding:15px 0; border-block:1px solid var(--line); font-size:17px; font-variant-numeric:tabular-nums }
#range,.shows small,.rail-label,.fields,.shows .viz-summary { color:var(--muted) }
#range,.shows .viz-summary { font-size:15px }
.shows .layout { display:grid; grid-template-columns:27% minmax(0,1fr); gap:34px; margin-top:24px; align-items:start }
.rail-label { display:flex; justify-content:space-between; align-items:center; gap:8px; margin:0 4px 14px 0 }
.rail-label span { letter-spacing:0; text-transform:none; font-size:14px; font-weight:400 }
.series-panel { position:sticky; top:18px }
#series { max-height:calc(100svh - 90px); overflow:auto; padding:3px 9px 5px 3px }
#series button { display:flex; gap:12px; align-items:center; justify-content:space-between; width:100%; padding:13px 12px;
  background:none; color:var(--fg); border:0; border-bottom:1px solid var(--line); border-radius:0; position:relative; text-align:left; line-height:1.3 }
#series button b { flex:none; font-size:15px; color:var(--accent); font-variant-numeric:tabular-nums }
#series i { position:absolute; bottom:0; left:0; height:3px; background:var(--accent); opacity:.55 }
#series button:hover { background:var(--panel-2) }
#series button[aria-pressed=true] { background:var(--deep); color:var(--on-deep); border-radius:4px; box-shadow:inset 4px 0 var(--lime) }
#series [aria-pressed=true] b { color:var(--lime) }
#series button:focus-visible { outline-offset:0; z-index:1 }
.shows .compact { display:none }
#scope button { margin:0 0 16px; text-align:left }
.show+.show,.shows>section { margin-top:36px }
.show-title { margin-bottom:16px }
.shows .show-title h2 { min-width:0; max-width:100%; font:700 26px/1.18 var(--f-display); letter-spacing:-.02em }
.shows .show-title h2 a { color:inherit; text-decoration:none }
.shows .show-title h2 a:hover { text-decoration:underline }
.show-title>a { font-size:15px }
.show ul { padding:0; margin:0; list-style:none }
.fields,.show li { display:grid; grid-template-columns:minmax(0,1.65fr) minmax(0,1.2fr) minmax(95px,.72fr) minmax(0,1.25fr) 32px; gap:10px; align-items:center; padding:12px }
.fields { background:var(--panel-2); border-block:1px solid var(--line) }
.show li { margin:0; border-bottom:1px solid var(--line); font-size:16px; font-variant-numeric:tabular-nums; scroll-margin:16px }
.show li:target { background:var(--panel-2); box-shadow:inset 4px 0 var(--accent) }
.show small,.firm a+a { display:block; margin-top:3px; font-size:14px }
.firm a+a { width:fit-content; color:var(--muted); font-weight:400 }
.edition b { display:block }
.edition,.citation { font-size:15px }
.role { font-weight:700; font-size:15px }
.permalink { display:grid; place-items:center; text-decoration:none; height:44px; font-size:18px }
#paging { margin-top:22px }
.shows .viz-summary { display:block; border-top:1px solid var(--line); margin-top:38px; padding:20px 0 0 }
.shows .viz-summary p { margin-bottom:8px }
.shows .viz-summary summary { cursor:pointer; width:fit-content; padding:6px 0 }
@media (prefers-color-scheme:light) {
  .shows h1,.shows .show-title h2,.shows .totals { color:var(--deep) }
}
@media (max-width:960px) {
  .shows .layout { display:block; margin-top:12px }
  .series-panel { display:none }
  .shows .compact { display:block; margin-bottom:20px }
  #filters { grid-template-columns:1fr 1fr auto auto; gap:10px 14px; margin-block:18px }
  #filters .query { grid-column:1/-1 }
}
@media (max-width:719px) {
  .shows { padding-block:16px 40px }
  .shows .opening { align-items:center; gap:6px }
  .shows h1 { font-size:32px }
  .shows .kicker { font-size:12px; letter-spacing:.04em; margin-bottom:5px }
  #launch button { min-height:44px }
  #launch #network { font-size:15px; padding:0 12px; border-radius:5px }
  #first,#network svg,.fields { display:none }
  .shows .intro { font-size:15px }
  #filters { grid-template-columns:1fr 1fr; margin-block:12px 4px; gap:8px 12px }
  #clear { justify-self:end; font-size:15px }
  .shows .totals { padding-block:10px; gap:4px; font-size:15px }
  #range { display:none }
  .shows .compact { display:flex; align-items:center; gap:10px; white-space:nowrap; margin-bottom:16px }
  .shows .compact select { margin:0; min-width:0 }
  .shows .show-title h2 { font-size:23px }
  .show-title { gap:6px; margin-bottom:8px; border-bottom:2px solid var(--accent); padding-bottom:10px }
  .show li { grid-template-columns:minmax(0,1fr) auto 32px; gap:7px 8px; padding:16px 0; align-items:baseline }
  .firm { grid-column:1/3; font-size:16px }
  .firm a+a { display:inline-block; margin-left:10px; padding-block:3px }
  .permalink { grid-area:1/3; height:32px; place-self:start stretch }
  .edition { grid-column:1/2 }
  .edition b { display:inline; margin-right:4px }
  .role { grid-column:2/4; text-align:right }
  .citation { grid-column:1/4; display:flex; flex-wrap:wrap; align-items:baseline; justify-content:space-between; gap:4px }
  .shows .citation small { margin:0 }
}
#tour { width:100%; height:100dvh; max-width:none; max-height:none; margin:0; padding:0; border:none; overflow:auto }
body:has(#tour[open]) { overflow:hidden }
#tour[open] { display:grid; grid-template-rows:auto minmax(340px,1fr); grid-template-columns:minmax(0,1fr) }
#tour .controls { grid-column:1/-1; padding:12px 16px; background:var(--panel); gap:8px; z-index:2 }
#tour .btn { justify-content:center; min-height:44px; min-width:44px; font-size:16px }
#tour #leave { margin-right:auto }
#tour #prev,#tour #next { font-size:26px; line-height:1 }
#tour .scene { position:relative; min-width:0; min-height:0; overflow:hidden }
#stage { position:absolute; inset:0 }
#tour .tour-title { position:absolute; pointer-events:none; top:0; left:0; padding:24px; background:var(--bg); border-bottom-right-radius:10px }
#tour .tour-title b { font:700 30px/1.2 var(--f-display) }
#stat,#legend { margin-top:8px; font-size:14px }
#legend span { display:flex; align-items:center; gap:6px }
#notice { max-width:45%; position:absolute; left:20px; right:20px; bottom:14px; background:var(--panel); padding:12px }
#caption { position:absolute; right:20px; bottom:20px; width:min(430px,45vw); max-height:calc(100% - 120px); overflow:auto; border:1px solid var(--line); padding:20px; border-radius:10px; background:var(--panel); backdrop-filter:blur(12px); line-height:1.4; overflow-wrap:anywhere }
#caption .step,#caption .sub { color:var(--muted); margin:9px 0 }
#caption h2 { color:var(--lime); font-size:28px; line-height:1.15 }
#caption .nums { display:grid; grid-template-columns:repeat(3,1fr); gap:10px }
#caption .nums b,#caption .nums small { display:block }
#caption .nums b { font-size:28px }
#caption .chips { margin-block:12px; max-height:24vh; overflow:auto; padding:5px }
#caption .chip { font-size:14px }
#caption .chipbtn { text-align:left; min-height:44px }
#caption .progress i { display:block; height:3px; margin-top:12px; background:var(--lime); width:0 }
.scene-tooltip { font:14px/1.4 var(--f-body)!important; color:var(--fg)!important; background:var(--panel)!important }
@media (max-width:800px),(max-height:600px) {
  #tour[open] { grid-template-rows:auto minmax(210px,1fr) auto }
  #tour .controls { padding:8px; gap:6px }
  #tour .btn { font-size:14px }
  #caption { position:static; width:100%; border-radius:0; max-height:42dvh; padding:14px }
  #notice { max-width:none; font-size:14px }
  #tour .tour-title { padding:12px }
  #tour .tour-title b { font-size:20px }
  #tour:has(#caption:not([hidden])) .tour-title { display:none }
}
@media (orientation:landscape) and (max-height:500px) {
  #tour[open] { grid-template-columns:minmax(0,1fr) auto; grid-template-rows:auto minmax(0,1fr) }
  #caption { width:min(44vw,360px); max-height:none; min-height:0 }
  #caption h2,#caption .nums b { font-size:22px }
}
"""


def main():
    ap = argparse.ArgumentParser(description="Build the Atlas trade show directory and 3D network.")
    ap.add_argument("--out", default=str(bg.ROOT / "build" / "graph" / "events.html"))
    ap.add_argument("--root", default="../", help="path from the page to the site root")
    a = ap.parse_args()
    data = build_data()
    out = Path(a.out)
    roster = roster_page(data, a.root)
    bg.write_explorer(out, page(data, a.root, roster), "trade-shows.js", script_text(a.root), "trade-shows.json", graph_text(data))
    out.with_name("events-list.html").write_text(roster, encoding="utf-8")
    print(f"events: {len(data['listings'])} listings, {len(data['links'])} links -> {out}")


if __name__ == "__main__":
    main()
