#!/usr/bin/env python3
"""
Offline deterministic verifier for tasks/pic18-newsrooms-wave-1-2026-12-26/.

Checks:
  1. Every org_id in proposed_newsrooms.csv resolves to data/organizations_*.csv
     and has an active tier A–C site in the 18 PIC-18 counties.
  2. Every proposed_newsroom_url passes V-58 exact same-registrable-domain check
     against canonical website and is not on a blocked host (AGENTS.md §4–§5).
  3. Every proposed_feed_url is valid http(s), non-blocked, and carries an
     a11_047_check starting with 'ok'.
  4. Zero overwrites of existing non-blank newsroom_url or newsroom_feed_url,
     and zero duplicate org_ids across proposed_newsrooms.csv and triage_held.csv.
  5. --self-test plants V-58 off-domain, blocked-host, and non-ok A11-047 defects
     and confirms all three are rejected.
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

PIC18_COUNTIES = {
    "Ashland", "Ashtabula", "Columbiana", "Cuyahoga", "Erie", "Geauga",
    "Huron", "Lake", "Lorain", "Mahoning", "Medina", "Portage",
    "Richland", "Stark", "Summit", "Trumbull", "Tuscarawas", "Wayne",
}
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


def load_canonical(repo_root: str) -> tuple[dict[str, dict], set[str]]:
    orgs: dict[str, dict] = {}
    for p in sorted(glob.glob(os.path.join(repo_root, "data", "organizations_*.csv"))):
        with open(p, newline="", encoding="utf-8") as f:
            for r in csv.DictReader(f):
                orgs[r["org_id"].strip()] = r

    pic18_orgs: set[str] = set()
    with open(os.path.join(repo_root, "data", "sites_OH.csv"), newline="", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            cty = (r.get("county") or "").replace(" County", "").strip()
            if (
                (r.get("operating_status") or "").strip() == "active"
                and (r.get("verification_tier") or "").strip() in ("A", "B", "C")
                and cty in PIC18_COUNTIES
            ):
                pic18_orgs.add(r["org_id"].strip())
    return orgs, pic18_orgs


def validate_rows(rows: list[dict], orgs: dict[str, dict], pic18_orgs: set[str]) -> list[str]:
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
            errors.append(f"proposed_newsrooms.csv:{i} {oid} missing from organizations_*.csv")
            continue
        if oid not in pic18_orgs:
            errors.append(f"proposed_newsrooms.csv:{i} {oid} has no active tier A-C PIC-18 site")
        o = orgs[oid]
        nr = (r.get("proposed_newsroom_url") or "").strip()
        fd = (r.get("proposed_feed_url") or "").strip()
        a11 = (r.get("a11_047_check") or "").strip()
        if not nr and not fd:
            errors.append(f"proposed_newsrooms.csv:{i} {oid} proposes neither newsroom_url nor feed_url")
        if nr:
            if not re.match(r"(?i)https?://", nr) or url_host(nr) is None:
                errors.append(f"proposed_newsrooms.csv:{i} {oid} invalid newsroom_url {nr!r}")
            elif reg_domain(nr) in BLOCKED_HOSTS:
                errors.append(f"proposed_newsrooms.csv:{i} {oid} blocked host in newsroom_url {nr!r}")
            elif reg_domain(nr) != reg_domain(o["website"]):
                errors.append(f"proposed_newsrooms.csv:{i} {oid} V-58 mismatch: {nr!r} vs {o['website']!r}")
            if (o.get("newsroom_url") or "").strip():
                errors.append(f"proposed_newsrooms.csv:{i} {oid} would overwrite existing newsroom_url")
        if fd:
            if not re.match(r"(?i)https?://", fd) or url_host(fd) is None:
                errors.append(f"proposed_newsrooms.csv:{i} {oid} invalid feed_url {fd!r}")
            elif reg_domain(fd) in BLOCKED_HOSTS:
                errors.append(f"proposed_newsrooms.csv:{i} {oid} blocked host in feed_url {fd!r}")
            if not a11.startswith("ok"):
                errors.append(f"proposed_newsrooms.csv:{i} {oid} A11-047 check not ok: {a11!r}")
            if (o.get("newsroom_feed_url") or "").strip():
                errors.append(f"proposed_newsrooms.csv:{i} {oid} would overwrite existing newsroom_feed_url")
    return errors


def run_self_test(orgs: dict[str, dict], pic18_orgs: set[str]) -> list[str]:
    fails: list[str] = []
    sample_oid = next(iter(pic18_orgs))
    # 1. Off-domain V-58 defect
    e1 = validate_rows(
        [{"org_id": sample_oid, "proposed_newsroom_url": "https://wire-example.org/news", "proposed_feed_url": "", "a11_047_check": ""}],
        orgs, pic18_orgs,
    )
    if not any("V-58 mismatch" in x for x in e1):
        fails.append("Self-test failed: V-58 off-domain defect not caught")
    # 2. Blocked host defect
    e2 = validate_rows(
        [{"org_id": sample_oid, "proposed_newsroom_url": "", "proposed_feed_url": "https://plasticsnews.com/rss", "a11_047_check": "ok (1/1)"}],
        orgs, pic18_orgs,
    )
    if not any("blocked host" in x for x in e2):
        fails.append("Self-test failed: blocked host defect not caught")
    # 3. Failed A11-047 defect
    e3 = validate_rows(
        [{"org_id": sample_oid, "proposed_newsroom_url": "", "proposed_feed_url": "https://example.com/feed/", "a11_047_check": "domain_mismatch (0/5)"}],
        orgs, pic18_orgs,
    )
    if not any("A11-047" in x for x in e3):
        fails.append("Self-test failed: A11-047 mismatch defect not caught")
    return fails


def main() -> int:
    ap = argparse.ArgumentParser(description="Verify tasks/pic18-newsrooms-wave-1-2026-12-26/ packet")
    ap.add_argument("--self-test", action="store_true")
    args = ap.parse_args()

    orgs, pic18_orgs = load_canonical(REPO_ROOT)
    with open(os.path.join(HERE, "proposed_newsrooms.csv"), newline="", encoding="utf-8") as f:
        prop_rows = list(csv.DictReader(f))
    with open(os.path.join(HERE, "triage_held.csv"), newline="", encoding="utf-8") as f:
        held_rows = list(csv.DictReader(f))

    errors = validate_rows(prop_rows, orgs, pic18_orgs)
    overlap = {r["org_id"].strip() for r in prop_rows} & {r["org_id"].strip() for r in held_rows}
    if overlap:
        errors.append(f"Overlap between proposed_newsrooms.csv and triage_held.csv: {sorted(overlap)}")

    if args.self_test:
        errors.extend(run_self_test(orgs, pic18_orgs))

    if errors:
        for e in errors:
            print(f"ERROR: {e}", file=sys.stderr)
        return 1

    nr_n = sum(1 for r in prop_rows if r["proposed_newsroom_url"].strip())
    fd_n = sum(1 for r in prop_rows if r["proposed_feed_url"].strip())
    print(
        f"PASS: {len(prop_rows)} PIC-18 organizations (+{nr_n} newsroom_url, +{fd_n} newsroom_feed_url), "
        f"{len(held_rows)} triaged holds verified"
        + (" (+ 3 planted self-tests PASS)." if args.self_test else ".")
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
