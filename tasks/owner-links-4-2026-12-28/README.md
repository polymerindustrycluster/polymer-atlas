# Twelve companies linked to the owner that their own website names

Built by: Claude (Anthropic)

First user: PIC staff who ask what a large company owns. Check use on 2027-01-28.

| Company | Owner | Its own page says | Archived |
|---|---|---|---|
| Alpha Technologies, Hudson, OH (ORG-000102) | Ametek (ORG-002556) | "Today, Alpha is part of the AMETEK family of companies." | 2026-11-21 |
| Akro-Mils, Akron, OH (ORG-000218) | Myers Industries (ORG-000009) | "Akro-Mils® is proud to be a Myers Industries Company" | 2026-10-27 |
| Thermoid, Bellefontaine, OH (ORG-000879) | HBD Industries (ORG-000878) | "HBD/Thermoid, Inc. wholly-owned subsidiary of HBD Industries formed" (2003) | 2026-07-19 |
| Norwesco, Washington Court House, OH (ORG-000991) | Tank Holding (ORG-003687) | "In 2008 we were acquired by Olympus Partners and became part of Tank Holding Corp." | 2026-08-13 |
| Spinnaker, Troy, OH (ORG-001405) | Mactac (ORG-001609) | "Acquired in February 2022 by Mactac, a LINTEC Company" | 2026-07-21 |
| VisionAir Solutions, Akron, OH (ORG-001505) | Theken Companies (ORG-001504) | "Theken Companies announces its acquisition of VisionAir Solutions from Cleveland Clinic." | 2026-11-30 |
| Custom Milling & Consulting, Fleetwood, PA (ORG-002346) | ChromaScape, Twinsburg, OH (ORG-001475) | "In 2021, CMC became part of the ChromaScape LLC family" | 2026-08-20 |
| Polymer Products Co., Stockertown, PA (ORG-002668) | PMC Group (ORG-003061) | "As a member of PMC Group, our dedication to quality begins with our technology" | 2026-06-16 |
| Up North Plastics, Cottage Grove, MN (ORG-004180) | Poly-America (ORG-007202) | "At Up North Plastics, Inc., a subsidiary of Poly-America, we manufacture" | 2025-08-09 |
| MTI Polyexe, Brentwood, NH (ORG-004832) | Inteplast Group (ORG-003476) | "Since the acquisition by Inteplast Group in 2016" | 2026-08-18 |
| Pitt Plastics, Pittsburg, KS (ORG-005008) | Inteplast Group (ORG-003476) | "Pitt Plastics is part of The Inteplast Group." | 2026-09-06 |
| Wisconsin Plastic Products, Plymouth, WI (ORG-007124) | Pexco (ORG-002534) | "Wisconsin Plastic Products is acquired by Pexco LLC" (2025) | 2026-08-07 |

- **What changes.** Each record gets its owner, one evidence row, one archived copy and one generated edge. A record that gave no ultimate owner takes the one on its owner's record. Where that is blank too, it stays blank: the direct owner may have an owner of its own.
- **One old name put right.** Spinnaker's record gave Mactac as the ultimate owner. Its page and Mactac's own record name LINTEC, so it now says LINTEC Corporation.
- **Where they came from.** A script read the home and About pages of active companies with no owner link (3,454 of 3,992 could be read) and kept the sentences that name an owner we hold. Most matches were wrong: a brand, a former owner, or another company with a like name. These twelve name today's owner, on a page that the Internet Archive also holds.
- **Second reader.** Google (Gemini Helium) read twenty-one items, six of them wrong: a former owner, a purchase the other way round, or an owner with a like name. It accepted these twelve and three that we leave out, and refused the six (`readings.csv`). The packet called the good pages "archived" and the wrong ones "read 2026-12-28", so the reader could have told them apart. Its answers count for less than a truly blind reading.
- **A later sale.** Web searches on December 28, 2026 found none for any of the twelve.

## What to know

- **Thermoid.** The sentence tells of 2003. Searches found no later sale.
- **ChromaScape** sold its corrugated products business to HarperLove. Custom Milling is a toll mill for paints, coatings and inks, and its page still names ChromaScape.
- **Akro-Mils** has no plant of its own here: its two rows are marked closed. Its Wadsworth plant is held under Myers Industries.
- **Pexco** belongs to [Odyssey Investment Partners](https://www.odysseyinvestment.com/portfolio/pexco/). Pexco's own record does not say so yet.

## Left for later

- **Borchers** (ORG-000253). Its page says that Milliken bought it in 2020. Milliken bought Borchers Group Limited, and other companies stood between that group and Borchers Americas, so the direct owner is not proven.
- **Soft-Lite** (ORG-000576). Its page says that it joined Cornerstone Building Brands in 2023. The same page calls it a Harvey Building Products business, and [Cornerstone bought Harvey](https://www.businesswire.com/news/home/20240423289502/en) in April 2024. A link may not skip Harvey, which the Atlas does not hold.
- **Rainbow Master Mixing** (ORG-001879). Its page says that Rex-Hide Industries bought it in 2001. [Rex-Hide, Inc.](https://rex-hideinc.com/investor-relations/) now lists Rainbow and Rex-Hide Industries side by side, so the direct owner is unclear.
- McCann Plastics names HEXPOL Thermoplastics; which HEXPOL record is the direct owner is unclear.
- Swim Platforms, Jasper Rubber, Clarion Bathware, L.F. Manufacturing and Containment Solutions name an owner we hold, but no archived copy with the sentence was found.
- Many more name an owner that the Atlas does not hold.

## Replay

```
python3 -B tasks/owner-links-4-2026-12-28/check.py --base <the commit on main before this change> --store <the atlas store>
```

It needs Python 3.12 or later.
