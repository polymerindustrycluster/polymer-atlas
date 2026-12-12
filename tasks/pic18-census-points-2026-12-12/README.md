# PIC-18 street map · December 12, 2026

The map gains 22 active A–C sites at 22 distinct positions. This brings the
mapped share from 763 to 785 of 879 active A–C PIC-18 sites, distinct coordinate
pairs from 747 to 769 and owners with at least one mapped site in that frame
from 697 to 712. The 22 sites retain their tiers (5 A, 5 B, 12 C).

## Pass journal

Base `a9446b47b783715df325028f59943ba0da64a0f6`. Of 879 sites, 728 had a
street and 116 lacked coordinates. We checked the 76 that had a street and
lacked a point. The other 40 had neither. We left the 111 points without
a recorded street alone. No point supplies a street or verifies a business.

We used the [Census geographies batch service](https://geocoding.geo.census.gov/geocoder/geographies/addressbatch)
with benchmark `Public_AR_Current` and vintage `Current_Current`. INPUTS.sha256
pins the original public business address batches, responses, county key
and replay dependencies. Join by site ID and check the full address echo.
Each accepted result must be a unique Match/Exact with the same civic number,
street including directions and unit, city, Ohio, current ZIP and county
FIPS. Check the bounds before copying the returned longitude and latitude,
as strings in their respective columns. Under §4.5 these points all have
precision `address_interpolated`. They are approximate street positions.

| Source | Candidate sites | Filled | Held |
| --- | ---: | ---: | ---: |
| [November 16](../census-geocode-2026-11-16/) | 30 | 0 | 30 |
| [December 11](../pic18-census-zip-2026-12-11/) | 2 | 1 | 1 |
| December 12 pilot | 3 | 1 | 2 |
| December 12 remainder | 41 | 20 | 21 |

We checked all 5,631 November and 24 December 11 queries against their
replies. We kept 31 previous no-match results and reused the December 11
Exact for SITE-002110. That query omitted ZIP. The reply gives 44707, matching
the present Canton record and the address in EVD-483018 (1510 - 4th ST SE).
For SITE-001522, EVD-399563 identifies 170 South Avenue in Tallmadge.
Both checks concern the streets only. Census supplies every coordinate.

The pilot repeated three known answers (SITE-000028, SITE-000031 and
SITE-000034) unchanged. Of the first three new candidates in ID order,
only SITE-000059 passed. This cleared the minimum of two correct controls,
no wrong control accepted, at least one candidate and rejection of test
defects before proceeding to the remaining 41. Controls received no edits.

[CLAIMS_CHECKED.csv](CLAIMS_CHECKED.csv) records each decision. Of the 54
holds, 48 had no match and two had a non-exact match. Four Exact replies
failed the street check. SITE-000037 lost suite 303 and SITE-000093 lost
suite 205. SITE-000603 returned State Rte 43 for Rte 43. SITE-001109 returned
SE for S.E, which the existing matcher does not equate. These four stay
blank until an unambiguous match preserves the recorded address.

## Replay

Run `python3 -IB tasks/pic18-census-points-2026-12-12/check.py` at the clean
pass commit. It checks the pinned files offline, reconstructs every Ohio row
from the base and compares the whole change, including the claim list.
Only 66 previously blank cells change. The other 94 sites in the frame
without points remain unlocated. No addresses, evidence, tiers or dates change.
