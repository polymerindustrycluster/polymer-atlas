#!/usr/bin/env python3
"""Offline packet verifier for tasks/sec-cik-and-8k-pilot-2026-12-26."""

from __future__ import annotations

import argparse
import csv
import glob
import os
import re
import sys

PACKET_DIR = os.path.dirname(os.path.abspath(__file__))
REPO_ROOT = os.path.dirname(os.path.dirname(PACKET_DIR))
VALID_REGISTRIES = {"SEC_CIK", "SEC_CIK_PARENT_FILER"}
CIK_RE = re.compile(r"^\d{10}$")


def load_atlas(repo_root: str) -> tuple[set[str], set[tuple[str, str]]]:
    orgs: set[str] = set()
    for p in sorted(glob.glob(os.path.join(repo_root, "data", "organizations_*.csv"))):
        with open(p, newline="", encoding="utf-8") as f:
            for r in csv.DictReader(f):
                orgs.add(r["org_id"])
    existing_links: set[tuple[str, str]] = set()
    with open(os.path.join(repo_root, "data", "registry_links.csv"), newline="", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            if r["registry"] in VALID_REGISTRIES:
                existing_links.add((r["org_id"], r["registry"]))
    return orgs, existing_links


def verify_rows(
    proposed: list[dict[str, str]],
    events: list[dict[str, str]],
    orgs: set[str],
    existing_links: set[tuple[str, str]],
) -> list[str]:
    errors: list[str] = []
    seen_pairs: set[tuple[str, str]] = set()
    for i, r in enumerate(proposed, start=2):
        oid = r.get("org_id", "")
        reg = r.get("proposed_registry", "")
        cik = r.get("cik", "")
        ev_url = r.get("evidence_url", "")
        sic = r.get("sec_sic", "")
        if oid not in orgs:
            errors.append(f"proposed_sec_ciks.csv:{i} unknown org_id {oid}")
        if reg not in VALID_REGISTRIES:
            errors.append(f"proposed_sec_ciks.csv:{i} invalid registry {reg}")
        if not CIK_RE.fullmatch(cik):
            errors.append(f"proposed_sec_ciks.csv:{i} CIK must be 10 digits: {cik}")
        if (oid, reg) in existing_links:
            errors.append(f"proposed_sec_ciks.csv:{i} already held in data/registry_links.csv: {(oid, reg)}")
        if (oid, reg) in seen_pairs:
            errors.append(f"proposed_sec_ciks.csv:{i} duplicate row for {(oid, reg)}")
        seen_pairs.add((oid, reg))
        if not ev_url.startswith("https://data.sec.gov/submissions/CIK"):
            errors.append(f"proposed_sec_ciks.csv:{i} invalid evidence_url {ev_url}")
        if sic.startswith("737") and not (r.get("match_basis") or "").startswith("exact_ticker:"):
            errors.append(f"proposed_sec_ciks.csv:{i} software SIC {sic} on name-only match (homonym risk)")

    for i, r in enumerate(events, start=2):
        oid = r.get("org_id", "")
        cik = r.get("cik", "")
        url = r.get("filing_url", "")
        if oid not in orgs:
            errors.append(f"sec_8k_material_events_90d.csv:{i} unknown org_id {oid}")
        if not CIK_RE.fullmatch(cik):
            errors.append(f"sec_8k_material_events_90d.csv:{i} invalid CIK {cik}")
        if not url.startswith("https://www.sec.gov/"):
            errors.append(f"sec_8k_material_events_90d.csv:{i} non-SEC filing_url {url}")
    return errors


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--self-test", action="store_true")
    args = ap.parse_args(argv)

    orgs, existing = load_atlas(REPO_ROOT)
    with open(os.path.join(PACKET_DIR, "proposed_sec_ciks.csv"), newline="", encoding="utf-8") as f:
        proposed = list(csv.DictReader(f))
    with open(os.path.join(PACKET_DIR, "sec_8k_material_events_90d.csv"), newline="", encoding="utf-8") as f:
        events = list(csv.DictReader(f))

    errs = verify_rows(proposed, events, orgs, existing)
    if errs:
        for e in errs:
            print("FAIL:", e, file=sys.stderr)
        return 1

    if args.self_test:
        # Planted defect 1: malformed CIK + software homonym collision
        bad1 = [dict(proposed[0], cik="12345", sec_sic="7372", match_basis="exact_normalized_legal_name")]
        e1 = verify_rows(bad1, [], orgs, existing)
        assert len(e1) >= 2, f"Expected >=2 errors on planted defect 1, got {e1}"

        # Planted defect 2: unknown org_id + non-SEC URL on 8-K row
        bad2 = [dict(events[0], org_id="ORG-999999", filing_url="https://example.com/fake")]
        e2 = verify_rows([], bad2, orgs, existing)
        assert len(e2) >= 2, f"Expected >=2 errors on planted defect 2, got {e2}"

    print(
        f"PASS: {len(proposed)} verified SEC CIK candidates and {len(events)} Q4 2026 SEC 8-K/6-K filings checked"
        + (" (+ 2 planted self-tests PASS)." if args.self_test else ".")
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
