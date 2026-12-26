#!/usr/bin/env python3
"""Offline packet verifier for tasks/ohio-fda-fei-crosswalk-2026-12-26."""

from __future__ import annotations

import argparse
import csv
import glob
import json
import os
import re
import sys
from typing import Any
from urllib.parse import parse_qs, urlparse

PACKET_DIR = os.path.dirname(os.path.abspath(__file__))
REPO_ROOT = os.path.dirname(os.path.dirname(PACKET_DIR))
SCRIPTS_DIR = os.path.join(REPO_ROOT, "scripts")
if SCRIPTS_DIR not in sys.path:
    sys.path.insert(0, SCRIPTS_DIR)

import scout_openfda_fei as sof  # noqa: E402

FEI_RE = re.compile(r"^\d{7,10}$")
MANIFEST_PATH = os.path.join(PACKET_DIR, "expected_packet_manifest.json")
REQUIRED_PACKET_COLS = {
    "org_id", "site_id", "atlas_org_name", "atlas_street", "atlas_city",
    "atlas_county", "atlas_ring", "atlas_certs", "fda_fei", "fda_reg_num",
    "fda_name", "fda_owner_operator", "fda_street", "fda_city",
    "fda_expiry_year", "fda_est_types", "fda_product_codes",
    "fda_sample_devices", "match_basis", "name_overlap", "already_held",
    "api_url",
}
STABLE_FDA_FIELDS = (
    "fda_fei", "fda_reg_num", "fda_name", "fda_owner_operator",
    "fda_street", "fda_city", "fda_expiry_year", "fda_est_types",
    "fda_product_codes", "fda_sample_devices", "api_url",
)


