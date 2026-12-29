# Twenty-four companies get their owner's name, and one a link to its owner

Built by: Claude (Anthropic)

First user: PIC staff who ask who owns a company. Check use on 2027-01-28.

Where the Atlas holds no record for the owner, the name goes into `ultimate_parent_name` ("free name if ultimate parent is out-of-scope and has no org_id", `docs/SCHEMA.md` section 4.4). Where it holds one, the company gets a link (`parent_org_id`).

| Company | Owner | Its own page says | Archived |
|---|---|---|---|
| SIMONA Boltaron Inc. (ORG-000823) | SIMONA AG | "Boltaron became a division of SIMONA AG" | 2026-02-12 |
| International Laminating Corporation (ORG-000900) | Hunkar Technologies, Inc. | "In May of 2014 ILC was acquired by Hunkar Technologies, Inc." | 2026-03-06 |
| TOPPAN Packaging Americas (ORG-001117) | TOPPAN Holdings Inc. | "TOPPAN Packaging Americas is part of TOPPAN Holdings Inc." | 2026-10-14 |
| Cohesive Components (ORG-001137) | Brodie Generational Capital Partners, LLC | "Cohesive Components is owned by Brodie Generational Capital Partners" | 2026-10-16 |
| Gapi USA Inc (ORG-001818) | Gapi S.p.A. | "We are a fully owned subsidiary of Gapi S.p.A. located in Castelli Calepio Italy." | 2025-09-01 |
| Simona America Inc. (ORG-002193) | SIMONA AG | "SIMONA AMERICA Industries is a subsidiary of SIMONA AG" | 2026-11-22 |
| CertainTeed LLC (ORG-002738) | Compagnie de Saint-Gobain | "We are a subsidiary of Saint-Gobain" | 2026-10-06 |
| Uponor North America (GF Building Flow Solutions Americas) (ORG-003232) | Georg Fischer AG | "GF Building Flow Solutions , formerly Uponor, is a division of the international industrial corporation GF" | 2026-11-18 |
| High Country Fusion (ORG-003235) | Consolidated Pipe & Supply Company, Inc. | "In 2017, High Country Fusion became a subsidiary of Birmingham, Alabama-based Consolidated Pipe & Supply (CPS)." | 2026-04-12 |
| Altec Industries, Inc. (ORG-003286) | Altec, Inc. | "Altec, Inc. is the holding company for Altec Industries, Global Rental" | 2026-10-30 |
| Husky Injection Molding Systems Ltd. (ORG-003392) | GPGI, Inc. | "Husky Technologies™ operates as a wholly owned subsidiary of GPGI, Inc." | 2026-09-04 |
| HEATCON Composite Systems, Inc. (ORG-003750) | Heatcon, Inc. | "HEATCON Composite Systems becomes a subsidiary of Heatcon, Inc." | 2026-07-11 |
| Bowie International LLC (ORG-004109) | McLaughlin Family Companies | "Owned by McLaughlin Family Companies" | 2026-08-08 |
| Pol-Tex (ORG-004127) | link to Poly-America, L.P. (ORG-007202) | "Pol-Tex, a division of Poly-America, L.P." | 2026-08-13 |
| Aladdin Temp-Rite LLC (ORG-004150) | Ali Group | "our parent company, the Ali Group, provides us with support and backing" | 2025-09-16 |
| Microporous LLC (ORG-004449) | Trent Capital Partners | "2024 Trent Capital Partners acquires full ownership of Microporous LLC" | 2026-08-19 |
| Accessible Products Company (ORG-004904) | Zippertubing Company | "Accessible Products Company is just one division of the world wide family of companies owned by the Zippertubing Company, headquartered in Chandler Arizona." | 2025-10-07 |
| EFP, LLC (ORG-005107) | J.B. Poindexter & Co. | "As a subsidiary of J.B. Poindexter & Co." | 2026-10-11 |
| Mossberg Industries, Inc. (ORG-005110) | Khorporate Holdings, Inc. | "Mossberg Industries, Inc., a wholly-owned subsidiary of Khorporate Holdings, Inc." | 2026-08-13 |
| MBL (USA) Corporation (ORG-006119) | Mitsuboshi Belting Ltd. | "As the North American division of Mitsuboshi Belting Ltd., we proudly manufacture and distribute premium power transmission belts" | 2026-12-06 |
| Ironwood Plastics, Inc. (ORG-007037) | Berkshire Hathaway Inc. | "the company was sold to CTB, Inc., a Berkshire Hathaway Company, in 2010." | 2026-06-13 |
| Orotex Corporation (ORG-007043) | Iida Industry Co., Ltd. | "Our parent company, Iida Industry Co., was founded in 1954 in Nagoya, Japan." | 2026-08-17 |
| Mayfair Plastics Incorporated (ORG-007053) | Husco | "Mayfair Plastics was acquired by Husco in 2026" | 2026-10-16 |
| Kirkhill Inc. (ORG-007435) | TransDigm Group, Inc. | "In 2018 we are acquired by The Transdigm Group, Inc." | 2026-08-17 |
| Toray Advanced Composites (ORG-007440) | Toray Industries, Inc. | "our acquisition by Toray Industries Inc in July 2018" | 2026-10-19 |

