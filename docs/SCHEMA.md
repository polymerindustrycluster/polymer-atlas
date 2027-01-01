# Polymer / Plastics / Rubber Industry Database — Taxonomy & Record Schema

**Owner:** Polymer Industry Cluster (PIC), Greater Akron Chamber — Director of Innovation Portfolio
**Version:** v1.26.0 — 2026-12-29 (§4.26: a daily release reads the archived page of each new fact and publishes the site).

Previous: v1.25.0 — 2026-12-29 (§4.26: processes, materials, markets and certificates live in `data/facts/`, one row for each value and source).

Previous: v1.24.15 — 2026-12-28 (§4.13 lets a page on an owner's own website show that it owns a company).

Previous: v1.24.14 — 2026-12-28 (§4.13 says what may show that a plant belongs to another company than the one the Atlas gives).

Previous: v1.24.13 — 2026-12-27 (§4.13 lets an owner's yearly SEC subsidiary list show that it owns a company).

Previous: v1.24.12 — 2026-12-27 (§4.13 lets a new company enter under the name it goes by when its OSHA filing gives another name).

Previous: v1.24.11 — 2026-12-27 (§4.13 lets a new company bring several plants, each on its own OSHA filing; §1 places contract coaters and four plants; §4.19 says when a commercial lab is fee for service).

Previous: v1.24.10 — 2026-12-27 (§4.13 lets the industry code on a new plant's OSHA Form 300A filing state its scope).

Previous: v1.24.9 — 2026-12-26 (§4.13 lets an A2LA certificate state what an accredited lab tests).

Previous: v1.24.7 — 2026-12-25 (§3.7 adds five equipment classes: XPS, contact angle, particle size, UV-visible, and surface area and porosity).

Previous: v1.24.6 — 2026-12-25 (§4.13 lets a new plant, and a new company in any state, rest on the OSHA Form 300A filing).

Previous: v1.24.5 — 2026-12-25 (§4.4 and §4.13 admit an organization website in any state under the same proof).

Previous: v1.24.4 — 2026-12-24 (§4.13 lets an OSHA Form 300A size row bind on the filing's company field).

Previous: v1.24.3 — 2026-12-23 (§4.13 adds the SAM.gov public extract route for a site's address and existence).

Previous: v1.24.2 — 2026-12-20 (§4.25 adds the source directory’s commercial code).

Previous: v1.23.1 — 2026-12-11 (§4.24 holds 14 specific site tags for review).

Previous: v1.23.0 — 2026-12-11 (§4.15 adds a reversible review hold for unsupported site capability claims).

Previous: v1.22.1 — 2026-12-06 (§1 R13 source 5 and §4.13: the directory band route reads a spelling difference in the name and the street as equal; no other change).

Previous: v1.21.3 — 2026-12-01 (§4.14.3 adds dated distributor line offers).

Previous: v1.21.2 — 2026-12-01 (§4.13 applies strict filing and registry checks to added or changed structured evidence).

Previous: v1.21.0 — 2026-11-25 (§4.13 adds the `linkedin_company` evidence class; §4.4 `linkedin_url` stays a navigation link; owner rulings 2026-11-24 21:26 and 2026-11-25).

Previous: v1.20.2 — 2026-11-24 (organization website admission and LinkedIn request refusal; [owner rulings 12:12](../DECISIONS.md#2026-11-24--owner-rulings-1212)).

Previous: v1.20.1 — 2026-11-24 (§4.24 implementation: the generator, where reader verdicts are stored, the precedence, the grain rule and validator V-69; no vocabulary or ruling change).

Previous: v1.20.0 — 2026-11-24 (owner rulings 2026-11-24 10:29: §4.24 adds the generated per-value basis table; §4.13 adds the map-listing street route and the filing name-variant rule; §4.4 and §4.5 point to them. No data row changes).

Previous: v1.19.8 — 2026-11-23 (§3.1 admits Ring 3 subtype process tokens for Ring 3 organizations and sites, and §4.4 adds process and material other-note columns to organizations).

Previous: v1.19.7 — 2026-11-23 (§1 R13 allows filings up to ten years old, with source years shown and newer contradictory sources taking precedence).

Previous: v1.19.6 — 2026-11-23 (§4.13 admits replayed own-site web proofs and recent archived copies for street and market claims, owner ruling “Build it, archived pages count”).

Previous: v1.19.5 — 2026-11-22 (§1 R13 and §4.13 make Form 5500 active-participant counts leads only — owner ruling 2026-11-22, round 14, "Leads only").

Previous: v1.19.4 — 2026-11-22 (§4.4 `entity_type` gains the plain value `corporation` — owner ruling 2026-11-22, "Add 'corporation'"; 783 organizations rows filled from the legal name's Inc/Corp suffix, plus LLC and LP/LLP suffixes; the 79 `ohio_statewide` rows with a named Ohio county outside PIC-18 become `ohio_other`).
Previous: v1.19.3 — 2026-11-22 (§1 R13 gains a five-year limit on the filing date behind an employee band — owner ruling 2026-11-22, "Headcount age: 5 years", multiple choice; no data row is changed by this revision).
Previous: v1.19.2 — 2026-11-22 (§4.4 `hq_in_scope`: `ne_ohio` means the HQ county is in PIC-18, Carroll and Holmes not `ne_ohio` — owner ruling 2026-11-22, in session, "PIC-18 exactly"; 312 organizations rows relabelled).

Previous: v1.19 — 2026-11-22 (identifier, address-role, and derived-activity increment — owner ruling 2026-11-22, “I mean let’s add them all to the schema, why not”, battery candidates S-1…S-6: §4.8 registry enum gains `RCRA_EPA_ID`, `NPDES_PERMIT_ID`, `STATE_ENTITY_ID`, and `USDOT`, and the minting doctrine for `FRS`, `LEI`, and `SEC_CIK` is codified — no minting in this revision, minting rides the join batches; §4.13 evidence gains the `address_role` column (empty = unspecified) and the same-role ADDRESS_DIFF rule; §4.5 sites gain the derived `last_activity_date` / `last_activity_source` pair, initially populated by `scripts/derive_last_activity.py` from the 2026-11-21 OSHA bulk extracts, tier-A matches only. Validator: V-6 enum + facility grain + ID shapes, V-22 field set + role vocabulary, V-5 derived-pair discipline).

Previous: v1.18 — 2026-11-21 (§4.8 EIN/UEI minting codified: EIN and UEI mint only from government filings — Form 5500 / 5500-SF, Form 990, OSHA ITA 300A, SAM.gov / USAspending — on the exact name-and-street basis (R11) under the exactly-one rule, into `data/registry_links.csv`, the org-grain identifier table of record since v1.1; validator V-6 gains the one-legal-entity dedupe alarm (an EIN value may sit on only one org). Backfill in the same pass mints EINs from the 2026-11-21 Form 5500 bulk sponsor index and the OSHA ITA bulk pull — owner ruling 2026-11-21, “Yes to both — EIN schema first, then wave 1”).
Previous: v1.17.1 — 2026-11-20 (§4.13 presence floor for tier C/U: every tier-C/U record carries at least one evidence row, the complement of V-65's tier-A/B floor; validator V-68, with the 858 records that had none at adoption baselined — owner ruling 2026-11-20, `tasks/evidence-presence-floor-2026-11-20/README.md`).
Previous: v1.17 — 2026-11-20 (evidence-integrity increment, owner-approved 2026-11-20: §4.13 floor rule — no naked tier-A/B records (validator V-65; the adoption census is grandfathered shrink-only in `scripts/validate_debt_baseline.json`); §4.22 archive at capture (validator V-66); §4.6/§4.11 `scale_band` completions conversion; §4.12.2 participation citations cite in-row — staging pointers prohibited in published citation fields (validator V-67)).
Previous: v1.16.4 — 2026-11-19 (§4.12.2: the organizer's final list of registered companies for a named past edition counts as an attendee list — owner ruling 2026-11-19d item 1, `tasks/owner-rulings-2026-11-19d/README.md`).
Previous: v1.16.3 — 2026-11-19 (§3.6 `extrusion` capability rollup adds `rubber_extrusion` — owner ruling 2026-11-19c item 1, `tasks/owner-rulings-2026-11-19c/README.md`).
Previous: v1.16.2 — 2026-11-19 (§4.12.1 worked seams 4–7: a branded plastics sector show, tire and aftermarket trade shows, corrosion-and-coatings shows, composites-centered shows and UV/EB curing of coatings, inks, adhesives and composites qualify; the Geosynthetics Conference does not — owner rulings 2026-11-19, `tasks/owner-rulings-2026-11-19b/README.md`).
Previous: v1.16.1 — 2026-11-19 (§4.12.2: an organizer's complete attendee-company list for a named edition counts even when printed in its own sponsorship brochure, and a name the organizer wrote as a logo's alt or title text counts as on the list — owner rulings 2026-11-18c, `tasks/owner-rulings-2026-11-18c/README.md`).
Previous: v1.16 — 2026-11-18 (§3.1 gains `rubber_molding_transfer` and `composites_spray_up` — owner ruling 2026-11-18b item 2, `tasks/owner-rulings-2026-11-18b/README.md`).
Previous: v1.15.1 — 2026-11-18 (§4.11 prong (b) extends to `training` rows whose own description says they teach plastics or polymer processing — owner ruling 2026-11-18).
Previous: v1.15 — 2026-11-18 (§4.9 people `status` (`active` | `deceased`) and `status_date`, validator V-64; §1 P2b / V-62 widened to `?unid=<id>` and `researchdirectory.uc.edu/p/<shortname>` — owner rulings 2026-11-18b items 3 and 6, `tasks/owner-rulings-2026-11-18b/README.md`).
Previous: v1.14 — 2026-11-18 (§4.23 IPEDS completions reference layer: three generated tables from the federal IPEDS completions series, moved from polymer-programs-db under the owner ruling of 2026-11-18, "Into the Atlas"; validator V-63).
Previous: v1.13.4 — 2026-11-18 (§1 P2b / V-62: no personal-account identifier URL (`?u=<network id>` or `/~<account>`) in a people row — owner rulings 2026-11-18 items 1 and 1b).
Previous: v1.13.3 — 2026-11-18 (§1 R13 gains a fourth employee-band source: SBA PPP historical job counts, blank bands only, under the owner ruling of 2026-11-16, "Strict matches"; recorded 2026-11-18).
Previous: v1.13.2 — 2026-11-16 (§4.5 permits blank ZIP fills from unique Exact Census batch matches as reference address normalization — owner ruling 2026-11-16).
Previous: v1.13.1 — 2026-11-12 (§4.21 `identifier_type` enum gains `GOOGLE_SCHOLAR`, `WOS_RESEARCHER_ID`, `GITHUB` under strict per-type mint rules — owner rulings 2026-11-12; no rows minted by the revision itself).
Previous: v1.13 — 2026-11-12 (academic-passes battery, owner rulings 2026-11-12: §3.1 gains `dyeing_finishing` and `fiber_formation` (S2); §3.5 gains `liquid_crystals` (S1); §4.11 `scale_band` conversion rule (S3); §4.13 `tier_effect` gains `supports_U` (S4); §4.21 ORCID name-match clarification for the given-names record shape (S5); §4.9 people field set gains `lab_url` (S6)).
Previous: v1.12 — 2026-11-06 (events crosswalk `pic_events_slug` and participation role `attendee`, §4.12; owner decisions 2026-11-06 B-CROSSWALK and attendee role). Prior: v1.11.1 — 2026-11-06 (§4.9: "Deputy Group Leader" is not folded to `group_leader`, owner ruling 2026-11-06). Prior: v1.11 — 2026-11-05 (newsroom, newsroom feed and LinkedIn organization columns; §4.22 evidence archive links — owner battery 2026-11-04 B-NEWS, B-LINKEDIN, B-ARCHIVE). Prior: v1.10 — 2026-11-04 (people join the §4.13 evidence classes; §4.21 person identifier link table carries ORCID — owner ruling 2026-11-04). Prior: v1.9.1 — 2026-11-03 (owner battery B-VOC: §3.1/§3.2 vocabulary and §4.5 site other-note columns). Prior: v1.9 — 2026-11-03 (equipment layer §3.7/§4.19 and people engagement §4.20 — owner ruling 2026-11-03). Prior: v1.8.2 — 2026-11-02 (`senior_lecturer` joins the §4.9 role enum — owner ruling 2026-11-02, applied in integration pass 46). Prior: v1.8.1 — 2026-11-02 (`IPEDS_UNITID` joins the §4.8 registry enum — owner ruling 2026-11-02, applied in integration pass 44). Prior: v1.8 — 2026-11-02 (evidence sharding — §4.13's table is partitioned into `data/evidence_*.csv` files mirroring the record shards; owner ruling 2026-11-02, applied in integration pass 43). Prior: v1.7.7 — 2026-11-01 (battery addendum R10–R13: optional `site_id` on registry links for facility-grain IDs, the employer `EIN` registry value, the edition-less certification note rule, and site employee-band source precedence — see "Owner rulings — 2026-11-01 addendum" in §1). Prior: v1.7.6 — 2026-11-01 (owner battery 2026-11-01 micro-revision: vocabulary additions in §3.1–§3.4 and §4.5, the CRM-in-public-rows and certification-currency rules, the confidence-scale and Form 5500 band rulings — see "Owner rulings — 2026-11-01" in §1 and the revision history). Prior: v1.7.5 — 2026-10-31 (Gate A rank line +
leg-(c) styling principle micro-revision: §4.9 gains the
faculty-rank line — research-professor ranks count as faculty
at university grain, staff-scientist and research-associate
stylings do not, and lecturer ranks count toward program
leg-(c) faculty counts; §1 gains the leg-(c) styling
principle — the unit's own styling of its faculty governs
over payroll home (the NC State / Spontak application,
cross-referencing the F2(ii) courtesy-appointment
exclusion); applied in integration pass 37).
Prior: v1.7.4 — 2026-10-31 (first lab-staff records
micro-revision: the §4.9 `role` controlled vocabulary gains the
federal-laboratory research-staff values foreseen at v1.7.3 —
`research_scientist`, `staff_scientist`, `research_engineer`,
`senior_scientist`, `distinguished_scientist`, `group_leader`,
`senior_research_engineer`, `associate_scientist`,
`division_director`, `assistant_scientist`, `named_chair` — with
the lab wave's documented folds; the validator's ROLES gains the
same values; applied in integration pass 35). Prior: v1.7.3 —
2026-10-31 (academic-layer owner rulings
micro-revision: R1 — people scope extended to federal-lab research
staff (§4.9; AGENTS.md §6 amended in the same pass); R2 — the
materials-candidate adjudication rule codified in §1 with leg (a)'s
unit-scope line; R3 — `minor` added to the credential vocabulary
(§4.6 / §4.11) and encoded on PROG-000109 and PROG-000118; R4 —
sub-unit ecosystem rows carry the parent institution's UNITID
(§4.6; V-14 amended), 14 rows filled; applied in integration
pass 33). Prior: v1.7.2 — 2026-10-31 (B5 completion micro-revision:
§4.14.2's LACC dual-parent exception applied — the Lotte endpoint
record `ORG-004623` (Lotte Chemical USA Corporation) created, both
authored `parent_of` edges into `ORG-004202` minted, and the
validator's named LACC exception in force; applied in integration
pass 30). Prior: v1.7.1 — 2026-10-31 (owner-rulings
micro-revision: the 2026-10-31 owner battery B1–B29; see the
revision-history entry below).
Prior: v1.6.4 — 2026-10-30 (sites_INTL micro-revision: Appendix C
amended to admit a `sites_INTL.csv` shard for non-US
establishments under owner ruling 2026-10-30 (battery item B9),
and §4.5 gains the site `country` field; applied in integration
pass 19).
Prior: v1.6.3 — 2026-10-30 (member_of minting micro-revision:
§4.14 association-scoped reversal of the v1.6 `member_of` dormancy
under owner ruling 2026-10-30 (events-pass battery item iii); 241
authored `member_of` edges minted from the roster-harvest directory
facts; applied in the member_of minting pass).
Prior: v1.6.2 — 2026-10-30 (events battery-release micro-revision:
§4.12.1 `coatings_finishing` subject_scope value added under owner
ruling 2026-10-30 (events-pass battery item ii); applied in the events
battery-release pass).
Prior: v1.6.1 — 2026-10-30 (pass-16 micro-revision: §3.6
`carbon_black` material term added under owner ruling 7A; §4.14
CPChem dual-parent exception documented under owner ruling 10A;
applied in integration pass 16).
Prior: v1.6 — 2026-10-30 (the combined v1.5 + v1.6 revision:
events layer (§4.12); evidence records (§4.13), relationship records
(§4.14), capability records (§3.6 + §4.15), liveness + Tier-1 qualifier
fields (§4.4), site `county_source` / `site_group_id` (§4.5); validators
V-17–V-33; owner rulings 2026-10-30; applied 2026-10-30 in integration
pass 14, against the post-pass-13 repo).
Prior: v1.5 — 2026-10-30 (events layer, §4.12; applied in the same pass,
Stage A); v1.4 — 2026-10-29 (`ownership_type` vocabulary adopted (§4.4);
`UEI` added to the §4.8 registry enum; owner ruled 2026-10-29 in the
consolidated batch ("all as recommended"); applied 2026-10-29 in
integration pass 12, against the post-pass-11 repo); v1.3 — 2026-10-29
(§4.6 drift fix, institutional identifiers, and the programs table;
owner directed the increment 2026-10-29 per the schema-v1.3 note
reconciliation; applied 2026-10-29 in the schema v1.3 micro-pass,
against the post-network-application repo)
**Status:** This document defines classification and record structure. It does not contain the company list.
**Change basis:** v1.1 (decision memo 2026-10-29 §1, option (a): Tier 1 + Tier 2) and v1.2
(repo change proposals S1–S4, 2026-10-29) adopted together as one dated revision. New or
changed text in this revision is marked **[v1.1]** / **[v1.2]** at the paragraph or row level.
The v1.3 increment's text is marked **[v1.3]** the same way.
The v1.4 increment's text is marked **[v1.4]** the same way.
The v1.5 increment's text is marked **[v1.5]** and the v1.6 increment's **[v1.6]** the same way.
Sections without a mark are carried from v1.0 unchanged.
**Scope:** Northeast Ohio primary; Ohio statewide secondary; national for parents, OEMs, and ecosystem entities with an Ohio footprint or direct PIC relevance.

**How to use this document:** A researcher classifying a new entity should be able to (1) assign a Ring in <2 minutes using §1, (2) assign NAICS + provenance using §2, (3) tag processes/materials/markets from the controlled vocabularies in §3 only — no free-text inventions, and (4) create a record that dedupes identically to another researcher's record using §5.

---

## 1. Ring Model — Concentric Inclusion

Rings are about *polymer relevance and PIC actionability*, not company size or prestige. An entity gets **exactly one primary Ring** at the Parent level and may get a different Ring at an individual Establishment level (see §5.3). Never assign two primary Rings to the same record; use `secondary_ring` for the second-best fit.

| Ring | Short name | One-line test |
|---|---|---|
| **1** | Core Producers & Processors | Makes a polymer, or shapes polymer/rubber into a product/component as its primary activity at that site |
| **2** | Materials, Compounding & Formulated Polymers | Creates the formulation — resin, compound, masterbatch, coating, adhesive, sealant, ink — that someone else shapes or applies |
| **3** | Value Chain | Enables production without being the material or the final shaper: tooling, machinery, automation, distribution, recycling, testing/R&D services |
| **4** | Downstream OEMs & Heavy Polymer Users | Buys polymer in volume and its product performance, cost, or compliance materially depends on polymer choice — but polymer is not its sold product identity |
| **5** | Ecosystem | Does not buy/sell/make polymer commercially, but shapes talent, capital, knowledge, standards, or convening for those who do |

### Ring 1 — Core Producers & Processors

**Definition:** Establishments whose primary output is (a) a polymer resin/material sold as material, or (b) a shaped solid/foam/film/rubber article where polymer/rubber is the dominant material by value or function. Includes plastics processors, rubber goods manufacturers, tire manufacturers, foamers, film/sheet, pipe/profile, composites fabricators where resin+fiber is the product.

**Inclusion rule (<2 min):**
1. Does the site physically transform resin/rubber/compound — melt, mix, cure, vulcanize, polymerize, foam, lay up — on site? If YES → Ring 1.
2. OR is the company's headline product (website hero / directory listing) itself made of plastic/rubber? If YES → Ring 1.
Either YES is sufficient. No employee minimum.

**Exclusion rule:** No physical transformation on site and polymer is only packaging, office use, or a purchased sub-component assembled with metal/electronics → not Ring 1; test for Ring 4. Outsourced molding with only design/sales at the Ohio site → record the Ohio site as Ring 3 (sales/design) or Ring 4, and note the contract manufacturer separately if known.

**Examples in:** Injection molder, blow molder, extruder, thermoformer, tire plant, rubber mixer/molder, foam fabricator, plastics fabricator/machinist, production polymer 3D-printing bureau (see edge cases), composites molder.

### Ring 2 — Materials, Compounding & Formulated Polymers

**Definition:** Producers of formulated polymer-containing materials sold by chemistry/performance, not by final shape: custom compounders, color/masterbatch, resin producers not captured cleanly in Ring 1 polymerization, elastomer compounders, and — by deliberate PIC decision — paints/coatings, adhesives, sealants, caulks, inks, and rubber chemicals/additives where polymer/resin is the functional binder.

**Inclusion rule (<2 min):**
1. Does it sell a material whose data sheet lists a polymer/resin/elastomer as the primary functional ingredient? If YES → Ring 2.
2. OR does it compound, blend, polymerize, disperse, or formulate to a customer specification (toll or proprietary)? If YES → Ring 2.
A company that *both* compounds and molds: Ring 2 at Parent if compounding is the marketed identity, Ring 1 at the molding Establishment(s). Pick one primary; record the other in `secondary_ring`.

**Exclusion rule:** Sells commodity chemicals, solvents, pigments, fillers, or equipment with no polymer-specific formulation → not Ring 2; test Ring 3 if it predominantly serves polymer customers (≥50% polymer-industry revenue/customer claim), otherwise exclude. Retail paint stores, hardware stores → exclude (they are establishments of a Ring 2 parent, not separate records).

**Boundary with Ring 1:** Polymerization of resin = Ring 1 in NAICS terms (325211) but Ring 2 in PIC logic when sold as material. **Ruling:** Standalone resin plants are coded **Ring 1, `subtype=resin_production`** for NAICS fidelity, and are *also* discoverable via a Ring 2 search filter (`materials_producer=true`). This is the single intentional cross-ring filter in the system — it prevents double-counting while preserving both views. All other compounders/formulators are Ring 2 primary.

### Ring 3 — Value Chain

**Definition:** For-profit suppliers and service firms whose customers are predominantly Ring 1/2/4 firms and whose offer is specific to polymer production or polymer product lifecycle.

Subtypes (required field, pick one): `tooling_mold_die` | `machinery_equipment` | `automation_robotics` | `distribution` | `recycling_recovery` | `testing_lab` | `rd_design_engineering` | `contract_services` (assembly, decorating, secondary ops, warehousing for polymer firms) | `chemical_equipment_supply_polymer_specific`.

**Inclusion rule (<2 min):**
1. Would ≥50% of its customers plausibly be polymer/plastics/rubber firms, OR does it explicitly market to plastics/rubber on its website/directory listing? If YES → Ring 3.
2. AND it performs the service itself in Ohio (stocking distributor warehouse counts; a manufacturer's rep with no stock/staff beyond 1 remote rep does *not* — record as Parent-only, `ohio_presence=rep_only`).
General machine shops, general engineering firms, general labs: include ONLY if they claim a plastics/rubber specialty, hold a polymer-relevant certification (e.g., ISO for medical molding support), or appear in a polymer directory (Plastics News, Rubber News, Thomas polymer category). Otherwise exclude to keep Ring 3 from swallowing all of Ohio manufacturing.

**Exclusion rule:** General logistics, staffing, accounting, IT, real estate, utilities → exclude even if they have polymer clients, unless they have a named, dedicated plastics vertical (then Ring 3, `subtype=contract_services`, tag `dedicated_vertical`).

### Ring 4 — Downstream OEMs & Heavy Polymer Users

**Definition:** End-product manufacturers and brand owners in automotive, medical device, construction/building products, packaging *users* (food, consumer goods fillers), appliances, aerospace, agriculture, and consumer products, where polymer is not the sold identity but is a major input.

**Polymer-Relevance Test — inclusion requires 2 of 3 (record which two in `ring4_test`):**
- **A. Volume/Value:** Polymer parts/materials are ≥15% of bill of materials by cost, OR the site operates captive molding/extrusion/thermoforming, OR it employs dedicated plastics engineers/buyers.
- **B. Performance:** Product function, safety, regulatory clearance, or failure mode materially depends on polymer selection (e.g., fluid contact, sealing, insulation, sterile barrier, structural composite, tire/road contact via purchased components does *not* count alone).
- **C. Decision locality:** Polymer/material or supplier decisions are made, specified, or tested at the Ohio site (not purely purchased as finished assemblies specified elsewhere).
Need A+B, A+C, or B+C. One alone = `watchlist`, not a full Ring 4 record.

**Inclusion rule (<2 min):** Apply the 2-of-3 test from website, job postings, patents, captive-process evidence, or directory description. If evidence is not findable in 2 minutes, code `verification_tier=U`, `ring=4`, `status_candidate=needs_test` — do not spend 20 minutes proving it in v1 sweep.

**Exclusion rule:** Any manufacturer that merely *uses* plastic packaging, plastic pallets, office plastics, or buys finished plastic components off-the-shelf with no specification role → exclude. Retailers, hospitals, construction contractors (installers, not manufacturers) → exclude; their suppliers may qualify.

### Ring 5 — Ecosystem

**Definition:** Non-commercial or mission entities that support the polymer industry as a system.

Subtypes (required): `university_college` | `k12_cte_workforce` | `trade_association` | `nonprofit_rd_consortium` | `economic_development` | `workforce_training_provider` | `accelerator_incubator` | `funder_capital` | `government_lab_agency` | `standards_body` | `museum_education_outreach`.

**Inclusion rule (<2 min):**
1. Does it have a named polymer/plastics/rubber program, center, curriculum, membership, fund, or service — not just a generic chemistry/manufacturing offer? If YES → Ring 5.
2. OR is it a general economic-development / workforce org for a geography in scope (county/state EDO, Ohio MEP, etc.)? If YES → Ring 5, tag `generalist=true`.
Generic universities with only a standard chemistry degree and no polymer program/center/faculty cluster → Parent record in Ring 5 with `polymer_program=false` only if in NE Ohio; otherwise exclude. National associations with no Ohio chapter still included at Parent level if Ohio firms are members (e.g., SPE, ACS Rubber Division, Plastics Industry Association).

**Exclusion rule:** Individual consultants, individual professors (record under their institution), for-profit training sold as a product with no cohort/workforce mission (→ Ring 3 `rd_design_engineering` if polymer-specific), and general chambers of commerce with no polymer/manufacturing focus except PIC's host and direct partners (tag those `partner`).

### Edge Cases — Decided (binding precedent for researchers)

| Entity / type | Ruling | Reasoning a researcher should cite |
|---|---|---|
| **Sherwin-Williams** (Cleveland HQ; paints/coatings) | **INCLUDE — Ring 2 Parent.** Establishments: HQ + R&D + manufacturing plants = Ring 2; retail stores = DO NOT create establishments. | Coatings are formulated polymers (resin binder is the functional ingredient). Passes Ring 2 test 1. Retail exclusion prevents ~4,000 store records from drowning the database. Tag: `materials=[coatings]`, `pic_relevance=potential_member, anchor`. |
| **Parker Hannifin** (Mayfield Heights HQ; diversified motion/control) | **INCLUDE, SPLIT — Parent = Ring 4 `diversified_conglomerate=true`; polymer divisions/plants = Ring 1/3 establishments under that Parent.** Engineered Materials / sealing & hose sites that mold/mix rubber/polymer = Ring 1 establishments. Filtration, hydraulics metal sites = no establishment record unless they pass Ring 4 test at site level. | Whole-company inclusion as Ring 1 would misstate it; whole-company exclusion would lose one of NE Ohio's largest polymer-component producers. Parent-vs-site split (§5) exists for exactly this case. Never count Parent headcount as polymer headcount — use site band only. |
| **STERIS** (Mentor; sterilization, infection prevention) | **WATCHLIST — Ring 4 candidate, NOT a full record in v1 unless a specific Ohio site manufactures polymer consumables in-house.** Corporate HQ alone does not pass. | Primary product is sterilization equipment/services and sterile processing; polymer consumables are important but specification/manufacturing evidence for Ohio sites is not headline-evident. Fails Ring 4 test on publicly quick evidence (needs B+C verified). Re-test if a consumables plant is identified — that plant would be Ring 1/4. Tagging it Ring 1/2 would be half-assed inclusion by brand familiarity. |
| **GOJO** (Akron; skin health, PURELL) | **EXCLUDE from Rings 1–4 as Parent; INCLUDE a single Establishment ONLY if in-house dispenser molding/assembly at that site is verified.** Tag the Parent note in exclusion log. | Core chemistry is soap/sanitizer (NAICS 325611), not polymer formulation — binder test fails. Dispensers are polymer-heavy, but if molding is outsourced, GOJO is a packaging/component buyer, not a processor. This is the template ruling for soap/cosmetics/food firms with plastic dispensers/packaging: packaging alone ≠ inclusion. |
| **Tire retreader** (independent retread shop / franchised retreader) | **INCLUDE — Ring 1, `subtype=retread`, if it cures/bonds new tread on site; Ring 3 `contract_services` if it only inspects/mounts and sends curing elsewhere.** Franchise location = Establishment under franchisor Parent; independent = its own Parent. | Retreading physically transforms rubber (buffing, cementing, curing/vulcanizing) — passes Ring 1 transformation test. It is manufacturing, not retail tire sales. Pure tire dealers/installers with no curing → exclude. |
| **3D-printing / additive service bureau** | **INCLUDE — Ring 1 if ≥50% polymer work or it offers production/end-use polymer parts; Ring 3 `rd_design_engineering` if prototyping-only / mostly metal / design-only.** No size floor. | Polymer AM is a shaping process (§3). A 3-person production bureau is more PIC-relevant than a large general machine shop. Record `processes=[additive_manufacturing_polymer]` and material tags per printer fleet if known. Pure reseller of printers → Ring 3 `machinery_equipment`. |
| **Distributor with no manufacturing** | **INCLUDE — Ring 3, `subtype=distribution`.** Stocking Ohio warehouse = Establishment; sales-office-only = Parent record with `ohio_presence=sales_office`. | Distribution is explicitly Ring 3. No-manufacturing is not a disqualifier. Must be polymer-material/equipment specific (resin, sheet, rubber, compounding inputs) — general industrial distributors (Grainger-type) excluded unless they have a dedicated plastics division/warehouse category. |
| **GOJO / soap-type near-miss (general rule)** | See GOJO above. | Apply to cosmetics, cleaning chemicals, pharma fillers: need captive polymer process or Ring 4 2-of-3. |
| **Bridgestone / Goodyear-type tire OEMs** | Ring 1 Parent + every Ohio R&D/manufacturing Establishment as Ring 1. Global HQs outside Ohio still get Parent records if Ohio footprint is major; flag `hq_outside_ohio=true`. | Tire is core rubber. R&D centers count as Establishments with `site_type=rd_center`, not Ring 5. |
| **Household-name diversified: Eaton, Timken, Lincoln Electric, Moen/fortune brands, Diebold Nixdorf** | Do NOT auto-include. Apply site-level Ring 4 test individually. Moen-type (plastics in faucets, captive molding historically) likely passes A+B; electrical/metal-dominant firms often fail B/C at Ohio sites. Default when unsure: `watchlist`. | Familiarity and size are not inclusion criteria. The test, not the brand, decides. |
| **Waste hauler that also runs a plastics MRF / reclaimer** | Hauling-only sites = exclude. MRF/reprocessing site = Ring 3 `recycling_recovery` Establishment (Ring 1 if it pelletizes/washes to saleable flake/pellet — then `secondary_ring=3`). | Function at the site decides, not the parent's SIC. |
| **University spinout / startup with no plant yet** | Include as Parent, Ring by intended process (usually 1 or 2), `status=pre_revenue` / `site_type=hq_virtual`, address = incubator/lab if that is its real base. | PIC's prospect pipeline needs pre-plant startups. Virtual/HQ-only is a valid Establishment type; do not invent a plant address. |
| **Contract coater** (coats other companies' parts) **[v1.24.11]** | **INCLUDE — Ring 1 if the coating is a polymer and the site cures it.** A site that only plates metal or applies other coatings stays out. | Curing a polymer on site is a physical transformation (owner ruling 2026-12-27). |
| **Mixed and captive plants** **[v1.24.11]** | **Electro-Coatings: INCLUDE, Ring 1, for its rubber rolls. Pure Asphalt: EXCLUDE. Airbus in Kinston: Ring 4. DarkMoth in Sarasota: Ring 1.** | Owner ruling 2026-12-27, for these four plants only. Pure Asphalt makes asphalt products with some polymer. Airbus and DarkMoth make composite parts for their own aircraft. |

### Owner rulings — 2026-10-31 (battery B1–B29) **[v1.7.1]**

Dated doctrine settled by the owner's 2026-10-31 micro-battery (all
items as recommended; record motions applied in integration pass 29;
the per-item record dispositions are in `data/inclusion_log.csv`).
These are binding precedent of the same standing as the edge-case
table above:

- **Precursor-only production → Ring 3 (B6, B17).** A record whose
  only polymer-adjacent activity is producing monomers or
  intermediates (ethylene; ethylene oxide / ethylene glycol) is
  Ring 3 value chain, not Ring 1/2 materials production — a monomer
  is not a polymer. Applied jointly: LACC, LLC (`ORG-004202`) and its
  Westlake establishment, and the Indorama Ventures Oxides Clear
  Lake site (`SITE-005406`) at site grain. Consistent with the
  pass-25 MEGlobal screen (ethylene glycol is not the ethylene
  monomer).
- **Ring boundary = process (B16; B9 confirms).** Whether an
  establishment is Ring 1 turns on what it *does*: on-site
  polymerization is Ring 1 regardless of the product's additive or
  specialty end-use; formulation/compounding only is Ring 2.
  Applied: Estron Chemical, Calvert City (`SITE-005870`) → Ring 1
  (acrylic resin manufacture); Syensqo Borger (`SITE-004843`)
  confirmed Ring 1.
- **Site grain: no parent-capability inheritance (B14, affirmed).**
  A site's `site_type` and ring are determined from site-specific
  evidence only; a site record never borrows its parent
  organization's process identity. This is the rule B13's evidentiary
  hold also rests on.
- **Physical transformation at establishment grain (B10–B12, B15).**
  The §1 Ring 1 inclusion rule (melt / mix / cure / polymerize /
  foam / lay up on site; final shaped product) applies at the
  establishment even inside a Ring 2 parent: composite molding,
  physical foam molding, and solid-surface fabrication sites are
  Ring 1 sites.
- **Tar-refinery distinguishing rule (B23, codified).** Dedicated
  single-slate polymer-intermediate production is in scope;
  multi-product tar refining without a dedicated polymer line is
  not. The pass-25 Koppers Cicero REJECT stands under this rule.
- **Blending line (B28, codified).** Blending or formulation with
  no polymer or resin production at the address is out of scope on
  a chemical (325xxx) profile alone; a permit- or source-stated
  polymer/resin production at the address is in (the Essential
  Industries contrast). The Buckeye International REJECT stands.
- **Captive packaging is out (B26, affirmed).** In-house packaging
  manufacture captive to a non-polymer headline business (e.g.
  ancillary bottle blowing inside a beverage plant) does not
  qualify a record. The pass-23 Nestlé Waddell REJECT stands as the
  standing answer.
- **Multi-segment producers are built at polymer-segment grain
  (B27, B29).** A diversified chemical parent's Atlas build covers
  its polymer-facing segments only: Evonik's polymer build stands
  (Tippecanoe, a pharmaceutical API/CDMO plant, stays out), and
  Albemarle (`ORG-002888`) stays a Bromine-only build — the Ketjen
  catalysts segment is out (Pasadena stays uncreated), and the
  Baton Rouge STILL_UNCERTAIN's ceiling is entry as a Bromine
  Derivatives site only, on its own settling fact.
- **Grace whole-company grain confirmed (B25).** W. R. Grace & Co.
  (`ORG-003113`) stands as recorded — Ring 2 primary / Ring 3
  secondary, whole-company grain, its Pasadena catalyst site in.
  The asymmetry with B29 is principled, not accidental: Grace's
  nexus is polyolefin catalysts plus UNIPOL polypropylene process
  licensing (polymer-*production* inputs), against Ketjen's
  refining-catalyst profile.
- **LACC dual-parent exception — ruled and applied (B5; pass 30).**
  See §4.14.2: the CPChem pattern applies to `ORG-004202`; both
  authored `parent_of` edges (from `ORG-004623` Lotte Chemical USA
  Corporation and `ORG-003067` Westlake Corporation, each
  `effective_from` 2022-03-15) are in force, the validator carries
  the named LACC exception, and `ORG-004202.parent_org_id` stays
  empty by design.

### Owner rulings — 2026-10-31 (academic layer) **[v1.7.3]**

Dated doctrine settled by the owner's 2026-10-31 academic-layer
rulings (all items as recommended; applied in integration pass 33).
These are binding precedent of the same standing as the rulings
above:

- **Materials-candidate adjudication rule — the three legs (R2).**
  A candidate academic unit in the candidate class (a general
  materials / materials-science unit not itself polymer-named) is
  promoted into the programs frame only on one of three legs:
  (a) a polymer center or concentration is **named inside the
  adjudicated unit itself**; (b) the unit publishes a
  **polymer-named credential**; or (c) **at least two of the unit's
  current faculty state polymer-specific research areas** on the
  unit's own pages. Candidate volume — completions, enrollment,
  unit size — never qualifies a unit under any leg.
- **Leg (a) is unit-scoped (R2, the Wave B F1 line).** A polymer
  center or concentration elsewhere at the same university does not
  qualify the adjudicated unit: UW–Madison's Polymer Engineering
  Center is housed in and led by Mechanical Engineering and does
  not promote the Materials Science & Engineering unit, however the
  university's pages cross-list it; Auburn's Center for Polymer and
  Advanced Composites is a college-level, ChemE-directed center and
  does not promote Auburn's materials unit. Institution-grain
  polymer presence is recorded at institution grain (ecosystem and
  program rows keyed to the unit that actually holds it), never
  borrowed into another unit's adjudication.
- **Leg (c) counts the unit's own styling (owner ruling
  2026-10-31) [v1.7.5].** Whether a person is the adjudicated
  unit's own faculty for leg (c) is read from the unit's own
  pages and styling, not from the person's payroll home or
  appointment split: a professor the unit itself styles as its
  own counts toward the unit's leg-(c) total even where a
  distinguished chair or the salary line sits in another unit.
  The recorded application is NC State's Department of
  Materials Science and Engineering: Richard Spontak, styled
  on MSE's own people pages as Professor of Materials Science
  & Engineering with a verbatim polymer area statement, counts
  although his distinguished chair sits in Chemical &
  Biomolecular Engineering — MSE promoted on leg (c), count
  exactly 2 (Spontak; Seifrid, PERSON-000307), integration
  pass 37. The converse is the F2(ii) line applied in Wave B:
  a courtesy or cross-listed styling the unit does not claim
  as its own (Michigan's courtesy appointments) does not
  count. The unit's own published styling governs in both
  directions.
- **Polymerized-protein therapeutics satisfy the polymer-work
  test (owner ruling 2026-10-31, the Palmer precedent).** For
  people records (§4.9), Gate B is met where the polymer is the
  person's research object: engineering polymerized or crosslinked
  proteins — polymerized hemoglobins, polymerized albumins — as
  therapeutics is polymer research, even when the person's stated
  program sits in an application field such as transfusion
  medicine. The witness remains person-level and on the
  institution's own pages; the ruling settles the class, not any
  individual's evidence.

---

### Owner rulings — 2026-11-01 (battery 2026-11-01) **[v1.7.6]**

Ruled "all as recommended" by the repo owner in session on 2026-11-01. The
battery, with its evidence, is `tasks/OWNER_BATTERY_2026-11-01.md`. The
vocabulary added below is enforced by `scripts/validate.py` and exported to
`docs/schema/vocab.json`. **No data row is changed by this revision.** Applying
the rulings to existing rows is integrator work, queued in `tasks/QUEUE.md`.

- **P1. The PIC CRM is never a cited source and is never named in any public row.**
  This covers all tables, not only membership (AGENTS.md §5.1) and people (§6).
  Rows that cite or describe CRM content are re-sourced to public evidence, or
  dropped to the tier that public evidence supports. Validator V-50 enforces it,
  with existing rows grandfathered for the cleanup pass.
- **P2. No email-like string in `people.public_profile_url`** (V-51).
- **P2b. No personal-account identifier URL in a people row [v1.13.4, owner rulings 2026-11-18 items 1 and 1b; widened v1.15, owner ruling 2026-11-18b item 3].**
  A `?u=<network id>` query or a `/~<account>` home-directory path carries a person's university account name. So does
  a `?unid=<id>` query, and so does `researchdirectory.uc.edu/p/<shortname>` **[v1.15]** (the rule parses the URL: the query
  parameter key is exactly `unid`; for the research directory the host is exactly `researchdirectory.uc.edu`, case-insensitive
  with one trailing root dot ignored, and the path is `/p/<value>`; a sibling host or a nested path does not match). The
  identifier `fisid_<id>` (e.g. `experts.colorado.edu/...fisid_<id>`) is accepted; what the institution uses the number for is not
  established (owner rulings 2026-11-18b item 3). No
  `public_profile_url`, `lab_url` or `sources` cell of a people row may contain one (validator V-62: an error on any
  row, no baseline; decided by parsing each URL token: a query parameter `u` whose value starts with a letter or digit, or a path segment starting `~` plus a letter or digit; the fragment is ignored). Where an identifier-free
  department or lab page states the same facts, the row cites it and a new evidence row answers the old one; otherwise
  the URL is blanked and the old evidence row stays the record's source. `evidence_people` is out of scope: its old rows
  are append-only (§4.13) and are never edited. A person whose only witness is an identifier URL stays held.
- **P3. `sources` carries public citations only.** Workshop and staging paths
  (`working/…`, `(staging …)`) move to evidence rows or pass journals in a
  dedicated cleanup pass. The validator does not enforce this yet.
- **R1. `site_type` additions** (§4.5):
  - `office_other` covers an in-scope office that is neither HQ nor sales.
  - `service_repair` covers a machinery service and repair center (Ring 3).
  - A mixed-use address carries one `site_type`, for its dominant physical
    function. The other functions go in notes.
- **R2/R8. `markets_served` additions** (§3.3):
  `automotive_unspecified` (the source says automotive without saying OEM or
  aftermarket; never upgraded without a source), `tire_rubber_goods`,
  `plastics_rubber_processors` (upstream customers), `cosmetics_personal_care`,
  `food_processing_foodservice` (not packaging), `medical_healthcare_general`
  ("medical" without "device"), `chemical_mining_metals_processing`,
  `rv_powersports_trailers`, `telecom_datacom`.
- **R3/R8. `processes` additions** (§3.1): `additive_dry_blending`,
  `pigment_colorant_dispersion`, `pressure_sensitive_tape_manufacture`,
  `potting_encapsulation_casting`, `fluoropolymer_lining`,
  `thermoforming_unspecified` (the type is not stated; never upgraded without a
  source).
- **R8. `materials` additions** (§3.2): `asa`, `specialty_elastomers`
  (HNBR / FFKM / CSM / butyl / ECO / fluorosilicone; name the specific one in
  notes), `polyester_vinyl_ester_resins`, `acrylic_pmma`.
- **R3b/R8. `certifications` additions** (§3.4): `iso_45001`, `iso_17025`.
- **R3c. Certification currency.** Record a certification only from a current
  certificate, or a current page that names a non-superseded edition. An expired
  certificate, a superseded edition, or an "ISO certified" claim that names no
  standard is not recorded. A product compliance claim (UL-listed, FDA-grade,
  NSF/ANSI 61) is never a facility certification.
- **R4. NAICS confidence stays three-point** (`high | medium | low`, §2.1).
  Values like `low-medium` round down.
- **R5. `members.member_since` is a year field by design.** It is the single
  exception to the AGENTS.md §4 full-ISO-date rule.
- **R6. Pilot scope items:**
  - Etched Metal (SITE-001426) gets the Ring 4 two-of-three test, logged in
    `inclusion_log.csv`.
  - SITE-001836 (Robin Industries, Independence) goes to re-verification.
- **R7. Process rulings:**
  - Move to one file per task after the current campaign.
  - Consolidate SCHEMA into a v2 as a dedicated pass.
  - Appoint a delegate for routine battery items. The owner names the person.
  - Activate the news / WARN monitor. Its hits only queue re-verification.
  - North America scope is held.
  - Form 5500 active-participant counts are leads only under §1 R13
    **[v1.19.5]**.
- **R9. A row that is not a plant is corrected, not kept as a plant.** Offices,
  warehouses and distributors carried as `manufacturing_plant` rows get their
  `site_type` and ring corrected from evidence (B14: an office row's ring is not
  the parent's). A row whose scope becomes doubtful goes to `inclusion_log.csv`.

### Owner rulings — 2026-11-01 addendum (R10–R13) **[v1.7.7]**

The repo owner ruled these "as recommended" in session on 2026-11-01. Evidence is
in `tasks/OWNER_BATTERY_2026-11-01.md` (addendum). The validator enforces R10 and
R11. **No data row is changed by this revision.**

- **R10. Facility-grain registry IDs.** `registry_links.csv` gains an
  **optional** `site_id` column (§4.8):
  - The integrator adds the column on the first application pass that needs it.
    Until then, the absent column is lawful.
  - When filled, the site must exist and belong to the row's `org_id`.
  - `site_id` is allowed only for facility-grain registries: `FRS`,
    `TRI_TRIFID`, `FDA_FEI`.
  - A site may carry several IDs.
  - An ID shared by co-located operators is linked once per operator site, with
    a note.
  - Existing org-keyed TRIFID rows are back-filled with `site_id` by the
    integrator where the match basis names the site.
- **R11. Employer `EIN` registry value.** `EIN` joins the §4.8 enum; the shape is
  9 digits, `NN-NNNNNNN` or unhyphenated. `EIN_NONPROFIT` is grandfathered.
  - **Mint rule:** a Form 5500 / ITA sponsor record matched by name **and** by
    street to a site of the org.
  - The EIN comes verbatim from the filing, which is the source system.
- **R12. Certifications with no edition.** R3c stands: a standard named without
  an edition is not recorded in `certifications`. It may be noted in site notes
  as `claims <standard> (edition not stated, <URL>, <date>)` for a later
  certificate pass.
- **R13. Site employee-band source precedence** for `employee_band_site`:
  1. OSHA ITA 300A annual average employees, most recent calendar year;
  2. the OSHA inspection `nr_in_estab`, most recent;
  3. **[v1.19.5] Form 5500 active-participant counts are leads only.**
     A retirement plan's active-participant count is not a plant headcount
     and never fills a size band (owner ruling 2026-11-22, round 14,
     "Leads only").

  Apply the dated precedence rule below first. Send remaining differences of more than one band
  between sources without a clear date order to review. A fill pass writes only a blank or
  `unknown` band. If a band already in the Atlas conflicts with a newer source, send it through
  a separate correction review to confirm that the source binds to the same establishment and is
  newer. Once confirmed, the newer source supplies the corrected band. Store bands as ranges (§4.4).

  **[v1.13.3]** 4. SBA PPP loan job counts (owner ruling 2026-11-16, "Strict matches"), filling a
     **blank** band only (site `employee_band_site` or organization `employee_band_ohio`), labelled with the 2020 or 2021 loan date, never overwriting an existing band, and
     only for a single-site, Ohio-only organization whose borrower name, street and city all match. A
     name-and-city match, and every other use of the PPP data, stays a lead. Applied in PR #348;
     recorded in `tasks/owner-rulings-2026-11-18/README.md`.

  **[v1.21.1]** **Age limit for source 4 (owner ruling 2026-11-26 07:20, "Same ten-year rule").** A PPP loan sets a band
  only when its approval date is on or after the band-write date minus ten years; the cutoff for the pass dated
  2026-11-26 is 2016-11-26. Hold an older loan with reason `stale_over_10_years`. The blank-band-only, strict
  name-street-city, single-site Ohio-only and latest-qualifying-loan rules are unchanged. The row format and the binding-gate
  route are in §4.13.

  **[v1.22.0]** 5. A library business directory's location size range (owner rulings 2026-12-04, "Allow a labelled
  fill now", and 2026-12-05, "PPP-style rule (Recommended)"; Data Axle U.S. Businesses, read through public-library
  access). It fills a **blank** `employee_band_site` only and never overwrites. The directory record's company name
  must be the site operator's own legal, trade or former name, and its street, city and ZIP5 must equal the site's.
  The band comes from the vendor's size range, which must lie inside one §4.4 band; a range across two bands fills
  nothing. No headcount is published. Source 5 ranks lowest: it never supersedes a filing or a PPP band, whatever its
  date, and any admissible filing replaces it without the correction review. The `BAND-SOURCE` site note names the
  vendor and the read date. Organization `employee_band_ohio` is out of scope. The row format and gate conditions are
  in §4.13, with the replay of each cited row against its band. The gate route is built (#602); the first fill, 18 bands on 18 sites, merged 2026-12-06 (#610).
  **[v1.22.1]** *Equal* means equal in spelling for the company name and the street (owner ruling 2026-12-06 14:33,
  "Spelling fix, then fill"), as §4.13 lists. The city and the ZIP5 compare as before.

  **[v1.19.7]** **Age limit (owner ruling 2026-11-23, “10 years, dated”).** A filing under sources 1 and 2
  can set a band when its date is on or after the band-write date minus ten years. For ITA 300A use 31 December
  of the filing year. For an OSHA inspection use its open date. The cutoff for the pass dated 2026-11-23 is
  2016-11-23. Hold an older filing with reason `stale_over_10_years`. This supersedes the v1.19.3 five-year limit.
  When admissible dated sources for the same establishment give different bands, use the newer one regardless
  of the distance between the bands. A newer qualifying inspection can supersede an older ITA filing.
  A dated own-site source can supersede a filing when it qualifies as site-size evidence under §4.13.
  Lead-only sources have no precedence. Hold the older conflicting filing, with reason
  `newer_contradicting_filing` when the newer source is also a filing.
  Show the filing year in the band's `size_band` evidence `claim_detail` and store the filing's source date in
  `observed_date`. Include that date in the existing `BAND-SOURCE` site note.
  At write time the integrator replays each filing's date against the raw snapshot. For the PIC-18 ten-year packet,
  the replay is `tasks/pic18-size-10yr-2026-11-23/check.py` on the packet branch. Show the filing year alongside
  each sampled band for the blind audit 12 readers, who check the bands against the cited filings.

### Owner rulings — 2026-11-03 (equipment and availability) **[v1.9]**

The owner ruled in session on 2026-11-03 (multiple choice: "Equipment + availability"). The ruling came out of a review of
the Ohio Innovation Exchange expert and equipment search. Both layers are **publish-only-what-the-host-states** layers:

- **Equipment (§3.7, §4.19).** An instrument, pilot line or testing service enters only from the host's own page that lists it,
  whether the host is a university, laboratory or company. An aggregator, directory or state portal that lists the same instrument
  is a discovery lead and mints nothing. That includes the Ohio Innovation Exchange: it is a lead, and its terms reserve all rights.
- **Availability (§4.20).** A person's openness to industry work enters only where the person's own page, lab page or the
  institution's page about them states it. Program-grain availability already exists as `programs.engagement_modes` (§4.11) and is
  not duplicated. An aggregator's "availability" label is a lead only.
- No new field is added to an existing table. Both layers are new single files, so no existing row changes.

## 2. NAICS Map

### 2.1 Critical provenance rule — read first

**Companies almost never publish their own corporate 6-digit NAICS.** The code on a profile was almost always assigned by a directory, a data vendor, SBA/IRS filing logic, or a prior researcher. Treating a directory NAICS as a company fact was the known failure mode in John's 2026-10-01 prototype.

Therefore every NAICS value MUST carry provenance (see schema §4):

```
naics_primary: "326199"
naics_primary_source_type: directory_assigned | company_disclosed | government_filing | researcher_inferred
naics_primary_source_name: "Plastics News" | "D&B" | "Thomasnet" | "SAM.gov" | ...
naics_primary_confidence: high | medium | low
naics_secondary: ["325991", ...]   # each with same provenance fields in naics_secondary_detail[]
```

Rules:
- `company_disclosed` only if the company itself states it (capabilities statement, SAM.gov registration by the company, 10-K). A vendor repeating it is still `directory_assigned`.
- `researcher_inferred` is allowed and expected in v1 — infer from primary process/product, set confidence honestly, and never upgrade it to `directory_assigned` later without a source.
- If two directories disagree, keep the process-consistent code as primary, list the other as secondary, set confidence = `medium`, add a note. Do not average or pick the more prestigious directory.
- NAICS is a **signal for discovery and filtering, never the Ring decision alone**. Ring (§1 tests) outranks NAICS. A 326199 firm can be Ring 4 at Parent level; a 332710 machine shop can be Ring 1 at a plastics-only site.

**Signal strength key:** **P** = Primary signal — code alone justifies pulling the firm into the candidate queue. **S** = Secondary signal — code alone is NOT sufficient; needs the §1 test / polymer-specialty evidence. **X** = Exclude-by-default — pull only with explicit polymer evidence; these codes generate mostly noise.

### 2.2 Codes by Ring

#### Ring 1 — Core

| NAICS | Title (short) | Signal |
|---|---|---|
| 326111 | Plastics Bag & Pouch Mfg | P |
| 326112 | Plastics Packaging Film & Sheet | P |
| 326113 | Unlaminated Plastics Film & Sheet | P |
| 326121 | Unlaminated Plastics Profile Shape Mfg | P |
| 326122 | Plastics Pipe & Pipe Fitting Mfg | P |
| 326130 | Laminated Plastics Plate/Sheet/Shape | P |
| 326140 | Polystyrene Foam Product Mfg | P |
| 326150 | Urethane & Other Foam (ex. Polystyrene) | P |
| 326160 | Plastics Bottle Mfg | P |
| 326191 | Plastics Plumbing Fixture Mfg | P |
| 326192 | Resilient Floor Covering Mfg | P |
| 326199 | All Other Plastics Product Mfg — *largest bucket; includes composites, custom molding* | P |
| 326211 | Tire Mfg (except Retreading) | P |
| 326212 | Tire Retreading | P |
| 326220 | Rubber & Plastics Hoses & Belting Mfg | P |
| 326291 | Rubber Product Mfg for Mechanical Use | P |
| 326299 | All Other Rubber Product Mfg | P |
| 325211 | Plastics Material & Resin Mfg *(Ring 1 subtype resin_production; filterable as Ring 2 — see §1)* | P |
| 313320 | Fabric Coating Mills *(rubber/polymer-coated textiles)* | S |

#### Ring 2 — Materials & Formulated Polymers

| NAICS | Title | Signal |
|---|---|---|
| 325211 | Plastics Material & Resin Mfg *(cross-listed; see above)* | P |
| 325212 | Synthetic Rubber Mfg | P |
| 325991 | Custom Compounding of Purchased Resins | P |
| 325510 | Paint & Coating Mfg | P* |
| 325520 | Adhesive Mfg *(incl. sealants/caulks in practice)* | P |
| 325130 | Synthetic Dye & Pigment Mfg *(only masterbatch/colorant producers for polymers)* | S |
| 325199 | All Other Basic Organic Chemical Mfg *(monomers, polymer intermediates)* | S |
| 325220 | Artificial & Synthetic Fibers & Filaments Mfg | S |
| 325920 | Explosives Mfg | X — exclude unless polymer binder evidence |
| 325998 | All Other Misc. Chemical Product Mfg *(release agents, polymer additives, specialty)* | S |
| 325611 | Soap & Other Detergent Mfg *(GOJO-type)* | X — NOT a Ring 2 signal; see edge case |
| 325612 | Polish & Other Sanitation Goods Mfg | X |
| 424690 / 424610 detail | See Ring 3 for distribution codes | — |

\* 325510 is Primary for *manufacturers*, but every retail/dealer record with this code is excluded per Sherwin-Williams ruling.

#### Ring 3 — Value Chain

| NAICS | Title | Signal | Subtype |
|---|---|---|---|
| 333511 | Industrial Mold Mfg | P | tooling_mold_die |
| 333514 | Special Die & Tool, Die Set, Jig & Fixture Mfg | S | tooling_mold_die |
| 333249 | Other Industrial Machinery Mfg *(plastics/rubber machinery lives here in 2022 NAICS)* | S | machinery_equipment |
| 333242 | Semiconductor Machinery — **not** plastics machinery | X | — |
| 333519 / 333513 etc. legacy codes | Pre-2022 plastics machinery codes in old directories | S | machinery_equipment — map forward, note legacy code in provenance |
| 332710 | Machine Shops; Turned Product; Screw, Nut & Bolt Mfg *(use 332710 shops only)* | S | tooling / fabrication — requires plastics specialty claim |
| 332322 / 332313 | Sheet Metal / Ornamental — machine builders' subsuppliers | X | — |
| 424610 | Plastics Materials & Basic Shapes Merchant Wholesalers | P | distribution |
| 424690 | Other Chemical & Allied Products Merchant Wholesalers *(resin/compound distribution)* | S | distribution |
| 423830 | Industrial Machinery & Equipment Merchant Wholesalers | S | distribution / machinery |
| 423930 | Recyclable Material Merchant Wholesalers | S | recycling_recovery |
| 562920 | Materials Recovery Facilities | P | recycling_recovery |
| 562219 | Other Nonhazardous Waste Treatment & Disposal *(chemical recycling / pyrolysis often coded here)* | S | recycling_recovery |
| 541380 | Testing Laboratories & Services | S | testing_lab — requires polymer/materials scope |
| 541715 | R&D in Physical, Engineering & Life Sciences *(ex. biotech)* | S | rd_design_engineering |
| 541330 | Engineering Services | S | rd_design_engineering — requires polymer specialty |
| 541420 | Industrial Design Services | S | rd_design_engineering |
| 326199 / 326291 as secondary | When a Ring 1 code appears on a pure service/secondary-ops firm | S | contract_services |

#### Ring 4 — Downstream OEMs / Heavy Users (all Secondary signal — Ring 4 test always required)

| NAICS | Title | Typical polymer relevance |
|---|---|---|
| 336110 / 336120 | Automobile / Light & Heavy Truck Mfg | Interiors, under-hood, EV battery enclosures |
| 336310 / 336320 / 336360 / 336390 | Motor Vehicle Gasoline Engine, Electrical, Seating/Interior Trim, Other Parts | Seating foam, trim, seals, wire harness |
| 336411 / 336412 / 336413 | Aircraft & Parts | Composites, interiors |
| 339112 / 339113 / 339114 / 339115 | Surgical/Medical Instrument, Appliance & Supplies, Dental, Ophthalmic | Molded devices, disposables, housings |
| 334510 / 334511 / 334512 | Electromedical, Search/Detection, Controls | Housings, seals, overmolding |
| 335210 / 335220 / 335240 | Small / Major Appliances, Commercial Equipment | Housings, insulation foam, gaskets |
| 327310 / 327320 / 327330 / 327390 | Cement & Concrete Products | Polymer-modified, formwork, admixture users — S/X borderline |
| 327991 / 327999 | Cut Stone / Misc. Nonmetallic Mineral *(solid-surface, composites-adjacent)* | S |
| 326192 cross-ref | Flooring OEMs already in Ring 1 if they manufacture the polymer product | — |
| 311xxx / 312111 | Food / Soft Drink Mfg *(packaging users)* | X by default — only captive blow/injection or sterile-barrier specifiers pass |
| 325412 / 325413 / 325414 | Pharmaceutical / In-Vitro / Biological | X by default — same packaging rule as GOJO |
| 238xxx | Construction contractors | X — installers excluded per §1 |
| 316210 | Footwear Mfg | S — polymer soles/EVA often Ring 1 at site level |
| 314910 / 314999 | Textile Bag / Misc. Textile | S — coated/laminated textiles |

#### Ring 5 — Ecosystem (all Secondary signal — named polymer program test in §1 applies)

| NAICS / type proxy | Title | Notes |
|---|---|---|
| 611310 | Colleges, Universities & Professional Schools | Polymer programs: UAkron, CWRU, Kent State, etc. |
| 611210 / 611519 | Junior Colleges / Technical & Trade Schools | CTE, apprenticeship, processing certificates |
| 541720 | R&D in Social Sciences / Humanities — **not** polymer R&D | X |
| 813910 | Business Associations | Trade associations (SPE, ACS Rubber Division, OMA, etc.) |
| 813920 | Professional Organizations | S |
| 813312 / 813319 | Environment / Other Social Advocacy & Civic | Only with named polymer/sustainability program |
| 926110 / 926130 | Administration of General / Energy & Resource Programs | Government agencies/labs |
| 522320 / 523930 | Financial / Investment Advice *(funders)* | Only dedicated manufacturing/polymer funds; general banks = exclude |
| 541611 / 541618 | Management / Other Management Consulting *(EDOs, MEPs often coded here or 813)* | Generalist EDOs included per §1 with `generalist=true` |

#### Composites-adjacent — handle with care

Composites straddle NAICS. Do NOT create a separate ring. Tag `materials` includes `composites_frp` / `composites_carbon` / `composites_thermoset` and search across:
- **326199 / 326130** (P) — most FRP molders land here.
- **327215** Glass Product Mfg Made of Purchased Glass (S), **327999** (S), **325220** fibers (S), **336411/336413** aerospace composites (S, Ring 4 test), **333611 / 336612** wind/boat (S). A fiberglass *raw material* producer = Ring 2; a fiberglass *part* molder = Ring 1; a boat/aircraft OEM using composites = Ring 4.

### 2.3 Discovery implication

Because ~900 Ohio polymer firms is the reported scale, NAICS-only discovery will both over-pull (332710, 541330, 325510 retail noise) and under-pull (firms mis-coded to a parent's NAICS, startups with no directory record). The sweep plan must therefore pair NAICS pulls with directory pulls (Plastics News, Rubber News, Thomasnet, Ohio Manufacturers' Association, county EDO lists) and process-keyword pulls — NAICS is the dedupe/filter layer, not the sole source. Record the discovery source in `sources[]` on every record so coverage can be audited by source.

### 2.4 The code dimension and the stated-not-inferred rule **[v1.7]**

§2.1's provenance doctrine generalizes: **a classification code is
a fact about a record only when a source states that code for that
company.** v1.7 therefore separates three things the v1 schema let
blur together:

1. **The code universe** (`data/ref_codes.csv`, §4.16) — the
   governed list of codes the Atlas recognizes, across systems
   (NAICS, SIC, CIP, CPC, HS, OpenAlex), including the
   category-level *bounds* that define what "polymer" means in each
   system. A bound row is a scope statement about a system, never
   a value assignable to a record.
2. **The concordance** (`data/ref_code_map.csv`, §4.17) — the
   published many-to-many mapping between systems (at birth,
   SIC↔NAICS). Reference data for discovery and translation
   *questions*, nothing more.
3. **Assignments** (`data/code_assignments.csv`, §4.18) — the only
   place a code attaches to a record, each with §2.1-pattern
   provenance.

**THE STATED-NOT-INFERRED RULE (binding).** A record carries a SIC
only when a source states that SIC for that company. A SIC is
**never** inferred, derived, sharpened, or backfilled through the
concordance: the fact that an org's NAICS 326199 maps to SIC 3089
in `ref_code_map` is not evidence that any company holds SIC 3089.
The concordance may *route a researcher* to a stated source (an
EDGAR filer header, a SAM.gov registration, a 10-K); the assignment
is minted only from what that source states. The same rule binds
in reverse (no NAICS from a SIC) and at every grain. A general
code stated by a source (EDGAR assigns truncated/general SICs —
2820, 3060, 3080 and their class) is recorded **as stated**; it is
never sharpened to a specific child code. This is §4.15's PMIR
rule and §4.11's Lakeland rule restated for codes: classification
systems generalise; a company's record does not.

**Provenance typing** reuses §2.1's enum unchanged —
`company_disclosed | government_filing | directory_assigned |
researcher_inferred` — with two v1.7 restrictions for SIC:
`researcher_inferred` is **forbidden** for SIC assignments (an
inferred SIC is exactly what the rule bars), and at birth SIC
admits only `company_disclosed` and `government_filing` (see
§4.18). An EDGAR filer SIC is `government_filing` (the SEC's
filing-header value for the registrant, sourced to the EDGAR
submissions record) — it is a stated code, not a directory's
opinion; a SIC a company prints in its own 10-K Item 1 or SAM.gov
registration is `company_disclosed`, mirroring §4.15's authorship
doctrine.

---

## 3. Process / Capability Taxonomy — Controlled Vocabularies

**Rules:** Use only the terms below for the record’s primary ring. Preserve off-vocabulary process and material wording verbatim in the corresponding `processes_other_note` or `materials_other_note` field, semicolon-joined and deduplicated. Multiple values allowed everywhere. Suffix `_tolled` / `_captive` only via the separate boolean fields `offers_tolling`, `captive_only`, not by creating variant terms. Case: `snake_case` exactly as written.

### 3.1 Processes (`processes[]`)

**Primary shaping — plastics:**
`injection_molding` · `injection_molding_micro` · `injection_molding_lsr_silicone` · `insert_overmolding` · `two_shot_molding` · `blow_molding_extrusion` · `blow_molding_injection` · `blow_molding_stretch` · `extrusion_film_blown` · `extrusion_film_cast` · `extrusion_sheet` · `extrusion_profile` · `extrusion_pipe_tube` · `extrusion_wire_cable_coating` · `thermoforming_vacuum` · `thermoforming_pressure` · `rotational_molding` · `compression_molding` · `transfer_molding` · `calendering` · `foam_molding_bead` · `foam_molding_structural` · `foam_extrusion` · `foam_fabrication` · `blow_molding` *(legacy umbrella — use only when subtype unknown)*

**Primary shaping — rubber / elastomer:**
`rubber_mixing_compounding` · `rubber_molding_compression` · `rubber_molding_transfer` **[v1.16]** · `rubber_molding_injection` · `rubber_extrusion` · `rubber_calendering` · `tire_manufacturing` · `tire_retreading` · `latex_dipping_foaming` · `hose_belting_manufacturing` · `vulcanization_curing_services`

**Materials production / formulation:**
`polymerization` · `compounding_extrusion` · `custom_compounding` · `color_masterbatch` · `pulverizing_grinding_resin` · `coating_formulation` · `adhesive_sealant_formulation` · `ink_formulation` · `silicone_formulation`

**Composites:**
`composites_hand_layup` · `composites_spray_up` **[v1.16]** · `composites_rtm_infusion` · `composites_pultrusion` · `composites_filament_winding` · `composites_compression_smc_bmc` · `composites_prepreg_autoclave`

**Additive:**
`additive_manufacturing_polymer` · `additive_manufacturing_polymer_production` *(end-use; implies Ring 1 candidacy)* · `additive_manufacturing_metal` *(record only as secondary capability)*

**Secondary / finishing / other:**
`plastics_machining_cnc` · `plastics_fabrication_welding` · `die_cutting_converting` · `laminating` · `coating_applying` *(contrast: `coating_formulation` = makes it)* · `printing_decorating_plastics` · `assembly_secondary_ops` · `ultrasonic_solvent_bonding` · `recycling_mechanical` · `recycling_chemical_pyrolysis` · `recycling_chemical_solvolysis` · `regrind_pelletizing` · `mold_tool_making` · `tooling_repair_maintenance` · **[v1.7.6]** `additive_dry_blending` · `pigment_colorant_dispersion` · `pressure_sensitive_tape_manufacture` · `potting_encapsulation_casting` · `fluoropolymer_lining` · `thermoforming_unspecified` *(type not stated; never upgraded without a source)*

**[v1.9.1] Owner battery B-VOC — 2026-11-03:**
`extrusion_unspecified` *(type not stated; never upgraded without a source)* ·
`compounding_unspecified` *(type not stated; never upgraded without a source)* ·
`fabrication_unspecified` *(type not stated; never upgraded without a source)* ·
`foam_production_unspecified` *(type not stated; never upgraded without a source)* ·
`molding_unspecified` *(type not stated; never upgraded without a source)* ·
`recycling_unspecified` *(type not stated; never upgraded without a source)* ·
`rubber_molding_unspecified` *(type not stated; never upgraded without a source)* ·
`reaction_injection_molding`.

**[v1.13] Owner battery 2026-11-12 (S2):**
`dyeing_finishing` *(textile wet processing: dyeing and finishing of fibers, yarns, and fabrics)* ·
`fiber_formation` *(fiber spinning and fiber formation processes)*.

**[v1.19.8] Ring 3 services — owner ruling 2026-11-23:** On an
organization or site with `ring_primary=3`, these nine §1 subtype terms
are also process tokens:
`tooling_mold_die` · `machinery_equipment` · `automation_robotics` ·
`distribution` · `recycling_recovery` · `testing_lab` ·
`rd_design_engineering` · `contract_services` ·
`chemical_equipment_supply_polymer_specific`.
On records in any other primary ring, preserve these values in
`processes_other_note`.

### 3.2 Materials (`materials[]`)

**Families (always tag at least one family if known):**
`thermoplastics` · `thermosets` · `elastomers_rubber` · `thermoplastic_elastomers_tpe_tpu` · `silicones` · `fluoropolymers` · `bioplastics_biobased` · `recycled_content_pcr_pir` · `composites_frp` · `composites_carbon` · `composites_thermoset` · `composites_thermoplastic` · `foams_polymeric` · `films_flexible_packaging` · `coatings` · `adhesives_sealants` · `inks_colorants_masterbatch`

**Specific resins/compounds (tag when explicitly claimed — do not infer from family):**
`abs` · `polyethylene_pe` · `polypropylene_pp` · `pvc` · `pet_petg` · `polystyrene_ps_hips` · `polycarbonate_pc` · `nylon_pa` · `acetal_pom` · `peek_high_performance` · `epoxy` · `polyurethane_pu` · `phenolic` · `melamine_urea_formaldehyde` · `natural_rubber_nr` · `sbr` · `epdm` · `nitrile_nbr` · `neoprene_cr` · `viton_fkm` · `pla` · `pha` · `other_specified_in_notes` · **[v1.7.6]** `asa` · `specialty_elastomers` *(HNBR/FFKM/CSM/butyl/ECO/fluorosilicone — name it in notes)* · `polyester_vinyl_ester_resins` · `acrylic_pmma`

**[v1.9.1] Owner battery B-VOC — 2026-11-03:**
`carbon_black` · `polymer_additives` · `thermoplastic_olefin_tpo` ·
`composites_unspecified` *(type not stated; never upgraded without a source)*.

**[v1.13] Owner battery 2026-11-12 (S1):**
`liquid_crystals` *(liquid-crystalline polymers and mesogenic materials — dual-listed
with the §3.5 supplement of the same name by this ruling, so the term serves both
`research_areas[]` and `specialty_materials[]`)*.
The proposed monomers/intermediates family remains outside this
vocabulary. Its source text goes to `materials_other_note` on sites and,
as of v1.19.8, organizations.

### 3.3 Markets Served (`markets_served[]`)

`automotive_oem` · `automotive_aftermarket` · `aerospace_defense` · `medical_device` · `pharmaceutical_biotech` · `dental` · `construction_building_products` · `infrastructure_civil` · `packaging_consumer` · `packaging_industrial` · `packaging_food_beverage` · `consumer_goods_housewares` · `appliances` · `electronics_electrical` · `industrial_machinery` · `agriculture` · `marine` · `rail_transportation` · `energy_oil_gas` · `energy_renewables_battery` · `water_wastewater` · `lawn_garden_recreation` · `toys_sporting_goods` · `footwear_apparel` · `furniture_office` · `general_industrial` · `other_specified_in_notes` · **[v1.7.6]** `automotive_unspecified` *(source says automotive without OEM/aftermarket)* · `tire_rubber_goods` · `plastics_rubber_processors` · `cosmetics_personal_care` · `food_processing_foodservice` · `medical_healthcare_general` · `chemical_mining_metals_processing` · `rv_powersports_trailers` · `telecom_datacom`

### 3.4 Certifications / capabilities (nice-to-have controlled list, `certifications[]`)

`iso_9001` · `iso_14001` · `iatf_16949` · `iso_13485` · `as9100` · `fda_registered` · `cleanroom_iso7` · `cleanroom_iso8` · `itar` · `ul_recognized` · `nsf_certified_products` · `glp_gmp` · **[v1.7.6]** `iso_45001` · `iso_17025` (record only current certificates — owner ruling 2026-11-01 R3c) — plus booleans: `offers_tolling` · `captive_only` · `exporter` · `woman_minority_veteran_owned` *(only when self-disclosed by a primary/authoritative source; never inferred from name/photo)*.

---

### 3.5 Research areas — supplement for program / office / people records **[v1.2]**

**§3-first rule (binding on taggers):** use a §3.1/§3.2 term wherever it honestly fits;
a supplement term is used only when no §3 term states the specialty. The supplement is
not a parallel system. It applies to `research_areas[]` on program, office, and people
records (§4.6, §4.9); company records do not use it. Source: Phase A program schema
draft (2026-10-29), adopted with this revision. Calibration finding carried with the
vocabulary: `characterization_methods` is load-bearing — characterization facilities
(electron microscopy / analytical) have no §3.1 process term, and this term is the
only honest tag for them.

| Term | Definition |
|---|---|
| `polymer_physics` | Structure–property relations, thermodynamics, and statistical mechanics of polymer systems |
| `rheology` | Flow and deformation behavior of polymer melts, solutions, and soft solids |
| `polymer_synthesis` | Design and execution of polymerization reactions and polymer architectures |
| `degradation_biodegradation` | Environmental, thermal, and biological breakdown of polymers and its measurement |
| `recycling_circularity` | Mechanical/chemical recycling science, design-for-recycling, and circular material systems |
| `composites_mechanics` | Mechanics, damage, and durability of polymer-matrix composite materials |
| `membranes_separations` | Polymer membranes and barrier/separation science |
| `biomedical_polymers` | Polymers for medical devices, drug delivery, and tissue engineering |
| `additive_manufacturing_science` | Materials and process science of polymer additive manufacturing (beyond operating the process) |
| `characterization_methods` | Development or expert application of analytical methods for polymer structure/properties |
| `sustainable_feedstocks` | Bio-based, waste-derived, or low-carbon feedstocks for polymer production |
| `elastomer_science` | Rubber elasticity, vulcanization chemistry, and elastomer network science |
| `liquid_crystals` | Liquid-crystalline polymers, mesogenic materials, and their science **[v1.13, owner ruling 2026-11-12 S1]** |

§3-first examples: a processing professor is tagged `injection_molding` (§3.1), not a
supplement term; a coatings formulator is `coating_formulation` (§3.1) +
`adhesives_sealants` (§3.2); biodegradation research takes
`degradation_biodegradation` because no §3 term states it.

---

#### 3.6 Capabilities (`capability terms`) **[v1.6]**

Capabilities are what a site **offers or runs, as the company itself
states it** — recorded per site in `data/site_capabilities.csv` (§4.15),
one row per (site, capability). They are *not* a second copy of
`processes[]` / `materials[]`: those fields remain the §3.1/§3.2
researcher tags on org and site records, with their own provenance
grammar. A capability row is a single sourced claim with the strict
two-value provenance of §4.15, which is why the layer is separate.

**§3.6.1 Non-duplication rule (binding).** Where a §3.1 process term
or a §3.2 material term already states the capability, the capability
term **is that string** — referenced, never redefined. Two lists with
near-identical terms is how vocabularies fork. A capability term is
NEW only where §3 has a genuine gap, and each NEW term below names
its gap. Four terms are **rollup umbrellas**: capability grain is
coarser than process-tag grain, so where §3.1 splits a process into
subtypes and offers no umbrella, the capability term is the umbrella
and the table states exactly which §3.1 subtypes roll into it.
Umbrella and NEW capability terms are valid **only** in
`site_capabilities.csv`; they are never valid values of `processes[]`
or `materials[]`, and minting one there is a vocabulary violation
under Appendix B exactly as an improvised §3 tag is.

**§3.6.2 Grain rule.** A capability term states the family, not the
variant. Subtype evidence (micro-molding, LSR, blown vs cast film)
stays in `processes[]` at §3.1 grain; the capability row carries the
umbrella. Conversely a capability row never *creates* a §3 tag: the
two layers cite their own sources independently.

**§3.6.3 Additions.** New capability terms arrive only by dated
schema revision (Appendix B), seeded by the queue discipline: a
researcher who meets a real capability with no §3.6 term writes **no
row**, records the capability verbatim in the site's `notes` prefixed
`CAPABILITY-QUEUE:` (the §3 `*_other_note` discipline applied to this
layer), and the queue is reviewed at the next schema prep. Lane
improvisation is forbidden.

**The seed vocabulary (58 terms).** Mapping column: `= §3.1` / `= §3.2`
means the identical string in that list (REFERENCE); `ROLLUP` lists
the §3.1 subtypes it covers; `NEW` states the gap.

*`capability_type = material` (25) — what the site works in or sells
as material:*

| Term | Mapping |
|---|---|
| `thermoplastics` | = §3.2 family |
| `thermosets` | = §3.2 family |
| `elastomers_rubber` | = §3.2 family (the rubber-compounds axis) |
| `thermoplastic_elastomers_tpe_tpu` | = §3.2 family (carries TPU) |
| `thermoplastic_olefin_tpo` | NEW — §3.2 has no TPO term; TPO compounds are sold and specified as their own class and do not honestly ride the TPE/TPU family string |
| `silicones` | = §3.2 family |
| `fluoropolymers` | = §3.2 family |
| `polyethylene_pe` | = §3.2 |
| `polypropylene_pp` | = §3.2 |
| `pvc` | = §3.2 |
| `pet_petg` | = §3.2 |
| `polystyrene_ps_hips` | = §3.2 |
| `polycarbonate_pc` | = §3.2 |
| `nylon_pa` | = §3.2 |
| `abs` | = §3.2 |
| `acetal_pom` | = §3.2 |
| `polyurethane_pu` | = §3.2 |
| `epoxy` | = §3.2 (thermoset-resin anchor) |
| `bioplastics_biobased` | = §3.2 family (the bio-polymers axis; `pla`/`pha` stay §3.2-grain only) |
| `recycled_content_pcr_pir` | = §3.2 family (recycled/reclaim streams as material) |
| `custom_compounds` | NEW — §3 states compounding only as a *process* (§3.1 `custom_compounding`); a compounder's sellable material class, chemistry unstated, has no §3.2 string |
| `inks_colorants_masterbatch` | = §3.2 family (masterbatch/color concentrates as material; the process side is §3.1 `color_masterbatch` — the axis decides the string) |
| `coatings` | = §3.2 family |
| `adhesives_sealants` | = §3.2 family |
| `carbon_black` | NEW — §3.2 names the rubber/elastomer families but carries no carbon black string; carbon black is a produced, specified material class (reinforcing and specialty carbons) at Cabot/Orion-class plants and does not honestly ride `elastomers_rubber`. Added by owner ruling 7A, 2026-10-30 (v1.6.1) |

Deliberately *not* seeded at material grain: the specific elastomer
compounds (`sbr`, `epdm`, `nitrile_nbr`, `neoprene_cr`, `viton_fkm`,
`natural_rubber_nr`), `peek_high_performance`, `phenolic`,
`melamine_urea_formaldehyde`, and the composites families
(`composites_frp` et al.). They remain §3.2 tags; if harvest volume
shows companies disclosing at that grain, the queue (§3.6.3) is the
route to promote them — the seed stays at resin-family grain as
designed.

*`capability_type = process` (18) — what the site runs:*

| Term | Mapping |
|---|---|
| `injection_molding` | = §3.1 (capability grain: `injection_molding_micro`, `injection_molding_lsr_silicone`, `insert_overmolding`, `two_shot_molding` roll into it) |
| `blow_molding` | = §3.1 legacy umbrella (covers `blow_molding_extrusion` / `_injection` / `_stretch`) |
| `extrusion` | ROLLUP — §3.1 has subtypes only: `extrusion_film_blown`, `extrusion_film_cast`, `extrusion_sheet`, `extrusion_profile`, `extrusion_pipe_tube`, `extrusion_wire_cable_coating`, `foam_extrusion`, and, from v1.16.3, `rubber_extrusion` (owner ruling 2026-11-19c item 1, `tasks/owner-rulings-2026-11-19c/README.md`; covers it at capability grain as `calendering` covers `rubber_calendering`) |
| `thermoforming` | ROLLUP — §3.1 has `thermoforming_vacuum` + `thermoforming_pressure` only |
| `rotational_molding` | = §3.1 |
| `compression_molding` | = §3.1 (plastics/composites grain; rubber compression is `rubber_molding` below) |
| `rubber_molding` | ROLLUP — §3.1 `rubber_molding_compression` + `rubber_molding_transfer` **[v1.16]** + `rubber_molding_injection` |
| `rubber_mixing_compounding` | = §3.1 |
| `compounding` | ROLLUP — §3.1 `compounding_extrusion` + `custom_compounding` |
| `color_masterbatch` | = §3.1 (process side; cf. the material-axis string above) |
| `calendering` | = §3.1 — spelling is `calendering` (covers `rubber_calendering` at capability grain) |
| `composites_pultrusion` | = §3.1 (the process the shorthand "pultrusion" names) |
| `reaction_injection_molding` | NEW — RIM/RRIM has no §3.1 term at any grain; a real, separately marketed process (polyurethane structural parts) |
| `additive_manufacturing_polymer` | = §3.1 (`additive_manufacturing_polymer_production` rolls into it) |
| `polymerization` | = §3.1 (resin production as a capability) |
| `recycling_mechanical` | = §3.1 (covers `regrind_pelletizing`; chemical routes stay §3.1-grain until a company discloses one as a headline capability — queue route) |
| `coating_formulation` | = §3.1 (makes coatings; contrast §3.1 `coating_applying`, which is not seeded — applying is a trade service, not a disclosed plant capability at this grain) |
| `adhesive_sealant_formulation` | = §3.1 |

*`capability_type = product_form` (15) — what shape leaves the site.
This is the genuinely new axis: §3 has no product-form vocabulary.
All NEW; definitions are the boundary rules:*

| Term | Definition (boundary) |
|---|---|
| `film_sheet` | Thin-gauge film and sheet (flexible to semi-rigid web goods) |
| `sheet_plate` | Thick-gauge sheet, plate, and stock shapes sold as material (the SIMONA/Rowmark class) — gauge/stock-shape intent is the boundary vs `film_sheet` |
| `pipe_profile` | Pipe, tube-stock profiles, and extruded profile shapes (NAICS 326121/326122 class) |
| `tubing` | General/industrial tubing and hose-adjacent tubular goods not in `hose_belting` |
| `medical_tubing` | Medical-grade tubing (device/catheter class) — used only where the disclosure is medical; general tubing is `tubing` |
| `hose_belting` | Hose and belting products (NAICS 326220 class) |
| `foam_products` | Foam articles and foam stock (bead, slab, molded foam goods) |
| `fiber_filament` | Fiber, filament, yarn, and nonwoven web as the product |
| `bottles_containers` | Blow-/injection-molded bottles and rigid containers |
| `bags_pouches` | Bags, pouches, and converted flexible packaging |
| `molded_parts` | Molded components/parts as the product (the custom-molder default form) |
| `wire_cable` | Jacketed wire & cable as the product |
| `gaskets_seals` | Gaskets, seals, and sealing devices |
| `tires` | Tires (new and retread product; the *process* distinction stays in §3.1) |
| `flooring` | Resilient flooring products (NAICS 326192 class) |

#### 3.7 Equipment classes **[v1.9]**

The governed `equipment.equipment_class` values. Use the closest class. If none fits, use `other_specified_in_notes`
with the instrument named in `notes`, and flag it for a vocabulary revision.

| Group | Terms |
|---|---|
| Rheology and flow | `rheometer_rotational` · `rheometer_capillary` · `melt_flow_indexer` · `moving_die_rheometer` · `mooney_viscometer` |
| Thermal analysis | `dsc` · `tga` · `dma` · `tma` |
| Spectroscopy and molecular weight | `ftir` · `raman` · `nmr` · `gpc_sec` · `mass_spectrometry` · `uv_vis` **[v1.24.7]** |
| Surfaces and particles **[v1.24.7]** | `xps` · `contact_angle` · `particle_size_analyzer` · `surface_area_porosity` |
| Structure and imaging | `xrd` · `saxs_waxs` · `sem` · `tem` · `afm` · `optical_microscopy` |
| Mechanical and physical testing | `universal_tester` · `impact_tester` · `hardness_tester` · `fatigue_tester` · `dielectric_tester` · `permeation_tester` · `flammability_tester` · `weathering_aging` |
| Processing (pilot scale) | `rubber_mixer` · `two_roll_mill` · `twin_screw_compounder` · `single_screw_extruder` · `film_line` · `injection_molder` · `blow_molder` · `compression_press` · `thermoformer` · `additive_manufacturing_polymer` |
| Escape | `other_specified_in_notes` (requires a note) |

**What the five v1.24.7 classes take** (owner ruling 2026-12-25). The host's page, or the instrument's own name, must show the use.

| Class | Takes | Does not take |
|---|---|---|
| `xps` | X-ray photoelectron spectroscopy (also called ESCA), alone or combined with UPS or Auger | Auger alone, ion scattering, X-ray fluorescence |
| `contact_angle` | Contact angle goniometers and drop shape analyzers, and tensiometers used for contact angle or the surface energy of a solid | Tensiometers listed only for the surface tension of a liquid; a "goniometer" with no stated use |
| `particle_size_analyzer` | Dynamic light scattering (with or without zeta potential), laser diffraction, particle tracking, acoustic and aerodynamic sizing, particle image analysis | Static or multi-angle light scattering listed for molecular weight, or listed with no stated use (laser diffraction for particle size belongs here whatever a page calls it); zeta potential of solid surfaces |
| `uv_vis` | Ultraviolet-visible and UV-Vis-NIR spectrophotometers, for absorbance, transmittance or reflectance | Fluorometers, ellipsometers, color meters, near-infrared alone, and UV detectors on a chromatograph |
| `surface_area_porosity` | Gas sorption (BET) surface area and pore size, mercury porosimetry, capillary flow porometry | Gas pycnometers, which give density or open-cell content |

## 4. Record Schema Organizations and sites are stored as per-state shard files under the placement function in Appendix C; all field rules in this section apply to the union of a table’s shards.

### 4.1 Verification tiers (applies per-record; per-field source in `field_sources`)

| Tier | Meaning | Minimum evidence |
|---|---|---|
| **A** | Primary source | Company website (own domain), SEC/10-K, SAM.gov / Ohio SOS filing, company-issued capabilities statement, direct company confirmation |
| **B** | Authoritative directory | Plastics News, Rubber News, Thomasnet (verified listing), D&B, state/county EDO directory, trade-association member directory, university/center official page |
| **C** | Single secondary | Local news, LinkedIn company page alone (a `platform_category` label; the §4.13 `linkedin_company` class is the replayed route), Google Business Profile alone, job posting, single aggregator (ZoomInfo-type) with no corroboration |
| **U** | Unverified / candidate | Inferred NAICS only, scraped list with no profile page, Ring 4 test not yet passed, address unconfirmed |

Promotion rule: C → B requires a second independent source or one B source. B → A requires a primary source for at least legal name + address + primary activity. A record's tier = the tier of its *weakest must-have field* — a glossy website does not make an unconfirmed plant address Tier A.

### 4.2 Status vocabulary (`status`)

`active` · `active_idled_partial` *(site operating below normal / one line down)* · `idled` *(mothballed, not closed, per a dated source)* · `closed` · `acquired` *(use with `successor_org_id`)* · `merged` · `relocated_in_scope` · `relocated_out_of_scope` · `pre_revenue` · `unknown` — Every non-`active` status REQUIRES `status_date` and `status_source`. Never delete a closed/acquired record; tombstone it (see §5.5).

### 4.3 PIC relevance (`pic_relevance[]` + `pic_relationship`)

Tags (multi-select): `current_member` · `former_member` · `potential_member` · `prospect_active_outreach` · `partner` · `sponsor_funder` · `customer_of_members` · `supplier_to_members` · `workforce_pipeline` · `research_partner` · `watchlist` · `not_a_fit` · `do_not_contact`
Plus single-select `pic_relationship_stage`: `uncontacted` | `identified` | `engaged` | `member_partner` | `lapsed` | `excluded`.
**[v1.2] `pic_relationship_stage` is RETIRED from the public files at this revision.** It is
relationship data, not public data: the column is removed from `organizations.csv` at
application, its values are archived in staging (never deleted), and no public file may
carry it again. `pic_relevance[]` tags and `pic_relevance_note` are unaffected. Membership
*status* is a separate, public fact governed by §4.10 — it is not relationship data.
`watchlist` + `not_a_fit` require a one-line `pic_relevance_note` stating why (e.g., GOJO/STERIS rulings).

### 4.4 Level A — Parent Organization

One record per ultimate controlling organization operating in scope. A Parent may have zero Ohio manufacturing sites (HQ-only, sales-only, holding) — that is valid if flagged.

| Field | Type | v1? | Notes |
|---|---|---|---|
| `org_id` | string, immutable, `ORG-######` | **MUST** | Never reuse after merge/closure |
| `legal_name` | string | **MUST** | As in Ohio SOS / SEC / own site legal footer. E.g., "Avient Corporation" |
| `trade_names[]` | string[] | **MUST** | DBA / former / brand-operating names: ["GEON", "PolyOne"]. **[v1.20.0]** A name an OSHA or EPA filing uses for the operator at a held site is added here, marked `(OSHA filing name)` or `(EPA filing name)`, only under the filing name-variant rule in §4.13 |
| `parent_org_id` | FK → org_id, nullable | **MUST** | Immediate parent if this org is a subsidiary that still warrants its own Parent record (see §5.2 threshold); on an owner's yearly SEC list, the owner that filed it (§4.13, v1.24.13) |
| `ultimate_parent_name` + `ultimate_parent_country` | string | **MUST** if subsidiary | Free name if ultimate parent is out-of-scope and has no org_id |
| `entity_type` | enum | **MUST** | `corporation` \| `corporation_public` \| `corporation_private` \| `llc` \| `partnership` \| `sole_proprietor` \| `nonprofit` \| `government` \| `academic` \| `cooperative` \| `unknown` — **[v1.19.4]** `corporation` is the plain value for an organization whose legal name ends in Inc, Inc., Incorporated, Corp, Corp. or Corporation and for which public or private is not established; public or private is never guessed from a suffix. It is filled only from that suffix (owner ruling 2026-11-22, "Add 'corporation'"); Co, Company, Ltd and Limited do not set it. `llc` and `partnership` are likewise filled from an LLC or LP/LLP suffix at the end of the legal name. A cell that already holds a value is never overwritten |
| `ring_primary` / `ring_secondary` | enum 1–5 / nullable | **MUST** | Per §1. Parent ring may differ from site rings |
| `ring4_test` | string, e.g. "A+B" | MUST if Ring 4 | Which two prongs passed |
| `diversified_conglomerate` | boolean | **MUST** | True for Parker-type parents; suppresses whole-co headcount rollups |
| `hq_address` (street, city, state, ZIP) + `hq_county` + `hq_country` | structured | **MUST** | County is required — PIC reporting is county-based. Use Census county, not mailing-city assumption. **[v1.24.6]** Exception: a company that enters on the OSHA filings for its plants (§4.13) starts with every `hq_` field blank, `hq_in_scope` included, until a source shows its head office |
| `hq_in_scope` | enum | **MUST** | `ne_ohio` \| `ohio_other` \| `national_us` \| `international` — **[v1.19.2]** `ne_ohio` = the HQ county is in PIC-18, and Carroll and Holmes are not `ne_ohio` (owner ruling 2026-11-22, in session, "PIC-18 exactly"; the county set is `scripts/regions.py`, the one definition, AGENTS.md §8). The earlier text here, a list of 20 counties headed "PIC/GAC 19-county working definition — confirm once, then freeze in code", is superseded: it differed from PIC-18 only by Carroll and Holmes. Any other Ohio HQ county = `ohio_other` |
| `naics_primary` + provenance block (§2.1) | string + object | **MUST** | Primary + provenance are one atomic unit; no naked NAICS |
| `naics_secondary[]` + provenance | array | Nice | Strongly encouraged; required if a second code appears in any source |
| `processes[]` / `materials[]` / `markets_served[]` | controlled vocab §3 | **MUST** (at least processes OR materials non-empty) | Parent = union of sites, but do not backfill a site's process to Parent unless Parent claims it corporately — note in field source. **[v1.20.0]** Public display of each `processes[]` and `markets_served[]` value carries its basis from the generated table in §4.24 |
| `processes_other_note` / `materials_other_note` **[v1.19.8]** | free text, nullable | Nice | Original off-vocabulary wording under §3. Each column immediately follows its corresponding capability column in every organization shard. |
| `employee_band_global` / `employee_band_ohio` | enum | Nice (Ohio band = MUST if known) | Bands: `1-9` \| `10-49` \| `50-99` \| `100-249` \| `250-499` \| `500-999` \| `1000-4999` \| `5000+` \| `unknown`. Never store a precise headcount as fact; if a source gives one, store band + `employee_count_source_date` |
| `founded_year` | integer | Nice | |
| `year_founded` **[v1.1]** | integer | Nice | ADOPTED NAME for the founding-year field: `year_founded` supersedes the v1.0 draft label `founded_year` above (the two rows are one field; the v1.1 adoption text governs the name). Legal-entity formation year where a source states it; multi-inception conflicts (e.g., rename years) stay unresolved in notes until a formation convention is ruled — never silently pick one. |
| `stock_ticker` **[v1.1]** | string | Nice | Exchange ticker for public orgs, **always with an as-of date in `field_sources`** — tickers are dated claims (a delisted ticker persisted in Wikidata is the known failure). Public parents only; never inferred. |
| `tier1_qualifier` **[v1.6]** | multi-valued enum, `;`-separated | Derived | Subset of `public_parent` \| `tri_reporter` \| `employees_250plus` \| `national_footprint`, in that fixed order, or empty. **Derived, never hand-asserted:** the column is derivation output, recomputed from the derivation rules below and diffed at each integration pass, like the §4.11 rollup — a hand edit is a validator warning (V-29) and is overwritten at the next pass. An empty value asserts nothing: the org may be unmeasured on every leg (e.g. no employee band populated), which is not evidence it fails any leg |
| `tier1_qualifier_basis` **[v1.6]** | string | Derived | One short clause per value present in `tier1_qualifier`, in the same order, stating the derivation input verbatim — e.g. `public_parent: stock_ticker=SHW; employees_250plus: employee_band_ohio=1000-4999`. Present iff `tier1_qualifier` is non-empty (V-29). Also derivation output, regenerated with the qualifier |
| `employee_band` **[v1.1]** — site-band source precedence: §1 R13 **[v1.7.7]**; | enum §4.4 bands | Nice (Ohio band = MUST if known) | The adopted Tier-2 band field. READING (flagged in the implementation plan): the existing populated column `employee_band_ohio` is this field's Ohio instance and is NOT duplicated by a second column; CRM-banked employee counts land in `employee_band_ohio` as banded values with provenance (see the migration notes). `employee_band_global` remains as defined above. |
| `ownership_type` **[v1.1]** **[v1.4]** | enum | Nice | `public_company` \| `private_company` \| `private_equity_portfolio` \| `family_owned` \| `employee_owned` \| `nonprofit` \| `government` \| `academic` \| `cooperative` \| `unknown`. Distinct from `entity_type` (legal form): this records control. Only from a primary/authoritative source; never inferred from size or name. (Vocabulary **adopted 2026-10-29 — v1.4**; at v1.1 the adoption named the field, not its values, and the values were carried as proposed until this revision.) |
| `certifications[]` **[v1.1]** | controlled vocab §3.4 | Nice | Promoted from the §3.4 nice-to-have list to a stored column on organizations. Values only from §3.4; self-disclosed or certificate-evidenced only. |
| `website` | URL | **MUST** if exists; explicit `none_found` otherwise | Own domain only. **[v1.20.2]** A new or changed fill requires a fetched page on the same registrable domain showing, in one quote, a held organization name and a place where the Atlas holds a headquarters or site for that organization. **[v1.24.5]** The place may be in any state. Ohio works as before: for an organization with a held Ohio headquarters or site, a held Ohio town or county counts, and so does any full Ohio street or postal address. A town or county outside Ohio counts only when the page prints it with its own state ("Reading, PA"; the code in capitals). A bare town never counts, not even after the held street, because the same name stands in many states. The words must stand clear on both sides: before the town, the start of the quote, a comma or another mark, a word such as "in" or "Road", or a numbered unit; after the state, the end, a mark or a ZIP, and no other state. A state code needs a comma before it, because "AURORA CO." is a county and "FAIRFIELD CT" a street. After "West", "St." or any other word the town may be another one, so the quote does not count. The place may not be part of the company's name ("Dallas Texas Plastics"). The same PR or its base must hold an `own_site` evidence row for that organization whose cited capture passes §4.13 replay. Unchanged cells, blanked cells and `none_found` are outside the fill check. LinkedIn is a navigation link under §4.4 and the site corpus fetcher refuses requests to LinkedIn and its shortener. [Owner rulings 12:12](../DECISIONS.md#2026-11-24--owner-rulings-1212); every state, owner ruling 2026-12-25 |
| `description_1line` | string ≤180 chars | **MUST** | Researcher-written, factual, no marketing copy-paste: "Custom injection molder, medical + automotive, Akron" |
| `pic_relevance[]` / `pic_relationship_stage` / `pic_relevance_note` | §4.3 | **MUST** | At minimum `potential_member` / `partner` / `watchlist` / `not_a_fit` |
| `status` + `status_date` + `status_source` + `successor_org_id` | §4.2 | **MUST** | |
| `sources[]` | array of {url/name, date_accessed, tier} | **MUST** | Every record has ≥1 source; must-have fields each traceable via `field_sources` |
| `field_sources` | map field→source index | **MUST** for name, address, ring, NAICS | Lightweight: only must-have fields need per-field mapping in v1 |
| `verification_tier` | A/B/C/U | **MUST** | Per §4.1 weakest-must-have rule |
| `last_verified` | date | **MUST** | Date a human/agent actually checked primary fields, not scrape date alone |
| `last_activity_evidence_date` **[v1.6]** | date, nullable | **MUST** (populated by the floor backfill, §6) | The freshest date, as of the record's last verification, for which dated **operating** evidence was in hand — the entity's own live site, a dated filing with active participants, a dated government record of activity, a §4.12 participation harvest, dated press of an operating event. It asserts exactly this and no more: *"activity evidence at least this fresh was in hand at last verification."* It is a **floor, not a last-seen date**: the entity may well have operated later, unwitnessed by us. Legal-existence evidence (a registry's "active" entity status, Ohio SOS standing) never sets or advances this field — existence is not activity (the GroundScape doctrine). The field is monotonic: it advances only on a dated operating observation (recorded, from application, as a `liveness`/`activity` evidence row under §4.13), and never moves backward. At application it is backfilled `:= last_verified` for every organization (derivation and counts in the applying plan), because the campaign's verification standard required the activity check — own site or dated primary evidence — for every verified verdict those `last_verified` dates record |
| `liveness_signal` **[v1.6]** | enum, nullable (empty allowed) | Nice (seeded only per §6) | `operating_evidence` \| `closure_signature` \| `sos_confirmed_closed` \| `sos_active`. A **pre-status instrument**: it records a liveness posture that has been observed but has **not** (yet) become a §4.2 status motion. `operating_evidence` = dated operating evidence observed since last verification, not yet integrated into a verdict. `closure_signature` = the assembled pattern audit 6 named on ORG-002148 — final benefit-plan filing with no successor plan-year filing, own site suspended/dead, no affirmative closure document — a signature that *owes a direct liveness determination*, never itself a closure. `sos_confirmed_closed` = an Ohio SOS (or home-state equivalent) entity record affirmatively showing dissolution/cancellation — the one signal that is itself a primary status witness; setting it obliges the same pass to bring the status motion it evidences (validator V-24 errors on `sos_confirmed_closed` standing next to `status=active` with no motion — the pair is a contradiction, not a posture). `sos_active` = the registry shows the entity legally extant — recorded, where a lane ran the pull, **as legal existence only**: Ohio SOS "Active" means never dissolved, not operating, and this value can never advance `last_activity_evidence_date`, raise a tier, or answer a `closure_signature`. Empty is the normal state: **no signal is asserted for a record no liveness observation has been made on**, and absence of a signal asserts nothing in either direction |
| `monitor_watch` **[v1.6]** | boolean (`true`/`false`), default `false` | **MUST** (column present on every row; `false` unless seeded or set) | Flags the organization for first-check treatment by the daily news monitor (contract in §5 of the lane file / the §4.4 note below). Watch is a **queue flag, not an assertion**: it records that a named reason exists to look at this organization first and often — an open liveness question, a `closure_signature`, a pending settling fact a news event could supply. Setting or clearing it changes no status, no tier, and no date. A monitor hit on a watched organization is a re-verification queue item, never an automatic status change (§5) |
| `newsroom_url` **[v1.11]** | URL, nullable | Nice (column present on every row) | The organization's own news, press or announcements page, on the **same registrable domain as `website`** (own domain only; a wire service, a parent's site or a press aggregator never fills it). It is where the news monitor looks first. A navigation and monitoring aid, never evidence by itself: a dated release found there is cited in its own §4.13 row. Owner battery B-NEWS, 2026-11-04. Validator V-58 |
| `newsroom_feed_url` **[v1.11]** | URL, nullable | Nice (column present on every row) | An RSS or Atom feed of the same newsroom, if the organization publishes one. It may sit on a feed host the organization uses. Same standing as `newsroom_url`. Validator V-58 |
| `linkedin_url` **[v1.11]** | URL, nullable | Nice (column present on every row) | The organization's LinkedIn company page, `https://www.linkedin.com/company/<slug>/` form. A **navigation link**: the column itself is never an evidence row and never a monitoring source. **[v1.21.0]** A logged-out company page may be cited as evidence only through a §4.13 `linkedin_company` row (organization facts, with a replayed capture); without such a row a LinkedIn page alone remains tier C and its industry labels `platform_category` (§4.1). Owner battery B-LINKEDIN, 2026-11-04, reversed for the evidence route by the owner's 2026-11-24 21:26 ruling ("LinkedIn should not be barred."). Validator V-58 |
| `created_by` / `created_date` / `last_edited_by` | string/date | **MUST** | Researcher/agent ID for dedupe accountability |
| `certifications[]`, revenue band, key contacts, LinkedIn URL, logos, patent counts | — | Nice | Contacts are a separate, access-controlled table in v2 — do NOT store personal emails/phones in v1 org record |

**Note on the trio as a system [v1.6].** The three fields separate
three things the free-text notes previously blurred: how fresh our
operating evidence is (`last_activity_evidence_date` — a fact about
*our evidence*, not about the company), what an unresolved liveness
observation currently looks like (`liveness_signal` — a posture
awaiting a determination), and where finite monitoring attention goes
first (`monitor_watch` — an allocation, not a finding). A record may
carry any combination the observations support, subject to V-24's
contradiction bars. None of the three ever substitutes for §4.2's
status grammar: status still changes only on a dated, sourced verdict,
and `status_date`/`status_source` remain the closure record when a
determination lands.

**Tier-1 qualifier derivation [v1.6] (binding).** The qualifier marks
the organizations the majors-first doctrine routes verification effort
toward. Each value is derived from data the Atlas already holds, by
exactly one rule:

- **`public_parent`** — `stock_ticker` is non-empty (the org's own
  listing), OR the org holds a `registry_links` row with registry
  `SEC_CIK` (its own EDGAR filer identity) or `SEC_CIK_PARENT_FILER`
  (a subsidiary of a public filer). The value names the *lineage's*
  public status — the org is public or its parent filer is — and
  `tier1_qualifier_basis` distinguishes the three inputs
  (`stock_ticker=…` / `sec_cik=…` / `sec_cik_parent_filer=… (filer
  name)`). `entity_type=corporation_public` and
  `ownership_type=public_company` are cross-check signals only, never
  sufficient and never necessary: at v1.6 birth the first covers only
  5 of the 29 derived orgs and the second is populated on none, so
  either as a rule would silently drop verified majors. A
  `corporation_public` org the derivation misses is a derivation
  warning naming its settling fact (ticker/CIK evidence), not a
  hand-assertion opportunity.
- **`tri_reporter`** — the org holds a `registry_links` row with
  registry `TRI_TRIFID`. No other derivation exists: TRI reporting is
  a facility-, chemical-, and threshold-specific federal fact, and
  inferring it from NAICS, ring, or site notes would fabricate it
  (§4.8's no-speculative-minting doctrine applies unchanged). At v1.6
  birth `registry_links` carries **zero** `TRI_TRIFID` rows, so this
  value ships with a birth count of 0 and activates automatically as
  waves mint TRI links on exact facility matches.
- **`employees_250plus`** — `employee_band_ohio` ∈ {`250-499`,
  `500-999`, `1000-4999`, `5000+`}. The populated band column is the
  **Ohio** band, so the value asserts precisely **≥250 Ohio
  employees** — the footprint PIC can visit and report — and nothing
  about global headcount. A global reading would require a populated
  global band; organizations.csv carries no `employee_band_global`
  column in the data (the §4.4 draft field was never landed as a
  populated column), so no global derivation is taken.
- **`national_footprint`** — the org's held sites with
  `operating_status ≠ closed` span **≥3 distinct states**. The
  threshold is ≥3, not ≥2: in the post-pass-13 tree every multi-state
  org spans exactly {OH, PA} — an Ohio-plus-Pennsylvania footprint is
  regional, and calling it national would misstate 42 orgs. At ≥3 the
  value ships with a birth count of 0 and populates as EDGAR
  Exhibit-21 and majors site builds extend held site coverage beyond
  the OH/PA frame. A closed site is history, not footprint, and does
  not count toward the span (at birth the ≥2/≥3 counts are identical
  under all-sites and non-closed readings — the choice costs nothing
  today and keeps the semantics current-state).

**Scope.** The qualifier lives on organizations.csv only. Ecosystem
records do not carry it — the majors doctrine routes company
verification, and a university or association is not made a "major" by
this flag. Refresh is part of each integration pass: derivations
rerun over the post-pass tree, changed rows are listed in the pass
journal, and V-29 warns — never errors — on drift, because a
mid-pass tree legitimately disagrees with a not-yet-refreshed column.

---

### 4.5 Level B — Establishment / Site

One record per distinct physical location (plant, HQ office if separate from plant, R&D center, warehouse, lab). **This is the unit PIC visits, maps, and counts for Ohio footprint.** Most Ohio ~900-firm counts are establishment counts — keep Parent and Establishment counts explicitly separate in all reporting.

| Field | Type | v1? | Notes |
|---|---|---|---|
| `site_id` | string, `SITE-######` | **MUST** | |
| `org_id` | FK → Parent | **MUST** | Every site has exactly one Parent at a time; ownership changes create a new linkage with dates (see §5.5) |
| `site_name` | string | **MUST** | As signed/listed: "Avient — Avon Lake Plant". Default = `{Parent trade name} — {City}` |
| `site_type` | enum | **MUST** | `manufacturing_plant` \| `hq_only` \| `hq_and_plant` \| `rd_center` \| `lab_testing` \| `warehouse_distribution` \| `sales_office` \| `tool_shop` \| `recycling_facility` \| `training_center` \| `campus` \| `virtual_incubator` \| `office_other` \| `service_repair` — last two **[v1.7.6]**; a mixed-use address takes its dominant physical function |
| `address_street/city/state/zip` + `county` + `lat_lon` (optional in v1) | structured | **MUST** (lat/lon Nice) | Physical address, not PO Box if a physical address exists. County MUST be from address geocode/official source. **[v1.13.2] Owner ruling 2026-11-16:** a ZIP from a unique Census batch `Match, Exact` result may fill a blank `zip` as reference address normalization, with the retained Census response as provenance and no separate evidence row; an existing ZIP is never overwritten |
| `street_address` **[v1.1]** | string | **MUST** if known | The street component as its own column (in the CSV it is the single `street_address` column alongside `city`/`state`/`zip`). This is the address-first matching key the v1.0 layout lacked: street addresses previously lived only inside notes, which capped every address join. Backfilled ONLY from named sources already on the record (own-site address, filing, parcel record) — no unsourced bulk backfill. **[v1.20.0]** A blank street may also be filled from a map listing, under the two-source agreement rule in §4.13; the filled cell is shown with the label "from a map listing" (§4.24). County still settles from the physical address, never from the listing. |
| `latitude` / `longitude` **[v1.1]** | decimal | Nice | From the Census batch geocoder or the coordinates supplement; always paired with `geocode_precision`. |
| `geocode_precision` **[v1.1]** | enum | MUST if lat/lon present | `rooftop` \| `parcel` \| `address_interpolated` \| `zip_centroid` \| `city_centroid`. A centroid value never corrects a recorded county and is never presented as a rooftop location. |
| `county_source` **[v1.6]** | enum, nullable | Nice | How this site's `county` was settled: `parcel` \| `physical_address` \| `geocoder_centroid` \| `directory`. **Doctrine:** county settles from the physical address (AGENTS.md §4 — never from the mailing city). Parcel evidence **outranks** a geocoder centroid and a postal/directory city, in that order and without exception: a county auditor/GIS parcel record for the site's situs is the strongest county evidence the Atlas takes. A centroid **never** corrects a recorded county (the §4.5 `geocode_precision` rule, restated for this field: `county_source=geocoder_centroid` is honest only where `geocode_precision ∈ {zip_centroid, city_centroid}` — a centroid-*derived* county is a weak claim and is labeled as one, and a later parcel or address-exact source replaces it, never the reverse). `physical_address` = the county was read from the site's physical street address (address-exact geocode or the address as published for that site). `directory` = the county rests on a directory-class source's address and nothing stronger — a labeled weak claim, set only by per-record adjudication, never derived in bulk from a record's source list. **Blank is an honest unknown, not a defect:** most sites carry no per-fact county provenance in their current record text, and a blank `county_source` asserts nothing about the county's correctness |
| `site_group_id` **[v1.6]** | string, `GRP-######`, nullable | Nice | Campus grouping: sites sharing one physical campus — contiguous or single-address grounds under one **or multiple** operators — carry the same group ID. Minted **only** where an adjudication or primary evidence states that two or more held sites share the campus (the A3 co-location rulings are the model); never inferred from address similarity alone, and never from a shared mailing city. Group IDs are allocated at integration only. A group must contain **≥2 sites at application close** — a singleton group is a validator error (V-33), so a group whose second site is retired loses its ID at the same pass (the surviving site's field is cleared, the ID is never reused). Group members share `city` + `state`. Grouping asserts co-location only: it is not a merge, not an operator claim, and changes no §5.3 analysis — two sites at one address remain two sites, under the operator rule |
| `country` | string | **MUST** on `sites_INTL` rows; `US` on US-shard rows | **[v1.6.4]** The establishment's country, as stated by the record's sources (`CA`, `GB`, …; ISO 3166 alpha-2 form where the source supports it). Added with the `sites_INTL` ruling (Appendix C §2 as amended): placement for non-US establishments keys on this field. On US-shard rows the applying pass filled `US` mechanically — it restates the shard's own fact and carries no per-row evidence. `county` and `county_source` are US-county concepts and stay **empty** on INTL rows (a design's county-equivalent observation rides in `notes`, never in `county_source` — V-32's shape is preserved). |
| `last_activity_date` **[v1.19]** | date, nullable | Derived | The latest dated operating-activity witness for this site held by the Atlas. **Derived, never hand-edited:** written only by `scripts/derive_last_activity.py`, recomputed from the dated witness extracts at integration time. Precision is the witness's own: a day-precise source (an OSHA inspection date) contributes its actual date; a **year-precise source (an OSHA ITA 300A filing year) contributes the filing year's period end — Dec 31 of that year — and the date then means *activity witnessed during that calendar year*, never activity on that day.** Set only together with `last_activity_source`. **Empty asserts nothing:** it means no dated witness is in hand, never that the site is inactive; the field is not a status and never feeds `operating_status`. |
| `last_activity_source` **[v1.19]** | enum, nullable | Derived | Which witness class set `last_activity_date`: `osha_ita` \| `osha_inspection` \| `echo` \| `fmcsa_mcs150` (extensible only by dated revision, as further sources are wired into the derivation). Only tier-A (name + street) matches feed the derivation — a derived record field never rests on a name/city-only match. Where two sources cover a site the later date wins; on an exact date tie the day-precise source is named. |
| `ring_primary` (site-level) | enum 1–5 | **MUST** | May differ from Parent (Parker rule) |
| `naics_primary` + provenance | §2.1 | **MUST** | Site NAICS often differs from Parent NAICS — never copy Parent NAICS to site without a site source or `researcher_inferred` flag |
| `processes[]` / `materials[]` / `markets_served[]` | §3 | **MUST** (processes required for Ring 1/2/3 sites) | Site-level truth; this is the most valuable field set in the DB. **[v1.20.0]** Public display of each `processes[]` and `markets_served[]` value carries its basis from §4.24 |
| `processes_other_note` / `materials_other_note` **[v1.9.1]** | free text, nullable | Nice | Original source wording that cannot be mapped to §3.1/§3.2 without interpretation; semicolon-joined and deduplicated. Each column immediately follows its corresponding capability column in every site shard. Not a controlled capability claim; never upgraded without a source. Owner battery B-VOC, 2026-11-03. |
| `employee_band_site` | enum §4.4 | **MUST** if any source gives it; else `unknown` | Never allocate Parent headcount pro-rata to sites |
| `operating_status` + dates | §4.2 vocab per site | **MUST** | A Parent can be `active` while a site is `idled`/`closed` |
| `website_site_page` | URL | Nice | Plant page / location page if distinct |
| `sources[]` / `verification_tier` / `last_verified` | §4.1 | **MUST** | Same rules as Parent |
| Square footage, line/press counts, press tonnage range, cleanroom class detail, shift count, rail/truck access | — | Nice | High value for PIC site-selector / expansion work; collect opportunistically in v1, systematically in v2 |
| `site_notes` | free text | Nice | Idling, expansion, fire, sale — each note dated + sourced inline |

### 4.6 Level C — Ecosystem Entity

Use for Ring 5 only. Ecosystem entities get a Parent-shaped record PLUS this extension; they do NOT get Establishment records unless they have multiple distinct campuses/centers in scope (then each center is a site with `site_type=campus/training_center`).

| Field | Type | v1? | Notes |
|---|---|---|---|
| All Parent MUST fields (org_id, legal_name, entity_type=`nonprofit/academic/government`, ring=5, HQ address+county, website, description, sources, tier, last_verified, status, pic_relevance) | — | **MUST** | Same backbone — one dedupe system for all entities |
| `ecosystem_subtype` | enum §1 Ring 5 | **MUST** | |
| `polymer_program_name` + `polymer_program_url` | string/URL | **MUST** if claimed | The named program is the inclusion evidence; "has a chemistry department" is not a program name. Since v1.3 the field is live in the data: validator rule V-13 fails an institution-grain row claiming `polymer_program=true` with no URL, and fails a URL on a row claiming false (no orphan evidence). Once the institution has program rows in `data/programs.csv` (§4.11), this field and `polymer_program_name` are the generated rollup defined there — the URL of the institution's lead program row. |
| `polymer_program` | boolean | **MUST** | False allowed only for NE Ohio generalists (see §1) |
| `generalist` | boolean | **MUST** | True for county EDOs, general workforce boards, Ohio MEP, etc. |
| `services_offered[]` | controlled: `degrees` \| `certificates` \| `apprenticeship` \| `incumbent_worker_training` \| `rd_facilities_access` \| `testing_access` \| `funding_grants` \| `funding_capital` \| `site_selection` \| `convening_events` \| `k12_outreach` \| `technical_assistance` | **MUST** (≥1) | |
| `geography_served` | enum + counties[] | **MUST** | `site_local` \| `county` \| `ne_ohio` \| `ohio` \| `national` \| `international` |
| `member_or_open_to` | string | Nice |

> **Subtype waiver (owner ruling 2026-10-30; integration pass 15):** a merged-status tombstone row in `ecosystem.csv` that names a `programs.csv` successor record is exempt from the `ecosystem_subtype` MUST above. The tombstone exists so a published org_id keeps resolving (AGENTS.md §3: never delete; ids are never reused); its live substance sits on the successor program row, and forcing a subtype value onto it would fabricate a classification the record no longer carries. The exemption is documented here and in `scripts/validate.py` at V-8; it applies to merged tombstones only — every live ecosystem record still carries a subtype. E.g., association membership criteria, lab access model |
| `parent_institution_org_id` | FK, nullable | Nice→MUST if center-within-university | E.g., a polymer center inside a university: center may be its own Ecosystem record linked to the university Parent — see §5.2 |
| `ipeds_unitid` | string (6 digits) | university_college rows | The institution's UNITID in the IPEDS Institutional Characteristics directory (NCES). An identity join key only: it asserts *which institution this record is*, never that a program exists — program claims are decided by the named-program test on the institution's own pages (§4.11), and third-party/IPEDS program attributions are leads, not evidence (Lakeland rule, Phase B 2026-10-29). |
| `ror_id` | string (canonical URI `https://ror.org/…`) | university_college rows | The institution's Research Organization Registry record. Same doctrine as `ipeds_unitid`: identity evidence, never activity or program evidence. Validator V-14 confines both fields to `university_college` rows and enforces their uniqueness across the file — the same campus cannot be entered twice under two names. **[v1.7.3] (owner ruling 2026-10-31, question U1):** a `university_college` sub-unit row (a center, TTO, or similar child whose `parent_institution_org_id` names a held university) carries the **parent institution's** `ipeds_unitid` by reference; for `ipeds_unitid`, uniqueness binds the institution-grain holder — V-14 as amended admits a repeated UNITID only where every additional carrier names that holder as its `parent_institution_org_id`. `ror_id` uniqueness is unchanged. |


**[v1.2] Record grains (proposal S2, as drafted by Phase A).** Ecosystem records carry a
grain discriminator, `record_grain`: `institution` | `program` | `office`. All existing
ecosystem rows backfill to `record_grain=institution` at application. (Naming reading,
flagged in the implementation plan: proposal S2 wrote `entity_grain`; the landed Phase A
draft — the more specific, later text — uses `record_grain`, and `record_grain` governs.)

> **[v1.3]** Program-grain records move to their own table, `data/programs.csv`
> (§4.11). `record_grain` on ecosystem narrows to `institution` | `office`;
> a program-grain row in ecosystem.csv is a validator error (V-8 as amended).
> Office grain is unchanged. The program-only grain columns retired from
> ecosystem.csv at the migration are listed in §4.11; their values live in
> the programs table.

**Program records** (`record_grain=program`) — a named degree, center, certificate, or
apprenticeship; the program, not the university, is the unit an introduction targets:

| Field | Type | v1.2? | Notes |
|---|---|---|---|
| `program_name` | string | **MUST** | As the institution styles it; the named program is the Ring 5 inclusion evidence |
| `parent_institution_org_id` | FK → institution record (organizations ∪ ecosystem) | **MUST** | §4.6's `parent_institution_org_id`, promoted to MUST at this grain |
| `program_type` | enum | **MUST** | `degree` \| `certificate` \| `apprenticeship` \| `center` \| `training` — exactly one; a center that also grants degrees is `center`, with the degrees in `credential_types[]` |
| `credential_types[]` | enum[] | MUST **only for** `degree`/`certificate`/`apprenticeship` types | `phd` · `ms` · `bs` · `aas_associate` · `certificate` · `registered_apprenticeship` · `incumbent_worker_training` · `noncredit_workforce` · `minor` **[v1.7.3]**. **Calibration fix (Phase A, 2026-10-29): as an unconditional MUST this field failed every center in the sample (0/7 grant credentials); it is therefore conditioned on program type, and `center`/`training` records carry it empty by design.** |
| `program_url` | URL | **MUST** | The program's own public page (Tier A primary source) |
| `specialty_processes[]` / `specialty_materials[]` | §3.1 / §3.2 vocab | as evidenced | Never inferred beyond the program's own page. Characterization facilities fill neither — they tag `research_areas[characterization_methods]` (§3.5) |
| `research_areas[]` | §3.5 supplement | research programs only | §3 terms first wherever they honestly fit |
| `engagement_modes[]` | enum[] | **MUST** (≥1) | Extends §4.6 `services_offered[]`: `research_collaboration` · `student_projects_capstone` · `internships_coops` · `testing_characterization_access` · `lab_facility_access` · `licensing_tech_transfer` · `training_seats_open_enrollment` · `customized_employer_training`. **Grain rule (Phase A calibration): degree pages publish student-facing modes only; center pages publish employer-facing modes. A degree record carrying only student-facing modes is complete, not thin — the skew is a fact about the source.** |
| `apprenticeship_registered` | boolean | training/apprenticeship types | From the public DOL/state apprenticeship registry only |
| `employer_custom_training` | boolean | training types | Institution states it will run a cohort for one employer |
| `admissions_status` | enum | training/program types | `admitting` \| `not_admitting` \| `unknown` — Phase A calibration rider: a link's liveness ≠ a program's liveness; training records require an admissions-status check at verification |
| `facilities_note` | free text, sourced | Nice | Publicly stated labs/equipment |
| `scale_band` | enum (band precedent) | Nice | Only where the institution itself publishes it; banded, never a precise headcount. Conversion (owner ruling 2026-11-12 S3): a published program enrollment converts small <30, medium 30–120, large >120 students; a qualitative size self-characterization converts directly; dollars, faculty counts, credit hours, ratios, and alumni counts never convert. **[v1.17] Completions conversion (owner ruling 2026-11-20):** where no enrollment figure is published, the band may instead be derived from published completions — the count of awards conferred in a stated year, taken from the §4.23 IPEDS layer (keyed on the institution's UNITID × the program's CIP) or from an institution-published completions / degrees-conferred figure — on the same thresholds (small <30, medium 30–120, large >120 completions in the year). The basis is required in-row: an evidence row for the program states it in `claim_detail` — source, year, and count (the `code` row where the figure is IPEDS-keyed on the program's CIP, otherwise a `scope` row; where the program row's own `latest_completions` / `completions_year` fields (§4.11) carry the figure, the `claim_detail` cites them). Enrollment remains the preferred basis; a completions-derived band measures a flow, not a stock, and is named as completions-based wherever the band is reported. Dollars, faculty counts, credit hours, ratios, and alumni counts still never convert |
| `public_door_url` | URL | **MUST** | The program's public contact/admissions/partnership **page** — never a person's email (§6) |

**Office records** (`record_grain=office`) — a university's tech-transfer / licensing
office, under its institution record:

| Field | Type | v1.2? | Notes |
|---|---|---|---|
| `office_name` | string | **MUST** | As the university styles it |
| `parent_institution_org_id` | FK | **MUST** | Grain rules from Phase A calibration: an independent R&D institute that licenses its own IP (Battelle class) is office-grain under itself as parent; a cross-institution portal (DOE Lab Partnering Service class) is a national-channel office; hospital/system offices that present as sections or venture arms pass if they *function as the licensing door on an own page* — a standalone site is not required |
| `tto_url` | URL | **MUST** | The office's own public page — the door |
| `industry_partnership_modes[]` | enum[] | **MUST** (≥1) | `licensing` · `sponsored_research` · `startup_formation` · `materials_transfer` · `facility_access`, from the office's own published offer |
| `technology_areas[]` | §3.1/§3.2 vocab where they map; sourced free text otherwise | as evidenced | The office's stated portfolio themes |
| `public_door_url` | URL | **MUST** | Generic industry-contact page. **Office phone numbers are never carried** — §6 permits public switchboards only where a schema field exists; no such field exists at this grain |

Program and office records keep the §4.6 backbone (Parent MUST fields, `sources[]`,
`verification_tier`, `last_verified`, `status`, `pic_relevance`). Tier grammar at these
grains: the institution's own program/office page = A-equivalent; state registry /
accreditor / association directory = B; lone aggregator = C.

### 4.7 v1 Must-Have Summary (the "no record ships without these" gate)

A v1 record is **complete** only if it has: legal name, trade names (or explicit empty), entity type, ring_primary (+ Ring 4 test if Ring 4, + subtype if Ring 3/5), HQ/site address with **county**, NAICS primary **with provenance block**, at least one of processes/materials, 1-line description, website or `none_found`, status, ≥1 source, verification tier, last_verified, PIC relevance + stage, and creator ID. Everything else is enrichment. An incomplete candidate lives in a staging queue with `verification_tier=U` — it is not counted in headline totals.

---

### 4.8 External registry-ID link table **[v1.1]** (`data/registry_links.csv`)

Registry identity is recorded **once**, in its own table, instead of being re-derived
every wave. One row per (organization, registry, identifier); multi-value by design —
an org may hold several LEIs and they are never collapsed to one.

| Field | Type | Notes |
|---|---|---|
| `org_id` | FK → organizations ∪ ecosystem | **MUST** |
| `registry` | enum | `LEI` \| `OHIO_SOS_CHARTER` \| `WIKIDATA` \| `SEC_CIK` \| `SEC_CIK_PARENT_FILER` \| `FRS` \| `TRI_TRIFID` \| `FDA_FEI` \| `EIN_NONPROFIT` \| `UEI` **[v1.4]** \| `EIN` **[v1.7.7]** \| `IPEDS_UNITID` **[v1.8.1]** \| `RCRA_EPA_ID` \| `NPDES_PERMIT_ID` \| `STATE_ENTITY_ID` \| `USDOT` **[v1.19]** (extensible only by dated revision). `IPEDS_UNITID` is the identity join key for institutions whose record lives in the organizations table (where §4.6's `ipeds_unitid` column does not reach); like V-14's column it asserts identity only, never program existence. |
| `registry_id` | string | Verbatim as the registry carries it (charter numbers verbatim incl. leading zeros; CIKs zero-padded to 10) |
| `match_basis` | string | How the match was established, e.g. `gleif_exact_confident`, `wikidata_confident_match`, `edgar_ex21_subsidiary_of_filer:<filer name>` — a guarded no-hit is never recorded as a negative fact |
| `as_of` | date | The date the registry record was retrieved/verified |
**UEI [v1.4].** `UEI` is the SAM.gov **Unique Entity ID** — the
identifier SAM.gov assigns to an entity registered to do business with the
U.S. federal government, and the recipient key on USAspending award
records. `registry_id` carries the UEI verbatim as SAM.gov or
USAspending carries it (§4.8's verbatim rule; no normalization, no
case-folding). A UEI row is minted **only on an exact UEI match**: the
UEI itself — taken from a SAM.gov Entity Management record or a
USAspending recipient record — is the match, recorded in `match_basis`
in the established style (e.g. `sam_exact_uei`,
`usaspending_exact_uei`), with `as_of` = the retrieval date. A name
resemblance, however strong, never mints a UEI row; name matching is how
a candidate is *found*, the shared UEI is how it is *linked* — the same
guarded-no-hit doctrine as the rest of this table applies, and an org
with no UEI row asserts nothing (most Atlas organizations are not
federal contractors or grantees and will never hold one). **Dedupe
purpose:** UEI is the exact join key for USAspending recipient records
(and for UEI-bearing federal award files such as the SBIR award files),
so federal-award discovery and corroboration can key-match instead of
name-matching — the FRS/TRI/FDA mechanics of this table, applied to the
federal-awards source class.

**EIN and UEI minting [v1.18] (owner ruling 2026-11-21).** Organization registry identity lives in this table and nowhere else: `EIN` (v1.7.7, R11) and `UEI` (v1.4) are the org-grain counterparts of §4.21's person identifiers, and no second org-identifier table is created — splitting registry identity across two tables would break this section's recorded-once doctrine. An `EIN` row mints **only from a government filing** — a Form 5500 / 5500-SF sponsor record (bulk EFAST2), a Form 990 filing (`EIN_NONPROFIT`, minted from ProPublica, is grandfathered), or an OSHA ITA Form 300A establishment record — and only on the R11 basis: the filing matched by sponsor/establishment name **and** by street to a site of the org. A `UEI` row mints only on the exact-UEI basis above (a SAM.gov Entity Management record or a USAspending recipient record). **Exactly-one rule:** where a name match yields more than one candidate EIN, where two organizations pass the street leg for the same EIN, or where a candidate EIN is already linked to a different organization, no row is minted; the case is recorded as an exception in the minting lane's audit, never resolved by picking one. The EIN comes verbatim from the filing and is stored as the 9-digit string, leading zeros preserved (the hyphenated display form is not stored). An EIN attaches to the legal entity — the organization — and never to a site: `site_id` stays empty on `EIN` / `UEI` rows (R10 confines `site_id` to the facility-grain registries). One EIN identifies one legal entity: the same EIN value on two organization records is a dedupe alarm (the records are presumptively the same legal entity, or a parent/subsidiary grain error), enforced by validator V-6 and resolved as a record adjudication, never as a second link row. An org with no EIN row asserts nothing: most Atlas organizations file no federal form that publishes one.

**FRS and the facility-grain EPA identifiers [v1.19] (owner ruling 2026-11-22, battery S-1/S-3).** `FRS` is the EPA Facility Registry Service identifier — the federal facility spine that RCRAInfo, ICIS-Air, ICIS-NPDES, TRI, and GHGRP records all carry. An `FRS` row mints from the ECHO / FRS program files on an **exact facility match**: the program file's facility matched by name **and** street to a site of the org, or a program-ID crosswalk where the program file itself supplies the FRS link (the TRI mechanics already practiced in this table). FRS is facility-grain (R10): the row carries `site_id` when the matched facility is a held site of the org; an org-grain row (empty `site_id`) is recorded only where the facility is the org's own and is not separately held, with the facility named in `match_basis`. `RCRA_EPA_ID` (the 12-character RCRA handler ID) and `NPDES_PERMIT_ID` (the permit number as the issuing file carries it) are likewise facility-grain: they mint from the ECHO program files (RCRAInfo, ICIS-NPDES) or a state permit file on the same exact-facility basis, and always with `site_id` — they are minted only against a held site. No speculative minting: a program row that matches no held site is a discovery lead, not a link row.

**LEI and SEC CIK minting [v1.19] (owner ruling 2026-11-22, battery S-4).** `LEI` mints only from GLEIF on an exact match — the entity's legal name and registered address as GLEIF carries them (`gleif_exact_confident` is the established basis); `SEC_CIK` mints only from SEC EDGAR on an exact filer match, the CIK stored zero-padded to 10 digits. Both are org-grain identity keys: each asserts that the org is the registered / filing entity, and nothing about any site.

**State entity IDs and USDOT — identity only [v1.19] (owner ruling 2026-11-22, battery S-5).** `STATE_ENTITY_ID` is a state-issued entity / charter number (a Florida Division of Corporations document number, a Texas franchise-tax taxpayer number, a New York DOS ID, …); the state and the number's kind are named in `match_basis` (e.g. `fl_sunbiz_document_no_exact`). Ohio keeps its historical value `OHIO_SOS_CHARTER`; `STATE_ENTITY_ID` covers the other states. `USDOT` is the FMCSA carrier number, minted from the FMCSA Company Census on an exact carrier-record match. Both are **identity only, never location evidence**: a state filing's address may be a registered agent's, and the FMCSA census address is the carrier's *filed* address (the MCS-150 address), which is not necessarily a plant or HQ — so neither a `STATE_ENTITY_ID` row nor a `USDOT` row may ever serve as the support for an `address` claim (§4.13), and neither carries `site_id`. An address is witnessed by an address source, or not at all.

Seed population: the adjudicated GLEIF / Wikidata / EDGAR crosswalk (141 of its 142
seed orgs carry into the table at application; the one holdout is named in the
implementation package's match audit). Non-hits are provenance only — the table never
records "unregistered" or "no parent". EIN appears via ProPublica for nonprofits
(`EIN_NONPROFIT`); EIN yield from GLEIF/Wikidata/EDGAR was zero. Bulk EIN minting
from the Form 5500 sponsor index and OSHA ITA was adopted at v1.18 (above); before
that, R11 rows were minted per-record from individual filings. FRS / TRI / FDA registries join by the same mechanics when a wave produces
org-keyed matches — no rows are minted speculatively.

### 4.9 People records **[v1.2]** (`data/people.csv`) — professors; federal-lab research staff **[v1.7.3]**

Structure adopted at this revision; **records are built only in their own scoped
professor passes** — adopting this section creates no records.

**Scope extension [v1.7.3] (owner ruling 2026-10-31, R1).** Research
staff at federal laboratories with real polymer programs are in scope
for this table alongside professors, under the identical public-facts
discipline: every field an independently public professional fact,
cited to the institution's own public pages. The verification standard
adapts at lab grain — the person's own institution is the laboratory,
and its public staff directory or program pages must style the person
as research staff with polymer research stated. The affiliation
recorded is the laboratory; a joint university appointment is recorded
and verified at the primary home institution. The `role` controlled
vocabulary below was the professor vocabulary at v1.7.3; the
lab-staff values arrived with the first lab-staff records
(**[v1.7.4]**, integration pass 35), and the lab's own words ride
in `role_as_published` in all cases. This
extension creates no records by itself.

**Faculty-rank line [v1.7.5] (owner ruling 2026-10-31).** At
university grain, faculty styling for this table (Gate A)
includes the research-professor ranks — assistant, associate,
and full research professor — recorded as `research_professor`
(the Zhao precedent, WSU). Staff-scientist and
research-associate stylings at a university do **not** satisfy
the gate: the hard constraint below (researchers, staff
scientists, and postdocs at universities are not recorded)
stands, now rank-explicit. Lecturer ranks — lecturer, senior
lecturer, principal lecturer — are instructional faculty and
count toward a program's leg-(c) faculty count under §1's
adjudication rule. Emeritus stylings remain outside the gate
in every rank.

| Field | Type | Notes |
|---|---|---|
| `person_id` | string, immutable, `PERSON-######` | Never reused |
| `full_name` | string | As published on the institution's page |
| `institution_org_id` | FK → organizations ∪ ecosystem | **MUST** |
| `program_org_id` | FK → `data/programs.csv` (§4.11), nullable. (At v1.2 this pointed at program-grain ecosystem records; programs moved to their own table at v1.3 and the reference follows them. Validator V-11 as amended.) | Where the public page ties the person to a held program |
| `role` | controlled | The institution's own styling, recorded verbatim in `role_as_published`; the controlled value is one of: `professor` \| `associate_professor` \| `assistant_professor` \| `research_professor` \| `center_director_professor` \| `senior_lecturer` **[v1.8.2]** (directors/program leads qualify **only** if they also hold a publicly stated professor title); for federal-laboratory research-staff records under the [v1.7.3] scope extension **[v1.7.4]**: `research_scientist` \| `staff_scientist` \| `research_engineer` \| `senior_scientist` \| `distinguished_scientist` \| `group_leader` \| `senior_research_engineer` \| `associate_scientist` \| `division_director` \| `assistant_scientist` \| `named_chair` — the lab roster wave's harvested stylings, with its documented folds (generic "Research Staff" / "researcher" → `research_scientist`; "Section Head" → `group_leader`; endowed laboratory chairs, e.g. the ORNL/UT Governor's Chair → `named_chair`). "Deputy Group Leader" is **not** folded to `group_leader` **[v1.11.1]**: a deputy keeps the person's recognized rank (e.g. `research_scientist`) with the exact title in `role_as_published`. No postdoc value exists: solely-postdoctoral stylings are out of scope at lab grain exactly as at university grain |
| `role_as_published` | string | The institution's exact words — never normalized or inferred |
| `research_specialties[]` | §3.1/§3.2 vocab first, §3.5 supplement where needed | As publicly stated on the cited page |
| `public_profile_url` | URL | Their own faculty/lab page |
| `lab_url` | URL, nullable | The person's research-group / lab website, where one is published on an institutional domain **[v1.13, owner ruling 2026-11-12 S6]** — captured because lab sites carry the group-level research detail (themes, facilities, openings) that directory pages omit |
| `sources[]` | public citations only | **MUST**, ≥1 per record, every field traceable to a public university/program/lab page |
| `verification_tier` / `last_verified` | §4.1 | Shortest refresh leash in the layer; a vanished/changed profile downgrades the record to U |
| `status` **[v1.15]** | `active` \| `deceased`, nullable | **Blank means not recorded, never "active".** Set only from dated evidence (AGENTS.md §3). Added last in the CSV; every row at v1.15 is blank |
| `status_date` **[v1.15]** | ISO date, nullable | The date of the status event as the source states it (for `deceased`, the date of death), full ISO date, never a year or month alone; same meaning as `status_date` on organizations and events. Blank exactly when `status` is blank |

**People status [v1.15] (owner ruling 2026-11-18b item 6; validator V-64).** `status` and `status_date` are both blank,
or `status` is `active` or `deceased` and `status_date` is a valid ISO date. `deceased` also requires at least one
`evidence_people` row for the person, whose `claim_type` is `liveness`, whose `tier_effect` is a `supports_*` value (never `contradicts`), whose `claim_detail` starts `status=deceased`, and whose
`observed_date` is **on or after** `status_date` (a death is observed after it happens); an appointment or other row never
satisfies it. The row names the public source (a university or department notice, or an obituary from a
named outlet). `active` with a date needs no evidence-date check. A source that prints no full date (only a month or year),
or a search-result summary that was never fetched, cannot set the row: it stays blank. No existing row is populated by v1.15.

**Evidence and identifiers [v1.10] (owner ruling 2026-11-04).** From
v1.10 people records are a §4.13 evidence class: a lane that creates
or changes a people record writes evidence rows (to
`data/evidence_people.csv`) under the §4.13 lane-brief contract, and
V-25 restates a person's tier on the claims its rows evidence. The
`sources[]` citations every existing record already carries are
grandfathered exactly as the other tables' legacy strings were at
v1.6 — not backfilled, not re-expressed as rows. A person's registry
identifiers (ORCID) are recorded in the §4.21 link table, never as a
column here: this table's field set is pinned, and identity links
carry their own match provenance.

**Hard constraints (validator-enforced):** no email, phone, or address field exists in
this class; the PIC CRM is **not an admissible source** — no field, name, or record's
existence may derive from CRM data, and there is no CRM export/extract/cross-check step
for people anywhere in the pipeline; researchers, staff scientists, and postdocs at
universities are not recorded — federal-laboratory research staff stand only under
the [v1.7.3] scope extension above; removal on request is honored at the next pass.

### 4.10 PIC membership **[v1.2]**

Membership is published **only** where it is already public (AGENTS.md §5.x as amended):

- On organizations and ecosystem records: `pic_member` (boolean), `member_since`
  (year, nullable), `membership_source_url`. `membership_source_url` is **required
  when `pic_member` is true and admissible only as a public PIC website member-list
  URL** — the validator rejects any other source class for this field. `member_since`
  is populated **only where the public source states it**; a join year known only from
  the CRM stays blank. CRM-derived values are inadmissible by construction.
- The spanning record lives in **`data/members.csv`**, the member table: one row per
  website-listed member, spanning organizations ∪ ecosystem ∪ member-only rows
  (members with no Atlas record — ecosystem-class, government, service-class, and
  unresolved-display-name members — exist as member-only rows and never enter the
  company census by virtue of membership). Columns: `member_row_id` (`MBR-######`),
  `display_name` (as displayed), `member_tier` (as displayed, e.g. `Investing
  Partners` / `Cornerstone Partners`), `record_class`
  (`organization` | `ecosystem` | `member_only`), `org_id` (FK, nullable — null iff
  `record_class=member_only`), `member_since`, `membership_source_url`,
  `snapshot_date`, `notes`.
- The website list is the source of record, refreshed by snapshot → diff →
  assert-first packets (monthly + event-driven; full reconciliation, not sampling).
  A roster listing proves membership, never current operation — member records follow
  the same verification standard as every record. Member elevation (badge,
  members-first sort, members-only filter) is a **presentation rule** in generated
  outputs (§4.10's SQLite view), never a data privilege.

### 4.11 Program records **[v1.3]** (`data/programs.csv`)

One row per named program at an institution — the unit an introduction
actually targets. Programs were ecosystem `record_grain=program` rows at
v1.2; since v1.3 they live in this table. Offices remain ecosystem
office-grain rows (§4.6); institutions remain ecosystem institution rows
(or organization records), and this table keys to them.

| Field | Type | v1.3? | Notes |
|---|---|---|---|
| `program_id` | string, immutable, `PROG-######` | **MUST** | Never reused; allocated at integration only |
| `institution_org_id` | FK → organizations ∪ ecosystem | **MUST** | The institution the program belongs to |
| `program_name` | string | **MUST** | As the institution styles it; the named program is the Ring 5 inclusion evidence |
| `program_type` | enum | **MUST** | `degree` \| `certificate` \| `apprenticeship` \| `center` \| `training` \| `lab_facility` \| `course` — exactly one; a center that also grants degrees is `center`, with the degrees in `credential_types[]` |
| `credential_types[]` | enum[] | MUST only for `degree`/`certificate`/`apprenticeship` types | `phd` · `ms` · `bs` · `aas_associate` · `certificate` · `registered_apprenticeship` · `incumbent_worker_training` · `noncredit_workforce` · `minor` **[v1.7.3]** (the v1.2 conditioning carries over: centers grant no credentials and carry it empty by design) |
| `level[]` | enum[] | **MUST** | `certificate` \| `associate` \| `bachelor` \| `master` \| `doctorate` \| `none`. Derived from `credential_types[]` by the fixed map (phd→doctorate, ms→master, bs→bachelor, aas_associate→associate, certificate→certificate; apprenticeship/training credentials map to none; `minor` **[v1.7.3]** maps to none of its own — it derives no level and rides the level of its host program's degree credentials); validator V-15 enforces the derivation, so the two fields cannot drift |
| `cip_code` | string `NN.NNNN` (CIP-2020) | nullable | **Data, never evidence** — see the inclusion rule below. Carries `cip_source_type` (`institution_published` \| `ipeds_listing` \| `researcher_inferred`), the §2.1 provenance grammar applied to CIP; the pair is recorded together or not at all |
| `unit_department` | string | Nice | The administering school/department/unit, as published |
| `description_1line` | string | **MUST** | Backbone parity with ecosystem records |
| `url` | URL | **MUST** | The program's own public page (Tier A primary source) |
| `public_door_url` | URL | **MUST** | The program's public contact/admissions/partnership page — never a person's email (§6) |
| `first_year_awarded` / `last_year_awarded` / `latest_completions` / `completions_year` | year / year / integer / year | degree rows only, nullable | IPEDS Completions data, populated only by a completions pull keyed on the institution's `ipeds_unitid` (§4.6) × `cip_code`, and cited to that pull in `sources[]`. Never estimated; `latest_completions` requires `completions_year` |
| `specialty_processes[]` / `specialty_materials[]` | §3.1 / §3.2 vocab | as evidenced | Never inferred beyond the program's own page. Characterization facilities fill neither — they tag `research_areas[characterization_methods]` (§3.5) |
| `research_areas[]` | §3.5 supplement | research programs only | §3 terms first wherever they honestly fit |
| `engagement_modes[]` | enum[] | **MUST** (≥1) | The §4.6 program-grain set. Grain rule (Phase A): degree pages publish student-facing modes only; center pages publish employer-facing modes — a degree record carrying only student-facing modes is complete, not thin |
| `apprenticeship_registered` | boolean | training/apprenticeship types | From the public DOL/state apprenticeship registry only |
| `employer_custom_training` | boolean | training types | Institution states it will run a cohort for one employer |
| `admissions_status` | enum | program types | `admitting` \| `not_admitting` \| `unknown` — a link's liveness ≠ a program's liveness; training/program records require an admissions-status check at verification |
| `facilities_note` | free text, sourced | Nice | Publicly stated labs/equipment |
| `scale_band` | enum (band precedent) | Nice | Only where the institution itself publishes it; banded, never a precise headcount. Conversion per the §4.6 note (owner ruling 2026-11-12 S3; completions conversion added **[v1.17]**, owner ruling 2026-11-20 — the basis is stated in the program's evidence-row `claim_detail`) |
| `geography_served` | §4.6 vocab | **MUST** | Workforce programs are place-bound; research programs are not |
| `city` / `state` / `county` | string | **MUST** | The campus locality as published; Ohio rows follow the physical-address county rule. Defaults to the institution's values; multi-campus systems carry per-campus values |
| backbone (`status`, `sources[]`, `verification_tier`, `last_verified`, `pic_relevance`, `created_by`, `notes`) | §4.2/§4.6 | **MUST** | Tier grammar at this grain: the institution's own program page = A-equivalent; state registry / accreditor / association directory = B; lone aggregator = C |

**Inclusion rule (the named-program test, restated for this grain).** A
program row is created only when, on the institution's own public pages or
official catalog: (a) a program, center, institute, or credential is named
and is polymer, plastics, rubber, composites, or coatings **by name**; or
(b) a degree or certificate's own published description names a **polymer
track, concentration, or research area**; or (c) a **facility or service
states polymer** materials, processes, or characterization services as its
offer (`program_type=lab_facility`). A CIP code never satisfies (a)–(c): an
IPEDS or third-party program attribution is a discovery lead, and a program
so attributed that the institution's own catalog does not carry is not a
program (Lakeland rule, Phase B 2026-10-29). A single named course is
recordable (`program_type=course`) but does not by itself make its
institution pass §4.6's named-program test. `admissions_status` is a
verification field, never an inclusion criterion. Borderline calls are
logged in the inclusion log (Appendix A) with the prong cited; institution-
level seam cases (a polymer track inside a general degree) stay flagged as
seams until the owner rules — a program row never settles a seam by landing.

**Non-degree training [v1.15.1] (owner ruling 2026-11-18).** The owner was asked whether a polymer-process training
program qualifies when its name has no polymer word. The option chosen was "Yes, if the page states plastics processing",
described as extending prong (b) "to non-degree training whose own description says plastics or polymer processing".
So a `training` row meets prong (b) when the program's own description says it teaches the processing of plastics or
polymers. The test is the meaning, not a literal phrase. Examples: "the manipulation of key processing variables from
the plastic's point of view"; "focusing on what the plastic experiences in the cavity" (in process-development course
highlights); "test your knowledge of plastics processing". The statement must sit in the program's own description.
Site-wide navigation does not count, and neither does a process word with no plastics or polymer word, such as
"injection molding" alone. Degree, certificate, center and course rows are unchanged.

**The rollup.** An institution's ecosystem `polymer_program_name` is a
generated rollup of its program rows in this table: the non-tombstoned
rows' `program_name` values, ordered by program_type precedence (degree,
center, certificate, apprenticeship, training, lab_facility, course) then
name, joined with `"; "`. Its `polymer_program_url` (§4.6) is the `url` of
the first row in that order. The rollup binds only when at least one program
row exists; an institution claiming a program with no rows yet keeps its
existing text and is reported by the validator (V-16) as an un-decomposed
claim — a visible pending state, not an error.

**Migration note.** The v1.2 program-grain columns on ecosystem.csv
(`program_name`, `program_type`, `credential_types`, `program_url`,
`specialty_processes`, `specialty_materials`, `research_areas`,
`engagement_modes`, `apprenticeship_registered`, `employer_custom_training`,
`admissions_status`, `facilities_note`, `scale_band`) are retired at this
revision; program values live in this table. `parent_institution_org_id`,
`public_door_url`, and the office-grain columns remain on ecosystem.csv.

### 4.12 Event records **[v1.5]** (`data/events.csv`, `data/event_participation.csv`)

Two tables, one idea: the industry's recurring convenings are an evidence
layer over the organizations the Atlas already holds. Events own **no
ring and no NAICS** — §§1–2 decide what is in scope, and an event row
never makes an organization in-scope. What the layer records is (a) the
qualifying event *series* themselves, and (b) dated, harvested proof
that a held organization exhibited, sponsored, spoke, organized, hosted,
or attended at a specific edition. Series facts live in `events.csv`;
harvested edition facts live in `event_participation.csv`.
**[v1.12]** The `pic_events_slug` crosswalk joins the PIC conferences list,
which holds edition facts (dates, place); the Atlas holds participation.

#### 4.12.1 Series records (`data/events.csv`) — one row per series, never per edition

| Field | Type | v1.5? | Notes |
|---|---|---|---|
| `event_id` | string, immutable, `EVT-######` | **MUST** | Never reused; allocated at integration only, next-free at application (first allocation `EVT-000001`). A discontinued or merged series keeps its row, tombstoned by `status` per §5.5 — series rows are never deleted |
| `name` | string | **MUST** | The series' current official name as the organizer styles it, **without** edition year or city ("NPE: The Plastics Show", not "NPE2027"; "ANTEC", not "ANTEC 2026 Pittsburgh"). Edition tokens live in `event_participation.edition_year` / `edition_name` |
| `trade_names[]` | string[] | as applicable | Former names and absorbed predecessor series, per the §5.4 rebrand grammar: a renamed-but-continuing series keeps its `event_id` and records the former name here; a series formed by merger records each predecessor here (Global Polymer Summit records the International Elastomer Conference and the International Tire Exposition and Conference) |
| `organizer_org_id` | FK → organizations ∪ ecosystem | nullable | The organizer, when the Atlas holds it (association, chamber, university, publisher). Nullable **by design**: most commercial organizers are out-of-scope companies the Atlas does not hold, and v1.5 creates no organization records as a side effect. An organizer record is created only through the normal §4.7 gate, as its own motion |
| `organizer_name` | string | **MUST** iff `organizer_org_id` empty | The organizer as it styles itself. When the FK is later resolved, `organizer_name` is retained as the as-published styling. Validator V-17 errors when both are empty |
| `event_format` | enum | **MUST** | `expo` \| `conference` \| `technical_conference` \| `summit` \| `meeting_series` — distinguishes floor shows (exhibitor rosters harvestable) from program events (speaker/sponsor lists harvestable) from recurring technical meetings (rosters rarely published; participation rows will be sparse by nature, not by neglect) |
| `cadence` | enum | **MUST** | `annual` \| `biennial` \| `triennial` \| `irregular` — the series' stated rhythm, from the organizer |
| `cadence_note` | string | **MUST** iff `cadence=irregular` | e.g., PTXPO: "annual 2025–2026 editions; organizer states biennial from the 2028 edition" |
| `typical_timing` | string | Nice | Free text only ("early May", "fall, usually September–October"). This is the **only** timing content at series grain: the schema carries **no** speculative date fields — no next-edition date, no edition calendar. Announced edition dates are per-edition facts and ride `event_participation.edition_dates` once a harvest exists |
| `home_city` / `home_state` | string | as applicable | The series' customary home, for fixed series only; **both empty for rotating series** (the rotation is stated in `geography_note`). `home_state` is a USPS code for US series; for international series `home_city` carries the city and `geography_note` the country, `home_state` empty |
| `home_region` | enum | **MUST** | `ne_ohio` \| `ohio` \| `national_us` \| `international` — the §4.4 geography grammar applied to a series: where the series lives, not where one edition landed |
| `geography_note` | string | Nice | Rotation pattern or home-venue note, with **named exemplars only** — editions that actually ran or are announced by the organizer. No speculative future cities |
| `subject_scope[]` | enum[] | **MUST** (≥1) | Class-local vocabulary (this list only; extensible only by dated revision): `plastics_general` · `rubber_elastomers` · `compounding_formulation` · `recycling_circularity` · `composites` · `tooling_molds` · `plastics_processing_technology` · `polyurethanes` · `silicones` · `foams` · `adhesives_sealants` · `cluster_convening` · `coatings_finishing` (added by dated revision 2026-10-30, v1.6.2 — see revision history). This is the field the qualification test reads. The §3 vocabularies are **not** reused: they tag what a company *does*; `subject_scope` tags what an event is *about* |
| `subject_note` | string | Nice | One line: the organizer's own subject statement, as published |
| `event_url` | URL | **MUST** | The series' own site, on the organizer's domain |
| `status` | §4.2 vocab | **MUST** | Series semantics: `active` (series running) · `closed` (discontinued) · `merged` (folded into a named successor — the successor's `event_id` is named in `notes`) · `unknown`. Every non-`active` status REQUIRES `status_date` and `status_source` (§4.2). A single deferred or postponed **edition** does not change series status — note the deferral; status changes when the series itself ends |
| backbone (`status_date`, `status_source`, `sources[]`, `verification_tier`, `last_verified`, `pic_relevance[]`, `created_by`, `notes`) | §4.1/§4.2/§4.3 | **MUST** | Tier grammar at this grain: the organizer's own site/program = A-equivalent; trade press or association directory = B; a lone aggregator listing = C. A series row is never U — a series that cannot reach C is not seeded |
| `pic_events_slug` **[v1.12]** | string, nullable | Nice (column present on every row, last in the CSV) | Series identity in PIC's conferences list, `polymerindustrycluster/conferences`, `data/series/<slug>.yaml`: the join key between the two repositories. One slug, or several separated by `;` when that list splits one Atlas series into several. Each slug matches `^[a-z0-9]+(-[a-z0-9]+)*$`. V-61 errors on malformed slugs, a slug shared by two event rows, a slug repeated in one cell, or a row with fewer or more fields than the header (an empty last cell is fine). Existence in the other repo is **not checked here**, because CI cannot see that repo. Owner decision B-CROSSWALK, 2026-11-06 |

**Backbone fields deliberately not carried, with reasons.** NAICS and
its §2.1 provenance: company-identity apparatus, meaningless for a
series. `processes[]` / `materials[]` / `markets_served[]` (§3): they
tag companies. `county`: county belongs to editions, and editions carry
city/state as harvested — an Ohio edition's county, if ever needed, is
derived at report time from the edition city, never stored. A
`next_edition_date` or any edition calendar: speculative dates rot, and
this schema does not publish plans as facts.

**The qualification test (the named-subject test — binding).** An event
series is created only when **one** prong holds:

- **(a) Named-subject prong.** The series' **primary subject**, as
  stated by the organizer's own name, program, and exhibitor
  composition, is polymers, plastics, or rubber — including the
  schema-recognized subfields: elastomers, silicones, polyurethanes,
  polymeric foams, polymer composites, plastics recycling/circularity,
  compounding/formulation, plastics processing and tooling. This
  mirrors the §4.6/§4.11 named-program test: the subject must be
  **named**, never inferred from who attends.
- **(b) PIC prong.** The series is owned or operated by the Polymer
  Industry Cluster. (PC3 qualifies on this prong; its `subject_scope`
  still records what it actually convenes.)

**Explicit non-qualifiers.** A material-agnostic primary subject —
packaging, medical devices, general manufacturing, general chemicals —
fails prong (a) however large the polymer contingent. A polymer track,
pavilion, or co-located corner inside a general show never qualifies
the parent series; a separately organized, separately named plastics
series is its own candidate. Exhibitor overlap with the Atlas proves
nothing: the test reads the event's subject, not its roster.

**Worked seams (binding precedent, logged in Appendix A at application).**

1. **Pack Expo (PMMI) — OUT.** Primary subject is packaging across all
   materials. It is among the largest US shows and heavily
   polymer-attended, and it is still out: attendance is not subject.
   Its banked 2026 roster keeps its staging role as a discovery and
   corroboration source, unchanged; because no series row exists, no
   participation rows are minted from it.
2. **CAMX (ACMA/SAMPE) — IN.** Composites are polymer-matrix materials
   in this schema's own treatment (§1 Ring 1 counts composites
   fabricators; §2 carries composites-adjacent handling). The
   "advanced materials" tail of the exhibitor mix does not dilute the
   named primary subject.
3. **MD&M West / Plastec West — BOTH OUT, for two different reasons.**
   Plastec West no longer exists as a separately organized series (it
   was folded into the unified MD&M West from the 2026 edition), so
   there is nothing to seed. MD&M West's primary subject is medical
   design & manufacturing, with plastics one sector among several —
   the polymer-corner case, which prong (a) excludes.
4. **EXPOPLAST (ADM Montréal, Informa Markets) — IN** (owner ruling
   2026-11-19). A separately branded plastics sector show inside a
   multi-sector manufacturing event is its own series; the parent event
   is not seeded. Seam 3 is unchanged: Plastec West no longer runs as a
   separately branded show, so there is still nothing to seed.
5. **Tire-trade shows (The Tire Cologne, TyreXpo Asia) — IN** (owner
   ruling 2026-11-19). Tires are rubber products: tire and aftermarket
   trade shows qualify.
6. **Corrosion-and-coatings shows (AMPP Annual Conference + Expo) — IN**
   (owner ruling 2026-11-19). A show that names coatings as a
   co-primary subject qualifies under the coatings ruling of
   2026-10-30.
7. **Carbon Fiber and the SAMPE Japan Exhibition (composites-centered
   programs), and RadTech (UV and EB curing of coatings, inks, adhesives
   and composites) — IN; the Geosynthetics Conference — OUT**, its
   subject being the civil-engineering uses of geosynthetics (owner
   rulings 2026-11-19).

Borderline calls are logged in the inclusion log (Appendix A) with the
prong cited; seams stay flagged until the owner rules — a seed row
never settles a seam by landing.

**Dedupe for series (§5 applied).** Match on `event_url` domain, then
normalized series name with edition tokens (year, city, edition number)
stripped, then `trade_names[]`. Co-located siblings are **distinct**
series — the AMI Cleveland umbrella and each named component expo are
separate rows; Foam Expo North America and Adhesives & Bonding Expo
likewise — cross-referenced in `notes` and seeded when first
harvested. Similar names are not the same series: the **Global Polymer
Summit** (Rubber Division, ACS) and the **Global Plastics Summit**
(PLASTICS / S&P Global) are different events that share an acronym;
both are seeded, each noting the other. When in doubt, don't merge.

#### 4.12.2 Participation records (`data/event_participation.csv`) — one row per organization × edition × role

| Field | Type | v1.5? | Notes |
|---|---|---|---|
| `participation_id` | string, immutable, `EVP-######` | **MUST** | Never reused; allocated at integration only |
| `event_id` | FK → events | **MUST** | The series the edition belongs to |
| `org_id` | FK → organizations ∪ ecosystem | **MUST** | The participating organization **as named by the harvest**, resolved to a held record. Participation never creates organization records: a harvested name with no held record stays a staging discovery candidate until the organization passes the normal §4.7 gate, and only then gains participation rows — backfilled from the banked harvest and cited as such |
| `edition_year` | integer | **MUST** | The edition's year, on the harvest's own year basis |
| `edition_name` | string | as applicable | The name the edition actually ran under, when it differs from the series' current name. Predecessor-name editions attach to the successor series row: IEC 2022/2024 editions attach to Global Polymer Summit with `edition_name = "International Elastomer Conference"` |
| `role` | enum | **MUST** | `exhibitor` \| `sponsor` \| `speaker` \| `organizer` \| `host` \| `attendee` **[v1.12]** — exactly one per row; an organization with two roles at one edition carries two rows. `attendee` means the organization attended a specific edition, as shown by a **list of attending companies that the organizer itself published** for that named edition (for example a post-show report's company list). Brochure or marketing lines that name only some companies, and delegate lists that name people, never mint a row (owner rulings 2026-11-09 and 2026-11-18c). The organizer's complete company list for a named edition counts even when the organizer prints it in its own sponsorship brochure, and each row from such a list says so in `notes` (owner ruling 2026-11-18c, the SAMPE 2026 list). Generic marketing with no named edition ("attendees include companies like …") never mints a row either. A pre-show "registered" list is valid only as of its `evidence_date`, with the same pre-show note as exhibitor rosters. The organizer's final list of registered companies for a named past edition is a list of attending companies, and each row from it quotes the list's own heading in `notes` (owner ruling 2026-11-19d item 1, the Coatings Trends & Technologies Summit 2026 list). Organizations only, as for every role (§6) |
| `role_detail` | string | Nice | As the harvest prints it: booth number, sponsor level, session/track. Verbatim harvest text only, subject to the §6 screen below |
| `edition_dates` | string | as harvested | The edition's dates **as printed by the harvest** ("September 21–24, 2026"). Within the Atlas, per-edition facts live here — there is no edition table and no speculative calendar. **[v1.12]** The linked conferences repo holds edition dates and place |
| `edition_city` / `edition_state` | string | as harvested | Where **this** edition ran. `edition_state` is a USPS code, or the full country name for international editions. The series' `home_*` fields are never copied down as a substitute: an edition's city comes from the harvest or stays empty |
| `evidence_source_name` | string | **MUST** | The harvest's identity: publication + publisher ("IEC 2024 Official Conference Guide — Rubber Division, ACS"; "NPE2027 exhibitor roster — MapYourShow / PLASTICS") |
| `evidence_source_url` | URL | **MUST** | The list's published location: the organizer's URL — or, where the live location has decayed, the §4.22-form Wayback archive ref of that URL. **[v1.17] A staging pointer is never a published citation** (owner ruling 2026-11-20): the staging manifest and the banked snapshot remain the harvest's working record and are named in `sources` / `notes` as before, but the citation a stranger can follow is the organizer URL or its capture. The 122 rows minted with a staging pointer in this field are grandfathered in the validator baseline (V-67) and are repaired by a separate data pass; no new row may mint one |
| `evidence_date` | date | **MUST** | The list's own as-of date where printed ("As of Aug. 16, 2024"), else the retrieval date. A pre-show roster's `evidence_date` is its listing date, and the row's `notes` state the roster was still filling |
| backbone (`sources[]`, `verification_tier`, `last_verified`, `created_by`, `notes`) | §4.1 | **MUST** | Tier grammar at this grain: the organizer's own published roster/guide/directory is **A-equivalent for the fact of participation** — it is the primary source for who exhibited; a trade-press republication = B; an aggregator scrape = C. A row below B is not minted: participation is a factual claim, not a candidate |

**The harvest-only rule (binding).**

1. A participation row is created **only** from an actually-harvested
   list in hand — the organizer's published exhibitor roster, show
   guide/directory, sponsor list, program/speaker list, or **[v1.12]**
   organizer-published attendee-company list (per the role notes) for a
   specific edition — with the list's identity and `evidence_date`
   recorded on the row. Marketing pages, announcements, press
   roundups, social posts, and memory **never** mint rows; they may
   support the series row's own fields. If no list was harvested, the
   edition contributes zero rows, however certain attendance seems.
   A name is on the list when the organizer wrote it there, as visible
   text or as a logo's alt or title text (owner ruling 2026-11-18c); a
   name rebuilt from a link URL or an image file name never is.
2. **Snapshot perishability.** Exhibitor rosters decay: endpoints
   empty out after the edition passes and guides go inaccessible. Each
   current edition of a seeded expo is snapshotted into staging
   promptly, with a manifest entry, **before** any minting pass reads
   it. Minting reads the banked snapshot, never the live site. The
   minted row cites the organizer's published location (or its
   archive capture), never the snapshot's staging path **[v1.17]**.
3. **Refresh-diff.** A re-snapshot of the same edition diffs against
   the prior snapshot; only new or changed names mint or amend rows. A
   name disappearing from a still-filling pre-show roster does **not**
   delete a minted row — the change is recorded in the row's `notes`
   and the row stands until the post-show roster settles. Rosters
   churn; the Atlas records the harvest, not the churn.
4. **Terms-gated lists mint nothing.** A published exhibitor/sponsor
   list is public marketing material by design; an attendee-platform
   list carrying attendees-only / no-solicitation terms is not, and is
   documented in the manifest rather than banked (the GoeShow IEC
   lists are the standing example). When in doubt, document and do
   not bank.
5. **Personal data (§6 applies with full force).** There is **no
   person field in this table by construction**. `speaker` rows attach
   to the speaker's **organization**; where a harvest names individual
   speakers, the organization is the record and the individual's name
   is not transcribed — not into `role_detail`, not into `notes`.
   Exhibitor contact blocks printed in some directories (phone
   numbers, personal emails) are never transcribed; the staging
   tradeshow manifest already flags which banked directories print
   them.

**Uses and limits (binding interpretation).**

- **Activity attestation.** A participation row is dated evidence that
  the named entity was operating, and presenting itself in this
  industry, at the edition date. In a verification packet it may serve
  as **one corroborating leg** — at the tier the harvest earns — for
  the exhibiting entity's activity in that year.
- **Limits.** The exhibitor is often a parent, division, or sales
  organization, **not the plant**: a row attests the named
  organization and says nothing by itself about any site. It proves
  activity, **not scope** — presence never substitutes for the §1/§2
  scope determination, which reads the exhibitor's own words (its
  directory description, its own site) as usual. A row never raises a
  verification tier by itself; it corroborates.
- **Majors-detection signal.** Under the majors-first doctrine,
  exhibiting at a qualifying national event is a Tier-1/2 detection
  signal in a state's majors spine: it **routes** verification effort
  toward the exhibitor. It is a signal — not a tier input, and never
  a verification.
- **Counting.** Participation rows are never headline counts. Reports
  state them as "N organizations with harvested participation at
  \<event\> \<year\>", never as coverage.

### 4.13 Evidence records **[v1.6]** (`data/evidence_*.csv`, sharded at **[v1.8]**, people class at **[v1.10]**)

Until this revision, a record's evidence lived in its free-text
`sources[]` string and its verdict file in staging: adequate for a
human reader, invisible to the validator, and — as the campaign's two
costliest evidence failures showed — capable of carrying a citation
that existed nowhere outside our own files. This section gives the
Atlas a per-claim evidence layer: one row per (record, claim, source)
observation, so that *which source supports which fact, at what
strength, as of when* is data, not prose.

The table is an **evidence layer over** the record tables — four at
v1.6, five from **[v1.10]**, when people records (§4.9) were admitted —
in the same posture as §4.12's events layer: an evidence row never makes a
record in-scope, never creates a record, and never by itself raises a
verification tier. It records what a lane actually observed.

| Field | Type | v1.6? | Notes |
|---|---|---|---|
| `evidence_id` | string, immutable, `EVD-######` | **MUST** | Never reused; allocated at integration only, next-free at application (first allocation `EVD-000001`). Evidence rows are never deleted; a superseded or refuted observation is answered by a later row (typically `tier_effect=contradicts`, or a fresher `supports_*` row), never by editing the earlier row away |
| `record_table` | enum | **MUST** | `organizations` \| `sites` \| `ecosystem` \| `programs` \| `people` **[v1.10]** — the table the evidenced record lives in. People records (§4.9) were deliberately out of scope at v1.6 — their every field already traces to a single cited public page per record; the owner admitted the class at **[v1.10]** (ruling 2026-11-04) so the two §4.9 gates become mechanically restatable claims (V-25) instead of prose in `sources[]` |
| `record_id` | FK → the table named in `record_table` | **MUST** | `ORG-######` for organizations and ecosystem rows (ecosystem records carry org_ids), `SITE-######` for sites, `PROG-######` for programs, `PERSON-######` for people **[v1.10]**. Validator V-22 resolves the FK against the named table only |
| `claim_type` | enum | **MUST** | `existence` \| `activity` \| `scope` \| `address` \| `parent` \| `liveness` \| `code` \| `offers_line_from` **[v1.21.3, §4.14.3]** \| `size_band` **[2026-11-03, owner battery B-BAND]** — exactly one per row; `size_band` = a stated employee-size band (`employee_band_site` / `employee_band_ohio`) and its source, a band only and never a headcount; source classes `government_filing` (OSHA ITA 300A, OSHA inspection, and SBA PPP loan records under §1 R13 source 4, row format below **[v1.21.1]**) or `own_site` only **[v1.19.5]**, or `linkedin_company` **[v1.21.0]** (a self-declared band, named as such in `claim_detail`), or `directory` **[v1.22.0]** (§1 R13 source 5 only: a library business directory's size range, row format below); ceiling `supports_B`, lowered to `supports_C` for `directory`; not a §4.13 must-have claim; an observation bearing on two claims carries two rows. `existence` = the entity is the entity claimed (legal name / identity). `activity` = the entity performs the claimed primary activity (the §1 test evidence). `scope` = the activity is in-scope polymer work under §§1–2 (the Ring decision's evidence). `address` = a stated address (HQ or site) is the entity's address, county included. `parent` = a stated parent / operator linkage. `liveness` = the entity was operating (or had ceased) at a date. `code` = a stated code (NAICS primary; CIP at program grain) and its §2.1 provenance. At v1.7 the `code` claim type also covers `code_assignments`
rows: a stated SIC assignment is witnessed by a `code` evidence
row whose `claim_detail` names the assignment ("sic 3089 stated,
EDGAR filer CIK 0001370946") — corroboration class; assignments
are not §4.13 must-have claims and V-25 does not restate tiers on
them. |
| `claim_detail` | string | **MUST** | Short, specific: which field or fact the row bears on, in the record's own terms ("hq_address + hq_county (Erie)", "naics_primary 326199", "ring_primary 1 via thermoforming on own site", "status active at 2026-10-29"). Never a bare field name when a value is in dispute, and never a narrative — the narrative lives in the verdict file the row's lane produced |
| `source_class` | enum | **MUST** | `own_site` \| `government_filing` \| `registry` \| `directory` \| `press` \| `platform_category` \| `harvest_roster` \| `linkedin_company` **[v1.21.0]** — the class of the witness, not its prestige. `own_site` = the entity's own domain / own issued document. `government_filing` = a dated filing or government record of fact (Form 5500, TRI, WARN, SEC, court record). `registry` = a registry record keyed by an identifier (EPA FRS, GLEIF, Ohio SOS, SAM.gov, IPEDS/ROR identity records). `directory` = an authoritative directory listing (trade-association member directory, EDO directory, verified Thomasnet-class listing); **[v1.22.0]** also, for §1 R13 source 5 `size_band` rows only, a library business directory's size range. `press` = dated news / trade-press reporting of a specific fact. `platform_category` = a platform-assigned category or profile label (Google Places category, LinkedIn industry, aggregator classification). `linkedin_company` **[v1.21.0]** = a logged-out LinkedIn company page read as the organization's own self-declared profile, under the rules below. `harvest_roster` = a harvested list under §4.12's harvest-only rule (exhibitor / sponsor / speaker roster for a named edition) |
| `source_ref` | string | **MUST** | The witness itself, citable by a stranger: a URL, or a named source plus its identifier where the source is keyed ("EPA FRS registry 110070870004"; "DOL EFAST2 Form 5500, sponsor THE ARTHUR CORPORATION, PY2023, plan 501"). A staging path is admissible **only** in the one case the grep rule below defines (a named raw extract a registry citation resolves into). A reference to our own verdict files, lane notes, or integration journals is **never** a `source_ref` — those are claims about evidence, not evidence (see the grep rule) |
| `observed_date` | date | **MUST** | The date the lane observed the witness — for a filing, the filing's own as-of / period date where the row's force depends on it, with the retrieval date in `notes`; for a roster, the §4.12 `evidence_date` grammar. Never a scrape-batch date alone where the witness carries its own date |
| `tier_effect` | enum | **MUST** | `supports_A` \| `supports_B` \| `supports_C` \| `supports_U` \| `contradicts` — how this row bears on the record's tier **for this claim**. `supports_U` **[v1.13, owner ruling 2026-11-12 S4]** is the effect for a claim on a tier-U record: it banks the witnessed claim without asserting any tier above U. The class-to-effect ceiling is §4.1's ladder restated per class: `own_site` and `government_filing` may carry `supports_A`; `registry` and `directory` may carry at most `supports_B` (a registry/directory *address* alone caps at `supports_C`, per the settled seam-2 ruling); `press` and `harvest_roster` may carry at most `supports_B` and corroborate rather than carry (a roster row is, per §4.12, A-equivalent *for the fact of participation* — as an evidence row that fact is a `liveness`/`activity` claim, and its effect is still capped at `supports_B` here, because participation attests the named organization, not its plant or scope); `platform_category` may carry at most `supports_C`, and for a `scope` claim carries **no** supporting effect at all (the PMIR rule, below). `linkedin_company` **[v1.21.0]** may carry `supports_A`, the same ceiling as `own_site` for self-declared facts (a size band still caps at `supports_B`). `directory` **[v1.22.0]** on a `size_band` claim (§1 R13 source 5) caps at `supports_C`, below the `supports_B` it holds for other claims. `contradicts` is class-free: any class may contradict, and an `own_site` contradiction is the strongest refutation the system records |
| `created_by` | string | **MUST** | The lane / researcher ID that produced the observation, in the `created_by` grammar of the record tables |
| `notes` | string | Nice | One line: the observation's posture ("roster still filling at harvest"; "fetch via search-index retrieval of the exact URL; direct fetch HTTP 000 — availability noted, content dated 2024-11-14"). Licensed-source discovery provenance, where it exists, lives **here and only here** (see §5 interplay, below) |
| `address_role` **[v1.19]** | enum, nullable | Nice | The role of the address an `address` claim witnesses: `physical` \| `mailing` \| `agent` \| `registered_office`. **Empty = unspecified** — the value on every pre-v1.19 row, and the honest value whenever the witness does not say which address it is publishing. Meaningful only on `address` claims; the validator warns on a role set on any other claim type. **ADDRESS_DIFF fires only within a role:** two witnesses of the *same* role stating different addresses are a contradiction to adjudicate; witnesses of *different* roles stating different addresses are both recorded and are not, without more, a contradiction — a carrier's filed address (FMCSA MCS-150) and a state filing's registered-agent address do not contradict a plant's physical address. New `address` claims should carry the role whenever the witness states or implies it; legacy rows are not backfilled in bulk — a role reaches a legacy row only by per-record adjudication. |

**LinkedIn company pages [v1.21.0, owner rulings 2026-11-24 21:26 and
2026-11-25].** The owner ruled "LinkedIn should not be barred." (2026-11-24
21:26) and that LinkedIn company pages, read logged out, are full
evidence. `source_class=linkedin_company` is that route. It reverses the
navigation-only rule of owner battery B-LINKEDIN (2026-11-04) for the
evidence route only; people data stays declined (§4.9, §6). The rules:

- **A logged-out company page only.** `source_ref` is
  `https://www.linkedin.com/company/<slug>` (optionally `/about`; plain
  https, no query, fragment or userinfo), read with no account and no
  cookies. Never `/in/` or `/pub/`, never a staff list
  (`/company/<slug>/people`), never a showcase or jobs page.
- **Organization grain only.** `record_table=organizations`. **Never** a
  site's facts, a street, a county, an HQ street, or anything for a child
  unit, a site, an ecosystem entity, a program or a person.
- **One closed field per row, from the subject's own About section.** The
  gate reads one layout only, the label-line/value-line one, inside the
  section headed "About us". A label is a whole line equal to one of
  `Website`, `Industry`, `Company size`, `Headquarters`, `Type`, `Founded`,
  `Specialties`; its value is exactly the next line (paragraphs are
  separated by a blank line or, in `L<n>:` captures, a gap in the line
  numbers); a name, a sentence or any other text on the line after the value
  makes the field ambiguous and it is HELD. A label word anywhere else (in a
  value, in prose) is never a label, a label that appears twice is HELD, and
  the flattened one-line layout (`Company size, 51-200 employees,
  Headquarters, ...`) is HELD, never parsed. Nothing outside the About
  section counts (Similar pages, Updates, Locations and Employees never do).
  The quote is **exactly** that one field, `<Label>, <value>` (case kept,
  whitespace normalized), and nothing else. A row binds one of five fields to
  its value, and each value is closed: it passes by machine only if it is one
  of a fixed set, otherwise it is HELD for reading. `claim_detail` is
  `<head>; quote: <quote>` with exactly one of these heads:

  | Field | `claim_type` | `claim_detail` head | Passes by machine only if |
  |---|---|---|---|
  | Industry | `activity` or `scope` | `industry: <value>` | the value equals a label of LinkedIn's published Industry Codes V2 (Active), kept in `docs/schema/linkedin_industry_codes_v2.csv` with its source URL and retrieval date in the header (Microsoft Learn, retrieved 2026-11-25) |
  | Specialties | `activity` or `scope` | `specialties: <token>, <token>` | never: a free list is HELD for reading (`linkedin_specialties_needs_reading`) |
  | Founded | `existence` | `founded: <YYYY>` | the value is a four-digit year and nothing else |
  | Headquarters | `address` | `hq_city <City>` | never: every `hq_city` row is HELD for reading (`linkedin_hq_city_needs_reading`), whatever the record holds, because the record's own city can be set in the same PR (owner ruling 2026-11-25 18:11, "Drop HQ city, merge") |
  | Company size | `size_band` | `employee_band_global <band> (self-declared)` or `linkedin_size_bracket <bracket> (self-declared)` | the value is one of LinkedIn's fixed brackets (`1`, `2-10`, `11-50`, `51-200`, `201-500`, `501-1,000`, `1,001-5,000`, `5,001-10,000`, `10,001+`, and `0-1`, which sets no band), optionally followed by " employees"; the claimed bracket equals the capture's and appears in the quote; an inverted bracket (`51-20`) sets nothing |

  A row whose head is not one of these is a free description. A free
  description is never passed by machine: the gate holds it for a reader
  (`linkedin_description_needs_reading`), because free text cannot be shown
  free of names, phone numbers and other personal data.
- **Size is organization-wide.** A LinkedIn bracket counts all of the
  company's employees, worldwide. It can set only the organization's
  worldwide band `employee_band_global`, never `employee_band_ohio` and
  never a site band; it never describes Ohio or a plant. A bracket sets a
  band only where **every** headcount in it falls inside one Atlas band
  (§4.4; owner ruling 2026-11-24 21:26, "map to Atlas bands only where they
  nest"): `5,001-10,000` and `10,001+` are `5000+`. Every other bracket,
  including `0-1`, whose zero is in no band, straddles bands or falls
  outside them: it is stored as `linkedin_size_bracket <bracket>` and sets
  no band. Never a headcount.
- **The page must be the record's own, never its parent's.** The page title
  (`<company name> | LinkedIn`, with or without the `| LinkedIn` text and
  the `[id]` prefix) must carry a name the record itself holds and not its
  recorded parent's. A title that normalizes to both the record's key and
  a parent's key (`Acme Resin Inc` for `Acme Resin LLC`) never passes by
  machine, as on the structured-source path; a parent roll-up page
  supports nothing for the child.
- **Tier ceiling (proposed; owner ruling to confirm).** `supports_A`, the
  same as an own-site page for self-declared facts. The page is the
  company's own profile, but it is a platform page that the company may not
  maintain: this ceiling is the point of this revision that needs the
  owner's confirmation, together with admitting `size_band` from this class
  (capped at `supports_B`); a lower ceiling is a one-line change in V-22.
- **Replay and acquisition.** The row's `notes` is
  `capture_sha256: <64 hex>; acquisition: guest` and names the one capture
  it rests on. The capture is a text file in the shared store at
  `raw/linkedin/<sha256>.txt`; the task's `INPUTS.sha256` names that digest
  and the gate checks the file against it. The lane's statement that the
  capture was fetched as a guest (no account, no cookies) is the row's
  claim, and the gate refuses a capture that shows any sign-in marker
  (including "You are signed in"). The binding gate (`scripts/check_evidence_binding.py`) passes a
  row only if the capture is named and intact, is the cited page, its
  title is the record's own name and not its parent's, the claimed
  field of the About section has the claimed value, and the quote is that
  field exactly. Anything it cannot read is
  HELD. The row does not depend on any other capture or on the order of
  the `INPUTS.sha256` lines.
- **No personal data.** Employee names, posts and their authors are never
  quoted or stored (§6); a quote that names a person beside a role, or
  holds an email or a phone number, fails.
- **No data rows are added by this revision.**

**Own-site web proofs [v1.19.6, owner rulings 2026-11-22 and
2026-11-23].** A lane may use a Wayback capture of the company's own
page as a street or market witness when the live page cannot be read
and the capture falls within the two calendar years ending on the row's
`observed_date`, inclusive. Market observations use the existing
`activity` or `scope` claim type. Record the original company URL in
`source_ref`, the exact capture and its date in the §4.22 archive link,
and the archived route in `claim_detail`. Every archived proof uses this
date window. An older capture stays a lead. Every web proof must have an
`observed_date` within 30 calendar days of the committer date on GitHub's merge commit for the PR.

Each own-site web row submitted for admission carries a line in the
`tasks/<folder>/BINDING_PROOF.csv` named by its `created_by` label. Use
the `PROOF_COLS` header and `claim_sha256(row)` in
`scripts/check_evidence_binding.py`. The digest binds the claim, quote,
observation date, source URL and class, and tier effect. The record
must exist on the base tree and hold the same website in the PR. A web
proof cannot serve a record that is new in the same PR. **[v1.20.2 website
exception]** The own-site row that proves an organization website fill may
replay against the proposed website under §4.4. The cited page must show
the held name and a held place, as §4.4 defines it, in one quote. A proof already held with an
unchanged evidence row is replayed without dating that observation to the
new PR. See [owner rulings 12:12](../DECISIONS.md#2026-11-24--owner-rulings-1212).
The capture is the original live HTTPS URL or the indexed Wayback URL
with `id_` after its timestamp. Hash the response bytes after gzip
decoding and record the zero-based Unicode character offset from
`capture_text(bytes)`. The quote must contain at least 20 characters
after whitespace is collapsed. Main-text extraction uses HTML tags and
common page labels to exclude navigation, headers and footers. The
reader checks the actual page for any boilerplate the heuristic misses.

The folder README identifies the builder on a `Built by:` line. A
different model family reads the page against the record and claim and
self-reports its family, `VERIFIED` verdict and date. The gate, or for a
new fact the daily release (§4.26), replays the bytes and quote and applies the existing site street and unit
checks. The lane and reviewing family run the packet replay.

**Evidence binding routes [2026-11-23, ATLAS-38 G8].** The gate accepts
the following witnesses for the claims below. The same proof date,
capture digest, offset and independent reader requirements apply to
press and SEC EDGAR sources.

- Rubber World and Houlihan Capital notices may support an organization's
  existence when a matching dateline accompanies a held operator name.
  An explicit statement naming that operator as headquartered in the
  held city and state can support the headquarters claim. Replay checks
  the page's publication date and the exact notice text.
- For county-bearing registry witnesses, use
  `facility_name: …; address: STREET, CITY, ST ZIP; county: …` with a
  recognized structured registry source. Use `place only; quote: …`
  for an address claim on a site with no street. The gate requires a
  held operator, exact city, state, ZIP and county for blank-street
  sites. A county witnessed in a second registry must be explicitly
  cited and tied to the same physical address in packet replay.
- Registry operator comparison uses the AGENTS §3 step 2 normalization
  plus equivalence of `&`, `+` and `and`. The fixed form-word list is
  `inc llc corp co the ltd company corporation incorporated`. Other
  words, including geographic qualifiers and plurals, stay in the
  comparison. A shared parent or generic facility label is insufficient.
- The county-bearing street route requires equal normalized street
  lines and designators, state, exact full ZIP and county. The reviewed
  postal-city pairs are Cleveland/Valley View and Cleveland/Garfield
  Heights (OH 44125, Cuyahoga), and Cleveland/Euclid (OH 44117, Cuyahoga).
  Apply those pairs only when a street is held and all those legs match.
  This route does not establish an organization HQ from a site address.
- Only CY2021 OSHA ITA uses the verified 43-character company prefix
  rule. Cite `OSHA ITA CY2021 establishment id …` and quote
  `company_name: …; establishment_name: …; address: STREET, CITY, ST ZIP`.
  The raw company value must be exactly 43 characters before matching.
  The normalized prefix must identify one held organization, with a
  matching held physical establishment. An organization existence
  claim also requires its held city and state to match that site.
- For SEC EDGAR use `government_filing` and cite the exact HTTPS
  submissions JSON or full filing submission text URL, optionally
  prefixed by `SEC EDGAR `. The CIK must be the organization's sole
  held SEC CIK in base and current records. Replay requires the same
  CIK in the capture and the filer's complete business-address block
  at the offset in the whitespace-normalized raw capture. A site
  address must bind to a held headquarters site in base and current data.
- The Kent State page wrapper `div#page.header-util-ct-3` retains its
  page body. Main-text extraction still skips nested header, footer and
  navigation elements.

**Map-listing street route [v1.20.0, owner ruling 2026-11-24 10:29].**
A street taken from a map listing may fill a **blank** `street_address` on
a site. The route is deliberately narrow: a listing matched by name and
city alone pointed to another plant or the headquarters for about 6 of 57
measured PIC-18 sites, so the listing is never the only witness.

- **Sources.** Overture Maps places first (registered as
  `overture-maps-places`, release 2026-11-18.0); Google Places listings for
  the sites Overture leaves blank. The owner accepts the terms-of-service
  exposure of Google-derived addresses. Emails and phone numbers are never
  pulled or recorded.
- **Source class.** `platform_category`, with no vocabulary addition. The
  class bar above (the PMIR rule) forbids a platform row as sole support
  for a `scope` claim only; the `tier_effect` rule allows the class at most
  `supports_C` on other claims, and §4.1 already places a Google Business
  Profile at tier C. This route reads the class's "profile label" to include
  the address a listing prints. If a reviewer reads it more narrowly, the
  smallest addition is one new `source_class` value, `map_listing`, and
  nothing else in this route changes.
- **Claim.** `claim_type=address`, `record_table=sites`, the listing's
  street in `claim_detail`, `address_role` empty unless the listing states
  one.
- **Two-source agreement.** The row fills the cell only when the listing's
  name and city match the site by its held name and city **and** its street
  equals, by script, a street from a second source the Atlas holds: a
  government filing (OSHA, EPA, SBA PPP or SAM.gov), the company's own site,
  or an existing held lead for that site. Same-street equality is the
  normalized street line and designator comparison of the county-bearing
  street route above, decided by script and never by a reader's judgment.
- **Physical street only.** A street that a listing, or the second source,
  states as a mailing, agent or registered-office address (`address_role`,
  §4.13 above) cannot qualify as the site's physical street because the
  strings agree. A listing whose role is unspecified follows the two-source
  rule as written.
- **Never overwrites.** The route fills a blank cell and nothing else. A
  held street is never replaced by a listing street, and a listing that
  disagrees with a held street is a lead to adjudicate.
- **Label.** The filled street is shown with the label "from a map
  listing": the generated §4.24 row for that site, field `street_address`,
  carries basis `map_listing`.
- **County.** The county settles from the physical address (the Census
  batch geocode of the street, `county_source=physical_address`), as §4.5
  and AGENTS.md §4 require. A county or coordinate carried by the listing is
  ignored; coordinates stay reference data.
- **Tier ceiling.** The listing row carries at most `supports_C` (the
  `tier_effect` line above; §4.1 tier C, "Google Business Profile alone").
  Agreement with a second source does not raise it. The existing
  `google-places` registry row already pairs this class with address use.
- **Audit.** A street filled this way is audited like any other street
  against the PIC-18 5% street error bar. It has no exemption.

**Filing name variants [v1.20.0, owner ruling 2026-11-24 10:29].** An OSHA
or EPA filing may name an operator in a longer or older form than the Atlas
holds ("Swagelok Manufacturing Company" for "Swagelok"; "C 4 Polymers" for
"C4 Polymers"). The filing's name is then added to the organization's
`trade_names[]` (§4.4) as an alternate name, so the §4.13 binding gate can
bind the street to a name the record holds.

- **Where.** `organizations.trade_names[]`, written `<filing name> (OSHA
  filing name)` or `<filing name> (EPA filing name)`. The marker follows the
  existing `(TRI filing name)` and `(federal registrant name)` entries. The
  `(former name)` marker is used only where a dated source says the name is
  a former one. An alternate name never merges records and never changes an
  `org_id`.
- **Evidence row.** One row per added name: `record_table=organizations`,
  `claim_type=existence`, `claim_detail` of the form `trade_names +
  <filing name> (<OSHA or EPA> filing name)` (the agency in the marker is the
  filing's own), `source_class=government_filing`,
  `source_ref` the filing as §4.13's binding routes cite it. The row's
  `tier_effect` follows the class ceiling above and, as for every evidence
  row, never by itself raises the record's tier.
- **Condition.** All three must hold, each decided by script: (i) the
  filing name's distinctive words match a held name of the organization (as
  in "Swagelok Manufacturing Company" and "C 4 Polymers"); (ii) the filing's
  street matches the site's street; (iii) the filing's city equals the
  site's city. The exact word-matching function, and how a blank-street
  site's street is taken for (ii), are fixed in the implementing PR; the
  ruling does not fix them.
- **Second-family check.** A model family other than the builder's reads
  each addition against the filing and records a verdict. A shared parent, a
  co-tenant at the same address, or a generic facility label fails it.
- **Then.** The street fills through the normal binding gate. The addition
  decides nothing else.

**Claim types at people grain [v1.10].** The claim vocabulary is
shared; four of its values have people-grain referents. `existence` =
the person is the person claimed, styled in a §4.9 Gate-A role on the
institution's own page (identity and styling are one observation at
this grain). `scope` = the Gate-B witness: the institution's own
pages state polymer research for this person. `parent` = the
`institution_org_id` affiliation linkage the row asserts. `liveness`
at people grain is carried by the `existence` row's currency — a
fresh styling observation on the live page is the liveness witness —
and is not separately claimed. `address` and `code` have no
people-grain referent (the class carries neither addresses nor codes
by design, §4.9); a person's ORCID is an identifier, not a code — it
lives in §4.21's link table, and an `existence` row whose
`claim_detail` names the iD may witness the identity claim it
supports.

**Backbone fields deliberately not carried, with reasons.** The record
tables' `sources[]`, `verification_tier`, and `last_verified` are not
duplicated onto evidence rows: the row *is* a source, its
`tier_effect` is claim-local rather than record-global, and its
`observed_date` is the verification date for this observation. No
`status` field: an evidence row does not age out — a later row answers
it. No free-text evidence blob: the witness is cited, not copied —
copying source content into the repo is exactly what §5 forbids for
licensed sources and what citation discipline forbids for all sources.

#### Migration posture — the table is born empty **[v1.6]**

`data/evidence.csv` is created at application with its header and
**zero rows**.

**Sharding [v1.8].** The evidence table outgrew the single-file layout
(20,069 rows / 7.6 MB at the v1.8 migration — past the §2 revisit
threshold, and past the hosted push tooling's per-request body cap).
From v1.8 the logical evidence table is the union of shard files that
mirror the record shards of Appendix C: `data/evidence_sites_<SHARD>.csv`
for site records and `data/evidence_organizations_<SHARD>.csv` for
organization records (the shard suffix is the record's home shard),
plus single files `data/evidence_programs.csv` and
`data/evidence_ecosystem.csv` for those tables. People records ride a
single file `data/evidence_people.csv` **[v1.10]**, on the same
precedent: `people.csv` is a single unsharded table, so its evidence
is a single file. That file is born empty; no legacy `sources[]`
string is backfilled into it (the migration posture below applies
unchanged). A new evidence row is
written to the shard of its record's home file. All readers (validator,
SQLite builder, CLI/MCP tooling, integration builder) read the union of
`data/evidence_*.csv`; evidence IDs remain globally unique across the
union (V-22). The single `data/evidence.csv` is retired; historical
citations of it in pass journals and row text stand as written. No legacy evidence is backfilled into it, and the
free-text `sources[]` strings on the existing records are
**grandfathered as they stand** — not rewritten, not parsed, not
re-expressed as rows. The reasons are the campaign's own lessons,
stated plainly:

1. **A backfill would mint citations nobody re-read.** The legacy
   `sources` strings are summaries written at verdict time ("own site;
   Form 5500 sponsor is Huron, OH (PY2023)"), not observation records.
   Mechanically exploding them into rows would manufacture thousands
   of evidence rows whose `observed_date`, `claim_detail`, and
   `tier_effect` were never observed as such — the table's entire
   value is that a row means *a lane stood in front of this witness
   and recorded what it bore on this claim*. A parsed string does not
   mean that.
2. **The lossy direction is the dangerous one.** Several legacy
   strings compress multiple witnesses and multiple claims into one
   line; any deterministic split mis-assigns effects to claims, and
   any non-deterministic split is a re-verification wave wearing a
   migration's clothes. If a legacy record's evidence is ever needed
   at row grain, the honest route is the standing one: a
   re-verification lane that observes the witnesses and writes rows —
   at which point the rows are real.
3. **Nothing is lost by the empty birth.** The legacy strings remain
   on the records, the verdict files remain in staging, and §4.1's
   tier semantics for records without evidence rows are unchanged
   (below). The table disciplines the future; it does not pretend to
   re-try the past.

A record **gains** evidence rows only when a post-application lane
creates or changes it, under the lane-brief contract below.
"Changes" means any field motion, tier motion, or status motion
applied by an integration pass; a purely mechanical pass that touches
no claim (a column addition, a formatting normalization) mints no
rows, and the pass journal says so.

#### The lane-brief contract **[v1.6]**

From application forward, every verification or integration lane
writes evidence rows for every record it creates or changes, and **a
verdict without evidence rows for its must-have claims does not
integrate** — the integrator returns the packet rather than applying
it. The must-have claims, mirroring the §4.7 gate field-for-field, are
the claims a record may not ship unverified:

- **organizations:** `existence` (legal name), `address` (HQ address
  + county; none for a new company on a Form 300A filing, §4.13), `scope` (Ring / primary activity under §§1–2), `code`
  (NAICS primary with its §2.1 provenance) — plus `activity` **and**
  `liveness` whenever the verdict asserts or retains `status=active`
  (the activity check is a standing rule of the campaign: a registry
  or directory row proves existence, never current operation), and
  `parent` whenever the motion sets or changes `parent_org_id` or an
  operator linkage.
- **sites:** `existence` (the site is the operator's site at that
  address — §5.3's operator rule), `address` (street address +
  county, from the physical address), `scope` (site processes /
  primary activity), `code` (site NAICS primary with provenance),
  `parent` (the `org_id` linkage), plus `activity`/`liveness` on the
  same status condition as organizations.
- **ecosystem:** `existence`, `address` (institution locality +
  county), `scope` — at this grain the named-program test (§4.6): the
  row's witness must be the institution's own naming of the program,
  center, or service.
- **programs:** `existence` (the named program, §4.11's inclusion
  rule), `scope` (program type / specialty as the institution states
  it), `code` where a `cip_code` is set or changed (with its
  `cip_source_type` — and per §4.11, a CIP attribution is data, never
  the `scope` claim's witness).
- **people [v1.10]:** `existence` (the person is the person claimed,
  styled in a §4.9 Gate-A role on the institution's own page), `scope`
  (Gate B: polymer research stated for this person on the
  institution's own pages), `parent` (the `institution_org_id`
  affiliation linkage) — and a verdict asserting the role is still
  current rests on an `existence` observation dated to that check
  (liveness at this grain rides the existence row, per the
  people-grain note above).

One row per (claim, witness): a verdict resting on an own site plus a
Form 5500 writes two rows for the claims each witness actually bears
on, not one blended row. Rows are submitted in the lane's packet as a
companion `evidence_rows.csv` fragment; `evidence_id` values are
allocated by the integrator at application, never by the lane
(the standing allocation rule, §4.12's grammar applied here).

#### Tier restatement — §4.1 applied mechanically, where rows exist **[v1.6]**

§4.1's rule — *a record's tier is the tier of its weakest must-have
field* — is restated against evidence rows **for records that have
them**, as follows. Records with no evidence rows keep legacy tier
semantics untouched: their tiers stand on their `sources[]` and
verdict files exactly as before this revision, and no validator rule
in this increment re-grades them.

For a record with evidence rows, consider each must-have claim
(per the contract list above) that carries at least one row:

1. **Supported strength.** A claim's supported strength is the
   strongest `supports_*` effect among its rows, subject to the
   per-class ceilings in the field table (a claim whose only support
   is a `supports_C` row is a C-strength claim, however the lane
   narrated it).
2. **Contradiction cap.** If a claim carries a `contradicts` row
   whose `observed_date` is on or after the `observed_date` of its
   newest supporting row, the claim is **contradicted**: it supports
   nothing, and the record's tier is capped at **C** until a lane
   resolves the contradiction with a fresher supporting observation
   or the record's claim is corrected. A contradicted `existence` or
   `liveness` claim additionally owes a status review — the cap holds
   the tier; it does not silently move `status`, which changes only
   on a verdict (the WARN-is-announcement doctrine applied to our own
   table: a contradiction is an announcement, not an outcome).
3. **Restated tier.** The record's tier may not exceed the weakest
   supported strength among its evidenced must-have claims. Claims
   with no rows do not enter the computation (they are governed by
   the contract prospectively — a post-application record will have
   rows for all of them; a legacy record touched for one claim is
   restated only on the claims its lane evidenced, and the gap is
   visible in the table rather than papered over).
4. **Non-must-have claims never set the tier.** `parent`, `code`
   beyond the primary, and any Nice-field observation corroborate;
   they neither raise nor cap the tier. (NAICS primary *is* a
   must-have claim per §4.7 and does enter, at its evidenced
   strength.)

Validator V-25 (below) enforces clauses 2 and 3 mechanically on the
rows that exist. It asserts nothing about records without rows.

#### The floor rule — no naked tier-A/B records **[v1.17]**

The restatement above governs records that have evidence rows; until
this revision a record with **no** rows — or none at its own
strength — kept its tier on the legacy `sources[]` string alone,
however high the tier. The 2026-11-19 state audit measured the
result (its finding F3): thousands of tier-A/B records carried no
row-grain support at all. From this revision (owner ruling
2026-11-20):

- A live record at tier **A** must carry at least one supporting
  (non-`contradicts`) evidence row at `supports_A`; a live record at
  tier **B** must carry at least one at `supports_B` or stronger —
  on any claim. V-25 continues to restate the must-have claims of
  evidenced records; this rule is the floor beneath it, not a
  replacement.
- **Scope.** All five §4.13 tables. Tombstones are out of scope:
  organizations and ecosystem rows with `status=merged` and program
  rows with `status=tombstoned` are exempt; sites and people carry
  no tombstone status and are wholly in scope.
- **Grandfathering.** The stock naked at adoption is baselined, not
  blessed. The census at adoption (2026-11-20, on the post-PR-#423
  tree) counted **2,747** naked records of 10,161 live tier-A/B
  records — organizations 1,214 (480 A / 734 B), sites 1,324
  (276 A / 1,048 B), ecosystem 78 (63 A / 15 B), programs 9
  (8 A / 1 B), people 122 (12 A / 110 B); 2,573 of them carry no
  evidence rows at all. Their IDs sit in
  `scripts/validate_debt_baseline.json` under V-65, under that
  file's standing doctrine: the list may only shrink — an ID leaves
  it when a lane evidences the record, and adding an ID to make a
  new violation pass is a protocol violation. The census is the
  re-verification queue the floor rule creates: new tier-A/B
  records mint with their evidence (the lane-brief contract already
  required it), and the baseline is worked down as lanes touch the
  records.
- Validator V-65 enforces the rule mechanically through the debt
  mechanism: a baselined record warns; any other naked tier-A/B
  record is an error.

#### The presence floor for tier C/U **[v1.17.1]** (owner ruling 2026-11-20; validator V-68)

The floor rule above covers live tier-A/B records. New records are
created at tier **U or C** (AGENTS.md §3 step 6), so on its own it does
not stop a create that skipped its evidence rows. From this revision
(owner ruling 2026-11-20, "Close the zero-row leak"), every tier-C/U
record in the five §4.13 tables carries at least one row in the
`data/evidence_*.csv` shards, at any strength. The validator applies it
to every record whose tier is not A or B, so a blank or invalid tier
(ecosystem rows have no tier-enum check) cannot escape both floors. Archive links (§4.22) and
registry links (§4.8) do not count: only evidence rows do. The floor
does not replace the lane-brief contract, which still requires rows for
every must-have claim and is still enforced by the integrator. Tier-C/U
tombstones are in scope (they are legacy records, baselined like the
rest).

- **Grandfathering.** The **858** tier-C/U records with no row at
  adoption (organizations 182, sites 613, ecosystem 52, people 10,
  programs 1; main at `d984d73e`, reconciled table by table against
  `scripts/audit_evidence_coverage.py`) sit in
  `scripts/validate_debt_baseline.json` under V-68, under the same
  shrink-only doctrine as V-65.
- **Keys.** Entries are keyed
  `<record_table>:<record_id>:<identity fingerprint>`. The fingerprint
  is the first 8 hex characters of the SHA-1 over the record's identity
  fields, each lowercased to letters and digits. The fields follow
  AGENTS.md §3's dedupe tests:
  - organizations: `legal_name`, `hq_city`, `hq_state`;
  - ecosystem: `legal_name`, `city`, `state`;
  - sites: `org_id`, `site_name`, `street_address`, `city`, `state`;
  - programs: `institution_org_id`, `program_name`;
  - people: `full_name`, `institution_org_id`.

  A baselined record that is renamed, moved, re-pointed, or overwritten
  with a different entity under the same id, without a new row, drops
  out of the baseline and errors, as the lane-brief contract requires of
  a changed record. An id overwritten with an entity that matches on
  every identity field is, by §3's own tests, the same entity.
- Validator V-68 enforces the rule through the debt mechanism: a
  baselined record warns; any other tier-C/U record with no row is an
  error. Together, V-65 and V-68 cover every live record at every tier.

#### The grep rule — a registry citation must resolve **[v1.6]**

A `source_class=registry` row's `source_ref` must **resolve**: it
names an identifier that is found either (a) as a row in a named
extract held in staging under `raw/` (the `source_ref` or `notes`
carries the extract's staging path, e.g. `raw/gov/state_single_oh.zip
→ STATE_SINGLE_OH.CSV`), or (b) in a live registry response the lane
fetched and dated (the response's identifier and the fetch date are
in the row). **A citation found only in our own verdict files is a
phantom and mints nothing**: no evidence row, no tier effect, no
record motion may rest on it. The integrator greps before applying —
an unresolvable registry citation returns the packet, exactly as a
missing evidence row does.

**Worked example (binding precedent — the Cast Nylons rule).** A
site-tier burn-down verdict re-pointed SITE-000463 to Mitsubishi
Chemical Performance Polymers on a single leg: "EPA FRS state extract
lists MITSUBISHI CHEMICAL PERFORMANCE POLYMERS INC, facility MCAM-PLP,
at 4300 Hamann Pkwy, Willoughby, OH (registry 110041216546)". The
pass-12 recheck (`working/cast-nylons-recheck/cast_nylons_verdict.md`,
2026-10-29) applied what is now this rule: the cited staging extract
(`raw/gov/state_single_oh.zip` → `STATE_SINGLE_OH.CSV`) contains **no
occurrence of 110041216546** — the identifier existed nowhere but in
the burn-down's own verdict files — and live EPA FRS facility detail
for that identifier returns verbatim **"No ID matches
110041216546."** The citation was a phantom. The attribution fell;
SITE-000463 was re-pointed to its actual operator (Cast Nylons) on
primary evidence, and the phantom-based organization record was
retired. By contrast, the extract's real MCPP row — registry
**110070870004**, Bellevue, Huron County — resolves in the named
extract and is admissible the day a lane needs it. Whether the phantom
record was deleted inside FRS or mis-transcribed at read time is
unknowable from any reachable source and irrelevant to the
disposition: **a registry entry that cannot be re-read cannot carry a
claim.**

The same discipline applies, in weaker form, to every class: a
`source_ref` that names a witness no second reader could stand in
front of — a verdict file, a lane's summary prose, a search-result
snippet for a page never opened — is a claim about evidence, not
evidence, and mints nothing. (Search previews are not records; the
standing rule predates this section and is not weakened by it.)

#### The platform-category bar — the PMIR rule **[v1.6]**

A `platform_category` row can **never be the sole support for a
`scope` claim**. A platform's category ("Plastic Fabricator" on a
Places listing, an aggregator's industry label) is a discovery lead —
it routes verification effort; it states no fact about what the
entity does. A scope claim evidenced only by platform-category rows
is unevidenced: the record's scope stands on its other witnesses or
it does not stand, and validator V-23 errors on a record whose
evidenced scope rests on platform rows alone. Where a platform
category and the entity's own publications conflict, the own
publications govern, and the category row — if written at all — is
written as the lead it was, with the contradiction carried by the
own-site row's `contradicts` effect on the category's claim.

**Precedent.** PMIR LLC (ORG-000127, North Royalton) entered on a
Google Places primary category of "Plastic Fabricator," was carried
through harvest and a mechanical sweep on that category, and was
released as an in-scope coating/finishing shop in a scope ruling —
before wave 13's packet 11 finally fetched the operator's own site
(verdict W11-0222, 2026-10-29) and found a measuring-instrument
business (custom axial indicator holders; BARCOR gauge distribution)
with no polymer activity anywhere on it. The record was retired out
of scope in the pass-12 close-out, with the lesson recorded on the
record itself: *a directory category is the weakest evidence class
and can never carry a verification against the operator's own site.*
This rule generalizes that sentence from directory categories to the
platform class as a whole, and moves it from a note on one tombstone
to a validator-enforced bar on every future scope claim.

#### §5 interplay — evidence rows never carry licensed content **[v1.6]**

The evidence table is a public table in a public repo, and AGENTS.md
§5's hard line governs it without exception:

- An evidence row **cites a witness; it never reproduces one.** No
  row carries a licensed source's rankings, descriptions, datasets,
  or bulk listing content — in `claim_detail`, in `notes`, anywhere.
- A public, admissible directory (a trade-association member
  directory, an EDO directory, a public registry) may be a row's
  `source_ref` where it is genuinely the claim's witness, at its
  §4.1 class strength.
- A **licensed source of the Plastics News class** (Plastics News,
  Rubber News, D&B, Data Axle, ZoomInfo, and their class, per
  AGENTS.md §5) **can never be a `source_ref` for a load-bearing
  claim** — never the witness a must-have claim, a tier, or a status
  rests on. Such a source's role is discovery: the fact that a lead
  arrived via a licensed source may be recorded in the row's `notes`
  as provenance ("lead via Plastics News plant list; claim witnessed
  by own site"), and the claim itself must be witnessed by a primary
  or public source cited as the `source_ref`, exactly as AGENTS.md
  §5 already requires of every fact entering the repo. A row whose
  only witness is a licensed source is not written; the lane verifies
  against the public witness first, or the claim stays unwritten. The one
  exception **[v1.22.0]** is the library directory `size_band` row below
  (§1 R13 source 5): a band only, with the directory named.
- Validator V-23 carries a tripwire for the named licensed class in
  `source_ref`, in the same posture as §4.9's CRM tripwire for people
  records: the bar is mechanical because the failure mode is known. That
  row's gate PR carves out its one `source_ref` form.

---

**SBA PPP `size_band` rows [v1.21.1]** (§1 R13 source 4; owner ruling 2026-11-26 07:36, "Gate PR for PPP first"). A row is
`source_class=government_filing`, `claim_type=size_band`, `source_ref` `SBA PPP LoanNumber <n> (<file>, release <yyyy-mm-dd>)`,
`observed_date` the loan's approval date, `tier_effect` `supports_B` (`supports_U` on a tier-U record), and `claim_detail`
`<employee_band_ohio or employee_band_site>=<band>; historical <year> borrower-reported employment figure, JobsReported=<n>, band only; quote: borrower_name: <BorrowerName>; business_type: <BusinessType>; address: <BorrowerAddress>, <BorrowerCity>, <BorrowerState> <BorrowerZip>`.
The quote holds exactly those three labelled fields as the SBA filed them. The binding gate passes a row only if the source class is
`government_filing`; the `source_ref` is exactly `SBA PPP LoanNumber <10 digits> (<file>.csv, release <valid ISO date>)`; the claim is
`size_band` (every other use of PPP data stays a lead); `business_type` is Corporation, Subchapter S Corporation, Limited Liability
Company(LLC), Partnership or Limited Liability Partnership (a sole proprietor, self-employed, individual or unstated type never passes);
the borrower name is the operator's own legal, trade or former name (a site label, or the name plus extra words, never passes); the street
equals the record's, with a suite on one side only HELD and a different suite FAILED; the quoted city is stated and equals the record's city
(a quote with no city is HELD); and the quoted ZIP5 equals the record's ZIP5 where the record holds one (a quote with no ZIP is HELD). An organization row is judged on the
organization's one active site, and only where every held site is in Ohio. The strict date check below applies to the loan's approval date.
The pass's own check applies the band mapping against the job count.

**Library directory `size_band` rows [v1.22.0]** (§1 R13 source 5; owner rulings 2026-12-04, "Allow a labelled fill now", and
2026-12-05, "PPP-style rule (Recommended)"). A row is `source_class=directory`, `claim_type=size_band`, `source_ref`
`Data Axle U.S. Businesses (library access, read <yyyy-mm-dd>; raw/data-axle/<snapshot>/<file> row <n>)`, `observed_date` the read
date, `tier_effect` `supports_C` (`supports_U` on a tier-U record), and `claim_detail`
`employee_band_site=<band>; directory location employee size range, band only; quote: company_name: <name>; address: <street>, <city>, OH <zip5>`.
The quote holds exactly those two labelled fields: no headcount, range, code, ranking or description. The gate requires each
quoted value to equal one the record already holds, so the quote adds no directory fact beyond the band. The row has no URL. The
export stays in the private store, and the row locator lets a reviewer replay it there. The binding gate will pass a row only if
the source class is `directory`; the `source_ref` is exactly that form, with a valid ISO date and a path under `raw/data-axle/`;
the claim is `size_band` on `employee_band_site`; the company name is the operator's own legal, trade or former name (a site
label, a parent name, or the name plus extra words never passes); the street equals the record's, with a suite on one side only
HELD and a different suite FAILED; the city equals the record's; the ZIP5 equals the record's (a quote with no ZIP is HELD); the
name, street, city and ZIP5 compared are the record's values at the base revision (a PR that adds or changes any of them for the
same site is HELD); and the site's band is blank at the base. The gate cannot read the private store, so it cannot check the band
itself: the fill pass's own check reads each cited row in the store, requires its company name, street, city and ZIP5 to equal
the quote's, maps its location size range to one §4.4 band and requires that band to equal the row's (an unreadable row, an
identity mismatch, a missing range or a range across two bands is HELD), and the reviewing family re-runs that check against the
store. **The gate route is built** (#602, merged 2026-12-05): `judge_directory` beside `judge_ppp` in
`scripts/check_evidence_binding.py`, with planted defects, and the exceptions this form needs in V-22 (it admits the one
`directory` `size_band` form and its tier pairing) and V-23 (it admits that form's licensed name in `source_ref`). The 2026-12-05 dry run
passed 4 site bands, under its sealed stop line; re-run after the spelling fold (#609), it passed 18, and #610 filled those 18 bands on 2026-12-06 (docs/ACQUISITION.md experiments log).

**Spelling [v1.22.1]** (owner ruling 2026-12-06 14:33, "Spelling fix, then fill (Recommended)"). The value check reads these as equal
and no more. It runs after the legs that read the record and before the two-records check, which can still hold the row. *Company
name:* case; ASCII punctuation (an apostrophe is cut, any other ASCII mark is a space); the conjunction "&" and "and"; and, at the
end of the name only, the long and the short spelling of the same ending: Incorporated and Inc, Corporation and Corp, Company and
Co, Limited and Ltd. Any other character that is not a letter, digit or space (a symbol such as U+337F, a combining accent) stays
in the name, so the name differs. *Street:* split where the street leg finds a suite, unit, floor or building. The street part
folds case, cuts a period, and reads the suffix and direction words the street leg already reads as one (`atlas.SUFFIX`: Road and
Rd, Avenue and Ave, North and N, and the rest of that table). The unit part folds case and spacing only and must then be equal: a
period or a suffix word in it is a different unit ("Suite B.1.23" and "B.12.3", "Bay AV" and "Bay AVE"). The city folds case and
spacing only, and the ZIP5 is unchanged. Everything else keeps the verdict it had, on main and on this branch.
HELD `directory_quote_not_held_value` at the value check: an ending on one side only (a legal-form fact the quote would add from the
directory), a different ending (Inc and LLC), a leading "The" added or dropped, an ending word such as "Company" inserted inside
the name, a symbol or accent mark in the name on one side only, an ordinal's suffix cut ("5th" and "5"), extra text after a suite,
a period or suffix word that differs inside a suite or unit part, Ste for Suite, a hyphen for a space in the street, an apostrophe
against a space ("Harbor's" and "Harbor s"), and a city that differs in spelling only ("Akron.").
FAIL `name_not_held` at the name leg: a name word added or missing (a dropped or added "Holdings"), a reordered name, "Limited" against
"Ltd" in either order when the operator holds no name without the ending, and an apostrophe on one side only ("Harbor's" and
"Harbors"): the name leg (`name_key`) keeps "Limited" and drops "Ltd", and reads "Harbor's" and "Harbors" as different words. When the
operator also holds the name without the ending (legal name "X Limited", trade name "X"), the name leg matches the trade name and the
value check folds "X Ltd" to "X Limited": HELD on main, PASS on this branch. An apostrophe typed ' on one side and \u2019 on the other
reads as equal at the name leg: HELD on main, PASS on this branch. FAIL `street_differs` at the street leg: a different suffix kind (Rd and
St), a different direction (N and S), a reordered street, a different street number. A suite on one side only is HELD and a
different suite or city FAILs, as above. The value check does not use `street_key`, because that key drops a suite, an ordinal's
suffix and a comma part, and these are words. The sealed 2026-12-05 dry run is re-run after this revision under its stop line.

**SAM.gov public extract rows [v1.24.3]** (owner rulings 2026-11-22, "SAM extract evidence", and
[2026-12-23](../DECISIONS.md#2026-12-23--samgov-as-an-address-source)). A row is `record_table=sites`, `claim_type` `address` or
`existence`, `source_class=government_filing`, `observed_date` the registration's last update, and `source_ref`
`SAM.gov public extract <yyyy-mm-dd>, UEI <12 characters>, last updated <yyyy-mm-dd> (raw/sam/<snapshot>/<file>@<row>)`. `<row>` counts
the file's data rows from 1, after its header line. `notes` is empty, and `claim_detail` is exactly `SAM.gov physical address; ` then
`quote: legal_name: <name>; physical_address: <street>, <city>, <state> <zip5>; sam_extract_code: <code>; evs_source: <source>`,
as the extract states them, with a blank `evs_source` written `—`. The trade name is not quoted. `address_role` is `physical` on an
`address` row and empty on an `existence` row. The binding gate
passes a row only if the citation has every part, the quote holds exactly those fields, `sam_extract_code` is `A` (active),
`evs_source` is `E&Y`, the last update is on or after 2022-04-04, the legal name, city and ZIP pass the filing checks below, and the whole street
equals the site's, unit included. A citation that names SAM.gov or `raw/sam/` behind another agency's name is UNINSPECTABLE for any claim. A
`D&B` source or an earlier update FAILs (the R-SAM filter); a blank or unknown source is HELD, because the extract then does not say
who supplied the address. The mailing address is never quoted. The gate cannot tell a person's home from a plant: a batch holds back
a registrant that may be a person. SAM.gov API responses stay under R-SAM. A registration states where an entity is, not what it does
there: it never supports a scope, activity or size claim.

**A2LA certificate rows [v1.24.9]** ([owner ruling 2026-12-26](../DECISIONS.md#2026-12-26--owner-rulings-lab-certificates-a-trade-name-and-old-permit-links)).
A current A2LA testing certificate states what a lab does at one street. A row is `record_table=sites`, `claim_type=scope`,
`source_class=registry` (the certificate number is the key), `observed_date` the day the certificate was read, `notes` and `address_role`
empty, and `source_ref` `A2LA certificate <number>, scope dated <yyyy-mm-dd>, valid to <yyyy-mm-dd> (raw/lab-finder/<path>.pdf)`.
The number is four digits, a point and two digits, and the PDF sits in a folder below `raw/lab-finder/`.
`claim_detail` is exactly `accredited tests; quote: operator: <name>; address: <street>, <city>, <state> <zip5>; field: <FIELD>; test: <test>`,
as the certificate prints them, with no ";" or ":" inside a value. `operator` is the name on its first line. A lab label below it is left out.
`field` is MECHANICAL, CHEMICAL, THERMAL or ELECTRICAL: a calibration scope does not qualify. One listed test is enough:
`accreditation_scope_methods` (§4.25) holds the full list.
The binding gate passes a row only if the form is exact, the certificate had not expired when read, and the number, both dates and the test's name
equal an accreditation of the same site in the §4.25 tables that is not withdrawn. The operator must be a name the company holds, word for word,
corporate ending included. The whole street must equal the site's word for word too ("Ave" for "Avenue" is HELD). Both ZIPs must be
readable and equal. The row is HELD if another site stands at the same street in the same ZIP, or in the same state with no ZIP. The strict filing checks below also
apply. A citation that names A2LA behind another agency's name never passes. The accreditation match is a consistency check, because one change can
write both rows. The gate cannot read the PDF: the task's `check.py` finds the operator, street, dates, field and test in the stored file, named by
its SHA-256, and a reviewer reruns it.
A certificate supports no address, existence, activity or size claim. It names people: never quote one.

**OSHA Form 300A company rows [v1.24.4]** ([owner ruling 2026-12-24](../DECISIONS.md#2026-12-24--owner-ruling-osha-size-rows-may-bind-on-the-company-field)).
A Form 300A filing names the plant twice: `establishment_name`, often only a label such as "Clearwater", and `company_name`, the company
that files. A `size_band` row may bind on the company field. A row is
`record_table=sites`, `source_class=government_filing`, `observed_date` December 31 of the filing year, `source_ref`
`OSHA ITA Form 300A CY<year>; ITA record id <n>; filing year <year>; raw/osha/<path naming the year>@<row>`
(the path ends in `.csv!`, or in `.zip!<name>.csv` for a file inside a zip; the file name gives the filing year, because a folder can carry the date of the pull), and `claim_detail` exactly
`employee_band_site=<band>; OSHA ITA Form 300A, filing year <year>; quote: company_name: <name>; establishment_name: <name>; address: <street>, <city>, <state> <zip5>`.
The binding gate passes a row only if the company name is the operator's own legal, trade or former name (a site label, a parent's name
or a name with extra words never passes), the street, city and ZIP equal the site's by the rule for SBA PPP rows, and the strict checks below pass.
A contractor sometimes files its client's name as the company, so the gate HOLDS a row whose establishment field may name another firm: a name
that another Atlas organization or a recorded parent holds, alone or at the start of the field, even when the operator holds it too (the longest known name at the start decides, and a duplicate record merged into the operator does not count); a corporate form (Inc, LLC, Corp and the like, anywhere in
the field) after words that are not the operator's own name; or a sign such as "at", "%", "job" or "staffing". It HOLDS a field it cannot read as a name,
a quote with anything but plain ASCII text, and a field at the length where OSHA's file cuts it (CY2021 company, establishment and street; CY2024 company).
A contractor whose field shows none of these signs would pass. On 2026-12-24 a reviewer found 24 real contractor filings that an earlier version passed;
this version holds 19 of them and passes 5 ("Dow Chemical TXO", for example). The gate also cannot see the other filings at the street, whether the plant is still open, or whether the headcount is
right. The fill pass must hold a street with several establishments, a newer filing or inspection by someone else or in another band, and a headcount
that does not fit the hours. For a plant that the Atlas already holds, no name, and no other claim but the `parent` rows of v1.24.14 below, may rest on this route.

**New plants and companies on a Form 300A filing [v1.24.6, scope v1.24.10, several plants v1.24.11]** (owner rulings 2026-12-25, "Yes, with address" and "Yes, any state", and
2026-12-27, "Yes, lowest grade" and "Yes, head office blank"). The gate reads
the base and the head revision, so these two routes serve only records that are new in the PR.
*A new plant.* The company field may also prove a new plant, by five claims: `existence`, `address`, `code`, `liveness` and `scope`. The row is the company row
above, but `claim_detail` opens with one of these texts in place of the band: `plant at this street`, `physical site street`,
`naics_primary <code>` (every code equals the record's, and a new company's equals its plant's), `in operation during <filing year>` or `NAICS <code> as filed, no capability inference`. The `address` row carries `address_role=physical`; the others leave it blank. The hold signs above apply unchanged. `parent` and
`activity` are not in the rulings for a plant and never rest on the company field.
*Scope.* The filing's industry code may state what a new plant or company makes, whatever the plant field holds. It proves the code as filed and nothing else: no process, material or market. The batch
loads such a plant only where two model families read the company's own website, both find that it runs a factory there and makes mainly polymer products, and the ring they read is the ring of the filed code.
The gate sees none of those readings, so the batch keeps them and its reviews check them.
*A new company.* A company in any state may enter on the filing for one plant, or on the filings for several: each plant rests on its own filing. Its `existence`, `code`, `liveness` and `scope` rows take the same form.
Where the plant field also holds the company's own name, it may add `activity`, opening
`people worked at this plant in <filing year>`. The company field is always quoted, because some filings put one firm in the plant field and another in the company field. The
company holds only plants that are new and active in the United States. Each of its own rows quotes one of them, at its street line and ZIP, and with several plants cites the same filing as that plant's own rows. A `code` or `scope` row states the code that the company and that plant both hold. No `address` row passes: a plant is not a head office, so every `hq_` field is blank.
A later PR may fill them from a source that shows the head office.
Where the company files from other addresses too, its `notes` say that the other addresses are unchecked. A filing alone never brings in a plant: the website readings under *Scope* cover each one.
*Another filed name [v1.24.12].* The filing's company field may give a new company another name than its website does (owner ruling 2026-12-27, "Same name or same street"). The company then enters under the name it goes by, with the filed name in
`trade_names[]`, when a model family other than the builder's reads the company field as naming this very company, and one of these holds: the two names are the same apart from the legal form, the town or a word for a plant; or the company's own
page shows the street on the filing. A company field that names an owner, a sister company or another firm never passes, whatever the plant field says. A name that the company's own pages do not show is not its own name, and a reading that refuses the filed name always holds the plant. The batch keeps each reading in its `names.csv`, and its check tests the rule. The gate sees only that the record holds the quoted name.
*Another filed name of a company the Atlas holds [v1.24.16].* The same may happen where the Atlas holds the company already ([owner ruling 2026-12-28](../DECISIONS.md#2026-12-28--owner-rulings-an-owners-own-website-as-proof-and-osha-names-for-companies-we-hold), "Yes, two AIs must agree").
The change adds the filed name to the company's `trade_names[]` and brings the new plant in at tier C or U. `tasks/<folder>/FILED_NAMES.csv` holds the readings, one line each: `org_id,filed_name,page,quote,verdict,reason,reader_family,reader_date`. The gate asks for exactly two readings of that company and filed name, from two model
families, neither of them the builder's, both `SAME`, dated in the 30 days up to the day the gate runs, and each with a quote of 20 characters or more from a page on the website that the company's record held before the change. Any other verdict on that name, however it is spelled, holds the plant, and so does a file with
a line that cannot be read. The name of a recorded owner, before the change or after it, and a name that another company held or holds, never pass, whatever the legal ending. A new plant of a held company whose OSHA row is in an older form, with no `company_name`, needs a name that the company held before the change. The gate reads the readers' answers and does not open the pages, so the batch saves the pages and its check replays the quotes. A company with no website on its record waits until it has one.
*Both.* The quoted name is the operator's own legal, trade or former name, and no other Atlas company holds it. The street, city, state and ZIP equal the plant's, and the plant holds a valid ZIP. The whole
street line matches, suite included, apart from capitals, periods and the short form of a street word. The plant's `site_type` is `manufacturing_plant` or `hq_and_plant`. The row carries no free text: `notes` is blank
or `Read <date>.`. The filing's age is read from its filing year, never from the quote. The new
records are at tier C or U, and `tier_effect` is `supports_C` or `supports_U` to match. The gate HOLDS a plant at a street where the Atlas holds any other site, open or
closed, in the base or in the PR, and a filing that a row for another plant or company cites. In the base and in the PR, it looks for OSHA's record id, and for the row number beside the same year, in every older citation that says ITA, OSHA's name for these files, in capitals or not, however the digits are grouped. It misses a citation that does not say ITA, such as a bare file name. The gate also HOLDS a filing with an "@", or seven digits with no letter between (a numbered street such as "5925 148th St" aside), in any quoted field, and a street with a web address, a post box or no plain civic number. A row of the company itself counts too, unless the company is new in the PR. The gate does not compare the street in a held company's row with the new plant's, so the reviews must. The new row's record id has two to nine digits and does not start with zero, and the plant's state is a two-letter code in capitals. An older row that gives only
the plant's `establishment_id` names no filing, so only the street test covers it. The gate cannot see OSHA's other filings, so the batch must hold an address where another company files, and a filing whose `establishment_id` a row for another record cites. It must also write the note on other addresses, which the gate does not read.
A new company in Ohio with its own name in the plant field still passes by the older organization rule below, which has no tier or `hq_` test.

**An owner's yearly subsidiary list [v1.24.13]** ([owner ruling 2026-12-27](../DECISIONS.md#2026-12-27--owner-rulings-sec-subsidiary-lists-as-proof-of-ownership-and-how-the-checker-names-itself-to-the-sec), "Yes, no joint
ventures"). Exhibit 21 of an owner's Form 10-K may show that the owner holds a company. The row is `parent` on an organization, class `government_filing`. `source_ref` is the exhibit's own address on `www.sec.gov`, and
`claim_detail` is `parent_org_id <the owner's id>; quote: <one whole line of the list>`: the name, the US state and any share. The gate reads the exhibit and the filing's index page again. All of these must hold: the filer's CIK is
the owner's only `SEC_CIK`, on the base and in the change; the index shows a Form 10-K by that one filer, this page as its Exhibit 21, a filing date no later than the reading, and a period that ended at most 550 days before
`observed_date`; the listed name is the company's legal or trade name, legal ending included (a held name with no ending may gain one); the line shows no mark and no share other than 100 percent; and the page arrives whole, with every cell of
the list holding text and belonging to one line. A page that speaks of joint ventures, affiliates, majority owners, a share other than 100 percent or a company held through another, outside a footnote that opens with a star, a dagger or a bracketed mark, shows no sole owner, so none of its lines count. A list does
not always mark a joint venture, and it can be older than a sale. So the second family's reading in `BINDING_PROOF.csv` must also find no shared ownership and no later sale. A list does not show which subsidiary holds which: the link
goes to the owner that filed it, and only where the base record names no owner, in `parent_org_id` or by another name in `ultimate_parent_name`. It never replaces an owner.

**A page on the owner's own website [v1.24.15]** ([owner ruling 2026-12-28](../DECISIONS.md#2026-12-28--owner-rulings-an-owners-own-website-as-proof-and-osha-names-for-companies-we-hold), "Yes, with a sale check"). Such a page may show that the
owner holds a company, where the company's own website does not. The row is `parent` on an organization, class `own_site`, and `claim_detail` is `parent_org_id <the owner's id>; quote: <words of the page>`. The gate asks for all of these: the Atlas held both
companies before the change; the page is on the website that the owner's record held before the change and still holds; an Internet Archive copy from the two years before `observed_date`; a quote of whole words that prints, word after word, a name the company's record held before the change, and that speaks of no joint venture, part share, stake, shareholder or affiliate;
the company's own website unchanged; and no other owner on the record, before the change or after it. The link never replaces an owner. The second family's reading in `BINDING_PROOF.csv` must find that the page shows ownership now, not a brand it sells or a company it sold, and that the
name on the page is the company's whole name, not the start of a longer one ("Acme Polymer" in "Acme Polymer Coatings").
*What the gate cannot see.* A page can still list a company that was sold, so the batch searches the web for a later sale and a company in between, and keeps what it searched and found. Both reviews look again. Where the company's own record holds a page on the owner's website, the row takes the ordinary own-site route, and the
batch and the reviews apply the same conditions.

**A held plant under the wrong company [v1.24.14]** ([owner rulings 2026-12-28](../DECISIONS.md#2026-12-28--owner-rulings-a-plant-under-the-wrong-company-and-gaps-in-a-checking-script)). A change of `org_id` that puts a plant the Atlas already holds under
another company needs `parent` rows on the plant itself, and two sources may carry them. (A plant that follows its company's record into a join of repeats changes no company.) Both ask that the Atlas held the new company before the change. The plant's street, city and state stay as they were, so a move never swaps one plant for another. Any other government
filing or registry line, alone, no longer passes as `parent` on a plant that changes company.
*The right company's own page.* The row is `own_site`, and `claim_detail` is `org_id <the new company's id>; quote: <words of the page>`. The page is on the website that the new company's record held before the change and still holds. The quote prints
the plant's address: the whole street line, then the city and state, and no other ZIP than the plant's. The change may drop a post office box that had run into the street field, and set the ZIP. An `address` row on the plant may rest on the same page. The two years, the replay and the second family's reading in `BINDING_PROOF.csv` apply as for every
own-site row. No other claim about the plant may use the new company's page in the same change.
*Three OSHA filings in a row.* Where no page of the company can show it, the company's own Form 300A filings for the street may. The plant gets three `parent` rows, one for each of the three latest filing years, with no year missing and no filing cited twice. Each is the company row
above, but `claim_detail` opens with `org_id <the new company's id>` in place of the band, `tier_effect` matches the plant's tier, and `notes` is blank or `Read <date>.`. Each filing's company field is a name that the new company's record held before the change and
that no other Atlas company holds, and the hold signs above are read against the names held before the change too. The street line, city, state and ZIP equal the plant's, before the change and after it. The plant is active, no other site stands at the street, and no row for another record cites the filing. Until September the
newest year may be the year before last, because OSHA publishes a year's filings over the summer.
*What the gate cannot see.* It does not see OSHA's other filings, so the batch must replay every filing at the street for the three years from OSHA's newest file, and must stop where one names the company that the Atlas gives now. A page can be out of date, and a plant sold
after its last filing would show the seller, so for both sources the batch searches for a later sale and both reviews look again. The gate judges rows: a move with no row is for the reviews to refuse.

**Strict filing and registry checks [v1.21.2].** For added or changed `government_filing` and `registry` evidence, a structured
PASS also requires (a) the family's record ID or accepted raw-row locator and, where required, release or reporting period in
`source_ref`, (b) a quoted city that matches the record and a stated ZIP5 that matches any ZIP5 the record holds, (c) a quoted
operator name held as the owning organization's legal, trade or former name, (d) the source class allowed for that family, and
(e) a readable filing date within the last ten years for every family. Organization-grain rows use the PPP rule for locality:
the organization's one active Ohio site, with all its held sites in Ohio, except for a new company on a Form 300A filing (above). Several active sites make the row HELD. For EPA ECHO,
FRS and GLEIF records without a filing date, use the row's `observed_date` as the as-of date. The structured checks run after
the existing match, including street and designators where applicable. The existing proof-replay, filing name-variant and
map-listing admission routes retain their own checks. [Owner rulings](../DECISIONS.md#2026-12-01--strict-filing-gate-defaults).

### 4.14 Relationship records **[v1.6]** (`data/relationships.csv`)

One row per directed relationship between two organization records the
Atlas already holds. The organizations table states identity; this
table states how held identities connect — parentage, succession,
merger, DBA operation, spin-off origin, and non-PIC membership — with
dates and evidence. It exists because the §4.4 columns can each state
only one undated fact per record: `parent_org_id` names one immediate
parent, `successor_org_id` names one successor, and nothing in the
columns can state a DBA relation between two records, distinguish a
merger from an acquisition, carry an effective range, or make a chain
(Eliokem → OMNOVA → Synthomer) traversable as data.

**What this table never does (binding).** A relationship row records
identity history; it never merges, splits, or tombstones anything by
itself. Record creation, merging, and tombstoning happen only through
the AGENTS.md §3 dedupe order and the §5.2 / §5.4 adjudications, in
that order, unchanged by this section. An edge is a *derived view* of
an adjudication that already happened — or, for the table-native types
below, the record of one — never a substitute for it, and never a
reason to create an organization record. **Both endpoints MUST be held
records** (in `organizations.csv` ∪ `ecosystem.csv`, tombstoned
records included — a `closed` / `acquired` / `merged` record is held;
a name with no record is unheld). An unheld endpoint means **no edge**:
the fact waits, carried by whatever field already states it
(`ultimate_parent_name`, a site name, a note), until the endpoint
passes the normal record gate on its own motion — the v1.5
participation posture (§4.12.2) applied to identity.

#### 4.14.1 Fields — one row per directed edge

| Field | Type | v1.6? | Notes |
|---|---|---|---|
| `relationship_id` | string, immutable, `REL-######` | **MUST** | Never reused; allocated at integration only, next-free at application (first allocation `REL-000001`) |
| `from_org_id` | FK → organizations ∪ ecosystem | **MUST** | The subject endpoint; direction per type in §4.14.2 |
| `relationship_type` | enum | **MUST** | `parent_of` \| `successor_of` \| `dba_of` \| `spun_off_from` \| `member_of` \| `merged_into` — exactly one per row. Extensible only by dated revision |
| `to_org_id` | FK → organizations ∪ ecosystem | **MUST** | The object endpoint. `from_org_id ≠ to_org_id` always (V-26) |
| `effective_from` | date, nullable | as evidenced | The date the relationship began (acquisition close, spin date, membership start) **only where a source on the endpoint records states it**. Never the date an edge was minted, and never a tombstone-pass date restated as a corporate date (see the backfill rule for `merged_into`) |
| `effective_to` | date, nullable | as evidenced | The date the relationship ended, where it has ended and a source states it. Empty = current or unknown; the two are distinguished in `notes` when it matters |
| `basis` | string | **MUST** | Short evidence statement: what establishes this edge, in one or two sentences, citing the adjudication (pass, packet, or record note) — e.g. "Derived from ORG-001452.parent_org_id (canonical §4.4 column); PASS 8 set the link; acquisition by ABC Technologies closed 2022-03-02 per the record's description" |
| `source_ref` | string | **MUST** | Pointer to the evidence: the endpoint record(s) and the source on them, or the pass/journal that adjudicated the edge. For generated edges, the generating column + applying pass |
| `created_by` | string | **MUST** | Researcher/agent ID of the applying integrator — edges are minted at integration only, never by a research lane directly |
| `notes` | string | Nice | Chain context, direction caveats (e.g. a dedupe consolidation that is not a corporate merger), deferred-hop notes |

#### 4.14.2 Types and direction conventions (binding)

| Type | Direction (`from` → `to`) | Reading |
|---|---|---|
| `parent_of` | parent → subsidiary | The single directed parent type. "X is a subsidiary of Y" is read as the inverse of the stored `Y parent_of X` edge — **no `subsidiary_of` type exists and none is ever stored** |
| `successor_of` | predecessor → successor | The predecessor record (tombstoned `acquired`) ceased as an independent entity through acquisition and the successor continues its operations (§5.4) |
| `merged_into` | absorbed → survivor | The predecessor record (tombstoned `merged`) was folded into the survivor. Distinguished from `successor_of` by the predecessor's §4.2 status — see the single-source rule |
| `dba_of` | DBA-operating record → legal-entity record | Two **distinct held records** where the `from` record's market identity is a DBA of the legal entity held as `to`. A DBA carried in a single record's `trade_names[]` is **not** an edge (§5.4) |
| `spun_off_from` | spun entity → origin parent | The `from` entity was separated out of the `to` entity (§5.4 spin-offs). Its later sale to a third owner is a separate `successor_of` / parent fact, not this edge |
| `member_of` | member org → association/org it belongs to | Org-to-org membership in a **held** association only. PIC membership is never a `member_of` edge — see the membership rule below |

**The single-source rule (binding).** For parent and successor facts,
the §4.4 columns on organizations.csv are canonical and this table is
a mechanical derivation of them:

- Every non-empty `parent_org_id` on record X generates exactly one
  edge `parent_org_id(X) —parent_of→ X`. Nothing else generates a
  `parent_of` edge, and no `parent_of` edge is hand-edited: a
  correction is made to the column, and the edge regenerates.
- Every non-empty `successor_org_id` on record X generates exactly one
  edge `X —type→ successor_org_id(X)`, where the type follows X's
  `status` mechanically: `acquired` → `successor_of`, `merged` →
  `merged_into`. Reclassifying an edge means re-adjudicating the
  status on the record first; the edge follows.
- Generated edges are recomputed and diffed at each integration pass,
  like the §4.11 rollup: the applying pass regenerates the three
  derived types from the columns and the file must match (V-27).
  `basis` / `source_ref` on a generated edge name the generating
  column and the pass; `effective_from` copies the predecessor's
  `status_date` **only** where that date is a sourced corporate date
  on the record — for the pass-12/13 dedupe consolidations whose
  `status_date` is the tombstone-pass date, `effective_from` stays
  empty and `basis` says so. A consolidation of duplicate records is
  record lineage, and its basis must never be worded as a corporate
  merger of two distinct companies.
- `dba_of`, `spun_off_from`, and `member_of` are **table-native**:
  no column expresses them, so they are authored edges, minted only
  by an integration pass on an adjudicated motion with `basis` +
  `source_ref`. They are never generated, and the generator never
  deletes them.

**Exception — dual-parent joint ventures (named-record, ruling
10A, 2026-10-30).** The single-source rule above assumes one parent.
Chevron Phillips Chemical Company LLC (`ORG-002910`) is owned 50/50
by Chevron Corporation (`ORG-002911`) and Phillips 66 (`ORG-002912`);
neither parent controls it, and a one-parent column value would
misstate the fact. For this record only: `parent_org_id` stays
EMPTY by design, and the two `parent_of` edges (Chevron → CPChem,
Phillips 66 → CPChem, each `effective_from` 2000-07-01 on its own
FY2025 10-K basis) are **authored by hand** as a documented
exception. The edge generator skips this record, and V-27 parity is
computed with CPChem excluded (the validator requires the two
authored exception edges to be present and excludes them from the
column-parity set). This exception is named-record-only and does
not generalize: any future dual-parent JV requires its own owner
ruling and its own named exception here before an edge is authored.

**Second dual-parent exception — LACC (owner battery B5,
2026-10-31) **[v1.7.2]**.** LACC, LLC (`ORG-004202`) is owned
50/50 by Lotte Chemical USA Corporation (`ORG-004623`) and
Westlake Corporation (`ORG-003067`); neither parent controls it,
and a one-parent column value would misstate the fact. For this
record only: `parent_org_id` stays EMPTY by design, and the two
`parent_of` edges (Lotte Chemical USA Corporation → LACC, Westlake
Corporation → LACC, each `effective_from` 2022-03-15 — the date
the 50/50 state was reached, per Westlake Corporation's FY2023
Form 10-K, Note 9) are **authored by hand** as a documented
exception. Westlake's membership is held through its wholly-owned
subsidiary Eagle US 2 LLC; the edge is authored at the group grain
named in the B5 ruling and the intermediation is disclosed in the
edge's basis. The edge generator skips this record, and V-27
parity is computed with LACC excluded (the validator requires the
two authored exception edges to be present and excludes them from
the column-parity set). This exception is named-record-only and
does not generalize: any future dual-parent JV requires its own
owner ruling and its own named exception here before an edge is
authored.

**The membership rule (binding).** PIC membership is governed by
§4.10 and recorded in `data/members.csv`; `members.csv` stays the
membership record for PIC, full stop. No `member_of` edge ever states
PIC membership — among other reasons, PIC itself holds no org record
(the Greater Akron Chamber record is its host, not PIC), so such an
edge would have no honest `to` endpoint. `member_of` is reserved for
membership in a held association or body (an ecosystem
`trade_association` record, a standards body, a consortium) where a
sourced membership fact exists outside the PIC system. At v1.6 birth
the Atlas holds no such sourced facts, so `member_of` ships with
**zero rows** — a scoped, dormant type, not a backfill target.

**`member_of` dormancy — association-scoped reversal (owner ruling
2026-10-30, events-pass battery item iii).** The v1.6 ruling kept the
`member_of` type dormant because no association-membership facts existed
to mint from. They exist now: the 2026-10-30 roster harvest produced 245
directory-sourced facts (241 distinct organization × association pairs,
190 companies × 15 associations), each from the association's own member
directory (directory class, supports_B), snapshot-dated 2026-10-30. The
241 pairs are minted as authored `member_of` edges (from = member
organization, to = association; `basis` = the association's own
directory, snapshot-dated 2026-10-30; `effective_from` is empty — a
snapshot observes membership, it does not date its start, and §4.14.1
admits that field only where a source states the start; `source_ref` =
the directory URL). **Scope limit:** the reversal covers association
membership only. PIC membership is explicitly excluded and remains
governed by `data/members.csv` under §5.1; no `member_of` edge names
PIC/GAC as its association. **Refresh obligation:** membership churns
annually; the minted set is refreshed by re-running the harvest and
diffing — a name disappearing from a later directory annotates the edge
(§4.12.2 refresh-diff posture by analogy), it does not silently delete
it. V-27 parity does not generate `member_of` (authored class); V-27
checks its endpoints resolve, as for all authored types.

**Renames and same-record DBAs are not edges (binding).** A rebrand or
true legal rename with no ownership change is one record (§5.4):
`legal_name` updated, former names in `trade_names[]`. A DBA adopted
by a record is the same shape. Neither mints an edge, and no
`renamed_to` type exists — a name is not an organization, and an edge
needs two held endpoints. If a rename ever produces two held records
through a §5 adjudication, that adjudication — not this table —
decides what edge, if any, states it.

**Chains.** Edges compose: a chain is read by following `to_org_id`
into the next edge's `from_org_id` (Eliokem `successor_of` OMNOVA,
OMNOVA `successor_of` Synthomer). No transitive edges are stored —
the direct hop is the only fact asserted, and a hop whose endpoint is
unheld is simply absent, leaving the chain visibly broken rather than
silently bridged.

---

### E.1 Worked example for §4.14 — the DuPont / Qnity fence (insert after the both-endpoints-held paragraph)


> *Worked example — the DuPont / Qnity fence.* DuPont de Nemours'
> separation of its electronics business as Qnity is exactly the kind
> of fact this table exists to state — a `spun_off_from` edge with a
> spin date and a source. It is **not** stated at v1.6. Qnity holds no
> Atlas record, and DuPont's org grain itself is fenced by owner
> ruling (its Atlas presence is plant-grain records whose notes carry
> "parent structure pending owner decision"), so neither endpoint is
> available in the form the edge would need. The seed for this pair is
> therefore zero edges, deliberately: the fence governs, and an edge
> born inside a fence would be an adjudication smuggled in as data.
> The edge mints in the first pass after the fence lifts and both
> records are held through the normal gate — at which point it is a
> table-native authored edge under §4.14.2, with the spin date as
> `effective_from` and the separation source as `source_ref`.

#### 4.14.3 Distributor line offers **[v1.21.3]** (`data/line_offers.csv`)

Owner ruling 2026-12-01 13:31, item 1. A held distributor's public line card
may establish a dated `offers_line_from` observation about a named producer.
The observation concerns an offer as stated. Stock, site availability,
authorization and transactions each require their own evidence. Store these
observations in a separate table so a quoted outside producer can appear
without an Atlas ID. The identity history in `relationships.csv` keeps its
two-held-endpoint rule.

| Field | Requirement |
|---|---|
| `offer_id` | Immutable `OFFER-######`. Allocate above the table maximum at integration. |
| `from_org_id` | Required FK to a held distributor in the organization shards. The source must show its distributor role. |
| `to_org_id` | FK to a held producer in organizations or ecosystem, when a unique exact held name or domain matches. Otherwise blank. |
| `producer_name_quoted` | Required verbatim producer name, including for a held producer. An outside name creates no organization. |
| `line_quoted` | Required verbatim named lines grouped on the pair, separated with semicolons when there is more than one. |
| `territory_quoted` | Verbatim territory explicitly attached to the offer, or blank. |
| `evidence_id` | Required FK to one organization-grain evidence row on the distributor, with `claim_type=offers_line_from`, `source_class=own_site`, `tier_effect=supports_U`, and `claim_detail` of the form `offers_line_from; quote: <verbatim excerpt>`. |
| `observed_date` | Required ISO calendar date, equal to the evidence observation date. |
| `created_by`, `notes` | Integrator and packet label required. Notes optional. |

V-70 requires one row per distributor–producer pair and one offer per
evidence row. Producer identity is the held ID when available. A repeated
quoted producer name on the same distributor also counts as a duplicate,
ignoring case and spacing. The excerpt includes the named producer and
each line or territory carried on the row. Both readers must find the
association stated. Use the §4.13 proof against the §4.22 Wayback `id_`
capture. If the gate cannot replay the evidence, it holds the row. This
claim does not establish the distributor's verification tier or a
process, market or other organization field.

### 4.15 Capability records **[v1.6]** (`data/site_capabilities.csv`)

One row per (site × capability): a dated, sourced claim that **this
site** works in a material, runs a process, or ships a product form,
from the governed vocabulary in §3.6. (The file name is the layer's
name — the *org capability view* is what consumers read; the rows are
site-grain, below.) This layer exists because `processes[]` /
`materials[]` tags carry record-level provenance of mixed class,
including directory assignments; a capability row may rest only on
the company's own disclosure or a government filing, so it can be
trusted at face value in a way a tag cannot.

| Field | Type | v1.6? | Notes |
|---|---|---|---|
| `capability_id` | string, immutable, `CAP-######` | **MUST** | Never reused; allocated at integration only, next-free at application (first allocation `CAP-000001`) |
| `site_id` | FK → sites | **MUST** | The PRIMARY grain. A capability is a fact about a physical site |
| `org_id` | FK → organizations ∪ ecosystem | **MUST** | The site's parent, carried for query convenience. It is **not** independent data: it must equal `sites[site_id].org_id` (validator V-31). A site re-pointed to a new parent (§5.5) takes its capability rows' `org_id` with it at the same pass |
| `capability_type` | enum | **MUST** | `material` \| `process` \| `product_form` |
| `term` | §3.6 vocabulary | **MUST** | Valid only for its `capability_type` (§3.6 table); validator V-30 enforces the pairing |
| `provenance` | enum | **MUST** | `company_disclosed` \| `government_filing` — **only these two, by construction** (see the PMIR rule below) |
| `source_ref` | string | **MUST** | The specific source: URL of the company's capability/products page, or the filing's identity (form, filer, period, item — e.g. "10-K FY2025, Item 1", "FRS facility record <id>") |
| `observed_date` | date | **MUST** | The date the source was read / the filing's period end. A capability is a claim as of this date; the layer keeps no `last_verified` — refresh mints a new row only when the claim changes, and notes the supersession |
| `withdrawn_date` **[v1.6]** | date, nullable | as applicable | The date the source withdrew the claim, where it has. Empty means no recorded source withdrawal. See `review_status` for availability. Withdrawn rows are never deleted and are excluded from the rollup view (owner ruling 2026-10-30) |
| `created_by` | string | **MUST** | Researcher/agent ID, as everywhere |
| `notes` | string | Nice | Grain or scope qualifiers ("compounding is toll-only at this site"), supersession history, queue cross-references |
| `review_status` **[v1.23.0]** | enum, nullable | as applicable | Blank or `review_hold`. A hold blocks live use pending site-specific proof. Give the reason in `notes`. |

**Review holds [v1.23.0, owner decision 2026-12-11].** A capability
is live only when both `withdrawn_date` and `review_status` are empty.
A review hold records a gap in support for a particular claim. It says
nothing about whether the plant has the capability. Keep the ID, key,
source, original date and creator. Correct unsupported assertions in
the notes, retaining the reason. A review hold leaves the withdrawal
date alone. Missing cells and unknown status values are errors.

A held row reserves its key under V-31. Exclude it from ordinary lookups,
linked lists, views, program matching, public counts and releases.
The canonical CSV and the raw local SQLite table retain the history.
To lift the hold, supply a direct, dated source tying the capability
to that site in a reviewed change to the same ID and key. Record the
new source, provenance and observation date and the supersession in
the notes. Clear the hold only with that correction. Do not copy a
hold to independently sourced tags or other rows.

For a held claim, `company_disclosed` on a 10-K identifies the author
of the filing. It gives the disputed capability no support. The EDGAR
evidence transport rule in §4.13 remains specific to evidence rows.

**The provenance rule (the PMIR rule, binding).** Platform
categories and directory assignments are **forbidden** as capability
provenance — there is no enum value that admits them, so the
exclusion is structural, not a reviewer habit. Origin: pass 12's
PMIR close-out, where a Google Places primary category ("Plastic
Fabricator") asserted a plastics capability that the company's own
site refuted in full; the category was a discovery lead mistaken for
a scope fact. A directory or platform statement may *route* a
harvester to a company's own page; the row is minted only from what
that page (or a filing) says. §2.1's NAICS doctrine is the same rule
in its older form.

**Classification of the two values.** Authorship decides, the
channel does not. `company_disclosed` = the company states it: its
own website/capability statement, its SAM.gov registration, **its
SEC filings — a 10-K Item 1 business description is the company's
own disclosure that happens to travel through EDGAR**, exactly as a
SAM.gov registration *by the company* is `company_disclosed` under
§2.1. `government_filing` = a government record states it: an
FRS/TRI facility record's program description, a state incentive or
permit filing, an agency directory entry written by the agency.
A vendor or directory repeating either is neither — it mints no row.

**Grain rule (the Parker rule applied to capabilities).** Evidence
is attributed to the grain it actually names. A disclosure that ties
a capability to a site (the site's own location/capabilities page, a
filing naming the plant) mints a row for that site. An org-level
disclosure (a 10-K Item 1 segment description, a corporate
capabilities page naming no plant) mints **nothing** by itself: it
waits in the harvest packet until site-level evidence ties the
capability to a specific held site. A diversified parent's
capability is never smeared across its sites — that is the §1
Parker Hannifin split, restated for this layer.

**The org view is derived, never stored.** An organization's
capabilities are the rollup of its sites' rows (SQLite view
`org_capability_rollup`, §4 of the applying instructions). There are
no org-grain rows, no org backfill, and a capability with only
org-level evidence has no representation in this table until the
grain rule is satisfied — its absence asserts nothing (§4.8's
guarded-no-hit doctrine).

**Dedupe.** One row per (`site_id`, `capability_type`, `term`), including held or withdrawn claims:
a second source for the same claim strengthens `notes` /
`source_ref`, it does not mint a twin (validator V-31). If a claim is withdrawn by its source, the row is not deleted: `withdrawn_date` records the withdrawal date (owner ruling 2026-10-30: the column ships at birth), `notes` records the circumstances, and rows with a `withdrawn_date` are excluded from the org rollup view.

**Backfill posture.** The table is born **empty** except the bounded
transform specified in the applying instructions (§5.1 of this
prep): existing §3 tags convert only per-record, integrator-
adjudicated, where the carrying record's own sources support
`company_disclosed` / `government_filing` provenance for that tag.
No bulk conversion, at any tier — a record's `verification_tier` is
the tier of its weakest must-have field (§4.1) and says nothing
about a given tag's provenance.

---

### 4.16 Reference codes **[v1.7]** (`data/ref_codes.csv`)

The governed code universe. One row per (system × code): a code
the Atlas recognizes, its official title, and its role. This table
is reference data — it asserts facts about classification systems,
never about companies.

| Field | Type | v1.7? | Notes |
|---|---|---|---|
| `ref_code_id` | string, immutable, `RC-######` | **MUST** | Never reused; allocated at integration only |
| `code_system` | enum | **MUST** | `NAICS` \| `SIC` \| `CIP` \| `CPC` \| `HS` \| `OPENALEX` |
| `code_value` | string | **MUST** | The code as the system prints it (`326199`, `3089`, `14.3201`, `C08`, `39`, `2507`). Unique with `code_system` (V-39) |
| `code_title` | string | **MUST** | The system's own title for the code, verbatim where the system publishes one |
| `code_level` | string | **MUST** | The code's rung in its system (`industry`, `subsector`, `chapter`, `class`, `subfield`, `program field`, …) |
| `vintage` | string | **MUST** | The edition the title is read from (`NAICS 2022`, `SIC 1987 / EDGAR filer SIC`, `CIP 2020`, `HS 2022`, …). Codes are versioned facts; a title from the wrong vintage is a wrong title |
| `polymer_bound` | enum | **MUST** | `true` \| `false`. `true` = the code lies inside the polymer bound of its system (the awesome-cluster-data doctrine: *the sources generalise, the bounds do not* — NAICS 3252/3255/326, CIP 14.3201 et al., CPC C08, HS 39/40, OpenAlex 2507 are the seeded bounds). A row may be seeded with `false` solely so a stated code on a held record is representable (see the seed note) |
| `atlas_signal` | enum, nullable | NAICS rows | The §2.2 signal (`P` \| `S` \| `X`) for NAICS codes in the §2.2 map; empty for other systems |
| `status` | enum | **MUST** | `active` \| `superseded` (tombstone pattern: a code retired by its system stays, marked, so old assignments keep resolving) |
| `notes` | string | Nice | Bound provenance, discrepancy flags, seed rationale |

**Seed (at application).** NAICS: the §2.2 polymer map's 325/326
codes plus the three category bound rows (3252, 3255, 326). SIC:
the polymer 28xx/30xx universe, the EDGAR general variants
(2800/2820/2890/3050/3060/3080), and — flagged
`polymer_bound=false` — every further SIC a held org's EDGAR filer
actually states (2670, 2911, 3290, 3350, 3674, 3829 at seed time),
because an assignment's FK must resolve and a stated code must be
representable even when it is not a polymer code. CIP: the three
readme codes (14.3201, 40.0507, 15.0607) — the DECISIONS files of both awesome repos name only 14.3201,
but the owner ruled the readme's three-code set the Atlas bound
(2026-10-30, Q3); the seed rows carry the discrepancy in their
notes as the historical record. CPC C08, HS 39, HS 40, OpenAlex
2507: bound rows only.

**Bounds are not assignments.** A `polymer_bound=true` row at a
category level (NAICS 326, CPC C08, HS 39) defines the system's
polymer perimeter for discovery; it is never written onto a
company, program, or site record.

### 4.17 Code concordance **[v1.7]** (`data/ref_code_map.csv`)

The published many-to-many mapping between code systems, at birth
SIC↔NAICS (U.S. Census Bureau SIC–NAICS concordance). **Reference
only.** Its sole lawful uses: choosing which stated sources to
check, translating a *question* between systems ("which NAICS
codes correspond to SIC 3089, so we can look for stated NAICS
evidence?"), and auditing coverage of the code universe. It is
never a derivation path (§2.4): no record code is minted,
sharpened, translated, or backfilled from a row of this table,
and a concordance is never citable as an assignment's source
(V-43 errors on the shape).

| Field | Type | v1.7? | Notes |
|---|---|---|---|
| `map_id` | string, immutable, `RM-######` | **MUST** | Never reused; allocated at integration only |
| `from_system` / `from_code` | enum / FK → ref_codes | **MUST** | The pair (`from_system`, `from_code`) must resolve in `ref_codes.csv` (V-40) |
| `to_system` / `to_code` | enum / FK → ref_codes | **MUST** | Same resolution rule; `from` ≠ `to` |
| `relation` | enum | **MUST** | `exact` \| `broader` \| `narrower` \| `partial_overlap` — read in the from→to direction. Most SIC↔NAICS pairs are `partial_overlap`; an `exact` claim is a concordance fact and must match the published Census bridge |
| `map_source` | string | **MUST** | The published concordance the pair is read from, with vintage |
| `notes` | string | Nice | Split/merge commentary from the source concordance |

General-variant SICs (2820/3050/3060/3080 and their class) carry
`broader` rows to their specific children's NAICS counterparts;
top-general variants (2800/2890) and observed-adjacent codes carry
**no** map rows at birth — a general code with no honest bridge is
left unbridged rather than given a decorative one.

### 4.18 Code assignments **[v1.7]** (`data/code_assignments.csv`)

One row per (record × stated code): the only place a v1.7 code
attaches to a record. Born seeded with EDGAR-stated SICs for held
organizations (§4.18 seed note). Organization grain at birth;
site and program grains are later increments, not implied by this
table's existence (programs already carry `cip_code` natively
under §4.11 — §4.18 does not duplicate it; see Q4).

| Field | Type | v1.7? | Notes |
|---|---|---|---|
| `assignment_id` | string, immutable, `CA-######` | **MUST** | Never reused; allocated at integration only |
| `org_id` | FK → organizations ∪ ecosystem | **MUST** | The record the code is stated for |
| `code_system` / `code_value` | enum / FK → ref_codes | **MUST** | The pair must resolve in `ref_codes.csv` (V-41) |
| `role` | enum | **MUST** | `primary` \| `secondary` — the stating source's own grain (a filer's header SIC is its primary) |
| `source_type` | §2.1 enum | **MUST** | For SIC: `company_disclosed` \| `government_filing` only at birth; `researcher_inferred` is an error for any system in this table (V-42) — this table records stated codes, and §2.1's inferred NAICS continue to live on the org/site rows where they were born |
| `source_name` | string | **MUST** | The stating source (`SEC EDGAR submissions (filer SIC)`, `SAM.gov registration`, `10-K FY2025 Item 1`, …). Naming the concordance or `ref_code_map` here is an error (V-43) |
| `source_ref` | string | **MUST** | The specific artifact: filing/CIK, registration, or URL |
| `stated_title` | string, nullable | Nice | The title as the source prints it, where it differs from the ref_codes title |
| `observed_date` | date | **MUST** | The date the stating source was read / the filing's date |
| `created_by` | string | **MUST** | Researcher/agent ID, as everywhere |
| `notes` | string | Nice | Grain qualifiers, family/filer notes, conflict flags |

**Grain rule (filer families).** EDGAR families file through many
registrants (co-registrants, subsidiary filers) that all carry the
family's SIC. An org matched to several filers mints **one**
`primary` assignment — from the operating filer the dedupe names —
and the remaining filers' stated SICs are corroboration recorded
in `notes`/evidence, not parallel primaries. Where filers matched
to one org state *differing* SICs, the packet is conflict-flagged
and nothing mints until the dedupe is re-adjudicated: differing
stated SICs against one org are a dedupe symptom first and a code
fact second. A second `primary` is never minted; a genuinely
distinct second stated code mints as `secondary`.

**Supersession.** When a `ref_codes` row is marked
`superseded`, the superseding pass annotates every affected
assignment in the same pass (the §4.15 withdrawn-row
pattern); an assignment left pointing at a superseded code is a
validation error (V-41) the superseding pass must resolve as
it lands. (Owner ruling Q7, 2026-10-30.)

**Seed (at application).** The EDGAR majors substrate: 103 CIKs ×
held-org matches = 109 packet rows over 71 distinct orgs
(`staging/working/schema-v17-codes/seed_code_assignments.csv`),
every SIC grep-verified against the filer's EDGAR submissions
extract (103/103 exact; the 13 SIC mentions in the lanes' screen
prose all corroborate the extract values; **zero phantoms** — no
assignment rests on verdict prose). 53 rows are multi-filer
corroboration under the grain rule; 15 rows across 6 orgs are
conflict-flagged and mint nothing at birth; 3 rows sit on
org-grain-fenced records (DuPont ORG-000042, Qnity ORG-000533,
Rohm & Haas ORG-002730) and are held out of the seed pending the
fence's own disposition (Q5). Expected birth population after the grain rule and flags: **61
`primary` assignments** as applied in integration pass 19 (the
draft's 62, less the ORG-001060 dormant-registrant row held at
freeze, and with the CIK 0001423221 row re-keyed from ORG-001618
to the Quanex parent ORG-003939 created in the same pass; 71
packet orgs − 6 conflict orgs − 3 fenced orgs − the 1 dormant
row; the conflict and fenced sets are disjoint). The 53 multi-filer rows collapse to their org's single
primary — the remaining filers' stated SICs ride as corroboration
in `notes`/evidence, not as parallel primaries — and no
`secondary` mints at birth (the only orgs with differing stated
SICs are exactly the 6 conflict orgs, held out).

**Relation to existing code fields.** The org/site `naics_*`
columns (§4.4/§4.5) are unchanged and remain the NAICS of record;
v1.7 does not migrate them. `code_assignments` at birth carries
SIC only. Whether stated NAICS from filings later join this table
(dual-carriage vs migration) is Q4 — not decided by this revision.

### 4.19 Equipment records **[v1.9]** (`data/equipment.csv`)

One row per instrument, pilot line or named testing service that a host lists on its own pages. It answers the industry
question "where can I get this made, tested or characterised?". Hosts are organizations or ecosystem records: universities,
laboratories, consortia and testing companies.

| Field | Type | v1.9? | Notes |
|---|---|---|---|
| `equipment_id` | string, immutable, `EQP-######` | **MUST** | Never reused; allocated at integration only |
| `host_org_id` | FK → organizations ∪ ecosystem | **MUST** | The organization that operates the equipment |
| `site_id` | FK → sites, nullable | Nice | Where the host has site rows; it must be a site of `host_org_id` (V-52) |
| `program_id` | FK → programs, nullable | Nice | The center or lab-facility program that runs it, where the host's page says so |
| `name` | string | **MUST** | As the host's page names it, e.g. "Capillary rheometer" or "Maximum Bubble Pressure / Cavitation Rheometer" |
| `equipment_class` | §3.7 | **MUST** | Exactly one class |
| `access_mode` | enum | **MUST** | `fee_for_service` · `collaboration` · `member_access` · `internal_only` · `not_stated`, as the page states it; otherwise `not_stated`. **[v1.24.11]** A commercial lab whose own page offers testing to customers is `fee_for_service`, even where the page shows no price (owner ruling 2026-12-27). Every other host still needs a stated fee, rate or quote |
| `source_ref` | URL | **MUST** | The host's own page that lists the equipment. An aggregator URL is not admissible |
| `observed_date` | date | **MUST** | When the page was read |
| `withdrawn_date` | date, nullable | as applicable | When the page stopped listing it. Rows are never deleted |
| `created_by` | string | **MUST** | As everywhere |
| `notes` | string | Nice | Model or specification as the page states it, booking route, and the reason for an `other` class |

**Rules.** The host is the operator, never a vendor or manufacturer. No contact data is recorded: booking routes are
named, not copied. A (host, name) pair is unique (V-52).

### 4.20 People engagement records **[v1.9]** (`data/people_engagement.csv`)

One row per (person × engagement mode) that the person's own public page, lab page, or the institution's page about them
states.

| Field | Type | v1.9? | Notes |
|---|---|---|---|
| `engagement_id` | string, immutable, `ENG-######` | **MUST** | Never reused |
| `person_id` | FK → people | **MUST** | |
| `mode` | enum | **MUST** | The §4.11 `engagement_modes` set plus `consulting`: `research_collaboration` · `student_projects_capstone` · `internships_coops` · `testing_characterization_access` · `lab_facility_access` · `licensing_tech_transfer` · `training_seats_open_enrollment` · `customized_employer_training` · `consulting` |
| `source_ref` | URL | **MUST** | The public page that states it. No email-bearing URL (V-53) |
| `observed_date` | date | **MUST** | |
| `withdrawn_date` | date, nullable | as applicable | |
| `created_by` | string | **MUST** | |
| `notes` | string | Nice | The page's own words, in 25 words or fewer |

**Rules.**
- A mode is recorded only where it is stated, never inferred from seniority, patents or grants.
- An aggregator's availability label (for example the Ohio Innovation Exchange's "Availability: Industry Projects") is a lead
  to look for the statement on the institution's own page. It is never the source.
- Removal on request is honored at the next pass, as for §4.9.

### 4.21 Person identifier link table **[v1.10]** (`data/people_identifiers.csv`)

Registry identity for people is recorded **once**, in its own table,
on the §4.8 pattern — instead of as a column on `people.csv` (whose
field set is pinned, §4.9) or as rows in `registry_links.csv` (whose
grain is the organization: its `org_id` key resolves to organizations
∪ ecosystem, and a person is neither). One row per (person, identifier
type, identifier); multi-value by design — identifiers are never
collapsed to one. The table is born empty at this revision: rows are
minted by lanes that stand in front of the identifier, never
speculatively and never in bulk from a name match.

| Field | Type | Notes |
|---|---|---|
| `person_id` | FK → people | **MUST** |
| `identifier_type` | enum | `ORCID`, `GOOGLE_SCHOLAR`, `WOS_RESEARCHER_ID`, `GITHUB` (extensible only by dated revision) |
| `identifier_id` | string | Verbatim as the registry carries it (ORCID iDs with their hyphens; the final character may be the `X` check character) |
| `match_basis` | string | How the match was established, e.g. `orcid_on_institution_page`, `orcid_record_employment_match` — a guarded no-hit is never recorded as a negative fact |
| `as_of` | date | The date the registry record was retrieved/verified |

**ORCID [v1.10] (owner ruling 2026-11-04).** The ORCID iD is the
identifier a researcher publishes for attribution; it is a public
professional identifier, not contact data, and §4.9's privacy
discipline is unchanged (removal on request is honored at the next
pass, as for the people record itself). A row is minted **only on an
exact iD match**: the iD itself — published on the institution page
or profile §4.9 already cites, or carried by an ORCID public record
whose name and current employment match the record's
`institution_org_id` — is the match, recorded in `match_basis` in the
established style. A name resemblance, however strong, never mints a
row; name matching is how a candidate is *found*, the shared iD is
how it is *linked* — the §4.8 guarded-no-hit doctrine, at person
grain. An ORCID iD identifies exactly one person: the table carries
**one row per identifier value**, and a second people record claiming
the same iD is a dedupe alarm (the records are presumptively the same
person), resolved as a record merge — never as a second link row.
Validator V-54 enforces the field set, the FK, the enum, the ORCID
shape, and the one-row-per-value rule.

**Google Scholar, ResearcherID, GitHub [v1.13.1] (owner rulings
2026-11-12).** Three further researcher-published identifier types join
the table, each minted only on its own exact-match basis, recorded in
`match_basis`; the one-row-per-value dedupe alarm applies to all types.
`GOOGLE_SCHOLAR` (the profile's user ID) mints only where the profile
is linked from the institution's own page for the person, or where the
profile carries the exact name, a stated affiliation equal to the
record's institution, and a verified email at that institution's
domain; harvest is opportunistic in passes that already stand in front
of the page — never a bulk sweep. `WOS_RESEARCHER_ID` mints on the
institution-page basis (the ID published on the institution's page for
the person, or a Web of Science record whose name and current
employment match). `GITHUB` mints for the computational subset only:
the profile itself states the person's name and their institution.
Declined at the same sitting, with reasons recorded in the P2 packet:
ResearchGate (auto-created unclaimed profiles fail the
researcher-published test; an institution page linking one may ride in
`sources` only), Scopus Author ID, Semantic Scholar and OpenAlex
author IDs (algorithmically assigned — OpenAlex remains discovery
only), LinkedIn (contact-data line), ISNI and Wikidata. CV PDFs are
sources, not identifiers.

**Name match — the given-names record shape [v1.13] (owner ruling
2026-11-12, S5).** Some ORCID records carry the person's full name in
given-names with family-name empty (a data-entry variant; the exact
recorded name may also appear in the record's other-names). That shape
counts as a name match when the record's current employment matches
the person's `institution_org_id` — the shared iD and the employment
leg, not the name field's internal split, carry the link.

### 4.22 Evidence archive links **[v1.11]** (`data/archive_links.csv`)

The file is named outside the `evidence_*.csv` shard pattern on purpose: it is not an evidence shard.

A Wayback Machine capture of the page an evidence row cites, made when the row is minted, so a later audit can read
what the integrator read. Owner battery B-ARCHIVE, 2026-11-04, ruled as an `archive_ref` evidence column; stored as this
side table by owner ruling 2026-11-05 so that no existing evidence row or builder header changes.

| Field | Type | v1.11? | Notes |
|---|---|---|---|
| `evidence_id` | FK → §4.13 `evidence_id` | **MUST** | One row per archived evidence row; an evidence row has at most one archive link |
| `archive_ref` | URL | **MUST** | `https://web.archive.org/web/<14-digit timestamp>/<the cited URL>` |
| `captured_at` | date | **MUST** | ISO date the capture was made |
| `created_by` | string | **MUST** | Who made the capture |

A provenance aid only: an archive link never changes the evidence row's source class, tier effect or claim, and a
missing link asserts nothing. Append-only, like §4.13. Validator V-59 enforces the field set, the FK, the archive URL
shape, that the capture is of the page the evidence row cites (`source_ref`, ignoring scheme, `www.` and a trailing
slash), the date and one row per evidence id.

**Archive at capture [v1.17] (owner ruling 2026-11-20).** The table was born a provenance aid — a missing link
asserted nothing — and the archive top-up passes have been chasing captures for rows minted long before. From this
revision the capture is part of the minting act: an evidence row allocated an ID **above EVD-400501** (the tree-wide
maximum when this revision was adopted; every later row is post-rule by construction) whose `source_ref` is an
http(s) URL must carry its `archive_links` row in the same PR that mints it. A named-source citation (a registry
record keyed by an identifier, a filing) has no page to capture and is exempt. Validator V-66 enforces presence
(V-59 continues to enforce that the capture is of the cited page); there is no baseline — no row above the threshold
exists at adoption, so any violation is new. For rows at or below the threshold the old posture stands: a missing
link asserts nothing, and the top-up passes continue as backlog work.

### 4.23 IPEDS completions reference layer **[v1.14]** (`data/ipeds_*.csv`)

**Owner ruling 2026-11-18** ("Into the Atlas"): the federal layer of polymer-programs-db moves into this repository. It
answers where polymer, plastics and materials degrees are taught in the United States and how that has changed since
1991. The layer is **reference data**, like coordinates (§1): never evidence, never an input to a verification tier,
and never hand-edited.

- **Generated.** `scripts/ipeds_build.py` derives the three tables from `data/ipeds/raw_ipeds_national.json`, which is
  the record. `scripts/ipeds_fetch.py` (the Urban Institute Education Data API) and `scripts/ipeds_fetch_nces.py` (NCES
  complete data files) refresh it. Validator V-63 refuses any table that differs from a fresh derivation.
- **Six CIP codes.** Polymer: 14.3201, 40.0507, 15.0607. Materials: 14.1801, 40.1001, 40.1002. 40.0510 is forensic
  chemistry and is excluded. No rubber CIP exists; rubber is taught inside 14.3201 and 15.0607.
- **Years** are labelled by the fall of the academic year: 2023 means awards conferred July 2023 to June 2024 (NCES file
  C2024_A). The build refuses a hole, a label clash, an out-of-order map, or a quarantined 2020 that no longer repeats
  2019 (`scripts/test_ipeds_year_labels.py`).
- **A program** is one (institution, CIP, award level) observed in any year. IPEDS counts completions, not programs, so
  programs are enumerated from the union of all years. Certificate levels re-coded in 2020 are mapped onto the post-2020
  codes so that one certificate stays one program.

| Table | Key | Fields |
|---|---|---|
| `ipeds_institutions.csv` | `unitid` | `unitid`, `name`, `state`, `city`, `sector`, `control`, `url`, `closed_after` |
| `ipeds_programs.csv` | `program_key` = `<unitid>-<cip>-<award level>` | `program_key`, `unitid`, `cip`, `cip_title`, `cip_group` (polymer \| materials), `award_level`, `award`, `level`, `first_year`, `last_year`, `years_seen`, `total_awards`, `status` |
| `ipeds_completions.csv` | (`program_key`, `year`) | `program_key`, `year`, `awards` |

**Certificates.** One certificate level per canonical code keeps a program continuous across the 2020 re-coding: pre-2020 code 1 and post-2020 codes 30 and 31 merge as "under 1 year", codes 2, 3 and 32 as 1-2 years, and codes 5, 6 and 33 as 1-4 years. The `award` label names the merged codes. `closed_after` is the Urban directory year (as served) in which a no-longer-listed institution last appears.

`status` is derived. It is `active` if the last year with completions is the final year of the series, `ended` if
completions stopped two or more years earlier, and `unclear` for the year in between. **`ended` does not mean closed.**
A program can lapse in IPEDS and still run, so a catalog check comes before any closure claim.

**Join to the Atlas** on `unitid` = `ecosystem.ipeds_unitid` (or a §4.8 `IPEDS_UNITID` registry link). The layer
carries no `org_id`, so an Atlas change never forces a rebuild.

**Quoting.** Any count from this layer goes with this caveat: it counts only programs that institutions chose to file
under these CIP codes. Programs filed under chemistry, chemical engineering or general engineering codes are invisible,
non-degree training is out of scope, and 2024 is missing. It is a floor, not a census. The reading guide and the
corrections log are in `docs/IPEDS.md`.

### 4.24 Per-value basis **[v1.20.0]** (`data/value_basis.csv`)

**Owner rulings 2026-11-24 10:29.** Some published process and market values rest on a bound evidence row that names the
value and a page but saves none of the page's words. Under "publish only what's stated" (DECISIONS.md, 2026-11-24) those
values stay public, each with a label that says how well it is supported. This table is where the label lives.

- **Generated, never authored.** A script derives every row from the evidence rows (§4.13) and the stored pages the rows
  cite. Nobody edits the table by hand. Like §4.23, it is reference data: never evidence and never an input to a
  verification tier. **[v1.20.1]** The generator is `scripts/value_basis.py`; validator V-69 fails when the table differs
  from a fresh generation, naming the defect (a value a bound row names with no row; a row for a value the record does
  not hold; a duplicate key; a basis that is not what generation gives, including a `stated` the evidence cannot back).
  Every published `processes[]` and `markets_served[]` value on an organization or site row has exactly one row.
- **Scope.** `processes[]` and `markets_served[]` values on organizations and sites (ecosystem rows carry neither column), and the
  `street_address` of sites. **[v1.20.1]** Only `processes` and `markets_served` rows are generated now; `street_address`
  rows (basis `map_listing`) arrive with the §4.13 map-listing route.

| Field | Type | Notes |
|---|---|---|
| `record_table` | enum | `organizations` \| `sites` |
| `record_id` | FK | As §4.13 |
| `field` | enum | `processes` \| `markets_served` \| `street_address` |
| `value` | string | The controlled-vocabulary token for `processes` and `markets_served`; empty for `street_address` (one street per site) |
| `basis` | enum | The closed vocabulary below |
| `evidence_id` | FK → §4.13 | **MUST, except** that **[v1.20.1]** it is empty for a `not_yet_checked` row whose value no bound row names. Otherwise the evidence row that decides the basis: for `not_yet_checked`, the bound row that names the value and a page (the value's own record's row before an organization's) |
| `basis_date` | date, nullable | The date of the read that set the basis; empty for `not_yet_checked` (no read has run) |

Key: (`record_table`, `record_id`, `field`, `value`). One row per key.

| `basis` | Meaning | Public display |
|---|---|---|
| `stated` | The page, read against a bound row, states the value in its words (a row that already holds the quote, or a re-read of the stored page) | Shown, label "stated" |
| `filing` | A `government_filing` row states it | Shown, label "from a filing" |
| `implied` | The page supports the value only by inference (for example "we make bottles" for blow molding) | Shown, label "implied" |
| `not_yet_checked` | A bound row names the value and a page but saves none of its words, and no re-read has run | Shown, label "not yet checked" |
| `not_found_pending_refetch` | The re-read found the page neither states nor supports the value (NOT_STATED) | **Withheld from public display; never deleted** from the record tables |
| `map_listing` | `street_address` only: a blank street filled by the §4.13 map-listing route | Shown, label "from a map listing" |

- **Public display uses this table.** The site and its exports show a value's label from `basis`. A
  `not_found_pending_refetch` value is withheld from display until a fresh fetch of the company's pages finds it (the
  basis then becomes `stated` or `implied`) or confirms it is absent. The record tables keep the value throughout. The
  10:29 ruling names no step after a confirmed absence. Reading the earlier "publish only what's stated" ruling (a value
  no source states goes back to unknown after the check) as applying is an inference, to be confirmed with the owner;
  this revision adds no path for it.
- **First fill (v1.20.1).** The first table is derived from evidence already on `main` and holds `stated`, `filing` and
  `not_yet_checked` rows only; reader verdicts add `implied` and `not_found_pending_refetch` once a checked packet lands
  (below). The ruling text follows. All 385 PIC-18 owners (organizations and ecosystem entities with an active tier A–C site in the 18
  counties) that carry process or market values whose bound row names the value and a page but saves none of its words
  are re-read against their stored pages. Where a reader's verdict (`stated`, `implied`, NOT_STATED) is stored for the
  generator to read is fixed in the generator's PR; this revision does not decide it. **[v1.20.1] Fixed here:** see "Where
  reader verdicts live".
- **Precedence.** Where several rows bear on one key, the generator's rule and its tests are fixed in the PR that adds it.
  A `contradicts` row (§4.13) never produces `stated`, `filing` or `implied`.
- **Where reader verdicts live [v1.20.1].** A reader's verdict is a line in `tasks/<folder>/VALUE_VERDICTS.csv`, in the
  re-read lane's `values.csv` format as written (`owner, record_table, record_id, field, value, class, quote, page_path,
  page_sha256, offset, grain, note`; `class` is STATED, IMPLIED, NOT_STATED or NO_PAGE, and a NO_PAGE line gives no label).
  Verdicts live under `tasks/` because a lane never writes `data/` (AGENTS.md §2 rule 7); the table in `data/` is the
  integrator's generated output, so a verdict changes a label only in a PR that also changes `data/value_basis.csv`, which
  is a data PR with the §2a rule 4 review. The folder's `README.md` carries three lines: `Read on: <date>`, `Read by:
  <model family>` and `Checked by: <a different model family>`. A packet without all three, or whose checker is the
  reader's own family, publishes no label (the generator reports it). A line labels only its own record: its `owner`
  must be the record's organization, its `grain` `plant` for a site and `company` for an organization, and a page folder
  named `ORG-…` in `page_path` must be that owner. A STATED line for a site value also needs a bound row on the site
  itself (an organization row is not enough); any verdict with no bound row on its record to rest on stops the generator,
  so a checked disposition is never dropped silently and the key goes to adjudication. Every verdict line also needs
  `tasks/<folder>/VALUE_PAGES.csv` (`page_sha256,page_url[,requested_url]`, from the lane's corpus manifest) giving the URL
  its page was captured from (and, for a redirected capture, the URL it was requested as). A verdict labels a key only
  when that page **is the page a bound row's `source_ref` cites** (same host and path after the binding gate's
  normalization, or the recorded requested URL), the row being on the value's own record for STATED. A page on another
  page of the same site gives no label, as NO_PAGE does: the key stays `not_yet_checked` on the row that cites the page
  nobody has re-read, and a different page never withholds a value (NOT_STATED included); the line stays in
  `VALUE_VERDICTS.csv` for a later PR that adds own-site evidence rows for that page through the binding gate. A page on a
  site that no bound row on the record cites stops the generator. With the page store (`--check --pages <store>`), every
  verdict line's stored file must hash to its `page_sha256` and to the manifest's digest for that path, and only then is every
  `VALUE_PAGES.csv` `page_url` and `requested_url` checked against the lane's corpus manifest entry for the page
  (`url`, `final_url`); a missing entry or a mismatch fails the check. Without a store V-69 reports "NOT_INSPECTED: N page
  URLs not checked against the corpus manifest" beside the unreplayed-quote count. The generator adds no evidence: it picks the
  bound row that names the value as the line's `evidence_id`. A STATED line replays when the page store is given
  (`python3 scripts/value_basis.py --check --pages <store>`): `<store>/<page_path>` must hash to `page_sha256` and
  `capture_text` (the binding gate's function) must hold the quote at the offset. A quote is 20 to 200 characters. CI has
  no page store, so V-69 reports "NOT_INSPECTED: N stated quotes not replayed" as a warning, never silently; the lane and the reviewing family run
  the replay, as for any packet (AGENTS.md §2a rule 2).
- **Precedence, fixed [v1.20.1].** The first line that holds for a key decides its basis. (1) `stated`: an `own_site` row
  on the same record whose head (before `quote:`) names exactly this one value and quotes the page, with a `VERIFIED` line in its folder's
  `BINDING_PROOF.csv` from a family other than the builder's, whose `claim_sha256` still matches the row (the gate
  replayed the capture when the row merged; V-69 does not fetch it again), or a latest reader verdict of STATED. (2)
  `filing`: a `government_filing` row on the same record that names exactly this one value and carries the filing's words
  (a `quote:` or a `process excerpt:` of 20 or more characters); the one held token the row's assertion names (the text before `quote:` or `process excerpt:`; the witness's own words never decide it),
  must be this value (a value named only inside the quote is `not_yet_checked`); a row that only restates the record's own cell is not a
  filing statement. (3) The latest reader verdict: IMPLIED gives `implied`, NOT_STATED gives `not_found_pending_refetch`;
  two classes on one latest read date is a generator error. (4) `not_yet_checked`: any other bound row that names the value (a row on the value's own record stands for it before an organization's row), or no bound row at all (empty `evidence_id`).
  A verified quote or a filing outranks a NOT_STATED verdict (a proven quote beats a failure to find one). Ties go to the
  lowest `evidence_id`. A bound row is an `activity` or `scope` row, not `contradicts`, of source class `own_site`,
  `government_filing`, `registry`, `press` or `directory`. **Grain:** `stated` and `filing` come only from a row on the
  value's own record; a row on the organization gives a site's value at most `not_yet_checked`, because a corporate
  statement does not settle a plant claim. A quoted row with no `BINDING_PROOF.csv` line is `not_yet_checked` until a
  checked reader verdict covers it.
- **Values no row names [v1.20.1] (controller ruling 2026-11-24, after the generator's first run).** A published value
  that no bound row names also gets a row: basis `not_yet_checked`, empty `evidence_id`, empty `basis_date`, shown with
  the label "not yet checked". V-69 fails on a published value with no row. The generator counts these values separately
  (at the first table, 165 process and 26 market values on PIC-18 owners' display rows).
- **Display [v1.20.1].** The site (`build_site.py`) and the graph pages drop every `not_found_pending_refetch` value from
  the in-memory copy they render, and show the §4.24 label after each other value; in the graph each record-to-value
  link carries its label (`graph.json` edges gain a fourth element; `map-network.json` organizations gain `tl`, aligned
  with `t`), the strongest basis among the records that hold the value ("stated", "from a filing", "implied",
  "not yet checked"); `directory.csv` carries `processes_value_basis` and `markets_value_basis`. The release bundle
  (`export_release.py`) removes withheld values from its organization and site rows and their `*_incl_sites` columns,
  blanks evidence `claim_detail` and `notes` that name one, in any case or spacing ("Dental Equipment" for `dental`; a note often repeats the claim), drops the site's
  `site_capabilities` row for it, refuses to build when the database's `value_basis` table differs from
  `data/value_basis.csv`, and ships `value_basis.csv` and its database table without withheld rows and with a
  `label` column. The record CSVs in `data/` are never rewritten for display.

**Site tag holds [v1.23.1, owner decision 2026-12-11 22:28 EST].**
For SITE-002874 through SITE-002880 only, hold each site's
`processes=color_masterbatch` and `materials=inks_colorants_masterbatch`.
Pass 16 added these pairs together. Avient's FY2025 10-K Item 2 lists
facilities by segment and TRI identifies establishments. Neither
establishes those two facts at these plants. This says nothing about
closure or whether a plant has either capability.

`SITE_TAG_HOLDS` in `scripts/value_basis.py` lists the exact keys.
Omit them before display, matching, grouping, counting and export,
including their basis rows in releases. Keep other values and sources,
including Avon Lake's earlier process, the company record and all
§4.15 decisions. The source shards, local research database and
generated basis retain the originals. No page verdict follows from
this hold. Materials gain no basis label. To lift one key, document
a dated primary source stating that value at that site, preserve the
history and remove only that key in a reviewed change. Apply the
usual basis rules independently.

### 4.25 Lab Finder tables **[v1.24.2]** (`data/test_methods.csv`, `lab_test_offerings.csv`, `lab_accreditations.csv`, `accreditation_scope_methods.csv`)

**2026-12-14.** Four additive tables answer "who offers this test, and where is it accredited?".
They add no vocabulary and change no existing table. A company, a program and a site stay distinct: an offer names the
host, and a scope names one exact site.

| Table | Key | Fields |
|---|---|---|
| `test_methods` | `method_id` `TST-######` | `standard_code` (optional, e.g. `ASTM D638`), `name`, `family`, `aliases` (`;` separated), `source_ref`, `observed_date`, `created_by` |
| `lab_test_offerings` | `offering_id` `LTO-######` | `method_id`, `host_org_id`, `site_id`, `program_id`, `equipment_id`, `material`, `restrictions`, `access_mode`, `source_ref`, `observed_date`, `withdrawn_date`, `created_by`, `request_url` (optional) |
| `lab_accreditations` | `accreditation_id` `LAC-######` | `site_id`, `accreditor`, `certificate_number`, `standard`, `scope_date`, `valid_to`, `source_ref`, `observed_date`, `withdrawn_date`, `created_by`, `commercial_code`, `commercial_source`, `commercial_observed_date` |
| `accreditation_scope_methods` | `scope_method_id` `LSM-######` | `accreditation_id`, `method_id`, `material`, `restrictions`, `page`, `created_by` |

**Rules (validator V-71, `scripts/lab_finder.py`).**
- **A method is a name, not a claim.** A method row says that a standard or technique exists. It says nothing about who
  offers it. Suffixes, parts and methods stay separate rows (`ASTM D412` and `ASTM D412-16` are two methods; `ISO 527-1`
  and `ISO 527-2` are two). Rows are unique by exact (`standard_code`, `name`) after case and punctuation folding, never by
  a stem. A named technique without a standard (a DSC) has an empty `standard_code`. Nothing transfers between methods by
  name alone. Similar aliases may return methods with different codes. Text fields are plain text with no `;`. Only `aliases` is `;` separated.
- **An offer is what the host's own page says.** `source_ref` is a page on the host's own domain. `host_org_id` is an
  organization or ecosystem record. `site_id`, `program_id` and `equipment_id` are blank unless the page pins them, and
  each must belong to the same host. Equipment that names a site or program (§4.19) needs the same site or program on the
  offer. `access_mode` is a §4.19 value and never `internal_only`. Scope, equipment lists, examples and an affiliated lab
  never create an offer. No offer is inferred from a scope row.
- **Request page.** An offer may carry the generic public request link that the provider publishes on that
  service page. Keep the service page in `source_ref`. Verify the invitation and destination against the saved page
  for that offer. Use a clean HTTPS path on the host's own domain, without personal details, query or fragment.
  Leave it blank if the page only lists contact information. A request link cannot establish a price, a service
  location, acceptance of samples or accreditation. Never transfer a link from another offer at the same host.
  **2026-12-19 exception.** Only for Chemsultants LTO-000049 through LTO-000051, the service page's Contact Us
  link and its destination's explicit quote form with a Lab Services option together support the request URL.
  Check both saved pages. Access stays `not_stated` and site stays blank.
- **A scope is a dated result.** `lab_accreditations` holds one certificate scope at one exact site. `scope_date` is the
  edition date printed on the scope. `valid_to` is the date printed on the certificate. Neither sets a status, and no
  status is confirmed from dates alone. A row whose `valid_to` precedes `observed_date` enters only with `withdrawn_date`.
  `certificate_number` is a serialized string (keep every leading zero). Each accreditation has at least one scope-method row.
  A scope-method row inherits the source, edition date, certificate site and withdrawal of its accreditation. It adds its
  own `material` and `restrictions` (the qualifier as printed, e.g. `Method A only`) and the `page` of the source.
  One scope that lists three methods is three rows. An offer and a scope for the same host and method are independent rows.
  The tables carry no accreditation badge.
- **Commercial availability (optional).** Record all three commercial fields together or leave all three blank.
  Keep the [A2LA directory](https://customer.a2la.org/index.cfm?event=directory.index) code verbatim for this certificate
  at this site. C1 means commercially available, C2 conditionally available, C3 normally unavailable.
  Use the public detail page and the date checked. Match the operator, premises, number, standard and printed expiry.
  No transfer to another location or to a service. A blank means unknown. An offer still requires the provider’s own evidence.
- **Keys and dates.** IDs are allocated at integration from the table maximum and never reused. Dates are full ISO dates.
  A row is withdrawn with `withdrawn_date`, never deleted. A short or long row, a missing file or a wrong header is an error.
  No contact data: no email, phone number or named person in any field.
- **Release.** Each table publishes as a single CSV and a SQLite table. `valid_to` is typed as a date.

### 4.26 Facts **[v1.25.0]** (`data/facts/*.csv`)

**Owner rulings 2026-12-29.** Every process, material, market and certificate of a company or plant stands here, one row for
each value and source. These columns (§4.4, §4.5), their evidence rows (§4.13), their archive rows (§4.22) and
`value_basis.csv` (§4.24) are no longer committed: `scripts/facts.py fill` writes them from the facts, and everything those
sections say holds for the filled tree. The website and the releases are built from the filled tree.

One file for each batch, named after its task folder. `scripts/facts.sql` is the schema; `facts.py check` holds every row to it.

| Field | Notes |
|---|---|
| `record_id` | `ORG-######` or `SITE-######` |
| `field`, `value` | `processes`, `materials`, `markets_served` or `certifications` (companies only), and one term from §3 |
| `basis` | `quoted`: the source's words are here. `listed`: a source is named, but no words were kept. `mentioned`: an evidence row in `data/` names the value. `unproven`: nothing names it. A value new to its record must be `quoted`; the other three are only for values from before 2026-12-29 |
| `source_class`, `source_ref`, `quote` | as `source_class`, `source_ref` and the quote in `claim_detail` in §4.13 |
| `tier` | A, B, C or U; `fill` writes it as `tier_effect` `supports_A` and so on (§4.13). Blank on `mentioned` and `unproven` facts |
| `archive_ref`, `captured_on` | the saved copy, as in §4.22 |
| `observed_on` | as `observed_date` in §4.13 |
| `evidence_id` | blank on a new fact. Its id is `FCT-` and twelve characters made from record, field, value and source, so the same fact twice is refused. Facts from before keep their `EVD-######` |
| `in_record` | `yes`; `no` when a source states the value and the record does not hold it |
| `batch`, `note` | the `created_by` label, and anything the reader needs |

Taking a fact out, or turning `in_record` to `no`, needs a line in the batch's `REMOVALS.csv`: table `facts`, key
`record_id|field|value`, and the reason. The row-loss guard prints any other line it needs. `data/facts/legacy/forms.csv` holds how older evidence rows were worded, so that
`fill` writes them back letter for letter; it never grows.

**The daily release [v1.26.0].** The merge check holds a new fact to its proof but does not read its archived page. Once a day
`scripts/release_facts.py` reads each page that no earlier release has read, and the site is built from the facts it lets through:

- A fact whose page does not answer waits for the next day.
- A fact whose page lacks its quote, or that has no proof line, is left out until a PR repairs it.
- When more than 1 in 20 of the pages that answered lack a quote, and at least three do, the release stops and the site of the day
  before stays up.

`release.json` on the site lists the facts read, those that wait and those left out, with the reason. Until a page is read, the raw
files in the repo hold a fact that the site does not show. A new fact without a saved copy (`archive_ref`) and every evidence row
outside `data/facts/` are still read before the merge.

`scripts/facts_dolt.py` puts the facts into a Dolt database and back. The files stay the master copy.

## 5. Entity Resolution Rules — Dedupe Identically

**Goal:** Three researchers given the same firm reach the same Parent/Site split, the same canonical name, and the same merge decision. When in doubt, **do not merge** — link with `related_org_ids[]` + note and flag for review. A false merge destroys data; a false split is cheap to fix.

### 5.1 Canonical name

1. Canonical `legal_name` = Ohio Secretary of State / SEC / company's own legal footer, in that priority order. Title case, keep legal suffix in a separate `legal_suffix` note if it creates variants (store display name without "Inc."/"LLC" in `trade_names` search index).
2. Search/dedupe key (system-generated, never hand-typed): normalized = lowercase, strip punctuation/suffixes (inc, llc, corp, co, company, the), collapse whitespace, strip city name. Match on key + county + domain before creating a new record.
3. **Domain is the strongest dedupe signal.** Same own-domain website = presumptive same Parent (rebuttable only for conglomerate brand microsites — see 5.2). Same address + different domain = presumptive different Parents (co-location, incubator, contract manufacturing are common in Ohio polymer).
4. Never use an acronym alone as legal name if the expansion is known (SPE, ACS are exceptions — acronym *is* the canonical name for those associations; store expansion in trade_names).

### 5.2 Parent vs. subsidiary vs. division vs. brand

Create a **separate Parent record** for a subsidiary/brand ONLY if it meets **2 of 3**:
- (i) Operates under a distinct trade name in the market (customers buy from that name),
- (ii) Has its own Ohio Establishment(s) distinct from the parent's other Ohio sites, OR its own HQ,
- (iii) Has its own website/domain or distinct directory listings as a standalone company.
Otherwise it is a **brand/division**: record it in the Parent's `trade_names[]` + `divisions_brands[]` (name, note, Ohio sites) and create its Ohio locations as Establishments under the controlling Parent. Divisions never get org_ids.

**Worked rulings (binding):**

| Case | Structure |
|---|---|
| **Avient / GEON** | **CORRECTED by owner ruling 2026-10-28 (John Swanson): GEON Performance Solutions is its OWN Parent record** (HQ Westlake, OH; ultimate parent SK Capital Partners). GEON was spun out of PolyOne (now Avient) in 2019 and operates as a standalone compounder; it is NOT an Avient division or brand. The v1.0 draft of this section ruled the opposite - that ruling is void. Foster Corporation, acquired by GEON, is recorded as a GEON division unless it independently meets the 2-of-3 test. Lesson encoded: spinout status must be checked against current ownership sources, never inferred from historical lineage. |
| **RPM International / Day-Glo** | Parent: **RPM International Inc.** (Medina HQ). **Day-Glo Color Corp.** (Cleveland) MEETS 2-of-3 (distinct market name, distinct Cleveland plant/HQ history, standalone listings/website presence) → Day-Glo gets its **own Parent record** with `parent_org_id → RPM`, `ultimate_parent_name=RPM International`. Same test applied to each RPM subsidiary individually — do not bulk-create or bulk-suppress RPM children. |
| **Vibrantz / Chromaflo** | Parent chain flipped by acquisition: Chromaflo Technologies (Ashtabula) was acquired into what is now **Vibrantz Technologies**. Current controlling Parent = **Vibrantz** (out-of-state HQ, `hq_in_scope=national_us`). Chromaflo = former independent Parent, tombstoned `acquired`, `successor_org_id → Vibrantz`, with its Ashtabula site(s) re-linked to Vibrantz as Establishments (site linkage carries `valid_from` = acquisition close date). New records are created under Vibrantz; "Chromaflo" persists in `trade_names[]` because the market still uses it. |
| **Synthomer / OMNOVA legacy** | OMNOVA Solutions (Beachwood HQ, Akron-area plants historically) was acquired by Synthomer (UK). OMNOVA Parent = tombstone `acquired → Synthomer plc (ultimate, international)`. Create/reuse a **Synthomer** Parent record for the Ohio footprint (US operating parent if one is the employer/operator of record). Ohio plants formerly listed as OMNOVA = Establishments under Synthomer, `site_name` may retain "formerly OMNOVA" in notes for 5 years, not in canonical site_name. Legacy OMNOVA NAICS/listings are sources, not separate live records. |
| **Goodyear / Cooper, Bridgestone / Firestone-type legacy brands** | Same pattern: acquired brand with continuing Ohio plants = brand in `divisions_brands[]` unless it still meets 2-of-3 as a market-facing subsidiary (Cooper as a Goodyear subsidiary post-acquisition: assess on current market operation, not pre-acquisition independence). When unsure, default to division (no org_id) + detailed note — reviewers can promote a division to Parent, but demoting a duplicate Parent is messier. |

### 5.3 Plant vs. HQ vs. brand site

- One physical address = one Establishment, even if two Parents claim it (contract manufacturer + brand owner co-located): create the site under the **operator** (who runs the process), link the other Parent via `related_org_ids` + note. Never duplicate the address as two sites.
- HQ in an office building with no plant/lab = `hq_only` site (create it — PIC needs the HQ pin — but exclude `hq_only` sites from "plant counts" in reporting).
- A campus with a plant + R&D center at one address = ONE Establishment, `site_type=hq_and_plant` or `manufacturing_plant`, with R&D noted in processes/notes. Two addresses across the street with separate operations = two Establishments.
- Sales rep's home, a PO Box, a registered-agent address (e.g., CT Corporation, Columbus agent addresses) = NEVER an Establishment. This single rule prevents the largest known source of phantom Ohio sites.

### 5.4 Name variants, mergers, and history

- All former names, spelling variants, and directory misspellings that a searcher might use go in `trade_names[]` / `name_variants[]` (nice-to-have field, mandatory when a variant is encountered in a source). The database must find "Poly One", "PolyOne", and "Avient" as the same lineage.
- **M&A handling:** Acquired org is never deleted and its org_id is never reused. Set `status=acquired/merged`, `status_date`=close date (announcement date if close unknown, noted as such), `successor_org_id`, keep its historical Establishments linked historically, and create new Establishment linkages under the successor with `valid_from`. If only a division/assets were sold, tombstone only if the legal entity ceased; otherwise keep the Parent `active` with a dated note and adjust sites.
- **Spin-offs:** New Parent for the spun entity from spin date; historical linkage noted both ways. Pre-spin sites belong historically to the old Parent, currently to the new one.
- **Rebrands with no ownership change** (e.g., PolyOne → Avient, 2020): SAME org_id, update `legal_name`, push old name to `trade_names[]`, note `name_change_date`. A rebrand is not an acquisition.

### 5.5 Idled / closed sites

- `idled` requires a dated source (news, WARN notice, company statement, EDO confirmation) — a quiet plant or an old Google review is not evidence of idling. Without a dated source, keep `active` and add a dated `site_notes` concern.
- Closed sites stay in the database forever as tombstones with closure date/source. They are excluded from "active" counts by filter, never by deletion — PIC needs closure history for workforce and site-reuse work.
- Ohio WARN Act filings are a Tier B source for closures/mass layoffs and should be a standing sweep source.
- If a closed site reopens under a new operator, the OLD Establishment is closed and a NEW Establishment (new site_id, new org_id linkage) is created at that address. Do not resurrect the old site_id under a new owner.

### 5.6 Researcher workflow — the 2-minute dedupe check (in order, stop at first hit)

1. Search by **domain** → hit? Use that Parent.
2. Search by **normalized name key** (§5.1.2) → hit? Check county/domain — same firm or namesake in another state?
3. Search by **address** → hit? Operator rule (§5.3) applies.
4. Search by **trade_names / name_variants** → hit? You found a rebrand/acquisition lineage; follow `successor_org_id`.
5. No hit → create new record, Tier U/C until §4.7 gate is met, and log the searches you ran in the record's creation note so a reviewer can see dedupe was attempted.

### 5.7 Geography & counting rules (so totals are honest)

- Headline counts must ALWAYS state the unit: "Parents with an Ohio footprint: N" vs. "Ohio Establishments: M" vs. "NE Ohio Establishments: K". Never publish a bare "900 companies" number without the unit and the Ring filter.
- A Parent counts for Ohio if it has ≥1 Ohio Establishment (including `hq_only`). A Parent counts for NE Ohio if ≥1 Establishment is in the §4.4 county list.
- National Parents with no Ohio site are included ONLY in Ring 5 (associations) or as ultimate-parent stubs for Ohio subsidiaries — they do not inflate Ohio counts.
- Franchise/franchisee: franchisor = Parent stub; each independently owned Ohio location = its own Parent if independently owned (tire retreader rule), or an Establishment of the franchisor if company-owned. Ownership, not signage, decides — if unknown, default to Establishment + `ownership_unverified` note.

---

## Appendix A — Inclusion / Exclusion Log (required practice)

Every borderline decision that is NOT obvious from §1 — every Ring 4 test, every GOJO/STERIS-type exclusion, every division-vs-Parent call — gets a one-line log entry (entity, decision, test/prongs or rule cited, date, researcher) in a shared log reviewed monthly. Precedents in the log upgrade into §1 edge cases at each schema revision. This log is how the database stays consistent when the swarm scales — it is not optional paperwork.

## Appendix B — Schema Change Control

Controlled vocabularies (§3) and Ring rules (§1) change only by a dated revision to this document. Researchers who encounter a misfit use `*_other_note` + flag it; they do not improvise tags or rings. Review other-notes monthly; promote recurring notes into the vocabulary with a version bump.

*End of v1.0 design.*

---

## Appendix C — Canonical file layout: state shards

*Adopted 2026-10-30 (owner ruling 2026-10-30, "Do it"); applied in integration pass 14, Stage C. A layout revision, not a schema-content revision: no field, vocabulary, or record rule changes meaning.*

## 1. The shard map

The two establishment-scale tables are stored as **per-state shard
files** in `data/`. Every other table stays a **single file**.

| Table | Storage | Files |
|---|---|---|
| organizations | **sharded by HQ state** | `data/organizations_<TAG>.csv` |
| sites | **sharded by physical state** (non-US → `INTL`) | `data/sites_<TAG>.csv` |
| ecosystem, programs, people, people_identifiers **[v1.10]**, members, registry_links, inclusion_log | single | `data/<table>.csv` |
| events, event_participation (v1.5); evidence, relationships, site_capabilities (v1.6); line_offers (v1.21.3) | single | `data/<table>.csv` |
| ipeds_institutions, ipeds_programs, ipeds_completions **[v1.14]** (generated; raw input in `data/ipeds/`) | single | `data/<table>.csv` |

`<TAG>` is a USPS state code (`OH`, `PA`, … including `DC` and the
territories) or one of two special tags: `INTL` (organizations,
and — **as amended [v1.6.4]** — sites) and `US` (organizations
only — the residual shard, §3; sites have no residual).

**Lazy creation.** A shard file exists iff it holds ≥1 row. There are
no empty shard files and no placeholder shards for un-landed states.
At migration the non-empty set is: **15 organization shards** (OH, PA,
MI, TX, TN, DE, MO, CO, IN, NC, NY, NJ, KY, INTL, US) and **2 site
shards** (OH, PA) — counts in `migration_manifest.md`. A future state
pass creates its shard files the first time a row lands in them.

**Why the small tables stay single.** The largest single file at
migration is `ecosystem.csv` (128 rows, ~165 KB) — an order of
magnitude below the size that produced the push failures, and these
tables have no natural state key (a program, a link, an event is not
*in* a state the way a plant is). **Revisit thresholds:** a single
file is re-examined for partitioning when it passes **~1 MB or ~2,500
rows**, or when a natural partition key appears. Named watch items:
`event_participation.csv` (a single NPE-scale roster is ~1,700 lines;
revisit at ~5,000 rows) and the evidence table (born empty at v1.6 as `evidence.csv`;
partitioned into `evidence_*.csv` record shards at v1.8, with people
on the single `evidence_people.csv` at v1.10 — see §4.13).

## 2. The placement function (deterministic, binding)

Placement is a pure function of the record's own fields. It never
depends on when the record was created, on the pass that touches it,
or on how many records share its state — there is no size threshold
and no "sweep small states into the residual" exception (a threshold
would make a record's home time-dependent and break every contract in
§6).

```
org_shard(org):
    st = upper(trim(org.hq_state));  c = upper(trim(org.hq_country))
    if st ∈ USPS:            return st        # includes DC + territories
    if c ∉ {"", US, USA, UNITED STATES}:
                             return "INTL"
    return "US"                               # residual, §3

site_shard(site):
    st = upper(trim(site.state));  c = upper(trim(site.country))
    if st ∈ USPS:            return st        # includes DC + territories
    if c ∉ {"", US, USA, UNITED STATES}:
                             return "INTL"    # [v1.6.4]
    return UNPLACEABLE                        # §2.1
```

- An organization lives in the shard of its **HQ state**; a site
  lives in the shard of **its own physical state**. The two functions
  are independent: a TX parent's Ohio plant is in `organizations_TX`
  and `sites_OH`. Cross-shard foreign keys are normal and expected
  (at migration, `sites_OH` alone holds sites of organizations from
  16 different org shards plus ecosystem records).
- **Tombstones stay in their record's shard.** A closed, acquired, or
  merged record is never re-homed, including when its successor lives
  in another shard (the merged Hankook twin ORG-000167 stays in the
  residual shard; its survivor ORG-000204 sits in `organizations_TN`).
- Ecosystem records are not placed (single file); the 17 sites whose
  `org_id` resolves to an ecosystem record live in their state shard
  like any other site.
- `hq_state` on current data is clean — the only non-USPS value in
  2,430 rows is blank — so the function's fall-throughs are exercised
  by exactly the 22 blank-state rows (19 residual + 3 INTL). A
  non-USPS `hq_state` string (a province code, a spelled-out foreign
  region) falls through to the country test, as written.

### 2.1 Unplaceable sites, and the INTL site shard **[v1.6.4]**

Sites have **no residual shard**: a plant is somewhere, and a
state we cannot name is a data defect, not a placement. A site
whose `state` is blank or not a USPS code **and** whose `country`
is `US` or unstated cannot enter a shard; the validator errors
(V-35) and the record is held out of the pass for correction or
an owner ruling.

A **non-US establishment** places in `data/sites_INTL.csv` under
owner ruling 2026-10-30 (battery item B9), on the
`org_shard()` country pattern: `state` carries the province /
region as the sources state it (`QC`, `ON`, `Northamptonshire`),
`country` carries the country (§4.5), and `county` /
`county_source` stay empty. The INTL shard is born in integration
pass 19 with 8 establishments (7 CA — 2 QC, 4 ON, 1 BC — and
1 GB; the pass-17
and pass-18 held designs). A site whose establishment is proven
but whose country itself is unstated stays unplaceable — the
INTL branch keys on a stated country, never on a non-USPS state
alone.

## 3. The residual shard (`organizations_US.csv`)

An organization whose HQ state is unknown *and* whose HQ country is
US or blank lands in `organizations_US.csv`. The residual shard is a
**placement-review queue, not a junk drawer**:

- Every row in it is there because a fact (its HQ state) is missing,
  and the queue's size is reported as a validator warning at every
  pass (V-38) so it can never go invisible.
- Placement is **never** inferred from the organization's sites. (At
  migration all 17 sited residual orgs have Ohio-modal sites; they
  stay residual until an HQ fact is evidenced. The site pattern is a
  review hint, recorded in the migration manifest — it is not a
  placement.)
- A residual row leaves the shard only via the move procedure (§4)
  when its HQ state is evidenced and corrected.

`organizations_INTL.csv` holds organizations whose HQ is outside the
US (at migration: 3 rows — two Belgian, one Norwegian HQ). An INTL
organization's US establishments live in their state site shards
normally (all 3 INTL orgs hold Ohio sites at migration).

## 4. The move procedure (placement correction)

When a pass corrects the fact that determines placement (an org's
`hq_state`/`hq_country`, a site's `state`), the record **moves
shards in the same pass**:

1. Delete the row from the old shard; insert it into the new shard at
   its ID-sorted position (§5). The row's content changes only by the
   corrected fact itself and the pass's normal `last_verified`/notes
   handling — a move is not a re-verification.
2. The pass journal records the move (record ID, old shard → new
   shard, the evidence for the corrected fact). A row for
   `data/inclusion_log.csv` is added when the HQ correction is itself
   a finding (an identity or scope fact), not for a typo-class fix.
3. Only the pass's integrator of record performs moves (§6.2) — a
   move touches two shards and is exactly the kind of write the
   single-writer rule exists to serialize.

A validator placement mismatch is an **error with this procedure
attached** — never a silent auto-move by any tool (§7, V-35).

## 5. Sort order and headers

- Within every shard, rows are sorted by record ID ascending
  (`org_id` / `site_id`), strictly. New rows are inserted at their
  sorted position; a pass that touches a shard closes with the shard
  in sorted order, and the validator enforces it (V-36). (Neither
  monolith is ID-sorted today; the migration imposes the order once,
  and the equality proof in the manifest — not diff review — is what
  carries that change.)
- All shards of a table carry **byte-identical headers**, inherited
  verbatim from the monolith at migration and thereafter changed only
  by a schema revision applied to every shard in one pass. A
  divergent shard header is a validator error (V-34).
- Shards are files of record lines in the repo's existing CSV dialect;
  no quoting, encoding, or line-ending convention changes.

## 6. Process contracts under shards

### 6.1 ID allocation — global, unchanged in substance

Record IDs remain **global across all shards** and are never reused.
The next-free rule survives verbatim, restated for the layout: before
allocating, the integrator scans **every shard of the table** (plus
the tombstones those shards contain — which is all of them, since
tombstones stay home) and takes max-numeric-suffix + 1, verified
against the full ID set. At migration the maxima are ORG-002774 and
SITE-002860 against 2,430 / 2,669 rows — the ID space is sparse by
design, which is why the scan, not a row count, is the rule.

### 6.2 Writers — one writer per file; shards parallelize, shared files don't

The single-writer rule is restated **per file**:

- Two integrators **may** hold **different state shards** concurrently
  (e.g., an SC pass and a PA pass in flight at once), because shard
  files are disjoint by construction. Each integrator owns its shards
  exclusively for its pass.
- The **shared files** — ecosystem, programs, people, members,
  registry_links, inclusion_log, events, event_participation,
  evidence, relationships, site_capabilities — have exactly **one
  designated writer per pass window**: the pass integrator of record.
  A shard writer who needs a shared-file change hands the motion to
  the integrator of record; they never write a shared file directly.
- **ID allocation is serialized** through the integrator of record,
  who runs the tree-wide scan (§6.1) and issues ID blocks to shard
  writers. No lane and no shard writer self-allocates.
- **Moves (§4) and dedupe adjudications** are performed only by the
  integrator of record.
- Lanes (verification, scouts, audits) write **no** data file, as
  always — they produce verdicts against frozen extracts (§6.3).

### 6.3 Frozen extracts

A lane's frozen extract is a snapshot of the whole `data/` directory
(all shards + all single files) taken at a named repo commit, plus an
extract manifest listing **each file, its row count, and its SHA-256**.
Lanes read the extract, never the live tree. A verdict that cites a
record cites its ID; the ID is shard-independent, so verdicts survive
re-sharding and moves without rework.

### 6.4 Dedupe at verdict time — restated against shards

AGENTS.md §3's searches run against the **union of all shards**:

1. website domain — across all `organizations_*.csv`;
2. normalized name — across all `organizations_*.csv`;
3. street address — across all `sites_*.csv` (one address = one site,
   owned by the operator);
4. trade names / notes / `successor_org_id` — across all shards and
   the ecosystem file.

"In doubt, don't merge" is unchanged. A search that names one shard
is a scope statement, never a dedupe.

### 6.5 Push mechanics and the size budget

Observed data points (campaign record): a ~4.2 MB push body landed
(pass 12); a ~5.43 MB body was refused with HTTP 413 (pass 13, first
attempt). The cap lies between; the working budget is therefore
**≤ 4 MB of file content per push**, planned from the pass manifest,
not discovered at push time.

- A state pass pushes **its touched shards + its touched shared
  files**. At migration sizes, a new-state pass (SC and its peers)
  pushes well under 0.5 MB. The worst steady-state case is an
  Ohio-only pass: `organizations_OH` (~2.16 MB) + `sites_OH`
  (~1.58 MB) = ~3.74 MB, ~3.9 MB if it also touches ecosystem —
  inside budget with thin headroom, so an Ohio pass whose manifest
  totals > 4 MB splits **by file class** (organization shards, then
  site shards, then shared files + docs), each push separately
  approved and read back, per campaign rule AGENTS.md §2.2.
- Read-back (campaign rule §2.2c) is **per pushed file**: every shard
  in the push is read back from the remote and verified byte-identical
  to the validated local copy. The pass's read-back checklist
  enumerates shard files by name — "the data files" is not a
  checklist entry.
- The one-time pass-14 push is split three ways by construction
  (runbook §E): ~2.9 MB + ~2.2 MB + <1 MB.

### 6.6 What consumers see

The **shards are canonical**; merged files are **generated**. The
SQLite builder (§7) unions the shards into the same downstream
tables (schema unchanged) and additionally emits merged exports —
`organizations_all.csv`, `sites_all.csv` (union, globally ID-sorted)
— into `build/` alongside `polymer-atlas.db`, as release artifacts.
Merged exports are never committed to `data/`; the validator treats
their presence there as an error (V-37), because a committed merged
file is a second canonical source waiting to drift.

**2026-12-11 [v1.23.1].** The merged exports omit the exact site
tags held under §4.24 and mask repetitions in site and site evidence
notes or claim text. The local SQLite tables retain the raw cells.
Published snapshots stay as issued.

**2026-11-22 (owner ruling “Show, don't copy”).** The release bundle's
`data/organizations_all.csv` adds `processes_incl_sites`,
`materials_incl_sites`, and `markets_served_incl_sites`. Each uses
the source column's semicolon-separated tokens, deduplicated across the
company row and its site rows at all verification tiers with an
operating status other than `closed`. The company page shows the same
values with their sources and displays site verification tiers.
Canonical fields and SQLite tables retain their existing meanings.

**2026-11-23 22:01 (owner ruling "Drop notes from release").** The release bundle's
`data/organizations_all.csv`, `data/sites_all.csv` and the `organizations` and `sites` tables of
its bundled SQLite copy omit the `notes` column. The repository shards, the merged exports in
`build/` and `build/polymer-atlas.db` keep it; the public site pages keep withholding it.
Other release tables are unchanged.

## 7. Validator and builder changes (specification)

Validator rule numbers below are **provisional**: the applied
sequence runs to V-16, v1.5's draft takes V-17–V-21, v1.6's draft
takes V-22–V-33. The shard rules take the next free numbers at
application (V-34+ on the current drafts) and renumber without
semantic change if the applied set differs.

**`scripts/validate.py`**

- *Discovery.* Organizations and sites are loaded by glob
  (`data/organizations_*.csv`, `data/sites_*.csv`), each row carrying
  its source filename so every message keeps the existing
  `file:line ID` shape with the real shard name. A file matching
  `data/organizations_*.csv` whose tag is not a USPS code, `INTL`, or
  `US` is an error; a `sites_*.csv` tagged `INTL`/`US` is an error.
- *Union semantics.* Every existing check (V-1…V-33 as applied) runs
  over the union of shards, unchanged: ID uniqueness is global (a
  duplicate ID in two shards is the same error as a duplicate in one
  file), FK universes are `organizations(union) ∪ ecosystem`, member
  flag cross-checks, program rollups, and successor checks all read
  the union.
- *V-34 — shard set & headers.* Every shard of a table carries the
  identical header; the header equals the schema's field set for that
  table.
- *V-35 — placement conformance.* Every organization row's
  `org_shard()` equals its file's tag; every site row's
  `site_shard()` equals its file's tag. Mismatch is an **error**
  naming the record and the §4 move procedure. A site with a blank or
  non-USPS `state` is an error here (unplaceable, §2.1).
- *V-36 — sort.* IDs strictly ascending within each shard.
- *V-37 — monolith tripwire.* `data/organizations.csv`,
  `data/sites.csv`, and any `*_all.csv` in `data/` must not exist.
- *V-38 — residual visibility (warning, never blocks).* The summary
  reports the `organizations_US.csv` row count as the
  placement-review queue size, on the V-13 flagged-exception pattern.
- *Reporting.* The closing summary line reports **per-shard counts**
  plus the union totals, in the existing format's spirit:
  `organizations: OH 1781, PA 601, …, US 19 (2430 total)`.
- **[v1.6.4]** V-34/V-35 as amended: a `sites_*.csv` tagged `INTL`
  is lawful (a `US` tag remains an error — sites have no
  residual); `_site_shard_of` gains the country branch of §2 as
  amended; the site header set gains `country` (identical across
  all site shards, per V-34).

**`scripts/build_sqlite.py`**

- The `organizations` and `sites` tables are built from the shard
  glob union; every other table from its single file, as today. The
  downstream SQLite schema (tables, views, indexes) is **unchanged**
  — `ohio_sites`, `pic_members`, and `institution_programs` read the
  unioned tables exactly as before.
- After the `.db` build, the builder writes the merged exports
  (§6.6) to `build/` and prints per-shard row counts so a build log
  shows the union's composition.

## 9. Decisions taken at adoption (for the record)

1. **Every non-empty org shard is created at migration** (15 files,
   including six one-row shards). The alternative — sweeping
   sub-threshold states into `organizations_US` until the state
   "lands" — was rejected: it makes placement depend on the calendar,
   which breaks the move procedure, frozen extracts, and the
   validator's placement check. Tiny shards cost nothing; a pure
   placement function is worth more than a tidy file listing.
2. **Concurrent integrators on disjoint state shards: allowed**,
   under the three serializations of §6.2 (shared files, ID
   allocation, moves — all through the integrator of record).
3. **Sites get no residual and no INTL shard** (§2.1), organizations
   get both. **Amended [v1.6.4]:** decision 3's "no INTL shard for sites" is
superseded for establishments by owner ruling 2026-10-30 (B9);
sites still have no residual shard.
4. The split carries **no schema version bump**; it is a layout
   appendix adopted by the same owner ruling that ordered it.

## Revision history

- **v1.0 — 2026-10-28.** Initial design (rings, NAICS map, §3 vocabularies, record schema, resolution rules).
- **v1.1 — adopted 2026-10-29 as part of the combined v1.2 revision.** Tier 1: `street_address` on sites; site `latitude`/`longitude` + `geocode_precision`; external registry-ID link table (§4.8); `year_founded`; `stock_ticker`. Tier 2: `employee_band`, `ownership_type`, `certifications` on organizations. (Decision memo 2026-10-29 §1, option (a).)
- **v1.2 — 2026-10-29 (this text).** People records — professors only, public facts only, CRM never a source (§4.9); program/office record grains on ecosystem (§4.6 extension) with the §3.5 research-areas supplement under the §3-first rule; PIC membership fields + spanning member table, website-public only (§4.10); `pic_relationship_stage` retired from the public files (§4.3). (Repo change proposals S1–S4; connections trio approval 2026-10-29; Phase A calibration fixes integrated: conditioned `credential_types`, `admissions_status`, the engagement-mode grain rule.)
- **v1.3 — 2026-10-29 (drafted; dated at application).** §4.6 drift fix: `polymer_program_url` column lands in ecosystem.csv with validator rule V-13 (MUST-if-claimed enforced at institution grain, with a dated pending list for unsourced claims); `ipeds_unitid` + `ror_id` identifier columns on university_college rows (V-14; identity join keys only — IPEDS/ROR assert identity, never program existence). Program records move from ecosystem grain rows to `data/programs.csv` (§4.11; V-15/V-16), adding `cip_code` with provenance, `level`, `unit_department`, and IPEDS completions fields to the v1.2 program grain; `program_type` gains `lab_facility` and `course` (apprenticeship retained); the `polymer_program_name`/`polymer_program_url` fields become the generated rollup of an institution's program rows; the inclusion rule is restated with the Lakeland rule (a CIP attribution is never program evidence); §4.9's `program_org_id` re-points to the programs table.

- **v1.4 — 2026-10-29 (owner ruling, consolidated batch "all as
  recommended"; applied in integration pass 12).** Two increments, no new
  fields and no data population. (1) The `ownership_type` vocabulary
  (§4.4) is **adopted**: the ten values carried as proposed since v1.1 are
  now the binding enum — `public_company` | `private_company` |
  `private_equity_portfolio` | `family_owned` | `employee_owned` |
  `nonprofit` | `government` | `academic` | `cooperative` | `unknown` —
  control, distinct from `entity_type` (legal form), set only from a
  primary/authoritative source and never inferred from size or name. The
  validator's `OWNERSHIP` set already enforces exactly these values; this
  revision makes the schema text catch up to the validator. (2) `UEI`
  (SAM.gov Unique Entity ID) is added to the §4.8 `registry_links`
  registry enum, with the validator's `REGISTRIES` whitelist gaining
  `UEI` in the same pass (§4.8 design note). Purpose: exact-key matching
  against SAM.gov entity registrations and USAspending recipient records,
  replacing name matching for federal-award corroboration. **No UEI rows
  are minted by this revision** — population is later wave work, only on
  an exact UEI match, and a guarded no-hit is never recorded as a negative
  fact.

- **v1.5 — 2026-10-30 (owner ruling 2026-10-30; applied in integration pass 14, Stage A).** Events layer — §4.12 adds `data/events.csv` (series grain) and `data/event_participation.csv` (harvested participation), the named-subject qualification test, the harvest-only rule, and validator rules V-17–V-21. No existing table, field, or vocabulary changes. Seeded with 27 series and 55 harvested participation rows; the A6-16 rider (audit 6) re-keys PROG-000014/PROG-000015 to Kent State ORG-000503 and clears ORG-002095's polymer_program claim. The version header moves to v1.6 at this pass's Stage B, which applies the v1.6 increment in the same pass; both revision entries are preserved.

- **v1.6 — 2026-10-30 (owner rulings 2026-10-30 — battery of 13 items, all approved; applied in integration pass 14, Stage B).** Integrity & capability increment — §3.6 capability vocabulary (57 terms); §4.4 liveness trio (`last_activity_evidence_date` floor backfilled on all 2,430 organizations; 1 `closure_signature` seed + 2 `monitor_watch` seeds) and the derived Tier-1 qualifier (birth union 71; `tri_reporter` and `national_footprint` dormant at 0); §4.5 `county_source` (parcel 32 / physical_address 753 / blank 1,884) and `site_group_id` (2 groups, 5 sites); §4.13 evidence records (`data/evidence.csv`, born empty; V-22/V-23/V-25, the tier restatement an error from day one); §4.14 relationship records (`data/relationships.csv`, born 54 = 53 generated + the authored GEON `spun_off_from` edge); §4.15 capability records (`data/site_capabilities.csv` — owner-renamed from the prep's org_capabilities.csv — born from the adjudicated tag transform WITH the `withdrawn_date` column); validators V-22–V-33. The pass's Stage C splits organizations.csv / sites.csv into per-state shards (Appendix C).
- **v1.6.1 — 2026-10-30 (owner rulings 2026-10-30 — pass-16 battery items 7A and 10A, all as recommended; applied in integration pass 16).** Micro-revision, two items only. (1) §3.6: `carbon_black` added as a NEW material capability term (vocabulary 57 → 58 terms; material 24 → 25) — §3.2 carries no carbon black string, and the class is produced and specified at plant grain by Cabot/Orion-class producers. `fumed_silica` was considered in the same ruling and NOT approved; it stays a §3.6.3 queue item. (2) §4.14: the CPChem dual-parent exception is documented (named-record exception for ORG-002910: `parent_org_id` empty by design, two hand-authored `parent_of` edges from the 50/50 parents Chevron ORG-002911 and Phillips 66 ORG-002912, generator skip, V-27 parity computed with CPChem excluded and the exception edges required present). No other table, field, or vocabulary changes.
- **v1.6.2 — 2026-10-30 (owner ruling 2026-10-30 — events-pass battery item ii, as recommended; applied in the events battery-release pass).** Micro-revision, one item only. §4.12.1: `coatings_finishing` added to the `subject_scope` vocabulary (12 → 13 values) — the list carried no coatings value, and the two coatings series seeded in the events pass (American Coatings Show & Conference EVT-000037; International Symposium on Coating Science and Technology EVT-000042) were provisionally mapped to `compounding_formulation` with the gap flagged in their `subject_note`s; both rows flip to `coatings_finishing` in the same pass and the flags are replaced with dated ruling notes. The validator's `SUBJECT_VOCAB` gains the value in the same pass. No other table, field, or vocabulary changes.
- **v1.6.3 — 2026-10-30 (owner ruling 2026-10-30 — events-pass battery item iii, as recommended; applied in the member_of minting pass).** Micro-revision, one item only. §4.14: the v1.6 `member_of` dormancy is reversed for association membership only — 241 authored `member_of` edges (REL-000080–REL-000320) minted from the 2026-10-30 roster harvest's directory facts (245 facts = 241 distinct organization × association pairs, 190 companies × 15 associations; each from the association's own member directory — directory class, supports_B; snapshot-dated 2026-10-30 in `basis`/`source_ref`, with `effective_from` empty per §4.14.1 — no source states a membership start). PIC membership is explicitly excluded and remains governed by `data/members.csv` under §4.10/§5.1; no edge names PIC/GAC as its association. An annual refresh obligation is recorded in §4.14 (a name disappearing from a later directory annotates the edge; it does not silently delete it). No other table, field, or vocabulary changes.

- **v1.6.4 — 2026-10-30 (owner ruling 2026-10-30, battery item
  B9; applied in integration pass 19).** Appendix C amended:
  `data/sites_INTL.csv` admitted for non-US establishments
  (placement gains the country branch, mirroring `org_shard()`);
  §4.5 gains the site `country` field (MUST on INTL rows; `US`
  filled mechanically on US-shard rows at application); county
  and county_source stay empty on INTL rows. Born with 8
  establishments — the foreign site designs held out of passes 17
  (3) and 18 (5) for exactly this ruling. Sites still have no
  residual shard; an establishment with an unstated country stays
  unplaceable.
- **v1.7 — 2026-10-30 (owner battery 2026-10-30, items C/Q1–Q8,
  all approved as recommended; applied in integration pass 19).**
  Code dimension — §2.4 states the stated-not-inferred rule (a
  record carries a SIC only when a source states it for that
  company; the concordance never derives, sharpens, or backfills a
  code; general codes recorded as stated); §4.16 adds
  `data/ref_codes.csv` (the governed code universe across NAICS,
  SIC, CIP, CPC, HS, OpenAlex, seeded 79 rows incl. the
  category-level polymer bounds per the awesome-cluster-data
  doctrine); §4.17 adds `data/ref_code_map.csv` (SIC↔NAICS
  concordance, 39 pairs, reference only); §4.18 adds
  `data/code_assignments.csv` (stated-code assignments, org grain,
  seeded from the EDGAR majors substrate — 61 `primary` assignments as applied; every SIC grep-verified
  against the filer's submissions extract, zero phantoms);
  validators V-39–V-44. The CIP bound is the readme's three codes, per owner
  ruling 2026-10-30 (Q3) resolving the DECISIONS-vs-readme
  discrepancy in the Atlas's favor of the three. No existing table, field, or
  vocabulary changes; the `naics_*` columns are untouched.
- **v1.7.1 — 2026-10-31 (owner battery 2026-10-31, items B1–B29,
  all as recommended; applied in integration pass 29).**
  Owner-rulings micro-revision. Record motions applied in pass 29:
  four re-parents with their generated `parent_of` edges (EPS
  ORG-003910 under Sherwin-Williams ORG-000132, with the four
  EPS-operated sites re-pointed down; Durez ORG-000809 under SBNA
  ORG-004081; Royal Building Products ORG-001091 under Westlake
  ORG-003067, with the five parent-held Royal sites re-pointed
  down; Ventra ORG-001183 renamed to division grain and re-parented
  under Flex-N-Gate ORG-004272); one fold (Zodiac Pool Solutions
  ORG-004322 merged into Fluidra USA ORG-004250, generated
  `merged_into` edge REL-000341); the Patrick Industries re-grain
  (ORG-002547 renamed in place); nine ring restatements at org or
  site grain (B3, B4, B6 ×2 records, B7, B8, B10, B11, B12, B15,
  B16, B17); the Interplastic re-type (SITE-003762 `hq_only` →
  `hq_and_plant`, city → Vadnais Heights); Three60's trade name;
  and mechanics MC1–MC3. Doctrine recorded in §1's Owner rulings
  2026-10-31 subsection: precursor-only production → Ring 3 (B6,
  B17); ring boundary = process (B16); site-grain no-inheritance
  affirmed (B14); the tar-refinery distinguishing rule (B23) and
  the blending line (B28) codified; captive packaging out (B26);
  polymer-segment grain for multi-segment producers (B27, B29);
  Grace whole-company grain confirmed (B25). B5's LACC
  dual-parent exception is ruled but its application is deferred
  (Lotte endpoint unheld — §4.14.2 carries the deferral note; no
  validator change in this revision). B13 is an evidentiary hold
  and changes nothing. No field, vocabulary, or table changes.
- **v1.7.2 — 2026-10-31 (B5 completion; applied in integration
pass 30).** The §4.14.2 LACC dual-parent exception is in force:
the Lotte endpoint record `ORG-004623` (Lotte Chemical USA
Corporation, Houston TX; Tier B — the packet
designed Tier B, restated under V-25 at application, see the
pass-30 journal) was created through the normal record gate from the B5-completion packet; both authored
`parent_of` edges into `ORG-004202` are minted (REL-000342,
REL-000343; `effective_from` 2022-03-15, the date the 50/50 state
was reached); and the validator carries the named LACC_EXCEPTION
beside CPCHEM_EXCEPTION (V-27 requires both authored edges and
excludes them from column parity). `ORG-004202.parent_org_id`
stays empty by design. §4.14.2's v1.7.1 deferral paragraph is
replaced by the exception text, and §1's B5 battery bullet is
restated as applied. No field, vocabulary, or table changes.

- **v1.7.3 — 2026-10-31 (owner rulings 2026-10-31 — academic
layer, all as recommended; applied in integration pass 33).**
Four items. (1) People scope (R1): §4.9 is extended — research
staff at federal laboratories with real polymer programs are in
scope for `data/people.csv` alongside professors, under the same
public-facts discipline (AGENTS.md §6 amended in the same pass);
the verification standard adapts at lab grain (the laboratory's
own public staff/program pages must style the person as research
staff with polymer research stated; the affiliation recorded is
the laboratory; joint university appointments are recorded and
verified at the primary home institution). Doctrine only — no
people records are created by this revision, and the `role`
controlled vocabulary gains lab-staff values only with the first
lab-staff records. (2) Academic adjudication (R2): the
programs-spine materials-candidate adjudication rule is codified
in §1's Owner rulings 2026-10-31 (academic layer) subsection —
promotion on (a) a named polymer center/concentration, (b) a
polymer-named credential, or (c) ≥2 faculty with polymer-specific
stated research areas, volume never qualifying — with the
unit-scope line on leg (a) (the center/concentration must sit
inside the adjudicated unit itself; the UW–Madison PEC and Auburn
CPAC cases are the recorded precedents, settling Wave B friction
F1). (3) Vocabulary (R3): `minor` is added to the
`credential_types[]` enum (§4.6 and §4.11; the validator's
CREDENTIALS gains the value, and LEVEL_MAP maps it to none — a
minor derives no level of its own); the two minors previously
carried in prose are encoded in the same pass — PROG-000109
(Lehigh Materials Science and Engineering; the Minor in Polymer
Science and Engineering) and PROG-000118 (NC State Fiber and
Polymer Science; the graduate minor in Fiber and Polymer
Sciences), each with a dated conformance note in its `notes`.
(4) Identifiers (R4, owner ruling on Wave C question U1): the 14
`university_college` sub-unit ecosystem rows carry their parent
institution's `ipeds_unitid` by reference (fills listed in the
pass-33 journal; no evidence rows minted, following the pass-31
UNITID-fill precedent); §4.6's uniqueness doctrine is restated
(uniqueness binds the institution-grain holder) and validator
V-14 is amended to admit a repeated UNITID only where every
additional carrier names the institution-grain holder as its
`parent_institution_org_id`. No new tables or fields.

- **v1.7.4 — 2026-10-31 (first lab-staff records; applied in
integration pass 35).** The §4.9 `role` controlled vocabulary
gains the federal-laboratory research-staff values foreseen at
v1.7.3, taken from the lab roster wave's harvested stylings:
`research_scientist`, `staff_scientist`, `research_engineer`,
`senior_scientist`, `distinguished_scientist`, `group_leader`,
`senior_research_engineer`, `associate_scientist`,
`division_director`, `assistant_scientist`, and `named_chair`
(endowed laboratory chairs), with the wave's documented folds
(generic "Research Staff" / "researcher" → `research_scientist`;
"Section Head" → `group_leader`; Governor's Chair →
`named_chair`). No postdoc value is added: solely-postdoctoral
stylings remain out of scope. The validator's ROLES gains the
same values in the same pass. No new tables or fields; people
records remain outside the §4.13 evidence classes, their gate
citations riding in `sources[]`.

- **v1.7.5 — 2026-10-31 (Gate A rank line + leg-(c) styling
principle; applied in integration pass 37).** Two owner
rulings of 2026-10-31. (1) Faculty-rank line (§4.9): at
university grain the research-professor ranks (assistant /
associate / full research professor) count as faculty —
recorded `research_professor` — and staff-scientist and
research-associate stylings do not; lecturer ranks are
instructional faculty for program leg-(c) counts under §1.
Applied to the nine held R2 tranche-1 AMBIGUOUS rows: three
minted (Bhowmick, PERSON-000834; van der Vlies,
PERSON-000835; Wenhan Xu, PERSON-000836), six held out with
per-person dispositions recorded in the pass-37 journal; and
to the held RIT Materials Science & Engineering program row
(PROG-000146, leg-(c) count 2 including a principal
lecturer). (2) Styling principle (§1): leg (c) reads the
unit's own styling of its faculty, not the payroll home;
NC State MSE promoted on leg (c), count exactly 2
(PROG-000147, tier A), and ORG-002851's §4.11 rollup
regenerated. No new tables or fields; the validator is
unchanged.

- **v1.7.6 — 2026-11-01.** This revision records the owner battery
  2026-11-01, ruled "all as recommended" in session (`tasks/OWNER_BATTERY_2026-11-01.md`).
  - **Vocabulary added:**
    - `site_type`: `office_other`, `service_repair`.
    - `markets_served`: 9 terms, including `automotive_unspecified`.
    - `processes`: 6 terms.
    - `materials`: 4 terms.
    - `certifications`: `iso_45001`, `iso_17025`.
  - **Rules added:** the PIC CRM is never cited in a public row (validator
    V-50); no email-like string in a people profile URL (V-51); public-only
    `sources` (cleanup pass, not yet enforced); certification currency; the
    three-point NAICS confidence scale; `member_since` is a year field; Form
    5500 participant counts were admissible for employee bands at this revision
    (superseded by v1.19.5).
  - **Process rulings:** see §1 "Owner rulings — 2026-11-01".
  - **Validator:** gains V-45..V-51, enforcing existing MUSTs plus the new
    rules, with a shrink-only grandfather baseline in
    `scripts/validate_debt_baseline.json`.
  - **Data:** no data row is changed. Application is integrator work.
- **v1.7.7 — 2026-11-01.** Records the owner battery addendum R10–R13, ruled "as
  recommended" in session:
  - an optional `site_id` on `registry_links` for FRS / TRI_TRIFID / FDA_FEI
    (validator V-6 extended);
  - an employer `EIN` registry value with its shape check;
  - the note rule for edition-less certifications;
  - the site employee-band source precedence.

  No data row is changed.

- **v1.8 — 2026-11-02 (owner ruling 2026-11-02; applied in integration
  pass 43).** Evidence sharding: §4.13's single `data/evidence.csv`
  (20,069 rows / 7.6 MB, past the §2 revisit threshold and the hosted
  push cap) is partitioned into `data/evidence_*.csv` shards mirroring
  the record shards (sites/organizations by home shard; programs and
  ecosystem as single files). No evidence row's content changes; the
  migration carries the 201 pass-42 scope rows that could not be pushed
  in the single-file layout. Readers union the shards; writers route a
  new row to its record's home shard. The §2 watch item's "partition by
  year" sketch was not taken: the record-shard key keeps each pass's
  evidence writes inside the shard files that pass already touches and
  caps the largest file at ~1.4 MB.

- **v1.8.1 — 2026-11-02 (owner ruling 2026-11-02; applied in integration
  pass 44).** `IPEDS_UNITID` joins the §4.8 registry enum (6-digit shape
  enforced). Purpose: organizations-table institutions (a university
  whose record is an organization with sites, e.g. Delaware, Princeton,
  RIT, Houston) previously had no UNITID home — §4.6's column reaches
  only ecosystem `university_college` rows, and duplicating the org
  into ecosystem breaks the one-table-per-org invariant (pass 41's
  attempt, reverted in pass 43). Four links minted at application.

- **v1.8.2 — 2026-11-02 (owner ruling 2026-11-02; applied in integration
  pass 46).** `senior_lecturer` joins the §4.9 people role enum. The
  2026-10-31 rank line already counted lecturer ranks as faculty for
  program leg-(c) qualification; this revision extends the principle to
  people records, whose enum previously had no lecturer value at all.
  First application: PERSON-001055 (UMass Amherst), held out of pass 45
  pending this ruling.
- **v1.9 — 2026-11-03 (owner ruling 2026-11-03).** Adds the equipment layer
  (§3.7 equipment classes; §4.19 `data/equipment.csv`) and people engagement
  (§4.20 `data/people_engagement.csv`), following the Ohio Innovation
  Exchange review. Both are new single files that start empty, so no
  existing row changes. The validator gains V-52 (equipment) and V-53
  (engagement). `docs/schema/vocab.json` gains `EQUIPMENT_CLASSES`,
  `ACCESS_MODES` and `PEOPLE_ENGAGEMENT`.
- **v1.9.1 — 2026-11-03, owner battery B-VOC.** Applies B-VOC-1 through
  B-VOC-4, all ruled (a) in `tasks/OWNER_BATTERY_2026-11-03.md`: eight
  process terms and four material terms added in §3.1/§3.2, including eight
  explicitly unspecified terms across the two fields. Adds the two site
  other-note columns in §4.5. Applies the 59 MAP proposals, approved umbrella
  mappings, site TO_NOTE transfers and 16 DROP proposals. Monomers/intermediates
  remain outside the vocabulary: site occurrences go to other-note text;
  organization TO_NOTE occurrences stay in place. All WRONG_FIELD values,
  including Ring 3 labels and unruled product forms, remain unchanged.
- **2026-11-03 (owner battery B-BAND, ruled (a); `tasks/OWNER_BATTERY_2026-11-03.md`).** §4.13 `claim_type`
  gains `size_band`, a stated employee-size band and its source. Its source classes are `government_filing` or
  `own_site` only, with a ceiling of `supports_B`. It is not a must-have claim. The validator's V-22 enforces it, and
  `docs/schema/vocab.json` is regenerated. Backfill: one `size_band` evidence row for each of the 1,996 bands applied
  on 2026-11-02 (`tasks/size-band-evidence-2026-11-03/`). No record row changes.
- **v1.10 — 2026-11-04 (owner ruling 2026-11-04).** People records join
  the §4.13 evidence classes: `record_table` gains `people`, rows ride
  the single `data/evidence_people.csv` (born empty; §4.9's existing
  `sources[]` gate citations are grandfathered, never backfilled), and
  V-22/V-25 extend to the class mechanically (people must-have claims:
  `existence`, `scope`, `parent`). New §4.21 person identifier link
  table (`data/people_identifiers.csv`, born empty) carries ORCID on
  the §4.8 pattern — exact-iD minting only, one row per identifier
  value — enforced by new validator V-54. `docs/schema/vocab.json`
  gains `EVIDENCE_TABLES` and `PERSON_ID_TYPES`. No existing row in any
  table changes.
- **v1.11 — 2026-11-05 (owner battery 2026-11-04 B-NEWS, B-LINKEDIN, B-ARCHIVE, ruled (a); storage form of
  B-ARCHIVE ruled 2026-11-05).** §4.4 gains three optional organization columns, present on every row and born empty:
  `newsroom_url` (own domain only), `newsroom_feed_url` and `linkedin_url` (a navigation link, never evidence). New §4.22
  evidence archive link table (`data/archive_links.csv`, born empty) holds the Wayback capture of each evidence row's
  page, as a side table so no evidence row or builder header changes. New validator V-58 (the three columns' shape and
  the own-domain rule) and V-59 (the archive table). Every organization shard gains the three empty columns; no value in
  any existing column changes.

- **v1.11.1 — 2026-11-06 (owner ruling in session, 2026-11-06).** §4.9 `role`: "Deputy Group Leader" does not fold
  to `group_leader`; a deputy keeps the person's recognized rank with the exact title in `role_as_published`. Applied
  to PERSON-000621 (role `group_leader` → `research_scientist`, its value before PR #149); Kroonblawd stays held (#235).
  Consistent with B-LAB-PROJECT-LEADER (a). No new values, fields or validator rules.
- **v1.12 — 2026-11-06 (owner decisions B-CROSSWALK and attendee role, 2026-11-06).** §4.12.1 gains the nullable
  `pic_events_slug` column, last in `events.csv`, joining PIC's conferences series identities. V-61 checks each
  semicolon-separated slug's shape and prohibits repeating a slug in one cell or sharing it across event rows (renumbered
  from V-60 on 2026-11-09, when V-60 went to the licensed-source rule); CI does not check existence in
  the other repository. The owner-supplied `tasks/schema-v1-12/crosswalk.csv` populates the column without changing
  existing bytes. §4.12.2 gains `attendee`, limited to organizer-published lists of attending companies for named
  editions (no brochure lines or people-naming delegate lists: owner ruling 2026-11-09), with
  dated pre-show registration notes and the standing organizations-only rule. V-19 and the vocabulary export
  carry the new role. No participation row is added or changed.

- **v1.13.2 — 2026-11-16 (owner ruling in session, GEO-ZIP).** §4.5 permits a ZIP from a unique Census batch `Match, Exact` result to fill a blank site `zip` as reference address normalization, with the retained response as provenance and no separate evidence row. Existing ZIPs are never overwritten.

- **v1.13.3 — 2026-11-18 (records the owner ruling of 2026-11-16, "Strict matches").** §1 R13 gains SBA PPP historical job counts as a fourth employee-band source: blank bands only, dated to the loan, single-site Ohio-only organizations with an exact borrower name, street and city match. The ruling was applied in PR #348 before this record. No data row is changed by this revision.

- **v1.13.4 — 2026-11-18 (owner rulings 2026-11-18, items 1 and 1b: identifier URLs on people rows).** §1 gains P2b and the validator gains V-62 (an error on any people row whose `public_profile_url`, `lab_url` or `sources` carries a `?u=<network id>` or `/~<account>` URL; no baseline entries). Applied in the same PR to the 29 people rows that carried one (18 `?u=`, 11 `/~`): 23 rows cite an identifier-free page with new evidence rows (EVD-396100 to EVD-396125), 6 rows have the URL blanked, with any old evidence rows left as the record's source. Evidence rows are never edited (§4.13). `people.csv` changes only `public_profile_url`, `lab_url`, `sources` and `last_verified` on those rows.
- **v1.14 — 2026-11-18 (owner ruling 2026-11-18, "Into the Atlas").** §4.23 adds the IPEDS completions reference layer: `data/ipeds_institutions.csv` (343), `data/ipeds_programs.csv` (825) and `data/ipeds_completions.csv` (10,486 program-years, 1991-2023). `scripts/ipeds_build.py` generates them from `data/ipeds/raw_ipeds_national.json`, ported from polymer-programs-db build_db.py (a9d89b5) with every row equal. Validator V-63 enforces parity with the raw file. Reference data, never evidence. The hand-researched layers (credentials, global programs, society chapters, aliases, CIP-invisible programs) are phase-2 owner questions (`tasks/ipeds-layer-2026-11-18/README.md`). No existing data row is changed.
- **v1.15 — 2026-11-18 (owner rulings 2026-11-18b, items 3 and 6; `tasks/owner-rulings-2026-11-18b/README.md`).** (1) §1 P2b / V-62 is widened to `?unid=<id>` and `researchdirectory.uc.edu/p/<shortname>`; `fisid_<id>` is accepted. Applied in the same PR (`tasks/people-rulings-2026-11-18b/`): of the 9 `people.csv` rows the widened rule catches (3 `?unid=`, 6 UC `/p/`), 7 cite an identifier-free page with new evidence rows (EVD-396900 to EVD-396906) and 2 drop the identifier URL with no new evidence; the 13 `evidence_people` rows citing the UC form are never edited. `people.csv` changes only `public_profile_url`, `lab_url`, `sources` and `last_verified` on those rows. (2) §4.9 gains `status` and `status_date` (appended last in `people.csv`; validator V-64: `deceased` needs an ISO `status_date` and an affirmative (`supports_*`) `evidence_people` `liveness` row whose `claim_detail` starts `status=deceased`, observed on or after `status_date`); every existing row is blank. PERSON-000359 stays blank: no fetched page prints a dated death.
- **v1.15.1 — 2026-11-18 (owner ruling 2026-11-18, "Yes, if the page states plastics processing").** §4.11 prong (b) also admits a `training` row whose own description says it teaches plastics or polymer processing (the meaning of the chosen option, not a literal phrase). Site-wide navigation and a bare process word do not qualify. Applied in `tasks/prong-b-training-2026-11-18/` (3 rows). No validator change: the inclusion rule is adjudicated, not machine-checked.
- **v1.16 — 2026-11-18 (owner ruling 2026-11-18b item 2; `tasks/owner-rulings-2026-11-18b/README.md`).** §3.1 gains two process terms: `rubber_molding_transfer` (rubber transfer molding; beside `rubber_molding_compression`, and in the `rubber_molding` rollup) and `composites_spray_up` (spray-up open molding, distinct from `composites_hand_layup`). `scripts/validate.py` PROCESSES and `docs/schema/vocab.json` are updated. Applied in the same PR (`tasks/process-terms-2026-11-18b/`): `rubber_molding_transfer` unions into SITE-000562 `processes` (a tier C site; one `supports_C` evidence row, EVD-397200). SITE-000248 and the permit sites are untouched. No other data row changes.
- **v1.16.1 — 2026-11-19 (owner rulings 2026-11-18c; `tasks/owner-rulings-2026-11-18c/README.md`).** §4.12.2 wording only, no field or vocabulary change. The `attendee` role notes: the organizer's complete company list for a named edition counts even when printed in the organizer's own sponsorship brochure, and each row from it says so (the SAMPE 2026 list); a brochure line naming only some companies stays a marketing line. The harvest-only rule 1: a name the organizer wrote as a logo's alt or title text is on the list; a name rebuilt from a link URL or image file name is not. No validator change (both are adjudicated at harvest). Applied in `tasks/show-harvest-rulings-2026-11-19/`.
- **v1.16.2 — 2026-11-19 (owner rulings 2026-11-19; `tasks/owner-rulings-2026-11-19b/README.md`).** §4.12.1 gains worked seams 4–7 (binding precedent): a separately branded plastics sector show inside a multi-sector event is its own series (EXPOPLAST at ADM Montréal; seam 3 unchanged); tire and aftermarket trade shows qualify (tires are rubber products); a corrosion-and-coatings show that names coatings co-primary qualifies; composites-centered shows (Carbon Fiber, SAMPE Japan) and UV and EB curing of coatings, inks, adhesives and composites (RadTech) qualify; the Geosynthetics Conference does not (its subject is the civil-engineering uses of geosynthetics). No field, vocabulary or validator change. Applied in `tasks/new-series-2026-11-19/` (27 series rows, EVT-000072 to EVT-000098).
- **v1.16.3 — 2026-11-19 (owner ruling 2026-11-19c item 1; `tasks/owner-rulings-2026-11-19c/README.md`).** §3.6's `capability_type = process` `extrusion` ROLLUP row adds §3.1 `rubber_extrusion`, as `calendering` already covers `rubber_calendering`. No term is added to §3.1 or §3.6, so `scripts/validate.py` and `docs/schema/vocab.json` are unchanged. Applied in the same PR (`tasks/permit-rubber-extrusion-2026-11-19c/`): one `site_capabilities` row, SITE-000264 `extrusion` at `supports_C`. Item 2 of the same ruling (a direction word missing from a printed street breaks binding) changes no data.
- **v1.16.4 — 2026-11-19 (owner rulings 2026-11-19d; `tasks/owner-rulings-2026-11-19d/README.md`).** §4.12.2 wording only, no field or vocabulary change. The `attendee` role notes: the organizer's final list of registered companies for a named past edition is a list of attending companies, and each row from it quotes the list's heading (the Coatings Trends & Technologies Summit 2026 list, which #411 held for this ruling). No validator change (the list is adjudicated at harvest). Applied in the same PR: 44 `event_participation` rows. Items 2–4 of the same ruling (past editions in the conferences repo, EXPOPLAST continuing as ADM Plastiques, undated Great Lakes speaker pages) change no data here.
- **v1.17 — 2026-11-20 (owner-approved 2026-11-20, all three items; applied in this PR).** Evidence-integrity increment; no data row changes. (1) **No naked tier-A/B + archive at capture.** §4.13 gains the floor rule: a live tier-A (tier-B) record must carry ≥1 supporting evidence row at `supports_A` (`supports_B` or stronger) on any claim; tombstone statuses (`merged` / `tombstoned`) are out of scope. Validator V-65 enforces it through the debt mechanism with the adoption census grandfathered shrink-only in `scripts/validate_debt_baseline.json`: 2,747 naked of 10,161 live tier-A/B records (organizations 1,214; sites 1,324; ecosystem 78; programs 9; people 122 — 2,573 of them with no evidence rows at all) — the census is the re-verification queue, not a pardon. §4.22 gains archive at capture: an evidence row allocated above EVD-400501 (the adoption-day tree maximum) whose `source_ref` is an http(s) URL must carry its `archive_links` row in the same PR; named-source citations are exempt; validator V-66 enforces presence, with no baseline. (2) **scale_band completions conversion.** §4.6's conversion note (S3) extends: where no enrollment is published, a band may be derived from published completions (the §4.23 IPEDS layer keyed on UNITID × CIP, or an institution-published completions figure) on the same thresholds, with the basis — source, year, count — required in the program's evidence-row `claim_detail`; enrollment stays preferred, and a completions-derived band is named as such wherever reported. §4.11's `scale_band` row points at the amended note. (3) **Participation citations.** §4.12.2: `evidence_source_url` is the organizer URL or its §4.22-form archive ref; a staging pointer is never a published citation. Validator V-67 bars staging pointers from the published citation fields (`event_participation.evidence_source_url`; `source_ref` on evidence, code_assignments, relationships, site_capabilities, equipment, people_engagement) with the 185 legacy pointers grandfathered shrink-only (122 participation, 61 code_assignments, 2 evidence); the participation repairs are a separate data pass, not this revision. Validators V-65–V-67 are the first rules added since V-64.
- **v1.17.1 — 2026-11-20 (owner ruling 2026-11-20, "Close the zero-row leak"; `tasks/evidence-presence-floor-2026-11-20/README.md`).** §4.13 gains the presence floor for tier C/U and the validator gains V-68: every tier-C/U organizations, sites, ecosystem, programs and people record carries at least one `data/evidence_*.csv` row. It complements v1.17's V-65 (live tier-A/B at their own strength): new records are created at tier U or C (AGENTS.md §3), so V-68 is the rule that stops a create with no evidence row. The 858 tier-C/U records with none at adoption (organizations 182, sites 613, ecosystem 52, people 10, programs 1; main `d984d73e`, reconciled table by table against `scripts/audit_evidence_coverage.py`) are baselined under `V-68` in `scripts/validate_debt_baseline.json`, keyed `<record_table>:<record_id>:<identity fingerprint>` (a hash of the record's identity fields per AGENTS.md §3). Any other tier-C/U record with no row is an error, including a baselined record renamed, moved, re-pointed or repurposed without a new row. No data row is changed by this revision.
- **v1.19 — 2026-11-22 (owner ruling 2026-11-22, “I mean let’s add them all to the schema, why not” — battery candidates S-1…S-6, all six).** (1) **§4.8 identifier extension (S-1/S-3/S-4/S-5).** The registry enum gains `RCRA_EPA_ID`, `NPDES_PERMIT_ID`, `STATE_ENTITY_ID`, and `USDOT`, and the minting doctrine for `FRS` (ECHO/FRS program files, exact facility match or program-ID crosswalk, facility grain), `LEI` (GLEIF exact), and `SEC_CIK` (EDGAR exact) is codified; `STATE_ENTITY_ID` and `USDOT` are identity-only and may never support an address claim. **No identifier rows are minted by this revision** — minting rides the wave-1 join batches. Validator V-6: enum extended, facility grain extended to the two EPA permit-grain types, ID shapes for USDOT / RCRA_EPA_ID / NPDES_PERMIT_ID. (2) **Address roles (S-2).** §4.13 evidence gains a trailing `address_role` column (`physical` / `mailing` / `agent` / `registered_office`; empty = unspecified — the value on all 47,377 pre-existing rows) and the same-role ADDRESS_DIFF rule: a contradiction fires only between witnesses of the same role; cross-role differences are recorded, not contradictions. Validator V-22: field set extended; a present role must be in the vocabulary, and a role on a non-address claim warns. (3) **Derived site activity (S-6).** §4.5 sites gain `last_activity_date` / `last_activity_source`, a derived pair written only by `scripts/derive_last_activity.py` (never hand-edited), initially populated from the 2026-11-21 OSHA bulk extracts — tier-A matches only: 3,746 of 7,196 sites (1,357 `osha_inspection`, 2,389 `osha_ita`); tier-B matches (2,264 extract rows) are excluded by design. Year-precision witnesses contribute the filing year's period end (Dec 31) under the convention stated in §4.5; absence asserts nothing. Validator V-5: the pair is set together or not at all, the date is ISO, the source is in the vocabulary. `docs/schema/vocab.json` regenerated. No record, claim, or tier changes.
- **v1.19.2 — 2026-11-22 (owner ruling 2026-11-22, in session, "PIC-18 exactly").** §4.4 `hq_in_scope`: `ne_ohio` means the HQ county is in PIC-18 (`scripts/regions.py`); Carroll and Holmes are not `ne_ohio`. The earlier definition, a 20-county list marked "confirm once, then freeze in code", is replaced by a pointer to PIC-18; it differed from PIC-18 only by Carroll and Holmes. The owner ruling of 2026-11-03 (AGENTS.md §8) fixed PIC-18 as the reporting region and superseded the earlier lists for reporting; the stored-field reading is the 2026-11-22 ruling. 312 `organizations` rows (frame PIC-18, `tasks/region-labels-2026-11-22/`) whose HQ county is a PIC-18 county carried `pic12` (224), `ohio_other` (78) or `ohio_statewide` (10) and now carry `ne_ohio`. At this revision zero organization rows carry `pic12`; 84 carry `ohio_statewide` (79 with a named Ohio county outside PIC-18, 5 with no county), outside the enum and not decided here. The 20 rows in `record_errors.csv` are leads to verify at a source.

- **v1.19.3 — 2026-11-22 (owner ruling 2026-11-22, "Headcount age: 5 years", multiple choice).** §1 R13 gains an age limit: a filing sets an employee band only if it is dated within five years of the date the band is written (source date: ITA 31 December of the filing year; inspection open date; Form 5500 plan-year end; 2021-11-22 for the pass of 2026-11-22); older filings are held as leads with the reason `stale_over_5_years`. The ruling came out of the size sprint (`tasks/pic18-size-sprint-2026-11-22/README.md`), where 14 of the first 117 candidate fills rested on inspections of 1974 to 2015. No data row is changed by this revision.
- **v1.19.4 — 2026-11-22 (owner ruling 2026-11-22, "Add 'corporation'", multiple choice; and the round-13 follow-up on `ohio_statewide`).** (1) §4.4 `entity_type` enum gains `corporation`, the plain value for a legal name ending in Inc, Inc., Incorporated, Corp, Corp. or Corporation; public or private is not guessed, so the suffix never sets `corporation_public` or `corporation_private`, and Co, Company, Ltd and Limited stay `unknown`. `scripts/export_vocab.py`, `docs/schema/vocab.json` and `scripts/profile_fields.py` carry the new value. `tasks/entity-type-from-name-2026-11-22/` fills blank or `unknown` cells only, never overwriting: `corporation` 783, `llc` 228, `partnership` 4 organization rows in PIC-18 and the rest of Ohio (by frame in its README). (2) 79 organization rows with `hq_in_scope` = `ohio_statewide` and a named Ohio HQ county outside PIC-18 become `ohio_other` (`tasks/ohio-statewide-labels-2026-11-22/`); 5 with no county stay held. At this revision no organization row carries `pic12`.
- **v1.19.5 — 2026-11-22 (owner ruling 2026-11-22, round 14, "Leads only").** §1 R7 and R13 and §4.13 remove Form 5500 active-participant counts as a size-band source. They stay leads. The rules for OSHA ITA establishment records and OSHA inspections are unchanged. No data rows change.
- **v1.19.6 — 2026-11-23 (owner ruling, round 16, “Build it, archived pages count”).** §4.13 defines per-row own-site web proofs with capture replay and extends the street rule for recent archived company pages to market claims. No data rows change.
- **v1.19.7 — 2026-11-23 (owner ruling, “10 years, dated”).** §1 R13 replaces the five-year cutoff with ten years, shows the filing year, and gives a newer contradictory source precedence. Blind audit 12 samples the result.
- **v1.19.8 — 2026-11-23 (owner ruling, process and material vocabulary repair).** §3.1 admits Ring 3 service process subtype tokens for Ring 3 organizations and sites. §4.4 adds process and material other-note columns to organization shards.
- **v1.20.0 — 2026-11-24 (owner rulings 2026-11-24 10:29, multiple choice; all four were the recommended option).** (1) §4.13 adds the map-listing street route: a street from Overture Maps places (Google listings for the remainder) fills a blank site street only where it agrees with a second held source, by script, is labelled "from a map listing", never overwrites, leaves county to the physical address, and is capped at `supports_C` (the `tier_effect` line; §4.1 tier C); source class `platform_category`, no vocabulary addition. (2) and (3) §4.24 adds the generated per-value basis table (`stated`, `filing`, `implied`, `not_yet_checked`, `not_found_pending_refetch`, `map_listing`); unquoted process and market values stay public with their label, implied values stay labelled, and NOT_STATED values are withheld from display, never deleted, until a fresh fetch finds them or confirms absence. (4) §4.13 and §4.4 add the filing name-variant rule: an OSHA or EPA filing's name for the operator joins `trade_names[]` as `(OSHA filing name)` or `(EPA filing name)` when its distinctive words match a held name and its street and city match, checked by a second model family. §4.4 and §4.5 point to these. No data rows change; the generator, gate routes and fills follow in later PRs. Recorded in `DECISIONS.md`.
- **v1.20.1 — 2026-11-24 (implementation of §4.24; no ruling).** `scripts/value_basis.py` generates `data/value_basis.csv`; validator V-69 compares it with a fresh generation; reader verdicts are stored as `tasks/<folder>/VALUE_VERDICTS.csv` in the re-read lane's format, counted only when the folder's README names a second model family that checked the packet; precedence and the grain rule (`stated` and `filing` only from the value's own record) are fixed in §4.24; the site, graph pages and release bundle show labels and drop withheld values. `street_address` rows wait for the map-listing route. Recorded in `DECISIONS.md`.

- **v1.20.2 — 2026-11-24.** §4.4 and §4.13 require replayable own-site name and Ohio locality evidence for changed organization website fills. The site corpus fetcher refuses LinkedIn destinations. [Owner rulings 12:12](../DECISIONS.md#2026-11-24--owner-rulings-1212).
- **v1.21.0 — 2026-11-25 (owner rulings 2026-11-24 21:26, "LinkedIn should not be barred.", and 2026-11-25).** §4.13 adds source class `linkedin_company`: a logged-out company page, organization grain, a replayed capture, tier ceiling `supports_A` (proposed; owner to confirm); `size_band` admits it as a self-declared band capped at `supports_B`. §4.4 `linkedin_url` stays a navigation link. The binding gate gains the route (one labelled About-section field per row, an exact capture digest, the parent rule, organization-wide size bands only) and validator V-22 the class, its ceiling and its grain rules. No data rows change.
- **v1.21.1 — 2026-11-26 (owner rulings 2026-11-26 07:20, "Same ten-year rule", and 07:36, "Gate PR for PPP first").** §1 R13 extends the ten-year age limit (v1.19.7) to source 4, SBA PPP loans: a loan dated on or after the band-write date minus ten years. §4.13 states the PPP `size_band` row format and the binding-gate route that admits it (labelled `SBA PPP ` quote family, whitelisted borrower type, name, street and locality, size_band only). The gate PR carries both lines; the data PR that re-runs the PPP pass changes no SCHEMA text. No data row changes.

- **v1.21.2 — 2026-12-01 (owner rulings 2026-11-26 12:10 and 2026-12-01).** §4.13 adds the strict filing and registry defaults for added or changed structured evidence. Organization locality uses the sole active Ohio site rule, undated ECHO/FRS/GLEIF use `observed_date`, and the age window is ten years for every family. Recorded in `DECISIONS.md`. No data rows change.

- **v1.21.3 — 2026-12-01 (owner ruling 13:31, item 1).** §4.14.3 adds `offers_line_from` distributor line offers with an optional held producer ID, replayed own-site evidence and V-70. The schema PR changes no data rows.

- **v1.22.0 — 2026-12-05 (owner rulings 2026-12-04 17:00, "Allow a labelled fill now"; 2026-12-05 by 08:06, "PPP-style rule (Recommended)"; 2026-12-05 about 19:14, "Docs PR now, bands only (Recommended)").** §1 R13 gains source 5: a library business directory's size range fills a blank `employee_band_site` only, where name, street, city and ZIP5 equal the site's, lowest in precedence. §4.13 admits `source_class=directory` for `size_band` rows from source 5 alone, capped at `supports_C`, and states the row format and the gate conditions. The owner's option text said "tier C ceiling" and named no source class; the revision reads it as `directory` with ceiling `supports_C` (the controller's reading, as the map-listing route was read). No vocabulary changes. The gate route (`judge_directory`) is not built, so no row is admitted and no data row changes. Streets stay parked: of 24 blank-street sites a directory record reaches, 1 has a second held source that agrees, below the 3 needed. Recorded in `DECISIONS.md`.

- **v1.22.1 — 2026-12-06 (owner ruling 2026-12-06 14:33, "Spelling fix, then fill (Recommended)").** §1 R13 source 5 and §4.13: the directory band route reads a spelling difference in the company name (case, punctuation, "&" and "and", the long and short spelling of the same company ending) and in the street (case, a period, the suffix and direction words of `atlas.SUFFIX`) as equal. An ending on one side only, a different ending and a leading "The" added or dropped stay HELD at the value check; a different suffix kind or direction, an added, missing or reordered name word, "Limited" against "Ltd" where the operator holds no name without the ending, and a different city keep the FAIL the earlier legs give; "Limited" against "Ltd" passes where the operator also holds the name without the ending (§4.13 lists each). Only ASCII punctuation is a space in a name, and a suite or unit part compares as folded text. No vocabulary change; no data row changes. Recorded in `DECISIONS.md`.

- **v1.23.0 — 2026-12-11 (owner decision 20:52 EST).** §4.15 adds
  `review_status` to site capabilities. A review hold preserves the
  record and excludes the claim from live use pending direct site
  proof and review. The first application covers 41 claims based on
  the principal-facilities table of Avient's 2025 10-K.

- **v1.24.0 — 2026-12-14.** §4.25 adds `test_methods`, `lab_test_offerings`, `lab_accreditations`
  and `accreditation_scope_methods`, with validator V-71. All four are additive. No vocabulary, ring or existing
  column changes. The first rows are a pilot at existing Ohio hosts from their own pages and two dated accreditation
  scopes (`tasks/lab-finder-2026-12-14/`). Recorded in `DECISIONS.md`.

- **v1.24.1 — 2026-12-19.** §4.25 appends optional `request_url` to `lab_test_offerings`.
  Previous databases still render without request links. No vocabulary changes.

- **v1.24.2 — 2026-12-20.** §4.25 adds optional, dated A2LA commercial availability on certificates.

- **v1.24.3 — 2026-12-23 (owner ruling 2026-12-23).** §4.13 adds the SAM.gov public extract route: a site's address and existence,
  from an active registration that is not D&B-sourced. No vocabulary or data change.

- **v1.24.4 — 2026-12-24 (owner ruling 2026-12-24).** §4.13 lets an OSHA Form 300A `size_band` row bind on the filing's company field,
  so a plant field that is only a label no longer stops it. No vocabulary or data change.

- **v1.24.5 — 2026-12-25 (owner ruling 2026-12-25, "Yes, every state").** §4.4 and §4.13 admit an organization website in any state. The
  page must show a held name and a held place in one quote, as before. Outside Ohio the place must be printed with its state. The Ohio
  test, the own-domain test, the evidence row and the capture replay do not change. No vocabulary or data change.

- **v1.24.6 — 2026-12-25 (owner rulings 2026-12-25, "Yes, any state" and "Yes, with address").** §4.13 lets the filing's company field prove a new
  plant's existence, address, code and liveness, and lets a new company in any state enter on the filing for its one plant, at tier C or U
  with its head office blank. §4.4 notes the blank head office. No vocabulary or data change.

- **v1.24.7 — 2026-12-25 (owner ruling 2026-12-25).** §3.7 adds five equipment classes, `xps`, `contact_angle`, `particle_size_analyzer`, `uv_vis` and
  `surface_area_porosity`, and says what each takes. A separate data change moves the instruments that now sit in `other_specified_in_notes`. No row changes here.

- **v1.24.9 — 2026-12-26 (owner ruling 2026-12-26).** §4.13 adds the A2LA certificate route for a site's scope. No vocabulary, column or
  data row changes. v1.24.6 and v1.24.8 are held by open branches.

- **v1.24.10 — 2026-12-27 (owner ruling 2026-12-27, "Yes, lowest grade").** §4.13 lets the industry code on a new plant's or company's OSHA Form 300A filing
  state its scope when only the company field names the company. No vocabulary, column or data row changes.

- **v1.24.11 — 2026-12-27 (four owner rulings of 2026-12-27).** §4.13 lets a new company bring several plants, each on its own OSHA Form 300A filing. §1
  places contract coaters and four named plants. §4.19 counts a commercial lab that offers testing to customers as `fee_for_service`. No vocabulary, column or
  data row changes.

- **v1.24.12 — 2026-12-27 (owner ruling 2026-12-27, "Same name or same street").** §4.13 lets a new company enter under the name it goes by when its OSHA Form 300A filing gives another name for it. No vocabulary or column
  changes. The same ruling covers plants of companies that the Atlas already holds; those wait for a change to the gate.

- **v1.24.13 — 2026-12-27 (owner ruling 2026-12-27, "Yes, no joint ventures").** §4.13 lets an owner's yearly SEC subsidiary list show that it owns a company the Atlas holds. No vocabulary or column changes.

- **v1.24.14 — 2026-12-28 (owner rulings 2026-12-28, "Yes, its own page" and "Yes, three years in a row").** §4.13 says what may show that a plant the Atlas holds belongs to another company: a page of that company that prints the plant's address, or its
  three latest OSHA Form 300A filings in a row for the street. No vocabulary, column or data row changes.

- **v1.24.15 — 2026-12-28 (owner ruling 2026-12-28, "Yes, with a sale check").** §4.13 lets a page on the owner's own website show that it owns a company the Atlas holds. No vocabulary, column or data row changes.

- **v1.24.16 — 2026-12-28 (owner ruling 2026-12-28, "Yes, two AIs must agree").** §4.13 lets a new plant of a company the Atlas holds enter on an OSHA filing that uses another name of that company, on two saved readings. No vocabulary, column or data row changes.
- **v1.26.0 — 2026-12-29 (owner rulings 2026-12-29, "Yes, but daily" and "Yes, that rule (Recommended)").** §4.26 adds the daily release: it reads the archived page of each new fact and leaves out what it could not read or what lacks its quote. No data change.
- **v1.25.0 — 2026-12-29 (owner rulings 2026-12-29, "Approve all five (Recommended)").** New §4.26. The four fields leave the company and plant tables, and their evidence and archive rows leave theirs; `scripts/facts.py fill` writes them back. `data/value_basis.csv` is no longer committed. No fact is added or lost.
