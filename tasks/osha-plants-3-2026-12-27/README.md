# New plants from OSHA's yearly injury filings, batch 3

Built by: Claude (Anthropic)

First user: PIC staff and partners who look up a company and should see all of its plants. Check use on 2027-01-27.

This batch adds **16 plants** of 16 companies in 12 states, with 159 evidence rows. All 16 companies are new, and each enters with one plant. All start at tier C. None is in Ohio.

175 confirmed plants waited because the name on the OSHA filing is not the company's name as read on its website. On December 27 the owner ruled "Same name or same street" (SCHEMA 4.13, v1.24.12): such a plant may load when the two names match apart from the legal form, the town or a word for a plant, or when the company's own page shows the filed street and a second model family agrees that it is one company. The filed name is then listed as another name of the company.

## How the names were read

Google read 108 of the 175 on December 27: every plant that only the name still held, or that another filing at the street held, where the filing gives a company name. It saw the name as read, the filing's company field and plant field, the filed address, and words from the company's page. For each field it said whether the name is this very company, an owner, another firm, a label, or not settled.

It also got 19 wrong pairs, not marked as such: 11 owners, such as Curtiss-Wright for Everlube, and 8 strangers. It read none of the 19 as the same company.

[names.csv](names.csv) holds its 108 answers. The packets, the wrong pairs and the full answers are in the store, in `provenance/osha-plants-3-2026-12-27/`.

A plant loads only when Google read the filing's **company field** as this very company. Where the company field names an owner and only the plant field names the company, the plant waits.

**A name that the company's pages do not show does not count.** The first readers had seen the filing, and for some plants they gave the company a second name that came from it, such as "Reese Enterprises, Inc. (Astro Plastics)". Google was shown that name and matched the filing to it, so its answer proved nothing. A script now looks for every own name on the company's saved pages (`on_page` in names.csv). Where one is missing, the plant waits.

**A reader's no always stands.** A plant whose filed name Google read as an owner's, or could not settle, waits, also where a first reader had given the company the filed name. Where a second reading exists, that reading and the company's pages decide, whatever name the first reader gave.

**What the reviews took out.** An earlier version had 21 plants. Four left over their names: Astro Plastics, Darling Fibers, CMG Plastics and Geiger Automotive USA. Core Plastech left because the sentence that it makes plastic there stands only in a hidden comment in its page's code. The page reader now skips such comments. All 167 plants of batches 1 and 2 were looked up again that way, and every quote is still there.

## Why 159 still wait

[holds.csv](holds.csv) gives one line for each plant. A plant is counted once, at the first reason that decides it.

| Reason | Plants |
|---|---:|
| The Atlas already holds the company under a name that is not the filed one. The evidence gate must learn the rule first. Google read 44 of these 90 as the same company; for 6 of the 44 the company's pages do not show a name it relied on | 90 |
| New company; not read, because the plant also fails another test: no filing since 2024, no company name on the filing, a page that does not bear out the address, or a company that may already be held | 34 |
| New company; the names could not be tied to each other | 10 |
| New company; its pages do not show a name that the reading relied on | 10 |
| New company; the company field names an owner | 5 |
| New company; read as the same company, but the names differ and the page does not show the filed street, or the filing names one company of a group (Jamestown Container) | 4 |
| Another company name was filed at the street since 2024 | 4 |
| The company may already be held | 1 |
| The sentence that it makes plastic there is not on the page as shown | 1 |

## What each record rests on

- **Evidence:** only the plant's own OSHA Form 300A filing for 2024 (4 plants) or 2025 (12). It proves that the plant exists, its address, its industry code, that people worked there that year, and its size.
- **The company's name:** the name it goes by on its website. The filed name stands in `trade_names`, spelled as filed, typing errors included, with all-capital names put in ordinary letters, because the evidence quotes it. The company's note gives both. The filing does not show the head office, so every `hq_` field is blank and the company sits in `organizations_US.csv`.
- **Other addresses:** 3 of the 16 companies filed from other addresses since 2023. Their notes say that these are unchecked or not settled.
- **What it makes:** the industry code as filed, at grade C. No process, material or market is claimed.
- **Why it was chosen:** two Claude readers and OpenAI agreed, from the company's own website, that it runs a factory there and makes mainly polymer products. The ring they read is the ring of the filed code. The pages and quotes are in [packet.csv](packet.csv). They are the reason for choosing the plant, not evidence on the record.
- **Those pages, read again on December 27:** both quotes are still on the page for all 16, and the page shows the filed street for all 16.
- **County:** from an exact Census geocoder answer only. 4 of the 16 plants have none.
- **Size:** 15 of the 16 carry a headcount band.
- **Last activity:** the filing's year. OSHA inspected one plant later, on June 16, 2026 (Central States, McPherson), but prints its street another way ("US 81" for "81"), so the date tool does not use that inspection.

No existing row changes. The searches for repeats are those of batches 1 and 2. Any doubt is a hold.

## What changed in the shared scripts

- `scripts/osha_plants/pages.py` skips words inside a hidden comment, and looks up each name of `names.csv` on the saved pages.
- `scripts/osha_plants/build.py` reads `names.csv`, where a batch has one, and applies the rule.
- `scripts/osha_plants/check.py` tests the rule on the finished rows. It refuses a filed name that nobody read, one read as an owner's, a reading of another filing, a reading by the builder's own family, a name that is not in the reading, a different name whose page does not show the street, an own name that the first readers did not give or that the company's pages do not show, a record that lacks the name as filed, and any plant whose filed name a reader refused. It looks up every name on the saved pages again.
- Batch 2 still rebuilds byte for byte with the changed builder.

## Replay

`check.py` rebuilds the batch from the base commit, compares every byte, reads each cited row again from OSHA's files and each quote from the saved pages, and refuses planted errors. It does not pass without the store.

```
S=<the atlas store>
W=$S/raw/company-websites/2026-12-27-osha-plants
python3 -B tasks/osha-plants-3-2026-12-27/check.py --base <commit before this batch> --store $S/raw/osha/2026-11-22-archive-snapshot/raw/ita --pages $W-1 $W-1b $W-2 $W-3
```
