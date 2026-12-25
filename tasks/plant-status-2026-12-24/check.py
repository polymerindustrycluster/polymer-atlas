#!/usr/bin/env python3
"""Replay the change from the base commit, test every packet row, refuse planted errors and compare the data byte for byte."""
import argparse
import csv
import datetime
import hashlib
import html
import re
import subprocess
from pathlib import Path

import build as B

PACKET_ACTIONS = {"closed", "moved", "unknown", "duplicate"}
SHA = re.compile(r"[0-9a-f]{64}")


def require(ok, why):
    if not ok:
        raise SystemExit("FAIL " + why)


def read(name):
    return B.table((B.HERE / name).read_bytes())


def verify(packet, sites, sources):
    """The rules a row must meet to be applied without a second model's reading."""
    ids = [p["site_id"] for p in packet]
    require(len(ids) == len(set(ids)), "a site is in the packet twice")
    for p in packet:
        sid, row = p["site_id"], sites.get(p["site_id"])
        require(row is not None and row["site_name"] == p["site_name"] and row["state"] == p["state"], sid + ": not the site the Atlas holds")
        require(p["action"] in PACKET_ACTIONS, sid + ": unknown action")
        require(row["operating_status"] == "active", sid + ": was not active at the base")
        require(bool(B.cited(p)) and p["url_1"], sid + ": no page is cited")
        require(all(bool(p[f"url_{i}"]) == bool(p[f"page_sha256_{i}"]) for i in (1, 2, 3)) and (p["url_2"] or not p["url_3"]), sid + ": no page is cited in order")
        for i, (url, quote) in enumerate(B.cited(p), 1):
            require(len(quote) >= 15, sid + ": no quote")
            require(SHA.fullmatch(p[f"page_sha256_{i}"]) and sources.get(url) == p[f"page_sha256_{i}"], sid + ": the page is not in sources.csv")
        if p["action"] == "duplicate":
            kept = sites.get(p["kept_site"])
            require(kept is not None and kept["operating_status"] == "active" and p["kept_site"] not in ids, sid + ": the kept row is missing or not active")
            require(kept["state"] == row["state"] and p["kept_site"] != sid, sid + ": the kept row is in another state")
            require(not p["status_date"], sid + ": a duplicate has no closing date")
            said = " ".join(q for _, q in B.cited(p)).upper()
            number = lambda r: re.findall(r"\d+", r["street_address"])[:1]
            words = [w for w in re.findall(r"[A-Z]{5,}", kept["street_address"].upper()) if w not in ("STREET", "AVENUE", "DRIVE", "BOULEVARD", "COUNTY", "ROUTE", "STATE", "HIGHWAY", "NORTH", "SOUTH")]
            if not kept["street_address"]:  # no street to compare: the cited pages must be the kept plant's own company
                said += " ".join(u for u, _ in B.cited(p)).upper()
                words = [w for w in re.findall(r"[A-Z]{8,}", kept["site_name"].upper()) if w not in ("AMERICAN", "PLASTICS", "INDUSTRIES", "PRODUCTS", "MANUFACTURING", "CORPORATION")]
            if kept["org_id"] == row["org_id"]:  # one company: the page may name the kept plant by its town
                words.append(re.split(r"[(,]", kept["city"].upper())[0].strip())
            require(any(re.search(rf"\b{w}\b", said) for w in number(kept) + words) or (number(kept) and number(kept) == number(row) and kept["city"] == row["city"]),
                    sid + ": nothing cited ties it to the kept row")
        else:
            require(not p["kept_site"], sid + ": a closed plant has no kept row")
            try:
                day = datetime.date.fromisoformat(p["status_date"])
            except ValueError:
                day = None
            require(day is not None and day <= datetime.date.fromisoformat(B.DAY), sid + ": no closing date, or one still to come")
            require(p["date_note"], sid + ": the date is not explained")
            require("only the year" not in p["date_note"] or p["status_date"].endswith("-12-31"), sid + ": a year alone is recorded as its last day")
            require(any(p["status_date"][:4] in q or str(day.year) in p["date_note"] or "date of the" in p["date_note"] or "news report" in p["date_note"] for _, q in B.cited(p)),
                    sid + ": nothing explains the year")


