"""Replay the two retained Census batches against the complete ZIP-only change."""
import argparse
from collections import Counter
import csv
from pathlib import Path
import re
import runpy
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
BASE = "aa7ac30d8c4f5049d31c1f4952b03454e0583d18"
OH = "data/sites_OH.csv"
OLD = HERE.parent / "census-geocode-2026-11-16"
sys.path.insert(0, str(ROOT / "scripts"))
from matching import same_street
from regions import PIC18

prior = runpy.run_path(str(HERE.parent / "p1-atlas8-corrections-2026-11-23/check.py"))
git, parse, require, sha, unique, csv_bytes = (
    prior[k] for k in ("git", "parse", "require", "sha", "unique", "csv_bytes")
)
matched_zip = runpy.run_path(str(HERE.parent / "census-zip-fills-2026-11-16/build.py"))["matched_zip"]

# Address cross-checks only. The sole write source is Census.
PROOFS = {f"SITE-{s:06}": f"EVD-{e}" for s, e in (
    (62, 395000), (333, 395006), (393, 395008), (469, 395012), (594, 395016),
    (1423, 395031), (1433, 395034), (1485, 395037), (1688, 385017), (1693, 395045),
    (1710, 395046), (1715, 395047), (1786, 483014), (2110, 483018),
)}
CONFLICTS = {"SITE-001485": "address quote 44513", "SITE-001433": "historical inspections 44111"}
CONTROLS = ["SITE-000001", "SITE-000003", "SITE-000025"]


def rows(path):
    with path.open(newline="") as stream:
        return list(csv.reader(stream))


def verify_inputs(folder):
    names = [f"{b}-{kind}.csv" for b in ("pilot", "others") for kind in ("input", "raw")]
    paths = [HERE / name for name in names] + [ROOT / "data/evidence_sites_OH.csv", OLD / "counties.txt"]
    paths += [OLD / f"{kind}_{i}.csv" for kind in ("input", "response") for i in range(6)]
    text = "".join(f"{sha(p.read_bytes())}  {p.relative_to(ROOT)}\n" for p in paths)
    require(text == (HERE / "INPUTS.sha256").read_text(), "INPUTS.sha256 mismatch")
    if folder != HERE:
        for name in names:
            require((folder / name).read_bytes() == (HERE / name).read_bytes(), f"{name} differs")


def checked_batch(ids, queries, replies):
    index = unique(replies, lambda r: r[0], "Census")
    require(index.keys() == set(ids), "missing or extra Census ID")
    for sid in ids:
        r = index[sid]
        require(r[1] == ", ".join(queries[sid][1:]), f"{sid} wrong address echo")
        require((len(r) == 3 and r[2] == "No_Match") or
                (len(r) == 12 and r[2] == "Match" and r[3] in {"Exact", "Non_Exact"}),
                f"{sid} unexpected reply")
    return index


def exact(s, r, counties, proof):
    sid = s["site_id"]
    require(len(r) == 12 and r[2:4] == ["Match", "Exact"], f"{sid} requires Exact")
    street, city, state, code = r[4].rsplit(", ", 3)
    require(code == matched_zip(r) and re.fullmatch(r"4[345][0-9]{3}", code), f"{sid} invalid ZIP")
    require(state == "OH" and r[8] == "39" and counties.get(r[9]) == s["county"] and
            city.casefold() == s["city"].casefold() and same_street(s["street_address"], street) and
            s["street_address"].split()[0] == street.split()[0], f"{sid} address mismatch")
    if sid in CONTROLS:
        require(code == s["zip"], f"{sid} wrong known ZIP")
        return code
    require(proof and proof["record_id"] == sid and proof["record_table"] == "sites" and
            proof["claim_type"] == "address" and proof["tier_effect"] == "supports_A" and
            proof["source_class"] in {"own_site", "government_filing"}, f"{sid} address witness")
    quote = (proof["notes"].split("; source key")[0] if proof["notes"].startswith("Quote")
             else proof["claim_detail"].partition("quote: ")[2])
    if sid == "SITE-001693":
        require("2789 East State Street, Unit 10 Salem, Ohio 44460" in quote and
                s["street_address"] == "2789 East State Street, Unit 10", "Salem unit")
    observed = "44513" if sid == "SITE-001485" else code
    text = re.sub(r"[|,\s]+", " ", quote.casefold().replace("ohio", "oh"))
    address = f"{s['street_address']} {s['city']} OH {observed}".replace(",", "").casefold()
    require(text.endswith(" " + address), f"{sid} quote disagrees")
    if sid == "SITE-001485":
        require(code == "44512", "Boardman disagreement changed")
    return code


