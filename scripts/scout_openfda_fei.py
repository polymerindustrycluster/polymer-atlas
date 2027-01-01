#!/usr/bin/env python3
"""OpenFDA Medical Device Registration & Listing crosswalk tool for Polymer Atlas.

Queries the public, zero-auth openFDA API (`api.fda.gov/device/registrationlisting.json`)
for active US state device establishments and performs strict street + city + exact
legal-operator binding against canonical `data/sites_<STATE>.csv` and
`data/organizations_*.csv`.

Read-only against canonical `data/` files; emits review packets (`proposed_fda_feis.csv`
and `review_leads.csv`). Unresolved operator variants, street conflicts, suite conflicts,
and ambiguous multi-site/multi-owner FEIs are diverted to `review_leads.csv`
(AGENTS.md §§3-4; SCHEMA.md §4.8, R10).
"""

from __future__ import annotations

import argparse
import csv
import glob
import json
import os
import re
import sys
import time
import urllib.error
import urllib.request
from typing import Any

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
if SCRIPT_DIR not in sys.path:
    sys.path.insert(0, SCRIPT_DIR)

import facts  # noqa: E402
import matching  # noqa: E402

USER_AGENT = "PolymerIndustryCluster-Atlas/1.0 (atlas@polymerindustrycluster.org)"
FEI_URL_TEMPLATE = "https://api.fda.gov/device/registrationlisting.json?search=registration.fei_number:{fei}&limit=1"

STREET_SUBS = {
    "street": "st", "avenue": "ave", "road": "rd", "drive": "dr", "boulevard": "blvd",
    "lane": "ln", "parkway": "pkwy", "prkwy": "pkwy", "court": "ct", "circle": "cir",
    "highway": "hwy", "north": "n", "south": "s", "east": "e", "west": "w",
    "suite": "ste", "building": "bldg",
}

# Only legal entity suffixes and leading articles are stripped; distinguishing words
# (usa, medical, bioscience, plastics, foam, manufacturing, etc.) are preserved so
# distinct operators never collapse to one brand token.
LEGAL_STOP = frozenset({
    "inc", "incorporated", "corp", "corporation", "co", "company",
    "llc", "ltd", "limited", "lp", "llp", "the", "gmbh", "ag",
})

_DBA_RE = re.compile(r"\bd/?b/?a\b", re.IGNORECASE)
_PAREN_RE = re.compile(r"\([^()]*\)")


def norm_street(s: str) -> str:
    s = re.sub(r"[^a-z0-9\s]", " ", (s or "").lower())
    s = re.split(r"\b(?:ste|suite|unit|bldg|apt|#)\b", s)[0]
    toks = [STREET_SUBS.get(t, t) for t in s.split()]
    return " ".join(toks).strip()


def streets_match(atlas_street: str, fda_street: str) -> bool:
    """Require matching street number + street name, non-PO-box civic key, and no suite/building conflict."""
    na = norm_street(atlas_street)
    nb = norm_street(fda_street)
    if not na or na != nb:
        return False
    if not matching.has_civic_number(na) or len(na.split()) < 2:
        return False
    return not matching.designators_conflict(atlas_street, fda_street)


def norm_name(s: str) -> str:
    s = (s or "").lower().replace("&", " and ")
    s = re.sub(r"[^a-z0-9\s]", " ", s)
    toks = [t for t in s.split() if t not in LEGAL_STOP]
    return " ".join(toks).strip()


def operator_name_forms(name: str) -> set[str]:
    """Normalized exact forms of an operator name: full, parenthetical-stripped, and dba segments."""
    raw = (name or "").strip()
    if not raw:
        return set()
    out: set[str] = set()
    for candidate in (raw, _PAREN_RE.sub(" ", raw)):
        normed = norm_name(candidate)
        if normed:
            out.add(normed)
    if _DBA_RE.search(raw):
        for part in _DBA_RE.split(raw):
            normed = norm_name(_PAREN_RE.sub(" ", part))
            if normed:
                out.add(normed)
    return out


