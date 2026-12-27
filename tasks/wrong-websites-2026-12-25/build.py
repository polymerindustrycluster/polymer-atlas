#!/usr/bin/env python3
"""Clear each website in changes.csv, note why, and lower the tier that rested on one of them. --write changes the data files."""
import argparse
import csv
import io
import subprocess
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
RETIER = {"ORG-002170": "C", "SITE-002127": "U"}  # Tech Mold & Tool: tier A rested on another company's website
TIER_NOTE = ("; tier lowered from A to {tier} on 2026-12-27 because the website was another company's (SCHEMA 4.1, weakest must-have field). The "
             "Basis text above that cites hitechmoldtool.com is withdrawn: it describes Hi-Tech Mold & Tool, Inc., Pittsfield, MA. What "
             "remains is the company's own Form 5500-SF filings, which show the company in Tipp City under business code 326100 and confirm no plant or street "
             "(plan year 2025: ACK_ID 20261009103055NAL0056748562001; 2024: 20251010090730NAL0004449219001)")


def read(path):
    with open(path, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def show(base, path):
    return subprocess.check_output(["git", "show", f"{base}:{path}"], cwd=ROOT).decode()


def render(rows):
    out = io.StringIO(newline="")
    writer = csv.DictWriter(out, list(rows[0]), lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    return out.getvalue()


def note(change):
    return (f"; website {change['website_removed']} not used: it belongs to {change['website_of']}, as read {change['read_on']}")


def retier(base, files):
    for path, column in (("data/organizations_OH.csv", "org_id"), ("data/sites_OH.csv", "site_id")):
        text = files.get(path) or show(base, path)
        rows = list(csv.DictReader(io.StringIO(text, newline="")))
        if render(rows) != text:
            raise ValueError(path + " does not round-trip")
        for r in rows:
            if r[column] in RETIER:
                if r["verification_tier"] != "A":
                    raise ValueError(r[column] + " is not tier A on the base")
                r.update(verification_tier=RETIER[r[column]], naics_confidence="low", notes=r["notes"] + TIER_NOTE.format(tier=RETIER[r[column]]))
        files[path] = render(rows)


def after(base, changes):
    """{path: text} for each data file that changes. Websites, notes, three descriptions, and one company's tier and
    NAICS confidence move."""
    left, files = {c["org_id"]: c for c in changes}, {}
    if len(left) != len(changes):
        raise ValueError("a company is listed twice")
    names = subprocess.check_output(["git", "ls-tree", "--name-only", base, "data/"], cwd=ROOT, text=True).split()
    for path in (n for n in names if n.startswith("data/organizations_")):
        text = show(base, path)
        rows = list(csv.DictReader(io.StringIO(text, newline="")))
        touched = [r for r in rows if r["org_id"] in left]
        if not touched:
            continue
        if render(rows) != text:
            raise ValueError(path + " does not round-trip")
        for r in touched:
            c = left.pop(r["org_id"])
            if r["website"] != c["website_removed"]:
                raise ValueError(f"{r['org_id']} website on the base is {r['website']!r}")
            r["website"], r["notes"] = "", r["notes"] + note(c)
            if c["description_after"]:
                if r["description_1line"] != c["description_before"]:
                    raise ValueError(r["org_id"] + " description on the base differs")
                r["description_1line"] = c["description_after"]
            r["naics_confidence"] = c["naics_confidence_after"] or r["naics_confidence"]
        files[path] = render(rows)
    if left:
        raise ValueError("not in the Atlas: " + ", ".join(left))
    if "ORG-002170" in {c["org_id"] for c in changes}:
        retier(base, files)
    return files


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--base", required=True, help="commit before this change")
    ap.add_argument("--write", action="store_true")
    a = ap.parse_args()
    files = after(a.base, read(HERE / "changes.csv"))
    if a.write:
        for path, text in files.items():
            (ROOT / path).write_bytes(text.encode())
    print("files:", ", ".join(files))
