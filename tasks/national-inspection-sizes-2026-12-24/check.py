#!/usr/bin/env python3
"""Rebuild the packet, read every cited inspection row a second way, refuse planted errors, and compare the data byte for byte."""
import argparse
import csv
import hashlib
import importlib.util
import re
import subprocess
import sys
import tempfile
from collections import defaultdict
from pathlib import Path

import build as T

sys.modules["build"] = T.F   # the earlier batch's checker imports its own builder by this name
spec = importlib.util.spec_from_file_location("filed_check", T.FILED / "check.py")
K = importlib.util.module_from_spec(spec)
spec.loader.exec_module(K)
require, git, table, csv_bytes = K.require, K.git, K.table, K.csv_bytes
FILES = ("packet.csv", "evidence_rows.csv", "holds.csv", "counts.json", "INPUTS.sha256")
SOURCE = T.F.INSPECTIONS / "establishments.csv"


def verify(packet, evidence, raw, sites):
    """Each value, name, street, ZIP, inspection number and date must be what the inspection row says."""
    require(len(packet) == len(evidence), "packet and evidence differ in length")
    for p, e in zip(packet, evidence):
        sid, r = p["site_id"], raw.get(p["est_key"])
        require(r is not None and e["record_id"] == sid, sid + ": the cited row is missing")
        number, day = r["nr_latest_valid_activity_nr"], r["nr_latest_valid_open_date"]
        require(e["source_ref"] == f"OSHA inspection {number} opened {day}" and p["inspection"] == number, sid + ": inspection number or date")
        require(e["observed_date"] == p["opened"] == day and day >= "2016-12-24", sid + ": source date")
        require(e["claim_detail"].endswith(f"quote: {r['name']}, {r['street']}, {r['city']}, {r['state']} {r['zip']}"), sid + ": the quote is not the row")
        require(r["state"] == sites[sid]["state"], sid + ": another state")
        count = int(float(r["nr_in_estab_latest_valid"]))
        require(10 <= count <= 999, sid + ": a headcount too small or large to trust")
        require(K.band(count) == p["band"], f"{sid}: {K.band(count)} in the row, {p['band']} in the packet")
        require(f"employee_band_site={p['band']}; OSHA inspection, filing year {day[:4]}; " in e["claim_detail"], sid + ": band or year missing from the claim")
        require(sites[sid]["employee_band_site"] in ("", "unknown"), sid + ": the size was not blank")


def plants(packet, evidence, raw, sites):
    p, e, key = packet[0], evidence[0], packet[0]["est_key"]
    swap = lambda rows, new: [new, *rows[1:]]
    row = lambda **new: {**raw, key: raw[key] | new}
    for label, args in (
            ("in the row", (swap(packet, p | {"band": "5000+"}), evidence, raw, sites)),
            ("the quote is not", (packet, swap(evidence, e | {"claim_detail": e["claim_detail"].replace("quote: ", "quote: Other ")}), raw, sites)),
            ("inspection number", (packet, swap(evidence, e | {"source_ref": "OSHA inspection 1 opened 2025-01-01"}), raw, sites)),
            ("source date", (swap(packet, p | {"opened": "2010-01-01"}), evidence, raw, sites)),
            ("missing from the claim", (packet, swap(evidence, e | {"claim_detail": e["claim_detail"].replace("filing year", "year")}), raw, sites)),
            ("cited row is missing", (packet, evidence, {k: v for k, v in raw.items() if k != key}, sites)),
            ("too small or large", (packet, evidence, row(nr_in_estab_latest_valid="5000"), sites)),
            ("was not blank", (packet, evidence, raw, sites | {p["site_id"]: sites[p["site_id"]] | {"employee_band_site": "10-49"}}))):
        try:
            verify(*args)
        except SystemExit as stop:
            require(label in str(stop), f"planted error refused for another reason: {stop}")
        else:
            raise SystemExit("FAIL a planted error passed: " + label)
    # what must hold a headcount of 120 from June 2024 back, and, one step away, what must not
    seen = dict(nr_latest_valid_open_date="2024-06-01")
    filed = lambda year, n, mine=True, tax="", bad=False: (year, n, mine, tax, bad)
    for want, at, company, inspected in (
            ("filing_as_new_in_another_band", [filed(2024, 80)], [], []),
            ("filing_as_new_in_another_band", [filed(2025, 80)], [], []),
            ("filing_that_contradicts_itself_disagrees", [filed(2023, 99, bad=True)], [], []),
            ("filing_a_year_older_far_apart", [filed(2023, 96)], [], []),
            ("", [filed(2023, 97)], [], []),
            ("", [filed(2022, 40)], [], []),
            ("tax_number_changed_since", [filed(2020, 120, tax="1"), filed(2025, 120, tax="2")], [], []),
            ("", [filed(2020, 120, tax="1"), filed(2025, 120, tax="1"), filed(2025, 120, tax="2")], [], []),
            ("another_company_filed_later", [filed(2024, 120, False)], [], []),
            ("another_company_filed_later", [filed(2023, 120), filed(2024, 9, False)], [], []),
            ("", [filed(2023, 9, False)], [], []),
            ("", [filed(2025, 120), filed(2025, 9, False)], [], []),
            ("another_company_inspected_later", [], [], [("2024-06-02", 0, False)]),
            ("", [], [], [("2024-06-02", 0, True), ("2024-05-31", 9, False)]),
            ("inspections_disagree", [], [], [("2023-01-01", 80, True)]),
            ("", [], [], [("2023-01-01", 81, True), ("2022-12-31", 9, True)]),
            ("company_filed_later_in_another_band", [], [(2024, 300)], []),
            ("", [filed(2025, 130)], [(2023, 300), (2024, 200)], [])):
        got = T.against(seen, 120, at, company, inspected)
        require(got == want, f"a source rule gave {got or 'nothing'} for {want or 'nothing'}: {at} {company} {inspected}")
    site = dict(street_address="2375 Traverse Field Dr", city="Traverse City", zip="49686")
    require(T.same_building(site, "2375 Traversefield Dr.", "Traverse City", "") and not T.same_building(site, "2377 Traverse Field Dr", "Traverse City", "")
            and not T.same_building(site, "2375 Traversefield Dr.", "Akron", "44311"), "another spelling of the street was missed, or another building taken")
    held = {"acme plastics": "legal"}
    require(T.related(["Acme Plastics of Ohio LLC"], held, ["ACME PLASTICS INC"]) and T.related(["Acme"], held, ["ACME PLASTICS INC"])
            and T.related(["Bolt Rubber Co"], held | {"bolt rubber": "parent:legal"}, ["ACME PLASTICS INC"]) and not T.related(["Bolt Rubber Co"], held, ["ACME PLASTICS INC"]),
            "a company's longer name was missed or another company's was taken")


