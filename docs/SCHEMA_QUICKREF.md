# Polymer Atlas — Schema Quick Reference (Active Rules Index)

> **Concise index for agents and humans (IDEA `F-07`).** `AGENTS.md` and `docs/SCHEMA.md` are authoritative and win every conflict. This file distills the ~374 KB `docs/SCHEMA.md` to active rules, canonical tables, controlled-vocabulary counts, and exact section anchors. Parity with `docs/SCHEMA.md` and `docs/schema/vocab.json` is enforced by `scripts/test_schema_quickref.py`.

**SCHEMA version:** `v1.24.4` (2026-12-24 — §4.13 lets an OSHA Form 300A size row bind on the filing's company field).
**Full vocabularies:** `docs/schema/vocab.json` (derived from `scripts/validate.py` via `scripts/export_vocab.py`). Never invent a token; put off-vocab text in `*_other_note` or `notes` and flag it.

---

## 1. Ring Model & NAICS Doctrine (`SCHEMA.md` §1–§2)

One `ring_primary` (`1..5`) per record; optional `secondary_ring`. **Ring outranks NAICS.**

| Ring | Scope | Key Boundaries & Binding Precedent |
|---|---|---|
| **1 — Core Producers & Processors** | Physical transformation of resin/rubber on site or headline polymer/rubber product (molding, extrusion, compounding, resin/rubber synthesis, composites, tire/hose/seal/film/foam). | Standalone resin plants = Ring 1 `resin_production` + `materials_producer=true`. Excludes outsourced/brand-only or captive-packaging-only sites. Never inherit parent processes/ring to a site (B14, Parker rule). |
| **2 — Materials & Formulated Polymers** | Formulated polymer-binder materials: compounds, masterbatch, coatings, adhesives, sealants, elastomers, inks, colorants. | Raw precursors/monomers/additives without formulation belong in Ring 3 (B1–B29). |
| **3 — Value Chain** | For-profit polymer-specific suppliers/services (machinery, molds/tooling, resin distribution, testing labs, recycling/reprocessing, consulting). | Requires ≥50% polymer customers or explicit polymer marketing. `RING3_PROCESSES` (9 tokens) allowed in `processes[]` **only** when `ring_primary=3` (v1.19.8). |
| **4 — Downstream OEMs & Heavy Users** | Large downstream polymer buyers/users. | **2-of-3 test** recorded in `ring4_test`: **A** Volume/Value, **B** Performance-critical polymer spec, **C** Decision locality. 1 prong → `watchlist` (log borderline calls in `data/inclusion_log.csv`). |
| **5 — Ecosystem** | Non-commercial/mission entities (`ecosystem.csv`): universities, institutes, EDOs, trade associations, federal labs, incubators, workforce boards. | Named polymer program (3-prong test) or in-scope generalist EDO (`generalist=true`). Academic promotion requires 3-leg rule (v1.7.3/v1.7.5). |

- **NAICS provenance (§2.1, AGENTS §4):** Every NAICS requires `naics_primary_source_type` (`company_disclosed` \| `government_filing` \| `directory_assigned` \| `researcher_inferred`), `naics_source_name`, and `naics_confidence` (`high` \| `medium` \| `low`). A directory repeating a code stays `directory_assigned`.
- **Stated-not-inferred codes (§2.4, §4.16–§4.18):** Never infer/sharpen SIC↔NAICS from `ref_code_map.csv` (V-43). `researcher_inferred` is forbidden in `code_assignments.csv` (V-42).

---

## 2. Canonical Tables, Primary Keys & Shard Placement (`SCHEMA.md` §4 & Appendix C)

Canonical data lives in `data/*.csv` only. Never edit or commit `build/`, `polymer-atlas.db`, or `*_all.csv` (V-37).

| Table / File Pattern | PK & Prefix | Shard Rule (Appendix C) | Active Constraints |
|---|---|---|---|
| `data/organizations_*.csv` | `org_id` (`ORG-######`) | By `hq_state` (`<ST>` if USPS incl. DC/territories; else `INTL` if `hq_country` ∉ `{""/US/USA/UNITED STATES}`; else `US` residual [V-38 warn]). Sorted asc (V-36), identical headers (V-34). | V-65/V-68 floors; V-57 non-USPS `hq_state` needs `hq_country`; V-58 own-domain `newsroom_url`, nav-only `linkedin_url`; V-24 liveness trio; V-29 derived `tier1_qualifier` (never hand-edit); `hq_in_scope=ne_ohio` = PIC-18 only (v1.19.2); website fill requires own-site name + OH-locality replay (v1.20.2); `pic_relationship_stage` retired. |
| `data/sites_*.csv` | `site_id` (`SITE-######`) | By physical `state` (`<ST>` if USPS; else `INTL` if non-US `country` stated [v1.6.4]; else **V-35 error**, no residual). Sorted asc (V-36), identical headers (V-34). | V-65/V-68 floors; operator owns site; OH physical `county` + `county_source` required (never infer from mailing city/ZIP); `site_group_id` (`GRP-######`, V-33); derived `last_activity_date`/`source` via `derive_last_activity.py` (V-5); `employee_band_site` R13 5-source precedence + 10-yr cutoff; blank street map-listing 2-source route (v1.20.0); blank ZIP exact Census match (v1.13.2). |
| `data/ecosystem.csv` | `org_id` (`ORG-######`, shared w/ orgs) | Single file | `record_grain` ∈ `{institution, office}` (`program` banned, V-8); V-65/V-68; `polymer_program=true` requires `polymer_program_url` (V-13) & `programs.csv` rollup (V-16); `ipeds_unitid`/`ror_id` on `university_college` only (V-14); no phone numbers on offices. |
| `data/programs.csv` | `program_id` (`PROG-######`) | Single file | V-65/V-68; 3-prong named-program test (CIP alone never qualifies; prong b covers non-degree plastics training, v1.15.1); derived `level[]` (V-15); `scale_band` enrollment or IPEDS/published completions (<30 / 30–120 / >120); no personal emails. |
| `data/people.csv` | `person_id` (`PERSON-######`) | Single file | Professors + federal-lab research staff only (no uni staff scientists/postdocs/emeriti); V-65/V-68; `program_org_id` → `programs.csv` (V-11); `status=deceased` needs `evidence_people` `liveness` row (V-64); strict privacy (V-50/V-51/V-62). |
| `data/people_identifiers.csv` | `(person_id, identifier_type, identifier_id)` | Single file | `{ORCID, GOOGLE_SCHOLAR, WOS_RESEARCHER_ID, GITHUB}` exact-match only; unique per ID value (V-54). |
| `data/people_engagement.csv` | `engagement_id` (`ENG-######`) | Single file | Host/person-stated modes only (no OIEx/aggregators); no email URLs (V-53); `notes` ≤25 words; `withdrawn_date` never delete. |
| `data/members.csv` | `member_row_id` (`MBR-######`) | Single file | Public `polymerindustrycluster.org` list only (CRM banned V-50); `member_since` is 4-digit year (sole exception to full-ISO-date rule, R5). |
| `data/registry_links.csv` | `(org_id, registry, registry_id[, site_id])` | Single file | 16 registries; `site_id` allowed only for facility-grain (`FRS`, `TRI_TRIFID`, `FDA_FEI`, `RCRA_EPA_ID`, `NPDES_PERMIT_ID`) matching `org_id` (R10/V-6); `EIN` exact 9-digit + one-org dedupe alarm (v1.18); verify every ID at source. |
| `data/relationships.csv` | `relationship_id` (`REL-######`) | Single file | Both endpoints held (`from ≠ to`, V-26); `parent_of`/`successor_of`/`merged_into` **generated** from org cols (V-27; dual-parent JV exceptions CPChem `ORG-002910`, LACC `ORG-004202`); `dba_of`/`spun_off_from`/`member_of` (associations only, never PIC) authored; V-67. |
| `data/evidence_*.csv` | `evidence_id` (`EVD-######`) | Mirrors record shards (`evidence_organizations_<ST>`, `evidence_sites_<ST>`, `evidence_ecosystem`, `evidence_programs`, `evidence_people`). | Append-only; globally unique IDs (V-22); V-23/V-60 PMIR & licensed-source bars; V-25 tier restatement; V-65/V-68 presence floors; **V-66** archive required >`EVD-400501`; V-67 no staging pointers. |
| `data/archive_links.csv` | `evidence_id` (1:1 FK) | Single file | Append-only Wayback URL matching cited `source_ref` (V-59); **V-66** mandatory in same PR for new URL-citing evidence >`EVD-400501`. |
| `data/events.csv` | `event_id` (`EVT-######`) | Single file | Series grain only (no edition year/city in `name`); named-subject or PIC prong; never tier U; unique `pic_events_slug` (V-61). |
| `data/event_participation.csv` | `participation_id` (`EVP-######`) | Single file | Org × edition × role; harvest-only from banked snapshots; tier ≥B; V-67 no staging pointers; zero speaker/contact personal data. |
| `data/site_capabilities.csv` | `capability_id` (`CAP-######`) | Single file | Unique `(site_id, capability_type, term)` (V-31); §3.6 vocab (V-30); `company_disclosed`\|`government_filing` only; site-grain only; `review_status=review_hold` (v1.23.0) hides from views/releases while reserving key; `withdrawn_date` never delete. |
| `data/equipment.csv` | `equipment_id` (`EQP-######`) | Single file | Host-published page only (no aggregators/OIEx); §3.7 `equipment_class`; unique `(host_org_id, name)`; `site_id` belongs to host (V-52); V-67; no contact data. |
| `data/line_offers.csv` | `offer_id` (`OFFER-######`) | Single file | V-70 (v1.21.3): distributor `from_org_id`, optional held `to_org_id`, verbatim `producer_name_quoted`/`line_quoted`, 1:1 `evidence_id` (`offers_line_from` / `own_site` / `supports_U`) replayed via Wayback `id_` capture. |
| `data/test_methods.csv` | `method_id` (`TST-######`) | Single file | V-71 (v1.24.0–2): method catalog only (not an offer); year/part suffixes are distinct rows; unique folded `(standard_code, name)`; no contact data. |
| `data/lab_test_offerings.csv` | `offering_id` (`LTO-######`) | Single file | V-71: host's own-domain page; `access_mode` excludes `internal_only`; never inferred from scope/equipment; optional clean own-domain HTTPS `request_url` (v1.24.1); `withdrawn_date` never delete; no contact data. |
| `data/lab_accreditations.csv` | `accreditation_id` (`LAC-######`) | Single file | V-71: one scope cert at one exact `site_id`; preserve leading zeros on `certificate_number`; ≥1 scope method; optional A2LA `commercial_code` (`C1`\|`C2`\|`C3`) + source + date all-or-none (v1.24.2). |
| `data/accreditation_scope_methods.csv` | `scope_method_id` (`LSM-######`) | Single file | V-71: links `accreditation_id` × `method_id` with printed `material`/`restrictions`/`page`; independent from `lab_test_offerings`. |
| `data/value_basis.csv` | `(record_table, record_id, field, value)` | Single file | **Generated by `scripts/value_basis.py` (never hand-edit, V-69).** Precedence: `stated` > `filing` > reader verdict (`implied` \| `not_found_pending_refetch`) > `not_yet_checked` (+ `map_listing` streets). `not_found_pending_refetch` & 14 `SITE_TAG_HOLDS` (v1.23.1) hidden from site/releases. |
| `data/inclusion_log.csv` | Append-only log | Single file | Required for every borderline call, Ring 4 test, GOJO/STERIS exclusion, Parent-vs-division call, or shard move. |
| `data/ref_codes.csv` | `ref_code_id` (`RC-######`) | Single file | Governed `{NAICS, SIC, CIP, CPC, HS, OPENALEX}` universe (V-39); `polymer_bound=true` defines discovery perimeter only. |
| `data/ref_code_map.csv` | `map_id` (`RM-######`) | Single file | Published SIC↔NAICS concordance (V-40); query/reference only, never citable as assignment source (V-43). |
| `data/code_assignments.csv` | `assignment_id` (`CA-######`) | Single file | Org-grain stated codes (V-41); `researcher_inferred` banned (V-42); concordance banned (V-43); max 1 `primary` per org; V-67. |
| `data/ipeds_*.csv` | `unitid` / `program_key` / `(program_key, year)` | 3 single files | **Generated by `scripts/ipeds_build.py` (never hand-edit, V-63).** Reference only (6 CIPs, never evidence/tier input). |

---

## 3. Active Evidence, Gate & Working Rules (`SCHEMA.md` §4.13, §4.22, §4.24 & `AGENTS.md` §2a)

- **Tiers & presence floors (§4.1, §4.13):** Record tier (`A`/`B`/`C`/`U`) is capped by its weakest must-have field and checked against supporting evidence (V-25). **V-65:** live tier-A/B records need ≥1 supporting evidence row at own strength. **V-68:** tier-C/U records need ≥1 evidence row. Never add IDs to `scripts/validate_debt_baseline.json` (shrink-only).
- **Archive at capture (V-66, §4.22):** Every new URL-citing evidence row above `EVD-400501` requires a matching `data/archive_links.csv` Wayback row in the same PR. Named-source citations without URLs are exempt.
- **No staging pointers (V-67):** `source_ref` / `evidence_source_url` must cite a public URL, Wayback ref, or named public filing — never a local staging path, task folder, or CRM.
- **Own-site web binding proofs (§4.13, v1.19.6 / v1.20.2):** Every own-site web evidence row needs a row in `tasks/<folder>/BINDING_PROOF.csv` (`claim_sha256`, 0-based `capture_text` offset, quote ≥20 chars), `observed_date` within 30 days of merge, Wayback `id_` capture (within 2 yrs for street/market), `README.md` naming `Built by:`, and a second-family reader. Website fills (v1.20.2) must prove held name + OH locality on the domain's own page.
- **Strict structured filing/registry checks (§4.13, v1.21.2):** PASS requires (a) source record ID/raw-row locator + period/release in `source_ref`, (b) matching quoted city & stated ZIP5, (c) quoted operator matching owning org's legal/trade/former name, (d) allowed `source_class`, (e) readable filing date within 10 years.
- **OSHA Form 300A company rows (§4.13, v1.24.4):** `size_band` on `sites` may bind on `company_name`; `observed_date` = Dec 31 of filing year; exact `source_ref` + `claim_detail` format; contractor guard holds third-party/staffing/truncated/non-ASCII rows and multi-estab streets.
- **SAM.gov public extract (§4.13, v1.24.3):** `sites` `address` (`physical`) or `existence` only (`source_class=government_filing`); requires `sam_extract_code=A` and `evs_source=E&Y` (`D&B` or pre-2022-04-04 FAILs); full street+unit equality.
- **Data Axle library `size_band` & spelling fold (§1 R13 source 5, §4.13, v1.22.0/v1.22.1):** Fills blank `employee_band_site` only (lowest precedence among 5 R13 sources, never overwrites, 10-yr cutoff); `source_class=directory`, `supports_C` (`supports_U` on U); quotes only `company_name` + `address` (never vendor headcount/code/description); vendor band must nest inside one §4.4 `EMPLOYEE_BANDS` token.
- **LinkedIn company pages (§4.13, v1.21.0):** `source_class=linkedin_company`, `organizations` grain only, logged-out guest capture (`raw/linkedin/<sha256>.txt`); machine-passes Industry, Founded, and nested worldwide `employee_band_global`; Specialties/HQ/descriptions held for reading.
- **Certifications (R3c / R12):** Record in `certifications[]` only from a current certificate/page naming a non-superseded edition; edition-less claims go in site notes only.
- **Privacy (P1/P2/P2b, V-50/V-51/V-62, AGENTS §6):** Zero personal data (no personal emails, direct-dial/mobile phones, home addresses, PIC CRM citations, or personal-account URL patterns `?u=`, `/~`, `?unid=`, `researchdirectory.uc.edu/p/`). Honor removal requests next pass.
- **PR & review rules (`AGENTS.md` §2a, `scripts/check_pr_rules.py`):**
  - Never push to `main`; branch `agent/<harness>/<task-slug>`; claim in `tasks/QUEUE.md`.
  - Cap ≤1,000 new evidence rows and ≤1,000 new registry links per PR without a `DECISIONS.md` `size waiver` naming `branch=<full-branch>`.
  - PRs adding evidence or registry links require `tasks/<folder>/INPUTS.sha256` and `tasks/<folder>/check.py`.
  - Every `created_by` label on `main` needs a `PASS` `tasks/<folder>/AUDIT.md` before another `data/` PR merges.
  - Review tiers: `data/` PRs with reading/judgment/new evidence → **2 model families**; pure scripted mechanical `data/` PR with 0 new evidence and planted-defect test → **1 Codex review** (2026-11-24); non-data PRs → **1 review from another family**.

---

## 4. Entity Resolution, IDs & Counting Honesty (`SCHEMA.md` §5, `AGENTS.md` §3 & §7)

1. **Dedupe in order (`python3 scripts/atlas.py dedupe-check`):** (1) website domain across all org shards → (2) normalized name (incl. parenthetical `fka`/`dba`) → (3) physical street across all site shards → (4) `trade_names`/notes/`successor_org_id` → (5) normalized `site_name` (minus trailing locality). When in doubt, **do not merge**.
2. **IDs (`python3 scripts/atlas.py next-id --all`):** Always allocate `tree_wide_max + 1` across all shards (incl. tombstones). Never reuse an ID or fill a gap.
3. **Tombstones & status:** Never delete a row. Non-`active` statuses require dated primary/near-primary evidence (`status_date` + `status_source`). A WARN notice alone settles nothing; run Form 5500 before any closure REJECT.
4. **Honest counts:** Always name the **unit** and **filter** (e.g., *"6,455 active tier A–C site rows"*). Organizations ≠ sites ≠ ultimate parents. A count ratio is not matched coverage.

---

## 5. Controlled Vocabulary Index (`docs/schema/vocab.json` — 51 Vocabularies)

Multi-value fields use `;`. Read exact allowed strings from `docs/schema/vocab.json`.

| Vocabulary Key | Values | Governs | SCHEMA Section |
|---|---:|---|---|
| `ACCESS_MODES` | 5 | `equipment.access_mode` (and `lab_test_offerings` excl. `internal_only`) | §4.19 / §4.25 |
| `ADDRESS_ROLES` | 4 | `evidence.address_role` | §4.13 (v1.19) |
| `CADENCES` | 4 | `events.cadence` | §4.12.1 |
| `CAP_MATERIAL` | 25 | `site_capabilities.term` (`capability_type=material`) | §3.6 |
| `CAP_PROCESS` | 18 | `site_capabilities.term` (`capability_type=process`) | §3.6 |
| `CAP_PRODUCT` | 15 | `site_capabilities.term` (`capability_type=product_form`) | §3.6 |
| `CAP_REVIEW_STATUSES` | 1 | `site_capabilities.review_status` (or blank) | §4.15 (v1.23.0) |
| `CERTS` | 14 | `organizations.certifications` (multi, `;`) | §3.4 |
| `CIP_SOURCE_TYPES` | 3 | `programs.cip_source_type` | §4.11 |
| `CLAIM_TYPES` | 9 | `evidence.claim_type` | §4.13 |
| `CLASS_CEIL` | 8 | `evidence`: highest `tier_effect` per `source_class` | §4.13 |
| `CODE_SOURCE_TYPES` | 4 | `code_assignments.source_type` | §4.18 |
| `CODE_SYSTEMS` | 6 | `ref_codes.code_system`; `code_assignments.code_system` | §4.16 |
| `COUNTY_SOURCES` | 4 | `sites.county_source` | §4.5 (v1.6) |
| `CREDENTIALS` | 9 | `programs.credential_types` | §4.11 |
| `EMPLOYEE_BANDS` | 9 | `organizations.employee_band_ohio`; `sites.employee_band_site` | §4.4 |
| `ENGAGEMENT` | 8 | `programs.engagement_modes` | §4.11 |
| `ENTITY_TYPE` | 11 | `organizations.entity_type` | §4.4 |
| `EQUIPMENT_CLASSES` | 39 | `equipment.equipment_class` | §3.7 (v1.9) |
| `EVENT_FORMATS` | 5 | `events.format` | §4.12.1 |
| `EVENT_STATUSES` | 10 | `events.status` | §4.12.1 |
| `EVIDENCE_TABLES` | 5 | `evidence.record_table` | §4.13 |
| `GEO_PRECISION` | 5 | `sites.geocode_precision` | §4.5 |
| `HOME_REGIONS` | 4 | `events.home_region` | §4.12.1 |
| `LAST_ACTIVITY_SOURCES` | 4 | `sites.last_activity_source` | §4.5 (v1.19) |
| `LEVELS` | 6 | `programs.level` (derived) | §4.11 |
| `LIVENESS_SIGNALS` | 4 | `organizations.liveness_signal` | §4.4 (v1.6) |
| `MARKETS` | 36 | `markets_served` (multi, `;`) on orgs/sites | §3.3 |
| `MATERIALS` | 49 | `materials` (multi, `;`) on orgs/sites | §3.2 |
| `NAICS_CONFIDENCE` | 3 | `*.naics_confidence` | §2.1 |
| `NAICS_SOURCE_TYPES` | 4 | `*.naics_primary_source_type` | §2.1 / AGENTS §4 |
| `OFFICE_MODES` | 5 | `ecosystem.industry_partnership_modes` (office grain) | §4.6 |
| `ORG_STATUS` | 10 | `organizations.status`; `sites.operating_status` | §4.2 |
| `OWNERSHIP` | 10 | `organizations.ownership_type` | §4.4 (v1.4) |
| `PART_ROLES` | 6 | `event_participation.role` | §4.12.2 |
| `PEOPLE_ENGAGEMENT` | 9 | `people_engagement.mode` | §4.20 (v1.9) |
| `PERSON_ID_TYPES` | 4 | `people_identifiers.identifier_type` | §4.21 (v1.10) |
| `PROCESSES` | 85 | `processes` (multi, `;`) on orgs/sites | §3.1 |
| `PROGRAM_TYPES` | 7 | `programs.program_type` | §4.11 |
| `QUAL_ORDER` | 4 | `organizations.tier1_qualifier` (derived; order matters) | §4.4 (v1.6) |
| `REGISTRIES` | 16 | `registry_links.registry` | §4.8 |
| `REL_TYPES` | 6 | `relationships.relationship_type` | §4.14 |
| `RESEARCH_SUPPLEMENT` | 13 | `people`/`programs` research areas (with `PROCESSES`\|`MATERIALS`) | §3.5 |
| `RING` | 5 | `*.ring_primary` | §1 |
| `RING3_PROCESSES` | 9 | `processes` on orgs/sites with `ring_primary=3` | §3.1 |
| `ROLES` | 17 | `people.role` | §4.9 (v1.7.4) |
| `SITE_TYPES` | 14 | `sites.site_type` | §4.5 |
| `SOURCE_CLASSES` | 8 | `evidence.source_class` | §4.13 |
| `SUBJECT_VOCAB` | 13 | `events` subject tags | §4.12.1 |
| `TIER_EFFECTS` | 5 | `evidence.tier_effect` | §4.13 |
| `VERIFICATION_TIER` | 4 | `*.verification_tier` | §4.1 |

---

## 6. Section Map into `docs/SCHEMA.md`

Use these headings to read only the authoritative section your task touches:

| Approx. Line | Exact Heading in `docs/SCHEMA.md` | Topic |
|---:|---|---|
| 140 | `## 1. Ring Model — Concentric Inclusion` | Rings 1–5, edge cases, owner ruling batteries (B1–B29, academic, P1–P3, R1–R13, equipment) |
| 536 | `## 2. NAICS Map` | NAICS provenance, P/S/X ring tables, stated-not-inferred code doctrine |
| 723 | `## 3. Process / Capability Taxonomy — Controlled Vocabularies` | Processes, materials, markets, certs, research supplement, §3.6 capabilities, §3.7 equipment |
| 977 | `## 4. Record Schema` | Record tiers, statuses, PIC relevance |
| 1005 | `### 4.4 Level A — Parent Organization` | Organization columns, website fill, liveness trio, `tier1_qualifier` |
| 1123 | `### 4.5 Level B — Establishment / Site` | Site columns, physical street/county/ZIP, `last_activity_date` |
| 1153 | `### 4.6 Level C — Ecosystem Entity` | Ring 5 institution & office grain, IPEDS/ROR rules |
| 1230 | `### 4.8 External registry-ID link table` | 16 registries, facility `site_id`, EIN exact-match rule |
| 1281 | `### 4.9 People records` | Faculty & federal-lab staff eligibility, `deceased` rule, privacy bars |
| 1359 | `### 4.10 PIC membership` | Public PIC website membership & `members.csv` |
| 1386 | `### 4.11 Program records` | 3-prong inclusion, derived `level[]`, CIP & IPEDS `scale_band` |
| 1466 | `### 4.12 Event records` | Event series (`events.csv`) & participation (`event_participation.csv`) |
| 1670 | `### 4.13 Evidence records` | Evidence shards, own-site web proofs, map streets, filing variants, LinkedIn, PPP, Data Axle, SAM.gov, OSHA 300A |
| 2429 | `### 4.14 Relationship records` | Generated vs authored org edges, `line_offers.csv` (§4.14.3) |
| 2653 | `### 4.15 Capability records` | Site-grain §3.6 claims, `review_status=review_hold` |
| 2758 | `### 4.16 Reference codes` | `ref_codes.csv`, `ref_code_map.csv` (§4.17), `code_assignments.csv` (§4.18) |
| 2896 | `### 4.19 Equipment records` | Host-published equipment (`equipment.csv`), `people_engagement.csv` (§4.20), `people_identifiers.csv` (§4.21) |
| 3011 | `### 4.22 Evidence archive links` | Wayback `archive_links.csv` & V-66 capture rule |
| 3041 | `### 4.23 IPEDS completions reference layer` | Generated `ipeds_*.csv` tables (V-63) |
| 3080 | `### 4.24 Per-value basis` | Generated `value_basis.csv` (V-69), `VALUE_VERDICTS.csv`, `SITE_TAG_HOLDS` |
| 3210 | `### 4.25 Lab Finder tables` | `test_methods`, `lab_test_offerings`, `lab_accreditations`, `accreditation_scope_methods` (V-71) |
| 3260 | `## 5. Entity Resolution Rules — Dedupe Identically` | Canonical names, Parent-vs-subsidiary, plant-vs-HQ, tombstones, counting rules |
| 3327 | `## Appendix A — Inclusion / Exclusion Log` | Borderline-call logging |
| 3339 | `## Appendix C — Canonical file layout: state shards` | Shard map, deterministic placement function, move procedure, ID allocation, consumer views |
| 3694 | `## Revision history` | Chronological ledger v1.0 through v1.24.4 |
