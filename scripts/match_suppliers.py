#!/usr/bin/env python3
"""
Polymer Industry Atlas — Supplier, Converter & Testing-Lab RFQ Matcher (IDEA E-05)
==================================================================================
Zero-dependency, read-only CLI matcher across canonical Atlas sites, organizations,
site_capabilities, certifications, lab_test_offerings, test_methods, lab_accreditations,
and equipment.

Subcommands:
  suppliers   Match active tier A–C sites by process, material, market, certification,
              ring, state/county, size band, PIC membership, and optional radius
              (using reference lat/lon coordinates — reference distance only, never
              evidence per AGENTS.md §1).
  labs        Match accredited polymer testing labs & research equipment hosts by
              standard code / method name (e.g. "ASTM D638", "DSC", "ISO 527", "FTIR"),
              state, PIC-18, fee-for-service access, and ISO/IEC 17025 accreditation.

Output formats: --format table | json | csv
"""

from __future__ import annotations

import argparse
import collections
import csv
import glob
import json
import math
import os
import re
import sys

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

PIC18_COUNTIES = {
    "Ashland", "Ashtabula", "Columbiana", "Cuyahoga", "Erie", "Geauga",
    "Huron", "Lake", "Lorain", "Mahoning", "Medina", "Portage",
    "Richland", "Stark", "Summit", "Trumbull", "Tuscarawas", "Wayne",
}
AKRON_LAT = 41.0814
AKRON_LON = -81.5190

BAND_ORDER = ["1-9", "10-49", "50-99", "100-249", "250-499", "500-999", "1000-4999", "5000+"]
BAND_RANK = {b: i + 1 for i, b in enumerate(BAND_ORDER)}
TIER_ORDER = {"A": 1, "B": 2, "C": 3}


def norm_tok(s: str) -> str:
    return re.sub(r"[^a-z0-9]+", "", (s or "").lower())


