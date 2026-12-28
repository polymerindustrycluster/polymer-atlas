#!/usr/bin/env python3
"""Join three repeated company records, each with the plant that both records held (ATLAS-84).

  join.py --store DIR [--data DIR]   reads the proofs again, writes REMOVALS.csv and changes the records; a second run changes nothing

DIR is the atlas store. INPUTS.sha256 holds each proof to its checksum. JOINS is the whole choice."""
import argparse, subprocess, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path[:0] = [str(ROOT / "scripts"), str(ROOT / "tasks/plant-operators-2026-12-28")]
import batch_check as C  # noqa: E402
import moves as B  # noqa: E402  rows_of reads an OSHA file strictly; edit, note
J = B.J

DAY, BATCH = "2026-12-28", "join-repeats-3-2026-12-28"
PAGES, ITA = f"provenance/{BATCH}/", "raw/osha/2026-11-22-archive-snapshot/raw/ita/ITA_300A_Summary_Data_2025_partial.csv"
FILING = "OSHA ITA Form 300A CY2025 record "
JOINS = {
    # the repeat: (its company, merged or acquired, the date for status_date, its plant, the same plant at the company, how each row gives the place (street, town, state), the proofs (file, address, words), the note)
    "ORG-002571": ("ORG-002616", "merged", DAY, "SITE-002559", "SITE-002605", ("416 School Lane", "Norristown", "PA"), ("435 School Ln.", "Plymouth Meeting", "PA"), [
        (PAGES + "optinova-factsheet.pdf", "https://files.dep.state.pa.us/water/wastewater%20management/edmrportalfiles/permits/PA0050016_FACT_SHEET_20250429_DRAFT_V2.pdf",
         "Applicant Name Optinova Valley Forge Inc. Facility Name Optinova Plymouth Meeting Facility Applicant Address 435 School Lane Facility Address 435 School Lane"),
        (PAGES + "optinova-factsheet.pdf", "https://files.dep.state.pa.us/water/wastewater%20management/edmrportalfiles/permits/PA0050016_FACT_SHEET_20250429_DRAFT_V2.pdf", "NPDES Permit No. PA0050016 Optinova Plymouth Meeting")],
        "Pennsylvania's fact sheet for water permit PA0050016 names Optinova Valley Forge Inc. as the applicant and Optinova Plymouth Meeting Facility as its plant, both at 435 School Lane, Plymouth Meeting. "
        "EPA holds the same permit number under 416 School Lane, Norristown, the street on this plant's second row."),
    "ORG-002457": ("ORG-002462", "acquired", "2015-12-08", "SITE-002441", "SITE-002446", ("149 Devereaux Dr.", "Latrobe", "PA"), ("149 Devereux Dr.", "Latrobe", "PA"), [
        (ITA, FILING + "3025390", "company_name: Technimark; establishment_name: Classic Industries; address: 149 Devereux Drive, Latrobe, PA 15650"),
        (PAGES + "biospace-ci.html", "https://www.biospace.com/b-technimark-b-acquires-leading-medical-component-manufacturer-b-ci-medical-technologies-b", "Ci Medical was founded in 1971 as Classic Industries, Inc."),
        (PAGES + "technimark-ci.html", "https://www.technimark.com/technimark-acquires-ci-medical-technologies/", "Technimark acquires Ci Medical Technologies 8 December, 2015")],
        "Classic Industries became Ci Medical Technologies, which Technimark bought in 2015. Technimark files with OSHA for the plant at 149 Devereux Drive under the name Classic Industries. "
        "2015-12-08 is the date on Technimark's own news page; it does not give the day the sale closed."),
    "ORG-002063": ("ORG-000717", "acquired", "2016-09-12", "SITE-002062", "SITE-000775", ("980 Deneen Ave", "Monroe", "OH"), ("980 Deneen Ave.", "Monroe", "OH"), [
        (PAGES + "klw-bway-prnewswire.html", "https://www.prnewswire.com/news-releases/bway-acquires-klw-plastics-300326364.html",
         "ATLANTA , Sept. 12, 2016 /PRNewswire/ -- BWAY Corporation, a Stone Canyon Industries, LLC company and leading North American manufacturer of rigid metal and plastic containers, announced today that it acquired KLW Plastics from KODA Enterprises Group"),
        (PAGES + "klw-bway-prnewswire.html", "https://www.prnewswire.com/news-releases/bway-acquires-klw-plastics-300326364.html", "KLW Plastics is headquartered in Monroe, Ohio"),
        (ITA, FILING + "3116144", "company_name: Mauser Packaging Solutions; establishment_name: BWAY Corporation-Monroe; address: 980 Deneen Ave., Monroe, OH 45050")],
        "BWAY announced on 2016-09-12 that it had bought KLW Plastics of Monroe; the page does not give the day the sale closed. BWAY became part of Mauser Packaging Solutions in 2018, "
        "and Mauser files with OSHA for 980 Deneen Ave. as BWAY Corporation-Monroe. This settles the doubt in the note of 2026-10-29, which held that Mauser had no plant in Monroe."),
}
VIA = {"ORG-002063": "ORG-006250"}  # who bought it, where that is not the company that runs the plant now: the record points to the buyer, and the buyer's own record points on
ALSO = {"ORG-002457": "Ci Medical Technologies"}  # a later name, kept as a trade name so that a search finds it
INPUTS = sorted({p[0] for j in JOINS.values() for p in j[7]})