- **What changes.** Each record gets one owner, one evidence row and one archived copy; the link also gets its generated edge.
- **Where they came from.** A script read the websites of companies with no owner on record. Seventy name a possible owner. OpenAI (Codex) then searched the web for sixty-five of them, for a later sale, an owner higher up and a part share. The other five were out before the search: American Cutting Edge, Ascenso Tires, Linden Industries, Medco Coated Products and SumiRiko Ohio (reasons below).
- **OpenAI did that search and also reviews this change.** Google did not take part in the search.
- **The name.** It is the name on the page, or the fuller legal name of the same company: Compagnie de Saint-Gobain and Georg Fischer AG (sister companies' records already use both), Consolidated Pipe & Supply Company, Inc., Iida Industry Co., Ltd., TransDigm Group, Inc. and Toray Industries, Inc.
- **Ironwood Plastics.** Its page names both its direct owner, CTB, Inc., and the company above it, Berkshire Hathaway. The field holds the one at the top.
- **Second reader.** Google (Gemini Helium) read thirty-nine items blind, all labelled alike. Five were wrong: three former owners, a joint venture and a business that the company bought. It accepted these twenty-five and refused the five. It also accepted eight of the nine that are left out for other reasons (`readings.csv`). So the search, not the reading, guards against an owner higher up.

## What to know

- **The share is not public.** For Altec, EFP, HEATCON Composite Systems, Mayfair Plastics, Orotex and Pol-Tex the search confirmed the owner but found no figure for the share. It found no co-owner either.
- **HEATCON Composite Systems.** The sentence is about 1985. The website is still the group's, and the search found no sale.
- **Husco** says on its own website that it bought Mayfair Plastics; that is the website the Mayfair record holds. The search for a later sale, on December 28, 2026, read Husco's [announcement of March 13, 2026](https://husco.com/uncategorized/husco-to-acquire-mayfair-plastics/), its page on Mayfair, its page about itself and its legal page. It found no sale since, and no owner above Husco.
- **Pol-Tex** gets a link to Poly-America only. Neither record names an owner at the top.
- **Ali Group.** The page names the group. The [GLEIF register](https://api.gleif.org/api/v1/lei-records/815600EDB53AEA4EBC21/ultimate-parent) puts Ali Group Holding S.r.l. at its top.
- **SIMONA.** Simona America Inc. (ORG-002193) has been SIMONA AMERICA Industries LLC since 2019. ORG-002399 looks like the same company. This change does not touch either point.

## Left out

- **OpenAI took four out in review.** RheTech Colors calls RheTech its parent, but [RheTech](https://www.rhetech.com/) calls it a sister company. JH Rhodes belongs to Universal Photonics, which has a parent that it [does not make public](https://api.gleif.org/api/v1/lei-records/254900F33RHMPQ0Y6527/ultimate-parent-reporting-exception). Techniform Industries names Sandusky Technologies only in the address block at the foot of its archived page; its contact page may do for a later batch. Specialty Materials now trades under that name as Global Materials, Inc. itself: OSHA and its retirement plan filings list the same Lowell plant under Global Materials. Its record may need the new legal name, which this change leaves alone.
- **A company stands above the owner on the page.** Ventek ([Black Diamond Capital Holdings](https://www.bdcm.com/)), Wisconsin Oven ([Resilience Capital](https://resiliencecapital.com/company/thermal-product-solutions/)), Chelsea Building Products ([aluplast Holding](https://www.northdata.de/aluplast%20GmbH,%20Karlsruhe/Amtsgericht%20Mannheim%20HRB%20109526)), Hobas Pipe USA ([Knoch, Kern & Co.](https://www.wietersdorfer.com/en/company/eigentuemergesellschaft/)), Merrill's Packaging ([Kohlberg](https://www.nelipak.com/resources/kohlberg-and-company-acquire-nelipak/), and [DuPont has agreed to buy it](https://www.packagingdive.com/news/dupont-acquiring-nelipak-healthcare-medical-device-packaging/886401/)), SumiRiko Ohio, Seco Machine, SIMONA PMC and RheTech LLC. Mickey Thompson belongs to Goodyear through two companies between them.
- **Part share, or a share nobody states.** Linden Industries (majority interest), Fukuvi USA ([75.9%](https://disclosure2dl.edinet-fsa.go.jp/searchdocument/pdf/S100YCP7.pdf)), TG Missouri ([80/20 with Mitsui](https://www.toyoda-gosei.com/news/details.php?id=382)), ChemSpec (75%), Ascenso Tires, NPX ONE (with management), JP Industrial, VPET and Polygon.
- **It is not clear which company owns it.** ASB Industries, Tomlinson, Elite Precision Plastics, Electra Form, REGUPOL America, Gneuss, Oliver Fiberglass, Rodda Paint, Jasper Rubber, American Sealants, Medco Coated Products, Magnum Tapes & Films and Titan Tire of Bryan.
- **A new owner since the page was written.** American Cutting Edge.
- **No archived copy with the sentence yet.** Cornerstone Research Group, Signode, Aeroflex USA, EarthFirst, Aetna Plastics, H.B. Chemical, Trivalence and Vanseal. They wait for a later batch.

## Replay

```
python3 -B tasks/owners-5-2026-12-28/check.py --base <the commit on main before this change> --store <the atlas store>
```

It needs Python 3.12 or later.
