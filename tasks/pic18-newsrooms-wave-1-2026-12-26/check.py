#!/usr/bin/env python3
"""
Offline deterministic verifier for tasks/pic18-newsrooms-wave-1-2026-12-26/.

Checks:
  1. Exact CSV headers and row widths for proposed_newsrooms.csv and triage_held.csv.
  2. Unique, non-blank org_ids within each CSV and strict disjointness across both.
  3. Canonical eligibility across BOTH lists: active org (status == 'active') in
     data/organizations_*.csv, not in data/members.csv, owning >=1 active tier A-C
     Ohio site in scripts/regions.py PIC18.
  4. V-58 same-registrable-domain check, blocked-host exclusion, A11-047 ok prefix,
     ancestor URL/domain exclusion (SCHEMA §4.4 B-NEWS), and zero overwrites on
     proposed_newsrooms.csv; non-blank triage_status on holds.
  5. README.md coverage table matches recomputed canonical totals.
  6. --self-test plants 10 defects (V-58, blocked host, A11-047, dup hold, dup proposal,
     ineligible hold, overlap, parent-domain leak, CSV row width, README drift) and confirms all fail.
"""

from __future__ import annotations

import argparse
import csv
from dataclasses import dataclass
import glob
import importlib.util
import os
import re
import sys
import tempfile
import urllib.parse

HERE = os.path.dirname(os.path.abspath(__file__))
REPO_ROOT = os.path.dirname(os.path.dirname(HERE))

PROPOSED_FILE = "proposed_newsrooms.csv"
HELD_FILE = "triage_held.csv"
PROPOSED_COLUMNS = (
    "org_id", "display_name", "shard", "website", "existing_newsroom_url",
    "existing_feed_url", "proposed_newsroom_url", "proposed_feed_url",
    "v58_check", "a11_047_check", "feed_items_found", "latest_item_date",
    "verified_date", "packet_status", "notes",
)
HELD_COLUMNS = (
    "org_id", "display_name", "shard", "website",
    "triage_status", "candidate_url", "notes",
)
_SLD2 = {
    "co", "com", "org", "net", "ac", "gov", "edu", "ne", "or", "go", "gob",
    "nic", "ltd", "plc", "sch", "mil",
}
BLOCKED_HOSTS = {
    "linkedin.com", "zoominfo.com", "dnb.com", "data-axle.com", "dataaxle.com",
    "plasticsnews.com", "rubbernews.com", "crain.com",
}


@dataclass(frozen=True)
class CanonicalData:
    orgs: dict[str, dict[str, str]]
    pic18_site_owners: set[str]
    member_ids: set[str]
    eligible_orgs: set[str]


