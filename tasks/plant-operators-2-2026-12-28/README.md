# Move three plants to the companies that run them

Built by: Claude (Anthropic)

First user: PIC staff and partners who look up a plant and call the company named there. Check use on 2027-01-28.

The Atlas shows three plants under companies that do not run them. The right companies already have records. Lima rests on INEOS's own page, which prints the plant's address under INEOS Nitriles. The other two rest on OSHA Form 300A filings: the company filed for the plant's street for 2023, 2024 and 2025, the three latest years (SCHEMA §4.13, v1.24.14). No filing in any of the three towns names the company listed now.

| Plant | Was under | Now under |
|---|---|---|
| SITE-000962, 1900 Fort Amanda Road, Lima, OH | INEOS USA (ORG-000894) | INEOS Nitriles USA (ORG-004246) |
| SITE-002379, 64 N. Conahan Drive, Hazleton, PA | Simona America Incorporated (ORG-002399) | Highwood USA (ORG-002669) |
| SITE-006324, 2459 Kerper Boulevard, Dubuque, IA | Innocor Foam Technologies (ORG-005029) | FXI (ORG-000853) |

- **Every filing at the three streets** is in [packet.csv](packet.csv), 12 in all. Nine are the new companies' own. The other three are GEM Industrial's, one a year, for "GEM Industrial Inc. - Ineos" at the Lima street. The packet takes every filing with a plant's house number in its town or ZIP, however the street is spelled, so it also holds three from Tosca, at 64A Green Mountain Road in Hazleton. OSHA's file for 2025 is the newest it has published, and it is marked partial.
- **Lima.** [INEOS's own page for Lima](https://www.ineos.com/sites/lima/) prints this street and names INEOS Nitriles. A second AI family read the archived copy blind. It agreed on INEOS Nitriles and refused a planted claim for INEOS USA. INEOS Nitriles' own three OSHA filings agree.
- **Why the other two rest on OSHA.** Highwood's website refuses automated readers. FXI's contact page does not name Dubuque, and its site has no list of plants that we could find.
- **Hazleton.** SIMONA moved this plant to Archbald, PA, by the end of 2014. Highwood [bought the vacant building in 2017](https://www.areadevelopment.com/newsitems/11-6-2017/highwood-usa-hazleton-pennsylvania.shtml).
- **Dubuque.** FXI and Innocor [merged under the FXI name](https://www.prnewswire.com/news-releases/fxi-and-innocor-complete-merger-creating-a-leading-provider-of-innovative-comfort-technology-301010152.html) on February 25, 2020.
- **A later sale.** Web searches on December 28, 2026 found none for any of the three. A plant sold after its last filing would still show the seller.

## What changes

| Table | Rows |
|---|---:|
| `sites`: company, name, sources, date and note of each plant | 3 |
| `evidence`: one `parent` row for INEOS's page and one for each of six filings | 7 |
| `archive_links`: the archived copy of INEOS's page | 1 |
| `registry_links`: two EPA numbers and one TRI number follow their plants ([REMOVALS.csv](REMOVALS.csv)) | 3 |
| `organizations`: a note on each company that loses a plant. INEOS USA also gets a new one-line description, because the old one described Lima; the new one rests on EVD-005079 | 3 |

No record is added, deleted, closed or merged.

## Left for later

- Two companies now have no plant. Simona America Incorporated looks like a repeat of ORG-002193 in Archbald, and FXI took over Innocor. Both are on the board.
- Hazleton keeps the site type and industry code from SIMONA's time. Its note says so.
- `derive_tier1.py` reports no change in any qualifier. It finds one basis text that is out of date, and this batch leaves it.
- Washington, IA (SITE-006331) stays where it is: Atlas Roofing's filings there name the plant "A Division of Atlas Roofing Corporation", and the binding gate holds that wording.

## Replay

```
python3 -B tasks/plant-operators-2-2026-12-28/check.py --base <the commit on main before this change> --store <the atlas store>
```

It needs Python 3.12 or later.
