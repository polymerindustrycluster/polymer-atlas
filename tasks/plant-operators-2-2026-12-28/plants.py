#!/usr/bin/env python3
"""Move three plants to the companies that run them (ATLAS-84).

  plants.py packet --store DIR                reads OSHA's files and writes packet.csv, every filing at the three plants' house numbers
  plants.py apply --store DIR [--data DIR]    moves the plants and writes BINDING_PROOF.csv and REMOVALS.csv; a second run changes nothing

DIR is the atlas store: INPUTS.sha256 gives each file's path in it. MOVES is the whole choice."""
import argparse, hashlib, re, sys, zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT / "tasks/plant-operators-2026-12-28"))
import moves as B  # noqa: E402  the first batch: rows_of and filings read OSHA's files strictly; edit, note
J = B.J

DAY, LABEL = "2026-12-28", "claude-code plant-operators-2-2026-12-28"
YEARS = ("2023", "2024", "2025")
MOVES = {  # plant: the company it leaves, the company that runs it, its new name, and what else is known
    "SITE-000962": ("ORG-000894", "ORG-004246", "INEOS Nitriles - Lima", ""),
    "SITE-002379": ("ORG-002399", "ORG-002669", "Highwood USA - Hazleton", "SIMONA moved this plant to Archbald, PA, by the end of 2014, and Highwood bought the vacant building in 2017. The site type and the industry code here still come from SIMONA's time."),
    "SITE-006324": ("ORG-005029", "ORG-000853", "FXI - Dubuque", "FXI and Innocor merged under the FXI name on 2020-02-25."),
}
LIMA, PAGE, COPY, COPIED = "SITE-000962", "https://www.ineos.com/sites/lima/", "20260607075308", "2026-06-07"
QUOTE = "INEOS BUSINESS INEOS Nitriles World's largest producer of acrylonitrile & acetonitrile General contact 1900 Fort Amanda Road Lima OH 45804 USA"
INEOS = "Makes olefins, polypropylene and HDPE, per its own website."  # EVD-005079; the old line described Lima
PACKET = "site_id,filing_year,record_id,file,member,row,company_name,establishment_name,street,city,state,zip,names_new_company".split(",")


def listed():
    """{file name: its path in the store}"""
    return {Path(p).name: p for _, p in (line.split("  ") for line in (HERE / "INPUTS.sha256").read_text().splitlines())}


def osha():
    return Path(listed()[J.FILES[0]]).parent


def packet(store, data):
    """Every OSHA Form 300A filing with a plant's house number, in its town or ZIP, for the three latest years. The new company must file once a year for the street. No filing in the town or ZIP may name the old
    company in either field, whatever street it gives: a street has too many spellings to test ("Ft." for "Fort")."""
    orgs, sites = J.shards(data, "organizations"), J.shards(data, "sites")
    folder = Path(store) / osha()
    member = {n: next(m for m in zipfile.ZipFile(folder / n).namelist() if m.endswith(".csv")) if n.endswith(".zip") else "" for n in J.FILES}
    words, squash = J.gate.filing_words, J.gate.squash
    names = lambda oid: {words(n) for n in J.gate.record_names(orgs[oid][1])}
    held = {sid: (sites[sid][1], names(old), names(new)) for sid, (old, new, *_) in MOVES.items()}
    out, line = [], {}
    for name, f in B.filings(folder):
        line[name] = line.get(name, 0) + 1
        town, zip5 = (squash(f["city"]), squash(f["state"])), f["zip_code"][:5]
        for sid, (s, old, new) in held.items():
            if not (zip5 == s["zip"] or town == (squash(s["city"]), squash(s["state"]))):
                continue
            if any(f" {' '.join(n)} " in f" {text} " for n in old for k in ("company_name", "establishment_name") for text in (" ".join(words(f[k])), squash(f[k]))):
                sys.exit(f"FAIL {sid}: filing {f['id']} names the company it would leave")
            if s["street_address"].split()[0] not in re.findall(r"\d+", f["street_address"]):
                continue
            out.append(dict(zip(PACKET, (sid, f["year_filing_for"], f["id"], name, member[name], str(line[name]), f["company_name"], f["establishment_name"], f["street_address"], f["city"], f["state"], f["zip_code"],
                                         "yes" if words(f["company_name"]) in new and J.same_street(s["street_address"], f["street_address"]) else "no"))))
    for sid, (_, new, *_) in MOVES.items():
        for year in YEARS:
            if [r["names_new_company"] for r in out if (r["site_id"], r["filing_year"]) == (sid, year)].count("yes") != 1:
                sys.exit(f"FAIL {sid}: not one filing for {year}, by {new}")
    return sorted(out, key=lambda r: (r["site_id"], r["filing_year"], r["names_new_company"] == "no", int(r["record_id"])))


