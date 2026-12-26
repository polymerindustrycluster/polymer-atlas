#!/usr/bin/env python3
"""
Offline deterministic verifier for tasks/pic-member-newsrooms-2026-12-26/.

Checks:
  1. Every org_id in proposed_newsrooms.csv resolves to an organization shard
     AND to an active organization row in data/members.csv (record_class=organization).
  2. Every proposed_newsroom_url passes V-58 exact same-registrable-domain check
     against the canonical website in data/organizations_*.csv.
  3. Every proposed URL is http(s) with no whitespace and never sits on a blocked
     host (LinkedIn / licensed publishers per AGENTS.md §4–§5).
  4. No row overwrites an existing non-blank newsroom_url or newsroom_feed_url,
     and no org_id is duplicated across proposed_newsrooms.csv and triage_held_members.csv.
  5. Every org_id in proposed_ecosystem_newsrooms.csv resolves to data/ecosystem.csv
     and passes same-registrable-domain check on proposed_newsroom_url.
  6. --self-test plants an off-domain V-58 violation and a blocked-host violation
     and confirms the checker catches both.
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

_SLD2 = {
    "co", "com", "org", "net", "ac", "gov", "edu", "ne", "or", "go", "gob",
    "nic", "ltd", "plc", "sch", "mil",
}
BLOCKED_HOSTS = {
    "linkedin.com", "zoominfo.com", "dnb.com", "data-axle.com", "dataaxle.com",
    "plasticsnews.com", "rubbernews.com", "crain.com",
}


def url_host(url: str) -> str | None:
    if not url or any(c.isspace() for c in url):
        return None
    try:
        p = urllib.parse.urlparse(url if "://" in url else "https://" + url)
        _ = p.port
        host = (p.hostname or "").rstrip(".").encode("idna").decode("ascii").lower()
    except (ValueError, UnicodeError):
        return None
    if p.scheme.lower() not in ("http", "https") or "." not in host:
        return None
    return host


def reg_domain(url: str) -> str:
    host = url_host(url) or ""
    parts = host.split(".")
    if len(parts) >= 3 and parts[-2] in _SLD2 and len(parts[-1]) == 2:
        return ".".join(parts[-3:])
    return ".".join(parts[-2:]) if host else ""


def validate_proposed_rows(
    rows: list[dict],
    orgs: dict[str, dict],
    member_org_ids: set[str],
) -> list[str]:
    errors: list[str] = []
    seen: set[str] = set()
    for i, r in enumerate(rows, 2):
        oid = (r.get("org_id") or "").strip()
        if not oid:
            errors.append(f"proposed_newsrooms.csv:{i} blank org_id")
            continue
        if oid in seen:
            errors.append(f"proposed_newsrooms.csv:{i} duplicate org_id {oid}")
        seen.add(oid)
        if oid not in orgs:
            errors.append(f"proposed_newsrooms.csv:{i} {oid} missing from data/organizations_*.csv")
            continue
        if oid not in member_org_ids:
            errors.append(f"proposed_newsrooms.csv:{i} {oid} is not an organization row in data/members.csv")
        o = orgs[oid]
        nr = (r.get("proposed_newsroom_url") or "").strip()
        fd = (r.get("proposed_feed_url") or "").strip()
        if not nr and not fd:
            errors.append(f"proposed_newsrooms.csv:{i} {oid} proposes neither newsroom_url nor feed_url")
        if nr:
            if not re.match(r"(?i)https?://", nr) or url_host(nr) is None:
                errors.append(f"proposed_newsrooms.csv:{i} {oid} invalid newsroom_url {nr!r}")
            elif reg_domain(nr) in BLOCKED_HOSTS:
                errors.append(f"proposed_newsrooms.csv:{i} {oid} blocked host in newsroom_url {nr!r}")
            elif reg_domain(nr) != reg_domain(o["website"]):
                errors.append(
                    f"proposed_newsrooms.csv:{i} {oid} V-58 domain mismatch: {nr!r} vs website {o['website']!r}"
                )
            if (o.get("newsroom_url") or "").strip():
                errors.append(f"proposed_newsrooms.csv:{i} {oid} would overwrite existing newsroom_url")
        if fd:
            if not re.match(r"(?i)https?://", fd) or url_host(fd) is None:
                errors.append(f"proposed_newsrooms.csv:{i} {oid} invalid feed_url {fd!r}")
            elif reg_domain(fd) in BLOCKED_HOSTS:
                errors.append(f"proposed_newsrooms.csv:{i} {oid} blocked host in feed_url {fd!r}")
            if (o.get("newsroom_feed_url") or "").strip():
                errors.append(f"proposed_newsrooms.csv:{i} {oid} would overwrite existing newsroom_feed_url")
    return errors


def load_canonical(repo_root: str) -> tuple[dict[str, dict], set[str], dict[str, dict]]:
    orgs: dict[str, dict] = {}
    for path in sorted(glob.glob(os.path.join(repo_root, "data", "organizations_*.csv"))):
        with open(path, newline="", encoding="utf-8") as f:
            for r in csv.DictReader(f):
                orgs[r["org_id"].strip()] = r

    member_org_ids: set[str] = set()
    with open(os.path.join(repo_root, "data", "members.csv"), newline="", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            if r.get("record_class", "").strip() == "organization" and r.get("org_id", "").strip():
                member_org_ids.add(r["org_id"].strip())

    eco: dict[str, dict] = {}
    with open(os.path.join(repo_root, "data", "ecosystem.csv"), newline="", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            eco[r["org_id"].strip()] = r
    return orgs, member_org_ids, eco


def run_self_test(orgs: dict[str, dict], member_org_ids: set[str]) -> list[str]:
    failures: list[str] = []
    # Planted defect 1: off-domain V-58 violation
    e1 = validate_proposed_rows(
        [{"org_id": "ORG-000003", "proposed_newsroom_url": "https://prnewswire.com/goodyear", "proposed_feed_url": ""}],
        orgs,
        member_org_ids,
    )
    if not any("V-58 domain mismatch" in x for x in e1):
        failures.append("Self-test failed: off-domain V-58 defect was not caught")
    # Planted defect 2: blocked host in feed_url
    e2 = validate_proposed_rows(
        [{"org_id": "ORG-000003", "proposed_newsroom_url": "", "proposed_feed_url": "https://www.linkedin.com/company/goodyear"}],
        orgs,
        member_org_ids,
    )
    if not any("blocked host" in x for x in e2):
        failures.append("Self-test failed: blocked host defect was not caught")
    return failures


def main() -> int:
    ap = argparse.ArgumentParser(description="Verify tasks/pic-member-newsrooms-2026-12-26/ packet")
    ap.add_argument("--self-test", action="store_true", help="Also run planted-defect self-tests")
    args = ap.parse_args()

    orgs, member_org_ids, eco = load_canonical(REPO_ROOT)

    with open(os.path.join(HERE, "proposed_newsrooms.csv"), newline="", encoding="utf-8") as f:
        prop_rows = list(csv.DictReader(f))
    with open(os.path.join(HERE, "triage_held_members.csv"), newline="", encoding="utf-8") as f:
        held_rows = list(csv.DictReader(f))
    with open(os.path.join(HERE, "proposed_ecosystem_newsrooms.csv"), newline="", encoding="utf-8") as f:
        eco_rows = list(csv.DictReader(f))

    errors = validate_proposed_rows(prop_rows, orgs, member_org_ids)

    prop_ids = {r["org_id"].strip() for r in prop_rows}
    held_ids = {r["org_id"].strip() for r in held_rows}
    overlap = prop_ids & held_ids
    if overlap:
        errors.append(f"Overlap between proposed_newsrooms.csv and triage_held_members.csv: {sorted(overlap)}")

    for i, r in enumerate(held_rows, 2):
        oid = r["org_id"].strip()
        if oid not in member_org_ids:
            errors.append(f"triage_held_members.csv:{i} {oid} not an organization member in data/members.csv")

    for i, r in enumerate(eco_rows, 2):
        oid = r["org_id"].strip()
        if oid not in eco:
            errors.append(f"proposed_ecosystem_newsrooms.csv:{i} {oid} missing from data/ecosystem.csv")
            continue
        nr = (r.get("proposed_newsroom_url") or "").strip()
        if nr and reg_domain(nr) != reg_domain(eco[oid].get("website", "")):
            errors.append(f"proposed_ecosystem_newsrooms.csv:{i} {oid} V-58 domain mismatch on ecosystem newsroom")

    if args.self_test:
        errors.extend(run_self_test(orgs, member_org_ids))

    if errors:
        for e in errors:
            print(f"ERROR: {e}", file=sys.stderr)
        return 1

    nr_adds = sum(1 for r in prop_rows if r["proposed_newsroom_url"].strip())
    fd_adds = sum(1 for r in prop_rows if r["proposed_feed_url"].strip())
    print(
        f"PASS: {len(prop_rows)} proposed org members (+{nr_adds} newsroom_url, +{fd_adds} newsroom_feed_url), "
        f"{len(held_rows)} held triage rows, {len(eco_rows)} ecosystem overlays verified"
        + (" (+ planted self-tests PASS)." if args.self_test else ".")
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