def load_canonical(repo_root: str) -> CanonicalData:
    pic18 = load_pic18_counties(repo_root)
    orgs: dict[str, dict[str, str]] = {}
    for p in sorted(glob.glob(os.path.join(repo_root, "data", "organizations_*.csv"))):
        with open(p, newline="", encoding="utf-8") as f:
            for r in csv.DictReader(f):
                orgs[r["org_id"].strip()] = r

    member_ids: set[str] = set()
    with open(os.path.join(repo_root, "data", "members.csv"), newline="", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            oid = (r.get("org_id") or "").strip()
            if oid:
                member_ids.add(oid)

    pic18_site_owners: set[str] = set()
    with open(os.path.join(repo_root, "data", "sites_OH.csv"), newline="", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            cty = (r.get("county") or "").replace(" County", "").strip()
            if (
                (r.get("operating_status") or "").strip() == "active"
                and (r.get("verification_tier") or "").strip() in ("A", "B", "C")
                and cty in pic18
            ):
                pic18_site_owners.add(r["org_id"].strip())

    eligible_orgs = {
        oid for oid in pic18_site_owners
        if oid in orgs
        and (orgs[oid].get("status") or "").strip() == "active"
        and oid not in member_ids
    }
    return CanonicalData(orgs, pic18_site_owners, member_ids, eligible_orgs)


def read_csv_checked(path: str, expected_columns: tuple[str, ...]) -> tuple[list[dict[str, str]], list[str]]:
    name = os.path.basename(path)
    errors: list[str] = []
    rows: list[dict[str, str]] = []
    with open(path, newline="", encoding="utf-8") as f:
        raw = list(csv.reader(f))
    if not raw:
        return [], [f"{name} is empty"]
    header = tuple(raw[0])
    if header != expected_columns:
        return [], [f"{name}:1 header mismatch: got {len(header)} cols {header!r}, expected {expected_columns!r}"]
    width = len(expected_columns)
    for line_no, vals in enumerate(raw[1:], 2):
        if len(vals) != width:
            errors.append(f"{name}:{line_no} row width {len(vals)} != expected {width}")
            continue
        rows.append(dict(zip(expected_columns, vals)))
    return rows, errors


def validate_packet(
    prop_rows: list[dict[str, str]],
    held_rows: list[dict[str, str]],
    data: CanonicalData,
) -> list[str]:
    prop_errs, prop_ids = validate_proposed_rows(prop_rows, data)
    held_errs, held_ids = validate_held_rows(held_rows, data)
    errors = prop_errs + held_errs
    overlap = sorted(prop_ids & held_ids)
    if overlap:
        errors.append(f"Overlap between {PROPOSED_FILE} and {HELD_FILE}: {overlap}")
    return errors


def validate_proposed_rows(rows: list[dict[str, str]], data: CanonicalData) -> tuple[list[str], set[str]]:
    errors, seen = validate_eligibility(rows, PROPOSED_FILE, data)
    for i, r in enumerate(rows, 2):
        oid = (r.get("org_id") or "").strip()
        if not oid or oid not in data.orgs:
            continue
        o = data.orgs[oid]
        nr = (r.get("proposed_newsroom_url") or "").strip()
        fd = (r.get("proposed_feed_url") or "").strip()
        a11 = (r.get("a11_047_check") or "").strip()
        ancestors = ancestor_chain(oid, data.orgs)
        if not nr and not fd:
            errors.append(f"{PROPOSED_FILE}:{i} {oid} proposes neither newsroom_url nor feed_url")
        if nr:
            if not re.match(r"(?i)https?://", nr) or url_host(nr) is None:
                errors.append(f"{PROPOSED_FILE}:{i} {oid} invalid newsroom_url {nr!r}")
            elif reg_domain(nr) in BLOCKED_HOSTS:
                errors.append(f"{PROPOSED_FILE}:{i} {oid} blocked host in newsroom_url {nr!r}")
            elif reg_domain(nr) != reg_domain(o["website"]):
                errors.append(f"{PROPOSED_FILE}:{i} {oid} V-58 mismatch: {nr!r} vs {o['website']!r}")
            if (o.get("newsroom_url") or "").strip():
                errors.append(f"{PROPOSED_FILE}:{i} {oid} would overwrite existing newsroom_url")
            errors.extend(check_parent_leakage(f"{PROPOSED_FILE}:{i}", oid, "newsroom_url", nr, ancestors, data.orgs))
        if fd:
            if not re.match(r"(?i)https?://", fd) or url_host(fd) is None:
                errors.append(f"{PROPOSED_FILE}:{i} {oid} invalid feed_url {fd!r}")
            elif reg_domain(fd) in BLOCKED_HOSTS:
                errors.append(f"{PROPOSED_FILE}:{i} {oid} blocked host in feed_url {fd!r}")
            elif reg_domain(fd) != reg_domain(o["website"]):
                errors.append(f"{PROPOSED_FILE}:{i} {oid} V-58 feed mismatch: {fd!r} vs {o['website']!r}")
            if not a11.startswith("ok"):
                errors.append(f"{PROPOSED_FILE}:{i} {oid} A11-047 check not ok: {a11!r}")
            if (o.get("newsroom_feed_url") or "").strip():
                errors.append(f"{PROPOSED_FILE}:{i} {oid} would overwrite existing newsroom_feed_url")
            errors.extend(check_parent_leakage(f"{PROPOSED_FILE}:{i}", oid, "feed_url", fd, ancestors, data.orgs))
    return errors, seen


def ancestor_chain(oid: str, orgs: dict[str, dict[str, str]]) -> list[str]:
    chain: list[str] = []
    seen = {oid}
    cur = oid
    while cur in orgs:
        pid = (orgs[cur].get("parent_org_id") or "").strip()
        if not pid or pid in seen:
            break
        seen.add(pid)
        chain.append(pid)
        cur = pid
    return chain


def norm_url(url: str) -> str:
    if not url:
        return ""
    u = url if "://" in url else "https://" + url
    p = urllib.parse.urlparse(u)
    host = (p.hostname or "").lower().removeprefix("www.")
    path = (p.path or "").rstrip("/")
    return f"{host}{path}"


def check_parent_leakage(
    loc: str, oid: str, label: str, url: str, ancestors: list[str], orgs: dict[str, dict[str, str]],
) -> list[str]:
    """Reject child proposals reusing an ancestor's URL or registrable domain (SCHEMA §4.4 B-NEWS)."""
    errs: list[str] = []
    nu = norm_url(url)
    dom = reg_domain(url)
    for aid in ancestors:
        a = orgs.get(aid)
        if not a:
            continue
        for field in ("newsroom_url", "newsroom_feed_url"):
            au = (a.get(field) or "").strip()
            if au and nu == norm_url(au):
                errs.append(f"{loc} {oid} {label} matches ancestor {aid} {field}: {url}")
        adom = reg_domain(a.get("website", ""))
        if adom and dom == adom:
            errs.append(f"{loc} {oid} {label} sits on ancestor {aid} domain {adom}: {url}")
    return errs


def validate_held_rows(rows: list[dict[str, str]], data: CanonicalData) -> tuple[list[str], set[str]]:
    errors, seen = validate_eligibility(rows, HELD_FILE, data)
    for i, r in enumerate(rows, 2):
        oid = (r.get("org_id") or "").strip()
        if not (r.get("triage_status") or "").strip():
            errors.append(f"{HELD_FILE}:{i} {oid or '<blank>'} blank triage_status")
    return errors, seen


def validate_eligibility(
    rows: list[dict[str, str]], filename: str, data: CanonicalData,
) -> tuple[list[str], set[str]]:
    errors: list[str] = []
    seen: set[str] = set()
    for i, r in enumerate(rows, 2):
        oid = (r.get("org_id") or "").strip()
        if not oid:
            errors.append(f"{filename}:{i} blank org_id")
            continue
        if oid in seen:
            errors.append(f"{filename}:{i} duplicate org_id {oid}")
        seen.add(oid)
        if oid not in data.orgs:
            errors.append(f"{filename}:{i} {oid} missing from organizations_*.csv")
        elif (data.orgs[oid].get("status") or "").strip() != "active":
            errors.append(f"{filename}:{i} {oid} org status is {data.orgs[oid].get('status')!r}, not 'active'")
        elif oid in data.member_ids:
            errors.append(f"{filename}:{i} {oid} is a PIC member in data/members.csv")
        elif oid not in data.eligible_orgs:
            errors.append(f"{filename}:{i} {oid} has no active tier A-C PIC-18 site")
    return errors, seen


def compute_coverage(prop_rows: list[dict[str, str]], data: CanonicalData) -> dict[str, int]:
    nr_vals = [
        (data.orgs[oid].get("newsroom_url") or "").strip()
        for oid in data.eligible_orgs
        if (data.orgs[oid].get("newsroom_url") or "").strip()
    ]
    before_fd = sum(
        1 for oid in data.eligible_orgs
        if (data.orgs[oid].get("newsroom_feed_url") or "").strip()
    )
    add_nr = sum(
        1 for r in prop_rows
        if (oid := (r.get("org_id") or "").strip()) in data.eligible_orgs
        and (r.get("proposed_newsroom_url") or "").strip()
        and not (data.orgs[oid].get("newsroom_url") or "").strip()
    )
    add_fd = sum(
        1 for r in prop_rows
        if (oid := (r.get("org_id") or "").strip()) in data.eligible_orgs
        and (r.get("proposed_feed_url") or "").strip()
        and not (data.orgs[oid].get("newsroom_feed_url") or "").strip()
    )
    return {
        "cohort": len(data.eligible_orgs),
        "before_nr": len(nr_vals),
        "before_nr_distinct": len(set(nr_vals)),
        "add_nr": add_nr,
        "after_nr": len(nr_vals) + add_nr,
        "before_fd": before_fd,
        "add_fd": add_fd,
        "after_fd": before_fd + add_fd,
    }


def validate_readme_coverage(readme_text: str, cov: dict[str, int], polled: int) -> list[str]:
    errors: list[str] = []
    polled_m = re.search(r"Polled \*\*(\d+)\*\* active non-member PIC-18 organizations", readme_text)
    if not polled_m:
        errors.append("README.md missing polled organization count line")
    elif int(polled_m.group(1)) != polled:
        errors.append(f"README.md polled count {polled_m.group(1)} != canonical {polled}")

    patterns = [
        (
            "cohort row",
            r"^\|\s*Cohort \(eligible active non-member PIC-18 orgs\)\s*\|\s*`(\d+)`\s*\|\s*`—`\s*\|\s*`(\d+)`\s*\|$",
            (cov["cohort"], cov["cohort"]),
        ),
        (
            "newsroom_url row",
            r"^\|\s*Own-domain `newsroom_url` \(`V-58 PASS`\)\s*\|\s*`(\d+)` \(`(\d+)` distinct URLs\)\s*\|\s*\*\*`\+(\d+)`\*\*\s*\|\s*\*\*`(\d+)`\*\*",
            (cov["before_nr"], cov["before_nr_distinct"], cov["add_nr"], cov["after_nr"]),
        ),
        (
            "newsroom_feed_url row",
            r"^\|\s*Live RSS/Atom `newsroom_feed_url` \(`A11-047 ok`\)\s*\|\s*`(\d+)`\s*\|\s*\*\*`\+(\d+)`\*\*\s*\|\s*\*\*`(\d+)`\*\*",
            (cov["before_fd"], cov["add_fd"], cov["after_fd"]),
        ),
    ]
    for label, pat, expected in patterns:
        m = re.search(pat, readme_text, re.MULTILINE)
        if not m:
            errors.append(f"README.md missing expected coverage {label}")
            continue
        actual = tuple(int(g) for g in m.groups())
        if actual != expected:
            errors.append(f"README.md {label} {actual} != canonical {expected}")
    return errors


def run_self_test(data: CanonicalData, readme_text: str, cov: dict[str, int], polled: int) -> list[str]:
    fails: list[str] = []
    sample_oid = sorted(data.eligible_orgs)[0]
    member_oid = next(iter(sorted(data.member_ids & data.pic18_site_owners)), "ORG-999999")
    bad_prop = lambda **kw: {"org_id": sample_oid, "proposed_newsroom_url": "", "proposed_feed_url": "", "a11_047_check": "", **kw}
    good_hold = lambda oid, st="NO_NEWSROOM_FOUND": {"org_id": oid, "triage_status": st}

    checks = [
        ("V-58 off-domain", validate_proposed_rows([bad_prop(proposed_newsroom_url="https://wire-example.org/news")], data)[0], "V-58 mismatch"),
        ("blocked host", validate_proposed_rows([bad_prop(proposed_feed_url="https://plasticsnews.com/rss", a11_047_check="ok (1/1)")], data)[0], "blocked host"),
        ("A11-047 mismatch", validate_proposed_rows([bad_prop(proposed_feed_url="https://example.com/feed/", a11_047_check="domain_mismatch (0/5)")], data)[0], "A11-047"),
        ("duplicate hold ID", validate_held_rows([good_hold(sample_oid), good_hold(sample_oid, "FETCH_ERROR")], data)[0], "duplicate org_id"),
        ("duplicate proposal ID", validate_proposed_rows([bad_prop(proposed_feed_url="https://example.com/feed/", a11_047_check="ok (1/1)"), bad_prop(proposed_newsroom_url="https://example.com/news")], data)[0], "duplicate org_id"),
        ("ineligible hold ID", validate_held_rows([good_hold(member_oid)], data)[0], "PIC member" if member_oid in data.member_ids else "missing from organizations"),
        ("proposal/hold overlap", validate_packet([bad_prop(proposed_feed_url="https://example.com/feed/", a11_047_check="ok (1/1)")], [good_hold(sample_oid)], data), "Overlap between"),
        ("parent-domain leak (B-NEWS)", validate_proposed_rows([{"org_id": "ORG-000665", "proposed_newsroom_url": "https://www.amcor.com/news", "proposed_feed_url": "", "a11_047_check": ""}], data)[0], "ancestor ORG-002907"),
    ]
    for label, errs, needle in checks:
        if not any(needle in e for e in errs):
            fails.append(f"Self-test failed: {label} defect not caught")

    with tempfile.TemporaryDirectory() as td:
        bad_csv = os.path.join(td, HELD_FILE)
        with open(bad_csv, "w", encoding="utf-8", newline="") as f:
            f.write(",".join(HELD_COLUMNS) + "\n")
            f.write(f"{sample_oid},Demo,data/organizations_OH.csv,https://example.com,FETCH_ERROR\n")
        _, width_errs = read_csv_checked(bad_csv, HELD_COLUMNS)
        if not any("row width" in e for e in width_errs):
            fails.append("Self-test failed: CSV row-width defect not caught")

    drifted = readme_text.replace(f"`{cov['before_nr']}`", f"`{cov['before_nr'] - 2}`", 1)
    if not validate_readme_coverage(drifted, cov, polled):
        fails.append("Self-test failed: README coverage drift not caught")
    return fails


def load_pic18_counties(repo_root: str) -> set[str]:
    regions_path = os.path.join(repo_root, "scripts", "regions.py")
    spec = importlib.util.spec_from_file_location("_atlas_regions", regions_path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"Could not load {regions_path}")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return set(mod.PIC18)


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


def main() -> int:
    ap = argparse.ArgumentParser(description="Verify tasks/pic18-newsrooms-wave-1-2026-12-26/ packet")
    ap.add_argument("--self-test", action="store_true")
    args = ap.parse_args()

    data = load_canonical(REPO_ROOT)
    prop_rows, prop_read_errs = read_csv_checked(os.path.join(HERE, PROPOSED_FILE), PROPOSED_COLUMNS)
    held_rows, held_read_errs = read_csv_checked(os.path.join(HERE, HELD_FILE), HELD_COLUMNS)
    with open(os.path.join(HERE, "README.md"), encoding="utf-8") as f:
        readme_text = f.read()

    cov = compute_coverage(prop_rows, data)
    polled = len(prop_rows) + len(held_rows)
    errors = prop_read_errs + held_read_errs
    errors.extend(validate_packet(prop_rows, held_rows, data))
    errors.extend(validate_readme_coverage(readme_text, cov, polled))
    if args.self_test:
        errors.extend(run_self_test(data, readme_text, cov, polled))

    if errors:
        for e in errors:
            print(f"ERROR: {e}", file=sys.stderr)
        return 1

    print(
        f"PASS: {len(prop_rows)} PIC-18 non-member orgs (+{cov['add_nr']} newsroom_url, +{cov['add_fd']} newsroom_feed_url), "
        f"{len(held_rows)} triaged holds verified; README reconciled "
        f"({cov['cohort']} cohort: {cov['before_nr']}->{cov['after_nr']} newsroom_url, "
        f"{cov['before_fd']}->{cov['after_fd']} feed_url)"
        + (" (+ 10 planted self-tests PASS)." if args.self_test else ".")
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
