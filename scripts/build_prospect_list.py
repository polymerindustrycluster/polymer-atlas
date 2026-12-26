#!/usr/bin/env python3
"""
Polymer Industry Atlas — PIC Member-Recruitment Prospecting Engine (IDEA E-06)
==============================================================================
Strictly READ-ONLY against canonical data/ CSVs. Zero PII (AGENTS.md §6).
Respects the §5.1 membership publish line: data/members.csv is the canonical
PIC membership ledger; every emitted prospect is an active in-scope organization
NOT currently listed in data/members.csv.

Scoring rubric (0–100, transparent and deterministic — unknown bands score 0,
never guessed):
  1. Value-chain ring (max 30):
       best active in-scope site ring: Ring 1 = +30, Ring 2 = +20, Ring 3 = +10, Ring 4-5 = +5
  2. Largest known in-scope site size band (max 25):
       5000+ / 1000-4999 = +25, 500-999 = +24, 250-499 = +22,
       100-249 = +18, 50-99 = +14, 10-49 = +8, 1-9 = +3, unknown/blank = +0
  3. Footprint depth (max 15):
       >=2 active in-scope sites = +10; >=3 total active US sites = +5
  4. Cluster & ecosystem engagement (max 15):
       trade-show participation (event_participation.csv): 1 row = +10, >=2 rows = +12
       testing lab / research equipment host (lab_test_offerings or equipment): +3
  5. Data confidence & public signal readiness (max 15):
       verification_tier: A = +5, B = +3, C = +1
       tier1_qualifier present: +5
       newsroom_url or SEC_CIK present: +5

Priority tiers:
  Tier 1 — Priority Anchor       (score >= 65)
  Tier 2 — High-Value Target     (score 45–64)
  Tier 3 — Core Regional         (score 25–44)
  Tier 4 — Discovery / Needs Fill (score < 25)
"""

from __future__ import annotations

import argparse
import collections
import csv
import datetime as dt
import glob
import json
import os
import sys

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

PIC18_COUNTIES = {
    "Ashland", "Ashtabula", "Columbiana", "Cuyahoga", "Erie", "Geauga",
    "Huron", "Lake", "Lorain", "Mahoning", "Medina", "Portage",
    "Richland", "Stark", "Summit", "Trumbull", "Tuscarawas", "Wayne",
}

RING_POINTS = {"1": 30, "2": 20, "3": 10, "4": 5, "5": 5}
BAND_ORDER = ["1-9", "10-49", "50-99", "100-249", "250-499", "500-999", "1000-4999", "5000+"]
BAND_RANK = {b: i + 1 for i, b in enumerate(BAND_ORDER)}
BAND_POINTS = {
    "5000+": 25,
    "1000-4999": 25,
    "500-999": 24,
    "250-499": 22,
    "100-249": 18,
    "50-99": 14,
    "10-49": 8,
    "1-9": 3,
}
TIER_POINTS = {"A": 5, "B": 3, "C": 1}

FORBIDDEN_PII_COLUMNS = {"email", "phone", "telephone", "contact_name", "mobile", "direct_phone"}


def normalize_county(val: str) -> str:
    return (val or "").replace(" County", "").strip()


