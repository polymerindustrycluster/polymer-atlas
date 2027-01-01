#!/usr/bin/env python3
"""Generate the "State of the Polymer Cluster" report from canonical CSVs + public benchmarks (IDEA E-09).

Stdlib only. Read-only against data/, docs/denominators/, and docs/indicators/.
Every count states its explicit unit and filter (AGENTS.md §7), unknown values are
reported honestly (never treated as zero), and QCEW count ratios explicitly state that
they are not matched-facility coverage.

Usage:
  python3 scripts/build_cluster_report.py --date 2026-12-25 --out docs/reviews/STATE_OF_THE_CLUSTER_2026-12-25.md
  python3 scripts/build_cluster_report.py --date 2026-12-25 --check docs/reviews/STATE_OF_THE_CLUSTER_2026-12-25.md
"""
import argparse
import csv
import datetime
import sys
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT / "scripts") not in sys.path:
    sys.path.insert(0, str(ROOT / "scripts"))

import facts  # noqa: E402
import regions  # noqa: E402

STATE_NAME_TO_USPS = {
    "Alabama": "AL", "Alaska": "AK", "Arizona": "AZ", "Arkansas": "AR", "California": "CA",
    "Colorado": "CO", "Connecticut": "CT", "Delaware": "DE", "District of Columbia": "DC",
    "Florida": "FL", "Georgia": "GA", "Hawaii": "HI", "Idaho": "ID", "Illinois": "IL",
    "Indiana": "IN", "Iowa": "IA", "Kansas": "KS", "Kentucky": "KY", "Louisiana": "LA",
    "Maine": "ME", "Maryland": "MD", "Massachusetts": "MA", "Michigan": "MI", "Minnesota": "MN",
    "Mississippi": "MS", "Missouri": "MO", "Montana": "MT", "Nebraska": "NE", "Nevada": "NV",
    "New Hampshire": "NH", "New Jersey": "NJ", "New Mexico": "NM", "New York": "NY",
    "North Carolina": "NC", "North Dakota": "ND", "Ohio": "OH", "Oklahoma": "OK", "Oregon": "OR",
    "Pennsylvania": "PA", "Rhode Island": "RI", "South Carolina": "SC", "South Dakota": "SD",
    "Tennessee": "TN", "Texas": "TX", "Utah": "UT", "Vermont": "VT", "Virginia": "VA",
    "Washington": "WA", "West Virginia": "WV", "Wisconsin": "WI", "Wyoming": "WY", "Puerto Rico": "PR",
}

BAND_ORDER = ("1-9", "10-49", "50-99", "100-249", "250-499", "500-999", "1000-4999", "5000+")
SINGLETON_EVIDENCE = ("evidence_ecosystem.csv", "evidence_people.csv", "evidence_programs.csv")
WANTED_INDICATORS = (
    "SAGDP2-33@00000", "SAGDP2-33@48000", "SAGDP2-33@39000", "SAGDP2-33@06000",
    "SAGDP2-33@42000", "SAGDP2-33@17000", "CES3232600001", "CES3232600003",
    "PCU326326", "IPG326S",
    "electricity/retail-sales:price:IND:OH", "electricity/retail-sales:price:IND:US",
)


def read_csv(path: Path, *, require_nonempty: bool = True) -> list[dict]:
    if not path.is_file():
        raise FileNotFoundError(f"missing required CSV: {path}")
    with path.open(newline="", encoding="utf-8") as fh:
        reader = csv.DictReader(fh)
        if reader.fieldnames is None:
            raise ValueError(f"empty CSV (missing header): {path}")
        rows = list(reader)
    if require_nonempty and not rows:
        raise ValueError(f"empty CSV (0 data rows): {path}")
    return rows


def verify_shard_parity(data_dir: Path) -> None:
    facts.require_filled(data_dir)
    org_paths = sorted(data_dir.glob("organizations_*.csv"))
    site_paths = sorted(data_dir.glob("sites_*.csv"))
    ev_org_paths = sorted(data_dir.glob("evidence_organizations_*.csv"))
    ev_site_paths = sorted(data_dir.glob("evidence_sites_*.csv"))
    for label, paths in (
        ("organizations_*.csv", org_paths),
        ("sites_*.csv", site_paths),
        ("evidence_organizations_*.csv", ev_org_paths),
        ("evidence_sites_*.csv", ev_site_paths),
    ):
        if not paths:
            raise FileNotFoundError(f"no shards matching {label} in {data_dir}")
    for name in SINGLETON_EVIDENCE:
        p = data_dir / name
        if not p.is_file():
            raise FileNotFoundError(f"missing required evidence shard: {p}")

    org_tags = {p.stem.removeprefix("organizations_") for p in org_paths}
    ev_org_tags = {p.stem.removeprefix("evidence_organizations_") for p in ev_org_paths}
    site_tags = {p.stem.removeprefix("sites_") for p in site_paths}
    ev_site_tags = {p.stem.removeprefix("evidence_sites_") for p in ev_site_paths}
    missing = (
        [f"organizations_{t}.csv" for t in sorted(ev_org_tags - org_tags)]
        + [f"evidence_organizations_{t}.csv" for t in sorted(org_tags - ev_org_tags)]
        + [f"sites_{t}.csv" for t in sorted(ev_site_tags - site_tags)]
        + [f"evidence_sites_{t}.csv" for t in sorted(site_tags - ev_site_tags)]
    )
    if missing:
        raise FileNotFoundError(f"shard parity mismatch in {data_dir}; missing: {', '.join(missing)}")


