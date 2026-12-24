# Testing and pilot equipment outside Ohio

Built by: Claude (Anthropic)

Owner ruling 2026-12-24 opens every table and state. Claim `claude-code`. First user: a company looking for a lab that can test or run its material
when no Ohio lab can. Check use on 2027-01-24.

## Result

The equipment table goes from 715 to 3,292 instruments and lines. The 2,577 new ones are at 77 hosts in 34 other states: universities, national labs and
two companies. No held row changed.

| State | Added | State | Added | State | Added |
|---|---:|---|---:|---|---:|
| Pennsylvania | 252 | Massachusetts | 127 | New Jersey | 103 |
| California | 170 | Michigan | 118 | New York | 82 |
| Texas | 166 | Illinois | 116 | Four states with 80 each | 320 |
| Washington | 149 | Colorado | 113 | 20 other states | 861 |

| Access, as the host states it | Rows |
|---|---:|
| Fee for service | 1,590 |
| Not stated | 750 |
| Collaboration | 182 |
| Members | 32 |
| Internal only | 23 |

## Rule (SCHEMA sections 3.7 and 4.19)

- The host's own page names the instrument. [inputs.csv](inputs.csv) keeps the page and its words for every row, and the words that state the access.
- "Fee for service" means the host offers the work, or prints rates, to outside clients. It does not always mean a price is printed. A page that only says a
  lab is open to industry, or whose fees are not marked for outsiders, is "not stated". That moved 81 rows down from what the first readers proposed.
- The access words cover the instrument or its facility. Often they are for the facility.
- One row per instrument or line as the page lists it. Some pages list a group as one line. No page proves a machine is running today.
- Classes follow the held table: ToF-SIMS is mass spectrometry, tip-based infrared is AFM, nanoindenters are hardness testers, servo-hydraulic frames are
  fatigue testers, and neutron instruments, O-PTIR, XPS and torque rheometers are `other_specified_in_notes`. That token covers 702 rows, and each note names the
  instrument.

## Who checked it

Twenty-eight Claude readers each took up to three hosts. A second set opened every page again, dropped 69 rows and added 330. The integrator then read every page
once more and matched all 4,404 quotes by script. Three pages needed another copy: one is drawn by JavaScript, one reset the connection and one answered 429.

Last, 60 rows drawn at random (seed 20261224) were opened live and read. 59 held. One did not: a UCLA printer was marked "fee for service" but the lab's rate table
leaves it out. The same lab had three more like it, and all four are now "not stated". That check also asked the page that had answered 429 once
more, which our own rule forbids; it answered normally. No reviewer from another model family has read this batch.

## The weakest evidence

- 40 NASA Langley rows: most instrument pages were last changed in 2016. Access is not stated.
- 27 Sandia rows are at the Center for Integrated Nanotechnologies, which Sandia and Los Alamos run together. The page does not say which site holds each instrument.
- 17 Penn College rows: six machines are named only in a 2025 news article, and others are a capability list.
- 27 University of Southern Mississippi rows from the polymer school rest partly on a 2020 list the school still links.
- 4 Army Research Laboratory rows come from a facilities book, not an equipment page.

## Holds

[holds.csv](holds.csv) lists every row left out, with the reason.

| Reason | Entries |
|---|---:|
| Dropped by the second reader | 49 |
| Real, but over the 40-row limit for each host, or a possible repeat | 49 |
| The site's robots.txt bars this reader | 42 |
| Page not read (403, 429 or a bot check), or it names no instrument | 12 |
| Marked down, paused or not yet running | 7 |
| The host's own pages disagree | 6 |

**This is not every instrument.** 43 hosts stopped at the 40-row limit. The University of North Carolina has no rows, because all 26 were on barred sites.
Terms of use pages were not read. Only robots.txt was.

## The Lab Finder

The finder said nothing false about Ohio, but an equipment listing showed no place at all, so a reader could not tell a lab in Akron from one in Seattle. Each listing now
says where the provider is based, and there is a State filter. The state is the listed site's, or the provider's where no site is stated.

## Replay

`python3 tasks/equipment-national-2026-12-24/check.py --base <commit before this batch>`. Add `--write` to rebuild `data/equipment.csv`, or `--pages DIR` to re-read every quote in saved
pages. It refuses nine planted errors. [sources.csv](sources.csv) has the hash of each of the 771 pages.
