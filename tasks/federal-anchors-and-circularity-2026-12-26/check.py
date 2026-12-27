#!/usr/bin/env python3
"""
Offline deterministic verifier for tasks/federal-anchors-and-circularity-2026-12-26/.

Checks:
  1. Every ALREADY_HELD row in federal_anchors_audit.csv resolves to data/ecosystem.csv.
  2. Every UNVERIFIED_CANDIDATE_LEAD row has an http(s) website that does not already
     appear on a data/ecosystem.csv record (no duplicate anchor creates).
  3. circularity_baseline_sites.csv matches the full deterministic extract rebuilt from
     active tier A-C sites in data/sites_*.csv (processes, materials, site_type) with
     no dropped, added, duplicate, or altered rows.
  4. --self-test plants a broken ALREADY_HELD org_id, a duplicate candidate host,
     a 130-of-140 row truncation, an added bogus site, and an altered row field.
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

CIRC_RE = re.compile(
    r"recycl|pyrolysis|regrind|reclaim|pcr|circular|devulcan|depolymer|pelletiz",
    re.I,
)
CHECKED_CIRC_COLS = (
    "org_id",
    "city",
    "county",
    "state",
    "ring_primary",
    "site_type",
    "matched_circularity_terms",
    "processes",
    "materials",
    "employee_band_site",
    "verification_tier",
)


def _host(url: str) -> str:
    p = urllib.parse.urlparse((url or "").strip())
    return (p.hostname or "").lower().removeprefix("www.")


def build_expected_circularity_rows(repo_root: str) -> dict[str, dict[str, str]]:
    expected: dict[str, dict[str, str]] = {}
    site_files = sorted(glob.glob(os.path.join(repo_root, "data", "sites_*.csv")))
    if not site_files:
        raise FileNotFoundError(f"No data/sites_*.csv files found under {repo_root}")
    for sp in site_files:
        with open(sp, newline="", encoding="utf-8") as f:
            for s in csv.DictReader(f):
                if s.get("operating_status") != "active" or s.get("verification_tier") not in ("A", "B", "C"):
                    continue
                pmst = " ".join([s.get("processes", ""), s.get("materials", ""), s.get("site_type", "")])
                if not CIRC_RE.search(pmst):
                    continue
                terms = sorted({m.group(0).lower() for m in CIRC_RE.finditer(pmst)})
                sid = (s.get("site_id") or "").strip()
                expected[sid] = {
                    "org_id": (s.get("org_id") or "").strip(),
                    "city": (s.get("city") or "").strip(),
                    "county": (s.get("county") or "").strip(),
                    "state": (s.get("state") or "").strip(),
                    "ring_primary": (s.get("ring_primary") or "").strip(),
                    "site_type": (s.get("site_type") or "").strip(),
                    "matched_circularity_terms": ";".join(terms),
                    "processes": (s.get("processes") or "").strip(),
                    "materials": (s.get("materials") or "").strip(),
                    "employee_band_site": (s.get("employee_band_site") or "").strip() or "unknown",
                    "verification_tier": (s.get("verification_tier") or "").strip(),
                }
    return expected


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
        elif status == "UNVERIFIED_CANDIDATE_LEAD":
            if oid:
                errors.append(f"federal_anchors_audit.csv:{i} UNVERIFIED_CANDIDATE_LEAD must have blank existing_org_id")
            if not re.match(r"(?i)https?://", web):
                errors.append(f"federal_anchors_audit.csv:{i} invalid website {web!r}")
            h = _host(web)
            if h and h in eco_hosts:
                errors.append(f"federal_anchors_audit.csv:{i} candidate host {h!r} already exists in data/ecosystem.csv")
        elif status not in ("STATUS_TRANSITION_HOLD", "URL_REVERIFY_HOLD"):
            errors.append(f"federal_anchors_audit.csv:{i} unknown audit_status {status!r}")
    return errors


def validate_circularity(rows: list[dict], expected: dict[str, dict[str, str]]) -> list[str]:
    errors: list[str] = []
    seen: set[str] = set()
    for i, r in enumerate(rows, 2):
        sid = (r.get("site_id") or "").strip()
        if not sid:
            errors.append(f"circularity_baseline_sites.csv:{i} blank site_id")
            continue
        if sid in seen:
            errors.append(f"circularity_baseline_sites.csv:{i} duplicate site_id {sid!r}")
            continue
        seen.add(sid)
        exp = expected.get(sid)
        if exp is None:
            errors.append(f"circularity_baseline_sites.csv:{i} unexpected site_id {sid!r} not in rebuilt circularity set")
            continue
        for col in CHECKED_CIRC_COLS:
            got = (r.get(col) or "").strip()
            if got != exp[col]:
                errors.append(
                    f"circularity_baseline_sites.csv:{i} {sid}.{col}={got!r} != expected {exp[col]!r}"
                )
    missing = sorted(set(expected) - seen)
    if missing:
        sample = ", ".join(missing[:5])
        errors.append(
            f"circularity_baseline_sites.csv missing {len(missing)} expected row(s) (e.g. {sample})"
        )
    return errors


def run_self_tests(
    eco_by_id: dict[str, dict],
    eco_hosts: set[str],
    expected_circ: dict[str, dict[str, str]],
    circ_rows: list[dict],
) -> list[str]:
    errors: list[str] = []
    e1 = validate_anchors(
        [{"anchor_name": "Fake Held", "audit_status": "ALREADY_HELD", "existing_org_id": "ORG-999999", "website": "https://example.org"}],
        eco_by_id, eco_hosts,
    )
    if not any("not in data/ecosystem.csv" in x for x in e1):
        errors.append("Self-test failed: broken ALREADY_HELD ID not caught")

    e2 = validate_anchors(
        [{"anchor_name": "Dup MAGNET", "audit_status": "UNVERIFIED_CANDIDATE_LEAD", "existing_org_id": "", "website": "https://www.manufacturingsuccess.org"}],
        eco_by_id, eco_hosts,
    )
    if not any("already exists in data/ecosystem.csv" in x for x in e2):
        errors.append("Self-test failed: duplicate candidate host not caught")

    truncated = circ_rows[:10]
    e3 = validate_circularity(truncated, expected_circ)
    if not any(f"missing {len(expected_circ) - len(truncated)} expected row(s)" in x for x in e3):
        errors.append("Self-test failed: 130-of-140 circularity row truncation not caught")

    added = list(circ_rows) + [{"site_id": "SITE-999999", **{c: "" for c in CHECKED_CIRC_COLS}}]
    e4 = validate_circularity(added, expected_circ)
    if not any("unexpected site_id 'SITE-999999'" in x for x in e4):
        errors.append("Self-test failed: unexpected added circularity row not caught")

    altered = [dict(r) for r in circ_rows]
    altered[0]["state"] = "ZZ"
    e5 = validate_circularity(altered, expected_circ)
    if not any(".state='ZZ'" in x for x in e5):
        errors.append("Self-test failed: altered circularity row field not caught")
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

    expected_circ = build_expected_circularity_rows(REPO_ROOT)

    with open(os.path.join(HERE, "federal_anchors_audit.csv"), newline="", encoding="utf-8") as f:
        anchor_rows = list(csv.DictReader(f))
    with open(os.path.join(HERE, "circularity_baseline_sites.csv"), newline="", encoding="utf-8") as f:
        circ_rows = list(csv.DictReader(f))

    errors = validate_anchors(anchor_rows, eco_by_id, eco_hosts)
    errors.extend(validate_circularity(circ_rows, expected_circ))

    if args.self_test:
        errors.extend(run_self_tests(eco_by_id, eco_hosts, expected_circ, circ_rows))

    if errors:
        for e in errors:
            print(f"ERROR: {e}", file=sys.stderr)
        return 1

    held_n = sum(1 for r in anchor_rows if r["audit_status"] == "ALREADY_HELD")
    cand_n = sum(1 for r in anchor_rows if r["audit_status"] == "UNVERIFIED_CANDIDATE_LEAD")
    hold_n = len(anchor_rows) - held_n - cand_n
    print(
        f"PASS: {len(anchor_rows)} federal anchors ({held_n} held, {cand_n} unverified candidate leads, {hold_n} holds) "
        f"and {len(circ_rows)}/{len(expected_circ)} active A-C circularity baseline sites match canonical rebuild"
        + (" (+ 5 planted self-tests PASS)." if args.self_test else ".")
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
