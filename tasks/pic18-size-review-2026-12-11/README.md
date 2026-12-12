# PIC-18 site size correction review, 2026-12-11

Built by Codex (OpenAI). Base `2e89474ea84ff41728776d35aa26e8f1168b034a`.

## Pass journal

This separate R13 review covers nine populated site bands. The frame on
the base has 879 active tier A–C PIC-18 Ohio establishments under 792
distinct owners (including ecosystem records). Of these, 462 sites under
440 owners have a band. Those counts stay fixed. Site-level `size_band`
evidence for the 462 rises from 459 to 468 rows, covering 446 → 449 sites
and 428 → 431 owners through those sites. Thirteen populated sites still
lack such a row. These counts measure evidence presence only.

| Site | Held band | Prior source and date | ITA year-end | Governing band | New witness |
|---|---|---|---|---|---|
| SITE-000085 | 10-49 | No size witness | 2023-12-31 | 10-49 | EVD-483417 |
| SITE-000184 | 50-99 | No size witness | 2022-12-31 | 50-99 | EVD-483418 |
| SITE-000200 | 10-49 | No size witness | 2024-12-31 | 10-49 | EVD-483419 |
| SITE-000248 | 10-49 | PPP 2021-01-26 | 2023-12-31 | 50-99 | EVD-483420 |
| SITE-000401 | 50-99 | PPP 2020-04-10 | 2025-12-31 | 10-49 | EVD-483421 |
| SITE-000458 | 100-249 | PPP 2021-03-16 | 2025-12-31 | 50-99 | EVD-483422 |
| SITE-000487 | 100-249 | Inspection 2019-08-07 | 2019-12-31 | 50-99 | EVD-483423 |
| SITE-001632 | 100-249 | PPP 2020-04-13 | 2023-12-31 | 50-99 | EVD-483424 |
| SITE-001860 | 50-99 | PPP 2021-01-28 | 2024-12-31 | 10-49 | EVD-483425 |

The first three rows confirm the existing values (B 1, C 2). No prior
date is inferred. The other six correct a dated value (A 2, B 2, C 2).
Each new `government_filing` witness supports B for this claim only.
Verification tiers stay fixed. `packet.csv` pairs the prior IDs, dates
and locators with the ITA source, establishment ID, filing ID, member,
one-based CSV data row, digest and result. `CLAIMS_CHECKED.csv` identifies
the decision and new evidence per site.

## Basis

[SCHEMA §1 R13](../../docs/SCHEMA.md) requires a separate review for
populated bands. The 2026-11-23 ten-year ruling (v1.19.7) supersedes the
five-year rule. For this pass the window is 2016-12-11 through 2026-12-11
inclusive. The newer qualifying source governs at the same establishment.
Use December 31 of the ITA filing year, inspection opening day and PPP
approval day (v1.21.1). Each range describes the cited period.

The replay uses the November 22 OSHA snapshot, including partial CY2025.
It checks ten ITA files and the inspection archive, extracts 144,237 Ohio
ITA rows and 205,924 Ohio inspections, and uses the dated R13 matcher.
The nine admissions require a single active Atlas site at the street,
exact held operator keys for both establishment and company, matching
street and designators, city, Ohio and ZIP5. Each cited original ITA
record must reproduce its ID, establishment, year, printed premises and
band. A tied or later filing at that street or a later unresolved nearby
match blocks the change. The strict binding check must also pass.

For the five former PPP bands the two sealed public business extracts
replay loan IDs, addresses, dates and ranges against single-site owners.
At SITE-000487 inspection 344227111 opened before CY2019 ended. Its
EVD-020337 observation date of 2026-11-01 does not date the inspection.
The site note marks the old BAND-SOURCE as historical while retaining
its text. The raw ITA ID `854936.00` stays in the packet. The evidence
reference uses integer `854936`, following the December 11 filing pass.
An empty archive member (`!@`) identifies the plain CY2025 CSV.

The pilot tested three CY2025 conflicts with PPP and rejected planted
mismatches before widening to the nine reviews. SITE-000486 remains on
hold. Two CY2025 filings at that address identify different establishments.
Two later inspections agree on a band but cannot resolve that mapping.
The 56 held cases including this one and 397 other populated sites
outside the review retain their values. No directory or participant data
supplies a band here.

## Application and replay

After pre-pass backups and a failing comparison against the unedited
base, the integrator applied the two replayed shards by script. All 2,010
Ohio site records remain. Only six bands and nine notes change. The
6,179 original Ohio site evidence rows remain byte-identical. New IDs
follow the maximum across evidence, archive references and reservations.
No ownership, status, activity, address, organization band or derived
field changes. The generated Ohio view and site pages show the reviewed
bands. Site evidence history can list EVD-020337 ahead of EVD-483423
by observation date. The governing source is explicit in each current BAND-SOURCE note.

At the pass commit with its base available in Git, set `ATLAS_STORE`
to the read-only shared store root and run from the repository root.

```sh
python3 -B tasks/pic18-size-review-2026-12-11/check.py --store "$ATLAS_STORE"
```

The check requires all 13 inputs in `INPUTS.sha256`. It reuses the
December 11 filing replay and the November 26 PPP band calculation,
then compares both full shards, packet and claims byte for byte. It
rejects other data changes. Controls cover omitted rows, swapped IDs,
the wrong operator, premises, band, claim type or year, missing and
reversed chronology, future and competing filings, lost history and
an edit to the held site.
