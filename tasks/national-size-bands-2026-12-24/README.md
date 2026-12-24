# Plant sizes from OSHA filings, outside PIC-18

Built by: Claude (Anthropic)

Owner ruling 2026-12-24: "We can unfreeze backfill outside pic-18. Everything in the database is fair game!!" Claim
`atlas-national-sizes-1224`. First user: PIC staff who look up a plant outside Northeast Ohio and want to know how big it is.
Check use on 2027-01-24.

The source is OSHA's yearly Form 300A files, 2016 to 2025, downloaded from osha.gov on 2026-12-24. All ten are byte-identical to the sealed copies in
the shared store, so rows are cited by the store path.

## Acceptance

1. Only blank sizes are filled, on active tier A to C plants in the United States outside PIC-18.
2. Matching and holds are the size sprint's, with the ten-year, newest-wins ruling (SCHEMA section 1, R13).
3. A newer filing or OSHA inspection of the same company in the same city, in another band, holds the size back, however the street is typed.
4. Every evidence row passes the binding gate and its strict filing checks, names the filing year, and replays from the raw row through a second reader.

## Result

3,800 plants in scope had no size. 480 now have one, across 461 organizations in 45 states, each with one evidence row. 3,320 stay blank.
"Plant" here is a site record: 463 are typed as plants or tool shops and 17 as head offices or other sites. The size is for the address either way.

| Filing year | Plants |
|---|---:|
| 2025 | 360 |
| 2022 to 2024 | 87 |
| 2016 to 2021 | 33 |

No tier, industry code, ZIP or activity date changed. Five plants leave the validator's old-debt list because they now pass.

## How right is it?

The builder was run again with every size the Atlas already holds hidden. 56 answers could be compared with a size that did not come from this file.

| Hidden size from | Compared | Same band | Within one band |
|---|---:|---:|---:|
| OSHA inspections | 32 | 28 | 32 |
| Form 5500 plan counts, which are not headcounts | 17 | 13 | 16 |
| Directories and other | 7 | 3 | 6 |

- The inspection figure is flattering: a filing that an inspection contradicts is usually held, so it is not compared.
- A few plants file a head office or company total for one address. The holds below catch some of these, not all.
- In at least 10 rows a newer filing exists under another street spelling with the same band. The size stands, but the year shown is older than it could be.
- 21 plants had an OSHA inspection after the filing used here, and the repository does not have its headcount. Those sizes could be out of date.

## Holds

Every blank that stays blank is in [holds.csv](holds.csv) with its reason. The largest groups are 1,097 plants with no filing at the street, 938 where the
filing carries a name the Atlas does not hold, 581 with no street, and 183 where a later filing there names someone else. The 938 are leads for missing
trade names and new owners. The 458 older filings that lost to a newer one are in [replaced_filings.csv](replaced_filings.csv).

Holds that are new here:

| Reason | Plants |
|---|---:|
| `private_looking_filer`: the filer looks like a person and is not the company's own legal name | 46 |
| `hours_do_not_fit_headcount`: under 1,000 or over 3,500 hours a person | 23 |
| `newer_inspection_in_another_band`: could be filled from the inspection in a later pass | 15 |
| `recent_inspection_in_another_band`: an inspection up to two years older differs by half or more | 13 |
| `headcount_above_size_class`: above the filing's own size class | 11 |
| `company_filed_later_in_another_band`: under another spelling or address in the same city | 9 |
| `refused_by_a_reader`: see `READ_AND_HELD` in [build.py](build.py) | 4 |

SITE-006165 (Viskase, Osceola) is still marked active, but the company's 10-Q says production ended 2025-05-31. It needs a status correction.

The inspection counts are the November 1 packet's, to 2026-10-30. OSHA's inspection archive could not be downloaded here.

## What the reviews changed

The first version also filled 155 industry codes and 22 ZIPs. Three Claude reviewers refused it. The codes contradicted what the plant is known to make in
several cases, such as a machinery code on a rotational molder, and matched a hidden code only 529 times in 719. Codes and ZIPs are out of this batch.
The second version had sizes only, 524 of them. Three new reviewers read 119 rows and the method, and refused it for seven sizes. Five had a newer source under
another street spelling, one filing contradicted itself, and one looked like a company total. Each cause is now a hold, and [check.py](check.py) plants each one.

The third version was read again. Two reviewers took 120 sizes nobody had read and refused one: Hess Services in Hays, Kansas, where public records newer than
the 2017 filing give about 300 people or more. It is held, along with one more that the wider name search caught. See [AUDIT.md](AUDIT.md).

## Check

```sh
python3 -B tasks/national-size-bands-2026-12-24/check.py --base <commit before this change> --store <folder with the ten files>
```

It takes about 40 seconds. It rebuilds the packet, reads every cited row again without the builder's reader, refuses eight planted errors and tests
seven newer-source cases.
