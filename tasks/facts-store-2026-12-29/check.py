#!/usr/bin/env python3
"""The facts write back the data that was there: python3 tasks/facts-store-2026-12-29/check.py OLD_DATA FILLED_DATA

Compares two data/ folders row by row, without facts.py. Row order and the order of values in a cell carry no meaning. It lists each cell that differs only by spaces around a value.
data/value_basis.csv, which says how a value is proven and which values the site withholds, is one of the files; its labels are printed. --plant shows that a withheld value made visible, a lost row and a changed quote are caught.
"""
import csv, shutil, sys, tempfile
from collections import Counter
from pathlib import Path

SETS = {"processes", "materials", "markets_served", "certifications"}


def read(folder):
    out, n, spaced = {}, 0, []
    for p in sorted(Path(folder).glob("*.csv")):
        with p.open(newline="", encoding="utf-8") as fh:
            header, *rows = csv.reader(fh, strict=True)
        assert all(len(r) == len(header) for r in rows), p.name
        n += len(rows)
        out[p.name] = header, Counter(tuple(tuple(sorted(v.strip() for v in c.split(";"))) if h in SETS else c for h, c in zip(header, r)) for r in rows)
        spaced += [f"{r[0]} {h}" for r in rows for h, c in zip(header, r) if h in SETS and any(v != v.strip() for v in c.split(";"))]
    return out, n, spaced


def labels(tables):
    header, rows = tables["value_basis.csv"]
    return Counter(dict(zip(header, r))["basis"] for r in rows.elements())


def differences(a, b):
    bad = [f"{f}: only in one folder" for f in sorted(a.keys() ^ b.keys())]
    for f in sorted(a.keys() & b.keys()):
        (ha, ra), (hb, rb) = a[f], b[f]
        if ha != hb:
            bad.append(f"{f}: the header differs")
            continue
        bad += [f"{f}: {r[0]} differs" for r in (ra - rb) + (rb - ra)]
    return bad


def plant(old, new):
    """Each fault, put into a copy of the filled folder, must show as a difference."""
    a, missed = read(old)[0], []
    for name, pattern, was, now in (("a withheld value made visible", "value_basis.csv", ",not_found_pending_refetch,", ",stated,"),
                                    ("a lost row", "archive_links.csv", None, None), ("a changed quote", "evidence_organizations_OH.csv", "quote: ", "quote: not ")):
        with tempfile.TemporaryDirectory() as tmp:
            copy = Path(shutil.copytree(new, Path(tmp) / "data"))
            text = (copy / pattern).read_text(encoding="utf-8")
            broken = text.replace(was, now, 1) if was else text[:text.rstrip("\n").rindex("\n") + 1]
            assert broken != text, f"{name}: the plant did not take"
            (copy / pattern).write_text(broken, encoding="utf-8")
            found = differences(a, read(copy)[0])
        print(f"{name}: {len(found)} differences")
        missed += [name] if not found else []
    return bool(missed)


def main(old, new, flag=""):
    if flag == "--plant":
        return plant(old, new)
    (a, n, spaced), (b, m, _) = read(old), read(new)
    bad = differences(a, b)
    if n < 100_000:
        bad.append(f"only {n} rows read")
    print(f"{n} rows before, {m} after, in {len(a)} files; {len(bad)} differences")
    print(f"{len(spaced)} cells before had spaces around a value: {', '.join(spaced)}")
    print(f"labels before: {dict(sorted(labels(a).items()))}")
    print(f"labels after:  {dict(sorted(labels(b).items()))}")
    print("\n".join(bad[:20]))
    return bool(bad)


if __name__ == "__main__":
    sys.exit(main(*sys.argv[1:]))
