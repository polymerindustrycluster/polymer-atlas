#!/usr/bin/env python3
"""Validate the Polymer Atlas CSVs. Stdlib only. Exit 1 on any error.

Checks (v1 gate + schema additions through v1.19, per AGENTS.md / docs/SCHEMA.md):
- org_id / site_id format and uniqueness
- ring_primary in 1..5; verification_tier in A/B/C/U
- every record has >=1 source; tier A/B records must have last_verified
- NAICS, when present, must carry source_type + confidence
- Ohio sites must have a county (owner-ruling 2026-10-29 parcel-queue exception)
- sites.org_id must exist in the organizations_*.csv shards or ecosystem.csv
- [v1.2] pic_relationship_stage must NOT be present (retired at v1.2)
- [v1.1] organizations/sites new-column presence + shape checks
- [v1.2] membership citation rule: pic_member=true requires a
  polymerindustrycluster.org membership_source_url; no orphan citations
- [v1.1] registry_links.csv: FK, registry enum, ID formats, uniqueness
- [v1.18] registry_links EIN dedupe alarm: one EIN value on at most one org (§4.8)
- [v1.2] members.csv: MBR ids, record_class/FK discipline, flag cross-check
- [v1.2] ecosystem record_grain + program/office grain checks
- [v1.2] people.csv: exact header, no contact fields, CRM-source tripwire
- [v1.3] ecosystem §4.6 drift fix: an institution-grain polymer_program=true
  claim must carry polymer_program_url (dated FLAGGED exception list warns,
  never blocks); parent_institution_org_id FK + self-parent check
- [v1.3] ipeds_unitid / ror_id confined to university_college rows, unique
- [v1.3] programs.csv discipline (PROG ids, FK, type/credential/level/CIP/
  completions) and institution rollups recomputed and compared; program
  grain in ecosystem.csv is an error; people.program_org_id → programs.csv
- [v1.5] events layer (§4.12): events.csv + event_participation.csv
  discipline (V-17..V-21)
- [v1.6] evidence contract (§4.13), relationships parity, liveness,
  tier-1 qualifier, capabilities and site fields (V-22..V-33); state-shard
  layout (Appendix C, V-34..V-38)
- [v1.7] code dimension (§2.4, §4.16-§4.18, V-39..V-44); grandfathered
  debt mechanism for pre-existing MUST violations (V-45..V-51), incl.
  [v1.7.6] the CRM-source bar (V-50) and the people-URL guard (V-51)
- [v1.8] evidence partitioned into data/evidence_*.csv shards mirroring
  the record shards — the union the evidence checks read
- [v1.9] equipment (§4.19, V-52) and people engagement (§4.20, V-53)
- [v1.10] evidence record_table gains people (§4.13): TABLE_IDS/TABLE_TIER/
  MUST_HAVE extended; data/evidence_people.csv joins the evidence union
- [v1.10] people_identifiers.csv (§4.21): person FK, identifier-type enum,
  ORCID shape, one row per identifier value (V-54)
- [v1.11] newsroom / LinkedIn columns (§4.4, V-58) and evidence archive
  links (§4.22, V-59); an evidence row never cites a licensed publication
  (AGENTS.md §5, V-60)
- [v1.12] events cross-repo identity: pic_events_slug (V-61)
- [v1.13.4, widened v1.15] no personal-account identifier URL in a
  people row (§1 P2b, V-62)
- [v1.14] IPEDS completions layer (§4.23): the three generated tables
  must equal a fresh derivation from the raw file (V-63)
- [v1.15] people status / status_date (§4.9, V-64)
- [v1.17] no naked tier-A/B (§4.13 floor rule, V-65; the adoption census is
  grandfathered in the debt baseline, shrink-only), archive at capture
  (§4.22, V-66), and no staging pointer in a published citation field
  (§4.12.2, V-67; legacy pointers grandfathered the same way)
- [v1.17.1] V-68 presence floor for tier C/U (§4.13): every tier-C/U record has
  >=1 evidence row (V-65 covers tier A/B); adoption-day gaps are baselined
- [v1.19] §4.8 registry enum gains RCRA_EPA_ID / NPDES_PERMIT_ID /
  STATE_ENTITY_ID / USDOT (V-6: facility grain extended to the two EPA
  permit-grain types, ID shapes for USDOT / RCRA / NPDES); evidence
  address_role vocabulary (V-22; empty = unspecified); sites derived
  last_activity_date / last_activity_source discipline (V-5)
"""
import csv, json, os, re, sys
from datetime import date, datetime
from pathlib import Path
from urllib.parse import urlparse

TODAY = date.today().isoformat()

if __package__:
    from . import atlas, lab_finder
else:
    import atlas, lab_finder

ROOT = Path(__file__).resolve().parent.parent
# ATLAS_DATA_DIR lets scripts/test_validate.py run the validator against a
# mutated copy of data/. Unset in normal use.
DATA = Path(os.environ["ATLAS_DATA_DIR"]) if os.environ.get("ATLAS_DATA_DIR") else ROOT / "data"
import facts
facts.require_filled(DATA)
errors, warnings = [], []

def load(name, new_file=False):
    p = DATA / name
    if not p.exists():
        if new_file:
            errors.append(f"{name}: file missing (canonical from schema v1.2)")
            return [], []
        raise FileNotFoundError(name)
    with open(p, newline="", encoding="utf-8") as f:
        rdr = csv.DictReader(f)
        return list(rdr.fieldnames or []), list(rdr)

def vals(s):
    return [v.strip() for v in (s or "").split(";") if v.strip()]

PIC_HOST = "polymerindustrycluster.org"

def check_membership(fname, i, r, rid):
    pic = (r.get("pic_member") or "").strip()
    url = (r.get("membership_source_url") or "").strip()
    since = (r.get("member_since") or "").strip()
    if pic not in {"true", "false", ""}:
        errors.append(f"{fname}:{i} {rid} pic_member must be true/false/empty")
    if pic == "true":
        if not url:
            errors.append(f"{fname}:{i} {rid} pic_member=true without membership_source_url")
        elif urlparse(url).hostname != PIC_HOST:
            errors.append(f"{fname}:{i} {rid} membership_source_url is not the public PIC website list (AGENTS.md §5.1)")
    else:
        if url:
            errors.append(f"{fname}:{i} {rid} membership_source_url on a non-member record")
        if since:
            errors.append(f"{fname}:{i} {rid} member_since on a non-member record")
    if since and not re.fullmatch(r"\d{4}", since):
        errors.append(f"{fname}:{i} {rid} member_since is not a 4-digit year")

OWNERSHIP = {"public_company", "private_company", "private_equity_portfolio", "family_owned",
             "employee_owned", "nonprofit", "government", "academic", "cooperative", "unknown"}
CERTS = {"iso_9001", "iso_14001", "iatf_16949", "iso_13485", "as9100", "fda_registered",
         "cleanroom_iso7", "cleanroom_iso8", "itar", "ul_recognized", "nsf_certified_products", "glp_gmp",
         "iso_45001", "iso_17025"}  # iso_45001 + iso_17025 added at v1.7.6 (owner ruling 2026-11-01, R3b/R8)
GEO_PRECISION = {"rooftop", "parcel", "address_interpolated", "zip_centroid", "city_centroid"}
REGISTRIES = {"LEI", "OHIO_SOS_CHARTER", "WIKIDATA", "SEC_CIK", "SEC_CIK_PARENT_FILER",
              "FRS", "TRI_TRIFID", "FDA_FEI", "EIN_NONPROFIT", "UEI",
              "EIN", "IPEDS_UNITID",
              "RCRA_EPA_ID", "NPDES_PERMIT_ID", "STATE_ENTITY_ID", "USDOT"}
              # EIN at v1.7.7 (R11); IPEDS_UNITID at v1.8.1, owner ruling 2026-11-02;
              # RCRA_EPA_ID / NPDES_PERMIT_ID / STATE_ENTITY_ID / USDOT at v1.19 (owner ruling 2026-11-22)
CREDENTIALS = {"phd", "ms", "bs", "aas_associate", "certificate", "registered_apprenticeship",
               "incumbent_worker_training", "noncredit_workforce", "minor"}  # minor added at v1.7.3 (owner ruling R3)
ENGAGEMENT = {"research_collaboration", "student_projects_capstone", "internships_coops",
              "testing_characterization_access", "lab_facility_access", "licensing_tech_transfer",
              "training_seats_open_enrollment", "customized_employer_training"}
OFFICE_MODES = {"licensing", "sponsored_research", "startup_formation", "materials_transfer", "facility_access"}
PROGRAM_TYPES = {"degree", "certificate", "apprenticeship", "center", "training",
                 "lab_facility", "course"}  # lab_facility + course added at v1.3 (V-8 amendment note)
LEVEL_MAP = {"phd": "doctorate", "ms": "master", "bs": "bachelor",
             "aas_associate": "associate", "certificate": "certificate",
             "registered_apprenticeship": None, "incumbent_worker_training": None,
             "noncredit_workforce": None,
             "minor": None}  # [v1.7.3] a minor derives no level of its own; it rides its host program's level
LEVELS = {"certificate", "associate", "bachelor", "master", "doctorate", "none"}
CIP_SOURCE_TYPES = {"institution_published", "ipeds_listing", "researcher_inferred"}
ROLES = {"professor", "associate_professor", "assistant_professor", "research_professor",
         "center_director_professor",
         # [v1.8.2] lecturer ranks are faculty for people records (owner ruling 2026-11-02)
         "senior_lecturer",
         # [v1.7.4] federal-laboratory research-staff values (§4.9 scope extension)
         "research_scientist", "staff_scientist", "research_engineer", "senior_scientist",
         "distinguished_scientist", "group_leader", "senior_research_engineer",
         "associate_scientist", "division_director", "assistant_scientist", "named_chair"}
PROCESSES = {"injection_molding", "injection_molding_micro", "injection_molding_lsr_silicone",
             "insert_overmolding", "two_shot_molding", "blow_molding_extrusion", "blow_molding_injection",
             "blow_molding_stretch", "extrusion_film_blown", "extrusion_film_cast", "extrusion_sheet",
             "extrusion_profile", "extrusion_pipe_tube", "extrusion_wire_cable_coating",
             "thermoforming_vacuum", "thermoforming_pressure", "rotational_molding", "compression_molding",
             "transfer_molding", "calendering", "foam_molding_bead", "foam_molding_structural",
             "foam_extrusion", "foam_fabrication", "blow_molding", "rubber_mixing_compounding",
             "rubber_molding_compression", "rubber_molding_transfer", "rubber_molding_injection", "rubber_extrusion",
             "rubber_calendering", "tire_manufacturing", "tire_retreading", "latex_dipping_foaming",
             "hose_belting_manufacturing", "vulcanization_curing_services", "polymerization",
             "compounding_extrusion", "custom_compounding", "color_masterbatch", "pulverizing_grinding_resin",
             "coating_formulation", "adhesive_sealant_formulation", "ink_formulation", "silicone_formulation",
             "composites_hand_layup", "composites_spray_up", "composites_rtm_infusion", "composites_pultrusion",
             "composites_filament_winding", "composites_compression_smc_bmc", "composites_prepreg_autoclave",
             "additive_manufacturing_polymer", "additive_manufacturing_polymer_production",
             "additive_manufacturing_metal", "plastics_machining_cnc", "plastics_fabrication_welding",
             "die_cutting_converting", "laminating", "coating_applying", "printing_decorating_plastics",
             "assembly_secondary_ops", "ultrasonic_solvent_bonding", "recycling_mechanical",
             "recycling_chemical_pyrolysis", "recycling_chemical_solvolysis", "regrind_pelletizing",
             "mold_tool_making", "tooling_repair_maintenance",
             # [v1.7.6] owner ruling 2026-11-01 (battery R3a/R8)
             "additive_dry_blending", "pigment_colorant_dispersion", "pressure_sensitive_tape_manufacture",
             "potting_encapsulation_casting", "fluoropolymer_lining", "thermoforming_unspecified",
             # [v1.9.1] owner battery B-VOC, 2026-11-03
             "extrusion_unspecified", "compounding_unspecified", "fabrication_unspecified",
             "foam_production_unspecified", "molding_unspecified", "recycling_unspecified",
             "rubber_molding_unspecified", "reaction_injection_molding",
             # [v1.13] owner battery 2026-11-12 (S2)
             "dyeing_finishing", "fiber_formation"}
RING3_PROCESSES = {"tooling_mold_die", "machinery_equipment", "automation_robotics",
                   "distribution", "recycling_recovery", "testing_lab", "rd_design_engineering",
                   "contract_services", "chemical_equipment_supply_polymer_specific"}  # §3.1 [v1.19.8]
MATERIALS = {"thermoplastics", "thermosets", "elastomers_rubber", "thermoplastic_elastomers_tpe_tpu",
             "silicones", "fluoropolymers", "bioplastics_biobased", "recycled_content_pcr_pir",
             "composites_frp", "composites_carbon", "composites_thermoset", "composites_thermoplastic",
             "foams_polymeric", "films_flexible_packaging", "coatings", "adhesives_sealants",
             "inks_colorants_masterbatch", "abs", "polyethylene_pe", "polypropylene_pp", "pvc",
             "pet_petg", "polystyrene_ps_hips", "polycarbonate_pc", "nylon_pa", "acetal_pom",
             "peek_high_performance", "epoxy", "polyurethane_pu", "phenolic", "melamine_urea_formaldehyde",
             "natural_rubber_nr", "sbr", "epdm", "nitrile_nbr", "neoprene_cr", "viton_fkm", "pla", "pha",
             "other_specified_in_notes",
             # [v1.7.6] owner ruling 2026-11-01 (battery R8)
             "asa", "specialty_elastomers", "polyester_vinyl_ester_resins", "acrylic_pmma",
             # [v1.9.1] owner battery B-VOC, 2026-11-03
             "carbon_black", "polymer_additives", "thermoplastic_olefin_tpo", "composites_unspecified",
             # [v1.13] owner battery 2026-11-12 (S1) — dual-listed with RESEARCH_SUPPLEMENT
             "liquid_crystals"}
RESEARCH_SUPPLEMENT = {"polymer_physics", "rheology", "polymer_synthesis", "degradation_biodegradation",
                       "recycling_circularity", "composites_mechanics", "membranes_separations",
                       "biomedical_polymers", "additive_manufacturing_science", "characterization_methods",
                       "sustainable_feedstocks", "elastomer_science",
                       # [v1.13] owner battery 2026-11-12 (S1)
                       "liquid_crystals"}
RESEARCH_VOCAB = PROCESSES | MATERIALS | RESEARCH_SUPPLEMENT

# [pass 14 Stage C] Shard discovery (SCHEMA Appendix C): organizations and
# sites load as the union of their per-state shards. Pre-existing checks run
# over the union unchanged and keep the logical table names in messages;
# the shard rules V-34..V-38 below use the real file names.
def load_union(prefix):
    files = sorted(DATA.glob(f"{prefix}_*.csv"))
    if not files:
        errors.append(f"{prefix}: no shard files found (Appendix C layout)")
        return [], [], {}
    all_fields, all_rows, per_file = None, [], {}
    for f in files:
        flds, rows = load(f.name)
        if all_fields is None:
            all_fields = flds
        per_file[f.name] = (flds, rows)
        all_rows.extend(rows)
    return all_fields, all_rows, per_file
org_fields, orgs, ORG_SHARDS = load_union("organizations")
site_fields, sites, SITE_SHARDS = load_union("sites")
eco_fields, eco = load("ecosystem.csv")
_, links = load("registry_links.csv", new_file=True)
_, members = load("members.csv", new_file=True)
people_fields, people = load("people.csv", new_file=True)
prog_fields, programs = load("programs.csv", new_file=True)
event_fields, events = load("events.csv", new_file=True)
part_fields, participation = load("event_participation.csv", new_file=True)
# [v1.8] Evidence is sharded (SCHEMA SS4.13): the logical evidence table is
# the union of data/evidence_*.csv shards; a legacy data/evidence.csv, when
# present, is read as part of the union (dual-read during migration).
def load_evidence():
    files = sorted(DATA.glob("evidence_*.csv"))
    legacy = DATA / "evidence.csv"
    if not files and legacy.exists():
        files.append(legacy)
    if not files:
        errors.append("evidence.csv: file missing (canonical from schema v1.2)")
        return [], []
    all_fields, all_rows = None, []
    for f in files:
        flds, rows = load(f.name)
        if all_fields is None:
            all_fields = flds
        elif flds != all_fields:  # V-22 checks the first shard's header against EVD_FIELDS; every other shard must equal it
            errors.append(f"{f.name}: header differs from {files[0].name} (V-22)")
        all_rows.extend(rows)
    return all_fields, all_rows
evd_fields, evidence = load_evidence()
rel_fields, relationships = load("relationships.csv", new_file=True)
cap_fields, capabilities = load("site_capabilities.csv", new_file=True)
eqp_fields, equipment = load("equipment.csv", new_file=True)
eng_fields, engagement = load("people_engagement.csv", new_file=True)
lab_tables = {n: load(f"{n}.csv", new_file=True) for n in lab_finder.FIELDS}  # [v1.24] §4.25, V-71
pil_fields, person_links = load("people_identifiers.csv", new_file=True)
arc_fields, archive_links = load("archive_links.csv", new_file=True)  # [v1.11] §4.22; not an evidence_*.csv shard

# [v1.7] Code dimension tables (SCHEMA SS4.16-SS4.18). Missing = error:
# from v1.7 these are canonical files, not optional increments.
def _load_v17(name):
    if not (DATA / name).exists():
        errors.append(f"{name}: file missing (canonical from schema v1.7)")
        return [], []
    return load(name)
rc_fields, ref_codes = _load_v17("ref_codes.csv")
rm_fields, ref_code_map = _load_v17("ref_code_map.csv")
ca_fields, code_assignments = _load_v17("code_assignments.csv")

# V-2: retired column must not ship
for fname, fields in (("organizations.csv", org_fields), ("ecosystem.csv", eco_fields)):
    if "pic_relationship_stage" in fields:
        errors.append(f"{fname}: pic_relationship_stage present — retired at schema v1.2; values are archived in staging; the column must not ship")

