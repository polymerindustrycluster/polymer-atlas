# Ohio Foreign Direct Investment (FDI) View & 12-Month Staggered Re-Verification Schedule

**Date:** 2026-12-26 | **Scope:** Active Atlas organizations (`status=active`, `4,894`) and active establishments (`operating_status=active`, `6,843` total = `6,835` US [`country=US`] + `8` non-US [7 `CA`, 1 `GB`]). Active US Ohio sites: **`1,871`** (`1,483` Tiers A–C [A:381, B:523, C:579] + `388` Tier U unverified). Active US PIC-18 sites: **`1,042`** (`877` Tiers A–C [A:238, B:318, C:321] + `165` Tier U unverified). Addresses `IDEAS_AND_RESOURCES.md` **D-07** (FDI view) and **C-01** (Staggered re-verification rotation).

## 1. Foreign Direct Investment (FDI) — Evidence-Only Attribution (IDEA D-07)

Ownership is classified **strictly from canonical Atlas columns** (`hq_country`, `parent_org_id` chain, `ultimate_parent_name` explicit country tags / legal suffixes, and `stock_ticker` foreign-exchange tags). No external or hardcoded company-nationality list is used (AGENTS.md §4). Because most Ohio owners lack parent/ultimate-parent evidence in the Atlas, **no percentage share of Ohio sites is reported** — unknown ownership is never treated as domestic.

### Ownership Classification Coverage (Active Orgs, Ohio Owners, and Active Ohio Sites)

| Ownership Class | Active Orgs (all) | Ohio Active-Site Owner Orgs | Active US Ohio Sites |
| :--- | ---: | ---: | ---: |
| Detected foreign-owned (`foreign_detected`) | 288 | 52 | 75 |
| Stated domestic (`stated_domestic`, explicit trailing US parent tag) | 0 | 0 | 0 |
| Joint venture (`joint_venture`) | 6 | 2 | 2 |
| Ambiguous / unverified (`ambiguous_or_unverified`) | 17 | 6 | 6 |
| Parent recorded, country unstated (`parent_unstated`) | 651 | 216 | 295 |
| Unknown — no parent/foreign-HQ evidence (`unknown`) | 3,932 | 1,371 (82.2%) | 1,471 |
| Owner org not `status=active` or missing from org shards | — | 21 | 22 |
| **Total** | **4,894** | **1,668** | **1,871** |

- **Detected foreign-owned minimum (Atlas-sourced only):** **`288`** active organizations owning **`510`** active US sites (`country=US`), **`75`** active US Ohio sites, and **`49`** active US PIC-18 sites.
- **Missing-evidence floor:** Of **`1,668`** Ohio active-site owner IDs (`1,647` with `status=active` + `21` non-active or missing from org shards), **`1,372`** active owner IDs carry neither `ultimate_parent_name` nor `parent_org_id` (`1,371` with blank or `US` `hq_country`, plus `1` with non-US `hq_country`). Another `216` active Ohio owner IDs name a parent without an Atlas country tag, legal suffix, or foreign-exchange ticker.
- **Structural data gap (`IDEA D-07`):** Only **`37`** active organizations currently have a non-US `hq_country`; `foreign_detected` attribution basis counts: `{"direct_hq_country": 37, "explicit_parent_country_tag": 64, "foreign_exchange_ticker": 8, "legal_suffix": 171, "parent_org_hq_country": 8}`. Minting sourced `organizations_INTL.csv` parent rows with `parent_org_id` edges remains the way to measure true FDI share.
- **Legal domicile vs. operating HQ caveat:** Legal-form suffixes (`plc`, `S.A.`, `B.V.`, `N.V.`, `AG`, `GmbH`, `Co., Ltd.`) indicate foreign incorporation conventions only and do not establish operating headquarters or distinguish countries within a suffix group (for example, `STERIS plc` is matched by `plc` as `UK_IE_SUFFIX` while Atlas subsidiary records list Mentor, OH).

### Active US Polymer Establishments by Detected Foreign Parent Country / Suffix Class

| Country / Legal-Suffix Class | Active US Sites | Active Ohio Sites | Active PIC-18 Sites |
| :--- | ---: | ---: | ---: |
| DACH (DE/AT/CH legal suffix) (`DACH_SUFFIX`) | 106 | 5 | 4 |
| East Asia (Co., Ltd. suffix) (`EAST_ASIA_SUFFIX`) | 74 | 13 | 7 |
| United Kingdom (`GB`) | 59 | 8 | 4 |
| UK/IE/Channel Islands (plc legal suffix) (`UK_IE_SUFFIX`) | 47 | 10 | 9 |
| Japan (`JP`) | 33 | 5 | 0 |
| Italy (`IT`) | 28 | 5 | 4 |
| Germany (`DE`) | 26 | 6 | 5 |
| Canada (`CA`) | 26 | 2 | 1 |
| France (`FR`) | 23 | 0 | 0 |
| Sweden (`SE`) | 19 | 7 | 7 |
| EU/LatAm (S.A. suffix) (`EU_SA_SUFFIX`) | 17 | 3 | 2 |
| Belgium (`BE`) | 9 | 2 | 0 |
| Luxembourg (`LU`) | 5 | 1 | 0 |
| Denmark (`DK`) | 4 | 1 | 1 |
| Netherlands (`NL`) | 4 | 2 | 1 |
| Turkey (`TR`) | 3 | 0 | 0 |
| India (`IN`) | 3 | 1 | 1 |
| Finland (`FI`) | 3 | 0 | 0 |
| Taiwan (`TW`) | 3 | 0 | 0 |
| Singapore (`SG`) | 3 | 0 | 0 |