def evidence(rows, tier, first):
    """Lima's `parent` row from INEOS's own page, then three `parent` rows for each other plant, one a filing."""
    out = [{"record_id": LIMA, "claim_detail": f"org_id {MOVES[LIMA][1]}; quote: {QUOTE}", "source_class": "own_site", "source_ref": PAGE, "observed_date": DAY,
            "notes": f"The live page read {DAY} and the archived copy of {COPIED} have the same words."}]
    out += [{"record_id": f["site_id"], "claim_detail": f"org_id {MOVES[f['site_id']][1]}; OSHA ITA Form 300A, filing year {f['filing_year']}; quote: company_name: {f['company_name']}; establishment_name: {f['establishment_name']}; "
                                                       f"address: {f['street']}, {f['city']}, {f['state']} {f['zip']}", "source_class": "government_filing",
             "source_ref": f"OSHA ITA Form 300A CY{f['filing_year']}; ITA record id {f['record_id']}; filing year {f['filing_year']}; {osha()}/{f['file']}!{f['member']}@{f['row']}", "observed_date": f"{f['filing_year']}-12-31",
             "notes": f"Read {DAY}."} for f in rows if f["names_new_company"] == "yes" and f["site_id"] != LIMA]
    return [{"evidence_id": f"EVD-{first + n:06d}", "record_table": "sites", "claim_type": "parent", "tier_effect": f"supports_{tier[r['record_id']]}", "created_by": LABEL, "address_role": ""} | r for n, r in enumerate(out)]


def proofs(added, raw):
    text = J.gate.capture_text(raw)
    if text.count(QUOTE) != 1:
        sys.exit(f"FAIL the page has the quote {text.count(QUOTE)} times")
    return [{"evidence_id": r["evidence_id"], "record_id": LIMA, "claim_sha256": J.gate.claim_sha256(r), "capture": f"https://web.archive.org/web/{COPY}id_/{PAGE}", "capture_date": COPIED, "capture_sha256": hashlib.sha256(raw).hexdigest(),
             "quote_offset": str(text.index(QUOTE)), "verdict": "VERIFIED", "reader_family": "google", "reader_date": DAY} for r in added if r["record_id"] == LIMA]


