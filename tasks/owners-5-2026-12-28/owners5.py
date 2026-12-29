#!/usr/bin/env python3
"""Name the owner of twenty-four companies whose own website names one, and link one more to an owner that the Atlas holds.

  owners5.py --pages DIR [--data DIR]

DIR holds the saved pages named in INPUTS.sha256. The earlier owner batches write the tables; PAGES below is the whole choice."""
import argparse, hashlib, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path[:0] = [str(ROOT / "tasks" / d) for d in ("owner-links-2-2026-12-28", "owner-links-4-2026-12-28", "owner-names-1-2026-12-28")]
import links as L, names as N, owners as O  # noqa: E402,E401
M = L.M

L.LABEL = "claude-code owners-5-2026-12-28"
PAGES = {  # company: (its owner's name or record, its own page, the Internet Archive's copy, the sentence)
    "ORG-000823": ("SIMONA AG", "https://www.boltaron.com/about/our-company/", "20260212035405", "Boltaron became a division of SIMONA AG"),
    "ORG-000900": ("Hunkar Technologies, Inc.", "https://www.intlam.com/", "20260306053136", "In May of 2014 ILC was acquired by Hunkar Technologies, Inc."),
    "ORG-001117": ("TOPPAN Holdings Inc.", "https://packaging.toppan.com/about-toppan-packaging/", "20261014202636", "TOPPAN Packaging Americas is part of TOPPAN Holdings Inc."),
    "ORG-001137": ("Brodie Generational Capital Partners, LLC", "https://cohesivecomponents.com/about/", "20261016194521", "Cohesive Components is owned by Brodie Generational Capital Partners"),
    "ORG-001818": ("Gapi S.p.A.", "https://gapiusa.com/", "20250901114739", "We are a fully owned subsidiary of Gapi S.p.A. located in Castelli Calepio Italy."),
    "ORG-002193": ("SIMONA AG", "https://simona-america.com/about/", "20261122001608", "SIMONA AMERICA Industries is a subsidiary of SIMONA AG"),
    "ORG-002738": ("Compagnie de Saint-Gobain", "https://www.certainteed.com/about-us", "20261006193932", "We are a subsidiary of Saint-Gobain"),
    "ORG-003232": ("Georg Fischer AG", "https://www.uponor.com/en-us/about-us", "20261118092517", "GF Building Flow Solutions , formerly Uponor, is a division of the international industrial corporation GF"),
    "ORG-003235": ("Consolidated Pipe & Supply Company, Inc.", "https://highcountryfusion.com/about-us/", "20260412125623", "In 2017, High Country Fusion became a subsidiary of Birmingham, Alabama-based Consolidated Pipe & Supply (CPS)."),
    "ORG-003286": ("Altec, Inc.", "https://www.altec.com/about-altec", "20261030060445", "Altec, Inc. is the holding company for Altec Industries, Global Rental"),
    "ORG-003392": ("GPGI, Inc.", "https://www.husky.co/en/about-us/", "20260904194326", "Husky Technologies™ operates as a wholly owned subsidiary of GPGI, Inc."),
    "ORG-003750": ("Heatcon, Inc.", "https://www.heatcon.com/about/heatcon-composite-systems/", "20260711055914", "HEATCON Composite Systems becomes a subsidiary of Heatcon, Inc."),
    "ORG-004109": ("McLaughlin Family Companies", "https://www.bowieintl.com/about-us/", "20260808172350", "Owned by McLaughlin Family Companies"),
    "ORG-004127": ("ORG-007202", "https://pol-tex.com/", "20260813233446", "Pol-Tex, a division of Poly-America, L.P."),
    "ORG-004150": ("Ali Group", "https://www.aladdintemprite.com/company-story", "20250916220225", "our parent company, the Ali Group, provides us with support and backing"),
    "ORG-004449": ("Trent Capital Partners", "https://microporous.net/about/company-history/", "20260819000958", "2024 Trent Capital Partners acquires full ownership of Microporous LLC"),
    "ORG-004904": ("Zippertubing Company", "https://www.accessibleproducts.com/", "20251007214754", "Accessible Products Company is just one division of the world wide family of companies owned by the Zippertubing Company, headquartered in Chandler Arizona."),
    "ORG-005107": ("J.B. Poindexter & Co.", "https://www.efppackaging.com/about/", "20261011142811", "As a subsidiary of J.B. Poindexter & Co."),
    "ORG-005110": ("Khorporate Holdings, Inc.", "https://www.mossbergind.com/about-us/", "20260813082734", "Mossberg Industries, Inc., a wholly-owned subsidiary of Khorporate Holdings, Inc."),
    "ORG-006119": ("Mitsuboshi Belting Ltd.", "https://www.mblusa.com/", "20261206171840", "As the North American division of Mitsuboshi Belting Ltd., we proudly manufacture and distribute premium power transmission belts"),
    "ORG-007037": ("Berkshire Hathaway Inc.", "https://www.ironwood.com/about-us/", "20260613221327", "the company was sold to CTB, Inc., a Berkshire Hathaway Company, in 2010."),
    "ORG-007043": ("Iida Industry Co., Ltd.", "https://www.orotexus.com/about-us/", "20260817225721", "Our parent company, Iida Industry Co., was founded in 1954 in Nagoya, Japan."),
    "ORG-007053": ("Husco", "https://husco.com/mayfair-plastics/", "20261016053950", "Mayfair Plastics was acquired by Husco in 2026"),
    "ORG-007435": ("TransDigm Group, Inc.", "https://kirkhill.com/about-us-2/", "20260817144442", "In 2018 we are acquired by The Transdigm Group, Inc."),
    "ORG-007440": ("Toray Industries, Inc.", "https://www.toraytac.com/company/about-us", "20261019175452", "our acquisition by Toray Industries Inc in July 2018"),
}


def packet(pages):
    """One row for each company, read out of the saved pages. Some pages print their sentence twice: the first one counts."""
    out = []
    for kid, (owner, url, copy, quote) in PAGES.items():
        raw = (Path(pages) / f"{kid}.html").read_bytes()
        text = M.gate.capture_text(raw)
        if quote not in text:
            sys.exit(f"FAIL {kid}: the page does not have the sentence")
        out.append({"org_id": kid, "owner": owner, "page": url, "copy": copy, "quote": quote, "quote_offset": str(text.index(quote)), "page_sha256": hashlib.sha256(raw).hexdigest()})
    return out


def apply(data, rows):
    """The link as in the fourth links batch, the names as in the first names batch. Returns the evidence rows in the order of the packet."""
    linked = [r | {"owner_id": r["owner"], "source_class": "own_site"} for r in rows if r["owner"].startswith("ORG-")]
    evidence = O.apply(data, linked) + N.apply(data, [r for r in rows if not r["owner"].startswith("ORG-")])
    return sorted(evidence, key=lambda e: e["record_id"])


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--pages", type=Path, required=True)
    ap.add_argument("--data", type=Path, default=ROOT / "data")
    a = ap.parse_args()
    rows = packet(a.pages)
    evidence = apply(a.data, rows)
    M.write(HERE / "packet.csv", list(rows[0]), rows)
    proof = N.proofs(evidence, rows)
    M.write(HERE / "BINDING_PROOF.csv", list(proof[0]), proof)
    print(f"{len(rows)} companies; {len(evidence)} evidence rows")


if __name__ == "__main__":
    main()
