#!/usr/bin/env python3
"""Withdraw four plant sizes that two readers found no longer describe the plant, and note one doubt. Without --write it only checks that data/ holds the result."""
import argparse
import csv
import io
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]


def corrected(row, fixes):
    row = dict(row)
    for f in fixes:
        old, new = f["old"], f["new"]
        if old == "(append)":
            sep = "; " if f["field"] == "sources" else " "
            if new not in row[f["field"]]:
                row[f["field"]] += sep + new
        else:
            assert row[f["field"]] in (old, new), f"{f['site_id']} {f['field']}: found {row[f['field']]!r}, expected {old!r}"
            row[f["field"]] = new
    return row


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--write", action="store_true")
    write = ap.parse_args().write
    fixes, done = {}, set()
    with (HERE / "corrections.csv").open(newline="", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            fixes.setdefault(r["site_id"], []).append(r)
    for path in sorted((ROOT / "data").glob("sites_*.csv")):
        text = path.read_bytes().decode("utf-8")
        rows = list(csv.DictReader(io.StringIO(text, newline="")))
        new = [corrected(r, fixes[r["site_id"]]) if r["site_id"] in fixes else r for r in rows]
        done |= {r["site_id"] for r in rows} & set(fixes)
        if new == rows:
            continue
        assert write, f"{path.name} does not hold the corrections"
        out = io.StringIO(newline="")
        w = csv.DictWriter(out, list(rows[0]), lineterminator="\n")
        w.writeheader()
        w.writerows(new)
        path.write_bytes(out.getvalue().encode("utf-8"))
    assert done == set(fixes), f"no such site: {set(fixes) - done}"
    print(f"OK {len(fixes)} sites hold their corrections")


if __name__ == "__main__":
    main()
