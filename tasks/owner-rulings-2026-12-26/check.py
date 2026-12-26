"""Rebuild the two changed data files from the base and compare every byte: python3 -B check.py [--base REF]"""
import argparse
import csv
import io
import subprocess
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
import check_evidence_binding as gate  # noqa: E402

OLD, NEW = b"https://edocpub.epa.ohio.gov/publicportal/", b"https://h14221.hylandcloudgov.com/publicportal/"
CAPS, ORGS = "data/site_capabilities.csv", "data/organizations_OH.csv"
NAME = b"\nORG-001003,OPC Polymers,"


def git(*args):
    return subprocess.run(["git", "-C", str(ROOT), *args], check=True, capture_output=True).stdout


def require(ok, why):  # not assert: python -O drops those
    if not ok:
        raise SystemExit(f"REFUSED: {why}")


def street_verdict(orgs):
    """The merge check's verdict on EVD-484695, the plant's street, with this text as the Ohio companies."""
    read = lambda text: list(csv.DictReader(io.StringIO(text.decode())))
    ev = next(r for r in read(git("show", "HEAD:data/evidence_sites_OH.csv")) if r["evidence_id"] == "EVD-484695")
    idx = gate.Index(read(git("show", "HEAD:data/sites_OH.csv")), read(orgs))
    return gate.judge_all([ev | {"_at": ""}], idx, strict_as_of=date(2026, 12, 26))[0]["verdict"]


def problem(before, after, changed):
    if changed != [ORGS, CAPS]:
        return f"changed data files: {changed}"
    if before[CAPS].count(OLD) != 7 or after[CAPS] != before[CAPS].replace(OLD, NEW):
        return "the seven links are not the only change"
    head, tail = before[ORGS].split(NAME)
    cell, rest = tail.split(b",", 1)
    if not cell.startswith(b"OPC (") or after[ORGS] != head + NAME + b"OPC," + rest:
        return "the one trade name is not the only change"
    return ""


p = argparse.ArgumentParser(description=__doc__)
p.add_argument("--base", default="origin/main")
base = git("merge-base", p.parse_args().base, "HEAD").decode().strip()
before, after = ({f: git("show", f"{ref}:{f}") for f in (CAPS, ORGS)} for ref in (base, "HEAD"))
changed = git("diff", "--name-only", base, "HEAD", "--", "data/").decode().split()
require(not problem(before, after, changed), problem(before, after, changed))
require(street_verdict(after[ORGS]) == "PASS", "the plant's street row no longer matches the company")
blank = after[ORGS].replace(NAME + b"OPC,", NAME + b",")
planted = [
    problem(before, after | {CAPS: after[CAPS].replace(NEW, OLD, 1)}, changed),
    problem(before, after | {CAPS: after[CAPS].replace(b"docid=1638095", b"docid=1638096")}, changed),
    problem(before, after | {ORGS: before[ORGS]}, changed),
    problem(before, after | {ORGS: blank}, changed),
    problem(before, after | {ORGS: after[ORGS].replace(b"\nORG-000047,Smithers,", b"\nORG-000047,Smither,")}, changed),
    problem(before, after, [*changed, "data/evidence_sites_OH.csv"]),
    street_verdict(blank) != "PASS",
]
require(all(planted), f"a planted error passed: {planted}")
print(f"PASS: 7 links and 1 trade name, no other data change; {len(planted)} planted errors refused")
