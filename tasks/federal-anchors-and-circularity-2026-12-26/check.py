#!/usr/bin/env python3
"""
Offline deterministic verifier for tasks/federal-anchors-and-circularity-2026-12-26/.

Checks:
  1. Every ALREADY_HELD row in federal_anchors_audit.csv resolves to data/ecosystem.csv.
  2. Every MISSING_VERIFIED_CANDIDATE row has an http(s) website that does not already
     appear on a data/ecosystem.csv record (no duplicate anchor creates).
  3. Every site_id in circularity_baseline_sites.csv resolves to an active tier A–C
     site in data/sites_*.csv.
  4. --self-test plants a broken ALREADY_HELD org_id and a duplicate candidate domain
     and verifies both are rejected.
"""

from __future__ import annotations

import argparse
import csv
import glob
import os
import re
import sys
import urllib.parse

HERE = os.path.dirname(os.path.abspath(__file__))
REPO_ROOT = os.path.dirname(os.path.dirname(HERE))


def _host(url: str) -> str:
    p = urllib.parse.urlparse((url or "").strip())
    return (p.hostname or "").lower().removeprefix("www.")


def validate_anchors(rows: list[dict], eco_by_id: dict[str, dict], eco_hosts: set[str]) -> list[str]:
    errors: list[str] = []
    seen_names: set[str] = set()
    for i, r in enumerate(rows, 2):
        name = (r.get("anchor_name") or "").strip()
        status = (r.get("audit_status") or "").strip()
        oid = (r.get("existing_org_id") or "").strip()
        web = (r.get("website") or "").strip()
        if not name:
            errors.append(f"federal_anchors_audit.csv:{i} blank anchor_name")
            continue
        if name.lower() in seen_names:
            errors.append(f"federal_anchors_audit.csv:{i} duplicate anchor_name {name!r}")
        seen_names.add(name.lower())
        if status == "ALREADY_HELD":
            if oid not in eco_by_id:
                errors.append(f"federal_anchors_audit.csv:{i} ALREADY_HELD {oid!r} not in data/ecosystem.csv")
        elif status == "MISSING_VERIFIED_CANDIDATE":
            if oid:
                errors.append(f"federal_anchors_audit.csv:{i} MISSING_VERIFIED_CANDIDATE must have blank existing_org_id")
            if not re.match(r"(?i)https?://", web):
                errors.append(f"federal_anchors_audit.csv:{i} invalid website {web!r}")
            h = _host(web)
            if h and h in eco_hosts:
                errors.append(f"federal_anchors_audit.csv:{i} candidate host {h!r} already exists in data/ecosystem.csv")
        elif status not in ("STATUS_TRANSITION_HOLD", "URL_REVERIFY_HOLD"):
            errors.append(f"federal_anchors_audit.csv:{i} unknown audit_status {status!r}")
    return errors


def main() -> int:
    ap = argparse.ArgumentParser(description="Verify tasks/federal-anchors-and-circularity-2026-12-26/")
    ap.add_argument("--self-test", action="store_true")
    args = ap.parse_args()

    eco_by_id: dict[str, dict] = {}
    eco_hosts: set[str] = set()
    with open(os.path.join(REPO_ROOT, "data", "ecosystem.csv"), newline="", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            eco_by_id[r["org_id"].strip()] = r
            h = _host(r.get("website", ""))
            if h:
                eco_hosts.add(h)

    active_sites: set[str] = set()
    for sp in sorted(glob.glob(os.path.join(REPO_ROOT, "data", "sites_*.csv"))):
        with open(sp, newline="", encoding="utf-8") as f:
            for s in csv.DictReader(f):
                if s.get("operating_status") == "active" and s.get("verification_tier") in ("A", "B", "C"):
                    active_sites.add(s["site_id"].strip())

    with open(os.path.join(HERE, "federal_anchors_audit.csv"), newline="", encoding="utf-8") as f:
        anchor_rows = list(csv.DictReader(f))
    with open(os.path.join(HERE, "circularity_baseline_sites.csv"), newline="", encoding="utf-8") as f:
        circ_rows = list(csv.DictReader(f))

    errors = validate_anchors(anchor_rows, eco_by_id, eco_hosts)
    for i, r in enumerate(circ_rows, 2):
        sid = (r.get("site_id") or "").strip()
        if sid not in active_sites:
            errors.append(f"circularity_baseline_sites.csv:{i} {sid!r} not an active A-C site")

    if args.self_test:
        e1 = validate_anchors(
            [{"anchor_name": "Fake Held", "audit_status": "ALREADY_HELD", "existing_org_id": "ORG-999999", "website": "https://example.org"}],
            eco_by_id, eco_hosts,
        )
        if not any("not in data/ecosystem.csv" in x for x in e1):
            errors.append("Self-test failed: broken ALREADY_HELD ID not caught")
        e2 = validate_anchors(
            [{"anchor_name": "Dup MAGNET", "audit_status": "MISSING_VERIFIED_CANDIDATE", "existing_org_id": "", "website": "https://www.manufacturingsuccess.org"}],
            eco_by_id, eco_hosts,
        )
        if not any("already exists in data/ecosystem.csv" in x for x in e2):
            errors.append("Self-test failed: duplicate candidate host not caught")

    if errors:
        for e in errors:
            print(f"ERROR: {e}", file=sys.stderr)
        return 1

    held_n = sum(1 for r in anchor_rows if r["audit_status"] == "ALREADY_HELD")
    cand_n = sum(1 for r in anchor_rows if r["audit_status"] == "MISSING_VERIFIED_CANDIDATE")
    hold_n = len(anchor_rows) - held_n - cand_n
    print(
        f"PASS: {len(anchor_rows)} federal anchors ({held_n} held, {cand_n} verified missing candidates, {hold_n} holds) "
        f"and {len(circ_rows)} active A-C circularity baseline sites verified"
        + (" (+ 2 planted self-tests PASS)." if args.self_test else ".")
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
