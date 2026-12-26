#!/usr/bin/env python3
"""Build Ohio/US Foreign Direct Investment (IDEA D-07) & 12-Month Staggered
Re-Verification Rotation Brief (IDEA C-01) from canonical Polymer Atlas CSVs.

Read-only against canonical data/. Classifies ownership strictly from canonical
Atlas columns (hq_country, parent_org_id, ultimate_parent_name, stock_ticker)
with no unsourced company-nationality lookup list. Outputs a dated Markdown
brief, optional JSON metrics, and optional 12-month staggered rotation CSV.
"""

from __future__ import annotations

import argparse
import csv
import glob
import json
import os
import re
import sys
from collections import Counter
from typing import Any

_SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
if _SCRIPT_DIR not in sys.path:
    sys.path.insert(0, _SCRIPT_DIR)

from regions import PIC18  # noqa: E402

PIC18_COUNTIES = set(PIC18)

US_COUNTRY_TOKENS = {"US", "USA", "UNITED STATES", "U.S.", "U.S.A."}
US_STATE_CODES = {
    "AL", "AK", "AZ", "AR", "CA", "CO", "CT", "DE", "FL", "GA", "HI", "ID",
    "IL", "IN", "IA", "KS", "KY", "LA", "ME", "MD", "MA", "MI", "MN", "MS",
    "MO", "MT", "NE", "NV", "NH", "NJ", "NM", "NY", "NC", "ND", "OH", "OK",
    "OR", "PA", "RI", "SC", "SD", "TN", "TX", "UT", "VT", "VA", "WA", "WV",
    "WI", "WY", "DC",
}

ISO_NAME_NORMALIZE = {
    "CANADA": "CA", "GERMANY": "DE", "JAPAN": "JP", "FRANCE": "FR", "ITALY": "IT",
    "UNITED KINGDOM": "GB", "UK": "GB", "GREAT BRITAIN": "GB",
    "SWITZERLAND": "CH", "SWEDEN": "SE", "NETHERLANDS": "NL",
    "THE NETHERLANDS": "NL", "BELGIUM": "BE", "AUSTRIA": "AT",
    "IRELAND": "IE", "SOUTH KOREA": "KR", "KOREA": "KR", "CHINA": "CN",
    "TAIWAN": "TW", "INDIA": "IN", "SPAIN": "ES", "DENMARK": "DK",
    "FINLAND": "FI", "NORWAY": "NO", "SINGAPORE": "SG", "PORTUGAL": "PT",
    "ISRAEL": "IL", "AUSTRALIA": "AU", "BRAZIL": "BR", "MEXICO": "MX",
    "THAILAND": "TH", "SAUDI ARABIA": "SA", "TURKEY": "TR", "UAE": "AE",
    "LUXEMBOURG": "LU", "POLAND": "PL", "CZECHIA": "CZ", "CZECH REPUBLIC": "CZ",
}

COUNTRY_LABELS = {
    "JP": "Japan", "DE": "Germany", "FR": "France", "GB": "United Kingdom",
    "SE": "Sweden", "CH": "Switzerland", "CA": "Canada", "IE": "Ireland",
    "IT": "Italy", "KR": "South Korea", "NL": "Netherlands", "BE": "Belgium",
    "AT": "Austria", "CN": "China", "TW": "Taiwan", "IN": "India", "ES": "Spain",
    "DK": "Denmark", "FI": "Finland", "NO": "Norway", "SG": "Singapore",
    "PT": "Portugal", "MX": "Mexico", "BR": "Brazil", "SA": "Saudi Arabia",
    "TH": "Thailand", "AU": "Australia", "IL": "Israel", "TR": "Turkey",
    "AE": "UAE", "LU": "Luxembourg", "PL": "Poland", "CZ": "Czechia",
    "DACH_SUFFIX": "DACH (DE/AT/CH legal suffix)",
    "UK_IE_SUFFIX": "UK/IE/Channel Islands (plc legal suffix)",
    "EAST_ASIA_SUFFIX": "East Asia (Co., Ltd. suffix)",
    "NL_BE_SUFFIX": "NL/BE (B.V./N.V. suffix)",
    "EU_SA_SUFFIX": "EU/LatAm (S.A. suffix)",
}

EXCHANGE_TO_COUNTRY = [
    (re.compile(r"\b(TSE|TYO|JPX)\b", re.I), "JP"),
    (re.compile(r"\b(XETRA|FWB|ETR)\b", re.I), "DE"),
    (re.compile(r"\b(SIX|SWX)\b", re.I), "CH"),
    (re.compile(r"\b(EURONEXT\s+PARIS|EPA)\b", re.I), "FR"),
    (re.compile(r"\b(STO|OMX)\b", re.I), "SE"),
    (re.compile(r"\b(KRX|KOSPI)\b", re.I), "KR"),
    (re.compile(r"\b(TSX)\b", re.I), "CA"),
    (re.compile(r"\b(LSE|LON)\b", re.I), "GB"),
    (re.compile(r"\b(NSE|BSE)\b", re.I), "IN"),
]

