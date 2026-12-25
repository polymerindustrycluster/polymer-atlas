# New plants from lists the Atlas had not used

Built by: Claude (Anthropic)

First user: PIC staff who add plants to the Atlas. Check use on 2027-01-25.

**This is a review packet. Nothing here is in `data/` yet.** We read 1,628 rows from 21 public lists on December 24 and 25, 2026: state road supply lists, tire lists, recycling maps, layoff notices, state job announcements and federal
research awards. **89 plants are new to the Atlas and confirmed by two readers, Claude and OpenAI.** None can load until its web pages are saved in the Wayback Machine, which this machine cannot do.

**Confirmed means the plant and its work are shown on a page. It does not mean the plant is shown to run today.** For 53 of the 89 we found nothing dated 2025 or 2026. See "Does it still run?" below.

## Files

| File | Rows | What it holds |
|---|---:|---|
| [plants.csv](plants.csv) | 119 | One row per new plant: 89 VERIFIED, 30 STILL_UNCERTAIN with the fact that would settle each |
| [already_listed.csv](already_listed.csv) | 9 | Plants found here that another open list already holds |
| [status.csv](status.csv) | 58 | Plants with a closing or layoff notice, and what the evidence shows |
| [rows.csv](rows.csv) | 1,628 | Every row read and its verdict |
| [lists.csv](lists.csv) | 21 | Each list, its counts, and what its terms say |
| [sources.csv](sources.csv) | | Every page used, with the hash of our saved copy |
| [capture.csv](capture.csv) | 195 | The 136 pages to save in the Wayback Machine, with the words each must hold |

## The 1,628 rows

| Verdict | Rows | Meaning |
|---|---:|---|
| VERIFIED | 109 | 95 rows for the 89 new plants, and 14 status findings |
| DUPLICATE_OF | 231 | The Atlas holds the plant or its company |
| REJECT | 104 | The page shows no polymer plant (99), a notice about another plant (1), or a closed plant (4) |
| STILL_UNCERTAIN | 1,184 | Not settled. 142 of these are on the OSHA list of missing plants and are settled there |

**Repeats removed.** The 139 plant rows are 128 plants. We matched by street number and ZIP, then by company and town. 9 more were already on the OSHA list or in the December 25 packet, which leaves 119. None matched a plant the Atlas holds, or any
of the 4,491 plants on the OSHA list.

## New plants by list

A plant named by two lists counts under both, so this column adds up to more than 89.

| List | New plants confirmed |
|---|---:|
| EPA recycling map | 41 |
| Federal bargaining notices (FMCS) | 11 |
| Federal small business research awards (SBIR) | 11 |
| Federal tire plant codes (NHTSA) | 10 |
| Pennsylvania road supply list | 7 |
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
- OpenAI confirmed 95 of the 119. It read all of them, and confirmed 59 the first time. We narrowed the claim or found a better page for the other 60 and asked again, and for 5 of those a third time. `times_asked` shows which. After the owner's ruling we asked again about
  Reliance, PRET and Airbus without the state releases. OpenAI no longer confirmed PRET, which leaves 95. Later that day we asked again about two rows with new evidence, Liberty in Houston and Netafim in Fowler, and it confirmed both.
- After OpenAI's reading, we carried some street quotes on to the town and ZIP printed next to them, and added an address line from the same page to eight plants. No claim changed.
- We held six that OpenAI confirmed. Reliance has no open source for its address. A bus company filed with OSHA in 2025 for the street of K&R Truck Sales in Flint. The other four are in the next section.

## Does it still run?

`running_check` in `plants.csv` says what we found for each confirmed plant on December 25, 2026.

| `running_check` | Plants | What it means |
|---|---:|---|
| 2025 filing | 25 | A company filed injury data with OSHA for this place for 2025 |
| Dated page | 8 | A page dated June 2025 or later shows the plant or its company at work |
| Sale found | 3 | The business was sold or merged in 2022 or 2023. No closing was found |
| Nothing found | 53 | One web search found no closing, sale or move |

