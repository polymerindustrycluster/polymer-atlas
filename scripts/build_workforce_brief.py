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
    - data/programs.csv                                           (251 active polymer/materials records)
    - data/ipeds_completions.csv + data/ipeds_institutions.csv    (IPEDS 6-CIP awards series by year & state)
    - data/people.csv + data/people_identifiers.csv               (researcher & ORCID talent pool)
    - data/ecosystem.csv + data/organizations_*.csv               (institution state join for people.csv)

Explicitly preserves BLS disclosure-suppression markers (never treats suppressed
zeros as true zeros) and states unit + filter on every metric per AGENTS.md §7.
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
SCRIPTS_DIR = os.path.dirname(os.path.abspath(__file__))
if SCRIPTS_DIR not in sys.path:
    sys.path.insert(0, SCRIPTS_DIR)

import regions  # noqa: E402

PIC18_COUNTIES = set(regions.PIC18)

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
    indicators = _load_indicators(repo_root)
    inst_names, org_state = _load_org_lookup(repo_root)
    pic18_sites_by_county = _load_pic18_sites(repo_root)
    qcew_county = _load_qcew_county(repo_root, pic18_sites_by_county)
    prog_data = _load_programs(repo_root, inst_names)
    for c in qcew_county:
        qcew_county[c]["programs"] = prog_data["progs_by_pic18_county"].get(c, 0)

    ipeds_by_year, ipeds_latest_year, ipeds_by_state_latest, ipeds_unmapped = _load_ipeds(repo_root)
    state_qcew = _load_state_qcew(
        repo_root, prog_data["prog_by_state"], ipeds_by_state_latest, ipeds_latest_year
    )
    people_metrics = _load_people_metrics(repo_root, org_state)

    county_rows = sorted(
        qcew_county.values(),
        key=lambda x: (-(x.get("emp24") or -1), -x["sites"], x["county"]),
    )
    oh_progs = sorted(
        prog_data["oh_progs"],
        key=lambda x: (x["awards"] is None, -(x["awards"] or 0), x["institution"].lower()),
    )

    return {
        "indicators": indicators,
        "county_rows": county_rows,
        "state_qcew": state_qcew,
        "prog_by_cip": prog_data["prog_by_cip"],
        "prog_by_type": prog_data["prog_by_type"],
        "oh_type_counts": prog_data["oh_type_counts"],
        "programs_total": prog_data["programs_total"],
        "programs_reporting_total": prog_data["programs_reporting_total"],
        "programs_blank_awards": prog_data["programs_blank_awards"],
        "programs_latest_awards_total": prog_data["programs_latest_awards_total"],
        "oh_progs": oh_progs,
        "pic18_progs": prog_data["pic18_progs"],
        "ipeds_by_year": dict(sorted(ipeds_by_year.items())),
        "ipeds_latest_year": ipeds_latest_year,
        "ipeds_by_state_latest": ipeds_by_state_latest,
        "ipeds_latest_unmapped": ipeds_unmapped,
        **people_metrics,
    }


def _load_indicators(repo_root: str) -> dict[str, dict]:
    cat_path = os.path.join(repo_root, "docs", "indicators", "catalog.csv")
    rows = _read_csv_required(cat_path, {"series_id", "latest_date", "latest_value"})
    return {r["series_id"].strip(): r for r in rows}


