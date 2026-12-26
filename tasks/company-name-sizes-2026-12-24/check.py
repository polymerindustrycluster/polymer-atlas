#!/usr/bin/env python3
"""Rebuild the packet from OSHA's files, read every cited row a second way, refuse planted errors, and compare the data byte for byte."""
import argparse
import csv
import hashlib
import importlib.util
import re
import subprocess
import sys
import tempfile
from collections import Counter
from pathlib import Path

import build as B

sys.modules["build"] = B.F   # the first batch's checker imports its own builder by this name
spec = importlib.util.spec_from_file_location("filed_check", B.T.FILED / "check.py")
K = sys.modules["filed_check"] = importlib.util.module_from_spec(spec)
spec.loader.exec_module(K)
require, git, table = K.require, K.git, K.table
FILES = ("packet.csv", "evidence_rows.csv", "holds.csv", "counts.json", "INPUTS.sha256")


def plain(packet, evidence, raw):
    """Check the company form of each quote against the raw row, then give the rows in the first batch's form, so its checks read the rest."""
    out = []
    for p, e in zip(packet, evidence):
        name, _, n = K.LOCATOR.search(e["source_ref"]).groups()
        r = raw.get((name, int(n)))
        if r is None:
            return evidence   # K.verify reports the missing row
        place = f"{r['street_address']}, {r['city']}, {r['state']} "
        quote = f"quote: company_name: {r['company_name']}; establishment_name: {r['establishment_name']}; address: {place}{r['zip_code'][:5]}"
        require(e["claim_detail"].endswith("; " + quote) and p["plant_field"] == r["establishment_name"], p["site_id"] + ": the company quote is not the raw row")
        out.append(e | {"claim_detail": e["claim_detail"].replace(quote, f"quote: {r['establishment_name']}, {place}{r['zip_code']}")})
    return out


def plant_wide(packet, sites):
    """The holds that rest on the plant's own record, read again without the builder's loop."""
    earlier = {h["site_id"]: h["reason"] for h in table((B.T.FILED / "holds.csv").read_bytes())}
    refused = {h["site_id"] for f in (B.T.FILED, B.INSPECTED) for h in table((f / "holds.csv").read_bytes()) if h["reason"] == "refused_by_a_reader"} | set(B.READ_AND_HELD)
    pic18 = {h["site_id"] for h in table(B.PIC18_HOLDS.read_bytes()) if h["reason"] == "licensed_brand_not_operator"}
    streets = Counter((s["state"], B.M.street_key(s["street_address"]), B.M.squash(s["city"])) for s in sites.values() if s["operating_status"] == "active" and s["street_address"])
    for p in packet:
        s, sid = sites[p["site_id"]], p["site_id"]
        require(int(p["filing_year"]) >= 2025, sid + ": the filing is too old for this route")
        require(sid not in refused | pic18 and earlier.get(sid, "name_not_held") in ("name_not_held", "later_filing_other_name", "binding_name_not_held", "binding_strict:c:name_not_an_operator_name"),
                sid + ": an earlier doubt stands")
        require(s["operating_status"] == "active" and not re.search(r"\b(closed|closing|closure|relocated|moved|moving|sold|vacated|ceased|idled)\b", s["notes"], re.I), sid + ": the record mentions a closure or move")
        require(streets[s["state"], B.M.street_key(s["street_address"]), B.M.squash(s["city"])] == 1, sid + ": two plants at the street")


def plant_wide_plants(packet, sites):
    p = packet[0]
    s = sites[p["site_id"]]
    held = next(h["site_id"] for h in table((B.T.FILED / "holds.csv").read_bytes()) if h["reason"] == "ita_multiple_establishments_at_street")
    for label, rows, table_ in (("too old", [p | {"filing_year": "2024"}], sites), ("earlier doubt", [p | {"site_id": held}], sites), ("earlier doubt", [p | {"site_id": "SITE-005744"}], sites),
                                ("closure or move", [p], sites | {p["site_id"]: s | {"notes": "The plant closed in May."}}), ("two plants", [p], sites | {"X": s | {"site_id": "X"}})):
        try:
            plant_wide(rows, table_)
        except SystemExit as stop:
            require(label in str(stop), f"planted record refused for another reason: {stop}")
        else:
            raise SystemExit("FAIL a planted record passed: " + label)


