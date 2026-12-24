# Plant sizes from OSHA inspections, outside PIC-18

Built by: Claude (Anthropic)

Owner ruling 2026-12-24: "We can unfreeze backfill outside pic-18. Everything in the database is fair game!!" Claim `atlas-inspection-sizes-1224`.
First user: PIC staff who look up a plant outside Northeast Ohio and want to know how big it is. Check use on 2027-01-24.

An OSHA inspection records how many people work at the plant. SCHEMA section 1, R13 makes it the second source for a size, after OSHA's yearly Form 300A filings.
This pass uses it for active tier A to C plants that the [filing pass](../national-size-bands-2026-12-24/README.md) left blank. The headcounts are the ones
already in the repository ([osha-spine-2026-11-01](../osha-spine-2026-11-01/REPORT.md)), from inspections opened between January 2019 and October 2026.

## Result

466 blank plants have an inspection at their street under a name the Atlas holds. 146 get a size, across 133 organizations in 38 states, each with one evidence
row. 320 stay blank. 92 of the 146 rest on an inspection from 2024 or later.

## How right is it?

**An inspection headcount gives the same band as the plant's own Form 300A filing about 78% of the time, and is within one band about 96% of the time.** This was
measured on 2,422 plants of every kind that have both, with counts of 10 to 999 and dates within a year.

- 98 of the 146 have a filing within a year that gives the same band.
- The other 48 have no such filing. At the measured rate, about 10 of them would be off, mostly by one band.
- Inspectors sometimes count one shift or building. Counts under 10 and over 999 were the least reliable, so none is used.

## Holds

Every plant with a matching inspection and no size is in [holds.csv](holds.csv) with its reason. The largest groups:

| Reason | Plants |
|---|---:|
| `filing_as_new_in_another_band`: a filing from the same year or later disagrees | 74 |
| `binding_…`: the evidence gate does not accept the name, city or ZIP as the plant's own | 134 |
| `count_under_10_or_over_999` | 18 |
| `inspections_disagree` | 16 |
| `filing_a_year_older_far_apart`: the year before differs by a quarter or more | 14 |
| `record_mentions_a_closure_or_move`: any mention, so some of these are fine | 14 |
| `filing_that_contradicts_itself_disagrees` | 12 |
| `several_establishments_at_street` | 12 |

Filings are used here only to hold a size back.

## One status correction

SITE-006165, Viskase in Osceola, Arkansas, goes from active to closed, dated 2025-05-31. The company's own Form 10-Q states it, and the organization record already
said so. The cells are in [corrections.csv](corrections.csv). **No evidence row goes with it**, because the gate needs a reading by a second model family and a web
archive copy, and neither was available. The older evidence row that calls the plant active (EVD-024947) is still there.

## What the review changed

Four Claude readers checked all 162 sizes in the first version against OSHA's ten filing years and the web. They refused two:

- Integro, New Britain: the business was sold in 2022 and another legal entity files from the street. The builder did not compare tax numbers. It does now.
- Hood Packaging, Grand Forks: the company's own plant list no longer has it.

They also doubted LATICRETE in Bethany and Westmoreland Plastics in Latrobe, and found that a filing with odd hours released a size instead of holding it, that
other street spellings hid filings, and that the "filing agrees" column did not compare bands. All are fixed. The fixes removed 16 sizes and added none.

## Leads

- SITE-006268 (Integro): the operator is now Monroe Integro, LLC.
- SITE-006032 (Hood Packaging, Grand Forks): four evidence rows cite a page that does not show the plant today.
- New parents to check: SITE-011607 (Fiber Innovation Technology), SITE-010915 (Atkore, Tampa), SITE-008173 (Unichem, Elgin).
- ORG-004291 (Viskase): merged into Viskase Holdings, Inc. in 2026, with headquarters in Lombard, Illinois.
- About 740 more blank plants outside PIC-18, and about 36 inside, have a Form 300A filing whose company field is a name the Atlas holds, while its plant field is a label
  such as "Clearwater". The gate reads only the plant field. The owner decides whether it should read both.

## Check

```sh
python3 -B tasks/national-inspection-sizes-2026-12-24/check.py --base <commit before this change> --store <folder with OSHA's ten Form 300A files>
```

It takes about 30 seconds. It rebuilds the packet, reads every cited row again, refuses eight planted errors and tests 18 source-rule cases. The cited inspections
replay from the repository's November 1 copy. OSHA's own inspection pages refused this machine, so they were not read again at the source.
