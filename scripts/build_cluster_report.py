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


def read_csv(path: Path) -> list[dict]:
    if not path.is_file():
        return []
    with path.open(newline="", encoding="utf-8") as fh:
        return list(csv.DictReader(fh))


def read_shards(data_dir: Path, pattern: str) -> list[dict]:
    rows = []
    for p in sorted(data_dir.glob(pattern)):
        rows.extend(read_csv(p))
    return rows


def split_semi(val: str) -> list[str]:
    return [t.strip() for t in (val or "").split(";") if t.strip()]


def fmt_int(n: int | None) -> str:
    return "—" if n is None else f"{n:,}"


def fmt_usd(n: float | int | None) -> str:
    return "—" if n is None else f"${n:,.0f}"


def load_qcew_county_oh_2024(denom_dir: Path) -> dict[str, dict]:
    """Return county_name -> QCEW 2024 private NAICS 326 row for Ohio."""
    out = {}
    for r in read_csv(denom_dir / "qcew_county_polymer_ohio_pa_2023_2024.csv"):
        if r.get("year") == "2024" and r.get("industry_code") == "326" and r.get("own_code") == "5":
            title = r.get("area_title", "")
            if title.endswith(" County, Ohio"):
                county = title[: -len(" County, Ohio")].strip()
                out[county] = r
    return out


def load_qcew_state_2024(denom_dir: Path) -> dict[str, dict]:
    """Return USPS (or 'US') -> QCEW 2024 private NAICS 326 row."""
    out = {}
    for r in read_csv(denom_dir / "qcew_state_polymer_2023_2024.csv"):
        if r.get("year") == "2024" and r.get("industry_code") == "326" and r.get("own_code") == "5":
            title = r.get("area_title", "").replace(" -- Statewide", "").strip()
            if title == "U.S. TOTAL":
                out["US"] = r
            elif title in STATE_NAME_TO_USPS:
                out[STATE_NAME_TO_USPS[title]] = r
    return out


def load_cbp_pic18_totals(denom_dir: Path) -> dict[str, dict]:
    """Return NAICS -> {published_counties, absent_counties, estab_sum, emp_sum} across PIC-18 (2023 CBP)."""
    pic18_set = set(regions.PIC18)
    stats = defaultdict(lambda: {"published": 0, "absent": 0, "estab": 0, "emp": 0, "emp_withheld": 0})
    for r in read_csv(denom_dir / "cbp_size_classes_polymer.csv"):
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
    return dict(stats)


def load_cfs_ohio(denom_dir: Path) -> dict[str, dict]:
    out = {}
    for r in read_csv(denom_dir / "cfs_ohio_shipments_2022.csv"):
        if r.get("domain") == "Ohio origin including exports":
            out[r.get("metric", "")] = r
    return out


def load_indicators(ind_dir: Path) -> dict[str, dict]:
    return {r["series_id"]: r for r in read_csv(ind_dir / "catalog.csv") if r.get("series_id")}