def load_data(repo_root: str) -> dict:
    orgs: dict[str, dict] = {}
    for path in sorted(glob.glob(os.path.join(repo_root, "data", "organizations_*.csv"))):
        with open(path, newline="", encoding="utf-8") as f:
            for r in csv.DictReader(f):
                oid = (r.get("org_id") or "").strip()
                if oid:
                    orgs[oid] = r

    member_orgs: set[str] = set()
    members_path = os.path.join(repo_root, "data", "members.csv")
    if os.path.exists(members_path):
        with open(members_path, newline="", encoding="utf-8") as f:
            for r in csv.DictReader(f):
                oid = (r.get("org_id") or "").strip()
                if oid:
                    member_orgs.add(oid)

    sites_by_org: dict[str, list[dict]] = collections.defaultdict(list)
    for path in sorted(glob.glob(os.path.join(repo_root, "data", "sites_*.csv"))):
        with open(path, newline="", encoding="utf-8") as f:
            for r in csv.DictReader(f):
                oid = (r.get("org_id") or "").strip()
                if oid and (r.get("operating_status") or "").strip() == "active" and (r.get("verification_tier") or "").strip() in ("A", "B", "C"):
                    sites_by_org[oid].append(r)

    events_by_org: dict[str, set[str]] = collections.defaultdict(set)
    evp_path = os.path.join(repo_root, "data", "event_participation.csv")
    if os.path.exists(evp_path):
        with open(evp_path, newline="", encoding="utf-8") as f:
            for r in csv.DictReader(f):
                oid = (r.get("org_id") or "").strip()
                eid = (r.get("event_id") or "").strip()
                if oid and eid:
                    events_by_org[oid].add(eid)

    lab_hosts: set[str] = set()
    for fname in ("lab_test_offerings.csv", "equipment.csv"):
        fpath = os.path.join(repo_root, "data", fname)
        if os.path.exists(fpath):
            with open(fpath, newline="", encoding="utf-8") as f:
                for r in csv.DictReader(f):
                    if (r.get("withdrawn_date") or "").strip():
                        continue
                    hid = (r.get("host_org_id") or "").strip()
                    if hid:
                        lab_hosts.add(hid)

    sec_orgs: set[str] = set()
    reg_path = os.path.join(repo_root, "data", "registry_links.csv")
    if os.path.exists(reg_path):
        with open(reg_path, newline="", encoding="utf-8") as f:
            for r in csv.DictReader(f):
                if (r.get("registry") or "").strip() == "SEC_CIK":
                    sec_orgs.add((r.get("org_id") or "").strip())

    return {
        "orgs": orgs,
        "member_orgs": member_orgs,
        "sites_by_org": sites_by_org,
        "events_by_org": events_by_org,
        "lab_hosts": lab_hosts,
        "sec_orgs": sec_orgs,
    }


