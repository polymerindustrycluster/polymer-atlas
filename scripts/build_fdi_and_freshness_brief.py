#!/usr/bin/env python3
"""Build Ohio/US Foreign Direct Investment (IDEA D-07) & 12-Month Staggered
Re-Verification Rotation Brief (IDEA C-01) from canonical Polymer Atlas CSVs.

Read-only against canonical data/. Outputs a dated Markdown brief, optional JSON
metrics, and optional 12-month staggered rotation CSV.
"""

from __future__ import annotations

import argparse
import csv
import glob
import json
import os
import re
from collections import Counter
from typing import Any

PIC18_COUNTIES = {
    "Ashland", "Ashtabula", "Columbiana", "Cuyahoga", "Erie", "Geauga",
    "Huron", "Lake", "Lorain", "Mahoning", "Medina", "Portage",
    "Richland", "Stark", "Summit", "Trumbull", "Tuscarawas", "Wayne",
}

US_COUNTRY_TOKENS = {"", "US", "USA", "UNITED STATES", "U.S.", "U.S.A."}

ISO_NAME_NORMALIZE = {
    "CANADA": "CA", "GERMANY": "DE", "JAPAN": "JP", "FRANCE": "FR", "ITALY": "IT",
    "UNITED KINGDOM": "GB", "UK": "GB", "SWITZERLAND": "CH", "SWEDEN": "SE",
    "NETHERLANDS": "NL", "THE NETHERLANDS": "NL", "BELGIUM": "BE", "AUSTRIA": "AT",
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
    "AE": "UAE", "LU": "Luxembourg",
    "DACH_SUFFIX": "DACH (DE/AT/CH legal suffix)",
    "UK_IE_SUFFIX": "UK/IE (plc legal suffix)",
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

KNOWN_PARENT_COUNTRIES: list[tuple[re.Pattern[str], str]] = [
    (re.compile(r"\b(bridgestone|shin-?etsu|mitsui\s+chemicals|sumitomo|kuraray|yokohama\s+rubber|asahi\s+kasei|tosoh|dic\s+group|nippon\s+paint|nifco|nissha|shibaura|japan\s+steel\s+works|sodick|matsui\s+mfg|kimoto|artience|kaneka|kureha|toray|teijin|mitsubishi|zeon|jsr\b|ube\b|toyoda|tokai|denso|lintec|sekisui|daikin|nitta|kanebo|nitto\s+denko|asahi\s+glass|agc\b|nof\s+corp|hoya)\b", re.I), "JP"),
    (re.compile(r"\b(basf|continental\s+ag|henkel|lanxess|evonik|covestro|altana|r[oö]chling|arburg|kraussmaffei|wacker\s+chemie|freudenberg|viega|orafol|julius\s+zorn|bayer|siemens|bosch|zeiss|coperion|plasmatreat|zeppelin|cutmetall|follmann|sikora|liveo\s+research|broetje|magma\s+giessereitechnologie|merck\s+kgaa|simona\s+ag|reh[aä]u|beiersdorf|knauf|boehringer|fresenius)\b", re.I), "DE"),
    (re.compile(r"\b(saint-?gobain|arkema|michelin|tarkett|snf\s+group|snf\s+sas|air\s+liquide|totalenergies|forvia|faurecia|plastic\s+omnium|opmobility|hutchinson|veolia|schneider\s+electric|valeo|imerys|roquette)\b", re.I), "FR"),
    (re.compile(r"\b(hexpol|trelleborg|nolato|sandvik|skf\b|alfa\s+laval|nibe|assa\s+abloy|atlas\s+copco|volvo|perstorp|indutrade)\b", re.I), "SE"),
    (re.compile(r"\b(clariant|sika|d[aä]twyler|datwyler|habasit|coltene|georg\s+fischer|b[uü]hler|ems-?chemie|lonza|novartis|roche|givaudan|abb\b|robatech|artimelt|collano|oerlikon|schindler|holcim|amcor)\b", re.I), "CH"),
    (re.compile(r"\b(synthomer|victrex|elementis|croda|ineos|spirax|coats\s+group|halma|morgan\s+advanced|johnson\s+matthey|mondi|ds\s+smith|smiths\s+group|essentra|bodycote|renishaw|vesuvius)\b", re.I), "GB"),
    (re.compile(r"\b(steris\s+plc|crh\s+plc|kingspan|james\s+hardie|smurfit|aptiv|medtronic|trane\s+technologies|johnson\s+controls|eaton\s+corp|nvent|pentair|allegion|linde\s+plc|tsm\s+control)\b", re.I), "IE"),
    (re.compile(r"\b(lg\s+chem|sk\s+chemicals|sk\s+geo|dl\s+chemical|lotte\s+chemical|hanwha|kumho|hankook|nexen|hwaseung|hyosung|kolon|samsung|cj\s+cheiljedang|posco)\b", re.I), "KR"),
    (re.compile(r"\b(solvay|syensqo|bekaert|recticel|agfa|ravago|domo\s+chemicals|umicore|etex)\b", re.I), "BE"),
    (re.compile(r"\b(lyondellbasell|dsm-?firmenich|koninklijke\s+dsm|akzonobel|nouryon|avantium|corbion|aalberts|stellantis|philips)\b", re.I), "NL"),
    (re.compile(r"\b(borealis|anton\s+paar|engel\s+austria|wienerberger|senoplast|lenzing|semperit|alpla|greiner|plansee|voestalpine)\b", re.I), "AT"),
    (re.compile(r"\b(pirelli|mapei|radici|spazzolplastica|versalis|prysmian|piovan|sacmi|marchesini|guala|sogefi|ilpea)\b", re.I), "IT"),
    (re.compile(r"\b(magna\s+international|martinrea|linamar|intertape|ccl\s+industries|winpak|airboss|nanoxplore|loop\s+industries|nova\s+chemicals|west\s+fraser|nfi\s+group|saputo|bombardier|aduro\s+clean)\b", re.I), "CA"),
    (re.compile(r"\b(sabic)\b", re.I), "SA"),
    (re.compile(r"\b(braskem)\b", re.I), "BR"),
    (re.compile(r"\b(orbia|alpek|mexichem|grupo\s+kuo)\b", re.I), "MX"),
    (re.compile(r"\b(formosa\s+plastics|chimei|nan\s+ya|nanya\s+plastics|lcys|usig)\b", re.I), "TW"),
    (re.compile(r"\b(indorama\s+ventures)\b", re.I), "TH"),
    (re.compile(r"\b(reliance\s+industries|sudarshan\s+chemical|srf\s+limited|upl\s+limited|uflex|supreme\s+industries|mahindra|tata\s+motors)\b", re.I), "IN"),
    (re.compile(r"\b(wanhua|sinopec|petrochina|haitian\s+international|yizumi|kingfa|genox\s+recycling|chemchina|syngenta|fuyao|catl|byd)\b", re.I), "CN"),
    (re.compile(r"\b(fluidra|repsol|concentrol|grupos\s+antolin|antolin|cie\s+automotive)\b", re.I), "ES"),
    (re.compile(r"\b(runi\s+a/s|lego|velux|grundfos|danfoss|novonesis)\b", re.I), "DK"),
    (re.compile(r"\b(upm-?kymmene|neste|kone|nokian\s+tyres|stora\s+enso|huhtamaki|uponor|kemira)\b", re.I), "FI"),
    (re.compile(r"\b(borregaard|norsk\s+hydro|orcla|jotun|elkem|tomra)\b", re.I), "NO"),
]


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


def infer_fdi_country(org: dict[str, str], all_orgs: dict[str, dict[str, str]]) -> tuple[str, str, str]:
    """Return (country_code, attribution_basis, parent_label) for foreign-owned active orgs, or ('', '', '')."""
    # 1. Direct non-US hq_country
    hc = normalize_country_code(org.get("hq_country", ""))
    if hc and hc != "US":
        return (hc, "direct_hq_country", org.get("legal_name", ""))

    # 2. Follow parent_org_id chain to root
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
    root = all_orgs.get(cur)
    if root and root.get("org_id") != org.get("org_id"):
        rc = normalize_country_code(root.get("hq_country", ""))
        if rc and rc != "US":
            return (rc, "parent_org_hq_country", root.get("legal_name", ""))

    up = (org.get("ultimate_parent_name") or "").strip()
    tk = (org.get("stock_ticker") or "").strip()

    # 3. Explicit country name in parentheses or text of ultimate_parent_name
    if up:
        for cname, code in ISO_NAME_NORMALIZE.items():
            if re.search(rf"\b{re.escape(cname)}\b", up, re.I):
                return (code, "explicit_parent_country_tag", up)

    # 4. Known canonical multinational parent name
    search_text = f"{up} {org.get('legal_name', '')}"
    for pat, code in KNOWN_PARENT_COUNTRIES:
        if pat.search(up):
            return (code, "known_multinational_parent", up)

    # 5. Foreign exchange tag on stock_ticker
    if tk:
        for pat, code in EXCHANGE_TO_COUNTRY:
            if pat.search(tk):
                return (code, "foreign_exchange_ticker", up or org.get("legal_name", ""))

    # 6. Check legal_name for canonical foreign subsidiary brand if no ultimate_parent_name
    if not up:
        for pat, code in KNOWN_PARENT_COUNTRIES:
            if pat.search(org.get("legal_name", "")):
                return (code, "known_multinational_subsidiary", org.get("legal_name", ""))

    # 7. Explicit non-US corporate legal suffix on ultimate_parent_name
    if up:
        if re.search(r"\b(GmbH|KGaA|AG)\b", up):
            return ("DACH_SUFFIX", "legal_suffix", up)
        if re.search(r"\b(S\.r\.l\.|S\.p\.A\.)\b", up, re.I):
            return ("IT", "legal_suffix", up)
        if re.search(r"\b(A/S|ApS)\b", up):
            return ("DK", "legal_suffix", up)
        if re.search(r"\bAB\b", up):
            return ("SE", "legal_suffix", up)
        if re.search(r"\b(B\.V\.|N\.V\.)\b", up):
            return ("NL_BE_SUFFIX", "legal_suffix", up)
        if re.search(r"\bplc\b", up, re.I):
            return ("UK_IE_SUFFIX", "legal_suffix", up)
        if re.search(r"\bS\.A\.\b", up):
            return ("EU_SA_SUFFIX", "legal_suffix", up)
        if re.search(r"\bCo\.,\s*Ltd\.", up):
            return ("EAST_ASIA_SUFFIX", "legal_suffix", up)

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
        lv = (o.get("last_verified") or "0000-00-00")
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
    all_orgs: dict[str, dict[str, str]] = {}
    for p in sorted(glob.glob(os.path.join(repo_root, "data", "organizations_*.csv"))):
        with open(p, newline="", encoding="utf-8") as f:
            for r in csv.DictReader(f):
                all_orgs[r["org_id"]] = r

    active_orgs = {k: v for k, v in all_orgs.items() if v.get("status") == "active"}
    members: set[str] = set()
    with open(os.path.join(repo_root, "data", "members.csv"), newline="", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            if r.get("org_id"):
                members.add(r["org_id"])

    active_sites: list[dict[str, str]] = []
    pic18_oids: set[str] = set()
    ohio_oids: set[str] = set()
    for p in sorted(glob.glob(os.path.join(repo_root, "data", "sites_*.csv"))):
        with open(p, newline="", encoding="utf-8") as f:
            for r in csv.DictReader(f):
                if r.get("operating_status") != "active":
                    continue
                active_sites.append(r)
                if r.get("state") == "OH":
                    ohio_oids.add(r["org_id"])
                    if r.get("county") in PIC18_COUNTIES:
                        pic18_oids.add(r["org_id"])

    # FDI attribution across all active orgs
    fdi_map: dict[str, tuple[str, str, str]] = {}
    basis_counts: Counter[str] = Counter()
    for oid, o in active_orgs.items():
        cc, basis, plabel = infer_fdi_country(o, all_orgs)
        if cc:
            fdi_map[oid] = (cc, basis, plabel)
            basis_counts[basis] += 1

    # Aggregate FDI sites (US total, OH, PIC-18) by country and parent
    us_by_country: Counter[str] = Counter()
    oh_by_country: Counter[str] = Counter()
    pic18_by_country: Counter[str] = Counter()
    oh_fdi_sites: list[dict[str, str]] = []
    oh_parent_counts: Counter[tuple[str, str]] = Counter()
    us_parent_counts: Counter[tuple[str, str]] = Counter()

    for s in active_sites:
        oid = s["org_id"]
        if oid not in fdi_map:
            continue
        cc, basis, plabel = fdi_map[oid]
        us_by_country[cc] += 1
        us_parent_counts[(plabel, cc)] += 1
        if s.get("state") == "OH":
            oh_by_country[cc] += 1
            oh_parent_counts[(plabel, cc)] += 1
            in_p18 = s.get("county") in PIC18_COUNTIES
            if in_p18:
                pic18_by_country[cc] += 1
            o = active_orgs[oid]
            oh_fdi_sites.append({
                "site_id": s["site_id"],
                "org_id": oid,
                "legal_name": o["legal_name"],
                "parent_label": plabel,
                "country_code": cc,
                "country_name": COUNTRY_LABELS.get(cc, cc),
                "attribution_basis": basis,
                "city": s.get("city", ""),
                "county": s.get("county", ""),
                "in_pic18": "true" if in_p18 else "false",
                "ring": s.get("ring_primary", ""),
                "size_band": s.get("employee_band_site", ""),
            })

    # Freshness distribution & 12-month rotation
    org_lv = Counter((o.get("last_verified") or "blank")[:7] for o in active_orgs.values())
    site_lv = Counter((s.get("last_verified") or "blank")[:7] for s in active_sites)
    rotation = build_rotation_schedule(active_orgs, pic18_oids, ohio_oids, members)

    rot_by_month: dict[str, dict[str, int]] = {}
    for row in rotation:
        m = rot_by_month.setdefault(row["rotation_month"], {"total": 0, "WATCH_OR_MEMBER": 0, "PIC_18": 0, "OHIO_OTHER": 0, "NATIONAL": 0, "tier_A": 0})
        m["total"] += 1
        m[row["cohort"]] += 1
        if row["verification_tier"] == "A":
            m["tier_A"] += 1

    intl_org_count = sum(1 for o in active_orgs.values() if normalize_country_code(o.get("hq_country", "")) not in ("", "US"))

    return {
        "active_orgs": len(active_orgs),
        "active_sites": len(active_sites),
        "oh_active_sites": sum(1 for s in active_sites if s.get("state") == "OH"),
        "pic18_active_sites": sum(1 for s in active_sites if s.get("state") == "OH" and s.get("county") in PIC18_COUNTIES),
        "fdi": {
            "fdi_active_orgs": len(fdi_map),
            "intl_hq_active_orgs": intl_org_count,
            "us_fdi_sites": sum(us_by_country.values()),
            "oh_fdi_sites_total": sum(oh_by_country.values()),
            "pic18_fdi_sites_total": sum(pic18_by_country.values()),
            "basis_counts": dict(basis_counts),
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
            "oh_sites": oh_fdi_sites,
        },
        "freshness": {
            "org_last_verified_ym": dict(sorted(org_lv.items())),
            "site_last_verified_ym": dict(sorted(site_lv.items())),
            "rotation_summary": rot_by_month,
            "rotation_rows": rotation,
        },
    }


def render_markdown(data: dict[str, Any]) -> str:
    fdi = data["fdi"]
    fr = data["freshness"]
    oct_orgs = fr["org_last_verified_ym"].get("2026-10", 0)
    oct_pct = round(100.0 * oct_orgs / max(1, data["active_orgs"]), 1)

    lines = [
        "# Ohio Foreign Direct Investment (FDI) View & 12-Month Staggered Re-Verification Schedule",
        "",
        f"**Date:** 2026-12-26 | **Scope:** Active Atlas organizations (`status=active`, `{data['active_orgs']:,}`) and active sites (`operating_status=active`, `{data['active_sites']:,}` US / `{data['oh_active_sites']:,}` OH / `{data['pic18_active_sites']:,}` PIC-18). Addresses `IDEAS_AND_RESOURCES.md` **D-07** (Foreign Direct Investment view) and **C-01** (Staggered re-verification rotation).",
        "",
        "## 1. Foreign Direct Investment (FDI) in US & Ohio Polymer Manufacturing (IDEA D-07)",
        "",
        f"- **Foreign-owned footprint detected:** **`{fdi['fdi_active_orgs']}`** active organizations owning **`{fdi['us_fdi_sites']}`** active US sites, **`{fdi['oh_fdi_sites_total']}`** active Ohio sites (`{round(100.0 * fdi['oh_fdi_sites_total'] / max(1, data['oh_active_sites']), 1)}%` of Ohio's `{data['oh_active_sites']:,}` active sites), and **`{fdi['pic18_fdi_sites_total']}`** active PIC-18 sites.",
        f"- **Structural data gap confirmed (`IDEA D-07`):** Only **`{fdi['intl_hq_active_orgs']}`** active organizations currently have a non-US `hq_country`; the vast majority of foreign-owned US/Ohio plants are held under US subsidiary records whose foreign parent appears only in `ultimate_parent_name` or foreign exchange tickers (`basis_counts`: `{json.dumps(fdi['basis_counts'])}`). Minting dedicated `organizations_INTL.csv` parent rows with `parent_org_id` edges remains a high-ROI structural upgrade.",
        "",
        "### Active Polymer Establishments by Foreign Parent Country",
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
        "### Top Foreign Parent Investors Operating Active Ohio Polymer Sites",
        "",
        "| Foreign Parent / Group | Country | Active Ohio Sites |",
        "| :--- | :--- | ---: |",
    ]
    for row in fdi["top_oh_parents"][:20]:
        lines.append(f"| {row['parent']} | {row['country']} (`{row['code']}`) | {row['oh_sites']} |")

    lines += [
        "",
        "## 2. Freshness Cliff Audit & 12-Month Staggered Re-Verification Schedule (IDEA C-01)",
        "",
        f"- **The cliff:** **`{oct_orgs:,}` of `{data['active_orgs']:,}` active organizations (`{oct_pct}%`)** carry `last_verified` in **`2026-10`** (`{fr['site_last_verified_ym'].get('2026-10', 0):,}` of `{data['active_sites']:,}` active sites). Without a staggered cadence, nearly the entire Atlas ages past 12 months in October 2027 simultaneously.",
        "- **Staggered rotation design:** Every active organization is deterministically assigned to one of 12 balanced monthly batches (`2027-01` through `2027-12`, ~408 orgs/month = 1/12th of the corpus), ordered strictly by: `monitor_watch=true` → PIC Members → PIC-18 → Rest of Ohio → National, and within each cohort by `Tier A → B → C → U` and oldest `last_verified` first.",
        "",
        "| Rotation Month | Total Orgs | Watch / PIC Members | PIC-18 Non-Members | Other Ohio | National | Tier A Included |",
        "| :--- | ---: | ---: | ---: | ---: | ---: | ---: |",
    ]
    for month, stats in sorted(fr["rotation_summary"].items()):
        lines.append(
            f"| `{month}` | {stats['total']} | {stats['WATCH_OR_MEMBER']} | {stats['PIC_18']} | {stats['OHIO_OTHER']} | {stats['NATIONAL']} | {stats['tier_A']} |"
        )

    lines += [
        "",
        "## 3. Reproduction",
        "",
        "```bash",
        "python3 scripts/test_fdi_and_freshness.py",
        "python3 scripts/build_fdi_and_freshness_brief.py --repo-root . --out-md docs/reviews/OHIO_FDI_AND_FRESHNESS_BRIEF_2026-12-26.md",
        "```",
        "",
    ]
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Build Ohio/US FDI View & 12-month staggered freshness rotation brief")
    ap.add_argument("--repo-root", default=".")
    ap.add_argument("--out-md", required=True)
    ap.add_argument("--out-json", default="")
    ap.add_argument("--out-rotation-csv", default="")
    args = ap.parse_args(argv)

    data = analyze_repo(args.repo_root)
    md = render_markdown(data)
    os.makedirs(os.path.dirname(os.path.abspath(args.out_md)), exist_ok=True)
    with open(args.out_md, "w", encoding="utf-8") as f:
        f.write(md)

    if args.out_json:
        os.makedirs(os.path.dirname(os.path.abspath(args.out_json)), exist_ok=True)
        compact = {k: v for k, v in data.items()}
        compact["freshness"] = {k: v for k, v in data["freshness"].items() if k != "rotation_rows"}
        with open(args.out_json, "w", encoding="utf-8") as f:
            json.dump(compact, f, indent=2)

    if args.out_rotation_csv:
        rows = data["freshness"]["rotation_rows"]
        os.makedirs(os.path.dirname(os.path.abspath(args.out_rotation_csv)), exist_ok=True)
        with open(args.out_rotation_csv, "w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=list(rows[0].keys()), lineterminator="\n")
            w.writeheader()
            w.writerows(rows)

    print(
        f"Wrote FDI & Freshness brief -> {args.out_md} "
        f"(FDI: {data['fdi']['fdi_active_orgs']} orgs / {data['fdi']['oh_fdi_sites_total']} OH sites / {data['fdi']['us_fdi_sites']} US sites; "
        f"Rotation: {len(data['freshness']['rotation_rows'])} active orgs across 12 months)"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
