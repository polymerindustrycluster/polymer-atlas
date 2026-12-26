#!/usr/bin/env python3
"""Deterministic diff & planted-defect check for tasks/hq-country-iso2-2026-12-25/.

Satisfies AGENTS.md §2a rule 4 ("One family for mechanical"):
  - Compares every organizations_*.csv shard against --base (default: origin/main).
  - Asserts ZERO rows added/removed, ZERO non-hq_country columns modified, and EVERY
    hq_country change is an exact member of ISO2_MAP.
  - Asserts ZERO non-ISO-2 non-empty hq_country values remain in any organization shard.
  - Asserts shard placement (atlas.shard_of) is unchanged for every edited row.
  - Asserts CHANGES.csv matches the exact diff.
  - `--self-test` plants 4 distinct defects and proves every one is rejected.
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
if str(ROOT / "scripts") not in sys.path:
    sys.path.insert(0, str(ROOT / "scripts"))

import atlas  # noqa: E402
import build as builder  # noqa: E402


def read_rows(text: str) -> tuple[list[str], list[dict]]:
    rdr = csv.DictReader(io.StringIO(text.replace("\r\n", "\n"), newline=""))
    return list(rdr.fieldnames or []), list(rdr)


def verify_tree(base_shards: dict[str, str], curr_shards: dict[str, str], changes_csv_text: str) -> list[str]:
    errors = []
    if set(base_shards) != set(curr_shards):
        return [f"organization shard file set differs: base={len(base_shards)}, curr={len(curr_shards)}"]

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
            if br["org_id"] != cr["org_id"]:
                errors.append(f"{name}:{i}: org_id order changed ({br['org_id']} vs {cr['org_id']})")
                continue
            oid = cr["org_id"]
            curr_c = (cr.get("hq_country") or "").strip()
            if curr_c and (not builder.ISO2_RE.fullmatch(curr_c) or curr_c != cr.get("hq_country")):
                errors.append(f"{name}:{i} {oid}: non-ISO-2 hq_country remains ({cr.get('hq_country')!r})")

            diff_cols = [col for col in b_cols if br.get(col, "") != cr.get(col, "")]
            if not diff_cols:
                continue
            if diff_cols != ["hq_country"]:
                errors.append(f"{name}:{i} {oid}: non-hq_country column(s) modified: {diff_cols}")
                continue
            before, after = br["hq_country"], cr["hq_country"]
            if builder.ISO2_MAP.get(before.strip()) != after:
                errors.append(f"{name}:{i} {oid}: invalid hq_country mapping {before!r} -> {after!r}")
                continue
            st = (cr.get("hq_state") or "").strip()
            if atlas.shard_of("organizations", st, before.strip())[0] != atlas.shard_of("organizations", st, after)[0]:
                errors.append(f"{name}:{i} {oid}: shard placement changed")
                continue
            actual_changes.append({
                "shard": name,
                "org_id": oid,
                "legal_name": cr.get("legal_name", ""),
                "hq_state": st,
                "before_hq_country": before,
                "after_hq_country": after,
            })

    actual_changes.sort(key=lambda c: (c["shard"], c["org_id"]))
    c_cols, recorded = read_rows(changes_csv_text)
    if tuple(c_cols) != builder.CHANGE_COLS:
        errors.append(f"CHANGES.csv bad header: {c_cols}")
    elif recorded != actual_changes:
        errors.append(f"CHANGES.csv mismatch: recorded {len(recorded)} rows vs actual diff {len(actual_changes)} rows")
    return errors


def load_base_shards(base_ref: str) -> dict[str, str]:
    out = {}
    for p in sorted((ROOT / "data").glob("organizations_*.csv")):
        rel = f"data/{p.name}"
        raw = subprocess.check_output(["git", "show", f"{base_ref}:{rel}"], cwd=ROOT)
        out[p.name] = raw.decode("utf-8")
    return out


def load_curr_shards() -> dict[str, str]:
    return {p.name: p.read_text(encoding="utf-8") for p in sorted((ROOT / "data").glob("organizations_*.csv"))}


def self_test(base_shards: dict[str, str], curr_shards: dict[str, str], changes_text: str) -> int:
    assert verify_tree(base_shards, curr_shards, changes_text) == [], "clean tree should pass"

    # Plant 1: extra non-hq_country column modified (legal_name)
    bad1 = dict(curr_shards)
    bad1["organizations_INTL.csv"] = bad1["organizations_INTL.csv"].replace(
        "VMI Holland B.V.", "VMI Holland B.V. TAMPERED", 1
    )
    e1 = verify_tree(base_shards, bad1, changes_text)
    assert any("non-hq_country column" in e for e in e1), f"Plant 1 missed: {e1}"

    # Plant 2: unmapped non-ISO-2 country left behind
    bad2 = dict(curr_shards)
    bad2["organizations_INTL.csv"] = bad2["organizations_INTL.csv"].replace(",NL,", ",Holland,", 1)
    e2 = verify_tree(base_shards, bad2, changes_text)
    assert any("non-ISO-2 hq_country remains" in e for e in e2), f"Plant 2 missed: {e2}"

    # Plant 3: invalid mapping (Germany -> GB instead of DE)
    bad3 = dict(curr_shards)
    lines = bad3["organizations_INTL.csv"].splitlines()
    hdr = lines[0].split(",")
    c_idx = hdr.index("hq_country")
    for idx, ln in enumerate(lines[1:], 1):
        row = next(csv.reader([ln]))
        if row[0] == "ORG-004019":
            row[c_idx] = "GB"
            buf = io.StringIO()
            csv.writer(buf, lineterminator="\n").writerow(row)
            lines[idx] = buf.getvalue().rstrip("\n")
            break
    bad3["organizations_INTL.csv"] = "\n".join(lines) + "\n"
    e3 = verify_tree(base_shards, bad3, changes_text)
    assert any("invalid hq_country mapping" in e for e in e3), f"Plant 3 missed: {e3}"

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
    print(f"CHECK OK: all hq_country changes match ISO2_MAP and 0 non-ISO-2 values remain")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