def _load_org_lookup(repo_root: str) -> tuple[dict[str, str], dict[str, str]]:
    inst_names: dict[str, str] = {}
    org_state: dict[str, str] = {}
    eco_path = os.path.join(repo_root, "data", "ecosystem.csv")
    for r in _read_csv_required(eco_path, {"org_id", "legal_name", "state"}):
        oid = r["org_id"].strip()
        inst_names[oid] = r["legal_name"].strip()
        org_state[oid] = (r.get("state") or "").strip().upper()

    org_files = sorted(glob.glob(os.path.join(repo_root, "data", "organizations_*.csv")))
    if not org_files:
        raise FileNotFoundError(f"No data/organizations_*.csv files found under {repo_root}")
    ev_org_files = sorted(glob.glob(os.path.join(repo_root, "data", "evidence_organizations_*.csv")))
    if ev_org_files:
        org_tags = {os.path.basename(p).removeprefix("organizations_").removesuffix(".csv") for p in org_files}
        ev_tags = {os.path.basename(p).removeprefix("evidence_organizations_").removesuffix(".csv") for p in ev_org_files}
        missing_orgs = sorted(ev_tags - org_tags)
        if missing_orgs:
            names = ", ".join(f"organizations_{t}.csv" for t in missing_orgs)
            raise FileNotFoundError(f"Missing organization shard(s) under {repo_root}/data: {names}")
    for op in org_files:
        for r in _read_csv_required(op, {"org_id", "hq_state"}):
            oid = r["org_id"].strip()
            if oid not in org_state:
                org_state[oid] = (r.get("hq_state") or "").strip().upper()
    return inst_names, org_state


def _load_pic18_sites(repo_root: str) -> dict[str, int]:
    counts: dict[str, int] = collections.Counter()
    sites_path = os.path.join(repo_root, "data", "sites_OH.csv")
    for r in _read_csv_required(sites_path, {"operating_status", "verification_tier", "county"}):
        if (r.get("operating_status") or "").strip() == "active" and (r.get("verification_tier") or "").strip() in ("A", "B", "C"):
            cty = (r.get("county") or "").replace(" County", "").strip()
            if cty in PIC18_COUNTIES:
                counts[cty] += 1
    return counts


def _load_qcew_county(repo_root: str, pic18_sites_by_county: dict[str, int]) -> dict[str, dict]:
    qcew_county: dict[str, dict] = {
        c: {"county": c, "sites": pic18_sites_by_county.get(c, 0)}
        for c in sorted(PIC18_COUNTIES)
    }
    qc_path = os.path.join(repo_root, "docs", "denominators", "qcew_county_polymer_ohio_pa_2023_2024.csv")
    req = {
        "industry_code", "own_code", "area_title", "year",
        "disclosure_code", "annual_avg_estabs", "annual_avg_emplvl", "avg_annual_pay",
    }
    for r in _read_csv_required(qc_path, req):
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
    return qcew_county


