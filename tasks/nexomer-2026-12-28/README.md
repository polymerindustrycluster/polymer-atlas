# NEXOMER, held once and under its own name

Built by: Claude (Anthropic)

First user: PIC staff who look up Akron's polymer research centers. Check use on 2027-01-28.

The Atlas held one company twice: as Goodyear Chemical (ORG-003746) and as G-3 Chickadee Purchaser, LLC (ORG-003545). Each record had the same three places: a research center in Akron, and plants in Houston and Beaumont. The company took a new name on December 14, 2026, NEXOMER Engineered Materials, and neither record had it.

## The proof

| What it shows | Source |
|---|---|
| The business that Gemspring bought from Goodyear was "Goodyear Chemical" | [its newsroom](https://www.nexomer.com/newsroom) |
| G-3 Chickadee is that business, and its new name is NEXOMER Engineered Materials | [its announcement](https://www.nexomer.com/press-releases/g-3-chickadee-rebrands-as-nexomer-engineered-materials) |
| It has two plants, Houston and Beaumont, and one research center, Akron | the same page, and [its locations](https://www.nexomer.com/locations) |
| G-3 Chickadee Purchaser, LLC files for one place in each of the three towns, and for no other | OSHA Form 300A for 2025, records 3142856, 3146779 and 3244741 |

The streets, side by side:

| Town | Street on the Goodyear Chemical record | Street in G-3 Chickadee's filing |
|---|---|---|
| Houston 77017 | 2000 Goodyear Dr | 2000 Goodyear Drive |
| Akron 44306 | 1485 E Archwood Ave | 1484 E. Archwood Ave. |
| Beaumont 77705 | 11241 Interstate Hwy 10 | 11357 IH10 at Smith Rd |

Houston matches. In Akron and Beaumont the house numbers differ, so there the proof is that the company lists one place and files for one place in the town, with the same ZIP code and industry code (325212). Goodyear's own filings for 2024 join the two sets: it filed for "Archwood Chemical" at 1485 E Archwood Avenue (record 2885692) and for "Beaumont Chemical Plant" at 11357 Interstate 10 (record 2830664). The second G-3 Chickadee record held towns and no streets. This batch changes no street.

## What changes

| Table | Rows |
|---|---:|
| `organizations`: ORG-003746 is now G-3 Chickadee Purchaser, LLC. NEXOMER and the two older names are its other names | 1 |
| `organizations`: ORG-003545 is marked `merged` and points to it | 1 |
| `sites`: SITE-002861, SITE-002868 and SITE-002870 take the names on the company's page | 3 |
| `sites`: SITE-003981, SITE-003982 and SITE-003983 are retired as repeats | 3 |
| `relationships`: one generated edge | 1 |

- **No plant closed.** A retired repeat is marked `closed` because the Atlas has no other word for it, and each note says that the plant runs. The public page shows such a row as a "duplicate entry", with a link to the one that counts.
- **Nothing is deleted.** The three repeats stay on the repeat record, with their sources.
- **The legal name** is the record's name, as SCHEMA section 5.4 asks. A search for NEXOMER finds it.

## Left for later

- The website on the record is still goodyearchemical.com, which was an empty page on December 28. The new one, and the three markets that the repeat holds, need evidence rows of their own.
- SITE-002868 shows 5,000 or more workers, from an OSHA inspection. OSHA's 2025 filing says 260.
- The Beaumont street comes from EPA. OSHA's filings for 2023 to 2025 say 11357, not 11241. Akron is 1485 in Goodyear's filings and 1484 in G-3 Chickadee's.
- Head office: no page that we read names one. The record keeps Akron. The announcement is dated from Houston.

## Replay

```
python3 -B tasks/nexomer-2026-12-28/check.py --base <the commit on main before this change> --store <the atlas store>
```

It needs Python 3.12 or later.
