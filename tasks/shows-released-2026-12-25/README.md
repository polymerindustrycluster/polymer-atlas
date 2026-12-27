# Show rows released by the owner, December 25, 2026

Built by: Claude (Anthropic)

Claim `atlas-shows-released-1225`. First user: a PIC member deciding which 2027 shows to attend and who will be there. Check use on
2027-01-25.

## The owner rulings

1. **"Add the rows."** The [December 24 refresh](../trade-show-refresh-2026-12-24/README.md) held 57 listings only over
   robots.txt or site terms (owner question 2 there). AMPP's bar automated readers. JEC World's terms could not be read, so nobody knows whether they do.
   The owner released all 57 on 2026-12-25. Every other rule still applies.
2. **"One new show."** Add the Global FilmTech Forum and mark the two older AMI film shows as merged into it. Their history stays (owner question 1, 2026-12-25).
3. **"Rule change: ignore robots.txt."** That ruling of 2026-11-24 covers four series pages that the refresh had held for robots.txt: EVT-000037, EVT-000044,
   EVT-000080 and EVT-000095. "Add the rows" does not cover them. A fifth series, EVT-000025, was held for the site's terms; it stays held and nothing in its row changes.

## Result

- **47 participation rows**, EVP-001962 to EVP-002008. The table goes from 1,946 to 1,993. They name 47 organizations; 13 had no show row before.
- **One new series**, EVT-000099, Global FilmTech Forum: June 1-3, 2027, Savannah. EVT-000056 (Stretch and Shrink Film) and EVT-000070
  (Polyethylene Films) are marked `merged` into it and keep their rows.
- **LSR Conference (EVT-000044) is marked closed.** Its organizer, in Akron, says it "has hosted its last conference". The December 24
  refresh did not open that site, because its robots.txt bars crawlers.
- **Three series read again:** EVT-000037, EVT-000080 and EVT-000095. No fact changed.

| Show | Released | Added | Still held |
|---|---:|---:|---:|
| JEC World 2027, exhibitors | 48 | 39 | 9 |
| AMPP Annual Conference + Expo 2027, exhibitors | 9 | 5 | 4 |
| Global FilmTech Forum 2027, sponsors that waited on ruling 2 | 3 | 3 | 0 |
| Series read again | 5 | 4 | 1 |

## The rule for a name

As on December 24, the printed name must equal the legal name on one Atlas record, apart from suffix, punctuation or a short form that the same page settles.
JEC's page carries a street address or ZIP code for each exhibitor. That settles 10 short forms, such as "EASTMAN" at 779 Washington Street, Buffalo.
A name that matches only a stored trade name stays held even where the street matches, because owner question 3 of December 24 is still open.

| Still held | Listings |
|---|---|
| Matches only, or nearly, a stored trade name | Airtech, ATC Manufacturing, Concordia Engineered Fibers, ST Engineering MRAS, Stoner Molding Solutions, Trelleborg Sealing Solutions, Nalco Water |
| Short form that nothing on the page settles | Argosy, AXEL, PPG, Induron |
| Bare group name | Albany |
| The two model families do not agree | University of Dayton Research Institute |
| Series page shows no edition after November 2026 | Global Plastics Summit (EVT-000025) |

[HELD.csv](HELD.csv) gives the reason for each.

## Weakest evidence

- CoreLite's JEC address is in Dallas and the record is in Miami. CoreLite's own site announces the same booth, Hall 5 N01.
- JEC's addresses for Lindau Chemicals, Magnum Venus Products and ReForm Composites are not the ones on the record. The full names match, and
  each address is in the same area.
- Blueshift: the list prints 5 Spencer Rd and the record has 5 South Spencer Road, in the same ZIP code.
- Rumford and Ohio University are printed with a second name after a slash.
- Stanford University is listed at JEC with no booth.
- The three Forum sponsors are named only in the text behind their logos. Of the other seven, five carry no name, and Elsewedy and SML are not in the Atlas.
- All of these are lists published before the show. They prove a listing on December 27, 2026, not attendance.
- The AMPP floor plan page loads its list separately, so opening the list's own address in a browser may show nothing.

## Not decided here

- LSR: the organizer's pages do not say whether someone else will take the conference over. The status date is the day the pages were read.
- AMI's third merged event, Flexible Packaging Innovation and Recycling, was never in the Atlas. It is named in the Forum's row. AMI also lists a European
  Stretch and Shrink Film event; it is not part of EVT-000056.
- The trade show page on the site does not show a series' status, so a merged or closed series still appears there with its past editions.

[next_editions.csv](next_editions.csv) has the dates of four coming editions for the conferences repo. SCHEMA 4.12.1 allows no such field here.

## Sources and captures

`trade-show-exhibitor-lists` in the source register, which now carries the rulings. [sources.csv](sources.csv) lists the 16 saved pages with checksums. All were read on
December 27, once each, with a generic client name, and are in the shared store. The first copies, read December 24 and 25, never reached the store. Every quote was still
there. The AMPP list came back byte for byte the same; its page asks for it with a form, so the reader sent that form. No page refused a request.

No public archive copy is needed. SCHEMA 4.22 covers the evidence tables; a participation row and a series row carry their own source.

## Check

```sh
python3 -B tasks/shows-released-2026-12-25/check.py --base <commit before this change> --store <folder that holds raw/>
```

It replays both tables, accounts for every released listing and held series, finds each quote on its saved page as whole words, the new series' own quotes included, and
refuses planted errors.
