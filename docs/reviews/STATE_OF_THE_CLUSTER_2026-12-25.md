# State of the Polymer Cluster — 2026-12-25

> Generated deterministically by `scripts/build_cluster_report.py` from canonical `data/*.csv` shards and official public reference datasets (`docs/denominators/`, `docs/indicators/`). Every figure states its **unit and filter** (`AGENTS.md` §7). Organizations ≠ establishments/sites ≠ ultimate parents; unknown/blank fields are reported explicitly and never treated as zero; **count ratios against QCEW are not matched-facility coverage**.

## 1. Executive Snapshot (Canonical Atlas Inventory)

| Layer / Geography | Unit & Filter | Count |
|---|---|---:|
| Organizations (all rows) | parent-organization rows, all statuses & tiers (incl. tombstones/U) | 5,026 |
| Organizations (headline) | parent-organization rows, `status=active`, tiers A–C | 4,842 |
| Sites (all rows) | establishment/site rows, all states, statuses & tiers | 7,196 |
| Sites (headline US+INTL) | site rows, `operating_status=active`, tiers A–C | 6,455 |
| **PIC-18 Footprint** | site rows in 18 Northeast Ohio counties, `active`, tiers A–C (`791` unique owning org IDs) | **877** |
| Rest of Ohio | Ohio site rows outside PIC-18, `active`, tiers A–C | 606 |
| Ohio Total | Ohio site rows, `active`, tiers A–C (`1,330` unique owning org IDs) | 1,483 |
| Outside Ohio | non-OH site rows, `active`, tiers A–C | 4,972 |
| Ecosystem Institutions & Offices | `data/ecosystem.csv` rows (Ring 5, all statuses/tiers) | 408 |
| Researchers (Faculty & Fed-Lab Staff) | `data/people.csv` non-deceased rows (`1,614` total: `0` `status=active`, `1,614` blank `status`, `0` `status=deceased`) | 1,614 |
| Academic & Workforce Programs | `data/programs.csv` rows | 253 |
| Testing & Pilot Equipment | `data/equipment.csv` rows | 3,209 |
| Lab Finder Test Offerings | `data/lab_test_offerings.csv` live rows across `491` cataloged methods & `16` live accreditations (`560` scope-method links) | 337 |
| Trade Shows & Participation | `data/events.csv` series (`1,946` `event_participation.csv` org×edition×role rows) | 98 |
| Provenance & Verification | `data/evidence_*.csv` rows (`7,180` Wayback `archive_links`, `8,106` `registry_links`, `9,658` `value_basis`) | 49,008 |

### Active Tier A–C Sites by Concentric Ring

| Ring | PIC-18 Active A–C Sites | Ohio Active A–C Sites | All Active A–C Sites |
|---|---:|---:|---:|
| Ring 1 — Core Producers & Processors | 476 | 833 | 3,984 |
| Ring 2 — Materials, Compounding & Formulated | 164 | 270 | 1,550 |
| Ring 3 — Polymer Value Chain | 189 | 299 | 791 |
| Ring 4 — Downstream OEMs & Heavy Users | 41 | 74 | 115 |
| Ring 5 — Ecosystem | 7 | 7 | 15 |

- **Ring inheritance (blank site `ring_primary`):** **18** of 877 PIC-18, **26** of 1,483 Ohio, and **181** of 6,455 all active tier A–C sites have no `ring_primary` of their own and inherit the owning organization's ring.

## 2. Northeast Ohio (PIC-18) County Profile & Official Benchmarks

Atlas counts below cover **active, tier A–C site rows** per PIC-18 county (both all rings and `naics_primary` starting `326`). Official county benchmarks come from **BLS QCEW 2024 annual averages** (private sector, NAICS 326, `docs/denominators/qcew_county_polymer_ohio_pa_2023_2024.csv`). A dash (`—`) indicates BLS disclosure suppression (`disclosure_code=N`), never zero.

