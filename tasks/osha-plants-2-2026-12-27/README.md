# New plants from OSHA's yearly injury filings, batch 2

Built by: Claude (Anthropic)

First user: PIC staff and partners who look up a company and should see all of its plants. Check use on 2027-01-27.

This batch adds **39 plants** of 28 companies in 14 states, with 346 evidence rows. All 28 companies are new: 18 enter with one plant, 9 with two and 1 with three. All start at tier C. None is in Ohio.

[Batch 1](../osha-plants-1-2026-12-27/README.md) held 118 plants because their company was new and filed for other addresses too. On December 27 the owner ruled that such a company may enter with its confirmed plants (SCHEMA 4.13, v1.24.11). This batch tests those 118 again, with the same builder and two stricter rules. 39 load and 79 still wait.

## Why 79 still wait

[holds.csv](holds.csv) gives one line for each plant, with the reason and what would settle it. A plant is counted once, at the first reason that decides it.

| Reason | Plants |
|---|---|
| The filed name is not the company's name as read. Some are only a longer spelling, others a subsidiary, a brand or an owner | 34 |
| The company's page did not answer, was not read again, or no longer shows a quote | 8 |
| The evidence gate has no route for the filing: at five ABX plants a semicolon in the company's name, and at one plant only a code for the plant | 6 |
| The company's page gives another street, street type or ZIP | 6 |
| Another company files from the street | 4 |
| The company may already be held under another name or the same website | 4 |
| Several filings at the street | 4 |
| Nothing confirms the filed address | 3 |
| The page names only the town, and the company files from two addresses there | 3 |
| No filing since 2024 | 3 |
| Filed as an office or a warehouse | 2 |
| The page shows polymer products made at the plant, not that they are most of what the company makes | 1 |
| In Ohio, with no county from the Census | 1 |

`holds.csv` has 87 lines. The other 8 are listed plants with the same house number and ZIP as one of the 118. They are here only so that the builder sees both. ITA-3948 is the Pak-Lite plant that loads, filed once more with a mistyped ZIP.

## What each record rests on

- **Evidence:** only the plant's own OSHA Form 300A filing for 2024 (6 plants) or 2025 (33). It proves that the plant exists, its address, its industry code, that people worked there that year, and its size.
- **The company:** its name, code and existence rest on the filing of its first plant here. The legal name is the filed name. The filing does not show the head office, so every `hq_` field is blank and the company sits in `organizations_US.csv`.
- **Other addresses:** 24 of the 28 companies filed from more addresses since 2023 than this batch adds. The company's note says that these are unchecked or not settled. It gives no number, because a mistyped street looks like one more address. `filers.csv` holds the raw count. Some of these addresses are in `holds.csv`.
- **What it makes:** the industry code as filed, at grade C (SCHEMA 4.13, v1.24.10). Companies pick their own code, so a few could be slightly off. No process, material or market is claimed.
- **Why it was chosen:** two Claude readers and OpenAI agreed, from the company's own website, that it runs a factory there and makes mainly polymer products. The ring they read is the ring of the filed code. The pages and quotes are in [packet.csv](packet.csv). They are the reason for choosing the plant, not evidence on the record.
- **Those pages, read again on December 27:** both quotes are still on the page for all 39. The page shows the filed street for 35. The other 4 pages name only the town. There the Census geocoder matched the filed address exactly, and the company files from no other address in that town. Results are in [reread.csv](reread.csv); the pages are in the store.
- **County:** from an exact Census geocoder answer only. 13 of the 39 plants have none.
- **Size:** all 39 carry a headcount band.
- **Last activity:** the filing's year, or an OSHA inspection after it (1 plant).
- **Set by script afterwards:** `last_activity_date` (`scripts/derive_last_activity.py`, which now also reads the two supplements here). No existing row changes.

The searches for repeats are those of batch 1. Any doubt is a hold.

## What differs from batch 1's scripts

- `build.py` lets a new company bring several plants. Its own rows cite its first plant's filing, and its note says that it files from others.
- `check.py` reads a third folder of saved pages, checks that each plant rests on its own filing and its company on its first plant's, and plants the errors that several plants make possible.
- A numbered street reads the same with or without its ending: "58 Avenue" is "58th Ave". This found four more filings, all at one address in Bradenton, where two filings for 2025 now hold the plant.
- Where a page names only the town and the company files from two addresses there, the plant waits.
- A held plant keeps the reason that held it, even when another listed plant has its address.
- `check.py` looks in OSHA's files for any filing that `filings.csv` misses at a loaded plant.
- The inputs are batch 1's, cut to these 126 plants, with those four filings added and half a phone number cut from one quote. The verdicts of the three readers have not changed.

## Replay

`check.py` rebuilds the batch from the base commit, compares every byte, reads each cited row again from OSHA's files and each quote from the saved pages, and refuses planted errors. It does not pass without the store.

```
S=<the atlas store>
W=$S/raw/company-websites/2026-12-27-osha-plants
python3 -B tasks/osha-plants-2-2026-12-27/check.py --base <commit before this batch> --store $S/raw/osha/2026-11-22-archive-snapshot/raw/ita --pages $W-1 $W-1b $W-2
```