# V-3b [v1.6]: new columns on organizations + sites
for col in ("last_activity_evidence_date", "liveness_signal", "monitor_watch",
            "tier1_qualifier", "tier1_qualifier_basis"):
    if col not in org_fields:
        errors.append(f"organizations.csv: missing v1.6 column {col}")
for col in ("county_source", "site_group_id"):
    if col not in site_fields:
        errors.append(f"sites.csv: missing v1.6 column {col}")
# V-3c [v1.11]: optional organization columns, present on every row (owner battery B-NEWS, B-LINKEDIN)
for col in ("newsroom_url", "newsroom_feed_url", "linkedin_url"):
    if col not in org_fields:
        errors.append(f"organizations.csv: missing v1.11 column {col}")

# V-3d [v1.19.8]: organization capability note columns (SCHEMA §4.4)
for col in ("processes", "materials"):
    note_col = f"{col}_other_note"
    if (col, note_col) not in zip(org_fields, org_fields[1:]):
        errors.append(f"organizations.csv: v1.19.8 requires {note_col} immediately after {col}")

# V-3: organizations new columns
for col in ("year_founded", "stock_ticker", "ownership_type", "certifications",
            "pic_member", "member_since", "membership_source_url"):
    if col not in org_fields:
        errors.append(f"organizations.csv: missing v1.1/v1.2 column {col}")

org_ids = set()
org_member_true = set()
for i, r in enumerate(orgs, 2):
    oid = r["org_id"].strip()
    if not re.fullmatch(r"ORG-\d{6}", oid):
        errors.append(f"organizations.csv:{i} bad org_id {oid!r}")
    if oid in org_ids:
        errors.append(f"organizations.csv:{i} duplicate org_id {oid}")
    org_ids.add(oid)
    if r["ring_primary"].strip() not in {"1", "2", "3", "4", "5"}:
        errors.append(f"organizations.csv:{i} {oid} ring_primary not 1-5")
    if r["verification_tier"].strip() not in {"A", "B", "C", "U"}:
        errors.append(f"organizations.csv:{i} {oid} bad verification_tier")
    if not r["sources"].strip():
        errors.append(f"organizations.csv:{i} {oid} has no source")
    if r["verification_tier"].strip() in {"A", "B"} and not r["last_verified"].strip():
        errors.append(f"organizations.csv:{i} {oid} tier A/B without last_verified")
    if r["naics_primary"].strip():
        if not r["naics_primary_source_type"].strip() or not r["naics_confidence"].strip():
            errors.append(f"organizations.csv:{i} {oid} NAICS without provenance/confidence")
    if not r["description_1line"].strip():
        warnings.append(f"organizations.csv:{i} {oid} missing description_1line")
    succ = r.get("successor_org_id", "").strip()
    if succ and succ not in org_ids and succ == oid:
        errors.append(f"organizations.csv:{i} {oid} is its own successor")
    yf = (r.get("year_founded") or "").strip()
    if yf and not (re.fullmatch(r"\d{4}", yf) and 1600 <= int(yf) <= int(TODAY[:4])):
        errors.append(f"organizations.csv:{i} {oid} year_founded is not a 4-digit year from 1600 to this year")
    ot = (r.get("ownership_type") or "").strip()
    if ot and ot not in OWNERSHIP:
        errors.append(f"organizations.csv:{i} {oid} ownership_type {ot!r} not in SCHEMA §4.4 enum")
    for c in vals(r.get("certifications")):
        if c not in CERTS:
            errors.append(f"organizations.csv:{i} {oid} certifications value {c!r} not in §3.4 vocabulary")
    check_membership("organizations.csv", i, r, oid)
    if (r.get("pic_member") or "").strip() == "true":
        org_member_true.add(oid)

eco_ids = {r["org_id"].strip() for r in eco}
all_ids = org_ids | eco_ids

# V-8/V-9/V-10: ecosystem grains + membership
# [pass-15 waiver, owner ruling 2026-10-30] Merged-status ecosystem tombstones that name a
# programs.csv successor are EXEMPT from the SCHEMA §4.6 ecosystem_subtype MUST (see the waiver
# text in docs/SCHEMA.md §4.6). No subtype check is enforced here today; this note records
# that the exemption is deliberate, so a future subtype check must exempt status=merged rows
# whose notes name a PROG- successor rather than flagging them.
# [v1.3 amendment] record_grain narrows to institution|office: program records
# live in data/programs.csv (§4.11), and the v1.2 program-grain columns are
# retired — their substance is enforced on programs.csv by V-15.
eco_by_id = {}
eco_member_true = set()
ECO_NEW = ("record_grain", "parent_institution_org_id", "public_door_url",
           "office_name", "tto_url", "industry_partnership_modes",
           "technology_areas", "pic_member", "member_since", "membership_source_url",
           "polymer_program_url", "ipeds_unitid", "ror_id")
ECO_RETIRED_V13 = ("program_name", "program_type", "credential_types", "program_url",
                   "specialty_processes", "specialty_materials", "research_areas",
                   "engagement_modes", "apprenticeship_registered",
                   "employer_custom_training", "admissions_status", "facilities_note",
                   "scale_band")
for col in ECO_NEW:
    if col not in eco_fields:
        errors.append(f"ecosystem.csv: missing schema column {col}")
for col in ECO_RETIRED_V13:
    if col in eco_fields:
        errors.append(f"ecosystem.csv: {col} present — program-grain columns retired at schema v1.3; program records live in data/programs.csv")
for i, r in enumerate(eco, 2):
    oid = r["org_id"].strip()
    eco_by_id[oid] = r
    grain = (r.get("record_grain") or "").strip()
    if grain == "program":
        errors.append(f"ecosystem.csv:{i} {oid} record_grain=program — program records live in data/programs.csv since v1.3 (V-8 as amended)")
    elif grain not in {"institution", "office"}:
        errors.append(f"ecosystem.csv:{i} {oid} record_grain must be institution/office")
    check_membership("ecosystem.csv", i, r, oid)
    if (r.get("pic_member") or "").strip() == "true":
        eco_member_true.add(oid)
    if grain == "office":
        for col in ("office_name", "tto_url", "public_door_url"):
            if not (r.get(col) or "").strip():
                errors.append(f"ecosystem.csv:{i} {oid} office record without {col}")
        parent = (r.get("parent_institution_org_id") or "").strip()
        if not parent or parent not in all_ids:
            errors.append(f"ecosystem.csv:{i} {oid} office parent_institution_org_id missing/dangling")
        modes = vals(r.get("industry_partnership_modes"))
        if not modes:
            errors.append(f"ecosystem.csv:{i} {oid} office record without industry_partnership_modes")
        for m in modes:
            if m not in OFFICE_MODES:
                errors.append(f"ecosystem.csv:{i} {oid} industry_partnership_modes value {m!r} not in enum")

# V-13 [v1.3]: ecosystem §4.6 institution-grain drift fix
# (design drift_fix_design.md rule V-12, renumbered: the applied sequence
# already ran to V-12 at v1.2, so the v1.3 rules continue it — design V-12 →
# applied V-13, V-13 → V-14, V-14 → V-15, V-15 → V-16.)
# Dated FLAGGED exception list from drift_backfill_packet.csv: these orgs
# claim a polymer program but no program page of their own is in evidence
# yet. They WARN, never block; an org leaves the list only when its value
# lands. Settling fact = the evidence that resolves the entry.
V13_URL_PENDING = {
    "ORG-001211": "AFRL's own page for the Polymer Matrix Composite Materials and Processing Research Team (or its parent Materials and Manufacturing Directorate polymer page) on afrl.af.mil. Current evidence is a GovTribe contract record — not a program page.",
    "ORG-001212": "The museum's own Polymer Palooza program/event page URL. Current evidence is the PIC homepage (a partner listing), not the program's page.",
    "ORG-001213": "Akron Public Schools' own Zipping to STEM program page URL. Current evidence is a Greater Akron Chamber cluster-update article — a partner's page, not the program's.",
    "ORG-001224": "Barberton City Schools' own Polymer Pathway page URL. Current evidence is the funder initiative's page (greaterakronchamber.org/goodjobschallenge) — the initiative's page, not the schools' pathway page.",
    "ORG-001225": "The Polymer Pathway program page (the foundation's own page, or the schools' pathway page adopted as the program's public page). Current evidence is the funder initiative's page only.",
    "ORG-001230": "The chamber's own APEX (Advanced Polymer and Manufacturing Excellence) program page URL. Current evidence is the Good Jobs Challenge initiative page, not the APEX page.",
    "ORG-001247": "The foundation's own Once Upon a Polymer program page URL. Current evidence is a NEO-SMART partners listing.",
    "ORG-001264": "NASA Glenn's own Polymers Branch page URL (nasa.gov/glenn). Current evidence is an NTRS technical-report PDF — a publication, not the branch's page.",
    "ORG-001278": "ODOD's own Ohio Innovation Hubs program page URL (development.ohio.gov). Current evidence is a PIC news post and an ODOD news release — announcements, not the program page.",
    "ORG-001299": "Sinclair's own program page for the AAS in Industrial Engineering Technology, Plastics and Composites Option (sinclair.edu). Current evidence is a campusprogram.com aggregator page — aggregators cannot carry a MUST field.",

    "ORG-001311": "The Tire Society's own conference page URL (Annual Conference on Tire Science and Technology). The record carries no website at all; its only evidence URL is a chamber directory listing.",
}
V13_PENDING_SINCE = "2026-10-29"
for i, r in enumerate(eco, 2):
    oid = r["org_id"].strip()
    if (r.get("record_grain") or "").strip() != "institution":
        continue
    pp = (r.get("polymer_program") or "").strip()
    url = (r.get("polymer_program_url") or "").strip()
    if pp == "true":
        if not url:
            if oid in V13_URL_PENDING:
                warnings.append(f"ecosystem.csv:{i} {oid} polymer_program=true without polymer_program_url — pending since {V13_PENDING_SINCE}; settles with: {V13_URL_PENDING[oid]}")
            else:
                errors.append(f"ecosystem.csv:{i} {oid} polymer_program=true without polymer_program_url")
        else:
            purl = urlparse(url)
            if purl.scheme not in {"http", "https"} or not purl.hostname:
                errors.append(f"ecosystem.csv:{i} {oid} polymer_program_url is not an http(s) URL")
            if oid in V13_URL_PENDING:
                errors.append(f"ecosystem.csv:{i} {oid} carries a polymer_program_url but is still on the V-13 pending list — remove it from V13_URL_PENDING")
    elif pp == "false" and url:
        errors.append(f"ecosystem.csv:{i} {oid} polymer_program_url on a polymer_program=false row (orphan evidence)")
    parent = (r.get("parent_institution_org_id") or "").strip()
    if parent:
        if parent == oid:
            errors.append(f"ecosystem.csv:{i} {oid} is its own parent_institution")
        elif parent not in all_ids:
            errors.append(f"ecosystem.csv:{i} {oid} parent_institution_org_id {parent!r} dangling")

# V-14 [v1.3]: ecosystem institutional identifiers
# (design identifiers_design.md rule V-13, renumbered.) No completeness
# error: a university_college row without identifiers is legal; absence is
# visible in the file, not a validation failure.
# [v1.7.3] U1 amendment (owner ruling 2026-10-31, question U1): a
# university_college sub-unit row carries its parent institution's UNITID
# by reference, so one UNITID may legitimately appear on several rows.
# Uniqueness binds the institution-grain holder: exactly one carrier per
# UNITID whose own parent_institution_org_id does not name another carrier
# of the same UNITID; every other carrier must name that holder as its
# parent_institution_org_id. A repeat in any other shape is a duplicate.
_ipeds_carriers = {}
for _r in eco:
    _ip = (_r.get("ipeds_unitid") or "").strip()
    if _ip:
        _ipeds_carriers.setdefault(_ip, []).append((_r["org_id"] or "").strip())
_ipeds_canonical = {}
for _ip, _oids in _ipeds_carriers.items():
    _idset = set(_oids)
    _by_oid = {(_r["org_id"] or "").strip(): _r for _r in eco}
    _ipeds_canonical[_ip] = [o for o in _oids
                             if ((_by_oid[o].get("parent_institution_org_id") or "").strip() not in _idset)]
seen_ror = {}
for i, r in enumerate(eco, 2):
    oid = r["org_id"].strip()
    sub = (r.get("ecosystem_subtype") or "").strip()
    ip = (r.get("ipeds_unitid") or "").strip()
    rr = (r.get("ror_id") or "").strip()
    if (ip or rr) and sub != "university_college":
        errors.append(f"ecosystem.csv:{i} {oid} carries institutional identifiers but subtype is {sub!r} (identifiers are university_college-scoped)")
    if ip:
        if not re.fullmatch(r"\d{6}", ip):
            errors.append(f"ecosystem.csv:{i} {oid} ipeds_unitid {ip!r} is not a 6-digit IPEDS UnitID")
        _canon = _ipeds_canonical.get(ip, [])
        if len(_canon) != 1:
            errors.append(f"ecosystem.csv:{i} {oid} ipeds_unitid {ip} has {len(_canon)} institution-grain holders — exactly one required (V-14 as amended at v1.7.3, U1)")
        elif oid != _canon[0] and (r.get("parent_institution_org_id") or "").strip() != _canon[0]:
            errors.append(f"ecosystem.csv:{i} {oid} ipeds_unitid {ip} duplicates {_canon[0]} without naming it as parent_institution_org_id (V-14 as amended at v1.7.3, U1)")
    if rr:
        if not re.fullmatch(r"https://ror\.org/[0-9a-z]{9}", rr):
            errors.append(f"ecosystem.csv:{i} {oid} ror_id {rr!r} is not a canonical ROR URI")
        if rr in seen_ror:
            errors.append(f"ecosystem.csv:{i} {oid} ror_id duplicates {seen_ror[rr]}")
        seen_ror[rr] = oid

# V-5: sites new columns
for col in ("processes_other_note", "materials_other_note"):
    if col not in site_fields:
        errors.append(f"sites.csv: missing v1.9.1 column {col}")
# V-5 [v1.19]: derived last-activity columns (SCHEMA §4.5)
for col in ("last_activity_date", "last_activity_source"):
    if col not in site_fields:
        errors.append(f"sites.csv: missing v1.19 column {col}")
LAST_ACTIVITY_SOURCES = {"osha_ita", "osha_inspection", "echo", "fmcsa_mcs150"}  # [v1.19] SCHEMA §4.5
for col in ("street_address", "latitude", "longitude", "geocode_precision"):
    if col not in site_fields:
        errors.append(f"sites.csv: missing v1.1 column {col}")
site_ids = set()
for i, r in enumerate(sites, 2):
    sid = r["site_id"].strip()
    if not re.fullmatch(r"SITE-\d{6}", sid):
        errors.append(f"sites.csv:{i} bad site_id {sid!r}")
    if sid in site_ids:
        errors.append(f"sites.csv:{i} duplicate site_id {sid}")
    site_ids.add(sid)
    if r["org_id"].strip() not in all_ids:
        errors.append(f"sites.csv:{i} {sid} org_id {r['org_id']!r} not found")
    if r["state"].strip() == "OH" and not r["county"].strip():
        # Owner ruling 2026-10-29: a blank county is permitted ONLY when the
        # site is explicitly queued for the parcel layer (notes carry the
        # marker "parcel candidate queue"). Any other blank Ohio county is
        # an error — the exception marks a pending state, never missing data.
        if "parcel candidate queue" in r["notes"]:
            warnings.append(f"sites.csv:{i} {sid} Ohio site without county (parcel candidate queue — permitted, owner ruling 2026-10-29)")
        else:
            errors.append(f"sites.csv:{i} {sid} Ohio site without county")
    if r["verification_tier"].strip() not in {"A", "B", "C", "U"}:
        errors.append(f"sites.csv:{i} {sid} bad verification_tier")
    if not r["sources"].strip():
        errors.append(f"sites.csv:{i} {sid} has no source")
    lat, lon = (r.get("latitude") or "").strip(), (r.get("longitude") or "").strip()
    prec = (r.get("geocode_precision") or "").strip()
    if bool(lat) != bool(lon):
        errors.append(f"sites.csv:{i} {sid} latitude/longitude must be present together")
    if lat:
        try:
            if not -90 <= float(lat) <= 90:
                errors.append(f"sites.csv:{i} {sid} latitude out of range")
        except ValueError:
            errors.append(f"sites.csv:{i} {sid} latitude is not a number")
    if lon:
        try:
            if not -180 <= float(lon) <= 180:
                errors.append(f"sites.csv:{i} {sid} longitude out of range")
        except ValueError:
            errors.append(f"sites.csv:{i} {sid} longitude is not a number")
    if prec and prec not in GEO_PRECISION:
        errors.append(f"sites.csv:{i} {sid} geocode_precision {prec!r} not in enum")
    if (lat or lon) and not prec:
        errors.append(f"sites.csv:{i} {sid} coordinates without geocode_precision")
    # [v1.19] last_activity_*: a derived pair (scripts/derive_last_activity.py)
    # — set together or not at all, ISO date, source in the §4.5 vocabulary.
    # Both empty is the honest default: no dated witness in hand (§4.5).
    lad = (r.get("last_activity_date") or "").strip()
    las = (r.get("last_activity_source") or "").strip()
    if bool(lad) != bool(las):
        errors.append(f"sites.csv:{i} {sid} last_activity_date and last_activity_source must be set together (V-5, v1.19)")
    if lad:
        try:
            datetime.strptime(lad, "%Y-%m-%d")
        except ValueError:
            errors.append(f"sites.csv:{i} {sid} last_activity_date {lad!r} is not an ISO date (V-5, v1.19)")
    if las and las not in LAST_ACTIVITY_SOURCES:
        errors.append(f"sites.csv:{i} {sid} last_activity_source {las!r} not in §4.5 vocabulary (V-5, v1.19)")