def build_report(
    repo_root: Path = ROOT,
    report_date: str | None = None,
) -> str:
    data_dir = repo_root / "data"
    denom_dir = repo_root / "docs" / "denominators"
    ind_dir = repo_root / "docs" / "indicators"
    date_str = report_date or datetime.date.today().isoformat()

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
    live_people = [p for p in people if (p.get("status") or "active").strip() != "deceased"]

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
    lines.append(f"| Researchers (Faculty & Fed-Lab Staff) | `data/people.csv` active rows (`{len(people):,}` total incl. deceased) | {len(live_people):,} |")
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
    for rk in ("1", "2", "3", "4", "5"):
        p_n = sum(1 for s in pic18_ac_sites if (s.get("ring_primary") or (org_by_id.get(s.get("org_id", ""), {}).get("ring_primary", ""))) == rk)
        o_n = sum(1 for s in oh_ac_sites if (s.get("ring_primary") or (org_by_id.get(s.get("org_id", ""), {}).get("ring_primary", ""))) == rk)
        a_n = sum(1 for s in active_ac_sites if (s.get("ring_primary") or (org_by_id.get(s.get("org_id", ""), {}).get("ring_primary", ""))) == rk)
        lines.append(f"| {ring_names[rk]} | {p_n:,} | {o_n:,} | {a_n:,} |")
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

    # CBP 2023 + CFS 2022 context
    if cbp_pic18:
        lines.append("### Census CBP 2023 PIC-18 Context (Published County-Industry Cells)")
        lines.append("")
        lines.append("| 2017 NAICS | Published PIC-18 Counties | Absent Cells | Sum of Published Establishments | Sum of Published Employment |")
        lines.append("|---|---:|---:|---:|---:|")
        for naics in ("3252", "3261", "3262"):
            st = cbp_pic18.get(naics)
            if st:
                wh = f" *(excl. {st['emp_withheld']} withheld)*" if st["emp_withheld"] else ""
                lines.append(f"| `{naics}` | {st['published']} | {st['absent']} | {st['estab']:,} | {st['emp']:,}{wh} |")
        lines.append("")

    if cfs_ohio:
        val_r = cfs_ohio.get("value", {})
        wt_r = cfs_ohio.get("weight", {})
        if val_r and wt_r:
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
    us_qcew_326 = int(float(qcew_state["US"]["annual_avg_estabs"])) if "US" in qcew_state and qcew_state["US"].get("annual_avg_estabs") else None
    if us_qcew_326:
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
    if indicators:
        lines.append("## 4. Macro Economic Pulse (`docs/indicators/catalog.csv`)")
        lines.append("")
        lines.append("Context benchmarks only — never used as record-level evidence.")
        lines.append("")
        lines.append("| Indicator | Geo | Latest Date | Latest Value | Units | Source |")
        lines.append("|---|---|---|---:|---|---|")
        wanted = [
            "SAGDP2-33@00000", "SAGDP2-33@48000", "SAGDP2-33@39000", "SAGDP2-33@06000",
            "SAGDP2-33@42000", "SAGDP2-33@17000", "CES3232600001", "CES3232600003",
            "PCU326326", "IPG326S",
            "electricity/retail-sales:price:IND:OH", "electricity/retail-sales:price:IND:US",
        ]
        for sid in wanted:
            ir = indicators.get(sid)
            if ir:
                lines.append(
                    f"| {ir['title']} | {ir['geo']} | {ir['latest_date']} | {ir['latest_value']} | {ir['units']} | {ir['source']} |"
                )
        us_gdp = indicators.get("SAGDP2-33@00000", {}).get("latest_value")
        oh_gdp = indicators.get("SAGDP2-33@39000", {}).get("latest_value")
        if us_gdp and oh_gdp:
            oh_share = float(oh_gdp) / float(us_gdp) * 100
            lines.append("")
            lines.append(
                f"- **Ohio share of U.S. NAICS 326 current-dollar GDP (2025 BEA SAGDP2):** "
                f"**{oh_share:.2f}%** (`${float(oh_gdp):,.1f}M` of `${float(us_gdp):,.1f}M`)."
            )
        lines.append("")

    # ------------------------------------------------------------------ 5. Capabilities, Markets & Plant Size Distribution
    lines.append("## 5. Capabilities, Markets & Establishment Size Profile (Active Tier A–C Sites)")
    lines.append("")
    proc_c = Counter(t for s in active_ac_sites for t in split_semi(s.get("processes", "")))
    mat_c = Counter(t for s in active_ac_sites for t in split_semi(s.get("materials", "")))
    mkt_c = Counter(t for s in active_ac_sites for t in split_semi(s.get("markets_served", "")))
    pic18_proc_c = Counter(t for s in pic18_ac_sites for t in split_semi(s.get("processes", "")))

    lines.append("| Top Processes (All Active A–C Sites) | Site Rows | Top Materials (All Active A–C Sites) | Site Rows | Top Markets (All Active A–C Sites) | Site Rows |")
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
    if pic18_proc_c:
        top5_pic18 = ", ".join(f"`{k}` ({v:,})" for k, v in pic18_proc_c.most_common(5))
        lines.append(f"- **Top 5 processes on PIC-18 active tier A–C sites:** {top5_pic18}.")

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
    lines.append(f"- **Academic & federal-lab layer:** **{len(live_people):,}** active researchers (`data/people.csv`), **{len(programs):,}** named programs (`data/programs.csv`), and **{len(ipeds_inst):,}** IPEDS reference institutions (`{len(ipeds_comp):,}` completion rows; latest IPEDS year `{ipeds_latest_yr or 'n/a'}` sum across 6 polymer/materials CIPs = `{ipeds_latest_sum:,}` — reference floor, not census).")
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

    rendered = build_report(ROOT, report_date=args.date)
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
