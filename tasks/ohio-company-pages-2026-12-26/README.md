# What four Ohio companies do, from their own pages

Built by: Claude (Anthropic)

Four active Ohio companies outside PIC-18 had these fields blank. Their own websites state 12 values.

| Company | Added |
|---|---|
| Nissen Chemitec America (ORG-000989) | market `automotive_unspecified` |
| RAM Precision Industries (ORG-001533) | markets `aerospace_defense`, `electronics_electrical`, `energy_oil_gas`, `medical_healthcare_general`, `packaging_food_beverage`, `pharmaceutical_biotech` |
| Nationwide Concrete Restoration (ORG-001693) | processes `coating_formulation`, `coating_applying` |
| Diversipak (ORG-001799) | markets `cosmetics_personal_care`, `packaging_food_beverage`, `pharmaceutical_biotech` |

First user: a PIC staff member searching Ohio companies by process or market. Check use on 2027-01-26.

## Where they come from

A pilot on 2026-12-24 read the websites of 40 Ohio companies with no process. It set a stop line of 10 companies with a confirmed process. It found 4, so nobody scales it to
the other 143 companies. These are what is left of the pilot's sound values.

## Rules for a value

1. The sentence stands word for word, once, in the body of an archived copy under two years old and of the live page. The live pages were read on 2026-12-26, and Diversipak's
   on 2026-12-24: on December 26 that site refused our reader.
2. Codex (OpenAI) and Gemini Helium (Google) each accepted it without seeing the other's answer. Among the 30 claims they read, 5 were wrong on purpose. Neither accepted any of them. `READS.csv` holds both.
   Codex read on 2026-12-24 and Gemini on 2026-12-26.
3. The field was blank, and no earlier task held or withdrew the value.
   Four RAM Precision markets (`aerospace_defense`, `energy_oil_gas`, `packaging_food_beverage`, `pharmaceutical_biotech`) were also unread leads in task `atlas-company-websites-1224`.

`HELD.csv` lists the 13 values that stay out, with the reason. Both readers accepted ten of them. For four of those ten, the pull request review found that the quoted
sentence falls short: injection molding at Nissen, polymerization at OPC Polymers, and consumer packaging and flexible film at Diversipak. Nissen and Diversipak have
a better sentence on the same site, which a later batch can put to two readers. Another of the 13, die cutting at KLINGER Thermoseal, belongs to task `atlas-company-websites-1224`, which holds it as confirmed.

## Replay

`python3 -B check.py --store STORE` rebuilds the data files from the base, reads the 8 cited pages by checksum, runs the merge check's proof on each row, and
plants 74 errors that must each be refused.

## Not checked

The values speak for the company, not for a named plant. A company's own page says what it offers; nobody visited.