# V-45..V-51 [2026-11-01] Enforcement of existing SCHEMA MUSTs that no rule
# checked before. V-55 [2026-11-04] extends the same debt mechanism to
# processes/materials tokens on sites and organizations (programs were
# already hard-checked): 2,885 legacy records grandfathered at adoption.
# These add no vocabulary: each set below is copied from the
# SCHEMA section named in its message. Rows that already violated a rule when
# it was added are listed in scripts/validate_debt_baseline.json and only
# warn (one aggregated line per rule; --debt-details lists them). Any row NOT
# in the baseline errors, so the debt can shrink but never grow. When a
# baselined row is fixed, the validator says so; remove its ID from the file.
SITE_TYPES = {"manufacturing_plant", "hq_only", "hq_and_plant", "rd_center", "lab_testing",
              "warehouse_distribution", "sales_office", "tool_shop", "recycling_facility",
              "training_center", "campus", "virtual_incubator",
              "office_other", "service_repair"}  # SCHEMA §4.5; last two added at v1.7.6 (owner ruling 2026-11-01, R1a/R1c)
EMPLOYEE_BANDS = {"1-9", "10-49", "50-99", "100-249", "250-499", "500-999",
                  "1000-4999", "5000+", "unknown"}                          # SCHEMA §4.4
NAICS_SOURCE_TYPES = {"company_disclosed", "government_filing", "directory_assigned",
                      "researcher_inferred"}                                # AGENTS.md §4, SCHEMA §2.1
NAICS_CONFIDENCE = {"high", "medium", "low"}                                # SCHEMA §2.1
MARKETS = {"automotive_oem", "automotive_aftermarket", "aerospace_defense", "medical_device",
           "pharmaceutical_biotech", "dental", "construction_building_products",
           "infrastructure_civil", "packaging_consumer", "packaging_industrial",
           "packaging_food_beverage", "consumer_goods_housewares", "appliances",
           "electronics_electrical", "industrial_machinery", "agriculture", "marine",
           "rail_transportation", "energy_oil_gas", "energy_renewables_battery",
           "water_wastewater", "lawn_garden_recreation", "toys_sporting_goods",
           "footwear_apparel", "furniture_office", "general_industrial",
           "other_specified_in_notes",
           # [v1.7.6] owner ruling 2026-11-01 (battery R2/R8)
           "automotive_unspecified", "tire_rubber_goods", "plastics_rubber_processors",
           "cosmetics_personal_care", "food_processing_foodservice", "medical_healthcare_general",
           "chemical_mining_metals_processing", "rv_powersports_trailers", "telecom_datacom"}  # SCHEMA §3.3
_BASELINE_PATH = ROOT / "scripts" / "validate_debt_baseline.json"
try:
    DEBT_BASELINE = {k: set(v) for k, v in json.loads(_BASELINE_PATH.read_text())["rules"].items()}
except FileNotFoundError:
    DEBT_BASELINE = {}
DEBT_FOUND = {}   # rule -> {record_id: message}

def debt(rule, rid, msg):
    DEBT_FOUND.setdefault(rule, {})[rid] = msg


def check_process_material_vocab(row, table, rid):
    processes = PROCESSES | RING3_PROCESSES if (row.get("ring_primary") or "").strip() == "3" else PROCESSES
    bad = [v for v in vals(row.get("processes")) if v not in processes]
    bad.extend(v for v in vals(row.get("materials")) if v not in MATERIALS)
    if bad:
        debt("V-55", rid, f"{table} {rid} processes/materials values {bad} not in SCHEMA §3.1/§3.2 vocabulary for its primary ring")

for r in sites:
    sid = r["site_id"].strip()
    st = (r.get("site_type") or "").strip()
    if st not in SITE_TYPES:
        debt("V-45", sid, f"sites {sid} site_type {st!r} not in SCHEMA §4.5 enum")
    if (r.get("ring_primary") or "").strip() not in {"1", "2", "3", "4", "5"}:
        debt("V-46", sid, f"sites {sid} ring_primary blank or not 1-5 (SCHEMA §4.5 MUST)")
    if (r.get("naics_primary") or "").strip():
        stype = (r.get("naics_primary_source_type") or "").strip()
        conf = (r.get("naics_confidence") or "").strip()
        if stype not in NAICS_SOURCE_TYPES or conf not in NAICS_CONFIDENCE:
            debt("V-47", sid, f"sites {sid} NAICS provenance source_type={stype!r} confidence={conf!r} (AGENTS.md §4: one of {sorted(NAICS_SOURCE_TYPES)}; confidence high|medium|low)")
    bad_mk = [m for m in vals(r.get("markets_served")) if m not in MARKETS]
    if bad_mk:
        debt("V-49", sid, f"sites {sid} markets_served values {bad_mk} not in SCHEMA §3.3 vocabulary")
    check_process_material_vocab(r, "sites", sid)
    band = (r.get("employee_band_site") or "").strip()
    if band and band not in EMPLOYEE_BANDS:
        debt("V-48", sid, f"sites {sid} employee_band_site {band!r} not in SCHEMA §4.4 bands")
for r in orgs:
    oid = r["org_id"].strip()
    if (r.get("naics_primary") or "").strip():
        conf = (r.get("naics_confidence") or "").strip()
        stype = (r.get("naics_primary_source_type") or "").strip()
        if stype not in NAICS_SOURCE_TYPES or conf not in NAICS_CONFIDENCE:
            debt("V-47", oid, f"organizations {oid} NAICS provenance source_type={stype!r} confidence={conf!r} (AGENTS.md §4)")
    bad_mk = [m for m in vals(r.get("markets_served")) if m not in MARKETS]
    if bad_mk:
        debt("V-49", oid, f"organizations {oid} markets_served values {bad_mk} not in SCHEMA §3.3 vocabulary")
    check_process_material_vocab(r, "organizations", oid)
    band = (r.get("employee_band_ohio") or "").strip()
    if band and band not in EMPLOYEE_BANDS:
        debt("V-48", oid, f"organizations {oid} employee_band_ohio {band!r} not in SCHEMA §4.4 bands")

# V-50 [v1.7.6, owner ruling 2026-11-01 P1]: the PIC CRM is never a cited source and never
# named in any public row. Widened 2026-11-02 (the P1 apply step's "widen V-50 to every
# text column"): every column of every data/*.csv is checked. The row id is the file's
# first column (registry_links: the org_id).
CRM_RE = re.compile(r"\bCRM\b")
for _p in sorted(DATA.glob("*.csv")):
    with open(_p, newline="", encoding="utf-8") as _fh:
        _rd = csv.reader(_fh)
        _hdr = next(_rd, [])
        for _row in _rd:
            hit = [c for c, v in zip(_hdr, _row) if CRM_RE.search(v)]
            if hit:
                rid = (_row[0].strip() if _row else "") or f"{_p.name}:{_rd.line_num}"
                debt("V-50", rid, f"{rid} names the PIC CRM in {_p.name} {hit} — the CRM is never a cited source in a public row (AGENTS.md §5.1/§6, owner ruling 2026-11-01)")
# V-51 [v1.7.6, owner ruling 2026-11-01 P2]: no email-like string in a people profile URL.
for r in people:
    if "@" in (r.get("public_profile_url") or ""):
        debt("V-51", r["person_id"].strip(), f"{r['person_id'].strip()} public_profile_url contains an email-like string (AGENTS.md §6)")
# V-62 [v1.13.4, widened v1.15 by owner rulings 2026-11-18b item 3]: no personal-account identifier URL in a people row
# (`?u=<network id>`, `?unid=<id>`, `/~<account>` or researchdirectory.uc.edu/p/<shortname>), in public_profile_url, lab_url or sources. Errors on any row, no baseline;
# evidence_people is out of scope (its old rows are append-only, SCHEMA 4.13). Each URL token is parsed with urlsplit,
# not matched by regex (scripts/people_url.py): query parameter `u`, path segment `~`+alnum, fragment ignored.
from people_url import has_account_identifier
for r in people:
    for col in ("public_profile_url", "lab_url", "sources"):
        if has_account_identifier(r.get(col) or ""):
            errors.append(f"{r['person_id'].strip()} {col} carries a personal-account identifier URL (?u=, ?unid=, /~ or researchdirectory.uc.edu/p/; V-62, owner rulings 2026-11-18 and 2026-11-18b)")
# V-60 [2026-11-09]: an evidence row never cites a licensed publication (AGENTS.md §5: leads only). Rows that did
# before the rule are grandfathered; each is answered by a later public-source row (append-only, SCHEMA §4.13).
LICENSED_SOURCE = re.compile(r"plasticsnews\.com|rubbernews\.com|dnb\.com|zoominfo\.com|data-axle\.com|dataaxle\.com", re.I)
for r in evidence:
    if LICENSED_SOURCE.search(r.get("source_ref") or ""):
        debt("V-60", r["evidence_id"], f"{r['evidence_id']} cites a licensed publication ({r['source_ref'][:60]}); AGENTS.md §5 allows it as a lead only")

# V-65 [v1.17, owner ruling 2026-11-20] No naked tier-A/B (SCHEMA §4.13 floor rule): a live
# tier-A record must carry at least one supporting (non-contradicts) evidence row at
# supports_A, a tier-B record at supports_B or stronger, on any claim. V-25 restates the
# must-have claims of records that have rows; V-65 is the floor beneath it — a record whose
# rows all sit below its own strength, or which has no rows at all, is naked. Tombstones are
# out of scope (organizations/ecosystem status=merged, programs status=tombstoned; sites and
# people carry no tombstone status and are wholly in scope). The 2,747 records naked at
# adoption (organizations 1,214; sites 1,324; ecosystem 78; programs 9; people 122) are
# grandfathered in scripts/validate_debt_baseline.json — shrink-only, per the file's doctrine.
_EFF_RANK_V65 = {"supports_U": 0, "supports_C": 1, "supports_B": 2, "supports_A": 3}
_best_support = {}
for r in evidence:
    _v = _EFF_RANK_V65.get(r["tier_effect"], -1)
    if r["tier_effect"] != "contradicts" and _v >= 0:
        _k = (r["record_table"], r["record_id"])
        if _v > _best_support.get(_k, -1):
            _best_support[_k] = _v
def _naked_check(table, rows, idc, stc, excl):
    for r in rows:
        tier = (r.get("verification_tier") or "").strip()
        if tier not in ("A", "B") or (r.get(stc) or "").strip() in excl:
            continue
        rid = (r[idc] or "").strip()
        if _best_support.get((table, rid), -1) < (3 if tier == "A" else 2):
            debt("V-65", rid, f"{table} {rid} is tier {tier} with no supporting evidence row at its own strength (SCHEMA §4.13 floor rule, v1.17)")
_naked_check("organizations", orgs, "org_id", "status", {"merged"})
_naked_check("sites", sites, "site_id", "operating_status", set())
_naked_check("ecosystem", eco, "org_id", "status", {"merged"})
_naked_check("programs", programs, "program_id", "status", {"tombstoned"})
_naked_check("people", people, "person_id", "status", set())

# V-66 [v1.17, owner ruling 2026-11-20] Archive at capture (SCHEMA §4.22): an evidence row
# allocated above EVD-400501 (the tree-wide maximum when v1.17 was adopted) whose source_ref
# is an http(s) URL must carry its archive_links row in the same state of the tree — the
# capture is minted with the row, not chased later. Named-source citations (a registry
# record, a filing) have no page to capture and are exempt. No baseline: no row above the
# threshold exists at adoption, so any violation is new and errors.
_ARCHIVED_IDS = {r["evidence_id"] for r in archive_links}
for r in evidence:
    eid = r["evidence_id"]
    if (eid.startswith("FCT-") or re.fullmatch(r"EVD-\d{6}", eid) and int(eid[4:]) > 400501) \
            and re.match(r"https?://", (r["source_ref"] or "").strip()) and eid not in _ARCHIVED_IDS:
        debt("V-66", eid, f"{eid} cites a URL with no archive_links row — archive at capture (SCHEMA §4.22, v1.17)")

# V-67 [v1.17, owner ruling 2026-11-20] No staging pointer in a published citation field
# (SCHEMA §4.12.2): the citation a stranger follows is the source's own URL or its §4.22-form
# archive ref, never a path into the staging area. Checked on the dedicated citation columns
# (event_participation.evidence_source_url; source_ref on evidence, code_assignments,
# relationships, site_capabilities, equipment, people_engagement). The pointer shape is a
# value-initial or delimiter-led `staging` path segment, so third-party URLs that merely
# contain the word (a DepStaging API path, a staging subdomain) do not trip it. 185 legacy
# rows are grandfathered in the baseline — shrink-only; the participation repairs are a
# separate data pass. (An evidence source_ref keeps its §4.13 grep-rule exception for the
# one named-raw-extract case, whose admitted form is a raw/ path, not a staging pointer.)
STAGING_PTR = re.compile(r"(?:^|[\s;,(])staging[/\s]")
for r in participation:
    if STAGING_PTR.search(r.get("evidence_source_url") or ""):
        debt("V-67", r["participation_id"], f"event_participation {r['participation_id']} evidence_source_url is a staging pointer — cite the organizer URL or its archive ref (SCHEMA §4.12.2, v1.17)")
for _rows, _idc, _tbl in ((code_assignments, "assignment_id", "code_assignments"),
                          (relationships, "relationship_id", "relationships"),
                          (capabilities, "capability_id", "site_capabilities"),
                          (equipment, "equipment_id", "equipment"),
                          (engagement, "engagement_id", "people_engagement"),
                          (evidence, "evidence_id", "evidence")):
    for r in _rows:
        if STAGING_PTR.search(r.get("source_ref") or ""):
            debt("V-67", r[_idc], f"{_tbl} {r[_idc]} source_ref is a staging pointer — cite the source itself, not the staging path (SCHEMA §4.12.2, v1.17)")

# V-68 [v1.17.1, owner ruling 2026-11-20 "Close the zero-row leak"]: the §4.13 presence floor for tier C/U. V-65 covers
# live tier-A/B records; new records are created at tier U or C (AGENTS.md §3 step 6), so V-68 is the rule that stops a
# create with no evidence row. Every tier-C/U record carries at least one data/evidence_*.csv row (archive_links and
# registry_links do not count). Records with none at adoption are baselined. Keys are
# "<record_table>:<record_id>:<identity fingerprint>": the table because ecosystem rows share the ORG- id space with
# organizations; the fingerprint (first 8 hex of sha1 over the record's identity fields, each lowercased to letters and
# digits) so a baselined id renamed, moved or repurposed for a different entity without a witness drops out of the
# baseline and errors (the lane-brief contract: a changed record carries rows too). Identity fields follow AGENTS.md §3's
# dedupe tests: name + place, or name + operator/institution.
import hashlib
V68_TABLES = (("organizations", orgs, "org_id", ("legal_name", "hq_city", "hq_state")),
              ("sites", sites, "site_id", ("org_id", "site_name", "street_address", "city", "state")),
              ("ecosystem", eco, "org_id", ("legal_name", "city", "state")),
              ("programs", programs, "program_id", ("institution_org_id", "program_name")),
              ("people", people, "person_id", ("full_name", "institution_org_id")))
def v68_key(table, rid, values):
    ident = "|".join(re.sub(r"[^a-z0-9]+", "", (v or "").lower()) for v in values)
    return f"{table}:{rid}:{hashlib.sha1(ident.encode()).hexdigest()[:8]}"
_with_rows = {(r["record_table"].strip(), r["record_id"].strip()) for r in evidence
              if r["claim_type"] != "offers_line_from"}
for _table, _rows, _idcol, _identcols in V68_TABLES:
    for r in _rows:
        rid, tier = r[_idcol].strip(), (r.get("verification_tier") or "").strip()
        # "not A/B", not "in C/U": a blank or invalid tier (ecosystem has no tier-enum check) must not escape both floors
        if tier not in ("A", "B") and (_table, rid) not in _with_rows:
            debt("V-68", v68_key(_table, rid, [r.get(c) for c in _identcols]),
                 f"{_table} {rid} is tier {tier or '(blank)'} with no evidence row in data/evidence_*.csv (SCHEMA §4.13 presence floor, V-68)")

DEBT_DETAILS = "--debt-details" in sys.argv
for rule in sorted(set(DEBT_FOUND) | set(DEBT_BASELINE)):
    found = DEBT_FOUND.get(rule, {})
    base = DEBT_BASELINE.get(rule, set())
    old = {k: v for k, v in found.items() if k in base}
    for rid, msg in sorted(found.items()):
        if rid not in base:
            errors.append(f"{msg} — new violation ({rule}; not in scripts/validate_debt_baseline.json)")
    if old:
        warnings.append(f"{rule}: {len(old)} baselined rows still violate (grandfathered debt; run with --debt-details to list)")
        if DEBT_DETAILS:
            for rid, msg in sorted(old.items()):
                warnings.append(f"  {rule} debt: {msg}")
    fixed = sorted(base - set(found))
    if fixed:
        warnings.append(f"{rule}: {len(fixed)} baselined rows now pass — remove from scripts/validate_debt_baseline.json: {', '.join(fixed[:10])}{' …' if len(fixed) > 10 else ''}")