# Non-word trailing dots defeat \b after S.p.A./S.r.l./B.V./N.V./S.A.; requiring
# a preceding non-whitespace token + space prevents start-of-string prefixes
# ("AB Plastics", "AG Products", "PLC Holdings") and "S.A." inside "U.S.A.".
_SFX_L = r"(?<=\S\s)"
_SFX_R = r"(?=$|[,;])"
_SFX_R_DACH = r"(?=$|[,;]|\s+[&+]\s+Co\.\s+K(?:G|GaA)\b)"

LEGAL_SUFFIX_RULES: list[tuple[re.Pattern[str], str]] = [
    (re.compile(rf"{_SFX_L}(?:GmbH|KGaA|AG){_SFX_R_DACH}"), "DACH_SUFFIX"),
    (re.compile(rf"{_SFX_L}(?:S\.r\.l\.|S\.p\.A\.){_SFX_R}", re.I), "IT"),
    (re.compile(rf"{_SFX_L}(?:A/S|ApS){_SFX_R}"), "DK"),
    (re.compile(rf"{_SFX_L}AB{_SFX_R}"), "SE"),
    (re.compile(rf"{_SFX_L}(?:B\.V\.|N\.V\.){_SFX_R}"), "NL_BE_SUFFIX"),
    (re.compile(rf"{_SFX_L}plc{_SFX_R}", re.I), "UK_IE_SUFFIX"),
    (re.compile(rf"{_SFX_L}S\.A\.{_SFX_R}"), "EU_SA_SUFFIX"),
    (re.compile(rf"{_SFX_L}Co\.,\s*Ltd\.{_SFX_R}", re.I), "EAST_ASIA_SUFFIX"),
]

JV_PATTERN = re.compile(
    r"\b(?:joint\s+venture|jv|no\s+single\s+ultimate\s+parent)\b|\(50%\)|\b50\s*/\s*50\b",
    re.I,
)
AMBIGUOUS_PATTERN = re.compile(
    r"\b(?:represented\s+principals?|spin-?off|spinoff|acquisition\s+agreed|co-?owned|consortium|formerly\s+owned|divested)\b",
    re.I,
)

# Guard against multi-word US place names ("New Mexico") and require a corporate
# noun/suffix immediately after an unparenthesized country name.
_CORP_NAME_COUNTRY_PATTERNS: list[tuple[re.Pattern[str], str]] = [
    (
        re.compile(
            rf"(?:^|(?<![A-Za-z]))(?<!New\s){re.escape(name)}\s+"
            r"(?:Inc\.?|Corp\.?|Corporation|Co\.?|Company|Ltd\.?|Limited|plc|"
            r"GmbH|AG|SE|S\.A\.|B\.V\.|N\.V\.|S\.p\.A\.|S\.r\.l\.|A/S|ApS|AB|"
            r"Holdings?|Technologies|Engineering|Industries|Resources|Steel|Jushi)\b",
            re.I,
        ),
        code,
    )
    for name, code in sorted(ISO_NAME_NORMALIZE.items(), key=lambda kv: -len(kv[0]))
]

REQUIRED_ORG_COLS = {
    "org_id", "legal_name", "status", "hq_country", "hq_state",
    "parent_org_id", "ultimate_parent_name", "stock_ticker",
    "verification_tier", "last_verified",
}
REQUIRED_SITE_COLS = {
    "site_id", "org_id", "operating_status", "country", "state",
    "county", "verification_tier", "last_verified",
}


def normalize_country_code(raw: str) -> str:
    val = (raw or "").strip()
    if not val:
        return ""
    up = val.upper()
    if up in US_COUNTRY_TOKENS:
        return "US"
    if len(up) == 2 and up.isalpha():
        return up
    return ISO_NAME_NORMALIZE.get(up, up)


def classify_ownership(org: dict[str, str], all_orgs: dict[str, dict[str, str]]) -> dict[str, str]:
    """Classify an active org's ownership strictly from canonical Atlas columns.

    Returns dict with keys: status, country_code, attribution_basis, parent_label.
    Status values: foreign_detected, joint_venture, ambiguous_or_unverified,
    stated_domestic, parent_unstated, unknown.
    """
    legal_name = org.get("legal_name", "")
    up = (org.get("ultimate_parent_name") or "").strip()
    tk = (org.get("stock_ticker") or "").strip()

    # 1. Direct non-US hq_country
    hc = normalize_country_code(org.get("hq_country", ""))
    if hc and hc != "US":
        return _result("foreign_detected", hc, "direct_hq_country", legal_name)

    # 2. Follow parent_org_id chain to root (cycle-safe)
    root = _find_parent_root(org, all_orgs)
    has_us_parent_edge = False
    if root and root.get("org_id") != org.get("org_id"):
        rc = normalize_country_code(root.get("hq_country", ""))
        if rc and rc != "US":
            return _result("foreign_detected", rc, "parent_org_hq_country", root.get("legal_name", ""))
        has_us_parent_edge = True

    # 3. Joint ventures & ambiguous/non-parent text BEFORE any country/suffix rule
    if up:
        if JV_PATTERN.search(up):
            return _result("joint_venture", "", "joint_venture_text", up)
        if AMBIGUOUS_PATTERN.search(up):
            return _result("ambiguous_or_unverified", "", "ambiguous_ownership_text", up)
        outside_parens = re.sub(r"\([^)]*\)", "", up)
        if re.search(r"\s/\s|;", outside_parens):
            return _result("ambiguous_or_unverified", "", "dual_or_multi_parent_text", up)

    # 4. Explicit country tags in ultimate_parent_name (parenthetical or corp name)
    if up:
        tags = _extract_explicit_country_tags(up)
        non_us = {t for t in tags if t != "US"}
        if len(non_us) > 1:
            return _result("ambiguous_or_unverified", "", "multiple_country_tags", up)
        if len(non_us) == 1:
            code = next(iter(non_us))
            return _result("foreign_detected", code, "explicit_parent_country_tag", up)

    # 5. Foreign exchange tag on stock_ticker
    if tk:
        for pat, code in EXCHANGE_TO_COUNTRY:
            if pat.search(tk):
                return _result("foreign_detected", code, "foreign_exchange_ticker", up or legal_name)

    # 6. Explicit non-US corporate legal suffix on ultimate_parent_name
    if up:
        suffix_code = _classify_legal_suffix(up)
        if suffix_code:
            return _result("foreign_detected", suffix_code, "legal_suffix", up)

    # 7. Explicit trailing US parenthetical (e.g. "(USA)", "(New Mexico, USA)")
    if up and "US" in _extract_explicit_country_tags(up):
        return _result("stated_domestic", "US", "explicit_us_parent_tag", up)

    # 8. Parent recorded without nationality signal vs. no parent/foreign-HQ evidence
    if up or has_us_parent_edge:
        return _result("parent_unstated", "", "parent_recorded_country_unstated", up or (root.get("legal_name", "") if root else ""))

    return _result("unknown", "", "no_parent_or_foreign_hq_evidence", legal_name)