| County (OH) | Atlas Active A–C Sites (All) | Atlas Active A–C `326*` Sites | QCEW 2024 `326` Estabs | QCEW 2024 `326` Employment | QCEW 2024 Avg Pay |
|---|---:|---:|---:|---:|---:|
| Summit | 220 | 91 | 77 | 3,960 | $63,517 |
| Cuyahoga | 179 | 75 | 69 | 2,192 | $60,924 |
| Lake | 70 | 34 | 23 | 1,278 | $59,695 |
| Portage | 70 | 46 | 40 | 2,950 | $71,932 |
| Stark | 51 | 28 | 29 | 1,192 | $53,045 |
| Geauga | 41 | 31 | 28 | 1,871 | $67,793 |
| Medina | 41 | 19 | 23 | 1,179 | $67,400 |
| Lorain | 39 | 21 | 19 | 849 | $65,432 |
| Ashtabula | 31 | 24 | 19 | 1,428 | $55,474 |
| Mahoning | 27 | 21 | 19 | 627 | $51,068 |
| Tuscarawas | 27 | 20 | 23 | 1,534 | $64,200 |
| Wayne | 24 | 15 | 16 | 736 | $50,437 |
| Trumbull | 13 | 5 | 13 | 332 | $86,308 |
| Erie | 12 | 4 | 1 | — | — |
| Huron | 12 | 7 | 13 | 1,185 | $59,498 |
| Ashland | 7 | 5 | 6 | 539 | $52,912 |
| Richland | 7 | 4 | 6 | — | — |
| Columbiana | 6 | 3 | 7 | 844 | $44,828 |
| **PIC-18 Sum (published QCEW cells)** | **877** | **453** | **431** | **22,696** *(excl. 2 suppressed)* | — |

- **NAICS source basis for the 453 PIC-18 `326*` sites (`AGENTS.md` §4):** **394 of 453** (87.0%) are `researcher_inferred` (237) or `directory_assigned` (157). Full breakdown: `researcher_inferred` 237, `directory_assigned` 157, `government_filing` 44, `company_disclosed` 15.

### Census CBP 2023 PIC-18 Context (Published County-Industry Cells)

| 2017 NAICS | Published PIC-18 Counties | Absent Cells | Sum of Published Establishments | Sum of Published Employment |
|---|---:|---:|---:|---:|
| `3252` | 8 | 10 | 51 | 3,096 |
| `3261` | 18 | 0 | 294 | 21,514 |
| `3262` | 13 | 5 | 103 | 6,173 |

- **2022 Census Commodity Flow Survey (Ohio origin, SCTG 24 plastics & rubber, incl. exports):** estimated **$41.0 billion** (CV 14.3%) and **10.6 million U.S. short tons** (CV 20.6%) (`docs/denominators/cfs_ohio_shipments_2022.csv`).

## 3. National Footprint vs BLS QCEW 2024 (NAICS 326)

Nationally, the Atlas holds **3,097 active tier A–C U.S. site rows coded `naics_primary=326*`** against **14,375 private BLS QCEW 2024 NAICS 326 establishments** (**21.5%** count ratio; count ratio is **not** matched-facility coverage). Below are all major polymer states (`>=400` QCEW 2024 NAICS 326 establishments), ordered by count ratio:

| State | Atlas Active A–C `326*` Sites | QCEW 2024 `326` Estabs | Count Ratio | Atlas Active A–C Sites (All NAICS) | QCEW 2024 `326` Employment |
|---|---:|---:|---:|---:|---:|
| OH | 792 | 917 | 86.4% | 1,483 | 54,846 |
| PA | 395 | 644 | 61.3% | 759 | 39,698 |
| IN | 128 | 514 | 24.9% | 228 | 37,661 |
| NC | 103 | 455 | 22.6% | 220 | 35,733 |
| WI | 87 | 453 | 19.2% | 172 | 32,666 |
| TN | 69 | 417 | 16.5% | 128 | 24,556 |
| MI | 121 | 780 | 15.5% | 258 | 39,518 |
| GA | 75 | 538 | 13.9% | 181 | 25,706 |
| NY | 50 | 424 | 11.8% | 111 | 20,140 |
| SC | 51 | 445 | 11.5% | 125 | 26,733 |
| TX | 107 | 971 | 11.0% | 396 | 44,598 |
| IL | 68 | 806 | 8.4% | 197 | 43,168 |
| FL | 50 | 828 | 6.0% | 115 | 14,502 |
| CA | 75 | 1,284 | 5.8% | 192 | 41,042 |