def apply(data, rows):
    """Returns the evidence rows and the registry links that moved; nothing on a second run."""
    data = Path(data)
    orgs, sites, links = J.shards(data, "organizations"), J.shards(data, "sites"), J.table(data / "registry_links.csv")
    if all(sites[s][1]["org_id"] == m[1] for s, m in MOVES.items()):
        return [], []
    for sid, (old, new, *_) in MOVES.items():
        if (sites[sid][1]["org_id"], sites[sid][1]["operating_status"], orgs[old][1]["status"], orgs[new][1]["status"]) != (old, "active", "active", "active") or [r for r in J.table(data / "site_capabilities.csv") if r["site_id"] == sid]:
            sys.exit(f"FAIL {sid}: the records are not as they were read")
    newest = {r["site_id"]: r for r in rows if r["names_new_company"] == "yes"}  # the packet is in the order of the years
    left = {old: sid for sid, (old, *_) in MOVES.items()}
    name = lambda oid: f"{oid} ({orgs[oid][1]['legal_name']})"
    others = {r["org_id"] for _, r in sites.values() if r["site_id"] not in MOVES}

    def moved(r):
        old, new, title, known = MOVES[r["site_id"]]
        f = newest[r["site_id"]]
        page = r["site_id"] == LIMA
        why = "whose own page for Lima prints this street under INEOS Nitriles. It also filed" if page else "which filed"
        return {"org_id": new, "site_name": title, "last_verified": DAY, "sources": f"{r['sources']}; {PAGE + '; ' if page else ''}OSHA ITA Form 300A CY{f['filing_year']} record {f['record_id']} ({f['establishment_name']})",
                "notes": B.note(r, f"Moved {DAY} from {name(old)} to {name(new)}, {why} with OSHA for this street for 2023, 2024 and 2025. No filing in this town in those years names the first company. {known}".strip())}

    def emptied(r):
        sid = left[r["org_id"]]
        plain = "" if r["org_id"] in others else " It was the only plant on this record, which is still to be settled."
        return ({"description_1line": INEOS} if r["org_id"] == "ORG-000894" else {}) | {"notes": B.note(r, f"Its plant {sid} in {sites[sid][1]['city']} moved to {name(MOVES[sid][1])} on {DAY}: another company runs it.{plain}")}

    for path in sorted({sites[s][0] for s in MOVES}):
        B.edit(path, "site_id", lambda r: moved(r) if r["site_id"] in MOVES else {})
    for path in sorted({orgs[o][0] for o in left}):
        B.edit(path, "org_id", lambda r: emptied(r) if r["org_id"] in left else {})
    B.edit(data / "registry_links.csv", "site_id", lambda r: {"org_id": MOVES[r["site_id"]][1]} if r["site_id"] in MOVES else {})
    top = max(int(r["evidence_id"][4:]) for p in data.glob("evidence_*.csv") for r in J.table(p))
    added = evidence(rows, {s: sites[s][1]["verification_tier"] for s in MOVES}, top + 1)
    for path in sorted({sites[s][0] for s in MOVES}):
        J.append_sorted(data / f"evidence_{path.name}", [r for r in added if sites[r["record_id"]][0] == path], "evidence_id")
    J.append_sorted(data / "archive_links.csv", [{"evidence_id": r["evidence_id"], "archive_ref": f"https://web.archive.org/web/{COPY}/{PAGE}", "captured_at": COPIED, "created_by": LABEL} for r in added if r["record_id"] == LIMA], "evidence_id")
    return added, [dict(table="registry_links", key="|".join((r["org_id"], r["registry"], r["registry_id"], r["site_id"])), reason=f"the plant moved to {MOVES[r['site_id']][1]}; the link is held there now") for r in links if r["site_id"] in MOVES]


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("step", choices=("packet", "apply"))
    ap.add_argument("--store", type=Path, required=True)
    ap.add_argument("--data", type=Path, default=ROOT / "data")
    a = ap.parse_args()
    if a.step == "packet":
        J.write(HERE / "packet.csv", PACKET, packet(a.store, a.data))
        return
    raw = (a.store / listed()["ineos-lima.html"]).read_bytes()
    proofs([], raw)  # the page must hold the quote before a table is written
    added, moved = apply(a.data, J.table(HERE / "packet.csv"))
    if added:
        J.write(HERE / "REMOVALS.csv", ["table", "key", "reason"], moved)
        J.write(HERE / "BINDING_PROOF.csv", list(J.gate.PROOF_COLS), proofs(added, raw))
    print(len({r["record_id"] for r in added}), "plants moved;", len(added), "evidence rows;", len(moved), "registry links")


if __name__ == "__main__":
    main()