**"Nothing found" is not proof that a plant runs.** A small plant can shut with no news. We searched once for each, and most of the extra notes in this column come from the search results, not from a page we opened.

Four plants were confirmed before this check and are now held, because a source reports a closing or a move, or sources disagree:

- **PARC, Romeoville, Illinois.** Resource Recycling reported on January 24, 2018 that it planned to close and had filed to dissolve. No page says that the doors shut, and we found no OSHA filing for 2023 to 2025 and no benefit plan filing.
- **Synteen, Lancaster, South Carolina.** Its owner says production is moving to Fort Lawn and that Lancaster will become a warehouse.
- **East-Terra, Yorktown, Indiana.** Its own page, copyright 2015, gives Yorktown. Search results place it in Connersville.
- **Winco, Wabash, Indiana.** A sale listing, updated in March 2025, says the plant in this building ran until December 2023. It does not say whose plant. Winco calls the building its main warehouse, and may have moved in after the sale.

Read these with care:

- Pomp's in Allen Park and Denver filed for 2024 but not for 2025. Five other Pomp's retread plants filed for 2025.
- McCarthy in Carlisle rests on one 2023 article. US Plastics Recovery rests on a 2018 release, though its site carries news from January 2026.
- Genan sold its Houston tire recycling plant to Liberty in July 2026. The 2025 filing is Genan's. No page yet says whether Liberty still runs it.
- Nu-Pro in Wheeling was bought by Teknor Apex, which the Atlas holds as ORG-003024.

## Read this before landing a plant

- `street_from` is `public list only` on 5 confirmed plants. The page gives the town, not the street. 4 confirmed plants have no street.
- `what_it_makes` is the claim OpenAI confirmed against the whole page, so it can say more than the one quote shows. `processes_not_checked` is Claude's reading only. Check each process against the page before using it.
- `operator_note` marks plants where the filing and the page name different companies, or where a street needs a check. The Connersville, Indiana plant needs its operator settled first.
- `scope_question` marks plants that wait for the owner's answers below.

## Plant status

**No Atlas plant is shown to be closed.** 11 changes are proposed. Eight go to `unknown` under an owner ruling of December 25, 2026: a plant whose announced closing date has passed, with no source that says it closed, changes to unknown.

| Plant | Now | Proposed | Why |
|---|---|---|---|
| SITE-016511 Spartech, Muncie | active | unknown | Closing announced from December 23, 2025. It filed with OSHA for 2025 |
| SITE-006389 Letica (Berry), Lanett | active | unknown | Closing announced for July 1, 2025 |
| SITE-006155 Carestream, Windsor | active | unknown | Closing announced from April 26, 2024. It filed with OSHA for 2024 |
| SITE-004801 Elite Comfort Solutions, Newnan | active | unknown | Closing announced for August 14, 2026 |
| SITE-004718 FXI, Cornelius | active | unknown | Closing announced for June 20, 2023. It reported one worker and one hour for 2025 |
| SITE-004150 TemperPack, Reno | active | unknown | Closing announced for December 21, 2023 |
| SITE-006215 Associated Materials, Fife | active | unknown | Closing announced for January 13, 2025 |
| SITE-002766 Styropek (BVPV), Monaca | active | unknown | Shutdown announced for early 2026. It filed with OSHA for 2025 |
| SITE-003582 Denka, LaPlace | active | idled | EPA said on July 1, 2026 that the plant is "currently not operational" |
| SITE-012148 Spartech, Cape Girardeau | unknown | active | The company lists it and filed with OSHA for 2025 |
| SITE-000374 Garland, Cleveland | unknown | active | The company gives this address and filed with OSHA for 2025 |

- For Newnan, Cornelius, Reno and Fife, the closing date comes only from the public file of layoff notices. Find the state's own notice or a news page before landing those four.
- Four plants the Atlas does not hold have closed, so they are rejected. We searched the benefit plan filings (Form 5500) for all four.
  - Alpek in Reading, Pennsylvania (2026) and Eco2 Plastics in Riverbank, California (2009). Neither address has a filing.
  - Yokohama Tire in Salem, Virginia. A local station reported that it closed on March 18, 2026. Its owner is held as ORG-003096.
  - Evergreen Recycling in Clyde, Ohio. Argus reported on February 27, 2026 that it shut that week. Other reports from that week and March 15 still say it "will" or "plans to" close, with the last layoffs by April 24.