def texts(proofs):
    """{path: its words on one line}. OSHA's file gives {record id: the filing's fields}."""
    out = {}
    for path, raw in proofs.items():
        if path == ITA:
            out[path] = {f["id"]: f"company_name: {f['company_name']}; establishment_name: {f['establishment_name']}; address: {f['street_address']}, {f['city']}, {f['state']} {f['zip_code']}" for f in B.rows_of(Path(path).name, raw)}
        else:
            text = J.gate.capture_text(raw) if path.endswith(".html") else subprocess.run(["pdftotext", "-layout", "-", "-"], input=raw, capture_output=True, check=True).stdout.decode("utf-8")
            out[path] = " ".join(text.split())
    return out


def proven(read):
    for old, join in JOINS.items():
        for path, at, words in join[7]:
            if words != read[path].get(at.split()[-1]) if path == ITA else words not in read[path]:
                sys.exit(f"FAIL {old}: {at}: does not have the words: {words[:60]}")


def place(s):
    """The street is in its own column, or in the note as "Street: ..."."""
    street = s["street_address"]
    if not street and (tail := s["notes"].partition("Street: ")[2] or s["notes"].partition("Street (per Grok): ")[2]):
        street = tail.split(",")[0].split(" (")[0].rstrip(".")
    return street, s["city"], s["state"]


