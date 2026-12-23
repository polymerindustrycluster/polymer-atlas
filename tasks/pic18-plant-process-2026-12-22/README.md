# Process values from company websites, first batch · December 22, 2026

Built by: Claude Code (Anthropic)

ATLAS-33. Claim `atlas-plant-process-1222`. First user: John at PIC, looking up which plant does what. Check use on December 29.

This adds 18 process values: 6 on 4 plants and 12 on 9 companies, 11 companies in all. Each rests on one sentence from the
company's own website, archived and dated. Nothing else changes: no address, tier, status, date or material.

| Record | Added |
|---|---|
| ABC Plastics, Lodi: plant | injection molding, mold making, mold maintenance |
| ABC Plastics: company | mold making, mold maintenance |
| Addipel, Elyria: plant | dry blending of additives |
| J.J. White Products, Cleveland: plant and company | textile finishing |
| ValenSil Technologies, Avon: plant | coating formulation |
| American Colors: company | coating formulation |
| Spectrum Dispersions: company | coating formulation, pigment dispersion |
| CG Thermal: company | fluoropolymer lining, plastics fabrication |
| Grafix, Kent Displays: companies | die cutting and converting |
| Advanced Cryogenic Enterprises: company | regrinding |
| Mercury Plastics: company | plastics fabrication |

Spectrum keeps `compounding_unspecified`; the two typed values sit beside it.

## Why 4 plants and not 26

On December 22 the owner chose "One small pull request first: the 26 plants with no process where the quote is tied to the
plant and names the type". That count was too high. A script made it the same evening, from a trial on the 335 active PIC-18
plants (tiers A to C) with no process. It counted a plant when both model families read a typed process on the company's website,
the Atlas held one site for the company, and the pages printed that site's street or town. One site in the Atlas does not mean
one plant. The ruling of 2026-11-23 (round 20) asks for more: the page names the plant's city, or the company has one site.

I read each company's own contact and location pages against that rule. Of the 26 plants, 4 pass and 22 are in
[HELD.csv](HELD.csv) with a reason each. HELD.csv also has four plants that were not among the 26: Additive Engineering
Solutions, Grafix, American Colors and Spectrum Dispersions. Every held value is in CLAIMS_CHECKED.csv too, with verdict `held`.
The company values follow the same ruling, which fills the company record when the plant is not proved.

## How a value got in

[SPEC.md](SPEC.md) holds the rules, written before anyone read an item.

1. The sentence is word for word in an archived copy of the company's page less than two years old, and on the live page on
   December 22, in ordinary text inside one paragraph or list item, and not a heading.
2. Two readers, Codex GPT-6.2 Sol (OpenAI) and Gemini Helium (Google), each judged 39 items without seeing the other's answers:
   29 values and 10 known wrong ones, unmarked. A value needed both to accept. Of 29, 18 passed.
3. Each reader accepted 1 of the 10 wrong items, the same one: Advanced Drainage Systems, recycling. The rule was to stop at 2.
4. No earlier hold or withdrawal names the record and the value.

Mercury's first sentence (Q23) ran from a list item into the next paragraph. The whole sentence replaced it (Q40). The same two
readers judged it beside three of the ten wrong items (Q41 to Q43); both accepted it and refused the three.

[READS.csv](READS.csv) has every verdict and reason. [CANDIDATES.csv](CANDIDATES.csv) has each sentence, its archived copy and,
for a plant, the page that prints its address.

What the reader of these values should know:

- **One plant only** is a reading. The check counts Atlas sites and looks for the printed address. It cannot see a second plant
  that a page names.
- Kent Displays' page never names a polymer. It says flexible substrates, optical films and adhesive materials.
- Advanced Cryogenic's page shows granulation for reuse or recycling. It does not show pellets, which the same term also covers.

## Limits this batch found in the merge check

Three companies are held because the merge check cannot read their archived page, not because the evidence is weak: Aabaco
Plastics (stored as zstd), Additive Engineering Solutions (a block labelled `page-has-no-sidebar`) and Sure-Foot Industries (a
block labelled `header-wrapper`). Changing the check is an owner ruling and is not part of this pull request.

## Pass journal

Start at ed54b606991e3e7de4cdb546bb26f7b114a4f4e2. The integrator backed up the six data tables and the queue first. Evidence
ids start at EVD-484623, above main (EVD-483539) and above the ids open pull requests #686 and #687 use. Tiers are unchanged:
of the 18 rows, 10 support tier A, 6 tier B and 2 tier C.

## Replay

Python 3.11 or newer.

```sh
python3 -IB tasks/pic18-plant-process-2026-12-22/check.py --store "$ATLAS_STORE"
python3 -IB tasks/pic18-plant-process-2026-12-22/check.py --public
python3 -B scripts/validate.py
python3 -B scripts/check_row_loss.py --base ed54b606991e3e7de4cdb546bb26f7b114a4f4e2
```

The first command checks every saved input file against its receipt. The second fetches each archived and live page once. Both
rebuild the six data tables from the base, compare every byte, and refuse the planted errors.