def _read_csv_checked(path: str, required_cols: set[str]) -> list[dict[str, str]]:
    if not os.path.exists(path):
        raise FileNotFoundError(f"Required CSV missing: {path}")
    with open(path, newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        fields = reader.fieldnames
        if not fields or len(set(fields)) != len(fields):
            raise ValueError(f"Invalid or repeated CSV header in {path}")
        if not required_cols.issubset(fields):
            missing = sorted(required_cols - set(fields))
            raise ValueError(f"Missing required columns in {path}: {missing}")
        rows = list(reader)
    for idx, row in enumerate(rows, 2):
        if None in row or any(v is None for v in row.values()):
            raise ValueError(f"Malformed CSV row at {path}:{idx}")
    return rows


def load_manifest(path: str = MANIFEST_PATH) -> dict[str, Any]:
    if not os.path.exists(path):
        raise FileNotFoundError(f"Frozen packet manifest missing: {path}")
    with open(path, encoding="utf-8") as f:
        data = json.load(f)
    if not isinstance(data, dict):
        raise ValueError("Manifest must be a JSON object")
    for req in ("provenance", "reconciliation", "fda_records", "original_bindings", "expected_proposed_keys", "expected_lead_keys"):
        if req not in data:
            raise ValueError(f"Manifest missing required key: {req}")
    if not isinstance(data["fda_records"], dict) or not data["fda_records"]:
        raise ValueError("Manifest fda_records must be a non-empty object")
    if not isinstance(data["original_bindings"], list) or not data["original_bindings"]:
        raise ValueError("Manifest original_bindings must be a non-empty list")
    return data


def load_atlas_state(
    repo_root: str,
) -> tuple[dict[str, dict[str, str]], dict[str, dict[str, str]], set[tuple[str, str]]]:
    sites: dict[str, dict[str, str]] = {}
    for r in _read_csv_checked(os.path.join(repo_root, "data", "sites_OH.csv"), {"site_id", "org_id", "operating_status"}):
        sites[r["site_id"]] = r
    orgs: dict[str, dict[str, str]] = {}
    for path in sorted(glob.glob(os.path.join(repo_root, "data", "organizations_*.csv"))):
        for r in _read_csv_checked(path, {"org_id", "legal_name", "status"}):
            if r.get("status") == "active":
                orgs[r["org_id"]] = r
    existing: set[tuple[str, str]] = set()
    for r in _read_csv_checked(os.path.join(repo_root, "data", "registry_links.csv"), {"org_id", "registry", "registry_id"}):
        if r["registry"] == "FDA_FEI":
            existing.add((r["org_id"], r["registry_id"]))
    return sites, orgs, existing


def _expected_api_url(fei: str) -> str:
    return sof.FEI_URL_TEMPLATE.format(fei=fei)


def _url_binds_fei(api_url: str, fei: str) -> bool:
    if api_url != _expected_api_url(fei):
        return False
    parsed = urlparse(api_url)
    qs = parse_qs(parsed.query, strict_parsing=True)
    return (
        parsed.scheme == "https"
        and parsed.netloc == "api.fda.gov"
        and parsed.path == "/device/registrationlisting.json"
        and qs.get("search") == [f"registration.fei_number:{fei}"]
        and qs.get("limit") == ["1"]
    )


def _build_manifest_fda_map(manifest: dict[str, Any]) -> dict[str, dict[str, Any]]:
    fda_by_fei: dict[str, dict[str, Any]] = {}
    for fei, r in manifest["fda_records"].items():
        if not FEI_RE.fullmatch(fei) or r.get("fda_fei") != fei:
            raise ValueError(f"Manifest fda_records invalid entry for {fei!r}")
        fda_by_fei[fei] = {
            "fei_number": fei,
            "registration_number": r.get("fda_reg_num", ""),
            "fda_name": r.get("fda_name", ""),
            "owner_operator": r.get("fda_owner_operator", ""),
            "address_line_1": r.get("fda_street", ""),
            "city": r.get("fda_city", ""),
            "reg_expiry_year": r.get("fda_expiry_year", ""),
            "est_types": {x for x in r.get("fda_est_types", "").split(";") if x},
            "product_codes": {x for x in r.get("fda_product_codes", "").split(";") if x},
            "device_names": [x for x in r.get("fda_sample_devices", "").split(" | ") if x],
        }
    return fda_by_fei


def _check_proposed_row(
    idx: int,
    r: dict[str, str],
    oh_sites: dict[str, dict[str, str]],
    orgs: dict[str, dict[str, str]],
    existing_by_fei: dict[str, set[str]],
) -> list[str]:
    errs: list[str] = []
    oid = r.get("org_id", "")
    sid = r.get("site_id", "")
    fei = r.get("fda_fei", "")
    api = r.get("api_url", "")
    if sid not in oh_sites:
        return [f"proposed_fda_feis.csv:{idx} unknown OH site_id {sid}"]
    site = oh_sites[sid]
    if site.get("operating_status") != "active":
        errs.append(f"proposed_fda_feis.csv:{idx} site {sid} is not active")
    if site["org_id"] != oid:
        errs.append(f"proposed_fda_feis.csv:{idx} site {sid} belongs to {site['org_id']}, not {oid}")
    if oid not in orgs:
        errs.append(f"proposed_fda_feis.csv:{idx} unknown or inactive org_id {oid}")
    if not FEI_RE.fullmatch(fei):
        errs.append(f"proposed_fda_feis.csv:{idx} invalid FEI digits: {fei}")
    if fei in existing_by_fei:
        errs.append(f"proposed_fda_feis.csv:{idx} FEI {fei} already held in data/registry_links.csv by {sorted(existing_by_fei[fei])}")
    if not _url_binds_fei(api, fei):
        errs.append(f"proposed_fda_feis.csv:{idx} api_url does not match exact FEI {fei}: {api}")
    if r.get("already_held") != "false":
        errs.append(f"proposed_fda_feis.csv:{idx} already_held must be false")
    if r.get("match_basis") != "exact_street_city_and_name":
        errs.append(f"proposed_fda_feis.csv:{idx} disallowed match_basis: {r.get('match_basis')}")
    if not sof.streets_match(site.get("street_address", ""), r.get("fda_street", "")):
        errs.append(f"proposed_fda_feis.csv:{idx} street mismatch: {site.get('street_address', '')!r} vs {r.get('fda_street', '')!r}")
    if (site.get("city") or "").strip().lower() != (r.get("fda_city") or "").strip().lower():
        errs.append(f"proposed_fda_feis.csv:{idx} city mismatch: {site.get('city', '')!r} vs {r.get('fda_city', '')!r}")
    if oid in orgs:
        org_name = orgs[oid]["legal_name"]
        if not sof.exact_operator_match(org_name, r.get("fda_name", ""), r.get("fda_owner_operator", "")):
            errs.append(f"proposed_fda_feis.csv:{idx} operator mismatch: {org_name!r} vs {r.get('fda_name', '')!r} / {r.get('fda_owner_operator', '')!r}")
        recomputed = sof.name_overlap(org_name, r.get("fda_name", ""), r.get("fda_owner_operator", ""))
        claimed = float(r.get("name_overlap") or "0")
        if abs(recomputed - claimed) > 1e-2 or recomputed < 1.0:
            errs.append(f"proposed_fda_feis.csv:{idx} name_overlap claimed={claimed:.2f} recomputed={recomputed:.2f} (must be 1.00)")
    return errs


def verify_rows(
    proposed: list[dict[str, str]],
    leads: list[dict[str, str]],
    oh_sites: dict[str, dict[str, str]],
    orgs: dict[str, dict[str, str]],
    existing_fei: set[tuple[str, str]],
    manifest: dict[str, Any],
) -> tuple[list[str], list[str]]:
    errs: list[str] = []
    notes: list[str] = []
    existing_by_fei: dict[str, set[str]] = {}
    for oid, fei in existing_fei:
        existing_by_fei.setdefault(fei, set()).add(oid)

    manifest_fda = manifest["fda_records"]
    manifest_bindings = {
        (b["org_id"], b["site_id"], b["fda_fei"]): b for b in manifest["original_bindings"]
    }
    dropped_keys = {
        (b["org_id"], b["site_id"], b["fda_fei"]) for b in manifest["reconciliation"]["dropped_bindings"]
    }
    dropped_feis = {b["fda_fei"] for b in manifest["reconciliation"]["dropped_bindings"]}
    exp_proposed_keys = {tuple(k) for k in manifest["expected_proposed_keys"]}
    exp_lead_keys = {tuple(k) for k in manifest["expected_lead_keys"]}

    # Reconcile frozen 87-FEI capture count against retained 86-FEI packet counts.
    recon = manifest["reconciliation"]
    if len(manifest_fda) != recon["original_unique_feis"]:
        errs.append(f"manifest original_unique_feis mismatch: {len(manifest_fda)} vs {recon['original_unique_feis']}")
    expected_retained_feis = set(manifest_fda) - dropped_feis
    if len(expected_retained_feis) != recon["retained_unique_feis"]:
        errs.append(
            f"manifest retained_unique_feis mismatch: {len(expected_retained_feis)} vs {recon['retained_unique_feis']}"
        )
    if len(manifest_bindings) - len(dropped_keys) != len(exp_proposed_keys) + len(exp_lead_keys):
        errs.append("manifest binding counts do not reconcile with dropped and expected keys")

    seen_rows: set[tuple[str, str, str]] = set()
    fei_owner: dict[str, tuple[str, str]] = {}
    proposed_feis: set[str] = set()
    proposed_by_key: dict[tuple[str, str, str], dict[str, str]] = {}

    for i, r in enumerate(proposed, start=2):
        errs.extend(_check_proposed_row(i, r, oh_sites, orgs, existing_by_fei))
        key = (r.get("org_id", ""), r.get("site_id", ""), r.get("fda_fei", ""))
        if key in seen_rows:
            errs.append(f"proposed_fda_feis.csv:{i} duplicate row {key}")
        seen_rows.add(key)
        fei = r.get("fda_fei", "")
        owner = (r.get("org_id", ""), r.get("site_id", ""))
        if fei in fei_owner and fei_owner[fei] != owner:
            errs.append(f"proposed_fda_feis.csv:{i} duplicate FEI {fei} assigned to {owner} and {fei_owner[fei]}")
        fei_owner[fei] = owner
        proposed_feis.add(fei)
        proposed_by_key[key] = r

    lead_by_key: dict[tuple[str, str, str], dict[str, str]] = {}
    for i, r in enumerate(leads, start=2):
        oid, sid, fei, api = r.get("org_id", ""), r.get("site_id", ""), r.get("fda_fei", ""), r.get("api_url", "")
        if sid not in oh_sites or oh_sites[sid]["org_id"] != oid:
            errs.append(f"review_leads.csv:{i} invalid site/org pair {(oid, sid)}")
        if not FEI_RE.fullmatch(fei):
            errs.append(f"review_leads.csv:{i} invalid FEI digits: {fei}")
        if not _url_binds_fei(api, fei):
            errs.append(f"review_leads.csv:{i} api_url does not match exact FEI {fei}: {api}")
        if fei in proposed_feis:
            errs.append(f"review_leads.csv:{i} FEI {fei} conflicts with proposed_fda_feis.csv")
        key = (oid, sid, fei)
        if key in lead_by_key:
            errs.append(f"review_leads.csv:{i} duplicate lead row {key}")
        lead_by_key[key] = r

    # Verify exact row keys and every stable identity/street/FEI/URL field against the frozen manifest.
    for key in sorted(exp_proposed_keys - set(proposed_by_key)):
        errs.append(f"proposed_fda_feis.csv missing manifest row {key}")
    for key in sorted(set(proposed_by_key) - exp_proposed_keys):
        errs.append(f"proposed_fda_feis.csv unexpected row not in manifest: {key}")
    for key in sorted(exp_lead_keys - set(lead_by_key)):
        errs.append(f"review_leads.csv missing manifest row {key}")
    for key in sorted(set(lead_by_key) - exp_lead_keys):
        errs.append(f"review_leads.csv unexpected row not in manifest: {key}")

    for label, row_map in (("proposed_fda_feis.csv", proposed_by_key), ("review_leads.csv", lead_by_key)):
        for key, row in sorted(row_map.items()):
            fei = key[2]
            if fei not in manifest_fda:
                errs.append(f"{label} row {key} FEI not in frozen manifest")
                continue
            mf = manifest_fda[fei]
            for fld in STABLE_FDA_FIELDS:
                if row.get(fld, "") != mf.get(fld, ""):
                    errs.append(
                        f"{label} row {key} field {fld!r} mismatch vs frozen manifest: "
                        f"{row.get(fld, '')!r} != {mf.get(fld, '')!r}"
                    )
            if key not in manifest_bindings:
                errs.append(f"{label} row {key} binding not in frozen manifest original_bindings")
                continue
            mb = manifest_bindings[key]
            for fld in ("atlas_street", "atlas_city"):
                if row.get(fld, "") != mb.get(fld, ""):
                    errs.append(
                        f"{label} row {key} field {fld!r} mismatch vs frozen manifest: "
                        f"{row.get(fld, '')!r} != {mb.get(fld, '')!r}"
                    )

    actual_retained_feis = {r.get("fda_fei", "") for r in proposed + leads}
    if actual_retained_feis != expected_retained_feis:
        errs.append(
            f"retained FEI set mismatch vs frozen manifest reconciliation: "
            f"missing={sorted(expected_retained_feis - actual_retained_feis)} "
            f"extra={sorted(actual_retained_feis - expected_retained_feis)}"
        )

    # Recompute eligibility from the INDEPENDENT frozen 87-FEI manifest and canonical Atlas tables.
    sites_with_orgs = [
        (s, orgs[s["org_id"]])
        for s in oh_sites.values()
        if s.get("operating_status") == "active" and s["org_id"] in orgs
    ]
    frozen_fda_map = _build_manifest_fda_map(manifest)
    exp_verified, exp_leads = sof.match_establishments(frozen_fda_map, sites_with_orgs, existing_fei)
    exp_v_by_key = {(r["org_id"], r["site_id"], r["fda_fei"]): r for r in exp_verified}
    exp_l_by_key = {(r["org_id"], r["site_id"], r["fda_fei"]): r for r in exp_leads}

    for key in sorted(dropped_keys):
        if key in exp_v_by_key or key in exp_l_by_key:
            errs.append(f"documented dropped binding {key} unexpectedly matched under current matcher")

    for key, row in proposed_by_key.items():
        if key not in exp_v_by_key:
            errs.append(f"proposed_fda_feis.csv row {key} failed recomputed eligibility")
        elif row.get("name_overlap") != exp_v_by_key[key]["name_overlap"]:
            errs.append(f"proposed_fda_feis.csv row {key} name_overlap drift vs recomputed")

    for key in sorted(exp_v_by_key):
        if key in proposed_by_key:
            continue
        lead_row = lead_by_key.get(key)
        site_street = (oh_sites.get(key[1], {}).get("street_address") or "").strip()
        # Allow a held blank-street lead when a newer main filled the site's street after snapshot.
        if lead_row is not None and not (lead_row.get("atlas_street") or "").strip() and site_street:
            notes.append(f"lead {key} became eligible on current data (blank at snapshot, now {site_street!r})")
        else:
            errs.append(f"recomputed verified match missing from proposed_fda_feis.csv: {key}")

    for key in sorted(exp_l_by_key):
        if key not in lead_by_key:
            errs.append(f"recomputed lead missing from review_leads.csv: {key}")

    for key, lead_row in sorted(lead_by_key.items()):
        if key in exp_l_by_key:
            if lead_row.get("match_basis") != exp_l_by_key[key]["match_basis"]:
                errs.append(f"review_leads.csv row {key} match_basis drift: {lead_row.get('match_basis')} vs {exp_l_by_key[key]['match_basis']}")
            continue
        if key in exp_v_by_key and not (lead_row.get("atlas_street") or "").strip() and (oh_sites.get(key[1], {}).get("street_address") or "").strip():
            continue
        errs.append(f"review_leads.csv row {key} not reproduced from frozen manifest")

    return errs, notes


def _run_self_tests(
    proposed: list[dict[str, str]],
    leads: list[dict[str, str]],
    oh_sites: dict[str, dict[str, str]],
    orgs: dict[str, dict[str, str]],
    existing: set[tuple[str, str]],
    manifest: dict[str, Any],
) -> None:
    def expect_fail(label: str, p: list[dict[str, str]], ld: list[dict[str, str]], needle: str, mf: dict[str, Any] = manifest) -> None:
        errs, _ = verify_rows(p, ld, oh_sites, orgs, existing, mf)
        assert any(needle in e for e in errs), f"{label}: expected error containing {needle!r}, got {errs}"

    # 1. Site/org mismatch + bad FEI
    expect_fail("site_org_bad_fei", [dict(proposed[0], org_id="ORG-000001", fda_fei="BAD-FEI")] + proposed[1:], leads, "invalid FEI")
    # 2. Low name_overlap
    expect_fail("low_overlap", [dict(proposed[0], name_overlap="0.15")] + proposed[1:], leads, "name_overlap")
    # 3. Swapped FDA URL between two proposals
    swapped = [dict(r) for r in proposed]
    swapped[0]["api_url"] = swapped[1]["api_url"]
    expect_fail("swapped_url", swapped, leads, "api_url does not match exact FEI")
    # 4. Duplicate FEI copied across two distinct owners
    dup_owner = [dict(r) for r in proposed]
    dup_owner[0]["fda_fei"] = dup_owner[1]["fda_fei"]
    dup_owner[0]["api_url"] = dup_owner[1]["api_url"]
    expect_fail("dup_fei_owner", dup_owner, leads, "duplicate FEI")
    # 5. Contradictory street accepted with score 1.00
    bad_street = [dict(r) for r in proposed]
    bad_street[0]["fda_street"] = "99999 Contradictory Rd"
    expect_fail("contradictory_street", bad_street, leads, "street mismatch")
    # 6. Distinct operator sharing one brand word (Tosoh USA vs Tosoh Bioscience)
    tosoh_lead = next(r for r in leads if r["fda_fei"] == "3005529799")
    expect_fail("tosoh_distinct_op", proposed + [dict(tosoh_lead, match_basis="exact_street_city_and_name", name_overlap="1.00")], [r for r in leads if r["fda_fei"] != "3005529799"], "operator mismatch")
    # 7. Dropped row of a multi-site lead FEI
    dup_idx = next(i for i, r in enumerate(leads) if r["fda_fei"] == "1527821")
    expect_fail("dropped_lead", proposed, leads[:dup_idx] + leads[dup_idx + 1:], "missing manifest row")
    # 8. Swapped URL on a review lead row
    bad_lead_url = [dict(r) for r in leads]
    bad_lead_url[0]["api_url"] = proposed[0]["api_url"]
    expect_fail("swapped_lead_url", proposed, bad_lead_url, "api_url does not match exact FEI")
    # 9. Tampered match_basis on a review lead row
    bad_lead_basis = [dict(r) for r in leads]
    bad_lead_basis[0]["match_basis"] = "exact_street_city_and_name"
    expect_fail("tampered_lead_basis", proposed, bad_lead_basis, "match_basis drift")
    # 10. R2 regression: remove sole proposal for FEI 3043739177
    expect_fail("drop_sole_proposal_3043739177", [r for r in proposed if r["fda_fei"] != "3043739177"], leads, "missing manifest row")
    # 11. R2 regression: remove sole lead for FEI 3047840716
    expect_fail("drop_sole_lead_3047840716", proposed, [r for r in leads if r["fda_fei"] != "3047840716"], "missing manifest row")
    # 12. R2 regression: swap FEI + matching URL between proposal rows 2 and 3 (indices 0 and 1)
    p_swap_pair = [dict(r) for r in proposed]
    for fld in ("fda_fei", "api_url"):
        p_swap_pair[0][fld], p_swap_pair[1][fld] = p_swap_pair[1][fld], p_swap_pair[0][fld]
    expect_fail("swap_fei_url_rows_2_3", p_swap_pair, leads, "missing manifest row")
    # 13. Alter stable FDA street / registration number on a lead row
    l_bad_reg = [dict(r) for r in leads]
    l_bad_reg[0]["fda_reg_num"] = "9999999"
    expect_fail("tampered_lead_reg_num", proposed, l_bad_reg, "mismatch vs frozen manifest")
    # 14. Malformed CSV header fails visibly
    import tempfile
    with tempfile.NamedTemporaryFile("w", suffix=".csv", delete=False, encoding="utf-8") as tf:
        tf.write("org_id,site_id\nORG-1,SITE-1\n")
        tmp_path = tf.name
    try:
        try:
            _read_csv_checked(tmp_path, REQUIRED_PACKET_COLS)
            raise AssertionError("Expected ValueError on missing CSV columns")
        except ValueError:
            pass
    finally:
        os.unlink(tmp_path)
    # 15. Reintroduced manifest reconciliation mismatch fails visibly
    bad_mf = json.loads(json.dumps(manifest))
    bad_mf["reconciliation"]["original_unique_feis"] = 999
    expect_fail("bad_manifest_count", proposed, leads, "original_unique_feis mismatch", mf=bad_mf)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--self-test", action="store_true")
    args = ap.parse_args(argv)

    oh_sites, orgs, existing = load_atlas_state(REPO_ROOT)
    manifest = load_manifest(MANIFEST_PATH)
    proposed = _read_csv_checked(os.path.join(PACKET_DIR, "proposed_fda_feis.csv"), REQUIRED_PACKET_COLS)
    leads = _read_csv_checked(os.path.join(PACKET_DIR, "review_leads.csv"), REQUIRED_PACKET_COLS)

    errs, notes = verify_rows(proposed, leads, oh_sites, orgs, existing, manifest)
    if errs:
        for e in errs:
            print("FAIL:", e, file=sys.stderr)
        return 1

    if args.self_test:
        _run_self_tests(proposed, leads, oh_sites, orgs, existing, manifest)

    for note in notes:
        print("NOTE:", note)
    print(
        f"PASS: {len(proposed)} proposed Ohio FDA_FEI links and {len(leads)} review leads "
        f"({manifest['reconciliation']['retained_unique_feis']} retained unique FEIs reconciled from "
        f"{manifest['reconciliation']['original_unique_feis']} captured; offline packet consistency only)"
        + (" (+ 15 planted self-tests PASS)." if args.self_test else ".")
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
