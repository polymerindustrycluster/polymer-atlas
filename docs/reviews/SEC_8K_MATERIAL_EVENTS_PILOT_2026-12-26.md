# SEC EDGAR CIK Audit & Live Q4 2026 8-K Material Events Pilot

**Date:** 2026-12-26 | **Scope:** Active Atlas organizations (`data/organizations_*.csv`, `status=active`, `4,894` orgs) & `data/registry_links.csv` (`76` active `SEC_CIK` orgs) | **Window:** 90-day live poll (`2026-09-26` through `2026-12-26`, `87` unique verified CIKs, `0` poll errors).

> **Governance note (AGENTS.md §3 & §4):** SEC 8-K filings are **dated primary-source leads** for human/integrator verification — never automatic status changes. No canonical files under `data/` are modified by this PR.

## 1. Executive Summary

| Metric | Value | Scope / Basis |
| :--- | ---: | :--- |
| Existing active orgs with `SEC_CIK` on `main` | **76** | `data/registry_links.csv` (`registry=SEC_CIK`) |
| Newly verified SEC CIK candidates (review packet) | **+15** | **10** direct `SEC_CIK` + **5** `SEC_CIK_PARENT_FILER` (live `data.sec.gov/submissions/` verified) |
| Held / rejected candidates (zero false positives) | **5** | Includes hand-caught software homonym reject (`ORG-000174` Vertex seals vs. VERX) and stale ticker `B` (Barrick Mining) |
| Unique public polymer CIKs polled (`>= 2026-09-26`) | **87** | `0` HTTP/parse errors at < 6 req/s |
| Material 8-K / 6-K filings captured (90 days) | **122** | `13` Atlas maintenance leads, `77` dual-lane, `32` Marcom watch |
| Item 2.05 (Restructuring / Exit / Disposal) | **5** | Goodyear (`GT`, PIC member), STERIS (`STE`), Albemarle (`ALB`), GrafTech (`EAF`), Westlake (`WLK`) |
| Item 2.01 (Completed M&A / Disposition) | **2** | STERIS (`STE`), Brady (`BRC`) |
| Item 5.01 (Change in Control) | **2** | Core Molding Technologies (`CMT`), Brady (`BRC`) |
| Item 5.02 (Executive / Director Changes) | **58** | Leadership transitions across public polymer issuers |
| Item 1.01 (Material Definitive Agreements) | **24** | Strategic agreements, credit facilities, M&A agreements |

## 2. High-Priority Atlas Maintenance Leads (Restructuring, M&A, Control, Impairments)

