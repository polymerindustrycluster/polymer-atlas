#!/usr/bin/env python3
"""The facts write back the data that was there: python3 tasks/facts-store-2026-12-29/check.py OLD_DATA FILLED_DATA

Compares two data/ folders row by row, without facts.py. Row order and the order of values in a cell carry no meaning.
"""
import csv, sys
from collections import Counter
from pathlib import Path

SETS = {"processes", "materials", "markets_served", "certifications"}


def read(folder):
    out, n = {}, 0
    for p in sorted(Path(folder).glob("*.csv")):
        with p.open(newline="", encoding="utf-8") as fh:
            header, *rows = csv.reader(fh, strict=True)
        assert all(len(r) == len(header) for r in rows), p.name
        n += len(rows)
        out[p.name] = header, Counter(tuple(frozenset(v.strip() for v in c.split(";") if v.strip()) if h in SETS else c for h, c in zip(header, r)) for r in rows)
    return out, n


def main(old, new):
    (a, n), (b, m) = read(old), read(new)
    bad = [f"{f}: only in one folder" for f in sorted(a.keys() ^ b.keys())]
    for f in sorted(a.keys() & b.keys()):
        (ha, ra), (hb, rb) = a[f], b[f]
        if ha != hb:
            bad.append(f"{f}: the header differs")
            continue
        bad += [f"{f}: {r[0]} differs" for r in (ra - rb) + (rb - ra)]
    if n < 100_000:
        bad.append(f"only {n} rows read")
    print(f"{n} rows before, {m} after, in {len(a)} files; {len(bad)} differences")
    print("\n".join(bad[:20]))
    return bool(bad)


if __name__ == "__main__":
    sys.exit(main(*sys.argv[1:]))