## 4. Macro Economic Pulse (`docs/indicators/catalog.csv`)

Context benchmarks only — never used as record-level evidence.

| Indicator | Geo | Latest Date | Latest Value | Units | Source |
|---|---|---|---:|---|---|
| Gross domestic product (GDP) by state: Plastics and rubber products manufacturing - United States | US | 2025-01-01 | 94074 | Millions of current dollars | BEA |
| Gross domestic product (GDP) by state: Plastics and rubber products manufacturing - Texas | TX | 2025-01-01 | 6883 | Millions of current dollars | BEA |
| Gross domestic product (GDP) by state: Plastics and rubber products manufacturing - Ohio | OH | 2025-01-01 | 6359.3 | Millions of current dollars | BEA |
| Gross domestic product (GDP) by state: Plastics and rubber products manufacturing - California | CA | 2025-01-01 | 5983.5 | Millions of current dollars | BEA |
| Gross domestic product (GDP) by state: Plastics and rubber products manufacturing - Pennsylvania | PA | 2025-01-01 | 5590.4 | Millions of current dollars | BEA |
| Gross domestic product (GDP) by state: Plastics and rubber products manufacturing - Illinois | IL | 2025-01-01 | 5450.5 | Millions of current dollars | BEA |
| All Employees, Plastics and Rubber Products Manufacturing | US | 2026-09-01 | 694.9 | Thousands of Persons | FRED |
| Average hourly earnings of all employees, plastics and rubber products manufacturing, seasonally adjusted | US | 2026-09-01 | 31.9 | Dollars per hour | BLS |
| Producer Price Index by Industry: Plastics and Rubber Products Manufacturing | US | 2026-09-01 | 269.793 | Index Dec 1984=100 | FRED |
| Industrial Production: Manufacturing: Nondurable Goods: Plastics and Rubber Products (NAICS = 326) | US | 2026-09-01 | 94.1478 | Index 2017=100 | FRED |
| Average retail price of electricity, industrial sector - Ohio | OH | 2026-08-01 | 9.75 | Cents per kilowatt-hour | EIA |
| Average retail price of electricity, industrial sector - U.S. Total | US | 2026-08-01 | 9.64 | Cents per kilowatt-hour | EIA |

- **Ohio share of U.S. NAICS 326 current-dollar GDP (2025 BEA SAGDP2):** **6.76%** (`$6,359.3M` of `$94,074.0M`).

## 5. Capabilities, Markets & Establishment Size Profile (Active Tier A–C Sites)

Rankings below reflect **filled rows only**; blank/unknown rows are excluded from value tallies and never read as zero:

| Field | All Active A–C Sites (Filled / Total; Blank) | PIC-18 Active A–C Sites (Filled / Total; Blank) |
|---|---|---|
| `processes` | 2,352 of 6,455 filled (36.4%); 4,103 blank | 385 of 877 filled (43.9%); 492 blank |
| `materials` | 2,717 of 6,455 filled (42.1%); 3,738 blank | 309 of 877 filled (35.2%); 568 blank |
| `markets_served` | 410 of 6,455 filled (6.4%); 6,045 blank | 182 of 877 filled (20.8%); 695 blank |

| Top Processes (All; 2,352 of 6,455 filled; 4,103 blank) | Site Rows | Top Materials (All; 2,717 of 6,455 filled; 3,738 blank) | Site Rows | Top Markets (All; 410 of 6,455 filled; 6,045 blank) | Site Rows |
|---|---:|---|---:|---|---:|
| `injection_molding` | 417 | `polyethylene_pe` | 420 | `construction_building_products` | 103 |
| `coating_formulation` | 172 | `thermoplastics` | 394 | `medical_healthcare_general` | 103 |
| `mold_tool_making` | 144 | `elastomers_rubber` | 369 | `automotive_unspecified` | 102 |
| `assembly_secondary_ops` | 131 | `polyurethane_pu` | 290 | `aerospace_defense` | 97 |
| `polymerization` | 126 | `foams_polymeric` | 279 | `electronics_electrical` | 75 |
| `extrusion_unspecified` | 121 | `coatings` | 257 | `general_industrial` | 64 |
| `laminating` | 112 | `pvc` | 251 | `agriculture` | 43 |
| `printing_decorating_plastics` | 108 | `composites_frp` | 226 | `appliances` | 39 |
| `thermoforming_unspecified` | 105 | `polypropylene_pp` | 204 | `consumer_goods_housewares` | 39 |
| `die_cutting_converting` | 100 | `adhesives_sealants` | 156 | `medical_device` | 30 |

