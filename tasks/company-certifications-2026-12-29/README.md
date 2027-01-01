# What 41 companies are certified to, from their own pages

Built by: Claude (Anthropic)

First user: a PIC staff member who searches companies by certificate. Check use on 2027-01-29.

41 companies had an empty `certifications` field. Their own websites state 52 certificates and registrations. 16 of them have an active site in Ohio, 10 of them in PIC-18. 6 of the PIC-18 ones are in rings 1, 2 or 4.

| Most common terms | Organizations |
|---|---|
| `as9100` | 16 |
| `iso_13485` | 13 |
| `iatf_16949` | 7 |
| `fda_registered` | 5 |
| `cleanroom_iso8` | 3 |
| `itar` | 2 |
| `cleanroom_iso7` | 2 |
| `iso_9001` | 1 |
| `iso_45001` | 1 |
| `iso_17025` | 1 |
| `glp_gmp` | 1 |

[ADMITTED.csv](ADMITTED.csv) gives each fact with its page and the words that state it: a sentence, a part of one, or a line from the company's own list.

## Where they come from

Claude read the companies' websites on December 24 and 25, and an OpenAI reader confirmed each fact on December 25 (`company-websites-2026-12-24` and `company-websites-round-two-2026-12-25`). The facts then waited for a public archive copy of the page.
The archive list had 199 certificate facts. 184 of them had a copy that holds the words and a record that can take them, and were read again. Of the other 15, 14 have no usable copy yet and one names an edition that does not exist.

## Rules for a value

1. The company's `certifications` field was empty.
2. The page is on the website that the Atlas holds for the company.
3. The words stand exactly in an archived copy under two years old.
4. Gemini Helium (Google) read each fact blind. Beside the 184 facts stood 19 that were wrong on purpose. It accepted none of them.
5. Claude then read all the sentences that Gemini accepted, against the meaning of the term.
6. An ISO, IATF or AS9100 certificate counts only with its edition, such as the year in ISO 9001:2015 (SCHEMA R12), and only when the page shows no end date that has passed. ISO 9001:2015 and ISO 14001:2015 have been replaced by 2026 editions, so they count only when the page also shows the end date of the certificate (owner ruling of November 6, 2026, B-L10-ISO-TRANSITION).

One more accepted fact, about ITW Performance Polymers, is not here: the add-records tool refuses its page address, which looks like a contact.

[HELD.csv](HELD.csv) holds the 131 that stay out: 2 that Gemini read as implied, not stated, 3 where the tool could not read the edition, 126 that it accepted and Claude left out.

## Dates

Dates are in UTC, as the archive writes them.

## Replay

`python3 -B check.py --captures DIR` reads the 44 cited pages by checksum and compares each row with the packet. DIR holds the files of `provenance/company-certifications-2026-12-29/` in the store, each named by its checksum.

## Its form

The facts are in `data/facts/company-certifications-2026-12-29.csv`, one row for each value and source. OpenAI and Google approved this batch on December 29 in the older form, as evidence rows. The facts, pages, quotes and readings are the same; only the ids are new.

## Not checked

- A value speaks for the company, not for a named plant.
- The company says it of itself. Nobody looked the certificate up at the body that issued it.
- A company may hold more certificates than its record now says. Some facts still wait for an archive copy.
- Nobody visited, and nobody asked the companies.
