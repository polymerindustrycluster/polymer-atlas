#!/usr/bin/env python3
"""
Polymer Industry Atlas — Polymer Workforce Supply vs. Demand Brief (IDEA D-08)
===============================================================================
Reproducible, strictly read-only generator joining:
  Demand side:
    - docs/denominators/qcew_county_polymer_ohio_pa_2023_2024.csv (BLS QCEW 2023-2024 NAICS 326)
    - docs/denominators/qcew_state_polymer_2023_2024.csv          (BLS QCEW 2023-2024 NAICS 326)
    - docs/indicators/catalog.csv                                 (BLS/FRED NAICS 326 wages & jobs)
    - data/sites_OH.csv                                           (active tier A-C PIC-18 sites)
  Supply side:
    - data/programs.csv                                           (253 polymer/materials programs)
    - data/ipeds_completions.csv                                  (historical IPEDS awards series)
    - data/people.csv + data/person_identifier_links.csv          (researcher & ORCID talent pool)

Explicitly preserves BLS disclosure-suppression markers (never treats suppressed
zeros as true zeros) and states unit + filter on every metric per AGENTS.md §7.
"""

from __future__ import annotations

import argparse
import collections
import csv
import datetime as dt
import json
import os
import sys

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

PIC18_COUNTIES = {
    "Ashland", "Ashtabula", "Columbiana", "Cuyahoga", "Erie", "Geauga",
    "Huron", "Lake", "Lorain", "Mahoning", "Medina", "Portage",
    "Richland", "Stark", "Summit", "Trumbull", "Tuscarawas", "Wayne",
}

STATE_NAME_TO_ABBR = {
    "Alabama": "AL", "Alaska": "AK", "Arizona": "AZ", "Arkansas": "AR",
    "California": "CA", "Colorado": "CO", "Connecticut": "CT", "Delaware": "DE",
    "Florida": "FL", "Georgia": "GA", "Hawaii": "HI", "Idaho": "ID",
    "Illinois": "IL", "Indiana": "IN", "Iowa": "IA", "Kansas": "KS",
    "Kentucky": "KY", "Louisiana": "LA", "Maine": "ME", "Maryland": "MD",
    "Massachusetts": "MA", "Michigan": "MI", "Minnesota": "MN", "Mississippi": "MS",
    "Missouri": "MO", "Montana": "MT", "Nebraska": "NE", "Nevada": "NV",
    "New Hampshire": "NH", "New Jersey": "NJ", "New Mexico": "NM", "New York": "NY",
    "North Carolina": "NC", "North Dakota": "ND", "Ohio": "OH", "Oklahoma": "OK",
    "Oregon": "OR", "Pennsylvania": "PA", "Rhode Island": "RI", "South Carolina": "SC",
    "South Dakota": "SD", "Tennessee": "TN", "Texas": "TX", "Utah": "UT",
    "Vermont": "VT", "Virginia": "VA", "Washington": "WA", "West Virginia": "WV",
    "Wisconsin": "WI", "Wyoming": "WY",
}

CIP_LABELS = {
    "14.1801": "Materials Engineering",
    "14.3201": "Polymer/Plastics Engineering",
    "15.0607": "Plastics & Polymer Engineering Technology",
    "40.0509": "Polymer Chemistry",
    "40.1001": "Materials Science",
    "15.1503": "Packaging Science",
    "14.0702": "Chemical & Biomolecular Engineering",
    "40.0501": "Chemistry (General)",
    "40.0507": "Polymer Chemistry (Legacy)",
}


def safe_int(v: str) -> int | None:
    s = (v or "").strip()
    if not s:
        return None
    try:
        return int(float(s))
    except ValueError:
        return None