# V-6: registry links
# [v1.7.7, owner ruling 2026-11-01 R10] registry_links may carry an optional
# site_id column for facility-grain IDs (FRS, TRI_TRIFID, FDA_FEI; RCRA_EPA_ID
# and NPDES_PERMIT_ID added at v1.19). When the
# column is present and a row fills it, the site must exist and belong to the
# row's org_id. Several IDs per site are allowed.
_SITE_ORG_V6 = {s["site_id"].strip(): s["org_id"].strip() for s in sites}
FACILITY_GRAIN = {"FRS", "TRI_TRIFID", "FDA_FEI", "RCRA_EPA_ID", "NPDES_PERMIT_ID"}  # last two at v1.19
seen_links = set()
for i, r in enumerate(links, 2):
    _sid = (r.get("site_id") or "").strip()
    if _sid:
        if _sid not in _SITE_ORG_V6:
            errors.append(f"registry_links.csv:{i} site_id {_sid!r} not found (V-6, R10)")
        elif _SITE_ORG_V6[_sid] != (r.get("org_id") or "").strip():
            errors.append(f"registry_links.csv:{i} site_id {_sid} belongs to {_SITE_ORG_V6[_sid]}, not {(r.get('org_id') or '').strip()} (V-6, R10)")
        if (r.get("registry") or "").strip() not in FACILITY_GRAIN:
            errors.append(f"registry_links.csv:{i} site_id set on a non-facility registry {(r.get('registry') or '').strip()!r} (V-6, R10)")
    oid = (r.get("org_id") or "").strip()
    reg = (r.get("registry") or "").strip()
    rid = (r.get("registry_id") or "").strip()
    if oid not in all_ids:
        errors.append(f"registry_links.csv:{i} dangling org_id {oid!r}")
    if reg not in REGISTRIES:
        errors.append(f"registry_links.csv:{i} registry {reg!r} not in §4.8 enum")
    if not rid:
        errors.append(f"registry_links.csv:{i} empty registry_id")
    if reg == "LEI" and not re.fullmatch(r"[A-Z0-9]{18}[0-9]{2}", rid):
        errors.append(f"registry_links.csv:{i} LEI {rid!r} fails ISO 17442 shape")
    if reg in {"SEC_CIK", "SEC_CIK_PARENT_FILER"} and not re.fullmatch(r"\d{10}", rid):
        errors.append(f"registry_links.csv:{i} CIK {rid!r} is not zero-padded 10 digits")
    if reg == "EIN" and not re.fullmatch(r"\d{2}-?\d{7}", rid):
        errors.append(f"registry_links.csv:{i} EIN {rid!r} is not 9 digits (NN-NNNNNNN)")
    if reg == "IPEDS_UNITID" and not re.fullmatch(r"\d{6}", rid):
        errors.append(f"registry_links.csv:{i} IPEDS_UNITID {rid!r} is not a 6-digit UNITID")
    if reg == "USDOT" and not re.fullmatch(r"\d{1,8}", rid):
        errors.append(f"registry_links.csv:{i} USDOT {rid!r} is not a numeric USDOT number (V-6, v1.19)")
    if reg == "RCRA_EPA_ID" and not re.fullmatch(r"[A-Z0-9]{12}", rid):
        errors.append(f"registry_links.csv:{i} RCRA_EPA_ID {rid!r} is not a 12-character EPA handler ID (V-6, v1.19)")
    if reg == "NPDES_PERMIT_ID" and not re.fullmatch(r"[A-Z0-9]{7,12}", rid):
        errors.append(f"registry_links.csv:{i} NPDES_PERMIT_ID {rid!r} is not a 7-12 character permit ID (V-6, v1.19)")
    if reg == "WIKIDATA" and not re.fullmatch(r"Q\d+", rid):
        errors.append(f"registry_links.csv:{i} Wikidata id {rid!r} is not a QID")
    if not (r.get("match_basis") or "").strip():
        errors.append(f"registry_links.csv:{i} link without match_basis")
    try:
        datetime.strptime((r.get("as_of") or "").strip(), "%Y-%m-%d")
    except ValueError:
        errors.append(f"registry_links.csv:{i} as_of is not a date")
    key = (oid, reg, rid, _sid)
    if key in seen_links:
        errors.append(f"registry_links.csv:{i} duplicate link triple {key}")
    seen_links.add(key)


# [v1.18, owner ruling 2026-11-21] One EIN identifies one legal entity: the
# same EIN value (EIN, or the grandfathered EIN_NONPROFIT) on two different
# orgs is a dedupe alarm, never a second link row (SCHEMA section 4.8).
_ein_owner = {}
for i, r in enumerate(links, 2):
    if (r.get("registry") or "").strip() in {"EIN", "EIN_NONPROFIT"}:
        _v = (r.get("registry_id") or "").strip()
        _o = (r.get("org_id") or "").strip()
        if _v in _ein_owner and _ein_owner[_v] != _o:
            errors.append(f"registry_links.csv:{i} EIN {_v} also linked to {_ein_owner[_v]} (V-6, v1.18 dedupe alarm)")
        else:
            _ein_owner[_v] = _o

# V-7: members + flag cross-check
member_ids, member_org_links, member_eco_links = set(), set(), set()
for i, r in enumerate(members, 2):
    mid = (r.get("member_row_id") or "").strip()
    if not re.fullmatch(r"MBR-\d{6}", mid):
        errors.append(f"members.csv:{i} bad member_row_id {mid!r}")
    if mid in member_ids:
        errors.append(f"members.csv:{i} duplicate member_row_id {mid}")
    member_ids.add(mid)
    cls = (r.get("record_class") or "").strip()
    oid = (r.get("org_id") or "").strip()
    if cls not in {"organization", "ecosystem", "member_only"}:
        errors.append(f"members.csv:{i} {mid} record_class {cls!r} not in enum")
    if cls == "organization":
        if oid not in org_ids:
            errors.append(f"members.csv:{i} {mid} organization FK {oid!r} not in organizations.csv")
        member_org_links.add(oid)
    if cls == "ecosystem":
        if oid not in eco_ids:
            errors.append(f"members.csv:{i} {mid} ecosystem FK {oid!r} not in ecosystem.csv")
        member_eco_links.add(oid)
    if cls == "member_only" and oid:
        errors.append(f"members.csv:{i} {mid} member_only row carries org_id {oid!r}")
    url = (r.get("membership_source_url") or "").strip()
    if not url:
        errors.append(f"members.csv:{i} {mid} without membership_source_url")
    elif urlparse(url).hostname != PIC_HOST:
        errors.append(f"members.csv:{i} {mid} membership_source_url is not the public PIC website list (AGENTS.md §5.1)")
    since = (r.get("member_since") or "").strip()
    if since and not re.fullmatch(r"\d{4}", since):
        errors.append(f"members.csv:{i} {mid} member_since is not a 4-digit year")
if member_org_links != org_member_true:
    errors.append(f"members.csv/organizations.csv pic_member drift: table links {sorted(member_org_links - org_member_true)} unflagged; flags {sorted(org_member_true - member_org_links)} unlinked")
if member_eco_links != eco_member_true:
    errors.append(f"members.csv/ecosystem.csv pic_member drift: table links {sorted(member_eco_links - eco_member_true)} unflagged; flags {sorted(eco_member_true - member_eco_links)} unlinked")

# V-15 [v1.3]: programs.csv
# (design programs_table_design.md rule V-14, renumbered.)
PROGRAM_FIELDS = ["program_id", "institution_org_id", "program_name", "program_type",
    "credential_types", "level", "cip_code", "cip_source_type", "unit_department",
    "description_1line", "url", "public_door_url", "first_year_awarded",
    "last_year_awarded", "latest_completions", "completions_year",
    "specialty_processes", "specialty_materials", "research_areas",
    "engagement_modes", "apprenticeship_registered", "employer_custom_training",
    "admissions_status", "facilities_note", "scale_band", "geography_served",
    "city", "state", "county", "status", "sources", "verification_tier",
    "last_verified", "pic_relevance", "created_by", "notes"]
if prog_fields != PROGRAM_FIELDS:
    errors.append(f"programs.csv: header must be exactly the §4.11 field set, got {prog_fields}")
program_ids = set()
programs_by_inst = {}
for i, r in enumerate(programs, 2):
    pid = (r.get("program_id") or "").strip()
    if not re.fullmatch(r"PROG-\d{6}", pid):
        errors.append(f"programs.csv:{i} bad program_id {pid!r}")
    if pid in program_ids:
        errors.append(f"programs.csv:{i} duplicate program_id {pid}")
    program_ids.add(pid)
    inst = (r.get("institution_org_id") or "").strip()
    if inst not in all_ids:
        errors.append(f"programs.csv:{i} {pid} institution_org_id {inst!r} dangling")
    programs_by_inst.setdefault(inst, []).append(r)
    ptype = (r.get("program_type") or "").strip()
    if ptype not in PROGRAM_TYPES:
        errors.append(f"programs.csv:{i} {pid} program_type {ptype!r} not in §4.11 enum")
    creds = vals(r.get("credential_types"))
    if ptype in {"degree", "certificate", "apprenticeship"} and not creds:
        errors.append(f"programs.csv:{i} {pid} credential_types required for program_type {ptype}")
    for c in creds:
        if c not in CREDENTIALS:
            errors.append(f"programs.csv:{i} {pid} credential_types value {c!r} not in enum")
    lev = vals(r.get("level"))
    for lv in lev:
        if lv not in LEVELS:
            errors.append(f"programs.csv:{i} {pid} level value {lv!r} not in §4.11 enum")
    derived = {LEVEL_MAP[c] for c in creds if LEVEL_MAP.get(c)} or {"none"}
    if set(lev) != derived:
        errors.append(f"programs.csv:{i} {pid} level {sorted(set(lev))} != derivation {sorted(derived)} from credential_types")
    cip = (r.get("cip_code") or "").strip()
    cst = (r.get("cip_source_type") or "").strip()
    if cip:
        if not re.fullmatch(r"\d{2}\.\d{4}", cip):
            errors.append(f"programs.csv:{i} {pid} cip_code {cip!r} is not NN.NNNN")
        if cst not in CIP_SOURCE_TYPES:
            errors.append(f"programs.csv:{i} {pid} cip_code without a valid cip_source_type")
    elif cst:
        errors.append(f"programs.csv:{i} {pid} cip_source_type without cip_code")
    comp = {c: (r.get(c) or "").strip() for c in
            ("first_year_awarded", "last_year_awarded", "latest_completions", "completions_year")}
    if any(comp.values()) and ptype != "degree":
        errors.append(f"programs.csv:{i} {pid} completions fields on a non-degree program")
    for c in ("first_year_awarded", "last_year_awarded", "completions_year"):
        if comp[c] and not re.fullmatch(r"\d{4}", comp[c]):
            errors.append(f"programs.csv:{i} {pid} {c} is not a 4-digit year")
    if comp["latest_completions"]:
        try:
            if int(comp["latest_completions"]) < 0:
                errors.append(f"programs.csv:{i} {pid} latest_completions is negative")
        except ValueError:
            errors.append(f"programs.csv:{i} {pid} latest_completions is not an integer")
        if not comp["completions_year"]:
            errors.append(f"programs.csv:{i} {pid} latest_completions without completions_year")
    for col in ("url", "public_door_url"):
        if not (r.get(col) or "").strip():
            errors.append(f"programs.csv:{i} {pid} without {col}")
    modes = vals(r.get("engagement_modes"))
    if not modes:
        errors.append(f"programs.csv:{i} {pid} without engagement_modes")
    for m in modes:
        if m not in ENGAGEMENT:
            errors.append(f"programs.csv:{i} {pid} engagement_modes value {m!r} not in enum")
    for a in vals(r.get("specialty_processes")):
        if a not in PROCESSES:
            errors.append(f"programs.csv:{i} {pid} specialty_processes value {a!r} not in §3.1 vocabulary")
    for a in vals(r.get("specialty_materials")):
        if a not in MATERIALS:
            errors.append(f"programs.csv:{i} {pid} specialty_materials value {a!r} not in §3.2 vocabulary")
    for a in vals(r.get("research_areas")):
        if a not in RESEARCH_VOCAB:
            errors.append(f"programs.csv:{i} {pid} research_areas value {a!r} not in §3.1/§3.2/§3.5 vocabulary")
    adm = (r.get("admissions_status") or "").strip()
    if adm and adm not in {"admitting", "not_admitting", "unknown"}:
        errors.append(f"programs.csv:{i} {pid} admissions_status {adm!r} not in enum")
    if not (r.get("sources") or "").strip():
        errors.append(f"programs.csv:{i} {pid} has no source")
    if (r.get("verification_tier") or "").strip() not in {"A", "B", "C", "U"}:
        errors.append(f"programs.csv:{i} {pid} bad verification_tier")
    if (r.get("verification_tier") or "").strip() in {"A", "B"} and not (r.get("last_verified") or "").strip():
        errors.append(f"programs.csv:{i} {pid} tier A/B without last_verified")

# V-16 [v1.3]: program rollup + cross-file consistency
# (design programs_table_design.md rule V-15, renumbered; scoped to
# institution-grain rows — the §4.11 rollup binds institutions. Office-grain
# anchors carry no rollup fields; a program row keyed to an office record
# (e.g. ORG-002121) is checked by V-15's FK rule only.)
TYPE_PREC = {"degree": 0, "center": 1, "certificate": 2, "apprenticeship": 3,
             "training": 4, "lab_facility": 5, "course": 6}
for i, r in enumerate(eco, 2):
    oid = r["org_id"].strip()
    if (r.get("record_grain") or "").strip() != "institution":
        continue
    P = [p for p in programs_by_inst.get(oid, [])
         if (p.get("status") or "").strip() != "tombstoned"]
    pp = (r.get("polymer_program") or "").strip()
    if P:
        srt = sorted(P, key=lambda p: (TYPE_PREC[(p.get("program_type") or "").strip()],
                                       (p.get("program_name") or "").strip().lower()))
        expect_name = "; ".join((p.get("program_name") or "").strip() for p in srt)
        expect_url = (srt[0].get("url") or "").strip()
        if (r.get("polymer_program_name") or "").strip() != expect_name:
            errors.append(f"ecosystem.csv:{i} {oid} polymer_program_name drifts from the §4.11 rollup of its program rows")
        if (r.get("polymer_program_url") or "").strip() != expect_url:
            errors.append(f"ecosystem.csv:{i} {oid} polymer_program_url drifts from the §4.11 rollup of its program rows")
        if pp == "false":
            errors.append(f"ecosystem.csv:{i} {oid} polymer_program=false alongside program rows (contradiction)")
    elif pp == "true":
        warnings.append(f"ecosystem.csv:{i} {oid} claims a polymer program with no program rows — un-decomposed claim (V-16)")

# V-11: people
def _iso_ok(d):
    try:
        datetime.strptime(d, "%Y-%m-%d")
        return True
    except ValueError:
        return False
PEOPLE_FIELDS = ["person_id", "full_name", "institution_org_id", "program_org_id", "role",
                 "role_as_published", "research_specialties", "public_profile_url", "lab_url", "sources",
                 "verification_tier", "last_verified", "status", "status_date"]
if people_fields != PEOPLE_FIELDS:
    errors.append(f"people.csv: header must be exactly the §4.9 field set, got {people_fields}")
for col in people_fields:
    if re.search(r"email|phone|tel|address|contact", col, re.I):
        errors.append(f"people.csv: contact-shaped column {col!r} is barred in the people class (§4.9)")
person_ids = set()
for i, r in enumerate(people, 2):
    pid = (r.get("person_id") or "").strip()
    if not re.fullmatch(r"PERSON-\d{6}", pid):
        errors.append(f"people.csv:{i} bad person_id {pid!r}")
    if pid in person_ids:
        errors.append(f"people.csv:{i} duplicate person_id {pid}")
    person_ids.add(pid)
    if (r.get("institution_org_id") or "").strip() not in all_ids:
        errors.append(f"people.csv:{i} {pid} institution_org_id dangling")
    prog = (r.get("program_org_id") or "").strip()
    if prog and prog not in program_ids:
        errors.append(f"people.csv:{i} {pid} program_org_id does not resolve to a programs.csv record (V-11 as amended at v1.3)")
    if (r.get("role") or "").strip() not in ROLES:
        errors.append(f"people.csv:{i} {pid} role not in §4.9 enum")
    if not (r.get("role_as_published") or "").strip():
        errors.append(f"people.csv:{i} {pid} without role_as_published")
    src = (r.get("sources") or "").strip()
    if not src:
        errors.append(f"people.csv:{i} {pid} has no source")
    if re.search(r"crm|frappe", src, re.I):
        errors.append(f"people.csv:{i} {pid} source references the CRM — CRM is not an admissible source for people records (AGENTS.md §6)")
    if (r.get("verification_tier") or "").strip() not in {"A", "B", "C", "U"}:
        errors.append(f"people.csv:{i} {pid} bad verification_tier")
    if (r.get("verification_tier") or "").strip() in {"A", "B"} and not (r.get("last_verified") or "").strip():
        errors.append(f"people.csv:{i} {pid} tier A/B without last_verified")
    # V-64 [v1.15, owner ruling 2026-11-18b item 6]: status is blank (not recorded) or active|deceased with an ISO status_date;
    # status_date is the date the source states (a death date for `deceased`); deceased also needs an evidence_people liveness row for the
    # person (tier_effect supports_*, claim_detail starting status=deceased), observed on or after status_date (the source is read after the event). Blank never means active.
    st, sd = (r.get("status") or "").strip(), (r.get("status_date") or "").strip()
    if st or sd:
        if st not in {"active", "deceased"}:
            errors.append(f"people.csv:{i} {pid} status {st!r} not active|deceased (V-64)")
        elif not re.fullmatch(r"\d{4}-\d{2}-\d{2}", sd) or not _iso_ok(sd):
            errors.append(f"people.csv:{i} {pid} status {st} without a valid ISO status_date (V-64)")
        elif st == "deceased" and not any(e["record_id"].strip() == pid and e.get("record_table") == "people" and e.get("claim_type") == "liveness"
                                          and e.get("tier_effect") in ("supports_A", "supports_B", "supports_C", "supports_U")
                                          and re.match(r"\s*status=deceased\b", e.get("claim_detail") or "") and (e.get("observed_date") or "").strip() >= sd for e in evidence):
            errors.append(f"people.csv:{i} {pid} {st} with no evidence_people affirmative (supports_*) liveness row whose claim_detail starts status=deceased, observed on or after status_date {sd} (V-64)")


# V-17..V-21 [v1.5]: events layer (SCHEMA §4.12)
EVENT_FIELDS = ["event_id", "name", "trade_names", "organizer_name", "organizer_org_id",
                "event_format", "cadence", "cadence_note", "typical_timing", "home_city",
                "home_state", "home_region", "geography_note", "subject_scope",
                "subject_note", "event_url", "status", "status_date", "status_source",
                "sources", "verification_tier", "last_verified", "pic_relevance",
                "created_by", "notes", "pic_events_slug"]