def exact_operator_match(atlas_name: str, fda_name: str, owner_name: str = "") -> bool:
    a_forms = operator_name_forms(atlas_name)
    f_forms = operator_name_forms(fda_name) | operator_name_forms(owner_name)
    return bool(a_forms and f_forms and (a_forms & f_forms))


def street_number(s: str) -> str:
    m = re.match(r"^(\d+)", (s or "").strip())
    return m.group(1) if m else ""


def name_overlap(atlas_name: str, fda_name: str, owner_name: str = "") -> float:
    """Max Jaccard token similarity across individual operator name forms (never unioning fda+owner)."""
    a_forms = operator_name_forms(atlas_name)
    f_forms = operator_name_forms(fda_name) | operator_name_forms(owner_name)
    if not a_forms or not f_forms:
        return 0.0
    best = 0.0
    for af in a_forms:
        ta = set(af.split())
        if not ta:
            continue
        for ff in f_forms:
            tf = set(ff.split())
            if not tf:
                continue
            score = len(ta & tf) / len(ta | tf)
            if score > best:
                best = score
    return best


def _make_rec(
    s: dict[str, str],
    o: dict[str, str],
    fei: str,
    est: dict[str, Any],
    basis: str,
    ov: float,
    existing_fei: set[tuple[str, str]],
) -> dict[str, str]:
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
        "api_url": FEI_URL_TEMPLATE.format(fei=fei),
    }


def match_establishments(
    fda_by_fei: dict[str, dict[str, Any]],
    sites_with_orgs: list[tuple[dict[str, str], dict[str, str]]],
    existing_fei: set[tuple[str, str]],
) -> tuple[list[dict[str, str]], list[dict[str, str]]]:
    """Bind FDA establishments strictly on exact street+city+legal-operator name; divert all else to leads."""
    by_street_city: dict[tuple[str, str], list[tuple[dict[str, str], dict[str, str]]]] = {}
    by_norm_name_city: dict[tuple[str, str], list[tuple[dict[str, str], dict[str, str]]]] = {}
    existing_orgs_by_fei: dict[str, set[str]] = {}

    for oid, fei in existing_fei:
        existing_orgs_by_fei.setdefault(fei, set()).add(oid)

    for s, o in sites_with_orgs:
        ns = norm_street(s.get("street_address", ""))
        nc = (s.get("city") or "").strip().lower()
        if ns and nc:
            by_street_city.setdefault((ns, nc), []).append((s, o))
        if nc:
            for form in operator_name_forms(o.get("legal_name", "")):
                if len(form) >= 5:
                    by_norm_name_city.setdefault((form, nc), []).append((s, o))

    verified: list[dict[str, str]] = []
    leads: list[dict[str, str]] = []
    seen_pairs: set[tuple[str, str, str]] = set()

    for fei, est in sorted(fda_by_fei.items()):
        fda_street = est.get("address_line_1", "")
        fs = norm_street(fda_street)
        fc = (est.get("city") or "").strip().lower()
        fda_name = est.get("fda_name", "")
        owner_name = est.get("owner_operator", "")
        linked_orgs = existing_orgs_by_fei.get(fei, set())

        if (fs, fc) in by_street_city:
            exact_candidates: list[dict[str, str]] = []
            for s, o in by_street_city[(fs, fc)]:
                key = (o["org_id"], s["site_id"], fei)
                if key in seen_pairs:
                    continue
                seen_pairs.add(key)
                ov = name_overlap(o["legal_name"], fda_name, owner_name)
                if not streets_match(s.get("street_address", ""), fda_street):
                    leads.append(_make_rec(s, o, fei, est, "exact_name_city_street_conflict", ov, existing_fei))
                elif not exact_operator_match(o["legal_name"], fda_name, owner_name):
                    leads.append(_make_rec(s, o, fei, est, "exact_street_city_name_review", ov, existing_fei))
                elif linked_orgs and o["org_id"] not in linked_orgs:
                    leads.append(_make_rec(s, o, fei, est, "fei_already_linked_other_org", ov, existing_fei))
                else:
                    exact_candidates.append(
                        _make_rec(s, o, fei, est, "exact_street_city_and_name", ov, existing_fei)
                    )
            # Enforce one-to-one owner/site binding per FEI unless resolved by human review.
            if len(exact_candidates) == 1:
                verified.extend(exact_candidates)
            elif len(exact_candidates) > 1:
                for rec in exact_candidates:
                    rec["match_basis"] = "ambiguous_multi_site_fei_review"
                    leads.append(rec)
            continue

        cand_forms = operator_name_forms(fda_name) | operator_name_forms(owner_name)
        for cand_n in sorted(cand_forms):
            if not cand_n or len(cand_n) < 5 or (cand_n, fc) not in by_norm_name_city:
                continue
            for s, o in by_norm_name_city[(cand_n, fc)]:
                key = (o["org_id"], s["site_id"], fei)
                if key in seen_pairs:
                    continue
                seen_pairs.add(key)
                ov = name_overlap(o["legal_name"], fda_name, owner_name)
                both_have_street = bool((s.get("street_address") or "").strip() and fda_street.strip())
                basis = "exact_name_city_street_conflict" if both_have_street else "exact_name_city_needs_street_verify"
                leads.append(_make_rec(s, o, fei, est, basis, ov, existing_fei))
    return verified, leads


