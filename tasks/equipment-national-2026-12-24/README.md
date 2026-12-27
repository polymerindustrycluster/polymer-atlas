# Testing and pilot equipment outside Ohio

Built by: Claude (Anthropic)

Owner ruling 2026-12-24 opens every table and state. Claim `claude-code`. First user: a company looking for a lab that can test or run its material
when no Ohio lab can. Check use on 2027-01-24.

## Result

The merge commit of #707 says 2,572 instruments. The right number is 2,494: 78 were held before the merge.

The equipment table goes from 715 to 3,209 instruments and lines. The 2,494 new ones are at 77 hosts in 34 other states: universities, national labs, NASA, NIST, the
Army lab and two companies. No held row changed. Readers from two model families, Claude and OpenAI, accept every new row.

| State | Added | State | Added | State | Added |
|---|---:|---|---:|---|---:|
| Pennsylvania | 251 | Massachusetts | 116 | Michigan | 85 |
| California | 170 | Illinois | 115 | New York | 82 |
| Texas | 165 | Colorado | 111 | Three states with 80 each | 240 |
| Washington | 147 | New Jersey | 103 | 21 other states | 909 |

| Access, as the host states it | Rows |
|---|---:|
| Fee for service | 1,342 |
| Not stated | 989 |
| Collaboration | 158 |
| Internal only | 5 |

## Rule (SCHEMA sections 3.7 and 4.19)

- The host's own page names the instrument. [inputs.csv](inputs.csv) keeps the page and its words for every row, the words that state the access, and, where those do not
  show who may use it, the words that name outside users.
- "Fee for service" means a page states a charge for using the instrument or for the work it does: a fee, a rate, a quote or cost recovery. 23 of the 1,342 rows rest on a
  page that names a fee but does not say whether outside users can book it (20 at North Dakota State, 2 at Auburn, 1 at SUNY ESF). Their notes say so.
- A page that names outside users but no charge is "not stated". So is one that sells contract testing without a fee, such as Pittsburg State, TD Polymers and Troy Polymers,
  and one whose rates are printed for insiders only.
- "Fee for service" often does not mean a printed price. Many pages name a charge and tell the reader to ask.
- User facilities that take proposals and charge nothing for published work are "collaboration": 36 Oak Ridge rows and 7 Sandia rows, among others.
- A fee table must reach the instrument: by name, by type, or by a line that plainly covers it. If it does not, the row is "not stated". Washington State's composites
  center prices kinds of work and not machines, so most of its rows are "not stated" and the note names the rate.
- The access words cover the instrument or its facility. Often they are for the facility.
- One row per instrument or line as the page lists it. Some pages list a group as one line. No page proves a machine is running today.
- Classes follow the held table: ToF-SIMS is mass spectrometry, tip-based infrared is AFM, nanoindenters are hardness testers, servo-hydraulic frames are
  fatigue testers, and neutron instruments, O-PTIR, XPS and torque rheometers are `other_specified_in_notes`. That token covers 714 rows, and each note names the
  instrument.
- One servo-hydraulic frame, at Pittsburgh (EQP-001015), stays a universal tester because its page says static testing only. So does one Illinois line that lists
  servo-hydraulic and screw-driven frames together.
- HAAKE MiniLab and Xplore microcompounders are twin-screw. Where the host's page does not give the screw type, the note says so.
- Laser confocal profilers are optical microscopy. White-light and stylus profilers are "other", as in the held table. Rotational viscometers are rheometers. Viscometers
  that work another way, or whose page does not say, are "other".

## Who checked it

Twenty-eight Claude readers each took up to three hosts. A second set opened every page again, dropped 69 rows and added 330. The integrator then read every page
once more and matched every quote by script (4,044 in the final rows). Three pages needed another copy: one is drawn by JavaScript, one reset the connection and one answered 429.

Last, 60 rows drawn at random (seed 20261224) were opened live and read. 59 held. One did not: a UCLA printer was marked "fee for service" but the lab's rate table
leaves it out. The same lab had three more like it, and all four are now "not stated". That check also asked the page that had answered 429 once
more, which our own rule forbids; it answered normally.

