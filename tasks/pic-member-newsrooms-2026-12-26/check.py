#!/usr/bin/env python3
"""
Offline deterministic verifier for tasks/pic-member-newsrooms-2026-12-26/.

Checks:
  1. Every packet CSV has exact header/row widths (via csv.reader; short and
     overflow rows are rejected) and required columns with no blank/duplicate headers.
  2. Every org_id in proposed_newsrooms.csv and triage_held_members.csv resolves to
     data/organizations_*.csv and data/members.csv (record_class=organization),
     with unique, disjoint IDs covering all org members without an existing newsroom_url.
  3. Every proposed_newsroom_url and proposed_feed_url in both proposed_newsrooms.csv
     and proposed_ecosystem_newsrooms.csv is http(s) with no whitespace, never sits on
     a blocked host (AGENTS.md §4-§5), and matches the canonical website's registrable domain.
  4. No row overwrites an existing non-blank newsroom_url or newsroom_feed_url.
  5. Every org_id in proposed_ecosystem_newsrooms.csv is unique, resolves to
     data/ecosystem.csv, and is disjoint from organization members.
  6. --self-test runs passing controls plus planted regressions for CSV row width,
     blocked/off-domain/malformed URLs (org and ecosystem), and duplicate/overlapping/missing IDs.
"""

from __future__ import annotations

import argparse
import csv
import glob
import os
import re
import sys
import tempfile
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
PROP_COLS = ("org_id", "proposed_newsroom_url", "proposed_feed_url")
HELD_COLS = ("org_id", "triage_status", "notes")
ECO_COLS = ("org_id", "proposed_newsroom_url", "proposed_feed_url")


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


def load_csv_strict(path: str, label: str, required_cols: tuple[str, ...]) -> tuple[list[dict[str, str]], list[str]]:
    """Read CSV with csv.reader so short and overflow rows fail instead of hiding in DictReader(None)."""
    errors: list[str] = []
    rows: list[dict[str, str]] = []
    with open(path, newline="", encoding="utf-8") as f:
        reader = csv.reader(f)
        header = next(reader, None)
        if not header:
            return [], [f"{label}:1 missing header row"]
        if any(not col.strip() for col in header):
            errors.append(f"{label}:1 blank column name in header")
        if len(set(header)) != len(header):
            errors.append(f"{label}:1 duplicate column name in header")
        missing = [c for c in required_cols if c not in header]
        if missing:
            return [], errors + [f"{label}:1 missing required columns: {missing}"]
        expected = len(header)
        for line_no, raw in enumerate(reader, 2):
            if len(raw) != expected:
                errors.append(f"{label}:{line_no} expected {expected} fields, got {len(raw)}")
                continue
            rows.append(dict(zip(header, raw)))
    return rows, errors


def validate_url(url: str, field: str, label: str, line_no: int, oid: str, site: str) -> list[str]:
    if not re.match(r"(?i)https?://", url) or url_host(url) is None:
        return [f"{label}:{line_no} {oid} invalid {field} {url!r}"]
    if reg_domain(url) in BLOCKED_HOSTS:
        return [f"{label}:{line_no} {oid} blocked host in {field} {url!r}"]
    # SCHEMA §4.4 permits a verified feed host; this packet uses own-domain feeds only.
    if not site or url_host(site) is None or reg_domain(url) != reg_domain(site):
        return [f"{label}:{line_no} {oid} V-58 domain mismatch on {field}: {url!r} vs website {site!r}"]
    return []


