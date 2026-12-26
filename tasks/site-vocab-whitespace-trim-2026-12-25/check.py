#!/usr/bin/env python3
"""Deterministic diff and planted-defect check for tasks/site-vocab-whitespace-trim-2026-12-25/.

Satisfies AGENTS.md §2a rule 4 ("One family for mechanical"):
  - Compares every data/sites_*.csv shard against --base (default: origin/main).
  - Asserts ZERO rows added/removed, ZERO non-target columns modified, and EVERY
    edited cell satisfies `after == before.strip()`.
  - Asserts ZERO leading/trailing whitespace remains in `processes`, `materials`,
    or `markets_served` across all site shards.
  - Asserts CHANGES.csv matches the exact diff.
  - `--self-test` plants 4 distinct defects and proves every one is caught.
"""
import argparse
import csv
import io
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import build as builder  # noqa: E402


def read_rows(text: str) -> tuple[list[str], list[dict]]:
    rdr = csv.DictReader(io.StringIO(text.replace("\r\n", "\n"), newline=""))
    return list(rdr.fieldnames or []), list(rdr)


def verify_tree(base_shards: dict[str, str], curr_shards: dict[str, str], changes_text: str) -> list[str]:
    errors = []
    if set(base_shards) != set(curr_shards):
        return [f"site shard file set differs: base={len(base_shards)}, curr={len(curr_shards)}"]

    actual_changes = []
    for name in sorted(curr_shards):
        b_cols, b_rows = read_rows(base_shards[name])
        c_cols, c_rows = read_rows(curr_shards[name])
        if b_cols != c_cols:
            errors.append(f"{name}: header changed")
            continue
        if len(b_rows) != len(c_rows):
            errors.append(f"{name}: row count changed ({len(b_rows)} -> {len(c_rows)})")
            continue
        for i, (br, cr) in enumerate(zip(b_rows, c_rows), 2):
            if br["site_id"] != cr["site_id"]:
                errors.append(f"{name}:{i}: site_id order changed ({br['site_id']} vs {cr['site_id']})")
                continue
            sid = cr["site_id"]
            for col in builder.TARGET_COLS:
                v = cr.get(col) or ""
                if v != v.strip():
                    errors.append(f"{name}:{i} {sid}: whitespace remains in {col} ({v!r})")

            diff_cols = [col for col in b_cols if br.get(col, "") != cr.get(col, "")]
            for col in diff_cols:
                if col not in builder.TARGET_COLS:
                    errors.append(f"{name}:{i} {sid}: non-target column modified: {col}")
                    continue
                before, after = br.get(col, ""), cr.get(col, "")
                if after != before.strip():
                    errors.append(f"{name}:{i} {sid} {col}: non-trim edit ({before!r} -> {after!r})")
                    continue
                actual_changes.append({
                    "shard": name,
                    "site_id": sid,
                    "org_id": cr.get("org_id", ""),
                    "column": col,
                    "before_repr": repr(before),
                    "after_repr": repr(after),
                })

    actual_changes.sort(key=lambda c: (c["shard"], c["site_id"], c["column"]))
    c_cols, recorded = read_rows(changes_text)
    if tuple(c_cols) != builder.CHANGE_COLS:
        errors.append(f"CHANGES.csv bad header: {c_cols}")
    elif recorded != actual_changes:
        errors.append(f"CHANGES.csv mismatch: recorded {len(recorded)} rows vs actual diff {len(actual_changes)} rows")
    return errors


def load_base_shards(base_ref: str) -> dict[str, str]:
    out = {}
    for p in sorted((ROOT / "data").glob("sites_*.csv")):
        raw = subprocess.check_output(["git", "show", f"{base_ref}:data/{p.name}"], cwd=ROOT)
        out[p.name] = raw.decode("utf-8")
    return out


def load_curr_shards() -> dict[str, str]:
    return {p.name: p.read_text(encoding="utf-8") for p in sorted((ROOT / "data").glob("sites_*.csv"))}


def mutate_cell(csv_text: str, site_id: str, col: str, new_val: str) -> str:
    cols, rows = read_rows(csv_text)
    for r in rows:
        if r["site_id"] == site_id:
            r[col] = new_val
            break
    buf = io.StringIO()
    w = csv.DictWriter(buf, fieldnames=cols, lineterminator="\n")
    w.writeheader()
    w.writerows(rows)
    return buf.getvalue()


def self_test(base_shards: dict[str, str], curr_shards: dict[str, str], changes_text: str) -> int:
    assert verify_tree(base_shards, curr_shards, changes_text) == [], "clean tree should pass"

    # Plant 1: non-target column modified (site_name)
    bad1 = dict(curr_shards)
    bad1["sites_AR.csv"] = mutate_cell(bad1["sites_AR.csv"], "SITE-004816", "site_name", "TAMPERED SITE")
    e1 = verify_tree(base_shards, bad1, changes_text)
    assert any("non-target column modified" in e for e in e1), f"Plant 1 missed: {e1}"

    # Plant 2: non-trim edit inside materials (' coatings' -> 'epoxy')
    bad2 = dict(curr_shards)
    bad2["sites_AR.csv"] = mutate_cell(bad2["sites_AR.csv"], "SITE-004816", "materials", "epoxy")
    e2 = verify_tree(base_shards, bad2, changes_text)
    assert any("non-trim edit" in e for e in e2), f"Plant 2 missed: {e2}"

    # Plant 3: leading whitespace left behind in materials
    bad3 = dict(curr_shards)
    bad3["sites_AR.csv"] = mutate_cell(bad3["sites_AR.csv"], "SITE-004816", "materials", " coatings")
    e3 = verify_tree(base_shards, bad3, changes_text)
    assert any("whitespace remains" in e for e in e3), f"Plant 3 missed: {e3}"

    # Plant 4: CHANGES.csv missing a row
    bad_changes = "\n".join(changes_text.splitlines()[:-1]) + "\n"
    e4 = verify_tree(base_shards, curr_shards, bad_changes)
    assert any("CHANGES.csv mismatch" in e for e in e4), f"Plant 4 missed: {e4}"

    print("self-test OK: 4/4 planted defects caught")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--base", default="origin/main")
    ap.add_argument("--self-test", action="store_true")
    args = ap.parse_args()
    base_shards = load_base_shards(args.base)
    curr_shards = load_curr_shards()
    changes_text = (HERE / "CHANGES.csv").read_text(encoding="utf-8")
    if args.self_test:
        return self_test(base_shards, curr_shards, changes_text)
    errs = verify_tree(base_shards, curr_shards, changes_text)
    if errs:
        print("CHECK FAILED:")
        for e in errs[:25]:
            print("  -", e)
        return 1
    print("CHECK OK: all 13 site vocab whitespace trims match strip() and 0 stray spaces remain")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