PART_FIELDS = ["participation_id", "event_id", "org_id", "edition_year", "edition_name",
               "role", "role_detail", "edition_dates", "edition_city", "edition_state",
               "evidence_source_name", "evidence_source_url", "evidence_date", "sources",
               "verification_tier", "last_verified", "created_by", "notes"]
SUBJECT_VOCAB = {"plastics_general", "rubber_elastomers", "compounding_formulation",
                 "recycling_circularity", "composites", "tooling_molds",
                 "plastics_processing_technology", "polyurethanes", "silicones",
                 "foams", "adhesives_sealants", "cluster_convening", "coatings_finishing"}
EVENT_FORMATS = {"expo", "conference", "technical_conference", "summit", "meeting_series"}
CADENCES = {"annual", "biennial", "triennial", "irregular"}
HOME_REGIONS = {"ne_ohio", "ohio", "national_us", "international"}
PART_ROLES = {"exhibitor", "sponsor", "speaker", "organizer", "host", "attendee"}  # renamed 2026-11-01: was ROLES, shadowing the people ROLES above
EVENT_STATUSES = {"active", "active_idled_partial", "idled", "closed", "acquired",
                  "merged", "relocated_in_scope", "relocated_out_of_scope",
                  "pre_revenue", "unknown"}
USPS = {"AL", "AK", "AZ", "AR", "CA", "CO", "CT", "DE", "FL", "GA", "HI", "ID", "IL",
        "IN", "IA", "KS", "KY", "LA", "ME", "MD", "MA", "MI", "MN", "MS", "MO", "MT",
        "NE", "NV", "NH", "NJ", "NM", "NY", "NC", "ND", "OH", "OK", "OR", "PA", "RI",
        "SC", "SD", "TN", "TX", "UT", "VT", "VA", "WA", "WV", "WI", "WY", "DC"}
EMAIL_RE = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
PHONE_RE = re.compile(r"(\(\d{3}\)\s*|\b\d{3}[-.])\d{3}[-.]\d{4}\b")
if events or participation:
    if event_fields != EVENT_FIELDS:
        errors.append("events.csv: header does not match the v1.12 field set (V-17)")
    if part_fields != PART_FIELDS:
        errors.append("event_participation.csv: header does not match the v1.5 field set (V-17)")
ALL_ORG_IDS = {r["org_id"] for r in orgs} | {r["org_id"] for r in eco}
# V-63 [v1.14]: the IPEDS completions layer (SCHEMA §4.23) is generated from data/ipeds/raw_ipeds_national.json by
# scripts/ipeds_build.py; every table must equal a fresh derivation (field sets, keys and foreign keys follow from it).
import ipeds_build
if (DATA / "ipeds" / "raw_ipeds_national.json").exists():
    try:
        for f in ipeds_build.mismatches(DATA):
            errors.append(f"{f}: missing or differs from a fresh derivation of ipeds/raw_ipeds_national.json; the table is "
                          f"generated, never hand-edited: rerun scripts/ipeds_build.py (V-63)")
    except (SystemExit, Exception) as e:  # the derivation's own refusals, or a malformed raw file
        errors.append(f"ipeds/raw_ipeds_national.json: {type(e).__name__}: {e} (V-63)")
else:
    errors.append("ipeds/raw_ipeds_national.json is missing; the §4.23 tables cannot be derived (V-63)")

# V-69 [v1.20.1]: the per-value basis table (SCHEMA §4.24) is generated by scripts/value_basis.py from the evidence rows,
# the BINDING_PROOF.csv lines and the checked reader packets (tasks/*/VALUE_VERDICTS.csv); it must equal a fresh
# generation. Every published process or market value on an organization or site row has exactly one row (a value no
# bound row names is `not_yet_checked` with an empty evidence_id). Each defect is named: a value with no basis row, a row
# for a value the record does not hold, a duplicate key, a hand-edited basis, a stale or unreplayable `stated`. A STATED
# verdict quote replays only where the page store is present (value_basis.py --check --pages DIR): the count not replayed
# here is reported as NOT_INSPECTED, never passed silently.
import value_basis
_vb_problems, _vb_info = value_basis.check(DATA, ROOT / "tasks")
errors.extend(f"{p} (V-69)" for p in _vb_problems)
if _vb_info["stated_not_replayed"] or _vb_info["page_urls_not_checked"]:
    warnings.append(f"V-69 NOT_INSPECTED: {_vb_info['stated_not_replayed']} stated quotes not replayed and "
                    f"{_vb_info['page_urls_not_checked']} page URLs not checked against the corpus manifest: no page store in CI; "
                    f"the lane check and reviewer replay them (value_basis.py --check --pages <store>)")

evt_ids = set()
_slug_events = {}
for i, r in enumerate(events, 2):
    eid = r["event_id"]
    # V-61 [v1.12]: cross-repo identity; CI cannot check conferences-repo existence. (V-60 is the licensed-source rule.)
    # DictReader keys surplus cells under None and fills missing ones with None; an explicitly empty last cell is ""
    if None in r:
        errors.append(f"events.csv:{i} {eid} has more fields than the header (V-61)")
    elif None in r.values():
        errors.append(f"events.csv:{i} {eid} has fewer fields than the header (V-61)")
    crosswalk = r.get("pic_events_slug") or ""
    _cell = set()
    for slug in crosswalk.split(";") if crosswalk else []:
        if not re.fullmatch(r"[a-z0-9]+(-[a-z0-9]+)*", slug):
            errors.append(f"events.csv:{i} {eid} malformed pic_events_slug {slug!r} (V-61)")
            continue
        if slug in _cell:
            errors.append(f"events.csv:{i} {eid} pic_events_slug {slug!r} repeated in one cell (V-61)")
        _cell.add(slug)
        if slug in _slug_events and _slug_events[slug] != eid:
            errors.append(f"events.csv:{i} {eid} pic_events_slug {slug!r} already on event {_slug_events[slug]} (V-61)")
        _slug_events.setdefault(slug, eid)
    if not re.fullmatch(r"EVT-\d{6}", eid or ""):
        errors.append(f"events.csv:{i} {eid} event_id does not match EVT-###### (V-17)")
    if eid in evt_ids:
        errors.append(f"events.csv:{i} {eid} duplicate event_id (V-17)")
    evt_ids.add(eid)
    if r["cadence"] not in CADENCES:
        errors.append(f"events.csv:{i} {eid} bad cadence (V-17)")
    if (r["cadence"] == "irregular") != bool((r["cadence_note"] or "").strip()):
        errors.append(f"events.csv:{i} {eid} cadence_note present iff cadence=irregular (V-17)")
    if r["home_region"] not in HOME_REGIONS:
        errors.append(f"events.csv:{i} {eid} bad home_region (V-17)")
    if r["event_format"] not in EVENT_FORMATS:
        errors.append(f"events.csv:{i} {eid} bad event_format (V-17)")
    subs = vals(r["subject_scope"])
    if not subs or not set(subs) <= SUBJECT_VOCAB:
        errors.append(f"events.csv:{i} {eid} subject_scope empty or outside the \u00a74.12.1 vocabulary (V-17)")
    fk = (r["organizer_org_id"] or "").strip()
    if fk and fk not in ALL_ORG_IDS:
        errors.append(f"events.csv:{i} {eid} organizer_org_id {fk} does not resolve (V-17)")
    if not fk and not (r["organizer_name"] or "").strip():
        errors.append(f"events.csv:{i} {eid} organizer_org_id and organizer_name both empty (V-17)")
    if r["status"] not in EVENT_STATUSES:
        errors.append(f"events.csv:{i} {eid} bad status (V-17)")
    if r["status"] != "active" and (not r["status_date"] or not r["status_source"]):
        errors.append(f"events.csv:{i} {eid} non-active status without status_date/status_source (V-17)")
    if (r["verification_tier"] or "").strip() not in {"A", "B", "C"}:
        errors.append(f"events.csv:{i} {eid} verification_tier must be A/B/C \u2014 a series row is never U (V-17)")
    for fld in ("notes", "evidence_source_name"):
        pass
    if EMAIL_RE.search(r["notes"] or "") or PHONE_RE.search(r["notes"] or ""):
        errors.append(f"events.csv:{i} {eid} contact-pattern string in notes (V-21)")
evp_ids = set(); evp_tuples = set()
for i, r in enumerate(participation, 2):
    pid = r["participation_id"]
    if not re.fullmatch(r"EVP-\d{6}", pid or ""):
        errors.append(f"event_participation.csv:{i} {pid} participation_id does not match EVP-###### (V-18)")
    if pid in evp_ids:
        errors.append(f"event_participation.csv:{i} {pid} duplicate participation_id (V-18)")
    evp_ids.add(pid)
    if r["event_id"] not in evt_ids:
        errors.append(f"event_participation.csv:{i} {pid} event_id does not resolve (V-18)")
    if r["org_id"] not in ALL_ORG_IDS:
        errors.append(f"event_participation.csv:{i} {pid} org_id does not resolve (V-18)")
    tup = (r["event_id"], r["org_id"], r["edition_year"], r["role"])
    if tup in evp_tuples:
        errors.append(f"event_participation.csv:{i} {pid} duplicate (event_id, org_id, edition_year, role) tuple (V-18)")
    evp_tuples.add(tup)
    if r["role"] not in PART_ROLES:
        errors.append(f"event_participation.csv:{i} {pid} bad role (V-19)")
    try:
        yr = int(r["edition_year"])
        if not (1990 <= yr <= 2029):
            errors.append(f"event_participation.csv:{i} {pid} edition_year out of range (V-20)")
    except (TypeError, ValueError):
        errors.append(f"event_participation.csv:{i} {pid} edition_year not an integer (V-20)")
    st = (r["edition_state"] or "").strip()
    if st and st not in USPS and len(st) <= 2:
        warnings.append(f"event_participation.csv:{i} {pid} edition_state shape suspect (V-20)")
    for fld in ("role_detail", "notes", "evidence_source_name"):
        if EMAIL_RE.search(r[fld] or "") or PHONE_RE.search(r[fld] or ""):
            errors.append(f"event_participation.csv:{i} {pid} contact-pattern string in {fld} (V-21)")


# V-22..V-33 [v1.6]: evidence, relationships, liveness, tier-1, capabilities, site fields
EVD_FIELDS = ["evidence_id", "record_table", "record_id", "claim_type", "claim_detail",
              "source_class", "source_ref", "observed_date", "tier_effect",
              "created_by", "notes", "address_role"]  # address_role appended at v1.19 (SCHEMA §4.13)
ADDRESS_ROLES = {"physical", "mailing", "agent", "registered_office"}  # [v1.19] SCHEMA §4.13; empty = unspecified
REL_FIELDS = ["relationship_id", "from_org_id", "relationship_type", "to_org_id",
              "effective_from", "effective_to", "basis", "source_ref", "created_by",
              "notes"]
CAP_FIELDS = ["capability_id", "site_id", "org_id", "capability_type", "term",
              "provenance", "source_ref", "observed_date", "withdrawn_date",
              "created_by", "notes", "review_status"]
CAP_REVIEW_STATUSES = {"review_hold"}
EVIDENCE_TABLES = ["organizations", "sites", "ecosystem", "programs",
                   "people"]  # [v1.10] people admitted (owner ruling 2026-11-04)
CLAIM_TYPES = {"existence", "activity", "scope", "address", "parent", "liveness", "code", "size_band",
               "offers_line_from"}
SIZE_BAND_CLASSES = {"government_filing", "own_site", "linkedin_company"}  # owner battery B-BAND, 2026-11-03: ceiling supports_B; linkedin_company [v1.21.0]: a self-declared band
SOURCE_CLASSES = {"own_site", "government_filing", "registry", "directory", "press",
                  "platform_category", "harvest_roster", "linkedin_company"}
TIER_EFFECTS = {"supports_A", "supports_B", "supports_C", "supports_U", "contradicts"}
CLASS_CEIL = {"own_site": "supports_A", "government_filing": "supports_A",
              "registry": "supports_B", "directory": "supports_B", "press": "supports_B",
              "harvest_roster": "supports_B", "platform_category": "supports_C",
              "linkedin_company": "supports_A"}  # [v1.21.0] proposed: same ceiling as own_site for self-declared facts; owner ruling to confirm
EFF_RANK = {"supports_U": 0, "supports_C": 1, "supports_B": 2, "supports_A": 3}
REL_TYPES = {"parent_of", "successor_of", "dba_of", "spun_off_from", "member_of", "merged_into"}
CAP_MATERIAL = {"thermoplastics", "thermosets", "elastomers_rubber",
                "thermoplastic_elastomers_tpe_tpu", "thermoplastic_olefin_tpo",
                "silicones", "fluoropolymers", "polyethylene_pe", "polypropylene_pp",
                "pvc", "pet_petg", "polystyrene_ps_hips", "polycarbonate_pc", "nylon_pa",
                "abs", "acetal_pom", "polyurethane_pu", "epoxy", "bioplastics_biobased",
                "recycled_content_pcr_pir", "custom_compounds",
                "inks_colorants_masterbatch", "coatings", "adhesives_sealants",
                "carbon_black"}
CAP_PROCESS = {"injection_molding", "blow_molding", "extrusion", "thermoforming",
               "rotational_molding", "compression_molding", "rubber_molding",
               "rubber_mixing_compounding", "compounding", "color_masterbatch",
               "calendering", "composites_pultrusion", "reaction_injection_molding",
               "additive_manufacturing_polymer", "polymerization",
               "recycling_mechanical", "coating_formulation",
               "adhesive_sealant_formulation"}
CAP_PRODUCT = {"film_sheet", "sheet_plate", "pipe_profile", "tubing", "medical_tubing",
               "hose_belting", "foam_products", "fiber_filament", "bottles_containers",
               "bags_pouches", "molded_parts", "wire_cable", "gaskets_seals", "tires",
               "flooring"}
CAP_VOCAB = {"material": CAP_MATERIAL, "process": CAP_PROCESS, "product_form": CAP_PRODUCT}
# [v1.9, owner ruling 2026-11-03] Equipment layer (SCHEMA SS3.7, SS4.19) and people engagement (SS4.20).
EQP_FIELDS = ["equipment_id", "host_org_id", "site_id", "program_id", "name", "equipment_class",
              "access_mode", "source_ref", "observed_date", "withdrawn_date", "created_by", "notes"]
EQUIPMENT_CLASSES = {"rheometer_rotational", "rheometer_capillary", "melt_flow_indexer", "moving_die_rheometer",
                     "mooney_viscometer", "dsc", "tga", "dma", "tma", "ftir", "raman", "nmr", "gpc_sec",
                     "mass_spectrometry", "xrd", "saxs_waxs", "sem", "tem", "afm", "optical_microscopy",
                     "universal_tester", "impact_tester", "hardness_tester", "fatigue_tester",
                     "dielectric_tester", "permeation_tester", "flammability_tester", "weathering_aging",
                     "rubber_mixer", "two_roll_mill", "twin_screw_compounder", "single_screw_extruder",
                     "film_line", "injection_molder", "blow_molder", "compression_press", "thermoformer",
                     "additive_manufacturing_polymer",
                     # [v1.24.7, owner ruling 2026-12-25]
                     "xps", "contact_angle", "particle_size_analyzer", "uv_vis", "surface_area_porosity",
                     "other_specified_in_notes"}
ACCESS_MODES = {"fee_for_service", "collaboration", "member_access", "internal_only", "not_stated"}
ENG_FIELDS = ["engagement_id", "person_id", "mode", "source_ref", "observed_date", "withdrawn_date",
              "created_by", "notes"]
PEOPLE_ENGAGEMENT = {"research_collaboration", "student_projects_capstone", "internships_coops",
                     "testing_characterization_access", "lab_facility_access", "licensing_tech_transfer",
                     "training_seats_open_enrollment", "customized_employer_training", "consulting"}
assert PEOPLE_ENGAGEMENT == ENGAGEMENT | {"consulting"}  # SS4.20: the SS4.11 set plus consulting
# [v1.10, owner ruling 2026-11-04] Person identifier links (SCHEMA SS4.21):
# registry identity for people, in its own table on the SS4.8 pattern.
PIL_FIELDS = ["person_id", "identifier_type", "identifier_id", "match_basis", "as_of"]
PERSON_ID_TYPES = {"ORCID", "GOOGLE_SCHOLAR", "WOS_RESEARCHER_ID", "GITHUB"}  # [v1.13.1] extensible only by dated schema revision (SS4.21)
LIVENESS_SIGNALS = {"operating_evidence", "closure_signature", "sos_confirmed_closed",
                    "sos_active"}
QUAL_ORDER = ["public_parent", "tri_reporter", "employees_250plus", "national_footprint"]
COUNTY_SOURCES = {"parcel", "physical_address", "geocoder_centroid", "directory"}
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
def _is_date(s):
    if not DATE_RE.match(s or ""):
        return False
    try:
        datetime.strptime(s, "%Y-%m-%d")
        return True
    except ValueError:
        return False
TABLE_IDS = {"organizations": {r["org_id"] for r in orgs},
             "sites": {r["site_id"] for r in sites},
             "ecosystem": {r["org_id"] for r in eco},
             "programs": {r["program_id"] for r in programs},
             "people": {r["person_id"] for r in people}}
TABLE_TIER = {}
for _t, _rows, _idc in (("organizations", orgs, "org_id"), ("sites", sites, "site_id"),
                        ("ecosystem", eco, "org_id"), ("programs", programs, "program_id"),
                        ("people", people, "person_id")):
    for _r in _rows:
        TABLE_TIER[(_t, _r[_idc])] = (_r.get("verification_tier") or "").strip()
MUST_HAVE = {"organizations": {"existence", "address", "scope", "code"},
             "sites": {"existence", "address", "scope", "code", "parent"},
             "ecosystem": {"existence", "address", "scope"},
             "programs": {"existence", "scope"},
             # [v1.10] SS4.13 at people grain: Gate A identity/styling,
             # Gate B scope, and the institution affiliation linkage.
             "people": {"existence", "scope", "parent"}}
