# Ohio testing and pilot equipment, wave 3

Built by: Claude (Anthropic)

Owner ruling 2026-12-24 opens every table. Claim `atlas-equipment-wave-3-1224`. First user: a company looking for an Ohio lab that can test or run its
material. Check use on 2027-01-24.

## Result

The equipment table goes from 116 to 715 instruments and lines. 599 are new, at 30 Ohio hosts: 17 of the hosts had none before. 24 held instruments change from
"access not stated" to "fee for service".

| Host | Held before | Added |
|---|---:|---:|
| University of Akron | 8 | 58 |
| Case Western Reserve University | 20 | 57 |
| The Ohio State University | 8 | 54 |
| University of Dayton | 2 | 51 |
| The University of Toledo | 12 | 38 |
| University of Cincinnati | 7 | 37 |
| Akron Rubber Development Laboratory | 0 | 33 |
| Kent State University | 9 | 33 |
| Miami University | 0 | 31 |
| EWI | 0 | 27 |
| 20 other hosts | 37 | 180 |

**Corrected on December 25:** 101 access values and one class changed after a second reading. Current counts are in
[late-review-fixes-2026-12-25](../late-review-fixes-2026-12-25/README.md).

Access for the 599 as first published: fee for service 346, not stated 215, collaboration 33, members 3, internal only 2.

## Rule (SCHEMA sections 3.7 and 4.19)

- The host's own page names the instrument. [inputs.csv](inputs.csv) keeps the page and a line of its words for every row. In
  78 rows that line is from the same entry but does not repeat the instrument name; the name was matched to the page separately.
- An access mode is recorded only with the words that state it, for that lab. Without them it is `not_stated`.
- One row per instrument or line as the page lists it. This is what hosts publish, not a count of machines, and no page proves a machine is running today.
- 186 rows are `other_specified_in_notes`, because no class in section 3.7 is close enough. The note names the instrument.
- No personal contact detail is copied.

## Who checked it

Nine Claude readers each took a group of hosts, and a second set of nine tried to refute every row on the page. They dropped 22 and added 72 that the first
readers missed. Two more readers checked those 72 and six changed rows, and dropped two. Another looked for repeats across the held and proposed rows at these hosts and
merged one. Nine rows were outside that list; they were compared later and none is a proven repeat. The same reader checked 59 held rows, which gave the 24 access corrections.

A last reader took 70 rows at random across all 30 hosts, every access correction and the six industry statements next door. No published value was found wrong.
Three classes and six access quotes were improved from that reading. Every quote was matched by script to the saved page. No reviewer from another model family
has read this batch.

The weakest evidence:

- Access at NASA Glenn, where the sentence covers the whole team, and at PolyInsight, which calls itself a contract laboratory and prints no fee.
- Access for Kent State's Bruker FTIR, where the rate is for the FTIR microscope.
- EQP-000215 and EQP-000216 rest on a course outline, EQP-000537, 000538, 000544 and 000545 on an archived 2024-2025 catalog, and EQP-000748 and 000749 on an old page.

## Holds

**This is not every instrument.** Each reader stopped at 45 rows a host, so the largest universities (Akron, Case Western, Ohio State, Dayton, Cincinnati)
have more to add. What was left out is mostly cleanroom, biology and general lab equipment, but it includes some polymer-relevant items such as a second FTIR
and an X-ray diffractometer at Akron.

[holds.csv](holds.csv) lists pages that refused the request, dropped rows and what each reader left out. Eight held University of Akron rows cite a page
that answers 403, so they could not be read again. Two hosts, Wright State University and Lorain County Community College, are missing from the
equipment table because the Atlas has no suitable operator record for them.

## Check

```sh
python3 -B tasks/equipment-wave-3-2026-12-24/check.py --base <commit before this change>
```

It replays the table and refuses six planted errors. `--pages <folder>` also re-reads every quote in saved page text. [sources.csv](sources.csv) has
the checksum of each of the 200 pages read.
