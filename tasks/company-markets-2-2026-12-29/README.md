# What 204 companies serve, from their own pages

Built by: Claude (Anthropic)

First user: a PIC staff member who searches companies by market. Check use on 2027-01-29.

204 companies had an empty `markets_served` field. Their own websites state 470 market terms. One of them has an active site in Ohio, outside PIC-18.

| Most common terms | Organizations |
|---|---|
| `construction_building_products` | 58 |
| `aerospace_defense` | 41 |
| `automotive_unspecified` | 39 |
| `medical_healthcare_general` | 29 |
| `general_industrial` | 29 |
| `agriculture` | 27 |
| `electronics_electrical` | 27 |
| `water_wastewater` | 19 |
| `marine` | 17 |
| `pharmaceutical_biotech` | 17 |
| `energy_oil_gas` | 16 |
| `medical_device` | 15 |

[ADMITTED.csv](ADMITTED.csv) gives each fact with its page and the words that state it: a sentence, a part of one, or a line from the company's own list.

## Where they come from

Claude read the companies' websites on December 24 and 25, and an OpenAI reader confirmed each fact on December 25 (`company-websites-2026-12-24` and `company-websites-round-two-2026-12-25`). The facts then waited for a public archive copy of the page.
The archive list had 1,252 markets facts. 1,135 of them had a copy that holds the words and a record that can take them, and were read again. This batch is one of two halves, cut by record number; `company-markets-2026-12-29` is the other.

## Rules for a value

1. The company's `markets_served` field was empty.
2. The page is on the website that the Atlas holds for the company.
3. The words stand exactly in an archived copy under two years old.
4. Gemini Helium (Google) read each fact blind. Beside the 1,135 facts of both halves stood 114 that were wrong on purpose. It accepted one of them.
5. Claude then read all the sentences that Gemini accepted, against the meaning of the term.

The one planted error that it accepted says that Aurorium serves industry in general. Its page speaks of "Industrial Technology industries", so the error may be true. A batch stops at two. Claude had stopped an earlier reading midway, because the tool could plant a true market as an error, and repaired the tool first. That change to `scripts/batch_enrich.py` is not part of this batch.

[HELD.csv](HELD.csv) holds the 98 of this half that stay out: 62 that Gemini read as implied, not stated, 1 that it refused, 3 where it could not tell, 32 that it accepted and Claude left out.

## Dates

Dates are in UTC, as the archive writes them.

## Replay

`python3 -B check.py --captures DIR` reads the 240 cited pages by checksum and compares each row with the packet. DIR holds the files of `provenance/company-markets-2026-12-29/` in the store, each named by its checksum.

## Its form

The facts are in `data/facts/company-markets-2-2026-12-29.csv`, one row for each value and source. OpenAI and Google approved this batch on December 29 in the older form, as evidence rows. The facts, pages, quotes and readings are the same; only the ids are new.

## Not checked

- A value speaks for the company, not for a named plant.
- A company may serve more markets than its record now says. Some facts still wait for an archive copy.
- Nobody visited, and nobody asked the companies.