def validate_proposed_rows(rows: list[dict[str, str]], orgs: dict[str, dict[str, str]], member_org_ids: set[str]) -> list[str]:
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
        nr, fd = (r.get("proposed_newsroom_url") or "").strip(), (r.get("proposed_feed_url") or "").strip()
        if not nr and not fd:
            errors.append(f"proposed_newsrooms.csv:{i} {oid} proposes neither newsroom_url nor feed_url")
        if nr:
            errors.extend(validate_url(nr, "proposed_newsroom_url", "proposed_newsrooms.csv", i, oid, o.get("website", "")))
            if (o.get("newsroom_url") or "").strip():
                errors.append(f"proposed_newsrooms.csv:{i} {oid} would overwrite existing newsroom_url")
        if fd:
            errors.extend(validate_url(fd, "proposed_feed_url", "proposed_newsrooms.csv", i, oid, o.get("website", "")))
            if (o.get("newsroom_feed_url") or "").strip():
                errors.append(f"proposed_newsrooms.csv:{i} {oid} would overwrite existing newsroom_feed_url")
    return errors


def validate_held_rows(rows: list[dict[str, str]], orgs: dict[str, dict[str, str]], member_org_ids: set[str]) -> list[str]:
    errors: list[str] = []
    seen: set[str] = set()
    for i, r in enumerate(rows, 2):
        oid = (r.get("org_id") or "").strip()
        if not oid:
            errors.append(f"triage_held_members.csv:{i} blank org_id")
            continue
        if oid in seen:
            errors.append(f"triage_held_members.csv:{i} duplicate org_id {oid}")
        seen.add(oid)
        if oid not in orgs:
            errors.append(f"triage_held_members.csv:{i} {oid} missing from data/organizations_*.csv")
        if oid not in member_org_ids:
            errors.append(f"triage_held_members.csv:{i} {oid} not an organization member in data/members.csv")
        if not (r.get("triage_status") or "").strip():
            errors.append(f"triage_held_members.csv:{i} {oid} blank triage_status")
    return errors


def validate_ecosystem_rows(rows: list[dict[str, str]], eco: dict[str, dict[str, str]]) -> list[str]:
    errors: list[str] = []
    seen: set[str] = set()
    for i, r in enumerate(rows, 2):
        oid = (r.get("org_id") or "").strip()
        if not oid:
            errors.append(f"proposed_ecosystem_newsrooms.csv:{i} blank org_id")
            continue
        if oid in seen:
            errors.append(f"proposed_ecosystem_newsrooms.csv:{i} duplicate org_id {oid}")
        seen.add(oid)
        if oid not in eco:
            errors.append(f"proposed_ecosystem_newsrooms.csv:{i} {oid} missing from data/ecosystem.csv")
            continue
        site = (eco[oid].get("website") or "").strip()
        nr, fd = (r.get("proposed_newsroom_url") or "").strip(), (r.get("proposed_feed_url") or "").strip()
        if not nr and not fd:
            errors.append(f"proposed_ecosystem_newsrooms.csv:{i} {oid} proposes neither newsroom_url nor feed_url")
        if nr:
            errors.extend(validate_url(nr, "proposed_newsroom_url", "proposed_ecosystem_newsrooms.csv", i, oid, site))
        if fd:
            errors.extend(validate_url(fd, "proposed_feed_url", "proposed_ecosystem_newsrooms.csv", i, oid, site))
    return errors


def validate_id_reconciliation(
    prop_rows: list[dict[str, str]],
    held_rows: list[dict[str, str]],
    eco_rows: list[dict[str, str]],
    orgs: dict[str, dict[str, str]],
    member_org_ids: set[str],
) -> list[str]:
    errors: list[str] = []
    prop_ids = {(r.get("org_id") or "").strip() for r in prop_rows if (r.get("org_id") or "").strip()}
    held_ids = {(r.get("org_id") or "").strip() for r in held_rows if (r.get("org_id") or "").strip()}
    eco_ids = {(r.get("org_id") or "").strip() for r in eco_rows if (r.get("org_id") or "").strip()}
    overlap = prop_ids & held_ids
    if overlap:
        errors.append(f"Overlap between proposed_newsrooms.csv and triage_held_members.csv: {sorted(overlap)}")
    eco_overlap = eco_ids & (prop_ids | held_ids | member_org_ids)
    if eco_overlap:
        errors.append(f"Overlap between proposed_ecosystem_newsrooms.csv and org members: {sorted(eco_overlap)}")
    covered = prop_ids | held_ids | {oid for oid in member_org_ids if (orgs.get(oid, {}).get("newsroom_url") or "").strip()}
    missing = sorted(member_org_ids - covered)
    if missing:
        errors.append(f"Missing PIC organization member(s) from proposals/holds/existing newsrooms: {missing}")
    return errors