def infer_fdi_country(org: dict[str, str], all_orgs: dict[str, dict[str, str]]) -> tuple[str, str, str]:
    """Return (country_code, attribution_basis, parent_label) for foreign_detected orgs, else ('', '', '')."""
    res = classify_ownership(org, all_orgs)
    if res["status"] == "foreign_detected":
        return (res["country_code"], res["attribution_basis"], res["parent_label"])
    return ("", "", "")


def build_rotation_schedule(
    active_orgs: dict[str, dict[str, str]],
    pic18_org_ids: set[str],
    ohio_org_ids: set[str],
    member_org_ids: set[str],
    start_year: int = 2027,
) -> list[dict[str, str]]:
    """Assign every active org to 1 of 12 balanced monthly rotation slots (oldest + highest priority first)."""
    tier_rank = {"A": 0, "B": 1, "C": 2, "U": 3}

    def sort_key(oid: str) -> tuple:
        o = active_orgs[oid]
        is_watch = 0 if (o.get("monitor_watch") or "").lower() == "true" else 1
        is_member = 0 if (oid in member_org_ids or (o.get("pic_member") or "").lower() == "true") else 1
        geo = 0 if oid in pic18_org_ids else (1 if oid in ohio_org_ids else 2)
        tr = tier_rank.get(o.get("verification_tier", "U"), 3)
        lv = o.get("last_verified") or "0000-00-00"
        return (is_watch, is_member, geo, tr, lv, oid)

    ordered = sorted(active_orgs.keys(), key=sort_key)
    n = len(ordered)
    schedule: list[dict[str, str]] = []
    for idx, oid in enumerate(ordered):
        month_idx = min(11, (idx * 12) // max(1, n))
        slot = f"{start_year}-{month_idx + 1:02d}"
        o = active_orgs[oid]
        cohort = (
            "WATCH_OR_MEMBER"
            if (oid in member_org_ids or (o.get("monitor_watch") or "").lower() == "true")
            else ("PIC_18" if oid in pic18_org_ids else ("OHIO_OTHER" if oid in ohio_org_ids else "NATIONAL"))
        )
        schedule.append({
            "rotation_month": slot,
            "org_id": oid,
            "legal_name": o.get("legal_name", ""),
            "hq_state": o.get("hq_state", ""),
            "cohort": cohort,
            "verification_tier": o.get("verification_tier", ""),
            "last_verified": o.get("last_verified", ""),
            "monitor_watch": (o.get("monitor_watch") or "").lower(),
        })
    return schedule


def analyze_repo(repo_root: str) -> dict[str, Any]:
    all_orgs = _load_csv_shards(repo_root, "organizations_*.csv", REQUIRED_ORG_COLS, key_col="org_id")
    members = _load_members(repo_root)
    all_site_rows = _load_csv_rows(repo_root, "sites_*.csv", REQUIRED_SITE_COLS)

    active_orgs = {k: v for k, v in all_orgs.items() if v.get("status") == "active"}
    active_sites = [r for r in all_site_rows if r.get("operating_status") == "active"]

    us_sites = [s for s in active_sites if normalize_country_code(s.get("country", "")) == "US"]
    non_us_sites = [s for s in active_sites if normalize_country_code(s.get("country", "")) != "US"]
    non_us_by_country = Counter(normalize_country_code(s.get("country", "")) or "BLANK" for s in non_us_sites)

    oh_sites = [s for s in us_sites if s.get("state") == "OH"]
    pic18_sites = [s for s in oh_sites if s.get("county") in PIC18_COUNTIES]
    oh_tiers = _tier_breakdown(oh_sites)
    pic18_tiers = _tier_breakdown(pic18_sites)

    ohio_oids = {s["org_id"] for s in oh_sites}
    pic18_oids = {s["org_id"] for s in pic18_sites}

    # Ownership classification across all active orgs
    ownership_map: dict[str, dict[str, str]] = {}
    status_counts: Counter[str] = Counter()
    basis_counts: Counter[str] = Counter()
    for oid, o in active_orgs.items():
        res = classify_ownership(o, all_orgs)
        ownership_map[oid] = res
        status_counts[res["status"]] += 1
        if res["status"] == "foreign_detected":
            basis_counts[res["attribution_basis"]] += 1

    # Ohio active-site owner coverage (include non-active / missing owner IDs so totals reconcile)
    oh_owner_status: Counter[str] = Counter()
    for oid in ohio_oids:
        if oid in ownership_map:
            oh_owner_status[ownership_map[oid]["status"]] += 1
        else:
            oh_owner_status["non_active_or_missing_org"] += 1
    oh_no_parent_cols = [
        oid for oid in ohio_oids
        if oid in active_orgs
        and not (active_orgs[oid].get("ultimate_parent_name") or "").strip()
        and not (active_orgs[oid].get("parent_org_id") or "").strip()
    ]
    oh_no_parent_non_us_hq = sum(
        1 for oid in oh_no_parent_cols
        if normalize_country_code(active_orgs[oid].get("hq_country", "")) not in ("", "US")
    )

    # Aggregate detected foreign-owned active US sites (US, OH, PIC-18)
    us_by_country: Counter[str] = Counter()
    oh_by_country: Counter[str] = Counter()
    pic18_by_country: Counter[str] = Counter()
    oh_fdi_sites: list[dict[str, str]] = []
    oh_parent_counts: Counter[tuple[str, str]] = Counter()
    oh_site_status_counts: Counter[str] = Counter()

    for s in us_sites:
        oid = s["org_id"]
        res = ownership_map.get(oid)
        if not res:
            if s.get("state") == "OH":
                oh_site_status_counts["non_active_or_missing_org"] += 1
            continue
        if s.get("state") == "OH":
            oh_site_status_counts[res["status"]] += 1
        if res["status"] != "foreign_detected":
            continue
        cc = res["country_code"]
        plabel = res["parent_label"]
        us_by_country[cc] += 1
        if s.get("state") == "OH":
            oh_by_country[cc] += 1
            oh_parent_counts[(plabel, cc)] += 1
            in_p18 = s.get("county") in PIC18_COUNTIES
            if in_p18:
                pic18_by_country[cc] += 1
            oh_fdi_sites.append({
                "site_id": s["site_id"],
                "org_id": oid,
                "legal_name": active_orgs[oid]["legal_name"],
                "parent_label": plabel,
                "country_code": cc,
                "country_name": COUNTRY_LABELS.get(cc, cc),
                "attribution_basis": res["attribution_basis"],
                "city": s.get("city", ""),
                "county": s.get("county", ""),
                "in_pic18": "true" if in_p18 else "false",
                "ring": s.get("ring_primary", ""),
                "size_band": s.get("employee_band_site", ""),
                "verification_tier": s.get("verification_tier", ""),
            })

    # Freshness distribution & 12-month rotation
    org_lv = Counter((o.get("last_verified") or "blank")[:7] for o in active_orgs.values())
    all_site_lv = Counter((s.get("last_verified") or "blank")[:7] for s in active_sites)
    us_site_lv = Counter((s.get("last_verified") or "blank")[:7] for s in us_sites)
    rotation = build_rotation_schedule(active_orgs, pic18_oids, ohio_oids, members)
    overdue_over_12m = _count_overdue_over_12_months(rotation)

    rot_by_month: dict[str, dict[str, int]] = {}
    for row in rotation:
        m = rot_by_month.setdefault(
            row["rotation_month"],
            {"total": 0, "WATCH_OR_MEMBER": 0, "PIC_18": 0, "OHIO_OTHER": 0, "NATIONAL": 0, "tier_A": 0},
        )
        m["total"] += 1
        m[row["cohort"]] += 1
        if row["verification_tier"] == "A":
            m["tier_A"] += 1

    intl_org_count = sum(
        1 for o in active_orgs.values()
        if normalize_country_code(o.get("hq_country", "")) not in ("", "US")
    )
    ambiguous_examples = [
        {"org_id": oid, "status": res["status"], "basis": res["attribution_basis"], "label": res["parent_label"]}
        for oid, res in sorted(ownership_map.items())
        if res["status"] in ("joint_venture", "ambiguous_or_unverified")
    ]

    return {
        "active_orgs": len(active_orgs),
        "active_sites_all": len(active_sites),
        "active_sites_us": len(us_sites),
        "active_sites_non_us": len(non_us_sites),
        "active_sites_non_us_by_country": dict(sorted(non_us_by_country.items())),
        "oh_active_sites": len(oh_sites),
        "oh_tiers": oh_tiers,
        "pic18_active_sites": len(pic18_sites),
        "pic18_tiers": pic18_tiers,
        "oh_owner_orgs": len(ohio_oids),
        "oh_owners_no_parent_cols": len(oh_no_parent_cols),
        "oh_owners_no_parent_non_us_hq": oh_no_parent_non_us_hq,
        "fdi": {
            "fdi_active_orgs": status_counts["foreign_detected"],
            "intl_hq_active_orgs": intl_org_count,
            "org_status_counts": dict(sorted(status_counts.items())),
            "oh_owner_status_counts": dict(sorted(oh_owner_status.items())),
            "oh_site_status_counts": dict(sorted(oh_site_status_counts.items())),
            "us_fdi_sites": sum(us_by_country.values()),
            "oh_fdi_sites_total": sum(oh_by_country.values()),
            "pic18_fdi_sites_total": sum(pic18_by_country.values()),
            "basis_counts": dict(sorted(basis_counts.items())),
            "by_country": [
                {
                    "code": cc,
                    "country": COUNTRY_LABELS.get(cc, cc),
                    "us_sites": us_by_country[cc],
                    "oh_sites": oh_by_country[cc],
                    "pic18_sites": pic18_by_country[cc],
                }
                for cc, _ in us_by_country.most_common()
            ],
            "top_oh_parents": [
                {"parent": p, "code": cc, "country": COUNTRY_LABELS.get(cc, cc), "oh_sites": cnt}
                for (p, cc), cnt in oh_parent_counts.most_common(25)
            ],
            "jv_and_ambiguous_orgs": ambiguous_examples,
            "oh_sites": oh_fdi_sites,
        },
        "freshness": {
            "org_last_verified_ym": dict(sorted(org_lv.items())),
            "all_site_last_verified_ym": dict(sorted(all_site_lv.items())),
            "us_site_last_verified_ym": dict(sorted(us_site_lv.items())),
            "overdue_over_12_months": overdue_over_12m,
            "rotation_summary": rot_by_month,
            "rotation_rows": rotation,
        },
    }


def render_markdown(data: dict[str, Any]) -> str:
    fdi = data["fdi"]
    fr = data["freshness"]
    oct_orgs = fr["org_last_verified_ym"].get("2026-10", 0)
    oct_pct = round(100.0 * oct_orgs / max(1, data["active_orgs"]), 1)
    oh_tiers = data["oh_tiers"]
    pic18_tiers = data["pic18_tiers"]
    org_sc = fdi["org_status_counts"]
    oh_own_sc = fdi["oh_owner_status_counts"]
    oh_site_sc = fdi["oh_site_status_counts"]
    non_us_desc = ", ".join(f"{cnt} `{cc}`" for cc, cnt in data["active_sites_non_us_by_country"].items())
    overdue = fr["overdue_over_12_months"]
    overdue_desc = ", ".join(f"{cnt} checked `{ym}`" for ym, cnt in sorted(overdue["by_last_verified_ym"].items()))

    oh_no_parent_unknown = data["oh_owners_no_parent_cols"] - data["oh_owners_no_parent_non_us_hq"]
    oh_unknown_pct = round(100.0 * oh_own_sc.get("unknown", 0) / max(1, data["oh_owner_orgs"]), 1)

    lines = [
        "# Ohio Foreign Direct Investment (FDI) View & 12-Month Staggered Re-Verification Schedule",
        "",
        (
            f"**Date:** 2026-12-26 | **Scope:** Active Atlas organizations (`status=active`, `{data['active_orgs']:,}`) "
            f"and active establishments (`operating_status=active`, `{data['active_sites_all']:,}` total = "
            f"`{data['active_sites_us']:,}` US [`country=US`] + `{data['active_sites_non_us']}` non-US [{non_us_desc}]). "
            f"Active US Ohio sites: **`{data['oh_active_sites']:,}`** (`{oh_tiers['tiers_a_c']:,}` Tiers A–C "
            f"[A:{oh_tiers['A']}, B:{oh_tiers['B']}, C:{oh_tiers['C']}] + `{oh_tiers['U']}` Tier U unverified). "
            f"Active US PIC-18 sites: **`{data['pic18_active_sites']:,}`** (`{pic18_tiers['tiers_a_c']:,}` Tiers A–C "
            f"[A:{pic18_tiers['A']}, B:{pic18_tiers['B']}, C:{pic18_tiers['C']}] + `{pic18_tiers['U']}` Tier U unverified). "
            "Addresses `IDEAS_AND_RESOURCES.md` **D-07** (FDI view) and **C-01** (Staggered re-verification rotation)."
        ),
        "",
        "## 1. Foreign Direct Investment (FDI) — Evidence-Only Attribution (IDEA D-07)",
        "",
        (
            "Ownership is classified **strictly from canonical Atlas columns** (`hq_country`, `parent_org_id` chain, "
            "`ultimate_parent_name` explicit country tags / legal suffixes, and `stock_ticker` foreign-exchange tags). "
            "No external or hardcoded company-nationality list is used (AGENTS.md §4). Because most Ohio owners lack "
            "parent/ultimate-parent evidence in the Atlas, **no percentage share of Ohio sites is reported** — unknown "
            "ownership is never treated as domestic."
        ),
        "",
        "### Ownership Classification Coverage (Active Orgs, Ohio Owners, and Active Ohio Sites)",
        "",
        "| Ownership Class | Active Orgs (all) | Ohio Active-Site Owner Orgs | Active US Ohio Sites |",
        "| :--- | ---: | ---: | ---: |",
        f"| Detected foreign-owned (`foreign_detected`) | {org_sc.get('foreign_detected', 0):,} | {oh_own_sc.get('foreign_detected', 0):,} | {oh_site_sc.get('foreign_detected', 0):,} |",
        f"| Stated domestic (`stated_domestic`, explicit trailing US parent tag) | {org_sc.get('stated_domestic', 0):,} | {oh_own_sc.get('stated_domestic', 0):,} | {oh_site_sc.get('stated_domestic', 0):,} |",
        f"| Joint venture (`joint_venture`) | {org_sc.get('joint_venture', 0):,} | {oh_own_sc.get('joint_venture', 0):,} | {oh_site_sc.get('joint_venture', 0):,} |",
        f"| Ambiguous / unverified (`ambiguous_or_unverified`) | {org_sc.get('ambiguous_or_unverified', 0):,} | {oh_own_sc.get('ambiguous_or_unverified', 0):,} | {oh_site_sc.get('ambiguous_or_unverified', 0):,} |",
        f"| Parent recorded, country unstated (`parent_unstated`) | {org_sc.get('parent_unstated', 0):,} | {oh_own_sc.get('parent_unstated', 0):,} | {oh_site_sc.get('parent_unstated', 0):,} |",
        f"| Unknown — no parent/foreign-HQ evidence (`unknown`) | {org_sc.get('unknown', 0):,} | {oh_own_sc.get('unknown', 0):,} ({oh_unknown_pct}%) | {oh_site_sc.get('unknown', 0):,} |",
        f"| Owner org not `status=active` or missing from org shards | — | {oh_own_sc.get('non_active_or_missing_org', 0):,} | {oh_site_sc.get('non_active_or_missing_org', 0):,} |",
        f"| **Total** | **{data['active_orgs']:,}** | **{data['oh_owner_orgs']:,}** | **{data['oh_active_sites']:,}** |",
        "",
        (
            f"- **Detected foreign-owned minimum (Atlas-sourced only):** **`{fdi['fdi_active_orgs']}`** active organizations "
            f"owning **`{fdi['us_fdi_sites']}`** active US sites (`country=US`), **`{fdi['oh_fdi_sites_total']}`** active US Ohio sites, "
            f"and **`{fdi['pic18_fdi_sites_total']}`** active US PIC-18 sites."
        ),
        (
            f"- **Missing-evidence floor:** Of **`{data['oh_owner_orgs']:,}`** Ohio active-site owner IDs "
            f"(`{data['oh_owner_orgs'] - oh_own_sc.get('non_active_or_missing_org', 0):,}` with `status=active` + "
            f"`{oh_own_sc.get('non_active_or_missing_org', 0)}` non-active or missing from org shards), "
            f"**`{data['oh_owners_no_parent_cols']:,}`** active owner IDs carry neither `ultimate_parent_name` nor `parent_org_id` "
            f"(`{oh_no_parent_unknown:,}` with blank or `US` `hq_country`, plus `{data['oh_owners_no_parent_non_us_hq']}` with non-US `hq_country`). "
            f"Another `{oh_own_sc.get('parent_unstated', 0):,}` active Ohio owner IDs name a parent without an Atlas country tag, legal suffix, or foreign-exchange ticker."
        ),
        (
            f"- **Structural data gap (`IDEA D-07`):** Only **`{fdi['intl_hq_active_orgs']}`** active organizations currently have a "
            f"non-US `hq_country`; `foreign_detected` attribution basis counts: `{json.dumps(fdi['basis_counts'])}`. "
            "Minting sourced `organizations_INTL.csv` parent rows with `parent_org_id` edges remains the way to measure true FDI share."
        ),
        (
            "- **Legal domicile vs. operating HQ caveat:** Legal-form suffixes (`plc`, `S.A.`, `B.V.`, `N.V.`, `AG`, `GmbH`, `Co., Ltd.`) "
            "indicate foreign incorporation conventions only and do not establish operating headquarters or distinguish countries within a "
            "suffix group (for example, `STERIS plc` is matched by `plc` as `UK_IE_SUFFIX` while Atlas subsidiary records list Mentor, OH)."
        ),
        "",
        "### Active US Polymer Establishments by Detected Foreign Parent Country / Suffix Class",
        "",
        "| Country / Legal-Suffix Class | Active US Sites | Active Ohio Sites | Active PIC-18 Sites |",
        "| :--- | ---: | ---: | ---: |",
    ]
    for row in fdi["by_country"][:20]:
        lines.append(
            f"| {row['country']} (`{row['code']}`) | {row['us_sites']} | {row['oh_sites']} | {row['pic18_sites']} |"
        )

    lines += [
        "",
        "### Top Detected Foreign Parent Groups Operating Active US Ohio Polymer Sites",
        "",
        "| Parent / Group (from Atlas columns) | Country / Class | Active Ohio Sites |",
        "| :--- | :--- | ---: |",
    ]
    for row in fdi["top_oh_parents"][:20]:
        lines.append(f"| {row['parent']} | {row['country']} (`{row['code']}`) | {row['oh_sites']} |")

    lines += [
        "",
        "### Joint Ventures & Ambiguous Ownership Excluded from Single-Country FDI",
        "",
        (
            f"`{org_sc.get('joint_venture', 0)}` `joint_venture` and `{org_sc.get('ambiguous_or_unverified', 0)}` "
            "`ambiguous_or_unverified` active organizations are excluded from single-country foreign counts "
            "(including 50/50 JVs, represented principals, spin-offs, pending acquisitions, and dual/multi-parent text)."
        ),
        "",
        "## 2. Freshness Cliff Audit & 12-Month Staggered Re-Verification Schedule (IDEA C-01)",
        "",
        (
            f"- **The cliff (org vs. site denominators):** **`{oct_orgs:,}` of `{data['active_orgs']:,}` active organizations "
            f"(`{oct_pct}%`)** carry `last_verified` in **`2026-10`**. At the **site** level, "
            f"`{fr['us_site_last_verified_ym'].get('2026-10', 0):,}` of `{data['active_sites_us']:,}` active US sites "
            f"(plus `{fr['all_site_last_verified_ym'].get('2026-10', 0) - fr['us_site_last_verified_ym'].get('2026-10', 0)}` non-US "
            f"= `{fr['all_site_last_verified_ym'].get('2026-10', 0):,}` of `{data['active_sites_all']:,}` total active sites) "
            "carry `last_verified` in `2026-10`. Note that the rotation table schedules **organizations**, not sites."
        ),
        (
            f"- **Rotation >12-month spillover gap:** Because the schedule orders by priority cohort before `last_verified`, "
            f"**`{overdue['total']}` active organizations** are scheduled more than 12 months after their `last_verified` month "
            f"({overdue_desc}). Re-sorting by `last_verified` month first would eliminate this spillover but would push some "
            "`WATCH_OR_MEMBER` and `PIC_18` records out of Q1 2027."
        ),
        (
            "- **Staggered rotation design:** Every active organization is deterministically assigned to one of 12 balanced "
            "monthly batches (`2027-01` through `2027-12`, 407–408 orgs/month = 1/12th of active orgs), ordered strictly by: "
            "`monitor_watch=true` → PIC Members → PIC-18 → Rest of Ohio → National, and within each cohort by "
            "`Tier A → B → C → U` and oldest `last_verified` first."
        ),
        "",
        "| Rotation Month | Total Orgs | Watch / PIC Members | PIC-18 Non-Members | Other Ohio | National | Tier A Included |",
        "| :--- | ---: | ---: | ---: | ---: | ---: | ---: |",
    ]
    for month, stats in sorted(fr["rotation_summary"].items()):
        lines.append(
            f"| `{month}` | {stats['total']} | {stats['WATCH_OR_MEMBER']} | {stats['PIC_18']} | "
            f"{stats['OHIO_OTHER']} | {stats['NATIONAL']} | {stats['tier_A']} |"
        )

    lines += [
        "",
        "## 3. Reproduction",
        "",
        "```bash",
        "python3 scripts/test_fdi_and_freshness.py",
        "python3 scripts/build_fdi_and_freshness_brief.py --repo-root . --out-md docs/reviews/OHIO_FDI_AND_FRESHNESS_BRIEF_2026-12-26.md --check",
        "```",
        "",
    ]
    return "\n".join(lines)


def _result(status: str, country_code: str, basis: str, parent_label: str) -> dict[str, str]:
    return {
        "status": status,
        "country_code": country_code,
        "attribution_basis": basis,
        "parent_label": parent_label,
    }


def _find_parent_root(org: dict[str, str], all_orgs: dict[str, dict[str, str]]) -> dict[str, str] | None:
    seen: set[str] = set()
    cur = org.get("org_id", "")
    while cur and cur not in seen:
        seen.add(cur)
        o = all_orgs.get(cur)
        if not o:
            break
        par = (o.get("parent_org_id") or "").strip()
        if par and par in all_orgs:
            cur = par
        else:
            break
    return all_orgs.get(cur)


def _extract_explicit_country_tags(text: str) -> set[str]:
    """Extract normalized country codes from explicit parenthetical or corporate-name tags only.

    Emits "US" only from a trailing headquarters parenthetical at end of string
    (e.g. "Acme Corp (USA)" or "Acme Corp (New Mexico, USA)"), never from
    mid-name corporate designations such as "(U.S.A.), Inc." or "USA Inc".
    """
    found: set[str] = set()
    stripped = text.strip()
    for match in re.finditer(r"\(([^)]*)\)", stripped):
        is_trailing = match.end() == len(stripped)
        for clause in match.group(1).split(";"):
            parts = [p.strip() for p in clause.split(",") if p.strip()]
            if not parts:
                continue
            last_up = parts[-1].upper()
            if last_up in US_STATE_CODES and len(parts) >= 2:
                continue
            if last_up in US_COUNTRY_TOKENS:
                if is_trailing:
                    found.add("US")
            elif last_up in ISO_NAME_NORMALIZE:
                found.add(ISO_NAME_NORMALIZE[last_up])

    outside = re.sub(r"\([^)]*\)", "", stripped)
    for pat, code in _CORP_NAME_COUNTRY_PATTERNS:
        if pat.search(outside):
            found.add(code)
    return found


def _classify_legal_suffix(text: str) -> str:
    outside = re.sub(r"\s+", " ", re.sub(r"\([^)]*\)", "", text)).strip()
    for pat, code in LEGAL_SUFFIX_RULES:
        if pat.search(outside):
            return code
    return ""


def _tier_breakdown(sites: list[dict[str, str]]) -> dict[str, int]:
    counts = Counter((s.get("verification_tier") or "U").strip() or "U" for s in sites)
    out = {t: counts.get(t, 0) for t in ("A", "B", "C", "U")}
    out["tiers_a_c"] = out["A"] + out["B"] + out["C"]
    return out


def _count_overdue_over_12_months(rotation: list[dict[str, str]]) -> dict[str, Any]:
    by_ym: Counter[str] = Counter()
    for row in rotation:
        lv = (row.get("last_verified") or "")[:7]
        rm = (row.get("rotation_month") or "")[:7]
        if len(lv) == 7 and lv[4] == "-" and len(rm) == 7 and rm[4] == "-":
            gap = (int(rm[:4]) * 12 + int(rm[5:7])) - (int(lv[:4]) * 12 + int(lv[5:7]))
            if gap > 12:
                by_ym[lv] += 1
    return {"total": sum(by_ym.values()), "by_last_verified_ym": dict(sorted(by_ym.items()))}


def _load_csv_shards(
    repo_root: str, pattern: str, required_cols: set[str], key_col: str
) -> dict[str, dict[str, str]]:
    paths = sorted(glob.glob(os.path.join(repo_root, "data", pattern)))
    if not paths:
        raise FileNotFoundError(f"No CSV shards matched data/{pattern} under {repo_root}")
    out: dict[str, dict[str, str]] = {}
    for p in paths:
        with open(p, newline="", encoding="utf-8") as f:
            reader = csv.DictReader(f)
            missing = required_cols - set(reader.fieldnames or [])
            if missing:
                raise ValueError(f"{p} missing required columns: {sorted(missing)}")
            for r in reader:
                out[r[key_col]] = r
    return out


def _load_csv_rows(repo_root: str, pattern: str, required_cols: set[str]) -> list[dict[str, str]]:
    paths = sorted(glob.glob(os.path.join(repo_root, "data", pattern)))
    if not paths:
        raise FileNotFoundError(f"No CSV shards matched data/{pattern} under {repo_root}")
    rows: list[dict[str, str]] = []
    for p in paths:
        with open(p, newline="", encoding="utf-8") as f:
            reader = csv.DictReader(f)
            missing = required_cols - set(reader.fieldnames or [])
            if missing:
                raise ValueError(f"{p} missing required columns: {sorted(missing)}")
            rows.extend(reader)
    return rows


def _load_members(repo_root: str) -> set[str]:
    path = os.path.join(repo_root, "data", "members.csv")
    if not os.path.isfile(path):
        raise FileNotFoundError(f"Missing required file: {path}")
    members: set[str] = set()
    with open(path, newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        if "org_id" not in set(reader.fieldnames or []):
            raise ValueError(f"{path} missing required column: org_id")
        for r in reader:
            if r.get("org_id"):
                members.add(r["org_id"])
    return members


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Build Ohio/US FDI View & 12-month staggered freshness rotation brief")
    ap.add_argument("--repo-root", default=".")
    ap.add_argument("--out-md", required=True)
    ap.add_argument("--out-json", default="")
    ap.add_argument("--out-rotation-csv", default="")
    ap.add_argument("--check", action="store_true", help="Verify existing --out-md matches freshly generated output")
    args = ap.parse_args(argv)

    data = analyze_repo(args.repo_root)
    md = render_markdown(data)

    if args.check:
        if not os.path.isfile(args.out_md):
            print(f"CHECK FAILED: missing output file {args.out_md}", file=sys.stderr)
            return 1
        with open(args.out_md, encoding="utf-8") as f:
            existing = f.read()
        if existing != md:
            print(f"CHECK FAILED: {args.out_md} differs from freshly generated output", file=sys.stderr)
            return 1
        print(f"CHECK PASSED: {args.out_md} matches freshly generated output")
        return 0

    os.makedirs(os.path.dirname(os.path.abspath(args.out_md)), exist_ok=True)
    with open(args.out_md, "w", encoding="utf-8") as f:
        f.write(md)

    if args.out_json:
        os.makedirs(os.path.dirname(os.path.abspath(args.out_json)), exist_ok=True)
        compact = dict(data)
        compact["freshness"] = {k: v for k, v in data["freshness"].items() if k != "rotation_rows"}
        with open(args.out_json, "w", encoding="utf-8") as f:
            json.dump(compact, f, indent=2)

    if args.out_rotation_csv:
        rows = data["freshness"]["rotation_rows"]
        if not rows:
            raise ValueError("Refusing to write empty rotation CSV")
        os.makedirs(os.path.dirname(os.path.abspath(args.out_rotation_csv)), exist_ok=True)
        with open(args.out_rotation_csv, "w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=list(rows[0].keys()), lineterminator="\n")
            w.writeheader()
            w.writerows(rows)

    print(
        f"Wrote FDI & Freshness brief -> {args.out_md} "
        f"(foreign_detected: {data['fdi']['fdi_active_orgs']} orgs / "
        f"{data['fdi']['oh_fdi_sites_total']} OH US sites / {data['fdi']['us_fdi_sites']} US sites; "
        f"Rotation: {len(data['freshness']['rotation_rows'])} active orgs across 12 months)"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