def haversine_miles(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    r_mi = 3958.7613
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2.0 * r_mi * math.asin(min(1.0, math.sqrt(a)))


def parse_float(val: str) -> float | None:
    try:
        v = float((val or "").strip())
        return v if math.isfinite(v) else None
    except ValueError:
        return None


def load_orgs_and_members(repo_root: str) -> tuple[dict[str, dict], set[str]]:
    orgs: dict[str, dict] = {}
    for p in sorted(glob.glob(os.path.join(repo_root, "data", "organizations_*.csv"))):
        with open(p, newline="", encoding="utf-8") as f:
            for r in csv.DictReader(f):
                oid = (r.get("org_id") or "").strip()
                if oid:
                    orgs[oid] = r
    eco_path = os.path.join(repo_root, "data", "ecosystem.csv")
    if os.path.exists(eco_path):
        with open(eco_path, newline="", encoding="utf-8") as f:
            for r in csv.DictReader(f):
                oid = (r.get("org_id") or "").strip()
                if oid and oid not in orgs:
                    orgs[oid] = r

    members: set[str] = set()
    mp = os.path.join(repo_root, "data", "members.csv")
    if os.path.exists(mp):
        with open(mp, newline="", encoding="utf-8") as f:
            for r in csv.DictReader(f):
                oid = (r.get("org_id") or "").strip()
                if oid:
                    members.add(oid)
    return orgs, members


def _split_semi(val: str) -> list[str]:
    return [x.strip() for x in (val or "").split(";") if x.strip()]


def _terms_match(queries: list[str], available: set[str]) -> list[str]:
    """Check if EVERY query matches at least one term (exact normalized or substring)."""
    norm_avail = [(raw, norm_tok(raw)) for raw in available if raw]
    matched: list[str] = []
    for q in queries:
        nq = norm_tok(q)
        if not nq:
            continue
        hit = next((raw for raw, na in norm_avail if nq == na or nq in na), None)
        if not hit:
            return []
        matched.append(hit)
    return matched


def match_suppliers(
    repo_root: str,
    processes: list[str] | None = None,
    materials: list[str] | None = None,
    markets: list[str] | None = None,
    certs: list[str] | None = None,
    rings: list[str] | None = None,
    state: str | None = None,
    county: str | None = None,
    pic18_only: bool = False,
    pic_members_only: bool = False,
    min_size: str | None = None,
    lat: float | None = None,
    lon: float | None = None,
    radius_miles: float | None = None,
    limit: int = 50,
) -> list[dict]:
    orgs, members = load_orgs_and_members(repo_root)

    # Load active site_capabilities rows
    caps_by_site: dict[str, dict[str, set[str]]] = collections.defaultdict(lambda: collections.defaultdict(set))
    cap_path = os.path.join(repo_root, "data", "site_capabilities.csv")
    if os.path.exists(cap_path):
        with open(cap_path, newline="", encoding="utf-8") as f:
            for r in csv.DictReader(f):
                if (r.get("withdrawn_date") or "").strip():
                    continue
                sid = (r.get("site_id") or "").strip()
                ctype = (r.get("capability_type") or "").strip().lower()
                term = (r.get("term") or "").strip()
                if sid and term:
                    caps_by_site[sid][ctype].add(term)

    min_rank = BAND_RANK.get(min_size, 0) if min_size else 0
    ring_set = {r.strip() for r in (rings or []) if r.strip()}
    want_state = (state or "").strip().upper()
    want_county = (county or "").replace(" County", "").strip().lower()

    results: list[dict] = []
    for sp in sorted(glob.glob(os.path.join(repo_root, "data", "sites_*.csv"))):
        with open(sp, newline="", encoding="utf-8") as f:
            for s in csv.DictReader(f):
                if (s.get("operating_status") or "").strip() != "active":
                    continue
                stier = (s.get("verification_tier") or "").strip()
                if stier not in ("A", "B", "C"):
                    continue
                oid = (s.get("org_id") or "").strip()
                org = orgs.get(oid, {})
                if (org.get("status") or "active").strip() not in ("active", ""):
                    continue

                s_state = (s.get("state") or "").strip().upper()
                s_county = (s.get("county") or "").replace(" County", "").strip()
                if want_state and s_state != want_state:
                    continue
                if want_county and s_county.lower() != want_county:
                    continue
                if pic18_only and not (s_state == "OH" and s_county in PIC18_COUNTIES):
                    continue
                if pic_members_only and oid not in members:
                    continue

                s_ring = (s.get("ring_primary") or org.get("ring_primary") or "").strip()
                if ring_set and s_ring not in ring_set:
                    continue

                band = (s.get("employee_band_site") or "").strip()
                if min_rank and BAND_RANK.get(band, 0) < min_rank:
                    continue

                dist_mi: float | None = None
                if lat is not None and lon is not None and radius_miles is not None:
                    slat = parse_float(s.get("latitude", ""))
                    slon = parse_float(s.get("longitude", ""))
                    if slat is None or slon is None:
                        continue
                    dist_mi = haversine_miles(lat, lon, slat, slon)
                    if dist_mi > radius_miles:
                        continue

                sid = (s.get("site_id") or "").strip()
                scaps = caps_by_site.get(sid, {})
                avail_procs = set(_split_semi(s.get("processes", ""))) | set(_split_semi(org.get("processes", ""))) | scaps.get("process", set())
                avail_mats = set(_split_semi(s.get("materials", ""))) | set(_split_semi(org.get("materials", ""))) | scaps.get("material", set())
                avail_mkts = set(_split_semi(s.get("markets_served", ""))) | set(_split_semi(org.get("markets_served", "")))
                avail_certs = set(_split_semi(org.get("certifications", ""))) | scaps.get("certification", set())

                matched_reasons: list[str] = []
                if processes:
                    m = _terms_match(processes, avail_procs)
                    if not m:
                        continue
                    matched_reasons.extend(f"proc:{x}" for x in m)
                if materials:
                    m = _terms_match(materials, avail_mats)
                    if not m:
                        continue
                    matched_reasons.extend(f"mat:{x}" for x in m)
                if markets:
                    m = _terms_match(markets, avail_mkts)
                    if not m:
                        continue
                    matched_reasons.extend(f"mkt:{x}" for x in m)
                if certs:
                    m = _terms_match(certs, avail_certs)
                    if not m:
                        continue
                    matched_reasons.extend(f"cert:{x}" for x in m)

                results.append({
                    "site_id": sid,
                    "org_id": oid,
                    "org_name": (org.get("legal_name") or s.get("site_name") or "").strip(),
                    "site_name": (s.get("site_name") or "").strip(),
                    "city": (s.get("city") or "").strip(),
                    "county": s_county,
                    "state": s_state,
                    "ring": s_ring,
                    "size_band": band or "unknown",
                    "verification_tier": stier,
                    "pic_member": "true" if oid in members else "false",
                    "distance_miles_ref": round(dist_mi, 1) if dist_mi is not None else "",
                    "certifications": ";".join(sorted(avail_certs)),
                    "processes": ";".join(sorted(avail_procs)[:8]),
                    "materials": ";".join(sorted(avail_mats)[:8]),
                    "markets_served": ";".join(sorted(avail_mkts)[:6]),
                    "matched_on": ";".join(matched_reasons),
                    "website": (org.get("website") or "").strip(),
                })

    results.sort(
        key=lambda r: (
            0 if r["pic_member"] == "true" else 1,
            TIER_ORDER.get(r["verification_tier"], 9),
            r["distance_miles_ref"] if isinstance(r["distance_miles_ref"], (int, float)) else 99999.0,
            -BAND_RANK.get(r["size_band"], 0),
            r["org_name"].lower(),
        )
    )
    return results[:limit] if limit > 0 else results


def match_labs(
    repo_root: str,
    method_query: str | None = None,
    state: str | None = None,
    pic18_only: bool = False,
    fee_for_service_only: bool = False,
    accredited_only: bool = False,
    limit: int = 50,
) -> list[dict]:
    orgs, members = load_orgs_and_members(repo_root)

    sites: dict[str, dict] = {}
    for sp in sorted(glob.glob(os.path.join(repo_root, "data", "sites_*.csv"))):
        with open(sp, newline="", encoding="utf-8") as f:
            for s in csv.DictReader(f):
                sites[(s.get("site_id") or "").strip()] = s

    methods: dict[str, dict] = {}
    tm_path = os.path.join(repo_root, "data", "test_methods.csv")
    if os.path.exists(tm_path):
        with open(tm_path, newline="", encoding="utf-8") as f:
            for r in csv.DictReader(f):
                methods[(r.get("method_id") or "").strip()] = r

    accred_by_site: dict[str, list[dict]] = collections.defaultdict(list)
    accred_by_org: dict[str, list[dict]] = collections.defaultdict(list)
    ac_path = os.path.join(repo_root, "data", "lab_accreditations.csv")
    if os.path.exists(ac_path):
        with open(ac_path, newline="", encoding="utf-8") as f:
            for r in csv.DictReader(f):
                if (r.get("withdrawn_date") or "").strip():
                    continue
                sid = (r.get("site_id") or "").strip()
                accred_by_site[sid].append(r)
                if sid in sites:
                    accred_by_org[(sites[sid].get("org_id") or "").strip()].append(r)

    nq = norm_tok(method_query or "")
    want_state = (state or "").strip().upper()
    hits: list[dict] = []

    # 1. Lab test offerings
    lto_path = os.path.join(repo_root, "data", "lab_test_offerings.csv")
    if os.path.exists(lto_path):
        with open(lto_path, newline="", encoding="utf-8") as f:
            for r in csv.DictReader(f):
                if (r.get("withdrawn_date") or "").strip():
                    continue
                mid = (r.get("method_id") or "").strip()
                m = methods.get(mid, {})
                oid = (r.get("host_org_id") or "").strip()
                sid = (r.get("site_id") or "").strip()
                org = orgs.get(oid, {})
                site = sites.get(sid, {})

                st = (site.get("state") or org.get("hq_state") or org.get("state") or "").strip().upper()
                cty = (site.get("county") or org.get("hq_county") or "").replace(" County", "").strip()
                if want_state and st != want_state:
                    continue
                if pic18_only and not (st == "OH" and cty in PIC18_COUNTIES):
                    continue
                acc_mode = (r.get("access_mode") or "").strip()
                if fee_for_service_only and acc_mode != "fee_for_service":
                    continue
                accreds = accred_by_site.get(sid) or accred_by_org.get(oid) or []
                if accredited_only and not accreds:
                    continue

                blob = " ".join([
                    m.get("standard_code", ""),
                    m.get("name", ""),
                    m.get("family", ""),
                    m.get("aliases", ""),
                    r.get("material", ""),
                ])
                if nq and nq not in norm_tok(blob):
                    continue

                hits.append({
                    "record_kind": "lab_offering",
                    "record_id": (r.get("offering_id") or "").strip(),
                    "host_org_id": oid,
                    "host_name": (org.get("legal_name") or oid).strip(),
                    "city": (site.get("city") or org.get("hq_city") or org.get("city") or "").strip(),
                    "state": st,
                    "standard_or_class": (m.get("standard_code") or mid).strip(),
                    "capability_name": (m.get("name") or "").strip(),
                    "access_mode": acc_mode or "not_stated",
                    "accreditation": ";".join(sorted({f"{a['accreditor']} {a['standard']} #{a['certificate_number']}".strip() for a in accreds})),
                    "pic_member": "true" if oid in members else "false",
                    "request_or_source_url": (r.get("request_url") or r.get("source_ref") or org.get("website") or "").strip(),
                })

    # 2. Equipment hosts (for instrument-class queries like DSC, FTIR, SEM, TGA, NMR, rheology)
    eq_path = os.path.join(repo_root, "data", "equipment.csv")
    if os.path.exists(eq_path):
        with open(eq_path, newline="", encoding="utf-8") as f:
            for r in csv.DictReader(f):
                if (r.get("withdrawn_date") or "").strip():
                    continue
                oid = (r.get("host_org_id") or "").strip()
                sid = (r.get("site_id") or "").strip()
                org = orgs.get(oid, {})
                site = sites.get(sid, {})
                st = (site.get("state") or org.get("hq_state") or org.get("state") or "").strip().upper()
                cty = (site.get("county") or org.get("hq_county") or "").replace(" County", "").strip()
                if want_state and st != want_state:
                    continue
                if pic18_only and not (st == "OH" and cty in PIC18_COUNTIES):
                    continue
                acc_mode = (r.get("access_mode") or "").strip()
                if fee_for_service_only and acc_mode != "fee_for_service":
                    continue
                accreds = accred_by_site.get(sid) or accred_by_org.get(oid) or []
                if accredited_only and not accreds:
                    continue

                blob = " ".join([r.get("equipment_class", ""), r.get("name", ""), r.get("notes", "")])
                if nq and nq not in norm_tok(blob):
                    continue

                hits.append({
                    "record_kind": "equipment",
                    "record_id": (r.get("equipment_id") or "").strip(),
                    "host_org_id": oid,
                    "host_name": (org.get("legal_name") or oid).strip(),
                    "city": (site.get("city") or org.get("hq_city") or org.get("city") or "").strip(),
                    "state": st,
                    "standard_or_class": (r.get("equipment_class") or "").strip(),
                    "capability_name": (r.get("name") or "").strip(),
                    "access_mode": acc_mode or "not_stated",
                    "accreditation": ";".join(sorted({f"{a['accreditor']} {a['standard']} #{a['certificate_number']}".strip() for a in accreds})),
                    "pic_member": "true" if oid in members else "false",
                    "request_or_source_url": (r.get("source_ref") or org.get("website") or "").strip(),
                })

    hits.sort(
        key=lambda h: (
            0 if h["record_kind"] == "lab_offering" else 1,
            0 if h["accreditation"] else 1,
            0 if h["access_mode"] == "fee_for_service" else 1,
            0 if h["state"] == "OH" else 1,
            h["host_name"].lower(),
            h["standard_or_class"].lower(),
        )
    )
    return hits[:limit] if limit > 0 else hits


def emit_rows(rows: list[dict], fmt: str, columns: list[str]) -> None:
    if fmt == "json":
        print(json.dumps(rows, indent=2))
        return
    if fmt == "csv":
        w = csv.DictWriter(sys.stdout, fieldnames=columns, extrasaction="ignore")
        w.writeheader()
        w.writerows(rows)
        return
    if not rows:
        print("No matching records found.")
        return
    widths = {c: min(38, max(len(c), max(len(str(r.get(c, ""))) for r in rows))) for c in columns}
    header = " | ".join(c.ljust(widths[c]) for c in columns)
    print(header)
    print("-" * len(header))
    for r in rows:
        vals = []
        for c in columns:
            s = str(r.get(c, ""))
            if len(s) > widths[c]:
                s = s[: widths[c] - 1] + "…"
            vals.append(s.ljust(widths[c]))
        print(" | ".join(vals))
    print(f"\nReturned {len(rows)} matching rows.")


def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(description="Polymer Industry Atlas — Supplier & Testing-Lab RFQ Matcher (IDEA E-05)")
    ap.add_argument("--repo-root", default=REPO_ROOT)
    sub = ap.add_subparsers(dest="cmd", required=True)

    ps = sub.add_parser("suppliers", help="Match active manufacturing/processing sites for an RFQ")
    ps.add_argument("--process", action="append", default=[], help="Required process (repeatable)")
    ps.add_argument("--material", action="append", default=[], help="Required material (repeatable)")
    ps.add_argument("--market", action="append", default=[], help="Required market served (repeatable)")
    ps.add_argument("--cert", action="append", default=[], help="Required certification, e.g. iso_13485, iatf_16949, as9100")
    ps.add_argument("--ring", action="append", default=[], help="Allowed ring_primary (1..5, repeatable)")
    ps.add_argument("--state", default=None)
    ps.add_argument("--county", default=None)
    ps.add_argument("--pic18-only", action="store_true")
    ps.add_argument("--pic-members-only", action="store_true")
    ps.add_argument("--min-size", choices=BAND_ORDER, default=None)
    ps.add_argument("--near-akron", action="store_true", help="Center radius filter on Akron, OH (41.0814, -81.5190)")
    ps.add_argument("--lat", type=float, default=None)
    ps.add_argument("--lon", type=float, default=None)
    ps.add_argument("--radius-miles", type=float, default=None, help="Max reference distance in miles (requires --near-akron or --lat/--lon)")
    ps.add_argument("--limit", type=int, default=30)
    ps.add_argument("--format", choices=["table", "json", "csv"], default="table")

    pl = sub.add_parser("labs", help="Match accredited testing labs & equipment hosts by standard/instrument")
    pl.add_argument("--method", default=None, help="Standard code or instrument keyword (e.g. 'ASTM D638', 'DSC', 'FTIR', 'tensile')")
    pl.add_argument("--state", default=None)
    pl.add_argument("--pic18-only", action="store_true")
    pl.add_argument("--fee-for-service-only", action="store_true")
    pl.add_argument("--accredited-only", action="store_true")
    pl.add_argument("--limit", type=int, default=30)
    pl.add_argument("--format", choices=["table", "json", "csv"], default="table")
    return ap


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    if args.cmd == "suppliers":
        lat = AKRON_LAT if args.near_akron else args.lat
        lon = AKRON_LON if args.near_akron else args.lon
        rows = match_suppliers(
            repo_root=args.repo_root,
            processes=args.process,
            materials=args.material,
            markets=args.market,
            certs=args.cert,
            rings=args.ring,
            state=args.state,
            county=args.county,
            pic18_only=args.pic18_only,
            pic_members_only=args.pic_members_only,
            min_size=args.min_size,
            lat=lat,
            lon=lon,
            radius_miles=args.radius_miles,
            limit=args.limit,
        )
        cols = ["site_id", "org_name", "city", "county", "state", "ring", "size_band", "certifications", "distance_miles_ref", "pic_member"]
        emit_rows(rows, args.format, cols)
        return 0
    if args.cmd == "labs":
        rows = match_labs(
            repo_root=args.repo_root,
            method_query=args.method,
            state=args.state,
            pic18_only=args.pic18_only,
            fee_for_service_only=args.fee_for_service_only,
            accredited_only=args.accredited_only,
            limit=args.limit,
        )
        cols = ["record_kind", "record_id", "host_name", "city", "state", "standard_or_class", "capability_name", "access_mode", "accreditation"]
        emit_rows(rows, args.format, cols)
        return 0
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