def score_prospects(data: dict, scope: str = "pic18") -> tuple[list[dict], list[dict]]:
    """Return (scored_prospects, county_penetration_rows)."""
    orgs = data["orgs"]
    member_orgs = data["member_orgs"]
    sites_by_org = data["sites_by_org"]
    events_by_org = data["events_by_org"]
    lab_hosts = data["lab_hosts"]
    sec_orgs = data["sec_orgs"]

    # County-level member vs non-member tracking
    county_member_orgs: dict[str, set[str]] = collections.defaultdict(set)
    county_nonmember_orgs: dict[str, set[str]] = collections.defaultdict(set)
    county_tier1_orgs: dict[str, set[str]] = collections.defaultdict(set)
    county_sites_total: dict[str, int] = collections.Counter()

    prospects: list[dict] = []

    for oid, org in orgs.items():
        if (org.get("status") or "").strip() != "active":
            continue
        all_sites = sites_by_org.get(oid, [])
        if scope == "pic18":
            in_scope_sites = [
                s for s in all_sites
                if (s.get("state") or "").strip().upper() == "OH"
                and normalize_county(s.get("county", "")) in PIC18_COUNTIES
            ]
        elif scope == "ohio":
            in_scope_sites = [s for s in all_sites if (s.get("state") or "").strip().upper() == "OH"]
        else:
            in_scope_sites = all_sites

        if not in_scope_sites:
            continue

        is_member = oid in member_orgs
        counties = sorted({normalize_county(s.get("county", "")) for s in in_scope_sites if normalize_county(s.get("county", ""))})
        for c in counties:
            if is_member:
                county_member_orgs[c].add(oid)
            else:
                county_nonmember_orgs[c].add(oid)
        for s in in_scope_sites:
            c = normalize_county(s.get("county", ""))
            if c:
                county_sites_total[c] += 1

        if is_member:
            continue

        # 1. Best ring across in-scope sites (fallback to org ring_primary)
        rings = [
            (s.get("ring_primary") or "").strip()
            for s in in_scope_sites
            if (s.get("ring_primary") or "").strip() in RING_POINTS
        ]
        if not rings and (org.get("ring_primary") or "").strip() in RING_POINTS:
            rings = [(org.get("ring_primary") or "").strip()]
        best_ring = min(rings, key=lambda x: int(x)) if rings else ""
        pts_ring = RING_POINTS.get(best_ring, 0)

        # 2. Largest known canonical site size band across in-scope sites
        known_bands = [
            (s.get("employee_band_site") or "").strip()
            for s in in_scope_sites
            if (s.get("employee_band_site") or "").strip() in BAND_RANK
        ]
        largest_band = max(known_bands, key=lambda b: BAND_RANK[b]) if known_bands else "unknown"
        pts_band = BAND_POINTS.get(largest_band, 0)

        # 3. Footprint depth
        n_scope_sites = len(in_scope_sites)
        n_us_sites = len(all_sites)
        pts_footprint = (10 if n_scope_sites >= 2 else 0) + (5 if n_us_sites >= 3 else 0)

        # 4. Cluster engagement
        n_events = len(events_by_org.get(oid, set()))
        pts_events = 12 if n_events >= 2 else (10 if n_events == 1 else 0)
        is_lab = oid in lab_hosts
        pts_lab = 3 if is_lab else 0

        # 5. Confidence & public signal readiness
        vtier = (org.get("verification_tier") or "").strip()
        pts_tier = TIER_POINTS.get(vtier, 0)
        has_t1 = bool((org.get("tier1_qualifier") or "").strip())
        pts_t1 = 5 if has_t1 else 0
        has_signal = bool((org.get("newsroom_url") or "").strip() or oid in sec_orgs)
        pts_sig = 5 if has_signal else 0

        total_score = pts_ring + pts_band + pts_footprint + pts_events + pts_lab + pts_tier + pts_t1 + pts_sig

        if total_score >= 65:
            outreach_tier = "Tier 1 — Priority Anchor"
            for c in counties:
                county_tier1_orgs[c].add(oid)
        elif total_score >= 45:
            outreach_tier = "Tier 2 — High-Value Target"
        elif total_score >= 25:
            outreach_tier = "Tier 3 — Core Regional"
        else:
            outreach_tier = "Tier 4 — Discovery / Needs Fill"

        # Aggregate public capabilities & markets across org + in-scope sites
        procs = sorted({
            p.strip()
            for src in [org.get("processes", "")] + [s.get("processes", "") for s in in_scope_sites]
            for p in src.split(";") if p.strip()
        })
        mats = sorted({
            m.strip()
            for src in [org.get("materials", "")] + [s.get("materials", "") for s in in_scope_sites]
            for m in src.split(";") if m.strip()
        })
        mkts = sorted({
            k.strip()
            for src in [org.get("markets_served", "")] + [s.get("markets_served", "") for s in in_scope_sites]
            for k in src.split(";") if k.strip()
        })
        certs = sorted({c.strip() for c in (org.get("certifications") or "").split(";") if c.strip()})

        breakdown = (
            f"ring={pts_ring};size={pts_band};footprint={pts_footprint};"
            f"events={pts_events};lab={pts_lab};tier={pts_tier};t1={pts_t1};signal={pts_sig}"
        )

        prospects.append({
            "rank": 0,
            "org_id": oid,
            "legal_name": (org.get("legal_name") or "").strip(),
            "hq_city": (org.get("hq_city") or "").strip(),
            "hq_state": (org.get("hq_state") or "").strip(),
            "scope_counties": ";".join(counties),
            "scope_sites": n_scope_sites,
            "total_us_sites": n_us_sites,
            "best_ring": best_ring,
            "largest_site_band": largest_band,
            "verification_tier": vtier,
            "tier1_qualifier": (org.get("tier1_qualifier") or "").strip(),
            "event_series_count": n_events,
            "lab_or_equipment_host": "true" if is_lab else "false",
            "has_newsroom_or_sec": "true" if has_signal else "false",
            "processes": ";".join(procs[:8]),
            "materials": ";".join(mats[:8]),
            "markets_served": ";".join(mkts[:6]),
            "certifications": ";".join(certs),
            "website": (org.get("website") or "").strip(),
            "newsroom_url": (org.get("newsroom_url") or "").strip(),
            "prospect_score": total_score,
            "outreach_tier": outreach_tier,
            "score_breakdown": breakdown,
        })

    prospects.sort(
        key=lambda r: (
            -r["prospect_score"],
            -r["scope_sites"],
            -r["total_us_sites"],
            r["legal_name"].lower(),
        )
    )
    for idx, p in enumerate(prospects, 1):
        p["rank"] = idx

    # Build county penetration rows
    target_counties = sorted(PIC18_COUNTIES) if scope == "pic18" else sorted(set(county_member_orgs) | set(county_nonmember_orgs))
    county_rows: list[dict] = []
    for c in target_counties:
        m = len(county_member_orgs.get(c, set()))
        nm = len(county_nonmember_orgs.get(c, set()))
        tot = m + nm
        pen = round((m / tot) * 100.0, 1) if tot else 0.0
        county_rows.append({
            "county": c,
            "active_sites_ac": county_sites_total.get(c, 0),
            "unique_orgs_total": tot,
            "pic_member_orgs": m,
            "non_member_prospects": nm,
            "tier1_priority_anchors": len(county_tier1_orgs.get(c, set())),
            "member_penetration_pct": pen,
        })
    county_rows.sort(key=lambda r: (-r["non_member_prospects"], r["county"]))

    return prospects, county_rows


