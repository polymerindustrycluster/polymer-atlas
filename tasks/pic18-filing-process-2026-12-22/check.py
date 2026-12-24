"""Rebuild the five changed data files from the pinned base, replay both filings from the store, then plant errors and see each refused.

python3 -B check.py --store STORE [--osha-zip ORIGINAL.zip]"""
import argparse
import csv
import hashlib
import io
import re
import subprocess
import sys
import zipfile
from collections import Counter
from datetime import date
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import check_evidence_binding as gate  # noqa: E402
import value_basis  # noqa: E402

BASE = "9522b7f51f6249967a0fe8ebace528798f4cced8"
LABEL = f"claude-code {HERE.name}"
SITES, ORGS, BASIS = "data/sites_OH.csv", "data/organizations_CO.csv", "data/value_basis.csv"
SITE_EV, ORG_EV = "data/evidence_sites_OH.csv", "data/evidence_organizations_CO.csv"
PERMIT_PDF = "raw/permits-oh-air/2026-11-22/0322002004_4073758.pdf"
OSHA_ROW, RECEIPT = (f"provenance/{HERE.name}/{n}" for n in ("osha-row.csv", "RECEIPT.csv"))
ALIAS = "Johns Manville-Milan Plant (EPA filing name)"
OSHA = dict(establishment_id="1226736", company_name="little tikes", street_address="2180 Barlow Rd", city="Hudson", state="OH",
            zip_code="44236", case_number="2024-16", job_description="Blow mold tech Sr", year_of_filing="2024")
OSHA_URL = "https://www.osha.gov/sites/default/files/ITA_Case_Detail_Data_2024_through_12-31-2025.zip"
UNIT = "EPDM Rubber Roofing Line: calendering/extrusion line (2 calenders and 2 extruders)"
HOLDER = "permittee: Johns Manville-Milan Plant; address: 49 Lockwood Rd, Milan, OH 44846"
TITLE = "the job title does not name blow molding"
PERMIT = "Ohio EPA Air Services eDocument 4073758, permit P0139406, issued 2026-04-07"
AS_OF = date(2026, 12, 23)


def require(ok, why):
    if not ok:
        raise SystemExit(f"FAIL: {why}")


def git(*args):
    return subprocess.run(["git", "-C", str(ROOT), *args], check=True, capture_output=True).stdout


def fields(line):
    return next(csv.reader([line.decode()]))


def records(blob):
    return list(csv.DictReader(io.StringIO(blob.decode())))


def tree(ref):
    return {p.split("\t")[1]: p.split()[2] for p in git("ls-tree", "-r", ref, "--", "data/").decode().splitlines()}


def row(n, table, rid, claim, detail, ref, day):
    tier = "supports_A" if table == "organizations" else "supports_C"
    return dict(evidence_id=f"EVD-{n}", record_table=table, record_id=rid, claim_type=claim, claim_detail=detail, source_class="government_filing",
                source_ref=ref, observed_date=day, tier_effect=tier, created_by=LABEL, notes="", address_role="")


def evidence():
    o = OSHA
    at = f"{o['company_name']}, {o['street_address']}, {o['city']}, {o['state']} {o['zip_code']}"
    # EVD-484640 is retired; open pull requests #686 and #687 use ids up to EVD-484622.
    osha = row(484641, "sites", "SITE-000450", "scope",
               f'processes blow_molding named in site filing; process excerpt: "job title: {o["job_description"]}"; quote: {at}',
               f"OSHA ITA Case Detail CY2024, establishment {o['establishment_id']}, case {o['case_number']}, {OSHA_URL}", "2024-12-31")
    unit = [row(n, "sites", "SITE-000981", "scope", f'processes {v} named in site permit; process excerpt: "{UNIT}"; quote: {HOLDER}',
                f"{PERMIT}, process PDF p. 20, premises PDF p. 5", "2026-04-07")
            for n, v in ((484642, "rubber_calendering"), (484643, "rubber_extrusion"))]
    name = row(484644, "organizations", "ORG-000911", "existence", f"trade_names + {ALIAS}; quote: {HOLDER}", f"{PERMIT.replace('permit ', 'facility 0322002004, permit ')}, premises PDF p. 5", "2026-04-07")
    return [osha, *unit, name]


def value(ev):
    return ev["claim_detail"].split()[1]


def reworded(ev, old, new):
    return ev | dict(claim_detail=ev["claim_detail"].replace(old, new))


