# Fifteen companies with a plant in Ohio get their owner's name

Built by: Claude (Anthropic)

First user: PIC staff who ask who owns an Ohio company. Check use on 2027-01-28.

The Atlas holds no record for these owners, so the name goes into `ultimate_parent_name` ("free name if ultimate parent is out-of-scope and has no org_id", `docs/SCHEMA.md` section 4.4).

| Company | Owner | Its own page says | Archived |
|---|---|---|---|
| Mercury Plastics, Inc. (ORG-000431) | Masco Corporation | "In 2017, Mercury Plastics became part of Masco Corporation" | 2026-11-21 |
| Oldcastle Infrastructure (ORG-000473) | CRH plc | "Our parent company, CRH, is a fortune 500 organization" | 2026-10-04 |
| SACO AEI Polymers (ORG-000556) | AESSE Investments, Ltd. | "SACO AEI Polymers is part of a global conglomerate of companies owned by AESSE Investments, Ltd." | 2026-08-17 |
| Bostik, Inc. (ORG-000683) | Arkema S.A. | "As part of Arkema, a global leader in specialty materials, Bostik" | 2026-05-09 |
| BASF Corporation (ORG-000698) | BASF SE | "BASF Corporation, headquartered in Florham Park, New Jersey, is the North American affiliate of BASF SE" | 2026-11-19 |
| ITW Evercoat (ORG-000907) | Illinois Tool Works Inc. | "Evercoat, part of Illinois Tool Works Inc. (ITW)" | 2026-07-21 |
| Neaton Auto Products Manufacturing (ORG-000979) | Nihon Plast Co., Ltd. | "is a Tier 1 automotive supplier and a wholly owned subsidiary of Nihon Plast Co., Ltd." | 2026-11-21 |
| New Tech Plastics, LLC (ORG-000983) | Flexible Packaging Partners | "the company was acquired by Flexible Packaging Partners (FPP) in February 2025" | 2026-11-20 |
| Sekisui Kasei USA Inc. (ORG-001108) | Sekisui Kasei Co., Ltd. | "Sekisui Kasei U.S.A. Inc., a subsidiary of Sekisui Kasei Co., Ltd." | 2026-06-10 |
| Silgan Plastics (ORG-001115) | Silgan Holdings Inc. | "Silgan Plastics is part of the Silgan Holdings family of companies." | 2026-12-10 |
| Washington Penn Plastic Co., Inc. (ORG-001193) | Audia Group | "Washington Penn is part of the Audia group of companies." | 2026-11-22 |
| Norwood Medical LLC (ORG-001532) | Heraeus Group | "In 2021, Norwood Medical was acquired by the Heraeus Group" | 2026-08-14 |
| Seagate Plastics (ORG-001893) | Grupo Verzatec | "now operating as part of Grupo Verzatec, SeaGate Plastics" | 2026-04-21 |
| M. Argueso & Co., Inc. (ORG-002039) | TER Group | "# employees 2025: 516 owned by Ter Group" | 2026-10-08 |
| Applied Specialties Inc (ORG-002135) | Tidal Vision | "ASI is part of Tidal Vision" | 2026-09-05 |

- **What changes.** Each record gets the owner's name, one evidence row and one archived copy. No record is linked to another.
- **Where they came from.** A script read the home and About pages of Ohio companies with no owner on record. 223 had a phrase about ownership; most spoke of employees, families or products. About fifty name an owner.
- **The name.** It is the name on the page, or the fuller form that a sister company's record already uses (Masco Corporation, Illinois Tool Works Inc., CRH plc, Silgan Holdings Inc.).
- **Second reader.** Google (Gemini Helium) read twenty-eight items blind, all labelled alike. Five were wrong: three former owners, a joint venture and a business that the company bought. It accepted these fifteen and seven that we leave out, refused the five and was unsure about one (`readings.csv`).
- **A later sale, or an owner above.** We searched the web on December 28, 2026, and two reviewers searched again. They found neither for these fifteen. The company register [GLEIF](https://www.gleif.org/) shows no company above eight of the owners: Masco, CRH, Arkema, BASF, Illinois Tool Works, Silgan, Heraeus and TER. It does not list the other seven. It proves little by itself: it shows none above CCL Industries either (see below).

## What to know

- **BASF.** Its coatings division has been a separate company, Surventis, [since July 1, 2026](https://basf.jobs/TSA/job/Maintenance-Planner/139654-en_US/). BASF's job pages list the Greenville plant (SITE-000756) under Surventis; Whitehouse (SITE-002080) may have gone too. This change does not move them.
- **Applied Specialties.** Only its own page names Tidal Vision. The searches found no other report of the purchase.

## Left out

- **A company controls the owner on the page.** CCL Label: a holding company votes 95.5% of CCL Industries ([2026 circular](https://www.cclind.com/download/5174/)). Mexichem Specialty Resins: Kaluz controls Orbia ([2025 annual report](https://www.orbia.com/498d7a/siteassets/5.-investor-relations/annual-reports/2025-annual-report/annual-report-2025.pdf)). Microtek Laboratories: Colinton Capital Partners is the parent of Alexium, by Alexium's 2026 annual report. The reviewers read these reports. We have saved none of them.
- **BVPV Styrenics** (ORG-000257). The reader could not say whether another company still stands above Alpek. Alpek [says](https://www.alpek.com/alpek-and-controladora-alpek-merger-complete/) that its holding company merged into it in December 2025. It also [says](https://www.alpek.com/wp-content/uploads/2026/04/Alpek-1Q26-Webcast-Transcript.pdf) that it sold its Beaver Valley site in Pennsylvania in 2026, which may be the plant in Monaca (SITE-002766).
- **Thinner proof, for a later batch.** Elite Precision Plastics (its page says subsidiary of Elite Biomedical Solutions; a trade article says sister company), International Laminating (a sentence about 2014), Bole Machinery (a directory names another company in its group) and SEDECO USA (the newest archived copy is empty; the one with the sentence is from April 2025).
- **An owner above the one on the page.** Formica (Broadview, held by HAL), Deceuninck North America (Gramo bought the group in 2026), SumiRiko (Sumitomo Electric bought Sumitomo Riko), Impact Sleeve (ID Images, owned by Sole Source Capital).
- **Co-owners.** ProAmpac and Plaskolite: PPC owns them with managers, a family or other investors.
- **Prettl PMA.** The page names the PMA Group, not the company that owns it.
- **JMS Composites.** The page says that JMS Industries bought Glasgo Plastics, not that it owns JMS Composites.
- **No archived copy with the sentence.** Century Label, ENEOS Materials, Kongsberg PCS, Rieke, Veelo, Hawthorn Aero, Lamports, Vision Color, Cohesive Components.
- **The page is on the owner's own website.** Seco Machine, Titan Tire of Bryan, ChemSpec and TOPPAN Packaging Americas. The owner of this database decided on December 28, 2026 that such a page may count, with a check for a later sale. That rule comes first, then these.
- **The owner is held.** Aetna Plastics, H.B. Chemical and Rhetech Colors name an owner with a record here. They need a link, not a name.

## Replay

```
python3 -B tasks/owner-names-1-2026-12-28/check.py --base <the commit on main before this change> --store <the atlas store>
```

It needs Python 3.12 or later.
