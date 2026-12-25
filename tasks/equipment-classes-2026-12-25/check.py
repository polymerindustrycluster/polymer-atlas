#!/usr/bin/env python3
"""Replay the instrument type moves from the base commit and compare. --write writes the table."""
import argparse
import csv
import hashlib
import io
import json
import subprocess
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
PATH = "data/equipment.csv"
OTHER = "other_specified_in_notes"
UNREAD = {"EQP-000252"}  # moved to the other class by pull request 725, after the readings
FIVE = {"xps", "contact_angle", "particle_size_analyzer", "uv_vis", "surface_area_porosity"}


def require(ok, why):
    if not ok:
        raise SystemExit("FAIL " + why)


def table(raw):
    return list(csv.DictReader(io.StringIO(raw.decode("utf-8"), newline="")))


def read(name):
    return table((HERE / name).read_bytes())


def replay(rows, moves, held, readings, classes):
    """Return the table with each move made. Refuse a move that the two readings or the held row do not support."""
    new = [dict(r) for r in rows]
    index = {r["equipment_id"]: r for r in new}
    said = {r["equipment_id"]: r for r in readings}
    require(len(said) == len(readings), "a row was read twice")
    for i in said:
        require(i in index and index[i]["equipment_class"] == OTHER, i + ": read, but not in the other class at the base")
    unread = {i for i, r in index.items() if r["equipment_class"] == OTHER} - set(said)
    require(unread == UNREAD, "the rows left unread are not the one the notes name")
    wanted = {}
    for i, r in said.items():
        if r["claude"] == r["openai"] != OTHER and (r["claude"] in FIVE or r["openai_sure"] == "yes"):
            wanted[i] = r["claude"]
    seen = set()
    for m in moves:
        i = m["equipment_id"]
        require(i in index, i + ": no such row")
        require(i not in seen, i + ": moved twice")
        require(index[i]["equipment_class"] == m["old"] == OTHER, i + ": was not in the other class")
        require(index[i]["name"] == m["name"], i + ": the name is not the one read")
        require(index[i]["host_org_id"] == m["host_org_id"], i + ": the host is not the one held")
        require(m["new"] in classes, i + ": not a type in the schema")
        require(wanted.get(i) == m["new"], i + ": the two readings do not support this type")
        seen.add(i)
        index[i]["equipment_class"] = m["new"]
    require(seen == set(wanted), "a supported move is missing")
    unsettled = {i for i, r in said.items() if {r["claude"], r["openai"]} != {OTHER}} - seen
    require({h["equipment_id"] for h in held} == unsettled and len(held) == len(unsettled), "the held list is not the unsettled rows")
    for x in [*moves, *held]:
        require(all(x[k] == said[x["equipment_id"]][k] for k in ("claude", "openai", "openai_sure")), x["equipment_id"] + ": the answers shown are not the ones read")
    return new


def dump(rows, raw):
    out = io.StringIO(newline="")
    w = csv.DictWriter(out, list(rows[0]), lineterminator="\r\n" if b"\r\n" in raw[:4000] else "\n")
    w.writeheader()
    w.writerows(rows)
    return out.getvalue().encode()


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--base", required=True, help="the commit just before the move")
    ap.add_argument("--write", action="store_true")
    a = ap.parse_args()
    for line in (HERE / "INPUTS.sha256").read_text().splitlines():
        digest, name = line.split()
        require(hashlib.sha256((HERE / name).read_bytes()).hexdigest() == digest, name + " changed since it was sealed")
    raw = subprocess.run(["git", "show", f"{a.base}:{PATH}"], cwd=ROOT, check=True, capture_output=True).stdout
    base, moves, held, readings = table(raw), read("moves.csv"), read("held.csv"), read("readings.csv")
    classes = set(json.loads((ROOT / "docs/schema/vocab.json").read_text())["vocabularies"]["EQUIPMENT_CLASSES"]["values"])
    require(dump(base, raw) == raw, "the base table does not round-trip")
    out = dump(replay(base, moves, held, readings, classes), raw)
    if a.write:
        (ROOT / PATH).write_bytes(out)
    require((ROOT / PATH).read_bytes() == out, PATH + " differs from the replay")

    one = moves[0]
    apart = next(h for h in held if h["claude"] != h["openai"])
    typed = next(r for r in base if r["equipment_class"] != OTHER)
    swap = [one | {"new": "sem"}, *moves[1:]]
    extra = {**one, "equipment_id": apart["equipment_id"], "name": apart["name"], "host_org_id": apart["host_org_id"], "new": apart["openai"]}
    quiet = next(r for r in readings if r["claude"] == r["openai"] == OTHER)
    planted = [
        ("do not support", [base, swap, held, readings]),
        ("do not support", [base, [*moves, extra], held, readings]),
        ("name is not", [base, [one | {"name": "Another instrument"}, *moves[1:]], held, readings]),
        ("not in the other class", [base, [*moves, {**one, "equipment_id": typed["equipment_id"], "name": typed["name"], "host_org_id": typed["host_org_id"]}], held, readings]),
        ("no such row", [base, [*moves, {**one, "equipment_id": "EQP-999999"}], held, readings]),
        ("moved twice", [base, [*moves, one], held, readings]),
        ("move is missing", [base, moves[1:], held, readings]),
        ("held list", [base, moves, held[1:], readings]),
        ("left unread", [base, moves, held, [r for r in readings if r is not quiet]]),
        ("host is not", [base, [one | {"host_org_id": "ORG-000000"}, *moves[1:]], held, readings]),
        ("not a type", [base, [one | {"new": "xps_typo"}, *moves[1:]], held, [r | {"claude": "xps_typo", "openai": "xps_typo", "openai_sure": "yes"} if r["equipment_id"] == one["equipment_id"] else r for r in readings]]),
        ("read, but not in", [base, moves, held, [readings[0] | {"equipment_id": "EQP-999999"}, *readings[1:]]]),
        ("not the ones read", [base, moves, [held[0] | {"openai_sure": "no" if held[0]["openai_sure"] == "yes" else "yes"}, *held[1:]], readings]),
        ("read twice", [base, moves, held, [*readings, readings[0]]]),
    ]
    for label, args in planted:
        try:
            replay(*args, classes)
        except SystemExit as stop:
            require(label in str(stop), f"planted error refused for another reason: {stop}, not {label}")
        else:
            raise SystemExit("FAIL a planted error passed: " + label)
    print(f"PASS {len(moves)} moves at {len({m['host_org_id'] for m in moves})} hosts, {len(held)} held, {len(readings)} read, {len(planted)} planted errors refused")


if __name__ == "__main__":
    main()