def read_shards(data_dir: Path, pattern: str) -> list[dict]:
    paths = sorted(data_dir.glob(pattern))
    if not paths:
        raise FileNotFoundError(f"no shards matching {pattern} in {data_dir}")
    rows = []
    for p in paths:
        rows.extend(read_csv(p, require_nonempty=True))
    return rows


def split_semi(val: str) -> list[str]:
    return [t.strip() for t in (val or "").split(";") if t.strip()]


def field_fill_counts(rows: list[dict], field: str) -> tuple[int, int, int]:
    total = len(rows)
    filled = sum(1 for r in rows if split_semi(r.get(field, "")))
    return filled, total - filled, total


def fmt_fill(filled: int, blank: int, total: int, *, include_pct: bool = True) -> str:
    if not include_pct:
        return f"{filled:,} of {total:,} filled; {blank:,} blank"
    pct = (filled / total * 100) if total else 0.0
    return f"{filled:,} of {total:,} filled ({pct:.1f}%); {blank:,} blank"


def resolve_ring(site: dict, org_by_id: dict[str, dict]) -> tuple[str, bool]:
    site_ring = (site.get("ring_primary") or "").strip()
    if site_ring:
        return site_ring, False
    org_ring = (org_by_id.get(site.get("org_id", ""), {}).get("ring_primary") or "").strip()
    return org_ring, bool(org_ring)


def extract_gdp_year(ind_row: dict, series_id: str) -> str:
    latest_date = (ind_row.get("latest_date") or "").strip()
    if len(latest_date) < 4 or not latest_date[:4].isdigit():
        raise ValueError(f"invalid or missing latest_date for {series_id}: {latest_date!r}")
    return latest_date[:4]


def fmt_int(n: int | None) -> str:
    return "—" if n is None else f"{n:,}"


def fmt_usd(n: float | int | None) -> str:
    return "—" if n is None else f"${n:,.0f}"


def load_qcew_county_oh_2024(denom_dir: Path) -> dict[str, dict]:
    """Return county_name -> QCEW 2024 private NAICS 326 row for Ohio."""
    path = denom_dir / "qcew_county_polymer_ohio_pa_2023_2024.csv"
    out = {}
    for r in read_csv(path):
        if r.get("year") == "2024" and r.get("industry_code") == "326" and r.get("own_code") == "5":
            title = r.get("area_title", "")
            if title.endswith(" County, Ohio"):
                county = title[: -len(" County, Ohio")].strip()
                out[county] = r
    missing_counties = sorted(set(regions.PIC18) - set(out))
    if missing_counties:
        raise ValueError(f"QCEW 2024 Ohio county rows missing PIC-18 counties in {path}: {', '.join(missing_counties)}")
    return out


def load_qcew_state_2024(denom_dir: Path) -> dict[str, dict]:
    """Return USPS (or 'US') -> QCEW 2024 private NAICS 326 row."""
    path = denom_dir / "qcew_state_polymer_2023_2024.csv"
    out = {}
    for r in read_csv(path):
        if r.get("year") == "2024" and r.get("industry_code") == "326" and r.get("own_code") == "5":
            title = r.get("area_title", "").replace(" -- Statewide", "").strip()
            if title == "U.S. TOTAL":
                out["US"] = r
            elif title in STATE_NAME_TO_USPS:
                out[STATE_NAME_TO_USPS[title]] = r
    us_estabs = (out.get("US", {}).get("annual_avg_estabs") or "").strip()
    if not us_estabs:
        raise ValueError(f"missing U.S. TOTAL 2024 NAICS 326 annual_avg_estabs in {path}")
    return out


def load_cbp_pic18_totals(denom_dir: Path) -> dict[str, dict]:
    """Return NAICS -> {published_counties, absent_counties, estab_sum, emp_sum} across PIC-18 (2023 CBP)."""
    path = denom_dir / "cbp_size_classes_polymer.csv"
    pic18_set = set(regions.PIC18)
    stats = defaultdict(lambda: {"published": 0, "absent": 0, "estab": 0, "emp": 0, "emp_withheld": 0})
    for r in read_csv(path):
        if r.get("geo_level") != "county" or r.get("geo_usps") != "OH" or r.get("size_code") != "all":
            continue
        county = (r.get("geo_name") or "").replace(" County", "").strip()
        if county not in pic18_set:
            continue
        naics = r.get("naics", "")
        status = (r.get("county_context_status") or "").strip()
        if status == "absent":
            stats[naics]["absent"] += 1
        elif status:
            stats[naics]["published"] += 1
            if (r.get("estab") or "").strip().isdigit():
                stats[naics]["estab"] += int(r["estab"])
            emp_s = (r.get("employment") or "").strip()
            if emp_s.isdigit():
                stats[naics]["emp"] += int(emp_s)
            else:
                stats[naics]["emp_withheld"] += 1
    missing_naics = [n for n in ("3252", "3261", "3262") if n not in stats]
    if missing_naics:
        raise ValueError(f"missing PIC-18 CBP rows for NAICS {', '.join(missing_naics)} in {path}")
    return dict(stats)


