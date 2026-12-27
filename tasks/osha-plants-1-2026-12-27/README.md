# New plants from OSHA's yearly injury filings, batch 1

Built by: Claude (Anthropic)

First user: PIC staff and partners who look up a company and should see all of its plants. Check use on 2027-01-27.

This batch adds **128 plants** of 102 companies in 37 states, with 992 evidence rows. 69 plants belong to 43 companies the Atlas already holds; 59 companies are new, with one plant each. All start at tier C. None is in Ohio.

| Step | Plants |
|---|---|
| Listed by OSHA, not matched to the Atlas, read by two Claude readers | 4,491 |
| Called a polymer plant after the second reader, who corrected 815 of the 1,587 readings in some way | 1,587 |
| Read by OpenAI | 1,172 |
| Confirmed by OpenAI | 566 |
| Added here (55 of them with a corrected reading) | 128 |

## Why the other plants wait

`holds.csv` gives one line for each listed plant not loaded, with the reason and what would settle it. A plant is counted once, at the first reason that decides it. The largest groups among the 1,587:

| Reason | Plants |
|---|---|
| OpenAI did not confirm it, called it wrong or did not read it | 400 |
| No saved page on the company's own website says what it makes and where | 279 |
| The filed name is not the company's name as read. 90 of these plants belong to 70 held companies, and the filing may name a subsidiary, a brand or an old name | 141 |
| New company that files for other addresses too: the rule lets one enter on its one plant | 118 |
| The ring as read differs from the ring of the filed code (also in `data/inclusion_log.csv`) | 108 |
| Another plant on the list has the same house number and ZIP. Some are two companies | 104 |
| No filing since 2024 | 78 |
| The company may already be held under another name or the same website | 37 |
| The company's page gives another street, street type or ZIP, or nothing confirms the filed address | 32 |
| The company's page did not answer, or no longer shows a quote | 9 |

## What each record rests on

- **Evidence:** only the company's own OSHA Form 300A filing for 2024 or 2025. It proves that the plant exists, its address, its industry code, that people worked there that year, and its size.
- **What it makes:** the industry code as filed, at grade C, by the owner's ruling of December 27 (SCHEMA 4.13, v1.24.10). Companies pick their own code, so a few could be slightly off. No process, material or market is claimed.
- **Why it was chosen:** in the end two Claude readers and OpenAI agreed, from the company's own website, that it runs a factory there and makes mainly polymer products. The ring they read is the ring of the filed code. The pages and quotes are in `packet.csv`. They are the reason for choosing the plant, not evidence on the record.
- **Those pages, read again on December 27:** both quotes are still on the page for all 128. The page shows the filed street for 109, and none of those pages gives only another street type or direction for it. For the other 19, the Census geocoder matched the filed address exactly. Results are in `reread.csv`; the pages are in the store.
- **County:** from an exact Census geocoder answer only. 25 of the 128 plants have none.
- **Size:** 116 plants carry a headcount band. 12 say `unknown`, because the filing gives no headcount or its size class, its hours or an OSHA inspection contradict it.
- **Last activity:** the filing's year, or an OSHA inspection after it (8 plants). The inspections come from `tasks/osha-spine-2026-11-01/`.
- **New companies:** the legal name is the filed name. The filing does not show the head office, so every `hq_` field is blank and the company sits in `organizations_US.csv`.
- **Hawaii:** its first plant creates `sites_HI.csv` and `evidence_sites_HI.csv` (SCHEMA Appendix C).
- **Set by script afterwards:** `last_activity_date` (`scripts/derive_last_activity.py`, which now also reads the two supplements here), and the `national_footprint` flag on 8 held companies (`scripts/derive_tier1.py`). No other existing row changes.

## Searches run for repeats

- **House number** with the ZIP or town, allowing for spelling, direction and unit.
- **Names in the same town:** the plant's, the company's, its parents' and its former names.
- **OSHA's own plant number and the filing number,** against every citation and note on the Atlas's evidence.
- **Any other company that filed from the street since 2024.**
- **`scripts/atlas.py dedupe-check`**, all five steps, for each plant that got that far (`dedupe.csv`).
- **Other filings by a new company,** by name and by tax number, since 2023 (`filers.csv`; the tax number is not kept).

Any doubt is a hold.

## Files

- [packet.csv](packet.csv): the plants, with the pages and quotes that chose them. [reread.csv](reread.csv): the second read of the pages.
- [holds.csv](holds.csv), [checked.csv](checked.csv): every listed plant's reason and the readers' verdicts. A quote is published only where it was found again on the saved page. The other quotes and the readers' full notes stay in the private store, because web pages name people. For a plant that Claude did not confirm, `fact` gives the reason, sometimes in the reader's own words. OpenAI's reasons are in `second_family_reason`.
- [filings.csv](filings.csv), [filers.csv](filers.csv), [geo_request.csv](geo_request.csv), [geo_response.csv](geo_response.csv), [queued.csv](queued.csv), [sources.csv](sources.csv): inputs, listed with their hashes in [INPUTS.sha256](INPUTS.sha256).
- [site_rows.csv](site_rows.csv), [organization_rows.csv](organization_rows.csv), [evidence_rows.csv](evidence_rows.csv), [dedupe.csv](dedupe.csv), [inclusion_rows.csv](inclusion_rows.csv), [supplement_ita.csv](supplement_ita.csv), [supplement_inspection.csv](supplement_inspection.csv): what `build.py` makes.

## Replay

`check.py` rebuilds the batch from the base commit, compares every byte, reads each cited row again from OSHA's files and each quote from the saved pages, and refuses planted errors. It also counts each company's other filings again. It takes about three minutes. It does not pass without the store.

```
S=<the atlas store>
python3 -B tasks/osha-plants-1-2026-12-27/check.py --base <commit before this batch> --store $S/raw/osha/2026-11-22-archive-snapshot/raw/ita --pages $S/raw/company-websites/2026-12-27-osha-plants-1 $S/raw/company-websites/2026-12-27-osha-plants-1b
```
