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


class Atlas:
    """In-memory view of the tables the site needs."""

    def __init__(self, con):
        self.orgs = {r["org_id"]: r for r in rows_of(con, "organizations")}
        self.eco = {r["org_id"]: r for r in rows_of(con, "ecosystem")}
        self.sites = rows_of(con, "sites")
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
        for r in rows_of(con, "equipment"):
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
        self.ref_titles = {r["code_value"]: r["code_title"] for r in rows_of(con, "ref_codes")
                           if r.get("code_system") == "NAICS" and r.get("code_value")}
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
            "dirty": bool(run("status", "--porcelain", "--", "data"))}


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
    if active in ("directory", "search", "counties"):
        head_extra += '<meta name="referrer" content="no-referrer">'
    desc = esc(description or "Public, source-backed database of the US polymer, plastics and rubber industry.")
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<meta name="color-scheme" content="light dark">
<meta name="description" content="{desc}">
<title>{esc(title) + " | Polymer Industry Atlas" if title != "Home" else "Polymer Industry Atlas"}</title>
<link rel="icon" href="{root}favicon.svg" type="image/svg+xml">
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
<div class="footer-brand"><img src="{root}brand/pic-logo-white-no-tagline.svg" alt="Polymer Industry Cluster" width="105" height="56">
<span>The Atlas is a public data project of the Polymer Industry Cluster,<br>powered by the Greater Akron Chamber.</span></div>
<p>Polymer Industry Atlas, built for the Polymer Industry Cluster (PIC), Greater Akron Chamber.
Data license: <a href="https://creativecommons.org/licenses/by-nc/4.0/" rel="noopener">CC BY-NC 4.0</a>.
Source and data: <a href="{esc(ctx.repo_url)}" rel="noopener">{esc(ctx.repo_url)}</a>.</p>
<p class="downloads"><strong>Take the data with you:</strong>
<a href="{root}directory.csv">Northeast Ohio polymer companies (CSV, all rows)</a> ·
<a href="{esc(ctx.repo_url)}/releases/latest" rel="noopener">Latest data release (GitHub)</a></p>
<p class="flinks"><a href="{EVIDENCE_ROOM_URL}" rel="noopener">Evidence Room</a> · <a href="{PIC_OPEN_URL}" rel="noopener">PIC Open</a></p>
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
  btn.addEventListener('click', function () { set(btn.getAttribute('aria-expanded') !== 'true'); });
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
  views.addEventListener('click', closeOnLink);
  window.matchMedia('(max-width: 60rem)').addEventListener('change', function () { set(false); });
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