| Top Processes (PIC-18; 385 of 877 filled; 492 blank) | Site Rows | Top Materials (PIC-18; 309 of 877 filled; 568 blank) | Site Rows | Top Markets (PIC-18; 182 of 877 filled; 695 blank) | Site Rows |
|---|---:|---|---:|---|---:|
| `injection_molding` | 65 | `elastomers_rubber` | 87 | `construction_building_products` | 52 |
| `mold_tool_making` | 44 | `thermoplastics` | 53 | `automotive_unspecified` | 48 |
| `assembly_secondary_ops` | 43 | `pvc` | 53 | `electronics_electrical` | 38 |
| `die_cutting_converting` | 33 | `polyethylene_pe` | 47 | `medical_healthcare_general` | 37 |
| `rubber_mixing_compounding` | 29 | `silicones` | 43 | `aerospace_defense` | 37 |

- **Site employee-band fill (`employee_band_site`):** **469 / 877** (53.5%) on PIC-18 active A–C sites (`408` unknown/blank); **3,031 / 6,455** (47.0%) across all active A–C sites (`3,424` unknown/blank).

| Site Employee Band (`employee_band_site`) | PIC-18 Active A–C Sites | All Active A–C Sites |
|---|---:|---:|
| `1-9` | 59 | 113 |
| `10-49` | 189 | 955 |
| `50-99` | 108 | 748 |
| `100-249` | 80 | 783 |
| `250-499` | 20 | 276 |
| `500-999` | 9 | 105 |
| `1000-4999` | 2 | 29 |
| `5000+` | 0 | 3 |
| other *(grandfathered non-canonical strings, V-48)* | 2 | 19 |
| `unknown` / blank *(never read as zero)* | 408 | 3,424 |
| **Total active A–C sites** | **877** | **6,455** |

## 6. Testing Infrastructure, Equipment & Academic Talent Layer

- **Testing & pilot equipment (`data/equipment.csv`):** **3,209** instruments/lines at **107** host orgs — by `access_mode`: `fee_for_service` 1,750, `not_stated` 1,258, `collaboration` 191, `internal_only` 7, `member_access` 3.
- **Lab Finder test offerings (`data/lab_test_offerings.csv`):** **337** live offerings at **31** hosts across **491** cataloged methods (`data/test_methods.csv`) and **16** live lab accreditations (`560` accredited scope-method links) — by `access_mode`: `fee_for_service` 181, `not_stated` 156.
- **Academic & federal-lab layer:** **1,614** non-deceased researcher rows (`data/people.csv`; `1,614` total: `0` `status=active`, `1,614` blank `status`, `0` `status=deceased`), **253** named programs (`data/programs.csv`), and **343** IPEDS reference institutions (`10,486` completion rows; latest IPEDS year `2023` sum across 6 polymer/materials CIPs = `4,378` — reference floor, not census).

## 7. Evidence, Archive & Provenance Health

- **Verification tiers (all statuses):** Organizations — Tier A: **1,058**, Tier B: **2,620**, Tier C: **1,282**, Tier U: **66**; Sites — Tier A: **983**, Tier B: **3,374**, Tier C: **2,380**, Tier U: **459**.
- **Evidence rows (`49,008` total) by `source_class`:** `own_site` 23,563, `government_filing` 21,304, `directory` 1,359, `registry` 1,238, `press` 1,129, `harvest_roster` 414, `platform_category` 1.
- **Archive & registry crosswalk:** **7,180** Wayback `archive_links.csv` rows; **8,106** external `registry_links.csv` rows.
- **Per-value support (`data/value_basis.csv`, `9,658` rows):** `not_yet_checked` 8,897, `stated` 635, `implied` 67, `not_found_pending_refetch` 37, `filing` 22.
