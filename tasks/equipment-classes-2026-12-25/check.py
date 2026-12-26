#!/usr/bin/env python3
"""Replay the instrument type moves and note cuts from the base commit and compare. --write writes the table."""
import argparse
import csv
import hashlib
import io
import json
import re
import subprocess
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
PATH = "data/equipment.csv"
OTHER = "other_specified_in_notes"
READ_AT = "dfc834ff480fa7a6523624ba8120f7ed98a8702a"  # main before pull request 725; it holds the 909 names and notes
READ_SHA = "939d1dac7ad8c7a4f5828e683720d9420cc3497931466ab57cda52c31a56464d"
UNREAD = {"EQP-000252"}  # moved to the other class by pull request 725, after the readings
FIVE = {"xps", "contact_angle", "particle_size_analyzer", "uv_vis", "surface_area_porosity"}
SEALED = {"moves.csv", "held.csv", "readings.csv", "notes.csv", "notes_held.csv"}
CUTTABLE = set("no class matching fits in section 3.7 for which with has have it the list and".split())
TYPE_TALK = re.compile(r"\bclass(es)?\b|\bsection 3\.7\b|\bOther: ", re.I)


def require(ok, why):
    if not ok:
        raise SystemExit("FAIL " + why)


def table(raw):
    return list(csv.DictReader(io.StringIO(raw.decode("utf-8"), newline="")))


def read(name):
    return table((HERE / name).read_bytes())


def words(text):
    return [w for w in (x.strip(";,.()").lower() for x in text.split()) if w]


def only_type_talk_cut(old, new):
    """True when the new note is the old one, in order, less one statement that no type fits."""
    left, cut = iter(words(old)), []
    for w in words(new):
        for x in left:
            if x == w:
                break
            cut.append(x)
        else:
            return False
    cut += left
    return set(cut) <= CUTTABLE and cut.count("no") == cut.count("class") == 1


def later_text(rows, read_rows, readings):
    """The read rows whose note had text added after the readings."""
    now, then = ({r["equipment_id"]: r["notes"] for r in t} for t in (rows, read_rows))
    return [r["equipment_id"] for r in readings if now[r["equipment_id"]] != then[r["equipment_id"]]]


def replay(rows, read_rows, moves, held, readings, notes, notes_held, classes):
    """Return the table with each move and note cut made. Refuse one that the readings or the read text do not support."""
    new = [dict(r) for r in rows]
    index = {r["equipment_id"]: r for r in new}
    then = {r["equipment_id"]: r for r in read_rows}
    said = {r["equipment_id"]: r for r in readings}
    require(len(index) == len(rows), "the base table repeats an ID")
    require(len(said) == len(readings), "a row was read twice")
    require({i for i, r in then.items() if r["equipment_class"] == OTHER} == set(said), "the rows read are not the other class at the reading commit")
    for i in said:
        require(i in index and index[i]["equipment_class"] == OTHER, i + ": read, but not in the other class at the base")
        require(all(index[i][k] == then[i][k] for k in ("name", "host_org_id")), i + ": the name or host changed after it was read")
        require(index[i]["notes"].startswith(then[i]["notes"].rstrip(". ")), i + ": the note read was changed, not added to")
    unread = {i for i, r in index.items() if r["equipment_class"] == OTHER} - set(said)
    require(unread == UNREAD, f"the rows left unread are {sorted(unread)}, not {sorted(UNREAD)}; the base must hold pull request 725 and nothing newer in the other class")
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

    require(len({n["equipment_id"] for n in notes}) == len(notes), "a note is cut twice")
    for n in notes:
        i = n["equipment_id"]
        require(i in seen and index[i]["equipment_class"] in FIVE, i + ": only a row moved to one of the five new types can have its note cut")
        require(index[i]["notes"] == n["old_notes"] == then[i]["notes"], i + ": the note is not the one read")
        require(only_type_talk_cut(n["old_notes"], n["new_notes"]), i + ": the cut takes or adds more than the statement that no type fits")
        index[i]["notes"] = n["new_notes"]
    left = {i for i in seen if TYPE_TALK.search(index[i]["notes"])}
    require(left == {h["equipment_id"] for h in notes_held} and len(left) == len(notes_held), "the moved rows whose notes still speak of a type are not the held notes")
    return new


def dump(rows, raw):
    out = io.StringIO(newline="")
    w = csv.DictWriter(out, list(rows[0]), lineterminator="\r\n" if b"\r\n" in raw[:4000] else "\n")
    w.writeheader()
    w.writerows(rows)
    return out.getvalue().encode()