EXPERTS_JS = r"""(function () {
  'use strict';
  // Two views. "Browse": institutions grouped by state with researcher/program counts (the default with no
  // search). "Results": compact one-line rows grouped by institution, shown once a search, filter or
  // institution is chosen. URL keeps ?q=, ?state=, ?inst= so every view is linkable.
  var $ = function (id) { return document.getElementById(id); };
  var D = null, PAGE = 60, limit = PAGE;
  var params = new URLSearchParams(location.search);
  var inst = params.get('inst') || '';
  $('q').value = params.get('q') || '';
  function pick(id, fallback) { var v = params.get(id), ok = v && Array.prototype.some.call($(id).options, function (o) { return o.value === v; }); $(id).value = ok ? v : fallback; }
  pick('kind', ''); pick('show', 'both'); pick('sort', 'inst');   // the link holds every selection, so Copy link reopens this view
  if (params.get('view') === 'results' || params.get('view') === 'browse') $('tabs').setAttribute('data-forced', params.get('view'));
  function esc(s) { return String(s == null ? '' : s).replace(/[&<>"']/g, function (c) { return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]; }); }
  function chip(t) { return '<button type="button" class="xchip" data-q="' + esc(t) + '">' + esc(t) + '</button>'; }
  function instName(id) { return (D.insts[id] || [id])[0]; }
  function place(id) { var i = D.insts[id] || []; return [i[1], i[2]].filter(Boolean).join(', '); }
  fetch('experts.json').then(function (r) { return r.json(); }).then(function (d) {
    D = d;
    var states = {}; Object.keys(D.insts).forEach(function (k) { if (D.insts[k][2]) states[D.insts[k][2]] = 1; });
    Object.keys(states).sort().forEach(function (s) { var o = document.createElement('option'); o.value = s; o.textContent = s; $('state').appendChild(o); });
    $('state').value = params.get('state') || '';
    var freq = {}, generic = { polymers: 1, polymer: 1, plastics: 1 };
    D.people.forEach(function (p) { p[2].forEach(function (s) { if (!generic[s.toLowerCase()]) freq[s] = (freq[s] || 0) + 1; }); });
    $('chips').innerHTML = '<span class="muted small">Common specialties:</span> ' + Object.keys(freq).sort(function (a, b) { return freq[b] - freq[a]; }).slice(0, 14).map(chip).join('');
    D.peopleHay = D.people.map(function (p) { var i = D.insts[p[3]] || []; return [p[0], p[1], p[2].join(' '), i[0], i[1], i[2]].join(' | ').toLowerCase(); });
    D.progHay = D.programs.map(function (g) { var i = D.insts[g[1]] || []; return [g[0], g[2], g[3], g[4], g[5].join(' '), i[0], i[1], i[2]].join(' | ').toLowerCase(); });
    run();
  }).catch(function (e) { $('count').textContent = 'Could not load the finder data (' + e.message + ').'; });

  function matches(hay, words) { for (var k = 0; k < words.length; k++) if (hay.indexOf(words[k]) === -1) return false; return true; }
  function setView(v) {
    $('browse').hidden = v !== 'browse'; $('ppl').hidden = $('prg').hidden = v === 'browse';
    Array.prototype.forEach.call($('tabs').querySelectorAll('button'), function (b) { b.setAttribute('aria-pressed', String(b.getAttribute('data-view') === v)); });
  }
  function group(rows, instIdx, render, az) {
    var by = {}, order = [];
    rows.forEach(function (r) { var k = r[instIdx]; if (!by[k]) { by[k] = []; order.push(k); } by[k].push(r); });
    order.sort(function (a, b) { return az ? instName(a).localeCompare(instName(b)) : (by[b].length - by[a].length || instName(a).localeCompare(instName(b))); });
    return order.map(function (k) {
      return '<div class="xgroup"><h3><a href="orgs/' + encodeURIComponent(k) + '.html">' + esc(instName(k)) + '</a> <span class="muted">' + esc(place(k)) + ' · ' + by[k].length + '</span></h3><ul class="xrows">' + by[k].map(render).join('') + '</ul></div>';
    }).join('');
  }
  function specs(list) { return list.length ? '<span class="xs">' + list.slice(0, 4).map(chip).join('') + (list.length > 4 ? '<span class="muted small">+' + (list.length - 4) + '</span>' : '') + '</span>' : ''; }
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
  $('xcopy').addEventListener('click', function () {
    var say = function (t) { $('xmsg').textContent = t; setTimeout(function () { $('xmsg').textContent = ''; }, 2500); };
    if (navigator.clipboard) navigator.clipboard.writeText(location.href).then(function () { say('Link copied'); }, function () { say('Copy failed: copy the address bar'); });
    else say('Copy the address bar');
  });
  // "Why this matched": which fields hold at least one search word (OIEx-style), shown only during a search.
  function why(fields) {
    if (!WORDS.length) return '';
    var hit = fields.filter(function (f) { var v = String(f[1] || '').toLowerCase(); return WORDS.some(function (w) { return v.indexOf(w) !== -1; }); }).map(function (f) { return f[0]; });
    return hit.length ? '<span class="xwhy">Matched in ' + hit.join(', ') + '</span>' : '';
  }
  function instLine(id) { return FLAT ? '<span class="xr">' + esc(instName(id)) + (place(id) ? ', ' + esc(place(id)) : '') + '</span>' : ''; }
  function personRow(p) {
    var name = p[4] ? '<a href="' + esc(p[4]) + '" rel="noopener nofollow">' + esc(p[0]) + '</a>' : esc(p[0]);
    var i = D.insts[p[3]] || [];
    var open = p[5] && p[5].length ? '<span class="xopen">Open to: ' + esc(p[5].join(', ')) + '</span>' : '';
    return '<li><span class="xn">' + name + instLine(p[3]) + '</span><span class="xr">' + esc(p[1]) + open + '</span><span class="xsw">' + specs(p[2]) +
      why([['name', p[0]], ['title', p[1]], ['specialties', p[2].join(' ')], ['institution', i[0]], ['location', [i[1], i[2]].join(' ')]]) + '</span></li>';
  }
  function programRow(g) {
    var name = g[6] ? '<a href="' + esc(g[6]) + '" rel="noopener nofollow">' + esc(g[0]) + '</a>' : esc(g[0]);
    var i = D.insts[g[1]] || [];
    return '<li><span class="xn">' + name + instLine(g[1]) + '</span><span class="xr">' + esc([g[2], g[3], g[4]].filter(Boolean).join(' · ')) + '</span><span class="xsw">' + specs(g[5]) +
      why([['program name', g[0]], ['type and level', [g[2], g[3], g[4]].join(' ')], ['specialties', g[5].join(' ')], ['institution', i[0]], ['location', [i[1], i[2]].join(' ')]]) + '</span></li>';
  }
  function lastName(n) { var w = String(n).replace(/\(.*?\)/g, '').trim().split(/\s+/); return (w[w.length - 1] || '').toLowerCase(); }
  function flat(rows, render, key) {
    return '<div class="xgroup"><ul class="xrows">' + rows.slice().sort(function (a, b) { return key(a).localeCompare(key(b)); }).map(render).join('') + '</ul></div>';
  }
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
  function browse(ppl, prg) {
    // One flat table, one line per institution that has a result under the current search and filters: the same records the
    // results list shows, so the count above and this table can never describe different populations.
    var pc = {}, gc = {};
    ppl.forEach(function (p) { pc[p[3]] = (pc[p[3]] || 0) + 1; });
    prg.forEach(function (g) { gc[g[1]] = (gc[g[1]] || 0) + 1; });
    var ks = Object.keys(D.insts).filter(function (k) { return pc[k] || gc[k]; });
    var tot = function (k) { return (pc[k] || 0) + (gc[k] || 0); };
    ks.sort(function (a, b) {
      var oa = D.insts[a][2] === 'OH' ? 0 : 1, ob = D.insts[b][2] === 'OH' ? 0 : 1;
      return oa - ob || tot(b) - tot(a) || instName(a).localeCompare(instName(b));
    });
    $('insts').innerHTML = ks.length ? '<div class="table-wrap"><table class="xtable" data-nofilter><caption>Institutions with polymer researcher and program records (current search and filters)</caption>' +
      '<thead><tr><th scope="col">Institution</th><th scope="col">State</th><th scope="col">City</th>' +
      '<th scope="col" class="num">Researchers</th><th scope="col" class="num">Programs</th></tr></thead><tbody>' +
      ks.map(function (k) {
        return '<tr><th scope="row"><button type="button" class="xinst" data-inst="' + esc(k) + '">' + esc(instName(k)) + '</button></th>' +
          '<td>' + esc(D.insts[k][2] || '') + '</td><td>' + esc(D.insts[k][1] || '') + '</td><td class="num">' + (pc[k] || '') +
          '</td><td class="num">' + (gc[k] || '') + '</td></tr>';
      }).join('') + '</tbody></table></div>' : '';
    var t = $('insts').querySelector('table');
    if (t && window.atlasTable) window.atlasTable(t);   // sort buttons and the toolbar (count, CSV, copy link) of every other table
    return ks.length;
  }
  function run() {
    if (!D) return;
    var q = $('q').value.trim().toLowerCase(), st = $('state').value, kind = $('kind').value, show = $('show').value;
    var words = q.split(/\s+/).filter(Boolean), filtered = !!(q || inst);
    WORDS = words; FLAT = $('sort').value === 'name';
    facetCounts(words, show);
    var instOk = function (id) { var i = D.insts[id] || ['', '', '', '']; return (!inst || id === inst) && (!st || i[2] === st) && (!kind || i[3] === kind); };
    var ppl = [], prg = [];
    if (show !== 'programs') D.people.forEach(function (p, k) { if (instOk(p[3]) && matches(D.peopleHay[k], words)) ppl.push(p); });
    if (show !== 'people') D.programs.forEach(function (g, k) { if (instOk(g[1]) && matches(D.progHay[k], words)) prg.push(g); });
    var n = function (k, one, many) { return k.toLocaleString() + ' ' + (k === 1 ? one : many); };
    var view = $('tabs').getAttribute('data-forced') || (filtered ? 'results' : 'browse');
    var nInst = browse(ppl, prg);
    $('count').innerHTML = esc((show === 'programs' ? '' : n(ppl.length, 'researcher record', 'researcher records')) +
      (show === 'both' ? ' and ' : '') + (show === 'people' ? '' : n(prg.length, 'program record', 'program records')) +
      (show !== 'both' && ppl.length + prg.length === 1 ? ' matches' : ' match') +
      (view === 'browse' ? ', at ' + nInst.toLocaleString() + ' institutions' : '') + '.') +
      (inst ? ' <span class="xfilter">Institution: <b>' + esc(instName(inst)) + '</b> <button type="button" class="xchip" id="noinst">remove</button></span>' : '');
    if ($('noinst')) $('noinst').onclick = function () { inst = ''; limit = PAGE; run(); };
    setView(view);
    LAST = { ppl: ppl, prg: prg };
    $('xbar').hidden = view !== 'results' || !(ppl.length + prg.length);
    $('empty').hidden = ppl.length + prg.length > 0;
    var pp = ppl.slice(0, limit), gg = prg.slice(0, limit);
    var instaz = $('sort').value === 'instaz';
    var grp = function (rows, idx, render, key) { return FLAT ? flat(rows, render, key) : group(rows, idx, render, instaz); };
    $('people').innerHTML = grp(pp, 3, personRow, function (p) { return lastName(p[0]); }) + (ppl.length > limit ? '<button type="button" class="xmore" data-more="1">Show more researchers (' + (ppl.length - limit).toLocaleString() + ' left)</button>' : '');
    $('programs').innerHTML = grp(gg, 1, programRow, function (g) { return String(g[0]).toLowerCase(); }) + (prg.length > limit ? '<button type="button" class="xmore" data-more="1">Show more programs (' + (prg.length - limit).toLocaleString() + ' left)</button>' : '');
    if (view === 'results') { $('ppl').hidden = show === 'programs' || !ppl.length; $('prg').hidden = show === 'people' || !prg.length; }
    var u = new URLSearchParams(); if (q) u.set('q', $('q').value.trim()); if (st) u.set('state', st); if (inst) u.set('inst', inst);
    if (kind) u.set('kind', kind); if (show !== 'both') u.set('show', show); if ($('sort').value !== 'inst') u.set('sort', $('sort').value);
    if ($('tabs').getAttribute('data-forced')) u.set('view', $('tabs').getAttribute('data-forced'));
    var keep = window.atlasHashFolds().folds.length ? location.hash : '';   // a link into a fold keeps its fragment, so a reload opens the fold again
    try { history.replaceState(null, '', (u.toString() ? '?' + u.toString() : location.pathname) + keep); } catch (e) {}
  }
  var t = null;
  $('q').addEventListener('input', function () { clearTimeout(t); limit = PAGE; $('tabs').removeAttribute('data-forced'); t = setTimeout(run, 120); });
  ['state', 'kind', 'show', 'sort'].forEach(function (id) { $(id).addEventListener('change', function () { limit = PAGE; if (id === 'sort') $('tabs').setAttribute('data-forced', 'results'); run(); }); });
  $('clear').addEventListener('click', function () {
    $('q').value = ''; $('state').value = ''; $('kind').value = ''; $('show').value = 'both'; inst = ''; limit = PAGE; $('tabs').removeAttribute('data-forced'); run(); $('q').focus();
  });
  $('tabs').addEventListener('click', function (e) {
    var b = e.target.closest('button[data-view]'); if (!b) return; $('tabs').setAttribute('data-forced', b.getAttribute('data-view')); run();
    if (b.getAttribute('data-view') === 'browse') $('instfold').open = true;
  });
  document.addEventListener('click', function (e) {
    var b = e.target.closest && e.target.closest('.xchip[data-q]');
    if (b) { $('q').value = b.getAttribute('data-q'); limit = PAGE; $('tabs').removeAttribute('data-forced'); run(); $('q').focus(); window.scrollTo({ top: 0, behavior: 'smooth' }); return; }
    var i = e.target.closest && e.target.closest('.xinst[data-inst]');
    if (i) { inst = i.getAttribute('data-inst'); limit = PAGE; $('tabs').removeAttribute('data-forced'); run(); window.scrollTo({ top: 0, behavior: 'smooth' }); return; }
    var m = e.target.closest && e.target.closest('.xmore');
    if (m) { limit += PAGE * 2; run(); }
  });
})();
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
.footer-brand{display:flex;align-items:center;gap:18px;flex-wrap:wrap;margin-bottom:12px;color:var(--on-deep)}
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
/* Street map */
.street{line-height:1.38}
.street-title{flex-wrap:wrap;gap:0 16px}
.street-title #coords{margin:0 0 0 auto}
.street-title #coords[open]{flex-basis:100%}
.street #index-error:empty,.street #map-error:empty{display:none}
.street-title,.street-query>div,.map-tools,#map-status,.street #selected>div{display:flex;align-items:center;justify-content:space-between}
.street-query>div{gap:10px}
.street-title h1{font-size:1.9rem;color:var(--proc);margin:0}
.street a,.street-query label,.maplist a,#states a{font-weight:700}
.street-title a,.map-tools a,#states a{display:inline-flex;align-items:center;min-height:44px}
#states a{padding:0 12px}
.street button,.street input[type=search]{min-height:44px;border-color:var(--accent)}
.street-query>div{margin-top:5px}
#mq{min-width:0;max-width:none;background:var(--bg)}
.street-query{grid-area:query}
.street #coords summary,#mapfilters summary{margin:0;color:var(--accent)}
#filters{display:grid;grid-template-columns:auto 1fr;grid-template-areas:"query query" "opts tools" "results results"}
#mapfilters{grid-area:opts;min-width:0}
#mapfilters[open]{grid-column:1/-1}
#mapfilters .filters{margin:0 0 8px}
#mapfilters label{display:flex;gap:6px;align-items:center;min-height:38px}
#mapfilters input{width:18px;height:18px;flex:none;accent-color:var(--accent)}
#mapfilters .swatch{flex:none;margin:0}
#mapfilters .scroll{display:grid;grid-template-columns:repeat(3,1fr)}
.map-tools{grid-area:tools;justify-content:flex-end;gap:12px}
#pan{display:none}
#pan[aria-pressed=true],.street #mapreset{background:var(--accent);color:var(--accent-fg)}
.map-stage{grid-area:results;min-width:0}
#map-status{border-top:1px solid var(--line);margin-top:6px;padding:9px 0;flex-wrap:wrap;gap:2px 12px}
#map-status strong{color:var(--proc);font-size:1.1rem}
#map-status span,.street .small,.maplist small{color:var(--muted);font-size:var(--t-sm)}
#map-error:not(:empty),#index-error:not(:empty){margin:5px 0;padding:9px 12px;border-left:4px solid var(--accent);background:var(--panel)}
#map{height:clamp(240px,36svh,420px);border:1px solid var(--line);border-radius:8px;isolation:isolate}
#map .leaflet-control-zoom a{width:42px;height:42px;line-height:42px}
#map:focus-visible{outline:3px solid var(--accent);outline-offset:2px}
#selected{background:var(--panel);padding:12px;border-bottom:3px solid var(--accent)}
.map-stage p,.map-stage h2{margin:10px 0}
.map-stage h2{font-size:1.2rem;padding:0;border:0}
.maplist{list-style:none;padding:0;margin:0;line-height:1.45;overflow-wrap:anywhere}
.maplist li{border-top:1px solid var(--line);padding:10px 0}
.maplist small{display:block}
.maplist button{margin-top:6px}
.maplist a{display:inline-block;min-height:28px}
.maplist .swatch{margin-right:5px}
@media (pointer:coarse){#pan{display:block}}
@media (max-width:719px){
  .street-title #coords{flex-basis:100%}
  .street #coords summary{font-size:.875rem}
  #mapfilters[open]+.map-tools{grid-area:auto;grid-column:1/-1;grid-row:3}
  #mapfilters[open]~.map-stage{grid-row:4}
  .map-tools{gap:8px}
  .map-tools button{padding:6px 8px}
  #mapfilters summary{gap:8px;font-size:1rem}
  #mapfilters label{min-height:44px}
}
@media (min-width:720px){
  .street-title{margin-bottom:8px}
  #filters{grid-template-columns:minmax(0,1fr) auto clamp(240px,26%,320px);grid-template-areas:"query tools opts" "results results opts";grid-template-rows:auto 1fr}
  #mapfilters[open]{grid-column:3;margin-left:18px}
  #mapfilters .filters{grid-template-columns:1fr}
  .street-query{padding-right:12px}
  .map-tools{align-self:end}
  #map{height:clamp(310px,52svh,590px)}
  #maplist li{display:flex;align-items:center;justify-content:space-between;gap:14px}
  #maplist button{flex:none}
}
@media (max-width:359px){
  .street-title h1{font-size:1.55rem}
  .street #coords summary{font-size:.8rem;gap:6px;min-height:36px}
  .street-title a{min-height:36px}
  #map{height:220px}
  #map-status{margin-top:2px;padding:5px 0}
  .street-query label{font-size:.94rem}
}
@media (max-height:500px) and (min-width:720px){
  .street-title h1{font-size:1.45rem}
  #map-status{margin-top:3px;padding:4px 0;font-size:.875rem}
  .street-query label{font-size:.875rem}
  .street-title{margin:0}
  #map{height:245px}
}
.btn-row{display:flex;flex-wrap:wrap;gap:6px;margin:.4em 0}
ul.results{list-style:none;padding:0}
ul.results li{border-top:1px solid var(--line);padding:10px 0}
ul.results .meta{color:var(--muted);font-size:.9rem}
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
.notfound{padding:48px 0 24px}.notfound .big404{font:700 6rem/1 var(--f-display);color:var(--accent);margin:0}
/* ---- programs & researchers finder ---- */
.eyebrow-ink{font:700 .75rem/1 var(--f-display);letter-spacing:.18em;text-transform:uppercase;color:var(--accent);margin:1.4em 0 0}
.xempty{border:1px dashed var(--line);border-radius:8px;padding:18px;margin:0 0 1.5em}
.xempty button{margin-left:.4em}
.xfinder .filters{grid-template-columns:repeat(auto-fill,minmax(180px,240px));gap:10px 20px;margin:.8em 0 .6em}
.xfinder .filters p{margin:0}
.xfinder .filters select{width:100%;margin-top:4px}
.xfinder .xq{margin-bottom:0}
.xfinder .xq input{display:block;margin-top:6px;max-width:42em;min-height:44px;font-size:17px}
.xchips{display:flex;flex-wrap:wrap;gap:6px;align-items:center;margin:.4em 0 1em}
.xchip{min-height:32px;padding:0 11px;border-radius:999px;border:1px solid var(--line);background:var(--panel);color:var(--fg);font:400 .86rem/1 var(--f-body);cursor:pointer}
.xchip:hover{border-color:var(--accent-hover);color:var(--accent-hover)}
.xtabs{display:flex;gap:0;margin:.4em 0 1em;border:1px solid var(--line);border-radius:8px;width:max-content;max-width:100%;overflow:hidden}
.xtabs button{all:unset;cursor:pointer;padding:8px 16px;font:700 .88rem/1.2 var(--f-display);color:var(--muted)}
.xtabs button[aria-pressed=true]{background:var(--accent);color:var(--accent-fg)}
.xtabs button:focus-visible{outline:2px solid var(--accent);outline-offset:-2px}
.xtable tr.xst th{background:var(--panel-2);font-size:.95rem;padding-top:10px}
.xtable tr.xst th .muted{font-weight:400;font-size:.85rem}
.xtable td,.xtable th{padding:5px 12px}
.xinst{all:unset;cursor:pointer;font-weight:700;color:var(--accent)}
.xinst:hover{color:var(--accent-hover);text-decoration:underline}
.xinst:focus-visible{outline:2px solid var(--accent);outline-offset:2px}
@media (max-width:640px){.xtable th:nth-child(3),.xtable td:nth-child(3){display:none}.xtable td,.xtable th{padding:6px 10px}}
.xgroup{margin:0 0 1em;border:1px solid var(--line);border-radius:8px;background:var(--panel)}
.xgroup h3{margin:0;padding:9px 14px;font-size:1rem;background:var(--panel-2);border-radius:8px 8px 0 0}
.xgroup h3 .muted{font-weight:400;font-size:.88rem}
.xrows{list-style:none;margin:0;padding:0}
.xrows li{display:grid;grid-template-columns:minmax(10em,1.1fr) minmax(0,1.6fr) minmax(0,1.6fr);gap:4px 16px;align-items:baseline;padding:7px 14px;border-top:1px solid var(--line)}
.xrows .xn{font-weight:700;display:flex;flex-direction:column}.xrows .xn .xr{font-weight:400}.xrows .xr{color:var(--muted);font-size:.9rem}
.xrows .xsw{display:flex;flex-direction:column;gap:3px}
.xwhy{color:var(--muted);font-size:.78rem;font-style:italic}
.xopen{display:block;margin-top:3px;color:var(--fg);font-size:.82rem;font-weight:700}
.xrows .xs{display:flex;flex-wrap:wrap;gap:4px;align-items:center}
.xrows .xs .xchip{min-height:24px;font-size:.78rem;padding:0 8px;background:var(--panel-2);border-color:transparent}
.xmore{all:unset;cursor:pointer;display:block;margin:.4em 0 1.4em;padding:10px 16px;border:1px solid var(--accent);border-radius:8px;color:var(--accent);font-weight:700;text-align:center}
.xmore:hover{border-color:var(--accent-hover);color:var(--accent-hover)}
.xfilter{display:inline-flex;gap:6px;align-items:center;margin-left:8px;font-weight:400}
@media (max-width:720px){.xrows li{grid-template-columns:1fr}}
#count{font-weight:700;min-height:1.6em}
#chips{min-height:5.6rem}
#browse{min-height:100vh}   /* the institution table arrives after load; keep the footer below the fold meanwhile (layout shift) */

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

/* ---- one table toolbar, above every table: count, filter, Download these rows (CSV), Copy link ---- */
.tbar{display:flex;flex-wrap:wrap;gap:var(--s-2) var(--s-4);align-items:center;margin:var(--s-4) 0 var(--s-2)}
.tbar .tcount{font-weight:700;margin-right:auto}
.tbar .tfilter{margin:0}
.tbar button{min-height:44px}
.tbar .tmsg{color:var(--muted);font-size:var(--t-sm)}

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
  var $ = id => document.getElementById(id);
  var status = $('map-status'), form = $('filters'), list = $('maplist'), selected = $('selected');
  function el(tag, text, attrs) {
    var n = document.createElement(tag);
    if (text) n.textContent = text;
    for (var key in attrs) n.setAttribute(key, attrs[key]);
    return n;
  }
  function count(n, unit) { return n.toLocaleString('en-US') + ' ' + unit + (n === 1 ? '' : 's'); }
  function point(r) { return [r[C.lat], r[C.lon]]; }
  var C = {}, rows, orgs, terms, matches, positions, limit, choice, map, dots, tiles, deadline;
  var pic = $('f-pic18'), counties = pic.dataset.counties.split(','), all = $('f-allstatus'), query = $('mq');
  var checks = Array.from(form.querySelectorAll('input[type=checkbox]'));
  // WebKit limits history writes. Coalesce edits, but flush before following a record.
  var pendingSave;
  function save(focus) {
    clearTimeout(pendingSave); pendingSave = 0;
    try {
      history.replaceState({query: query.value, checked: checks.map(i => i.checked), limit: limit,
        site: choice && choice[C.id], focus: focus}, '');
    } catch (e) {
      if (e.name !== 'SecurityError') throw e;  // Keep controls working if history writes are blocked.
    }
  }
  function edited() {
    clearTimeout(pendingSave);
    pendingSave = setTimeout(save, 250);
  }
  window.addEventListener('pagehide', () => { if (pendingSave) save(); });
  function restore() {
    var saved = history.state;
    if (saved && saved.checked && saved.checked.length === checks.length) {
      query.value = saved.query;
      checks.forEach((i, j) => i.checked = saved.checked[j]);
      apply(saved.limit);
      var row = matches.find(r => r[C.id] === saved.site);
      if (row) select(row, true);
      var link = saved.focus && Array.from(form.querySelectorAll('a')).find(a => a.hash === saved.focus);
      if (link) link.focus();
    } else apply(50);
  }
  function result(r, locate) {
    var li = el('li'), text = el('div'), ring = r[C.ring], org = orgs[r[C.org]];
    var addr = [r[C.street] || 'Street not recorded', r[C.city], [r[C.st], r[C.zip]].filter(Boolean).join(' ')].filter(Boolean).join(', ');
    var link = el('a', r[C.name], {href: 'orgs/' + r[C.org] + '.html#' + r[C.id]});
    link.onclick = () => {
      if (!locate) choice = r;  // The chosen sibling may differ from the first site at the point.
      save(link.hash);
    };
    text.append(link);
    if (org && !r[C.name].toLowerCase().includes(org.toLowerCase())) text.append(el('small', 'Parent organization: ' + org));
    text.append(el('div', 'Address: ' + addr));
    var meta = el('small'), swatch = el('span', '', {class: 'swatch'});
    swatch.style.background = 'var(--r' + (ring || 'x') + ')';
    meta.append(swatch, (ring ? 'Ring ' + ring + (r[C.inh] ? ' (from parent)' : '') : 'Ring not recorded') +
      ' · Tier ' + r[C.tier] + ' · ' + r[C.status].replace(/_/g, ' ') + ' · ' + r[C.id]);
    text.append(meta);
    li.append(text);
    if (locate && map) {
      var button = el('button', 'Show on map', {type: 'button', 'aria-label': 'Show on map: ' + r[C.name]});
      button.onclick = () => select(r);
      li.append(button);
    }
    return li;
  }
  function select(r, restoring) {
    var group = positions.get(String(point(r)));
    choice = r;
    if (map) map.setView(point(r), 15, {animate: false});
    var heading = el('div'), close = el('button', 'Close', {type: 'button'});
    close.onclick = function () {
      choice = null; selected.hidden = true; selected.replaceChildren(); edited();
      $(map ? 'map' : 'maplist-h').focus();
    };
    heading.append(el('strong', count(group.length, 'site') + ' at this reference point'), close);
    var ol = el('ol', '', {class: 'maplist'});
    ol.append(result(r));
    group.forEach(other => { if (other !== r) ol.append(result(other)); });
    selected.replaceChildren(heading, ol);
    selected.hidden = false;
    ol.querySelector('a').focus({preventScroll: true});
    var top = map && selected.offsetHeight + $('map').offsetHeight <= innerHeight ? $('map') : selected;
    top.scrollIntoView({block: 'start'});
    if (!restoring) edited();
  }
  function renderList(start = 0) {
    var ol = start ? list.firstChild : el('ol', '', {class: 'maplist'});
    matches.slice(start, limit).forEach(r => ol.append(result(r, true)));
    if (!start) list.replaceChildren(ol);
    if (limit < matches.length) {
      var more = el('button', 'Show ' + count(Math.min(50, matches.length - limit), 'more site'), {type: 'button'});
      more.onclick = function () {
        var first = limit;
        more.remove(); limit += 50; renderList(first); edited();
        var added = list.querySelectorAll('li')[first];
        added.querySelector('a').focus();
      };
      list.append(more);
    } else if (!matches.length) list.append(el('p', 'No mapped sites match. Check the filters or reset the search.'));
    $('maplist-h').textContent = 'Matching sites · ' + Math.min(limit, matches.length) + ' of ' + matches.length.toLocaleString('en-US');
  }
  function unavailable(message) {
    clearTimeout(deadline);
    var old = map;
    map = null;
    if (old) setTimeout(() => old.remove(), 0);  // Let Leaflet finish the current canvas redraw first.
    $('map-error').textContent = message + ' Select a site from the list below.';
    $('map').hidden = $('pan').hidden = $('fit').hidden = true;
    // A late tile failure must not replace the list or lose the returning reader's focus.
    list.querySelectorAll('li button').forEach(button => {
      if (button === document.activeElement) button.closest('li').querySelector('a').focus();
      button.remove();
    });
  }
  function fit() {
    if (matches.length) {
      map.invalidateSize();
      map.fitBounds(matches.map(point), {padding: [14, 14], maxZoom: 15, animate: false});
    }
  }
  var palette = getComputedStyle(document.documentElement);
  function color(k) {
    return k ? palette.getPropertyValue('--r' + k).trim() : '#fff';
  }
  function watchTiles() {
    // Leaflet keeps neighbours and previous zooms. Only this viewport can lose its background.
    var live = new Map(), size = tiles.getTileSize();
    function check(expired) {
      if (!map || !matches.length) return;
      var bounds = map.getPixelBounds(), ready = 0, failed = 0, pending = 0;
      live.forEach((coords, tile) => {
        var corner = coords.scaleBy(size);
        if (coords.z !== map.getZoom() || !bounds.overlaps(L.bounds(corner, corner.add(size)))) return;
        if (!tile.complete) pending++;
        else if (tile.naturalWidth) ready++;
        else failed++;
      });
      if (pending && !expired) return;
      clearTimeout(deadline);
      if (!ready && (failed || pending)) return unavailable('Street tiles unavailable.');
      var warning = failed || pending ? 'Some street tiles are unavailable. All matching sites remain in the list.' : '';
      if ($('map-error').textContent !== warning) $('map-error').textContent = warning;
    }
    function refresh() {
      clearTimeout(deadline);
      deadline = setTimeout(() => check(true), 10000);
      requestAnimationFrame(() => check(false));
    }
    tiles.on('tileloadstart', e => live.set(e.tile, e.coords))
      .on('tileunload tileabort', e => live.delete(e.tile))
      .on('tileload tileerror', () => requestAnimationFrame(() => check(false)))
      .on('loading', refresh).addTo(map);
    map.on('moveend', refresh);
  }
  function plot() {
    $('map').hidden = $('fit').disabled = $('pan').disabled = !matches.length;
    dots.clearLayers();
    if (!matches.length) { $('map-error').textContent = ''; return; }
    fit();
    positions.forEach(group => {
      var r = group[0], k = group.length > 1 ? null : r[C.ring] || 'x';
      L.circleMarker(point(r), {radius: group.length > 1 ? 8 : 5, weight: group.length > 1 ? 3 : 1,
        color: '#073f49', ring: k, fillColor: color(k), fillOpacity: 0.93})
        .on('click', () => select(r)).addTo(dots);
    });
    if (!tiles) {
      tiles = L.tileLayer('https://tile.openstreetmap.org/{z}/{x}/{y}.png', {
        maxZoom: 18, attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors'
      });
      watchTiles();
    }
  }
  function apply(size) {
    var checked = name => checks.filter(i => i.name === name && i.checked).map(i => i.value);
    var rings = checked('ring'), tiers = checked('tier'), states = checked('state');
    var picOnly = pic.checked, q = query.value.trim().toLowerCase();
    matches = rows.filter((r, i) => rings.includes(r[C.ring] || 'x') && tiers.includes(r[C.tier] || 'x') &&
      states.includes(r[C.st]) && (!picOnly || (r[C.st] === 'OH' && counties.includes(r[C.co]))) &&
      (all.checked || r[C.status] === 'active') && terms[i].includes(q));
    positions = new Map();
    matches.forEach(r => {
      var key = String(point(r));
      if (!positions.has(key)) positions.set(key, []);
      positions.get(key).push(r);
    });
    var scope = [picOnly ? 'PIC-18' : 'Nationwide', all.checked ? 'All statuses' : 'Active'];
    if (states.length !== form.querySelectorAll('[name=state]').length) scope.push(states.join(', ') || 'No states');
    scope.push(tiers.length === form.querySelectorAll('[name=tier]').length ? 'All tiers' : 'Tiers ' + (tiers.join(', ') || 'none'));
    if (rings.length !== form.querySelectorAll('[name=ring]').length) scope.push('Rings ' + (rings.join(', ').replace('x', 'unknown') || 'none'));
    status.replaceChildren(el('strong', count(matches.length, 'site') + ' · ' +
      count(new Set(matches.map(r => r[C.org])).size, 'owner')), el('span', scope.join(' · ')));
    selected.hidden = true; selected.replaceChildren(); choice = null;
    limit = size || 50;
    if (map) {
      try { plot(); } catch (e) { unavailable('Street map unavailable.'); }
    }
    renderList();
    if (!size) edited();
  }
  function init(data) {
    if (!data.rows.length) throw Error();
    data.cols.forEach((key, i) => C[key] = i);
    rows = data.rows; orgs = data.orgs;
    terms = rows.map(r => [r[C.name], orgs[r[C.org]], r[C.street], r[C.city], r[C.zip], r[C.id]].join(' ').toLowerCase());
    form.hidden = false; $('plain-sites').hidden = true;
    try {
      map = L.map('map', {preferCanvas: true, scrollWheelZoom: false, dragging: !matchMedia('(pointer:coarse)').matches,
        zoomAnimation: false, fadeAnimation: false, inertia: false});
      dots = L.layerGroup().addTo(map);
      map.on('resize', () => { if (!choice) fit(); });
    } catch (e) { unavailable('Street map unavailable.'); }
    $('pan').onclick = function () {
      if (map.dragging.enabled()) map.dragging.disable(); else map.dragging.enable();
      this.setAttribute('aria-pressed', String(map.dragging.enabled()));
    };
    $('fit').onclick = fit;
    form.onsubmit = e => e.preventDefault();
    query.oninput = () => apply();
    checks.forEach(i => i.onchange = () => apply());
    $('mapreset').onclick = () => { form.reset(); apply(); query.focus(); };
    for (const [id, state] of [['all', '*'], ['oh', 'OH'], ['none', '']]) {
      $('st-' + id).onclick = () => {
        checks.forEach(i => { if (i.name === 'state') i.checked = state === '*' || i.value === state; });
        apply();
      };
    }
    matchMedia('(prefers-color-scheme: dark)').addEventListener('change', () => {
      if (map) dots.eachLayer(dot => dot.setStyle({fillColor: color(dot.options.ring)}));
    });
    restore();
  }
  // The generated digest covers every byte, including the site IDs used for links.
  var abort = new AbortController();
  var timer = setTimeout(() => abort.abort(), 12000);
  fetch('sites.json', {integrity: status.dataset.integrity, cache: 'no-cache', signal: abort.signal})
    .then(response => { if (!response.ok) throw Error(); return response.json(); })
    .then(init).catch(() => {
      form.hidden = true; $('plain-sites').hidden = false;
      $('index-error').textContent = 'Could not load the interactive site list. Reload to try again.';
    }).finally(() => clearTimeout(timer));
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
  var boxes = {}, data, hits = [], page = 0;
  status.textContent = 'Loading the list...';
  var summary = document.getElementById('counts');
  if (matchMedia('(max-width: 719.98px)').matches) {   // phones: the list first (closed blocks hold no tab stops), the filters and the county counts on tap
    Array.prototype.forEach.call(form.querySelectorAll('details.facet'), function (d) { d.open = false; });
    if (summary) summary.open = false;
    if (summary && location.hash === '#counts') summary.open = true;   // a link straight to the counts opens them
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
    var n = u.get('page');
    page = /^[1-9]\d*$/.test(n) && Number.isSafeInteger(+n) ? +n - 1 : 0;
    run();
  }
  function selection() {
    var params = {q: q.value.trim(), page: page ? String(page + 1) : ''};
    F.forEach(function (f) { params[PARAM[f]] = chosen(f).join(','); });
    return params;
  }
  function el(tag, text, attrs) {
    var n = document.createElement(tag);
    if (text !== undefined && text !== null) n.textContent = text;
    if (attrs) Object.keys(attrs).forEach(function (k) { n.setAttribute(k, attrs[k]); });
    return n;
  }
  function cell(i, label, v, r) {
    var td = el('td', null, {'data-label': label});
    if (i === 0) {   // one line per street address
      r.addr.forEach(function (a, k) { if (k) td.appendChild(el('br')); td.appendChild(document.createTextNode(a)); });
    } else if (i === 8) {
      td.className = 'num';
      td.appendChild(el('a', v, {href: 'orgs/' + r.id + '.html#evidence'}));
    } else if (i === 10 && r.web) {
      td.appendChild(el('a', v, {href: r.web, 'class': 'url', rel: 'noopener nofollow'}));
    } else {
      td.textContent = v;
      if (v === 'unknown') td.className = 'muted';
    }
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
        var h = el('tr', null, {'class': 'total'}), th = el('th', r.co + ' County: ' + perCounty[r.co].toLocaleString() + ' owners',
          {scope: 'colgroup', colspan: String(COLS.length + 1)});
        h.appendChild(th); body.appendChild(h); last = r.co;
      }
      var tr = el('tr'), th2 = el('th', null, {scope: 'row'});
      th2.appendChild(el('a', r.name, {href: 'orgs/' + r.id + '.html'}));
      if (r.member) { th2.appendChild(document.createTextNode(' ')); th2.appendChild(el('span', 'PIC member', {'class': 'badge'})); }
      tr.appendChild(th2);
      values(r).forEach(function (v, i) { tr.appendChild(cell(i, COLS[i], v, r)); });
      body.appendChild(tr);
    });
    var from = hits.length ? page * PAGE + 1 : 0, to = Math.min(hits.length, page * PAGE + PAGE);
    pos.textContent = 'Rows ' + from.toLocaleString() + ' to ' + to.toLocaleString() + ' of ' + hits.length.toLocaleString() + ' (page ' + (page + 1) + ' of ' + pages + ')';
    prev.disabled = page === 0;
    next.disabled = page >= pages - 1;
  }
  function size(o) { return o ? Object.keys(o).length : 0; }
  function run() {
    if (!data) return window.atlasUpdate(selection());
    var sel = {}, term = q.value.trim().toLowerCase(), counts = {};   // counts[f][v] = the organization ids behind a value: companies, not rows
    F.forEach(function (f) { sel[f] = chosen(f); counts[f] = {}; });
    hits = [];
    data.forEach(function (r) {
      var ok = {}, all = true;
      F.forEach(function (f) { ok[f] = pass(r, f, sel[f]); if (!ok[f]) all = false; });
      var okq = !term || (r.name + ' ' + r.addr.join(' ')).toLowerCase().indexOf(term) >= 0;   // name, street, city or ZIP
      if (all && okq) hits.push(r);
      F.forEach(function (f) {   // counts for one filter: rows that pass every OTHER filter
        if (!okq || !F.every(function (g) { return g === f || ok[g]; })) return;
        var t = r.tok[f];
        if (!t.length) t = ['_'];
        t.forEach(function (v) { (counts[f][v] = counts[f][v] || {})[r.id] = 1; });
      });
    });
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
  prev.addEventListener('click', function () { turn(-1); });
  next.addEventListener('click', function () { turn(1); });
  // Input fires for typing and checkbox changes. A second render on blur would detach the clicked link.
  form.addEventListener('input', function () { page = 0; run(); });
  fromUrl();
  window.addEventListener('popstate', fromUrl);
  window.atlasLoadIndex('directory.json', status, body, function (d) {
    data = d.rows;
    data.forEach(function (r) { r.tok.mem = [r.member ? 'yes' : 'no']; });
    run();
    list.hidden = false;
    document.getElementById('dcopy').disabled = false;
  });
})();
"""


