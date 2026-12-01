#!/usr/bin/env python3
"""Replay the held CBP county context and exercise the comparison on planted defects."""
import argparse
import csv
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
from build_cbp_size_classes import OUTPUT, county_measures, write_csv


def read_csv(path):
    with path.open(newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def compare(candidate, expected):
    if candidate.read_bytes() != expected.read_bytes():
        raise ValueError(f"{candidate.name} differs from the CBP replay")


def plant(candidate, expected, rows, index, field, value, label):
    changed = rows.copy()
    changed[index] = dict(changed[index], **{field: value})
    write_csv(changed, candidate)
    try:
        compare(candidate, expected)
    except ValueError:
        print(f"FAIL as expected: {label}")
    else:
        raise SystemExit(f"Plant escaped detection: {label}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path, help="held cbp23co.zip")
    args = parser.parse_args()
    command = [
        sys.executable, "-I", str(ROOT / "scripts/build_cbp_size_classes.py"),
        "--county-context",
    ]
    with tempfile.TemporaryDirectory() as temp:
        directory = Path(temp)
        rebuilt = directory / "replayed.csv"
        candidate = directory / "candidate.csv"
        subprocess.run([*command, args.archive, "--out-csv", rebuilt], check=True)
        compare(OUTPUT, rebuilt)
        rows = read_csv(rebuilt)
        keys = {(r["year"], r["geo_level"], r["geo_fips"], r["naics"], r["size_code"])
                for r in rows}
        if len(keys) != len(rows):
            raise SystemExit("Duplicate CBP output keys")
        context = [r for r in rows if r["county_context_status"]]
        # Independent publication counts and totals from the held value-chain packet.
        for code, count, total in (("3252", 8, 51), ("3261", 18, 294), ("3262", 13, 103)):
            cells = [r for r in context if r["naics"] == code]
            estimates = [int(r["estab"]) for r in cells if r["estab"]]
            if (len(cells), len(estimates), sum(estimates)) != (18, count, total):
                raise SystemExit(f"PIC-18 CBP publication counts differ for NAICS {code}")
        print("PASS: byte replay, 54 PIC-18 county–industry cells, 39 published and 15 absent")

        published = next(i for i, r in enumerate(rows) if r["county_context_status"] == "published")
        absent = next(i for i, r in enumerate(rows) if r["county_context_status"] == "absent")
        plant(candidate, rebuilt, rows, published, "estab",
              str(int(rows[published]["estab"]) + 1), "altered published establishment count")
        plant(candidate, rebuilt, rows, absent, "estab", "1", "filled-in absent establishment count")

        # The held target rows have no suppressed employment. Exercise the same
        # value/flag transform and comparison on a flagged source fixture.
        suppressed = county_measures(dict(emp="0", emp_nf="D", ap="5", ap_nf="G"))
        if suppressed != dict(employment="", emp_nf="D", annual_payroll_1000_usd="5", ap_nf="G"):
            raise SystemExit("County measure transform did not preserve suppression")
        fixture = [dict(rows[published], **suppressed)]
        write_csv(fixture, rebuilt)
        plant(candidate, rebuilt, fixture, 0, "employment", "1", "filled-in suppressed employment")

        missing = subprocess.run(
            [*command, directory / "missing.zip", "--out-csv", directory / "must-not-exist.csv"],
            capture_output=True,
        )
        if missing.returncode == 0 or b"FileNotFoundError" not in missing.stderr:
            raise SystemExit("Builder did not fail on missing raw archive")
        if (directory / "must-not-exist.csv").exists():
            raise SystemExit("Builder wrote output with a missing raw archive")
        print("PASS: builder exits nonzero on a missing raw archive")


if __name__ == "__main__":
    main()