def no_company_stranded(packet, companies, sites, orgs, leads):
    """No company may stay active when this change leaves it only closed rows, and a merged one must point to the company that keeps the plant.
    Returns the companies that stay active with no plant known to run (the rest are unknown or idled); each must be listed in leads.csv."""
    after = {s: r["operating_status"] for s, r in sites.items()} | {p["site_id"]: "unknown" if p["action"] == "unknown" else "closed" for p in packet}
    status = {o: r["status"] for o, r in orgs.items()}
    points = {}
    for c in companies:
        require(c["org_id"] in orgs, c["org_id"] + ": no such company")
        require(c["action"] in ("merge", "unknown", "describe") and (c["action"] == "describe") == (c["field"] == "description_1line"), c["org_id"] + ": unknown company action")
        require(c["quote"] and c["url"] and c["why"], c["org_id"] + ": a company change has no page or quote")
        if c["action"] == "merge":
            require(status.get(c["successor"]) == "active", c["org_id"] + ": the kept company is missing or not active")
            status[c["org_id"]], points[c["org_id"]] = "merged", c["successor"]
        elif c["action"] == "unknown":
            status[c["org_id"]] = "unknown"
    open_plants = {r["org_id"] for s, r in sites.items() if after[s] != "closed"}
    running = {r["org_id"] for s, r in sites.items() if after[s].startswith("active")}
    for p in packet:
        org = sites[p["site_id"]]["org_id"]
        require(p["action"] != "moved" or org in open_plants, f"{org}: a move needs another open plant")
        if after[p["site_id"]] == "closed":
            require(org in open_plants or status[org] != "active", f"{org}: stays active although its only plant, {p['site_id']}, is closed or a retired duplicate")
        if org in points:
            require(p["action"] == "duplicate" and sites[p["kept_site"]]["org_id"] == points[org], org + ": merged into a company that does not hold the kept plant")
    for org in points:
        require(org not in open_plants, org + ": merged away while it still holds an open plant")
    doubtful = sorted({sites[p["site_id"]]["org_id"] for p in packet if status[sites[p["site_id"]]["org_id"]] == "active"} - running)
    for org in doubtful:
        require(any(x["record"] == org for x in leads), org + ": active with no plant known to run, and not in leads.csv")
    return doubtful


def lists_agree(packet, holds, ready, sources):
    done, held = {p["site_id"] for p in packet}, {h["site_id"] for h in holds}
    require(not done & held and len(held) == len(holds), "a site is both applied and held, or held twice")
    require(all(h["reason"] and h["detail"] for h in holds), "a hold has no reason")
    need = {h["site_id"] for h in holds if h["reason"] == "needs_second_reader"}
    require(need <= {r["site_id"] for r in ready}, "a held change is missing from ready_for_second_reader.csv")
    for r in ready:
        require(r["quote"] and r["new_value"] and sources.get(r["url"]) == r["page_sha256"], r["record"] + ": a ready row lacks its page or quote")


def plants(packet, companies, sites, orgs, sources, leads):
    shut, dup = next(p for p in packet if p["action"] == "closed"), next(p for p in packet if p["action"] == "duplicate")
    plant = lambda p, **new: ([p | new], sites, sources)
    gone = lambda sid: sites | {sid: sites[sid] | {"operating_status": "closed"}}
    cases = [
        ("still to come", plant(shut, status_date="2027-01-31")),
        ("no closing date", plant(shut, status_date="")),
        ("not in sources", plant(shut, page_sha256_1="0" * 64)),
        ("no quote", plant(shut, quote_1="")),
        ("no page", plant(shut, url_1="", url_2="", url_3="")),
        ("not the site", plant(shut, site_name="Another Plant")),
        ("was not active", ([shut], gone(shut["site_id"]), sources)),
        ("missing or not active", ([dup], gone(dup["kept_site"]), sources)),
        ("missing or not active", plant(dup, kept_site="SITE-999999")),
        ("nothing cited ties", plant(dup, kept_site=next(s for s, r in sites.items() if r["state"] == dup["state"] and r["operating_status"] == "active" and r["org_id"] != sites[dup["site_id"]]["org_id"]
                                                         and not re.search(r"\d", r["street_address"])))),
        ("another state", plant(dup, kept_site=next(s for s, r in sites.items() if r["state"] != dup["state"] and r["operating_status"] == "active"))),
        ("no closing date", plant(dup, status_date="2026-01-01")),
        ("packet twice", ([shut, shut], sites, sources)),
    ]
    for label, args in cases:
        try:
            verify(*args)
        except SystemExit as stop:
            require(label in str(stop), f"planted error refused for another reason: {stop}, not {label}")
        else:
            raise SystemExit("FAIL a planted error passed: " + label)
    merges = [c for c in companies if c["action"] == "merge"]
    doubtful = no_company_stranded(packet, companies, sites, orgs, leads)
    one = merges[0]
    other = next(o for o, r in orgs.items() if r["status"] == "active" and o not in (one["org_id"], one["successor"]))
    stranded = [
        ("closed or a retired duplicate", [c for c in companies if c is not one]),
        ("closed or a retired duplicate", [c for c in companies if c["action"] != "unknown"]),
        ("does not hold the kept plant", [c | {"successor": other} if c is one else c for c in companies]),
        ("unknown company action", [c | {"action": "desribe"} if c is one else c for c in companies]),
        ("missing or not active", [c | {"successor": "ORG-999999"} if c is one else c for c in companies]),
        ("no page or quote", [c | {"quote": ""} if c is one else c for c in companies]),
    ]
    stranded = [(label, planted, leads) for label, planted in stranded] + [("no plant known to run", companies, [x for x in leads if x["record"] != doubtful[0]])]
    for label, planted, kept_leads in stranded:
        try:
            no_company_stranded(packet, planted, sites, orgs, kept_leads)
        except SystemExit as stop:
            require(label in str(stop), f"planted error refused for another reason: {stop}, not {label}")
        else:
            raise SystemExit("FAIL a planted error passed: " + label)
    return len(cases) + len(stranded)