SEARCH_JS = r"""(function () {
  'use strict';
  var q = document.getElementById('q'), ringSel = document.getElementById('ring'),
      stSel = document.getElementById('state'), tomb = document.getElementById('tomb'),
      out = document.getElementById('results'), count = document.getElementById('count');
  var recs, C = {};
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
  function restore() {
    var u = new URLSearchParams(location.search);
    q.value = u.get('q') || '';
    select(ringSel, u.get('ring'));
    tomb.checked = u.get('tomb') !== '0';
    select(stSel, u.get('state'));
    run();
  }
  restore();
  window.addEventListener('popstate', restore);
  q.form.addEventListener('input', run);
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
    window.atlasUpdate({q: q.value.trim(), ring: ring, state: st, tomb: inclTomb ? '' : '0'});
    if (!recs) return;
    var hits = [];
    recs.forEach(function (x) {
      var r = x.r;
      if (ring && String(r[C.ring] || '') !== ring) return;
      if (st && r[C.st] !== st) return;
      if (!inclTomb && ['acquired', 'merged', 'closed'].indexOf(r[C.status]) >= 0) return;
      var score = 3;
      if (terms.length) {
        for (var i = 0; i < terms.length; i++) if (x.hay.indexOf(terms[i]) < 0) return;
        if (x.name.indexOf(query) === 0) score = 0;
        else if (x.name.indexOf(query) >= 0) score = 1;
        else if (terms.every(function (t) { return x.name.indexOf(t) >= 0; })) score = 2;
      } else if (!ring && !st) { return; }
      hits.push([score, r[C.status] === 'active' ? 0 : 1, x.name, r]);
    });
    hits.sort(function (a, b) { return a[0] - b[0] || a[1] - b[1] || (a[2] < b[2] ? -1 : a[2] > b[2] ? 1 : 0); });
    out.textContent = '';
    var cap = 200;
    hits.slice(0, cap).forEach(function (h) {
      var r = h[3], li = el('li');
      li.appendChild(el('a', r[C.name], {href: 'orgs/' + r[C.id] + '.html'}));
      var meta = [r[C.kind] === 'e' ? 'Ecosystem organization' : 'Organization',
        [r[C.city], r[C.st]].filter(Boolean).join(', '),
        r[C.ring] ? 'Ring ' + r[C.ring] : '', r[C.tier] ? 'Tier ' + r[C.tier] : '',
        r[C.status] && r[C.status] !== 'active' ? 'status: ' + String(r[C.status]).replace(/_/g, ' ') : ''
      ].filter(Boolean).join(' | ');
      li.appendChild(el('div', meta, {'class': 'meta'}));
      if (r[C.addr]) li.appendChild(el('div', r[C.addr], {'class': 'meta'}));
      out.appendChild(li);
    });
    if (!terms.length && !ring && !st) count.textContent = 'Type a name, trade name or city to search ' + recs.length.toLocaleString() + ' organization rows (organizations and ecosystem organizations, all statuses and tiers).';
    else count.textContent = hits.length.toLocaleString() + ' organization row' + (hits.length === 1 ? ' matches' : 's match') + (hits.length > cap ? ' (showing the first ' + cap + ')' : '') + '.';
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


def directory_rows(a):
    """One dict per owner and PIC-18 county, from that owner's PIC-18 active tier A-C site rows there. An owner is an
    organization record or an ecosystem record (785 and 7 at the time of writing).

    An owner with sites in two counties has two rows, so a county's row count is its owner count.
    Employee band: the band on the row's site rows, else the organization's Ohio band. Process, material and market
    follow the same rule. Each of those fields is (tokens, basis); no tokens means unknown."""
    by_key = defaultdict(list)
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
        rows.append({
            "id": oid, "name": rec.get("legal_name") or oid, "website": safe_href(rec.get("website")) or "",
            "hq_city": rec.get("hq_city") or rec.get("city") or "", "hq_state": rec.get("hq_state") or rec.get("state") or "",
            "county": county, "eco": oid not in a.orgs, "addr": sorted({site_address(s) for s in sites}), "n_sites": len(sites),
            "rings": known(s["_ring"] for s in sites if s["_ring"]), "ring_sites": Counter(s["_ring"] or "_" for s in sites),
            "tiers": sorted({s["verification_tier"] for s in sites}),
            "proc": pick("processes", "processes"), "mat": pick("materials", "materials"),
            "mkt": pick("markets_served", "markets_served"), "band": pick("employee_band_site", "employee_band_ohio"),
            "proc_lbl": picked_labels("processes", pick("processes", "processes")), "mkt_lbl": picked_labels("markets_served", pick("markets_served", "markets_served")),
            "own": known(vals(rec.get("ownership_type"))), "member": rec.get("pic_member") == "true",
            "evidence": org_evidence_count(a, oid), "status": rec.get("status") or "", "org_tier": rec.get("verification_tier") or "",
        })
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
    return (f'<details class="facet"{" open" if open_ else ""}><summary>{esc(heading)}<span class="sel"></span></summary>'
            f'<div class="opts">{items}</div></details>')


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
            "id": r["id"], "name": r["name"], "co": r["county"], "addr": r["addr"], "member": r["member"],
            "web": r["website"], "ev": r["evidence"],
            "org": ", ".join(x for x in [str(r["status"]).replace("_", " ") if r["status"] else "status unknown",
                                         f"tier {r['org_tier']}" if r["org_tier"] else ""] if x),
            "tok": {k: row_tokens(r, k) for k, _ in DIRECTORY_FACETS if k != "mem"},   # the member filter is derived in directory.js from "member"
            "show": {"ring": ", ".join(r["rings"]) or "unknown", "tier": ", ".join(r["tiers"]),
                     "proc": cell_text(*r["proc"], labels=r["proc_lbl"]), "mat": cell_text(*r["mat"]), "mkt": cell_text(*r["mkt"], labels=r["mkt_lbl"]),
                     "band": cell_text(*r["band"], always_basis=True), "own": cell_text(r["own"], "")}})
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
                "processes_value_basis", "markets_value_basis"])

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
            "; ".join(r["addr"]), basis_cell(r["proc_lbl"]), basis_cell(r["mkt_lbl"])]])
    return out.getvalue()


DIRECTORY_HEAD = ["Organization", "Street address", "Ring", "Site tier", "Process", "Material", "Market", "Employees",
                  "Ownership", "Evidence rows", "Organization record (status, tier)", "Website"]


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
            f'<th scope="col" class="num">Site rows</th></tr></thead><tbody>{body}{total}</tbody></table>')


def build_directory_page(ctx, rows, integrity):
    n_orgs = len({r["id"] for r in rows})
    n_eco = len({r["id"] for r in rows if r["eco"]})
    n_sites = sum(r["n_sites"] for r in rows)
    counties = sorted({r["county"] for r in rows})
    by_county = [(c, f"directory.html?county={c}#find", sum(1 for r in rows if r["county"] == c),
                  sum(r["n_sites"] for r in rows if r["county"] == c)) for c in counties]
    ring_keys = sorted({k for r in rows for k in r["ring_sites"]}, key=lambda k: (k == "_", k))
    by_ring = [(f"Ring {k}: {RINGS.get(k, '')}" if k != "_" else "Ring not recorded", None,
                len({r["id"] for r in rows if r["ring_sites"].get(k)}), sum(r["ring_sites"].get(k, 0) for r in rows))
               for k in ring_keys]
    cap = "owners with an active tier A-C site row, by"
    summary = (table_wrap(summary_table(by_county, rows, f"PIC-18 {cap} county"), "Counts by county")
               + table_wrap(summary_table(by_ring, rows, f"PIC-18 {cap} ring"), "Counts by ring"))
    facets = "".join(facet_html(rows, k, h, k in ("co", "ring", "tier", "band")) for k, h in DIRECTORY_FACETS)
    num = ' class="num"'
    head = "".join(f'<th scope="col"{num if h == "Evidence rows" else ""}>{esc(h)}</th>' for h in DIRECTORY_HEAD)
    county_links = " · ".join(f'<a href="directory/{slug(c)}.html">{esc(c)} ({fmt_int(sum(1 for r in rows if r["county"] == c))})</a>'
                              for c in counties)
    body = f"""