def _load_programs(repo_root: str, inst_names: dict[str, str]) -> dict:
    prog_path = os.path.join(repo_root, "data", "programs.csv")
    req = {
        "program_id", "institution_org_id", "program_name", "program_type",
        "cip_code", "level", "latest_completions", "completions_year",
        "county", "state", "status", "apprenticeship_registered", "employer_custom_training",
    }
    prog_by_state: dict[str, dict] = collections.defaultdict(
        lambda: {"programs": 0, "programs_reporting": 0, "awards_sum": 0}
    )
    prog_by_cip: dict[str, dict] = collections.defaultdict(
        lambda: {"programs": 0, "programs_reporting": 0, "awards_sum": 0}
    )
    prog_by_type: dict[str, int] = collections.Counter()
    oh_type_counts: dict[str, int] = collections.Counter()
    pic18_progs: list[dict] = []
    oh_progs: list[dict] = []
    progs_by_pic18_county: dict[str, int] = collections.Counter()
    programs_total = 0
    programs_reporting_total = 0
    awards_total = 0

    for r in _read_csv_required(prog_path, req):
        if (r.get("status") or "").strip() not in ("active", ""):
            continue
        programs_total += 1
        st = (r.get("state") or "").strip().upper()
        cip = (r.get("cip_code") or "").strip() or "unspecified"
        ptype = (r.get("program_type") or "").strip() or "unspecified"
        # Preserve blanks as None so missing completions never render as zero.
        awards = safe_int(r.get("latest_completions", ""))
        prog_by_type[ptype] += 1
        prog_by_state[st]["programs"] += 1
        prog_by_cip[cip]["programs"] += 1
        if awards is not None:
            programs_reporting_total += 1
            awards_total += awards
            prog_by_state[st]["programs_reporting"] += 1
            prog_by_state[st]["awards_sum"] += awards
            prog_by_cip[cip]["programs_reporting"] += 1
            prog_by_cip[cip]["awards_sum"] += awards

        cty = (r.get("county") or "").replace(" County", "").strip()
        enriched = {
            "program_id": r["program_id"].strip(),
            "institution": inst_names.get(r["institution_org_id"].strip(), r["institution_org_id"].strip()),
            "program_name": r["program_name"].strip(),
            "program_type": ptype,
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
            oh_type_counts[ptype] += 1
            if cty in PIC18_COUNTIES:
                pic18_progs.append(enriched)
                progs_by_pic18_county[cty] += 1

    finalized_state = {
        st: {
            "programs": v["programs"],
            "programs_reporting": v["programs_reporting"],
            "awards": v["awards_sum"] if v["programs_reporting"] > 0 else None,
        }
        for st, v in prog_by_state.items()
    }
    finalized_cip = {
        cip: {
            "programs": v["programs"],
            "programs_reporting": v["programs_reporting"],
            "awards": v["awards_sum"] if v["programs_reporting"] > 0 else None,
        }
        for cip, v in prog_by_cip.items()
    }

    return {
        "prog_by_state": finalized_state,
        "prog_by_cip": finalized_cip,
        "prog_by_type": dict(sorted(prog_by_type.items(), key=lambda kv: (-kv[1], kv[0]))),
        "oh_type_counts": dict(sorted(oh_type_counts.items(), key=lambda kv: (-kv[1], kv[0]))),
        "programs_total": programs_total,
        "programs_reporting_total": programs_reporting_total,
        "programs_blank_awards": programs_total - programs_reporting_total,
        "programs_latest_awards_total": awards_total,
        "oh_progs": oh_progs,
        "pic18_progs": pic18_progs,
        "progs_by_pic18_county": progs_by_pic18_county,
    }


def _load_ipeds(repo_root: str) -> tuple[dict[int, int], int, dict[str, int], int]:
    inst_path = os.path.join(repo_root, "data", "ipeds_institutions.csv")
    inst_state = {
        r["unitid"].strip(): (r.get("state") or "").strip().upper()
        for r in _read_csv_required(inst_path, {"unitid", "state"})
    }
    comp_path = os.path.join(repo_root, "data", "ipeds_completions.csv")
    rows = _read_csv_required(comp_path, {"program_key", "year", "awards"})
    ipeds_by_year: dict[int, int] = collections.Counter()
    by_year_state: dict[int, dict[str, int]] = collections.defaultdict(collections.Counter)
    unmapped_by_year: dict[int, int] = collections.Counter()

    for r in rows:
        yr = safe_int(r.get("year", ""))
        aw = safe_int(r.get("awards", ""))
        if yr is None or aw is None:
            continue
        ipeds_by_year[yr] += aw
        unitid = r["program_key"].strip().split("-", 1)[0]
        st = inst_state.get(unitid, "")
        if st:
            by_year_state[yr][st] += aw
        else:
            unmapped_by_year[yr] += aw

    latest_yr = max(ipeds_by_year) if ipeds_by_year else 0
    return (
        dict(ipeds_by_year),
        latest_yr,
        dict(by_year_state.get(latest_yr, {})),
        unmapped_by_year.get(latest_yr, 0),
    )


def _load_state_qcew(
    repo_root: str,
    prog_by_state: dict[str, dict],
    ipeds_by_state_latest: dict[str, int],
    ipeds_latest_year: int,
) -> list[dict]:
    qs_path = os.path.join(repo_root, "docs", "denominators", "qcew_state_polymer_2023_2024.csv")
    req = {"year", "industry_code", "own_code", "area_title", "annual_avg_emplvl", "avg_annual_pay", "annual_avg_estabs"}
    state_qcew: list[dict] = []
    for r in _read_csv_required(qs_path, req):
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
        p_info = prog_by_state.get(abbr, {"programs": 0, "programs_reporting": 0, "awards": None})
        ipeds_aw = ipeds_by_state_latest.get(abbr)
        ipeds_rate = round((ipeds_aw / emp) * 10000.0, 1) if (emp > 0 and ipeds_aw is not None) else None
        state_qcew.append({
            "state": abbr,
            "state_name": sname,
            "est24": est,
            "emp24": emp,
            "pay24": pay,
            "programs": p_info["programs"],
            "programs_reporting": p_info["programs_reporting"],
            "latest_awards": p_info["awards"],
            "ipeds_year": ipeds_latest_year,
            "ipeds_awards": ipeds_aw,
            "ipeds_awards_per_10k_jobs": ipeds_rate,
        })
    state_qcew.sort(key=lambda x: -x["emp24"])
    return state_qcew


def _load_people_metrics(repo_root: str, org_state: dict[str, str]) -> dict:
    people_path = os.path.join(repo_root, "data", "people.csv")
    people_total = 0
    people_oh = 0
    people_unmatched_state = 0
    for r in _read_csv_required(people_path, {"person_id", "institution_org_id"}):
        people_total += 1
        oid = (r.get("institution_org_id") or "").strip()
        st = org_state.get(oid, "")
        if not st:
            people_unmatched_state += 1
        elif st == "OH":
            people_oh += 1

    id_path = os.path.join(repo_root, "data", "people_identifiers.csv")
    orcid_rows = 0
    orcid_people: set[str] = set()
    for r in _read_csv_required(id_path, {"person_id", "identifier_type", "identifier_id"}):
        if (r.get("identifier_type") or "").strip().lower() == "orcid":
            orcid_rows += 1
            pid = (r.get("person_id") or "").strip()
            if pid:
                orcid_people.add(pid)
    return {
        "people_total": people_total,
        "people_oh": people_oh,
        "people_unmatched_state": people_unmatched_state,
        "orcid_count": orcid_rows,
        "orcid_unique_people": len(orcid_people),
    }


def _read_csv_required(path: str, required_cols: set[str], *, require_nonempty: bool = True) -> list[dict]:
    if not os.path.isfile(path):
        raise FileNotFoundError(f"Required input file not found: {path}")
    with open(path, newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        fieldnames = set(reader.fieldnames or [])
        missing = sorted(required_cols - fieldnames)
        if missing:
            raise ValueError(f"{path}: missing required column(s): {', '.join(missing)}")
        rows = list(reader)
    if require_nonempty and not rows:
        raise ValueError(f"{path}: empty CSV (0 data rows)")
    return rows


def render_markdown(m: dict, run_date: str) -> str:
    ind = m["indicators"]
    emp_us = ind.get("CES3232600001", {})
    wage_all = ind.get("CES3232600003", {})
    wage_prod = ind.get("CES3232600008", {})

    pub_emp_24 = sum(r["emp24"] for r in m["county_rows"] if r.get("emp24") is not None)
    pub_est_24 = sum(r["est24"] for r in m["county_rows"] if r.get("est24") is not None)
    suppressed_counties = [r["county"] for r in m["county_rows"] if r.get("suppressed24")]
    pic18_sites_sum = sum(r["sites"] for r in m["county_rows"])
    oh_reporting = sum(1 for p in m["oh_progs"] if p["awards"] is not None)
    oh_awards = sum(p["awards"] for p in m["oh_progs"] if p["awards"] is not None)
    oh_awards_text = f"{oh_awards:,} reported awards across {oh_reporting} of {len(m['oh_progs'])} reporting"

    type_summary = ", ".join(f"{cnt} {t}" for t, cnt in m["prog_by_type"].items())
    oh_type_summary = ", ".join(f"{cnt} {t}" for t, cnt in m["oh_type_counts"].items())
    oh_150607_bachelor = [
        p for p in m["oh_progs"]
        if p["cip_code"] == "15.0607" and "bachelor" in p["level"].lower()
    ]
    oh_150607_rep = sum(1 for p in oh_150607_bachelor if p["awards"] is not None)
    oh_150607_awards = sum(p["awards"] for p in oh_150607_bachelor if p["awards"] is not None)
    oh_150607_note = (
        f"{oh_150607_awards:,} awards; {oh_150607_rep} of {len(oh_150607_bachelor)} reporting"
        if oh_150607_rep > 0
        else "awards unknown"
    )
    oh_deg_count = m["oh_type_counts"].get("degree", 0)

    ipeds_years = sorted(m["ipeds_by_year"].keys())
    latest_ipeds_yr = m.get("ipeds_latest_year") or (ipeds_years[-1] if ipeds_years else 0)
    latest_ipeds_val = m["ipeds_by_year"].get(latest_ipeds_yr, 0)
    prior_10yr = latest_ipeds_yr - 10 if latest_ipeds_yr >= 2010 else (ipeds_years[0] if ipeds_years else 0)
    prior_10yr_val = m["ipeds_by_year"].get(prior_10yr, 0)

    lines = [
        f"# Polymer Workforce Supply vs. Demand Brief ({run_date})",
        "",
        f"> **Generated by:** `scripts/build_workforce_brief.py` (`IDEA D-08`) · Strictly read-only against canonical `data/`, `docs/denominators/`, and `docs/indicators/`.",
        "> **Methodological honesty (`AGENTS.md §7`):** Every count states its exact unit and filter. BLS QCEW cells suppressed for confidentiality (`disclosure_code=N`) are displayed as `—` and excluded from published employment sums. Blank `latest_completions` values in `data/programs.csv` remain unknown (`—`), never zero, with `n of N reporting` shown explicitly. State award rates use `data/ipeds_completions.csv` joined to `data/ipeds_institutions.csv` (clearly labeled by IPEDS year vs. QCEW 2024).",
        "",
        "---",
        "",
        "## 1. Executive Highlights",
        "",
        f"- **National NAICS 326 Labor Market (BLS/FRED, `{emp_us.get('latest_date', 'n/a')}`):** `{emp_us.get('latest_value', 'n/a')}` thousand employees; all-employee average hourly earnings **`${wage_all.get('latest_value', 'n/a')}/hr`**; production & nonsupervisory earnings **`${wage_prod.get('latest_value', 'n/a')}/hr`**.",
        f"- **PIC-18 Industrial Demand (BLS QCEW 2024, NAICS 326 private):** `{pub_est_24:,}` establishments and **`{pub_emp_24:,}` published employees** across {len(m['county_rows']) - len(suppressed_counties)} disclosing counties (`{len(suppressed_counties)}` suppressed: {', '.join(suppressed_counties)}), paired with **`{pic18_sites_sum:,}` active tier A–C Atlas polymer sites** across all 5 rings.",
        f"- **Tracked Academic & Workforce Supply (`data/programs.csv`):** `{m['programs_total']:,}` active records ({type_summary}). Only **`{m['programs_reporting_total']}` of `{m['programs_total']}`** report `latest_completions` (`{m['programs_latest_awards_total']:,}` reported awards; `{m['programs_blank_awards']}` blank/unknown). Ohio holds **`{len(m['oh_progs'])}` active records** ({oh_type_summary}; {oh_awards_text}) and `{len(m['pic18_progs'])}` records physically located in PIC-18 counties.",
        f"- **Full National IPEDS 6-CIP Historical Series (`data/ipeds_completions.csv`):** `{latest_ipeds_val:,}` awards in `{latest_ipeds_yr}` vs. `{prior_10yr_val:,}` in `{prior_10yr}` (`{(latest_ipeds_val - prior_10yr_val) / max(prior_10yr_val, 1) * 100:+.1f}%` 10-year change).",
        f"- **Research Faculty & Specialist Talent Pool (`data/people.csv` + `data/people_identifiers.csv`):** `{m['people_total']:,}` tracked polymer researchers (**`{m['people_oh']:,}`** at Ohio institutions via `institution_org_id` join; `{m['people_unmatched_state']}` unmatched state; **`{m['orcid_count']:,}`** linked ORCID records).",
        f"- **Tracked Technical-Degree Coverage (Atlas count, not a census):** `data/programs.csv` tracks `{oh_deg_count}` Ohio `degree` records, including **`{len(oh_150607_bachelor)}` bachelor-level Plastics Engineering Technology (`CIP 15.0607`) program** ({oh_150607_note}). Because `{m['programs_blank_awards']}` of `{m['programs_total']}` active national records have blank `latest_completions` and `programs.csv` is not a census, treat these figures as Atlas coverage counts rather than a complete state supply total.",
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
        "## 3. State Supply-vs.-Demand Benchmark — Top 15 Polymer Employment States (QCEW 2024 NAICS 326 + IPEDS)",
        "",
        f"| Rank | State | QCEW 2024 NAICS 326 Emp | QCEW 2024 Avg Pay | Tracked Records (Reporting) | Reported Prog Awards | IPEDS {latest_ipeds_yr} Awards (6-CIP) | IPEDS {latest_ipeds_yr} Awards per 10k Jobs |",
        "| ---: | :--- | ---: | ---: | ---: | ---: | ---: | ---: |",
    ])
    for idx, s in enumerate(m["state_qcew"][:15], 1):
        prog_aw = f"{s['latest_awards']:,}" if s["latest_awards"] is not None else "—"
        ipeds_aw = f"{s['ipeds_awards']:,}" if s["ipeds_awards"] is not None else "—"
        ipeds_rate = f"**{s['ipeds_awards_per_10k_jobs']:.1f}**" if s["ipeds_awards_per_10k_jobs"] is not None else "—"
        lines.append(
            f"| {idx} | **{s['state']}** ({s['state_name']}) | {s['emp24']:,} | ${s['pay24']:,} | "
            f"{s['programs']} ({s['programs_reporting']} of {s['programs']}) | {prog_aw} | {ipeds_aw} | {ipeds_rate} |"
        )
    lines.append("")
    lines.append(
        f"*Note: Program-level awards (`data/programs.csv`) show `—` when zero records in a state report `latest_completions`. "
        f"State award rates use `data/ipeds_completions.csv` (`{latest_ipeds_yr}`, 6-CIP national series; `{m.get('ipeds_latest_unmapped', 0)}` unmapped awards) "
        f"divided by QCEW 2024 NAICS 326 employment, so the numerator and denominator reflect different calendar years.*"
    )

    lines.extend([
        "",
        "## 4. Pipeline Composition by CIP Code (`data/programs.csv`, active records)",
        "",
        "| CIP Code | Discipline | Active Records | Reporting Completions | Reported Awards |",
        "| :--- | :--- | ---: | ---: | ---: |",
    ])
    for cip, v in sorted(
        m["prog_by_cip"].items(),
        key=lambda kv: (kv[1]["awards"] is None, -(kv[1]["awards"] or 0), -kv[1]["programs"]),
    ):
        label = CIP_LABELS.get(cip, "Other / Non-degree workforce training")
        aw_str = f"{v['awards']:,}" if v["awards"] is not None else "—"
        lines.append(
            f"| `{cip}` | {label} | {v['programs']} | {v['programs_reporting']} of {v['programs']} | {aw_str} |"
        )

    lines.extend([
        "",
        "## 5. Ohio Degree & Technical Training Records (`data/programs.csv`, top 15; blanks shown as `—`)",
        "",
        "| Program ID | Institution | Program | Type | CIP | Level | County | Latest Awards |",
        "| :--- | :--- | :--- | :--- | :--- | :--- | :--- | ---: |",
    ])
    for p in m["oh_progs"][:15]:
        aw_str = f"{p['awards']:,}" if p["awards"] is not None else "—"
        lines.append(
            f"| `{p['program_id']}` | {p['institution']} | {p['program_name']} | `{p['program_type']}` | `{p['cip_code']}` | "
            f"{p['level'] or '—'} | {p['county'] or '—'} | {aw_str} |"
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