def plants(packet, evidence, raw):
    e, key = evidence[0], (packet[0]["file"], int(packet[0]["row"]))
    for new_e, new_raw in ((e | {"claim_detail": e["claim_detail"].replace("company_name: ", "company_name: Other ")}, raw), (e, raw | {key: raw[key] | {"company_name": "Other Co"}}),
                           (e, raw | {key: raw[key] | {"establishment_name": "Other Plant"}})):
        try:
            plain(packet, [new_e, *evidence[1:]], new_raw)
        except SystemExit as stop:
            require("company quote" in str(stop), f"planted error refused for another reason: {stop}")
        else:
            raise SystemExit("FAIL a planted company name passed")

    def filing(year=2024, count=120, name="Clearwater", company="Acme Plastics Inc", **more):
        return dict(establishment_name=name, company_name=company, annual_average_employees=str(count), year_filing_for=str(year), submitted=f"{year + 1}-02-01", row=1, date_submitted="",
                    created_timestamp="") | more
    r = filing()
    for want, building, elsewhere, inspected in (
            ("another_company_files_there", [(filing(company="Bolt Co"), False)], [], []),
            ("another_company_files_there", [(filing(2025, company="Bolt Co"), False)], [], []),
            ("", [(filing(2023, company="Bolt Co"), False)], [], []),
            ("several_filings_in_the_building", [(filing(name="Clearwater 2"), True)], [], []),
            ("", [(filing(2023, name="Clearwater 2"), True)], [], []),
            ("newer_filing_in_the_building_disagrees", [(filing(2025, 80), True)], [], []),
            ("", [(filing(2025, 130), True)], [], []),
            ("year_before_far_apart", [(filing(2023, 80), True)], [], []),
            ("year_before_far_apart", [(filing(2023, 80, company="Bolt Co"), False)], [], []),
            ("", [(filing(2023, 81), True), (filing(2022, 9), True)], [], []),
            ("newer_inspection_of_another_company_or_band", [], [], [("2025-01-01", 95, True)]),
            ("newer_inspection_of_another_company_or_band", [], [], [("2025-01-01", 120, False)]),
            ("", [], [], [("2025-01-01", 130, True), ("2024-12-31", 95, True), ("2022-12-31", 9, False)]),
            ("recent_inspection_in_another_band", [], [], [("2023-01-01", 80, False)]),
            ("same_count_at_another_plant", [], [(2024, 120, "9 elm st", "troy")], []),
            ("", [], [(2023, 120, "9 elm st", "troy"), (2024, 121, "9 elm st", "troy")], [])):
        got = B.against(r, [(r, True), *building], elsewhere, inspected)
        require(got == want, f"a hold rule gave {got or 'nothing'} for {want or 'nothing'}")
    # the spellings that hid a newer filing from the first version, and buildings that are not this one
    at = lambda street, city="Troy", zip_code="44305": dict(street_address=street, city=city, zip=zip_code)
    for street, theirs, same in (("1241 Camphausen Ave.", "1241 Camphausen", True), ("5250 Sherman Street", "5250 N Sherman St", True), ("9201 Belmont Ave", "9201 Belmont Ave Troy", True),
                                 ("209 Glaser Drive", "209 Glasser Dr", True), ("100 Main St", "100 Oak St", False), ("100 Main St", "102 Main St", False)):
        require(B.same_house(at(street), theirs, "Troy", "") is same, f"{street} and {theirs} were misread")
    require(not B.same_house(at("100 Main St"), "100 Main St", "Akron", "44311"), "another city was read as this one")
    held = {"acme plastics": "legal"}
    tax = lambda n, **more: filing(ein=n, **more)
    for want, o, mine in ((True, tax("123456789", company="Bolt Co"), tax("123456789")), (True, tax("", company="Acme Plastics LLC"), tax("123456789")), (False, tax("987654321", company="Bolt Co"), tax("123456789")),
                          (False, tax("", company="Acme CP"), tax("")), (False, tax("", name="Clearwater", company="Bolt Co"), tax("")), (True, tax("", name="Clearwater", company=""), tax("")),
                          (False, tax("", name="Troy", company=""), tax(""))):
        require(B.ours(o, mine, held) is want, f"the filer {o['company_name'] or o['establishment_name']} was misread")
    require(B.choose([filing(2023, 9), r])[0] is r and B.choose([r, filing(name="Clearwater 2")])[1] == "several_filings_at_street_in_newest_year"
            and B.choose([r, filing(count=40)])[1] == "several_filings_at_street_in_newest_year" and B.choose([r, filing(2025, 0)])[1] == "newest_filing_has_no_headcount",
            "the newest filing was not chosen, or a doubtful one was")
    site, org = dict(site_name="Acme Plastics - Plant 2", city="Clearwater"), dict(legal_name="Acme Plastics Inc", trade_names="")
    person = lambda name, company="Acme Plastics Inc": B.looks_like_a_person(site, org, filing(name=name, company=company))
    require(person("Jane Q Sample") and person("Clearwater", "Jane Sample") and not person("Acme Troy") and not person("Clearwater East"), "a person's name passed, or a plant label did not")
    require([B.label_problem(x) for x in ("Acme Warehouse", "Acme All Locations", "Clearwater")] == ["label_is_not_the_plant", "label_reads_as_a_company_total", ""], "a label was misread")


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--base", required=True)
    ap.add_argument("--store", type=Path, required=True)
    ap.add_argument("--write", action="store_true", help="write the packet and the data instead of comparing them")
    a = ap.parse_args()
    with tempfile.TemporaryDirectory() as tmp:
        subprocess.run(["tar", "-x", "-C", tmp], input=git("archive", a.base, "data"), check=True)
        data, out = Path(tmp, "data"), B.HERE if a.write else Path(tmp, "out")
        held = {r["evidence_id"] for f in data.glob("evidence_*.csv") for r in csv.DictReader(f.open(newline=""))}
        own = table((B.HERE / "evidence_rows.csv").read_bytes()) if (B.HERE / "evidence_rows.csv").exists() else []
        used = held | (K.reserved_ids(str(B.ROOT / "tasks"))["EVD"] - {r["evidence_id"] for r in own})   # this packet's own numbers are free unless the base holds them
        first = 1 + max(int(i[4:]) for i in used) if a.write else int(own[0]["evidence_id"][4:])
        subprocess.run([sys.executable, "-B", B.HERE / "build.py", "--store", a.store, "--data", data, "--out", out, "--first", str(first)], check=True, stdout=subprocess.DEVNULL)
        for name in FILES:
            require((out / name).read_bytes() == (B.HERE / name).read_bytes(), name + " differs from a full rebuild")
        sites = {r["site_id"]: r for f in data.glob("sites_*.csv") for r in csv.DictReader(f.open(newline="", encoding="utf-8"))}
    packet, evidence = (table((B.HERE / n).read_bytes()) for n in FILES[:2])
    require(not held & {e["evidence_id"] for e in evidence}, "an evidence number is already taken")
    raw = K.raw_rows(a.store, evidence)
    simple = plain(packet, evidence, raw)
    K.verify(packet, simple, raw, sites)
    K.plants(packet, simple, raw, sites)
    plants(packet, evidence, raw)
    plant_wide(packet, sites)
    plant_wide_plants(packet, sites)
    files = K.expected(a.base, packet, evidence)
    if a.write:
        for path, new in files.items():
            (B.ROOT / path).write_bytes(new)
    touched = set(git("diff", "--name-only", a.base, "--", "data/").decode().split()) | set(git("ls-files", "--others", "--", "data/").decode().split())
    require(touched == set(files), f"data files differ from the replay's list: {sorted(touched ^ set(files))[:5]}")
    for path, want in files.items():
        require((B.ROOT / path).read_bytes() == want, path + ": differs from the replay")
    print(f"PASS {len(packet)} plant sizes, {len(raw)} raw rows read again, {len(files)} data files, 16 planted errors refused and 29 hold cases tested; "
          f"packet sha256 {hashlib.sha256((B.HERE / 'packet.csv').read_bytes()).hexdigest()[:12]}")


if __name__ == "__main__":
    main()