def expected(base, packet, evidence):
    """{path: bytes} after the fills, on the base's own bytes."""
    changes, by_state, out = {}, defaultdict(list), {}
    for p, e in zip(packet, evidence):
        changes[p["site_id"]] = p["band"], f"BAND-SOURCE: employee_band_site={p['band']} from OSHA inspection record, opened {p['opened']} (government_filing; band only, not a headcount)."
        by_state[p["state"]].append(e)
    fixes = {(c["site_id"], c["field"]): c for c in table((T.HERE / "corrections.csv").read_bytes())}
    for path in git("ls-tree", "--name-only", base, "data/").decode().split():
        if not re.fullmatch(r"data/(evidence_)?sites_[A-Z]+\.csv", path):
            continue
        old = git("show", f"{base}:{path}")
        if "evidence" in path:
            if add := by_state.pop(path[-6:-4], []):
                out[path] = old + (b"" if old.endswith(b"\n") else b"\n") + csv_bytes(add, old, header=False)
            continue
        rows = table(old)
        require(csv_bytes(rows, old) == old, path + ": does not survive a read and write")
        for r in rows:
            for field in ("operating_status", "last_verified", "sources", "notes"):
                if c := fixes.pop((r["site_id"], field), None):
                    require(r[field] == c["old"] if c["old"] != "(append)" else c["new"] not in r[field], f"{r['site_id']} {field}: the base is not what the correction expects")
                    r[field] = c["new"] if c["old"] != "(append)" else r[field] + ("; " if field == "sources" else " ") + c["new"]
            if r["site_id"] in changes:
                size, note = changes.pop(r["site_id"])
                r.update(employee_band_site=size, notes=" ".join(filter(None, [r["notes"], note])))
        if (new := csv_bytes(rows, old)) != old:
            out[path] = new
    require(not changes and not by_state and not fixes, "a fill has no row to land on")
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--base", required=True)
    ap.add_argument("--store", type=Path, required=True)
    ap.add_argument("--write", action="store_true", help="write the packet and the data instead of comparing them")
    a = ap.parse_args()
    with tempfile.TemporaryDirectory() as tmp:
        subprocess.run(["tar", "-x", "-C", tmp], input=git("archive", a.base, "data"), check=True)
        data, out = Path(tmp, "data"), T.HERE if a.write else Path(tmp, "out")
        held = {r["evidence_id"] for f in data.glob("evidence_*.csv") for r in csv.DictReader(f.open(newline=""))}
        mine = {r["evidence_id"] for r in table((T.HERE / "evidence_rows.csv").read_bytes())} if (T.HERE / "evidence_rows.csv").exists() else set()
        used = held | (K.reserved_ids(str(T.ROOT / "tasks"))["EVD"] - mine)   # this packet's own numbers are free unless the base holds them
        first = 1 + max(int(i[4:]) for i in used) if a.write else int(table((T.HERE / "evidence_rows.csv").read_bytes())[0]["evidence_id"][4:])
        subprocess.run([sys.executable, "-B", T.HERE / "build.py", "--store", a.store, "--data", data, "--out", out, "--first", str(first)], check=True,
                       stdout=subprocess.DEVNULL)
        for name in FILES:
            require((out / name).read_bytes() == (T.HERE / name).read_bytes(), name + " differs from a full rebuild")
        sites = {r["site_id"]: r for f in data.glob("sites_*.csv") for r in csv.DictReader(f.open(newline="", encoding="utf-8"))}
    packet, evidence = (table((T.HERE / n).read_bytes()) for n in FILES[:2])
    require(not held & {e["evidence_id"] for e in evidence}, "an evidence number is already taken")
    raw = {r["est_key"]: r for r in table(SOURCE.read_bytes())}
    verify(packet, evidence, raw, sites)
    plants(packet, evidence, raw, sites)
    files = expected(a.base, packet, evidence)
    if a.write:
        for path, new in files.items():
            (T.ROOT / path).write_bytes(new)
    touched = set(git("diff", "--name-only", a.base, "--", "data/").decode().split()) | set(git("ls-files", "--others", "--", "data/").decode().split())
    require(touched == set(files), f"data files differ from the replay's list: {sorted(touched ^ set(files))[:5]}")
    for path, want in files.items():
        require((T.ROOT / path).read_bytes() == want, path + ": differs from the replay")
    print(f"PASS {len(packet)} plant sizes, {len(files)} data files, 8 planted errors refused and 18 source-rule cases tested; "
          f"packet sha256 {hashlib.sha256((T.HERE / 'packet.csv').read_bytes()).hexdigest()[:12]}")


if __name__ == "__main__":
    main()
