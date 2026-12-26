#!/usr/bin/env python3
"""Deterministic Structural Dedupe & Data Hygiene Audit Packet builder (read-only on data/).

Scans canonical data/organizations_*.csv and data/sites_*.csv and produces six
review-ready, zero-data-edit audit queues + SUMMARY.json:
  1. same_org_duplicate_sites.csv        — active sites with identical org_id + normalized street/city/state
  2. cross_org_shared_addresses.csv      — active sites at identical normalized street/city/state under >=2 org_ids
  3. shared_domain_active_orgs.csv       — active orgs sharing a non-platform website domain
  4. site_vocab_whitespace.csv           — sites with leading/trailing whitespace in controlled-vocab processes/materials
  5. non_http_and_placeholder_websites.csv — orgs with website='none_found' or schemeless bare domains
  6. residual_us_single_state_leads.csv  — organizations_US.csv rows whose held sites all sit in 1 US state (leads only)

Usage:
  python3 tasks/dedupe-and-hygiene-audit-2026-12-25/build.py
"""
import csv
import io
import json
import os
import re
import sys
from collections import defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
if str(ROOT / "scripts") not in sys.path:
    sys.path.insert(0, str(ROOT / "scripts"))

import atlas  # noqa: E402

BARE_DOMAIN_RE = re.compile(r"^[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}(/.*)?$")


def read_shards(data_dir: Path, pattern: str) -> list[dict]:
    rows = []
    for p in sorted(data_dir.glob(pattern)):
        with p.open(newline="", encoding="utf-8") as fh:
            for r in csv.DictReader(fh):
                r["_shard"] = p.name
                rows.append(r)
    return rows


def write_csv_atomic(path: Path, rows: list[dict], fieldnames: list[str]) -> None:
    buf = io.StringIO()
    w = csv.DictWriter(buf, fieldnames=fieldnames, lineterminator="\n", extrasaction="ignore")
    w.writeheader()
    w.writerows(rows)
    tmp = path.with_name(path.name + ".tmp")
    try:
        with tmp.open("wb") as fh:
            fh.write(buf.getvalue().encode("utf-8"))
            fh.flush()
            os.fsync(fh.fileno())
        os.replace(tmp, path)
    finally:
        if tmp.exists():
            tmp.unlink()