def expected(evs):
    """Edit only the cells this batch names; every other byte comes from the base."""
    files = {p: git("show", f"{BASE}:{p}") for p in (SITES, ORGS, BASIS, SITE_EV, ORG_EV)}

    def cell(path, rid, column, old, new):
        lines = files[path].splitlines(keepends=True)
        col = fields(lines[0]).index(column)
        at = [i for i, x in enumerate(lines) if x.startswith(rid.encode() + b",")]
        require(len(at) == 1, f"{rid} is not one line")
        cells = fields(lines[at[0]])
        require(cells[col] == old, f"{rid} {column} is not what the batch expects")
        cells[col] = new
        out = io.StringIO()
        csv.writer(out, lineterminator="\n").writerow(cells)
        lines[at[0]] = out.getvalue().encode()
        files[path] = b"".join(lines)

    def append(path, rows):
        out = io.StringIO()
        csv.DictWriter(out, fields(files[path].splitlines()[0]), lineterminator="\n").writerows(rows)
        files[path] += out.getvalue().encode()

    sites = [e for e in evs if e["record_table"] == "sites"]
    for rid in dict.fromkeys(e["record_id"] for e in sites):
        cell(SITES, rid, "processes", "", ";".join(sorted(value(e) for e in sites if e["record_id"] == rid)))
    held = "Johns Manville (Milan); JOHNS MANVILLE; Johns Manville International, Inc; Johns-Manville Sales Corporation"
    cell(ORGS, "ORG-000911", "trade_names", held, f"{held}; {ALIAS}")
    append(SITE_EV, sites)
    append(ORG_EV, [e for e in evs if e["record_table"] == "organizations"])
    basis = records(files[BASIS])
    basis += [dict(zip(value_basis.COLS, ("sites", e["record_id"], "processes", value(e), "filing", e["evidence_id"], e["observed_date"]))) for e in sites]
    files[BASIS] = value_basis.render(sorted(basis, key=value_basis.KEY)).encode()
    return files


def data_problems(want, base, head, blobs):
    return [p for p in sorted(set(base) | set(head)) if p not in want and base.get(p) != head.get(p)] + [p for p in want if blobs[p] != want[p]]


def osha_problem(rows, evs, cited=OSHA):
    """The stored row is the cited one, and it says what the evidence row says."""
    if len(rows) != 1 or any(rows[0].get(k) != v for k, v in cited.items()):
        return "the stored OSHA row is not the cited row"
    ev, r = evs[0], rows[0]
    if value(ev) != "blow_molding" or not re.match(r"Blow ?mold", r["job_description"]):
        return TITLE
    if any(f in r for f in ("ein", "date_of_incident")) or any(k.startswith("NEW_NAR") for k in r):
        return "the stored row carries fields the batch does not need"
    return ""


def permit_problem(pages, evs):
    """The unit is described on page 20; the holder and address stand on page 5 of the final, unexpired permit."""
    flat = [" ".join(p.split()) for p in pages]
    if len(flat) < 20 or f"Operations, Property and/or Equipment Description: {UNIT}" not in flat[19]:
        return "page 20 does not describe the unit"
    if "to: Johns Manville-Milan Plant 49 Lockwood Rd Milan, OH 44846" not in flat[4]:
        return "page 5 does not name the holder and address"
    end = re.search(r"Expiration Date: (\d\d)/(\d\d)/(\d{4})", flat[4])
    if "Permit Number: P0139406" not in flat[4] or not end or f"{end[3]}-{end[1]}-{end[2]}" <= AS_OF.isoformat():
        return "the permit is not the cited one or has expired"
    words = {"rubber_calendering": ("Rubber", "calenders"), "rubber_extrusion": ("Rubber", "extruders")}
    if any(not all(w in e["claim_detail"] for w in words.get(value(e), ("?",))) for e in evs[1:3]):
        return "the unit does not name the value"
    return ""


def reading_problem(reads, evs):
    """Both readers accepted every value and name that goes in, and neither accepted two or more of the ten wrong items."""
    wrong = [r for r in reads if r["kind"] == "known wrong"]
    if (len(reads), len(wrong), len({r["item"] for r in reads})) != (19, 10, 19):
        return "reading count"
    if any(sum(r[who] != "REJECT" for r in wrong) >= 2 for who in ("openai", "google")):
        return "a reader accepted too many wrong items"
    hudson = ("Little Tikes — Hudson, 2180 Barlow Road, Hudson", "OSHA Case Detail 2024, establishment 1226736")
    milan = ("Johns Manville International, Inc. — Milan, 49 Lockwood Road, Milan",
             "Ohio EPA final permit P0139406, issued 2026-04-07, expires 2031-02-02")
    shown = {"SITE-000450": (*hudson, 'Job titles on four rows: "Blow mold tech Sr"; "Blow mold tech Jr"; "Blowmold finisher" (location "Blowmold 3")'),
             "SITE-000981": (*milan, f'Unit P002: "{UNIT}"'), "ORG-000911": (*milan, "")}
    for e in evs:
        start = f"{value(e)}:" if e["record_table"] == "sites" else '"Johns Manville-Milan Plant" is a name'
        hit = [r for r in reads if r["kind"] != "known wrong" and r["claim"].startswith(start)
               and (r["atlas_plant"], r["filing"], r["filing_words"]) == shown[e["record_id"]]]
        if len(hit) != 1 or (hit[0]["openai"], hit[0]["google"]) != ("ACCEPT", "ACCEPT"):
            return f"{e['evidence_id']} was not accepted by both readers"
    return ""


