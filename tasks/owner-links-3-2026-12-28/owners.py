#!/usr/bin/env python3
"""Link four more companies to their owner: one on the owner's yearly SEC list, three by their own website.

  owners.py --pages DIR [--data DIR]

DIR holds the four saved pages named in INPUTS.sha256. The second batch's builder does the work; LISTS, LINKS and PAGES below are the whole choice."""
import argparse, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT / "tasks/owner-links-2-2026-12-28"))
import links as L  # noqa: E402
M = L.M

L.LABEL = "claude-code owner-links-3-2026-12-28"
M.LISTS = {  # owner: (its exhibit, the day its report's year ended, the Internet Archive's copy)
    "ORG-002440": (M.SEC + "7431/000119312526065183/awi-ex21.htm", "2025-12-31", "20260224121758"),
}
M.LINKS = {  # company: (its owner, its name as the list prints it)
    "ORG-004817": ("ORG-002440", "3form, LLC"),
}
L.PAGES = {  # company: (its owner, its own page, the Internet Archive's copy, the sentence)
    "ORG-000793": ("ORG-003067", "https://westlakedimex.com/about/", "20260714000030", "Dimex was acquired by Westlake Corporation, a Fortune 500 company based in Houston, TX."),
    "ORG-002390": ("ORG-002882", "https://technetics.com/about/culture/", "20261222222733", "As a division of Enpro Industries we share their guiding principles"),
    "ORG-004866": ("ORG-003687", "https://www.snydernet.com/about", "20260718143959", "Became part of Tank Holding Corp. along with tank manufacturer Norwesco."),
}
SETTLED = (  # two notes that the second batch stopped on: Enpro's, and Armstrong's, which also stands on AHF's own plant in Lancaster (check.py holds this). Each is about a plant that moved to its real operator on 2026-12-28 (tasks/plant-operators-2026-12-28)
    "Enpro divested its polymer components business (Technetics PTFE & Polymer Solutions, Houston + Hatfield PA etching) to Edgewater Capital / Altamira Material Solutions effective 2021-09-03",
    "AHF Products operates the flooring plant at the exact packet address, 1067 Dillerville Rd, Lancaster: acquired in Armstrong Flooring's 2022 bankruptcy sale",
)


class Doubt:
    """The second batch's pattern, on a note without the two settled sentences."""
    pattern = L.DOUBT

    @classmethod
    def search(cls, text):
        for s in SETTLED:
            text = text.replace(s, "")
        return cls.pattern.search(text)


L.DOUBT = Doubt


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--pages", type=Path, required=True)
    ap.add_argument("--data", type=Path, default=ROOT / "data")
    a = ap.parse_args()
    rows = L.packet(a.pages)
    evidence = L.apply(a.data, rows)
    M.write(HERE / "packet.csv", list(rows[0]), rows)
    proof = L.proofs(evidence, rows)
    M.write(HERE / "BINDING_PROOF.csv", list(proof[0]), proof)
    print(f"{len(rows)} companies linked; {len(evidence)} evidence rows")


if __name__ == "__main__":
    main()
