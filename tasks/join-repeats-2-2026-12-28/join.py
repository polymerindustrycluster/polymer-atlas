#!/usr/bin/env python3
"""Join three repeated company records to their company, and mark one as bought (ATLAS-84).

  join.py --store DIR [--data DIR]   reads the proofs again, writes packet.csv and REMOVALS.csv and changes the records; a second run changes nothing

DIR is the atlas store. INPUTS.sha256 holds each proof to its checksum. JOINS is the whole choice."""
import argparse, hashlib, re, subprocess, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT / "tasks/plant-operators-2026-12-28"))
import moves as B  # noqa: E402  rows_of reads an OSHA file strictly; edit, note
J = B.J

DAY, LABEL = "2026-12-28", "claude-code join-repeats-2-2026-12-28"
PAGES = "provenance/join-repeats-2-2026-12-28/"
OSHA = "raw/osha/2026-11-22-archive-snapshot/raw/ita/ITA_300A_Summary_Data_2025_partial.csv"
CERTIFICATE = "https://newpig.scene7.com/is/content/NewPig/pdfs/ISO%5F9001%5F25.pdf"
JOINS = {  # the repeat: (the company, merged or acquired, the date for status_date, the plant that moves, the proof's file, its address, its words, the note)
    "ORG-002191": ("ORG-002673", "merged", DAY, "SITE-002153", PAGES + "new-pig-iso9001.pdf", CERTIFICATE, "New Pig Corporation 649 Burns Ave, Altoona, Pennsylvania, 16601",
                   "New Pig Corporation's own certificate lists 649 Burns Ave in Altoona as one of its sites, with its main site in Tipton."),
    "ORG-002283": ("ORG-002673", "merged", DAY, "SITE-002253", PAGES + "new-pig-iso9001.pdf", CERTIFICATE, "NEW PIG CORPORATION 102 Pig Service Lane, Duncansville, Pennsylvania 16635",
                   "New Pig Corporation's own certificate lists 102 Pig Service Lane in Duncansville as one of its sites, with its main site in Tipton."),
    "ORG-002288": ("ORG-002221", "merged", DAY, "SITE-002259", OSHA, "OSHA ITA Form 300A CY2025 record 2919434", "company_name: Crayola LLC; establishment_name: Forks II; address: 4800 Kesslersville Road, Easton, PA",
                   "Crayola LLC files with OSHA for this plant. The filing spells the street Kesslersville."),
    "ORG-005029": ("ORG-000853", "acquired", "2020-02-25", "", PAGES + "fxi-innocor-merger.html", "https://www.fxi.com/news_1",
                   "February 25, 2020 – FXI today announced that it has successfully completed its previously announced merger with Innocor",
                   "FXI announced on 2020-02-25 that its merger with Innocor was complete. That is the date of the announcement; it does not give the day the merger closed."),
}
PACKET = "org_id,old_name,to_org_id,to_name,status,status_date,site_id,proof,proof_text".split(",")


def verified(text, store):
    """{path: its bytes}. `text` is INPUTS.sha256: one line for each proof in JOINS, a checksum, two spaces and the path. Only bytes that match are used."""
    want = sorted({j[4] for j in JOINS.values()})
    lines = [re.fullmatch(r"([0-9a-f]{64})  (\S+)", line) for line in text.splitlines()]
    if not all(lines) or [m[2] for m in lines] != want:
        sys.exit("FAIL INPUTS.sha256 does not name each proof once")
    out = {m[2]: (Path(store) / m[2]).read_bytes() for m in lines}
    for m in lines:
        if hashlib.sha256(out[m[2]]).hexdigest() != m[1]:
            sys.exit(f"FAIL {m[2]}: not the file that was read")
    return out


def words(path, raw):
    """A proof's text on one line, soft hyphens left out. For OSHA's file, one line for each filing: its record id and its fields."""
    if path == OSHA:
        return {f["id"]: f"company_name: {f['company_name']}; establishment_name: {f['establishment_name']}; address: {f['street_address']}, {f['city']}, {f['state']}" for f in B.rows_of(Path(OSHA).name, raw)}
    text = J.gate.capture_text(raw) if path.endswith(".html") else subprocess.run(["pdftotext", "-raw", "-", "-"], input=raw, capture_output=True, check=True).stdout.decode("utf-8")
    return " ".join(text.replace("\u00ad", "").split())


def packet(texts, data):
    orgs = J.shards(Path(data), "organizations")
    out = []
    for old, (new, status, day, site, path, ref, quote, _) in JOINS.items():
        text = texts[path].get(ref.split()[-1], "") if path == OSHA else texts[path]
        if quote not in text or path == OSHA and quote != text:
            sys.exit(f"FAIL {old}: the proof does not have the words")
        out.append(dict(zip(PACKET, (old, orgs[old][1]["legal_name"], new, orgs[new][1]["legal_name"], status, day, site, ref, quote))))
    return out