def gate_verdicts(evs):
    idx, base = gate.Index.load(), gate.Index.load(BASE)
    for e in evs:
        e["_at"] = SITE_EV if e["record_table"] == "sites" else ORG_EV
    out = {v["evidence_id"]: v for v in gate.judge_all(evs, idx, strict_as_of=AS_OF)}
    extra = gate.check_address_routes(list(out.values()), {e["evidence_id"]: e for e in evs}, idx, base, [], None, evs)
    return [out[e["evidence_id"]]["verdict"] for e in evs], extra


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--store", type=Path, required=True)
    p.add_argument("--osha-zip", type=Path)
    a = p.parse_args()
    evs = evidence()
    want, base, head = expected(evs), tree(BASE), tree("HEAD")
    blobs = {f: git("show", f"HEAD:{f}") for f in want}
    bad = data_problems(want, base, head, blobs)
    require(not bad, f"differs from the rebuild: {bad}")

    listed = dict(reversed(x.split("  ")) for x in (HERE / "INPUTS.sha256").read_text().splitlines())
    require(set(listed) == {PERMIT_PDF, OSHA_ROW, RECEIPT}, "INPUTS.sha256 does not list exactly the three inputs")
    raw = {f: (a.store / f).read_bytes() for f in listed}
    require(all(hashlib.sha256(raw[f]).hexdigest() == h for f, h in listed.items()), "a stored input changed")
    osha = records(raw[OSHA_ROW])
    receipt, = records(raw[RECEIPT])
    require(receipt["url"] == OSHA_URL, "the receipt names another file")
    pages = subprocess.run(["pdftotext", "-layout", "-", "-"], input=raw[PERMIT_PDF], check=True, capture_output=True).stdout.decode().split("\f")
    reads = list(csv.DictReader(open(HERE / "READS.csv", newline="", encoding="utf-8")))
    for problem in (osha_problem(osha, evs), permit_problem(pages, evs), reading_problem(reads, evs)):
        require(not problem, problem)
    verdicts, extra = gate_verdicts(evs)
    require(verdicts == ["PASS"] * 4 and not extra, f"merge check: {verdicts} {extra}")
    whole = "not checked"
    if a.osha_zip:
        require(hashlib.sha256(a.osha_zip.read_bytes()).hexdigest() == receipt["sha256"], "not the file in the receipt")
        with zipfile.ZipFile(a.osha_zip) as z, z.open(z.namelist()[0]) as f:
            found = [r for r in csv.DictReader(io.TextIOWrapper(f, "latin-1", newline="")) if r["id"] == osha[0]["id"]]
        require(len(found) == 1 and all(found[0][k] == v for k, v in osha[0].items()), "the row is not in OSHA's own file")
        whole = "replayed"

    # Planted errors: each one must be refused.
    tests = {f"{f} unchanged": data_problems(want, base, head, {**blobs, f: git("show", f"{BASE}:{f}")}) for f in want}
    tests["a neighbour row lost"] = data_problems(want, base, head, {**blobs, SITES: b"".join(blobs[SITES].splitlines(keepends=True)[:-1])})
    tests["another data file changed"] = data_problems(want, base, {**head, "data/people.csv": "0" * 40}, blobs)
    tests["a general job title"] = osha_problem([osha[0] | (general := dict(job_description="Assembler"))], evs, OSHA | general) == TITLE
    tests["another plant's row"] = osha_problem([osha[0] | dict(establishment_id="910101")], evs)
    swapped = [reworded(evs[0], "blow_molding", "rotational_molding"), *evs[1:]]
    tests["another value on the OSHA row"] = osha_problem(osha, swapped) == TITLE
    tests["the unit on another page"] = permit_problem([*pages[:19], "", *pages[19:]], evs)
    tests["an expired permit"] = permit_problem([x.replace("02/02/2031", "02/02/2026") for x in pages], evs)
    tests["another value on the permit"] = permit_problem(pages, [evs[0], reworded(evs[1], "rubber_calendering", "tire_manufacturing"), *evs[2:]])
    tests["one reader refused"] = reading_problem([r | dict(openai="REJECT") if r["claim"].startswith("blow_molding") else r for r in reads], evs)
    tests["a careless reader"] = reading_problem([r | dict(google="ACCEPT") if r["kind"] == "known wrong" else r for r in reads], evs)
    tests["readers saw another street"] = reading_problem([r | dict(atlas_plant=r["atlas_plant"].replace("2180", "2100")) for r in reads], evs)
    tests["readers saw no filing"] = reading_problem([r | dict(filing="", filing_words="") for r in reads], evs)
    moved = [reworded(reworded(e, "2180 Barlow Rd", "2100 Barlow Rd"), "49 Lockwood", "33 Lockwood") for e in evs]
    tests["other streets"] = "PASS" not in gate_verdicts(moved)[0]
    renamed = [reworded(evs[0], "little tikes", "MGA Entertainment")]
    tests["the parent's name"] = gate_verdicts(renamed)[0] != ["PASS"]
    missed = [n for n, r in tests.items() if not r]
    require(not missed, f"planted errors passed: {missed}")
    count = Counter(e["record_table"] for e in evs)
    print(f"PASS: {count['sites']} process values on 2 plants and {count['organizations']} filing name; {len(head)} data files compared, "
          f"{len(want)} changed as planned; OSHA original {whole}; {len(tests)} planted errors refused")


if __name__ == "__main__":
    main()
