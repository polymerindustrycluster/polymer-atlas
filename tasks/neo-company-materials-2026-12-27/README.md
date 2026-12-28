# What 15 Northeast Ohio companies work with, from their own pages

Built by: Claude (Anthropic)

15 companies with an active site in PIC-18 listed no material. Their own websites state 31.

| Company | Added to `materials` |
|---|---|
| Advanced Poly-Packaging, Inc. (ORG-000214) | `films_flexible_packaging`, `polyethylene_pe` |
| Oldcastle Infrastructure (ORG-000473) | `polyethylene_pe`, `pvc` |
| MPC Plating, Inc. (ORG-000495) | `abs` |
| Walton Plastics (ORG-000629) | `polyurethane_pu`, `pvc`, `thermoplastic_elastomers_tpe_tpu` |
| Polychem Dispersions, Inc. (ORG-001335) | `polymer_additives` |
| Etched Metal (ORG-001387) | `acrylic_pmma`, `pet_petg` |
| Thogus Products Company (ORG-001438) | `abs`, `acetal_pom`, `nylon_pa`, `peek_high_performance`, `pet_petg`, `polycarbonate_pc`, `polyethylene_pe`, `polypropylene_pp`, `polystyrene_ps_hips`, `pvc`, `recycled_content_pcr_pir` |
| Julius Zorn, Inc. (Juzo USA) (ORG-001514) | `elastomers_rubber` |
| Earthwalk Orthotics Acquisition Company LLC (Earthwalk Orthotics) (ORG-001546) | `polypropylene_pp` |
| Bay Corporation (ORG-001562) | `pvc` |
| WORTHINGTON PRODUCTS (ORG-001648) | `polyethylene_pe` |
| FlexLink, LLC (ORG-001717) | `films_flexible_packaging` |
| ACO Polymer Products, Inc. (ORG-001757) | `composites_frp` |
| S&A Industries Corporation (ORG-002007) | `silicones`, `thermoplastics` |
| Checkpoint Systems (ORG-002153) | `polycarbonate_pc` |

First user: a PIC staff member who searches Northeast Ohio companies by material. Check use on 2027-01-27.

## Where they come from

Claude read the companies' websites on December 24 and 25 (`company-websites-2026-12-24` and `company-websites-round-two-2026-12-25`). Those two tasks held 75 materials for the 182 PIC-18
companies of rings 1, 2 and 4 that list none. No website was searched again. 44 of them could be looked up in the Internet Archive; the rest had a sentence too short to test, a page that did not load, a query in the address or a
"not supported" from OpenAI. For 35, a copy already there holds the sentence and the merge check can read it. Three of the 35 fell out: two pages are not on the website that the Atlas holds for the company, and one sentence
speaks for a parent group. 32 went to a reader.

## Rules for a value

1. The sentence stands word for word in an archived copy under two years old. On 2026-12-27 it also stood on the live page.
2. Gemini Helium (Google) read each value blind on 2026-12-27, beside 12 values that were wrong on purpose. It accepted none of the 12. `READS.csv` holds its answers for the 31; `HELD.csv` holds the one that it read as implied, not stated.
3. OpenAI had confirmed 19 of the 31 on December 25. It was never sent the other 12.

`HELD.csv`: the sentence chosen for polycarbonate at Etched Metal speaks of plastics that are common to print on. Another passage on the page does offer polycarbonate, so a better sentence can bring it in later.

## Replay

`python3 -B check.py --captures DIR` reads the cited pages by checksum and compares each row with the packet. DIR holds the `capture-` files of `provenance/neo-company-materials-2026-12-27/` in the store, each renamed to its full
checksum with `.html`. `RECEIPTS.csv` there gives both names.

## Not checked

The values speak for the company, not for a named plant. MPC Plating plates ABS parts and does not say that it makes them. Juzo knits garments with elastic yarn; its page calls the yarn a synthetic elastomer. Nobody visited.