<h1>Northeast Ohio polymer companies</h1>
<p class="lede">The Atlas holds {fmt_int(n_orgs)} owners with at least one active, tier A-C site row in the 18 PIC counties.</p>
<details class="dsummary note" id="units"><summary>Units and filters</summary>
<p>The {fmt_int(n_orgs)} owners are {fmt_int(n_orgs - n_eco)} organization records and
{fmt_int(n_eco)} ecosystem records, with {fmt_int(n_sites)} such site rows.
Each count below is owners with an active tier A-C site row in that county or ring.</p>
<p>An owner with site rows in more than one county or ring is counted in each, so the columns below can
add up to more than the All PIC-18 line. Counts are owners, not unique ultimate parents.</p>
</details>
<p class="small"><a href="#counts">Counts by county and ring</a> · <a href="search.html">Search every organization, any state</a></p>
<details class="dsummary" id="counts" open><summary>Counts by county and ring</summary>
{summary}
</details>
<noscript><p>Search, filters and the paged list need JavaScript. Without it, browse by county, {DIRECTORY_PAGE} rows a page, with street addresses:
{county_links}. Every row is also in <a href="directory.csv">directory.csv</a>.</p></noscript>
<div id="dfind" hidden>
<h2 id="find">Find a company</h2>
<form id="dfilters" autocomplete="off" onsubmit="return false" role="search" aria-label="Find a company">
<p><label for="dq"><strong>Name, street or city contains</strong></label><br><input type="search" id="dq" autocomplete="off"></p>
<p>Search by name, narrow with the filters, and download what you see. The address bar holds your choices, so you can send the link.
A <span class="badge">PIC member</span> badge marks an owner on PIC's public member list.</p>
<div class="banner note"><p><strong>Unknown means nothing is recorded: not zero, not small.</strong> "{MEMBER_NO}" is not the same as "not a member".</p></div>
<details class="more"><summary>How to read the list</summary>
<p><strong>Unknown means nothing is recorded: not zero, not small.</strong> Every filter except the member flag (which is yes or no by construction) shows how many companies are unknown in at least one county (a company with one known and one unknown county row counts under both its value and Unknown).</p>
<p><strong>Counts are companies.</strong> A company with sites in two counties has two rows (one per owner and county) and counts once in the figures above the list and beside each filter choice; the download has one row per owner and county.</p>
<p><strong>Public member list.</strong> A row with the "PIC member" badge is {MEMBER_YES}. A row without it is not marked either way: the member filter's No choice selects the rows without the badge, and that is all it says.</p>
<p>One row per owner and county, grouped by county; an owner with site rows in two counties is listed under both,
with the street addresses of the site rows in that county. Ring and site tier list every value among those site rows; within one
filter the choices are "or", across filters "and". Street addresses are as recorded; a site row with no street says so.</p>
<p><strong>Employees</strong> is the band recorded on the site rows in that county, otherwise the organization's Ohio band, and each row
says which (site or org record). Process, material and market follow the same rule and say so when they come from the organization's
own row. Bands are bands, never headcounts. "N or more" means the band starts at N or higher.</p></details>
<div class="facets">{facets}</div>
<p><a href="directory.html">Clear all filters</a></p>
</form>
<div class="tbar"><span id="dstatus" class="tcount" role="status" aria-live="polite" tabindex="-1" data-integrity="{integrity}"></span>
<button type="button" id="retry" hidden>Retry</button>
<button type="button" id="ddl" disabled>Download these rows (CSV)</button><button type="button" id="dcopy" disabled>Copy link</button>
<span class="tmsg" id="dmsg" role="status"></span></div>
<p id="dleft" class="small" aria-live="polite"></p>
<div id="dlist" hidden>
{table_wrap(f'<table id="dtable" class="stack" data-nosort data-nofilter data-nocsv><caption>Northeast Ohio polymer companies: owners by PIC-18 county (operating status active; verification tiers A-C)</caption><thead><tr>{head}</tr></thead><tbody></tbody></table>', "Northeast Ohio polymer companies")}
<p id="dpager"><button type="button" id="dprev">Previous {DIRECTORY_PAGE}</button> <span id="dpos"></span> <button type="button" id="dnext">Next {DIRECTORY_PAGE}</button></p>
<p class="small muted">The download saves every row that matches your filters, not only the {DIRECTORY_PAGE} on screen. For the whole table,
take <a href="directory.csv">directory.csv</a> ({fmt_int(len(rows))} rows, one per owner and county, unfiltered).
Evidence rows count the claim-level evidence on the owner's page (its own and its site rows').
Website is the owner's recorded website. No contact people are published.</p>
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
        for n, name in enumerate(names, 1):
            part = crows[(n - 1) * DIRECTORY_PAGE:n * DIRECTORY_PAGE]
            trs = "".join(
                f'<tr><th scope="row"><a href="../orgs/{esc(safe_id(r["id"]))}.html">{esc(r["name"])}</a>'
                f'{badge if r["member"] else ""}</th><td data-csv="{esc("; ".join(r["addr"]))}">'
                f'{"<br>".join(esc(x) for x in r["addr"])}</td>'
                f'<td>{esc(", ".join(r["rings"]) or "unknown")}</td><td>{esc(", ".join(r["tiers"]))}</td>'
                f'<td>{esc(cell_text(*r["proc"], labels=r["proc_lbl"]))}</td><td>{esc(cell_text(*r["band"], always_basis=True))}</td></tr>' for r in part)
            nav = " · ".join(x for x in [
                f'<a href="{names[n - 2]}">Previous {DIRECTORY_PAGE}</a>' if n > 1 else "",
                f'<a href="{names[n]}">Next {DIRECTORY_PAGE}</a>' if n < pages else "",
                '<a href="../directory.html">Counts for all counties</a>'] if x)
            tbl = table_wrap(
                f'<table data-nosort><caption>{esc(c)} County owners with an active tier A-C site row, '
                f'rows {(n - 1) * DIRECTORY_PAGE + 1} to {(n - 1) * DIRECTORY_PAGE + len(part)} of {len(crows)}</caption><thead><tr>'
                '<th scope="col">Owner</th><th scope="col">Street address</th><th scope="col">Ring</th><th scope="col">Site tier</th>'
                f'<th scope="col">Process</th><th scope="col">Employees</th></tr></thead><tbody>{trs}</tbody></table>', f"{c} County owners")
            body = (f'<h1>{esc(c)} County: Northeast Ohio polymer companies</h1>\n'
                    f'<p class="lede">{plural(len(crows), "owner")} with an active tier A-C site row in {esc(c)} County; page {n} of {pages}. '
                    f'This plain page needs no JavaScript; <a href="../directory.html">the directory</a> adds search and filters.</p>\n'
                    f'<p>{nav}</p>\n{tbl}\n<p>{nav}</p>')
            out[name] = page(ctx, f"Northeast Ohio polymer companies: {c} County", body, "../", "directory",
                             f"Polymer companies in {c} County, Ohio, with street addresses, {DIRECTORY_PAGE} a page.",
                             main_attrs=" data-share-tables")
    return out


