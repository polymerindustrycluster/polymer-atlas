# PIC-18 ZIP normalization, 2026-12-11

Under [GEO-ZIP, §4.5 v1.13.2](../../docs/SCHEMA.md), a unique Census
`Match, Exact` may fill a blank postal ZIP from the retained reply. This pass
changes 12 `zip` cells in `sites_OH.csv` at base
`aa7ac30d8c4f5049d31c1f4952b03454e0583d18`. All 2,010 Ohio rows remain.
No other cell changes. ZIP normalization establishes neither occupancy nor
mail delivery. It creates no evidence, changes no tier and assigns no coordinates.

## Pass journal

Of 879 active tier A–C PIC-18 sites, 728 have a street. Of 90 missing ZIPs,
35 have a street. Fourteen of those 35 already had unchanged inputs in the
[November 16 batch](../census-geocode-2026-11-16/) of 5,631 distinct sites.
Eight returned Non_Exact and six No_Match. All 14 remain blank.

The December 11 source was the [Census batch geocoder](https://geocoding.geo.census.gov/geocoder/geographies/addressbatch)
with benchmark `Public_AR_Current` and vintage `Current_Current`. Each submitted
row contained the public site ID, street, city, OH and an empty ZIP.

- The pilot used the first three previously unsubmitted blanks by site ID and
  the first three known ZIPs with unchanged November inputs, masking the ZIP.
  Two blank sites returned Exact. Both Exact controls agreed with their known
  ZIPs, and the third returned No_Match. This cleared the minimum of one Exact
  candidate, two correct controls and no false Exact control.
- The other 18 new inputs returned 12 Exact. Across all 21 new blanks, three
  Non_Exact and four No_Match stay blank. The two conflicting Exact results
  below also stay blank. A hold needs an unambiguous Exact reply for the
  unchanged address and resolution of any ZIP conflict.
- [journal.csv](journal.csv) records all 35 blanks and three controls. Each
  Exact projection gives the Census street, city, state and county FIPS
  combined, postal ZIP and any prior address witness. The 12 fills span
  12 owners and four tier A, three B and five C sites. In the same 879-site
  frame, missing ZIPs fall from 90 to 78. Of 792 distinct owners, those with
  no site ZIP in the frame fall from 77 to 67.

## Address audit

All 14 new Exact candidates passed the address echo, house number, shared
street matcher, city (case only), OH, county FIPS and five-digit ZIP checks.
Each has an existing own-site or government address quote, indexed in
`address_check`. These cross-checks can block a fill. Census alone supplies
the value. [CLAIMS_CHECKED.csv](CLAIMS_CHECKED.csv) leaves the evidence ID
blank because the rule requires no new evidence row.

- Hold SITE-001485 in Boardman. Census gives 44512. EVD-395037 and all
  nine same-street and city OSHA records give 44513.
- Hold SITE-001433 in Cleveland. Census and EVD-395034 give 44102. OSHA
  inspections 105934475 and 110290343 from 1989 give 44111 at the same
  street and city for Ashland Chemical. Their age does not settle the conflict.
- At SITE-001693 in Salem the unchanged query includes Unit 10. Census
  returned the street without a unit. EVD-395045 independently states
  “2789 East State Street, Unit 10 Salem, Ohio 44460”. The street stays intact.
- SITE-000453 already fails Exact. Its same-street and city OSHA records
  also disagree between 44632 and 44630.

The separate conflict screen counted Ohio OSHA filing and inspection rows
at the same street and city, regardless of operator or vintage. Overlap
does not establish operator identity. No ZIP was taken from these records.

| Sites screened | Sites with overlap | ITA rows | Inspection rows |
| --- | ---: | ---: | ---: |
| All 35 street-present blanks | 22 | 128 | 57 |
| 21 December candidates | 17 | 115 | 45 |
| 14 December Exact candidates | 12 | 101 | 41 |
| 12 fills | 10 | 83 | 31 |

Another 21 ITA and seven inspection rows matched a street but differed in
city across the 35 blanks. Only one such row touched a fill. It spelled
Ravenna as REVENNA and gave the same ZIP. The Census and held address
cities agree on that site.

## Replay

This packet includes the original public December requests and complete
replies. The pilot pair covers six sites and the others pair covers 18.
[INPUTS.sha256](INPUTS.sha256) pins all four CSVs, the address evidence
shard, the county table and the November batches. The original files already
use LF line endings. From the repository root with the base commit available,
run the offline check with no other source directory.

```sh
python3 -B tasks/pic18-census-zip-2026-12-11/check.py
```

The check requires all four files. It reconstructs the frame, both batches,
the address checks and both ledgers, then compares the entire data change
with the base. It tests false controls, missing, duplicate and swapped replies,
non-Exact, ZIP, street, city, county and unit errors, a missing fill, an
overwritten ZIP, an unrelated edit, both conflict holds and a dropped site.
The conflict screen above is a separate audit. Replay enforces both holds
without fetching or rerunning OSHA.