STATUS_BY_ID = {r["org_id"]: (r.get("status") or "").strip() for r in orgs}
SITE_STATUS = {r["site_id"]: (r.get("operating_status") or "").strip() for r in sites}
def must_have_for(table, rid):
    mh = set(MUST_HAVE[table])
    if table == "programs":
        prow = next((r for r in programs if r["program_id"] == rid), None)
        if prow and (prow.get("cip_code") or "").strip():
            mh.add("code")
    if table == "organizations" and STATUS_BY_ID.get(rid) == "active":
        mh |= {"activity", "liveness"}
    if table == "sites" and SITE_STATUS.get(rid) == "active":
        mh |= {"activity", "liveness"}
    return mh
# V-22 evidence structural
import check_evidence_binding as gate  # the one definition of the library directory size_band row form (§4.13, v1.22.0)
if evd_fields != EVD_FIELDS:
    errors.append("evidence.csv: header does not match the \u00a74.13 field set (V-22)")
evd_ids = set()
for i, r in enumerate(evidence, 2):
    eid = r["evidence_id"]
    if not re.fullmatch(r"EVD-\d{6}|FCT-[0-9A-F]{12}" if (DATA / "facts").is_dir() else r"EVD-\d{6}", eid or ""):  # FCT-: a fact's own id, facts.fact_id
        errors.append(f"evidence.csv:{i} {eid} evidence_id does not match EVD-###### or FCT-############ (V-22)")
    if eid in evd_ids:
        errors.append(f"evidence.csv:{i} {eid} duplicate evidence_id (V-22)")
    evd_ids.add(eid)
    rt = r["record_table"]
    if rt not in EVIDENCE_TABLES:
        errors.append(f"evidence.csv:{i} {eid} bad record_table (V-22)")
    elif r["record_id"] not in TABLE_IDS[rt]:
        errors.append(f"evidence.csv:{i} {eid} record_id does not resolve in {rt} (V-22)")
    if r["claim_type"] not in CLAIM_TYPES:
        errors.append(f"evidence.csv:{i} {eid} bad claim_type (V-22)")
    # [v1.19] §4.13 address_role: a role is meaningful only on an address
    # claim; empty = unspecified (the value on every pre-v1.19 row).
    arole = (r.get("address_role") or "").strip()
    if arole:
        if arole not in ADDRESS_ROLES:
            errors.append(f"evidence.csv:{i} {eid} address_role {arole!r} not in §4.13 vocabulary (V-22)")
        elif r["claim_type"] != "address":
            warnings.append(f"evidence.csv:{i} {eid} address_role set on a {r['claim_type']} claim — roles attach to address claims (V-22, v1.19)")
    sc = r["source_class"]
    if sc not in SOURCE_CLASSES:
        errors.append(f"evidence.csv:{i} {eid} bad source_class (V-22)")
    te = r["tier_effect"]
    if te not in TIER_EFFECTS:
        errors.append(f"evidence.csv:{i} {eid} bad tier_effect (V-22)")
    elif te != "contradicts" and sc in CLASS_CEIL and EFF_RANK[te] > EFF_RANK[CLASS_CEIL[sc]]:
        errors.append(f"evidence.csv:{i} {eid} tier_effect {te} exceeds the {sc} ceiling {CLASS_CEIL[sc]} (V-22)")
    # [v1.22.0] §4.13: a library directory size_band row, in its one form and with its tier pairing, is the only directory row that may carry a band
    directory_form = sc == "directory" and r["claim_type"] == "size_band" and not gate.directory_form_problem(r, zip_required=True)
    site_tier = TABLE_TIER.get(("sites", r["record_id"]))
    directory_band = directory_form and (te == "supports_C" and site_tier in ("A", "B", "C") or te == "supports_U" and site_tier == "U")
    if directory_form and not directory_band:
        errors.append(f"evidence.csv:{i} {eid} a library directory size_band row carries supports_C on a site of tier A, B or C, or supports_U on a tier-U site; not {te} on tier {site_tier!r} (V-22, v1.22.0)")
    elif r["claim_type"] == "size_band" and not directory_band and (sc not in SIZE_BAND_CLASSES or te == "supports_A"):
        errors.append(f"evidence.csv:{i} {eid} size_band needs government_filing, own_site or linkedin_company and caps at supports_B (V-22)")
    if sc == "linkedin_company":
        # [v1.21.0] §4.13: a logged-out company page, organization grain, one labelled field of the subject's About section, a capture named by sha256
        detail, ct = (r["claim_detail"] or ""), r["claim_type"]
        head = detail.partition("; quote:")[0].strip()
        if rt != "organizations":
            errors.append(f"evidence.csv:{i} {eid} linkedin_company supports organization facts only, never {rt} (V-22, v1.21.0)")
        if ct not in ("activity", "scope", "size_band", "existence", "address"):
            errors.append(f"evidence.csv:{i} {eid} linkedin_company cannot carry a {ct} claim (V-22, v1.21.0)")
        if ct == "address" and (not re.fullmatch(r"hq_city [^\W\d_][\w .'\u2019-]{0,60}", head) or re.search(r"\bcounty\b|\d", detail, re.I)):
            errors.append(f"evidence.csv:{i} {eid} a linkedin_company address claim is the HQ city only: claim_detail is 'hq_city <City>; quote: ...', no street, county, number or ZIP (V-22, v1.21.0)")
        if ct == "size_band" and not re.fullmatch(r"(?:employee_band_global (?:1-9|10-49|50-99|100-249|250-499|500-999|1000-4999|5000\+)|linkedin_size_bracket [\d,+-]+) \(self-declared\)", head):
            errors.append(f"evidence.csv:{i} {eid} a linkedin_company size_band is an organization-wide self-declared band (employee_band_global) or a bracket (linkedin_size_bracket), never an Ohio or site band (V-22, v1.21.0)")
        if ct == "existence" and not re.fullmatch(r"founded: (?:1[89]|20)\d{2}", head):
            errors.append(f"evidence.csv:{i} {eid} a linkedin_company existence claim is the founding year: 'founded: YYYY' (V-22, v1.21.0)")
        if not re.fullmatch(r"capture_sha256: [0-9a-f]{64}; acquisition: guest(?:, logged out)?", (r["notes"] or "").strip()):
            errors.append(f"evidence.csv:{i} {eid} a linkedin_company row names its capture and its guest acquisition in notes: 'capture_sha256: <hex>; acquisition: guest' (V-22, v1.21.0)")
        if not re.fullmatch(r"https://(?:[a-z0-9-]+\.)?linkedin\.com/company/[A-Za-z0-9._~-]+(?:/about)?/?", (r["source_ref"] or "").strip(), re.I):
            errors.append(f"evidence.csv:{i} {eid} linkedin_company source_ref must be a logged-out https://www.linkedin.com/company/<slug> page, never /in/ or /pub/ (V-22, v1.21.0)")
    if rt == "people":
        # [v1.10] §4.13 people grain: existence and scope are observations on the institution's own page;
        # address, code and size_band have no people-grain referent. (Cross-family review of #125, 2026-11-05.)
        if r["claim_type"] in ("address", "code", "size_band"):
            errors.append(f"evidence.csv:{i} {eid} claim_type {r['claim_type']} has no people-grain referent (V-22)")
        elif r["claim_type"] in ("existence", "scope") and sc != "own_site":
            errors.append(f"evidence.csv:{i} {eid} people {r['claim_type']} must be observed on the institution's own page (own_site) (V-22)")
    if sc in ("registry", "directory") and r["claim_type"] == "address" and te == "supports_B":
        errors.append(f"evidence.csv:{i} {eid} registry/directory address alone caps at supports_C (V-22)")
    if not (r["source_ref"] or "").strip() or not (r["claim_detail"] or "").strip():
        errors.append(f"evidence.csv:{i} {eid} source_ref and claim_detail must be non-empty (V-22)")
    if not _is_date(r["observed_date"]) or r["observed_date"] > TODAY:
        errors.append(f"evidence.csv:{i} {eid} observed_date invalid or in the future (V-22)")
    if not (r["created_by"] or "").strip():
        errors.append(f"evidence.csv:{i} {eid} created_by empty (V-22)")
    # V-23 admissibility
    sref = (r["source_ref"] or "")
    if re.search(r"verdict|working/|packets/|integration-pass", sref, re.I):
        errors.append(f"evidence.csv:{i} {eid} source_ref points at our own verdict/packet/journal files \u2014 phantom shape (V-23)")
    # [v1.22.0] the one form names Data Axle: only its literal prefix is exempt, the locator after it still meets the licensed-name test
    if gate.LICENSED_SOURCE.search(sref.removeprefix(gate.DIRECTORY_REF_PREFIX) if directory_band else sref):
        errors.append(f"evidence.csv:{i} {eid} source_ref names a licensed-class source \u2014 discovery provenance belongs in notes (V-23)")
    if sc == "registry" and "raw/" not in (sref + " " + (r["notes"] or "")) and not re.search(r"fetched \d{4}-\d{2}-\d{2}", r["notes"] or ""):
        errors.append(f"evidence.csv:{i} {eid} registry source_ref carries no raw/ extract pointer and no dated live-fetch marker (V-23)")
# V-23(b) PMIR bar + V-25 tier restatement
from collections import defaultdict as _dd
by_record = _dd(list)
for r in evidence:
    by_record[(r["record_table"], r["record_id"])].append(r)
for (rt, rid), rows_ in by_record.items():
    scope_rows = [x for x in rows_ if x["claim_type"] == "scope"]
    if scope_rows and all(x["source_class"] == "platform_category" for x in scope_rows):
        errors.append(f"evidence: {rt} {rid} scope claim rests on platform_category rows alone \u2014 unevidenced (V-23, PMIR bar)")
    tier = TABLE_TIER.get((rt, rid), "")
    if tier in ("A", "B"):
        for claim in must_have_for(rt, rid):
            crows = [x for x in rows_ if x["claim_type"] == claim]
            sup = [x for x in crows if x["tier_effect"] != "contradicts"]
            con = [x for x in crows if x["tier_effect"] == "contradicts"]
            if con:
                newest_sup = max((x["observed_date"] for x in sup), default="")
                if any(x["observed_date"] >= newest_sup for x in con):
                    errors.append(f"evidence: {rt} {rid} must-have claim {claim} is contradicted at tier {tier} \u2014 cap is C until resolved (V-25)")
                    continue
            if sup:
                strongest = max(EFF_RANK[x["tier_effect"]] for x in sup)
                if strongest == 1 and tier in ("A", "B"):
                    errors.append(f"evidence: {rt} {rid} must-have claim {claim} supported only at C strength but tier is {tier} (V-25)")
                elif strongest == 2 and tier == "A":
                    errors.append(f"evidence: {rt} {rid} must-have claim {claim} supported only at B strength but tier is A (V-25)")
# V-24 liveness (organizations)
for i, r in enumerate(orgs, 2):
    sig = (r.get("liveness_signal") or "").strip()
    if sig and sig not in LIVENESS_SIGNALS:
        errors.append(f"organizations.csv:{i} {r['org_id']} bad liveness_signal (V-24)")
    if (r.get("monitor_watch") or "").strip() not in ("true", "false"):
        errors.append(f"organizations.csv:{i} {r['org_id']} monitor_watch must be explicit true/false (V-24)")
    lad = (r.get("last_activity_evidence_date") or "").strip()
    if lad and not _is_date(lad):
        errors.append(f"organizations.csv:{i} {r['org_id']} last_activity_evidence_date not a date (V-24)")
    if lad and (r.get("last_verified") or "") and lad > r["last_verified"]:
        warnings.append(f"organizations.csv:{i} {r['org_id']} last_activity_evidence_date later than last_verified (V-24)")
    if (r.get("status") or "").strip() == "active" and sig == "closure_signature" and (r.get("monitor_watch") or "").strip() == "true":
        if "Settling fact:" not in (r.get("notes") or ""):
            errors.append(f"organizations.csv:{i} {r['org_id']} active + closure_signature + watched without a named Settling fact: in notes (V-24)")
    if sig == "sos_confirmed_closed" and (r.get("status") or "").strip() == "active":
        errors.append(f"organizations.csv:{i} {r['org_id']} sos_confirmed_closed standing next to status=active (V-24)")
# V-26..V-28 relationships
if rel_fields != REL_FIELDS:
    errors.append("relationships.csv: header does not match the \u00a74.14.1 field set (V-26)")
rel_ids = set(); rel_tuples = set()
for i, r in enumerate(relationships, 2):
    rid = r["relationship_id"]
    if not re.fullmatch(r"REL-\d{6}", rid or ""):
        errors.append(f"relationships.csv:{i} {rid} relationship_id does not match REL-###### (V-26)")
    if rid in rel_ids:
        errors.append(f"relationships.csv:{i} {rid} duplicate relationship_id (V-26)")
    rel_ids.add(rid)
    if r["relationship_type"] not in REL_TYPES:
        errors.append(f"relationships.csv:{i} {rid} bad relationship_type (V-26)")
    if r["from_org_id"] == r["to_org_id"]:
        errors.append(f"relationships.csv:{i} {rid} self-edge (V-26)")
    tup = (r["from_org_id"], r["relationship_type"], r["to_org_id"])
    if tup in rel_tuples:
        errors.append(f"relationships.csv:{i} {rid} duplicate edge tuple (V-26)")
    rel_tuples.add(tup)
    if not (r["basis"] or "").strip() or not (r["source_ref"] or "").strip() or not (r["created_by"] or "").strip():
        errors.append(f"relationships.csv:{i} {rid} basis/source_ref/created_by must be non-empty (V-26)")
    for ep in ("from_org_id", "to_org_id"):
        if r[ep] not in ALL_ORG_IDS:
            errors.append(f"relationships.csv:{i} {rid} {ep} {r[ep]} does not resolve \u2014 both endpoints must be held (V-27)")
    for dc in ("effective_from", "effective_to"):
        if r[dc] and not _is_date(r[dc]):
            errors.append(f"relationships.csv:{i} {rid} {dc} not an ISO date (V-28)")
    if r["effective_from"] and r["effective_to"] and r["effective_to"] < r["effective_from"]:
        errors.append(f"relationships.csv:{i} {rid} effective_to before effective_from (V-28)")
gen_parent = {(r["parent_org_id"], "parent_of", r["org_id"]) for r in orgs if (r.get("parent_org_id") or "").strip()}
gen_succ = {(r["org_id"], "successor_of", r["successor_org_id"]) for r in orgs if (r.get("successor_org_id") or "").strip() and r["status"] == "acquired"}
gen_merg = {(r["org_id"], "merged_into", r["successor_org_id"]) for r in orgs if (r.get("successor_org_id") or "").strip() and r["status"] == "merged"}
held_parent = {(r["from_org_id"], r["relationship_type"], r["to_org_id"]) for r in relationships if r["relationship_type"] == "parent_of"}
held_succ = {(r["from_org_id"], r["relationship_type"], r["to_org_id"]) for r in relationships if r["relationship_type"] == "successor_of"}
held_merg = {(r["from_org_id"], r["relationship_type"], r["to_org_id"]) for r in relationships if r["relationship_type"] == "merged_into"}
# \u00a74.14 CPChem exception (owner ruling 10A, 2026-10-30; schema v1.6.1):
# ORG-002910 (Chevron Phillips Chemical) is a 50/50 JV \u2014 parent_org_id stays
# empty by design and the two parent_of edges are authored by hand. They are
# REQUIRED here and excluded from the column-parity comparison below.
CPCHEM_EXCEPTION = {("ORG-002911", "parent_of", "ORG-002910"),
                    ("ORG-002912", "parent_of", "ORG-002910")}
if not CPCHEM_EXCEPTION.issubset(held_parent):
    errors.append("relationships.csv: CPChem \u00a74.14 exception edges missing \u2014 both authored parent_of edges into ORG-002910 are required (V-27)")
# \u00a74.14 LACC exception (owner battery B5, 2026-10-31; schema v1.7.2):
# ORG-004202 (LACC, LLC) is a 50/50 JV of Lotte Chemical USA
# Corporation and Westlake Corporation \u2014 parent_org_id stays
# empty by design and the two parent_of edges are authored by hand.
# They are REQUIRED here and excluded from the column-parity
# comparison below. (ORG-004623 = the id allocated to the Lotte
# Chemical USA Corporation record at pass-30 application.)
LACC_EXCEPTION = {("ORG-004623", "parent_of", "ORG-004202"),
                  ("ORG-003067", "parent_of", "ORG-004202")}
if not LACC_EXCEPTION.issubset(held_parent):
    errors.append("relationships.csv: LACC \u00a74.14 exception edges missing \u2014 both authored parent_of edges into ORG-004202 are required (V-27)")
if held_parent - CPCHEM_EXCEPTION - LACC_EXCEPTION != gen_parent:
    errors.append(f"relationships.csv: parent_of edges drift from parent_org_id columns (missing {sorted(gen_parent - (held_parent - CPCHEM_EXCEPTION - LACC_EXCEPTION))}, extra {sorted((held_parent - CPCHEM_EXCEPTION - LACC_EXCEPTION) - gen_parent)}) (V-27)")
if held_succ != gen_succ:
    errors.append(f"relationships.csv: successor_of edges drift from successor_org_id columns (V-27)")
if held_merg != gen_merg:
    errors.append(f"relationships.csv: merged_into edges drift from successor_org_id columns (V-27)")
# V-29 tier-1 qualifier (structure = error; basis/drift = warning)
LINKS_BY_ORG = {}
for _l in links:
    LINKS_BY_ORG.setdefault(_l["org_id"], []).append(_l)
SITES_BY_ORG = {}
for _s in sites:
    SITES_BY_ORG.setdefault(_s["org_id"], []).append(_s)