def render_markdown_brief(
    prospects: list[dict],
    county_rows: list[dict],
    scope: str,
    run_date: str,
) -> str:
    tier_counts = collections.Counter(p["outreach_tier"] for p in prospects)
    ring_counts = collections.Counter(p["best_ring"] or "unknown" for p in prospects)
    known_size = sum(1 for p in prospects if p["largest_site_band"] != "unknown")
    scope_label = "PIC-18 Northeast Ohio" if scope == "pic18" else ("Ohio" if scope == "ohio" else "All US")

    lines = [
        f"# PIC Member-Recruitment Prospecting Brief — {scope_label} ({run_date})",
        "",
        f"> **Generated by:** `scripts/build_prospect_list.py` (`IDEA E-06`) · **Unit & Filter:** active organizations (`status=active`) with `>= 1` active tier A–C site in {scope_label}, **excluding** organizations listed in `data/members.csv` (§5.1 publish line).",
        "> **Privacy:** Zero PII — public canonical organization/site fields only (`AGENTS.md §6`). Unknown site employee bands score `0` (never inferred).",
        "",
        "---",
        "",
        "## 1. Executive Summary",
        "",
        f"- **Non-member prospect organizations:** `{len(prospects):,}`",
        f"- **Tier 1 — Priority Anchors (score ≥ 65):** `{tier_counts['Tier 1 — Priority Anchor']:,}`",
        f"- **Tier 2 — High-Value Targets (score 45–64):** `{tier_counts['Tier 2 — High-Value Target']:,}`",
        f"- **Tier 3 — Core Regional (score 25–44):** `{tier_counts['Tier 3 — Core Regional']:,}`",
        f"- **Tier 4 — Discovery / Needs Size Fill (score < 25):** `{tier_counts['Tier 4 — Discovery / Needs Fill']:,}`",
        f"- **Prospects with known canonical site size band:** `{known_size:,}` / `{len(prospects):,}` (`{known_size / max(len(prospects), 1) * 100:.1f}%`)",
        f"- **Ring mix (best in-scope site ring):** Ring 1 `{ring_counts['1']}`, Ring 2 `{ring_counts['2']}`, Ring 3 `{ring_counts['3']}`, Ring 4–5 `{ring_counts['4'] + ring_counts['5']}`",
        "",
        "## 2. County Penetration & Prospect Concentration",
        "",
        "| County | Active A–C Sites | Total Orgs | PIC Member Orgs | Non-Member Prospects | Tier-1 Anchors | Member Penetration |",
        "| :--- | ---: | ---: | ---: | ---: | ---: | ---: |",
    ]
    for c in county_rows[:20]:
        lines.append(
            f"| {c['county']} | {c['active_sites_ac']} | {c['unique_orgs_total']} | "
            f"{c['pic_member_orgs']} | {c['non_member_prospects']} | {c['tier1_priority_anchors']} | "
            f"{c['member_penetration_pct']:.1f}% |"
        )

    lines.extend([
        "",
        "## 3. Top 30 Non-Member Priority Anchor Prospects",
        "",
        "| Rank | Score | Org ID | Company | Counties | Sites (In-Scope / US) | Ring | Largest Site Band | Shows | Website |",
        "| ---: | ---: | :--- | :--- | :--- | :---: | :---: | :--- | ---: | :--- |",
    ])
    for p in prospects[:30]:
        web = p["website"] or "—"
        lines.append(
            f"| {p['rank']} | **{p['prospect_score']}** | `{p['org_id']}` | {p['legal_name']} | "
            f"{p['scope_counties'].replace(';', ', ')} | {p['scope_sites']} / {p['total_us_sites']} | "
            f"R{p['best_ring'] or '?'} | `{p['largest_site_band']}` | {p['event_series_count']} | {web} |"
        )
    lines.append("")
    return "\n".join(lines)


