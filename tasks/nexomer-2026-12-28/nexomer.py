#!/usr/bin/env python3
"""Hold NEXOMER once, under its own name (ATLAS-84). The Atlas had it as Goodyear Chemical and again as G-3 Chickadee, each with the same three plants.

  nexomer.py --store DIR [--data DIR]   reads the proofs again and changes the records; a second run changes nothing

DIR is the atlas store. INPUTS.sha256 holds each proof to its checksum."""
import argparse, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path[:0] = [str(ROOT / "scripts"), str(ROOT / "tasks/plant-operators-2026-12-28")]
import batch_check as C  # noqa: E402
import moves as B  # noqa: E402  rows_of reads an OSHA file strictly; edit, note
J = B.J

DAY, LABEL = "2026-12-28", "claude-code nexomer-2026-12-28"
KEPT, REPEAT, NAME = "ORG-003746", "ORG-003545", "G-3 Chickadee Purchaser, LLC"
FOLDER, SITE = "provenance/nexomer-2026-12-28/", "https://www.nexomer.com/"
OSHA = "raw/osha/2026-11-22-archive-snapshot/raw/ita/ITA_300A_Summary_Data_2025_partial.csv"
PROOFS = [  # the file, its address or filing, its words, what they show
    (FOLDER + "nexomer-locations.html", SITE + "locations", "NEXOMER R&D Facility NEXOMER Beaumont Plant NEXOMER Houston Plant", "it runs one research center and two plants"),
    (FOLDER + "nexomer-newsroom.html", SITE + "newsroom", "polymer chemicals business (\"Goodyear Chemical\" or the \"Business\")", "the business that Gemspring bought was Goodyear Chemical"),
    (FOLDER + "nexomer-rebrand.html", SITE + "press-releases/g-3-chickadee-rebrands-as-nexomer-engineered-materials",
     "G-3 Chickadee, the polymer chemicals business acquired from The Goodyear Tire & Rubber Company by an affiliate of Gemspring Capital, today announced its rebranding as NEXOMER Engineered Materials", "G-3 Chickadee is that business, and NEXOMER is its new name"),
    (FOLDER + "nexomer-rebrand.html", SITE + "press-releases/g-3-chickadee-rebrands-as-nexomer-engineered-materials",
     "NEXOMER operates manufacturing facilities in Houston and Beaumont, Texas, and a research and development center in Akron, Ohio.", "the towns of the three"),
    (OSHA, "OSHA ITA Form 300A CY2025 record 3142856", "company_name: G-3 Chickadee Purchaser, LLC; establishment_name: Archwood; address: 1484 E. Archwood Ave., Akron, OH 44306", "G-3 Chickadee files for the research center that we hold under Goodyear Chemical"),
    (OSHA, "OSHA ITA Form 300A CY2025 record 3146779", "company_name: G-3 Chickadee Purchaser, LLC; establishment_name: G-3 Chickadee Purchaser, LLC; address: 2000 Goodyear Drive, Houston, TX 77017", "and for the Houston plant"),
    (OSHA, "OSHA ITA Form 300A CY2025 record 3244741", "company_name: G-3 Chickadee Purchaser, LLC; establishment_name: Beaumont Chemical; address: 11357 IH10 at Smith Rd, Beaumont, TX 77705", "and for the Beaumont plant"),
]
INPUTS = sorted({p[0] for p in PROOFS})
PLANTS = {  # the plant that stays: (its repeat, where we hold it, its name on the company's page, its filing). The repeats have a town and no street.
    "SITE-002861": ("SITE-003983", ("1485 E Archwood Ave", "Akron", "OH", "44306"), "NEXOMER R&D Facility", "3142856"),
    "SITE-002868": ("SITE-003981", ("2000 Goodyear Dr", "Houston", "TX", "77017"), "NEXOMER Houston Plant", "3146779"),
    "SITE-002870": ("SITE-003982", ("11241 Interstate Hwy 10", "Beaumont", "TX", "77705"), "NEXOMER Beaumont Plant", "3244741"),
}
REPEATS = {again: stays for stays, (again, *_) in PLANTS.items()}
WHY = ("G-3 Chickadee is the business that Gemspring Capital's affiliate bought from Goodyear on 2025-10-31, then called Goodyear Chemical. "
       "On 2026-12-14 it announced its new name, NEXOMER Engineered Materials; the legal name in its OSHA filings for the three places (CY2025 records 3142856, 3146779 and 3244741) is G-3 Chickadee Purchaser, LLC.")


def texts(proofs):
    """{path: its words}. OSHA's file gives {record id: the filing's fields}."""
    return {p: {f["id"]: f"company_name: {f['company_name']}; establishment_name: {f['establishment_name']}; address: {f['street_address']}, {f['city']}, {f['state']} {f['zip_code']}" for f in B.rows_of(Path(p).name, raw)}
            if p == OSHA else J.gate.capture_text(raw).translate({0x201C: '"', 0x201D: '"', 0x2019: "'"}) for p, raw in proofs.items()}


