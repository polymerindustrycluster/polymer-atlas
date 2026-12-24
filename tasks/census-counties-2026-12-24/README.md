# Blank counties, ZIPs and coordinates from the Census geocoder

Built by: Claude (Anthropic)

Owner ruling 2026-12-24 opens every table and state. Claim `atlas-census-counties-1224`. First user: PIC staff who filter plants by county.
Check use on 2027-01-24.

On 2026-12-24 the Census batch geocoder (`Public_AR_Current`, `Current_Current`) was asked for the 1,529 active tier A to C plants in the United States
that have a street and a blank county, ZIP or coordinate. [request.csv](request.csv) and [response.csv](response.csv) hold the full exchange.

| Field | Filled |
|---|---:|
| County | 204 |
| ZIP | 18 |
| Coordinates | 7 |

229 plants gain a value. No evidence rows: SCHEMA section 4.5 makes county, coordinates and a Census-matched ZIP address reference data, and the saved answer is
their provenance. Filled counties carry `county_source=physical_address`. No held value changes.

## Rule

A field is filled only from a single `Match, Exact` answer that sits in the plant's own state and city, and in its ZIP when one is held. 233 of the 1,529 answers
are exact; 504 are inexact, 765 have no match and 27 are ties. The other 1,296 stay blank.

## How right is it?

- 25 of the plants asked about already had a county. The geocoder gave the same one for all 25.
- In the November pass (`tasks/census-geocode-2026-11-16`), 3,651 exact answers could be compared with a county on the record. 70 differed, and about a third of those
  only in spelling. The rest are still open: the record, the street or the county line may be at fault.
- That pass already had county answers for most of the plants filled here. It left them because its scope was coordinates.

## Check

```sh
python3 -B tasks/census-counties-2026-12-24/apply.py --base <commit before this change>
```

It replays the saved answers and refuses four planted errors: a moved plant, an inexact match, another city and a value already held.

## Lead

County names are spelled several ways in the data ("Harris" and "HARRIS", "Ascension" and "Ascension Parish"), which splits county filters. This pass
writes the commonest form and does not touch the rest.