def build_queues(repo_root: Path = ROOT) -> tuple[dict[str, tuple[list[str], list[dict]]], dict]:
    data_dir = repo_root / "data"
    orgs = read_shards(data_dir, "organizations_*.csv")
    sites = read_shards(data_dir, "sites_*.csv")
    org_by_id = {o["org_id"]: o for o in orgs if o.get("org_id")}

    # 1 & 2. Active sites sharing exact normalized street + city + state
    addr_groups: dict[tuple[str, str, str], list[dict]] = defaultdict(list)
    for s in sites:
        if s.get("operating_status") != "active":
            continue
        sk = atlas.street_key(s.get("street_address") or "")
        city = (s.get("city") or "").strip().upper()
        st = (s.get("state") or "").strip().upper()
        if sk and city and st:
            addr_groups[(sk, city, st)].append(s)

    same_org_dups = []
    cross_org_dups = []
    for (sk, city, st), grp in sorted(addr_groups.items()):
        if len(grp) < 2:
            continue
        grp_sorted = sorted(grp, key=lambda r: r["site_id"])
        oids = sorted({r["org_id"] for r in grp_sorted})
        if len(oids) == 1:
            oid = oids[0]
            same_org_dups.append({
                "org_id": oid,
                "legal_name": org_by_id.get(oid, {}).get("legal_name", ""),
                "street_key": sk,
                "city": city,
                "state": st,
                "site_count": len(grp_sorted),
                "site_ids": ";".join(r["site_id"] for r in grp_sorted),
                "site_names": " | ".join(r.get("site_name", "") for r in grp_sorted),
                "raw_streets": " | ".join(r.get("street_address", "") for r in grp_sorted),
                "tiers": ";".join(r.get("verification_tier", "") for r in grp_sorted),
            })
        else:
            # Check whether organizations already share a parent_org_id or direct parent-child link
            parents = {org_by_id.get(o, {}).get("parent_org_id", "").strip() for o in oids} - {""}
            linked = bool(parents & set(oids)) or (len(parents) == 1 and all(
                (org_by_id.get(o, {}).get("parent_org_id", "").strip() in parents) for o in oids
            ))
            cross_org_dups.append({
                "street_key": sk,
                "city": city,
                "state": st,
                "org_count": len(oids),
                "site_count": len(grp_sorted),
                "relationship_hint": "linked_parent_group" if linked else "unlinked_review_lead",
                "org_ids": ";".join(oids),
                "legal_names": " | ".join(org_by_id.get(o, {}).get("legal_name", "") for o in oids),
                "site_ids": ";".join(r["site_id"] for r in grp_sorted),
                "raw_streets": " | ".join(r.get("street_address", "") for r in grp_sorted),
            })

    # 3. Active organizations sharing a non-platform website domain
    dom_groups: dict[str, list[dict]] = defaultdict(list)
    for o in orgs:
        if o.get("status") != "active":
            continue
        ws = (o.get("website") or "").strip()
        if not ws or ws.lower() == "none_found":
            continue
        dk = atlas.domain_key(ws)
        if not dk or "/" in dk:  # skip platform-host path keys (linkedin.com/..., etc.)
            continue
        dom_groups[dk].append(o)

    shared_dom_rows = []
    for dk, grp in sorted(dom_groups.items()):
        if len(grp) < 2:
            continue
        grp_sorted = sorted(grp, key=lambda r: r["org_id"])
        oids = {r["org_id"] for r in grp_sorted}
        parents = {r.get("parent_org_id", "").strip() for r in grp_sorted} - {""}
        linked = bool(parents & oids) or (len(parents) == 1 and all((r.get("parent_org_id", "").strip() in parents) for r in grp_sorted))
        shared_dom_rows.append({
            "domain": dk,
            "org_count": len(grp_sorted),
            "relationship_hint": "linked_parent_child" if linked else "unlinked_split_lead",
            "org_ids": ";".join(r["org_id"] for r in grp_sorted),
            "legal_names": " | ".join(r.get("legal_name", "") for r in grp_sorted),
            "hq_states": ";".join(r.get("hq_state", "") for r in grp_sorted),
            "tiers": ";".join(r.get("verification_tier", "") for r in grp_sorted),
        })

    # 4. Leading/trailing whitespace in controlled-vocab site columns (processes, materials, markets_served)
    site_ws_rows = []
    for s in sites:
        for col in ("processes", "materials", "markets_served"):
            raw = s.get(col) or ""
            if raw and raw != raw.strip():
                site_ws_rows.append({
                    "shard": s["_shard"],
                    "site_id": s["site_id"],
                    "org_id": s["org_id"],
                    "operating_status": s.get("operating_status", ""),
                    "column": col,
                    "raw_value": raw,
                    "trimmed_value": raw.strip(),
                })
    site_ws_rows.sort(key=lambda r: (r["shard"], r["site_id"], r["column"]))

    # 5. Non-http(s) and placeholder 'none_found' org websites
    ws_issue_rows = []
    for o in orgs:
        ws = (o.get("website") or "").strip()
        if not ws or ws.startswith(("http://", "https://")):
            continue
        if ws.lower() == "none_found":
            kind = "placeholder_none_found"
        elif BARE_DOMAIN_RE.fullmatch(ws):
            kind = "bare_domain_no_scheme"
        else:
            kind = "other_malformed_website"
        ws_issue_rows.append({
            "shard": o["_shard"],
            "org_id": o["org_id"],
            "legal_name": o.get("legal_name", ""),
            "status": o.get("status", ""),
            "verification_tier": o.get("verification_tier", ""),
            "issue_type": kind,
            "website": ws,
        })
    ws_issue_rows.sort(key=lambda r: (r["issue_type"], r["shard"], r["org_id"]))

    # 6. Residual organizations_US.csv rows whose held sites all sit in a single US state (LEADS ONLY)
    sites_by_org: dict[str, list[dict]] = defaultdict(list)
    for s in sites:
        sites_by_org[s["org_id"]].append(s)

    residual_leads = []
    residual_total = 0
    for o in orgs:
        if o["_shard"] != "organizations_US.csv":
            continue
        residual_total += 1
        osites = sites_by_org.get(o["org_id"], [])
        states = sorted({(s.get("state") or "").strip().upper() for s in osites if (s.get("state") or "").strip()})
        if len(states) == 1 and states[0] in atlas.USPS:
            residual_leads.append({
                "org_id": o["org_id"],
                "legal_name": o.get("legal_name", ""),
                "status": o.get("status", ""),
                "verification_tier": o.get("verification_tier", ""),
                "website": o.get("website", ""),
                "site_count": len(osites),
                "sole_site_state_lead": states[0],
                "rule_note": "LEAD_ONLY: verify HQ via primary source before moving shard (SCHEMA App. C §3)",
            })
    residual_leads.sort(key=lambda r: (r["sole_site_state_lead"], r["org_id"]))

    queues = {
        "same_org_duplicate_sites.csv": (
            ["org_id", "legal_name", "street_key", "city", "state", "site_count", "site_ids", "site_names", "raw_streets", "tiers"],
            same_org_dups,
        ),
        "cross_org_shared_addresses.csv": (
            ["street_key", "city", "state", "org_count", "site_count", "relationship_hint", "org_ids", "legal_names", "site_ids", "raw_streets"],
            cross_org_dups,
        ),
        "shared_domain_active_orgs.csv": (
            ["domain", "org_count", "relationship_hint", "org_ids", "legal_names", "hq_states", "tiers"],
            shared_dom_rows,
        ),
        "site_vocab_whitespace.csv": (
            ["shard", "site_id", "org_id", "operating_status", "column", "raw_value", "trimmed_value"],
            site_ws_rows,
        ),
        "non_http_and_placeholder_websites.csv": (
            ["shard", "org_id", "legal_name", "status", "verification_tier", "issue_type", "website"],
            ws_issue_rows,
        ),
        "residual_us_single_state_leads.csv": (
            ["org_id", "legal_name", "status", "verification_tier", "website", "site_count", "sole_site_state_lead", "rule_note"],
            residual_leads,
        ),
    }

    summary = {
        "orgs_scanned": len(orgs),
        "sites_scanned": len(sites),
        "same_org_duplicate_site_clusters": len(same_org_dups),
        "cross_org_shared_address_clusters": len(cross_org_dups),
        "cross_org_unlinked_address_clusters": sum(1 for r in cross_org_dups if r["relationship_hint"] == "unlinked_review_lead"),
        "shared_domain_active_clusters": len(shared_dom_rows),
        "shared_domain_unlinked_clusters": sum(1 for r in shared_dom_rows if r["relationship_hint"] == "unlinked_split_lead"),
        "site_vocab_whitespace_cells": len(site_ws_rows),
        "non_http_or_placeholder_websites": len(ws_issue_rows),
        "placeholder_none_found_websites": sum(1 for r in ws_issue_rows if r["issue_type"] == "placeholder_none_found"),
        "bare_domain_no_scheme_websites": sum(1 for r in ws_issue_rows if r["issue_type"] == "bare_domain_no_scheme"),
        "residual_organizations_US_total": residual_total,
        "residual_organizations_US_single_state_leads": len(residual_leads),
    }
    return queues, summary


def main() -> int:
    queues, summary = build_queues(ROOT)
    for fname, (cols, rows) in queues.items():
        write_csv_atomic(HERE / fname, rows, cols)
    (HERE / "SUMMARY.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(summary, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
