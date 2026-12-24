# Plant sizes from OSHA filings that name the company, not the plant

Built by: Claude (Anthropic)

Claim `atlas-company-name-sizes-1224`. The repo owner approved the evidence rule behind it on 2026-12-24 (SCHEMA section 4.13, v1.24.4). First user: PIC staff who
look up a plant and want to know how big it is. Check use on 2027-01-24.

Many plants file OSHA's yearly Form 300A under a label such as "Clearwater", with the company's name in a separate field. Two earlier batches read only the label, so
these plants stayed blank. This batch reads the company field.

## Result

2,828 active tier A to C plants with a street address had no size. 961 of them have a filing at their street whose company field is a name the Atlas holds.
**153 get a size**, across 125 organizations in 36 states, each with one evidence row. Four are in PIC-18. Every size comes from the plant's 2025 filing. The other 808 stay blank.

## How right is it?

A reviewer compared 240 plants whose size already comes from another kind of source with their newest filing of this kind. **The two gave the same band 77% of the time and
were within one band 98% of the time.** That measures agreement between two sources, not truth. OSHA's figure is the yearly average the company reports.

## Holds

Every plant with a matching filing and no size is in [holds.csv](holds.csv) with its reason. The largest groups:

| Reason | Plants |
|---|---:|
| `newest_filing_before_2025`: the plant may have closed, shrunk or been sold since | 307 |
| `held_before_for_another_reason`: an earlier batch had a doubt that still stands | 254 |
| `binding_…`: the evidence gate does not accept the row, most often because the label may name another firm | 101 |
| `several_filings_at_street_in_newest_year` | 22 |
| `another_company_files_there` | 21 |
| `recent_inspection_in_another_band` | 15 |

## What the reviews changed

The first version had 266 sizes. Claude reviewers read every row of it and refused eight plants: closed, moved, sold, or with a newer count in another band. The builder
was fixed and gave 186. A second set of reviewers read all 186 and refused three more: a layoff after the filing, a division since sold, and a count that had halved in a
year. The fixes for those left 153. The second round of fixes added no size and changed none.

What changed in the builder:

- Only 2025 filings count. Nearly every refused size rested on an older one.
- Filings at the same house number are compared however the street, city or state is typed.
- A big change from the year before holds the size, whoever filed that year.
- Inspections in the same building count even under another company's name.

## Leads

- SITE-005373 (ATCO Rubber, Cartersville): Georgia's layoff notices list a permanent closure from July 2025.
- SITE-002118 (EG Industries, Circleville): now run by Engineered Plastic Components.
- SITE-006151 (ACH Foam, Denver): now Atlas Molded Products, part of Atlas Roofing.
- SITE-002277 (Engineered Plastics, Erie): Plastic Injection Molding Services LLC has filed there since 2024.
- SITE-003498 (INEOS Styrolution, Aurora): the office appears to have moved to Naperville.
- SITE-010460 (New England Plastics, New Bedford): thermoforming division sold to Ringmetall in 2026.
- SITE-005249 (Bando USA, Bowling Green): a tracker lists a layoff of 65 in March 2025.
- SITE-003134 (Danimer, Winchester): reports conflict on whether it closed.

None of these is applied here.

## Check

```sh
python3 -B tasks/company-name-sizes-2026-12-24/check.py --base <commit before this change> --store <folder with OSHA's ten Form 300A files>
```

It rebuilds the packet, reads every cited row again, refuses 16 planted errors and tests 29 hold cases.