def apply(data, rows):
    """Returns the registry links that moved; None on a second run."""
    data = Path(data)
    orgs, sites = J.shards(data, "organizations"), J.shards(data, "sites")
    if all(orgs[r["org_id"]][1]["status"] == r["status"] for r in rows):
        return None
    gone, moved = {r["org_id"]: r for r in rows}, {r["site_id"]: r for r in rows if r["site_id"]}
    for r in rows:
        old, new = orgs[r["org_id"]][1], orgs[r["to_org_id"]][1]
        plants = [i for i, (_, s) in sites.items() if s["org_id"] == r["org_id"]]
        if (old["status"], new["status"], old["legal_name"], old["successor_org_id"], plants) != ("active", "active", r["old_name"], "", [r["site_id"]] if r["site_id"] else []):
            sys.exit(f"FAIL {r['org_id']}: the records are not as they were read")
    if [r for r in J.table(data / "site_capabilities.csv") if r["site_id"] in moved]:
        sys.exit("FAIL a plant that moves has a capability row")
    links = [r for r in J.table(data / "registry_links.csv") if r["site_id"] in moved]

    def org(o):
        if o["org_id"] in gone:
            r = gone[o["org_id"]]
            what = f"Repeat of {r['to_org_id']} ({r['to_name']}), joined {DAY}." if r["status"] == "merged" else f"Now part of {r['to_org_id']} ({r['to_name']}); settled {DAY}."
            return {"status": r["status"], "status_date": r["status_date"], "successor_org_id": r["to_org_id"], "last_verified": DAY, "sources": "; ".join(filter(None, (o["sources"], r["proof"]))),
                    "notes": B.note(o, f"{what} {JOINS[r['org_id']][7]} The row stays" + (f"; its plant {r['site_id']} moved." if r["site_id"] else "."))}
        mine = [r for r in rows if r["to_org_id"] == o["org_id"]]
        return {"notes": B.note(o, " ".join((f"Holds the plant of the repeat record {r['org_id']} ({r['old_name']})" if r["site_id"] else f"The {'repeat' if r['status'] == 'merged' else 'earlier company'} {r['org_id']} ({r['old_name']}) points here")
                                            + f" since {DAY}." for r in mine))} if mine else {}

    for path in sorted({orgs[i][0] for r in rows for i in (r["org_id"], r["to_org_id"])}):
        B.edit(path, "org_id", org)
    for path in sorted({sites[i][0] for i in moved}):
        B.edit(path, "site_id", lambda s: {} if s["site_id"] not in moved else {"org_id": moved[s["site_id"]]["to_org_id"], "last_verified": DAY, "sources": f"{s['sources']}; {moved[s['site_id']]['proof']}",
               "notes": B.note(s, f"Moved {DAY} from the repeat record {moved[s['site_id']]['org_id']} to {moved[s['site_id']]['to_org_id']} ({moved[s['site_id']]['to_name']}). {JOINS[moved[s['site_id']]['org_id']][7]}")})
    B.edit(data / "registry_links.csv", "site_id", lambda r: {"org_id": moved[r["site_id"]]["to_org_id"]} if r["site_id"] in moved else {})
    top = max(int(r["relationship_id"][4:]) for r in J.table(data / "relationships.csv"))
    J.append_sorted(data / "relationships.csv", [{
        "relationship_id": f"REL-{top + n:06d}", "from_org_id": r["org_id"], "relationship_type": "merged_into" if r["status"] == "merged" else "successor_of", "to_org_id": r["to_org_id"],
        "effective_from": "", "effective_to": "",
        "basis": f"Generated from {r['org_id']}.successor_org_id with status={r['status']}." + (" Two records of one company were joined; this is not a merger of two companies, so effective_from is empty." if r["status"] == "merged"
                                                                                                           else " The proof dates the announcement, not the closing, so effective_from is empty."),
        "source_ref": f"organizations.csv: {r['org_id']}.successor_org_id + status", "created_by": LABEL, "notes": ""} for n, r in enumerate(rows, 1)], "relationship_id")
    return [dict(table="registry_links", key="|".join((r["org_id"], r["registry"], r["registry_id"], r["site_id"])), reason=f"the plant moved to {moved[r['site_id']]['to_org_id']}; the link is held there now") for r in links]


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--store", type=Path, required=True)
    ap.add_argument("--data", type=Path, default=ROOT / "data")
    a = ap.parse_args()
    texts = {p: words(p, raw) for p, raw in verified((HERE / "INPUTS.sha256").read_text(), a.store).items()}
    rows = packet(texts, a.data)
    moved = apply(a.data, rows)
    if moved is not None:
        J.write(HERE / "packet.csv", PACKET, rows)
        J.write(HERE / "REMOVALS.csv", ["table", "key", "reason"], moved)
    print("nothing to change" if moved is None else f"{len(rows)} records joined; {len(moved)} registry links moved")


if __name__ == "__main__":
    main()