# prospects.html is kept so links shared before the rename work. It sends the reader to the directory with the query string
# (saved filters) and hash intact; without JavaScript the refresh tag does the plain redirect.
PROSPECTS_REDIRECT_JS = "location.replace('directory.html' + location.search + location.hash);\n"


def build_prospects_stub(ctx):
    return page(ctx, "This page has moved",
                '<h1>This page has moved</h1>\n<p class="lede">The list is now <a href="directory.html">Northeast Ohio polymer companies</a>.</p>',
                "", "", "", '<noscript><meta http-equiv="refresh" content="0; url=directory.html"></noscript>\n<script src="prospects.js"></script>')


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
<div class="entry-links"><a href="directory.html">Browse directory</a><a download href="directory.csv">Download full CSV</a></div>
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
To request a correction or removal, open an issue in the repository.</li>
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


def map_site_links(sites):
    return '<ul class="maplist">' + "".join(
        f'<li><a href="orgs/{safe_id(s["org_id"])}.html#{safe_id(s["site_id"])}">{esc(s["site_name"])} · {esc(s["site_id"])}</a>'
        f'<br>{esc(site_address(s))} · {esc((s.get("operating_status") or "unknown").replace("_", " "))}'
        f' · Tier {esc(s.get("verification_tier") or "unknown")}</li>'
        for s in sorted(sites, key=lambda s: s["site_name"].casefold())) + '</ul>'