def load_canonical(repo_root: str) -> tuple[dict[str, dict[str, str]], set[str], dict[str, dict[str, str]]]:
    orgs: dict[str, dict[str, str]] = {}
    for path in sorted(glob.glob(os.path.join(repo_root, "data", "organizations_*.csv"))):
        with open(path, newline="", encoding="utf-8") as f:
            for r in csv.DictReader(f):
                orgs[r["org_id"].strip()] = r

    member_org_ids: set[str] = set()
    with open(os.path.join(repo_root, "data", "members.csv"), newline="", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            if r.get("record_class", "").strip() == "organization" and r.get("org_id", "").strip():
                member_org_ids.add(r["org_id"].strip())

    eco: dict[str, dict[str, str]] = {}
    with open(os.path.join(repo_root, "data", "ecosystem.csv"), newline="", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            eco[r["org_id"].strip()] = r
    return orgs, member_org_ids, eco


def run_self_test(orgs: dict[str, dict[str, str]], member_org_ids: set[str], eco: dict[str, dict[str, str]]) -> list[str]:
    failures: list[str] = []

    def expect(ok: bool, msg: str) -> None:
        if not ok:
            failures.append(f"Self-test failed: {msg}")

    # Clean passing controls
    expect(not validate_proposed_rows(
        [{"org_id": "ORG-000003", "proposed_newsroom_url": "https://news.goodyear.com/news", "proposed_feed_url": "https://news.goodyear.com/news?pagetemplate=rss"}],
        orgs, member_org_ids), "valid org proposal control failed")
    expect(not validate_ecosystem_rows(
        [{"org_id": "ORG-000090", "proposed_newsroom_url": "https://www.rubber.org/news", "proposed_feed_url": "https://www.rubber.org/feed/"}],
        eco), "valid ecosystem overlay control failed")

    # Planted org & ecosystem URL defects
    org_cases = [
        ("https://news.example.invalid/goodyear", "", "V-58 domain mismatch", "org off-domain newsroom_url"),
        ("", "https://www.linkedin.com/company/goodyear", "blocked host", "org blocked feed_url"),
        ("", "https://feed.example.invalid/rss.xml", "V-58 domain mismatch", "org off-domain feed_url"),
    ]
    for nr, fd, needle, label in org_cases:
        errs = validate_proposed_rows([{"org_id": "ORG-000003", "proposed_newsroom_url": nr, "proposed_feed_url": fd}], orgs, member_org_ids)
        expect(any(needle in x for x in errs), f"{label} was not caught")

    eco_cases = [
        ("https://www.rubber.org/news", "https://www.linkedin.com/company/rubber-division", "blocked host", "ecosystem blocked feed_url"),
        ("https://www.rubber.org/news", "https://feed.example.invalid/rss.xml", "V-58 domain mismatch", "ecosystem off-domain feed_url"),
        ("https://www.rubber.org/news", "not-a-url", "invalid proposed_feed_url", "ecosystem malformed feed_url"),
    ]
    for nr, fd, needle, label in eco_cases:
        errs = validate_ecosystem_rows([{"org_id": "ORG-000090", "proposed_newsroom_url": nr, "proposed_feed_url": fd}], eco)
        expect(any(needle in x for x in errs), f"{label} was not caught")

    # Planted duplicate, overlapping, and missing member IDs
    dup = validate_held_rows([{"org_id": "ORG-000047", "triage_status": "HOLD", "notes": "a"}, {"org_id": "ORG-000047", "triage_status": "HOLD", "notes": "b"}], orgs, member_org_ids)
    expect(any("duplicate org_id" in x for x in dup), "duplicate held org_id was not caught")
    rec = validate_id_reconciliation([{"org_id": "ORG-000003"}], [{"org_id": "ORG-000003"}], [{"org_id": "ORG-000003"}], orgs, member_org_ids)
    expect(any("Overlap between proposed_newsrooms.csv and triage_held_members.csv" in x for x in rec), "prop/held overlap not caught")
    expect(any("Overlap between proposed_ecosystem_newsrooms.csv and org members" in x for x in rec), "eco/org overlap not caught")
    expect(any("Missing PIC organization member" in x for x in rec), "missing member ID was not caught")

    # Planted CSV row-width defects (short and overflow) plus quoted-comma control
    with tempfile.TemporaryDirectory(prefix="newsroom-selftest-") as td:
        hdr = "org_id,display_name,shard,website,triage_status,candidate_lead,notes\n"
        for fname, body in (
            ("good.csv", hdr + 'ORG-000528,Promerus,s,https://example.com,HOLD,,"a, b"\n'),
            ("wide.csv", hdr + "ORG-000528,Promerus,s,https://example.com,HOLD,,a, b\n"),
            ("short.csv", hdr + "ORG-000528,Promerus,s,https://example.com,HOLD\n"),
        ):
            open(os.path.join(td, fname), "w", encoding="utf-8").write(body)
        g_rows, g_err = load_csv_strict(os.path.join(td, "good.csv"), "good.csv", HELD_COLS)
        expect(not g_err and len(g_rows) == 1 and g_rows[0]["notes"] == "a, b", "quoted-comma CSV control failed")
        expect(any("expected 7 fields, got 8" in x for x in load_csv_strict(os.path.join(td, "wide.csv"), "wide.csv", HELD_COLS)[1]), "overflow CSV row not caught")
        expect(any("expected 7 fields, got 5" in x for x in load_csv_strict(os.path.join(td, "short.csv"), "short.csv", HELD_COLS)[1]), "short CSV row not caught")
    return failures


def main() -> int:
    ap = argparse.ArgumentParser(description="Verify tasks/pic-member-newsrooms-2026-12-26/ packet")
    ap.add_argument("--self-test", action="store_true", help="Also run planted-defect self-tests")
    args = ap.parse_args()

    orgs, member_org_ids, eco = load_canonical(REPO_ROOT)
    prop_rows, e_prop = load_csv_strict(os.path.join(HERE, "proposed_newsrooms.csv"), "proposed_newsrooms.csv", PROP_COLS)
    held_rows, e_held = load_csv_strict(os.path.join(HERE, "triage_held_members.csv"), "triage_held_members.csv", HELD_COLS)
    eco_rows, e_eco = load_csv_strict(os.path.join(HERE, "proposed_ecosystem_newsrooms.csv"), "proposed_ecosystem_newsrooms.csv", ECO_COLS)

    errors = e_prop + e_held + e_eco
    errors.extend(validate_proposed_rows(prop_rows, orgs, member_org_ids))
    errors.extend(validate_held_rows(held_rows, orgs, member_org_ids))
    errors.extend(validate_ecosystem_rows(eco_rows, eco))
    if not (e_prop or e_held or e_eco):
        errors.extend(validate_id_reconciliation(prop_rows, held_rows, eco_rows, orgs, member_org_ids))
    if args.self_test:
        errors.extend(run_self_test(orgs, member_org_ids, eco))

    if errors:
        for e in errors:
            print(f"ERROR: {e}", file=sys.stderr)
        return 1

    nr_adds = sum(1 for r in prop_rows if (r.get("proposed_newsroom_url") or "").strip())
    fd_adds = sum(1 for r in prop_rows if (r.get("proposed_feed_url") or "").strip())
    print(
        f"PASS: {len(prop_rows)} proposed org members (+{nr_adds} newsroom_url, +{fd_adds} newsroom_feed_url), "
        f"{len(held_rows)} held triage rows, {len(eco_rows)} ecosystem overlays verified"
        + (" (+ planted self-tests PASS)." if args.self_test else ".")
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
