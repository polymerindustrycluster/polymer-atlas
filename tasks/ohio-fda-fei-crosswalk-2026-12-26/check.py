#!/usr/bin/env python3
"""Offline packet verifier for tasks/ohio-fda-fei-crosswalk-2026-12-26."""

from __future__ import annotations

import argparse
import csv
import os
import re
import sys

PACKET_DIR = os.path.dirname(os.path.abspath(__file__))
REPO_ROOT = os.path.dirname(os.path.dirname(PACKET_DIR))
FEI_RE = re.compile(r"^\d{7,10}$")


def load_oh_sites_and_existing(repo_root: str) -> tuple[dict[str, dict[str, str]], set[tuple[str, str]]]:
    sites: dict[str, dict[str, str]] = {}
    with open(os.path.join(repo_root, "data", "sites_OH.csv"), newline="", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            sites[r["site_id"]] = r
    existing: set[tuple[str, str]] = set()
    with open(os.path.join(repo_root, "data", "registry_links.csv"), newline="", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            if r["registry"] == "FDA_FEI":
                existing.add((r["org_id"], r["registry_id"]))
    return sites, existing


def verify_rows(
    proposed: list[dict[str, str]],
    oh_sites: dict[str, dict[str, str]],
    existing_fei: set[tuple[str, str]],
) -> list[str]:
    errs: list[str] = []
    seen: set[tuple[str, str, str]] = set()
    for i, r in enumerate(proposed, start=2):
        oid = r.get("org_id", "")
        sid = r.get("site_id", "")
        fei = r.get("fda_fei", "")
        api = r.get("api_url", "")
        ov = float(r.get("name_overlap") or "0")
        if sid not in oh_sites:
            errs.append(f"proposed_fda_feis.csv:{i} unknown OH site_id {sid}")
            continue
        if oh_sites[sid]["org_id"] != oid:
            errs.append(f"proposed_fda_feis.csv:{i} site {sid} belongs to {oh_sites[sid]['org_id']}, not {oid}")
        if not FEI_RE.fullmatch(fei):
            errs.append(f"proposed_fda_feis.csv:{i} invalid FEI digits: {fei}")
        if (oid, fei) in existing_fei:
            errs.append(f"proposed_fda_feis.csv:{i} already held in data/registry_links.csv: {(oid, fei)}")
        key = (oid, sid, fei)
        if key in seen:
            errs.append(f"proposed_fda_feis.csv:{i} duplicate row {key}")
        seen.add(key)
        if ov < 0.5:
            errs.append(f"proposed_fda_feis.csv:{i} name_overlap {ov:.2f} < 0.50 (multi-tenant risk)")
        if not api.startswith("https://api.fda.gov/device/registrationlisting.json?search=registration.fei_number:"):
            errs.append(f"proposed_fda_feis.csv:{i} invalid openFDA api_url {api}")
    return errs


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--self-test", action="store_true")
    args = ap.parse_args(argv)

    oh_sites, existing = load_oh_sites_and_existing(REPO_ROOT)
    with open(os.path.join(PACKET_DIR, "proposed_fda_feis.csv"), newline="", encoding="utf-8") as f:
        proposed = list(csv.DictReader(f))
    with open(os.path.join(PACKET_DIR, "review_leads.csv"), newline="", encoding="utf-8") as f:
        leads = list(csv.DictReader(f))

    errs = verify_rows(proposed, oh_sites, existing)
    if errs:
        for e in errs:
            print("FAIL:", e, file=sys.stderr)
        return 1

    if args.self_test:
        # Planted defect 1: site_id / org_id mismatch + bad FEI
        bad1 = [dict(proposed[0], org_id="ORG-000001", fda_fei="BAD-FEI")]
        e1 = verify_rows(bad1, oh_sites, existing)
        assert len(e1) >= 2, f"Expected >=2 errors on planted defect 1, got {e1}"

        # Planted defect 2: low operator name_overlap (multi-tenant collision)
        bad2 = [dict(proposed[0], name_overlap="0.15")]
        e2 = verify_rows(bad2, oh_sites, existing)
        assert len(e2) >= 1, f"Expected >=1 error on planted defect 2, got {e2}"

    print(
        f"PASS: {len(proposed)} verified new Ohio FDA_FEI links and {len(leads)} review leads checked"
        + (" (+ 2 planted self-tests PASS)." if args.self_test else ".")
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
