#!/usr/bin/env python3
"""Link twelve companies to the owner that their own website names.

  owners.py --pages DIR [--data DIR]

DIR holds the twelve saved pages named in INPUTS.sha256. The second batch's builder does the work; PAGES below is the whole choice."""
import argparse, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT / "tasks/owner-links-2-2026-12-28"))
import links as L  # noqa: E402
M = L.M

L.LABEL = "claude-code owner-links-4-2026-12-28"
M.LISTS, M.LINKS = {}, {}  # no SEC list in this batch
L.PAGES = {  # company: (its owner, its own page, the Internet Archive's copy, the sentence)
    "ORG-000102": ("ORG-002556", "https://www.alpha-technologies.com/about-alpha-technologies/", "20261121165135", "Today, Alpha is part of the AMETEK family of companies."),
    "ORG-000218": ("ORG-000009", "https://akro-mils.com/about/", "20261027000956", "Akro-Mils® is proud to be a Myers Industries Company (NYSE: MYE)."),
    "ORG-000879": ("ORG-000878", "https://thermoid.com/about-thermoid/", "20260719054550", "HBD/Thermoid, Inc. wholly-owned subsidiary of HBD Industries formed"),
    "ORG-000991": ("ORG-003687", "https://www.norwesco.com/about", "20260813212824", "In 2008 we were acquired by Olympus Partners and became part of Tank Holding Corp. along with tank manufacturer Snyder Industries"),
    "ORG-001405": ("ORG-001609", "https://www.spinps.com/website/website.nsf/AboutSpin?OpenForm", "20260721230120", "Acquired in February 2022 by Mactac, a LINTEC Company"),
    "ORG-001505": ("ORG-001504", "https://www.visionairsolutions.com/", "20261130042329", "Theken Companies announces its acquisition of VisionAir Solutions from Cleveland Clinic."),
    "ORG-002346": ("ORG-001475", "https://cmcmilling.com/about/", "20260820003246", "In 2021, CMC became part of the ChromaScape LLC family"),
    "ORG-002668": ("ORG-003061", "https://pmcpolymerproducts.com/about-pmc-polymer-products/", "20260616063732", "As a member of PMC Group, our dedication to quality begins with our technology"),
    "ORG-004180": ("ORG-007202", "https://upnplastics.com/", "20250809184535", "At Up North Plastics, Inc., a subsidiary of Poly-America, we manufacture the highest quality silage bags, grain bags, and bunker covers."),
    "ORG-004832": ("ORG-003476", "https://www.mtipolyexe.com/about-mti-polyexe", "20260818081857", "Since the acquisition by Inteplast Group in 2016, MTI Polyexe has achieved a twofold increase in sales"),
    "ORG-005008": ("ORG-003476", "https://pittplastics.com/", "20260906110650", "Pitt Plastics is part of The Inteplast Group."),
    "ORG-007124": ("ORG-002534", "https://wiplastic.com/about-2/", "20260807103552", "Wisconsin Plastic Products is acquired by Pexco LLC, a leader in custom plastic extrusions"),
}


def apply(data, rows):
    """The second batch's links. The ultimate owner is filled only where the owner's own record names one: a direct owner may have an owner too. Spinnaker's record gave Mactac as the ultimate owner; Mactac's record and Spinnaker's page both name LINTEC."""
    held = {k: r for k, (_, r) in M.orgs(data).items()}
    above = {p["org_id"]: held[p["org_id"]]["ultimate_parent_name"] or held[p["owner_id"]]["ultimate_parent_name"] for p in rows} | {"ORG-001405": "LINTEC Corporation"}
    evidence = L.apply(data, rows)
    for f in {M.orgs(data)[kid][0] for kid in above}:
        body = M.table(f)
        M.write(f, list(body[0]), [r | ({"ultimate_parent_name": above[r["org_id"]]} if r["org_id"] in above else {}) for r in body])
    return evidence


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--pages", type=Path, required=True)
    ap.add_argument("--data", type=Path, default=ROOT / "data")
    a = ap.parse_args()
    rows = L.packet(a.pages)
    evidence = apply(a.data, rows)
    M.write(HERE / "packet.csv", list(rows[0]), rows)
    proof = L.proofs(evidence, rows)
    M.write(HERE / "BINDING_PROOF.csv", list(proof[0]), proof)
    print(f"{len(rows)} companies linked; {len(evidence)} evidence rows")


if __name__ == "__main__":
    main()