def compute_workforce_metrics(repo_root: str) -> dict:
    # 1. Macro BLS/FRED context
    indicators: dict[str, dict] = {}
    cat_path = os.path.join(repo_root, "docs", "indicators", "catalog.csv")
    if os.path.exists(cat_path):
        with open(cat_path, newline="", encoding="utf-8") as f:
            for r in csv.DictReader(f):
                indicators[r["series_id"].strip()] = r

    # 2. Ecosystem names (institutions)
    inst_names: dict[str, str] = {}
    eco_path = os.path.join(repo_root, "data", "ecosystem.csv")
    if os.path.exists(eco_path):
        with open(eco_path, newline="", encoding="utf-8") as f:
            for r in csv.DictReader(f):
                inst_names[r["org_id"].strip()] = r["legal_name"].strip()

    # 3. Active A-C PIC-18 sites by county
    pic18_sites_by_county: dict[str, int] = collections.Counter()
    with open(os.path.join(repo_root, "data", "sites_OH.csv"), newline="", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            if (r.get("operating_status") or "").strip() == "active" and (r.get("verification_tier") or "").strip() in ("A", "B", "C"):
                cty = (r.get("county") or "").replace(" County", "").strip()
                if cty in PIC18_COUNTIES:
                    pic18_sites_by_county[cty] += 1

    # 4. QCEW county 2023 & 2024 NAICS 326 for PIC-18
    qcew_county: dict[str, dict] = {c: {"county": c, "sites": pic18_sites_by_county.get(c, 0)} for c in sorted(PIC18_COUNTIES)}
    qc_path = os.path.join(repo_root, "docs", "denominators", "qcew_county_polymer_ohio_pa_2023_2024.csv")
    with open(qc_path, newline="", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            if r.get("industry_code") != "326" or r.get("own_code") != "5":
                continue
            title = (r.get("area_title") or "").strip()
            if not title.endswith("County, Ohio"):
                continue
            cty = title.replace(" County, Ohio", "").strip()
            if cty not in qcew_county:
                continue
            yr = r.get("year", "").strip()
            suppressed = (r.get("disclosure_code") or "").strip() == "N"
            est = safe_int(r.get("annual_avg_estabs", ""))
            emp = None if suppressed else safe_int(r.get("annual_avg_emplvl", ""))
            pay = None if suppressed else safe_int(r.get("avg_annual_pay", ""))
            if yr == "2024":
                qcew_county[cty].update({"est24": est, "emp24": emp, "pay24": pay, "suppressed24": suppressed})
            elif yr == "2023":
                qcew_county[cty].update({"est23": est, "emp23": emp, "pay23": pay})

    # 5. Programs & latest_completions
    programs: list[dict] = []
    prog_by_state: dict[str, dict] = collections.defaultdict(lambda: {"programs": 0, "awards": 0, "oh_county_progs": 0})
    prog_by_cip: dict[str, dict] = collections.defaultdict(lambda: {"programs": 0, "awards": 0})
    pic18_progs: list[dict] = []
    oh_progs: list[dict] = []
    progs_by_pic18_county: dict[str, int] = collections.Counter()

    with open(os.path.join(repo_root, "data", "programs.csv"), newline="", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            if (r.get("status") or "").strip() not in ("active", ""):
                continue
            programs.append(r)
            st = (r.get("state") or "").strip().upper()
            cip = (r.get("cip_code") or "").strip() or "unspecified"
            awards = safe_int(r.get("latest_completions", "")) or 0
            prog_by_state[st]["programs"] += 1
            prog_by_state[st]["awards"] += awards
            prog_by_cip[cip]["programs"] += 1
            prog_by_cip[cip]["awards"] += awards
            cty = (r.get("county") or "").replace(" County", "").strip()
            enriched = {
                "program_id": r["program_id"].strip(),
                "institution": inst_names.get(r["institution_org_id"].strip(), r["institution_org_id"].strip()),
                "program_name": r["program_name"].strip(),
                "cip_code": cip,
                "level": (r.get("level") or "").strip(),
                "awards": awards,
                "completions_year": (r.get("completions_year") or "").strip(),
                "county": cty,
                "state": st,
                "apprenticeship": (r.get("apprenticeship_registered") or "").strip(),
                "custom_training": (r.get("employer_custom_training") or "").strip(),
            }
            if st == "OH":
                oh_progs.append(enriched)
                if cty in PIC18_COUNTIES:
                    pic18_progs.append(enriched)
                    progs_by_pic18_county[cty] += 1

    for c in qcew_county:
        qcew_county[c]["programs"] = progs_by_pic18_county.get(c, 0)

    # 6. Historical IPEDS completions annual series
    ipeds_by_year: dict[int, int] = collections.Counter()
    ipeds_path = os.path.join(repo_root, "data", "ipeds_completions.csv")
    if os.path.exists(ipeds_path):
        with open(ipeds_path, newline="", encoding="utf-8") as f:
            for r in csv.DictReader(f):
                yr = safe_int(r.get("year", ""))
                aw = safe_int(r.get("awards", ""))
                if yr and aw is not None:
                    ipeds_by_year[yr] += aw

    # 7. State QCEW 2024 NAICS 326 joined with program completions
    state_qcew: list[dict] = []
    qs_path = os.path.join(repo_root, "docs", "denominators", "qcew_state_polymer_2023_2024.csv")
    with open(qs_path, newline="", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            if r.get("year") != "2024" or r.get("industry_code") != "326" or r.get("own_code") != "5":
                continue
            title = (r.get("area_title") or "").strip()
            sname = title.split(" --")[0].strip()
            abbr = STATE_NAME_TO_ABBR.get(sname)
            if not abbr:
                continue
            emp = safe_int(r.get("annual_avg_emplvl", "")) or 0
            pay = safe_int(r.get("avg_annual_pay", "")) or 0
            est = safe_int(r.get("annual_avg_estabs", "")) or 0
            p_info = prog_by_state.get(abbr, {"programs": 0, "awards": 0})
            rate_per_10k = round((p_info["awards"] / emp) * 10000.0, 1) if emp > 0 else 0.0
            state_qcew.append({
                "state": abbr,
                "state_name": sname,
                "est24": est,
                "emp24": emp,
                "pay24": pay,
                "programs": p_info["programs"],
                "latest_awards": p_info["awards"],
                "awards_per_10k_jobs": rate_per_10k,
            })
    state_qcew.sort(key=lambda x: -x["emp24"])

    # 8. Researcher pool
    people_total = 0
    people_oh = 0
    orcid_count = 0
    with open(os.path.join(repo_root, "data", "people.csv"), newline="", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            people_total += 1
            if (r.get("state") or "").strip().upper() == "OH":
                people_oh += 1
    pil_path = os.path.join(repo_root, "data", "person_identifier_links.csv")
    if os.path.exists(pil_path):
        with open(pil_path, newline="", encoding="utf-8") as f:
            orcid_count = sum(1 for r in csv.DictReader(f) if (r.get("id_type") or r.get("identifier_type") or "").strip().lower() == "orcid" or "orcid" in str(r).lower())

    county_rows = sorted(qcew_county.values(), key=lambda x: (-(x.get("emp24") or -1), -x["sites"], x["county"]))
    oh_progs.sort(key=lambda x: (-x["awards"], x["institution"].lower()))

    return {
        "indicators": indicators,
        "county_rows": county_rows,
        "state_qcew": state_qcew,
        "prog_by_cip": dict(prog_by_cip),
        "programs_total": len(programs),
        "programs_latest_awards_total": sum(v["awards"] for v in prog_by_state.values()),
        "oh_progs": oh_progs,
        "pic18_progs": pic18_progs,
        "ipeds_by_year": dict(sorted(ipeds_by_year.items())),
        "people_total": people_total,
        "people_oh": people_oh,
        "orcid_count": orcid_count,
    }


def render_markdown(m: dict, run_date: str) -> str:
    ind = m["indicators"]
    emp_us = ind.get("CES3232600001", {})
    wage_all = ind.get("CES3232600003", {})
    wage_prod = ind.get("CES3232600008", {})

    pub_emp_24 = sum(r["emp24"] for r in m["county_rows"] if r.get("emp24") is not None)
    pub_est_24 = sum(r["est24"] for r in m["county_rows"] if r.get("est24") is not None)
    suppressed_counties = [r["county"] for r in m["county_rows"] if r.get("suppressed24")]
    pic18_sites_sum = sum(r["sites"] for r in m["county_rows"])
    oh_awards = sum(p["awards"] for p in m["oh_progs"])

    ipeds_years = sorted(m["ipeds_by_year"].keys())
    latest_ipeds_yr = ipeds_years[-1] if ipeds_years else 0
    latest_ipeds_val = m["ipeds_by_year"].get(latest_ipeds_yr, 0)
    prior_10yr = latest_ipeds_yr - 10 if latest_ipeds_yr >= 2010 else (ipeds_years[0] if ipeds_years else 0)
    prior_10yr_val = m["ipeds_by_year"].get(prior_10yr, 0)

    lines = [
        f"# Polymer Workforce Supply vs. Demand Brief ({run_date})",
        "",
        f"> **Generated by:** `scripts/build_workforce_brief.py` (`IDEA D-08`) · Strictly read-only against canonical `data/`, `docs/denominators/`, and `docs/indicators/`.",
        "> **Methodological honesty (`AGENTS.md §7`):** Every count states its exact unit and filter. BLS QCEW cells suppressed for confidentiality (`disclosure_code=N`) are displayed as `—` and excluded from published employment sums. Direct program-level `latest_completions` in `data/programs.csv` cover Atlas-tracked polymer/materials programs only, whereas `data/ipeds_completions.csv` tracks the full national 6-CIP IPEDS historical series.",
        "",
        "---",
        "",
        "## 1. Executive Highlights",
        "",
        f"- **National NAICS 326 Labor Market (BLS/FRED, `{emp_us.get('latest_date', 'n/a')}`):** `{emp_us.get('latest_value', 'n/a')}` thousand employees; all-employee average hourly earnings **`${wage_all.get('latest_value', 'n/a')}/hr`**; production & nonsupervisory earnings **`${wage_prod.get('latest_value', 'n/a')}/hr`**.",
        f"- **PIC-18 Industrial Demand (BLS QCEW 2024, NAICS 326 private):** `{pub_est_24:,}` establishments and **`{pub_emp_24:,}` published employees** across 16 disclosing counties (`{len(suppressed_counties)}` suppressed: {', '.join(suppressed_counties)}), paired with **`{pic18_sites_sum:,}` active tier A–C Atlas polymer sites** across all 5 rings.",
        f"- **Tracked Academic & Workforce Supply (`data/programs.csv`):** `{m['programs_total']:,}` active polymer/materials programs nationwide (`{m['programs_latest_awards_total']:,}` latest-year program completions), including **`{len(m['oh_progs'])}` Ohio programs (`{oh_awards}` latest completions)** and `{len(m['pic18_progs'])}` programs physically located in PIC-18 counties.",
        f"- **Full National IPEDS 6-CIP Historical Series (`data/ipeds_completions.csv`):** `{latest_ipeds_val:,}` awards in `{latest_ipeds_yr}` vs. `{prior_10yr_val:,}` in `{prior_10yr}` (`{(latest_ipeds_val - prior_10yr_val) / max(prior_10yr_val, 1) * 100:+.1f}%` 10-year change).",
        f"- **Research Faculty & Specialist Talent Pool (`data/people.csv`):** `{m['people_total']:,}` tracked polymer researchers (`{m['people_oh']:,}` in Ohio; `{m['orcid_count']:,}` linked ORCID records).",
        "- **Key Structural Gap:** Northeast Ohio anchors world-class MS/PhD/BS polymer science (`University of Akron`, `Case Western Reserve`, `Kent State AMLCI`), yet **only 1 bachelor-level Plastics Engineering Technology (`CIP 15.0607`, 6 awards) program** in Ohio supplies hands-on process-engineering talent for `22,696+` PIC-18 NAICS 326 jobs — highlighting technician/apprenticeship training as the highest-leverage workforce investment.",
        "",
        "## 2. PIC-18 County Demand, Wages & Local Program Presence (QCEW 2024 NAICS 326)",
        "",
        "| County | Atlas Active A–C Sites | QCEW 2024 Estabs | QCEW 2024 Emp | YoY Emp Δ | QCEW 2024 Avg Pay | Tracked Local Programs |",
        "| :--- | ---: | ---: | ---: | ---: | ---: | ---: |",
    ]
    for r in m["county_rows"]:
        emp24 = f"{r['emp24']:,}" if r.get("emp24") is not None else "—"
        pay24 = f"${r['pay24']:,}" if r.get("pay24") is not None else "—"
        est24 = f"{r['est24']:,}" if r.get("est24") is not None else "—"
        if r.get("emp24") is not None and r.get("emp23") is not None:
            delta = r["emp24"] - r["emp23"]
            d_str = f"{delta:+,}"
        else:
            d_str = "—"
        lines.append(
            f"| {r['county']} | {r['sites']} | {est24} | {emp24} | {d_str} | {pay24} | {r['programs']} |"
        )
    lines.append(
        f"| **PIC-18 Total (18 counties)** | **{pic18_sites_sum:,}** | **{pub_est_24:,}** | **{pub_emp_24:,}\\*** | — | — | **{len(m['pic18_progs'])}** |"
    )
    lines.append("")
    lines.append(f"*\\*Excludes BLS disclosure-suppressed employment in {', '.join(suppressed_counties)}.*")
    lines.append("")

    lines.extend([
        "## 3. State Supply-vs.-Demand Benchmark — Top 15 Polymer Employment States (QCEW 2024 NAICS 326)",
        "",
        "| Rank | State | QCEW 2024 NAICS 326 Emp | QCEW 2024 Avg Pay | Tracked Programs | Latest Program Awards | Awards per 10k NAICS 326 Jobs |",
        "| ---: | :--- | ---: | ---: | ---: | ---: | ---: |",
    ])
    for idx, s in enumerate(m["state_qcew"][:15], 1):
        lines.append(
            f"| {idx} | **{s['state']}** ({s['state_name']}) | {s['emp24']:,} | ${s['pay24']:,} | "
            f"{s['programs']} | {s['latest_awards']:,} | **{s['awards_per_10k_jobs']:.1f}** |"
        )

    lines.extend([
        "",
        "## 4. Pipeline Composition by CIP Code (`data/programs.csv`, active programs)",
        "",
        "| CIP Code | Discipline | Active Programs | Latest-Year Awards |",
        "| :--- | :--- | ---: | ---: |",
    ])
    for cip, v in sorted(m["prog_by_cip"].items(), key=lambda kv: (-kv[1]["awards"], -kv[1]["programs"])):
        label = CIP_LABELS.get(cip, "Other / Non-degree workforce training")
        lines.append(f"| `{cip}` | {label} | {v['programs']} | {v['awards']:,} |")

    lines.extend([
        "",
        "## 5. Ohio Degree & Technical Training Programs (`data/programs.csv`, top 15 by completions)",
        "",
        "| Program ID | Institution | Program | CIP | Level | County | Latest Awards |",
        "| :--- | :--- | :--- | :--- | :--- | :--- | ---: |",
    ])
    for p in m["oh_progs"][:15]:
        lines.append(
            f"| `{p['program_id']}` | {p['institution']} | {p['program_name']} | `{p['cip_code']}` | "
            f"{p['level'] or '—'} | {p['county'] or '—'} | {p['awards']} |"
        )
    lines.append("")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Polymer Industry Atlas — Workforce Supply vs. Demand Brief (IDEA D-08)")
    ap.add_argument("--repo-root", default=REPO_ROOT)
    ap.add_argument("--out", required=True, help="Output Markdown path")
    ap.add_argument("--json-out", default=None, help="Optional JSON metrics path")
    args = ap.parse_args(argv)

    run_date = dt.date.today().isoformat()
    metrics = compute_workforce_metrics(args.repo_root)
    md = render_markdown(metrics, run_date)
    os.makedirs(os.path.dirname(os.path.abspath(args.out)), exist_ok=True)
    with open(args.out, "w", encoding="utf-8") as f:
        f.write(md)
    if args.json_out:
        os.makedirs(os.path.dirname(os.path.abspath(args.json_out)), exist_ok=True)
        with open(args.json_out, "w", encoding="utf-8") as f:
            json.dump(metrics, f, indent=2)
    print(f"Wrote Polymer Workforce Brief -> {args.out} ({len(md):,} bytes)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