def show(commit):
    return subprocess.run(["git", "show", f"{commit}:{PATH}"], cwd=ROOT, check=True, capture_output=True).stdout


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--base", required=True, help="the commit just before the move; it must hold pull request 725")
    ap.add_argument("--write", action="store_true")
    a = ap.parse_args()
    sealed = dict(reversed(line.split()) for line in (HERE / "INPUTS.sha256").read_text().splitlines())
    require(set(sealed) == SEALED, "INPUTS.sha256 does not seal the five input files")
    for name, digest in sealed.items():
        require(hashlib.sha256((HERE / name).read_bytes()).hexdigest() == digest, name + " changed since it was sealed")
    raw, read_raw = show(a.base), show(READ_AT)
    require(hashlib.sha256(read_raw).hexdigest() == READ_SHA, "the table at the reading commit is not the one sealed")
    base = table(raw)
    given = {"rows": base, "read_rows": table(read_raw), "moves": read("moves.csv"), "held": read("held.csv"), "readings": read("readings.csv"),
             "notes": read("notes.csv"), "notes_held": read("notes_held.csv"),
             "classes": set(json.loads((ROOT / "docs/schema/vocab.json").read_text())["vocabularies"]["EQUIPMENT_CLASSES"]["values"])}
    moves, held, readings, notes, notes_held = (given[k] for k in ("moves", "held", "readings", "notes", "notes_held"))
    require(dump(base, raw) == raw, "the base table does not round-trip")
    new = replay(**given)
    cells = Counter(k for old, now in zip(base, new, strict=True) for k in old if old[k] != now[k])
    require(cells == {"equipment_class": len(moves), "notes": len(notes)}, f"the replay changed other cells: {dict(cells)}")
    out = dump(new, raw)
    if a.write:
        require((ROOT / PATH).read_bytes() in (raw, out), PATH + " is not the base table, so writing would lose a change")
        (ROOT / PATH).write_bytes(out)
    require((ROOT / PATH).read_bytes() == out, PATH + " differs from the replay")

    def edit(rows, i, **change):
        require(any(r["equipment_id"] == i for r in rows), "a planted error has no row to change: " + i)
        return [r | change if r["equipment_id"] == i else r for r in rows]

    one, cut = moves[0], notes[0]
    apart = next(h for h in held if h["claude"] != h["openai"])
    typed = next(r for r in base if r["equipment_class"] != OTHER)
    quiet = next(r for r in readings if r["claude"] == r["openai"] == OTHER)
    older = next(m for m in moves if m["new"] not in FIVE)
    first, i, q = one["equipment_id"], cut["equipment_id"], quiet["equipment_id"]
    extra = {**one, "equipment_id": apart["equipment_id"], "name": apart["name"], "host_org_id": apart["host_org_id"], "new": apart["openai"]}
    planted = [
        ("do not support", {"moves": edit(moves, first, new="sem")}),
        ("do not support", {"moves": [*moves, extra]}),
        ("name is not", {"moves": edit(moves, first, name="Another instrument")}),
        ("not in the other class", {"moves": [*moves, {**one, "equipment_id": typed["equipment_id"], "name": typed["name"], "host_org_id": typed["host_org_id"]}]}),
        ("no such row", {"moves": [*moves, {**one, "equipment_id": "EQP-999999"}]}),
        ("moved twice", {"moves": [*moves, one]}),
        ("move is missing", {"moves": moves[1:]}),
        ("held list", {"held": held[1:]}),
        ("rows read are not", {"readings": [r for r in readings if r is not quiet]}),
        ("host is not", {"moves": edit(moves, first, host_org_id="ORG-000000")}),
        ("not a type", {"moves": edit(moves, first, new="xps_typo"), "readings": edit(readings, first, claude="xps_typo", openai="xps_typo", openai_sure="yes")}),
        ("rows read are not", {"readings": edit(readings, first, equipment_id="EQP-999999")}),
        ("not the ones read", {"held": [held[0] | {"openai_sure": "no" if held[0]["openai_sure"] == "yes" else "yes"}, *held[1:]]}),
        ("read twice", {"readings": [*readings, readings[0]]}),
        ("repeats an ID", {"rows": [*base, base[0]]}),
        ("not in the other class at the base", {"rows": edit(base, q, equipment_class="sem")}),
        ("changed after it was read", {"rows": edit(base, q, name="Another instrument")}),
        ("changed, not added to", {"rows": edit(base, q, notes="Another note.")}),
        ("left unread are []", {"rows": edit(base, "EQP-000252", equipment_class="moving_die_rheometer")}),
        ("left unread", {"rows": edit(base, typed["equipment_id"], equipment_class=OTHER)}),
        ("note is not the one read", {"rows": edit(base, i, notes=cut["old_notes"] + " Added later.")}),
        ("note is not the one read", {"notes": edit(notes, i, old_notes=cut["old_notes"] + " Added later.")}),
        ("takes or adds more", {"notes": edit(notes, i, new_notes=cut["new_notes"].rsplit(" ", 1)[0])}),
        ("takes or adds more", {"notes": edit(notes, i, new_notes=cut["new_notes"] + " Open to industry.")}),
        ("takes or adds more", {"notes": edit(notes, i, new_notes=cut["old_notes"])}),
        ("cut twice", {"notes": [*notes, cut]}),
        ("five new types", {"notes": [*notes, {**cut, "equipment_id": older["equipment_id"]}]}),
        ("five new types", {"notes": [*notes, {**cut, "equipment_id": apart["equipment_id"]}]}),
        ("not the held notes", {"notes": notes[1:]}),
        ("not the held notes", {"notes_held": notes_held[1:]}),
    ]
    for label, change in planted:
        try:
            replay(**given | change)
        except SystemExit as stop:
            require(label in str(stop), f"planted error refused for another reason: {stop}, not {label}")
        else:
            raise SystemExit("FAIL a planted error passed: " + label)
    added = later_text(base, given["read_rows"], readings)
    print(f"PASS {len(moves)} moves at {len({m['host_org_id'] for m in moves})} hosts, {len(notes)} notes cut, {len(notes_held)} notes held, "
          f"{len(held)} held, {len(readings)} read, {len(planted)} planted errors refused")
    print(f"Read rows with text added to the note since: {len(added)} {' '.join(added)}".rstrip())


if __name__ == "__main__":
    main()
