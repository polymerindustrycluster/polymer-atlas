#!/usr/bin/env python3
"""Static site generator for the Polymer Industry Atlas. Stdlib only.

Reads build/polymer-atlas.db (building it with scripts/build_sqlite.py when it
is missing) and writes a self-contained static site to build/site/:

    index.html            what the Atlas is, headline counts (unit + filter)
    directory.html        Northeast Ohio polymer companies (the "Find companies" page)
    skyline.html          the 3D skyline (the only page that loads three.js)
    map.html + sites.json Leaflet map of sites that carry coordinates
    search.html + orgs.json  client-side search over organizations/ecosystem
    counties/index.html, counties/<county>.html   Ohio county pages (PIC-18 first)
    orgs/<org_id>.html    one page per organization and ecosystem org
    style.css, shell.js, sortable.js, map.js, search.js

Every page, the three graph pages of build_graph.py, build_geo_graph.py and
build_events_3d.py included, is rendered by page() below: one header, five-item
menu, footer and stylesheet.

The CSVs in data/ stay canonical; this script only reads the generated SQLite
file and a reference CSV, and never touches data/. build/ is gitignored, so
nothing generated here is ever committed (AGENTS.md section 1).

Privacy (AGENTS.md section 6): only whitelisted public business fields are
rendered. Free-text `notes`, `created_by`, `pic_relevance` and other internal
columns are never written to a page. People appear only as name / role /
specialty / public profile URL, on their institution's page.

Usage:
    python3 scripts/build_site.py [--db PATH] [--out DIR] [--qcew CSV]
                                  [--rebuild-db] [--repo-url URL]
"""
import argparse
import base64
import hashlib
import importlib.util
import csv
import io
import datetime
import html
import json
import re
import shutil
import sqlite3
import subprocess
import sys
import urllib.parse
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_DB = ROOT / "build" / "polymer-atlas.db"
DEFAULT_OUT = ROOT / "build" / "site"
DEFAULT_QCEW = ROOT / "docs" / "denominators" / "qcew_county_polymer_ohio_pa_2023_2024.csv"
DEFAULT_REPO = "https://github.com/polymerindustrycluster/polymer-atlas"

# JavaScript libraries are vendored (scripts/assets/vendor/<lib>/, npm registry pins, see vendor_libs.py) and published at vendor/<lib>/.
VENDOR_LIBS = ("3d-force-graph", "d3", "graphology", "graphology-library", "leaflet", "sigma", "topojson-client")

sys.path.insert(0, str(Path(__file__).resolve().parent))
from regions import PIC18, JOBSOHIO_REGION  # noqa: E402  (AGENTS.md section 8)
import facts  # noqa: E402
import check_evidence_binding as gate  # noqa: E402  (SCHEMA 4.13 directory evidence)
import lab_finder  # noqa: E402  (SCHEMA 4.25)
import value_basis  # noqa: E402  (SCHEMA 4.24: per-value basis labels; withheld values never reach a page)
PIC12 = PIC18  # the reporting region: PIC-18 since the owner ruling of 2026-11-03 (name kept for callers)

RINGS = {
    "1": "Core Producers & Processors",
    "2": "Materials, Compounding & Formulated Polymers",
    "3": "Value Chain",
    "4": "Downstream OEMs & Heavy Users",
    "5": "Ecosystem",
}
RING_TESTS = {
    "1": "Physically transforms resin/rubber, or its headline product is plastic/rubber.",
    "2": "Sells a material whose functional ingredient is a polymer, resin or elastomer.",
    "3": "Tooling, machinery, distribution, recycling, testing/R&D serving polymer firms.",
    "4": "Passes 2 of 3: polymer volume/value, performance dependence, local decision-making.",
    "5": "Named polymer program, or generalist economic-development/workforce org for an in-scope geography.",
}
TIERS = {
    "A": ("Primary source", "company website, SEC / Ohio SOS / SAM.gov filing"),
    "B": ("Authoritative directory", "trade directory, association or economic-development directory, government dataset"),
    "C": ("Single secondary source", "one secondary source only"),
    "U": ("Unverified candidate", "not counted in headline totals"),
}
TIER_ORDER = ["A", "B", "C", "U"]
TOMBSTONE_STATUSES = {"acquired", "merged", "closed"}

NAICS3 = {
    "211": "Oil and gas extraction", "212": "Mining (except oil and gas)",
    "221": "Utilities", "237": "Heavy and civil engineering construction",
    "238": "Specialty trade contractors", "311": "Food manufacturing",
    "312": "Beverage and tobacco product manufacturing", "313": "Textile mills",
    "314": "Textile product mills", "315": "Apparel manufacturing",
    "316": "Leather and allied product manufacturing", "321": "Wood product manufacturing",
    "322": "Paper manufacturing", "323": "Printing and related support activities",
    "324": "Petroleum and coal products manufacturing", "325": "Chemical manufacturing",
    "326": "Plastics and rubber products manufacturing",
    "327": "Nonmetallic mineral product manufacturing", "331": "Primary metal manufacturing",
    "332": "Fabricated metal product manufacturing", "333": "Machinery manufacturing",
    "334": "Computer and electronic product manufacturing",
    "335": "Electrical equipment, appliance and component manufacturing",
    "336": "Transportation equipment manufacturing", "337": "Furniture and related product manufacturing",
    "339": "Miscellaneous manufacturing", "423": "Merchant wholesalers, durable goods",
    "424": "Merchant wholesalers, nondurable goods",
    "425": "Wholesale trade agents and brokers", "441": "Motor vehicle and parts dealers",
    "484": "Truck transportation", "488": "Support activities for transportation",
    "493": "Warehousing and storage", "512": "Motion picture and sound recording industries",
    "513": "Publishing industries", "541": "Professional, scientific and technical services",
    "551": "Management of companies and enterprises",
    "561": "Administrative and support services",
    "562": "Waste management and remediation services", "611": "Educational services",
    "621": "Ambulatory health care services", "622": "Hospitals",
    "811": "Repair and maintenance", "813": "Religious, grantmaking, civic, professional and similar organizations",
    "921": "Executive, legislative and general government",
}

SOURCE_CLASS_NOTE = ("Counts on this site always name their unit (organization rows, "
                     "site rows) and their filter. Site rows are physical establishments; "
                     "organization rows are parent organizations. They are never "
                     "interchangeable.")

# --------------------------------------------------------------------------
# small helpers


def esc(value):
    """HTML-escape any value (None -> empty string). Used on every field."""
    if value is None:
        return ""
    return html.escape(str(value), quote=True)


def fmt_int(n):
    return f"{n:,}"


def plural(n, one, many=None):
    """'1 site row', '2 site rows': a count with its unit, in the right number."""
    return f"{fmt_int(n)} {one if n == 1 else (many or one + 's')}"


def safe_id(value):
    """Filesystem/URL-safe page stem for a record id."""
    return re.sub(r"[^A-Za-z0-9_-]", "_", str(value))


def slug(value):
    return re.sub(r"[^a-z0-9]+", "-", str(value).lower()).strip("-")


# Display labels for controlled-vocabulary tokens whose underscore-to-space form reads badly ("corporation public", "assembly secondary
# ops"). Every key is a token of docs/SCHEMA.md (test_vocab_labels_are_schema_tokens); a label only restates the token, it adds no meaning
# and no new term. Research-specialty tokens have their own list, SPEC_LABELS, which vocab() also uses.
VOCAB_LABELS = {
    # entity, ownership and site type
    "corporation_private": "private corporation", "corporation_public": "public corporation", "llc": "LLC",
    "private_equity_portfolio": "private equity portfolio", "hq_and_plant": "headquarters and plant", "hq_only": "headquarters only",
    "other_specified_in_notes": "other (specified in the record's notes, which are not published)",
    "rd_center": "R&D center", "warehouse_distribution": "warehouse & distribution",
    # ecosystem organizations, programs, services
    "accelerator_incubator": "accelerator / incubator", "funder_capital": "funder / capital",
    "government_lab_agency": "government lab / agency", "nonprofit_rd_consortium": "nonprofit R&D consortium",
    "university_college": "university / college",
    "internships_coops": "internships & co-ops", "k12_cte_workforce": "K-12 CTE workforce",
    "licensing_tech_transfer": "licensing & tech transfer", "museum_education_outreach": "museum education & outreach",
    "rd_design_engineering": "R&D & design engineering", "rd_facilities_access": "R&D facilities access",
    "testing_characterization_access": "testing & characterization access",
    "training_seats_open_enrollment": "training seats (open enrollment)", "funding_capital": "funding (capital)",
    "funding_grants": "funding (grants)",
    # certifications
    "iso_9001": "ISO 9001", "iso_13485": "ISO 13485", "iso_14001": "ISO 14001", "iso_17025": "ISO 17025", "iso_45001": "ISO 45001",
    "iatf_16949": "IATF 16949", "ul_recognized": "UL recognized", "nsf_certified_products": "NSF certified products",
    "cleanroom_iso7": "cleanroom (ISO 7)", "cleanroom_iso8": "cleanroom (ISO 8)",
    # markets
    "automotive_oem": "automotive (OEM)", "automotive_aftermarket": "automotive (aftermarket)",
    "automotive_unspecified": "automotive (OEM or aftermarket not stated)", "aerospace_defense": "aerospace & defense",
    "pharmaceutical_biotech": "pharmaceutical & biotech", "construction_building_products": "construction & building products",
    "infrastructure_civil": "infrastructure & civil", "packaging_consumer": "packaging (consumer)",
    "packaging_industrial": "packaging (industrial)", "packaging_food_beverage": "packaging (food & beverage)",
    "energy_oil_gas": "energy (oil & gas)", "energy_renewables_battery": "energy (renewables & battery)",
    "electronics_electrical": "electronics & electrical", "telecom_datacom": "telecom & datacom",
    "consumer_goods_housewares": "consumer goods & housewares", "furniture_office": "furniture (office)",
    "lawn_garden_recreation": "lawn, garden & recreation", "toys_sporting_goods": "toys & sporting goods",
    "rv_powersports_trailers": "RV, powersports & trailers", "footwear_apparel": "footwear & apparel",
    "food_processing_foodservice": "food processing & foodservice", "water_wastewater": "water & wastewater",
    "medical_healthcare_general": "medical & healthcare (general)", "cosmetics_personal_care": "cosmetics & personal care",
    "chemical_mining_metals_processing": "chemicals, mining & metals processing", "tire_rubber_goods": "tires & rubber goods",
    "machinery_equipment": "machinery & equipment", "rail_transportation": "rail & transportation",
    # materials
    "acetal_pom": "acetal (POM)", "acrylic_pmma": "acrylic (PMMA)", "nylon_pa": "nylon (PA)", "polycarbonate_pc": "polycarbonate (PC)",
    "polystyrene_ps_hips": "polystyrene (PS, HIPS)", "natural_rubber_nr": "natural rubber (NR)", "neoprene_cr": "neoprene (CR)",
    "nitrile_nbr": "nitrile (NBR)", "viton_fkm": "Viton (FKM)", "peek_high_performance": "PEEK (high performance)",
    "foams_polymeric": "polymeric foams", "composites_thermoplastic": "composites (thermoplastic)",
    "composites_thermoset": "composites (thermoset)", "composites_unspecified": "composites (unspecified)",
    "thermoplastic_olefin_tpo": "thermoplastic olefin (TPO)", "melamine_urea_formaldehyde": "melamine / urea formaldehyde",
    "recycled_content_pcr_pir": "recycled content (PCR, PIR)", "polyester_vinyl_ester_resins": "polyester & vinyl ester resins",
    "inks_colorants_masterbatch": "inks, colorants & masterbatch",
    # processes
    "assembly_secondary_ops": "assembly / secondary operations", "die_cutting_converting": "die cutting / converting",
    "plastics_machining_cnc": "plastics machining (CNC)", "plastics_fabrication_welding": "plastics fabrication / welding",
    "ultrasonic_solvent_bonding": "ultrasonic / solvent bonding", "coating_applying": "coating (applying)",
    "coating_formulation": "coating formulation", "additive_manufacturing_polymer_production": "additive manufacturing (polymer production)",
    "adhesive_sealant_formulation": "adhesive / sealant formulation", "blow_molding_extrusion": "blow molding (extrusion)",
    "blow_molding_injection": "blow molding (injection)", "blow_molding_stretch": "blow molding (stretch)",
    "composites_compression_smc_bmc": "composites (compression, SMC/BMC)", "composites_filament_winding": "composites (filament winding)",
    "composites_prepreg_autoclave": "composites (prepreg, autoclave)", "composites_pultrusion": "composites (pultrusion)",
    "composites_spray_up": "composites (spray-up)", "compounding_unspecified": "compounding (unspecified)",
    "extrusion_pipe_tube": "extrusion (pipe / tube)", "extrusion_profile": "extrusion (profile)", "extrusion_sheet": "extrusion (sheet)",
    "extrusion_unspecified": "extrusion (unspecified)", "extrusion_wire_cable_coating": "extrusion (wire / cable coating)",
    "fabrication_unspecified": "fabrication (unspecified)", "foam_molding_bead": "foam molding (bead)",
    "foam_molding_structural": "foam molding (structural)", "foam_production_unspecified": "foam production (unspecified)",
    "hose_belting_manufacturing": "hose / belting manufacturing", "injection_molding_lsr_silicone": "injection molding (LSR silicone)",
    "injection_molding_micro": "injection molding (micro)", "molding_unspecified": "molding (unspecified)",
    "pigment_colorant_dispersion": "pigment / colorant dispersion", "potting_encapsulation_casting": "potting, encapsulation / casting",
    "pulverizing_grinding_resin": "pulverizing / grinding (resin)", "recycling_chemical_pyrolysis": "recycling (chemical, pyrolysis)",
    "recycling_chemical_solvolysis": "recycling (chemical, solvolysis)", "recycling_mechanical": "recycling (mechanical)",
    "recycling_recovery": "recycling / recovery", "recycling_unspecified": "recycling (unspecified)",
    "regrind_pelletizing": "regrind / pelletizing", "rubber_molding_compression": "rubber molding (compression)",
    "rubber_molding_transfer": "rubber molding (transfer)", "rubber_molding_unspecified": "rubber molding (unspecified)",
    "service_repair": "service / repair", "thermoforming_pressure": "thermoforming (pressure)",
    "thermoforming_unspecified": "thermoforming (unspecified)", "tooling_mold_die": "tooling, mold / die",
    "tooling_repair_maintenance": "tooling repair / maintenance", "two_shot_molding": "two-shot molding",
    "vulcanization_curing_services": "vulcanization / curing services", "latex_dipping_foaming": "latex dipping / foaming",
    "rubber_mixing_compounding": "rubber mixing / compounding", "mold_tool_making": "mold / tool making",
    "compounding_extrusion": "compounding / extrusion", "printing_decorating_plastics": "printing / decorating plastics",
}


def vocab_label(token):
    t = token.strip()
    return VOCAB_LABELS.get(t) or SPEC_LABELS.get(t) or t.replace("_", " ")


def vocab(value):
    """Controlled-vocabulary multi-value field -> readable text (still unescaped)."""
    if not value:
        return ""
    return ", ".join(vocab_label(v) for v in str(value).split(";") if v.strip())


def nonempty(value):
    return value is not None and str(value).strip() != ""


URL_RE = re.compile(r"https?://[^\s<>\"')\]]+")


# Free text from source strings and evidence rows (claim text, notes, citations) is never published: it can quote a scraped
# page or name a person, and no pattern filter makes free text safe. Pages show structured fields and the source links only.
def embeds_email(url):
    """True if the URL carries an email address, literally or percent-encoded (mail=a%40b.example, even encoded twice)."""
    u = str(url or "")
    for _ in range(4):
        if "@" in u:
            return True
        d = urllib.parse.unquote(u)
        if d == u:
            return False
        u = d
    return "@" in u


def public_url(url):
    """An http(s) link that is not an email address or a personal profile page."""
    return bool(safe_href(url)) and not embeds_email(url) and not re.search(r"linkedin\.com/(in|pub)/", url, re.I)


# Private staging material: a path under staging/, workshop/, working/ or internal/ (a bare word like "workshop" is ordinary text), or the CRM folders by their file names (crm-export, crm-crossref, pic-member-list).
# A citation of PIC's public member list ("Public PIC member list", with spaces) is a public source and stays.
STAGING_RE = re.compile(r"\b(?:staging|workshop|working|internal)/|crm[-_ ]?(?:export|crossref)|pic[-_]member[-_]list", re.I)


def source_entries(text):
    """A source string split into its entries (';' followed by a space or line break), each marked public or not. An entry that names the
    private PIC CRM or a staging/workshop path is never public: neither its text nor a URL inside it is published."""
    out = []
    for e in re.split(r";\s+|\n", str(text or "")):
        if e.strip():
            out.append((e, not (CRM_RE.search(e) or STAGING_RE.search(URL_RE.sub(" ", e)))))   # a path marker counts in the label, not inside a public URL
    return out


def omitted_sources(text):
    return sum(1 for _, ok in source_entries(text) if not ok)


def source_urls(text):
    """Distinct public URLs in the public entries of a source string, in order: the only part of a citation the site shows."""
    seen = []
    for entry, ok in source_entries(text):
        if not ok:
            continue
        for m in URL_RE.finditer(entry):
            u = m.group(0).rstrip(".,;:")
            if public_url(u) and u not in seen:
                seen.append(u)
    return seen


def url_links(urls):
    return " ".join(f'<a href="{esc(u)}" rel="noopener nofollow">{esc(u)}</a>' for u in urls)


CRM_RE = re.compile(r"\bCRM\b", re.I)


# Words that name a PR, pass, lane, packet, builder or owner decision in free text: the leak scan of the blind audits, copied from
# tasks/blind-audit-11-2026-11-17/sample.py (test_internal_wording_filter_is_the_blind_audit_scan fails if the two drift apart).
# It also hits ordinary text now and then ("Council Bluffs"); a description it hits is withheld, never half-shown.
INTERNAL_RE = re.compile(r'#\d+|\bEVD-\d+|\bPR\b|pull request|\bpass[- ]?\d*\b|packet|(?-i:\blanes?\b|\bLanes? [A-Z0-9]{2,}\b)|\bwave\b|integration pass|integrator|codex|claude|grok|gemini|spaghetti|\bmuse\b|\bowner\b|\brulings?\b|battery|council|refut|\bminted\b|staging|banked|\bnotes?\b|created_by|tier[ _]?effect|supports_[ABCU]', re.I)


TEMP_ID_RE = re.compile(r"NEW:[A-Z]+-\d+")   # a temporary record id from a build pass, as in "(NEW:MJ-07)" or "(NEW:A-12)"
TEMP_ANY_RE = re.compile(r"\bNEW(?:SITE)?:")        # a temporary record id in any shape (NEW:P66, NEW:L6-08, NEWSITE:...): the all-notes repair's own test

# Build-pass prose that INTERNAL_RE (a copy of the blind-audit scan) does not name: words that narrate how a record was verified, not
# what the company is. One list, so the site pages, graph.json, map-network.json and the release all withhold the same descriptions.
# Families: the staged record under review, the evidence ladder, queue/retry/settling bookkeeping, verification timing and crawl
# words, fetch and HTTP status words, the verification tier, workflow verdict words, and a source site "opened".
# A description it hits is withheld whole, never half-shown. Where an ordinary use of a word must pass, PROSE_ALLOW says why.
BUILD_PROSE_RE = re.compile(
    r"\bstaged\b|\brungs?\b|ladder rungs?|unchanged \(verified|browser_open|retry recovered|\bre-?queue[ds]?\b"
    r"|\bsettl(?:es|ed)\b|settling (?:facts?|primary|witness|legs?|sources?|evidence)|still_uncertain|\bchanged \(was|\bwitness\w*"
    r"|\bcrawl(?:ed|s|ing)?\b|\bverif(?:y|ies|ied|ying|ication)\b"
    r"|\bfetch\w*|\bre-?fetch\w*|\bHTTP [1-5]\d\d\b|\bthis session\b|\bavailability signal\b|\bbot-?walled\b"
    r"|\bretr(?:y|ied|ies)\b|\bverdict\w*|\bprior (?:fact|pass|row|record)\b|\bthis (?:row|record|pass|batch)\b"
    r"|\btiers? (?:[ABCU]\b|at\b|held|stays|kept)|\bcapping tier\b|\bheld at [ABCU]\b|\bTODO\b|\bTBD\b"
    r"|(?-i:\bCheck RUN\b|\bADDR_ONLY\b|\bBRIEF\b|\bPOSITIVE\b|\bDECISIVE\b)|\bmatcher\b|\bRing [1-5]\b|\bdistribution screen\b|\bcoded (?:as|on|distribution|manufactur)\w*|\b(?:distribution|manufacturing)-coded\b"
    r"|\bcandidate (?:address|city|suite|street|domain|name|\d)|\bCurrency is\b"
    r"|(?-i:\b[A-Z]{3,}_[A-Z_]{3,}\b)|\bexclusion list\b|\bW\d{1,2}-\d+\b|\bcached copy\b|\bno own site found\b|\bown (?:site|domain|website) (?:is )?live\b|\bprogram row\b"
    r"|\bdated primary\b|\bprimary/strong\b|strong[- ]directory|\bin full\b|\bpasses? the Ring \d|\bcarried at\b"
    r"|\bW\d{1,2}-[A-Z]{2}-\d+\b|\bopened \d{4}-\d{2}-\d{2}|\(live, opened\b|\bheld\b|(?-i:\bUNCHANGED\b|\bCHANGED\b|\bVERIFIED\b)"
    r"|\b(?:site|website|page|pages|catalog|footer|domain|homepage)(?: \([^)]*\))?(?: was| were)? opened\b|\bopened in full\b|\(opened(?: in full)?\)",
    re.I)

# Words that may narrate process, checked as a wider net than the list above: a description with one of these that is neither
# withheld nor covered by PROSE_ALLOW (with its reason) fails test_every_process_word_is_withheld_or_allowed, so the list is
# extended once, here, instead of one review at a time.
PROCESS_WATCH_RE = re.compile(
    r"\bcrawl|\bverif|\bfetch|\bopened\b|\btiers?\b|\bwitness|\bsettl|\baudit\b|\bcarried\b|\bheld\b|\bretr(?:y|ied|ies)\b|\bqueue"
    r"|\blanes?\b|\bpass(?:es)?\b|\bpackets?\b|\bverdict|\bTODO|\bTBD|\bin full\b|\bprior\b|\bsession\b|\bflagged?\b|\bunresolved\b"
    r"|\bduplicate|\bdisposition\b|\bladder\b|\bstag(?:ed|ing)\b|\brungs?\b"
    r"|\bring [1-5]\b|\bcandidate\b|\bcoded\b|\bmatcher\b|\bcheck run\b|\bsuperseded\b|(?-i:\bBRIEF\b)|\bB\d\b", re.I)

# Ordinary uses of those words that must pass, each with its reason. A span listed here is removed before either test runs.
PROSE_ALLOW = [
    (re.compile(r"\bexpert witness\b", re.I), "a legal-consulting service, not a verification witness"),
    (re.compile(r"\bThomas Verified\b"), "the name of a supplier-directory program"),
    (re.compile(r"\bTier[ -][1-3]\b"), "an automotive supplier tier, an industry term"),
    (re.compile(r"\b[A-Z][a-z]+ Lane\b"), "a street name"),
    (re.compile(r"\b(?:privately|publicly|closely) held\b", re.I), "a type of ownership"),
    (re.compile(r"\bcarried (?:in the FRS record|in its place listing|verbatim in company-submitted profiles)\b|\bdirectory-carried\b"),
     "names the listing or record that states the fact (source attribution)"),
    (re.compile(r"\bopened(?: its| in(?! full)(?: \d{4})?| \d{4}(?!-)| [A-Z][a-z]+\.? \d{4}|,)|\b(?:plant|factory|facility|line|center|centre|site) opened (?=in\b|\d{4}|[A-Z][a-z]{2,8}\.? \d{4}|,|\.)"),
     "a company opened a plant, site or center (business history)"),
    (re.compile(r"OSHA inspection[^()]{0,60}\(opened [^)]*\)|\(opened (?:Dec|Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov) \d"),
     "the date a government inspection was opened"),
    (re.compile(r"\bLane(?: Enterprises|'s| manufactures)|\bTier[ -]one\b"), "a company name; a supplier tier"),
    (re.compile(r"\baudit 20\d\d-\d\d-\d\d\b"), "the date of a certification audit that the certificate states"),
]


def without_allowed(text):
    t = str(text or "")
    for rx, _ in PROSE_ALLOW:
        t = rx.sub(" ", t)
    return t


def unclassified_process_words(text):
    """Watch-list words in a description that is shown (not withheld) and not covered by PROSE_ALLOW."""
    if internal_wording(text):
        return []
    return [m.group(0) for m in PROCESS_WATCH_RE.finditer(without_allowed(text))]


def prose_wording(text):
    """Build and review prose without the blind-audit word scan (which hits "#1" in an endowed chair and a company called Gemini)."""
    t = str(text or "")
    return bool(CRM_RE.search(t) or BUILD_PROSE_RE.search(without_allowed(t)) or TEMP_ID_RE.search(t) or TEMP_ANY_RE.search(t))


def internal_wording(text):
    t = str(text or "")
    return bool(INTERNAL_RE.search(t) or prose_wording(t))


def release_withheld(table, field, value):
    """True if the downloadable release must not carry this cell: a description the site withholds (internal_wording), a researcher role line
    the site replaces with the vocabulary role (role_withheld), or a temporary
    record id of any shape in any text cell. Organization and site capability notes
    also use the build-prose lexicon."""
    if not value:
        return False
    if table in {"organizations", "sites"} and field in {"processes_other_note", "materials_other_note"}:
        return prose_wording(value)
    return bool(TEMP_ANY_RE.search(value)) or (field == "description_1line" and internal_wording(value)) or (field == "role_as_published" and role_withheld(value))


def lede(text):
    """Description paragraph; text that refers to the private PIC CRM or carries build and review wording is withheld."""
    if not nonempty(text):
        return ""
    if internal_wording(text):
        return ('<p class="muted">The one-line description is withheld from this view because it may refer to '
                "internal material; see the repository CSV.</p>")
    return f'<p class="lede">{esc(text)}</p>'


def source_list(sources):
    urls = source_urls(sources)
    n = omitted_sources(sources)
    left_out = (f'<p class="small muted">{plural(n, "source entry", "source entries")} left out of this view because '
                f'{"it refers" if n == 1 else "they refer"} to internal material; the repository CSV keeps the full text.</p>') if n else ""
    if not urls:
        return '<p class="muted">No source link recorded.</p>' + left_out
    return '<ul class="sources">' + "".join(f"<li>{url_links([u])}</li>" for u in urls) + "</ul>" + left_out


def safe_href(url):
    """Return the url only if it is an http(s) URL (never javascript: etc.)."""
    if nonempty(url) and re.match(r"^https?://", str(url).strip(), re.I) and not embeds_email(url):
        return str(url).strip()
    return None


def ext_link(url, text=None):
    if text is None and str(url or "").strip() == "none_found":   # the data's marker for "looked, found no website"
        return "No website found"
    # Some profile website fields list two addresses. Neither is designated primary.
    if len(re.findall(r"https?://", str(url or ""), re.I)) > 1:
        links = re.split(r"\s*;\s*(?=https?://)", url.strip(), flags=re.I)
        if all(public_url(u) and len(re.findall(r"https?://", u, re.I)) == 1 and not re.search(r"\s", u)
               for u in links):
            return url_links(links)
        return "Multiple addresses recorded. Check the source before visiting."
    if embeds_email(url):
        return "Website withheld"
    href = safe_href(url)
    if not href:
        return esc(text if text is not None else url)
    return f'<a href="{esc(href)}" rel="noopener nofollow">{esc(text if text is not None else href)}</a>'


def ring_badge(ring, inherited=False):
    if not nonempty(ring):
        return '<span class="badge ring-x" title="Ring not recorded">Ring n/a</span>'
    r = str(ring)
    title = RINGS.get(r, "")
    star = '<abbr title="Site ring not recorded; shown from the parent organization record">*</abbr>' if inherited else ""
    return f'<span class="badge ring-{esc(r)}" title="{esc(title)}">Ring {esc(r)}</span>{star}'


def tier_badge(tier):
    if not nonempty(tier):
        return '<span class="badge tier-x">n/a</span>'
    t = str(tier)
    title = TIERS.get(t, ("", ""))[0]
    return f'<span class="badge tier-{esc(t)}" title="{esc(title)}">Tier {esc(t)}</span>'


def status_badge(status):
    if not nonempty(status):
        return ""
    cls = "ok" if status == "active" else "warn"
    return f'<span class="badge status-{cls}">{esc(str(status).replace("_", " "))}</span>'


def naics_label(code, ref_titles=None):
    code = str(code or "")
    if ref_titles and code in ref_titles:
        return ref_titles[code]
    return NAICS3.get(code[:3], "") if len(code) == 3 else ""


# --------------------------------------------------------------------------
# data loading


def table_exists(con, name):
    return con.execute("SELECT 1 FROM sqlite_master WHERE name=? AND type IN ('table','view')",
                       (name,)).fetchone() is not None


def rows_of(con, name):
    """All rows of a table as plain dicts ([] if the table does not exist)."""
    if not table_exists(con, name):
        return []
    cur = con.execute(f'SELECT * FROM "{name}"')
    cols = [d[0] for d in cur.description]
    return [dict(zip(cols, r)) for r in cur.fetchall()]


# A site held more than once keeps its other rows, marked closed, each with a note that names the row that counts. The site itself runs.
REPEAT_OF = re.compile(r"(?i)(?<!not )(?<!not a )(?:duplicate(?: site row)?[ _]of|(?:folded|merged) into|same (?:facility|single \w+ establishment) as|surviving site record is) (SITE-\d{6})")


class Atlas:
    """In-memory view of the tables the site needs."""

    def __init__(self, con):
        self.orgs = {r["org_id"]: r for r in rows_of(con, "organizations")}
        self.eco = {r["org_id"]: r for r in rows_of(con, "ecosystem")}
        self.sites = rows_of(con, "sites")
        self.capabilities = rows_of(con, "site_capabilities")
        # [v1.20.1] SCHEMA 4.24: a value whose basis is not_found_pending_refetch is withheld from every page; the label of
        # each other value shows beside it. The record tables are untouched: only this in-memory copy loses the value.
        self.basis = {(r["record_table"], r["record_id"], r["field"], r["value"]): r["basis"] for r in rows_of(con, "value_basis")}
        withheld = {k for k, b in self.basis.items() if b == value_basis.WITHHELD}
        value_basis.strip_withheld(self.orgs.values(), "organizations", "org_id", withheld)
        value_basis.strip_withheld(self.sites, "sites", "site_id", withheld)
        self.programs = rows_of(con, "programs")
        self.people = rows_of(con, "people")
        # [v1.9] equipment (SCHEMA 4.19) and people engagement (4.20); live rows only (no withdrawn_date)
        self.equipment_by_host = defaultdict(list)
        self.equipment_all = {}   # live and withdrawn, for reference checks
        for r in rows_of(con, "equipment"):
            self.equipment_all[r["equipment_id"]] = r
            if not (r.get("withdrawn_date") or "").strip():
                self.equipment_by_host[r.get("host_org_id")].append(r)
        self.engagement_by_person = defaultdict(list)
        for r in rows_of(con, "people_engagement"):
            if not (r.get("withdrawn_date") or "").strip():
                self.engagement_by_person[r.get("person_id")].append(r)
        self.rels = rows_of(con, "relationships")
        self.evidence = defaultdict(list)   # (record_table, record_id) -> evidence rows (SCHEMA 4.13)
        for r in rows_of(con, "evidence"):
            self.evidence[(r.get("record_table"), r.get("record_id"))].append(r)
        self.office_captures = [r for r in rows_of(con, "archive_links") if r.get("evidence_id") == OFFICE_WITNESS]
        self.ref_titles = {r["code_value"]: r["code_title"] for r in rows_of(con, "ref_codes")
                           if r.get("code_system") == "NAICS" and r.get("code_value")}
        self.site_by_id = {s["site_id"]: s for s in self.sites}
        self.sites_by_org = defaultdict(list)
        for s in self.sites:
            self.sites_by_org[s["org_id"]].append(s)
            s["_ring"], s["_ring_inherited"] = self.effective_ring(s)
        self.children = defaultdict(list)
        for o in self.orgs.values():
            if nonempty(o.get("parent_org_id")):
                self.children[o["parent_org_id"]].append(o)
        self.programs_by_inst = defaultdict(list)
        for p in self.programs:
            self.programs_by_inst[p.get("institution_org_id")].append(p)
        self.people_by_inst = defaultdict(list)
        for p in self.people:
            self.people_by_inst[p.get("institution_org_id")].append(p)
        self.merged_into = {}
        for r in self.rels:
            if r.get("relationship_type") == "merged_into":
                self.merged_into[r["from_org_id"]] = r["to_org_id"]
        raw = load_labs(con)   # Lab Finder tables (None on a database that predates them)
        self.labs = lab_entries(self, raw) if raw else None

    def label_of(self, table, rid, field, token):
        return value_basis.LABELS.get(self.basis.get((table, rid, field, token), ""), "")

    def best_labels(self, field, tokens, origins):
        """{token: label} where a token has several supplying records: the strongest basis among them."""
        out = {}
        for t in tokens:
            kinds = [self.basis.get((tb, rid, field, t)) for tb, rid in origins]
            best = max((k for k in kinds if k in value_basis.RANK), key=value_basis.RANK.get, default=None)
            if best:
                out[t] = value_basis.LABELS[best]
        return out

    def labelled(self, table, rid, field, value):
        """A multi-value cell as html: each token's readable name, then its basis label where one exists."""
        return ", ".join(esc(vocab_label(t)) + (f' <span class="muted small">({esc(self.label_of(table, rid, field, t))})</span>'
                                                 if self.label_of(table, rid, field, t) else "")
                         for t in vals(value))

    def effective_ring(self, site):
        if nonempty(site.get("ring_primary")):
            return str(site["ring_primary"]), False
        parent = self.orgs.get(site["org_id"])
        if parent and nonempty(parent.get("ring_primary")):
            return str(parent["ring_primary"]), True
        if site["org_id"] in self.eco:
            return "5", True
        return None, False

    def name_of(self, org_id):
        if org_id in self.orgs:
            return self.orgs[org_id]["legal_name"]
        if org_id in self.eco:
            return self.eco[org_id]["legal_name"]
        return None

    def held_as(self, site):
        """The row that counts, when this one is a retired repeat of the same site; otherwise None."""
        seen, found = {site["site_id"]}, None
        while site.get("operating_status") == "closed" and (m := REPEAT_OF.search(site.get("notes") or "")):
            site = self.site_by_id.get(m[1])
            if site is None or site["site_id"] in seen:
                return None
            seen.add(site["site_id"])
            found = site
        return found

    def org_link(self, org_id, orgs_dir=""):
        """Link to an organization/ecosystem page if the record is held.
        orgs_dir is the relative path to the orgs/ folder ('' from inside it,
        '../orgs/' from counties/)."""
        name = self.name_of(org_id)
        if name is None:
            return esc(org_id)
        return f'<a href="{orgs_dir}{esc(safe_id(org_id))}.html">{esc(name)}</a>'


def load_qcew(path):
    """{county name: row} for Ohio, 2023, private (own_code 5), NAICS 326."""
    out = {}
    if not path or not Path(path).exists():
        return out
    with open(path, newline="", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            if (r["year"] == "2023" and r["industry_code"] == "326" and r["own_code"] == "5"
                    and r["area_title"].endswith(", Ohio") and r["area_title"].count(" County") == 1):
                out[r["area_title"].split(" County")[0]] = r
    return out


def git_info(repo_root):
    """Short sha, commit date and dirty flag for the 'as of' line."""
    def run(*args):
        try:
            return subprocess.run(["git", "-C", str(repo_root), *args], capture_output=True,
                                  text=True, timeout=20, check=True).stdout.strip()
        except Exception:
            return ""
    sha = run("rev-parse", "--short", "HEAD")
    if not sha:
        return {"sha": "unknown", "date": "unknown", "dirty": False}
    return {"sha": sha, "date": run("log", "-1", "--format=%cs") or "unknown",
            "dirty": bool(facts.changes(repo_root))}


# --------------------------------------------------------------------------
# page layout

# The five main destinations (owner ruling 2026-11-23) and a separate strip for the five views.
NAV = [("directory", "Find companies", "directory.html"), ("map", "Map", "map.html"), ("counties", "Counties", "counties/index.html"),
       ("experts", "Research & programs", "experts.html"), ("about", "About the data", "index.html#method")]
VIEWS = [("map", "Street map", "map.html"), ("geo", "Map + network", "graph/map.html"), ("graph", "Industry graph", "graph/index.html"),
         ("shows", "Trade shows", "graph/events.html"), ("sky", "3D skyline", "skyline.html")]
# Fonts and three.js are self-hosted (copied from scripts/assets/ into the site) so the site keeps
# its rule of no third-party requests outside the street map (test_external_requests_only_on_map_page).
FONT_FILES = ["lato-400-latin", "lato-700-latin"]
THREE_JS = "vendor/three.min.js"
EVIDENCE_ROOM_URL = "https://polymerindustrycluster.github.io/evidence-room/"
PIC_OPEN_URL = "https://polymerindustrycluster.github.io/"
SITE_URL = "https://polymerindustrycluster.github.io/polymer-atlas/"   # absolute base for social-preview images and the 404 page


class Ctx:
    def __init__(self, atlas, qcew, git, repo_url, built_on, db_date):
        self.atlas, self.qcew, self.git, self.repo_url = atlas, qcew, git, repo_url
        self.built_on, self.db_date = built_on, db_date
        self.labs = atlas.labs if atlas else None   # the recovery page builds a Ctx with no atlas
        self.lab_hosts = lab_host_counts(self.labs) if self.labs else None

    def asof(self):
        g = self.git
        dirty = " plus uncommitted local data changes" if g["dirty"] else ""
        built = f"database built {esc(self.db_date)}; " if self.db_date else ""
        return (f"Repository commit {esc(g['sha'])} ({esc(g['date'])}){dirty}; "
                f"{built}site generated {esc(self.built_on)}.")


def page(ctx, title, body, root="", active="", description="", head_extra="", scripts="", main_class="wrap", main_attrs=""):
    """The one shell every built page goes through, the graph pages included (build_graph.py and friends import this).
    root: path from the page to the site root; main_class "viz" makes <main> a full-width stage for the explorers."""
    def links(items):
        return "".join(
            '<li><a href="%s%s"%s>%s</a></li>' % (root, href, ' aria-current="page"' if key == active else "", esc(label))
            for key, label, href in items)

    # On phones the five views are always in reach on home and within the views themselves.
    direct = active == "index" or any(key == active for key, _, _ in VIEWS)
    controls = "site-nav" if direct else "site-nav view-nav"
    # Before any asset loads, including on a bad path or a bookmark with saved filters.
    referrer = '<meta name="referrer" content="no-referrer">\n' if active in ("directory", "search", "counties", "recovery") else ""
    desc = esc(description or "Public, source-backed database of the US polymer, plastics and rubber industry.")
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<meta name="color-scheme" content="light dark">
<meta name="description" content="{desc}">
<title>{esc(title) + " | Polymer Industry Atlas" if title != "Home" else "Polymer Industry Atlas"}</title>
{referrer}<link rel="icon" href="{root}favicon.svg" type="image/svg+xml">
<meta property="og:site_name" content="Polymer Industry Atlas">
<meta property="og:title" content="{esc(title if title != "Home" else "Polymer Industry Atlas")}">
<meta property="og:description" content="{desc}">
<meta property="og:type" content="website">
<meta property="og:image" content="{SITE_URL}og-image.jpg">
<meta name="twitter:card" content="summary_large_image">
<link rel="preload" href="{root}fonts/lato-400-latin.woff2" as="font" type="font/woff2" crossorigin>
<link rel="preload" href="{root}fonts/lato-700-latin.woff2" as="font" type="font/woff2" crossorigin>
<link rel="stylesheet" href="{root}style.css">
{head_extra}
</head>
<body>
<a class="skip" href="#main">Skip to main content</a>
<header class="site-header">
<div class="wrap">
<a class="brand" href="{root}index.html"><img src="{root}brand/pic-mark-white.svg" alt="" width="30" height="30">Polymer Industry Atlas</a>
<button class="menu-btn" type="button" aria-expanded="false" aria-controls="{controls}" hidden>Menu</button>
<nav id="site-nav" aria-label="Main"><ul>{links(NAV)}</ul></nav>
</div>
</header>
<nav class="views" aria-label="Views" id="view-nav"{'' if direct else ' data-in-menu'}><div class="wrap"><ul>{links(VIEWS)}</ul></div></nav>
<main id="main" class="{main_class}" tabindex="-1"{main_attrs}>
{body}
</main>
<footer class="site-footer">
<div class="wrap">
<div class="footer-info">
<div class="footer-brand"><img src="{root}brand/pic-logo-white-no-tagline.svg" alt="Polymer Industry Cluster" width="105" height="56">
<span>The Polymer Industry Atlas is a public data project of the Polymer Industry Cluster (PIC), powered by the Greater Akron Chamber.</span></div>
<div class="downloads"><a href="{root}directory.csv">This site’s Northeast Ohio directory (CSV)</a><br>
All regional rows · <a href="https://creativecommons.org/licenses/by-nc/4.0/" rel="noopener">CC BY-NC 4.0</a></div>
<div class="downloads"><a href="{esc(ctx.repo_url)}/releases/latest" rel="noopener">Dated release on GitHub</a><br>
It may be older than this site. Check its date and license.</div>
</div>
<p class="flinks"><a href="{esc(ctx.repo_url)}" rel="noopener">Source &amp; data</a>
<a href="{EVIDENCE_ROOM_URL}" rel="noopener">Evidence Room</a> <a href="{PIC_OPEN_URL}" rel="noopener">PIC Open</a></p>
<p class="muted">{ctx.asof()}</p>
<p class="muted">Coordinates are reference data, never evidence. A missing figure is not a zero.
Counts here are database rows, not industry totals.</p>
</div>
</footer>
<script src="{root}shell.js" defer></script>
<script src="{root}sortable.js" defer></script>
{scripts}
</body>
</html>
"""


EXPLORER_JS = r"""(function () {
  'use strict';
  // The graph, map + network and trade-show pages: on a screen 720 px or wider, load the page's libraries (data-libs, in order) and
  // then its script (data-boot); below that the page shows its plain summary and loads none of them. If the window later grows past
  // 720 px (a rotated tablet, a resized window) the same load happens then, once.
  var main = document.getElementById('main');
  if (!main || !main.hasAttribute('data-boot')) return;
  var narrow = matchMedia('(max-width: 719.98px)'), started = false;
  function boot() {
    if (started) return; started = true;
    var urls = (main.getAttribute('data-libs') || '').split(' ').filter(Boolean).concat(main.getAttribute('data-boot'));
    urls.forEach(function (u) {
      var s = document.createElement('script'); s.src = u; s.async = false;   // async = false: run in the order listed
      s.onerror = function () { var st = document.getElementById('stage'); if (st) st.textContent = 'Could not load ' + u + '.'; };
      document.head.appendChild(s);
    });
  }
  if (!narrow.matches) boot();
  else narrow.addEventListener('change', function (e) { if (!e.matches) boot(); });
})();
"""


SHELL_JS = r"""(function () {
  'use strict';
  // Folds: <details data-fold> is open in the HTML (no JavaScript, desktop) and starts closed on a phone, as the directory's counts do.
  var folds = document.querySelectorAll('details[data-fold]'), narrow = matchMedia('(max-width: 719.98px)');
  // The element the address points at and the folds that hold it: its own <details> and the ones around it, else the fold a target section holds (#browse).
  window.atlasHashFolds = function () {
    var id = '', el, s, d, out = [];
    try { id = decodeURIComponent(location.hash.slice(1)); } catch (x) {}
    el = id && document.getElementById(id); s = el && el.closest('section');
    d = el && (el.tagName === 'DETAILS' ? el : el.closest('details') || (s && s.querySelector(':scope > details[data-fold]')));
    for (; d; d = d.parentElement && d.parentElement.closest('details')) out.push(d);
    return { el: el, folds: out };
  };
  function setFolds(open) { Array.prototype.forEach.call(folds, function (d) { d.open = open; }); }
  if (narrow.matches) setFolds(false);
  // A phone turned sideways opens every fold (a hidden summary must not leave one shut); turned back, the folds close again, except those the address points into.
  narrow.addEventListener('change', function (e) {
    setFolds(!e.matches);
    if (e.matches) window.atlasHashFolds().folds.forEach(function (d) { d.open = true; });
  });
  // Only the page's own controls can change its search parameters. Keep the path and fragment.
  function searchUrl(values, hash) {
    var url = new URL(location.href);
    if (hash !== undefined) { url.search = ''; url.hash = hash; }
    Object.keys(values).forEach(function (key) {
      if (values[key]) url.searchParams.set(key, values[key]);
      else url.searchParams.delete(key);
    });
    return url;
  }
  window.atlasUpdate = function (values) {
    var url = searchUrl(values);
    if (url.href !== location.href) history.replaceState(null, '', url);
  };
  // Copy only this list's selections. Leave unrelated parameters and other tables' searches in the tab.
  window.atlasCopy = async function (msg, values, hash) {
    var link = values ? searchUrl(values, hash).href : location.href;
    try {
      await navigator.clipboard.writeText(link);
      msg.textContent = 'Link copied';
      setTimeout(function () { msg.textContent = ''; }, 2500);
    } catch (e) {
      var box = document.createElement('input');
      box.readOnly = true; box.value = link; box.setAttribute('aria-label', 'Copy this link');
      msg.replaceChildren(box); box.select();
    }
  };
  // The HTML and its index must come from the same build, even during a deployment.
  window.atlasLoadIndex = function (file, status, results, draw) {
    var retry = document.getElementById('retry'), loading = status.textContent;
    async function load() {
      retry.hidden = true;
      status.textContent = loading;
      try {
        var integrity = status.dataset.integrity;
        if (!integrity) throw new Error();
        var response = await fetch(file, {integrity: integrity, cache: 'no-cache'});
        if (!response.ok) throw new Error();
        var index = await response.json();
      } catch (e) {
        status.textContent = 'Could not load the search results. Check your connection or reload this page.';
        retry.hidden = false;
        return;
      }
      draw(index);
      // Back can run before the dynamic rows exist. Focus only the same result, never a URL from history.
      var saved = history.state, link = saved && results.querySelectorAll('a')[saved.position];
      if (link && link.href === saved.record && document.activeElement === document.body) link.focus();
    }
    results.addEventListener('click', function (e) {
      var link = e.target.closest('a');
      if (link && link.origin === location.origin) {
        history.replaceState({position: Array.from(results.querySelectorAll('a')).indexOf(link), record: link.href}, '');
      }
    });
    retry.addEventListener('click', load);
    load();
  };
  // Without scripts the county links open the same lists as static pages.
  var entry = document.getElementById('regional-search');
  if (entry) {
    entry.hidden = false;
    document.querySelector('.entry-national').hidden = false;
    document.querySelectorAll('#county-picker [data-county]').forEach(function (a) {
      a.setAttribute('href', 'directory.html?county=' + encodeURIComponent(a.dataset.county) + '#find');
    });
  }
  // Phone menu: the Menu button shows and hides the main nav; Escape closes it and returns focus to the button.
  var btn = document.querySelector('.menu-btn'), nav = document.getElementById('site-nav');
  if (!btn || !nav) return;
  btn.hidden = false;
  var views = document.getElementById('view-nav');
  function set(open) { btn.setAttribute('aria-expanded', open ? 'true' : 'false'); }
  btn.addEventListener('click', function () {
    set(btn.getAttribute('aria-expanded') !== 'true');
    btn.focus({preventScroll: true});
  });
  document.addEventListener('keydown', function (e) {
    if (e.key === 'Escape' && btn.getAttribute('aria-expanded') === 'true') { set(false); btn.focus(); }
  });
  function closeOnLink(e) {
    if (btn.getAttribute('aria-expanded') === 'true' && e.target.closest('a')) {
      set(false);
      btn.focus({preventScroll: true});
    }
  }
  nav.addEventListener('click', closeOnLink);
  if (views) views.addEventListener('click', closeOnLink);  // Cached pages can predate the Views strip.
  var phone = window.matchMedia('(max-width: 60rem)'), compact = phone.matches;
  function resizeMenu(e) {
    if (compact === phone.matches) return;
    compact = phone.matches;
    // Chrome can blur the newly hidden control before the media query fires.
    var focused = e.type === 'focusout' ? e.target : document.activeElement;
    set(false);
    if (compact && (nav.contains(focused) || (views && views.hasAttribute('data-in-menu') && views.contains(focused)))) btn.focus();
    if (!compact && focused === btn) nav.querySelector('a').focus();
  }
  phone.addEventListener('change', resizeMenu);
  document.addEventListener('focusout', resizeMenu);
})();
"""


def table_wrap(inner, label):
    return f'<div class="table-wrap" role="region" aria-label="{esc(label)}" tabindex="0">{inner}</div>'


def tier_counts_row(counter):
    return "".join(f"<td class=\"num\">{fmt_int(counter.get(t, 0))}</td>" for t in TIER_ORDER)


def breakdown_table(title_col, groups, order, label_fn, caption):
    """groups: key -> list of site rows; columns by tier."""
    head = "".join(f"<th scope=\"col\" class=\"num\">Tier {t}</th>" for t in TIER_ORDER)
    body, total = [], Counter()
    for key in order:
        rows = groups.get(key, [])
        c = Counter((r.get("verification_tier") or "?") for r in rows)
        total.update(c)
        body.append(f"<tr><th scope=\"row\">{label_fn(key)}</th>{tier_counts_row(c)}"
                    f"<td class=\"num\"><strong>{fmt_int(len(rows))}</strong></td></tr>")
    n_total = sum(total.values())
    body.append(f"<tr class=\"total\"><th scope=\"row\">Total</th>{tier_counts_row(total)}"
                f"<td class=\"num\"><strong>{fmt_int(n_total)}</strong></td></tr>")
    return table_wrap(
        f"<table><caption>{esc(caption)}</caption><thead><tr><th scope=\"col\">{esc(title_col)}</th>{head}"
        f"<th scope=\"col\" class=\"num\">Site rows</th></tr></thead><tbody>{''.join(body)}</tbody></table>",
        caption)


# --------------------------------------------------------------------------
# CSS / JS assets

EXPERTS_JS = r"""// The shared table script checks folds even if shell.js is unavailable.
window.atlasHashFolds ||= function () { return { folds: [] }; };
document.addEventListener('DOMContentLoaded', function () {
  'use strict';
  if (!window.atlasLoadIndex || !window.atlasTable) return;
  var $ = function (id) { return document.getElementById(id); };
  var D, PAGE = 60, limit, inst, view, order, search;
  var states = {};
  Array.from($('state').options).forEach(function (o) { states[o.value] = o.dataset.name || ''; });
  function institutionFragment() { return window.atlasHashFolds().folds.includes($('instfold')); }
  function restore() {
    var params = new URLSearchParams(location.search);
    inst = params.get('inst') || '';
    $('q').value = params.get('q') || '';
    function pick(id, fallback) {
      $(id).value = params.get(id) || fallback;
      if ($(id).selectedIndex < 0) $(id).value = fallback;
    }
    pick('state', ''); pick('kind', ''); pick('show', 'both'); pick('sort', 'inst');
    view = ['browse', 'results'].includes(params.get('view')) ? params.get('view') : '';
    if (!view && institutionFragment()) view = 'browse';
    if (view === 'browse') $('instfold').open = true;
    order = /^[0-4]-(ascending|descending)$/.test(params.get('order')) ? params.get('order') : '';
    limit = {};
    ['people', 'programs'].forEach(function (id) {
      var n = Number(params.get(id));
      limit[id] = Number.isSafeInteger(n) && n > PAGE ? n : PAGE;
    });
    run();
  }
  function esc(s) { return String(s == null ? '' : s).replace(/[&<>"']/g, function (c) { return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]; }); }
  function chip(t) { return '<button type="button" class="xchip" data-q="' + esc(t) + '">' + esc(t) + '</button>'; }
  function instName(id) { return Object.hasOwn(D.insts, id) ? D.insts[id][0] : 'Unknown institution'; }
  function place(id) { var i = D.insts[id]; return [i[1], i[2]].filter(Boolean).join(', '); }
  function institution(id) { return '<a href="orgs/' + encodeURIComponent(id) + '.html">' + esc(instName(id)) + '</a>'; }
  function locationText(i) { return [i[1], i[2], states[i[2]]].join(' '); }
  function load(d) {
    D = d;
    var freq = {}, generic = { polymers: 1, polymer: 1, plastics: 1 };
    D.people.forEach(function (p) { p[2].forEach(function (s) { if (!generic[s.toLowerCase()]) freq[s] = (freq[s] || 0) + 1; }); });
    var topics = Object.keys(freq).sort(function (a, b) { return freq[b] - freq[a]; }).slice(0, 14);
    $('chips').innerHTML = Array.from(new Set(['rheology', 'elastomers', 'biomedical polymers'].concat(topics))).map(chip).join('');
    D.peopleHay = D.people.map(function (p) { var i = D.insts[p[3]]; return [p[0], p[1], p[2].join(' '), i[0], locationText(i)].join(' | ').toLowerCase(); });
    D.progHay = D.programs.map(function (g) { var i = D.insts[g[1]]; return [g[0], g[2], g[3], g[4], g[5].join(' '), i[0], locationText(i)].join(' | ').toLowerCase(); });
    var fallbackFocus = $('xfallback').contains(document.activeElement);
    $('xfallback').hidden = true;
    $('xlist').hidden = $('xtopics').hidden = false;
    run();
    if (fallbackFocus) $('q').focus();
    if (location.hash === '#prg' && !$('prg').hidden) $('prg').scrollIntoView();
  }

  function matches(hay, words) { for (var k = 0; k < words.length; k++) if (hay.indexOf(words[k]) === -1) return false; return true; }
  // Order the complete download first. Pagination only limits drawing, never ranking or counts.
  function renderList(id, rows, idx, render, key, totals) {
    var az = $('sort').value === 'instaz', n = limit[id], html = '';
    rows.sort(function (a, b) {
      if (FLAT) return key(a).localeCompare(key(b));
      return (!az && totals[b[idx]] - totals[a[idx]]) || instName(a[idx]).localeCompare(instName(b[idx])) || a[idx].localeCompare(b[idx]);
    });
    var shown = rows.slice(0, n);
    if (FLAT) html = '<ul class="xrows">' + shown.map(render).join('') + '</ul>';
    else {
      var by = {};
      shown.forEach(function (r) { (by[r[idx]] ||= []).push(r); });
      Object.keys(by).forEach(function (k) {
        var count = (by[k].length < totals[k] ? by[k].length + ' of ' : '') + totals[k];
        html += '<div class="xgroup"><h3>' + institution(k) + ' <span class="muted">' +
          esc([place(k), count].filter(Boolean).join(' · ')) + '</span></h3><ul class="xrows">' + by[k].map(render).join('') + '</ul></div>';
      });
    }
    $(id).innerHTML = html + (rows.length > n ? '<button type="button" class="xmore">Show more ' +
      (id === 'people' ? 'researchers' : 'programs') + ' (' + (rows.length - n).toLocaleString() + ' left)</button>' : '');
  }
  function specs(list) { return list.length ? '<span class="xs">' + list.map(chip).join('') + '</span>' : ''; }
  var WORDS = [], FLAT = false, LAST = { ppl: [], prg: [] };
  // Download the records the results list holds (all of them, not only the ones drawn so far) and copy the link that holds the search.
  function csvCell(v) {
    v = String(v == null ? '' : v).replace(/\s+/g, ' ').trim();
    if (/^[=+@]/.test(v) || /^-(?!\d)/.test(v)) v = "'" + v;   // spreadsheets would run a leading = + @ - as a formula
    return /[",]/.test(v) ? '"' + v.replace(/"/g, '""') + '"' : v;
  }
  $('xcsv').addEventListener('click', function () {
    var lines = [['Record type', 'Name', 'Role or program (as shown)', 'Specialties', 'Institution', 'City', 'State', 'Link'].map(csvCell).join(',')];
    LAST.ppl.forEach(function (p) { var i = D.insts[p[3]] || []; lines.push(['Researcher', p[0], p[1], p[2].join('; '), instName(p[3]), i[1], i[2], p[4]].map(csvCell).join(',')); });
    LAST.prg.forEach(function (g) { var i = D.insts[g[1]] || []; lines.push(['Program', g[0], [g[2], g[3], g[4]].filter(Boolean).join(' · '), g[5].join('; '), instName(g[1]), i[1], i[2], g[6]].map(csvCell).join(',')); });
    var a = document.createElement('a');
    a.href = URL.createObjectURL(new Blob(['\ufeff' + lines.join('\r\n') + '\r\n'], { type: 'text/csv;charset=utf-8' }));
    a.download = 'programs-and-researchers-' + new Date().toISOString().slice(0, 10) + '.csv';
    document.body.appendChild(a); a.click(); a.remove();
    setTimeout(function () { URL.revokeObjectURL(a.href); }, 1000);
  });
  $('xcopy').addEventListener('click', function () { window.atlasCopy($('xmsg')); });
  // "Why this matched": which fields hold at least one search word (OIEx-style), shown only during a search.
  function why(fields) {
    if (!WORDS.length) return '';
    var hit = fields.filter(function (f) { var v = String(f[1] || '').toLowerCase(); return WORDS.some(function (w) { return v.indexOf(w) !== -1; }); }).map(function (f) { return f[0]; });
    return hit.length ? '<span class="xwhy">Matched in ' + hit.join(', ') + '</span>' : '';
  }
  function instLine(id) { return FLAT ? '<span class="xr">' + institution(id) + (place(id) ? ', ' + esc(place(id)) : '') + '</span>' : ''; }
  function personRow(p) {
    var name = p[4] ? '<a href="' + esc(p[4]) + '" rel="noopener nofollow">' + esc(p[0]) + '</a>' : esc(p[0]);
    var i = D.insts[p[3]] || [];
    var open = p[5] && p[5].length ? '<span class="xopen">Open to: ' + esc(p[5].join(', ')) + '</span>' : '';
    return '<li><span class="xn">' + name + instLine(p[3]) + '</span><span class="xr">' + esc(p[1]) + open + '</span><span class="xsw">' + specs(p[2]) +
      why([['name', p[0]], ['title', p[1]], ['specialties', p[2].join(' ')], ['institution', i[0]], ['location', locationText(i)]]) + '</span></li>';
  }
  function programRow(g) {
    var name = g[6] ? '<a href="' + esc(g[6]) + '" rel="noopener nofollow">' + esc(g[0]) + '</a>' : esc(g[0]);
    var i = D.insts[g[1]] || [];
    return '<li><span class="xn">' + name + instLine(g[1]) + '</span><span class="xr">' + esc([g[2], g[3], g[4]].filter(Boolean).join(' · ')) + '</span><span class="xsw">' + specs(g[5]) +
      why([['program name', g[0]], ['type and level', [g[2], g[3], g[4]].join(' ')], ['specialties', g[5].join(' ')], ['institution', i[0]], ['location', locationText(i)]]) + '</span></li>';
  }
  function lastName(n) { var w = String(n).replace(/\(.*?\)/g, '').trim().split(/\s+/); return (w[w.length - 1] || '').toLowerCase(); }
  // Facet counts: each State / Institution type option shows how many results it would give with the other filters as they are.
  function facetCounts(words, show) {
    var by = { state: {}, kind: {} }, st = $('state').value, kind = $('kind').value;
    function tally(instId, hay) {
      if (inst && instId !== inst) return; if (!matches(hay, words)) return;
      var i = D.insts[instId] || ['', '', '', ''];
      if (!kind || i[3] === kind) by.state[i[2]] = (by.state[i[2]] || 0) + 1;
      if (!st || i[2] === st) by.kind[i[3]] = (by.kind[i[3]] || 0) + 1;
    }
    if (show !== 'programs') D.people.forEach(function (p, k) { tally(p[3], D.peopleHay[k]); });
    if (show !== 'people') D.programs.forEach(function (g, k) { tally(g[1], D.progHay[k]); });
    Array.prototype.forEach.call($('state').options, function (o) {
      if (!o.dataset.base) o.dataset.base = o.textContent;
      if (o.value) { var n = by.state[o.value] || 0; o.textContent = o.dataset.base + ' (' + n.toLocaleString() + ')'; o.disabled = !n && o.value !== st; }
    });
    Array.prototype.forEach.call($('kind').options, function (o) {
      if (!o.dataset.base) o.dataset.base = o.textContent;
      if (o.value) o.textContent = o.dataset.base + ' (' + (by.kind[o.value] || 0).toLocaleString() + ')';
    });
  }
  function browse(ks, pc, gc) {
    var tot = function (k) { return (pc[k] || 0) + (gc[k] || 0); };
    ks.sort(function (a, b) {
      var oa = D.insts[a][2] === 'OH' ? 0 : 1, ob = D.insts[b][2] === 'OH' ? 0 : 1;
      return oa - ob || tot(b) - tot(a) || instName(a).localeCompare(instName(b));
    });
    function button(k) { return '<button type="button" class="xinst" data-inst="' + esc(k) + '">' + esc(instName(k)) + '</button>'; }
    $('insts').innerHTML = '<div class="table-wrap"><table class="xtable" data-nofilter><caption class="sr-only">Institutions with polymer researcher and program records (current search and filters)</caption>' +
      '<thead><tr><th scope="col">Institution</th><th scope="col">State</th><th scope="col">City</th>' +
      '<th scope="col" class="num">Researchers</th><th scope="col" class="num">Programs</th></tr></thead><tbody>' +
      ks.map(function (k) {
        return '<tr><th scope="row">' + button(k) + '</th><td>' + esc(D.insts[k][2]) + '</td><td>' + esc(D.insts[k][1]) +
          '</td><td class="num">' + (pc[k] || '') + '</td><td class="num">' + (gc[k] || '') + '</td></tr>';
      }).join('') + '</tbody></table></div>';
    var t = $('insts').querySelector('table');
    window.atlasTable(t);
    // Use the table's sort buttons even when the stacked layout hides its headings.
    var buttons = t.querySelectorAll('button.sort'), picker = $('order');
    $('xorder').hidden = !buttons.length;
    var ohioFirst = D.insts[ks[0]][2] === 'OH' && D.insts[ks[ks.length - 1]][2] !== 'OH';
    picker.replaceChildren(new Option(ohioFirst ? 'Ohio first' : 'Most matches', ''));
    var rows = Array.from(t.tBodies[0].rows);
    function preview() {
      $('preview').innerHTML = Array.from(t.tBodies[0].rows).slice(0, 3).map(function (row) {
        var k = row.querySelector('button').dataset.inst;
        var counts = [place(k), pc[k] && pc[k] + (pc[k] === 1 ? ' researcher' : ' researchers'),
          gc[k] && gc[k] + (gc[k] === 1 ? ' program' : ' programs')];
        return '<div>' + button(k) + '<div class="muted">' + esc(counts.filter(Boolean).join(' · ')) + '</div></div>';
      }).join('');
    }
    buttons.forEach(function (b, col) {
      picker.add(new Option(b.textContent + ' ↑', col + '-ascending'));
      picker.add(new Option(b.textContent + ' ↓', col + '-descending'));
      // Restore tie order only when the shared sort button is actually activated.
      b.addEventListener('click', function () { t.tBodies[0].replaceChildren(...rows); }, true);
      b.addEventListener('click', function () {
        picker.value = order = col + '-' + b.parentNode.getAttribute('aria-sort');
        save(); preview();
      });
    });
    function apply(value) {
      var b = buttons[Number(value[0])];
      if (!b) return;
      var dir = value.slice(2);
      if (b.parentNode.getAttribute('aria-sort') === 'none' && dir === 'descending') b.click();
      if (b.parentNode.getAttribute('aria-sort') !== dir) b.click();
    }
    picker.onchange = function () {
      if (picker.value) apply(picker.value);
      else { order = ''; run(); }
    };
    if (order && buttons.length) apply(order);
    else preview();
  }
  function save() {
    var u = new URLSearchParams(), q = $('q').value.trim(), st = $('state').value, kind = $('kind').value, show = $('show').value;
    if (q) u.set('q', q); if (st) u.set('state', st); if (inst) u.set('inst', inst);
    if (kind) u.set('kind', kind); if (show !== 'both') u.set('show', show); if ($('sort').value !== 'inst') u.set('sort', $('sort').value);
    if (view) u.set('view', view);
    if (order) u.set('order', order);
    Object.keys(limit).forEach(function (id) { if (limit[id] > PAGE) u.set(id, limit[id]); });
    var keep = window.atlasHashFolds().folds.length ? location.hash : '';
    if (keep && view !== 'browse' && institutionFragment()) keep = '';
    if (location.hash === '#prg' && (!D || '?' + u.toString() === location.search)) keep = location.hash;
    var url = (u.toString() ? '?' + u.toString() : location.pathname) + keep;
    try {
      if (new URL(url, location.href).href !== location.href) history.replaceState(history.state, '', url);
    } catch (e) {}   // Some browsers throttle rapid address changes. Keep filtering.
    search = location.search;
  }
  function run() {
    save();
    $('xmsg').replaceChildren();
    var kind = $('kind').value, show = $('show').value;
    $('xactive').textContent = [kind && $('kind').selectedOptions[0].textContent.split(' (')[0],
      $('sort').value !== 'inst' && $('sort').selectedOptions[0].textContent].filter(Boolean).join(' · ');
    $('noinst').hidden = !inst;
    $('noinst').textContent = inst ? 'Remove ' + (D ? instName(inst) : 'institution filter') + ' ×' : '';
    if (!D) return;
    var q = $('q').value.trim().toLowerCase(), st = $('state').value;
    var words = q.split(/\s+/).filter(Boolean);
    WORDS = words; FLAT = $('sort').value === 'name';
    facetCounts(words, show);
    var instOk = function (id) { var i = D.insts[id] || ['', '', '', '']; return (!inst || id === inst) && (!st || i[2] === st) && (!kind || i[3] === kind); };
    var ppl = [], prg = [];
    if (show !== 'programs') D.people.forEach(function (p, k) { if (instOk(p[3]) && matches(D.peopleHay[k], words)) ppl.push(p); });
    if (show !== 'people') D.programs.forEach(function (g, k) { if (instOk(g[1]) && matches(D.progHay[k], words)) prg.push(g); });
    var n = function (k, one, many) { return k.toLocaleString() + ' ' + (k === 1 ? one : many); };
    var pc = {}, gc = {};
    ppl.forEach(function (p) { pc[p[3]] = (pc[p[3]] || 0) + 1; });
    prg.forEach(function (g) { gc[g[1]] = (gc[g[1]] || 0) + 1; });
    var ks = Object.keys(D.insts).filter(function (k) { return pc[k] || gc[k]; });
    var table = (view || (q || inst ? 'results' : 'browse')) === 'browse';
    $('count').textContent = (show === 'programs' ? '' : n(ppl.length, 'researcher record', 'researcher records')) +
      (show === 'both' ? ' and ' : '') + (show === 'people' ? '' : n(prg.length, 'program record', 'program records')) +
      ' at ' + n(ks.length, 'institution', 'institutions');
    $('tabs').querySelectorAll('button').forEach(function (b) {
      b.setAttribute('aria-pressed', String(b.dataset.view === (table ? 'browse' : 'results')));
    });
    $('empty').hidden = !!ks.length;
    $('xbar').hidden = table && ks.length > 1;
    $('xcsv').hidden = table || !ks.length;
    $('browse').hidden = !table || !ks.length;
    $('ppl').hidden = table || !ppl.length;
    $('prg').hidden = table || !prg.length;
    $('to-programs').hidden = !prg.length;
    LAST = { ppl: ppl, prg: prg };
    if (!$('browse').hidden) browse(ks, pc, gc);
    else { $('insts').replaceChildren(); $('preview').replaceChildren(); }
    if (table) { $('people').replaceChildren(); $('programs').replaceChildren(); }
    else {
      renderList('people', ppl, 3, personRow, function (p) { return lastName(p[0]); }, pc);
      renderList('programs', prg, 1, programRow, function (g) { return g[0].toLowerCase(); }, gc);
    }
  }
  function resetPage() { limit.people = limit.programs = PAGE; run(); }
  $('q').oninput = function () { view = ''; resetPage(); };
  ['state', 'kind', 'show', 'sort'].forEach(function (id) {
    $(id).onchange = function () { if (id === 'sort') view = 'results'; resetPage(); };
  });
  $('clear').onclick = function () {
    $('xfinder').reset(); $('xfilters').open = $('xtopics').open = false;
    $('instfold').open = !matchMedia('(max-width: 719.98px)').matches;
    inst = view = order = ''; resetPage(); $('q').focus();
  };
  $('noinst').onclick = function () { inst = ''; resetPage(); $('q').focus(); };
  $('tabs').onclick = function (e) {
    var b = e.target.closest('button[data-view]'); if (!b) return;
    view = b.dataset.view;
    if (view === 'browse') $('instfold').open = true;
    run();
  };
  $('main').addEventListener('click', function (e) {
    var b = e.target.closest('.xchip[data-q]');
    if (b) {
      $('q').value = b.dataset.q; view = 'results'; $('xfilters').open = false;
      resetPage(); $('q').focus(); return;
    }
    var i = e.target.closest('.xinst[data-inst]');
    if (i) {
      inst = i.dataset.inst;
      history.replaceState({back: inst, open: $('instfold').open}, '');
      history.pushState(null, '', location.pathname);
      view = 'results'; resetPage(); $('noinst').focus(); return;
    }
    var m = e.target.closest('.xmore');
    if (m) {
      var id = m.parentNode.id, first = limit[id];
      limit[id] += PAGE * 2; run();
      var added = $(id).querySelectorAll('li')[first];
      added.tabIndex = -1; added.focus();
    }
  });
  window.addEventListener('popstate', function (e) {
    if (location.search === search) return;
    restore();
    if (!D || !e.state || !e.state.back) return;
    if (e.state.open) $('instfold').open = true;
    var buttons = ($('instfold').open ? $('insts') : $('preview')).querySelectorAll('.xinst');
    var origin = Array.from(buttons).find(function (b) { return b.dataset.inst === e.state.back; });
    if (origin) origin.focus();
  });
  $('xfinder').hidden = false;
  restore();
  window.atlasLoadIndex('experts.json', $('count'), $('xlist'), load);
});
"""


SORTABLE_JS = r"""(function () {
  'use strict';
  // Progressive enhancement: click a column header to sort; long tables get a filter box.
  // data-nosort: no sort buttons. data-nocsv: no download. data-nofilter: no filter box. Rows with class "total" stay at the bottom.
  function key(cell) {
    if (!cell) return { n: null, t: '' };
    var raw = (cell.getAttribute('data-sort') || cell.textContent || '').trim();
    var num = raw.replace(/[,$%\s]/g, '');
    if (/^-?\d+(\.\d+)?$/.test(num)) return { n: parseFloat(num), t: raw.toLowerCase() };
    return { n: null, t: raw.toLowerCase() };
  }
  // "Download these rows (CSV)": exactly the rows and columns on screen. Filtered-out rows and total rows are left out.
  function csvCell(c) {
    var s = (c.getAttribute('data-csv') !== null ? c.getAttribute('data-csv') : c.textContent).replace(/\s+/g, ' ').trim();
    if (/^[=+@]/.test(s) || /^-(?!\d)/.test(s)) s = "'" + s;   // spreadsheets would run a leading = + @ - as a formula
    return /[",]/.test(s) ? '"' + s.replace(/"/g, '""') + '"' : s;
  }
  function plural(n, one, many) { return n + ' ' + (n === 1 ? one : many); }
  function csvButton(table) {
    var cap = table.caption ? table.caption.textContent : document.title;
    var b = document.createElement('button'); b.type = 'button'; b.textContent = 'Download these rows (CSV)';
    b.addEventListener('click', function () {
      var head = table.tHead.rows[table.tHead.rows.length - 1];
      var lines = [Array.prototype.map.call(head.cells, csvCell).join(',')];
      Array.prototype.forEach.call(table.tBodies[0].rows, function (r) {
        if (r.hidden || r.classList.contains('total')) return;
        lines.push(Array.prototype.map.call(r.cells, csvCell).join(','));
      });
      var name = cap.toLowerCase().replace(/[^a-z0-9]+/g, '-').replace(/^-|-$/g, '').slice(0, 60) + '-' + new Date().toISOString().slice(0, 10) + '.csv';
      var a = document.createElement('a');
      a.href = URL.createObjectURL(new Blob(['\ufeff' + lines.join('\r\n') + '\r\n'], { type: 'text/csv;charset=utf-8' }));
      a.download = name; document.body.appendChild(a); a.click(); a.remove();
      setTimeout(function () { URL.revokeObjectURL(a.href); }, 1000);
    });
    return b;
  }
  // The one toolbar above a table: row count, optional filter box, Download these rows (CSV), Copy link.
  function toolbar(table, rows, filterable, withCsv, idx, section) {
    var body = table.tBodies[0], wrap = table.closest('.table-wrap') || table;
    var data = rows.filter(function (r) { return !r.classList.contains('total'); });
    var bar = document.createElement('div'); bar.className = 'tbar';
    var count = document.createElement('span'); count.className = 'tcount'; count.setAttribute('aria-live', 'polite');
    var download = withCsv && csvButton(table);
    function show(n) {
      count.textContent = n === data.length ? plural(n, 'row', 'rows') : n + ' of ' + plural(data.length, 'row', 'rows');
      if (download) download.disabled = !n;
    }
    show(data.length); bar.appendChild(count);
    if (filterable) {
      var box = document.createElement('label'); box.className = 'tfilter';
      var inp = document.createElement('input'); inp.type = 'search'; inp.id = 'tfilter-' + idx; inp.placeholder = 'Filter these rows';
      box.appendChild(document.createTextNode('Filter')); box.appendChild(inp); bar.appendChild(box);
      inp.autocomplete = 'off';
      function filter() {
        var q = inp.value.trim().toLowerCase(), shown = 0;
        Array.prototype.forEach.call(body.rows, function (r) {
          var total = r.classList.contains('total');
          r.hidden = !!q && (total || r.textContent.toLowerCase().indexOf(q) === -1);
          if (!r.hidden && !total) shown++;
        });
        show(shown);
      }
      inp.addEventListener('input', function () {
        filter();
        if (section) window.atlasUpdate({[section + '-filter']: inp.value.trim()});
      });
      if (section) {
        function restoreFilter() {
          inp.value = new URLSearchParams(location.search).get(section + '-filter') || '';
          filter();
        }
        restoreFilter();
        window.addEventListener('popstate', restoreFilter);
      }
    }
    if (download) bar.appendChild(download);
    var msg = document.createElement('span'); msg.className = 'tmsg'; msg.setAttribute('role', 'status');
    var copy = document.createElement('button'); copy.type = 'button'; copy.textContent = 'Copy link';
    copy.addEventListener('click', function () {
      if (!section) return window.atlasCopy(msg);
      var order = table.querySelector('thead th[aria-sort]:not([aria-sort="none"])');
      window.atlasCopy(msg, {
        [section + '-filter']: filterable && inp.value.trim(),
        [section + '-sort']: order && order.cellIndex + '-' + order.getAttribute('aria-sort')
      }, section);
    });
    bar.appendChild(copy); bar.appendChild(msg);
    wrap.parentNode.insertBefore(bar, wrap);
  }
  function enhance(table, idx) {
    var head = table.tHead, body = table.tBodies[0];
    if (!head || !body) return;
    var rows = Array.prototype.slice.call(body.rows);
    if (rows.length < 2) return;
    var ths = head.rows[head.rows.length - 1].cells;
    // County links use a stable section id, independent of which other tables have data.
    var wrap = table.closest('.table-wrap');
    var section = wrap && wrap.closest('[data-share-tables]') && (wrap.previousElementSibling?.id || wrap.parentElement.id);
    var phone = matchMedia('(max-width: 640px)');
    function tabs() { Array.prototype.forEach.call(table.querySelectorAll('thead button.sort'), function (x) { x.tabIndex = phone.matches && table.classList.contains('stack') ? -1 : 0; }); }
    function order(col, dir) {
      Array.from(ths).forEach(function (th, i) { th.setAttribute('aria-sort', i === col ? dir : 'none'); });
      if (!dir) { rows.forEach(function (r) { body.appendChild(r); }); return; }
      var sign = dir === 'ascending' ? 1 : -1;
      var all = section ? rows : Array.from(body.rows);
      var pinned = all.filter(function (r) { return r.classList.contains('total'); });
      var sortable = all.filter(function (r) { return !r.classList.contains('total'); });
      sortable.map(function (r, i) { return { r: r, k: key(r.cells[col]), i: i }; }).sort(function (a, b) {
        var ea = a.k.t === '' || a.k.t === '\u2014', eb = b.k.t === '' || b.k.t === '\u2014';
        if (ea !== eb) return ea ? 1 : -1;                       // blanks always last
        var c = (a.k.n !== null && b.k.n !== null) ? a.k.n - b.k.n : a.k.t.localeCompare(b.k.t, section ? 'en' : undefined, { numeric: true });
        return c * sign || a.i - b.i;
      }).forEach(function (o) { body.appendChild(o.r); });
      pinned.forEach(function (r) { body.appendChild(r); });
    }
    if (!table.hasAttribute('data-nosort')) {
      Array.from(ths).forEach(function (th, col) {
        var b = document.createElement('button');
        b.type = 'button'; b.className = 'sort';
        while (th.firstChild) b.appendChild(th.firstChild);
        th.appendChild(b); th.setAttribute('aria-sort', 'none');
        b.addEventListener('click', function () {
          var dir = th.getAttribute('aria-sort') === 'ascending' ? 'descending' : 'ascending';
          order(col, dir);
          if (section) window.atlasUpdate({[section + '-sort']: col + '-' + dir});
        });
      });
      if (section) {
        function restoreSort() {
          var value = new URLSearchParams(location.search).get(section + '-sort');
          var match = /^(0|[1-9]\d*)-(ascending|descending)$/.exec(value);
          if (match && +match[1] < ths.length) order(+match[1], match[2]);
          else if (table.querySelector('th[aria-sort]:not([aria-sort="none"])')) order();
        }
        restoreSort();
        window.addEventListener('popstate', restoreSort);
      }
    }
    tabs(); phone.addEventListener('change', tabs);   // the stacked phone cards hide the header, so its buttons must not take focus
    var filterable = rows.length > 12 && !table.hasAttribute('data-nofilter');   // data-nofilter: the page filters its own rows
    var withCsv = !table.hasAttribute('data-nocsv');
    if (filterable || withCsv) toolbar(table, rows, filterable, withCsv, idx, section);
  }
  // Phone layout: every cell carries its column heading, so CSS can stack a row as a labelled card.
  function label(table) {
    var head = table.tHead; if (!head) return;
    var names = Array.prototype.map.call(head.rows[head.rows.length - 1].cells, function (c) { return c.textContent.trim(); });
    if (names.length < 3) return;
    table.classList.add('stack');
    Array.prototype.forEach.call(table.tBodies, function (b) {
      Array.prototype.forEach.call(b.rows, function (r) {
        Array.prototype.forEach.call(r.cells, function (c, i) { if (names[i]) c.setAttribute('data-label', names[i]); });
      });
    });
  }
  // A link to #SITE-... opens that collapsed site row; a link to anything inside a fold opens the fold (shell.js finds the folds).
  function openTarget() {
    var t = window.atlasHashFolds(); if (!t.folds.length) return;
    t.folds.forEach(function (d) { d.open = true; });
    t.el.scrollIntoView();
  }
  var count = 0;
  window.atlasTable = function (t) { label(t); enhance(t, 'x' + count++); };   // for tables a page draws after load (experts.js)
  function init() {
    var tables = Array.prototype.slice.call(document.querySelectorAll('.table-wrap table'));
    count = tables.length;
    function run(t, i) { label(t); enhance(t, i); }
    if (tables.length > 10 && 'IntersectionObserver' in window) {
      // A page with dozens of tables (a multinational's organization page) enhances each one as it nears the screen or its closed
      // <details> opens, instead of all at once: the long task that blocked a phone for 866 ms.
      var io = new IntersectionObserver(function (entries) {
        entries.forEach(function (e) {
          if (!e.isIntersecting) return;
          io.unobserve(e.target);
          var t = e.target.querySelector('table'); run(t, tables.indexOf(t));
        });
      }, { rootMargin: '800px 0px' });
      tables.forEach(function (t) { io.observe(t.closest('.table-wrap') || t); });
    } else tables.forEach(run);
    openTarget(); addEventListener('hashchange', openTarget);
  }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', init); else init();
})();
"""


CSS = """
/* Polymer Industry Atlas — styled to the PIC Design System (product/public tier).
   Values come from the PIC token file (colors_and_type.css, generated from pic-tokens.source.json)
   and the PIC Evidence Room: Lato; paper + charcoal ink; action teal #15727f (the AA-safe split of
   brand blue) with the brand's teal-to-purple hover; deep teal (#073F49 / #052E36) for dark surfaces;
   lime #B8D637 only as an accent on dark; data colours from the engineered data-* palette (ADR-012),
   never as text (they are 3:1 non-text colours). PIC has no dark theme: the dark scheme below is
   derived from its deep-teal family. */
@font-face{font-family:"Lato";font-weight:400;font-style:normal;font-display:swap;src:url(fonts/lato-400-latin.woff2) format("woff2")}
@font-face{font-family:"Lato";font-weight:700;font-style:normal;font-display:swap;src:url(fonts/lato-700-latin.woff2) format("woff2")}
:root{
  --bg:#faf9f7;--panel:#ffffff;--panel-2:#f1f2f0;--fg:#2b2c2a;--muted:#656661;--line:#ddd9d2;
  --accent:#15727f;--accent-hover:#995480;--accent-fg:#ffffff;
  --deep:#073f49;--deeper:#052e36;--blue-dark:#0c6473;--on-deep:#f3f7f6;--on-deep-muted:#a9c6c8;--lime:#b8d637;--light-blue:#66d7de;
  --f-display:"Lato",-apple-system,BlinkMacSystemFont,"Segoe UI",system-ui,sans-serif;--f-body:var(--f-display);
  --f-mono:ui-monospace,SFMono-Regular,Menlo,Consolas,"Liberation Mono",monospace;
  --warn-bg:#fff2db;--warn-fg:#935406;--ok-bg:#e2f3ec;--ok-fg:#166a45;--danger:hsl(350 72% 43%);
  --r1:#4099ac;--r2:#bb780e;--r3:#985a80;--r4:#d5613b;--r5:#809800;--rx:#8d908b;
  --shadow-sm:0 1px 2px rgba(27,29,27,.06),0 1px 1px rgba(27,29,27,.04);--shadow-md:0 4px 12px rgba(27,29,27,.08),0 2px 4px rgba(27,29,27,.04);
  --shadow-lg:0 12px 28px rgba(27,29,27,.10),0 4px 8px rgba(27,29,27,.05);
  /* type scale (Lato 400/700) and spacing, used by the shell and the explorers */
  --t-xs:.78rem;--t-sm:.9rem;--t-md:1rem;--t-lg:1.15rem;--t-xl:1.5rem;--t-2xl:2.25rem;
  --s-1:4px;--s-2:8px;--s-3:12px;--s-4:16px;--s-5:24px;--s-6:32px;
  /* data-visualisation colours of the explorer pages (graph, map + network, trade shows) */
  --edge:#e4e1db;--edge-hi:#15727f;--dim:#e7e5e0;--label:#2b2c2a;--event:#585955;--free:#b9bbb6;
  --proc:#073f49;--mat:#3a5a8c;--mkt:#5c2f4f;
  --land:#ece9e3;--border:#d2cdc4;--p12:#eef4d6;--p12-line:#6f8200;--arc:rgba(7,63,73,.16);--arc-hi:rgba(21,114,127,.9);
}
@media (prefers-color-scheme: dark){
  :root{--bg:#052e36;--panel:#073f49;--panel-2:#0a4a55;--fg:#eef3f2;--muted:#a9c2c3;--line:#1d5662;
  --accent:#66d7de;--accent-hover:#dba8c9;--accent-fg:#052e36;
  --warn-bg:#3d2a06;--warn-fg:#ffcf85;--ok-bg:#123f30;--ok-fg:#9fe0bf;--danger:hsl(350 80% 72%);
  --r1:#66c0d2;--r2:#e0a040;--r3:#c98ab2;--r4:#f08a64;--r5:#b8d637;--rx:#b0b3ae;
  --shadow-sm:none;--shadow-md:0 4px 12px rgba(0,0,0,.25);--shadow-lg:0 12px 28px rgba(0,0,0,.35);color-scheme:dark;
  --edge:#0c3f48;--edge-hi:#66d7de;--dim:#0e4650;--label:#eef3f2;--event:#c8d2d0;--free:#3c6b73;
  --proc:#eef3f2;--mat:#9db8e8;--mkt:#f2b6d6;
  --land:#0a3f48;--border:#1d5662;--p12:#1f4a33;--p12-line:#b8d637;--arc:rgba(102,215,222,.14);--arc-hi:rgba(102,215,222,.9)}
}
*{box-sizing:border-box}
[hidden]{display:none!important}
html{-webkit-text-size-adjust:100%}
body{margin:0;background:var(--bg);color:var(--fg);font:16px/1.6 var(--f-body);overflow-x:clip}
.wrap{max-width:1200px;margin:0 auto;padding:0 16px}
a{color:var(--accent);text-underline-offset:2px;transition:color .15s}
a:hover{color:var(--accent-hover);text-decoration-thickness:2px}
a:focus-visible,button:focus-visible,input:focus-visible,select:focus-visible,[tabindex]:focus-visible,summary:focus-visible{outline:3px solid var(--accent);outline-offset:3px}
.skip,.skip-counties{position:fixed;left:8px;top:8px;clip-path:inset(50%);background:var(--accent);color:var(--accent-fg);padding:8px 12px;z-index:1000}
.skip:focus,.skip-counties:focus{clip-path:none}
.site-header{position:relative;z-index:5;background:var(--deep);color:var(--on-deep)}
.site-header a{color:var(--on-deep)}
.site-header .wrap{display:flex;flex-wrap:wrap;align-items:center;justify-content:space-between;gap:8px 24px;padding-top:10px;padding-bottom:10px}
.brand{display:inline-flex;align-items:center;gap:10px;font:700 1.15rem/1 var(--f-display);text-decoration:none;color:var(--on-deep)}
.brand img{width:30px;height:30px;display:block}
.brand:hover{color:var(--on-deep)}
main:focus{outline:none}
.site-header nav ul{list-style:none;margin:0;padding:0;display:flex;flex-wrap:wrap;gap:4px 18px}

.site-header nav a{text-decoration:none;padding:6px 0;border-bottom:2px solid transparent;font:700 .76rem/1 var(--f-display);letter-spacing:.1em;text-transform:uppercase}
.site-header nav a:hover{color:#fff;border-bottom-color:var(--light-blue)}
.site-header nav a[aria-current=page]{border-bottom-color:var(--lime)}
main{padding-top:24px;padding-bottom:48px}
h1{font:700 2.25rem/1.15 var(--f-display);margin:.2em 0 .4em;text-wrap:balance}
h2{font:700 1.5rem/1.2 var(--f-display);margin:1.8em 0 .5em;border-bottom:1px solid var(--line);padding-bottom:.3em;text-wrap:balance}
h3{font:700 1.15rem/1.25 var(--f-display);margin:1.4em 0 .4em}
.lede{font-size:1.1rem;color:var(--muted);max-width:60em}
.muted{color:var(--muted)}
.small{font-size:.9rem}
.site-footer{background:var(--deep);color:var(--on-deep-muted);padding:28px 0 32px;font-size:.9rem}
.site-footer a{color:var(--light-blue)}
.site-footer a:hover{color:#fff}
.site-footer p{margin:.35em 0;overflow-wrap:anywhere}
.site-footer .muted{color:var(--on-deep-muted)}
.footer-info{display:grid;gap:12px 3%;line-height:1.45;overflow-wrap:anywhere}
@media(min-width:62rem){.footer-info{grid-template-columns:1.4fr 1fr 1fr}}
.footer-brand{display:flex;align-items:center;gap:16px;color:var(--on-deep)}
.footer-brand img{height:56px;width:auto;display:block}
.table-wrap{overflow-x:auto;margin:.6em 0 1.2em;border:1px solid var(--line);border-radius:8px;background:var(--panel)}
table{border-collapse:collapse;width:100%;font-size:.95rem}
caption{text-align:left;padding:10px 12px;font-weight:700;color:var(--muted)}
th,td{padding:7px 12px;border-top:1px solid var(--line);text-align:left;vertical-align:top}
thead th{background:var(--panel-2);border-top:0;font-size:.82rem;line-height:1.3;letter-spacing:.05em;text-transform:uppercase;color:var(--muted);vertical-align:bottom}
thead th.num{max-width:10em}
select{max-width:100%}
@media (max-width:640px){
  .table-wrap:has(table.stack){overflow-x:visible}
  table.stack thead{position:absolute;width:1px;height:1px;overflow:hidden;clip:rect(0 0 0 0)}
  /* the clipped header keeps its text in the accessibility tree (column names for screen readers); its sort buttons take no focus (sortable.js sets tabindex -1 there) */
  table.stack caption{display:block}
  table.stack,table.stack tbody,table.stack tr{display:block;width:100%}
  table.stack tr{border-top:1px solid var(--line);padding:8px 0;display:grid;grid-template-columns:1fr 1fr}
  table.stack tbody th,table.stack td:not(.num){grid-column:1/-1}
  table.stack td.num{flex-direction:column;align-items:flex-start;gap:0;text-align:left;padding:4px 14px}
  table.stack td.num::before{font-size:.82rem;line-height:1.25}
  table.stack th,table.stack td{display:flex;justify-content:space-between;align-items:baseline;gap:14px;border:0;padding:3px 14px;text-align:right;white-space:normal}
  table.stack tbody th{font-size:1rem;text-align:left;padding-top:4px;justify-content:flex-start;flex-wrap:wrap}
  table.stack tbody th[data-label]::before{display:none}
  table.stack td::before{content:attr(data-label);flex:0 1 auto;text-align:left;color:var(--muted);font-size:.82rem;letter-spacing:.04em;text-transform:uppercase;font-weight:400}
  table.stack td:empty{display:none}
  table.stack tr.total{background:var(--panel-2)}
}
tbody th{font-weight:700}
td.num,th.num{text-align:right;font-variant-numeric:tabular-nums;white-space:nowrap}
tr.total th,tr.total td{background:var(--panel-2)}
.badge{display:inline-flex;align-items:center;gap:5px;padding:0 8px;border-radius:999px;font-size:.8rem;line-height:1.6;border:1px solid var(--line);white-space:nowrap;background:var(--panel);color:var(--fg)}
.ring-1,.ring-2,.ring-3,.ring-4,.ring-5,.ring-x{color:var(--fg)}
.ring-1::before,.ring-2::before,.ring-3::before,.ring-4::before,.ring-5::before,.ring-x::before{content:"";width:8px;height:8px;border-radius:50%;flex:none}
.ring-1{border-color:var(--r1)}.ring-1::before{background:var(--r1)}.ring-2{border-color:var(--r2)}.ring-2::before{background:var(--r2)}
.ring-3{border-color:var(--r3)}.ring-3::before{background:var(--r3)}.ring-4{border-color:var(--r4)}.ring-4::before{background:var(--r4)}
.ring-5{border-color:var(--r5)}.ring-5::before{background:var(--r5)}.ring-x{border-color:var(--rx)}.ring-x::before{background:var(--rx)}
.status-ok{background:var(--ok-bg);color:var(--ok-fg);border-color:transparent}
.status-warn{background:var(--warn-bg);color:var(--warn-fg);border-color:transparent}
.tier-U{border-style:dashed}
.banner{border:1px solid var(--line);background:var(--panel-2);padding:12px 16px;margin:1em 0;border-radius:8px}
.banner.tombstone{border-color:var(--warn-fg);background:var(--warn-bg);color:var(--warn-fg)}
.banner.tombstone a{color:inherit;font-weight:700}
.banner.note{border-color:var(--accent)}
.cards{display:grid;grid-template-columns:repeat(auto-fill,minmax(250px,1fr));gap:12px;margin:1em 0}
.card{border:1px solid var(--line);border-radius:8px;padding:14px 16px;background:var(--panel);box-shadow:var(--shadow-sm)}
.card .big{font:700 2rem/1.1 var(--f-display);font-variant-numeric:tabular-nums;color:var(--accent)}
.card .unit{font-weight:700;margin-top:4px}
.card .filter{color:var(--muted);font-size:.9rem}
dl.fields{display:grid;grid-template-columns:minmax(9em,14em) 1fr;gap:6px 16px;margin:.6em 0}
dl.fields dt{font-weight:700;color:var(--muted)}
dl.fields dd{margin:0;overflow-wrap:anywhere}
@media (max-width:600px){dl.fields{grid-template-columns:1fr}dl.fields dt{margin-top:.5em}}
ul.sources{margin:.3em 0;padding-left:1.2em}
ul.sources li{overflow-wrap:anywhere;margin:.2em 0}
details.site{border:1px solid var(--line);border-radius:8px;margin:8px 0;background:var(--panel)}
details.site>summary{display:grid;grid-template-columns:minmax(0,1.4fr) minmax(0,1fr) auto;gap:4px 16px;align-items:center;padding:10px 16px;cursor:pointer;list-style:none}
details.site>summary::-webkit-details-marker{display:none}
details.site>summary::before{content:"";grid-row:1/3;display:none}
details.site>summary:hover .s-name{color:var(--accent-hover)}
details.site .s-name{font-weight:700;color:var(--accent)}
details.site .s-meta{color:var(--muted);font-size:.92rem}
details.site .s-badges{display:flex;gap:6px;flex-wrap:wrap;justify-content:flex-end}
details.site[open]>summary{border-bottom:1px solid var(--line)}
details.site .s-body{padding:4px 16px 12px}
details.site:target{outline:3px solid var(--accent)}
details.srcs>summary{cursor:pointer;color:var(--muted);font-size:.92rem}
abbr[title]{text-decoration:none;cursor:help}
@media (max-width:720px){details.site>summary{grid-template-columns:1fr}details.site .s-badges{justify-content:flex-start}}
details{margin:.4em 0}
summary{cursor:pointer}
.filters{display:grid;grid-template-columns:repeat(auto-fit,minmax(200px,1fr));gap:12px;margin:1em 0}
fieldset{border:1px solid var(--line);border-radius:8px;padding:8px 12px;margin:0;min-width:0;background:var(--panel)}
legend{font-weight:700;padding:0 4px}
fieldset label{display:block;padding:1px 0}
.scroll{max-height:12em;overflow-y:auto}
.swatch{display:inline-block;width:.9em;height:.9em;border-radius:50%;margin-right:6px;vertical-align:-1px;border:1px solid var(--fg)}
button,select,input[type=search]{font:inherit;color:var(--fg);background:var(--panel);border:1px solid var(--line);border-radius:6px;padding:7px 11px;min-height:40px}
button{cursor:pointer;background:var(--panel)}
button:hover{border-color:var(--accent)}
input[type=search]{width:100%;max-width:34em;font-size:16px}
#map{height:70vh;min-height:380px;border:1px solid var(--line);border-radius:8px}
.btn-row{display:flex;flex-wrap:wrap;gap:6px;margin:.4em 0}
ul.results{list-style:none;padding:0}
ol.maplist{list-style:none;margin:0 0 var(--s-3);padding:0}
ol.maplist li{border-top:1px solid var(--line);padding:var(--s-2) 0}
ol.maplist button,#maplist>button{min-height:36px;margin-left:var(--s-2)}
ul.results li{border-top:1px solid var(--line);padding:10px 0}
ul.results .meta{color:var(--muted);font-size:.9rem}
.leaflet-popup-content{color:#2b2c2a}
.leaflet-popup-content a{color:#15727f}
@media print{.site-header nav,.menu-btn,.views,.skip,.filters,#map{display:none}}

/* Skyline */
.sky-page{padding-block:22px 40px}
.sky-page [hidden]{display:none!important}
.sky-head,.sky-list>div,.sky-list li,.sky-key,.sky-links,.sky-focus,.sky-tools{display:flex;align-items:center;justify-content:space-between;gap:8px}
.sky-head{margin-bottom:18px}
.sky-head p{font:bold .78rem/1.3 var(--f-display);letter-spacing:.07em;text-transform:uppercase;color:var(--accent);margin:0}
.sky-head h1{margin:4px 0 0;font-size:2.25rem}
.sky-layout{display:grid;grid-template-columns:minmax(0,2.2fr) minmax(300px,1fr);gap:32px}
.sky-map,.sky-list,.sky-list li div{min-width:0}
.sky-panel{display:grid;grid-template-columns:1fr auto;background:var(--deeper);border-radius:10px;color:var(--on-deep);overflow:hidden;
 background-image:radial-gradient(ellipse at 64% 40%,#0b5360,transparent 72%)}
.sky-page button{cursor:pointer;font:700 .92rem/1.1 var(--f-display);border-radius:6px;border:1px solid #63959b;
  padding:6px 12px;min-height:44px;min-width:44px;color:inherit;background:var(--deep)}
.sky-page #sky-open{background:var(--deep);color:var(--on-deep);border:none;flex:none;padding-inline:18px}
.sky-panel :focus-visible{outline:3px solid var(--lime);outline-offset:-3px}
.sky-page button:hover,.sky-page #sky-open:hover{background:var(--blue-dark)}
.sky-page button[aria-pressed=true]{color:var(--deeper);background:var(--light-blue);border-color:transparent}
.sky-page button:disabled{opacity:.65;cursor:default}
.sky-focus,.sky-tools{justify-content:center;padding:12px;flex-wrap:wrap}
.sky-focus{justify-self:start}
.sky-tools{grid-column:2;grid-row:1}
#skyline,.sky-info,.sky-key{grid-column:1/-1}
#skyline{position:relative;overflow:clip;width:100%;max-width:100%;aspect-ratio:1.95;min-height:190px;max-height:62vh}
#skyline canvas,#skyline svg{display:block;width:100%;height:100%;position:absolute;inset:0}
#skyline canvas{cursor:grab;touch-action:pan-y pinch-zoom}
#skyline canvas:active{cursor:grabbing}
#sky-pin{pointer-events:none;position:absolute;z-index:1;transform:translate(-50%,-50%);width:16px;height:16px;border-radius:50%;border:2px solid var(--on-deep);box-shadow:0 0 0 2px var(--deeper),inset 0 0 0 1px var(--deeper)}
.sky-key{font-size:.85rem;justify-content:center;padding:10px 10px 14px;flex-wrap:wrap}
.sky-key span:last-child{color:var(--on-deep-muted);margin-left:12px}
.sky-key .ramp{width:min(20%,120px)}
#sky-in,#sky-out{font-size:1.4rem;padding:0}
#sky-status{margin:10px 0;color:var(--muted);font-size:.92rem}
#sky-status:empty{display:none}
.sky-info{display:grid;align-items:center;grid-template-columns:minmax(0,1fr) auto;gap:6px 16px;padding:12px 16px;border-top:1px solid #36656c}
#sky-area{width:100%;height:44px;color:var(--on-deep);background:var(--deep);border:1px solid #63959b;border-radius:6px;padding:0 8px;font:700 1rem var(--f-body)}
#sky-detail{grid-column:1/-1;font-size:.94rem;line-height:1.45}
#sky-detail b{display:block}
#sky-record{display:flex;align-items:center;min-height:44px;color:var(--light-blue);font-weight:bold}
.sky-links{justify-content:flex-start;gap:6px 18px;flex-wrap:wrap}
.sky-links a,.sky-list a{display:flex;align-items:center;min-height:44px}
.sky-caption{font-size:.95rem;color:var(--muted);margin:14px 0 0}
.sky-list h2{font-size:1.45rem;margin:0 0 10px}
.sky-list>div{font-size:.88rem;color:var(--muted);padding-bottom:6px;border-bottom:2px solid var(--accent)}
.sky-list ol{padding:0;margin:0;list-style:none}
.sky-list li{padding-top:10px;border-bottom:1px solid var(--line);align-items:flex-start;line-height:1.3;overflow-wrap:anywhere}
.sky-list strong{white-space:nowrap;flex:none;font-size:1.15rem;font-variant-numeric:tabular-nums;color:var(--accent)}
.sky-list a{font-size:.9rem;padding-block:5px}
@media(max-width:900px){
  .sky-layout{grid-template-columns:minmax(0,1fr);gap:24px}
  .sky-page{padding-block:16px 24px}
  .sky-head h1{font-size:1.95rem}
  .sky-head{margin-bottom:14px}
}
@media(max-width:660px),(min-width:901px) and (max-width:1050px){
  .sky-panel{grid-template-columns:minmax(0,1fr)}
  .sky-focus{justify-self:center}
  .sky-tools{grid-area:auto;padding-top:0}
}
@media(max-width:480px),(max-height:520px){
  .sky-info{display:flex;flex-direction:column;align-items:stretch;gap:0;padding:10px 12px 0}
  #sky-detail{margin-top:6px;font-size:.88rem}
  #sky-record{order:1;font-size:.9rem}
  .sky-head p{font-size:.7rem;letter-spacing:.04em}
  .sky-tools,.sky-focus{padding:8px;gap:5px}
  .sky-page button{font-size:.87rem;padding-inline:7px}
  .sky-key{font-size:.77rem;gap:6px;padding:8px}
  .sky-key span:last-child{margin-left:2px}
  .sky-links{font-size:.9rem}
}
@media(min-width:550px) and (max-height:520px){
  .sky-panel:has(canvas){grid-template-columns:minmax(0,1fr) 282px;align-items:center}
  .sky-panel:has(canvas) #skyline{grid-area:1/1/4;min-height:0;height:67vh}
  .sky-panel:has(canvas) .sky-key{grid-area:4/1;padding-inline:2px}
  .sky-focus,.sky-tools,.sky-info{grid-column:2;justify-self:stretch}
  .sky-tools{grid-row:2}
  .sky-info{grid-row:3/5}
}
.eyebrow{font:700 .75rem/1 var(--f-display);letter-spacing:.18em;text-transform:uppercase;color:var(--lime)}
.cta{display:flex;gap:8px;flex-wrap:wrap}
.btn{display:inline-flex;align-items:center;min-height:44px;padding:0 18px;border-radius:8px;border:1px solid rgba(255,255,255,.35);background:transparent;color:#fff;
  font:700 .95rem/1 var(--f-display);text-decoration:none;cursor:pointer;transition:background .15s,border-color .15s,color .15s}
.btn:hover{border-color:#fff;color:#fff;background:rgba(255,255,255,.08)}
.btn.primary{background:#fff;color:var(--deep);border-color:#fff}
.btn.primary:hover{background:var(--light-blue);border-color:var(--light-blue);color:var(--deeper)}
.ramp{width:120px;height:8px;border-radius:4px;background:linear-gradient(90deg,#1f5a63,#2f7f8c,#4fb0bd,#b8d637,#eef6cf)}
.sr-only{position:absolute;width:1px;height:1px;overflow:hidden;clip:rect(0 0 0 0);white-space:nowrap}
details.more{border:1px solid var(--line);border-radius:8px;background:var(--panel);padding:4px 18px;margin:10px 0}
details.more summary{cursor:pointer;font:700 1.1rem/1.2 var(--f-display);padding:12px 0}
details.more[open] summary{border-bottom:1px solid var(--line);margin-bottom:8px}
@media (prefers-reduced-motion:reduce){a,.btn{transition:none}}

/* ---- sortable tables (sortable.js; progressive enhancement) ---- */
th[aria-sort] button.sort{all:unset;cursor:pointer;display:inline-flex;align-items:center;min-height:24px;white-space:normal;font:inherit;color:inherit;letter-spacing:inherit;text-transform:inherit;text-align:inherit}
th[aria-sort] button.sort:hover{color:var(--accent-hover)}
th[aria-sort] button.sort:focus-visible{outline:2px solid var(--accent);outline-offset:2px}
th[aria-sort] button.sort::after{content:"";display:inline-block;vertical-align:middle;margin:0 0 0 5px;width:0;height:0;border-left:4px solid transparent;border-right:4px solid transparent;border-top:5px solid currentColor;opacity:.3}
th[aria-sort=ascending] button.sort::after{border-top:0;border-bottom:5px solid currentColor;opacity:.9}
th[aria-sort=descending] button.sort::after{opacity:.9}

.tfilter{display:flex;gap:8px;align-items:center;margin:.8em 0 -.4em;font-size:.9rem;color:var(--muted)}
.tfilter input{padding:6px 10px;border:1px solid var(--line);border-radius:6px;background:var(--panel);color:var(--fg);font:inherit;min-width:0;width:16em;max-width:60%;min-height:40px}

.tdl{margin:-.6em 0 1.2em}
details.dsummary>summary{font:700 1.15rem/1.25 var(--f-display);margin:.6em 0;min-height:44px;display:flex;align-items:center;gap:.7em;list-style:none}
details.dsummary>summary::-webkit-details-marker{display:none}
details.dsummary>summary::before{content:"";flex:none;width:.5em;height:.5em;border:solid currentColor;border-width:0 2px 2px 0;transform:rotate(-45deg)}
details.dsummary[open]>summary::before{transform:rotate(45deg)}
details.dsummary.note>summary{font:400 var(--t-sm)/1.4 var(--f-body)}
details.dsummary>summary>h2{font:inherit;margin:0;padding:0;border:0}
@media (min-width:720px){details.dsummary.phone>summary{display:none}}
.downloads,.flinks{margin:.4em 0}
.hero-links a,.downloads a,.flinks a{display:inline-block;min-height:24px;line-height:24px}
.footer-info .downloads{margin:0}
.footer-info .downloads a:first-child{font-weight:700;min-height:44px;padding:10px 0}
.site-footer .flinks{display:flex;gap:0 14px;flex-wrap:wrap;border-bottom:1px solid #ffffff40;margin:12px 0}
.site-footer .flinks a{line-height:44px}
.facets{display:grid;grid-template-columns:repeat(auto-fit,minmax(230px,1fr));gap:10px;margin:.6em 0}
details.facet{border:1px solid var(--line);border-radius:8px;background:var(--panel);padding:6px 12px;margin:0}
details.facet summary{font-weight:700;min-height:32px;display:flex;align-items:center;gap:4px}
details.facet .sel{font-weight:400;color:var(--accent)}
details.facet .opts{max-height:15em;overflow-y:auto;padding:4px 0}
details.facet label.opt{display:flex;gap:6px;align-items:center;min-height:32px;padding:2px 0}
input[type=checkbox],input[type=radio]{width:24px;height:24px;flex:none;margin:0 2px}
details.facet label.opt .t{flex:1}
details.facet label.opt .n{color:var(--muted);font-variant-numeric:tabular-nums}
details.facet label.opt.zero{color:var(--muted)}
a.url{display:inline-block;max-width:15em;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;vertical-align:bottom}
#ptable td{font-size:.9rem}
.explore-links{display:flex;gap:8px;flex-wrap:wrap;margin:.2em 0 1em}
.pill{display:inline-flex;align-items:center;gap:6px;min-height:36px;padding:0 14px;border-radius:999px;border:1px solid var(--accent);background:var(--panel);
  font:700 .88rem/1 var(--f-display);text-decoration:none;color:var(--accent);transition:color .15s,border-color .15s}
.pill:hover{border-color:var(--accent-hover);color:var(--accent-hover)}
.recovery{display:grid;gap:16px;padding:clamp(28px,6vw,80px) 0}
.recovery h1{font-size:clamp(2rem,5vw,3.75rem);letter-spacing:-.035em;color:var(--proc);margin:.15em 0}
.recovery p{margin:0;color:var(--muted)}
.recovery .eyebrow-ink{color:var(--accent)}
.recovery a{display:flex;align-items:center;min-height:48px;font-weight:700}
.recovery-links a{border-top:1px solid var(--line);padding:12px 0;justify-content:space-between;gap:12px;font-size:1.1rem}
.recovery-links a::after{content:"";width:8px;height:8px;flex:none;transform:rotate(45deg);border:solid currentColor;border-width:2px 2px 0 0;margin-right:6px}
@media(min-width:48rem){.recovery{grid-template-columns:1fr 1fr;gap:6%;align-items:center}}
/* Company and ecosystem profiles */
.profile{padding-block:18px 40px;overflow-wrap:anywhere;line-height:1.48}
.profile .trail{font-size:var(--t-sm);color:var(--muted);margin:0 0 8px}
.profile h1{margin:0;font-size:clamp(1.9rem,5vw,3rem);letter-spacing:-.035em;color:var(--proc)}
.profile-facts,.profile-jumps,.overview-title{display:flex;flex-wrap:wrap;gap:6px 22px;align-items:center}
.profile-facts{margin:14px 0 18px}
.profile-facts .badge{font-size:.9rem}
.profile-jumps{border-block:1px solid var(--line);gap:0 22px}
.profile-jumps a,.profile .site-link,.profile .pill{display:inline-flex;align-items:center;min-height:44px;font-weight:700}
.profile-jumps a{min-height:52px}
.profile-jumps a:first-child{color:var(--proc);text-decoration-color:var(--accent);text-decoration-thickness:2px}
.profile h2{margin-top:1.25em;color:var(--proc);scroll-margin-top:12px}
.overview-title{justify-content:space-between;margin-top:24px}
.overview-title h2,.overview-title .explore-links{margin:0;border:0;padding:0}
.overview-title .pill{border-radius:6px;font-size:.95rem}
.profile .lede{margin:.65em 0}
.profile .fields{grid-template-columns:minmax(0,12rem) minmax(0,1fr);gap:0}
.profile .fields>*{border-top:1px solid var(--line);padding:8px 0;margin:0}
.profile .fields dt{padding-right:10px;font-size:.94rem}
.profile .fields dd>div+div{margin-top:8px}
.profile details.site{scroll-margin-top:10px}
.profile details.site>summary{position:relative;padding:12px 16px 12px 36px}
.profile details.site>summary::before{display:block;position:absolute;left:14px;top:19px;width:7px;height:7px;border-right:2px solid var(--accent);border-bottom:2px solid var(--accent);transform:rotate(-45deg)}
.profile details.site[open]>summary::before{transform:rotate(45deg)}
.profile .s-name{line-height:1.3}
.profile .site-link{float:right;margin-left:10px;font-size:.9rem}
.profile .srcs{margin:0}
.profile .srcs>summary{font-weight:700;min-height:44px;padding:10px 0;color:var(--accent);font-size:1rem}
.profile .site-gap{font-size:.94rem;margin:.4em 0 0}
.profile .srcs .table-wrap,.profile .s-body .fields{clear:both}
.profile .question{color:var(--warn-fg);background:var(--warn-bg);font-weight:700;padding:2px 5px}
.profile .s-badges .question{font-size:.85rem}
.profile .sources a,.profile td a{overflow-wrap:anywhere}
@media(min-width:641px){.profile table{overflow-wrap:normal}.profile thead th{min-width:6rem}}
@media(max-width:720px){
 .profile-facts{gap:8px 14px;font-size:.95rem}
 .profile-jumps{gap:0 16px}
 .profile-jumps a{min-height:44px}
 .profile .fields{grid-template-columns:minmax(0,33%) minmax(0,1fr)}
 .profile .fields dt{font-size:.88rem}
 .profile h2{font-size:1.32rem}
 .profile details.site .s-body{padding-inline:12px}
 .profile .pill{padding-inline:10px;font-size:.9rem}
 .profile table:not(.stack){min-width:38rem;overflow-wrap:normal}
 .profile table.stack td::before{flex:0 0 max(32%,5rem);overflow-wrap:normal}
 .profile table.stack td{gap:8px;text-align:left}
 .profile table.stack td a{min-width:0}
 .profile table.stack td:has(a+a){display:block}
 .profile table.stack td:has(a+a)::before,.profile table.stack td:has(a+a) a{display:block;margin-bottom:4px}
}
@media print{
 .profile .profile-jumps,.profile .tbar{display:none}
 .profile details::details-content{display:block;content-visibility:visible}
 .profile .table-wrap{overflow:visible}
 .profile table:not(.stack){min-width:0;overflow-wrap:anywhere}
 .profile h2,.profile summary{break-after:avoid}
 .profile tr{break-inside:avoid}
}

/* ---- programs & researchers finder ---- */
.eyebrow-ink{font:700 .75rem/1 var(--f-display);letter-spacing:.18em;text-transform:uppercase;color:var(--accent);margin:1.4em 0 0}
.experts{padding-block:clamp(20px,3vw,36px);line-height:1.45;overflow-wrap:anywhere}
.experts h1{font-size:clamp(1.9rem,7vw,3rem);letter-spacing:-.035em;color:var(--proc);margin:0}
.experts h2{color:var(--proc);margin:1em 0 .5em;border:0;padding:0}
.xscope{color:var(--muted);margin:.35rem 0 1.2rem;text-wrap:pretty}
.xfields{display:grid;grid-template-columns:minmax(0,1fr) 10em 12em;gap:10px 16px}
#xfinder label,#xorder{font-weight:700}
#xfinder input,.experts select{display:block;width:100%;min-height:46px;font-weight:400;margin-top:5px;border-color:var(--muted)}
#xfinder input{font-size:1.1rem;max-width:none;border-color:var(--accent)}
#xfinder input::placeholder{color:var(--muted);opacity:1}
#xfinder summary,#instfold>summary{color:var(--accent);font-size:1rem;margin:0}
#xfinder .filters{max-width:42rem;margin:8px 0}
#xfilters,#instfold{margin:4px 0}
#xactive{color:var(--muted);font-size:.9rem;margin-bottom:8px}
#xfilters[open]+#xactive,#xactive:empty{display:none}
.experts button{min-height:44px}
#clear,.xinst,#noinst{background:transparent;border:0;padding:0;font-weight:700;color:var(--accent);text-align:left}
#clear{float:right;margin-left:1em}
#clear:hover,.xinst:hover,#noinst:hover{text-decoration:underline;color:var(--accent-hover)}
#noinst{max-width:100%;overflow-wrap:anywhere}
#count{font-weight:700;min-height:1.6em}
.experts #count{clear:both;margin:0;padding:.9em 0;border-top:1px solid var(--line);color:var(--proc);font-size:1.08rem}
#xfallback{min-height:100vh}
#xfallback ul{columns:20rem;list-style:none;padding:0}
#xfallback li{break-inside:avoid;margin:0 0 6px}
#xfallback a{display:inline-block;padding:8px 0;min-height:44px}
#chips,.xs,.xviews,.xtabs{display:flex;flex-wrap:wrap;gap:6px;align-items:center}
#chips{min-height:5.6rem}
#xtopics{padding-bottom:12px}
.experts .xchip{min-height:32px;padding:4px 10px;background:var(--panel-2);border-color:transparent;color:var(--accent);font-size:.9rem;line-height:1.25}
.experts .xchip:hover{border-color:currentColor;color:var(--accent-hover)}
.xviews{justify-content:space-between;gap:10px}
.experts .tbar{margin:0;gap:8px;font-size:.92rem}
@media (min-width:900px){
  #insts .tbar:has(.tmsg:empty){float:right;margin-top:-48px}
  #insts .tcount{display:none}
  #insts .table-wrap{clear:both}
  #insts .tmsg:not(:empty){max-width:14rem}
}
.experts .tbar button{padding:6px 10px}
.experts .tmsg:empty{display:none}
.experts .tmsg input{max-width:100%}
.xtabs{gap:0}
.xtabs button{font-weight:700;color:var(--accent);padding:8px 16px}
.xtabs button:first-child{border-radius:6px 0 0 6px}
.xtabs button:last-child{border-radius:0 6px 6px 0}
.xtabs button[aria-pressed=true]{background:var(--accent);color:var(--accent-fg)}
#instfold[open]+#preview{display:none}
#preview>div{border-top:1px solid var(--line);padding-bottom:12px}
#preview .muted{font-size:.9rem}
#xorder{display:block;margin-bottom:8px}
@media (min-width:641px){#xorder{display:none}}
.xtable td,.xtable th{padding:4px 14px;vertical-align:middle}
.experts th[aria-sort] button.sort{min-height:38px;color:var(--fg)}
#to-programs{float:right;margin-top:-.4rem;display:flex;align-items:center;min-height:44px}
.xgroup h3{margin:1rem 0 0;background:var(--panel-2);padding:10px 12px;font-size:1.1rem}
.xgroup h3 .muted{font-weight:400;font-size:.9rem;display:inline-block;margin-left:.4em}
.xrows{list-style:none;margin:0;padding:0}
.xrows li{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1.25fr) minmax(0,1.7fr);gap:5px 16px;align-items:baseline;padding:14px 12px;border-top:1px solid var(--line)}
.xrows .xn{font-weight:700;display:flex;flex-direction:column}
.xrows .xr,.xwhy{color:var(--muted);font-size:.94rem;font-weight:400}
.xwhy{display:block;font-size:.85rem;margin-top:3px}
.xopen{display:block;margin-top:3px;color:var(--fg);font-weight:700}
.xmore{margin:1em 0;color:var(--accent);font-weight:700}
@media (max-width:719.98px){
  .xfields{grid-template-columns:minmax(0,1fr) minmax(0,1.2fr);column-gap:10px}
  .xfields label:first-child{grid-column:1/-1}
  .xrows li{grid-template-columns:minmax(0,1fr);padding:12px 4px}
  .experts .tbar{font-size:.86rem}
  .experts .tbar button{padding:6px 9px}
  .experts .tcount{display:none}
  .experts h2{font-size:1.3rem}
  .xtabs{width:100%}
  .xtabs button{flex:1}
  .xgroup h3{clear:both}
  .xgroup h3 .muted{display:block;margin:.3em 0 0}
  .experts select{padding-inline:7px}
}

/* ---- phone menu and the Views strip (shell) ---- */
.menu-btn{display:none;align-items:center;min-height:44px;padding:0 var(--s-4);border:1px solid rgba(255,255,255,.4);border-radius:8px;background:transparent;color:var(--on-deep);font:700 var(--t-sm)/1 var(--f-display);cursor:pointer}
.menu-btn:hover{border-color:#fff;background:rgba(255,255,255,.08)}
.menu-btn:focus-visible{outline:3px solid var(--light-blue)}
.menu-btn[aria-expanded=true]{background:rgba(255,255,255,.14);border-color:#fff}
@media (max-width:60rem){
  .menu-btn{display:inline-flex}
  .site-header nav{width:100%}
  .menu-btn:not([hidden])[aria-expanded=false]+nav,
  .site-header:has(.menu-btn:not([hidden])[aria-expanded=false]) + .views[data-in-menu]{display:none}
  .site-header nav ul{flex-direction:column;gap:0;padding-bottom:var(--s-2)}
  .site-header nav a{display:block;padding:14px 0;border-bottom:1px solid rgba(255,255,255,.14);font-size:var(--t-sm)}
}
.views{position:relative;z-index:4;background:var(--panel-2);border-bottom:1px solid var(--line)}
.views ul{list-style:none;margin:0;padding:0;display:flex;flex-wrap:wrap;gap:0 var(--s-5)}
.views a{display:inline-flex;align-items:center;min-height:44px;font:700 var(--t-sm)/1.2 var(--f-display);text-decoration:none;border-bottom:3px solid transparent;color:var(--fg)}
.views a:hover{color:var(--accent-hover);border-bottom-color:currentColor}
.views a:focus-visible{outline-offset:-2px}
@media (max-width:32rem){
  .views ul{column-gap:clamp(12px,15vw - 36px,24px)}
  .views a{font-size:.875rem}
}
.views a[aria-current=page]{border-bottom-color:var(--accent);color:var(--accent)}

@media (max-width:359px){
  .site-header .wrap{column-gap:6px}
  .site-header .brand{font-size:1rem;gap:5px}
  .site-header .menu-btn{padding:0 10px}
}
/* ---- Home directory and PIC-18 county map ---- */
.site-header a:focus-visible,.site-footer a:focus-visible{outline-color:var(--lime)}
.entry{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1.08fr);gap:5%;align-items:center;padding:36px 0 40px}
.entry h1{font-size:clamp(2.2rem,4.6vw,3.75rem);letter-spacing:-.035em;line-height:1.04;color:var(--proc)}
.entry-intro{max-width:36rem}
.entry-intro p{margin:.5em 0 1em}
.entry-intro .edition{font-size:.85rem;font-weight:700;letter-spacing:.08em;text-transform:uppercase;color:var(--accent);margin:0 0 1.4rem}
.entry-intro .scope{font-size:1.22rem;line-height:1.5;max-width:25em;text-wrap:pretty}
.entry-intro strong{font-weight:700;color:var(--proc)}
.entry label{display:block;font-weight:700;margin:1.7rem 0 .4rem}
.entry-field{display:flex;gap:8px}
.entry input{min-width:0;max-width:none;min-height:54px;border:1px solid var(--accent);font-size:1.1rem}
.entry button{background:var(--deep);color:var(--on-deep);display:flex;gap:10px;align-items:center;font-weight:700;padding:0 1.5em;border:0}
.entry button svg{width:19px;height:19px;stroke:var(--lime)}
.entry button:hover{background:var(--blue-dark)}
@media (prefers-color-scheme:dark){.entry button{background:var(--blue-dark);border:1px solid var(--light-blue)}}
.entry input::placeholder{color:var(--muted);opacity:1}
.entry-links{display:flex;flex-wrap:wrap;gap:0 1.5rem;margin-top:6px}
.entry-links a,.entry-national a,.research-links a{display:inline-flex;align-items:center;min-height:44px;font-weight:700}
.entry-national{border-top:1px solid var(--line);margin-top:1.25rem;padding-top:.75rem}
.entry-national a{font-size:clamp(1rem,4.5vw,1.125rem)}
#county-picker{container-type:inline-size;position:relative;margin:0}
.map-note{position:absolute;left:0;top:2%}
.map-note h2{color:var(--proc);font-size:1.3rem;border:0;padding:0;margin:0}
.map-note p{margin:.15em 0 .6em;font-size:.95rem}
.owner-key{display:flex;flex-wrap:wrap;gap:.75rem;font-size:.83rem;font-weight:700}
.owner-key span{display:flex;gap:5px;align-items:center}
.owner-key span:before{content:"";width:13px;height:13px;background:var(--ink);border:1px solid var(--proc)}
.tone0{--ink:#d6e9ea}.tone1{--ink:#84c5cd}.tone2{--ink:#15727f}.tone3{--ink:#073f49}
.county-map{display:block;width:100%;height:auto}
.county-map .land{fill:var(--ink);stroke:#44727a;stroke-width:1.5;stroke-linejoin:round}
.county-map .tone2 .land,.county-map .tone3 .land{stroke:#f0f9fa;stroke-width:2}
.county-map text{text-anchor:middle;font:bold 15px var(--f-body);fill:var(--deeper)}
.county-map a{cursor:pointer}
.county-map .leader .outside{fill:var(--proc)}
.county-map .leader .outside,.county-map .leader line{display:none}
.county-map .total{font-size:21px;font-variant-numeric:tabular-nums}
.county-map .tone2 text,.county-map .tone3 text{fill:var(--on-deep)}

.county-map line{stroke:var(--proc);stroke-width:1.6}
.county-map a:hover .land,.county-map a:focus .land{fill:var(--lime);stroke:var(--deeper);stroke-width:3}
.county-map a:hover text,.county-map a:focus text{fill:var(--deeper)}
.county-map a.coast:is(:hover,:focus) .place,.county-map a.leader:is(:hover,:focus) .outside{fill:var(--proc);text-decoration:underline}
.county-map .coast .place{fill:var(--proc)}
.county-map a:focus-visible{outline:3px solid var(--proc);outline-offset:1px}
.county-list{display:none}
.county-count-note{color:var(--muted);font-size:.9rem;text-align:center;margin:.3rem auto 0}
@container (max-width:32rem){
  .map-note{position:static;margin-bottom:12px}
  .county-map .leader .place{display:none}
  .county-map .leader .outside,.county-map .leader line{display:block}
  .county-map text{font-size:19.5px}
  .county-map [data-county=Summit] .place{font-size:17px}
  .county-map .total{font-size:25px}
  .county-list{display:block;margin-bottom:.6rem}
  .county-list summary{cursor:pointer;font-weight:700;color:var(--accent);min-height:44px;line-height:44px}
  .county-list[open]+.county-map{display:none}
  .county-list div{display:grid;grid-template-columns:repeat(auto-fit,minmax(8rem,1fr));column-gap:1rem}
  .county-list a{display:flex;justify-content:space-between;align-items:center;min-height:44px;border-top:1px solid var(--line);gap:4px;font-size:.95rem}
}
.research{display:grid;grid-template-columns:1fr 3fr;gap:1rem;border-block:1px solid var(--line);padding:1.5rem 0}
.research h2{margin:.3rem 0;border:0;color:var(--proc)}
.research-links{display:grid;grid-template-columns:repeat(2,1fr);column-gap:1rem}
.research-links a{justify-content:space-between;border-bottom:1px solid var(--line);text-decoration:none}
.research-links a:after{content:"→";margin-left:6px}
.research-links a:hover{text-decoration:underline}
.home-totals .card{display:grid;grid-template-columns:6rem 2fr 4fr;align-items:baseline;gap:.5rem;background:none;box-shadow:none;border:0;border-radius:0;border-top:1px solid var(--line);padding:.6rem 0}
.home-totals .big{font-size:1.45rem}
@media (max-width:68rem){
  .entry{grid-template-columns:minmax(0,1fr);gap:1rem;width:min(100%,38rem);margin:auto;padding:1rem 0}
  .research{display:block}
  .entry h1{font-size:clamp(2rem,8.6vw,3.5rem)}
  .entry-intro .scope{font-size:1.06rem}
  .entry-intro .edition{margin-bottom:.75rem}
  .entry button{padding:0 .85rem;gap:6px}
  .entry input{font-size:1rem}
  .entry label{margin-top:1rem}
  .entry-national{margin-top:.35rem;padding-top:.25rem}
}
@media (max-width:44rem){
  .research-links{grid-template-columns:1fr}
  .home-totals .card{grid-template-columns:4.5rem 1fr}
  .home-totals .filter{grid-column:2}
}
@media (max-width:359px){.entry button svg{display:none}.entry-national a{font-size:.97rem}}
@media (forced-colors:active){
  .county-map .land{fill:Canvas;stroke:CanvasText}
  .county-map text{fill:CanvasText!important}
}

/* Regional directory. Counts, search and filters follow the same reading order at every width. */
.dir-head,.dir-links,.dir-actions,#dchips,#dpager,#dend{display:flex;align-items:center;gap:6px 10px;flex-wrap:wrap}
.dir-head{padding:1.1rem 0 .25rem;border-bottom:2px solid var(--accent);gap:0 1.5rem}
.dir-head h1,.dir-head .lede{width:100%;margin:0 0 .25rem}
.dir-links{gap:0 1rem;font-weight:700}
.dir-links a,#plain a,.dir-static tbody a,#counts a{display:inline-flex;align-items:center;min-height:32px}
.dir-head #units>summary,.directory details.dsummary>summary{margin:0}
.dir-head #units{margin-right:auto}
.directory{line-height:1.4;overflow-wrap:anywhere;padding-top:.5rem}
.directory :is(button,select,summary){min-height:44px}
#counts table{font-size:.92rem;line-height:1.22;margin-bottom:1rem}
#counts caption{padding:4px 0 10px;font-weight:400}
#counts :is(td,th){padding:4px 6px;vertical-align:middle}
#counts th.num{letter-spacing:0;font-size:.78rem}
#counts tbody th{padding-block:0}
#counts .total>*{background:var(--deep);color:white;padding-block:6px}
#counts a{display:flex;min-height:28px;padding-block:4px;text-decoration:none}
#counts tr:has(a:hover){background:var(--panel-2)}
#counts a:hover{text-decoration:underline}
#find{scroll-margin-top:24rem;min-width:0}
.dir-query p{margin:.45rem 0}
.dir-query strong{font-size:1.15rem}
#dq{max-width:none;display:block;margin-top:.4rem;border-color:var(--muted);min-height:48px}
#dchips button{font-size:.88rem;line-height:1.2;padding:5px 9px;color:var(--accent);font-weight:700;overflow-wrap:anywhere}
#dchips #dreset{background:transparent;border:0;text-decoration:underline}
#refine .facets{grid-template-columns:minmax(0,1fr);gap:0;margin:0}
#refine details.facet,#refine details.more{background:none;border:0;border-top:1px solid var(--line);border-radius:0;padding:0;margin:0}
#refine details summary{font-size:1rem;display:list-item;align-content:center;padding:.4rem 0}
#refine .opts{max-height:none}
#refine>p{margin:0 0 .6rem;color:var(--muted)}
#refine .opt{cursor:pointer;font-size:.94rem;scroll-margin-block:3.5rem}
#refine .opt:has(:checked){font-weight:700;color:var(--accent)}
#refine .banner{padding:6px;margin:0}
#refine .banner p{margin:0;font-size:.9rem}
.dir-status{margin:.85rem 0 .55rem;font-weight:700}
#dstatus{display:block}
.dir-actions{gap:6px;font-size:.94rem}
.dir-actions :is(button,select){padding-inline:.65rem;height:44px}
#dfind:has(#dlist[hidden]) #refine :is(.n,p.small){visibility:hidden}
#ddl,#dapply{background:var(--deep);color:white;border-color:var(--deep);font-weight:700}
#ddl:enabled:hover,#dapply:hover{background:var(--blue-dark)}
#ddl:focus-visible,#dapply:focus-visible{outline-color:var(--accent)}
#dsort{margin-left:auto}
#dmsg:not(:empty){flex-basis:100%}
#dmsg input{font:inherit;width:100%}
#dleft:empty{display:none}
#dpager,#dend{justify-content:space-between;font-size:.9rem;margin:.7rem 0}
#dtable,#dtable tbody,#dtable tr,#dtable tbody th,#dtable td{display:block;text-align:left;white-space:normal;padding:0;border:0}
#dtable{margin:.8rem 0;width:100%;background:var(--panel);line-height:1.4}
#dtable tr:not(.total){padding:12px 16px 2px;border-bottom:1px solid var(--line)}
#dtable .total th{padding:8px 16px;background:var(--deep);color:var(--on-deep);font-size:.92rem}
#dtable th a{display:inline-block;color:var(--accent);font-size:1.15rem;text-decoration-thickness:1px;padding-bottom:4px}
#dtable .badge{margin-left:.35rem}
#dtable th a,#dtable small{vertical-align:baseline}
#dtable th a:hover{color:var(--accent);text-decoration:underline}
#dtable td:before{display:none}
.premise+.premise{border-top:1px solid var(--line);margin-top:4px;padding-top:4px}
.premise .matched{font-weight:bold}
.premise small,.dir-static td a small{display:inline-block;color:var(--muted);font-size:.85rem;margin-left:.4rem}
.premise a{display:block;padding:4px 0;min-height:30px;color:var(--fg);text-decoration-color:var(--accent)}
.premise a:hover{color:var(--accent-hover)}
#dtable .hit{font-weight:400;color:var(--fg);margin:3px 0;border-left:3px solid var(--accent);padding-left:.5rem}
#dtable .fallback{margin-top:6px;font-weight:700}
#dtable summary,#plain summary{cursor:pointer;align-content:center;color:var(--accent);font-weight:700;font-size:.9rem}
#dtable dl{display:grid;grid-template-columns:1fr 2fr;gap:8px 12px;font-size:.94rem;margin:.25rem 0 1rem}
#dtable dt{font-weight:700}
#dtable dd{margin:0}
.dir-static .table-wrap{overflow:visible}
.dir-static table{overflow-wrap:anywhere;table-layout:fixed}
.dir-static thead th:first-child{width:23%}
.dir-static th:nth-child(2){width:30%}
.dir-static th:nth-child(3),.dir-static th:nth-child(4){width:7%}
.dir-static thead th:last-child{width:12%}
.dir-static td a{display:block;padding:4px 0}
.disclosure{display:flex;flex-wrap:wrap;gap:0 .65rem;align-items:center;margin:.25rem 0}
#forms-hint{display:inline-block}
.disclosure a{font-weight:600}
@media(max-width:36rem){.disclosure strong{flex-basis:100%}}
.dir-static .dir-links{margin:0;column-gap:1.25rem}
@media(min-width:64.01rem){
  .directory{display:grid;grid-template-columns:27% minmax(0,1fr);gap:2rem}
  #dfind{display:grid;grid-template-columns:minmax(0,1fr) 30%;grid-template-rows:auto 1fr;gap:0 2rem}
  #dfilters{display:contents}
  #refine{grid-area:1/2/3;padding-left:1.25rem;border-left:1px solid var(--line)}
  #counts{align-self:start}
}
@media(max-width:64rem){
  #counts[open]{max-width:36rem}
  .dir-head h1,.dir-static h1{font-size:clamp(1.55rem,5.8vw,2rem)}
  .dir-head .lede{font-size:1rem;line-height:1.4}
  #find{scroll-margin-top:4rem}
  .dir-head{gap:0 .6rem;padding-top:.75rem}
  .dir-head #units>summary{font-size:.87rem}
  .dir-head .dir-links{gap:.7rem;font-size:.92rem}
  #refine{border-block:1px solid var(--line)}
  #dapply{position:sticky;bottom:0;width:100%}
  #counts a,#refine .opt,.dir-links a,#plain a,.premise a,#dtable th a,.dir-static tbody a{min-height:44px;align-content:center}
  .dir-static table,.dir-static tbody,.dir-static table tr{display:block;width:100%}
  .dir-static table thead{position:absolute;clip-path:inset(50%);width:1px;height:1px;overflow:hidden}
  .dir-static table tr{padding:10px 12px;border-top:1px solid var(--line)}
  .dir-static table tbody :is(th,td){display:block;width:auto;text-align:left;border:0;padding:3px 0;white-space:normal}
  .dir-static table td[data-label]::before{content:attr(data-label) " · ";color:var(--muted);font-size:.9rem}
  .dir-static table td:nth-child(2)::before{display:none}
}
@media(max-width:36rem){
  .dir-actions{font-size:.87rem}
  .dir-actions :is(button,select){padding-inline:.4rem}
  #dpager{display:grid;grid-template-columns:auto 1fr auto;gap:4px}
  #dpager button,#dend button{padding:4px 6px}
  #dpos{text-align:center}
  .premise small,.dir-static td a small{display:block;margin-left:0}
  #dtable dl{grid-template-columns:1fr;gap:2px}
  #dtable dd{margin-bottom:6px}
}

/* ---- one table toolbar, above every table: count, filter, Download these rows (CSV), Copy link ---- */
.tbar{display:flex;flex-wrap:wrap;gap:var(--s-2) var(--s-4);align-items:center;margin:var(--s-4) 0 var(--s-2)}
.tbar .tcount{font-weight:700;margin-right:auto}
.tbar .tfilter{margin:0}
.tbar button{min-height:44px}
.tbar .tmsg{color:var(--muted);font-size:var(--t-sm)}

/* ---- Atlas-wide organization search ---- */
.national{padding-block:24px 40px;overflow-wrap:anywhere}
.national h1{font-size:clamp(1.8rem,7.8vw,3rem);letter-spacing:-.035em;color:var(--proc);margin:0}
.national-scope{color:var(--muted);margin:6px 0 22px}
.national-scope strong{color:var(--proc)}
.national form{display:grid;grid-template-columns:2fr 1fr 1.5fr;gap:10px 16px}
.national label{font-weight:700;min-width:0}
.national :is(select,button,input[type=search]){font-size:1rem;min-height:44px}
.national form :is(select,input[type=search]){display:block;width:100%;max-width:none;min-width:0;margin-top:4px;font-weight:400;border-color:var(--accent)}
/* WebKit's native select can ignore min-height. Keep the system arrow in forced colors. */
@media (forced-colors:none){
  .national select{appearance:none;padding-right:28px;
    background:linear-gradient(45deg,transparent 50%,currentColor 50%) right 15px center / 5px 5px no-repeat,
               linear-gradient(135deg,currentColor 50%,transparent 50%) right 10px center / 5px 5px no-repeat var(--panel)}
}
.national input::placeholder{color:var(--muted);opacity:1}
.national-options,.national-bar,.national #pages{display:flex;align-items:center;gap:8px;flex-wrap:wrap}
.national-options{grid-column:1/-1;justify-content:space-between}
.national-options label{display:flex;align-items:center;gap:8px;min-height:44px;font-size:var(--t-sm);font-weight:400;flex:1}
.national #tomb{flex:none;accent-color:var(--accent);margin:0}
.national button{color:var(--accent);font-weight:700;font-size:var(--t-sm);border-color:currentColor}
.national button:hover{color:var(--accent-hover)}
.national button:disabled{color:var(--muted);border-color:var(--line);cursor:default}
.national #clear-search{border:none;background:none;text-decoration:underline}
.national-place{margin:4px 0 16px;color:var(--muted);font-size:var(--t-sm)}
.national-place a{display:inline-block;font-weight:700}
.national #ring{text-overflow:ellipsis}
.national #count span{display:block;font-weight:400;font-size:var(--t-sm);color:var(--muted)}
.national-bar{border-top:2px solid var(--proc);padding-block:12px}
.national #count{margin:0 auto 0 0;font-weight:700;color:var(--proc);flex:1 1 10rem;scroll-margin-top:12px}
.national #message{max-width:100%}
.national #message input{max-width:100%}
.national #pages{justify-content:space-between}
.national #next,.national #more,.national #retry{background:var(--deep);color:var(--on-deep)}
.national #next:disabled{color:var(--muted);background:var(--panel)}
.national .results{margin:0;line-height:1.45}
.national .results li{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1fr);column-gap:24px;align-items:baseline;padding:14px 0}
.national .results a{font-size:var(--t-lg);font-weight:700}
.national .results li>div:not(.meta){grid-column:1}
.national .results .meta{grid-column:2}
.national .results .meta:first-of-type,.national .results div:not(.meta)+.meta{grid-row:1}
@media (max-width:850px){
  .national{padding-top:16px}
  .national-scope{margin-bottom:14px}
  .national form{grid-template-columns:repeat(2,minmax(0,1fr));gap:8px 12px}
  .national form>label:first-child{grid-column:1/-1}
  .national #pages{width:100%;max-width:24rem}
  .national #pages button{padding-inline:8px}
  .national .results li{display:block;padding:8px 0 12px}
  .national .results a{display:flex;align-items:center;min-height:44px}
}
@media (max-width:359px){.national #page{font-size:.875rem;padding-left:5px}
  .national #pages{gap:4px}
  .national #pages button{padding-inline:6px}
  .national :is(.national-scope,.national-place,.national-options){font-size:var(--t-sm);line-height:1.35}
  .national .national-bar{padding-block:8px}}

/* ---- Ohio county profiles and comparison tables ---- */
.oh-counties{padding-block:16px 36px}
.oh-counties h1{font-size:clamp(2rem,4vw,3rem);letter-spacing:-.035em;color:var(--proc)}
.oh-counties h2{color:var(--proc);border:0;margin:1.25em 0 .35em;padding:0}
.oh-counties h2 span{display:block;font:400 1rem/1.5 var(--f-body);color:var(--muted);margin-top:4px}
.county-path{margin:0;font-size:var(--t-sm);font-weight:700;color:var(--muted)}
.county-counts{display:flex;flex-wrap:wrap;gap:12px 4rem}
.county-counts p{margin:0;color:var(--muted)}
.county-counts strong{font-size:2rem;line-height:1.1;color:var(--proc)}
.county-jump{display:flex;flex-wrap:wrap;gap:0 1.5rem;border-block:1px solid var(--line);background:var(--bg)}
.county-jump a,.county-names a{display:flex;align-items:center;min-height:44px;font-weight:700}
.county-names{columns:8rem;column-gap:1.25rem;margin-bottom:2rem}
.county-names a{break-inside:avoid;border-bottom:1px solid var(--line)}
.oh-counties .tbar{gap:8px;margin-top:10px}
.oh-counties .tfilter{flex:1 1 11rem;min-width:0}
.oh-counties .tfilter input{flex:1;max-width:24rem;min-height:44px;border-color:var(--accent);font-size:1rem}
.oh-counties .tfilter input::placeholder{color:var(--muted);opacity:1}
.oh-counties .tbar button{font-size:var(--t-sm);font-weight:700;color:var(--accent);border-color:currentColor}
.oh-counties .tbar button:hover{color:var(--accent-hover)}
.oh-counties .tbar button:disabled{color:var(--muted);cursor:default}
.oh-counties .table-wrap{line-height:1.45}
.oh-counties caption{font-size:var(--t-sm);font-weight:400}
.oh-counties tbody td:first-child a{font-weight:700}
@media (min-width:641px){.county-sites td:nth-child(7){width:24%}}
@media (min-width:641px) and (max-width:1000px){
  .oh-counties :is(th,td){padding:7px 5px}
  .oh-counties table{font-size:.9rem}
  .county-sites td:nth-child(-n+3){overflow-wrap:anywhere;hyphens:auto}
  .county-sites th:nth-child(2) button{width:6rem}
  .oh-counties thead th{letter-spacing:0;text-transform:none}
}
@media screen and (min-width:20rem) and (min-height:32rem){
  .county-sections{position:sticky;top:0;z-index:2}
  .oh-counties :is(h2,a,button,input,[tabindex]){scroll-margin-top:4rem}
}
@media (max-width:640px){
  .oh-counties{overflow-wrap:anywhere}
  .county-counts{gap:8px;font-size:.875rem}
  .county-counts p{flex:1 1 auto}
  .county-counts+p{margin:10px 0;line-height:1.4}
  .county-jump{justify-content:space-between;gap:0 .75rem;font-size:var(--t-sm)}
  .oh-counties h2{font-size:1.25rem;margin-top:1rem}
  .oh-counties .tbar button{padding-inline:6px}
  .oh-counties table.stack tr{grid-template-columns:repeat(2,minmax(0,1fr))}
  .oh-counties table.stack td::before{flex:none;max-width:36%;letter-spacing:0;text-transform:none}
  .oh-counties table.stack td.num::before{max-width:none}
  .county-sites table.stack tbody td:first-child{display:block;text-align:left;font-size:1.125rem}
  .county-sites table.stack tbody td:first-child::before{display:none}
  .oh-counties table.stack tbody a{display:inline-flex;align-items:center;min-height:40px}
}

/* ---- explorers: the graph, map + network and trade-show pages render inside the shell as one full-width stage ---- */
main.viz{max-width:none;padding:0;position:relative;height:max(540px,calc(100svh - 140px));overflow:hidden;font-size:15px;line-height:1.45}
.viz h1,.viz h2,.viz h3{border:0;margin:0;padding:0;text-wrap:balance}
.viz .stage,.viz canvas.stage{position:absolute;inset:0;width:100%;height:100%}
.viz .rail{position:absolute;top:12px;left:var(--s-4);width:300px;max-height:calc(100% - 24px);overflow:auto;z-index:2;display:flex;flex-direction:column;gap:14px;padding:var(--s-4);
  background:color-mix(in srgb,var(--panel) 92%,transparent);border:1px solid var(--line);border-radius:10px;backdrop-filter:blur(8px)}
.viz .vhead h1{font:700 var(--t-xl)/1.1 var(--f-display)}
.viz .vhead p{margin:2px 0 0;color:var(--muted);font-size:13px}
.viz .stat{font:500 12px/1.45 var(--f-body);color:var(--muted);font-variant-numeric:tabular-nums}
.viz .stat b{color:var(--fg);font-weight:700}
.viz fieldset{border:0;margin:0;padding:0;display:flex;flex-direction:column;gap:6px;background:none;border-radius:0}
.viz legend{font:700 12px/1 var(--f-display);letter-spacing:.12em;text-transform:uppercase;color:var(--muted);margin-bottom:6px;padding:0}
.viz .btns{display:flex;gap:6px;flex-wrap:wrap}
.viz .btn{display:inline-flex;align-items:center;min-height:36px;padding:6px 10px;border-radius:6px;border:1px solid var(--line);background:var(--panel-2);color:var(--fg);cursor:pointer;font:700 13px/1.2 var(--f-body);text-decoration:none}
.viz .btn:hover{border-color:var(--accent);background:var(--panel-2);color:var(--fg)}
.viz .btn.primary{background:var(--accent);color:var(--accent-fg);border-color:var(--accent)}
.viz .btn[aria-pressed=true]{border-color:var(--accent);color:var(--accent)}
.viz .seg{display:grid;grid-template-columns:repeat(3,1fr);background:var(--panel-2);border:1px solid var(--line);border-radius:7px;padding:2px}
.viz .seg input{position:absolute;opacity:0;pointer-events:none}
.viz .seg label{display:flex;align-items:center;justify-content:center;min-height:36px;border-radius:5px;cursor:pointer;font-size:13px;color:var(--muted)}
.viz .seg input:checked+label{background:var(--panel);color:var(--fg);box-shadow:0 0 0 1px var(--line);font-weight:700}
.viz .seg input:focus-visible+label{outline:3px solid var(--accent)}
.viz .morph{display:grid;grid-template-columns:1fr 1fr;border:1px solid var(--line);border-radius:8px;overflow:hidden}
.viz .morph button{min-height:44px;padding:0 6px;border:0;border-radius:0;background:var(--panel-2);color:var(--muted);font:700 15px/1 var(--f-display);cursor:pointer}
.viz .morph button[aria-pressed=true]{background:var(--accent);color:var(--accent-fg)}
.viz .morph button:focus-visible{outline:3px solid var(--accent);outline-offset:-3px}
.viz .toggles{display:grid;grid-template-columns:1fr 1fr;gap:0 10px}
.viz .toggles label,.viz .opt{display:flex;align-items:center;gap:8px;min-height:28px;font-size:13.5px;cursor:pointer}
.viz input[type=checkbox]{accent-color:var(--accent);margin:0;width:24px;height:24px;flex:none}
.viz .sw{width:10px;height:10px;border-radius:50%;flex:none;display:inline-block}
.viz .search{position:relative}
.viz .search input{width:100%;max-width:none;box-sizing:border-box;min-height:40px;padding:9px 11px;border-radius:7px;border:1px solid var(--line);background:var(--panel-2);color:var(--fg);font:14px var(--f-body)}
.viz .sugg{position:absolute;left:0;right:0;top:calc(100% + 4px);background:var(--panel);border:1px solid var(--line);border-radius:7px;overflow:hidden;z-index:5}
.viz .sugg button{display:flex;width:100%;justify-content:space-between;gap:8px;min-height:36px;padding:7px 10px;border:0;border-radius:0;background:none;color:var(--fg);font:13.5px var(--f-body);text-align:left;cursor:pointer}
.viz .sugg button:hover,.viz .sugg button:focus-visible{background:var(--panel-2)}
.viz .sugg small{color:var(--muted);font-size:11px;white-space:nowrap}
.viz .hint,.viz .foot{margin:0;font-size:12.5px;color:var(--muted)}
.viz .foot{font-size:11px;line-height:1.4}
.viz .card{position:absolute;top:12px;right:var(--s-4);width:340px;max-height:calc(100% - 24px);overflow:auto;z-index:3;box-shadow:none;
  background:var(--panel);border:1px solid var(--line);border-radius:10px;padding:var(--s-4);display:flex;flex-direction:column;gap:10px}
.viz .card .kind{font:700 12px/1 var(--f-display);letter-spacing:.12em;text-transform:uppercase}
.viz .card h2{font:700 24px/1.1 var(--f-display)}
.viz .card p{margin:0}
.viz .card h3{margin:4px 0 0;font:700 12px/1 var(--f-display);letter-spacing:.12em;text-transform:uppercase;color:var(--muted)}
.viz .card a{color:var(--accent)}
.viz .meta{display:grid;grid-template-columns:auto 1fr;gap:3px 12px;font-size:13.5px;margin:0}
.viz .meta dt{color:var(--muted)}
.viz .meta dd{margin:0;min-width:0;overflow-wrap:anywhere}
.viz .mono{font-size:12px}
.viz .chips{display:flex;flex-wrap:wrap;gap:5px}
.viz .chip{display:inline-block;border:1px solid var(--line);background:var(--panel-2);color:var(--fg);border-radius:999px;padding:3px 9px;font:12.5px var(--f-body);cursor:pointer}
.viz .chip:hover,.viz .chip:focus-visible{border-color:var(--accent)}
.viz .close{position:absolute;top:6px;right:6px;border:0;background:none;color:var(--muted);font-size:20px;cursor:pointer;line-height:1;min-height:44px;min-width:44px;padding:0}
.viz .legend{display:flex;flex-direction:column;gap:4px;font-size:13px}
.viz .legend div{display:flex;align-items:center;gap:8px}
.viz .tip{position:absolute;pointer-events:none;z-index:4;background:var(--panel);border:1px solid var(--line);border-radius:6px;padding:5px 8px;font-size:13px;max-width:260px}
.viz .tip small{display:block;color:var(--muted);font-size:11px}
/* the trade-show stage is deliberately dark, in both colour schemes: a single look for big screens */
.viz.dark{--bg:#052e36;--panel:rgba(7,63,73,.9);--panel-2:#0a4a55;--fg:#eef3f2;--muted:#a9c2c3;--line:rgba(102,215,222,.24);--accent:#66d7de;--accent-hover:#dba8c9;--accent-fg:#052e36;
  --r1:#66c0d2;--r2:#e0a040;--r3:#c98ab2;--r4:#f08a64;--r5:#b8d637;--rx:#b0b3ae;background:var(--bg);color:var(--fg);color-scheme:dark}
.viz.dark a{color:var(--accent)}
/* below 720 px an explorer is a plain summary with links (explorer.js loads nothing there); the legend and the shell header stay */
.viz-summary{display:none}
.viz-summary .vlegend{list-style:none;margin:0;padding:0;display:grid;gap:var(--s-2)}
.viz-summary .vlegend li{display:flex;align-items:center;gap:var(--s-2)}
.viz-summary .sw{width:12px;height:12px;border-radius:50%;flex:none;display:inline-block}
.viz-summary .btns{margin:var(--s-4) 0}
.viz-summary .btn{display:inline-flex;align-items:center;min-height:44px;padding:0 var(--s-4);border-radius:8px;border:1px solid var(--accent);background:var(--panel);color:var(--accent);font:700 var(--t-sm)/1.2 var(--f-body);text-decoration:none}
.viz-summary .btn.primary{background:var(--accent);color:var(--accent-fg)}
@media (max-width:719.98px){
  main.viz{height:auto;overflow:visible}
  .viz-summary{display:block;padding:var(--s-5) var(--s-4)}
  .viz .stage,.viz .rail,.viz .card,.viz .tip,.viz .title,.viz .bar,.viz .caption{display:none!important}
}
@media (prefers-reduced-motion:reduce){.viz *{scroll-behavior:auto!important}}

"""

MAP_JS = r"""(function () {
  'use strict';
  // Ring colours come from the page's own tokens (--r1..--r5, --rx in style.css), so the dots, the key and every other page agree.
  var COLORS = {};
  function readColors() { var css = getComputedStyle(document.documentElement); ['1', '2', '3', '4', '5', 'x'].forEach(function (k) { COLORS[k] = css.getPropertyValue('--r' + k).trim(); }); }
  readColors();
  var RING_NAMES = {'1': 'Core Producers & Processors', '2': 'Materials, Compounding & Formulated Polymers',
    '3': 'Value Chain', '4': 'Downstream OEMs & Heavy Users', '5': 'Ecosystem'};
  var status = document.getElementById('map-status');
  function el(tag, text, attrs) {
    var n = document.createElement(tag);
    if (text !== undefined && text !== null) n.textContent = text;
    if (attrs) Object.keys(attrs).forEach(function (k) { n.setAttribute(k, attrs[k]); });
    return n;
  }
  if (typeof L === 'undefined') {
    status.textContent = 'The map library (Leaflet) could not be loaded. Check your connection; the county pages and search still work offline.';
    return;
  }
  fetch('sites.json').then(function (r) {
    if (!r.ok) throw new Error('HTTP ' + r.status);
    return r.json();
  }).then(init).catch(function (e) {
    status.textContent = 'Could not load sites.json (' + e.message + '). If you opened this file directly from disk, serve the folder over http instead (see docs/SITE_HOWTO.md).';
  });

  function init(data) {
    var C = {}; data.cols.forEach(function (c, i) { C[c] = i; });
    var rows = data.rows;
    var map = L.map('map', {preferCanvas: true}).setView([40.5, -96], 4);
    L.tileLayer('https://tile.openstreetmap.org/{z}/{x}/{y}.png', {
      maxZoom: 18,
      attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors'
    }).addTo(map);
    var canvas = L.canvas({padding: 0.5});
    var group = L.layerGroup().addTo(map);
    var markers = rows.map(function (r) {
      var key = r[C.ring] || 'x';
      var m = L.circleMarker([r[C.lat], r[C.lon]], {
        renderer: canvas, radius: 5, weight: 1, color: '#222', fillColor: COLORS[key] || COLORS.x, fillOpacity: 0.85
      });
      m.ringKey = key;
      m.bindPopup(function () { return popup(r); });
      return m;
    });
    matchMedia('(prefers-color-scheme: dark)').addEventListener('change', function () {   // the key follows the scheme; so do the dots
      readColors(); markers.forEach(function (m) { m.setStyle({fillColor: COLORS[m.ringKey] || COLORS.x}); });
    });

    function popup(r) {
      var box = el('div');
      box.appendChild(el('strong', r[C.name]));
      var org = data.orgs[r[C.org]];
      var lines = [];
      var p = el('div'); p.appendChild(document.createTextNode('Parent organization: '));
      if (org) { p.appendChild(el('a', org, {href: 'orgs/' + r[C.org] + '.html'})); }
      else { p.appendChild(document.createTextNode(r[C.org])); }
      box.appendChild(p);
      box.appendChild(el('div', 'Address: ' + [r[C.street] || 'Street not recorded', r[C.city], [r[C.st], r[C.zip]].filter(Boolean).join(' ')].filter(Boolean).join(', ')));
      var ring = r[C.ring] ? 'Ring ' + r[C.ring] + ' (' + (RING_NAMES[r[C.ring]] || '') + ')' + (r[C.inh] ? ' *' : '') : 'Ring not recorded';
      box.appendChild(el('div', ring));
      box.appendChild(el('div', 'Verification tier: ' + (r[C.tier] || 'n/a')));
      box.appendChild(el('div', 'Operating status: ' + (r[C.status] || 'n/a').replace(/_/g, ' ')));
      if (r[C.inh]) box.appendChild(el('div', '* site ring not recorded; parent organization ring shown', {'class': 'small'}));
      box.appendChild(el('div', 'Coordinates: reference data (interpolated), not evidence.', {'class': 'small'}));
      return box;
    }

    function checked(name) {
      return Array.prototype.slice.call(document.querySelectorAll('input[name="' + name + '"]:checked'))
        .map(function (i) { return i.value; });
    }
    // The dots cannot take keyboard focus, so every site that is shown is also in this list, with the address and a Show on map button.
    var LIST_PAGE = 50, listLimit = LIST_PAGE, lastIdx = [];
    function renderList() {
      var box = document.getElementById('maplist'); box.textContent = '';
      var note = el('p', lastIdx.length ? 'Showing ' + Math.min(listLimit, lastIdx.length).toLocaleString() + ' of ' + lastIdx.length.toLocaleString() +
        ' site rows shown on the map; narrow the filters to list the rest.' : 'No site rows match the filters.', {'class': 'small muted'});
      box.appendChild(note);
      var ol = el('ol', null, {'class': 'maplist'});
      lastIdx.slice(0, listLimit).forEach(function (i) {
        var r = rows[i], li = el('li');
        li.appendChild(el('a', r[C.name], {href: 'orgs/' + r[C.org] + '.html#' + r[C.id]}));
        li.appendChild(document.createTextNode(' \u2014 ' + [r[C.street] || 'Street not recorded', r[C.city], [r[C.st], r[C.zip]].filter(Boolean).join(' ')].filter(Boolean).join(', ') +
          (r[C.ring] ? ' \u00b7 Ring ' + r[C.ring] : ' \u00b7 Ring not recorded') + ' '));
        // the accessible name starts with the visible words (WCAG 2.5.3)
        var b = el('button', 'Show on map', {type: 'button', 'aria-label': 'Show on map: ' + r[C.name]});
        b.addEventListener('click', function () { map.setView([r[C.lat], r[C.lon]], 15); markers[i].openPopup(); document.getElementById('map').scrollIntoView({block: 'center'}); });
        li.appendChild(b); ol.appendChild(li);
      });
      box.appendChild(ol);
      if (lastIdx.length > listLimit) {
        var more = el('button', 'Show 50 more sites', {type: 'button'});
        more.addEventListener('click', function () {
          var first = listLimit; listLimit += LIST_PAGE; renderList();
          var added = document.querySelectorAll('#maplist ol.maplist li')[first];   // keep keyboard focus where the new rows begin
          if (added) added.querySelector('a').focus();
        });
        box.appendChild(more);
      }
    }
    function apply(fit) {
      var rings = checked('ring'), tiers = checked('tier'), states = checked('state');
      var allStatus = document.getElementById('f-allstatus').checked;
      var pic = document.getElementById('f-pic18'), picOnly = pic.checked, picCounties = pic.getAttribute('data-counties').split(',');
      var rs = {}, ts = {}, ss = {};
      rings.forEach(function (v) { rs[v] = 1; }); tiers.forEach(function (v) { ts[v] = 1; });
      states.forEach(function (v) { ss[v] = 1; });
      group.clearLayers();
      var shown = [], idx = [];
      rows.forEach(function (r, i) {
        if (!rs[r[C.ring] || 'x']) return;
        if (!ts[r[C.tier] || 'x']) return;
        if (!ss[r[C.st] || 'x']) return;
        if (picOnly && !(r[C.st] === 'OH' && picCounties.indexOf(r[C.co]) >= 0)) return;
        if (!allStatus && r[C.status] !== 'active') return;
        group.addLayer(markers[i]); shown.push(markers[i]); idx.push(i);
      });
      listLimit = LIST_PAGE; lastIdx = idx; renderList();
      status.textContent = 'Showing ' + shown.length.toLocaleString() + ' of ' + rows.length.toLocaleString() +
        ' site rows that have coordinates (filters applied: ring, tier, state' + (picOnly ? ', PIC-18 counties only' : '') + (allStatus ? '' : ', operating status active only') + ').';
      if (fit && shown.length) {
        map.fitBounds(L.featureGroup(shown).getBounds().pad(0.05), {maxZoom: 11});
      }
    }
    Array.prototype.forEach.call(document.querySelectorAll('#filters input'), function (i) {
      i.addEventListener('change', function () { apply(false); });
    });
    function setStates(fn) {
      Array.prototype.forEach.call(document.querySelectorAll('input[name="state"]'), function (i) { i.checked = fn(i.value); });
      apply(true);
    }
    document.getElementById('st-all').addEventListener('click', function () { setStates(function () { return true; }); });
    document.getElementById('st-none').addEventListener('click', function () { setStates(function () { return false; }); });
    document.getElementById('st-oh').addEventListener('click', function () { setStates(function (v) { return v === 'OH'; }); });
    document.getElementById('fit').addEventListener('click', function () { apply(true); });
    apply(true);
  }
})();
"""

DIRECTORY_JS = r"""(function () {
  'use strict';
  // Directory. Rows load from directory.json (one per owner and county, sorted by county then name) and are
  // drawn PAGE at a time. Within one filter the choices are OR; across filters they are AND. "_" is the unknown option
  // (a row with no tokens).
  var PAGE = __PAGE__;
  var form = document.getElementById('dfilters'), list = document.getElementById('dlist');
  if (!form || !list) return;
  document.getElementById('dfind').hidden = false;   // without JavaScript this part stays hidden; the noscript note and directory/ pages serve instead
  var body = document.getElementById('dtable').tBodies[0], q = document.getElementById('dq');
  var status = document.getElementById('dstatus'), left = document.getElementById('dleft');
  var prev = document.getElementById('dprev'), next = document.getElementById('dnext'), pos = document.getElementById('dpos');
  var F = ['co', 'ring', 'tier', 'band', 'proc', 'mat', 'mkt', 'own', 'mem'];
  var PARAM = {co: 'county', ring: 'ring', tier: 'tier', band: 'employees', proc: 'process', mat: 'material', mkt: 'market', own: 'ownership', mem: 'member'};
  var NAME = {co: 'county', ring: 'ring', tier: 'site tier', band: 'employee band', proc: 'process', mat: 'material', mkt: 'market', own: 'ownership', mem: 'public member list flag'};
  var COLS = ['Street address', 'Ring', 'Site tier', 'Process', 'Material', 'Market', 'Employees', 'Ownership', 'Evidence rows',
              'Organization record (status, tier)', 'Website'];
  var boxes = {}, sel = {}, data, hits = [], page = 0;
  status.textContent = 'Loading the list...';
  var summary = document.getElementById('counts'), refine = document.getElementById('refine');
  var chips = document.getElementById('dchips'), sort = document.getElementById('dsort');
  var end = document.getElementById('dend'), compact = matchMedia('(max-width: 64rem)');
  function folds() {
    refine.open = !compact.matches || refine.contains(document.activeElement);
    summary.open = !compact.matches || location.hash === '#counts' || summary.contains(document.activeElement);
  }
  refine.open = !compact.matches;
  compact.addEventListener('change', folds);
  var skip = document.getElementById('skip-search');
  summary.querySelectorAll('a[href^="directory/"]').forEach(function (a) {
    a.href = 'directory.html?county=' + encodeURIComponent(a.textContent) + '#find';
  });
  skip.hidden = false;
  skip.onclick = document.getElementById('dback').onclick = function () { q.focus(); };
  function showResults() {
    if (compact.matches) refine.open = false;
    (body.querySelector('th a') || status).focus();
  }
  document.getElementById('skip-results').onclick = document.getElementById('dapply').onclick = showResults;
  form.onsubmit = function (e) { e.preventDefault(); showResults(); };
  if (compact.matches) {
    Array.prototype.forEach.call(form.querySelectorAll('details.facet'), function (d) { d.open = false; });
    if (summary) summary.open = false;
    if (summary && location.hash === '#counts') summary.open = true;
  }
  Array.prototype.forEach.call(document.querySelectorAll('a[href="#counts"]'), function (a) { a.addEventListener('click', function () { if (summary) summary.open = true; }); });
  F.forEach(function (f) { boxes[f] = Array.prototype.slice.call(form.querySelectorAll('input[name="' + f + '"]')); });
  function chosen(f) { return boxes[f].filter(function (b) { return b.checked; }).map(function (b) { return b.value; }); }
  function pass(r, f, sel) {
    if (!sel.length) return true;
    var t = r.tok[f];
    if (!t.length) return sel.indexOf('_') >= 0;
    return sel.some(function (v) { return t.indexOf(v) >= 0; });
  }
  function values(r) {   // the text of each column after the name, as on screen and in the download
    var s = r.show;
    return [r.addr.join('; '), s.ring, s.tier, s.proc, s.mat, s.mkt, s.band, s.own, String(r.ev), r.org, r.web || 'unknown'];
  }
  function fromUrl() {
    var u = new URLSearchParams(location.search);
    q.value = u.get('q') || '';
    F.forEach(function (f) {
      var want = (u.get(PARAM[f]) || '').split(',').filter(Boolean);
      boxes[f].forEach(function (b) { b.checked = want.indexOf(b.value) >= 0; });
    });
    sort.value = u.get('sort') === 'desc' ? 'desc' : '';
    var n = u.get('page');
    page = /^[1-9]\d*$/.test(n) && Number.isSafeInteger(+n) ? +n - 1 : 0;
    run();
  }
  function selection() {
    var params = {q: q.value.trim(), sort: sort.value, page: page ? String(page + 1) : ''};
    F.forEach(function (f) { params[PARAM[f]] = chosen(f).join(','); });
    return params;
  }
  function el(tag, text, attrs) {
    var n = document.createElement(tag);
    if (text !== undefined && text !== null) n.textContent = text;
    if (attrs) Object.keys(attrs).forEach(function (k) { n.setAttribute(k, attrs[k]); });
    return n;
  }
  function addressCell(r) {
    var td = el('td'), path = 'orgs/' + r.id + '.html';
    var details = el('details'), facts = el('dl'), s = r.show;
    details.append(el('summary', 'Ring ' + s.ring + ' · Site tier ' + s.tier + ' · Details'));
    function fact(label, value) {
      var dd = el('dd');
      dd.append(value);
      facts.append(el('dt', label), dd);
    }
    function tags(record, block, source) {
      var matched = [];
      ['proc', 'mat', 'mkt'].forEach(function (f) {
        var values = record[f] || {}, selected = sel[f].filter(function (v) { return v !== '_' && Object.hasOwn(values, v); });
        var label = {proc: 'Process', mat: 'Material', mkt: 'Market'}[f];
        if (f !== 'mkt' && Object.keys(values).length) fact(source + ' · ' + label, Object.values(values).join(', '));
        if (!selected.length) return;
        matched.push(f);
        block.append(el('div', label + ' · ' + selected.map(function (v) { return values[v]; }).join(', '),
          {'class': 'hit ' + f}));
      });
      return matched;
    }
    var siteHits = r.sites.map(function (site) {
      var block = el('div', null, {'class': 'premise'});
      var link = el('a', site.addr, {href: path + '#' + site.id});
      if (r.sites.length > 1 && q.value.trim() && site.addr.toLowerCase().includes(q.value.trim().toLowerCase())) link.className = 'matched';
      link.append(' ', el('small', site.id));
      block.append(link);
      (site.forms || []).forEach(function (form) {
        var line = el('div', null, {'class': 'disclosure small'});
        line.append(el('strong', 'Company reported ' + form.label), 'Observed ' + form.date);
        form.urls.forEach(function (url, i) {
          var label = 'Source' + (form.urls.length > 1 ? ' ' + (i + 1) : '');
          line.append(el('a', label, {href: url, rel: 'noreferrer nofollow',
            'aria-label': label + ' for ' + form.label + ' at ' + site.addr}));
        });
        block.append(line);
      });
      td.append(block);
      return tags(site, block, site.id);
    });
    var org = el('div', null, {'class': 'fallback'});
    var orgHits = tags(r.fallback, org, 'Organization only');
    if (orgHits.length) {
      var market = orgHits.includes('mkt');
      org.prepend(market ? 'Organization only' : 'Organization tag only');
      if (market) td.prepend(org);
      else td.append(org);
    }
    // Each filter needs one matching choice. Organization matches can never establish a site match.
    var fields = new Set(siteHits.flat());
    if (fields.has('proc') && fields.has('mat') && !siteHits.some(h => h.includes('proc') && h.includes('mat'))) {
      td.append(el('strong', 'Process and material match different site records.'));
    } else if (fields.size > 1 && !siteHits.some(h => h.length === fields.size)) {
      td.append(el('strong', fields.size === 3 ? 'No single site record matches all three filters.' :
        'Market and ' + (fields.has('proc') ? 'process' : 'material') + ' match different site records.'));
    }
    if (!r.tok.proc.length) fact('Process', 'unknown');
    if (!r.tok.mat.length) fact('Material', 'unknown');
    fact('Market', s.mkt);
    fact('Employees', s.band);
    fact('Ownership', s.own);
    fact('Organization', r.id + ' · ' + r.org);
    fact('Owner and all sites', el('a', r.ev ? r.ev + (r.ev === 1 ? ' evidence row' : ' evidence rows') : 'Sources · no evidence rows',
      {href: path + '#evidence'}));
    fact('Website', r.web ? el('a', r.web, {href: r.web, rel: 'noopener nofollow'}) : 'unknown');
    details.append(facts);
    td.append(details);
    return td;
  }
  function render() {
    var pages = Math.max(1, Math.ceil(hits.length / PAGE)), perCounty = {};
    hits.forEach(function (r) { perCounty[r.co] = (perCounty[r.co] || 0) + 1; });
    page = Math.min(page, pages - 1);
    body.textContent = '';
    var last = null;
    hits.slice(page * PAGE, page * PAGE + PAGE).forEach(function (r) {
      if (r.co !== last) {   // county heading row
        var h = el('tr', null, {'class': 'total'}), th = el('th', r.co + ' County · ' + perCounty[r.co].toLocaleString() + (perCounty[r.co] === 1 ? ' owner' : ' owners'),
          {colspan: '2'});
        h.appendChild(th); body.appendChild(h); last = r.co;
      }
      var tr = el('tr'), th2 = el('th', null, {scope: 'row'});
      th2.appendChild(el('a', r.name, {href: 'orgs/' + r.id + '.html'}));
      if (r.member) { th2.appendChild(document.createTextNode(' ')); th2.appendChild(el('span', 'PIC member', {'class': 'badge'})); }
      if (r.matchedTrade) th2.append(el('div', 'Trade name · ' + r.matchedTrade.trim(), {'class': 'trade small muted'}));
      tr.append(th2, addressCell(r));
      body.appendChild(tr);
    });
    var from = hits.length ? page * PAGE + 1 : 0, to = Math.min(hits.length, page * PAGE + PAGE);
    pos.textContent = 'Rows ' + from.toLocaleString() + ' to ' + to.toLocaleString() + ' of ' + hits.length.toLocaleString() + ' (page ' + (page + 1) + ' of ' + pages + ')';
    prev.disabled = end.firstElementChild.disabled = page === 0;
    next.disabled = end.lastElementChild.disabled = page >= pages - 1;
    end.hidden = pos.parentElement.hidden = pages === 1;
    body.closest('table').hidden = !hits.length;
  }
  function size(o) { return o ? Object.keys(o).length : 0; }
  function edit() { page = 0; run(); }
  function filters() {
    chips.replaceChildren();
    form.querySelectorAll('input:checked').forEach(function (b) {
      var label = b.parentNode.querySelector('.t').textContent;
      if (b.name === 'ring' || b.name === 'tier') label = label.split(':')[0];
      if (b.value === '_') label = 'Unknown ' + NAME[b.name];
      if (b.name === 'mem') label = 'Public list: ' + label;
      var button = el('button', label + ' ×', {type: 'button', 'aria-label': 'Remove ' + NAME[b.name] + ': ' + label});
      button.onclick = function () { b.checked = false; edit(); (chips.firstChild || q).focus(); };
      chips.append(button);
    });
    document.getElementById('dmember').hidden = !chosen('mem').length;
    if (chips.children.length || q.value || sort.value) {
      var reset = el('button', 'Reset', {type: 'button', id: 'dreset'});
      reset.onclick = function () { form.reset(); edit(); q.focus(); };
      chips.append(reset);
    }
  }
  function run() {
    filters();
    if (!data) return window.atlasUpdate(selection());
    var term = q.value.trim().toLowerCase(), counts = {};   // counts[f][v] = the organization ids behind a value: companies, not rows
    F.forEach(function (f) { sel[f] = chosen(f); counts[f] = {}; });
    hits = [];
    data.forEach(function (r) {
      var ok = {}, all = true;
      F.forEach(function (f) { ok[f] = pass(r, f, sel[f]); if (!ok[f]) all = false; });
      var primary = !term || (r.name + ' ' + r.addr.join(' ')).toLowerCase().includes(term);
      r.matchedTrade = primary ? null : (r.trade || '').split(';').find(function (name) {
        return name.toLowerCase().includes(term);
      });
      var okq = primary || r.matchedTrade || r.sites.some(s => s.forms?.some(f => f.label === term));
      if (all && okq) hits.push(r);
      F.forEach(function (f) {   // counts for one filter: rows that pass every OTHER filter
        if (!okq || !F.every(function (g) { return g === f || ok[g]; })) return;
        var t = r.tok[f];
        if (!t.length) t = ['_'];
        t.forEach(function (v) { (counts[f][v] = counts[f][v] || {})[r.id] = 1; });
      });
    });
    if (sort.value === 'desc') {
      // Reverse the published name order within each county, keeping county headings in place.
      hits.reverse().sort(function (a, b) { return a.co.localeCompare(b.co, 'en'); });
    }
    var notes = [], companies = {}; hits.forEach(function (r) { companies[r.id] = 1; });
    F.forEach(function (f) {
      boxes[f].forEach(function (b) {
        var n = size(counts[f][b.value]);
        b.parentNode.querySelector('.n').textContent = n.toLocaleString();
        b.parentNode.classList.toggle('zero', n === 0 && !b.checked);
      });
      var c = sel[f].length;
      var lost = Object.keys(counts[f]['_'] || {}).filter(function (id) { return !companies[id]; }).length;   // left out = companies with no row on the list
      boxes[f][0].closest('details').querySelector('.sel').textContent = c ? ' (' + c + ' chosen)' : '';
      if (c && sel[f].indexOf('_') < 0 && lost) notes.push(lost.toLocaleString() + (lost === 1 ? ' company' : ' companies') + ' with unknown ' + NAME[f] + ' in at least one county');
    });
    var nc = size(companies), nr = hits.length;
    status.textContent = 'Showing ' + nc.toLocaleString() + (nc === 1 ? ' company (' : ' companies (') + nr.toLocaleString() + (nr === 1 ? ' row' : ' rows') + ', one per owner and county).';
    var sites = hits.reduce(function (n, r) { return n + r.sites.length; }, 0);
    status.textContent += nr ? ' Includes ' + sites.toLocaleString() + (sites === 1 ? ' site record.' : ' site records.') : ' Try a shorter search or reset the filters.';
    if (nr && sel.proc.some(v => v !== '_') && sel.mkt.some(v => v !== '_')) {
      status.textContent += ' Process and market tags do not confirm a product.';
    }
    document.getElementById('dapply').textContent = 'Show ' + nc + (nc === 1 ? ' company' : ' companies');
    left.textContent = notes.length ? 'Left out because the field is unknown (within your other choices): ' + notes.join('; ') + '. Choose "Unknown" in that filter to see them.' : '';
    document.getElementById('ddl').disabled = !nr;
    render();
    window.atlasUpdate(selection());
  }
  function csvCell(s) {
    s = String(s).replace(/\s+/g, ' ').trim();
    if (/^[=+@]/.test(s) || /^-(?!\d)/.test(s)) s = "'" + s;   // spreadsheets would run a leading = + @ - as a formula
    return /[",]/.test(s) ? '"' + s.replace(/"/g, '""') + '"' : s;
  }
  document.getElementById('ddl').addEventListener('click', function () {   // every filtered row, not only the page on screen
    var lines = [['County', 'Organization', 'PIC member'].concat(COLS).map(csvCell).join(',')];
    hits.forEach(function (r) { lines.push([r.co, r.name, r.member ? 'yes' : ''].concat(values(r)).map(csvCell).join(',')); });
    var a = document.createElement('a');
    a.href = URL.createObjectURL(new Blob(['﻿' + lines.join('\r\n') + '\r\n'], {type: 'text/csv;charset=utf-8'}));
    a.download = 'northeast-ohio-polymer-companies-' + new Date().toISOString().slice(0, 10) + '.csv';
    document.body.appendChild(a); a.click(); a.remove();
    setTimeout(function () { URL.revokeObjectURL(a.href); }, 1000);
  });
  document.getElementById('dcopy').addEventListener('click', function () {
    window.atlasCopy(document.getElementById('dmsg'), selection(), location.hash);
  });
  function turn(d) { page += d; render(); window.atlasUpdate(selection()); status.focus(); }
  prev.onclick = end.firstElementChild.onclick = function () { turn(-1); };
  next.onclick = end.lastElementChild.onclick = function () { turn(1); };
  // Input fires for typing and checkbox changes. A second render on blur would detach the clicked link.
  form.addEventListener('input', edit);
  sort.addEventListener('change', edit);
  fromUrl();
  window.addEventListener('popstate', fromUrl);
  window.atlasLoadIndex('directory.json', status, body, function (d) {
    data = d.rows;
    data.forEach(function (r) { r.tok.mem = [r.member ? 'yes' : 'no']; });
    run();
    list.hidden = false;
    var saved = history.state, link = saved && body.querySelectorAll('a')[saved.position];
    if (link && link.href === saved.record && link.closest('details')) link.closest('details').open = true;
    document.getElementById('dcopy').disabled = false;
  });
})();
"""


SEARCH_JS = r"""(function () {
  'use strict';
  var q = document.getElementById('q'), ringSel = document.getElementById('ring'),
      stSel = document.getElementById('state'), tomb = document.getElementById('tomb'),
      out = document.getElementById('results'), count = document.getElementById('count');
  if (!window.atlasLoadIndex) return;
  document.getElementById('static-search').hidden = true;
  q.form.hidden = false;
  var recs, C = {}, page = 1, size = 50;
  var pager = document.getElementById('pages'), jump = document.getElementById('page'),
      prev = document.getElementById('prev'), next = document.getElementById('next'),
      more = document.getElementById('more'), copy = document.getElementById('copy'),
      msg = document.getElementById('message');
  count.textContent = 'Loading index...';
  function norm(s) { return (s || '').toLowerCase().replace(/[^a-z0-9]+/g, ' ').trim(); }
  function el(tag, text, attrs) {
    var n = document.createElement(tag);
    if (text !== undefined && text !== null) n.textContent = text;
    if (attrs) Object.keys(attrs).forEach(function (k) { n.setAttribute(k, attrs[k]); });
    return n;
  }
  function select(sel, value) {
    sel.value = value || '';
    if (sel.selectedIndex < 0) sel.selectedIndex = 0;
  }
  function selection() {
    return {q: q.value.trim(), ring: ringSel.value, state: stSel.value, tomb: tomb.checked ? '' : '0',
            page: page > 1 ? String(page) : ''};
  }
  function restore() {
    var u = new URLSearchParams(location.search);
    q.value = u.get('q') || '';
    select(ringSel, u.get('ring'));
    tomb.checked = u.get('tomb') !== '0';
    select(stSel, u.get('state'));
    var n = u.get('page');
    page = /^[1-9]\d*$/.test(n) && Number.isSafeInteger(+n) ? +n : 1;
    run();
  }
  restore();
  window.addEventListener('popstate', restore);
  // Input only. Redrawing on blur would replace the link under the pointer.
  q.form.addEventListener('input', function () { page = 1; run(); });
  document.getElementById('clear-search').addEventListener('click', function () {
    q.form.reset(); page = 1; run(); q.focus();
  });
  copy.addEventListener('click', function () { window.atlasCopy(msg, selection(), ''); });
  function turn(n) {
    var url = new URL(location.href);
    if (n === 1) url.searchParams.delete('page');
    else url.searchParams.set('page', n);
    history.pushState(null, '', url);
    page = n; run();
    if (document.activeElement !== jump) {
      count.focus();
      count.scrollIntoView({block: 'start'});
    }
  }
  prev.addEventListener('click', function () { turn(page - 1); });
  next.addEventListener('click', function () { turn(page + 1); });
  more.addEventListener('click', function () { turn(page + 1); });
  jump.addEventListener('change', function () { turn(+jump.value); });
  window.atlasLoadIndex('orgs.json', count, out, function (d) {
    d.cols.forEach(function (c, i) { C[c] = i; });
    recs = d.rows.map(function (r) {
      return {r: r, name: norm(r[C.name]), hay: norm([r[C.name], r[C.trade], r[C.city], r[C.st]].join(' '))};
    });
    run();
  });
  function run() {
    var query = norm(q.value), terms = query ? query.split(' ') : [];
    var ring = ringSel.value, st = stSel.value, inclTomb = tomb.checked;
    var blank = !terms.length && !ring && !st && inclTomb;
    if (blank) page = 1;
    if (!recs) return window.atlasUpdate(selection());
    msg.textContent = '';
    var hits = [], excluded = 0;
    if (!blank) recs.forEach(function (x) {
      var r = x.r;
      if (ring && String(r[C.ring] || '') !== ring) return;
      if (st && r[C.st] !== st) return;
      var score = 3;
      if (terms.length) {
        for (var i = 0; i < terms.length; i++) if (x.hay.indexOf(terms[i]) < 0) return;
        if (x.name.indexOf(query) === 0) score = 0;
        else if (x.name.indexOf(query) >= 0) score = 1;
        else if (terms.every(function (t) { return x.name.indexOf(t) >= 0; })) score = 2;
      }
      if (!inclTomb && ['acquired', 'merged', 'closed'].includes(r[C.status])) { excluded++; return; }
      hits.push([score, r[C.status] === 'active' ? 0 : 1, x.name, r]);
    });
    hits.sort(function (a, b) { return a[0] - b[0] || a[1] - b[1] || (a[2] < b[2] ? -1 : a[2] > b[2] ? 1 : 0); });
    out.textContent = '';
    var pages = Math.max(1, Math.ceil(hits.length / size));
    page = Math.min(page, pages);
    window.atlasUpdate(selection());
    var start = (page - 1) * size;
    hits.slice(start, start + size).forEach(function (h) {
      var r = h[3], li = el('li');
      li.appendChild(el('a', r[C.name], {href: 'orgs/' + r[C.id] + '.html'}));
      var eco = r[C.kind] === 'e', place = [r[C.city], r[C.st]].filter(Boolean).join(', ');
      var extra = h[0] === 3 ? terms.filter(function (t) { return !h[2].includes(t); }) : [];
      function matched(field) { return extra.some(function (t) { return norm(field).includes(t); }); }
      var aliases = r[C.trade].split(';').filter(matched);
      if (aliases.length) li.appendChild(el('div', 'Trade name match · ' + aliases.join('; ')));
      var where = eco ? 'Location' : 'HQ';
      if (place) li.appendChild(el('div', where + (matched(place) ? ' match' : '') + ' · ' + place));
      var meta = [eco ? 'Ecosystem organization' : 'Organization',
        r[C.ring] ? 'Ring ' + r[C.ring] : '', r[C.tier] ? 'Tier ' + r[C.tier] : '',
        r[C.status] && r[C.status].replace(/_/g, ' '), r[C.id]
      ].filter(Boolean).join(' · ');
      li.appendChild(el('div', meta, {'class': 'meta'}));
      if (r[C.addr]) li.appendChild(el('div', r[C.addr].replace(/^Address: /, 'Active site · '), {'class': 'meta'}));
      out.appendChild(li);
    });
    pager.hidden = pages === 1;
    prev.disabled = page === 1;
    next.disabled = more.hidden = page === pages;
    if (jump.options.length !== pages) {
      jump.textContent = '';
      for (var i = 1; i <= pages; i++) jump.add(new Option('Page ' + i + ' of ' + pages, i));
    }
    jump.value = String(page);
    copy.hidden = blank;
    var range = pages > 1 ? (start + 1).toLocaleString() + '–' + Math.min(start + size, hits.length).toLocaleString() + ' of ' : '';
    count.textContent = blank ? 'Type a name or choose a filter to see results.' :
      range + hits.length.toLocaleString() + (hits.length === 1 ? ' organization record' : ' organization records') +
      (excluded ? ' · ' + excluded.toLocaleString() + ' excluded by status' : '') +
      (hits.length ? '' : '. Try fewer words or reset the filters.');
    // A long ring name may not fit in the phone's select.
    if (ring) count.appendChild(el('span', ringSel.selectedOptions[0].textContent));
  }
})();
"""


# --------------------------------------------------------------------------
# pages


_sk_spec = importlib.util.spec_from_file_location("site_skyline", Path(__file__).resolve().parent / "site_skyline.py")
skyline = importlib.util.module_from_spec(_sk_spec)
_sk_spec.loader.exec_module(skyline)

def geo_note(sites):
    """The true geography of a set of site rows, in words: how many are in the US and how many are elsewhere."""
    us = sum(1 for s in sites if s.get("country") == "US")
    return f"{fmt_int(us)} in the US, {fmt_int(len(sites) - us)} elsewhere"


def active_ab(sites):
    return [s for s in sites if s.get("operating_status") == "active"
            and s.get("verification_tier") in ("A", "B", "C")]


# --------------------------------------------------------------------------
# Northeast Ohio polymer companies (directory.html): one row per owner (organization or ecosystem record) and PIC-18 county,
# built from the organization's active tier A-C site rows in that county

UNKNOWN_VALUES = {"", "unknown"}       # blank and the literal vocabulary value both mean "nothing recorded"
BAND_MINS = (50, 100, 250, 500, 1000)  # "N or more" shortcuts: a band whose lower bound is at least N
DIRECTORY_PAGE = 50                    # rows rendered at a time, on screen and in the page script
MEMBER_NO = "not on the public member list"   # AGENTS.md section 5.1 and the 2026-11-01 ruling: shown only as a filter value, with its caveat
DIRECTORY_FACETS = [("co", "County"), ("ring", "Ring"), ("tier", "Site tier"), ("band", "Employees"),
                    ("proc", "Process"), ("mat", "Material"), ("mkt", "Market"), ("own", "Ownership"),
                    ("mem", "On the public PIC member list")]
MEMBER_YES = "on the public member list"   # AGENTS.md section 5.1: the public flag; record pages never state absence (the directory filter does, with its caveat)
def known(values):
    return sorted({v for v in values if v not in UNKNOWN_VALUES})


def tok(value):
    """Filter token: one space-free word, so a row can carry several."""
    return re.sub(r"\s+", "_", str(value).strip())


def band_floor(band):
    m = re.match(r"\d+", band)
    return int(m.group()) if m else None


def pic18_active_sites(sites):
    """The PIC-18 headline set: Ohio county in PIC-18, operating status active, verification tier A-C."""
    return active_ab([s for s in sites if s.get("state") == "OH" and s.get("county") in PIC12])


def evidence_view(a, table, rid):
    """One record's evidence rows (SCHEMA 4.13)."""
    return a.evidence.get((table, rid), [])


def org_evidence_count(a, oid):
    """Evidence rows the organization page shows: the organization's own plus those of all its site rows."""
    table = "organizations" if oid in a.orgs else "ecosystem"
    return (len(evidence_view(a, table, oid))
            + sum(len(evidence_view(a, "sites", s["site_id"])) for s in a.sites_by_org.get(oid, [])))


def site_address(s):
    """Street, city, state and ZIP as recorded; a missing street says so (158 of the PIC-18 site rows have none)."""
    street = str(s.get("street_address") or "").strip() or "Street not recorded"
    region = " ".join(x for x in [s.get("state"), s.get("zip")] if nonempty(x))
    return ", ".join(x for x in [street, s.get("city"), region] if nonempty(x))


def directory_band_date(a, site):
    """R13 source 5 is replaceable. A past witness alone cannot attribute the current site band."""
    band = site.get("employee_band_site")
    if not band or site.get("state") != "OH":
        return ""
    before, marker, note = (site.get("notes") or "").rpartition("BAND-SOURCE:")
    # An explicitly superseded note can follow the current filing with the same band.
    if not marker or (before and not before[-1].isspace()) or before.rstrip().endswith("Historical (superseded)"):
        return ""
    for row in evidence_view(a, "sites", site["site_id"]):
        if (row.get("claim_type") != "size_band" or row.get("source_class") != "directory"
                or row.get("record_id") != site["site_id"] or row.get("tier_effect") not in ("supports_C", "supports_U")):
            continue
        # SQLite represents empty evidence cells as NULL. Reuse the published row and identity rules.
        ev = {k: "" if v is None else v for k, v in row.items()}
        if (gate.directory_form_problem(ev, zip_required=True) or gate.judge_directory_record(ev, site)
                or not gate.directory_values_held(ev, site, a)
                or gate.DIRECTORY_DETAIL.fullmatch(ev["claim_detail"])["band"] != band):
            continue
        date = ev["observed_date"]
        current = (f"employee_band_site={band} from {gate.DIRECTORY_PREFIX}(library access), read {date} "
                   "(directory; band only, not a headcount).")
        if note.strip().startswith(current):
            return date
    return ""


def location_band(band, date):
    return f"{band} (location estimate, {gate.DIRECTORY_PREFIX.strip()}, read {date})" if date else band


def band_sources(a, sites):
    """On a mixed row, keep each recorded site band separate, including equal bands from different sources."""
    records = []
    for site in sites:
        band = site.get("employee_band_site")
        if not band or band in UNKNOWN_VALUES:
            continue
        item = dict(site_id=site["site_id"], address=site_address(site), band=band)
        if date := directory_band_date(a, site):
            item.update(source=gate.DIRECTORY_PREFIX.strip(), read_date=date, basis="location estimate")
        records.append(item)
    return records if any("source" in r for r in records) else []


def directory_band_text(row):
    if not row["band_sources"]:
        return cell_text(*row["band"], always_basis=True)
    return "; ".join(f'{location_band(r["band"], r.get("read_date"))} at {r["address"]} ({r["site_id"]})'
                     for r in row["band_sources"])


def tubing_disclosures(a):
    """SCHEMA §4.15. A product belongs only to the named site and operator. Keep the entire citation or none."""
    forms = defaultdict(list)
    for c in a.capabilities:
        if (c["capability_type"] != "product_form" or c["term"] not in ("medical_tubing", "tubing")
                or c["provenance"] != "company_disclosed" or c["withdrawn_date"] or c["review_status"]):
            continue
        oid = c["org_id"]
        website = (a.orgs.get(oid) or a.eco.get(oid) or {}).get("website")
        urls = (c["source_ref"] or "").split(";")
        date = c["observed_date"] or ""
        try:
            if datetime.date.fromisoformat(date).isoformat() != date or not public_url(website):
                continue
            host = gate.capture_url(website).hostname.removeprefix("www.")
            if not all(re.fullmatch(r"https://(?:www\.)?" + re.escape(host) + r"/[a-zA-Z0-9_/-]*", u)
                       and public_url(u) and gate.website_domain_matches(u, website) for u in urls):
                continue
        except ValueError:
            continue
        forms[oid, c["site_id"]].append({"label": vocab_label(c["term"]), "date": date, "urls": urls})
    return forms


def directory_rows(a):
    """One dict per owner and PIC-18 county, from that owner's PIC-18 active tier A-C site rows there. An owner is an
    organization record or an ecosystem record (785 and 7 at the time of writing).

    An owner with sites in two counties has two rows, so a county's row count is its owner count.
    Employee band: the band on the row's site rows, else the organization's Ohio band. Process, material and market
    follow the same rule. Each of those fields is (tokens, basis); no tokens means unknown."""
    by_key = defaultdict(list)
    disclosures = tubing_disclosures(a)
    for s in pic18_active_sites(a.sites):
        by_key[(s["org_id"], s["county"])].append(s)
    rows = []
    for (oid, county), sites in by_key.items():
        rec = a.orgs.get(oid) or a.eco.get(oid) or {}

        def pick(site_field, org_field):
            t = known(v for s in sites for v in vals(s.get(site_field)))
            if t:
                return t, "site"
            t = known(vals(rec.get(org_field)))
            return (t, "org record") if t else ([], "")
        def picked_labels(field, picked):   # the label of each shown token, from the records that supplied it
            origins = [("sites", s["site_id"]) for s in sites] if picked[1] == "site" else [("organizations", oid)]
            return a.best_labels(field, picked[0], origins)

        def tags(record, field):
            # Use the same public records as pick(), but keep the individual basis at each address.
            site = record.get("site_id")
            def tag(t):
                label = a.label_of("sites" if site else "organizations", site or oid, field, t)
                return vocab_label(t) + (f" ({label})" if label else "")
            return {tok(t): tag(t) for t in known(vals(record.get(field)))}

        proc, mat = pick("processes", "processes"), pick("materials", "materials")
        mkt = pick("markets_served", "markets_served")
        rows.append({
            "sites": [{"id": s["site_id"], "addr": site_address(s), "proc": tags(s, "processes"),
                       "mat": tags(s, "materials"), "mkt": tags(s, "markets_served")}
                      for s in sorted(sites, key=lambda s: (site_address(s), s["site_id"]))],
            "fallback": {"proc": tags(rec, "processes") if proc[1] == "org record" else {},
                         "mat": tags(rec, "materials") if mat[1] == "org record" else {},
                         "mkt": tags(rec, "markets_served") if mkt[1] == "org record" else {}},
            "id": oid, "name": rec.get("legal_name") or oid, "website": safe_href(rec.get("website")) or "",
            "hq_city": rec.get("hq_city") or rec.get("city") or "", "hq_state": rec.get("hq_state") or rec.get("state") or "",
            "trade": a.orgs.get(oid, {}).get("trade_names") or "",
            "county": county, "eco": oid not in a.orgs, "addr": sorted({site_address(s) for s in sites}), "n_sites": len(sites),
            "rings": known(s["_ring"] for s in sites if s["_ring"]), "ring_sites": Counter(s["_ring"] or "_" for s in sites),
            "tiers": sorted({s["verification_tier"] for s in sites}),
            "proc": proc, "mat": mat,
            "mkt": mkt, "band": pick("employee_band_site", "employee_band_ohio"),
            "band_sources": band_sources(a, sites),
            "proc_lbl": picked_labels("processes", proc), "mkt_lbl": picked_labels("markets_served", mkt),
            "own": known(vals(rec.get("ownership_type"))), "member": rec.get("pic_member") == "true",
            "evidence": org_evidence_count(a, oid), "status": rec.get("status") or "", "org_tier": rec.get("verification_tier") or "",
        })
        for site in rows[-1]["sites"]:
            if forms := disclosures.get((oid, site["id"])):
                site["forms"] = sorted(forms, key=lambda f: f["label"])
    rows.sort(key=lambda r: (r["county"], r["name"].lower(), r["id"]))
    return rows


def row_tokens(r, key):
    """The filter tokens one row carries for one facet (none = unknown)."""
    if key == "co":
        return [tok(r["county"])]
    if key == "ring":
        return r["rings"]
    if key == "tier":
        return r["tiers"]
    if key == "band":
        bands = r["band"][0]
        mins = sorted({n for b in bands for n in BAND_MINS if (band_floor(b) or 0) >= n})
        return [tok(b) for b in bands] + [f"min{n}" for n in mins]
    if key == "own":
        return [tok(o) for o in r["own"]]
    if key == "mem":
        return ["yes" if r["member"] else "no"]    # the record's public flag only (pic_member == "true", AGENTS.md section 5.1)
    return [tok(t) for t in r[key][0]]


def facet_options(rows, key):
    """[(token, label, count over all rows)] in display order; the unknown option is added by the caller."""
    owners = defaultdict(set)                       # a count is companies: distinct organization ids among the rows (an owner in two counties counts once)
    for r in rows:
        for t in row_tokens(r, key):
            owners[t].add(r["id"])
    counts = Counter({t: len(ids) for t, ids in owners.items()})
    labels = {}
    for r in rows:
        if key in ("proc", "mat", "mkt"):
            labels.update({tok(t): vocab(t) for t in r[key][0]})
        elif key == "own":
            labels.update({tok(t): vocab(t) for t in r["own"]})
        elif key == "band":
            labels.update({tok(b): b for b in r["band"][0]})
    if key == "mem":
        order = ["yes", "no"]
        labels = {"yes": "Yes", "no": "No"}
    elif key == "co":
        order = sorted(counts)
        labels = {c: c for c in order}
    elif key == "ring":
        order = sorted(counts)
        labels = {x: f"Ring {x}: {RINGS.get(x, '')}" for x in order}
    elif key == "tier":
        order = sorted(counts)
        labels = {x: f"Tier {x}: {TIERS[x][0]}" for x in order}
    elif key == "band":
        mins = [f"min{n}" for n in BAND_MINS]
        exact = sorted((t for t in counts if not t.startswith("min")), key=lambda t: (band_floor(t) or 0, t))
        order = mins + exact
        labels.update({f"min{n}": f"{n} or more (band starts at {n}+)" for n in BAND_MINS})
    else:
        order = sorted(counts, key=lambda t: (-counts[t], labels[t]))
    return [(t, labels[t], counts.get(t, 0)) for t in order]


def facet_html(rows, key, heading, open_):
    opts = facet_options(rows, key)
    n_unknown = len({r["id"] for r in rows if not row_tokens(r, key)})
    if key != "mem":                                # the member flag is yes or no by construction: a record without the flag is "no"
        opts.append(("_", "Unknown in at least one county (nothing recorded)", n_unknown))   # a company counts here if any one of its county rows has nothing recorded
    items = "".join(
        f'<label class="opt"><input type="checkbox" name="{key}" value="{esc(t)}"> '
        f'<span class="t">{esc(label)}</span> <span class="n">{n}</span></label>' for t, label, n in opts)
    caveat = (f'<div class="banner note"><p>"{MEMBER_NO}" is not the same as "not a member".</p></div>'
              if key == "mem" else "")
    return (f'<details class="facet"{" open" if open_ else ""}><summary>{esc(heading)}<span class="sel"></span></summary>'
            f'{caveat}<div class="opts">{items}</div></details>')


def cell_text(tokens, basis, always_basis=False, labels=None):
    """A value for the list: readable vocabulary, with its basis when it comes from the organization's own record, and the
    per-value label (SCHEMA 4.24) after each token that has one."""
    if not tokens:
        return "unknown"
    text = ", ".join(vocab_label(t) + (f" ({labels[t]})" if labels and t in labels else "") for t in tokens)
    return f"{text} ({basis})" if basis and (always_basis or basis == "org record") else text


def directory_json(rows):
    """directory.json: the list the page renders 50 rows at a time. Tokens drive the filters; show is the text on screen."""
    out = []
    for r in rows:
        out.append({
            "id": r["id"], "name": r["name"], "trade": r["trade"], "co": r["county"], "addr": r["addr"], "member": r["member"],
            "web": r["website"], "ev": r["evidence"], "sites": r["sites"], "fallback": r["fallback"],
            "org": ", ".join(x for x in [str(r["status"]).replace("_", " ") if r["status"] else "status unknown",
                                         f"tier {r['org_tier']}" if r["org_tier"] else ""] if x),
            "tok": {k: row_tokens(r, k) for k, _ in DIRECTORY_FACETS if k != "mem"},   # the member filter is derived in directory.js from "member"
            "show": {"ring": ", ".join(r["rings"]) or "unknown", "tier": ", ".join(r["tiers"]),
                     "proc": cell_text(*r["proc"], labels=r["proc_lbl"]), "mat": cell_text(*r["mat"]), "mkt": cell_text(*r["mkt"], labels=r["mkt_lbl"]),
                     "band": directory_band_text(r), "own": cell_text(r["own"], "")}})
    return {"rows": out}


def directory_csv(rows, base_url):
    """directory.csv (and its copy prospects.csv): one row per owner and PIC-18 county; unknown is written out,
    never left blank. public_member_list is "yes" only for an organization on the public PIC member list; it is blank
    otherwise, which is not a statement about membership."""
    out = io.StringIO()
    w = csv.writer(out, lineterminator="\r\n")
    w.writerow(["org_id", "organization", "website", "hq_city", "hq_state", "pic18_counties", "pic18_site_rows", "rings",
                "site_tiers", "processes", "processes_basis", "materials", "materials_basis", "markets", "markets_basis",
                "employee_band", "employee_band_basis", "ownership", "public_member_list", "evidence_rows",
                "org_record_status", "org_record_tier", "atlas_page", "pic18_site_addresses",
                "processes_value_basis", "markets_value_basis", "employee_band_sources"])

    def safe(v):   # spreadsheets run a leading = + @ - as a formula
        v = str(v)
        return "'" + v if re.match(r"[=+@]|-(?!\d)", v) else v

    def basis_cell(labels):   # SCHEMA 4.24: each shown value's label; a value no bound row names carries none
        return "; ".join(f"{t.replace('_', ' ')}: {label}" for t, label in sorted(labels.items()))

    def cell(tokens):   # readable vocabulary, as on the page
        return "; ".join(t.replace("_", " ") for t in tokens) if tokens else "unknown"
    for r in rows:
        w.writerow([safe(x) for x in [
            r["id"], r["name"], r["website"] or "unknown", r["hq_city"], r["hq_state"], r["county"],
            r["n_sites"], cell(r["rings"]), "; ".join(r["tiers"]),
            cell(r["proc"][0]), r["proc"][1] or "unknown", cell(r["mat"][0]), r["mat"][1] or "unknown",
            cell(r["mkt"][0]), r["mkt"][1] or "unknown", cell(r["band"][0]), r["band"][1] or "unknown",
            cell(r["own"]), "yes" if r["member"] else "", r["evidence"],
            r["status"] or "unknown", r["org_tier"] or "unknown", f"{base_url}orgs/{safe_id(r['id'])}.html",
            "; ".join(r["addr"]), basis_cell(r["proc_lbl"]), basis_cell(r["mkt_lbl"]),
            json.dumps(r["band_sources"], ensure_ascii=False) if r["band_sources"] else ""]])
    return out.getvalue()


def summary_table(label, rows, caption):
    """Summary table: (label, link or None, owners, site rows) lines plus the All PIC-18 total."""
    def name(text, href):
        return f'<a href="{esc(href)}">{esc(text)}</a>' if href else esc(text)
    body = "".join(
        f'<tr><th scope="row">{name(text, href)}</th>'
        f'<td class="num">{fmt_int(n_org)}</td><td class="num">{fmt_int(n_site)}</td></tr>' for text, href, n_org, n_site in label)
    total = (f'<tr class="total"><th scope="row">All PIC-18</th><td class="num">{fmt_int(len({r["id"] for r in rows}))}</td>'
             f'<td class="num">{fmt_int(sum(r["n_sites"] for r in rows))}</td></tr>')
    return (f'<table data-nosort data-nofilter data-nocsv><caption>{esc(caption)}</caption><thead><tr>'
            f'<th scope="col">{esc(caption.rsplit(" ", 1)[1].capitalize())}</th><th scope="col" class="num">Owners</th>'
            f'<th scope="col" class="num">Site rows</th></tr></thead><tbody>{total}{body}</tbody></table>')


def build_directory_page(ctx, rows, integrity):
    n_orgs = len({r["id"] for r in rows})
    n_eco = len({r["id"] for r in rows if r["eco"]})
    n_sites = sum(r["n_sites"] for r in rows)
    counties = sorted({r["county"] for r in rows})
    by_county = [(c, f"directory/{slug(c)}.html", sum(1 for r in rows if r["county"] == c),
                  sum(r["n_sites"] for r in rows if r["county"] == c)) for c in counties]
    ring_keys = sorted({k for r in rows for k in r["ring_sites"]}, key=lambda k: (k == "_", k))
    by_ring = [(f"Ring {k}: {RINGS.get(k, '')}" if k != "_" else "Ring not recorded", f"directory.html?ring={k}#find",
                len({r["id"] for r in rows if r["ring_sites"].get(k)}), sum(r["ring_sites"].get(k, 0) for r in rows))
               for k in ring_keys]
    cap = "active sites (tiers A-C) by"
    summary = (summary_table(by_ring, rows, f"PIC-18 {cap} ring")
               + summary_table(by_county, rows, f"PIC-18 {cap} county"))
    facets = "".join(facet_html(rows, k, h, k == "co") for k, h in sorted(DIRECTORY_FACETS, key=lambda x: x[0] == "co"))
    county_links = " · ".join(f'<a href="directory/{slug(c)}.html">{esc(c)} ({fmt_int(sum(1 for r in rows if r["county"] == c))})</a>'
                              for c in counties)
    body = f"""
<div class="dir-head">
<h1>Northeast Ohio polymer companies</h1>
<p class="lede">The Atlas holds {fmt_int(n_orgs)} owners with at least one active, tier A-C site row in the 18 PIC counties.</p>
<details class="dsummary note" id="units"><summary>Units and filters</summary>
<p>The {fmt_int(n_orgs)} owners are {fmt_int(n_orgs - n_eco)} organization records and
{fmt_int(n_eco)} ecosystem records, with {fmt_int(n_sites)} such site rows.
The <a href="#counts">regional totals</a> count owners with an active tier A-C site row in that county or ring.</p>
<p>An owner with site rows in more than one county or ring is counted in each, so the columns below can
add up to more than the All PIC-18 line. Counts are owners, not unique ultimate parents.</p>
</details>
<div class="dir-links"><a href="search.html">National search</a><a href="directory.csv" download>Full CSV</a></div>
</div>
<div class="directory">
<button class="skip" type="button" id="skip-search" hidden>Skip to search</button>
<details class="dsummary" id="counts" open><summary>Counts by county and ring</summary>
{summary}
</details>
<div id="find">
<noscript><p>Search and ring filters need JavaScript. Browse by county, {DIRECTORY_PAGE} rows per page:
{county_links}. Get every row in <a href="directory.csv">directory.csv</a>.</p></noscript>
<div id="dfind" hidden>
<form id="dfilters" autocomplete="off" role="search" aria-label="Find a company">
<div class="dir-query"><p><label for="dq"><strong>Company, trade name or address</strong></label>
<span class="small muted" id="forms-hint">Also try “tubing” or “medical tubing”.</span>
<input type="search" id="dq" aria-describedby="forms-hint" autocomplete="off" placeholder="Name, street, city or ZIP"></p>
<button class="skip" type="button" id="skip-results">Skip to results</button>
<div id="dchips"></div></div>
<details class="dsummary" id="refine" open><summary>Filters</summary>
<p class="small">Owner counts reflect your other filters.</p>
<div class="facets">{facets}</div>
<details class="more"><summary>How to read the list</summary>
<p><strong>Unknown means nothing is recorded: not zero, not small.</strong> Every filter except the member flag (which is yes or no by construction) shows how many companies are unknown in at least one county (a company with one known and one unknown county row counts under both its value and Unknown).</p>
<p><strong>Counts are companies.</strong> A company with sites in two counties has two rows (one per owner and county) and counts once in the figures above the list and beside each filter choice; the download has one row per owner and county.</p>
<p><strong>Public member list.</strong> A row with the "PIC member" badge is {MEMBER_YES}. A row without it is not marked either way: the member filter's No choice selects the rows without the badge, and that is all it says.</p>
<p>One row per owner and county, grouped by county; an owner with site rows in two counties is listed under both,
with the street addresses of the site rows in that county. Ring and site tier list every value among those site rows; within one
filter the choices are "or", across filters "and". Street addresses are as recorded; a site row with no street says so.</p>
<p><strong>Employees</strong> is the band recorded on the site rows in that county, otherwise the organization's Ohio band, and each row
says which (site or org record). Process, material and market follow the same rule and say so when they come from the organization's
own row. A row can match filters across different sites. Tags are leads, not verified capabilities.
Materials have no per-value rating. Evidence totals cover the owner and all its sites. Downloads include all matching rows.
Bands are bands, never headcounts. "N or more" means the band starts at N or higher.</p></details>
<button type="button" id="dapply">Show results</button>
</details>
</form>
<div class="dir-results">
<div class="dir-status"><span id="dstatus" role="status" aria-live="polite" tabindex="-1" data-integrity="{integrity}"></span>
<button type="button" id="retry" hidden>Retry</button></div>
<p id="dmember" hidden>The public list filter checks for a PIC badge. A missing badge says nothing about membership.</p>
<div class="dir-actions">
<button type="button" id="ddl" disabled>Download CSV</button><button type="button" id="dcopy" disabled>Copy link</button>
<select aria-label="Sort names within each county" id="dsort" form="dfilters"><option value="">Name A–Z</option><option value="desc">Name Z–A</option></select>
<span id="dmsg" role="status"></span></div>
<p id="dleft" class="small" aria-live="polite"></p>
<div id="dlist" hidden>
<p id="dpager"><button type="button" id="dprev" aria-label="Previous {DIRECTORY_PAGE} rows">Previous</button> <span id="dpos"></span> <button type="button" id="dnext" aria-label="Next {DIRECTORY_PAGE} rows">Next</button></p>
<table id="dtable" class="stack" data-nosort data-nofilter data-nocsv><caption class="sr-only">Northeast Ohio polymer companies by PIC-18 county, active tier A-C sites</caption>
<thead class="sr-only"><tr><th scope="col">Owner</th><th scope="col">Site addresses and record details</th></tr></thead><tbody></tbody></table>
<div id="dend"><button type="button">Previous {DIRECTORY_PAGE}</button><button type="button" id="dback">Back to search</button><button type="button">Next {DIRECTORY_PAGE}</button></div>
</div>
</div>
</div>
<details id="plain"><summary>County lists without search</summary>{county_links}</details>
</div>
</div>
"""
    return page(ctx, "Northeast Ohio polymer companies", body, "", "directory",
                "Polymer companies in the 18 Northeast Ohio PIC counties: counts by county and ring, then search, filter and download the list with street addresses.",
                "", '<script src="directory.js" defer></script>')


def directory_static_pages(ctx, rows):
    """{file name: html} for directory/<county>.html, <county>-2.html ...: the same rows, 50 a page, for readers without JavaScript."""
    out = {}
    for c in sorted({r["county"] for r in rows}):
        crows = [r for r in rows if r["county"] == c]
        pages = -(-len(crows) // DIRECTORY_PAGE)
        names = [f"{slug(c)}.html" if n == 1 else f"{slug(c)}-{n}.html" for n in range(1, pages + 1)]
        badge = ' <span class="badge">PIC member</span>'

        def disclosures(site):
            for form in site.get("forms", []):
                label = esc(form["label"])
                links = []
                for i, url in enumerate(form["urls"], 1):
                    text = "Source" if len(form["urls"]) == 1 else f"Source {i}"
                    links.append(f'<a href="{esc(url)}" rel="noreferrer nofollow" '
                                 f'aria-label="{text} for {label} at {esc(site["addr"])}">{text}</a>')
                yield (f'<div class="disclosure small"><strong>Company reported {label}</strong>'
                       f'Observed {esc(form["date"])}{"".join(links)}</div>')

        def addresses(r):
            return "".join(f'<a href="../orgs/{esc(safe_id(r["id"]))}.html#{esc(safe_id(s["id"]))}">'
                           f'{esc(s["addr"])} <small>{esc(s["id"])}</small></a>{"".join(disclosures(s))}' for s in r["sites"])

        def processes(r):
            if r["proc"][1] != "site" or r["n_sites"] == 1:
                return esc(cell_text(*r["proc"], labels=r["proc_lbl"]))
            return "<br>".join(esc(s["id"] + " · " + ", ".join(s["proc"].values())) for s in r["sites"] if s["proc"])

        for n, name in enumerate(names, 1):
            part = crows[(n - 1) * DIRECTORY_PAGE:n * DIRECTORY_PAGE]
            trs = "".join(
                f'<tr><th scope="row"><a href="../orgs/{esc(safe_id(r["id"]))}.html">{esc(r["name"])}</a>'
                f'{badge if r["member"] else ""}</th><td data-csv="{esc("; ".join(r["addr"]))}">'
                f'{addresses(r)}</td>'
                f'<td data-label="Ring">{esc(", ".join(r["rings"]) or "unknown")}</td><td data-label="Site tier">{esc(", ".join(r["tiers"]))}</td>'
                f'<td data-label="Process" data-csv="{esc(cell_text(*r["proc"], labels=r["proc_lbl"]))}">{processes(r)}</td>'
                f'<td data-label="Employees">{esc(directory_band_text(r))}</td></tr>' for r in part)
            nav = "".join([
                f'<a href="{names[n - 2]}">Previous {DIRECTORY_PAGE}</a>' if n > 1 else "",
                f'<a href="{names[n]}">Next {DIRECTORY_PAGE}</a>' if n < pages else "",
                '<a href="../directory.html">All counties</a>',
                f'<a href="../directory.html?county={c}#find">Search {c} County</a>'])
            tbl = table_wrap(
                f'<table data-nosort><caption>{esc(c)} County owners with an active tier A-C site row, '
                f'rows {(n - 1) * DIRECTORY_PAGE + 1} to {(n - 1) * DIRECTORY_PAGE + len(part)} of {len(crows)}</caption><thead><tr>'
                '<th scope="col">Owner</th><th scope="col">Street address</th><th scope="col">Ring</th><th scope="col">Site tier</th>'
                f'<th scope="col">Process</th><th scope="col">Employees</th></tr></thead><tbody>{trs}</tbody></table>', f"{c} County owners")
            body = (f'<h1>{esc(c)} County: Northeast Ohio polymer companies</h1>\n'
                    f'<p class="lede">{plural(len(crows), "owner")} with an active tier A-C site row in {esc(c)} County; page {n} of {pages}. '
                    f'Addresses open individual sites. Process tags marked “org record” apply only to the organization.</p>\n'
                    f'<p class="dir-links">{nav}</p>\n{tbl}\n<p class="dir-links">{nav}</p>')
            out[name] = page(ctx, f"Northeast Ohio polymer companies: {c} County", body, "../", "directory",
                             f"Polymer companies in {c} County, Ohio, with street addresses, {DIRECTORY_PAGE} a page.",
                             main_class="wrap dir-static", main_attrs=" data-share-tables")
    return out


# prospects.html is kept so links shared before the rename work. It sends the reader to the directory with the query string
# (saved filters) and hash intact; without JavaScript the refresh tag does the plain redirect.
PROSPECTS_REDIRECT_JS = "location.replace('directory.html' + location.search + location.hash);\n"


def build_prospects_stub(ctx):
    return page(ctx, "Directory moved", """<div class="recovery">
<div><p class="eyebrow-ink">Northeast Ohio</p><h1>Directory moved</h1></div>
<div class="recovery-links"><a href="directory.html">Open the company directory</a>
<p>This link opens the full list without saved filters.</p></div></div>""", active="recovery",
                head_extra='<noscript><meta http-equiv="refresh" content="0; url=directory.html"></noscript>\n<script src="prospects.js"></script>')


def build_recovery_page(ctx):
    # The host serves this HTML at any depth. Resolve every destination from the configured site.
    base = urllib.parse.urlsplit(SITE_URL).path.rstrip("/") + "/"
    return page(ctx, "Page not found", f"""<div class="recovery">
<div><p class="eyebrow-ink">Error 404</p><h1>Page not found</h1>
<p>Search by address or ZIP in Northeast Ohio, or by name nationwide.</p></div>
<div class="recovery-links">
<a href="{base}directory.html">Find sites in Northeast Ohio</a>
<a href="{base}search.html">Search organizations nationwide</a>
<a href="{base}counties/index.html">Browse Ohio counties</a>
<a href="{base}index.html">Atlas home</a>
</div></div>""", base, active="recovery")


# Label points inside the main polygons, in the north-up SVG frame. Keep the two lakeshore names clear of the coast.
COUNTY_LABELS = {
    "Ashland": (160, 345), "Ashtabula": (512, 95), "Columbiana": (505, 372), "Cuyahoga": (291, 185),
    "Erie": (66, 200), "Geauga": (411, 164), "Huron": (87, 267), "Lake": (406, 94), "Lorain": (190, 216),
    "Mahoning": (514, 306), "Medina": (256, 278), "Portage": (411, 260), "Richland": (91, 353),
    "Stark": (373, 374), "Summit": (332, 275), "Trumbull": (512, 210), "Tuscarawas": (348, 484), "Wayne": (251, 368),
}


def county_picker(counts):
    topo = json.loads(skyline.GEO.read_text(encoding="utf-8"))
    arcs = skyline._arcs(topo)
    counties = {g["properties"]["name"]: skyline._rings(g, arcs) for g in topo["objects"]["counties"]["geometries"]
                if str(g["id"]).startswith("39") and g["properties"]["name"] in PIC18}
    if counties.keys() != set(PIC18) or counties.keys() != COUNTY_LABELS.keys():
        raise ValueError("PIC-18 map requires a boundary and label for every county")
    # One uniform scale and rotation for all rings, including the island in Erie.
    xs, ys = zip(*(p for rings in counties.values() for ring in rings for p in ring))
    left, top, scale = min(xs), min(ys), 600 / (max(xs) - min(xs))

    def project(point):
        x, y = (point[0] - left) * scale, (point[1] - top) * scale
        return .989 * x - .148 * y + 40, .148 * x + .989 * y - 74

    shapes, links = [], []
    for county in sorted(counties):
        n = counts[county]
        tone = sum(n >= cutoff for cutoff in (20, 50, 100))
        rings = [[project(p) for p in ring] for ring in counties[county]]
        x, y = COUNTY_LABELS[county]
        if not skyline.point_in_rings(x, y, rings):
            raise ValueError(f"Label outside {county} County")
        path = "".join("M" + " ".join(f"{a:.1f},{b:.1f}" for a, b in ring) + "Z" for ring in rings)
        attr = (f'href="directory/{slug(county)}.html" data-county="{county}" '
                f'aria-label="{county} County, {plural(n, "owner")}"') if n else ""
        tag = "a" if n else "g"
        # Shore labels always sit outside. Three narrow counties need leaders only at phone widths.
        coast = {"Erie": (100, 130), "Lake": (345, 56)}.get(county)
        leader = {"Richland": (53, 483, 53), "Ashland": (181, 509, 181), "Tuscarawas": (481, 507, 419)}.get(county)
        cx, cy = coast or (x, y - 4)
        kind, extra = "", ""
        if coast:
            kind = " coast"
            extra = f'<line x1="{x}" y1="{y - 12}" x2="{cx}" y2="{cy + 6}"></line>'
        if leader:
            kind = " leader"
            tx, ty, end = leader
            extra = (f'<line x1="{x}" y1="{y + 25}" x2="{end}" y2="{ty - 19}"></line>'
                     f'<text class="outside" x="{tx}" y="{ty}">{county}</text>')
        shapes.append(f'<{tag} {attr} class="tone{tone}{kind}">'
                      f'<path class="land" d="{path}"></path>{extra}'
                      f'<text class="place" x="{cx}" y="{cy}">{county}</text>'
                      f'<text class="total" x="{x}" y="{y + (7 if coast else 19)}">{fmt_int(n)}</text></{tag}>')
        if n:
            links.append(f'<a {attr}>{county} <b>{fmt_int(n)}</b></a>')
    return f"""<figure id="county-picker">
<figcaption class="map-note"><h2>Owners by county</h2>
<p>Choose a county to open its list.</p>
<div class="owner-key"><span class="tone0">0–19</span><span class="tone1">20–49</span>
<span class="tone2">50–99</span><span class="tone3">100+</span></div></figcaption>
<a class="skip-counties" href="#explore">Skip county links</a>
<details class="county-list"><summary>Show county list</summary><div>{"".join(links)}</div></details>
<svg class="county-map" viewBox="-6 -4 588 576" role="group" aria-label="Northeast Ohio county directory">{"".join(shapes)}</svg>
<p class="county-count-note">Owners with sites in several counties count once in each.</p>
</figure>"""


def build_index(ctx):
    a = ctx.atlas
    sites = a.sites
    oh = [s for s in sites if s.get("state") == "OH"]
    pic = [s for s in oh if s.get("county") in PIC12]
    n_org_active = [o for o in a.orgs.values() if o.get("status") == "active"
                    and o.get("verification_tier") in ("A", "B", "C")]
    oh_active_org_ids = {s["org_id"] for s in active_ab(oh)}
    parents_oh = [o for o in n_org_active if o["org_id"] in oh_active_org_ids]
    eco_active = [e for e in a.eco.values() if e.get("status") == "active"
                  and e.get("verification_tier") in ("A", "B", "C")]
    prog_active = [p for p in a.programs if p.get("status") == "active"]
    u_sites = [s for s in sites if s.get("verification_tier") == "U"]
    u_orgs = [o for o in a.orgs.values() if o.get("verification_tier") == "U"]
    with_coords = [s for s in sites if nonempty(s.get("latitude"))]

    def card(num, unit, filt):
        return (f'<div class="card"><div class="big">{fmt_int(num)}</div>'
                f'<div class="unit">{esc(unit)}</div><div class="filter">{esc(filt)}</div></div>')

    cards = "".join([
        card(len(active_ab(sites)), "Site rows", "Operating status active, tiers A-C, all locations held, not only US states"),
        card(len(active_ab(oh)), "Ohio site rows", "State = OH; operating status active; verification tiers A-C"),
        card(len(active_ab(pic)), "PIC-18 county site rows", "Ohio county in the 18 PIC counties (NEO-SMART region); operating status active; tiers A-C"),
        card(len(n_org_active), "Organization rows (parents)", "Status active; verification tiers A-C; all locations held (organization rows are not split by country)"),
        card(len(parents_oh), "Parent organization rows with an Ohio footprint", "Organization status active, tiers A-C, and at least one active Ohio site row in tiers A-C"),
        card(len(eco_active), "Ecosystem organization rows", "Ring 5 (schools, associations, economic development, labs); status active; tiers A-C"),
        card(len(prog_active), "Program rows", "Education, training and research programs with status active; all tiers"),
    ])
    ring_groups = defaultdict(list)
    for s in active_ab(sites):
        ring_groups[s["_ring"] or "?"].append(s)
    ring_rows = "".join(
        f'<tr><th scope="row">{ring_badge(r)} {esc(RINGS.get(r, "Ring not recorded"))}</th>'
        f'<td class="num">{fmt_int(len(ring_groups.get(r, [])))}</td>'
        f'<td>{esc(RING_TESTS.get(r, ""))}</td></tr>'
        for r in ["1", "2", "3", "4", "5", "?"] if r != "?" or ring_groups.get("?"))
    ring_tbl = table_wrap(
        f"<table><caption>Site rows by ring (operating status active; tiers A-C; all locations held: {geo_note(active_ab(sites))})</caption>"
        "<thead><tr><th scope=\"col\">Ring</th><th scope=\"col\" class=\"num\">Site rows</th>"
        f"<th scope=\"col\">One-line test</th></tr></thead><tbody>{ring_rows}</tbody></table>",
        "Site rows by ring")
    tier_rows = "".join(
        f'<tr><th scope="row">{tier_badge(t)}</th><td>{esc(TIERS[t][0])}</td><td>{esc(TIERS[t][1])}</td></tr>'
        for t in TIER_ORDER)
    tier_tbl = table_wrap(
        "<table data-nosort><caption>Verification tiers</caption><thead><tr><th scope=\"col\">Tier</th>"
        "<th scope=\"col\">Meaning</th><th scope=\"col\">Typical sources</th></tr></thead>"
        f"<tbody>{tier_rows}</tbody></table>", "Verification tiers")
    eligible = pic18_active_sites(sites)
    owners = {(s["county"], s["org_id"]) for s in eligible}
    n_owners = len({oid for _, oid in owners})
    picker = county_picker(Counter(c for c, _ in owners))
    body = f"""
<section class="entry" aria-labelledby="hero-title">
<div class="entry-intro">
<p class="edition">PIC-18 directory · Built <time datetime="{esc(ctx.built_on)}">{esc(ctx.built_on)}</time></p>
<h1 id="hero-title">Northeast Ohio polymer companies</h1>
<p class="scope"><strong>{fmt_int(n_owners)} owners</strong> with <strong>{fmt_int(len(eligible))} active sites</strong> in 18 counties.
Includes sites in verification tiers A–C.</p>
<div id="regional-search" hidden>
<form role="search" action="directory.html#find" method="get">
<label for="company">Company name, street, city or ZIP code</label>
<div class="entry-field"><input type="search" name="q" id="company" placeholder="Try Avient or Akron" autocomplete="off">
<button type="submit"><svg viewBox="0 0 24 24" aria-hidden="true" fill="none" stroke-width="2.5">
<circle cx="10" cy="10" r="7"></circle><path d="M15 15L22 22"></path></svg>Search</button></div></form>
</div>
<noscript><p>Choose a county for names and addresses, or download the full regional list.</p></noscript>
<div class="entry-links"><a href="directory.html">Browse directory</a><a download href="directory.csv">Download full CSV</a>{'<a href="labs.html">Lab Finder</a>' if ctx.labs else ''}</div>
<div class="entry-national" hidden><a href="search.html">Search all organizations nationwide&nbsp;→</a></div>
<p class="small muted">Coverage varies. Check each record’s sources and dates.</p>
</div>
{picker}
</section>
<section class="research" aria-labelledby="explore">
<h2 id="explore" tabindex="-1">Explore the Atlas</h2>
<div class="research-links">
<a href="counties/index.html">County profiles</a><a href="experts.html">Research &amp; programs</a>
<a href="#rings">The five rings</a><a href="#method">Sources and methods</a>
</div></section>

<h2 id="counts">Headline counts</h2>
<p>{esc(SOURCE_CLASS_NOTE)} Verification tier U (unverified candidates) is not counted in the headline
figures below: there are {fmt_int(len(u_sites))} tier U site rows and {fmt_int(len(u_orgs))} tier U
organization rows held but excluded here.</p>
<div class="home-totals">{cards}</div>
<p class="small muted">All figures are rows in the Atlas, not industry totals, and not unique ultimate
parents. Official benchmarks (BLS QCEW) are shown on the county pages as count benchmarks, not matched
coverage. For comparison, the database holds {fmt_int(len(sites))} site rows, {fmt_int(len(a.orgs))}
organization rows and {fmt_int(len(a.eco))} ecosystem organization rows in total, across all statuses and all
tiers (including candidates and tombstones); {fmt_int(len(with_coords))} of the site rows carry
reference coordinates.</p>

<h2 id="rings">The five rings</h2>
{ring_tbl}
<p class="small muted">A site's ring may differ from its parent's. Where a site row has no ring recorded,
pages show the parent organization's ring, marked with an asterisk.</p>

<h2 id="method">How the Atlas works</h2>
<details class="more"><summary>Verification tiers</summary>
{tier_tbl}
<p class="small muted">A record's tier is the tier of its weakest must-have field.</p>
</details>
<details class="more"><summary>About the data</summary>
<ul>
<li>Canonical data is CSV in the <a href="{esc(ctx.repo_url)}" rel="noopener">project repository</a>.
This site is generated from it and carries no data of its own.</li>
<li>Check sources and verification dates on individual records. Evidence varies by field.
NAICS codes are shown with their provenance because companies rarely publish a corporate 6-digit NAICS.</li>
<li>Licensed rankings and listings stay out of the Atlas. A named directory can support a site employee range.</li>
<li>Coordinates on the maps are reference data (interpolated from addresses, not rooftop) and are never evidence.</li>
<li>No personal contact data is published. University and federal-laboratory researchers appear only with
publicly stated name, role, research specialty and public profile URL, on their institution's page.
To request a correction or removal, <a href="{esc(researcher_feedback_url(ctx))}" rel="noopener noreferrer">open a correction or removal issue</a>.</li>
</ul>
</details>
<details class="more"><summary>License and attribution</summary>
<p>Original database content compiled here is licensed
<a href="https://creativecommons.org/licenses/by-nc/4.0/" rel="noopener">CC BY-NC 4.0</a>; scripts are MIT.
Please attribute "Polymer Industry Atlas, Polymer Industry Cluster (PIC), Greater Akron Chamber".</p>
</details>
"""
    # Without sortable.js the narrow table layout needs the real headers left in place.
    head = ('<meta name="referrer" content="no-referrer">'
            '<noscript><style>@media(max-width:44rem){.table-wrap table{width:100%;min-width:0;table-layout:fixed}'
            '.table-wrap :is(th,td,caption,.badge){white-space:normal;overflow-wrap:anywhere;padding:5px}}'
            '</style></noscript>')
    return page(ctx, "Home", body, "", "index", head_extra=head)


def build_skyline_page(ctx):
    sites = active_ab(ctx.atlas.sites)
    pic = [s for s in sites if s.get("state") == "OH" and s.get("county") in PIC12]
    examples = {}
    sky = skyline.payload(sites, lambda s: s["_ring"] or "?", set(PIC12), examples=examples)
    ctx.skyline = sky
    digest = hashlib.sha256(json.dumps(sky, separators=(",", ":")).encode()).hexdigest()
    records, top = [], []
    for x, y, count, _, _, places in sky["hex"]:
        example = examples[x, y]
        oid, sid = safe_id(example["org_id"]), safe_id(example["site_id"])
        records.append(f"{oid}.html#{sid}")
        if len(top) < 10:
            link = 'orgs/' + records[-1]
            top.append(f'<li><div><b>{esc(places or "Unnamed area")}</b>'
                       f'<a href="{link}">{esc(example["site_name"] or sid)}</a></div>'
                       f'<strong>{fmt_int(count)}</strong></li>')
    body = f"""
<div class="sky-head">
<div><p>Lower 48 states · {plural(sky["n"], "site")}</p><h1>3D skyline</h1></div>
<button id="sky-open" type="button" hidden>Open 3D</button>
</div>
<div class="sky-layout">
<section class="sky-map" aria-label="Site concentrations">
<div class="sky-panel">
<div class="sky-focus" hidden>
<button type="button" data-sky-focus="us" aria-pressed="true">United States</button>
<button type="button" data-sky-focus="ohio" aria-pressed="false">Northeast Ohio</button>
</div>
<div id="skyline" data-src="skyline.json" data-lib="{THREE_JS}" data-digest="{digest}"
 data-records="{' '.join(records)}">{skyline.preview(sky)}<span id="sky-pin" hidden></span></div>
<div class="sky-key"><span>Fewer sites</span><span class="ramp"></span><span>More</span><span>≈ 30 mi per hex</span></div>
<div class="sky-tools" hidden>
<button type="button" id="sky-out" aria-label="Zoom out">−</button>
<button type="button" id="sky-in" aria-label="Zoom in">+</button>
<button type="button" id="sky-reset">Reset</button>
<button type="button" id="sky-play">Play rotation</button>
</div>
<div class="sky-info" hidden>
<select id="sky-area" aria-label="Choose a column by site count and place"></select>
<a id="sky-record">View example site</a>
<div id="sky-detail" aria-live="polite"><b></b><span></span></div>
</div>
</div>
<p id="sky-status" role="status"></p>
<p class="sky-caption">Taller columns show more active site rows in tiers A–C. Lime outlines mark the 18 PIC counties.
Positions use reference coordinates interpolated from addresses. They do not verify a site.</p>
<p class="sky-caption">The Atlas holds <b>{fmt_int(len(sites))}</b> active site rows in tiers A–C
({geo_note(sites)}), including <b>{fmt_int(len(pic))}</b> in the 18 PIC counties.
The map shows <b>{fmt_int(sky["n"])}</b> with coordinates in the lower 48.</p>
<div class="sky-links"><a href="directory.html">Find companies</a><a href="map.html">Street map</a><a href="counties/index.html">Counties</a></div>
</section>
<section class="sky-list">
<h2>Largest clusters</h2>
<div><span>Places and one example site</span><span>Sites</span></div>
<ol>{"".join(top)}</ol>
</section>
</div>
"""
    return page(ctx, "3D skyline", body, "", "sky", scripts='<script src="skyline.js" defer></script>',
                main_class="wrap sky-page")


def build_map_page(ctx, data_rows):
    states = sorted({r[6] for r in data_rows if r[6]})
    rings_cb = "".join(
        f'<label><input type="checkbox" name="ring" value="{r}" checked> '
        f'<span class="swatch" style="background:var(--r{r})"></span>Ring {r}: {esc(RINGS[r])}</label>'
        for r in RINGS)
    rings_cb += ('<label><input type="checkbox" name="ring" value="x" checked> '
                 '<span class="swatch" style="background:var(--rx)"></span>Ring not recorded</label>')
    tiers_cb = "".join(
        f'<label><input type="checkbox" name="tier" value="{t}" checked> Tier {t}: {esc(TIERS[t][0])}</label>'
        for t in TIER_ORDER)
    states_cb = "".join(
        f'<label><input type="checkbox" name="state" value="{esc(s)}" checked> {esc(s)}</label>' for s in states)
    n_sites = len(ctx.atlas.sites)
    body = f"""
<h1>Map of sites</h1>
<p class="lede">Physical establishments (site rows) that have coordinates, colored by ring. Use the filters to
narrow by ring, verification tier and state. Click a dot for details and a link to the parent organization.</p>
<form id="filters" onsubmit="return false">
<details class="dsummary note" id="coords"><summary>Pins are approximate (not rooftop locations).</summary>
<p><strong>Coordinates are reference data.</strong> They are interpolated from street
addresses (not rooftop locations) and are never evidence of a site's existence, scope or verification tier.
{fmt_int(len(data_rows))} of {fmt_int(n_sites)} site rows carry coordinates; the others are not on the map.
By default only sites with operating status active are shown. Dots for Ring 5 are
ecosystem organizations. A ring marked with an asterisk in a popup is inherited from the parent
organization because the site row has no ring of its own.</p>
</details>
<details class="dsummary phone" id="mapfilters" data-fold open><summary>Filters</summary>
<div class="filters">
<fieldset><legend>Ring</legend>{rings_cb}</fieldset>
<fieldset><legend>Verification tier</legend>{tiers_cb}
<label><input type="checkbox" id="f-allstatus"> Include closed, idled and unknown-status sites</label></fieldset>
<fieldset><legend>Area</legend>
<label><input type="checkbox" id="f-pic18" checked data-counties="{esc(",".join(PIC12))}"> Only the 18 PIC counties (Ohio)</label></fieldset>
<fieldset><legend>State</legend>
<div class="btn-row"><button type="button" id="st-all">All</button><button type="button" id="st-oh">Ohio only</button><button type="button" id="st-none">None</button></div>
<div class="scroll">{states_cb}</div></fieldset>
</div>
<div class="btn-row"><button type="button" id="fit">Zoom to visible sites</button></div>
</details>
</form>
<p id="map-status" role="status" aria-live="polite">Loading map data...</p>
<div id="map" role="application" aria-label="Map of polymer industry sites"></div>
<noscript><p>The map needs JavaScript. County pages and search are available without the map.</p></noscript>
<h2 id="maplist-h">Sites shown on the map, as a list</h2>
<p class="small">The dots on the map cannot be reached with the keyboard. This list holds the same site rows, with their street
addresses; "Show on map" centres the map on one and opens its details. Every site is also on its
<a href="counties/index.html">county page</a> (PIC-18) or its organization page, reachable via <a href="search.html">search</a>.</p>
<div id="maplist" aria-labelledby="maplist-h"></div>
<p class="small muted">Map tiles &copy; OpenStreetMap contributors.</p>
"""
    head = '<link rel="stylesheet" href="vendor/leaflet/leaflet.css">'
    scripts = ('<script src="vendor/leaflet/leaflet.js"></script>\n'
               '<script src="map.js"></script>')
    return page(ctx, "Street map", body, "", "map", "Street map of polymer industry sites by ring.", head, scripts)


def sites_json(ctx):
    """Compact site data for the map (only rows with coordinates)."""
    a = ctx.atlas
    cols = ["id", "lat", "lon", "name", "org", "city", "st", "ring", "inh", "tier", "status", "co", "street", "zip"]
    rows, orgs = [], {}
    for s in a.sites:
        try:
            lat, lon = float(s["latitude"]), float(s["longitude"])
        except (TypeError, ValueError, KeyError):
            continue
        rows.append([s["site_id"], round(lat, 5), round(lon, 5), s.get("site_name") or "",
                     s["org_id"], s.get("city") or "", s.get("state") or "",
                     s["_ring"] or "", 1 if s["_ring_inherited"] else 0,
                     s.get("verification_tier") or "", "duplicate entry" if a.held_as(s) else s.get("operating_status") or "", s.get("county") or "",
                     str(s.get("street_address") or "").strip(), s.get("zip") or ""])
        orgs[s["org_id"]] = a.name_of(s["org_id"]) or ""
    return {"cols": cols, "orgs": orgs, "rows": rows}


def vals(value):
    """';'-separated multi-value field -> list of stripped values."""
    return [v.strip() for v in str(value or "").split(";") if v.strip()]


def org_field_sources(org, sites, field):
    """Map each recorded token to its supplying rows. None denotes the company row."""
    sources = {token: [None] for token in vals(org.get(field))}
    for site in sites:
        if (site.get("operating_status") or "").strip() == "closed":
            continue
        for token in dict.fromkeys(vals(site.get(field))):
            sources.setdefault(token, []).append(site)
    return sources


SPEC_LABELS = {  # controlled-vocabulary tokens whose plain underscore->space form reads badly
    "polyethylene_pe": "polyethylene (PE)", "polypropylene_pp": "polypropylene (PP)",
    "polyurethane_pu": "polyurethane (PU)", "pet_petg": "PET / PETG", "sbr": "SBR",
    "composites_frp": "composites (FRP)", "composites_rtm_infusion": "composites (RTM, infusion)",
    "thermoplastic_elastomers_tpe_tpu": "thermoplastic elastomers (TPE/TPU)",
    "elastomers_rubber": "elastomers & rubber", "adhesives_sealants": "adhesives & sealants",
    "bioplastics_biobased": "bioplastics & bio-based", "recycling_circularity": "recycling & circularity",
    "membranes_separations": "membranes & separations", "films_flexible_packaging": "films & flexible packaging",
    "degradation_biodegradation": "degradation & biodegradation", "extrusion_film_blown": "blown film extrusion",
    "extrusion_film_cast": "cast film extrusion", "thermoforming_vacuum": "thermoforming (vacuum)",
    "compounding_extrusion": "compounding & extrusion", "printing_decorating_plastics": "printing & decorating plastics",
    "mold_tool_making": "mold & tool making", "rubber_mixing_compounding": "rubber mixing & compounding",
    "rubber_molding_injection": "rubber molding (injection)", "additive_manufacturing_polymer": "additive manufacturing (polymer)",
    "additive_manufacturing_metal": "additive manufacturing (metal)", "additive_manufacturing_science": "additive manufacturing science",
    "composites_hand_layup": "composites (hand layup)", "composites_carbon": "composites (carbon)",
}
SPEC_DROP = {"other_specified_in_notes"}


def norm_specialty(v):
    """Display form of a research specialty. Vocabulary tokens get readable labels; free text keeps its
    wording and acronyms (only a sentence-case capital is lowered). '' for placeholder values."""
    v = (v or "").strip().strip(".;,").strip()
    if not v or v.lower() in SPEC_DROP:
        return ""
    if v.lower() in SPEC_LABELS:
        return SPEC_LABELS[v.lower()]
    if re.fullmatch(r"[a-z0-9_]+", v):
        return v.replace("_", " ")
    v = re.sub(r"\s+", " ", v)
    if re.match(r"[A-Z][a-z]", v) and not re.match(r"[A-Z][a-z]+[A-Z]", v):  # 'Polymer physics' -> 'polymer physics', keep 'BioMEMS'
        v = v[0].lower() + v[1:]
    return v


def specs_of(values):
    out, seen = [], set()
    for x in values:
        d = norm_specialty(x)
        if d and d.lower() not in seen:
            seen.add(d.lower()); out.append(d)
    return sorted(out, key=str.lower)


CRED_LABELS = {"bs": "BS", "ms": "MS", "phd": "PhD", "aas_associate": "AAS", "certificate": "certificate",
               "registered_apprenticeship": "registered apprenticeship"}


LAB_TYPES = {"government_lab_agency", "nonprofit_rd_consortium"}


def role_withheld(published):
    """True if a researcher's role line carries build wording ("pages fetched/searched ..."): the site shows the vocabulary role instead,
    and the release blanks role_as_published (its `role` column keeps the vocabulary value)."""
    return nonempty(published) and prose_wording(published)


def published_role(p):
    """The role line as published, unless role_withheld; then the vocabulary role."""
    published = p.get("role_as_published")
    return (published if nonempty(published) and not role_withheld(published) else "") or str(p.get("role") or "").replace("_", " ")


def experts_json(ctx):
    """Researchers + programs for experts.html. Public professional facts only, exactly as institution pages show them."""
    a = ctx.atlas
    insts, people, programs = {}, [], []

    def inst(oid):
        if oid not in insts:
            e = a.eco.get(oid) or a.orgs.get(oid) or {}
            sub = e.get("ecosystem_subtype") or ""
            insts[oid] = [e.get("legal_name") or oid, e.get("city") or "", e.get("state") or "",
                          "lab" if sub in LAB_TYPES else ("edu" if sub.startswith(("university", "k12", "workforce")) else "other")]
        return oid

    for p in a.people:
        href = safe_href(p.get("public_profile_url")) or ""   # safe_href refuses a URL that embeds an email, encoded or not
        specs = specs_of(vals(p.get("research_specialties")))
        role = published_role(p)
        modes = sorted({str(g.get("mode") or "").replace("_", " ") for g in a.engagement_by_person.get(p.get("person_id"), [])} - {""})
        people.append([p.get("full_name") or "", role, specs, inst(p.get("institution_org_id")), href, modes])
    for g in a.programs:
        if g.get("status") not in ("active", "", None):
            continue
        href = safe_href(g.get("url") or g.get("public_door_url")) or ""
        specs = specs_of(x for f in ("specialty_processes", "specialty_materials", "research_areas") for x in vals(g.get(f)))
        creds = ", ".join(CRED_LABELS.get(c, c.replace("_", " ")) for c in vals(g.get("credential_types")))
        level = "" if creds or g.get("level") == "none" else ", ".join(vals(g.get("level"))).replace("_", " ")
        ptype = str(g.get("program_type") or "").replace("_", " ")
        if creds == ptype:  # 'certificate · certificate'
            creds = ""
        programs.append([g.get("program_name") or "", inst(g.get("institution_org_id")), ptype, level, creds, specs, href])
    return {"insts": insts, "people": people, "programs": programs}


def build_experts_page(ctx, index, integrity):
    from build_echo_spine import STATE_NAMES

    insts = index["insts"]
    names = {code: name for name, code in STATE_NAMES.items()}
    states = sorted({i[2] for i in insts.values() if i[2]})
    options = "".join(f'<option value="{esc(st)}" data-name="{esc(names.get(st, st))}">{esc(st)}</option>'
                      for st in states)
    links = "".join(f'<li><a href="orgs/{esc(k)}.html">{esc(v[0])}</a> {esc(v[2])}</li>'
                    for k, v in sorted(insts.items(), key=lambda item: item[1][0].casefold()))
    body = f"""
<h1>Research &amp; programs</h1>
<p class="xscope">Polymer research by university faculty and federal lab staff, plus active programs nationwide.</p>
<form id="xfinder" onsubmit="return false" role="search" hidden>
<div class="xfields">
<label>Name, specialty or institution<input type="search" id="q" autocomplete="off" placeholder="Try rheology Ohio"></label>
<label>State<select id="state"><option value="">Any state</option>{options}</select></label>
<label>Show<select id="show"><option value="both">All records</option>
<option value="people">Researchers</option><option value="programs">Programs</option></select></label>
</div>
<button type="button" id="clear">Clear all</button>
<details class="dsummary" id="xfilters"><summary>Filters &amp; sort</summary>
<div class="filters"><label>Institution type<select id="kind"><option value="">Any type</option>
<option value="edu">Education and training</option><option value="lab">Labs and consortia</option><option value="other">Other</option></select></label>
<label>Sort results<select id="sort"><option value="inst">Most matches by institution</option>
<option value="instaz">Institution A to Z</option><option value="name">Surname or program A to Z</option></select></label></div>
<details class="dsummary" id="xtopics" hidden><summary>Common specialties</summary>
<div id="chips"></div></details>
</details>
<div id="xactive"></div>
<button type="button" id="noinst" hidden></button>
<p id="count" role="status" data-integrity="{integrity}">Loading research records…</p>
<button type="button" id="retry" hidden>Retry</button>
</form>
<div id="xfallback">
<h2>{plural(len(insts), "institution")}</h2>
<p>Open an institution to see its records. The full index covers {plural(len(index["people"]), "researcher record")} and {plural(len(index["programs"]), "active program record")}.</p>
<ul>{links}</ul>
</div>
<div id="xlist" hidden>
<p id="empty" hidden>Nothing matches. Try fewer words or clear the filters.</p>
<div class="xviews">
<nav class="xtabs" aria-label="View" id="tabs"><button type="button" data-view="browse" aria-pressed="true">Institutions</button><button type="button" data-view="results" aria-pressed="false">Results list</button></nav>
<div class="tbar" id="xbar"><button type="button" id="xcsv">Download these rows (CSV)</button><button type="button" id="xcopy">Copy link</button><span class="tmsg" id="xmsg" role="status"></span></div>
</div>
<section id="browse" aria-labelledby="browse-h"><h2 id="browse-h" class="sr-only">Institutions</h2>
<details class="dsummary phone" id="instfold" data-fold open><summary>Full institution table</summary>
<label id="xorder">Sort institutions <select id="order"></select></label><div id="insts"></div></details>
<div id="preview"></div></section>
<section id="ppl" aria-labelledby="ppl-h" hidden><a id="to-programs" href="#prg">Jump to programs</a><h2 id="ppl-h">Researchers</h2><div id="people"></div></section>
<section id="prg" tabindex="-1" aria-labelledby="prg-h" hidden><h2 id="prg-h">Programs</h2><div id="programs"></div></section>
</div>
<p class="small muted">Researchers’ names, roles, specialties and profile links come from public institution pages.
Specialties are lightly normalized for search. To request a correction or removal,
<a href="{esc(researcher_feedback_url(ctx))}" rel="noopener noreferrer">open a correction or removal issue</a>.</p>
"""
    return page(ctx, "Research & programs", body, "", "experts",
                "Find polymer programs and researchers by specialty, institution or state.",
                '<meta name="referrer" content="no-referrer"><script src="experts.js" defer></script>',
                main_class="wrap experts")


def build_search_page(ctx, index, integrity):
    # HQ choices must be usable and validated even when the index request fails.
    n = len(index["rows"])
    state_col = index["cols"].index("st")
    states = sorted({r[state_col] for r in index["rows"] if r[state_col]})
    state_opts = "".join(f'<option value="{esc(st)}">{esc(st)}</option>' for st in states)
    ring_opts = '<option value="">Any ring</option>' + "".join(
        f'<option value="{r}">Ring {r}: {esc(RINGS[r])}</option>' for r in RINGS)
    body = f"""
<h1>Search organizations</h1>
<p class="national-scope"><strong>{fmt_int(n)} records</strong> across all verification tiers, including ecosystem organizations.</p>
<p id="static-search">Live search needs JavaScript. <a href="counties/index.html">Browse Ohio counties and open a site record</a>.</p>
<form onsubmit="return false" role="search" autocomplete="off" hidden>
<label for="q">Name, trade name or city
<input type="search" id="q" autocomplete="off" placeholder="Try a name or city"></label>
<label for="state">State or province<select id="state"><option value="">Any</option>{state_opts}</select></label>
<label for="ring">Ring<select id="ring">{ring_opts}</select></label>
<div class="national-options">
<label><input type="checkbox" id="tomb" checked> Include closed, acquired and merged records</label>
<button type="button" id="clear-search">Reset</button>
</div>
</form>
<p class="national-place">Locations refer to headquarters or ecosystem organizations. Sites can be elsewhere.
<a href="directory.html">Northeast Ohio site directory</a></p>
<div class="national-bar">
<p id="count" role="status" aria-live="polite" tabindex="-1" data-integrity="{integrity}"></p>
<button type="button" id="retry" hidden>Retry</button>
<button type="button" id="copy" hidden>Copy link</button>
<span role="status" id="message"></span>
<nav id="pages" aria-label="Result pages" hidden>
<button type="button" id="prev">Previous</button>
<select id="page" aria-label="Result page"></select>
<button type="button" id="next">Next</button>
</nav>
</div>
<ul id="results" class="results"></ul>
<button type="button" id="more" hidden>Next page</button>
"""
    return page(ctx, "Search", body, "", "search", "Search the Atlas by organization name.", "",
                '<script src="search.js" defer></script>', main_class="wrap national")


def orgs_json(ctx):
    a = ctx.atlas
    cols = ["id", "name", "trade", "city", "st", "ring", "kind", "status", "tier", "addr"]

    def addr(org_id):
        """The site address of an organization with exactly one active site row; otherwise how many it has (never a guess at which)."""
        active = [s for s in a.sites_by_org.get(org_id, []) if s.get("operating_status") == "active"]
        if len(active) == 1:
            return "Address: " + site_address(active[0])
        return plural(len(active), "active site row") + ": addresses on its page" if active else ""
    rows = []
    for o in a.orgs.values():
        rows.append([safe_id(o["org_id"]), o.get("legal_name") or "", o.get("trade_names") or "",
                     o.get("hq_city") or "", o.get("hq_state") or "", o.get("ring_primary") or "",
                     "o", o.get("status") or "", o.get("verification_tier") or "", addr(o["org_id"])])
    for e in a.eco.values():
        rows.append([safe_id(e["org_id"]), e.get("legal_name") or "", "", e.get("city") or "",
                     e.get("state") or "", "5", "e", e.get("status") or "", e.get("verification_tier") or "", addr(e["org_id"])])
    rows.sort(key=lambda r: (r[1].lower(), r[0]))
    return {"cols": cols, "rows": rows}


def dl(pairs):
    """Definition list from (label, html) pairs; empty values are skipped."""
    items = "".join(f"<dt>{esc(k)}</dt><dd>{v}</dd>" for k, v in pairs if v not in (None, ""))
    return f'<dl class="fields">{items}</dl>' if items else ""


EVIDENCE_CLASS = {"own_site": "Company's own site", "government_filing": "Government filing", "registry": "Registry record",
                  "directory": "Directory listing", "press": "News or trade press",
                  "platform_category": "Platform category (a lead, not proof)", "harvest_roster": "Roster list (a lead, not proof)"}
EVIDENCE_CLAIM = {"existence": "Exists", "activity": "Does the work", "scope": "Polymer scope", "address": "Address",
                  "parent": "Parent link", "liveness": "Operating", "code": "Code", "size_band": "Size band",
                  "offers_line_from": "Offers a producer's line"}


def evidence_strength(effect):
    if effect == "contradicts":
        return "Contradicts this claim"
    t = str(effect or "").replace("supports_", "")
    return f"Tier {t} for this claim" if t in TIERS else str(effect or "")


def evidence_urls(ref):
    # Apply entry masks and whole-token exclusions before separating adjacent links.
    urls = []
    for token in source_urls(ref):
        for url in re.split(r";(?=https?://)", token, flags=re.I):
            if public_url(url) and url not in urls:
                urls.append(url)
    return urls


def observation_band(row):
    """Only the controlled band at the start of the claim, never a count or quote."""
    field = "site" if row.get("record_table") == "sites" else "ohio"
    m = re.match(rf"employee_band_{field}=([0-9+-]+)(?=[:;]| from )", row.get("claim_detail") or "")
    return m[1] if m and m[1] in {name for name, _, _ in gate.ATLAS_BANDS} else ""


def reviewed_bands(site, sizes):
    """Match the explicit December 11 review. Observation order and equal ranges cannot identify a witness."""
    note = site.get("notes") or ""
    if note.count("Current BAND-SOURCE:") != 1 or note.count("Witness EVD-") != 1:
        return None
    m = re.search(
        r"(?<!\S)Current BAND-SOURCE: employee_band_site=([0-9+-]+) from OSHA ITA Form 300A, "
        r"([0-9]{4}-12-31) \(government_filing\)\. Witness (EVD-[0-9]{6})\."
        r"(?: Supersedes (EVD-[0-9]{6}) dated ([0-9]{4}-[0-9]{2}-[0-9]{2})\.)?$", note.strip())
    if not m:
        return None
    band, filed, current, previous, prior_date = m.groups()
    by_id = {r.get("evidence_id"): r for r in sizes}
    if (len(by_id) != len(sizes) or current == previous or
            set(by_id) != ({current, previous} if previous else {current})):
        return None
    if any(r.get("record_table") != "sites" or r.get("record_id") != site["site_id"] or
           r.get("source_class") != "government_filing" or r.get("tier_effect") != "supports_B" or
           not observation_band(r) or not r.get("source_ref") or
           not gate._iso_date(r.get("observed_date") or "") for r in sizes):
        return None
    now = by_id[current]
    if (band != site.get("employee_band_site") or band != observation_band(now) or
            filed != now.get("observed_date") or
            not now["claim_detail"].startswith(f"employee_band_site={band}; OSHA ITA Form 300A, filing year {filed[:4]};") or
            not re.match(rf"OSHA ITA Form 300A; ITA record id [0-9]+; filing year {filed[:4]};", now["source_ref"])):
        return None
    if note.count("Supersedes EVD-") != int(bool(previous)):
        return None
    if previous:
        old = by_id[previous]
        # The inspection's open date can predate the date the evidence was observed.
        if not gate._iso_date(prior_date) or prior_date >= filed or gate.dated_osha_or_ppp(old) != prior_date:
            return None
        if "Historical (superseded) BAND-SOURCE:" in note:
            history = (f"Historical (superseded) BAND-SOURCE: employee_band_site={observation_band(old)} "
                       f"from OSHA inspection record, opened {prior_date} (government_filing; band only, not a headcount).")
            if not note.strip()[:m.start()].rstrip().endswith(history):
                return None
    elif "Historical (superseded) BAND-SOURCE:" in note:
        return None
    return current, previous, prior_date


def reviewed_address(site, rows):
    """Recognize only the explicit street-number correction cited by both the site and the physical filing."""
    pair = [r for r in rows if r.get("claim_type") == "address"]
    if len(pair) != 2 or not all(site.get(k) for k in ("site_id", "site_name", "street_address", "city", "state", "zip")):
        return None
    for r in pair:
        eid = r.get("evidence_id")
        if (r.get("record_table") != "sites" or r.get("record_id") != site["site_id"]
                or r.get("tier_effect") not in {"supports_A", "supports_B", "supports_C", "supports_U"}
                or not re.fullmatch(r"EVD-[0-9]{6}", eid or "")
                or sum(other.get("evidence_id") == eid for other in rows) != 1):
            return None

    street = site["street_address"]
    number, _, road = street.partition(" ")
    note = site.get("notes") or ""
    prefix, _, correction = note.partition("Street corrected ")
    date, _, statement = correction.partition(". ")
    if (not number.isdigit() or not road or (prefix and not prefix[-1].isspace())
            or "Street corrected " in correction or not gate._iso_date(date)):
        return None
    for filing, earlier in (pair, pair[::-1]):
        if (filing.get("address_role") != "physical" or filing.get("source_class") != "government_filing"
                or earlier.get("address_role") not in (None, "", "physical") or earlier.get("source_class") != "own_site"):
            continue
        current, previous = filing["evidence_id"], earlier["evidence_id"]
        head, _, quote = (filing.get("claim_detail") or "").partition("; quote: ")
        m = re.fullmatch(r"street_address (.+) for CY([0-9]{4}), correcting the ([0-9]+) attribution in (EVD-[0-9]{6})", head)
        if not m or m[1] != street or m[3] == number or m[4] != previous:
            continue
        year, old_number = m[2], m[3]
        citation = re.match(rf"OSHA ITA Form 300A CY{year}; ITA record id [0-9]+; filing year {year}(?=;|$)",
                            filing.get("source_ref") or "")
        if not citation or not (site.get("sources") or "").endswith(citation[0]):
            continue
        prior = site_address(dict(site, street_address=f"{old_number} {road}"))
        name = site["site_name"]
        if (quote == f"{name}, {site_address(site)}" and earlier.get("claim_detail") == f"street_address {prior}"
                and statement == f"{current} places {name} at {street} in CY{year}. "
                                 f"{previous} gave {old_number} without identifying this establishment. "
                                 "Current occupancy remains unverified."):
            return current, previous
    return None


# Ohio EPA moved its document portal in 2026; the document numbers did not change. Evidence rows keep the address they cited.
OLD_PORTAL, PORTAL = "https://edocpub.epa.ohio.gov/publicportal/", "https://h14221.hylandcloudgov.com/publicportal/"

# Only reviewed Ohio EPA captures. Each site binds one owner, document, permit,
# issue date, premises page and support tier. Witnesses pin the value and PDF pages.
AIR_FILINGS = {
    "SITE-002114": ("ORG-002157", "4359369", "P0139216", "2026-11-18", 5, "A", {
        "EVD-483094": ("composites_pultrusion", "5"), "EVD-483095": ("composites_pultrusion", "4"),
        "EVD-483333": ("composites_pultrusion", "5"), "EVD-483334": ("composites_pultrusion", "4"),
        "EVD-483403": ("composites_frp", "5 and 23")}),
    "SITE-002855": ("ORG-002080", "2242238", "P0133817", "2023-03-13", 7, "B", {
        "EVD-483096": ("compounding_extrusion", "5"), "EVD-483335": ("compounding_extrusion", "5")}),
    "SITE-002124": ("ORG-002167", "3267030", "P0135276", "2024-10-25", 5, "B", {
        "EVD-483097": ("foam_production_unspecified", "4"), "EVD-483098": ("foam_production_unspecified", "5"),
        "EVD-483336": ("foam_production_unspecified", "4"), "EVD-483337": ("foam_production_unspecified", "5")}),
    "SITE-002130": ("ORG-001183", "4023003", "P0138283", "2026-02-26", 5, "B", {
        "EVD-483099": ("coating_applying", "26")}),
    "SITE-001937": ("ORG-001943", "3792297", "P0137909", "2025-08-14", 5, "B", {
        "EVD-483100": ("foam_fabrication", "22"), "EVD-483338": ("foam_fabrication", "22"),
        "EVD-483401": ("foams_polymeric", "5"), "EVD-483402": ("polystyrene_ps_hips", "16")}),
    "SITE-000264": ("ORG-000248", "1315096", "P0127945", "2020-03-06", 7, "A", {
        "EVD-483101": ("compounding_unspecified", "20"), "EVD-483339": ("compounding_unspecified", "20")}),
    "SITE-000601": ("ORG-000562", "4238201", "P0140443", "2026-08-20", 5, "A", {
        "EVD-483397": ("compounding_unspecified", "25")}),
    "SITE-000630": ("ORG-001128", "1583652", "P0130064", "2021-06-10", 7, "C", {
        "EVD-483398": ("polystyrene_ps_hips", "7 and 19")}),
    "SITE-000997": ("ORG-000927", "3056606", "P0135320", "2024-07-15", 5, "C", {
        "EVD-483399": ("coatings", "5 and 15"), "EVD-483400": ("epoxy", "15")}),
    "SITE-001792": ("ORG-001716", "3915322", "P0138488", "2025-11-25", 5, "B", {
        "EVD-483452": ("elastomers_rubber", "16")}),
    "SITE-000981": ("ORG-000911", "4073758", "P0139406", "2026-04-07", 5, "C", {
        "EVD-484642": ("rubber_calendering", "20"), "EVD-484643": ("rubber_extrusion", "20")}),
    "SITE-000857": ("ORG-000793", "1109756", "P0126331", "2019-08-08", 7, "C", {
        "EVD-485801": ("extrusion_unspecified", "17")}),
    "SITE-000921": ("ORG-000853", "2165547", "P0133356", "2023-01-17", 7, "C", {
        "EVD-485802": ("foam_fabrication", "26"), "EVD-485803": ("foam_production_unspecified", "20")}),
    "SITE-001103": ("ORG-001022", "2044016", "P0131364", "2022-09-15", 9, "C", {
        "EVD-485804": ("composites_filament_winding", "29"), "EVD-485805": ("composites_hand_layup", "29")}),
    "SITE-001177": ("ORG-001087", "3830453", "P0138309", "2025-09-18", 5, "C", {
        "EVD-485806": ("coating_applying", "40")}),
    "SITE-001200": ("ORG-001109", "3700706", "P0138169", "2025-07-01", 5, "C", {
        "EVD-485807": ("composites_rtm_infusion", "23")}),
    "SITE-001223": ("ORG-001129", "4188170", "P0140044", "2026-07-13", 6, "C", {
        "EVD-485808": ("coating_applying", "22"), "EVD-485809": ("pulverizing_grinding_resin", "35")}),
    "SITE-001224": ("ORG-001130", "3353775", "P0136078", "2024-12-30", 6, "C", {
        "EVD-485810": ("coating_applying", "31"), "EVD-485811": ("rubber_mixing_compounding", "135")}),
}


AIR_WITNESSES = {eid for *_, witnesses in AIR_FILINGS.values() for eid in witnesses}


def air_filing(site, row):
    """Match a whole recorded citation. Never turn a number found in prose into a URL."""
    entry = AIR_FILINGS.get(site.get("site_id"))
    eid = row.get("evidence_id")
    if not entry:
        return None
    owner, doc, permit, issued, premises, tier, witnesses = entry
    if eid not in witnesses:
        return None
    token, pages = witnesses[eid]
    material = "EVD-483398" <= eid <= "EVD-483452"  # Only the exact witnesses above reach this branch.
    field, kind = ("materials", "material") if material else ("processes", "process")
    claim = "scope" if eid >= "EVD-483398" else "activity"
    if (site.get("org_id") != owner or site.get("state") != "OH" or token not in vals(site.get(field))
            or row.get("record_table") != "sites" or row.get("record_id") != site["site_id"]
            or row.get("claim_type") != claim or row.get("source_class") != "government_filing"
            or row.get("tier_effect") != "supports_" + tier or row.get("address_role")):
        return None
    prefix = f"Ohio EPA Air Services eDocument {doc}, permit {permit}"
    page = "PDF " + ("pp. " if " and " in pages else "p. ") + pages
    locator = f"{kind} {page}, premises PDF p. {premises}"
    observed = issued
    # The November activity citations omitted the issue date. Their December
    # observations put it last and retained a separate observation date.
    if eid <= "EVD-483339":
        ref = f"{prefix}, {locator}"
        if eid >= "EVD-483333":
            ref += f", issued {issued}"
            observed = "2026-12-01"
        wording = "authorized for the site"
    else:
        ref = f"{prefix}, issued {issued}, {locator}"
        wording = "named in site permit"
    detail = row.get("claim_detail") or ""
    header = f"{field} {token} {wording}; {kind} excerpt: "
    if (row.get("source_ref") != ref or row.get("observed_date") != observed
            or not re.fullmatch(re.escape(header) + r'".+"; quote: permittee: .+; address: .+', detail)):
        return None
    if eid == "EVD-483452":
        # Pin the P005 observation without copying its quotation into the UI.
        if (site_address(site) != "381 W WILBETH RD, Akron, OH 44301"
                or hashlib.sha256(detail.encode()).hexdigest() != "61cf52bca0df043d68920f4b9e6c523cf379caf2925feb46468db97ec63a31b1"):
            return None
    link = f'<a href="{PORTAL}ViewDocument.aspx?docid={doc}" rel="noopener nofollow">'
    return f'{link}Ohio EPA permit {permit} · eDocument {doc}</a> · {page} · Premises p. {premises}'


def pilot_label(a, site):
    if site.get("site_id") == "SITE-001792":
        rows = [r for r in evidence_view(a, "sites", site["site_id"]) if r.get("evidence_id") == "EVD-483452"]
        if len(rows) == 1 and air_filing(site, rows[0]):
            return " · Pilot unit only"
    return ""


OFFICE_WITNESS = "EVD-483459"
OFFICE_LIMIT = "August 2022 agreement. Later occupancy unconfirmed."


def office_capture(a, site, rows):
    """Bind the dated office qualification to the reviewed claim and its own capture."""
    if (site.get("site_id") != "SITE-000155" or site.get("org_id") != "ORG-000155"
            or a.orgs.get(site["org_id"], {}).get("legal_name") != "Eaton Corporation"
            or site.get("site_type") != "hq_only" or site.get("street_address") != "1000 Eaton Blvd"
            or site.get("city") != "Beachwood" or site.get("state") != "OH" or site.get("zip") != "44122"):
        return None
    claims = [r for r in rows if r.get("evidence_id") == OFFICE_WITNESS or r.get("claim_type") == "address"]
    captures = a.office_captures
    if len(claims) != 1 or len(captures) != 1:
        return None
    row, capture = claims[0], captures[0]
    # BINDING_PROOF claim hash pins the quote, source, class, tier effect and observation date.
    if (row.get("evidence_id") == OFFICE_WITNESS and row.get("record_id") == site["site_id"]
            and row.get("address_role") == "physical" and row.get("source_ref") in vals(site.get("sources"))
            and gate.claim_sha256(defaultdict(str, row)) == "83cbbb23da3e1506f5b3c55c57637fa91ea74b3f1405a598e5979748e2b1e763"
            and capture.get("captured_at") == "2026-11-22"
            and capture.get("archive_ref") == "https://web.archive.org/web/20261122023333/" + row["source_ref"]):
        return capture["archive_ref"]
    return None


def evidence_table(rows, caption, site=None, atlas=None):
    """Structured observations and public links only. The CSV uses the same cells in display order."""
    office = office_capture(atlas, site, rows) if site and atlas else None
    filings = {}
    if site and site.get("site_id") in AIR_FILINGS:
        ids = Counter(r.get("evidence_id") for r in rows)
        filings = {r["evidence_id"]: link for r in rows
                   if ids[r.get("evidence_id")] == 1 and (link := air_filing(site, r))}

    def links(r):
        ref = r.get("source_ref") or ""
        if office and r.get("evidence_id") == OFFICE_WITNESS:
            return (f'<a href="{esc(office)}" rel="noopener nofollow">Archived Nov 22, 2026</a><br>'
                    f'<a href="{esc(ref)}" rel="noopener nofollow">Original page</a>')
        if r.get("evidence_id") in AIR_WITNESSES or "Ohio EPA Air Services eDocument" in ref:
            return filings.get(r.get("evidence_id")) or "&mdash;"
        return url_links(evidence_urls(ref.replace(OLD_PORTAL, PORTAL))) or "&mdash;"

    address = reviewed_address(site, rows) if site else None
    sizes = [r for r in rows if r.get("claim_type") == "size_band"]
    review = reviewed_bands(site, sizes) if site and sizes else None
    current, previous, prior_date = review or (None, None, None)
    # Only the explicitly paired site histories add a download. Owner tables keep theirs.
    nocsv = site is not None and not previous

    def claim(r):
        kind = r.get("claim_type")
        label = EVIDENCE_CLAIM.get(kind, kind)
        if office and r.get("evidence_id") == OFFICE_WITNESS:
            return "Office address · " + OFFICE_LIMIT
        if r.get("evidence_id") in filings:
            if kind == "activity" or r["claim_detail"].startswith("processes "):
                return "Process in filing"
            return "Material in filing" + (" · Pilot unit only" if r["evidence_id"] == "EVD-483452" else "")
        if kind == "address" and address:
            status = "Current basis" if r["evidence_id"] == address[0] else "Superseded"
            return f'{label} · {status} · {r["evidence_id"]}'
        if kind != "size_band":
            return label
        eid = r.get("evidence_id") or ""
        head = (r.get("claim_detail") or "").partition("quote:")[0]
        status = "Observation"
        if eid == current:
            status = "Current basis"
        elif eid == previous:
            status = "Superseded"
        elif re.search(r"; historical 20(?:20|21) borrower-reported employment figure,", head):
            status = "Historical"
        elif len(sizes) == 1 and not (site and "Current BAND-SOURCE:" in (site.get("notes") or "")):
            return label
        band = observation_band(r)
        if band and re.fullmatch(r"EVD-[0-9]{6}", eid):
            label += f" · {status} · {band} · {eid}"
            if eid == previous and prior_date != r.get("observed_date"):
                label += f" · Source dated {prior_date}"
        return label

    order = list(EVIDENCE_CLAIM)
    rows = sorted(rows, key=lambda r: r.get("observed_date") or "", reverse=True)
    if address:
        rows.sort(key=lambda r: r.get("evidence_id") != address[0])
    if current:
        rows.sort(key=lambda r: r.get("evidence_id") != current)
    rows.sort(key=lambda r: order.index(r["claim_type"]) if r.get("claim_type") in order else len(order))
    body = "".join(
        f'<tr><td>{esc(claim(r))}</td>'
        f'<td>{esc(EVIDENCE_CLASS.get(r.get("source_class"), r.get("source_class")))}</td>'
        f'<td>{esc(evidence_strength(r.get("tier_effect")))}</td><td>{esc(r.get("observed_date"))}</td>'
        f'<td>{links(r)}</td></tr>' for r in rows)
    return table_wrap(
        f'<table{" data-nocsv" if nocsv else ""}><caption>{esc(caption)}</caption><thead><tr><th scope="col">Claim</th>'
        '<th scope="col">Source class</th><th scope="col">Strength</th><th scope="col">Observed</th><th scope="col">Source</th>'
        f'</tr></thead><tbody>{body}</tbody></table>', caption)


def evidence_section(a, table, rec, kind):
    """The record's evidence rows; records with none yet fall back to the source links on the record."""
    shown = evidence_view(a, table, rec["org_id"])
    if not shown:
        return (f'<h2 tabindex="-1" id="evidence">Owner sources</h2><p class="small muted">No claim-level evidence rows are recorded for this {kind}. '
                f'Last verified {esc(rec.get("last_verified")) or "n/a"} · '
                f'tier {esc(rec.get("verification_tier")) or "n/a"}.</p>{source_list(rec.get("sources"))}')
    n_sites = sum(len(evidence_view(a, "sites", x["site_id"])) for x in a.sites_by_org.get(rec["org_id"], []))
    more = f"; {plural(n_sites, 'more row')} listed with its sites above" if n_sites else ""
    return (f'<h2 tabindex="-1" id="evidence">Evidence ({plural(len(shown), "row")} for this {kind}{more})</h2>'
            '<p class="small muted">Each row shows one observation. Follow its source to check the claim. '
            'The repository holds the full wording. Platform categories and rosters are leads, never proof of scope. '
            f'Last verified {esc(rec.get("last_verified")) or "n/a"} · '
            f'tier {esc(rec.get("verification_tier")) or "n/a"}.</p>'
            f'{evidence_table(shown, "Evidence for " + str(rec.get("legal_name") or rec["org_id"]))}')


def member_field(rec):
    if rec.get("pic_member") != "true":
        return ""   # the flag is the public member list only: never say an organization is not on it
    href = safe_href(rec.get("membership_source_url"))
    return f'<a href="{esc(href)}" rel="noopener nofollow">{MEMBER_YES}</a>' if href else esc(MEMBER_YES)


def site_evidence(a, s):
    sid, oid = s["site_id"], s["org_id"]
    shown = evidence_view(a, "sites", sid)
    key = f'evidence-{esc(safe_id(sid))}'
    if shown:
        return (f'<details class="srcs" id="{key}"><summary>Evidence for this site ({plural(len(shown), "row")})</summary>'
                f'{evidence_table(shown, "Evidence for " + str(s.get("site_name") or sid), site=s, atlas=a)}</details>')
    owner = evidence_view(a, "ecosystem" if oid in a.eco else "organizations", oid)
    context = "No site claims recorded."
    if not owner:
        context = "No claim rows recorded for this site or its owner."
    elif all(r.get("claim_type") == "offers_line_from" for r in owner):
        context += " The owner only has product line claims."
    link = "Owner evidence" if owner else "Owner sources"
    return (f'<p class="site-gap">{context} <a href="#evidence">{link}</a> for context only.</p>'
            f'<details class="srcs" id="{key}"><summary>Sources for this site</summary>{source_list(s.get("sources"))}</details>')


# Six dated questions in inclusion_log.csv. The Nov 6 battery and addendum require individual
# application. Never assign a ring from a site type or publish the log's free text.
RING_QUESTIONS = {
    "SITE-019018": ("2026-11-06", "The Chicago Ridge showroom is a sales office. The review chose Ring 3 for qualifying producer sales offices. Local production remains unconfirmed."),
    "SITE-014003": ("2026-11-06", "The Corona warehouse distributes finished products. The review chose Ring 3 for that distribution role. Local production remains unconfirmed."),
    "SITE-016017": ("2026-11-06", "This Auburndale warehouse distributes products. Extrusion at another address does not establish production here."),
    "SITE-016401": ("2026-11-06", "The Neenah service center works on roll covers. Evidence does not settle whether servicing or polymer processing is its main activity."),
    "SITE-016410": ("2026-11-06", "The De Pere site combines plastics fabrication and retail. Which activity predominates remains unclear."),
    "SITE-000545": ("2026-12-11", "The North Canton warehouse and headquarters functions call the production classification into question."),
}


def site_article(s, a, open_=False):
    """One site as a collapsible row: a one-line summary (place, type, ring, status, tier) that opens to the full record."""
    addr = esc(site_address(s))
    if office_capture(a, s, evidence_view(a, "sites", s["site_id"])):
        addr += "<br>" + OFFICE_LIMIT
    county = f"{s['county']} County" if nonempty(s.get("county")) else ""
    naics = ""
    if nonempty(s.get("naics_primary")):
        naics = esc(s["naics_primary"])
        if nonempty(s.get("naics_primary_source_type")):
            naics += f" ({esc(str(s['naics_primary_source_type']).replace('_', ' '))}"
            if nonempty(s.get("naics_confidence")):
                naics += f", confidence {esc(s['naics_confidence'])}"
            naics += ")"
    badge = status = status_badge(s.get("operating_status"))
    if held := a.held_as(s):
        badge = '<span class="badge status-warn">duplicate entry</span>'
        status = (f'Duplicate entry: the same site as <a href="{esc(safe_id(held["org_id"]))}.html#{esc(safe_id(held["site_id"]))}">'
                  f'{esc(held.get("site_name") or held["site_id"])}</a>')
    question = RING_QUESTIONS.get(s["site_id"]) if s.get("ring_primary") == "1" else None
    ring = ring_badge(s["_ring"], s["_ring_inherited"]) if s["_ring"] else ""
    basis = ring
    if question:
        date, reason = question
        ring += ' <span class="question">Questioned</span>'
        basis += f' <span class="question">Questioned on {date}.</span> {esc(reason)}'
    if (s["site_id"] == "SITE-000545" and s.get("naics_primary") == "326199"
            and s.get("naics_primary_source_type") == "researcher_inferred"):
        naics += ' <span class="question">Code questioned on 2026-12-11.</span> Warehouse and headquarters use does not establish this inferred code.'
    fields = dl([
        ("Address", addr), ("County", esc(county)), ("Site type", esc(vocab(s.get("site_type")))),
        ("Ring", basis),
        ("Operating status", status),
        ("Verification tier", tier_badge(s.get("verification_tier"))),
        ("Last verified", esc(s.get("last_verified"))),
        ("NAICS (site)", naics), ("Processes", a.labelled("sites", s["site_id"], "processes", s.get("processes"))),
        ("Materials", ", ".join(esc(vocab_label(v)) + (pilot_label(a, s) if v == "elastomers_rubber" else "")
                                 for v in vals(s.get("materials")))),
        ("Markets served", a.labelled("sites", s["site_id"], "markets_served", s.get("markets_served"))),
        ("Site employee band", esc(location_band(s.get("employee_band_site"), directory_band_date(a, s)))),
    ])
    place = ", ".join(x for x in [s.get("city"), s.get("state")] if nonempty(x))
    meta = " · ".join(x for x in [esc(place), esc(vocab(s.get("site_type")))] if x)
    badges = " ".join(x for x in [ring,
                                  badge, tier_badge(s.get("verification_tier"))] if x)
    return (f'<details class="site" id="{esc(safe_id(s["site_id"]))}"{" open" if open_ else ""}>'
            f'<summary><span class="s-name">{esc(s.get("site_name") or s["site_id"])}</span>'
            f'<span class="s-meta">{meta}</span><span class="s-badges">{badges}</span></summary>'
            f'<div class="s-body"><a class="site-link" href="#{esc(safe_id(s["site_id"]))}">{esc(s["site_id"])}</a>'
            f'{site_evidence(a, s)}{fields}</div></details>')


def program_table(programs, a, with_inst=False, root=""):
    if not programs:
        return ""
    head = ("<th scope=\"col\">Program</th>" + ("<th scope=\"col\">Institution</th>" if with_inst else "") +
            "<th scope=\"col\">Type</th><th scope=\"col\">Level</th><th scope=\"col\">Tier</th>")
    body = ""
    for p in sorted(programs, key=lambda p: (p.get("program_name") or "")):
        name = esc(p.get("program_name"))
        href = safe_href(p.get("url") or p.get("public_door_url"))
        if href:
            name = f'<a href="{esc(href)}" rel="noopener nofollow">{name}</a>'
        body += (f"<tr><td>{name}</td>"
                 + (f"<td>{a.org_link(p.get('institution_org_id'), root)}</td>" if with_inst else "")
                 + f"<td>{esc(vocab(p.get('program_type')))}</td><td>{esc(vocab(p.get('level')))}</td>"
                 f"<td>{tier_badge(p.get('verification_tier'))}</td></tr>")
    return table_wrap(f"<table><thead><tr>{head}</tr></thead><tbody>{body}</tbody></table>", "Programs")


_ISSUE_EMAIL_RE = re.compile(r"\S+@\S+")


def _clean_issue_text(text):
    return re.sub(r"\s+", " ", _ISSUE_EMAIL_RE.sub("", str(text or ""))).strip()[:160]


def issue_url(repo_url, title, body):
    base = (safe_href(repo_url) or DEFAULT_REPO).rstrip("/")
    query = urllib.parse.urlencode({"title": _clean_issue_text(title), "body": body})
    return f"{base}/issues/new?{query}"


def researcher_feedback_url(ctx, inst_id="", inst_name=""):
    inst_label = f"{inst_id} ({_clean_issue_text(inst_name)})" if inst_id else "(institution name)"
    title = f"Researcher correction or removal: {inst_id}" if inst_id else "Researcher profile correction or removal request"
    body = (
        f"Institution: {inst_label}\n"
        "Researcher name (as listed):\n"
        "Request type: [ ] Correction  [ ] Removal\n"
        "Details / public institution profile URL (if updating):\n\n"
        "Note: Do not include personal email addresses, mobile numbers, or home addresses."
    )
    return issue_url(ctx.repo_url, title, body)


def lab_submission_url(ctx):
    body = (
        "Lab or organization name:\n"
        "City, State:\n"
        "Public testing-service URL (on the lab's own domain):\n"
        "Test methods / standards offered (e.g., ASTM D638, ISO 11357):\n"
        "Accreditor & certificate number (if applicable):\n"
        "Access mode: [ ] fee_for_service  [ ] collaboration  [ ] member_access\n\n"
        "Note: Public business information only; no personal contact details."
    )
    return issue_url(ctx.repo_url, "Lab Finder: list a testing lab or update an offer", body)


def record_feedback_block(ctx, rec, kind):
    oid = rec["org_id"]
    name = _clean_issue_text(rec.get("legal_name") or oid)
    body = (
        f"Record ID: {oid}\n"
        f"Record name: {name}\n"
        f"Record type: {kind}\n"
        "What should be updated or corrected (address, website, processes, materials, markets, status):\n\n"
        "Public source URL (company page or government filing):\n\n"
        "Note: Please share public business sources only — never include personal emails, direct-dial phones, or home addresses."
    )
    href = issue_url(ctx.repo_url, f"Correction or update: {oid} ({name})", body)
    return (
        '<p class="small muted feedback-note">See an error or represent this organization? '
        f'<a href="{esc(href)}" rel="noopener noreferrer">Suggest a correction or update</a> '
        '(opens a pre-filled GitHub issue; public sources only).</p>'
    )


def people_block(people, ctx, inst_id="", inst_name=""):
    """Professors / federal-lab research staff: only the public professional facts in people.csv."""
    if not people:
        return ""
    rows = ""
    for p in sorted(people, key=lambda p: (p.get("full_name") or "")):
        name = esc(p.get("full_name"))
        href = safe_href(p.get("public_profile_url"))   # a profile URL embedding an email address (even percent-encoded) is not published
        if href:
            name = f'<a href="{esc(href)}" rel="noopener nofollow">{name}</a>'
        role = published_role(p)
        rows += (f"<tr><td>{name}</td><td>{esc(role)}</td>"
                 f"<td>{esc(vocab(p.get('research_specialties')))}</td></tr>")
    tbl = table_wrap("<table><thead><tr><th scope=\"col\">Name</th><th scope=\"col\">Role (as published)</th>"
                     f"<th scope=\"col\">Research specialties</th></tr></thead><tbody>{rows}</tbody></table>",
                     "Researchers")
    link = f'<a href="{esc(researcher_feedback_url(ctx, inst_id, inst_name))}" rel="noopener noreferrer">open a correction or removal issue</a>'
    return (f"<h2 id=\"researchers\" tabindex=\"-1\">Researchers ({plural(len(people), 'public profile row')})</h2>"
            "<p class=\"small muted\">Name, role, research specialty and the public profile page, each from "
            f"the institution's own public pages. To request a correction or removal, {link}.</p>{tbl}")


def tombstone_banner(rec, successor_id, a, kind):
    status = rec.get("status")
    if status in TOMBSTONE_STATUSES:
        when = f" as of {esc(rec.get('status_date'))}" if nonempty(rec.get("status_date")) else ""
        succ = ""
        if successor_id:
            succ = f' Successor record: {a.org_link(successor_id)}.'
        return (f'<div class="banner tombstone" role="note"><strong>Tombstone record: {esc(status)}{when}.</strong> '
                f'This {kind} is kept for history and is not counted as operating.{succ}</div>')
    if status and status != "active":
        return (f'<div class="banner" role="note"><strong>Status: {esc(str(status).replace("_", " "))}.</strong> '
                'Operating status has not been established by dated evidence.</div>')
    return ""


def org_field_html(a, org, sites, field):
    if not sites:
        return a.labelled("organizations", org["org_id"], field, org.get(field))
    items = []
    for token, sources in org_field_sources(org, sites, field).items():
        origins = []
        for site in sources:
            table, rid = ("organizations", org["org_id"]) if site is None else ("sites", site["site_id"])
            label = a.label_of(table, rid, field, token)
            tag = f" · {esc(label)}" if label else ""
            if site is None:
                origins.append("Company row" + tag)
                continue
            if field == "materials" and token == "elastomers_rubber" and site.get("org_id") == org["org_id"]:
                tag += pilot_label(a, site)
            tier = site.get("verification_tier")
            detail = f" · {TIERS[tier][0].lower()}" if tier in ("C", "U") else ""
            origins.append(f'<a href="#{esc(safe_id(site["site_id"]))}">{esc(site.get("site_name") or site["site_id"])}</a> '
                           f'{tier_badge(tier)}{detail}{tag}')
        items.append(f'<div>{esc(vocab(token))} <span class="muted small">({" / ".join(origins)})</span></div>')
    return "".join(items)


def profile_header(a, rec, kind, location, successor, sites, sections):
    oid = rec["org_id"]
    table = "ecosystem" if oid in a.eco else "organizations"
    owner = "Owner evidence" if evidence_view(a, table, oid) else "Owner sources"
    jumps = [("sites", f"Sites ({fmt_int(len(sites))})", sites), ("evidence", owner, True),
             ("overview", "Overview", True), *sections, ("equipment", "Equipment", a.equipment_by_host.get(oid))]
    links = "".join(f'<a href="#{key}">{label}</a>' for key, label, present in jumps if present)
    where = ("Headquarters" if table == "organizations" else "Location") + " · " + location if location else ""
    tier = rec.get("verification_tier")
    checked = f'Last verified {esc(rec["last_verified"])}' if rec.get("last_verified") else ""
    facts = (status_badge(rec.get("status")), esc(where), tier_badge(tier) + " " + esc(TIERS.get(tier, ("",))[0]), checked)
    summary = "".join(f'<span>{v}</span>' for v in facts if v)
    return (f'<p class="trail"><a href="../search.html">Search</a> › {kind} · {esc(oid)}</p>'
            f'<h1>{esc(rec.get("legal_name") or oid)}</h1><div class="profile-facts">{summary}</div>'
            f'{tombstone_banner(rec, successor, a, "ecosystem record" if table == "ecosystem" else "organization record")}'
            f'<nav class="profile-jumps" aria-label="On this page">{links}</nav>'
            f'<div class="overview-title"><h2 id="overview" tabindex="-1">Overview</h2>'
            f'{explore_links(oid, rec.get("status"), sites)}</div>')


def build_org_page(ctx, o):
    a = ctx.atlas
    oid = o["org_id"]
    successor = o.get("successor_org_id") or a.merged_into.get(oid)
    parent = ""
    if nonempty(o.get("parent_org_id")):
        parent = a.org_link(o["parent_org_id"])
    ult = o.get("ultimate_parent_name")
    ult = esc(ult) if nonempty(ult) and ult != o.get("legal_name") else ""
    kids = a.children.get(oid, [])
    kids_html = ""
    if kids:
        kids_html = "<ul>" + "".join(
            f"<li>{a.org_link(k['org_id'])} {status_badge(k.get('status')) if k.get('status') != 'active' else ''}</li>"
            for k in sorted(kids, key=lambda k: k["legal_name"] or "")) + "</ul>"
    naics = ""
    if nonempty(o.get("naics_primary")):
        naics = esc(o["naics_primary"])
        lab = naics_label(o["naics_primary"], a.ref_titles)
        if lab:
            naics += f" ({esc(lab)})"
        bits = []
        if nonempty(o.get("naics_primary_source_type")):
            bits.append("source type: " + esc(str(o["naics_primary_source_type"]).replace("_", " ")))
        if nonempty(o.get("naics_confidence")):
            bits.append("confidence: " + esc(o["naics_confidence"]))
        if bits:
            naics += f' <span class="muted">({"; ".join(bits)})</span>'
    hq = ", ".join(x for x in [o.get("hq_city"), o.get("hq_state")] if nonempty(x))
    rings = ring_badge(o.get("ring_primary")) if nonempty(o.get("ring_primary")) else ""
    if nonempty(o.get("ring_secondary")):
        rings += f' <span class="muted">secondary:</span> {ring_badge(o["ring_secondary"])}'
    site_rows = sorted(a.sites_by_org.get(oid, []), key=lambda s: (s.get("state") or "", s.get("city") or "", s["site_id"]))
    n_active = sum(1 for s in site_rows if s.get("operating_status") == "active")
    sites_html = ""
    if site_rows:
        sites_html = (f"<h2 id=\"sites\" tabindex=\"-1\">Sites ({plural(len(site_rows), 'site row')}; {fmt_int(n_active)} with operating status active)</h2>"
                      "<p class=\"small muted\">Site rows are physical establishments (plants, headquarters, "
                      "labs, warehouses). Each is owned by the operator."
                      + (" An asterisk (*) next to a ring means the site row records no ring, so the parent organization's ring is shown."
                         if any(s["_ring_inherited"] for s in site_rows) else "") + "</p>"
                      + "".join(site_article(s, a, len(site_rows) <= 3) for s in site_rows))
    fields = dl([
        ("Status date", esc(o.get("status_date"))), ("Ring", rings),
        ("Entity type", esc(vocab(o.get("entity_type")))),
        ("Website", ext_link(o.get("website"))),
        ("Parent organization", parent), ("Ultimate parent (as named)", ult),
        ("Year founded", esc(o.get("year_founded"))), ("Stock ticker", esc(o.get("stock_ticker"))),
        ("Ownership", esc(vocab(o.get("ownership_type")))),
        ("Primary NAICS", naics), ("Processes", org_field_html(a, o, site_rows, "processes")),
        ("Materials", org_field_html(a, o, site_rows, "materials")),
        ("Markets served", org_field_html(a, o, site_rows, "markets_served")),
        ("Certifications", esc(vocab(o.get("certifications")))),
        ("Ohio employee band", esc(o.get("employee_band_ohio"))),
        ("Public member list", member_field(o)),
    ])
    body = f"""
{profile_header(a, o, "Organization", hq, successor, site_rows, [("children", "Subsidiaries", kids)])}
{('<p class="muted">Also known as ' + esc(vocab(o.get("trade_names"))) + '</p>') if nonempty(o.get("trade_names")) else ''}
{lede(o.get("description_1line"))}
{fields}
{('<h2 id="children" tabindex="-1">Subsidiary and child organizations</h2>' + kids_html) if kids_html else ''}
{lab_link(ctx, o["org_id"])}{equipment_block(a.equipment_by_host.get(o["org_id"], []))}
{sites_html}
{evidence_section(a, "organizations", o, "organization")}
{record_feedback_block(ctx, o, "organization")}
"""
    return page(ctx, o.get("legal_name") or oid, body, "../", "",
                f"{o.get('legal_name') or oid}: Polymer Industry Atlas record.", main_class="wrap profile")


def mapped_site(site):
    # Same nonclosed, two-coordinate rule as build_geo_graph.build_data.
    if site.get("operating_status") == "closed":
        return False
    try:
        float(site.get("latitude"))
        float(site.get("longitude"))
    except (ValueError, TypeError):
        return False
    return True


def explore_links(oid, status, sites):
    """'See in graph / on the map' deep links (graph/index.html#ID, graph/map.html#ID); tombstones are not graph nodes."""
    if status in ("merged", "acquired", "closed"):
        return ""
    links = [f'<a class="pill" href="../graph/index.html#{esc(oid)}">Industry graph</a>']
    if any(mapped_site(s) for s in sites):
        links.append(f'<a class="pill" href="../graph/map.html#{esc(oid)}">Map + network</a>')
    return '<p class="explore-links">' + " ".join(links) + "</p>"


def equipment_block(rows):
    """[v1.9] Instruments and pilot lines the host lists on its own pages (SCHEMA 4.19)."""
    if not rows:
        return ""
    body = "".join(
        f'<tr><th scope="row">{esc(r.get("name"))}</th><td>{esc(str(r.get("equipment_class") or "").replace("_", " "))}</td>'
        f'<td>{esc(str(r.get("access_mode") or "").replace("_", " "))}</td>'
        + (f'<td><a href="{esc(safe_href(r.get("source_ref")))}" rel="noopener nofollow">host page</a></td></tr>' if safe_href(r.get("source_ref")) else '<td></td></tr>')
        for r in sorted(rows, key=lambda r: (r.get("equipment_class") or "", (r.get("name") or "").lower())))
    return (f"<h2 id=\"equipment\" tabindex=\"-1\">Equipment and testing ({plural(len(rows), 'equipment row')})</h2>"
            '<p class="small muted">Instruments and pilot lines this organization lists on its own pages. Ask the host about access.</p>'
            + table_wrap('<table><thead><tr><th scope="col">Equipment</th><th scope="col">Class</th><th scope="col">Access</th>'
                         f'<th scope="col">Source</th></tr></thead><tbody>{body}</tbody></table>', "Equipment"))


def build_eco_page(ctx, e):
    a = ctx.atlas
    eid = e["org_id"]
    successor = a.merged_into.get(eid)
    loc = ", ".join(x for x in [e.get("city"), e.get("state")] if nonempty(x))
    county = f"{e['county']} County" if nonempty(e.get("county")) else ""
    parent_inst = a.org_link(e["parent_institution_org_id"]) if nonempty(e.get("parent_institution_org_id")) else ""
    fields = dl([
        ("Ring", ring_badge("5")),
        ("Ecosystem type", esc(vocab(e.get("ecosystem_subtype")))),
        ("Part of", parent_inst),
        ("County", esc(county)), ("Website", ext_link(e.get("website"))),
        ("Polymer program", esc(e.get("polymer_program_name") or "")),
        ("Program page", ext_link(e.get("polymer_program_url"))),
        ("Services offered", esc(vocab(e.get("services_offered")))),
        ("Geography served", esc(vocab(e.get("geography_served")))),
        ("Industry partnership modes", esc(vocab(e.get("industry_partnership_modes")))),
        ("Technology areas", esc(vocab(e.get("technology_areas")))),
        ("Public member list", member_field(e)),
    ])
    progs = a.programs_by_inst.get(eid, [])
    progs_html = (f"<h2 id=\"programs\" tabindex=\"-1\">Programs ({plural(len(progs), 'program row')})</h2>" + program_table(progs, a)) if progs else ""
    site_rows = sorted(a.sites_by_org.get(eid, []), key=lambda s: (s.get("state") or "", s.get("city") or ""))
    sites_html = ""
    if site_rows:
        sites_html = (f"<h2 id=\"sites\" tabindex=\"-1\">Sites ({plural(len(site_rows), 'site row')})</h2>"
                      + "".join(site_article(s, a, len(site_rows) <= 3) for s in site_rows))
    body = f"""
{profile_header(a, e, "Ecosystem organization", loc, successor, site_rows,
                [("programs", "Programs", progs), ("researchers", "Researchers", a.people_by_inst.get(eid))])}
{lede(e.get("description_1line"))}
{fields}
{progs_html}
{people_block(a.people_by_inst.get(eid, []), ctx, eid, e.get("legal_name") or eid)}
{lab_link(ctx, eid)}{equipment_block(a.equipment_by_host.get(eid, []))}
{sites_html}
{evidence_section(a, "ecosystem", e, "ecosystem record")}
{record_feedback_block(ctx, e, "ecosystem")}
"""
    return page(ctx, e.get("legal_name") or eid, body, "../", "",
                f"{e.get('legal_name') or eid}: Polymer Industry Atlas ecosystem record.", main_class="wrap profile")


def process_table(sites, county):
    """Site rows by recorded process (a site row can list several, so rows do not sum to the total)."""
    counts, n_unknown = Counter(), 0
    for s in sites:
        t = known(vals(s.get("processes")))
        counts.update(t)
        n_unknown += not t
    rows = "".join(f'<tr><th scope="row">{esc(vocab(t))}</th><td class="num">{fmt_int(n)}</td></tr>'
                   for t, n in sorted(counts.items(), key=lambda kv: (-kv[1], kv[0])))
    rows += (f'<tr><th scope="row">Unknown (no process recorded on the site row)</th><td class="num" data-sort="{n_unknown}">'
             f'{fmt_int(n_unknown)}</td></tr>'
             f'<tr class="total"><th scope="row">All site rows (each can list several processes)</th>'
             f'<td class="num">{fmt_int(len(sites))}</td></tr>')
    return table_wrap(
        f'<table><caption>{esc(county)} County site rows by process (Ohio; operating status active; tiers A-C)</caption>'
        f'<thead><tr><th scope="col">Process</th><th scope="col" class="num">Site rows</th></tr></thead><tbody>{rows}</tbody></table>',
        f"{county} County site rows by process")


def band_table(sites, a, county):
    """Site rows by employee band: the site's own band, else the parent organization's Ohio band, in separate columns."""
    own, parent, n_unknown = Counter(), Counter(), 0
    for s in sites:
        b = s.get("employee_band_site") or ""
        rec = a.orgs.get(s["org_id"]) or a.eco.get(s["org_id"]) or {}
        pb = rec.get("employee_band_ohio") or ""
        if b not in UNKNOWN_VALUES:
            own[b] += 1
        elif pb not in UNKNOWN_VALUES:
            parent[pb] += 1
        else:
            n_unknown += 1
    rows = "".join(
        f'<tr><th scope="row">{esc(b)}</th><td class="num">{fmt_int(own[b])}</td><td class="num">{fmt_int(parent[b])}</td>'
        f'<td class="num">{fmt_int(own[b] + parent[b])}</td></tr>'
        for b in sorted(set(own) | set(parent), key=lambda b: (band_floor(b) or 0, b)))
    rows += (f'<tr><th scope="row">Unknown (no site band and no parent band)</th><td class="num"></td><td class="num"></td>'
             f'<td class="num" data-sort="{n_unknown}">{fmt_int(n_unknown)}</td></tr>'
             f'<tr class="total"><th scope="row">All site rows</th><td class="num">{fmt_int(sum(own.values()))}</td>'
             f'<td class="num">{fmt_int(sum(parent.values()))}</td><td class="num">{fmt_int(len(sites))}</td></tr>')
    estimates = sum(bool(directory_band_date(a, s)) for s in sites)
    note = (f'<p class="small muted">Site bands include {plural(estimates, "location estimate")} '
            f'from {gate.DIRECTORY_PREFIX.strip()}.</p>') if estimates else ""
    return table_wrap(
        f'<table><caption>{esc(county)} County site rows by employee band (Ohio; operating status active; tiers A-C)</caption>'
        '<thead><tr><th scope="col">Employee band</th><th scope="col" class="num">Site rows with this site band</th>'
        '<th scope="col" class="num">No site band; parent\'s Ohio band</th><th scope="col" class="num">Site rows</th></tr></thead>'
        f'<tbody>{rows}</tbody></table>', f"{county} County site rows by employee band") + note


def build_county_page(ctx, county):
    a = ctx.atlas
    sites = [s for s in a.sites if s.get("state") == "OH" and s.get("county") == county]
    active = [s for s in sites if s.get("operating_status") == "active"]
    not_active = len(sites) - len(active)
    ac = active_ab(sites)   # the tier A-C basis of the headline counts
    org_ids = {s["org_id"] for s in active}
    ring_groups = defaultdict(list)
    for s in active:
        ring_groups[s["_ring"] or "?"].append(s)
    ring_order = [r for r in ["1", "2", "3", "4", "5", "?"] if r != "?" or ring_groups.get("?")]
    ring_tbl = breakdown_table(
        "Ring", ring_groups, ring_order,
        lambda r: (ring_badge(r) + " " + esc(RINGS[r])) if r in RINGS else "Ring not recorded",
        f"{county} County site rows by ring (Ohio; operating status active; all tiers)")
    naics_groups = defaultdict(list)
    for s in active:
        n = (s.get("naics_primary") or "")[:3] or "?"
        naics_groups[n].append(s)
    naics_order = sorted(naics_groups, key=lambda n: (-len(naics_groups[n]), n))

    def naics_lbl(n):
        if n == "?":
            return "Not stated at site level"
        lab = naics_label(n, a.ref_titles)
        return f"{esc(n)} {esc(lab)}".strip()
    naics_tbl = breakdown_table(
        "NAICS (first 3 digits)", naics_groups, naics_order, naics_lbl,
        f"{county} County site rows by site NAICS, first 3 digits (Ohio; operating status active; all tiers)")

    q = ctx.qcew.get(county)
    if q:
        def qv(k, money=False):
            v = q.get(k)
            if not nonempty(v):
                return "withheld"
            return ("$" if money else "") + fmt_int(int(float(v)))
        disc = (f' BLS disclosure code: {esc(q["disclosure_code"])}.' if nonempty(q.get("disclosure_code")) else "")
        qcew_html = f"""<div class="banner note"><strong>BLS QCEW 2023 benchmark, private-sector NAICS 326
(Plastics and Rubber Products Manufacturing), {esc(county)} County, Ohio.</strong> This is a <em>count
benchmark</em>, not matched coverage: it counts establishments and jobs in one NAICS sector, while the Atlas
rows above span Rings 1-5 and many NAICS codes. Do not divide one by the other as a coverage rate.</div>
{table_wrap(f'''<table><caption>QCEW annual averages, 2023, private ownership, NAICS 326, FIPS {esc(q["area_fips"])}</caption>
<thead><tr><th scope="col" class="num">Establishments (annual average)</th><th scope="col" class="num">Employment (annual average)</th>
<th scope="col" class="num">Total annual wages</th><th scope="col" class="num">Average annual pay</th></tr></thead>
<tbody><tr><td class="num">{qv("annual_avg_estabs")}</td><td class="num">{qv("annual_avg_emplvl")}</td>
<td class="num">{qv("total_annual_wages", True)}</td><td class="num">{qv("avg_annual_pay", True)}</td></tr></tbody></table>''', "QCEW benchmark")}
<p class="small muted">Source: BLS Quarterly Census of Employment and Wages,
<a href="https://data.bls.gov/cew/data/api/2023/a/industry/326.csv" rel="noopener">2023 annual, industry 326</a>,
as compiled in docs/denominators/ of the repository.{disc} "withheld" means BLS published the row without
that figure; it is not zero.</p>"""
    else:
        qcew_html = ('<p class="muted">No QCEW 2023 NAICS 326 row is available for this county in the '
                     'bundled benchmark file. A missing row is not a zero.</p>')

    srows = sorted(active, key=lambda s: (s["_ring"] or "9", (s.get("site_name") or "").lower()))
    body_rows = ""
    for s in srows:   # the span makes a long process list one block of text: a flex cell would lay each token out in a row and push the page sideways on a phone
        parent_name = a.name_of(s["org_id"]) or s["org_id"]
        proc = a.labelled("sites", s["site_id"], "processes", s.get("processes"))
        proc = f"<span>{proc}</span>" if proc else ""   # an empty cell stays empty, so a phone hides it (td:empty)
        body_rows += (
            f'<tr><td><a href="../orgs/{esc(safe_id(s["org_id"]))}.html#{esc(safe_id(s["site_id"]))}">{esc(s.get("site_name") or s["site_id"])}</a></td>'
            f'<td>{a.org_link(s["org_id"], "../orgs/") if a.name_of(s["org_id"]) else esc(parent_name)}</td>'
            f'<td>{esc(str(s.get("street_address") or "").strip() or "Street not recorded")}</td>'
            f'<td>{esc(s.get("city"))}</td><td>{esc(s.get("zip"))}</td><td>{ring_badge(s["_ring"], s["_ring_inherited"])}</td>'
            f'<td>{proc}</td><td>{tier_badge(s.get("verification_tier"))}</td></tr>')
    sites_tbl = table_wrap(
        "<table><caption>Site rows (Ohio; this county; operating status active; all tiers)</caption><thead><tr>"
        "<th scope=\"col\">Site</th><th scope=\"col\">Parent organization</th><th scope=\"col\">Street address</th>"
        "<th scope=\"col\">City</th><th scope=\"col\">ZIP</th><th scope=\"col\">Ring</th><th scope=\"col\">Processes</th><th scope=\"col\">Tier</th></tr></thead>"
        f"<tbody>{body_rows}</tbody></table>", f"{county} County sites") if srows else "<p>No active site rows.</p>"

    progs = [p for p in a.programs if p.get("state") == "OH" and p.get("county") == county
             and p.get("status") == "active"]
    eco = sorted((e for e in a.eco.values() if e.get("state") == "OH" and e.get("county") == county),
                 key=lambda e: e["legal_name"] or "")
    eco_rows = "".join(
        f'<tr><td><a href="../orgs/{esc(safe_id(e["org_id"]))}.html">{esc(e["legal_name"])}</a></td>'
        f'<td>{esc(vocab(e.get("ecosystem_subtype")))}</td><td>{esc(e.get("city"))}</td>'
        f'<td>{status_badge(e.get("status"))}</td><td>{tier_badge(e.get("verification_tier"))}</td></tr>'
        for e in eco)
    eco_html = (table_wrap(
        "<table><caption>Ecosystem organization rows located in this county (all statuses, all tiers)</caption><thead><tr>"
        "<th scope=\"col\">Organization</th><th scope=\"col\">Type</th><th scope=\"col\">City</th>"
        "<th scope=\"col\">Status</th><th scope=\"col\">Tier</th></tr></thead>"
        f"<tbody>{eco_rows}</tbody></table>", "Ecosystem organizations") if eco else "<p>None recorded.</p>")
    progs_html = program_table(progs, a, with_inst=True, root="../orgs/") if progs else "<p>None recorded.</p>"

    ac_owners = {s["org_id"] for s in ac}
    candidates = sum(s.get("verification_tier") == "U" for s in active)
    region = f"PIC-18 · {JOBSOHIO_REGION[county]}" if county in PIC12 else "Outside PIC-18"
    body = f"""
<p class="county-path"><a href="index.html">Ohio counties</a> / {esc(region)}</p>
<h1>{esc(county)} County, Ohio</h1>
<div class="county-counts">
<p><strong>{fmt_int(len(active))}</strong> active {"site" if len(active) == 1 else "sites"}<br>All tiers · {plural(len(org_ids), "owner")}</p>
<p><strong>{fmt_int(len(ac))}</strong> active {"site" if len(ac) == 1 else "sites"}<br>Tiers A–C · {plural(len(ac_owners), "owner")}</p>
</div>
<p class="small muted">Active sites include {plural(candidates, "tier U candidate")}.
{plural(len(sites), "site row")} in total, {fmt_int(not_active)} with other statuses.</p>
<nav class="county-jump county-sections" aria-label="County sections">
<a href="#sites">Sites</a><a href="#programs">Programs</a><a href="#ecosystem">Ecosystem</a><a href="#compare">Compare</a>
</nav>
<div class="county-sites">
<h2 id="sites">Active sites</h2>
{sites_tbl}
</div>
<h2 id="programs">Programs in {esc(county)} County <span>{plural(len(progs), "active program")} · All tiers</span></h2>
{progs_html}
<h2 id="ecosystem">Ecosystem organizations in {esc(county)} County <span>{plural(len(eco), "organization")} · All statuses and tiers</span></h2>
{eco_html}
<h2 id="compare">Compare establishments</h2>
<nav class="county-jump" aria-label="County comparisons">
<a href="#rings">Ring</a><a href="#naics">NAICS</a><a href="#processes">Process</a><a href="#bands">Employee band</a><a href="#qcew">BLS benchmark</a>
</nav>
<p class="small muted">{esc(SOURCE_CLASS_NOTE)} Process and employee band figures cover active sites in tiers A–C.
The site list and breakdowns by ring and NAICS also include tier U candidates.
Other statuses, including closed, idled, unknown and pre-revenue, fall outside the active counts.</p>
<h2 id="rings">Establishments by ring</h2>
{ring_tbl}
<p class="small muted">An asterisk (*) marks a ring inherited from the parent organization because the site row records none.
Tier U rows are candidates; they are included here because this page shows all tiers.</p>
<h2 id="naics">Establishments by NAICS (3-digit)</h2>
{naics_tbl}
<p class="small muted">The site's own NAICS code is used. NAICS values are not company facts by default; see each site's provenance on its organization page.</p>
<h2 id="processes">Establishments by process</h2>
{process_table(ac, county) if ac else "<p>No active tier A-C site rows.</p>"}
<p class="small muted">Process is what the site row records. Unknown means none is recorded, not that there is none.</p>
<h2 id="bands">Establishments by employee band</h2>
{band_table(ac, a, county) if ac else "<p>No active tier A-C site rows.</p>"}
<p class="small muted">Bands, not headcounts. Where a site row records no band, the parent organization's Ohio band is counted in its own column.</p>
<h2 id="qcew">Benchmark: BLS QCEW</h2>
{qcew_html}
"""
    return page(ctx, f"{county} County", body, "../", "counties",
                f"{county} County, Ohio: polymer industry establishments by ring and NAICS, programs, ecosystem and QCEW benchmark.",
                main_class="wrap oh-counties", main_attrs=" data-share-tables")


def ohio_counties(a):
    """PIC-18 plus every Ohio county where the Atlas holds a site or ecosystem row: each gets a one-pager."""
    names = set(PIC12)
    names |= {s["county"] for s in a.sites if s.get("state") == "OH" and nonempty(s.get("county"))}
    names |= {e["county"] for e in a.eco.values() if e.get("state") == "OH" and nonempty(e.get("county"))}
    return sorted(names)


def build_counties_index(ctx):
    a = ctx.atlas
    all_sites = defaultdict(list)
    for s in a.sites:
        if s.get("state") == "OH" and nonempty(s.get("county")):
            all_sites[s["county"]].append(s)
    eco_n, prog_n = Counter(), Counter()
    for e in a.eco.values():
        if e.get("state") == "OH" and nonempty(e.get("county")):
            eco_n[e["county"]] += 1
    for p in a.programs:
        if p.get("state") == "OH" and nonempty(p.get("county")) and p.get("status") == "active":
            prog_n[p["county"]] += 1
    names = sorted(set(all_sites) | set(PIC12) | set(eco_n))

    def row(c):
        sites = all_sites.get(c, [])
        n_act = sum(1 for s in sites if s.get("operating_status") == "active")
        n_ac = len(active_ab(sites))
        label = f'<a href="{esc(slug(c))}.html">{esc(c)}</a>'
        q = ctx.qcew.get(c)
        qn = fmt_int(int(float(q["annual_avg_estabs"]))) if q and nonempty(q.get("annual_avg_estabs")) else "n/a"
        return (f'<tr><th scope="row">{label}</th><td>{("PIC-18 · " + JOBSOHIO_REGION[c]) if c in PIC12 else ""}</td>'
                f'<td class="num"><strong>{fmt_int(n_ac)}</strong></td><td class="num">{fmt_int(n_act)}</td><td class="num">{fmt_int(len(sites))}</td>'
                f'<td class="num">{fmt_int(eco_n.get(c, 0))}</td><td class="num">{fmt_int(prog_n.get(c, 0))}</td>'
                f'<td class="num">{qn}</td></tr>')
    pic_rows = "".join(row(c) for c in PIC12)
    tot = lambda f: sum(f(all_sites.get(c, [])) for c in PIC12)   # noqa: E731
    pic_ac = tot(lambda ss: len(active_ab(ss)))
    pic_rows += (f'<tr class="total"><th scope="row">PIC-18 total</th><td></td>'
                 f'<td class="num"><strong>{fmt_int(pic_ac)}</strong></td>'
                 f'<td class="num">{fmt_int(tot(lambda ss: sum(1 for s in ss if s.get("operating_status") == "active")))}</td>'
                 f'<td class="num">{fmt_int(tot(len))}</td><td class="num">{fmt_int(sum(eco_n.get(c, 0) for c in PIC12))}</td>'
                 f'<td class="num">{fmt_int(sum(prog_n.get(c, 0) for c in PIC12))}</td><td></td></tr>')
    other_rows = "".join(row(c) for c in names if c not in PIC12)
    head = ("<thead><tr><th scope=\"col\">County</th><th scope=\"col\">Group</th>"
            "<th scope=\"col\" class=\"num\">Site rows, active, tiers A-C (headline basis)</th>"
            "<th scope=\"col\" class=\"num\">Site rows, active, all tiers</th>"
            "<th scope=\"col\" class=\"num\">Site rows, all statuses</th>"
            "<th scope=\"col\" class=\"num\">Ecosystem organization rows</th>"
            "<th scope=\"col\" class=\"num\">Program rows, active</th>"
            "<th scope=\"col\" class=\"num\">QCEW 2023 private NAICS 326 establishments (benchmark)</th></tr></thead>")
    links = "".join(f'<a href="{esc(slug(c))}.html">{esc(c)}</a>' for c in names)
    body = f"""
<h1>Ohio counties</h1>
<p class="lede">County one-pagers cover the 18 PIC-18 counties and every other Ohio county with at least one site row or ecosystem organization row, of any status or tier.</p>
<details class="dsummary note" id="units"><summary>Units and filters</summary>
<p>The 18 PIC-18 counties are the NEO-SMART region: the 14 counties of JobsOhio's
Team NEO region (Ashland, Cuyahoga, Erie, Geauga, Huron, Lake, Lorain, Medina, Portage, Richland, Stark, Summit,
Tuscarawas, Wayne) and the 4 of its Lake to River region (Ashtabula, Columbiana, Mahoning, Trumbull).</p>
<p>The PIC-18 counties' "tiers A-C" column adds up to <strong>{fmt_int(pic_ac)}</strong> site rows: the PIC-18 headline on the
home page (Ohio county in PIC-18; operating status active; verification tiers A-C). The "all tiers" column also counts tier U
candidates. All counts are Atlas database rows by the unit named in the column heading. The QCEW column is a
count benchmark from BLS, not matched coverage; "n/a" means the bundled benchmark file has no row for that
county, which is not a zero. County is taken from each site's physical address.</p>
</details>
<nav class="county-jump" aria-label="Compare county totals">
<a href="#pic18">Compare PIC-18 counties</a><a href="#other">Compare other Ohio counties</a>
</nav>
<h2>County profiles <span>{len(names)} Ohio counties, A–Z</span></h2>
<div class="county-names">{links}</div>
<details class="dsummary" id="pic18" data-fold open><summary><h2>PIC-18 counties</h2></summary>
{table_wrap(f"<table><caption>PIC-18 counties (NEO-SMART region: JobsOhio Team NEO and Lake to River)</caption>{head}<tbody>{pic_rows}</tbody></table>", "PIC-18 counties")}
</details>
<details class="dsummary" id="other" data-fold open><summary><h2>Other Ohio counties</h2></summary>
{table_wrap(f"<table><caption>Other Ohio counties with at least one Atlas row</caption>{head}<tbody>{other_rows}</tbody></table>", "Other Ohio counties")}
</details>
"""
    return page(ctx, "Ohio counties", body, "../", "counties", main_class="wrap oh-counties", main_attrs=" data-share-tables")


# --------------------------------------------------------------------------
# driver


# --------------------------------------------------------------------------
# Lab Finder (labs.html): where a test can be run, from three kinds of evidence that are never mixed.
# Host offers (lab_test_offerings), dated accredited scope entries (lab_accreditations + accreditation_scope_methods)
# and the existing equipment listings (SCHEMA 4.19). Withdrawn rows are not shown. Contract: four additive tables.

LAB_TABLES = ("test_methods", "lab_test_offerings", "lab_accreditations", "accreditation_scope_methods")


def load_labs(con):
    """The four lab tables as row lists, None when the database predates them. A partial set is an error, never a quiet gap."""
    have = [t for t in LAB_TABLES if table_exists(con, t)]
    if not have:
        return None
    if len(have) < len(LAB_TABLES):
        raise SystemExit("Lab Finder tables incomplete, missing: " + ", ".join(t for t in LAB_TABLES if t not in have))
    return {t: rows_of(con, t) for t in LAB_TABLES}


def lab_entries(a, raw):
    """Offers, scope groups and equipment listings as plain dicts. A link to a record that is not held stops the build."""
    live = lambda r: not nonempty(r.get("withdrawn_date"))
    methods = {r["method_id"]: r for r in raw["test_methods"]}
    sites = {s["site_id"]: s for s in a.sites}
    progs = {p["program_id"]: p for p in a.programs}
    equip = {r["equipment_id"]: r for rows in a.equipment_by_host.values() for r in rows}   # live rows are what the page lists

    def held(table, rid, what):
        if rid not in table:
            raise SystemExit(f"Lab Finder: {what} {rid} is not a held record")
        return table[rid]

    def site_of(sid, host=None):
        if not nonempty(sid):
            return None
        s = held(sites, sid, "site")
        if host and s["org_id"] != host:
            raise SystemExit(f"Lab Finder: site {sid} does not belong to host {host}")
        return s

    def method_fields(m):
        return {"name": m.get("name"), "code": m.get("standard_code") or "",
                "family": m.get("family"), "aliases": vocab(m.get("aliases"))}

    offers = []
    for r in raw["lab_test_offerings"]:
        if not live(r):
            continue
        host = r["host_org_id"]
        owner = held({**a.orgs, **a.eco}, host, "host")
        request = r.get("request_url")  # Databases before v1.24.1 have no request column.
        if why := lab_finder.request_problem(request, owner.get("website")):
            raise SystemExit(f"Lab Finder: {r['offering_id']} request_url {why}")
        m = held(methods, r["method_id"], "method")
        s = site_of(r.get("site_id"), host)
        prog = held(progs, r["program_id"], "program") if nonempty(r.get("program_id")) else None
        if prog and prog.get("institution_org_id") != host:
            raise SystemExit(f"Lab Finder: program {r['program_id']} does not belong to host {host}")
        held_eq = held(a.equipment_all, r["equipment_id"], "equipment") if nonempty(r.get("equipment_id")) else None
        if held_eq:
            for what, mine, theirs in (("host", host, held_eq.get("host_org_id")), ("site", r.get("site_id"), held_eq.get("site_id")),
                                       ("program", r.get("program_id"), held_eq.get("program_id"))):
                if nonempty(theirs) and mine != theirs:   # equipment that names a host, site or program binds the offering to it
                    raise SystemExit(f"Lab Finder: equipment {r['equipment_id']} is bound to a different {what} than offering {r['offering_id']}")
        eq = equip.get(r.get("equipment_id")) if held_eq else None
        offers.append({**method_fields(m), "request_url": request, "id": r["offering_id"], "host": host, "site": s, "program": prog and prog.get("program_name"),
                       "equipment": eq and eq.get("name"), "material": r.get("material"), "restrictions": r.get("restrictions"),
                       "access": r.get("access_mode") or "not_stated", "source": r.get("source_ref"), "date": r.get("observed_date")})
    scope = []
    for acc in raw["lab_accreditations"]:
        if not live(acc):
            continue
        s = site_of(acc["site_id"])
        rows = []
        for r in raw["accreditation_scope_methods"]:
            if r["accreditation_id"] == acc["accreditation_id"]:
                rows.append({**method_fields(held(methods, r["method_id"], "method")), "material": r.get("material"),
                             "id": r["scope_method_id"], "restrictions": r.get("restrictions"),
                             "page": r.get("page"), "source": acc.get("source_ref")})
        if not rows:
            raise SystemExit(f"Lab Finder: certificate {acc['accreditation_id']} has no scope entries")
        scope.append({"acc": acc, "site": s, "host": s["org_id"], "rows": rows})
    equipment = [{"name": r.get("name"), "code": "", "aliases": "", "host": r["host_org_id"], "id": r["equipment_id"],
                  "class": "" if r.get("equipment_class") in SPEC_DROP else r.get("equipment_class"),
                  "program": progs.get(r.get("program_id"), {}).get("program_name"), "access": r.get("access_mode") or "not_stated",
                  "source": r.get("source_ref"), "date": r.get("observed_date")} for r in equip.values()]
    return {"offers": offers, "scope": scope, "equipment": equipment}


def lab_host_counts(entries):
    """{host org_id: entries} across the three kinds, for the profile links."""
    n = Counter()
    for e in entries["offers"] + entries["equipment"] + entries["scope"]:
        n[e["host"]] += len(e["rows"]) if "rows" in e else 1
    return n


def lab_link(ctx, oid):
    """Profile pill to the Lab Finder, only where the host has entries in it."""
    n = ctx.lab_hosts.get(oid, 0) if ctx.lab_hosts else 0
    return (f'<p class="explore-links"><a class="pill" href="../labs.html?host={esc(urllib.parse.quote(oid))}">'
            f'Lab Finder: {plural(n, "entry", "entries")}</a></p>\n') if n else ""   # newline only when present, so other profiles are unchanged


def initials(name):
    """A search alias only (never shown): National Polymer Innovation Center -> NPIC. Three or more words, else none."""
    words = [w for w in re.findall(r"[A-Za-z]+", name or "") if w.lower() not in ("of", "the", "and", "for", "in")]
    return "".join(w[0] for w in words).upper() if len(words) >= 3 else ""


def lab_initials(name, website):
    """Search only when the host's initials also start its website domain."""
    short = initials(re.sub(r"\b(?:Inc|LLC|Corp)\.?$", "", name or "", flags=re.I))
    if short and re.match(r"https?://(?:www\.)?" + short + r"[.-]", website or "", re.I):
        return short
    return ""


def lab_place(site):
    return (f'<a href="orgs/{esc(safe_id(site["org_id"]))}.html#{esc(safe_id(site["site_id"]))}">{esc(site.get("site_name") or site["site_id"])}</a>'
            f' ({esc(site_address(site))})')


def lab_home(a, oid):
    """The provider's own city and state. It is never the instrument's location."""
    rec = a.orgs.get(oid) or a.eco.get(oid) or {}
    return rec.get("hq_city") or rec.get("city") or "", rec.get("hq_state") or rec.get("state") or ""


def lab_label(text):
    return esc(str(text or "").replace("_", " "))


def lab_source(url, date, what):
    href = safe_href(url)
    return ((f'<a href="{esc(href)}" rel="noopener nofollow">{what}</a>' if href else "No public source link")
            + (f", read {esc(date)}" if nonempty(date) else ""))


# Filter only on literal words in the material column, never the test name or exclusions.
LAB_MATERIALS = ("adhesive", "asphalt", "coating", "composite", "elastomer", "fabric", "film",
                 "foam", "glove", "metal", "plastic", "polymer", "rubber", "tape", "thermoplastic")
LAB_COMMERCIAL = {"C1": "Normally commercial", "C2": "Limited commercial access",
                  "C3": "Normally unavailable", "unknown": "Availability unknown"}


def lab_materials(row):
    words = set(re.findall(r"[a-z]+", (row.get("material") or "").lower()))
    return [m for m in LAB_MATERIALS if m in words or m + "s" in words]


def lab_field_testing(row):
    # The scope names a certificate address but does not locate the work.
    return "performs field testing activities for these tests" in (row.get("restrictions") or "").lower()


def lab_item(a, e, kind, acc="", std=""):
    """One result row. data-s is the plain text the page script searches. Never a note or a person.
    A standard is never read from that text: data-m is the held method code and data-c the certificate's own standard, exactly as held."""
    host = e["host"]
    site = e.get("site")
    field = kind == "s" and lab_field_testing(e)
    home = lab_home(a, host)
    state = home[1] if field else (site or {}).get("state") or home[1]   # field work is not at the certificate address
    place = ""
    if field:
        place = " · Field testing · Confirm location with the lab"
    elif site:
        place = " · " + lab_place(site)
    elif kind == "o":
        place = " · service site not pinned"
    elif kind == "e":
        based = ", ".join(x for x in home if nonempty(x))
        place = (f" · provider based in {esc(based)}" if based else "") + " · site not stated"
    code = f'<span class="badge">{esc(e["code"])}</span> ' if e.get("code") else ""
    line = " · ".join(x for x in [
        f'Material: {esc(e["material"])}' if nonempty(e.get("material")) else "",
        f'<strong>Restriction:</strong> {esc(e["restrictions"])}' if nonempty(e.get("restrictions")) else "",
        f'Program: {esc(e["program"])}' if nonempty(e.get("program")) else "",
        f'Equipment: {esc(e["equipment"])}' if nonempty(e.get("equipment")) else "",
        f'Class: {lab_label(e["class"])}' if e.get("class") else "",
        f'Access: {lab_label(e["access"])}' if kind != "s" else "",
        f'Also called: {esc(e["aliases"])}' if e.get("aliases") else ""] if x)
    # Keep exclusions visible, but never index an excluded scope part as a match.
    limits = e.get("restrictions") or ""
    if kind == "s":
        limits = " ".join(s for s in re.split(r"(?<=\.)\s+", limits)
                          if not s.startswith("Excludes ") and not s.endswith(" excluded."))
    text = " ".join(str(x) for x in [e.get("name"), e.get("family"), e.get("aliases"), e.get("material"), limits, e.get("program"),
                                       e.get("equipment"), e.get("class"), a.name_of(host), vocab(a.orgs.get(host, {}).get("trade_names")),
                                       lab_initials(a.name_of(host), a.orgs.get(host, {}).get("website")),
                                       initials(e.get("program")), site.get("city") if site else home[0], acc] if x)
    hn = a.name_of(host)
    data = f'data-k="{kind}" data-h="{esc(host)}" data-hn="{esc(hn)}" data-s="{esc(text)}"'
    if e.get("id"):
        data += f' data-record="{esc(e["id"])}"'
    if materials := lab_materials(e):
        data += f' data-material="{" ".join(materials)}"'
    if kind == "s":
        data += f' data-commercial="{esc(e.get("commercial") or "unknown")}"'
    if kind != "e" and nonempty(e.get("code")):
        data += f' data-m="{esc(e["code"])}"'
    if nonempty(std):
        data += f' data-c="{esc(std)}"'
    if kind != "s":
        data += f' data-a="{esc(e["access"])}"'
    if site:
        data += f' data-site="{esc(site["site_id"])}"'
    if field:
        data += ' data-field="1"'
    if nonempty(state):
        data += f' data-state="{esc(state)}"'
    if kind == "s":
        src = ""
        if nonempty(e.get("page")):
            page_no = str(e["page"]).strip()
            href = safe_href(e.get("source"))
            if href and re.fullmatch(r"\d+", page_no) and re.search(r"\.pdf$", href.split("#")[0].split("?")[0], re.I):
                src = f'<p class="small"><a href="{esc(href.split("#")[0])}#page={page_no}" rel="noopener nofollow">Page {esc(page_no)} of the scope document</a></p>'
            else:
                src = f'<p class="small">Page {esc(page_no)} of the scope document</p>'
    else:
        request = ""
        if kind == "o" and e.get("request_url"):
            data += ' data-quote="1"'
            request = f' · <a href="{esc(e["request_url"])}" rel="noreferrer nofollow">Request a quote</a>'
        src = f'<p class="small">Source: {lab_source(e.get("source"), e.get("date"), "provider page")}{request}</p>'
    return (f'<li class="lab" {data}><p class="lab-t">{esc(e["name"])} {code}</p>'
            f'<p class="lab-m">{a.org_link(host, "orgs/")}{place}</p>' + (f'<p class="small">{line}</p>' if line else "") + src + "</li>")


def lab_section(key, title, intro, body, n):
    return (f'<section class="labsec" data-sec="{key}" aria-labelledby="lab-{key}"><h2 id="lab-{key}" tabindex="-1">{title} '
            f'(<span class="count">{n}</span>)</h2><p class="small muted">{intro}</p>{body}</section>')


def build_labs_page(ctx):
    a, e = ctx.atlas, ctx.labs
    scope_rows = sum(len(g["rows"]) for g in e["scope"])
    offers = "".join(lab_item(a, o, "o") for o in sorted(e["offers"], key=lambda o: ((o["name"] or "").lower(), a.name_of(o["host"]) or "")))
    equip = "".join(lab_item(a, q, "e") for q in sorted(e["equipment"], key=lambda q: ((a.name_of(q["host"]) or "").lower(), (q["name"] or "").lower())))
    groups = ""
    for g in sorted(e["scope"], key=lambda g: (a.name_of(g["host"]) or "", g["acc"]["certificate_number"] or "")):
        acc, site = g["acc"], g["site"]
        head = " · ".join(x for x in [esc(acc.get("accreditor")), f'certificate {esc(acc.get("certificate_number"))}',
                                      esc(acc.get("standard"))] if x)
        commercial = acc.get("commercial_code") or "unknown"
        head += " · " + LAB_COMMERCIAL[commercial]
        directory = ""
        if commercial != "unknown":
            directory = " · " + lab_source(acc["commercial_source"], acc["commercial_observed_date"], "A2LA " + commercial)
        rows = "".join(lab_item(a, {**r, "host": g["host"], "site": site, "commercial": commercial}, "s", acc=f'{acc.get("accreditor")} {acc.get("certificate_number")}', std=acc.get("standard"))
                       for r in sorted(g["rows"], key=lambda r: ((r["code"] or ""), (r["name"] or ""), str(r.get("page") or ""))))
        groups += (f'<details class="lab-acc"><summary><span class="s-name">{esc(a.name_of(g["host"]))}</span>'
                   f'<span class="s-meta">{head} · <span class="gcount" data-n="{len(g["rows"])}">{plural(len(g["rows"]), "entry", "entries")}</span></span></summary><div class="s-body">'
                   f'<p class="small">Scope document dated {esc(acc.get("scope_date"))}, valid through {esc(acc.get("valid_to"))}. Certificate site: '
                   f'{lab_place(site)}. '
                   f'Source: {lab_source(acc.get("source_ref"), acc.get("observed_date"), "scope document")}{directory}.</p>'
                   f'<ul class="lablist">{rows}</ul></div></details>')
    access = sorted({x["access"] for x in e["offers"] + e["equipment"]})
    access_opts = '<option value="">Any access</option><option value="quote">Has quote link</option>'
    access_opts += "".join(f'<option value="{esc(v)}">{lab_label(v)}</option>' for v in access)
    codes = {g["acc"].get("commercial_code") or "unknown" for g in e["scope"]}
    access_opts += '<optgroup label="Dated scopes">' + "".join(
        f'<option value="{v}">{label}</option>' for v, label in LAB_COMMERCIAL.items() if v in codes) + '</optgroup>'
    entries = e["offers"] + [r for g in e["scope"] for r in g["rows"]]
    materials = sorted({m for r in entries for m in lab_materials(r)})
    material_opts = "".join(f'<option value="{m}">{m.title()}</option>' for m in materials)
    states = sorted(set(re.findall(r'data-state="([^"]+)"', offers + equip + groups)))
    state_opts = "".join(f'<option value="{v}">{v}</option>' for v in states)
    pins, origins = {}, {}
    # Keep certificate coordinates for the address join, but omit field-only
    # sites from Near lab. Another offer at the same site can still qualify.
    locations = [(o["site"], True) for o in e["offers"]]
    locations.extend((g["site"], not all(map(lab_field_testing, g["rows"]))) for g in e["scope"])
    for s, located in locations:
        if s and mapped_site(s):
            if located:
                origins[s["site_id"]] = " · ".join(filter(None, [s.get("city"), a.name_of(s["org_id"])]))
            pins[s["site_id"]] = [round(float(s["latitude"]), 5), round(float(s["longitude"]), 5), s.get("site_name") or s["site_id"],
                                  f'orgs/{safe_id(s["org_id"])}.html#{safe_id(s["site_id"])}']
    origin_opts = "".join(f'<option value="{esc(k)}">{esc(v)}</option>' for k, v in sorted(origins.items(), key=lambda x: x[1]))
    pin_json = json.dumps(pins, separators=(",", ":")).replace("<", "\\u003c")
    body = f"""
<h1>Lab Finder</h1>
<p class="lede">Search a test, standard, material, provider or program. Each result shows what its source says and links to it.</p>
<form id="labform" role="search" action="labs.html" method="get">
<div class="labrow"><div class="labq"><label for="labq">Test, standard, material or provider</label>
<input type="search" id="labq" name="q" placeholder="Try D638, DSC or Akron" autocomplete="off"></div>
<div><label for="labkind">Show</label><select id="labkind" name="kind"><option value="">All three kinds</option><option value="o">Testing services</option>
<option value="s">Dated scope entries</option><option value="e">Equipment listings</option></select></div>
<div><label for="labaccess">Access</label><select id="labaccess" name="access">{access_opts}</select></div>
<div><label for="labmaterial">Material</label><select id="labmaterial" name="material"><option value="">Any material</option>{material_opts}</select></div>
<div><label for="labstate">State</label><select id="labstate" name="state"><option value="">Any state</option>{state_opts}</select></div>
<div><label for="labnear">Near lab</label><select id="labnear" name="near"><option value="">Any location</option>{origin_opts}</select></div>
<div><label for="labmiles">Within</label><select id="labmiles" name="miles" disabled><option value="">All mapped sites</option><option value="10">10 miles</option><option value="25">25 miles</option><option value="50">50 miles</option><option value="100">100 miles</option></select></div>
<button type="submit">Search</button></div>
</form>
<p id="labhost" class="small" hidden></p>
<p id="labstatus" class="small" role="status" aria-live="polite">{plural(len(e["offers"]), "testing service")}, {plural(scope_rows, "dated scope entry", "dated scope entries")} and {plural(len(e["equipment"]), "equipment listing")}.</p>
<p id="labvariants" class="small" role="status" hidden></p>
<p id="labnone" class="note" role="status" hidden>No entry matches. A code matches only itself. Search the standard without its year, part or method letter to list the others.</p>
<noscript><p class="note">Search and filters need JavaScript. Every entry is listed below.</p></noscript>
<div class="btn-row"><button type="button" id="labmapbtn" aria-expanded="false" aria-controls="labmap" hidden>Show map</button></div>
<p id="labmapnote" class="small" role="status" hidden></p>
<div id="labmap" role="region" aria-label="Map of the listed sites" hidden></div>
<p id="labtiles" class="small muted" role="status"></p>
{lab_section("o", "Testing services", "Tests a provider says it offers on its own pages. Ask the provider about samples, price and turnaround.", f'<ul class="lablist">{offers}</ul>', len(e["offers"]))}
{lab_section("s", "Dated accredited scope entries", "Entries copied from an accreditor's scope document, as it read on its date. They are not proof of current status or of work outside the listed scope. Check the certificate with the issuer.", groups or '<p class="muted">None held.</p>', scope_rows)}
{lab_section("e", "Other equipment listings", "Instruments hosts list on their own pages. A listing does not confirm any test or standard. The city and state are the provider's, not the instrument's location. Ask before you travel or ship.", f'<ul class="lablist">{equip}</ul>', len(e["equipment"]))}
<script type="application/json" id="labsites">{pin_json}</script>
<p class="small muted">Run a polymer testing lab or see an outdated entry? <a href="{esc(lab_submission_url(ctx))}" rel="noopener noreferrer">List a testing lab or update an offer</a> (opens a pre-filled GitHub issue; public pages only).</p>
<p class="small muted">Pins are approximate reference data from street addresses. Map tiles &copy; <a href="https://www.openstreetmap.org/copyright" rel="noopener noreferrer">OpenStreetMap</a> contributors load only when you open the map.</p>
"""
    return page(ctx, "Lab Finder", body, "", "labs", "Search tests, standards and equipment at labs in the Polymer Industry Atlas.",
                '<meta name="referrer" content="no-referrer">\n<link rel="stylesheet" href="vendor/leaflet/leaflet.css">',
                '<script src="labs.js" defer></script>')


LAB_CSS = """
.labrow{display:flex;flex-wrap:wrap;gap:8px;align-items:end;margin:.5em 0}
.labrow>div{min-width:0;max-width:100%}
.labrow select{max-width:min(100%,18rem)}
.labrow label{display:block;font-weight:700}
.labq{flex:1 1 16rem}
.labq input[type=search]{max-width:none}
.lablist{list-style:none;margin:0;padding:0}
.lab{border:1px solid var(--line);border-radius:8px;background:var(--panel);padding:8px 14px;margin:8px 0}
.lab p{margin:.2em 0}
.lab-t{font-weight:700}
.lab-m{color:var(--muted)}
details.lab-acc{border:1px solid var(--line);border-radius:8px;margin:8px 0;background:var(--panel-2)}
details.lab-acc>summary{display:grid;gap:4px;padding:10px 16px;cursor:pointer}
details.lab-acc .s-name{font-weight:700;color:var(--accent)}
details.lab-acc .s-meta{color:var(--muted);font-size:.92rem}
details.lab-acc .s-body{padding:0 12px 8px}
#labmap{height:55vh;min-height:300px;border:1px solid var(--line);border-radius:8px;margin:8px 0}
.labsec h2{margin-top:1.4em}
"""

LABS_JS = r"""(function () {
  'use strict';
  var form = document.getElementById('labform');
  if (!form) return;
  var qIn = form.elements.q, accSel = form.elements.access, kindSel = form.elements.kind, status = document.getElementById('labstatus');
  var none = document.getElementById('labnone'), vbox = document.getElementById('labvariants'), chip = document.getElementById('labhost');
  var items = [].slice.call(document.querySelectorAll('.lab')), groups = [].slice.call(document.querySelectorAll('.lab-acc'));
  var secs = [].slice.call(document.querySelectorAll('[data-sec]'));
  var params = new URLSearchParams(location.search), host = params.get('host') || '';
  // "D 638", "D-638", "D638" and "ASTMD638" are one code. A standard is read only from an entry's own typed attributes: data-m is its
  // method code and data-c its certificate standard. No name, alias, restriction or certificate number can supply one.
  var PRE = /\b([A-Z]{1,2})[\s-]+(?=\d)/g, TOK = /\b(D\d+)\/\1M\b(?![-:]\d)|\b\d\d\.\d\d-[A-Z]\d+|[A-Z0-9]+(?:\.\d+)?(?:-\d+[A-Z]?)*(?::\d{4})?/g, GLUE = /\b(ASTM|ISO|IEC|DIN|SAE|ANSI|JIS|AATCC|ASME|PSTC|FTM|FMVSS|CMVSS|ECE|NOM|SFI|ABNT|CETP|GMW|UL)(?=[\s-]?[A-Z]{0,2}[\s-]?\d)/g, timer = null, FILLER = Object.create(null);
  var NOJOIN = Object.create(null);   // question words are never method prefixes: Do any labs do 37 testing? keeps 37 apart
  'DO IN AT IS TO OF AN AS BY IF IT NO ON OR SO UP US WE BE UL'.split(' ').forEach(function (w) { NOJOIN[w] = 1; });
  var CODE = /^(?:(D\d+)\/\1M|[A-Z]{0,2}\d+M?(?:-\d+[A-Z]?)*(?::\d{4})?|\d\d\.\d\d-[A-Z]\d+)$/, DOT = /^\d{1,3}\.\d+$/, DOTTED = {FMVSS: 1, SFI: 1}, AUTH = {ASTM: 1, ISO: 1, IEC: 1, DIN: 1, SAE: 1, ANSI: 1, JIS: 1, AATCC: 1, ASME: 1, PSTC: 1, FTM: 1, FMVSS: 1, CMVSS: 1, ECE: 1, NOM: 1, SFI: 1, ABNT: 1, CETP: 1, GMW: 1, UL: 1};
  var QUAL = {TYPE: 1, TYPES: 1, PART: 1, PARTS: 1, SECTION: 1, SECTIONS: 1, CLASS: 1, GRADE: 1, PROCEDURE: 1, NUMBER: 1, NO: 1};
  // Question words and connectors are dropped when a real term remains. Method letters and qualifiers are never filler.
  'WHO WHAT WHERE WHICH DOES CAN GET FIND NEED FOR OF THE AND IN AT TO IS ARE WITH ANY TEST TESTS TESTING TESTED LAB LABS LABORATORY LABORATORIES'.split(' ').forEach(function (w) { FILLER[w] = 1; });
  // NBR alone is nitrile rubber. Before a four-digit number, or after ABNT, it is the Brazilian standard.
  function toks(s) { return String(s).toUpperCase().replace(/\bFORD\s+(?=CETP\b)/g, '').replace(/\bABNT[\s-]+NBR\b|\bNBR(?=[\s-]?\d{4}\b)/g, 'ABNT').replace(GLUE, '$1 ').replace(PRE, function (m, p) { return NOJOIN[p] ? p + ' ' : p; }).replace(/\s*\/\s*/g, '/').match(TOK) || []; }
  // DOT is a dotted method such as FMVSS 575.104. A certificate number has four digits before its point.
  function ident(s) {   // "ISO/IEC 17025:2017" -> authorities ISO and IEC, held code 17025:2017, searchable also as 17025 (search only)
    var a = {}, c = '';
    toks(s || '').forEach(function (t) { if (c) return; if (AUTH[t]) a[t] = 1; else if (CODE.test(t) || DOT.test(t)) c = t; });
    if (!c) return null;
    var k = {}; k[c] = 1; k[c.replace(/:\d{4}$/, '')] = 1;
    if (a.ECE) k['R' + c] = 1;   // ECE Regulation 117 is also written R117
    return {a: a, k: k, f: c};
  }
  items.forEach(function (it) {
    it._t = toks(it.getAttribute('data-s')); it._set = Object.create(null); it._auth = Object.create(null);
    it._t.forEach(function (t) { it._set[t] = 1; });
    it._ids = [ident(it.getAttribute('data-m')), ident(it.getAttribute('data-c'))].filter(Boolean);
    it._ids.forEach(function (id) { Object.keys(id.a).forEach(function (a) { it._auth[a] = 1; }); });
  });
  // An authority waits for the next code, whatever words come between (ISO test method D412 is ISO D412). A code is
  // then matched inside one identity that holds that authority. One left over after the last code binds back to it.
  function parse(ts) {
    var out = [], run = [], last = null, qual = false;
    ts.forEach(function (t) {
      if (AUTH[t]) { run.push(t); return; }
      var m = {t: t, a: [], q: qual, r: run.length > 0};
      if (CODE.test(t) || (DOT.test(t) && run.some(function (a) { return DOTTED[a]; }))) { m.a = run; run = []; last = m; }
      out.push(m); qual = !!QUAL[t];
    });
    if (run.length) { if (last) last.a = last.a.concat(run); else run.forEach(function (a) { out.push({t: a, auth: true}); }); }
    return out;
  }
  // A paired query (D3330/D3330M) finds either printed code. A single code stays exact.
  function holds(it, f, auths) {
    var codes = f.split('/');
    return it._ids.some(function (id) {
      return codes.some(function (code) { return id.k[code] === 1; }) && auths.every(function (a) { return id.a[a] === 1; });
    });
  }
  function hit(it, m) {
    var t = m.t;
    if (m.auth) return it._auth[t] === 1;
    if (!/\d/.test(t)) return t.length < 3 ? it._set[t] === 1 : it._t.some(function (x) { return x.indexOf(t) === 0; });
    if (!CODE.test(t) && !m.a.length) return it._set[t] === 1 || (!m.r && holds(it, t, []));   // a certificate number, an accreditor such as A2LA, or a dotted method such as 575.104
    return holds(it, t, m.a) || (m.q && !m.a.length && /^\d+$/.test(t) && it._set[t] === 1);   // a plain number after Section or Part is a qualifier. A code is never read from text
  }
  var near = form.elements.near, miles = form.elements.miles, material = form.elements.material, state = form.elements.state;
  var extra = [near, miles, material, state].filter(Boolean);
  function addFilters(p) {
    extra.forEach(function (s) { if (s.value) p.set(s.name, s.value); });
  }
  function byScope() { return ['C1','C2','C3','unknown'].includes(accSel.value); }
  function within(site) {
    var a = sites[near.value], b = sites[site];
    if (!a || !b) return false;
    if (!miles.value) return true;
    var r = Math.PI / 180;
    var h = Math.sin((a[0]-b[0])*r/2)**2 + Math.cos(a[0]*r)*Math.cos(b[0]*r)*Math.sin((a[1]-b[1])*r/2)**2;
    return 2 * 3958.8 * Math.asin(Math.sqrt(Math.min(1,h))) <= +miles.value;
  }
  function mappedSite(it) { return it.getAttribute('data-field') === '1' ? null : it.getAttribute('data-site'); }
  function passes(it) {   // the filters other than the search words
    var k = it.getAttribute('data-k');
    if ((host && it.getAttribute('data-h') !== host) || (kindSel.value && k !== kindSel.value)) return false;
    if (near && near.value && !within(mappedSite(it))) return false;
    if (material && material.value && !(it.getAttribute('data-material') || '').split(' ').includes(material.value)) return false;
    if (state && state.value && it.getAttribute('data-state') !== state.value) return false;
    if (byScope()) return k === 's' && it.getAttribute('data-commercial') === accSel.value;
    if (accSel.value === 'quote') return k === 'o' && it.getAttribute('data-quote') === '1';
    return !accSel.value || (k !== 's' && it.getAttribute('data-a') === accSel.value);
  }
  function variants(terms) {   // alternatives only for one code, so a suggestion never relaxes a search for two things
    var m = terms[0], out = [];
    if (terms.length !== 1 || m.auth || !CODE.test(m.t) || !/\d/.test(m.t)) return out;
    if (m.a.some(function (a, i) { return m.a.indexOf(a) !== i; })) return out;   // a repeated authority gets its exact hits and no suggestion
    var pool = items.filter(passes), have = pool.filter(function (it) { return hit(it, m); });
    var base = m.t.split(/[-:]/)[0], fs = Object.create(null);
    pool.forEach(function (it) { it._ids.forEach(function (id) {
      if (id.f !== m.t && id.f.split(/[-:]/)[0] === base && m.a.every(function (a) { return id.a[a] === 1; })) fs[id.f] = 1; }); });
    Object.keys(fs).forEach(function (f) {
      var set = pool.filter(function (it) { return holds(it, f, m.a); });
      if (set.some(function (it) { return have.indexOf(it) < 0; })) out.push([f, set.length, m.a.concat(f).join(' ')]);   // only a form that adds results
    });
    return out.sort(function (x, y) { return x[0] < y[0] ? -1 : 1; }).slice(0, 8);
  }
  function sync() {
    clearTimeout(timer);
    timer = setTimeout(write, 300);   // Safari throws after about 100 replaceState calls in 30 seconds, so fast typing waits
  }
  function flush() { if (timer) write(); }   // before a link, a submit or a page hide, so Back returns to the search the visitor left
  function write() {
    clearTimeout(timer); timer = null;
    var p = new URLSearchParams();
    if (qIn.value.trim()) p.set('q', qIn.value.trim());
    addFilters(p);
    if (accSel.value) p.set('access', accSel.value);
    if (kindSel.value) p.set('kind', kindSel.value);
    if (host) p.set('host', host);
    try { history.replaceState(null, '', location.pathname + (p.toString() ? '?' + p : '') + location.hash); } catch (x) {}
  }
  function apply() {
    var qs = toks(qIn.value), acc = accSel.value, kind = kindSel.value, n = {o: 0, s: 0, e: 0}, hosts = {}, filtering = qs.length > 0 || !!host || !!kind || !!acc || extra.some(function (s) { return s.value; });
    // DO is a durometer type (D2240 Type DO) and a helping verb (Do any labs do DSC testing?). It is filler only while nothing but
    // filler precedes it. METHOD, STANDARD and REGULATION are connectors unless a one-character qualifier follows (Method B, Method 2). Method 37 is a code.
    var lead = true, core = qs.filter(function (t, i) {
      var drop = FILLER[t] || (t === 'DO' && lead), conn = (t === 'METHOD' || t === 'METHODS' || t === 'STANDARD' || t === 'STANDARDS' || t === 'REGULATION' || t === 'REGULATIONS') && !/^(?:[A-Z0-9]|[A-Z]\d)$/.test(qs[i + 1] || '');
      if (!drop && !conn) lead = false;
      return !drop && !conn;
    });
    if (core.length) qs = core;
    var terms = parse(qs);
    items.forEach(function (it) {
      var k = it.getAttribute('data-k');
      var ok = passes(it) && terms.every(function (m) { return hit(it, m); });
      it.hidden = !ok; if (ok) { n[k]++; hosts[it.getAttribute('data-h')] = 1; }
    });
    groups.forEach(function (g) {
      var m = g.querySelectorAll('.lab:not([hidden])').length, c = g.querySelector('.gcount'), t = +c.getAttribute('data-n');
      g.hidden = !m; if (m && filtering) g.open = true;
      c.textContent = m < t ? m + ' of ' + t + ' entries match' : t + (t === 1 ? ' entry' : ' entries');
    });
    secs.forEach(function (s) { var k = n[s.getAttribute('data-sec')]; s.querySelector('.count').textContent = k; s.hidden = filtering && !k; });
    status.textContent = n.o + (n.o === 1 ? ' testing service, ' : ' testing services, ') + n.s + (n.s === 1 ? ' dated scope entry and ' : ' dated scope entries and ') +
      n.e + (n.e === 1 ? ' equipment listing' : ' equipment listings') + ' from ' + Object.keys(hosts).length + (Object.keys(hosts).length === 1 ? ' provider.' : ' providers.') +
      (byScope() ? ' Certificate availability only. Confirm the test with the lab.' : acc ? ' This access filter hides scope entries.' : '') +
      (near && near.value ? ' Mapped sites only. Straight-line distance.' : '') +
      (state && state.value ? ' State is the listed site, or the provider where no site is stated.' +
        (items.some(function (it) { return it.getAttribute('data-k') !== 'e' && it.getAttribute('data-state') === state.value; }) ? '' :
          ' The Atlas holds no testing services or dated scopes for this state yet.') : '');
    none.hidden = n.o + n.s + n.e > 0;
    var v = variants(terms); vbox.hidden = !v.length; vbox.textContent = '';
    if (v.length) {
      vbox.appendChild(document.createTextNode('Under other editions, parts or methods, with your filters kept: '));
      v.forEach(function (tn, i) {
        var t = tn[0], a = document.createElement('a'), u = new URLSearchParams(); u.set('q', tn[2]);   // the link keeps the typed authority and the current filters
        addFilters(u);
        if (accSel.value) u.set('access', accSel.value); if (kindSel.value) u.set('kind', kindSel.value); if (host) u.set('host', host);
        a.href = 'labs.html?' + u; a.textContent = t + ' (' + tn[1] + ')';
        if (i) vbox.appendChild(document.createTextNode(', ')); vbox.appendChild(a);
      });
    }
    chip.hidden = !host; chip.textContent = '';
    if (host) {
      var first = items.filter(function (it) { return it.getAttribute('data-h') === host; })[0];
      chip.appendChild(document.createTextNode('Provider: ' + (first ? first.getAttribute('data-hn') : host) + '. '));
      var clear = document.createElement('a'); clear.href = 'labs.html'; clear.textContent = 'Show all providers'; chip.appendChild(clear);
    }
    draw();
  }
  qIn.value = params.get('q') || '';
  if ([].some.call(accSel.options, function (o) { return o.value === params.get('access'); })) accSel.value = params.get('access');
  if ([].some.call(kindSel.options, function (o) { return o.value === params.get('kind'); })) kindSel.value = params.get('kind');
  function syncRadius() {
    if (!near) return;
    miles.disabled = !near.value;
    if (miles.disabled) miles.value = '';
  }
  extra.forEach(function (s) {
    s.value = params.get(s.name) || '';
    if (!s.value) s.selectedIndex = 0;
    s.addEventListener('change', function () {
      if (s === near && near.value && !miles.value) miles.value = '25';
      syncRadius(); apply(); sync();
    });
  });
  syncRadius();
  kindSel.addEventListener('change', function () {
    if (byScope() && kindSel.value && kindSel.value !== 's') accSel.value = '';
    apply(); sync();
  });
  qIn.addEventListener('input', function () { apply(); sync(); });
  accSel.addEventListener('change', function () {
    if (byScope() && kindSel.value !== 's') kindSel.value = '';
    if (!byScope() && accSel.value && kindSel.value === 's') kindSel.value = '';
    apply(); sync();
  });
  form.addEventListener('submit', function (ev) { ev.preventDefault(); apply(); sync(); flush(); });
  ['pointerdown', 'touchstart', 'click', 'keydown'].forEach(function (name) {
    document.addEventListener(name, function (ev) {
      if (ev.type === 'keydown' && ev.key !== 'Enter') return;
      if (ev.target && ev.target.closest && ev.target.closest('a')) flush();
    }, true);
  });
  addEventListener('pagehide', flush);

  // Map: opens on request. Pins are the exact sites of the results shown. Equipment and unpinned offers have none.
  var sites = {}; try { sites = JSON.parse(document.getElementById('labsites').textContent); } catch (x) {}
  var btn = document.getElementById('labmapbtn'), box = document.getElementById('labmap'), note = document.getElementById('labmapnote');
  var tiles = document.getElementById('labtiles'), map = null, layer = null, shown = false, loading = false;
  btn.hidden = !Object.keys(sites).length;
  function draw() {
    if (!shown || !map) return;
    layer.clearLayers();
    var ids = {}, nopin = 0, pts = [];
    items.forEach(function (it) { if (it.hidden) return; var s = mappedSite(it); if (s && sites[s]) ids[s] = 1; else nopin++; });
    Object.keys(ids).forEach(function (id) {
      var d = sites[id], c = document.createElement('div'), b = document.createElement('strong'), a = document.createElement('a');
      b.textContent = d[2]; a.href = d[3]; a.textContent = 'Open site record';
      c.appendChild(b); c.appendChild(document.createElement('br')); c.appendChild(a);
      L.circleMarker([d[0], d[1]], {radius: 8, weight: 2, color: '#073f49', fillColor: '#15727f', fillOpacity: 0.85}).bindPopup(c).addTo(layer);
      pts.push([d[0], d[1]]);
    });
    note.textContent = pts.length + (pts.length === 1 ? ' site pinned. ' : ' sites pinned. ') + nopin + (nopin === 1 ? ' shown result has no pinned site and is not on the map.' : ' shown results have no pinned site and are not on the map.');
    if (pts.length > 1) map.fitBounds(pts, {padding: [30, 30]}); else if (pts.length === 1) map.setView(pts[0], 12);
  }
  function start() {
    if (map) return;   // one map only, however many times the button was pressed while the library loaded
    map = L.map(box).setView([40.4, -82.8], 7); layer = L.layerGroup().addTo(map);
    // WebKit desktop scrolls the page while it focuses the map, moving the pin between pointerdown and pointerup, so the first click is lost.
    // Focus the map without scrolling on a pin press. Keyboard focus and the links and buttons are untouched.
    box.addEventListener('mousedown', function (ev) {
      if (ev.target.closest('.leaflet-interactive')) { ev.preventDefault(); box.focus({preventScroll: true}); }
    }, true);
    L.tileLayer('https://tile.openstreetmap.org/{z}/{x}/{y}.png', {maxZoom: 18, referrerPolicy: 'strict-origin',   // tile requests name the site's origin only, never the search in the URL
      attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors'})
      .on('tileerror', function () { if (shown) tiles.textContent = 'Base map tiles did not load. Pins and links still work.'; }).addTo(map);
    draw();
  }
  btn.addEventListener('click', function () {
    shown = !shown; box.hidden = note.hidden = !shown; btn.setAttribute('aria-expanded', String(shown)); btn.textContent = shown ? 'Hide map' : 'Show map';
    if (!shown) { tiles.textContent = ''; return; }
    if (map) { map.invalidateSize(); draw(); return; }
    if (typeof L !== 'undefined') return start();
    if (loading) return;   // the first press already asked for the library
    loading = true;
    var s = document.createElement('script'); s.src = 'vendor/leaflet/leaflet.js';
    s.onload = function () { loading = false; start(); if (shown) { map.invalidateSize(); draw(); } };
    s.onerror = function () { loading = false; s.remove(); if (shown) tiles.textContent = 'The map library did not load. Close the map and open it again to try again. The list still works.'; };
    document.head.appendChild(s);
  });
  apply();
})();
"""


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def write_index(path, data):
    payload = json.dumps(data, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
    path.write_bytes(payload)
    return "sha256-" + base64.b64encode(hashlib.sha256(payload).digest()).decode("ascii")


def build_site(db_path, out_dir, qcew_path=None, repo_url=DEFAULT_REPO, git=None, today=None, require_labs=False):
    """Build the whole site. Returns {'pages': n, 'bytes': n, 'counts': {...}}."""
    db_path, out_dir = Path(db_path), Path(out_dir)
    con = sqlite3.connect(f"file:{db_path}?mode=ro", uri=True)
    try:
        atlas = Atlas(con)
    finally:
        con.close()
    today = today or datetime.date.today().isoformat()
    db_date = datetime.datetime.fromtimestamp(db_path.stat().st_mtime).date().isoformat()
    ctx = Ctx(atlas, load_qcew(qcew_path), git or git_info(ROOT), repo_url, today, db_date)
    if require_labs and not (atlas.labs and atlas.labs["offers"] and atlas.labs["scope"]):
        raise SystemExit("Lab Finder: the database has no lab tables, no host offers or no scope entries")

    out_dir.mkdir(parents=True, exist_ok=True)
    for sub in ("orgs", "counties", "directory"):          # only generated subdirs are cleared
        if (out_dir / sub).exists():
            shutil.rmtree(out_dir / sub)

    write(out_dir / "style.css", CSS.strip() + "\n" + LAB_CSS.strip() + "\n")
    write(out_dir / "map.js", MAP_JS)
    write(out_dir / "search.js", SEARCH_JS)
    write(out_dir / "directory.js", DIRECTORY_JS.replace("__PAGE__", str(DIRECTORY_PAGE)))
    write(out_dir / "sortable.js", SORTABLE_JS)
    write(out_dir / "shell.js", SHELL_JS)
    write(out_dir / "explorer.js", EXPLORER_JS)
    if ctx.labs:
        write(out_dir / "labs.js", LABS_JS)
        write(out_dir / "labs.html", build_labs_page(ctx))
    shutil.copyfile(Path(__file__).resolve().parent / "assets" / "brand" / "pic-mark-color.svg", out_dir / "favicon.svg")
    og = Path(__file__).resolve().parent / "assets" / "og-image.jpg"
    if og.exists():
        shutil.copyfile(og, out_dir / "og-image.jpg")
    write(out_dir / "404.html", build_recovery_page(ctx))
    write(out_dir / ".nojekyll", "")
    write(out_dir / "index.html", build_index(ctx))
    write(out_dir / "skyline.html", build_skyline_page(ctx))
    write(out_dir / "skyline.json", json.dumps(ctx.skyline, separators=(",", ":")))
    write(out_dir / "skyline.js", skyline.SKYLINE_JS)
    assets = Path(__file__).resolve().parent / "assets"
    (out_dir / "fonts").mkdir(exist_ok=True)
    (out_dir / "vendor").mkdir(exist_ok=True)
    for f in FONT_FILES:
        shutil.copyfile(assets / "fonts" / f"{f}.woff2", out_dir / "fonts" / f"{f}.woff2")
    shutil.copyfile(assets / "fonts" / "lato-OFL.txt", out_dir / "fonts" / "lato-OFL.txt")
    (out_dir / "brand").mkdir(exist_ok=True)
    for f in ("pic-mark-white.svg", "pic-mark-color.svg", "pic-logo-white-no-tagline.svg"):
        shutil.copyfile(assets / "brand" / f, out_dir / "brand" / f)
    shutil.copyfile(assets / "three" / "three.min.js", out_dir / "vendor" / "three.min.js")
    for lib in VENDOR_LIBS:                  # the explorers' libraries and Leaflet, each with its LICENSE and SHA256SUMS
        shutil.copytree(assets / "vendor" / lib, out_dir / "vendor" / lib, dirs_exist_ok=True)
    shutil.copyfile(assets / "three" / "LICENSE", out_dir / "vendor" / "three-LICENSE.txt")

    sj = sites_json(ctx)
    assert sj["cols"][6] == "st"
    write(out_dir / "sites.json", json.dumps(sj, separators=(",", ":"), ensure_ascii=False))
    write(out_dir / "map.html", build_map_page(ctx, sj["rows"]))
    oj = orgs_json(ctx)
    integrity = write_index(out_dir / "orgs.json", oj)
    write(out_dir / "search.html", build_search_page(ctx, oj, integrity))
    xj = experts_json(ctx)
    integrity = write_index(out_dir / "experts.json", xj)
    write(out_dir / "experts.js", EXPERTS_JS)
    write(out_dir / "experts.html", build_experts_page(ctx, xj, integrity))

    directory = directory_rows(atlas)
    integrity = write_index(out_dir / "directory.json", directory_json(directory))
    write(out_dir / "directory.html", build_directory_page(ctx, directory, integrity))
    for name in ("directory.csv", "prospects.csv"):   # prospects.csv is a copy, so links shared before the rename still work
        with open(out_dir / name, "w", newline="", encoding="utf-8-sig") as f:   # BOM: Excel reads it as UTF-8
            f.write(directory_csv(directory, SITE_URL))
    write(out_dir / "prospects.html", build_prospects_stub(ctx))
    write(out_dir / "prospects.js", PROSPECTS_REDIRECT_JS)
    for name, html_ in directory_static_pages(ctx, directory).items():
        write(out_dir / "directory" / name, html_)
    write(out_dir / "counties" / "index.html", build_counties_index(ctx))
    county_names = ohio_counties(atlas)
    for c in county_names:
        write(out_dir / "counties" / f"{slug(c)}.html", build_county_page(ctx, c))
    for o in atlas.orgs.values():
        write(out_dir / "orgs" / f"{safe_id(o['org_id'])}.html", build_org_page(ctx, o))
    for e in atlas.eco.values():
        if e["org_id"] in atlas.orgs:      # id clash would silently overwrite a page
            raise SystemExit(f"record id {e['org_id']} exists in both organizations and ecosystem")
        write(out_dir / "orgs" / f"{safe_id(e['org_id'])}.html", build_eco_page(ctx, e))

    files = [p for p in out_dir.rglob("*") if p.is_file()]
    html_files = [p for p in files if p.suffix == ".html"]
    return {"pages": len(html_files), "files": len(files), "bytes": sum(p.stat().st_size for p in files),
            "org_pages": len(atlas.orgs), "eco_pages": len(atlas.eco),
            "county_pages": len(county_names), "map_sites": len(sj["rows"]), "labs": ctx.labs and {k: len(v) for k, v in ctx.labs.items()}}


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--db", default=str(DEFAULT_DB), help="SQLite database (default build/polymer-atlas.db)")
    ap.add_argument("--out", default=str(DEFAULT_OUT), help="output directory (default build/site)")
    ap.add_argument("--qcew", default=str(DEFAULT_QCEW), help="QCEW county benchmark CSV")
    ap.add_argument("--repo-url", default=DEFAULT_REPO)
    ap.add_argument("--rebuild-db", action="store_true", help="run scripts/build_sqlite.py first")
    ap.add_argument("--require-labs", action="store_true", help="fail unless the Lab Finder has host offers and scope entries")
    args = ap.parse_args(argv)
    db = Path(args.db)
    if args.rebuild_db or (not db.exists() and db.resolve() == DEFAULT_DB.resolve()):
        print("Building database with scripts/build_sqlite.py ...")
        subprocess.run([sys.executable, str(ROOT / "scripts" / "build_sqlite.py")], check=True, cwd=ROOT,
                       stdout=subprocess.DEVNULL)
    if not db.exists():
        raise SystemExit(f"database not found: {db}")
    res = build_site(db, args.out, args.qcew, args.repo_url, require_labs=args.require_labs)
    print(f"Built {args.out}: {res['pages']} HTML pages "
          f"({res['org_pages']} organization, {res['eco_pages']} ecosystem, {res['county_pages']} county + index, "
          f"index/map/search), {res['files']} files, {res['bytes'] / 1e6:.1f} MB; "
          f"{res['map_sites']} site rows on the map; "
          + (f"Lab Finder {res['labs']}" if res["labs"] else "Lab Finder skipped (no lab tables in the database)"))


if __name__ == "__main__":
    main()
