# Join 18 company records that were one plant of a company the Atlas already holds

Built by: Claude (Anthropic)

First user: PIC staff and partners who look up a company and should find it once, with all its plants. Check use on 2027-01-27.

On the public site Parker Hannifin stood three times, and one company was called "Salt Lake City". Someone had loaded a plant list and taken each plant's label for a company. This change joins 18 such records to the company they belong to. **No record is deleted.** Each repeat stays, marked `merged`, and points to the company that stays. Its plant moves there.

## The proof

Each repeat holds one plant. OSHA's Form 300A filing for that plant names the company in its own field, apart from the plant's label. [packet.csv](packet.csv) gives, for each pair, the latest filing at the plant's street whose company field is a name that the Atlas holds for the company that stays.

- The year is 2025 for 15 pairs, 2024 for 2 (Parker Hannifin in West Valley City, PPC in Payson) and 2023 for 1 (Donaldson in Ivyland; its later filings leave the company field blank and call the plant "Donaldson - Ivyland").
- Names are compared without the legal form: "Altium Packaging LP" and "Altium Packaging" are the same name.
- PPC's 2024 filing at Payson gives "PPC FLEX, LLC", which the Atlas holds as another name of PPC Flexible Packaging. Its plant label is "TEMKIN INTERNATIONAL INC". The 2023 filing names PPC Flexible Packaging, LLC and labels the plant "PPC Flexible Packaging - Payson". The 2025 file that we hold has no filing there.
- MI Windows: the repeat ends in "LLC", the company in "Inc.", and the filing gives neither. Both records cite the company's one website, which has a page for each plant.
- `other_companies_there` lists every other company name filed at the street since 2023, with its year. One pair has any: "Parker Hannifin EPS Division" (2023 and 2025, the division's own name). The list misses a filing that spells the street another way. The review found one: Swire Coca-Cola files at Western Container's street in Salt Lake City, where the Atlas has run the town into the street. Western Container files there under its own name too.

**A second reader.** A filing can also name the owner of a separate company. So Google read 26 pairs without seeing which were in doubt: the 20 that the filings supported, and six wrong ones (such as Cooper Tire and Goodyear, or Stryten Lampeter and Stryten Energy, which we had already left out). It called 19 of the 20 one company, and none of the six. The wrong pairs came without a plant label, so they were easier to tell. It called Dart Container Corp. of Pennsylvania a company of its own, so that pair stays apart. OpenAI's review took out one more that Google had accepted: VRC Engineered Solutions in Coeur d'Alene. The filing gives only the shared trade name, and [the plant's certificate](https://www.vrc-es.com/_files/ugd/9c9d33_17fd560187214979b5563b2848de9947.pdf) names Sound Plastics LLC, not Vanseal Corporation. [readings.csv](readings.csv) holds every answer. The two Parker Hannifin records are divisions, Chomerics and EPS, not legal companies.

## What changes

| Table | Rows |
|---|---:|
| `organizations`: repeats marked `merged`, with the filing added to `sources` | 18 |
| `organizations`: companies that stay, a note added | 17 |
| `organizations`: of those 17, `tier1_qualifier` gains `national_footprint` (ISCO, Liberty Tire, Blue Diamond) by `derive_tier1.py` | 3 |
| `organizations`: state counts in `tier1_qualifier_basis` refreshed by the same script: 6 of the 17, and 9 other companies whose count was already out of date | 15 |
| `sites`: plants moved | 18 |
| `registry_links`: links that follow their plant ([REMOVALS.csv](REMOVALS.csv)) | 3 |
| `relationships`: generated `merged_into` edges | 18 |

No evidence row or capability row is added or changed. The rows about a repeat stay with it, and so do two registry links that name no plant (Homeland Vinyl in Utah, Liberty Tire in Ogden). Industry codes, descriptions and websites on a repeat stay on its row and are not copied.

## Left alone

- Dart Container Corp. of Pennsylvania: the second reader took it for a legal company of its own.
- Stryten Lampeter LLC, Vaupell Molding & Tooling, Inc. and Knf Corp.: the filing names a company we hold, but each may be a legal company of its own.
- VRC Engineered Solutions in Coeur d'Alene: see above.
- Crayola: OSHA spells the street another way, so the script found no filing; not looked at further. New Pig: no filing found.
- G & T Industries: a check in November left it open.
- Records with a wrong name and no second record (Novares, Finzer Roller, Brentwood, SpillTech and others). They need a new name, not a join. ATLAS-84 lists them.

## Replay

```
python3 -B tasks/join-repeats-2026-12-27/check.py --base <commit before this change> --store <the atlas store>/raw/osha/2026-11-22-archive-snapshot/raw/ita
```

The check reads OSHA's files again, rebuilds `data/` from the base commit, compares every byte, and refuses planted errors.
