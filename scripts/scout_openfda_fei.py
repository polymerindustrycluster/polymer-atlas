#!/usr/bin/env python3
"""OpenFDA Medical Device Registration & Listing crosswalk tool for Polymer Atlas.

Queries the public, zero-auth openFDA API (`api.fda.gov/device/registrationlisting.json`)
for active US state device establishments and performs strict street + city + operator
binding against canonical `data/sites_<STATE>.csv` and `data/organizations_*.csv`.

Read-only against canonical `data/` files; emits review packets (`proposed_fda_feis.csv`
and `review_leads.csv`). Multi-tenant same-street collisions without operator-name overlap
are automatically diverted to `review_leads.csv` (AGENTS.md §3).
"""

from __future__ import annotations

import argparse
import csv
import glob
import json
import os
import re
import time
import urllib.error
import urllib.request
from typing import Any

USER_AGENT = "PolymerIndustryCluster-Atlas/1.0 (atlas@polymerindustrycluster.org)"

STREET_SUBS = {
    "street": "st", "avenue": "ave", "road": "rd", "drive": "dr", "boulevard": "blvd",
    "lane": "ln", "parkway": "pkwy", "prkwy": "pkwy", "court": "ct", "circle": "cir",
    "highway": "hwy", "north": "n", "south": "s", "east": "e", "west": "w",
    "suite": "ste", "building": "bldg",
}

CORP_STOP = re.compile(
    r"\b(inc|incorporated|corp|corporation|co|company|llc|ltd|limited|lp|the|usa|us|"
    r"ohio|industries|products|manufacturing|medical|plastics|polymer|polymers|rubber|group|holdings)\b"
)


def norm_street(s: str) -> str:
    s = re.sub(r"[^a-z0-9\s]", " ", (s or "").lower())
    s = re.split(r"\b(?:ste|suite|unit|bldg|apt|#)\b", s)[0]
    toks = [STREET_SUBS.get(t, t) for t in s.split()]
    return " ".join(toks).strip()


def norm_name(s: str) -> str:
    s = re.sub(r"[^a-z0-9\s]", " ", (s or "").lower())
    s = CORP_STOP.sub(" ", s)
    return re.sub(r"\s+", " ", s).strip()


def street_number(s: str) -> str:
    m = re.match(r"^(\d+)", (s or "").strip())
    return m.group(1) if m else ""


def name_overlap(atlas_name: str, fda_name: str, owner_name: str = "") -> float:
    o_toks = set(norm_name(atlas_name).split())
    f_toks = set(norm_name(fda_name).split()) | set(norm_name(owner_name).split())
    if not o_toks or not f_toks:
        return 0.0
    return len(o_toks & f_toks) / max(1, min(len(o_toks), len(f_toks)))


def match_establishments(
    fda_by_fei: dict[str, dict[str, Any]],
    sites_with_orgs: list[tuple[dict[str, str], dict[str, str]]],
    existing_fei: set[tuple[str, str]],
) -> tuple[list[dict[str, str]], list[dict[str, str]]]:
    """Bind FDA establishments to Atlas sites using strict street+city+name or name+city+street_num."""
    by_street_city: dict[tuple[str, str], list[tuple[dict[str, str], dict[str, str]]]] = {}
    by_norm_name_city: dict[tuple[str, str], list[tuple[dict[str, str], dict[str, str]]]] = {}

    for s, o in sites_with_orgs:
        ns = norm_street(s.get("street_address", ""))
        nc = (s.get("city") or "").strip().lower()
        if ns and nc:
            by_street_city.setdefault((ns, nc), []).append((s, o))
        nn = norm_name(o.get("legal_name", ""))
        if nn and nc:
            by_norm_name_city.setdefault((nn, nc), []).append((s, o))
        sn = norm_name(s.get("site_name", ""))
        if sn and nc and sn != nn:
            by_norm_name_city.setdefault((sn, nc), []).append((s, o))

    verified: list[dict[str, str]] = []
    leads: list[dict[str, str]] = []
    seen_pairs: set[tuple[str, str, str]] = set()

    for fei, est in sorted(fda_by_fei.items()):
        fs = norm_street(est.get("address_line_1", ""))
        fc = (est.get("city") or "").strip().lower()
        fn = norm_name(est.get("fda_name", ""))
        fo = norm_name(est.get("owner_operator", ""))

        def make_rec(s: dict[str, str], o: dict[str, str], basis: str, ov: float) -> dict[str, str]:
            return {
                "org_id": o["org_id"],
                "site_id": s["site_id"],
                "atlas_org_name": o["legal_name"],
                "atlas_street": s.get("street_address", ""),
                "atlas_city": s.get("city", ""),
                "atlas_county": s.get("county", ""),
                "atlas_ring": s.get("ring_primary", ""),
                "atlas_certs": o.get("certifications", ""),
                "fda_fei": fei,
                "fda_reg_num": est.get("registration_number", ""),
                "fda_name": est.get("fda_name", ""),
                "fda_owner_operator": est.get("owner_operator", ""),
                "fda_street": est.get("address_line_1", ""),
                "fda_city": est.get("city", ""),
                "fda_expiry_year": str(est.get("reg_expiry_year", "")),
                "fda_est_types": ";".join(sorted(est.get("est_types") or [])),
                "fda_product_codes": ";".join(sorted(est.get("product_codes") or [])[:8]),
                "fda_sample_devices": " | ".join(list(est.get("device_names") or [])[:3]),
                "match_basis": basis,
                "name_overlap": f"{ov:.2f}",
                "already_held": "true" if (o["org_id"], fei) in existing_fei else "false",
                "api_url": f"https://api.fda.gov/device/registrationlisting.json?search=registration.fei_number:{fei}&limit=1",
            }

        if (fs, fc) in by_street_city:
            for s, o in by_street_city[(fs, fc)]:
                key = (o["org_id"], s["site_id"], fei)
                if key in seen_pairs:
                    continue
                seen_pairs.add(key)
                ov = name_overlap(o["legal_name"], est.get("fda_name", ""), est.get("owner_operator", ""))
                if ov >= 0.5:
                    verified.append(make_rec(s, o, "exact_street_city_and_name", ov))
                else:
                    leads.append(make_rec(s, o, "exact_street_city_name_review", ov))
            continue

        for cand_n in {fn, fo}:
            if not cand_n or len(cand_n) < 5:
                continue
            if (cand_n, fc) in by_norm_name_city:
                for s, o in by_norm_name_city[(cand_n, fc)]:
                    key = (o["org_id"], s["site_id"], fei)
                    if key in seen_pairs:
                        continue
                    seen_pairs.add(key)
                    same_num = bool(street_number(s.get("street_address", "")) and street_number(s.get("street_address", "")) == street_number(est.get("address_line_1", "")))
                    if same_num:
                        verified.append(make_rec(s, o, "exact_name_city_and_street_num", 1.0))
                    else:
                        leads.append(make_rec(s, o, "exact_name_city_needs_street_verify", 1.0))
    return verified, leads


