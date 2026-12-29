# What 248 companies and a university do, from their own pages

Built by: Claude (Anthropic)

First user: a PIC staff member who searches companies by process. Check use on 2027-01-28.

248 active companies and one university, the Rochester Institute of Technology, had an empty `processes` field; a few describe their work in `processes_other_note`. Their own websites state 432. 83 of them have an active site in Ohio, 32 of them in PIC-18. 13 of the PIC-18 companies are in rings 1, 2 or 4.

| Most common terms | Companies |
|---|---|
| `assembly_secondary_ops` | 31 |
| `mold_tool_making` | 27 |
| `tooling_repair_maintenance` | 19 |
| `coating_applying` | 18 |
| `machinery_equipment` | 17 |
| `distribution` | 16 |
| `fabrication_unspecified` | 16 |
| `printing_decorating_plastics` | 16 |
| `die_cutting_converting` | 15 |
| `ultrasonic_solvent_bonding` | 13 |
| `plastics_machining_cnc` | 12 |
| `potting_encapsulation_casting` | 12 |

[ADMITTED.csv](ADMITTED.csv) gives each fact with its page and the words that state it: a sentence, or a line from the company's own list of what it does.

## Where they come from

Claude read the companies' websites on December 24 and 25, and an OpenAI reader confirmed each fact on December 25 (`company-websites-2026-12-24` and `company-websites-round-two-2026-12-25`). The facts then waited for a public archive copy of the page.
On December 28 the archive list of 566 process facts ran: 506 got a copy that holds the sentence. Six of those stayed out (five are already on the record, one page shows a hidden email), which left 500 to read again.

## Rules for a value

1. The company's `processes` field was empty.
2. The page is on the website that the Atlas holds for the company.
3. The words stand exactly in an archived copy under two years old.
4. Gemini Helium (Google) read each fact blind, beside 50 that were wrong on purpose. It accepted none of the 50.
5. Claude then read all the sentences that Gemini accepted, against the meaning of the term.

[HELD.csv](HELD.csv) holds the 68 that stay out: 23 that Gemini read as implied, not stated; 6 that it refused; one page too bare for it to tell; and 38 that it accepted and Claude left out, most of them after OpenAI and Google reviewed the batch.

## Dates

Dates are in UTC, as the archive writes them. Some copies were made, and all were read, on the evening of December 28 in Ohio, which is December 29 in UTC.

## Replay

`python3 -B check.py --captures DIR` reads the 303 cited pages by checksum and compares each row with the packet. DIR holds the files of `provenance/company-processes-2026-12-28/` in the store, each named by its checksum.

## Not checked

- A value speaks for the company, not for a named plant.
- A company may do more than its record now says. Some facts still wait for an archive copy.
- Nobody visited, and nobody asked the companies.