def map_site_index(ctx, mapped, missing):
    """Keep the complete plain list off the interactive page's initial download."""
    states = defaultdict(list)
    for s in mapped:
        states[s.get("state") or "Unknown"].append(s)
    links, lists = [], []
    for state, sites in sorted(states.items()):
        links.append(f'<a href="#state-{safe_id(state)}">{esc(state)}</a>')
        lists.append(f'<h2 id="state-{safe_id(state)}">{esc(state)} · {plural(len(sites), "site")}</h2>'
                     + map_site_links(sites) + '<a href="#states">Back to states</a>')
    return page(ctx, "Map site index", f"""
<h1>Map site index</h1>
<p>{plural(len(mapped), "site")} with coordinates · all statuses and tiers.
<a href="map.html">Open street map</a> or <a href="#unmapped">see active PIC-18 sites without coordinates</a>.</p>
<nav id="states" aria-label="Sites by state">{" ".join(links)}</nav>
{"".join(lists)}
<h2 id="unmapped">Active PIC-18 sites without coordinates</h2>
<p>{plural(len(missing), "site")} · all tiers. These records are outside the mapped list.</p>
{map_site_links(missing)}
<a href="#states">Back to states</a>""")


def build_map_page(ctx, data_rows, integrity, regional, missing):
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
    sample = sorted(regional, key=lambda s: s["site_name"].casefold())[:5]
    body = f"""
<div class="street">
<div class="street-title"><h1>Street map</h1><a href="map-sites.html">Site index</a>
<details class="dsummary note" id="coords"><summary>Pins are approximate (not rooftop locations).</summary>
<p>Coordinates are reference data. Positions interpolated from street addresses (not rooftop locations)
are never evidence of a site's existence, scope or verification tier. A shared position does not establish a shared facility.
{fmt_int(len(data_rows))} of {fmt_int(n_sites)} site rows have coordinates. Colors show rings. Large white dots mark shared positions.
A parent ring appears only where the site has no recorded ring.</p>
</details></div>
<p id="index-error" role="status"></p>
<div id="plain-sites">
<p><a href="map-sites.html">Browse {plural(len(data_rows), "site")} with coordinates by state</a> · all statuses and tiers.
The interactive map needs JavaScript and the site data.</p>
<h2>Active PIC-18 sites with coordinates</h2>
<p>First {len(sample)} of {fmt_int(len(regional))} by name · all tiers. Map filters do not apply.</p>
{map_site_links(sample)}
</div>
<form id="filters" hidden autocomplete="off">
<div class="street-query">
<label for="mq">Company, street, city or ZIP code</label>
<div><input type="search" id="mq"><button type="button" id="mapreset">Reset</button></div>
</div>
<details class="dsummary phone" id="mapfilters" data-fold open><summary>Filters</summary>
<div class="filters">
<fieldset><legend>Area and status</legend>
<label><input type="checkbox" id="f-pic18" checked data-counties="{esc(",".join(PIC12))}"> PIC-18 counties only (Ohio)</label>
<label><input type="checkbox" id="f-allstatus"> Include all operating statuses</label></fieldset>
<fieldset><legend>Verification tier</legend>{tiers_cb}</fieldset>
<fieldset><legend>Ring</legend>{rings_cb}</fieldset>
<fieldset><legend>State</legend>
<div class="btn-row"><button type="button" id="st-all">All</button><button type="button" id="st-oh">Ohio only</button><button type="button" id="st-none">None</button></div>
<div class="scroll">{states_cb}</div></fieldset>
</div>
</details>
<div class="map-tools"><button type="button" id="fit">Fit sites</button>
<button type="button" id="pan" aria-pressed="false">Pan</button><a href="#maplist-h">Site list</a></div>
<div class="map-stage">
<div id="map-status" role="status" data-integrity="{integrity}"></div>
<p id="map-error" role="status"></p>
<div id="map" role="application" aria-label="Map of polymer industry sites"></div>
<div id="selected" hidden></div>
<p class="small"><a href="map-sites.html#unmapped">{plural(len(missing), "active PIC-18 site")} without coordinates</a> · outside map filters</p>
<h2 id="maplist-h" tabindex="-1">Matching sites</h2>
<div id="maplist" aria-labelledby="maplist-h"></div>
</div>
</form>
<p class="small muted">Map tiles &copy; OpenStreetMap contributors.</p>
</div>"""
    head = '<link rel="stylesheet" href="vendor/leaflet/leaflet.css">'
    scripts = ('<script src="vendor/leaflet/leaflet.js" defer></script>\n'
               '<script src="map.js" defer></script>')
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
                     s.get("verification_tier") or "", s.get("operating_status") or "", s.get("county") or "",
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


