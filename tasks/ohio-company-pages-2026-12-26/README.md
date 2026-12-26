# What five Ohio companies do, from their own pages

Built by: Claude (Anthropic)

Five active Ohio companies outside PIC-18 had these fields blank. Their own websites state 16 values.

| Company | Added |
|---|---|
| Nissen Chemitec America (ORG-000989) | process `injection_molding`; market `automotive_unspecified` |
| OPC Polymers (ORG-001003) | process `polymerization` |
| RAM Precision Industries (ORG-001533) | markets `aerospace_defense`, `electronics_electrical`, `energy_oil_gas`, `medical_healthcare_general`, `packaging_food_beverage`, `pharmaceutical_biotech` |
| Nationwide Concrete Restoration (ORG-001693) | processes `coating_formulation`, `coating_applying` |
| Diversipak (ORG-001799) | material `films_flexible_packaging`; markets `cosmetics_personal_care`, `packaging_consumer`, `packaging_food_beverage`, `pharmaceutical_biotech` |

First user: a PIC staff member searching Ohio companies by process or market. Check use on 2027-01-26.

## Where they come from

A pilot on 2026-12-24 read the websites of 40 Ohio companies with no process. It set a stop line of 10 companies with a confirmed process. It found 4, so nobody scales it to
the other 143 companies. These are the pilot's sound values.

## Rules for a value

1. The sentence stands word for word, once, in the body of an archived copy under two years old and of the live page. The live pages were read on 2026-12-26, and Diversipak's
   on 2026-12-24: on December 26 that site refused our reader.
2. Codex (OpenAI) and Gemini Helium (Google) each accepted it without seeing the other's answer. Among the 30 claims they read, 5 were wrong on purpose. Neither accepted any of them. `READS.csv` holds both.
3. The field was blank, and no earlier task holds or withdrew the value.

`HELD.csv` lists the 9 values that stay out, with the reason. One of them, die cutting at KLINGER Thermoseal, belongs to task `atlas-company-websites-1224`, which holds it as confirmed.

## Replay

`python3 -B check.py --store STORE` rebuilds the data files from the base, reads the 12 stored pages by checksum, runs the merge check's proof on each row, and
plants 88 errors that must each be refused.

## Not checked

The values speak for the company, not for a named plant. A company's own page says what it offers; nobody visited.
