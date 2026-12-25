#!/usr/bin/env python3
"""Turn offers.csv into rows of data/lab_test_offerings.csv. --write appends them to the table at the base commit."""
import argparse
import csv
import io
import subprocess
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
TABLE = "data/lab_test_offerings.csv"
LABEL = "claude-code " + HERE.name


def read(path):
    with open(path, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def base_text(base, path=TABLE):
    return subprocess.check_output(["git", "show", f"{base}:{path}"], cwd=ROOT).decode()


def rows(offers, table):
    """One row an offer, numbered from the base table's maximum. Site, program, equipment and request link stay blank."""
    held = list(csv.DictReader(io.StringIO(table, newline="")))
    first = max(int(r["offering_id"][4:]) for r in held) + 1
    return [dict.fromkeys(held[0], "") | dict(
        offering_id=f"LTO-{n:06d}", method_id=o["method_id"], host_org_id=o["host_org_id"], material=o["material"],
        restrictions=o["restrictions"], access_mode="fee_for_service", source_ref=o["source_ref"], observed_date=o["read_on"],
        created_by=LABEL) for n, o in enumerate(offers, first)]


def after(base, offers):
    table = base_text(base)
    added = rows(offers, table)
    out = io.StringIO(newline="")
    csv.DictWriter(out, list(added[0]), lineterminator="\n").writerows(added)
    return table + out.getvalue()


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--base", required=True, help="commit before this change")
    ap.add_argument("--write", action="store_true")
    a = ap.parse_args()
    text = after(a.base, read(HERE / "offers.csv"))
    if a.write:
        (ROOT / TABLE).write_bytes(text.encode())
    print(text.count("\n") - base_text(a.base).count("\n"), "rows")
