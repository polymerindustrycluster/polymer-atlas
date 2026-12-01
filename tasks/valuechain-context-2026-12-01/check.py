#!/usr/bin/env python3
"""Replay the two Ohio context tables and reject planted cell changes."""
import argparse
import csv
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
from build_valuechain_context import CENSUS_TABLE, CFS_TABLE, OUTPUT, census_cell


def read_table(path):
    with path.open(newline="", encoding="utf-8") as source:
        return list(csv.DictReader(source))


def write_table(path, rows):
    with path.open("w", newline="", encoding="utf-8") as out:
        writer = csv.DictWriter(out, fieldnames=list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def compare(candidate, rebuilt):
    if candidate.read_bytes() != rebuilt.read_bytes():
        raise ValueError(f"{candidate.name} differs from held-source replay")


def plant(candidate, rebuilt, rows, index, value, label):
    changed = rows.copy()
    changed[index] = dict(changed[index], value=value)
    write_table(candidate, changed)
    try:
        compare(candidate, rebuilt)
    except ValueError:
        print(f"FAIL as expected: {label}")
    else:
        raise SystemExit(f"Plant escaped detection: {label}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--raw-dir", required=True, type=Path)
    args = parser.parse_args()
    command = [sys.executable, "-I", str(ROOT / "scripts/build_valuechain_context.py")]
    with TemporaryDirectory(prefix="atlas-valuechain-check-") as work:
        directory = Path(work)
        subprocess.run([*command, "--raw-dir", args.raw_dir, "--out-dir", directory], check=True)

        cfs_path, census_path = directory / CFS_TABLE, directory / CENSUS_TABLE
        for rebuilt in (cfs_path, census_path):
            compare(OUTPUT / rebuilt.name, rebuilt)
        cfs = read_table(cfs_path)
        census = read_table(census_path)
        if len(cfs) != 14 or len({(r["domain"], r["destination_fips"], r["metric"]) for r in cfs}) != 14:
            raise SystemExit("Expected 14 unique Ohio-origin SCTG 24 CFS estimates")
        if len(census) != 9 or len({(r["naics"], r["field"]) for r in census}) != 9:
            raise SystemExit("Expected nine unique Ohio Economic Census industry-measure cells")
        published = sum(r["value"] != "" for r in census)
        print(f"PASS: byte replay of {len(cfs)} Ohio-origin SCTG 24 CFS estimates and "
              f"{len(census)} Ohio Economic Census industry-measure cells "
              f"({published} published, {len(census) - published} blank)")

        candidate = directory / "candidate.csv"
        plant(candidate, cfs_path, cfs, 0, "1", "altered Ohio-origin CFS shipment value")

        # The checked-in Census cells are all published. Replay a disclosure flag on a fixture.
        value, flag, status = census_cell({"RCPTOT": "0", "RCPTOT_F": "D"}, "RCPTOT")
        if (value, flag, status) != ("", "D", "suppressed"):
            raise SystemExit("Census transform failed to keep the flag and blank the suppressed cell")
        fixture = [dict(next(r for r in census if r["field"] == "RCPTOT"),
                        value=value, flag=flag, status=status)]
        suppressed = directory / "suppressed_fixture.csv"
        write_table(suppressed, fixture)
        plant(candidate, suppressed, fixture, 0, "1", "filled-in suppressed Census shipment cell")

        missing = subprocess.run(
            [*command, "--raw-dir", directory / "missing", "--out-dir", directory],
            capture_output=True,
        )
        if missing.returncode == 0 or b"FileNotFoundError" not in missing.stderr:
            raise SystemExit("Expected the builder to fail on a missing raw archive")
        print("PASS: builder exits nonzero on a missing raw archive")


if __name__ == "__main__":
    main()
