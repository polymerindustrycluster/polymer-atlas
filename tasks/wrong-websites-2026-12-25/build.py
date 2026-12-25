#!/usr/bin/env python3
"""Clear the website cell of each company in changes.csv and add the reason to its notes. --write changes the data files."""
import argparse
import csv
import io
import subprocess
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]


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


def after(base, changes):
    """{path: text} for each organization file that changes. Only website, notes, three descriptions and one NAICS confidence move."""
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
