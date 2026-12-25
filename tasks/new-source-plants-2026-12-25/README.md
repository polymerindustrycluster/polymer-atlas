# New plants from lists the Atlas had not used

Built by: Claude (Anthropic)

First user: PIC staff who add plants to the Atlas. Check use on 2027-01-25.

**This is a review packet. Nothing here is in `data/` yet.** We read 1,628 rows from 21 public lists on December 24 and 25, 2026: state road supply lists, tire lists, recycling maps, layoff notices, state job announcements and federal
research awards. **93 plants are new to the Atlas and confirmed by two readers, Claude and OpenAI.** None can load until its web pages are saved in the Wayback Machine, which this machine cannot do.

## Files

| File | Rows | What it holds |
|---|---:|---|
| [plants.csv](plants.csv) | 119 | One row per new plant: 93 VERIFIED, 26 STILL_UNCERTAIN with the fact that would settle each |
| [already_listed.csv](already_listed.csv) | 9 | Plants found here that another open list already holds |
| [status.csv](status.csv) | 58 | Plants with a closing or layoff notice, and what the evidence shows |
| [rows.csv](rows.csv) | 1,628 | Every row read and its verdict |
| [lists.csv](lists.csv) | 21 | Each list, its counts, and what its terms say |
| [sources.csv](sources.csv) | | Every page used, with the hash of our saved copy |
| [capture.csv](capture.csv) | 200 | The 138 pages to save in the Wayback Machine, with the words each must hold |

## The 1,628 rows

| Verdict | Rows | Meaning |
|---|---:|---|
| VERIFIED | 113 | 99 rows for the 93 new plants, and 14 status findings |
| DUPLICATE_OF | 231 | The Atlas holds the plant or its company |
| REJECT | 110 | The page shows no polymer plant (104), a notice about another plant (2), or a closed plant (4) |
| STILL_UNCERTAIN | 1,174 | Not settled. 143 of these are on the OSHA list of missing plants and are settled there |

**Repeats removed.** The 139 plant rows are 128 plants. We matched by street number and ZIP, then by company and town. 9 more were already on the OSHA list or in the December 25 packet, which leaves 119. None matched a plant the Atlas holds, or any
of the 4,491 plants on the OSHA list.

## New plants by list

A plant named by two lists counts under both, so this column adds up to more than 93.

| List | New plants confirmed |
|---|---:|
| EPA recycling map | 44 |
| Federal bargaining notices (FMCS) | 11 |
| Federal small business research awards (SBIR) | 11 |
| Federal tire plant codes (NHTSA) | 10 |
| Pennsylvania road supply list | 8 |
| Texas road supply lists | 4 |
| State job announcements | 2 |
| Oregon recycling end markets | 3 |
| Ohio road supply lists | 2 |
| Michigan scrap tire list | 2 |
| Georgia scrap tire list | 1 |
| Inventory of U.S. Plastics Plants | 1 |

## How a plant was confirmed

- Every plant rests on a page that is not the list, usually the company's own site. Lists are leads only. `lists.csv` quotes the terms we could read and says which we could not.
- **Sources whose terms limit copying are leads only** (owner ruling, December 25, 2026). These are the FMCS notices, North Carolina's releases, and five sites marked "All Rights Reserved": Wisconsin's road lists, the plastics plant inventory, and the
  Tennessee, Alabama and Virginia releases. Nothing here is quoted from them except their terms, and `rows.csv` leaves out the company name on their unsettled rows.
- Four plants came from state job announcements. Two stay confirmed because other sources give the plant and its address: Premix in Dallas, North Carolina (its own site) and Airbus in Kinston (its own release and its OSHA filing). Two are held:
  Reliance Packaging in Aberdeen has no open source for its address, and PRET in Johnsonville has no open page that says which plastics it compounds there.
- A script found every web quote in the saved page. An OSHA quote is a labeled summary of one row in the OSHA file, found by its record number. We also tested 10 plants chosen at random: nine held as written. The tenth, Snider in Jacksonville, cited an article about another plant, so it now rests on the operator's OSHA filing.
- OpenAI read all 119. It confirmed 59 the first time. We narrowed the claim or found a better page for the other 60 and asked again, and for 5 of those a third time. `times_asked` shows which. After the owner's ruling we asked again about
  Reliance, PRET and Airbus without the state releases. OpenAI no longer confirmed PRET, which leaves 95.
- After OpenAI's reading, we carried some street quotes on to the town and ZIP printed next to them, and added an address line from the same page to eight plants. No claim changed.
- We held two that OpenAI confirmed: Reliance, and K&R Truck Sales in Flint. A bus company filed with OSHA for the Flint street in 2025.

## Read this before landing a plant

