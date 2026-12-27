# Trade show refresh, December 24, 2026

Built by: Claude (Anthropic)

Owner ruling 2026-12-24 opens every table. Claim `atlas-shows-1224`. First user: a PIC member deciding which 2027 shows to attend and who will be there.
Check use on 2027-01-24.

## Result

The merge commit of #706 says 330 listings and 72 series. The right numbers are 322 and 70: ten were held before the merge.

- **322 new participation rows** at 22 show series: 112 speaker, 112 exhibitor, 71 attendee and 27 sponsor rows. They name 213 organizations, and 95 of
  those had no show row before. 56 rows are for 35 organizations based in Ohio. The table goes from 1,624 to 1,946 rows. Readers from two model families,
  Claude and OpenAI, accept every new row and every series change. They do not both accept the corrected row, EVP-000479, below.
- **70 of 98 show series** were read again on a current organizer page. The other 28 keep their old date.
- **60 next editions** were found. 57 have dates and are ready to use; Carbon Fiber (EVT-000074) has a city, Baltimore, but no dates yet, and the second reader
  did not confirm two (EVT-000036 and EVT-000049). They are in [next_editions.csv](next_editions.csv), not in the data tables.
- **One wrong row corrected.** EVP-000479 said Hexion had booth 412 at the 2026 ASC show. The organizer's list gives booth 412 to Momentive and never prints Hexion.
  The match of that name to MPM Silicones LLC is still open for the owner.
- **299 company listings held**, each with its reason.

| Show | Year | Rows added |
|---|---|---:|
| ASC Annual Convention & EXPO | 2026 | 95 |
| Adhesion Society Annual Meeting | 2027 | 40 |
| ASC Annual Convention & EXPO | 2025 | 36 |
| SPE Annual Blow Molding Conference | 2025 | 23 |
| SPE Color and Appearance Conference | 2026 | 21 |
| Innovation and Emerging Plastics Technologies Conference | 2026 | 16 |
| Molding Conference | 2026 | 11 |
| Extrusion Conference | 2026 | 11 |
| 17 other editions | | 69 |

## Rule (SCHEMA section 4.12)

- The organizer's own list names the company. [inputs.csv](inputs.csv) keeps the page and its words for every row.
- The printed name must equal the legal name on one Atlas record, apart from suffix, punctuation or a short form the same page settles. The note on each
  row says which. Four trade names were kept, on five rows, because an earlier harvest had already matched them to the same record.
- A speaker row records the employer printed beside a talk. No person is recorded.
- A list published before a show proves a listing on that date, not attendance. This covers the 66 ASC attendee rows, dated March 18, 2026, and all 2027 rows.
- SCHEMA has no place for the date of a next edition: section 4.12.1 rules out a date field, and section 4.12.2 points to the linked conferences repo. That
  repo was not open to this session, so next_editions.csv is written as input for it. For 14 series that move between cities, the announced city was added to
  the geography note, which section 4.12.1 allows.

Four notes were wrong and are corrected in [series_updates.csv](series_updates.csv) and [corrections.csv](corrections.csv): the Hexion row, the 2027 PiNO
date (February 22, not 19), the fall 2026 Michigan Rubber Group meeting (November 11, not 18) and the 2026 Blow Molding city (Wheeling, not Chicago).

## Holds

[holds.csv](holds.csv) has every one.

| Reason | Listings |
|---|---:|
| Dropped by the second reader | 59 |
| Bare group name; the Atlas record is the group's US company | 51 |
| JEC World: the site's terms could not be read | 48 |
| Matches only a stored trade name | 31 |
| One sponsor list for several co-located shows | 25 |
| AMI 2027: names from a teaser on the show home page | 24 |
| Show abroad and no company country printed | 11 |
| ACS Group and its brands in one listing | 11 |
| Short form that nothing on the page settles | 10 |
| AMPP: the host's terms bar republishing | 9 |
| Record unclear, legal form differs, inferred, already covered, or opening remarks only | 12 |
| The Claude and OpenAI readers do not agree | 8 |

Of the 28 series not refreshed, 16 had a page that refused the request or could not be read, 4 are on sites whose robots.txt bars our crawler, 1 is on a site
whose terms bar robots, 2 wait for the owner, 3 have a page that does not support a refresh, and 2 were not confirmed by the second reader. An unread page says nothing about the show.