### Top Detected Foreign Parent Groups Operating Active US Ohio Polymer Sites

| Parent / Group (from Atlas columns) | Country / Class | Active Ohio Sites |
| :--- | :--- | ---: |
| Amcor plc | United Kingdom (`GB`) | 8 |
| HEXPOL AB | Sweden (`SE`) | 7 |
| Synthomer plc | UK/IE/Channel Islands (plc legal suffix) (`UK_IE_SUFFIX`) | 4 |
| Shin-Etsu Chemical Co., Ltd. | East Asia (Co., Ltd. suffix) (`EAST_ASIA_SUFFIX`) | 3 |
| STERIS plc | UK/IE/Channel Islands (plc legal suffix) (`UK_IE_SUFFIX`) | 3 |
| Continental AG | DACH (DE/AT/CH legal suffix) (`DACH_SUFFIX`) | 2 |
| Spazzolplastica S.r.l. (Italy) | Italy (`IT`) | 2 |
| Tarkett S.A. | EU/LatAm (S.A. suffix) (`EU_SA_SUFFIX`) | 2 |
| Sumitomo Bakelite Co., Ltd. | East Asia (Co., Ltd. suffix) (`EAST_ASIA_SUFFIX`) | 2 |
| ABC Technologies Inc. (Toronto, Canada) | Canada (`CA`) | 2 |
| Sunstar Engineering (Japan) | Japan (`JP`) | 2 |
| Schill + Seilacher "Struktol" GmbH | DACH (DE/AT/CH legal suffix) (`DACH_SUFFIX`) | 1 |
| Ravizza Packaging Srl (Italy) | Italy (`IT`) | 1 |
| MKV GmbH Kunststoffgranulate (Germany) | Germany (`DE`) | 1 |
| G3 Mixing Technologies (Italy) | Italy (`IT`) | 1 |
| Mewar Group (India) | India (`IN`) | 1 |
| Eaton Corporation plc | UK/IE/Channel Islands (plc legal suffix) (`UK_IE_SUFFIX`) | 1 |
| Hankook Tire & Technology Co., Ltd. | East Asia (Co., Ltd. suffix) (`EAST_ASIA_SUFFIX`) | 1 |
| Dätwyler Holding AG | DACH (DE/AT/CH legal suffix) (`DACH_SUFFIX`) | 1 |
| Yokohama Rubber Co., Ltd. | East Asia (Co., Ltd. suffix) (`EAST_ASIA_SUFFIX`) | 1 |

### Joint Ventures & Ambiguous Ownership Excluded from Single-Country FDI

`6` `joint_venture` and `17` `ambiguous_or_unverified` active organizations are excluded from single-country foreign counts (including 50/50 JVs, represented principals, spin-offs, pending acquisitions, and dual/multi-parent text).

## 2. Freshness Cliff Audit & 12-Month Staggered Re-Verification Schedule (IDEA C-01)

- **The cliff (org vs. site denominators):** **`3,887` of `4,894` active organizations (`79.4%`)** carry `last_verified` in **`2026-10`**. At the **site** level, `5,561` of `6,835` active US sites (plus `8` non-US = `5,569` of `6,843` total active sites) carry `last_verified` in `2026-10`. Note that the rotation table schedules **organizations**, not sites.
- **Rotation >12-month spillover gap:** Because the schedule orders by priority cohort before `last_verified`, **`519` active organizations** are scheduled more than 12 months after their `last_verified` month (132 checked `2026-10`, 387 checked `2026-11`). Re-sorting by `last_verified` month first would eliminate this spillover but would push some `WATCH_OR_MEMBER` and `PIC_18` records out of Q1 2027.
- **Staggered rotation design:** Every active organization is deterministically assigned to one of 12 balanced monthly batches (`2027-01` through `2027-12`, 407–408 orgs/month = 1/12th of active orgs), ordered strictly by: `monitor_watch=true` → PIC Members → PIC-18 → Rest of Ohio → National, and within each cohort by `Tier A → B → C → U` and oldest `last_verified` first.

| Rotation Month | Total Orgs | Watch / PIC Members | PIC-18 Non-Members | Other Ohio | National | Tier A Included |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: |
| `2027-01` | 408 | 52 | 356 | 0 | 0 | 358 |
| `2027-02` | 408 | 0 | 408 | 0 | 0 | 0 |
| `2027-03` | 408 | 0 | 123 | 285 | 0 | 265 |
| `2027-04` | 408 | 0 | 0 | 408 | 0 | 0 |
| `2027-05` | 408 | 0 | 0 | 27 | 381 | 381 |
| `2027-06` | 407 | 0 | 0 | 0 | 407 | 43 |
| `2027-07` | 408 | 0 | 0 | 0 | 408 | 0 |
| `2027-08` | 408 | 0 | 0 | 0 | 408 | 0 |
| `2027-09` | 408 | 0 | 0 | 0 | 408 | 0 |
| `2027-10` | 408 | 0 | 0 | 0 | 408 | 0 |
| `2027-11` | 408 | 0 | 0 | 0 | 408 | 0 |
| `2027-12` | 407 | 0 | 0 | 0 | 407 | 0 |

## 3. Reproduction

```bash
python3 scripts/test_fdi_and_freshness.py
python3 scripts/build_fdi_and_freshness_brief.py --repo-root . --out-md docs/reviews/OHIO_FDI_AND_FRESHNESS_BRIEF_2026-12-26.md --check
```