def derive_tier1_set(r):
    vals = set()
    if (r.get("stock_ticker") or "").strip():
        vals.add("public_parent")
    for _l in LINKS_BY_ORG.get(r["org_id"], []):
        if _l["registry"] in ("SEC_CIK", "SEC_CIK_PARENT_FILER"):
            vals.add("public_parent")
        if _l["registry"] == "TRI_TRIFID":
            vals.add("tri_reporter")
    if (r.get("employee_band_ohio") or "").strip() in ("250-499", "500-999", "1000-4999", "5000+"):
        vals.add("employees_250plus")
    _states = {s["state"] for s in SITES_BY_ORG.get(r["org_id"], []) if s["operating_status"] != "closed" and s["state"]}
    if len(_states) >= 3:
        vals.add("national_footprint")
    return vals
for i, r in enumerate(orgs, 2):
    raw_q = (r.get("tier1_qualifier") or "").strip()
    qvals = [x.strip() for x in raw_q.split(";") if x.strip()] if raw_q else []
    if any(x not in QUAL_ORDER for x in qvals):
        errors.append(f"organizations.csv:{i} {r['org_id']} tier1_qualifier value outside the enum (V-29)")
    if len(qvals) != len(set(qvals)):
        errors.append(f"organizations.csv:{i} {r['org_id']} tier1_qualifier duplicate value (V-29)")
    if qvals != [x for x in QUAL_ORDER if x in qvals]:
        errors.append(f"organizations.csv:{i} {r['org_id']} tier1_qualifier values out of the fixed order (V-29)")
    if qvals and not (r.get("tier1_qualifier_basis") or "").strip():
        warnings.append(f"organizations.csv:{i} {r['org_id']} tier1_qualifier non-empty with empty basis (V-29)")
    derived = derive_tier1_set(r)
    if set(qvals) != derived:
        warnings.append(f"organizations.csv:{i} {r['org_id']} tier1_qualifier drift: stored {sorted(qvals)} vs derived {sorted(derived)} (V-29)")
# V-30/V-31 capabilities
if cap_fields != CAP_FIELDS:
    errors.append("site_capabilities.csv: header does not match the \u00a74.15 field set (V-30)")
cap_ids = set(); cap_tuples = set()
SITE_ORG = {s["site_id"]: s["org_id"] for s in sites}
for i, r in enumerate(capabilities, 2):
    cid = r["capability_id"]
    if not re.fullmatch(r"CAP-\d{6}", cid or ""):
        errors.append(f"site_capabilities.csv:{i} {cid} capability_id does not match CAP-###### (V-30)")
    if cid in cap_ids:
        errors.append(f"site_capabilities.csv:{i} {cid} duplicate capability_id (V-30)")
    cap_ids.add(cid)
    try:
        held = atlas.capability_held(r)
    except ValueError as exc:
        errors.append(f"site_capabilities.csv:{i} {exc} (V-30)")
    else:
        if held and (r["review_status"] not in CAP_REVIEW_STATUSES or not (r["notes"] or "").strip()):
            errors.append(f"site_capabilities.csv:{i} {cid} review hold requires a reason (V-30)")
    ct = r["capability_type"]
    if ct not in CAP_VOCAB:
        errors.append(f"site_capabilities.csv:{i} {cid} bad capability_type (V-30)")
    elif r["term"] not in CAP_VOCAB[ct]:
        errors.append(f"site_capabilities.csv:{i} {cid} term {r['term']} not in the \u00a73.6 vocabulary for {ct} (V-30)")
    if r["provenance"] not in ("company_disclosed", "government_filing"):
        errors.append(f"site_capabilities.csv:{i} {cid} provenance outside the two-value enum \u2014 the PMIR rule is structural here (V-30)")
    if not (r["source_ref"] or "").strip():
        errors.append(f"site_capabilities.csv:{i} {cid} source_ref empty (V-30)")
    if not _is_date(r["observed_date"]) or r["observed_date"] > TODAY:
        errors.append(f"site_capabilities.csv:{i} {cid} observed_date invalid or in the future (V-30)")
    if r["withdrawn_date"] and not _is_date(r["withdrawn_date"]):
        errors.append(f"site_capabilities.csv:{i} {cid} withdrawn_date not a date (V-30)")
    if r["site_id"] not in SITE_ORG:
        errors.append(f"site_capabilities.csv:{i} {cid} site_id does not resolve (V-31)")
    elif r["org_id"] != SITE_ORG[r["site_id"]]:
        errors.append(f"site_capabilities.csv:{i} {cid} org_id does not equal the site row's org_id (V-31)")
    tup = (r["site_id"], r["capability_type"], r["term"])
    if tup in cap_tuples:
        errors.append(f"site_capabilities.csv:{i} {cid} duplicate (site_id, capability_type, term) tuple (V-31)")
    cap_tuples.add(tup)
# V-52 [v1.9] equipment: host-disclosed instruments and pilot lines (SCHEMA SS4.19)
if eqp_fields != EQP_FIELDS:
    errors.append("equipment.csv: header does not match the \u00a74.19 field set (V-52)")
_eqp_ids, _eqp_tuples = set(), set()
_prog_ids = {r["program_id"] for r in programs}
for i, r in enumerate(equipment, 2):
    eid = r["equipment_id"]
    if not re.fullmatch(r"EQP-\d{6}", eid or ""):
        errors.append(f"equipment.csv:{i} {eid} equipment_id does not match EQP-###### (V-52)")
    if eid in _eqp_ids:
        errors.append(f"equipment.csv:{i} {eid} duplicate equipment_id (V-52)")
    _eqp_ids.add(eid)
    if r["host_org_id"] not in ALL_ORG_IDS:
        errors.append(f"equipment.csv:{i} {eid} host_org_id does not resolve (V-52)")
    if r["site_id"] and SITE_ORG.get(r["site_id"]) != r["host_org_id"]:
        errors.append(f"equipment.csv:{i} {eid} site_id does not resolve to a site of host_org_id (V-52)")
    if r["program_id"] and r["program_id"] not in _prog_ids:
        errors.append(f"equipment.csv:{i} {eid} program_id does not resolve (V-52)")
    if not (r["name"] or "").strip():
        errors.append(f"equipment.csv:{i} {eid} name empty (V-52)")
    if r["equipment_class"] not in EQUIPMENT_CLASSES:
        errors.append(f"equipment.csv:{i} {eid} equipment_class {r['equipment_class']!r} not in the \u00a73.7 vocabulary (V-52)")
    if r["equipment_class"] == "other_specified_in_notes" and not (r["notes"] or "").strip():
        errors.append(f"equipment.csv:{i} {eid} other_specified_in_notes needs a note (V-52)")
    if r["access_mode"] not in ACCESS_MODES:
        errors.append(f"equipment.csv:{i} {eid} access_mode {r['access_mode']!r} not in the \u00a74.19 enum (V-52)")
    if not re.match(r"https?://", (r["source_ref"] or "").strip()):
        errors.append(f"equipment.csv:{i} {eid} source_ref must be the host's own page URL (V-52)")
    if not _is_date(r["observed_date"]) or r["observed_date"] > TODAY:
        errors.append(f"equipment.csv:{i} {eid} observed_date invalid or in the future (V-52)")
    if r["withdrawn_date"] and not _is_date(r["withdrawn_date"]):
        errors.append(f"equipment.csv:{i} {eid} withdrawn_date not a date (V-52)")
    tup = (r["host_org_id"], r["name"].strip().lower())
    if tup in _eqp_tuples:
        errors.append(f"equipment.csv:{i} {eid} duplicate (host_org_id, name) (V-52)")
    _eqp_tuples.add(tup)
# V-71 [v1.24] Lab Finder: test methods, host-published offerings, dated accreditation scopes (SCHEMA §4.25)
errors.extend(lab_finder.check(
    {n: t for n, t in lab_tables.items() if t[0] or t[1]}, {r["org_id"]: r["website"] for r in [*orgs, *eco]},
    SITE_ORG, {r["program_id"]: r["institution_org_id"] for r in programs}, equipment))
# V-53 [v1.9] people engagement: a person's publicly stated openness to industry (SCHEMA SS4.20)
if eng_fields != ENG_FIELDS:
    errors.append("people_engagement.csv: header does not match the \u00a74.20 field set (V-53)")
_eng_ids, _eng_tuples = set(), set()
_person_ids = {r["person_id"] for r in people}
for i, r in enumerate(engagement, 2):
    gid = r["engagement_id"]
    if not re.fullmatch(r"ENG-\d{6}", gid or ""):
        errors.append(f"people_engagement.csv:{i} {gid} engagement_id does not match ENG-###### (V-53)")
    if gid in _eng_ids:
        errors.append(f"people_engagement.csv:{i} {gid} duplicate engagement_id (V-53)")
    _eng_ids.add(gid)
    if r["person_id"] not in _person_ids:
        errors.append(f"people_engagement.csv:{i} {gid} person_id does not resolve (V-53)")
    if r["mode"] not in PEOPLE_ENGAGEMENT:
        errors.append(f"people_engagement.csv:{i} {gid} mode {r['mode']!r} not in the \u00a74.20 vocabulary (V-53)")
    src = (r["source_ref"] or "").strip()
    if not re.match(r"https?://", src) or "@" in src:
        errors.append(f"people_engagement.csv:{i} {gid} source_ref must be a public page URL with no email (V-53)")
    if not _is_date(r["observed_date"]) or r["observed_date"] > TODAY:
        errors.append(f"people_engagement.csv:{i} {gid} observed_date invalid or in the future (V-53)")
    if r["withdrawn_date"] and not _is_date(r["withdrawn_date"]):
        errors.append(f"people_engagement.csv:{i} {gid} withdrawn_date not a date (V-53)")
    tup = (r["person_id"], r["mode"])
    if tup in _eng_tuples:
        errors.append(f"people_engagement.csv:{i} {gid} duplicate (person_id, mode) (V-53)")
    _eng_tuples.add(tup)
# V-54 [v1.10] people identifiers: registry identity for people (SCHEMA SS4.21).
# On the SS4.8 pattern: the identifier itself is the match, and the table
# carries one row per identifier value — a second person record claiming the
# same iD is a dedupe alarm, resolved as a record merge, never a second row.
if pil_fields != PIL_FIELDS:
    errors.append("people_identifiers.csv: header does not match the §4.21 field set (V-54)")
_seen_pil = set()
for i, r in enumerate(person_links, 2):
    pid = (r.get("person_id") or "").strip()
    itype = (r.get("identifier_type") or "").strip()
    iid = (r.get("identifier_id") or "").strip()
    if pid not in person_ids:
        errors.append(f"people_identifiers.csv:{i} person_id {pid!r} does not resolve (V-54)")
    if itype not in PERSON_ID_TYPES:
        errors.append(f"people_identifiers.csv:{i} identifier_type {itype!r} not in §4.21 enum (V-54)")
    if not iid:
        errors.append(f"people_identifiers.csv:{i} empty identifier_id (V-54)")
    if itype == "ORCID" and iid and not re.fullmatch(r"[0-9]{4}-[0-9]{4}-[0-9]{4}-[0-9]{3}[0-9X]", iid):  # ASCII only: \d also matches full-width digits
        errors.append(f"people_identifiers.csv:{i} ORCID {iid!r} is not a 4x4 ORCID iD (V-54)")
    if not (r.get("match_basis") or "").strip():
        errors.append(f"people_identifiers.csv:{i} link without match_basis (V-54)")
    if not _is_date((r.get("as_of") or "").strip()):
        errors.append(f"people_identifiers.csv:{i} as_of is not a date (V-54)")
    key = (itype, iid)
    if key in _seen_pil:
        errors.append(f"people_identifiers.csv:{i} identifier {iid} already recorded — one row per identifier value (V-54)")
    _seen_pil.add(key)
# V-58 [v1.11] newsroom and LinkedIn columns (SCHEMA §4.4): URL shape; newsroom_url on the website's own domain.
def _url_host(url):
    """The URL's host, lowercased, IDNA-encoded and without a trailing dot, or None when the URL is malformed (no
    http(s) scheme, no dotted host, a bad port, a broken IPv6 bracket, whitespace)."""
    if not url or any(c.isspace() for c in url):
        return None
    try:
        p = urlparse(url if "://" in url else "https://" + url)
        p.port  # raises ValueError on a bad port
        host = (p.hostname or "").rstrip(".")
        host = host.encode("idna").decode("ascii").lower()
    except (ValueError, UnicodeError):
        return None
    if p.scheme.lower() not in ("http", "https") or "." not in host:
        return None
    return host
# shortcut: a short list of two-level public suffixes, not the Public Suffix List; enough for a US-focused atlas.
# Upgrade to a PSL library if foreign websites with other two-level suffixes become common.
_SLD2 = {"co", "com", "org", "net", "ac", "gov", "edu", "ne", "or", "go", "gob", "nic", "ltd", "plc", "sch", "mil"}
def _reg_domain(url):
    host = _url_host(url) or ""
    parts = host.split(".")
    return ".".join(parts[-3:]) if len(parts) >= 3 and parts[-2] in _SLD2 and len(parts[-1]) == 2 else ".".join(parts[-2:])
# A company slug: letters, digits, '-', '_', percent-escapes; dot-separated parts but never '.', '..' or an encoded dot.
RE_LINKEDIN = re.compile(r"https://(www\.)?linkedin\.com/company/[A-Za-z0-9_%-]+(\.[A-Za-z0-9_%-]+)*/?")
for i, r in enumerate(orgs, 2):
    oid = r["org_id"]
    for col in ("newsroom_url", "newsroom_feed_url"):
        v = (r.get(col) or "").strip()
        if v and (not re.match(r"(?i)https?://", v) or _url_host(v) is None):
            errors.append(f"organizations.csv:{i} {oid} {col} is not an http(s) URL (V-58)")
    nr = (r.get("newsroom_url") or "").strip()
    if nr and _url_host(nr):
        site = (r.get("website") or "").strip()
        if not site or _url_host(site) is None or _reg_domain(nr) != _reg_domain(site):
            errors.append(f"organizations.csv:{i} {oid} newsroom_url must be on the website's own domain (V-58)")
    li = (r.get("linkedin_url") or "").strip()
    if li and (not RE_LINKEDIN.fullmatch(li) or "%2e" in li.lower()):
        errors.append(f"organizations.csv:{i} {oid} linkedin_url is not a linkedin.com/company/ page URL (V-58)")
# V-59 [v1.11] evidence archive links (SCHEMA §4.22)
ARC_FIELDS = ["evidence_id", "archive_ref", "captured_at", "created_by"]
if arc_fields != ARC_FIELDS:
    errors.append("archive_links.csv: header does not match the §4.22 field set (V-59)")
_seen_arc = set()
_evd_ref = {e["evidence_id"]: (e.get("source_ref") or "").strip() for e in evidence}
def _same_page(a, b):  # compare URLs ignoring scheme, a leading www., letter case of the host and a trailing slash
    norm = lambda u: re.sub(r"^(https?://)?(www\.)?", "", u.strip()).rstrip("/")
    na, nb = norm(a), norm(b)
    ha, _, pa = na.partition("/"); hb, _, pb = nb.partition("/")
    return ha.lower() == hb.lower() and pa == pb
for i, r in enumerate(archive_links, 2):
    aid = (r.get("evidence_id") or "").strip()
    if aid not in evd_ids:
        errors.append(f"archive_links.csv:{i} evidence_id {aid!r} does not resolve (V-59)")
    m = re.fullmatch(r"https://web\.archive\.org/web/[0-9]{14}/(https?://\S+)", (r.get("archive_ref") or "").strip())
    if not m:
        errors.append(f"archive_links.csv:{i} {aid} archive_ref is not a web.archive.org capture URL (V-59)")
    elif aid in _evd_ref and not _same_page(m.group(1), _evd_ref[aid]):
        errors.append(f"archive_links.csv:{i} {aid} archive_ref captures a different page than the evidence row cites (V-59)")
    if not _is_date((r.get("captured_at") or "").strip()):
        errors.append(f"archive_links.csv:{i} {aid} captured_at is not a date (V-59)")
    if not (r.get("created_by") or "").strip():
        errors.append(f"archive_links.csv:{i} {aid} empty created_by (V-59)")
    if aid in _seen_arc:
        errors.append(f"archive_links.csv:{i} {aid} already archived; one row per evidence id (V-59)")
    _seen_arc.add(aid)

# V-70 [v1.21.3] Distributor offers share the existing own-site evidence and archive route.
offer_evidence = {r["evidence_id"]: r for r in evidence if r["claim_type"] == "offers_line_from"}
offer_fields = ["offer_id", "from_org_id", "to_org_id", "producer_name_quoted", "line_quoted",
                "territory_quoted", "evidence_id", "observed_date", "created_by", "notes"]
offers, offer_ids, used_offer_evidence, named_pairs, held_pairs = [], set(), set(), set(), set()
if (DATA / "line_offers.csv").exists():
    header, offers = load("line_offers.csv")
    if header != offer_fields:
        errors.append("line_offers.csv: header does not match the §4.14.3 field set (V-70)")
        offers = []
for i, r in enumerate(offers, 2):
    at = f"line_offers.csv:{i} (V-70)"
    if None in r or any(v is None for v in r.values()):
        errors.append(f"{at} incomplete or oversized row")
        continue
    oid, src, producer, eid = (r[k] for k in ("offer_id", "from_org_id", "to_org_id", "evidence_id"))
    if not re.fullmatch(r"OFFER-\d{6}", oid) or oid in offer_ids:
        errors.append(f"{at} invalid or repeated offer_id")
    offer_ids.add(oid)
    if src not in TABLE_IDS["organizations"]:
        errors.append(f"{at} from_org_id is not a held organization")
    if producer and (producer == src or not any(producer in TABLE_IDS[t] for t in ("organizations", "ecosystem"))):
        errors.append(f"{at} to_org_id must be blank or a different held organization")
    name = r["producer_name_quoted"].strip()
    lines = vals(r["line_quoted"])
    if not name or not lines or not r["created_by"].strip():
        errors.append(f"{at} missing quoted producer, line, or creator")
    name_key = (src, " ".join(name.casefold().split()))
    held_key = (src, producer)
    if name_key in named_pairs or (producer and held_key in held_pairs):
        errors.append(f"{at} duplicate distributor-producer pair")
    named_pairs.add(name_key)
    held_pairs.add(held_key)
    if not _is_date(r["observed_date"]):
        errors.append(f"{at} observed_date is not an ISO date")
    ev = offer_evidence.get(eid, {})
    head, marker, quote = ev.get("claim_detail", "").partition("; quote: ")
    if (not ev or eid in used_offer_evidence or eid not in _ARCHIVED_IDS
            or (ev["record_table"], ev["record_id"], ev["source_class"], ev["tier_effect"], ev["observed_date"], ev["created_by"])
            != ("organizations", src, "own_site", "supports_U", r["observed_date"], r["created_by"])):
        errors.append(f"{at} evidence_id must name unique archived own-site offer evidence for this distributor and date")
    if head != "offers_line_from" or not marker or any(term not in quote for term in (name, *lines, r["territory_quoted"])):
        errors.append(f"{at} quoted fields are missing from the evidence excerpt")
    used_offer_evidence.add(eid)
