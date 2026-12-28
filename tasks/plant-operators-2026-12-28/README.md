# Move two plants to the companies that run them

Built by: Claude (Anthropic)

First user: PIC staff and partners who look up a plant and call the company named there. Check use on 2027-01-28.

The Atlas shows two Pennsylvania plants under companies that do not run them. Both of the right companies already have records.

| Plant | Was under | Now under | Proof (SCHEMA §4.13, v1.24.14) |
|---|---|---|---|
| SITE-002423, 1067 Dillerville Road, Lancaster | Armstrong World Industries (ORG-002440) | AHF Products (ORG-004124) | AHF's own page prints the plant's address |
| SITE-002370, 1600 Industry Rd., Hatfield | Technetics Group (ORG-002390) | Altamira Material Solutions (ORG-007212) | Altamira's own OSHA filings for this street for 2023, 2024 and 2025, the three latest years |

- **Lancaster.** [AHF's list of locations](https://www.ahfproducts.com/en-us/connect/corporate-locations.html) prints "1067 Dillerville Road Lancaster, PA 17603" under U.S. Manufacturing. We read the live page on December 28, 2026, and its [archived copy of March 17, 2026](https://web.archive.org/web/20260317160555/https://www.ahfproducts.com/en-us/connect/corporate-locations.html) has the same words. AHF [bought the plant in July 2022](https://www.fcnews.net/2022/07/ahf-completes-purchase-of-armstrong/) from Armstrong Flooring, which is not Armstrong World Industries. AHF's OSHA filings give the same street for all three years.
- **Hatfield.** Enpro sold Technetics' polymer components business in September 2021, and it took the name Altamira, [with this plant](https://www.microwavejournal.com/articles/36831-technetics-ptfe-and-polymer-solutions-is-now-altamira-material-solutions-lp). Altamira's own site refuses our reader, so its page cannot show who runs the plant.
- **Every filing at the two streets** for 2023 to 2025 is in [packet.csv](packet.csv), six in all. None names the company we list now. OSHA's file for 2025 is the newest it has published, and it is marked partial.
- **A later sale.** Web searches on December 28, 2026 found none for either plant. In May 2026 the trade press reported that [Lancaster goes on making vinyl tile](https://www.fcnews.net/2026/05/ahf-exists-sheet-vinyl-category-shifts-to-lvt/). For Hatfield, the newest news we found is from November 2022, when Altamira took [Evantic as its parent brand](https://prnewswire.com/news-releases/evantic-newly-named-as-parent-brand-to-ams-and-pfi-301664997.html).

## What changes

| Table | Rows |
|---|---:|
| `sites`: company, name, sources, date and note of each plant. Lancaster's street loses "p.O. Box 3001", and its ZIP goes from the box's 17604 to 17603 | 2 |
| `evidence`: three OSHA filings for Hatfield; the company and the address of Lancaster | 5 |
| `archive_links`: the archived copy of AHF's page, once for each of Lancaster's two rows | 2 |
| `registry_links`: Hatfield's EPA number follows the plant ([REMOVALS.csv](REMOVALS.csv)) | 1 |
| `organizations`: the two companies that lose a plant get a note and a new one-line description, because the old line described the plant | 2 |
| `organizations`: `tier1_qualifier` gains `public_parent` for Armstrong World Industries and Ametek, by `derive_tier1.py`. Their SEC numbers came in with an earlier batch | 2 |

No record is added, deleted, closed or merged. Lancaster now has evidence of its own, so it leaves the list of plants that lack it (`scripts/validate_debt_baseline.json`).

## Left for later

- Technetics still shows Hatfield as its head office, a Hatfield page as its website, and industry codes from that plant. Armstrong World Industries still shows the flooring plant's codes. The notes on both records say so.
- Both plants keep the industry code that EPA holds (314120 and 326192). OSHA's filings say 326199.

## Replay

```
python3 -B tasks/plant-operators-2026-12-28/check.py --base <the commit on main before this change> --store <the atlas store>
```

It needs Python 3.12 or later.
