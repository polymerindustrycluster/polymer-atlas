# What 166 companies work with, from their own pages

Built by: Claude (Anthropic)

First user: a PIC staff member who searches companies by material. Check use on 2027-01-29.

166 companies had an empty `materials` field. Their own websites state 347 material terms. 98 of them have an active site in Ohio, 38 of them in PIC-18. 21 of the PIC-18 ones are in rings 1, 2 or 4.

| Most common terms | Organizations |
|---|---|
| `polyethylene_pe` | 30 |
| `polypropylene_pp` | 27 |
| `elastomers_rubber` | 22 |
| `polyurethane_pu` | 21 |
| `recycled_content_pcr_pir` | 21 |
| `pvc` | 18 |
| `nylon_pa` | 17 |
| `thermoplastics` | 13 |
| `polycarbonate_pc` | 13 |
| `abs` | 12 |
| `pet_petg` | 11 |
| `epoxy` | 10 |

[ADMITTED.csv](ADMITTED.csv) gives each fact with its page and the words that state it: a sentence, a part of one, or a line from the company's own list.

## Where they come from

Claude read the companies' websites on December 24 and 25, and an OpenAI reader confirmed each fact on December 25 (`company-websites-2026-12-24` and `company-websites-round-two-2026-12-25`). The facts then waited for a public archive copy of the page.
The archive list had 797 materials facts. 730 of them had a copy that holds the words and a record that can take them, and were read again. This batch is one of two halves, cut by record number; `company-materials-2-2026-12-29` is the other.

## Rules for a value

1. The company's `materials` field was empty.
2. The page is on the website that the Atlas holds for the company.
3. The words stand exactly in an archived copy under two years old.
4. Gemini Helium (Google) read each fact blind. Beside the 730 facts of both halves stood 73 that were wrong on purpose. It accepted none of them.
5. Claude then read all the sentences that Gemini accepted, against the meaning of the term.

This was the second reading. The first one stopped at its limit: Gemini accepted 6 of the 73 planted errors. Three of them were true: the tool had planted a material that the same batch claims for the same company. Claude changed the tool so that it no longer plants such a value, and Gemini read all the facts again. That change to `scripts/batch_enrich.py` is not part of this batch.

[HELD.csv](HELD.csv) holds the 16 of this half that stay out: 10 that Gemini read as implied, not stated, 1 where it could not tell, 5 that it accepted and Claude left out.

## Dates

Dates are in UTC, as the archive writes them.

## Replay

`python3 -B check.py --captures DIR` reads the 192 cited pages by checksum and compares each row with the packet. DIR holds the files of `provenance/company-materials-2026-12-29/` in the store, each named by its checksum.

## Its form

The facts are in `data/facts/company-materials-2026-12-29.csv`, one row for each value and source. OpenAI and Google approved this batch on December 29 in the older form, as evidence rows. The facts, pages, quotes and readings are the same; only the ids are new.

## Not checked

- A value speaks for the company, not for a named plant.
- A company may work with more materials than its record now says. Some facts still wait for an archive copy.
- Nobody visited, and nobody asked the companies.
