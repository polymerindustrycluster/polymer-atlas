#!/usr/bin/env python3
"""Mechanical leading/trailing whitespace trim on sites_*.csv controlled-vocab columns.

Trims stray leading/trailing whitespace from `processes`, `materials`, and `markets_served`
across `data/sites_*.csv` while leaving every other column, row order, shard placement,
and LF line endings byte-identical.

Usage:
  python3 tasks/site-vocab-whitespace-trim-2026-12-25/build.py          # dry run
  python3 tasks/site-vocab-whitespace-trim-2026-12-25/build.py --apply  # apply + write CHANGES.csv
"""
import argparse
import csv
import io
import os
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]

TARGET_COLS = ("processes", "materials", "markets_served")
CHANGE_COLS = ("shard", "site_id", "org_id", "column", "before_repr", "after_repr")


def write_csv_atomic(path: Path, rows: list[dict], fieldnames: list[str] | tuple[str, ...]) -> None:
    buf = io.StringIO()
    w = csv.DictWriter(buf, fieldnames=fieldnames, lineterminator="\n", extrasaction="ignore")
    w.writeheader()
    w.writerows(rows)
    tmp = path.with_name(path.name + ".tmp")
    try:
        with tmp.open("wb") as fh:
            fh.write(buf.getvalue().encode("utf-8"))
            fh.flush()
            os.fsync(fh.fileno())
        os.replace(tmp, path)
    finally:
        if tmp.exists():
            tmp.unlink()


def plan_or_apply(repo_root: Path = ROOT, apply: bool = False, out_changes: Path | None = None) -> list[dict]:
    data_dir = repo_root / "data"
    changes = []

    for shard in sorted(data_dir.glob("sites_*.csv")):
        raw = shard.read_bytes().decode("utf-8").replace("\r\n", "\n")
        rdr = csv.DictReader(io.StringIO(raw, newline=""))
        fieldnames = list(rdr.fieldnames or [])
        rows = list(rdr)
        dirty = False

        for r in rows:
            for col in TARGET_COLS:
                before = r.get(col) or ""
                after = before.strip()
                if before != after:
                    r[col] = after
                    dirty = True
                    changes.append({
                        "shard": shard.name,
                        "site_id": r["site_id"],
                        "org_id": r["org_id"],
                        "column": col,
                        "before_repr": repr(before),
                        "after_repr": repr(after),
                    })

        if dirty and apply:
            write_csv_atomic(shard, rows, fieldnames)

    changes.sort(key=lambda c: (c["shard"], c["site_id"], c["column"]))
    if apply and out_changes is not None:
        write_csv_atomic(out_changes, changes, CHANGE_COLS)
    return changes


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--apply", action="store_true")
    args = ap.parse_args()
    changes = plan_or_apply(ROOT, apply=args.apply, out_changes=HERE / "CHANGES.csv")
    by_col = Counter(c["column"] for c in changes)
    shards = len({c["shard"] for c in changes})
    mode = "APPLIED" if args.apply else "DRY-RUN"
    print(f"{mode}: {len(changes)} site vocab cell(s) trimmed across {shards} shards ({dict(sorted(by_col.items()))})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
