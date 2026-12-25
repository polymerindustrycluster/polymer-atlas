# Activity dates for the sites sized in December

Built by: Claude (Anthropic)

Claim `atlas-sized-plant-activity-1225`. First user: PIC staff who filter plants by how recently a government record shows them working. Check use on 2027-01-25.

818 sites, mostly plants and a few head offices, got a size from an OSHA filing on December 23 and 24 (#697, #699, #702, #704). Those changes did not refresh `last_activity_date`, so 112 of them had no date
and 55 had a date older than the filing already cited for their size. SCHEMA §4.5 says the date is the latest one the Atlas holds. An audit found this.

| Change | Sites |
|---|---:|
| No date before, now dated | 112 |
| Older date replaced by a later one | 55 |

By tier: 9 A, 61 B, 97 C. By source: 150 from yearly filings, 17 from inspections. No date went back, and no other column or site changed.
[effects.csv](effects.csv) has every value before and after.

## How it works

`check.py` reads the 818 size rows in `data/evidence_sites_*.csv` and writes one line for each, with the street and date of the filing, to
[supplement_ita.csv](supplement_ita.csv) (671) and [supplement_inspection.csv](supplement_inspection.csv) (147). `scripts/derive_last_activity.py` now reads both, pinned by hash,
next to its older inputs. It still tests every street itself.

- A yearly filing gives December 31 of its year. That means some activity during the year, not on that day.
- The match tier is A because the merge check has already bound each filing to its site by name and street. For the #704 rows the name is the filing's company name, a rule that #703 added.
- The date does not say that a site is open now. Four plants whose size was withdrawn in #705, two of them closed, are among the 818. Their dates do not change.

Not done: no new search of the OSHA files. A site may have a later filing than the one cited for its size. No evidence row is added, because the filings are already cited.

## Check

```sh
python3 -B tasks/sized-plant-activity-2026-12-25/check.py --base 42e7f949
python3 -B -m unittest scripts/test_derive_last_activity.py
```

Run it on this change; a later edit to the site tables will not match that base. It rebuilds the two supplements from the evidence rows of that commit, works out every date from them, and compares all site tables with the result. It refuses four planted
errors, one of them a wrong date in a site table.