- `street_from` is `public list only` on 6 confirmed plants. The page gives the town, not the street. 5 confirmed plants have no street.
- `what_it_makes` is the claim OpenAI confirmed against the whole page, so it can say more than the one quote shows. `processes_not_checked` is Claude's reading only. Check each process against the page before using it.
- `operator_note` marks plants where the filing and the page name different companies, or where a street needs a check. The Connersville, Indiana plant needs its operator settled first.
- `scope_question` marks plants that wait for the owner's answers below.

## Plant status

**No Atlas plant is shown to be closed.** Four changes are proposed. The first waits for the ruling in question 1.

| Plant | Now | Proposed | Why |
|---|---|---|---|
| SITE-016511 Spartech, Muncie | active | unknown | The company announced a closing. No page says it closed, or that it ran after 2025. |
| SITE-003582 Denka, LaPlace | active | idled | EPA said on July 1, 2026 that the plant is "currently not operational" |
| SITE-012148 Spartech, Cape Girardeau | unknown | active | The company lists it and filed with OSHA for 2025 |
| SITE-000374 Garland, Cleveland | unknown | active | The company gives this address and filed with OSHA for 2025 |

- Four plants the Atlas does not hold have closed, so they are rejected. We searched the benefit plan filings (Form 5500) for all four.
  - Alpek in Reading, Pennsylvania (2026) and Eco2 Plastics in Riverbank, California (2009). Neither address has a filing.
  - Yokohama Tire in Salem, Virginia. A local station reported that it closed on March 18, 2026. Its owner is held as ORG-003096.
  - Evergreen Recycling in Clyde, Ohio. Argus reported on February 27, 2026 that it shut that week. Other reports from that week and March 15 still say it "will" or "plans to" close, with the last layoffs by April 24.
- The last two have filings at the address, but only for plan years that ended by December 31, 2025. The owner ruled on December 25, 2026 that a dated report of a closing counts when the closing comes after the plan year ends. A layoff notice alone
  still does not count. No other row was held only by a filing: Denka is idle, and no page says that Ozark Materials in Greenville, Alabama has shut.
- `notice_date` is the date of the layoff notice. Bargaining notices are leads only, so their dates are left out. For six rows, named in `check.py`, the dates come from the notice, the state's list or the article, not from the words quoted.
- `layoffs_or_closing_from` is the first layoff or closing date the notice gives. It is often the first layoff, not the closing. Evansville's notice starts on June 6, 2026, but the plant is to close on December 31.
- SITE-006255 (Rogers, Moosup) has a new operator. Griswold Products filed with OSHA there for 2023, 2024 and 2025.
- Two status rejects are notices about another plant: Cooper Tire in Findlay and Owens Corning in Toledo. The other 104 rejects rest on what the company's page says it does. None of these 106 rests on a closing or a missing plant, so the Form 5500 check does not apply.

## Questions for the owner

1. **A closing date that has passed.** Should a plant go from `active` to `unknown` when its announced closing date has passed and no page says it closed? We recommend yes, with a dated note. It would cover Muncie, Lanett, Windsor, Newnan, Cornelius,
   Reno, Fife and Monaca.
2. **Contract coaters.** Four confirmed plants coat other companies' goods with plastic. Do they belong in Ring 1? We recommend yes when the coating is a polymer and is cured on site.
3. **Mixed plants.** Electro-Coatings (metal plating and rubber rolls) and Pure Asphalt (asphalt products with polymer). We recommend yes for the first and no for the second.
4. **Aircraft plants.** Airbus in Kinston and DarkMoth in Sarasota make composite parts for their own aircraft. We recommend Ring 4 for Airbus and Ring 1 for DarkMoth.

## Not finished

- 245 FMCS notices that match a polymer word in the company name only.
- 72 Energy Department award recipients that our word filter left out.
- 85 tire plants and 47 scrap tire sites with no page that shows what they do.
- 321 small business award winners with no page that shows a plant.
- Indiana's job announcements. The state's terms bar copying, so we did not use them.
- 54 rows that a reader ruled out, but whose saved quote does not decide it. They stay STILL_UNCERTAIN.

The EPA map is finished. Of its 203 rows, 29 match an Atlas plant by address. We read the other 174: 157 with no match, 9 that match by name and town, and 8 that match by company only.
The source register counts the same 203 rows as 37 held and 166 not held. That is the 29 plus the 8, and the 157 plus the 9.

## Sources

The source register already held all 21 lists. This pull request changes four rows. In `econ-dev-announcements` it adds the North Carolina terms and marks Indiana as closed to us. It also records the owner ruling on that row and on `fmcs-f7-notices`, `wisdot-approved-products` and `eip-plastics-plants-inventory`.

## Check it

`python3 tasks/new-source-plants-2026-12-25/check.py` checks the counts, the verdict words, the hashes and the Atlas IDs, and refuses contact details. `--self-test` plants errors and expects each to be refused.