def write_outputs(
    prospects: list[dict],
    county_rows: list[dict],
    out_dir: str,
    scope: str,
    run_date: str,
    brief_path: str | None = None,
) -> None:
    os.makedirs(out_dir, exist_ok=True)
    if prospects:
        cols = list(prospects[0].keys())
        assert not (set(cols) & FORBIDDEN_PII_COLUMNS), "PII column detected!"
        with open(os.path.join(out_dir, "prospects.csv"), "w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=cols)
            w.writeheader()
            w.writerows(prospects)

    if county_rows:
        with open(os.path.join(out_dir, "prospects_by_county.csv"), "w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=list(county_rows[0].keys()))
            w.writeheader()
            w.writerows(county_rows)

    md = render_markdown_brief(prospects, county_rows, scope, run_date)
    with open(os.path.join(out_dir, "PROSPECT_BRIEF.md"), "w", encoding="utf-8") as f:
        f.write(md)
    if brief_path:
        os.makedirs(os.path.dirname(os.path.abspath(brief_path)), exist_ok=True)
        with open(brief_path, "w", encoding="utf-8") as f:
            f.write(md)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Polymer Industry Atlas — PIC Member-Recruitment Prospecting Engine (IDEA E-06)")
    ap.add_argument("--repo-root", default=REPO_ROOT)
    ap.add_argument("--scope", choices=["pic18", "ohio", "all"], default="pic18")
    ap.add_argument("--out-dir", required=True, help="Directory to write prospects.csv, prospects_by_county.csv, and PROSPECT_BRIEF.md")
    ap.add_argument("--write-brief", default=None, help="Optional extra path for the Markdown brief (e.g. docs/reviews/...)")
    ap.add_argument("--json-summary", action="store_true", help="Print JSON summary to stdout")
    args = ap.parse_args(argv)

    run_date = dt.date.today().isoformat()
    data = load_data(args.repo_root)
    prospects, county_rows = score_prospects(data, scope=args.scope)
    write_outputs(prospects, county_rows, args.out_dir, args.scope, run_date, brief_path=args.write_brief)

    tiers = collections.Counter(p["outreach_tier"] for p in prospects)
    summary = {
        "run_date": run_date,
        "scope": args.scope,
        "non_member_prospects": len(prospects),
        "tier1_priority_anchors": tiers["Tier 1 — Priority Anchor"],
        "tier2_high_value": tiers["Tier 2 — High-Value Target"],
        "tier3_core_regional": tiers["Tier 3 — Core Regional"],
        "tier4_discovery": tiers["Tier 4 — Discovery / Needs Fill"],
        "out_dir": args.out_dir,
    }
    if args.json_summary:
        print(json.dumps(summary, indent=2))
    else:
        print(
            f"Prospecting complete ({args.scope}) -> {args.out_dir}\n"
            f"  Non-member prospects: {len(prospects)} "
            f"(Tier 1: {summary['tier1_priority_anchors']}, Tier 2: {summary['tier2_high_value']}, "
            f"Tier 3: {summary['tier3_core_regional']}, Tier 4: {summary['tier4_discovery']})"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