| Filing Date | Org ID | Organization | Ticker | PIC Member | Form | Items | Signal Tags | Filing |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| 2026-12-16 | `ORG-002889` | Ingevity Corporation | `NGVT` | false | 8-K | `1.01;2.06;7.01;9.01` | `1.01:partnership_or_agreement;2.06:material_impairment` | [SEC Filing](https://www.sec.gov/Archives/edgar/data/1653477/000114036126048221/ef20087803_8k.htm) |
| 2026-12-14 | `ORG-002903` | Yunhong Green CTI Ltd. | `YHGJ` | false | 8-K | `1.02` | `1.02:contract_termination` | [SEC Filing](https://www.sec.gov/Archives/edgar/data/1042187/000149315226056655/form8-k.htm) |
| 2026-12-09 | `ORG-001549` | STERIS Corporation | `STE` | false | 8-K | `2.01;2.03;9.01` | `2.01:ma_acquisition_divestiture` | [SEC Filing](https://www.sec.gov/Archives/edgar/data/1757898/000119312526492126/d155495d8k.htm) |
| 2026-12-07 | `ORG-002888` | Albemarle Corporation | `ALB,ALB-PA` | false | 8-K | `2.05;2.06;7.01` | `2.05:restructuring_plant_exit;2.06:material_impairment` | [SEC Filing](https://www.sec.gov/Archives/edgar/data/915913/000091591326000136/alb-20261204.htm) |
| 2026-11-05 | `ORG-002883` | Brady Corporation | `BRC` | false | 8-K | `1.01;3.02;5.01;5.02;9.01` | `1.01:partnership_or_agreement;5.01:change_in_control;5.02:leadership_change` | [SEC Filing](https://www.sec.gov/Archives/edgar/data/746598/000074659826000052/brc-20261104.htm) |
| 2026-11-04 | `ORG-001549` | STERIS Corporation | `STE` | false | 8-K | `1.01;1.02;2.03;9.01` | `1.01:partnership_or_agreement;1.02:contract_termination` | [SEC Filing](https://www.sec.gov/Archives/edgar/data/1757898/000119312526447617/d533343d8k.htm) |
| 2026-11-04 | `ORG-001549` | STERIS Corporation | `STE` | false | 8-K | `2.02;2.05;9.01` | `2.05:restructuring_plant_exit` | [SEC Filing](https://www.sec.gov/Archives/edgar/data/1757898/000162828026070220/ste-20261104.htm) |
| 2026-10-30 | `ORG-002888` | Albemarle Corporation | `ALB,ALB-PA` | false | 8-K | `1.01;1.02;2.03;5.03;9.01` | `1.01:partnership_or_agreement;1.02:contract_termination` | [SEC Filing](https://www.sec.gov/Archives/edgar/data/915913/000091591326000124/alb-20261026.htm) |
| 2026-10-26 | `ORG-002772` | West Pharmaceutical Services Inc. | `WST` | false | 8-K | `1.01;1.02;2.03;9.01` | `1.01:partnership_or_agreement;1.02:contract_termination` | [SEC Filing](https://www.sec.gov/Archives/edgar/data/105770/000010577026000114/wst-20261026.htm) |
| 2026-10-26 | `ORG-000157` | GrafTech International | `EAF` | false | 8-K/A | `2.05` | `2.05:restructuring_plant_exit` | [SEC Filing](https://www.sec.gov/Archives/edgar/data/931148/000093114826000090/gti-20261020.htm) |
| 2026-10-16 | `ORG-002883` | Brady Corporation | `BRC` | false | 8-K/A | `2.01;9.01` | `2.01:ma_acquisition_divestiture` | [SEC Filing](https://www.sec.gov/Archives/edgar/data/746598/000074659826000049/brc-20260803.htm) |
| 2026-10-01 | `ORG-000003` | The Goodyear Tire & Rubber Company | `GT` | true | 8-K | `2.05` | `2.05:restructuring_plant_exit` | [SEC Filing](https://www.sec.gov/Archives/edgar/data/42582/000162828026064270/gt-20260929.htm) |
| 2026-09-29 | `ORG-003067` | Westlake Corporation | `WLK` | false | 8-K | `2.05;7.01` | `2.05:restructuring_plant_exit` | [SEC Filing](https://www.sec.gov/Archives/edgar/data/1262823/000126282326000067/wlk-20260924.htm) |
| 2026-09-29 | `ORG-000132` | The Sherwin-Williams Company | `SHW` | false | 8-K | `1.01;1.02;2.03;8.01;9.01` | `1.01:partnership_or_agreement;1.02:contract_termination;8.01:other_material_event` | [SEC Filing](https://www.sec.gov/Archives/edgar/data/89800/000119312526405960/d147868d8k.htm) |
| 2026-09-28 | `ORG-000756` | Core Molding Technologies, Inc. | `CMT` | false | 8-K | `5.01;9.01` | `5.01:change_in_control` | [SEC Filing](https://www.sec.gov/Archives/edgar/data/1026655/000102665526000059/cmt-20260928.htm) |

## 3. PIC Member 8-K Filings in Window (`pic_member=true`)

| Filing Date | Org ID | Organization | Ticker | Form | Items | Signal Tags | Filing |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| 2026-12-10 | `ORG-000003` | The Goodyear Tire & Rubber Company | `GT` | 8-K | `5.02` | `5.02:leadership_change` | [SEC Filing](https://www.sec.gov/Archives/edgar/data/42582/000162828026078424/gt-20261207.htm) |
| 2026-11-09 | `ORG-000003` | The Goodyear Tire & Rubber Company | `GT` | 8-K | `5.02;7.01;9.01` | `5.02:leadership_change` | [SEC Filing](https://www.sec.gov/Archives/edgar/data/42582/000162828026071879/gt-20261108.htm) |
| 2026-11-05 | `ORG-000003` | The Goodyear Tire & Rubber Company | `GT` | 8-K | `5.02` | `5.02:leadership_change` | [SEC Filing](https://www.sec.gov/Archives/edgar/data/42582/000162828026071125/gt-20261101.htm) |
| 2026-10-27 | `ORG-000003` | The Goodyear Tire & Rubber Company | `GT` | 8-K | `5.02` | `5.02:leadership_change` | [SEC Filing](https://www.sec.gov/Archives/edgar/data/42582/000162828026067615/gt-20261027.htm) |
| 2026-10-09 | `ORG-000003` | The Goodyear Tire & Rubber Company | `GT` | 8-K/A | `5.02` | `5.02:leadership_change` | [SEC Filing](https://www.sec.gov/Archives/edgar/data/42582/000162828026065543/gt-20261005.htm) |
| 2026-10-09 | `ORG-000001` | Avient Corporation | `AVNT` | 8-K | `2.02;5.02;7.01;9.01` | `5.02:leadership_change` | [SEC Filing](https://www.sec.gov/Archives/edgar/data/1122976/000119312526418501/d158162d8k.htm) |
| 2026-10-01 | `ORG-000003` | The Goodyear Tire & Rubber Company | `GT` | 8-K | `2.05` | `2.05:restructuring_plant_exit` | [SEC Filing](https://www.sec.gov/Archives/edgar/data/42582/000162828026064270/gt-20260929.htm) |
| 2026-10-01 | `ORG-000003` | The Goodyear Tire & Rubber Company | `GT` | 8-K | `5.02` | `5.02:leadership_change` | [SEC Filing](https://www.sec.gov/Archives/edgar/data/42582/000162828026064281/gt-20260925.htm) |

## 4. Newly Verified SEC CIK Candidates (`proposed_sec_ciks.csv`)

| Org ID | Atlas Legal Name | HQ | Proposed Registry | 10-Digit CIK | Ticker | SEC Entity Name | SIC |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| `ORG-001549` | STERIS Corporation | Mentor, OH | `SEC_CIK` | `0001757898` | `STE` | STERIS plc | `3842` |
| `ORG-002173` | PureCycle Technologies, Inc. | Ironton, OH | `SEC_CIK` | `0001830033` | `PCT,PCTBP,PCTTU,PCTTW` | PureCycle Technologies, Inc. | `2821` |
| `ORG-002344` | Donaldson Co. Inc. | Feasterville, PA | `SEC_CIK` | `0000029644` | `DCI` | DONALDSON Co INC | `3564` |
| `ORG-002440` | Armstrong World Industries, Inc. | Lancaster, PA | `SEC_CIK` | `0000007431` | `AWI` | ARMSTRONG WORLD INDUSTRIES INC | `3089` |
| `ORG-002547` | Patrick Industries, Inc. | Mt Joy, PA | `SEC_CIK` | `0000076605` | `PATK` | PATRICK INDUSTRIES INC | `3714` |
| `ORG-002772` | West Pharmaceutical Services Inc. | Exton, PA | `SEC_CIK` | `0000105770` | `WST` | WEST PHARMACEUTICAL SERVICES INC | `3841` |
| `ORG-003981` | Waste Management, Inc. | Houston, TX | `SEC_CIK` | `0000823768` | `WM` | WASTE MANAGEMENT INC | `4953` |
| `ORG-004329` | Gates Corporation | Denver, CO | `SEC_CIK` | `0001718512` | `GTES` | Gates Industrial Corp Ltd. | `3560` |
| `ORG-004877` | NOV Inc. | Houston, TX | `SEC_CIK` | `0001021860` | `NOV` | NOV Inc. | `3533` |
| `ORG-007316` | UFP Technologies, Inc. | Newburyport, MA | `SEC_CIK` | `0000914156` | `UFPT` | UFP TECHNOLOGIES INC | `3841` |
| `ORG-003360` | Valmont Composite Structures | Newberry, SC | `SEC_CIK_PARENT_FILER` | `0000102729` | `VMI` | VALMONT INDUSTRIES INC | `3440` |
| `ORG-004247` | Lippert Components, Inc. | Elkhart, IN | `SEC_CIK_PARENT_FILER` | `0000763744` | `LCII` | LCI INDUSTRIES | `3714` |
| `ORG-004330` | Oxy Vinyls LP | Dallas, TX | `SEC_CIK_PARENT_FILER` | `0000797468` | `OXY` | OCCIDENTAL PETROLEUM CORP /DE/ | `1311` |
| `ORG-004331` | Occidental Chemical Corporation | Dallas, TX | `SEC_CIK_PARENT_FILER` | `0000797468` | `OXY` | OCCIDENTAL PETROLEUM CORP /DE/ | `1311` |
| `ORG-004600` | Afton Chemical Corporation | Richmond, VA | `SEC_CIK_PARENT_FILER` | `0001282637` | `NEU` | NEWMARKET CORP | `2860` |

## 5. False Positives Caught & Held (`held_sec_candidates.csv`)

- **`ORG-000174` Vertex, Inc. (Mogadore, OH)** — rejected (`REJECT_WRONG_INDUSTRY`): Atlas record is a private elastomeric seal manufacturer (`vertexseals.com`), whereas SEC CIK `0001806837` (`VERX`, SIC `7372`) is a Pennsylvania tax-software company. Now guarded automatically in `scripts/watch_sec_edgar.py` (`NON_INDUSTRIAL_SIC_PREFIXES`).
- **`ORG-003375` Synventive Molding Solutions, Inc. (MA)** — held (`HOLD_LOW_BINDING`): stale `stock_ticker=B` (formerly Barnes Group, taken private by Apollo) now resolves to `BARRICK MINING CORP`.
- **`ORG-002916` Exxon Mobil Corporation**, **`ORG-003655` Legend Brands Inc.**, **`ORG-004252` Carlstar Group LLC** — held for explicit parent/holding-company review before minting a `SEC_CIK` link.

## 6. Reproduction

```bash
python3 scripts/test_watch_sec_edgar.py
python3 tasks/sec-cik-and-8k-pilot-2026-12-26/check.py --self-test
python3 scripts/watch_sec_edgar.py --repo-root . --since 2026-09-26 --out-dir /tmp/sec_pilot
```
