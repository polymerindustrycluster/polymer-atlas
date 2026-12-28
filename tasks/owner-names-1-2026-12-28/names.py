#!/usr/bin/env python3
"""Name the owner of fifteen Ohio companies whose own website names one that the Atlas does not hold.

  names.py --pages DIR [--data DIR]

DIR holds the fifteen saved pages named in INPUTS.sha256. The owner-links batches read the pages and write the tables; PAGES below is the whole choice."""
import argparse, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT / "tasks/owner-links-2-2026-12-28"))
import links as L  # noqa: E402
M = L.M

L.LABEL = "claude-code owner-names-1-2026-12-28"
M.LISTS, M.LINKS = {}, {}  # no SEC list in this batch
L.PAGES = {  # company: (its owner's name, its own page, the Internet Archive's copy, the sentence)
    "ORG-000431": ("Masco Corporation", "https://mercury-plastics.com/about-us/", "20261121223037", "In 2017, Mercury Plastics became part of Masco Corporation"),
    "ORG-000473": ("CRH plc", "https://oldcastleinfrastructure.com/about/", "20261004090746", "Our parent company, CRH, is a fortune 500 organization"),
    "ORG-000556": ("AESSE Investments, Ltd.", "https://www.sacoaei.com/about-us/", "20260817082525", "SACO AEI Polymers is part of a global conglomerate of companies owned by AESSE Investments, Ltd."),
    "ORG-000683": ("Arkema S.A.", "https://www.bostik.com/global/en/about-bostik/", "20260509193855", "As part of Arkema, a global leader in specialty materials, Bostik"),
    "ORG-000698": ("BASF SE", "https://www.basf.com/us/en/who-we-are", "20261119040847", "BASF Corporation, headquartered in Florham Park, New Jersey, is the North American affiliate of BASF SE"),
    "ORG-000907": ("Illinois Tool Works Inc.", "https://www.evercoat.com/company/", "20260721162304", "Evercoat, part of Illinois Tool Works Inc. (ITW)"),
    "ORG-000979": ("Nihon Plast Co., Ltd.", "https://www.neaton.com/about", "20261121163613", "is a Tier 1 automotive supplier and a wholly owned subsidiary of Nihon Plast Co., Ltd."),
    "ORG-000983": ("Flexible Packaging Partners", "https://newtechplastics.com/about-us/", "20261120024103", "the company was acquired by Flexible Packaging Partners (FPP) in February 2025"),
    "ORG-001108": ("Sekisui Kasei Co., Ltd.", "https://www.sekisuikaseiusa.com/about-us/", "20260610150348", "Sekisui Kasei U.S.A. Inc., a subsidiary of Sekisui Kasei Co., Ltd."),
    "ORG-001115": ("Silgan Holdings Inc.", "https://www.silganplastics.com/our-company/who-we-are/", "20261210083455", "Silgan Plastics is part of the Silgan Holdings family of companies."),
    "ORG-001193": ("Audia Group", "https://washingtonpenn.com/pages/about", "20261122032802", "Washington Penn is part of the Audia group of companies."),
    "ORG-001532": ("Heraeus Group", "https://www.norwoodmedical.com/about/", "20260814071602", "In 2021, Norwood Medical was acquired by the Heraeus Group"),
    "ORG-001893": ("Grupo Verzatec", "https://www.seagateplastics.com/", "20260421071151", "now operating as part of Grupo Verzatec, SeaGate Plastics"),
    "ORG-002039": ("TER Group", "https://www.paramelt.com/", "20261008180202", "# employees 2025: 516 owned by Ter Group"),
    "ORG-002135": ("Tidal Vision", "https://appliedspecialties.com/", "20260905233137", "ASI is part of Tidal Vision"),
}


def apply(data, rows):
    """Fill ultimate_parent_name, with one evidence row and one archive copy each. Returns the evidence rows."""
    data = Path(data)
    held = M.orgs(data)
    doubted = {r["org_id"] for f in data.glob("sites_*.csv") for r in M.table(f) if L.DOUBT.search(r["notes"])}
    first, evidence, fills = M.next_id(data.glob("evidence_*.csv"), "evidence_id"), [], {}
    for n, p in enumerate(rows):
        f, r = held[p["org_id"]]
        if r["parent_org_id"] or r["ultimate_parent_name"] or r["status"] != "active":
            sys.exit(f"FAIL {p['org_id']}: it names an owner already, or is not active")
        if p["org_id"] in doubted or L.DOUBT.search(r["notes"]):
            sys.exit(f"FAIL {p['org_id']}: a note on it or its plants questions the ownership")
        fills.setdefault(f, {})[p["org_id"]] = {"ultimate_parent_name": p["owner"]}
        row = {"evidence_id": f"EVD-{first + n:06d}", "record_table": "organizations", "record_id": p["org_id"], "claim_type": "parent",
               "claim_detail": f"ultimate_parent_name {p['owner']}; quote: {p['quote']}", "source_class": "own_site", "source_ref": p["page"], "observed_date": L.DAY,
               "tier_effect": "supports_C", "created_by": L.LABEL, "notes": f"The company's own page, as archived on {L.day(p['copy'])}.", "address_role": ""}
        evidence.append(row)
        M.append_sorted(data / f"evidence_{f.name}", [row], "evidence_id")
        M.append_sorted(data / "archive_links.csv", [{"evidence_id": row["evidence_id"], "archive_ref": f"https://web.archive.org/web/{p['copy']}/{p['page']}", "captured_at": L.day(p["copy"]), "created_by": L.LABEL}], "evidence_id")
    for f, new in fills.items():
        body = M.table(f)
        M.write(f, list(body[0]), [r | new.get(r["org_id"], {}) for r in body])
    return evidence


def packet(pages):
    return [{"org_id": r["org_id"], "owner": r["owner_id"]} | {k: v for k, v in r.items() if k not in ("org_id", "owner_id", "source_class")} for r in L.packet(pages)]


def proofs(evidence, rows):
    return L.proofs(evidence, [r | {"source_class": "own_site"} for r in rows])


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--pages", type=Path, required=True)
    ap.add_argument("--data", type=Path, default=ROOT / "data")
    a = ap.parse_args()
    rows = packet(a.pages)
    evidence = apply(a.data, rows)
    M.write(HERE / "packet.csv", list(rows[0]), rows)
    proof = proofs(evidence, rows)
    M.write(HERE / "BINDING_PROOF.csv", list(proof[0]), proof)
    print(f"{len(rows)} owners named; {len(evidence)} evidence rows")


if __name__ == "__main__":
    main()