def build_experts_page(ctx, n_people, n_programs):
    body = f"""
<p class="eyebrow-ink">Programs &amp; researchers</p>
<h1>Who teaches and researches polymers</h1>
<p class="lede">Search {fmt_int(n_people)} researcher records (university faculty and federal-laboratory
research staff) and {fmt_int(n_programs)} active program records by name, research specialty, institution or state.
Try a specialty such as <a href="?q=rheology">rheology</a>, <a href="?q=elastomers">elastomers</a> or
<a href="?q=biomedical+polymers">biomedical polymers</a>.</p>
<form onsubmit="return false" role="search" class="xfinder">
<p class="xq"><label for="q"><strong>Name, specialty or institution</strong></label>
<input type="search" id="q" autocomplete="off" placeholder="e.g. rheology Ohio"></p>
<div class="filters">
<p><label for="state">State</label><br><select id="state"><option value="">Any state</option></select></p>
<p><label for="kind">Institution type</label><br><select id="kind"><option value="">Any</option>
<option value="edu">Universities, colleges and training</option><option value="lab">Federal labs and research consortia</option></select></p>
<p><label for="show">Show</label><br><select id="show"><option value="both">Researchers and programs</option>
<option value="people">Researchers only</option><option value="programs">Programs only</option></select></p>
<p><label for="sort">Sort results</label><br><select id="sort"><option value="inst">By institution, most matches first</option>
<option value="instaz">By institution, A to Z</option><option value="name">By name, A to Z (one list)</option></select></p>
</div>
</form>
<div class="xchips" id="chips" aria-label="Common research specialties"></div>
<p id="count" role="status" aria-live="polite">Loading...</p>
<div id="empty" class="xempty" hidden><strong>Nothing matches.</strong> Try fewer words or a broader specialty,
or <button type="button" class="xchip" id="clear">clear the search and filters</button></div>
<nav class="xtabs" aria-label="View" id="tabs"><button type="button" data-view="browse" aria-pressed="true">Browse by institution</button><button type="button" data-view="results" aria-pressed="false">Results list</button></nav>
<div class="tbar" id="xbar" hidden><button type="button" id="xcsv">Download these rows (CSV)</button><button type="button" id="xcopy">Copy link</button><span class="tmsg" id="xmsg" role="status"></span></div>
<section id="browse" aria-labelledby="browse-h"><h2 id="browse-h" class="sr-only">Institutions</h2>
<details class="dsummary phone" id="instfold" data-fold open><summary>Institutions with polymer records</summary><div id="insts"></div></details></section>
<section id="ppl" aria-labelledby="ppl-h" hidden><h2 id="ppl-h">Researchers</h2><div id="people"></div></section>
<section id="prg" aria-labelledby="prg-h" hidden><h2 id="prg-h">Programs</h2><div id="programs"></div></section>
<p class="small muted">Researchers appear with their publicly stated name, role, research specialties and
public profile page, from their institution's own pages; no contact details are published. Specialties are
shown as the institution words them, lightly normalized for search. To request a correction or removal,
<a href="{esc(ctx.repo_url)}/issues" rel="noopener">open an issue</a>.</p>
<noscript><p>The finder needs JavaScript. Every researcher and program is also listed on its institution's page.</p></noscript>
"""
    return page(ctx, "Programs & researchers", body, "", "experts",
                "Find polymer programs and researchers by specialty, institution or state.", "",
                '<script src="experts.js"></script>')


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
<p class="lede">Search {fmt_int(n)} organization rows (organizations and ecosystem organizations; all statuses
and all verification tiers) by name, trade name or city. Results are records, not unique companies.</p>
<form onsubmit="return false" role="search" autocomplete="off">
<p><label for="q"><strong>Name, trade name or city</strong></label><br>
<input type="search" id="q" autocomplete="off"></p>
<div class="filters">
<p><label for="ring">Ring</label><br><select id="ring">{ring_opts}</select></p>
<p><label for="state">HQ state</label><br><select id="state"><option value="">Any state</option>{state_opts}</select></p>
<p><label><input type="checkbox" id="tomb" checked> Include closed, acquired and merged records</label></p>
</div>
</form>
<p id="count" role="status" aria-live="polite" data-integrity="{integrity}"></p>
<button type="button" id="retry" hidden>Retry</button>
<ul id="results" class="results"></ul>
<noscript><p>Search needs JavaScript.</p></noscript>
"""
    return page(ctx, "Search", body, "", "search", "Search the Atlas by organization name.", "",
                '<script src="search.js" defer></script>')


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
        return "Contradicts the record"
    t = str(effect or "").replace("supports_", "")
    return f"Supports tier {t} ({TIERS[t][0].lower()})" if t in TIERS else str(effect or "")


def evidence_table(rows, caption, nocsv=False):
    """Claim type, source class, strength, date and source links for each evidence row. Never the claim text, lane id or notes."""
    order = list(EVIDENCE_CLAIM)
    rows = sorted(sorted(rows, key=lambda r: r.get("observed_date") or "", reverse=True),
                  key=lambda r: order.index(r["claim_type"]) if r.get("claim_type") in order else len(order))
    body = "".join(
        f'<tr><td>{esc(EVIDENCE_CLAIM.get(r.get("claim_type"), r.get("claim_type")))}</td>'
        f'<td>{esc(EVIDENCE_CLASS.get(r.get("source_class"), r.get("source_class")))}</td>'
        f'<td>{esc(evidence_strength(r.get("tier_effect")))}</td><td>{esc(r.get("observed_date"))}</td>'
        f'<td>{url_links(source_urls(r.get("source_ref"))) or "&mdash;"}</td></tr>' for r in rows)
    return table_wrap(
        f'<table{" data-nocsv" if nocsv else ""}><caption>{esc(caption)}</caption><thead><tr><th scope="col">Claim</th>'
        '<th scope="col">Source class</th><th scope="col">Strength</th><th scope="col">Observed</th><th scope="col">Source</th>'
        f'</tr></thead><tbody>{body}</tbody></table>', caption)


def evidence_section(a, table, rec, kind):
    """The record's evidence rows; records with none yet fall back to the source links on the record."""
    shown = evidence_view(a, table, rec["org_id"])
    if not shown:
        return (f'<h2 id="evidence">Sources</h2><p class="small muted">No claim-level evidence rows are recorded for this {kind} yet; '
                f'the source links on the record are shown. Last verified {esc(rec.get("last_verified")) or "n/a"}; '
                f'tier {esc(rec.get("verification_tier")) or "n/a"}.</p>{source_list(rec.get("sources"))}')
    n_sites = sum(len(evidence_view(a, "sites", x["site_id"])) for x in a.sites_by_org.get(rec["org_id"], []))
    more = f"; {plural(n_sites, 'more row')} listed with its sites above" if n_sites else ""
    return (f'<h2 id="evidence">Evidence ({plural(len(shown), "row")} for this {kind}{more})</h2>'
            '<p class="small muted">Each row is one observation: the claim, the class of source, how strongly it supports the '
            "record's tier, when it was observed, and where. The wording of each claim stays in the repository's data; "
            "follow the source link to check it. Rows from a platform category or a roster list are leads, "
            f'never proof of scope. Last verified {esc(rec.get("last_verified")) or "n/a"}; '
            f'tier {esc(rec.get("verification_tier")) or "n/a"}.</p>'
            f'{evidence_table(shown, "Evidence for " + str(rec.get("legal_name") or rec["org_id"]))}')


def member_field(rec):
    if rec.get("pic_member") != "true":
        return ""   # the flag is the public member list only: never say an organization is not on it
    href = safe_href(rec.get("membership_source_url"))
    return f'<a href="{esc(href)}" rel="noopener nofollow">{MEMBER_YES}</a>' if href else esc(MEMBER_YES)


def site_evidence(a, s):
    shown = evidence_view(a, "sites", s["site_id"])
    if not shown:
        return f'<details class="srcs"><summary>Sources for this site</summary>{source_list(s.get("sources"))}</details>'
    return (f'<details class="srcs"><summary>Evidence for this site ({plural(len(shown), "row")})</summary>'
            f'{evidence_table(shown, "Evidence for " + str(s.get("site_name") or s["site_id"]), nocsv=True)}</details>')


def site_article(s, a, open_=False):
    """One site as a collapsible row: a one-line summary (place, type, ring, status, tier) that opens to the full record."""
    addr = ", ".join(x for x in [s.get("street_address"), s.get("city")] if nonempty(x))
    region = " ".join(x for x in [s.get("state"), s.get("zip")] if nonempty(x))
    if region:
        addr = f"{addr}, {region}" if addr else region
    county = f"{s['county']} County" if nonempty(s.get("county")) else ""
    naics = ""
    if nonempty(s.get("naics_primary")):
        naics = esc(s["naics_primary"])
        if nonempty(s.get("naics_primary_source_type")):
            naics += f" ({esc(str(s['naics_primary_source_type']).replace('_', ' '))}"
            if nonempty(s.get("naics_confidence")):
                naics += f", confidence {esc(s['naics_confidence'])}"
            naics += ")"
    fields = dl([
        ("Address", esc(addr)), ("County", esc(county)), ("Site type", esc(vocab(s.get("site_type")))),
        ("Ring", ring_badge(s["_ring"], s["_ring_inherited"]) if s["_ring"] else ""),
        ("Operating status", status_badge(s.get("operating_status"))),
        ("Verification tier", tier_badge(s.get("verification_tier"))),
        ("Last verified", esc(s.get("last_verified"))),
        ("NAICS (site)", naics), ("Processes", a.labelled("sites", s["site_id"], "processes", s.get("processes"))),
        ("Materials", esc(vocab(s.get("materials")))),
        ("Markets served", a.labelled("sites", s["site_id"], "markets_served", s.get("markets_served"))),
        ("Site employee band", esc(s.get("employee_band_site"))),
    ])
    place = ", ".join(x for x in [s.get("city"), s.get("state")] if nonempty(x))
    meta = " · ".join(x for x in [esc(place), esc(vocab(s.get("site_type")))] if x)
    badges = " ".join(x for x in [ring_badge(s["_ring"], s["_ring_inherited"]) if s["_ring"] else "",
                                  status_badge(s.get("operating_status")), tier_badge(s.get("verification_tier"))] if x)
    return (f'<details class="site" id="{esc(safe_id(s["site_id"]))}"{" open" if open_ else ""}>'
            f'<summary><span class="s-name">{esc(s.get("site_name") or s["site_id"])}</span>'
            f'<span class="s-meta">{meta}</span><span class="s-badges">{badges}</span></summary>'
            f'<div class="s-body"><p class="muted small">{esc(s["site_id"])}</p>{fields}'
            f'{site_evidence(a, s)}</div></details>')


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