def apply(data):
    """The registry links that moved, as rows of REMOVALS.csv; None on a second run."""
    data = Path(data)
    orgs, sites = J.shards(data, "organizations"), J.shards(data, "sites")
    if all(orgs[o][1]["status"] == j[1] for o, j in JOINS.items()):
        return None
    for old, (new, _, _, again, stays, at, held, _, _) in JOINS.items():
        a, b = orgs[old][1], orgs[new][1]
        plants = [i for i, (_, s) in sites.items() if s["org_id"] == old]
        if (a["status"], b["status"], a["successor_org_id"], plants, sites[stays][1]["org_id"]) != ("active", "active", "", [again], new) or (place(sites[again][1]), place(sites[stays][1])) != (at, held) \
                or {sites[i][1]["operating_status"] for i in (again, stays)} != {"active"}:
            sys.exit(f"FAIL {old}: the records are not as they were read")
        if old in VIA and [orgs[VIA[old]][1][k] for k in ("status", "successor_org_id")] != ["merged", new]:
            sys.exit(f"FAIL {old}: its buyer's record does not point to {new}")
    twin = {j[3]: (o, *j) for o, j in JOINS.items()}
    if any(r["site_id"] in twin for r in J.table(data / "site_capabilities.csv")):
        sys.exit("FAIL a repeat holds a capability row")
    links = [r for r in J.table(data / "registry_links.csv") if r["site_id"] in twin]
    refs = lambda j: "; ".join(dict.fromkeys(p[1] for p in j[7]))

    def org(o):
        if j := JOINS.get(o["org_id"]):
            buyer = VIA.get(o["org_id"], j[0])
            what = f"Repeat of {j[0]} ({orgs[j[0]][1]['legal_name']}), joined {DAY}." if j[1] == "merged" else \
                f"Bought by {buyer} ({orgs[buyer][1]['legal_name']})" + (f", now part of {j[0]} ({orgs[j[0]][1]['legal_name']})" if buyer != j[0] else "") + f"; settled {DAY}."
            return {"status": j[1], "status_date": j[2], "successor_org_id": buyer, "trade_names": "; ".join(filter(None, (o["trade_names"], ALSO.get(o["org_id"])))), "last_verified": DAY, "sources": f"{o['sources']}; {refs(j)}",
                    "notes": B.note(o, f"{what} {j[8]} The row stays, and so does its plant {j[3]}, retired as a repeat of {j[4]}.")}
        mine = [old for old, j in JOINS.items() if j[0] == o["org_id"]]
        return {"notes": B.note(o, " ".join(f"The {'repeat' if JOINS[i][1] == 'merged' else 'earlier company'} {i} ({orgs[i][1]['legal_name']}) points here{f' through {VIA[i]}' if i in VIA else ''} since {DAY}." for i in mine))} if mine else {}

    def site(s):
        if s["site_id"] in twin:
            old, new, _, _, _, stays, _, _, _, why = twin[s["site_id"]]
            return {"operating_status": "closed", "last_verified": DAY, "sources": f"{s['sources']}; {refs(JOINS[old])}",
                    "notes": B.note(s, f"{DAY}: RETIRED ({BATCH}): duplicate of {stays} - same establishment. {why} Closed as a merged-duplicate tombstone (pass-16 Tredegar precedent); the plant itself runs and is held once, as {stays}. "
                                       f"{DAY} is the day this row was retired, not a plant closing. Row never deleted.")}
        for old, j in JOINS.items():
            if s["site_id"] == j[4]:
                return {"last_verified": DAY, "sources": f"{s['sources']}; {refs(j)}", "notes": B.note(s, f"{DAY}: absorbs duplicate site {j[3]}, the same plant under {old} ({orgs[old][1]['legal_name']}). {j[8]} The folded row stays as a tombstone.")}
        return {}

    for path in sorted({orgs[i][0] for o, j in JOINS.items() for i in (o, j[0])}):
        B.edit(path, "org_id", org)
    for path in sorted({sites[i][0] for j in JOINS.values() for i in j[3:5]}):
        B.edit(path, "site_id", site)
    B.edit(data / "registry_links.csv", "site_id", lambda r: {"org_id": twin[r["site_id"]][1], "site_id": twin[r["site_id"]][5]} if r["site_id"] in twin else {})
    top = max(int(r["relationship_id"][4:]) for r in J.table(data / "relationships.csv"))
    J.append_sorted(data / "relationships.csv", [{
        "relationship_id": f"REL-{top + n:06d}", "from_org_id": o, "relationship_type": "merged_into" if j[1] == "merged" else "successor_of", "to_org_id": VIA.get(o, j[0]), "effective_from": "", "effective_to": "",
        "basis": f"Generated from {o}.successor_org_id with status={j[1]}. " + ("Two records of one company were joined; this is not a merger of two companies" if j[1] == "merged" else "The proof dates the announcement, not the closing")
                 + f", so effective_from is empty. Applied by {BATCH}.",
        "source_ref": f"organizations.csv: {o}.successor_org_id + status", "created_by": f"claude-code {BATCH}", "notes": ""} for n, (o, j) in enumerate(JOINS.items(), 1)], "relationship_id")
    return [dict(table="registry_links", key="|".join((r["org_id"], r["registry"], r["registry_id"], r["site_id"])),
                 reason=f"{r['site_id']} is a repeat of {twin[r['site_id']][5]}; the number is held there now") for r in links]


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--store", type=Path, required=True)
    ap.add_argument("--data", type=Path, default=ROOT / "data")
    a = ap.parse_args()
    proven(texts(C.inputs((HERE / "INPUTS.sha256").read_bytes().decode(), INPUTS, a.store)))
    moved = apply(a.data)
    if moved is not None:
        J.write(HERE / "REMOVALS.csv", ["table", "key", "reason"], moved)
    print("nothing to change" if moved is None else f"{len(JOINS)} records joined, their plants retired as repeats, {len(moved)} registry links moved")


if __name__ == "__main__":
    main()