def replay(folder):
    verify_inputs(folder)
    original = git("show", f"{BASE}:{OH}")
    sites = unique(parse(original), lambda s: s["site_id"], OH)
    frame = {i: s for i, s in sorted(sites.items()) if s["state"] == "OH" and s["county"] in PIC18
             and s["operating_status"] == "active" and s["verification_tier"] in {"A", "B", "C"}}
    streets = {i: [i, s["street_address"], s["city"], "OH", s["zip"]]
               for i, s in frame.items() if s["street_address"].strip()}
    blanks = [i for i in streets if not frame[i]["zip"]]
    require((len(frame), len(streets), len(blanks)) == (879, 728, 35), "frame changed")
    old, results = (unique((r for j in range(6) for r in rows(OLD / f"{kind}_{j}.csv")),
                           lambda r: r[0], kind) for kind in ("input", "response"))
    require(len(old) == 5631 and old.keys() == results.keys(), "November coverage")
    new = [i for i in blanks if i not in old]
    held = [i for i in blanks if i in old]
    require(len(new) == 21 and all(streets[i] == old[i] for i in held), "prior input drift")
    checked_batch(held, old, [results[i] for i in held])
    require(all(not matched_zip(results[i]) for i in held), "unexpected November Exact")
    controls = [i for i in streets if frame[i]["zip"] and streets[i] == old.get(i)][:3]
    require(controls == CONTROLS, "masked controls changed")
    queries = {i: streets[i][:4] + [""] for i in controls + new}
    counties = {r["COUNTYFP"]: r["COUNTYNAME"].removesuffix(" County")
                for r in csv.DictReader((OLD / "counties.txt").read_text().splitlines(), delimiter="|")
                if r["STATE"] == "OH" and r["STATEFP"] == "39"}
    evidence = unique(parse((ROOT / "data/evidence_sites_OH.csv").read_bytes()),
                      lambda r: r["evidence_id"], "evidence")
    codes, batches = {}, dict.fromkeys(held, "2026-11-16")
    for batch, ids in (("pilot", controls + new[:3]), ("others", new[3:])):
        require(rows(folder / f"{batch}-input.csv") == [queries[i] for i in ids], "query drift")
        replies = rows(folder / f"{batch}-raw.csv")
        indexed = checked_batch(ids, queries, replies)
        for i, r in indexed.items():
            if r[2:4] == ["Match", "Exact"]:
                require(i in PROOFS or i in controls, f"{i} unreviewed Exact")
                codes[i] = exact(frame[i], r, counties, evidence.get(PROOFS.get(i)))
        if batch == "pilot":
            require(set(codes) == {controls[0], controls[2], "SITE-000062", "SITE-000333"},
                    "pilot yield or known answers")
        results.update(indexed)
        batches.update(dict.fromkeys(ids, batch))
    require(codes.keys() - set(controls) == PROOFS.keys(), "Exact census")
    fills = {i: codes[i] for i in PROOFS if i not in CONFLICTS}
    require(fills.keys() <= set(blanks) and len(fills) == 12, "fill scope")
    journal, claims = [], []
    for i in controls + blanks:
        outcome = "control" if i in controls else "fill" if i in fills else "hold"
        r = results[i]
        street, city = r[4].rsplit(", ", 3)[:2] if i in codes else ("", "")
        journal.append(dict(site_id=i, batch=batches[i], result="/".join(r[2:4]),
                            exact_street=street, exact_city=city, fips="".join(r[8:10]) if i in codes else "",
                            exact_zip=codes.get(i, ""), prior_zip=frame[i]["zip"],
                            address_check=PROOFS.get(i, ""), outcome=outcome,
                            reason=CONFLICTS.get(i, "needs unique Exact" if outcome == "hold" else "")))
        if i in blanks:
            claims.append(dict(table="sites", record_id=i, field="zip",
                               verdict="corrected" if i in fills else "held", evidence_id=""))
    for i, z in fills.items():
        sites[i]["zip"] = z

    def render(records):
        return csv_bytes(records, list(records[0]))
    print("Fills by tier", dict(Counter(frame[i]["verification_tier"] for i in fills)))
    return {HERE / "journal.csv": render(journal), HERE / "CLAIMS_CHECKED.csv": render(claims),
            ROOT / OH: render(list(sites.values()))}, (queries, counties, frame, evidence)