def same_words(text):
    for a, b in (("\u2019", "'"), ("\u2018", "'"), ("\u201c", '"'), ("\u201d", '"')):
        text = text.replace(a, b)
    return re.sub(r"\W+", " ", text).strip().lower()


def pages(folder, rows, sources):
    """With the saved pages at hand: each file must have the listed hash and hold the quote."""
    by_hash = {hashlib.sha256(f.read_bytes()).hexdigest(): f for f in folder.glob("*.raw")}
    n = 0
    for sid, url, quote in rows:
        f = by_hash.get(sources[url])
        require(f is not None, f"{sid}: no saved page with that hash for {url}")
        raw = f.read_text(encoding="utf-8", errors="replace")
        text = subprocess.run(["pdftotext", "-layout", str(f), "-"], capture_output=True, check=True).stdout.decode("utf-8", "replace") if raw.startswith("%PDF") else ""
        bare = html.unescape(re.sub(r"<[^>]+>", " ", raw))
        require(any(same_words(quote) in same_words(t) for t in (text, raw, bare)), f"{sid}: the quote is not on {url}")
        n += 1
    return n


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--base", required=True, help="the commit before this change")
    ap.add_argument("--pages", type=Path, help="folder of saved pages; also looks for every quote on its page")
    a = ap.parse_args()
    packet, companies, holds, ready = read("packet.csv"), read("companies.csv"), read("holds.csv"), read("ready_for_second_reader.csv")
    sources = {s["url"]: s["page_sha256"] for s in read("sources.csv")}
    base = B.shards(a.base)
    sites, orgs = B.held_rows(base, "site_id"), B.held_rows(base, "org_id")
    verify(packet, sites, sources)
    leads = read("leads.csv")
    doubtful = no_company_stranded(packet, companies, sites, orgs, leads)
    for x in companies:
        require(sources.get(x["url"]) == x["page_sha256"], x["org_id"] + ": the page is not in sources.csv")
    lists_agree(packet, holds, ready, sources)
    planted = plants(packet, companies, sites, orgs, sources, leads)
    cells, files = B.everything(a.base)
    require(B.csv_bytes(cells, B.CELLS) == (B.HERE / "corrections.csv").read_bytes(), "corrections.csv differs from a rebuild")
    touched = set(B.git("diff", "--name-only", a.base, "--", "data/").decode().split()) | set(B.git("ls-files", "--others", "--", "data/").decode().split())
    require(touched == set(files), f"data files differ from the replay's list: {sorted(touched ^ set(files))[:5]}")
    for path, want in files.items():
        require((B.ROOT / path).read_bytes() == want, path + ": differs from the replay")
    seen = ""
    if a.pages:
        rows = [(p["site_id"], u, q) for p in packet for u, q in B.cited(p)] + [(r["org_id"], r["url"], r["quote"]) for r in companies] + [(r["record"], r["url"], r["quote"]) for r in ready]
        seen = f", {pages(a.pages, rows, sources)} quotes found on their saved pages"
    print("Active companies with no plant known to run: " + ", ".join(f"{o} ({orgs[o]['legal_name']})" for o in doubtful))
    print(f"PASS {len(packet)} sites, {len(companies)} company changes, {len(cells)} cells, {len(files)} data files, {planted} planted errors refused{seen}")


if __name__ == "__main__":
    main()