Three of the four robots.txt sites (EVT-000037, EVT-000080 and EVT-000095) were read before the bar was noticed. Nothing from those pages is used.

## Owner questions

1. **Global FilmTech Forum.** AMI's page says one new event, June 1-3, 2027 in Savannah, "brings together the flexible packaging and recycling, polyethylene
   film, and stretch and shrink film industries for the first time". The Atlas holds two of the old series: EVT-000056 (Stretch and Shrink Film) and EVT-000070
   (Polyethylene Films). AMI says Polyethylene Films "will no longer run as a standalone event". Recommended: add one series for the Forum and mark both old rows
   merged into it. Nothing was changed. Three sponsors (Ampacet, ExxonMobil, Milliken) wait on the answer.
2. **Robots.txt and site terms.** This batch held 48 JEC rows, 9 AMPP rows and 5 series (4 for robots.txt, 1 for site terms) because of site terms or robots.txt. Two earlier rulings point the other
   way: November 6 (public exhibitor lists may be read "even where robots.txt or a platform's terms say otherwise") and November 24 ("ignore robots.txt"). If
   they apply here, those rows can be released from the saved packets. The bare-name rule would still apply to the JEC names.
3. **Momentive.** The Atlas holds it as MPM Silicones LLC, with "Momentive Performance Materials" as a trade name. Should that name count as a match? If yes, two
   more ASC rows can be added (2026 attendee, 2025 exhibitor); they are held as trade-name matches. If no, EVP-000479 needs another home. The Hexion record,
   ORG-000880, still stores the trade name "Momentive Performance Materials Holdings LLC", which may be how the wrong match was made. It was not changed.
4. **Vinyl Week.** The organizer says that in 2027 VinylTec (EVT-000048) joins the Vinyl Sustainability Summit and the Vinyl Compounders Conference in Vinyl
   Week (EVT-000065) "for the first time". Is this one series or three? Both rows carry the sentence; nothing was merged.

## Who checked it

Nine Claude readers each took a group of shows. A second set of nine tried to refute every row and dropped 59. This session then compared each row with the
Atlas and with earlier holds, and held 232 more. A script found the words for every row, series and next edition on the saved pages.
A later Claude review found defects in this batch, and they were fixed.

OpenAI's model then read all 330 rows and 72 series changes on December 25, 2026 and could not confirm 48 of them. A Claude reader opened those again. OpenAI then confirmed 38, fourteen of
them with an added page, which the table cites too. Ten are held: four PTXPO sponsors shown only as logos, one university with no campus named, one sponsor shown only in a picture (PCS), two
sponsors on a sheet that does not name the conference (EVP-001880, EVP-001881), and two series. For the series, OpenAI judged only the new words; the older words in each note were in the Atlas before. The
instructions it followed were written by Claude.

The weakest evidence:

- EVP-000479 now rests on a trade-name match that earlier passes held for review elsewhere.
- EVP-001662 and EVP-001661 credit Big 3 Precision Products for a booth shared with Hallink.
- EVP-001657 credits ENTEK International for a talk listed under ENTEK Manufacturing LLC.
- EVP-001862 matches "Harwick Standard", though its logo links to a different web address than the one on the record.

Three older rows may carry the same Hexion mistake: EVP-000102, EVP-000188 and EVP-000423 (Silicone Expo 2024). None records the name the list printed, and the
lists were not read in this session. EVP-000631 does record "Hexion" and looks right.

PPXXIII 2027 (EVT-000069) has two cities in the table: EVP-001332 to EVP-001335 say The Woodlands, and the four new rows and five older ones say Houston. The
older rows were not changed.

The usual timing on three series disagrees with the announced 2027 dates: Vinyl Week (early December; October 26-28), AMI Fire Retardants (May; June 23-24) and
ANTEC (March-April; May 3-7). SCHEMA 4.12.1 makes that field the usual timing, not the next date, so one edition does not change it.

Web addresses that look out of date, not changed: ptxpo.com and k-online.com now redirect (plasticstechnologyexpo.com, k-expo.com), and the EVT-000059 page is a
recording from 2024. Cimbar Performance Minerals has two active records, ORG-003788 and ORG-003294.

## Check

```sh
python3 -B tasks/trade-show-refresh-2026-12-24/check.py --base <commit before this change>
```

It replays both tables and refuses eleven planted errors. `--pages <folder>` also re-reads every quote in saved page text. [sources.csv](sources.csv) has the
checksum of each of the 100 pages.