- The last two have filings at the address, but only for plan years that ended by December 31, 2025. The owner ruled on December 25, 2026 that a dated report of a closing counts when the closing comes after the plan year ends. A layoff notice alone
  still does not count. No other row was held only by a filing: Denka is idle, and no page says that Ozark Materials in Greenville, Alabama has shut.
- `notice_date` is the date of the layoff notice. Bargaining notices are leads only, so their dates are left out. For six rows, named in `check.py`, the dates come from the notice, the state's list or the article, not from the words quoted.
- `layoffs_or_closing_from` is the first layoff or closing date the notice gives. It is often the first layoff, not the closing. Evansville's notice starts on June 6, 2026, but the plant is to close on December 31.
- SITE-006255 (Rogers, Moosup) has a new operator. Griswold Products filed with OSHA there for 2023, 2024 and 2025.
- One status reject is a notice about another plant: Cooper Tire in Findlay. The other 99 rejects rest on what a page says about the company, and `rows.csv` gives the page and its hash. None of these 100 rests on a closing or a missing plant, so the Form 5500 check does not apply.
- Owens Corning in Toledo is not settled. Its only evidence is the bargaining notices, which are leads only.

## Questions for the owner

1. **Contract coaters.** Four confirmed plants coat other companies' goods with plastic. Do they belong in Ring 1? We recommend yes when the coating is a polymer and is cured on site.
2. **Mixed plants.** Electro-Coatings (metal plating and rubber rolls) and Pure Asphalt (asphalt products with polymer). We recommend yes for the first and no for the second.
3. **Aircraft plants.** Airbus in Kinston and DarkMoth in Sarasota make composite parts for their own aircraft. We recommend Ring 4 for Airbus and Ring 1 for DarkMoth.

## Not finished

- 245 FMCS notices that match a polymer word in the company name only.
- 72 Energy Department award recipients that our word filter left out.
- 85 tire plants and 47 scrap tire sites with no page that shows what they do.
- 321 small business award winners with no page that shows a plant.
- Indiana's job announcements. The state's terms bar copying, so we did not use them.
- 59 rows that a reader ruled out, but whose saved quote does not decide it, or whose page would not open. They stay STILL_UNCERTAIN.

The EPA map is finished. Of its 203 rows, 29 match an Atlas plant by address. We read the other 174: 157 with no match, 9 that match by name and town, and 8 that match by company only.
The source register counts the same 203 rows as 37 held and 166 not held. That is the 29 plus the 8, and the 157 plus the 9.

## Sources

The source register already held all 21 lists. This pull request changes four rows. In `econ-dev-announcements` it adds the North Carolina terms and marks Indiana as closed to us. It also records the owner ruling on that row and on `fmcs-f7-notices`, `wisdot-approved-products` and `eip-plastics-plants-inventory`.

## Check it

`python3 tasks/new-source-plants-2026-12-25/check.py` checks the counts here and in `AUDIT.md` against the tables, the verdict words, the hashes, the Atlas IDs, that each ZIP is in its state, and that grinding alone is Ring 3. It refuses contact details.
`--self-test` plants errors and expects each to be refused.

**The default run does not open any source.** An invented quote, OSHA record or reject quote passes it if the tables agree with each other. `--replay FOLDER` looks for each of them in the saved pages, which are not in this repository. It needs a folder with those pages and the
OSHA files, and finds each by its hash. We ran it on December 25, 2026 and it found all of them. Nothing in the check proves that a plant runs, or that its ring fits the work done there.

**What the hashes cover.** Most hashes in `sources.csv` cover our saved copy of the page. The 34 for the layoff notice file and the 3 for Form 5500 cover short text extracts that we made from those files, not the files themselves, so nobody can check them by downloading the source.
