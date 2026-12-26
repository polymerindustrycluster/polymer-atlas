# Ohio Foreign Direct Investment (FDI) View & 12-Month Staggered Re-Verification Schedule

**Date:** 2026-12-26 | **Scope:** Active Atlas organizations (`status=active`, `4,894`) and active sites (`operating_status=active`, `6,843` US / `1,871` OH / `1,042` PIC-18). Addresses `IDEAS_AND_RESOURCES.md` **D-07** (Foreign Direct Investment view) and **C-01** (Staggered re-verification rotation).

## 1. Foreign Direct Investment (FDI) in US & Ohio Polymer Manufacturing (IDEA D-07)

- **Foreign-owned footprint detected:** **`406`** active organizations owning **`826`** active US sites, **`138`** active Ohio sites (`7.4%` of Ohio's `1,871` active sites), and **`83`** active PIC-18 sites.
- **Structural data gap confirmed (`IDEA D-07`):** Only **`37`** active organizations currently have a non-US `hq_country`; the vast majority of foreign-owned US/Ohio plants are held under US subsidiary records whose foreign parent appears only in `ultimate_parent_name` or foreign exchange tickers (`basis_counts`: `{"known_multinational_parent": 171, "parent_org_hq_country": 8, "explicit_parent_country_tag": 66, "legal_suffix": 74, "known_multinational_subsidiary": 48, "direct_hq_country": 37, "foreign_exchange_ticker": 2}`). Minting dedicated `organizations_INTL.csv` parent rows with `parent_org_id` edges remains a high-ROI structural upgrade.

### Active Polymer Establishments by Foreign Parent Country

| Country / Legal-Suffix Class | Active US Sites | Active Ohio Sites | Active PIC-18 Sites |
| :--- | ---: | ---: | ---: |
| Japan (`JP`) | 148 | 33 | 14 |
| Germany (`DE`) | 117 | 20 | 14 |
| United Kingdom (`GB`) | 98 | 15 | 9 |
| France (`FR`) | 68 | 9 | 7 |
| DACH (DE/AT/CH legal suffix) (`DACH_SUFFIX`) | 47 | 1 | 1 |
| Canada (`CA`) | 45 | 3 | 1 |
| Netherlands (`NL`) | 41 | 7 | 4 |
| Switzerland (`CH`) | 31 | 4 | 2 |
| Sweden (`SE`) | 23 | 10 | 10 |
| Belgium (`BE`) | 23 | 4 | 2 |
| East Asia (Co., Ltd. suffix) (`EAST_ASIA_SUFFIX`) | 20 | 4 | 0 |
| Ireland (`IE`) | 19 | 5 | 5 |
| South Korea (`KR`) | 18 | 3 | 2 |
| UK/IE (plc legal suffix) (`UK_IE_SUFFIX`) | 17 | 2 | 1 |
| Italy (`IT`) | 15 | 5 | 4 |
| Austria (`AT`) | 10 | 1 | 0 |
| China (`CN`) | 9 | 1 | 0 |
| Mexico (`MX`) | 9 | 3 | 3 |
| Denmark (`DK`) | 8 | 2 | 1 |
| Finland (`FI`) | 8 | 1 | 0 |

### Top Foreign Parent Investors Operating Active Ohio Polymer Sites

| Foreign Parent / Group | Country | Active Ohio Sites |
| :--- | :--- | ---: |
| Amcor plc | United Kingdom (`GB`) | 8 |
| HEXPOL AB | Sweden (`SE`) | 7 |
| Compagnie de Saint-Gobain | France (`FR`) | 5 |
| Mitsui Chemicals group | Japan (`JP`) | 5 |
| Synthomer plc | United Kingdom (`GB`) | 4 |
| Bridgestone Corporation | Japan (`JP`) | 3 |
| Shin-Etsu Chemical Co., Ltd. | Japan (`JP`) | 3 |
| AkzoNobel Coatings Inc. | Netherlands (`NL`) | 3 |
| BASF Corporation | Germany (`DE`) | 3 |
| DIC Group | Japan (`JP`) | 3 |
| STERIS plc | Ireland (`IE`) | 3 |
| Continental AG | Germany (`DE`) | 2 |
| Spazzolplastica S.r.l. (Italy) | Italy (`IT`) | 2 |
| Tarkett S.A. | France (`FR`) | 2 |
| Orbia | Mexico (`MX`) | 2 |
| Sumitomo Bakelite Co., Ltd. | Japan (`JP`) | 2 |
| LANXESS Rhein Chemie | Germany (`DE`) | 2 |
| Röchling Group | Germany (`DE`) | 2 |
| INEOS USA | United Kingdom (`GB`) | 2 |
| LyondellBasell | Netherlands (`NL`) | 2 |

## 2. Freshness Cliff Audit & 12-Month Staggered Re-Verification Schedule (IDEA C-01)

- **The cliff:** **`3,887` of `4,894` active organizations (`79.4%`)** carry `last_verified` in **`2026-10`** (`5,569` of `6,843` active sites). Without a staggered cadence, nearly the entire Atlas ages past 12 months in October 2027 simultaneously.
- **Staggered rotation design:** Every active organization is deterministically assigned to one of 12 balanced monthly batches (`2027-01` through `2027-12`, ~408 orgs/month = 1/12th of the corpus), ordered strictly by: `monitor_watch=true` → PIC Members → PIC-18 → Rest of Ohio → National, and within each cohort by `Tier A → B → C → U` and oldest `last_verified` first.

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
python3 scripts/build_fdi_and_freshness_brief.py --repo-root . --out-md docs/reviews/OHIO_FDI_AND_FRESHNESS_BRIEF_2026-12-26.md
```
