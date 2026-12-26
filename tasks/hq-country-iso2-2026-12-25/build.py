#!/usr/bin/env python3
"""Mechanical ISO 3166-1 alpha-2 normalization for organizations_*.csv `hq_country` (IDEA B-10).

Applies an exact, zero-judgment spelling map to non-ISO-2 `hq_country` strings while
preserving every other column, row order, shard placement, and LF line endings.

Usage:
  python3 tasks/hq-country-iso2-2026-12-25/build.py           # dry run
  python3 tasks/hq-country-iso2-2026-12-25/build.py --apply   # apply to data/ + write CHANGES.csv
"""
import argparse
import csv
import io
import os
import re
import sys
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
if str(ROOT / "scripts") not in sys.path:
    sys.path.insert(0, str(ROOT / "scripts"))

import atlas  # noqa: E402

ISO2_MAP = {
    "USA": "US",
    "United States": "US",
    "India": "IN",
    "Germany": "DE",
    "Netherlands": "NL",
}
ISO2_RE = re.compile(r"^[A-Z]{2}$")
CHANGE_COLS = ("shard", "org_id", "legal_name", "hq_state", "before_hq_country", "after_hq_country")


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
    unmapped = []

    for shard in sorted(data_dir.glob("organizations_*.csv")):
        raw = shard.read_bytes().decode("utf-8").replace("\r\n", "\n")
        rdr = csv.DictReader(io.StringIO(raw, newline=""))
        fieldnames = list(rdr.fieldnames or [])
        rows = list(rdr)
        dirty = False

        for r in rows:
            before = r.get("hq_country") or ""
            stripped = before.strip()
            if not stripped:
                continue
            if ISO2_RE.fullmatch(stripped) and before == stripped:
                continue
            if stripped not in ISO2_MAP:
                unmapped.append((shard.name, r["org_id"], before))
                continue
            after = ISO2_MAP[stripped]
            # Verify shard placement is invariant before/after normalization
            st = (r.get("hq_state") or "").strip()
            before_tag = atlas.shard_of("organizations", st, stripped)[0]
            after_tag = atlas.shard_of("organizations", st, after)[0]
            if before_tag != after_tag:
                raise ValueError(f"{shard.name} {r['org_id']}: shard changed {before_tag} -> {after_tag}")
            r["hq_country"] = after
            dirty = True
            changes.append({
                "shard": shard.name,
                "org_id": r["org_id"],
                "legal_name": r.get("legal_name", ""),
                "hq_state": st,
                "before_hq_country": before,
                "after_hq_country": after,
            })

        if dirty and apply:
            write_csv_atomic(shard, rows, fieldnames)

    if unmapped:
        raise ValueError(f"unmapped non-ISO-2 hq_country values found: {unmapped[:10]}")

    changes.sort(key=lambda c: (c["shard"], c["org_id"]))
    if apply and out_changes is not None:
        write_csv_atomic(out_changes, changes, CHANGE_COLS)
    return changes


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--apply", action="store_true")
    args = ap.parse_args()
    changes = plan_or_apply(ROOT, apply=args.apply, out_changes=HERE / "CHANGES.csv")
    by_pair = Counter((c["before_hq_country"], c["after_hq_country"]) for c in changes)
    shards = len({c["shard"] for c in changes})
    mode = "APPLIED" if args.apply else "DRY-RUN"
    print(f"{mode}: {len(changes)} organization rows normalized across {shards} shards")
    for (b, a), n in sorted(by_pair.items()):
        print(f"  {b!r} -> {a!r}: {n}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
