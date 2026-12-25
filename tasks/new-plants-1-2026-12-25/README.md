# New plants from OSHA's yearly injury filings, batch 1

Built by: Claude (Anthropic)

Claim `atlas-new-plants-1-1225`. First user: PIC staff and partners who look up a company the Atlas holds and should see all of its plants. Check use on 2027-01-25.

This batch adds **26 plants** of 19 companies the Atlas already holds, in 19 states, with 207 evidence rows. No company is new. All 26 plants start at tier C.

It is small because most confirmed plants needed one of two rule changes. The owner approved both on December 25, and their plants come in the next batches, once the evidence gate has the new rules.

| Step | Plants |
|---|---|
| Listed by OSHA, not matched to the Atlas, read by two Claude readers | 4,491 |
| Both readers call it a polymer plant | 1,587 |
| Repeats taken out | 108 |
| Read by OpenAI | 1,172 |
| Confirmed by OpenAI | 566 |
| Added here | 26 |

## Why 1,561 plants wait

| Reason | Plants |
|---|---|
| OpenAI did not confirm it | 412 |
| No saved page on the company's own website says what it makes and where (news, state permits, Wikipedia or a parent's site instead). Not sent to OpenAI | 279 |
| **Rules 1 and 2.** New company, and the name field holds a plant label | 136 |
| **Rule 2.** Held company, but the filing's name field holds a plant label such as "Plastipak- Alsip" | 115 |
| Repeats: two listed filings for one address, or a plant the Atlas holds | 108 |
| **Rule 1.** New company outside Ohio: the evidence gate has no passing route | 104 |
| The ring as read differs from the ring of the filed code (also in `data/inclusion_log.csv`) | 97 |
| No filing since 2024, so nothing shows the plant running | 85 |
| The filed name is not on the held company's record (a subsidiary, a brand or an old name) | 81 |
| The company may already be held under another name or the same website | 37 |
| No filing found at the street | 30 |
| The quote carries a phone number or email | 25 |
| A reader's note or a layoff notice mentions a closing, layoff or shutdown, even one the reader discounted | 20 |
| Another company also files at the address | 19 |
| Other reasons, one line each in `holds.csv` | 13 |

A plant is counted once, at the reason that decides it. The plants under Rule 1 and Rule 2 passed the repeat search by address, town and name, their filed industry code agrees with the readers, and OpenAI confirmed them. The remaining tests run when they load, so each count is an upper limit.

**Rule 1.** SCHEMA asks every company record to carry evidence, but the gate accepts a filing for a company only when all of its plants are in Ohio. Approved change: a new company in any state may carry its evidence from the filing for its one plant.

**Rule 2.** OSHA's form has a company field. SCHEMA 4.13 lets it prove a plant's size and nothing else. Approved change: it may also prove that a new plant exists, when the address matches, the plant field holds only a label, and no other company files there.

## What each record rests on

- **On the record:** only the company's own OSHA Form 300A filing, for the plant's existence, address, industry code, activity and size. The company's name must be in the establishment field and the filing must be for 2024 or 2025.
- **Why it was chosen:** two Claude readers and OpenAI read the company's own website, and agree that it runs a factory there and makes mainly polymer products. The pages and quotes are in `packet.csv`.
- **Not on the record:** no process, material, market or website. SCHEMA 4.22 wants an archived copy of each web page, and archive.org cannot be reached from this machine. `packet.csv` keeps the pages, the quotes and what was read as the reason for choosing each plant. None of it is evidence or a value on a record until the pages are archived.
- **Industry:** the filed code with the Census Bureau's title. OSHA's own product phrase stays in `filings.csv`: it is a pick from a list, and calls one bottle plant "Awnings".
- **County:** from an exact Census geocoder answer only. 9 of the 26 plants have none (Silgan Plastics - Seymour, IN, Pmc Smart Solutions - Shelbyville, IN, Future Foam - East Providence, RI, Dura-Line - Mountain Grove, MO, Dura-Line - North Salt Lake, UT, Corvac Composites - Morgantown, KY, Cresline Plastic Pipe - Corsicana, TX, Penn Compression Moulding - Smithfield, NC, Crown USA - Foley, AL). None is in Ohio.
- **Derived flags:** Corvac Composites, Alltrista Plastics and Placon gain `national_footprint`, set by `scripts/derive_tier1.py`.
- **Last activity:** December 31 of the filing's year, written by `scripts/derive_last_activity.py`, which now reads [supplement_ita.csv](supplement_ita.csv).
- **Size:** 25 of the 26 plants carry a headcount band.

## Searches run for repeats

- **House number** with the ZIP or town, with spelling, direction and unit differences allowed for.
- **Names in the same town:** the plant's, the company's, its parents' and its former names. A name that is only a town, a state or a trade word never counts as a match.
- **`scripts/atlas.py dedupe-check`**, all five steps (website, name, notes, street, town), for each plant that got that far: 335 searches, in `dedupe.csv`.
- **Other lists:** this batch against itself, against `tasks/plants-and-owners-2026-12-25`, and against the 93 plants of pull request 723 (`tasks/new-source-plants-2026-12-25`).

Any doubt is a hold. One held record looks wrong and was left alone: ORG-001115 (Silgan Plastics) lists "Plastics" as a trade name.

## Files

- [packet.csv](packet.csv): the plants, with the pages and quotes that chose them.
- [holds.csv](holds.csv): every listed plant not loaded, its verdict, the reason, and the fact or ruling that would settle it.
- [checked.csv](checked.csv): the readers' verdicts, in the words of AGENTS.md: 1,587 VERIFIED, 2,439 STILL_UNCERTAIN, 336 REJECT, 129 DUPLICATE_OF. A plant that a reader thought had closed is STILL_UNCERTAIN: nothing is closed here.
- [filings.csv](filings.csv), [geo_request.csv](geo_request.csv), [geo_response.csv](geo_response.csv), [queued.csv](queued.csv): the filings at each address, the geocoder's question and answer, and the overlap with the other list.
- [site_rows.csv](site_rows.csv), [evidence_rows.csv](evidence_rows.csv), [organization_rows.csv](organization_rows.csv) (empty in this batch), [dedupe.csv](dedupe.csv), [inclusion_rows.csv](inclusion_rows.csv) (97 borderline calls).
- [sources.csv](sources.csv): source ids `osha-ita-300a` and `company-websites`, with the address, SHA-256, size and date of the three OSHA files and 1,665 saved pages.

The raw pages are in tonight's delivery bundle, not yet in the NAS. The three OSHA files are the ones already sealed in the raw store.

## Replay

`check.py` rebuilds the batch from the base commit, compares every byte, reads each cited row again from OSHA's files, and refuses planted errors.

```
python3 tasks/new-plants-1-2026-12-25/check.py --base <commit before this batch> --store <folder with OSHA's files>
```

For the next batch, copy the two scripts to a new folder. `collect` skips any plant that a merged batch loaded. The gate is asked again for each plant, so Rule 1's plants pass once the rule changes. Rule 2 also needs a change in `choose()`.