if offer_evidence.keys() - used_offer_evidence:
    errors.append("line_offers.csv: offers_line_from evidence lacks a corresponding offer (V-70)")

# V-32/V-33 site fields
GROUP_MEMBERS = {}
for i, s in enumerate(sites, 2):
    cs = (s.get("county_source") or "").strip()
    if cs:
        if cs not in COUNTY_SOURCES:
            errors.append(f"sites.csv:{i} {s['site_id']} bad county_source (V-32)")
        if not (s.get("county") or "").strip():
            errors.append(f"sites.csv:{i} {s['site_id']} county_source set with empty county (V-32)")
        if cs == "geocoder_centroid" and (s.get("geocode_precision") or "").strip() not in ("zip_centroid", "city_centroid"):
            errors.append(f"sites.csv:{i} {s['site_id']} county_source=geocoder_centroid without centroid geocode_precision (V-32)")
    gid = (s.get("site_group_id") or "").strip()
    if gid:
        if not re.fullmatch(r"GRP-\d{6}", gid):
            errors.append(f"sites.csv:{i} {s['site_id']} site_group_id does not match GRP-###### (V-32)")
        GROUP_MEMBERS.setdefault(gid, []).append(s)
for gid, members_ in GROUP_MEMBERS.items():
    if len(members_) < 2:
        errors.append(f"sites.csv: site group {gid} is a singleton \u2014 a group must hold >=2 sites at application close (V-33)")
    if len({(m["city"], m["state"]) for m in members_}) != 1:
        errors.append(f"sites.csv: site group {gid} members do not share city+state (V-33)")


# V-34..V-38 [pass 14] shard layout (SCHEMA Appendix C)
USPS_ALL = {"AL", "AK", "AZ", "AR", "CA", "CO", "CT", "DE", "FL", "GA", "HI", "ID",
            "IL", "IN", "IA", "KS", "KY", "LA", "ME", "MD", "MA", "MI", "MN", "MS",
            "MO", "MT", "NE", "NV", "NH", "NJ", "NM", "NY", "NC", "ND", "OH", "OK",
            "OR", "PA", "RI", "SC", "SD", "TN", "TX", "UT", "VT", "VA", "WA", "WV",
            "WI", "WY", "DC", "AS", "GU", "MP", "PR", "VI"}
def _org_shard_of(r):
    st = (r.get("hq_state") or "").strip().upper()
    c = (r.get("hq_country") or "").strip().upper()
    if st in USPS_ALL:
        return st
    if c not in ("", "US", "USA", "UNITED STATES"):
        return "INTL"
    return "US"
def _site_shard_of(r):
    st = (r.get("state") or "").strip().upper()
    if st in USPS_ALL:
        return st
    # [v1.6.4] INTL branch (Appendix C SS2 as amended by the sites_INTL
    # ruling, 2026-10-30): a non-US establishment places in INTL on its
    # country; a US/unstated-country row with no USPS state stays
    # unplaceable (sites have no residual shard).
    c = (r.get("country") or "").strip().upper()
    if c not in ("", "US", "USA", "UNITED STATES"):
        return "INTL"
    return None
for _fname, (_flds, _rows) in sorted(ORG_SHARDS.items()):
    _tag = _fname[len("organizations_"):-len(".csv")]
    if _tag not in USPS_ALL and _tag not in ("INTL", "US"):
        errors.append(f"{_fname}: shard tag {_tag} is not a USPS code, INTL, or US (V-34)")
    if _flds != org_fields:
        errors.append(f"{_fname}: header diverges from the table's shard header set (V-34)")
    _ids = [r["org_id"] for r in _rows]
    if _ids != sorted(_ids):
        errors.append(f"{_fname}: org_ids not strictly ascending (V-36)")
    for r in _rows:
        if _org_shard_of(r) != _tag:
            errors.append(f"{_fname}: {r['org_id']} placement mismatch \u2014 computed shard {_org_shard_of(r)} != file tag {_tag}; correct the HQ fact and move the record in the same pass (Appendix C \u00a74), never auto-move (V-35)")
for _fname, (_flds, _rows) in sorted(SITE_SHARDS.items()):
    _tag = _fname[len("sites_"):-len(".csv")]
    if _tag == "US":
        errors.append(f"{_fname}: sites carry no residual shard (Appendix C SS3) (V-35)")
    elif _tag not in USPS_ALL and _tag != "INTL":
        errors.append(f"{_fname}: shard tag {_tag} is not a USPS code (V-34)")
    if _flds != site_fields:
        errors.append(f"{_fname}: header diverges from the table's shard header set (V-34)")
    _ids = [r["site_id"] for r in _rows]
    if _ids != sorted(_ids):
        errors.append(f"{_fname}: site_ids not strictly ascending (V-36)")
    for r in _rows:
        if _site_shard_of(r) is None:
            errors.append(f"{_fname}: {r['site_id']} is unplaceable (blank or non-USPS state with US/unstated country) \u2014 held out for correction or an owner ruling (V-35)")
        elif _site_shard_of(r) != _tag:
            errors.append(f"{_fname}: {r['site_id']} placement mismatch \u2014 computed shard {_site_shard_of(r)} != file tag {_tag}; correct the state fact and move the record in the same pass (Appendix C \u00a74), never auto-move (V-35)")
for _mono in ("organizations.csv", "sites.csv"):
    if (DATA / _mono).exists():
        errors.append(f"data/{_mono}: monolith present \u2014 shards are canonical (V-37)")
for _f in sorted(DATA.glob("*_all.csv")):
    errors.append(f"data/{_f.name}: merged export committed to data/ \u2014 merged exports are build/ release artifacts only (V-37)")
if "organizations_US.csv" in ORG_SHARDS:
    warnings.append(f"organizations_US.csv holds {len(ORG_SHARDS['organizations_US.csv'][1])} residual rows \u2014 placement-review queue (V-38)")
# V-39..V-44 [v1.7] code dimension (SCHEMA SS2.4, SS4.16-SS4.18)
RC_FIELDS = ["ref_code_id", "code_system", "code_value", "code_title", "code_level",
             "vintage", "polymer_bound", "atlas_signal", "status", "notes"]
RM_FIELDS = ["map_id", "from_system", "from_code", "to_system", "to_code",
             "relation", "map_source", "notes"]
CA_FIELDS = ["assignment_id", "org_id", "code_system", "code_value", "role",
             "source_type", "source_name", "source_ref", "stated_title",
             "observed_date", "created_by", "notes"]
CODE_SYSTEMS = {"NAICS", "SIC", "CIP", "CPC", "HS", "OPENALEX"}
CODE_SOURCE_TYPES = {"company_disclosed", "government_filing", "directory_assigned", "researcher_inferred"}
# V-39 ref_codes structural
if rc_fields != RC_FIELDS:
    errors.append("ref_codes.csv: header does not match the SS4.16 field set (V-39)")
rc_ids, rc_pairs, rc_by_pair = set(), set(), {}
for i, r in enumerate(ref_codes, 2):
    rid = r["ref_code_id"]
    if not re.fullmatch(r"RC-\d{6}", rid or ""):
        errors.append(f"ref_codes.csv:{i} {rid} ref_code_id does not match RC-###### (V-39)")
    if rid in rc_ids:
        errors.append(f"ref_codes.csv:{i} {rid} duplicate ref_code_id (V-39)")
    rc_ids.add(rid)
    pair = (r["code_system"], r["code_value"])
    if pair in rc_pairs:
        errors.append(f"ref_codes.csv:{i} {rid} duplicate (code_system, code_value) pair {pair} (V-39)")
    rc_pairs.add(pair)
    rc_by_pair[pair] = r
    if r["code_system"] not in CODE_SYSTEMS:
        errors.append(f"ref_codes.csv:{i} {rid} code_system outside the enum (V-39)")
    for _fld in ("code_title", "code_level", "vintage"):
        if not (r.get(_fld) or "").strip():
            errors.append(f"ref_codes.csv:{i} {rid} {_fld} empty (V-39)")
    if r["polymer_bound"] not in ("true", "false"):
        errors.append(f"ref_codes.csv:{i} {rid} polymer_bound outside true/false (V-39)")
    if r["status"] not in ("active", "superseded"):
        errors.append(f"ref_codes.csv:{i} {rid} status outside active/superseded (V-39)")
    _sig = (r.get("atlas_signal") or "").strip()
    if _sig and r["code_system"] != "NAICS":
        errors.append(f"ref_codes.csv:{i} {rid} atlas_signal set on a non-NAICS row (V-39)")
    if _sig and _sig not in ("P", "S", "X"):
        errors.append(f"ref_codes.csv:{i} {rid} atlas_signal outside P/S/X (V-39)")
# V-40 ref_code_map structural + resolution
if rm_fields != RM_FIELDS:
    errors.append("ref_code_map.csv: header does not match the SS4.17 field set (V-40)")
rm_ids, rm_tuples = set(), set()
for i, r in enumerate(ref_code_map, 2):
    mid = r["map_id"]
    if not re.fullmatch(r"RM-\d{6}", mid or ""):
        errors.append(f"ref_code_map.csv:{i} {mid} map_id does not match RM-###### (V-40)")
    if mid in rm_ids:
        errors.append(f"ref_code_map.csv:{i} {mid} duplicate map_id (V-40)")
    rm_ids.add(mid)
    tup = (r["from_system"], r["from_code"], r["to_system"], r["to_code"])
    if tup in rm_tuples:
        errors.append(f"ref_code_map.csv:{i} {mid} duplicate map tuple (V-40)")
    rm_tuples.add(tup)
    if (r["from_system"], r["from_code"]) == (r["to_system"], r["to_code"]):
        errors.append(f"ref_code_map.csv:{i} {mid} self-map (from == to) (V-40)")
    for _end in ("from", "to"):
        if (r[f"{_end}_system"], r[f"{_end}_code"]) not in rc_by_pair:
            errors.append(f"ref_code_map.csv:{i} {mid} {_end} endpoint ({r[f'{_end}_system']}, {r[f'{_end}_code']}) does not resolve in ref_codes.csv (V-40)")
    if r["relation"] not in ("exact", "broader", "narrower", "partial_overlap"):
        errors.append(f"ref_code_map.csv:{i} {mid} relation outside the enum (V-40)")
    if not (r.get("map_source") or "").strip():
        errors.append(f"ref_code_map.csv:{i} {mid} map_source empty (V-40)")
# V-41 code_assignments structural + resolution
if ca_fields != CA_FIELDS:
    errors.append("code_assignments.csv: header does not match the SS4.18 field set (V-41)")
ORG_UNIVERSE = {r["org_id"] for r in orgs} | {r["org_id"] for r in eco}
ca_ids, ca_tuples, ca_primaries = set(), set(), set()
for i, r in enumerate(code_assignments, 2):
    aid = r["assignment_id"]
    if not re.fullmatch(r"CA-\d{6}", aid or ""):
        errors.append(f"code_assignments.csv:{i} {aid} assignment_id does not match CA-###### (V-41)")
    if aid in ca_ids:
        errors.append(f"code_assignments.csv:{i} {aid} duplicate assignment_id (V-41)")
    ca_ids.add(aid)
    if r["org_id"] not in ORG_UNIVERSE:
        errors.append(f"code_assignments.csv:{i} {aid} org_id {r['org_id']} does not resolve in organizations or ecosystem (V-41)")
    _pair = (r["code_system"], r["code_value"])
    if _pair not in rc_by_pair:
        errors.append(f"code_assignments.csv:{i} {aid} code {_pair} does not resolve in ref_codes.csv (V-41)")
    elif rc_by_pair[_pair]["status"] == "superseded":
        # Mint-time check in effect: a supersession pass annotates the
        # affected assignments in the same pass (owner ruling Q7,
        # 2026-10-30), so a live row in this state is an error the
        # superseding pass must resolve as it lands.
        errors.append(f"code_assignments.csv:{i} {aid} code {_pair} is superseded in ref_codes.csv (V-41)")
    if r["role"] not in ("primary", "secondary"):
        errors.append(f"code_assignments.csv:{i} {aid} role outside primary/secondary (V-41)")
    if r["role"] == "primary":
        _pk = (r["org_id"], r["code_system"])
        if _pk in ca_primaries:
            errors.append(f"code_assignments.csv:{i} {aid} second primary for (org, system) {_pk} - the SS4.18 grain rule (V-41)")
        ca_primaries.add(_pk)
    tup = (r["org_id"], r["code_system"], r["code_value"], r["role"])
    if tup in ca_tuples:
        errors.append(f"code_assignments.csv:{i} {aid} duplicate (org_id, code_system, code_value, role) tuple (V-41)")
    ca_tuples.add(tup)
    for _fld in ("source_name", "source_ref", "created_by"):
        if not (r.get(_fld) or "").strip():
            errors.append(f"code_assignments.csv:{i} {aid} {_fld} empty (V-41)")
    if not _is_date(r["observed_date"]) or r["observed_date"] > TODAY:
        errors.append(f"code_assignments.csv:{i} {aid} observed_date invalid or in the future (V-41)")
    # V-42 stated-not-inferred guard (provenance)
    if r["source_type"] not in CODE_SOURCE_TYPES:
        errors.append(f"code_assignments.csv:{i} {aid} source_type outside the SS2.1 enum (V-42)")
    if r["source_type"] == "researcher_inferred":
        errors.append(f"code_assignments.csv:{i} {aid} source_type researcher_inferred - this table records stated codes only (V-42, SS2.4)")
    if r["code_system"] == "SIC" and r["source_type"] not in ("company_disclosed", "government_filing"):
        errors.append(f"code_assignments.csv:{i} {aid} SIC assignment with source_type {r['source_type']} - at v1.7 birth SIC admits company_disclosed/government_filing only (V-42, SS4.18)")
    # V-43 concordance non-derivation tripwire
    for _fld in ("source_name", "source_ref"):
        _v = (r.get(_fld) or "").lower()
        if "ref_code_map" in _v or "concordance" in _v:
            errors.append(f"code_assignments.csv:{i} {aid} {_fld} names the concordance - an assignment's source is the stating source, never the concordance (V-43, SS2.4)")
# V-44 coverage visibility (warning, never blocks)
if code_assignments or ref_codes:
    _ca_orgs = {r["org_id"] for r in code_assignments}
    _by_sys = {}
    for r in code_assignments:
        _by_sys[r["code_system"]] = _by_sys.get(r["code_system"], 0) + 1
    _sys_txt = ", ".join(f"{k} {v}" for k, v in sorted(_by_sys.items())) or "none"
    _bound = {}
    for r in ref_codes:
        if r["polymer_bound"] == "true":
            _bound[r["code_system"]] = _bound.get(r["code_system"], 0) + 1
    _bound_txt = ", ".join(f"{k} {v}" for k, v in sorted(_bound.items())) or "none"
    warnings.append(f"code assignments: {len(code_assignments)} rows over {len(_ca_orgs)} orgs ({_sys_txt}); polymer-bound ref_codes by system: {_bound_txt} (V-44)")

# V-56 [2026-11-04, owner battery B-GUARDS] data files are LF-only (.gitattributes eol=lf). A CRLF file passed every
# other rule, but each later edit turned it into a whole-file diff.
for _p in sorted(DATA.glob("*.csv")):
    if b"\r\n" in _p.read_bytes():
        errors.append(f"{_p.name}: CRLF line endings; data files are LF-only (git add --renormalize) (V-56)")
# V-57 [2026-11-04, owner battery B-GUARDS] an organization HQ outside the USPS set must name its country. Otherwise it
# surfaces only as a V-35 placement mismatch that points at the wrong field.
for _fname, (_flds, _rows) in sorted(ORG_SHARDS.items()):
    for r in _rows:
        _st = (r.get("hq_state") or "").strip().upper()
        if _st and _st not in USPS_ALL and not (r.get("hq_country") or "").strip():
            errors.append(f"{_fname}: {r['org_id']} hq_state {_st!r} is not a USPS code and hq_country is empty (V-57)")

print("organizations shards: " + ", ".join(f"{fn[len('organizations_'):-4]} {len(rw)}" for fn, (_, rw) in sorted(ORG_SHARDS.items())) + f" ({len(orgs)} total)")
print("sites shards: " + ", ".join(f"{fn[len('sites_'):-4]} {len(rw)}" for fn, (_, rw) in sorted(SITE_SHARDS.items())) + f" ({len(sites)} total)")

for w in warnings:
    print(f"WARN  {w}")
for e in errors:
    print(f"ERROR {e}")
print(f"\n{len(orgs)} organizations, {len(sites)} sites, {len(eco)} ecosystem rows, "
      f"{len(links)} registry links, {len(members)} member rows, {len(people)} people rows, "
      f"{len(programs)} program rows, {len(events)} event series, "
      f"{len(evidence)} evidence rows, {len(relationships)} relationship rows, "
      f"{len(capabilities)} capability rows, {len(equipment)} equipment rows, {len(engagement)} engagement rows, {len(person_links)} person-identifier links, "
      f"{len(participation)} participation rows, "
      f"{len(ref_codes)} ref_codes, {len(ref_code_map)} code-map rows, "
      f"{len(code_assignments)} code assignments checked.")
if errors:
    print(f"FAILED with {len(errors)} error(s).")
    sys.exit(1)
print("OK — validation passed.")