def load_cfs_ohio(denom_dir: Path) -> dict[str, dict]:
    path = denom_dir / "cfs_ohio_shipments_2022.csv"
    out = {}
    for r in read_csv(path):
        if r.get("domain") == "Ohio origin including exports":
            out[r.get("metric", "")] = r
    if not out.get("value") or not out.get("weight"):
        raise ValueError(f"missing Ohio origin value/weight rows in {path}")
    return out


def load_indicators(ind_dir: Path) -> dict[str, dict]:
    path = ind_dir / "catalog.csv"
    out = {r["series_id"]: r for r in read_csv(path) if r.get("series_id")}
    missing = [sid for sid in WANTED_INDICATORS if sid not in out]
    if missing:
        raise ValueError(f"missing required indicator series in {path}: {', '.join(missing)}")
    for sid in ("SAGDP2-33@00000", "SAGDP2-33@39000"):
        extract_gdp_year(out[sid], sid)
        if not (out[sid].get("latest_value") or "").strip():
            raise ValueError(f"missing latest_value for {sid} in {path}")
    return out


def build_report(
    repo_root: Path = ROOT,
    report_date: str | None = None,
) -> str:
    data_dir = repo_root / "data"
    denom_dir = repo_root / "docs" / "denominators"
    ind_dir = repo_root / "docs" / "indicators"
    date_str = report_date or datetime.date.today().isoformat()

    verify_shard_parity(data_dir)
    orgs = read_shards(data_dir, "organizations_*.csv")
    sites = read_shards(data_dir, "sites_*.csv")
    evds = read_shards(data_dir, "evidence_*.csv")
    eco = read_csv(data_dir / "ecosystem.csv")
    people = read_csv(data_dir / "people.csv")
    programs = read_csv(data_dir / "programs.csv")
    equipment = read_csv(data_dir / "equipment.csv")
    test_methods = read_csv(data_dir / "test_methods.csv")
    lto = read_csv(data_dir / "lab_test_offerings.csv")
    lac = read_csv(data_dir / "lab_accreditations.csv")
    lsm = read_csv(data_dir / "accreditation_scope_methods.csv")
    reg_links = read_csv(data_dir / "registry_links.csv")
    arch_links = read_csv(data_dir / "archive_links.csv")
    val_basis = read_csv(data_dir / "value_basis.csv")
    events = read_csv(data_dir / "events.csv")
    evp = read_csv(data_dir / "event_participation.csv")
    ipeds_comp = read_csv(data_dir / "ipeds_completions.csv")
    ipeds_inst = read_csv(data_dir / "ipeds_institutions.csv")

    active_ac_orgs = [o for o in orgs if o.get("status") == "active" and o.get("verification_tier") in ("A", "B", "C")]
    active_ac_sites = [s for s in sites if s.get("operating_status") == "active" and s.get("verification_tier") in ("A", "B", "C")]
    oh_ac_sites = [s for s in active_ac_sites if s.get("state") == "OH"]
    pic18_set = set(regions.PIC18)
    pic18_ac_sites = [s for s in oh_ac_sites if s.get("county") in pic18_set]
    rest_oh_ac_sites = [s for s in oh_ac_sites if s.get("county") not in pic18_set]
    non_oh_ac_sites = [s for s in active_ac_sites if s.get("state") != "OH"]

    pic18_owners = {s["org_id"] for s in pic18_ac_sites if s.get("org_id")}
    oh_owners = {s["org_id"] for s in oh_ac_sites if s.get("org_id")}

    org_by_id = {o["org_id"]: o for o in orgs if o.get("org_id")}
    live_lto = [r for r in lto if not (r.get("withdrawn_date") or "").strip()]
    live_lac = [r for r in lac if not (r.get("withdrawn_date") or "").strip()]
    people_explicit_active = sum(1 for p in people if (p.get("status") or "").strip() == "active")
    people_blank_status = sum(1 for p in people if not (p.get("status") or "").strip())
    people_deceased = sum(1 for p in people if (p.get("status") or "").strip() == "deceased")
    people_other_status = len(people) - people_explicit_active - people_blank_status - people_deceased
    live_people = [p for p in people if (p.get("status") or "").strip() != "deceased"]
    people_status_note = (
        f"`{len(people):,}` total: `{people_explicit_active:,}` `status=active`, "
        f"`{people_blank_status:,}` blank `status`, `{people_deceased:,}` `status=deceased`"
        + (f", `{people_other_status:,}` other" if people_other_status else "")
    )

    qcew_county = load_qcew_county_oh_2024(denom_dir)
    qcew_state = load_qcew_state_2024(denom_dir)
    cbp_pic18 = load_cbp_pic18_totals(denom_dir)
    cfs_ohio = load_cfs_ohio(denom_dir)
    indicators = load_indicators(ind_dir)

    lines: list[str] = []
    lines.append(f"# State of the Polymer Cluster — {date_str}")
    lines.append("")
    lines.append(
        "> Generated deterministically by `scripts/build_cluster_report.py` from canonical `data/*.csv` shards "
        "and official public reference datasets (`docs/denominators/`, `docs/indicators/`). "
        "Every figure states its **unit and filter** (`AGENTS.md` §7). Organizations ≠ establishments/sites ≠ ultimate parents; "
        "unknown/blank fields are reported explicitly and never treated as zero; **count ratios against QCEW are not matched-facility coverage**."
    )
    lines.append("")

    # ------------------------------------------------------------------ 1. Executive Snapshot
    lines.append("## 1. Executive Snapshot (Canonical Atlas Inventory)")
    lines.append("")
    lines.append("| Layer / Geography | Unit & Filter | Count |")
    lines.append("|---|---|---:|")
    lines.append(f"| Organizations (all rows) | parent-organization rows, all statuses & tiers (incl. tombstones/U) | {len(orgs):,} |")
    lines.append(f"| Organizations (headline) | parent-organization rows, `status=active`, tiers A–C | {len(active_ac_orgs):,} |")
    lines.append(f"| Sites (all rows) | establishment/site rows, all states, statuses & tiers | {len(sites):,} |")
    lines.append(f"| Sites (headline US+INTL) | site rows, `operating_status=active`, tiers A–C | {len(active_ac_sites):,} |")
    lines.append(f"| **PIC-18 Footprint** | site rows in 18 Northeast Ohio counties, `active`, tiers A–C (`{len(pic18_owners):,}` unique owning org IDs) | **{len(pic18_ac_sites):,}** |")
    lines.append(f"| Rest of Ohio | Ohio site rows outside PIC-18, `active`, tiers A–C | {len(rest_oh_ac_sites):,} |")
    lines.append(f"| Ohio Total | Ohio site rows, `active`, tiers A–C (`{len(oh_owners):,}` unique owning org IDs) | {len(oh_ac_sites):,} |")
    lines.append(f"| Outside Ohio | non-OH site rows, `active`, tiers A–C | {len(non_oh_ac_sites):,} |")
    lines.append(f"| Ecosystem Institutions & Offices | `data/ecosystem.csv` rows (Ring 5, all statuses/tiers) | {len(eco):,} |")
    lines.append(f"| Researchers (Faculty & Fed-Lab Staff) | `data/people.csv` non-deceased rows ({people_status_note}) | {len(live_people):,} |")
    lines.append(f"| Academic & Workforce Programs | `data/programs.csv` rows | {len(programs):,} |")
    lines.append(f"| Testing & Pilot Equipment | `data/equipment.csv` rows | {len(equipment):,} |")
    lines.append(f"| Lab Finder Test Offerings | `data/lab_test_offerings.csv` live rows across `{len(test_methods):,}` cataloged methods & `{len(live_lac):,}` live accreditations (`{len(lsm):,}` scope-method links) | {len(live_lto):,} |")
    lines.append(f"| Trade Shows & Participation | `data/events.csv` series (`{len(evp):,}` `event_participation.csv` org×edition×role rows) | {len(events):,} |")
    lines.append(f"| Provenance & Verification | `data/evidence_*.csv` rows (`{len(arch_links):,}` Wayback `archive_links`, `{len(reg_links):,}` `registry_links`, `{len(val_basis):,}` `value_basis`) | {len(evds):,} |")
    lines.append("")

    # Ring mix across headline active A-C sites
    lines.append("### Active Tier A–C Sites by Concentric Ring")
    lines.append("")
    lines.append("| Ring | PIC-18 Active A–C Sites | Ohio Active A–C Sites | All Active A–C Sites |")
    lines.append("|---|---:|---:|---:|")
    ring_names = {
        "1": "Ring 1 — Core Producers & Processors",
        "2": "Ring 2 — Materials, Compounding & Formulated",
        "3": "Ring 3 — Polymer Value Chain",
        "4": "Ring 4 — Downstream OEMs & Heavy Users",
        "5": "Ring 5 — Ecosystem",
    }
    ring_counts = {}
    inh_counts = {}
    unassigned_counts = {}
    for label, subset in (("pic18", pic18_ac_sites), ("oh", oh_ac_sites), ("all", active_ac_sites)):
        rc = Counter()
        inh = 0
        unassigned = 0
        for s in subset:
            rk, inherited = resolve_ring(s, org_by_id)
            if inherited:
                inh += 1
            if rk:
                rc[rk] += 1
            else:
                unassigned += 1
        ring_counts[label] = rc
        inh_counts[label] = inh
        unassigned_counts[label] = unassigned
    for rk in ("1", "2", "3", "4", "5"):
        lines.append(f"| {ring_names[rk]} | {ring_counts['pic18'][rk]:,} | {ring_counts['oh'][rk]:,} | {ring_counts['all'][rk]:,} |")
    lines.append("")
    unassigned_note = (
        f" Unassigned after org lookup: {unassigned_counts['pic18']:,} PIC-18, "
        f"{unassigned_counts['oh']:,} Ohio, {unassigned_counts['all']:,} total."
        if any(unassigned_counts.values())
        else ""
    )
    lines.append(
        f"- **Ring inheritance (blank site `ring_primary`):** **{inh_counts['pic18']:,}** of {len(pic18_ac_sites):,} PIC-18, "
        f"**{inh_counts['oh']:,}** of {len(oh_ac_sites):,} Ohio, and **{inh_counts['all']:,}** of {len(active_ac_sites):,} "
        f"all active tier A–C sites have no `ring_primary` of their own and inherit the owning organization's ring.{unassigned_note}"
    )
    lines.append("")

    # ------------------------------------------------------------------ 2. PIC-18 County Profile + QCEW 2024 + CBP 2023
    lines.append("## 2. Northeast Ohio (PIC-18) County Profile & Official Benchmarks")
    lines.append("")
    lines.append(
        "Atlas counts below cover **active, tier A–C site rows** per PIC-18 county (both all rings and `naics_primary` starting `326`). "
        "Official county benchmarks come from **BLS QCEW 2024 annual averages** (private sector, NAICS 326, `docs/denominators/qcew_county_polymer_ohio_pa_2023_2024.csv`). "
        "A dash (`—`) indicates BLS disclosure suppression (`disclosure_code=N`), never zero."
    )
    lines.append("")
    lines.append("| County (OH) | Atlas Active A–C Sites (All) | Atlas Active A–C `326*` Sites | QCEW 2024 `326` Estabs | QCEW 2024 `326` Employment | QCEW 2024 Avg Pay |")
    lines.append("|---|---:|---:|---:|---:|---:|")

    pic18_by_c = defaultdict(list)
    for s in pic18_ac_sites:
        pic18_by_c[s["county"]].append(s)

    tot_pic18_all = 0
    tot_pic18_326 = 0
    tot_qcew_estabs = 0
    tot_qcew_emp = 0
    suppressed_counties = 0

    sorted_pic18 = sorted(regions.PIC18, key=lambda c: (-len(pic18_by_c[c]), c))
    for county in sorted_pic18:
        c_sites = pic18_by_c[county]
        c_all = len(c_sites)
        c_326 = sum(1 for s in c_sites if (s.get("naics_primary") or "").startswith("326"))
        tot_pic18_all += c_all
        tot_pic18_326 += c_326
        qr = qcew_county.get(county, {})
        est = int(float(qr["annual_avg_estabs"])) if (qr.get("annual_avg_estabs") or "").strip() else None
        emp = int(float(qr["annual_avg_emplvl"])) if (qr.get("annual_avg_emplvl") or "").strip() else None
        pay = float(qr["avg_annual_pay"]) if (qr.get("avg_annual_pay") or "").strip() else None
        if est is not None:
            tot_qcew_estabs += est
        if emp is not None:
            tot_qcew_emp += emp
        else:
            suppressed_counties += 1
        lines.append(
            f"| {county} | {c_all:,} | {c_326:,} | {fmt_int(est)} | {fmt_int(emp)} | {fmt_usd(pay)} |"
        )
    lines.append(
        f"| **PIC-18 Sum (published QCEW cells)** | **{tot_pic18_all:,}** | **{tot_pic18_326:,}** | **{tot_qcew_estabs:,}** | **{tot_qcew_emp:,}** *(excl. {suppressed_counties} suppressed)* | — |"
    )
    lines.append("")
    pic18_326_sites = [s for s in pic18_ac_sites if (s.get("naics_primary") or "").startswith("326")]
    naics_src = Counter((s.get("naics_primary_source_type") or "").strip() or "blank" for s in pic18_326_sites)
    inferred_n = naics_src.get("researcher_inferred", 0)
    dir_n = naics_src.get("directory_assigned", 0)
    inf_dir_n = inferred_n + dir_n
    inf_dir_pct = (inf_dir_n / len(pic18_326_sites) * 100) if pic18_326_sites else 0.0
    ordered_src = ["researcher_inferred", "directory_assigned", "government_filing", "company_disclosed"]
    extra_src = sorted(k for k in naics_src if k not in ordered_src)
    src_breakdown = ", ".join(f"`{k}` {naics_src.get(k, 0):,}" for k in ordered_src + extra_src)
    lines.append(
        f"- **NAICS source basis for the {tot_pic18_326:,} PIC-18 `326*` sites (`AGENTS.md` §4):** "
        f"**{inf_dir_n:,} of {tot_pic18_326:,}** ({inf_dir_pct:.1f}%) are `researcher_inferred` ({inferred_n:,}) "
        f"or `directory_assigned` ({dir_n:,}). Full breakdown: {src_breakdown}."
    )
    lines.append("")

    # CBP 2023 + CFS 2022 context
    lines.append("### Census CBP 2023 PIC-18 Context (Published County-Industry Cells)")
    lines.append("")
    lines.append("| 2017 NAICS | Published PIC-18 Counties | Absent Cells | Sum of Published Establishments | Sum of Published Employment |")
    lines.append("|---|---:|---:|---:|---:|")
    for naics in ("3252", "3261", "3262"):
        st = cbp_pic18[naics]
        wh = f" *(excl. {st['emp_withheld']} withheld)*" if st["emp_withheld"] else ""
        lines.append(f"| `{naics}` | {st['published']} | {st['absent']} | {st['estab']:,} | {st['emp']:,}{wh} |")
    lines.append("")

    val_r = cfs_ohio["value"]
    wt_r = cfs_ohio["weight"]
    val_b = float(val_r["value"]) / 1e9
    wt_m = float(wt_r["value"]) / 1e6
    lines.append(
        f"- **2022 Census Commodity Flow Survey (Ohio origin, SCTG 24 plastics & rubber, incl. exports):** "
        f"estimated **${val_b:.1f} billion** (CV {float(val_r['estimate_cv_pct']):.1f}%) and "
        f"**{wt_m:.1f} million U.S. short tons** (CV {float(wt_r['estimate_cv_pct']):.1f}%) "
        f"(`docs/denominators/cfs_ohio_shipments_2022.csv`)."
    )
    lines.append("")

    # ------------------------------------------------------------------ 3. National Coverage vs QCEW 2024
    lines.append("## 3. National Footprint vs BLS QCEW 2024 (NAICS 326)")
    lines.append("")
    sites_326_by_st = Counter(s["state"] for s in active_ac_sites if (s.get("naics_primary") or "").startswith("326") and s.get("state") != "INTL")
    sites_all_by_st = Counter(s["state"] for s in active_ac_sites if s.get("state") != "INTL")
    us_atlas_326 = sum(sites_326_by_st.values())
    us_qcew_326 = int(float(qcew_state["US"]["annual_avg_estabs"]))
    lines.append(
        f"Nationally, the Atlas holds **{us_atlas_326:,} active tier A–C U.S. site rows coded `naics_primary=326*`** "
        f"against **{us_qcew_326:,} private BLS QCEW 2024 NAICS 326 establishments** "
        f"(**{us_atlas_326 / us_qcew_326 * 100:.1f}%** count ratio; count ratio is **not** matched-facility coverage). "
        "Below are all major polymer states (`>=400` QCEW 2024 NAICS 326 establishments), ordered by count ratio:"
    )
    lines.append("")
    lines.append("| State | Atlas Active A–C `326*` Sites | QCEW 2024 `326` Estabs | Count Ratio | Atlas Active A–C Sites (All NAICS) | QCEW 2024 `326` Employment |")
    lines.append("|---|---:|---:|---:|---:|---:|")
    major = []
    for st, qr in qcew_state.items():
        if st == "US" or len(st) != 2:
            continue
        est = int(float(qr["annual_avg_estabs"])) if (qr.get("annual_avg_estabs") or "").strip() else 0
        if est >= 400:
            a326 = sites_326_by_st.get(st, 0)
            emp = int(float(qr["annual_avg_emplvl"])) if (qr.get("annual_avg_emplvl") or "").strip() else None
            major.append((a326 / est, st, a326, est, sites_all_by_st.get(st, 0), emp))
    major.sort(key=lambda x: (-x[0], x[1]))
    for ratio, st, a326, est, aall, emp in major:
        lines.append(f"| {st} | {a326:,} | {est:,} | {ratio * 100:.1f}% | {aall:,} | {fmt_int(emp)} |")
    lines.append("")

    # ------------------------------------------------------------------ 4. Economic Pulse (BEA / BLS / FRED / EIA)
    lines.append("## 4. Macro Economic Pulse (`docs/indicators/catalog.csv`)")
    lines.append("")
    lines.append("Context benchmarks only — never used as record-level evidence.")
    lines.append("")
    lines.append("| Indicator | Geo | Latest Date | Latest Value | Units | Source |")
    lines.append("|---|---|---|---:|---|---|")
    for sid in WANTED_INDICATORS:
        ir = indicators[sid]
        lines.append(
            f"| {ir['title']} | {ir['geo']} | {ir['latest_date']} | {ir['latest_value']} | {ir['units']} | {ir['source']} |"
        )
    us_gdp_row = indicators["SAGDP2-33@00000"]
    oh_gdp_row = indicators["SAGDP2-33@39000"]
    us_gdp = float(us_gdp_row["latest_value"])
    oh_gdp = float(oh_gdp_row["latest_value"])
    us_yr = extract_gdp_year(us_gdp_row, "SAGDP2-33@00000")
    oh_yr = extract_gdp_year(oh_gdp_row, "SAGDP2-33@39000")
    gdp_year_label = f"{oh_yr} BEA SAGDP2" if oh_yr == us_yr else f"OH {oh_yr} / US {us_yr} BEA SAGDP2"
    oh_share = oh_gdp / us_gdp * 100
    lines.append("")
    lines.append(
        f"- **Ohio share of U.S. NAICS 326 current-dollar GDP ({gdp_year_label}):** "
        f"**{oh_share:.2f}%** (`${oh_gdp:,.1f}M` of `${us_gdp:,.1f}M`)."
    )
    lines.append("")

    # ------------------------------------------------------------------ 5. Capabilities, Markets & Plant Size Distribution
    lines.append("## 5. Capabilities, Markets & Establishment Size Profile (Active Tier A–C Sites)")
    lines.append("")
    proc_fill = field_fill_counts(active_ac_sites, "processes")
    mat_fill = field_fill_counts(active_ac_sites, "materials")
    mkt_fill = field_fill_counts(active_ac_sites, "markets_served")
    pic18_proc_fill = field_fill_counts(pic18_ac_sites, "processes")
    pic18_mat_fill = field_fill_counts(pic18_ac_sites, "materials")
    pic18_mkt_fill = field_fill_counts(pic18_ac_sites, "markets_served")

    lines.append("Rankings below reflect **filled rows only**; blank/unknown rows are excluded from value tallies and never read as zero:")
    lines.append("")
    lines.append("| Field | All Active A–C Sites (Filled / Total; Blank) | PIC-18 Active A–C Sites (Filled / Total; Blank) |")
    lines.append("|---|---|---|")
    lines.append(f"| `processes` | {fmt_fill(*proc_fill)} | {fmt_fill(*pic18_proc_fill)} |")
    lines.append(f"| `materials` | {fmt_fill(*mat_fill)} | {fmt_fill(*pic18_mat_fill)} |")
    lines.append(f"| `markets_served` | {fmt_fill(*mkt_fill)} | {fmt_fill(*pic18_mkt_fill)} |")
    lines.append("")

    proc_c = Counter(t for s in active_ac_sites for t in split_semi(s.get("processes", "")))
    mat_c = Counter(t for s in active_ac_sites for t in split_semi(s.get("materials", "")))
    mkt_c = Counter(t for s in active_ac_sites for t in split_semi(s.get("markets_served", "")))
    pic18_proc_c = Counter(t for s in pic18_ac_sites for t in split_semi(s.get("processes", "")))
    pic18_mat_c = Counter(t for s in pic18_ac_sites for t in split_semi(s.get("materials", "")))
    pic18_mkt_c = Counter(t for s in pic18_ac_sites for t in split_semi(s.get("markets_served", "")))

    lines.append(
        f"| Top Processes (All; {fmt_fill(*proc_fill, include_pct=False)}) | Site Rows "
        f"| Top Materials (All; {fmt_fill(*mat_fill, include_pct=False)}) | Site Rows "
        f"| Top Markets (All; {fmt_fill(*mkt_fill, include_pct=False)}) | Site Rows |"
    )
    lines.append("|---|---:|---|---:|---|---:|")
    top_p = proc_c.most_common(10)
    top_m = mat_c.most_common(10)
    top_k = mkt_c.most_common(10)
    for i in range(max(len(top_p), len(top_m), len(top_k), 1)):
        p_t, p_n = top_p[i] if i < len(top_p) else ("—", None)
        m_t, m_n = top_m[i] if i < len(top_m) else ("—", None)
        k_t, k_n = top_k[i] if i < len(top_k) else ("—", None)
        lines.append(
            f"| `{p_t}` | {fmt_int(p_n)} | `{m_t}` | {fmt_int(m_n)} | `{k_t}` | {fmt_int(k_n)} |"
        )
    lines.append("")
    lines.append(
        f"| Top Processes (PIC-18; {fmt_fill(*pic18_proc_fill, include_pct=False)}) | Site Rows "
        f"| Top Materials (PIC-18; {fmt_fill(*pic18_mat_fill, include_pct=False)}) | Site Rows "
        f"| Top Markets (PIC-18; {fmt_fill(*pic18_mkt_fill, include_pct=False)}) | Site Rows |"
    )
    lines.append("|---|---:|---|---:|---|---:|")
    p18_top_p = pic18_proc_c.most_common(5)
    p18_top_m = pic18_mat_c.most_common(5)
    p18_top_k = pic18_mkt_c.most_common(5)
    for i in range(max(len(p18_top_p), len(p18_top_m), len(p18_top_k), 1)):
        p_t, p_n = p18_top_p[i] if i < len(p18_top_p) else ("—", None)
        m_t, m_n = p18_top_m[i] if i < len(p18_top_m) else ("—", None)
        k_t, k_n = p18_top_k[i] if i < len(p18_top_k) else ("—", None)
        lines.append(
            f"| `{p_t}` | {fmt_int(p_n)} | `{m_t}` | {fmt_int(m_n)} | `{k_t}` | {fmt_int(k_n)} |"
        )
    lines.append("")

    # Employee bands (unknown explicitly counted!)
    band_all = Counter((s.get("employee_band_site") or "").strip() or "unknown" for s in active_ac_sites)
    band_pic18 = Counter((s.get("employee_band_site") or "").strip() or "unknown" for s in pic18_ac_sites)
    known_all = sum(v for k, v in band_all.items() if k != "unknown")
    known_pic18 = sum(v for k, v in band_pic18.items() if k != "unknown")
    lines.append(
        f"- **Site employee-band fill (`employee_band_site`):** **{known_pic18:,} / {len(pic18_ac_sites):,}** "
        f"({(known_pic18 / len(pic18_ac_sites) * 100) if pic18_ac_sites else 0:.1f}%) on PIC-18 active A–C sites "
        f"(`{band_pic18['unknown']:,}` unknown/blank); **{known_all:,} / {len(active_ac_sites):,}** "
        f"({(known_all / len(active_ac_sites) * 100) if active_ac_sites else 0:.1f}%) across all active A–C sites "
        f"(`{band_all['unknown']:,}` unknown/blank)."
    )
    lines.append("")
    lines.append("| Site Employee Band (`employee_band_site`) | PIC-18 Active A–C Sites | All Active A–C Sites |")
    lines.append("|---|---:|---:|")
    canon_set = set(BAND_ORDER) | {"unknown"}
    for b in BAND_ORDER:
        lines.append(f"| `{b}` | {band_pic18.get(b, 0):,} | {band_all.get(b, 0):,} |")
    other_pic18 = sum(v for k, v in band_pic18.items() if k not in canon_set)
    other_all = sum(v for k, v in band_all.items() if k not in canon_set)
    if other_all or other_pic18:
        lines.append(f"| other *(grandfathered non-canonical strings, V-48)* | {other_pic18:,} | {other_all:,} |")
    lines.append(f"| `unknown` / blank *(never read as zero)* | {band_pic18.get('unknown', 0):,} | {band_all.get('unknown', 0):,} |")
    lines.append(f"| **Total active A–C sites** | **{len(pic18_ac_sites):,}** | **{len(active_ac_sites):,}** |")
    lines.append("")

    # ------------------------------------------------------------------ 6. Lab Finder, Equipment & Workforce Ecosystem
    lines.append("## 6. Testing Infrastructure, Equipment & Academic Talent Layer")
    lines.append("")
    eq_by_access = Counter((r.get("access_mode") or "").strip() or "unknown" for r in equipment)
    lto_by_access = Counter((r.get("access_mode") or "").strip() or "unknown" for r in live_lto)
    eq_hosts = {r.get("host_org_id", "") for r in equipment if r.get("host_org_id")}
    lto_hosts = {r.get("host_org_id", "") for r in live_lto if r.get("host_org_id")}
    ipeds_latest_yr = max((r.get("year", "") for r in ipeds_comp if r.get("year")), default="")
    ipeds_latest_sum = sum(
        int(float(r.get("awards") or 0))
        for r in ipeds_comp
        if r.get("year") == ipeds_latest_yr and str(r.get("awards") or "").replace(".", "", 1).isdigit()
    )

    lines.append(f"- **Testing & pilot equipment (`data/equipment.csv`):** **{len(equipment):,}** instruments/lines at **{len(eq_hosts):,}** host orgs — by `access_mode`: " +
                 ", ".join(f"`{k}` {v:,}" for k, v in eq_by_access.most_common()) + ".")
    lines.append(f"- **Lab Finder test offerings (`data/lab_test_offerings.csv`):** **{len(live_lto):,}** live offerings at **{len(lto_hosts):,}** hosts across **{len(test_methods):,}** cataloged methods (`data/test_methods.csv`) and **{len(live_lac):,}** live lab accreditations (`{len(lsm):,}` accredited scope-method links) — by `access_mode`: " +
                 ", ".join(f"`{k}` {v:,}" for k, v in lto_by_access.most_common()) + ".")
    lines.append(f"- **Academic & federal-lab layer:** **{len(live_people):,}** non-deceased researcher rows (`data/people.csv`; {people_status_note}), **{len(programs):,}** named programs (`data/programs.csv`), and **{len(ipeds_inst):,}** IPEDS reference institutions (`{len(ipeds_comp):,}` completion rows; latest IPEDS year `{ipeds_latest_yr or 'n/a'}` sum across 6 polymer/materials CIPs = `{ipeds_latest_sum:,}` — reference floor, not census).")
    lines.append("")

    # ------------------------------------------------------------------ 7. Verification & Provenance Health
    lines.append("## 7. Evidence, Archive & Provenance Health")
    lines.append("")
    tier_orgs = Counter(o.get("verification_tier", "") for o in orgs)
    tier_sites = Counter(s.get("verification_tier", "") for s in sites)
    evd_by_cls = Counter(e.get("source_class", "") for e in evds)
    vb_by_basis = Counter(r.get("basis", "") for r in val_basis)

    lines.append(f"- **Verification tiers (all statuses):** Organizations — " +
                 ", ".join(f"Tier {t}: **{tier_orgs.get(t, 0):,}**" for t in ("A", "B", "C", "U")) +
                 "; Sites — " + ", ".join(f"Tier {t}: **{tier_sites.get(t, 0):,}**" for t in ("A", "B", "C", "U")) + ".")
    lines.append(f"- **Evidence rows (`{len(evds):,}` total) by `source_class`:** " +
                 ", ".join(f"`{k}` {v:,}" for k, v in evd_by_cls.most_common()) + ".")
    lines.append(f"- **Archive & registry crosswalk:** **{len(arch_links):,}** Wayback `archive_links.csv` rows; **{len(reg_links):,}** external `registry_links.csv` rows.")
    lines.append(f"- **Per-value support (`data/value_basis.csv`, `{len(val_basis):,}` rows):** " +
                 ", ".join(f"`{k}` {v:,}" for k, v in vb_by_basis.most_common()) + ".")
    lines.append("")
    return "\n".join(lines)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--date", default=None, help="Report date YYYY-MM-DD (default: today)")
    ap.add_argument("--out", default=None, help="Write Markdown report to this path (default: stdout)")
    ap.add_argument("--check", default=None, help="Verify existing report matches current canonical data byte-for-byte")
    args = ap.parse_args()

    try:
        rendered = build_report(ROOT, report_date=args.date)
    except (FileNotFoundError, ValueError) as exc:
        prefix = "CHECK FAILED" if args.check else "ERROR"
        print(f"{prefix}: {exc}", file=sys.stderr)
        return 1
    if args.check:
        target = Path(args.check)
        if not target.is_file():
            print(f"CHECK FAILED: missing file {target}", file=sys.stderr)
            return 1
        actual = target.read_text(encoding="utf-8")
        if actual != rendered:
            print(f"CHECK FAILED: {target} differs from generated report (re-run with --out {target})", file=sys.stderr)
            return 1
        print(f"CHECK OK: {target} matches canonical CSVs and benchmarks byte-for-byte")
        return 0

    if args.out:
        out_p = Path(args.out)
        out_p.parent.mkdir(parents=True, exist_ok=True)
        out_p.write_text(rendered, encoding="utf-8")
        print(f"Wrote {out_p} ({len(rendered.encode('utf-8')):,} bytes)")
    else:
        sys.stdout.write(rendered)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