def compare(actual, expected):
    require(actual == expected, "delta differs from blank-only Census replay")


def defects(folder, expected, context):
    queries, counties, frame, evidence = context
    replies = rows(folder / "pilot-raw.csv")
    ids = [r[0] for r in replies]

    def reject(label, fn, *args):
        try:
            fn(*args)
        except SystemExit:
            print("Rejected", label)
            return
        raise SystemExit("Undetected defect: " + label)

    control = next(r for r in replies if r[0] == CONTROLS[0])
    reject("false Exact on masked control", exact, frame[CONTROLS[0]],
           control[:4] + [control[4][:-5] + "44011"] + control[5:], counties, None)
    reject("missing response", checked_batch, ids, queries, replies[1:])
    reject("duplicate response", checked_batch, ids, queries, replies + replies[:1])
    replies[0][0], replies[1][0] = replies[1][0], replies[0][0]
    reject("swapped IDs", checked_batch, ids, queries, replies)
    sid = "SITE-000062"
    r = next(row for row in replies if row[0] == sid)
    for col, bad in ((3, "Non_Exact"), (4, r[4][:-5] + "44279"), (9, "035"),
                     (4, r[4].replace("TALLMADGE", "AKRON")), (4, "391" + r[4][3:])):
        reject(bad, exact, frame[sid], r[:col] + [bad] + r[col+1:], counties, evidence[PROOFS[sid]])
    unit = "SITE-001693"
    proof = evidence[PROOFS[unit]]
    reject("changed unit", exact, frame[unit], next(r for r in rows(folder / "others-raw.csv")
           if r[0] == unit), counties, dict(proof, notes=proof["notes"].replace("Unit 10", "Unit 11")))
    edited = list(parse(expected))
    for i, field, value in ((sid, "zip", ""), (sid, "zip", "44279"), (sid, "notes", "edit"),
                            (CONTROLS[0], "zip", "44011"), ("SITE-001485", "zip", "44512"),
                            ("SITE-001433", "zip", "44102")):
        row = next(s for s in edited if s["site_id"] == i)
        saved, row[field] = row[field], value
        reject(f"{i} {field}={value!r}", compare, csv_bytes(edited, list(row)), expected)
        row[field] = saved
    reject("dropped site", compare, csv_bytes(edited[1:], list(edited[0])), expected)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--responses", type=Path, default=HERE, help="compare another copy of the Census files")
    folder = parser.parse_args().responses
    outputs, context = replay(folder)
    defects(folder, outputs[ROOT / OH], context)
    for path, expected in outputs.items():
        compare(path.read_bytes(), expected)
    require(git("diff", "--name-only", BASE, "--", "data").decode().splitlines() == [OH]
            and not git("ls-files", "--others", "--exclude-standard", "--", "data"), "other data change")
    print("PASS: 35 blanks checked, 12 filled, 23 held, 3 controls unchanged. Full data delta matches.")
