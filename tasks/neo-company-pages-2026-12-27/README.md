# What nine Northeast Ohio companies do, from their own pages

Built by: Claude (Anthropic)

Nine companies with an active plant in PIC-18 had no proven process. Their own websites state 12.

| Company | Added to `processes` |
|---|---|
| LyondellBasell (ORG-000033) | `polymerization`, `pulverizing_grinding_resin` |
| Mechanical Rubber Ohio (ORG-000119) | `assembly_secondary_ops` |
| Seal Master (ORG-000177) | `rubber_molding_unspecified` |
| Advanced Poly-Packaging (ORG-000214) | `die_cutting_converting`, `extrusion_unspecified`, `printing_decorating_plastics` |
| Team Wendy (ORG-000598) | `foam_production_unspecified` |
| Guardian Manufacturing (ORG-000868) | `rubber_mixing_compounding` |
| Viscus Biologics (ORG-001526) | `additive_manufacturing_polymer` |
| American Consolidated Industries, trading as Anchor Industries (ORG-001777) | `rubber_molding_unspecified` |
| Covia (ORG-002948) | `additive_dry_blending` |

Mechanical Rubber Ohio already listed `die_cutting_converting`. A reader did not find it on the cited page in November, so the site hides it. That does not change here.

`data/value_basis.csv` gains a line for each of the 12, written by `scripts/value_basis.py`.

First user: a PIC staff member who searches Northeast Ohio companies by process. Check use on 2027-01-27.

## Where they come from

Claude read the companies' websites on December 24 and 25 (`company-websites-2026-12-24` and `company-websites-round-two-2026-12-25`). Those two tasks held 56 processes for the 201 PIC-18
companies of rings 1, 2 and 4 that have none proven. No website was searched again. 40 of the 56 could be looked up in the Internet Archive. For 23, a copy already there holds the sentence and the merge check can read it.
Seven of the 23 fell out: four stand on a website that the Atlas does not hold for the company, and three speak of a parent or another plant or were refused before. 16 went to a reader.

## Rules for a value

1. The sentence stands word for word in an archived copy under two years old. On 2026-12-27 it also stood on the live page.
2. Gemini Helium (Google) read each value blind on 2026-12-27, beside eight values that were wrong on purpose. It accepted none of the eight. `READS.csv` holds its answers.
3. OpenAI had confirmed seven of the 12 on December 25. It was never sent the other five: Advanced Poly-Packaging's three, Covia's and Mechanical Rubber's.

`HELD.csv` lists the four that stay out. Google refused two of them. It accepted the other two, and Claude held them: the sentence falls short of the term.

## Replay

`python3 -B check.py --captures DIR` reads the cited pages by checksum and compares each row with the packet. DIR holds the `capture-` files of
`provenance/neo-company-pages-2026-12-27/` in the store, each renamed to its full checksum with `.html`. `RECEIPTS.csv` there gives both names. The `live-` files are the pages as they stood on December 27.

## Not checked

The values speak for the company, not for a named plant. LyondellBasell and Covia are large companies, and their Ohio sites may not do this work. Nobody visited.
