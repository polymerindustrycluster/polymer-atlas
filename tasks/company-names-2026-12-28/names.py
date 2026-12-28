#!/usr/bin/env python3
"""Give nine companies their own name in place of one plant's label (ATLAS-84).

  names.py --store DIR [--data DIR]   writes packet.csv and changes the records

DIR is the atlas store: INPUTS.sha256 gives the OSHA file's path in it. NAMES is the whole choice."""
import argparse, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT / "tasks/plant-operators-2026-12-28"))
import moves as B  # noqa: E402  rows_of reads an OSHA file strictly; edit, note
J = B.J

DAY = "2026-12-28"
NAMES = {  # company: (its label now, its name, what shows it: an evidence row that the Atlas holds, or an OSHA filing of 2025 at one of its plants)
    "ORG-002330": ("Dsm Biomedical Inc. - Sierra Drive", "DSM Biomedical, Inc.", "EVD-424334"),
    "ORG-002342": ("Precise Plastics Inc-Uvlight", "Precise Plastics, Inc.", "EVD-425260"),
    "ORG-002345": ("Novares Us, LLC - Felton Plant", "Novares US LLC", "EVD-425362"),
    "ORG-002607": ("Marvel Marking Products Inc. Garage", "Marvel Marking Products LLC", "EVD-422145"),
    "ORG-002619": ("Ultra Poly Corp. - Portland", "Ultra-Poly Corporation", "EVD-008478"),
    "ORG-002629": ("Brentwood Industries Spg 621", "Brentwood Industries, Inc.", "2898255"),
    "ORG-002709": ("Finzer Roller Inc. Willow Street", "Finzer Roller, Inc.", "2954821"),
    "ORG-006180": ("American Sealants Inc.- Nevada Plant", "American Sealants, Inc.", "2900996"),
    "ORG-006218": ("Spilltech Environmental Of Cumberland", "SpillTech Environmental, Inc.", "3235912"),
}
PACKET = "org_id,old_name,new_name,proof,proof_at,proof_text".split(",")


def packet(store, data):
    """One row for each name: the proof, the plant or company it is about, and its words. The words must hold the new name."""
    sites, held = J.shards(data, "sites"), {r["evidence_id"]: r for f in Path(data).glob("evidence_*.csv") for r in J.table(f)}
    path = (HERE / "INPUTS.sha256").read_text().split()[1]
    filed = {f["id"]: f for f in B.rows_of(Path(path).name, (Path(store) / path).read_bytes())}
    out = []
    for oid, (old, new, proof) in NAMES.items():
        if proof.startswith("EVD-"):
            r = held[proof]
            at, text = r["record_id"], r["claim_detail"].split("quote: ")[-1]
        else:
            f = filed[proof]
            at = next((i for i, (_, s) in sites.items() if s["org_id"] == oid and J.gate.squash(s["city"]) == J.gate.squash(f["city"]) and s["state"] == f["state"] and J.same_street(s["street_address"], f["street_address"])), "")
            text = f"company_name: {f['company_name']}; establishment_name: {f['establishment_name']}; address: {f['street_address']}, {f['city']}, {f['state']}"
        if at != oid and (at not in sites or sites[at][1]["org_id"] != oid):
            sys.exit(f"FAIL {oid}: {proof} is not about this company or a plant of it")
        if f" {' '.join(J.gate.filing_words(new))} " not in f" {J.gate.squash(text)} ":
            sys.exit(f"FAIL {oid}: {proof} does not give the name {new}")
        out.append(dict(zip(PACKET, (oid, old, new, proof, at, text))))
    return out


def apply(data, rows):
    """The name, the old label among the other names, the source and a note. Returns how many records changed."""
    orgs = J.shards(Path(data), "organizations")
    want = {r["org_id"]: r for r in rows}
    if all(orgs[i][1]["legal_name"] == r["new_name"] for i, r in want.items()):
        return 0
    for i, r in want.items():
        o = orgs[i][1]
        if (o["legal_name"], o["status"]) != (r["old_name"], "active"):
            sys.exit(f"FAIL {i}: the record is not as it was read")
        same = [k for k, (_, x) in orgs.items() if k != i and x["status"] == "active" and J.gate.filing_words(r["new_name"]) in map(J.gate.filing_words, J.gate.record_names(x)) and x["hq_state"] == o["hq_state"]]
        if same:
            sys.exit(f"FAIL {i}: {same} holds the name already, so it may be a repeat")

    def named(o):
        r = want[o["org_id"]]
        osha = not r["proof"].startswith("EVD-")
        return {"legal_name": r["new_name"], "trade_names": "; ".join(filter(None, (o["trade_names"], r["old_name"]))), "last_verified": DAY,
                "notes": B.note(o, f"Named {r['new_name']} on {DAY}. The old name, {r['old_name']}, was the label of one plant. Source: {'OSHA ITA Form 300A CY2025 record ' + r['proof'] + ', the plant ' + r['proof_at'] if osha else 'evidence row ' + r['proof']}.")} | (
                {"sources": "; ".join(filter(None, (o["sources"], f"OSHA ITA Form 300A CY2025 record {r['proof']}")))} if osha else {})

    for path in sorted({orgs[i][0] for i in want}):
        B.edit(path, "org_id", lambda o: named(o) if o["org_id"] in want else {})
    return len(want)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--store", type=Path, required=True)
    ap.add_argument("--data", type=Path, default=ROOT / "data")
    a = ap.parse_args()
    rows = packet(a.store, a.data)
    J.write(HERE / "packet.csv", PACKET, rows)
    print(apply(a.data, rows), "companies named")


if __name__ == "__main__":
    main()