def fetch_state_fda_feis(state: str, delay: float = 0.25) -> dict[str, dict[str, Any]]:
    fda_by_fei: dict[str, dict[str, Any]] = {}
    skip = 0
    total_meta = None
    while True:
        url = (
            f"https://api.fda.gov/device/registrationlisting.json"
            f"?search=registration.state_code:{state.upper()}+AND+registration.status_code:1"
            f"&limit=1000&skip={skip}"
        )
        time.sleep(delay)
        req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
        try:
            with urllib.request.urlopen(req, timeout=20) as resp:
                payload = json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError:
            break
        total_meta = payload.get("meta", {}).get("results", {}).get("total", 0)
        results = payload.get("results", [])
        if not results:
            break
        for rec in results:
            reg = rec.get("registration") or {}
            fei = (reg.get("fei_number") or "").strip()
            if not fei:
                continue
            est = fda_by_fei.setdefault(fei, {
                "fei_number": fei,
                "registration_number": (reg.get("registration_number") or "").strip(),
                "fda_name": (reg.get("name") or "").strip(),
                "owner_operator": ((reg.get("owner_operator") or {}).get("firm_name") or "").strip(),
                "address_line_1": (reg.get("address_line_1") or "").strip(),
                "city": (reg.get("city") or "").strip(),
                "state": (reg.get("state_code") or "").strip(),
                "reg_expiry_year": str(reg.get("reg_expiry_date_year") or ""),
                "est_types": set(),
                "product_codes": set(),
                "device_names": [],
            })
            for et in (rec.get("establishment_type") or []):
                est["est_types"].add(et)
            for pr in (rec.get("products") or []):
                pc = (pr.get("product_code") or "").strip()
                if pc:
                    est["product_codes"].add(pc)
                dn = ((pr.get("openfda") or {}).get("device_name") or "").strip()
                if dn and dn not in est["device_names"] and len(est["device_names"]) < 4:
                    est["device_names"].append(dn)
        skip += len(results)
        if skip >= total_meta or skip >= 25000:
            break
    return fda_by_fei


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Crosswalk state sites against public openFDA device registrations")
    ap.add_argument("--repo-root", default=".", help="Path to polymer-atlas repo root")
    ap.add_argument("--state", default="OH", help="Two-letter US state code")
    ap.add_argument("--out-dir", required=True, help="Output directory for review packet CSVs")
    args = ap.parse_args(argv)

    state = args.state.upper()
    existing_fei: set[tuple[str, str]] = set()
    with open(os.path.join(args.repo_root, "data", "registry_links.csv"), newline="", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            if r["registry"] == "FDA_FEI":
                existing_fei.add((r["org_id"], r["registry_id"]))

    orgs: dict[str, dict[str, str]] = {}
    for p in sorted(glob.glob(os.path.join(args.repo_root, "data", "organizations_*.csv"))):
        with open(p, newline="", encoding="utf-8") as f:
            for r in csv.DictReader(f):
                if r.get("status") == "active":
                    orgs[r["org_id"]] = r

    sites_with_orgs: list[tuple[dict[str, str], dict[str, str]]] = []
    sites_path = os.path.join(args.repo_root, "data", f"sites_{state}.csv")
    with open(sites_path, newline="", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            if r.get("operating_status") == "active" and r["org_id"] in orgs:
                sites_with_orgs.append((r, orgs[r["org_id"]]))

    fda_by_fei = fetch_state_fda_feis(state)
    verified, leads = match_establishments(fda_by_fei, sites_with_orgs, existing_fei)
    os.makedirs(args.out_dir, exist_ok=True)
    for fname, rows in (("proposed_fda_feis.csv", verified), ("review_leads.csv", leads)):
        if rows:
            with open(os.path.join(args.out_dir, fname), "w", newline="", encoding="utf-8") as f:
                w = csv.DictWriter(f, fieldnames=list(rows[0].keys()), lineterminator="\n")
                w.writeheader()
                w.writerows(rows)
    print(f"State {state}: {len(fda_by_fei)} active FEIs -> {len(verified)} verified matches, {len(leads)} review leads")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