def fetch_state_fda_feis(
    state: str,
    delay: float = 0.25,
    max_skip: int = 25000,
) -> dict[str, dict[str, Any]]:
    """Fetch all active state records from openFDA; fail closed on HTTP errors, truncation, or skip cap."""
    fda_by_fei: dict[str, dict[str, Any]] = {}
    skip = 0
    fetched_records = 0
    total_meta: int | None = None
    while True:
        url = (
            f"https://api.fda.gov/device/registrationlisting.json"
            f"?search=registration.state_code:{state.upper()}+AND+registration.status_code:1"
            f"&limit=1000&skip={skip}"
        )
        if delay > 0:
            time.sleep(delay)
        req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
        try:
            with urllib.request.urlopen(req, timeout=20) as resp:
                payload = json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            raise RuntimeError(
                f"openFDA fetch failed for {state.upper()} at skip={skip}/{total_meta}: HTTP {exc.code}"
            ) from exc
        meta_total = (payload.get("meta") or {}).get("results", {}).get("total")
        if not isinstance(meta_total, int) or meta_total < 0:
            raise RuntimeError(f"openFDA response missing meta.results.total at skip={skip}")
        total_meta = meta_total
        results = payload.get("results") or []
        if not results:
            break
        fetched_records += len(results)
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
        if skip >= total_meta:
            break
        if skip >= max_skip:
            raise RuntimeError(
                f"openFDA fetch capped for {state.upper()} at skip={skip} before total={total_meta}"
            )
    if total_meta is None or fetched_records < total_meta:
        raise RuntimeError(
            f"openFDA fetch incomplete for {state.upper()}: got {fetched_records} of {total_meta} records"
        )
    return fda_by_fei


PACKET_FIELDS = [
    "org_id", "site_id", "atlas_org_name", "atlas_street", "atlas_city", "atlas_county",
    "atlas_ring", "atlas_certs", "fda_fei", "fda_reg_num", "fda_name", "fda_owner_operator",
    "fda_street", "fda_city", "fda_expiry_year", "fda_est_types", "fda_product_codes",
    "fda_sample_devices", "match_basis", "name_overlap", "already_held", "api_url",
]


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Crosswalk state sites against public openFDA device registrations")
    ap.add_argument("--repo-root", default=".", help="Path to polymer-atlas repo root")
    ap.add_argument("--state", default="OH", help="Two-letter US state code")
    ap.add_argument("--out-dir", required=True, help="Output directory for review packet CSVs")
    args = ap.parse_args(argv)

    facts.require_filled(os.path.join(args.repo_root, "data"))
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
        with open(os.path.join(args.out_dir, fname), "w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=PACKET_FIELDS, lineterminator="\n")
            w.writeheader()
            w.writerows(rows)
    print(f"State {state}: {len(fda_by_fei)} active FEIs -> {len(verified)} verified matches, {len(leads)} review leads")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