def people_block(people, ctx):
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
    return (f"<h2>Researchers ({plural(len(people), 'public profile row')})</h2>"
            "<p class=\"small muted\">Name, role, research specialty and the public profile page, each from "
            "the institution's own public pages. To request a correction or removal, "
            f"<a href=\"{esc(ctx.repo_url)}/issues\" rel=\"noopener\">open an issue</a>.</p>{tbl}")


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
            tier = site.get("verification_tier")
            detail = f" · {TIERS[tier][0].lower()}" if tier in ("C", "U") else ""
            origins.append(f'{esc(site.get("site_name") or site["site_id"])} {tier_badge(tier)}{detail}{tag}')
        items.append(f'<div>{esc(vocab(token))} <span class="muted small">({" / ".join(origins)})</span></div>')
    return "".join(items)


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
        sites_html = (f"<h2>Sites ({plural(len(site_rows), 'site row')}; {fmt_int(n_active)} with operating status active)</h2>"
                      "<p class=\"small muted\">Site rows are physical establishments (plants, headquarters, "
                      "labs, warehouses). Each is owned by the operator."
                      + (" An asterisk (*) next to a ring means the site row records no ring, so the parent organization's ring is shown."
                         if any(s["_ring_inherited"] for s in site_rows) else "") + "</p>"
                      + "".join(site_article(s, a, len(site_rows) <= 3) for s in site_rows))
    fields = dl([
        ("Record ID", esc(oid)), ("Status", status_badge(o.get("status"))),
        ("Status date", esc(o.get("status_date"))), ("Ring", rings),
        ("Entity type", esc(vocab(o.get("entity_type")))),
        ("Headquarters", esc(hq)), ("Website", ext_link(o.get("website"))),
        ("Parent organization", parent), ("Ultimate parent (as named)", ult),
        ("Year founded", esc(o.get("year_founded"))), ("Stock ticker", esc(o.get("stock_ticker"))),
        ("Ownership", esc(vocab(o.get("ownership_type")))),
        ("Primary NAICS", naics), ("Processes", org_field_html(a, o, site_rows, "processes")),
        ("Materials", org_field_html(a, o, site_rows, "materials")),
        ("Markets served", org_field_html(a, o, site_rows, "markets_served")),
        ("Certifications", esc(vocab(o.get("certifications")))),
        ("Ohio employee band", esc(o.get("employee_band_ohio"))),
        ("Public member list", member_field(o)),
        ("Verification tier", tier_badge(o.get("verification_tier"))),
        ("Last verified", esc(o.get("last_verified"))),
    ])
    body = f"""
<p class="small"><a href="../search.html">Search</a> &rsaquo; Organization</p>
<h1>{esc(o.get("legal_name"))}</h1>
{('<p class="muted">Also known as: ' + esc(vocab(o.get("trade_names"))) + '</p>') if nonempty(o.get("trade_names")) else ''}
{tombstone_banner(o, successor, a, "organization record")}
{lede(o.get("description_1line"))}
{explore_links(o["org_id"], o.get("status"), any(nonempty(x.get("latitude")) for x in a.sites if x.get("org_id") == o["org_id"]))}
{fields}
{('<h2>Subsidiary and child organizations</h2>' + kids_html) if kids_html else ''}
{equipment_block(a.equipment_by_host.get(o["org_id"], []))}
{sites_html}
{evidence_section(a, "organizations", o, "organization")}
"""
    return page(ctx, o.get("legal_name") or oid, body, "../", "",
                f"{o.get('legal_name') or oid}: Polymer Industry Atlas record.")


def explore_links(oid, status, on_map):
    """'See in graph / on the map' deep links (graph/index.html#ID, graph/map.html#ID); tombstones are not graph nodes."""
    if status in ("merged", "acquired", "closed"):
        return ""
    links = [f'<a class="pill" href="../graph/index.html#{esc(oid)}">See in the industry graph</a>']
    if on_map:
        links.append(f'<a class="pill" href="../graph/map.html#{esc(oid)}">See its sites on the map</a>')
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
    return (f"<h2>Equipment and testing ({plural(len(rows), 'equipment row')})</h2>"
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
        ("Record ID", esc(eid)), ("Status", status_badge(e.get("status"))),
        ("Ring", ring_badge("5")),
        ("Ecosystem type", esc(vocab(e.get("ecosystem_subtype")))),
        ("Part of", parent_inst),
        ("Location", esc(loc)), ("County", esc(county)), ("Website", ext_link(e.get("website"))),
        ("Polymer program", esc(e.get("polymer_program_name") or "")),
        ("Program page", ext_link(e.get("polymer_program_url"))),
        ("Services offered", esc(vocab(e.get("services_offered")))),
        ("Geography served", esc(vocab(e.get("geography_served")))),
        ("Industry partnership modes", esc(vocab(e.get("industry_partnership_modes")))),
        ("Technology areas", esc(vocab(e.get("technology_areas")))),
        ("Public member list", member_field(e)),
        ("Verification tier", tier_badge(e.get("verification_tier"))),
        ("Last verified", esc(e.get("last_verified"))),
    ])
    progs = a.programs_by_inst.get(eid, [])
    progs_html = (f"<h2>Programs ({plural(len(progs), 'program row')})</h2>" + program_table(progs, a)) if progs else ""
    site_rows = sorted(a.sites_by_org.get(eid, []), key=lambda s: (s.get("state") or "", s.get("city") or ""))
    sites_html = ""
    if site_rows:
        sites_html = (f"<h2>Locations ({plural(len(site_rows), 'site row')})</h2>"
                      + "".join(site_article(s, a, len(site_rows) <= 3) for s in site_rows))
    body = f"""
<p class="small"><a href="../search.html">Search</a> &rsaquo; Ecosystem organization</p>
<h1>{esc(e.get("legal_name"))}</h1>
{explore_links(e["org_id"], e.get("status"), False)}
{tombstone_banner(e, successor, a, "ecosystem record")}
{lede(e.get("description_1line"))}
{fields}
{progs_html}
{people_block(a.people_by_inst.get(eid, []), ctx)}
{equipment_block(a.equipment_by_host.get(eid, []))}
{sites_html}
{evidence_section(a, "ecosystem", e, "ecosystem record")}
"""
    return page(ctx, e.get("legal_name") or eid, body, "../", "",
                f"{e.get('legal_name') or eid}: Polymer Industry Atlas ecosystem record.")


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
    return table_wrap(
        f'<table><caption>{esc(county)} County site rows by employee band (Ohio; operating status active; tiers A-C)</caption>'
        '<thead><tr><th scope="col">Employee band</th><th scope="col" class="num">Site rows with this site band</th>'
        '<th scope="col" class="num">No site band; parent\'s Ohio band</th><th scope="col" class="num">Site rows</th></tr></thead>'
        f'<tbody>{rows}</tbody></table>', f"{county} County site rows by employee band")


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


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def write_index(path, data):
    payload = json.dumps(data, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
    path.write_bytes(payload)
    return "sha256-" + base64.b64encode(hashlib.sha256(payload).digest()).decode("ascii")


def build_site(db_path, out_dir, qcew_path=None, repo_url=DEFAULT_REPO, git=None, today=None):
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

    out_dir.mkdir(parents=True, exist_ok=True)
    for sub in ("orgs", "counties", "directory"):          # only generated subdirs are cleared
        if (out_dir / sub).exists():
            shutil.rmtree(out_dir / sub)

    write(out_dir / "style.css", CSS.strip() + "\n")
    write(out_dir / "map.js", MAP_JS)
    write(out_dir / "search.js", SEARCH_JS)
    write(out_dir / "directory.js", DIRECTORY_JS.replace("__PAGE__", str(DIRECTORY_PAGE)))
    write(out_dir / "sortable.js", SORTABLE_JS)
    write(out_dir / "shell.js", SHELL_JS)
    write(out_dir / "explorer.js", EXPLORER_JS)
    shutil.copyfile(Path(__file__).resolve().parent / "assets" / "brand" / "pic-mark-color.svg", out_dir / "favicon.svg")
    og = Path(__file__).resolve().parent / "assets" / "og-image.jpg"
    if og.exists():
        shutil.copyfile(og, out_dir / "og-image.jpg")
    base = "/" + SITE_URL.split("://", 1)[1].split("/", 1)[1] if SITE_URL.count("/") > 3 else "/"
    write(out_dir / "404.html", page(ctx, "Page not found", f"""<div class="notfound">
<p class="big404">404</p>
<h1>That page isn't in the Atlas.</h1>
<p class="lede">The link may be old, or the record may have been renamed or merged. Records are never deleted:
search for the company by name, or start from one of the views below.</p>
<p class="explore-links"><a class="pill" href="{base}search.html">Search organizations</a>
<a class="pill" href="{base}graph/map.html">Map + network</a><a class="pill" href="{base}graph/index.html">Industry graph</a>
<a class="pill" href="{base}index.html">Home</a></p></div>""", base))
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
    integrity = write_index(out_dir / "sites.json", sj)
    ids = {r[0] for r in sj["rows"]}
    mapped = [s for s in atlas.sites if s["site_id"] in ids]
    regional = [s for s in atlas.sites if s.get("state") == "OH" and s.get("county") in PIC12
                and s.get("operating_status") == "active"]
    missing = [s for s in regional if s["site_id"] not in ids]
    write(out_dir / "map-sites.html", map_site_index(ctx, mapped, missing))
    write(out_dir / "map.html", build_map_page(ctx, sj["rows"], integrity,
                                              [s for s in regional if s["site_id"] in ids], missing))
    oj = orgs_json(ctx)
    integrity = write_index(out_dir / "orgs.json", oj)
    write(out_dir / "search.html", build_search_page(ctx, oj, integrity))
    xj = experts_json(ctx)
    write(out_dir / "experts.json", json.dumps(xj, separators=(",", ":"), ensure_ascii=False))
    write(out_dir / "experts.js", EXPERTS_JS)
    write(out_dir / "experts.html", build_experts_page(ctx, len(xj["people"]), len(xj["programs"])))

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
            "county_pages": len(county_names), "map_sites": len(sj["rows"])}


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--db", default=str(DEFAULT_DB), help="SQLite database (default build/polymer-atlas.db)")
    ap.add_argument("--out", default=str(DEFAULT_OUT), help="output directory (default build/site)")
    ap.add_argument("--qcew", default=str(DEFAULT_QCEW), help="QCEW county benchmark CSV")
    ap.add_argument("--repo-url", default=DEFAULT_REPO)
    ap.add_argument("--rebuild-db", action="store_true", help="run scripts/build_sqlite.py first")
    args = ap.parse_args(argv)
    db = Path(args.db)
    if args.rebuild_db or (not db.exists() and db.resolve() == DEFAULT_DB.resolve()):
        print("Building database with scripts/build_sqlite.py ...")
        subprocess.run([sys.executable, str(ROOT / "scripts" / "build_sqlite.py")], check=True, cwd=ROOT,
                       stdout=subprocess.DEVNULL)
    if not db.exists():
        raise SystemExit(f"database not found: {db}")
    res = build_site(db, args.out, args.qcew, args.repo_url)
    print(f"Built {args.out}: {res['pages']} HTML pages "
          f"({res['org_pages']} organization, {res['eco_pages']} ecosystem, {res['county_pages']} county + index, "
          f"index/map/search), {res['files']} files, {res['bytes'] / 1e6:.1f} MB; "
          f"{res['map_sites']} site rows on the map")


if __name__ == "__main__":
    main()