A fresh Claude reviewer then found errors the sample had missed. 40 Oak Ridge rows and 20 North Dakota State rows were wrongly marked "fee for service". Every other
fee row was then checked for the same two faults. None had them, but the kept words for many rows did not name outside users, so better words from the host's pages replaced them. The review also
moved rows missing from rate tables to "not stated", held five entries that name no instrument, and fixed classes and names.

The same reviewer then checked the fixes and opened 40 more fee rows. It read 39, and one did not state a fee. The rule was tightened to require a charge on the page, and 27 rows that name outside
users but no charge moved to "not stated".

**OpenAI's model then read every row** against the page it cites, on December 25, 2026. It accepted 1,929 rows as built. For the other 643 it could not confirm something, was wrong itself, or could
not open the page. Claude readers opened each of those again and fixed it, found a better page, or dropped it, and OpenAI read the result. 565 of the 643 now stand, 441 of them changed. 78 are held
because the two readers still disagree or nothing settles the point. [readings.csv](readings.csv) records the reading of each row, and `check.py` refuses a row changed since. The OpenAI reader checked the
instrument, class, access and pages. It read our note only where the class is "other" or the note was needed to settle the row; the other notes were read by Claude alone. The instructions the OpenAI reader followed were written by Claude, the builder. It read the page text we saved, not the live site, and it did not review the code.

## The weakest evidence

- 39 NASA Langley rows: most instrument pages were last changed in 2016. Access is not stated.
- 16 Sandia rows are at the Center for Integrated Nanotechnologies, which Sandia and Los Alamos run together. The page does not say which site holds each instrument.
  The OpenAI reader accepted these 16 and refused 19 others on the same ground, which are held.
- 17 Penn College rows: six machines are named only in a 2025 news article, and others are a capability list.
- 27 University of Southern Mississippi rows from the polymer school rest partly on a 2020 list the school still links.
- 16 Kansas State rows rest their access on a rate sheet last updated in October 2014, and 7 Cal Poly rows on an order form dated November 2016.
- 3 Duke NMR rows rest on charges dated 2021-2022.
- 4 Army Research Laboratory rows come from a facilities book, not an equipment page.
- Drexel's rates were in effect through June 30, 2026.

## Holds

[holds.csv](holds.csv) lists every row left out, with the reason.

| Reason | Entries |
|---|---:|
| The two model families do not agree on the row | 78 |
| Dropped by the second reader | 49 |
| Real, but over the 40-row limit for each host, or a possible repeat | 49 |
| The site's robots.txt bars this reader | 42 |
| Page not read (403, 429 or a bot check), or it names no instrument | 12 |
| Marked down, paused or not yet running | 7 |
| The host's own pages disagree | 6 |
| The page names a method, service or building, and no instrument | 5 |

**This is not every instrument.** 43 hosts hit the 40-row limit. 27 have 40 rows now, and the others lost rows later. The University of North Carolina has no rows, because all 26 were on barred sites.
Terms of use pages were not read. Only robots.txt was.

## The Lab Finder

The finder said nothing false about Ohio, but an equipment listing showed no place at all, so a reader could not tell a lab in Akron from one in Seattle. Each listing now
says where the provider is based, and there is a State filter. The state is the listed site's, or the provider's where no site is stated.
Search also finds the provider's city. Testing services and dated scopes are held only for Ohio so far, and the finder says so when a reader picks a state that has none.

## Replay

`python3 tasks/equipment-national-2026-12-24/check.py --base <commit before this batch>`. Add `--write` to rebuild `data/equipment.csv`, or `--pages DIR` to re-read every quote in saved
pages. It refuses fourteen planted errors. [sources.csv](sources.csv) has the hash of each of the 754 pages.
Its test for "fee for service" is a loose word match: some word for an outside user and some word for a charge must appear in the kept words or our note (or, for outside users, the page address). It
catches a row with neither. It does not prove the page means what the row says. `--pages` looks for the quotes in our saved text and does not compare that text with the hashes.