def proven(read):
    for path, at, words, _ in PROOFS:
        if words != read[path].get(at.split()[-1]) if path == OSHA else words not in read[path]:
            sys.exit(f"FAIL {at}: does not have the words: {words[:60]}")


def apply(data):
    """True when the records changed, False on a second run."""
    data = Path(data)
    orgs, sites = J.shards(data, "organizations"), J.shards(data, "sites")
    kept, again = orgs[KEPT][1], orgs[REPEAT][1]
    if again["status"] == "merged":
        return False
    held = {o: {i for i, (_, s) in sites.items() if s["org_id"] == o and s["operating_status"] == "active"} for o in (KEPT, REPEAT)}
    place = {i: tuple(sites[i][1][k] for k in ("street_address", "city", "state", "zip")) for i in held[KEPT] | held[REPEAT]}
    if ((kept["legal_name"], again["legal_name"], kept["status"], again["status"]) != ("Goodyear Chemical", NAME, "active", "active") or held != {KEPT: set(PLANTS), REPEAT: set(REPEATS)}
            or any((place[stays], place[again_]) != (at, ("", *at[1:3], "")) for stays, (again_, at, *_) in PLANTS.items())):
        sys.exit("FAIL the records are not as they were read")
    links = ("registry_links.csv", "site_capabilities.csv")
    if any({r["org_id"], r["site_id"]} & ({REPEAT} | set(REPEATS)) for n in links for r in J.table(data / n)):
        sys.exit("FAIL the repeat holds a registry link or a capability row")
    pages = "; ".join(dict.fromkeys(p[1] for p in PROOFS))

    def org(o):
        if o["org_id"] == KEPT:
            return {"legal_name": NAME, "trade_names": "NEXOMER Engineered Materials;NEXOMER;G-3 Chickadee;Goodyear Chemical", "entity_type": again["entity_type"], "last_verified": DAY, "sources": f"{o['sources']}; {pages}",
                    "notes": B.note(o, f"Renamed {DAY} from Goodyear Chemical. {WHY} Its repeat {REPEAT} was joined to this record the same day. No page read names its head office, so Akron stays as it was.")}
        if o["org_id"] == REPEAT:
            return {"status": "merged", "status_date": DAY, "successor_org_id": KEPT, "last_verified": DAY, "sources": f"{o['sources']}; {pages}",
                    "notes": B.note(o, f"Repeat of {KEPT}, joined {DAY}: that record held the same company as Goodyear Chemical. {WHY} The row stays, and so do its three plants, each retired as a repeat.")}
        return {}

    def site(s):
        i = s["site_id"]
        if i in PLANTS:
            return {"site_name": PLANTS[i][2], "last_verified": DAY, "sources": f"{s['sources']}; {PROOFS[0][1]}",
                    "notes": B.note(s, f"{DAY}: named {PLANTS[i][2]}, as the company's page does; before, {s['site_name']}. Absorbs duplicate site {PLANTS[i][0]}, the same plant under the company's other record {REPEAT}; the folded row stays as a tombstone.")}
        if i in REPEATS:
            return {"operating_status": "closed", "last_verified": DAY, "sources": f"{s['sources']}; {PROOFS[0][1]}",
                    "notes": B.note(s, f"{DAY}: RETIRED (nexomer-2026-12-28): duplicate of {REPEATS[i]} - same establishment ({s['city']}, {s['state']}; the company's page lists one there, and it files with OSHA for one there, CY2025 record {PLANTS[REPEATS[i]][3]}); closed as a merged-duplicate tombstone "
                                       f"(pass-16 Tredegar precedent); the plant itself runs and is held once, as {REPEATS[i]}. {DAY} is the day this row was retired, not a plant closing. Row never deleted.")}
        return {}

    for path in sorted({orgs[i][0] for i in (KEPT, REPEAT)}):
        B.edit(path, "org_id", org)
    for path in sorted({sites[i][0] for i in (*PLANTS, *REPEATS)}):
        B.edit(path, "site_id", site)
    top = max(int(r["relationship_id"][4:]) for r in J.table(data / "relationships.csv"))
    J.append_sorted(data / "relationships.csv", [{
        "relationship_id": f"REL-{top + 1:06d}", "from_org_id": REPEAT, "relationship_type": "merged_into", "to_org_id": KEPT, "effective_from": "", "effective_to": "",
        "basis": f"Generated from {REPEAT}.successor_org_id with status=merged. Two records of one company were joined; this is not a merger of two companies, so effective_from is empty. Applied by nexomer-{DAY}.",
        "source_ref": f"organizations.csv: {REPEAT}.successor_org_id + status", "created_by": LABEL, "notes": ""}], "relationship_id")
    return True


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--store", type=Path, required=True)
    ap.add_argument("--data", type=Path, default=ROOT / "data")
    a = ap.parse_args()
    proven(texts(C.inputs((HERE / "INPUTS.sha256").read_bytes().decode(), INPUTS, a.store)))
    print("joined, renamed and three repeats retired" if apply(a.data) else "nothing to change")


if __name__ == "__main__":
    main()
