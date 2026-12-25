#!/usr/bin/env python3
"""Rebuild the late-review corrections from the base commit and compare. --write writes the tables."""
import argparse
import csv
import io
import subprocess
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
MODES = {"fee_for_service", "collaboration", "not_stated"}
MAX = {"data/equipment.csv": {"equipment_class", "access_mode", "observed_date", "notes"}, "data/organizations_OH.csv": {"trade_names", "notes"}}


def require(ok, why):
    if not ok:
        raise SystemExit("FAIL " + why)


def table(raw):
    return list(csv.DictReader(io.StringIO(raw.decode("utf-8-sig"), newline="")))


def read(name):
    return table((HERE / name).read_bytes())


def dump(rows, raw):
    out = io.StringIO(newline="")
    w = csv.DictWriter(out, list(rows[0]), lineterminator="\r\n" if b"\r\n" in raw[:4000] else "\n")
    w.writeheader()
    w.writerows(rows)
    return out.getvalue().encode()


def replay(base, corrections, log):
    """base: {path: rows}. Returns the same tables with every correction made; refuses a correction that does not fit what is held."""
    new = {p: [dict(r) for r in rows] for p, rows in base.items()}
    index = {p: {next(iter(r.values())): r for r in rows} for p, rows in new.items()}
    seen = set()
    for c in corrections:
        at = f'{c["record"]} {c["field"]}'
        row = index.get(c["file"], {}).get(c["record"])
        require(row is not None, at + ": no such row")
        require(c["field"] in MAX.get(c["file"], ()), at + ": not a field this packet may change")
        require(at not in seen, at + ": corrected twice")
        require(row[c["field"]] == c["old"] and c["old"] != c["new"], at + ": the old value is not the one held")
        require(c["why"] and c["url"], at + ": no reason or page")
        if c["field"] == "access_mode":
            require(c["new"] in MODES, at + ": unknown access")
            require((c["new"] == "not_stated") != bool(c["quote"]), at + ": access needs the words that state it, and only then")
        if c["field"] in ("notes", "trade_names"):
            require(c["new"].startswith(c["old"]), at + ": may only add to what is held")
        seen.add(at)
        row[c["field"]] = c["new"]
    held = {r["entity"] for r in base["data/inclusion_log.csv"]}
    for x in log:
        require(x["entity"] not in held, x["entity"] + ": already logged")
        held.add(x["entity"])
        new["data/inclusion_log.csv"].append(dict(x))
    return new


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--base", required=True)
    ap.add_argument("--write", action="store_true")
    a = ap.parse_args()
    corrections, log = read("corrections.csv"), read("inclusion_rows.csv")
    paths = sorted({c["file"] for c in corrections} | {"data/inclusion_log.csv"})
    raw = {p: subprocess.run(["git", "show", f"{a.base}:{p}"], cwd=ROOT, check=True, capture_output=True).stdout for p in paths}
    base = {p: table(b) for p, b in raw.items()}
    new = replay(base, corrections, log)
    for p in paths:
        out = dump(new[p], raw[p])
        if a.write:
            (ROOT / p).write_bytes(out)
        require((ROOT / p).read_bytes() == out, p + " differs from the replay")
    fee = next(i for i, c in enumerate(corrections) if c["field"] == "access_mode" and c["new"] == "fee_for_service")
    none = next(i for i, c in enumerate(corrections) if c["field"] == "access_mode" and c["new"] == "not_stated")
    note = next(i for i, c in enumerate(corrections) if c["field"] == "notes" and c["old"])
    swap = lambda i, **k: [*corrections[:i], corrections[i] | k, *corrections[i + 1:]]
    planted = [
        ("words that state it", [base, swap(fee, quote=""), log]),
        ("words that state it", [base, swap(none, quote="contract laboratory"), log]),
        ("unknown access", [base, swap(fee, new="paid"), log]),
        ("not the one held", [base, swap(none, old="member_access"), log]),
        ("may only add", [base, swap(note, new="Rewritten."), log]),
        ("not a field", [base, swap(note, field="source_ref"), log]),
        ("no such row", [base, swap(note, record="EQP-999999"), log]),
        ("corrected twice", [base, [*corrections, corrections[note]], log]),
        ("already logged", [base, [], [log[0] | {"entity": base["data/inclusion_log.csv"][0]["entity"]}]]),
        ("already logged", [base, [], [log[0], log[0]]]),
    ]
    for label, args in planted:
        try:
            replay(*args)
        except SystemExit as stop:
            require(label in str(stop), f"planted error refused for another reason: {stop}, not {label}")
        else:
            raise SystemExit("FAIL a planted error passed: " + label)
    print(f"PASS {len(corrections)} cells on {len({c['record'] for c in corrections})} records, {len(log)} log lines, {len(planted)} planted errors refused")


if __name__ == "__main__":
    main()
