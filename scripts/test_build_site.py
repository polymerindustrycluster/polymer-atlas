#!/usr/bin/env python3
"""Tests for scripts/build_site.py, run against a tiny fixture database.

    python3 -m unittest scripts/test_build_site.py
"""
import base64
from contextlib import closing
import copy
import csv
import hashlib
import html as html_lib
import io
import json
import re
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import types
import unittest
from html.parser import HTMLParser
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import build_site  # noqa: E402

XSS_NAME = "<script>alert(1)</script> Plastics & Co"
EMAIL_RE = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
PHONE_RE = re.compile(r"\(?\b\d{3}\)?[-. ]\d{3}[-. ]\d{4}\b")

ORG_COLS = ["org_id", "legal_name", "trade_names", "parent_org_id", "ultimate_parent_name", "entity_type",
            "ring_primary", "ring_secondary", "hq_city", "hq_state", "hq_county", "naics_primary",
            "naics_primary_source_type", "naics_confidence", "processes", "materials", "markets_served",
            "employee_band_ohio", "website", "description_1line", "pic_relevance", "status", "status_date",
            "successor_org_id", "sources", "verification_tier", "last_verified", "created_by", "notes",
            "year_founded", "stock_ticker", "ownership_type", "certifications", "pic_member",
            "membership_source_url"]
SITE_COLS = ["site_id", "org_id", "site_name", "site_type", "city", "state", "zip", "county", "ring_primary",
             "naics_primary", "naics_primary_source_type", "naics_confidence", "processes", "processes_other_note",
             "materials", "materials_other_note",
             "markets_served", "employee_band_site", "operating_status", "sources", "verification_tier",
             "last_verified", "created_by", "notes", "street_address", "latitude", "longitude",
             "geocode_precision", "country"]
ECO_COLS = ["org_id", "legal_name", "ecosystem_subtype", "polymer_program_name", "city", "state", "county",
            "website", "description_1line", "pic_relevance", "status", "sources", "verification_tier",
            "last_verified", "notes", "parent_institution_org_id", "polymer_program_url"]
PROG_COLS = ["program_id", "institution_org_id", "program_name", "program_type", "level", "url", "city",
             "state", "county", "status", "verification_tier", "sources", "notes"]
PEOPLE_COLS = ["person_id", "full_name", "institution_org_id", "role", "role_as_published",
               "research_specialties", "public_profile_url", "sources", "verification_tier", "last_verified"]
REL_COLS = ["relationship_id", "from_org_id", "relationship_type", "to_org_id", "basis", "notes"]


def make_db(path):
    con = sqlite3.connect(path)
    for name, cols in (("organizations", ORG_COLS), ("sites", SITE_COLS), ("ecosystem", ECO_COLS),
                       ("programs", PROG_COLS), ("people", PEOPLE_COLS), ("relationships", REL_COLS)):
        con.execute(f'CREATE TABLE "{name}" ({", ".join(chr(34) + c + chr(34) + " TEXT" for c in cols)})')

    def ins(name, cols, **kw):
        con.execute(f'INSERT INTO "{name}" ({",".join(kw)}) VALUES ({",".join("?" * len(kw))})', list(kw.values()))

    ins("organizations", ORG_COLS, org_id="ORG-000001", legal_name=XSS_NAME, trade_names="Evil Plastics;Zed Rubber",
        entity_type="corporation_private", ring_primary="1", hq_city="Akron", hq_state="OH", hq_county="Summit",
        naics_primary="326199", naics_primary_source_type="directory_assigned", naics_confidence="medium",
        processes="injection_molding;extrusion", website="https://example.com", status="active",
        description_1line="Molds things.", pic_relevance="potential_member;research_partner",
        sources="Company site https://example.com/about; CRM conflict adjudication ORG-000001 (staging working/x.csv)",
        verification_tier="A", last_verified="2026-10-30", created_by="fixture",
        notes="Contact Jane Doe jane.doe@example.com or 330-555-0142 (home 12 Elm St)", pic_member="true",
        membership_source_url="https://polymerindustrycluster.org/members")
    ins("organizations", ORG_COLS, org_id="ORG-000002", legal_name="Old Rubber Co", ring_primary="1",
        hq_city="Akron", hq_state="OH", status="acquired", status_date="2026-01-15",
        successor_org_id="ORG-000001", sources="Trade press", verification_tier="C", last_verified="2026-10-01")
    ins("organizations", ORG_COLS, org_id="ORG-000003", legal_name="Keystone Compounds", ring_primary="2",
        hq_city="Erie", hq_state="PA", status="active", verification_tier="B", last_verified="2026-10-02",
        description_1line="Exists only in the CRM record.", sources="Directory https://example.org/k")
    ins("organizations", ORG_COLS, org_id="ORG-000004", legal_name="Standalone Compounds",
        status="active", processes="injection_molding;extrusion")
    ins("sites", SITE_COLS, site_id="SITE-000001", org_id="ORG-000001", site_name="Evil Plastics - Akron plant",
        site_type="manufacturing_plant", city="Akron", state="OH", zip="44301", county="Summit",
        ring_primary="1", naics_primary="326199", processes="injection_molding", operating_status="active",
        sources="Company site https://example.com/plant", verification_tier="A", last_verified="2026-10-30",
        street_address="1 Main St", latitude="41.08", longitude="-81.51", geocode_precision="address_interpolated",
        country="US", notes="secret note 330-555-0199")
    ins("sites", SITE_COLS, site_id="SITE-000002", org_id="ORG-000001", site_name="Evil Plastics - Annex",
        city="Akron", state="OH", county="Summit", ring_primary=None, operating_status="active",
        processes="blow_molding", materials="legacy_<custom>", markets_served="marine",
        verification_tier="U", last_verified="2026-10-30", latitude="41.09", longitude="-81.52", country="US")
    ins("sites", SITE_COLS, site_id="SITE-000003", org_id="ORG-000003", site_name="Keystone - Erie",
        city="Erie", state="PA", county="Erie", ring_primary="2", operating_status="active",
        processes="compounding_formulation", verification_tier="C", last_verified="2026-10-02", country="US")
    ins("sites", SITE_COLS, site_id="SITE-000004", org_id="ORG-000002", site_name="Old Rubber - Cleveland",
        city="Cleveland", state="OH", county="Cuyahoga", ring_primary="1", operating_status="closed",
        processes="extrusion", verification_tier="C", last_verified="2026-10-01", latitude="41.5", longitude="-81.7",
        country="US")
    ins("ecosystem", ECO_COLS, org_id="ORG-000501", legal_name="University of Akron",
        ecosystem_subtype="university_college", city="Akron", state="OH", county="Summit", status="active",
        verification_tier="A", last_verified="2026-10-29", sources="https://www.uakron.edu",
        notes="internal only", pic_relevance="potential_member")
    ins("programs", PROG_COLS, program_id="PROG-000001", institution_org_id="ORG-000501",
        program_name="Polymer Science", program_type="degree", level="doctoral", city="Akron", state="OH",
        county="Summit", status="active", verification_tier="A", url="https://www.uakron.edu/polymer")
    ins("people", PEOPLE_COLS, person_id="PERSON-000001", full_name="Ada Researcher", institution_org_id="ORG-000501",
        role="professor", role_as_published="Professor of Polymer Science",
        research_specialties="polymer_synthesis;rheology", public_profile_url="https://www.uakron.edu/ada",
        verification_tier="A", last_verified="2026-10-29")
    ins("people", PEOPLE_COLS, person_id="PERSON-000002", full_name="Bo Embedded",
        institution_org_id="ORG-000501", role="professor", role_as_published="Professor",
        public_profile_url="https://example.edu/people/bo.embedded@example.edu", verification_tier="A")
    con.commit()
    con.close()


QCEW_CSV = (
    "year,area_fips,area_title,industry_code,own_code,agglvl_code,annual_avg_estabs,annual_avg_emplvl,"
    "total_annual_wages,avg_annual_pay,disclosure_code\n"
    '2023,39153,"Summit County, Ohio",326,5,75,76,4328,265177336,61264,\n'
    '2024,39153,"Summit County, Ohio",326,5,75,70,4000,250000000,60000,\n'
    '2023,39035,"Cuyahoga County, Ohio",326,5,75,,,,,N\n'
)


class WellFormed(HTMLParser):
    VOID = {"meta", "link", "br", "hr", "img", "input", "area", "base", "col", "source", "wbr"}

    def __init__(self):
        super().__init__()
        self.stack, self.errors = [], []

    def handle_starttag(self, tag, attrs):
        if tag not in self.VOID:
            self.stack.append(tag)

    def handle_endtag(self, tag):
        if tag in self.VOID:
            return
        if not self.stack or self.stack[-1] != tag:
            self.errors.append((tag, self.getpos()))
        else:
            self.stack.pop()


class BuildSiteTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        tmp = Path(cls.tmp.name)
        cls.db = tmp / "fixture.db"
        make_db(cls.db)
        qcew = tmp / "qcew.csv"
        qcew.write_text(QCEW_CSV, encoding="utf-8")
        cls.out = tmp / "site"
        cls.result = build_site.build_site(
            cls.db, cls.out, qcew, repo_url="https://example.com/repo",
            git={"sha": "abc1234", "date": "2026-11-01", "dirty": False}, today="2026-11-01")

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def read(self, rel):
        return (self.out / rel).read_text(encoding="utf-8")

    def all_text_files(self):
        return [p for p in self.out.rglob("*") if p.is_file() and p.suffix in {".html", ".json", ".js", ".css"}]

    def test_nonempty_equipment_renders_source_cell(self):
        for source in ("https://example.edu/equipment", ""):
            with self.subTest(source=source):
                html = build_site.equipment_block([{"name": "DSC", "equipment_class": "dsc",
                                                   "access_mode": "not_stated", "source_ref": source}])
                self.assertIn("(1 equipment row)", html)
                self.assertIn('<th scope="row">DSC</th>', html)
                self.assertIn("host page</a></td></tr>" if source else "<td></td></tr>", html)

    def test_pages_exist(self):
        for rel in ["index.html", "map.html", "search.html", "sites.json", "orgs.json", "style.css",
                    "map.js", "search.js", "counties/index.html", "experts.html", "experts.js", "experts.json"]:
            self.assertTrue((self.out / rel).is_file(), rel)
        for c in build_site.PIC12:
            self.assertTrue((self.out / "counties" / f"{c.lower()}.html").is_file(), c)
        for oid in ["ORG-000001", "ORG-000002", "ORG-000003", "ORG-000501"]:
            self.assertTrue((self.out / "orgs" / f"{oid}.html").is_file(), oid)
        self.assertEqual(self.result["org_pages"], 4)
        self.assertEqual(self.result["eco_pages"], 1)
        self.assertEqual(self.result["map_sites"], 3)  # three fixture sites carry coordinates

    def test_every_page_is_well_formed(self):
        for p in self.out.rglob("*.html"):
            wf = WellFormed()
            wf.feed(p.read_text(encoding="utf-8"))
            wf.close()
            self.assertEqual(wf.errors, [], p.name)
            self.assertEqual(wf.stack, [], p.name)

    def test_html_escaping(self):
        for rel in ["orgs/ORG-000001.html", "counties/summit.html", "counties/index.html"]:
            self.assertNotIn("<script>alert(1)", self.read(rel), rel)
        org = self.read("orgs/ORG-000001.html")
        self.assertIn("&lt;script&gt;alert(1)&lt;/script&gt; Plastics &amp; Co", org)
        self.assertIn("&lt;script&gt;alert(1)", self.read("counties/summit.html"))
        # the only <script> tags in any page are our own src= includes
        for p in self.out.rglob("*.html"):
            for m in re.finditer(r"<script\b[^>]*>", p.read_text(encoding="utf-8")):
                self.assertIn("src=", m.group(0), p.name)

    def test_search_pages_require_their_exact_index_and_send_no_referrer(self):
        for page, index in [("directory.html", "directory.json"), ("search.html", "orgs.json")]:
            html = self.read(page)
            payload = (self.out / index).read_bytes()
            digest = base64.b64encode(hashlib.sha256(payload).digest()).decode("ascii")
            self.assertIn(f'data-integrity="sha256-{digest}"', html)
            self.assertIn('<meta name="referrer" content="no-referrer">', html)
            self.assertIn('id="retry" hidden', html)

    def test_national_search_has_a_static_path_and_scope_before_the_index_loads(self):
        page = self.read("search.html")
        fallback = re.search(r'<p id="static-search">(.*?)</p>', page)[1]
        self.assertIn('href="counties/index.html"', fallback)
        self.assertIn('href="directory.html"', page)
        self.assertIn('5 records</strong> across all verification tiers, including ecosystem organizations', page)
        self.assertIn('Include closed, acquired and merged records', page)
        self.assertIn('<option value="OH">OH</option>', page)
        self.assertIn('id="tomb" checked', page)
        self.assertIn('id="pages" aria-label="Result pages" hidden', page)

    def test_search_index_is_data_not_markup(self):
        data = json.loads(self.read("orgs.json"))
        names = [r[data["cols"].index("name")] for r in data["rows"]]
        self.assertIn(XSS_NAME, names)      # raw in JSON; the JS renders it with textContent
        self.assertNotIn("innerHTML", self.read("search.js"))
        self.assertNotIn("innerHTML", self.read("map.js"))
        self.assertEqual(len(data["rows"]), 5)  # 4 organizations + 1 ecosystem row

    def test_company_fields_show_union_with_value_level_provenance(self):
        def fields(oid):
            return self.read(f"orgs/{oid}.html").split('<dl class="fields">', 1)[1].split("</dl>", 1)[0]

        company = fields("ORG-000001")
        processes = re.search(r"<dt>Processes</dt><dd>(.*?)</dd>", company)[1]
        self.assertRegex(processes, r"extrusion[^<]*<span[^>]*>\(Company row\)")
        self.assertEqual(processes.count("injection molding"), 1)
        self.assertRegex(processes, r"injection molding.*?Company row.*?Evil Plastics - Akron plant.*?Tier A</span>")
        self.assertRegex(processes, r"blow molding.*?Evil Plastics - Annex.*?Tier U</span>.*?unverified candidate")
        self.assertRegex(company, r"<dt>Materials</dt><dd>.*?legacy &lt;custom&gt;.*?Evil Plastics - Annex.*?Tier U")
        self.assertRegex(company, r"<dt>Markets served</dt><dd>.*?marine.*?Evil Plastics - Annex.*?Tier U")
        self.assertRegex(fields("ORG-000003"), r"<dt>Processes</dt><dd>.*?compounding formulation.*?Keystone - Erie.*?Tier C</span>.*?single secondary source")
        self.assertNotIn("<dt>Processes</dt>", fields("ORG-000002"))
        self.assertIn("<dt>Processes</dt><dd>injection molding, extrusion</dd>", fields("ORG-000004"))
        self.assertIn("<dt>Processes</dt><dd>extrusion</dd>", self.read("orgs/ORG-000002.html"))

    def test_county_page_has_a_jump_line_to_its_long_sections(self):
        page = self.read("counties/summit.html")
        self.assertLess(page.index('id="sites"'), page.index('id="rings"'))
        for anchor in ("sites", "programs", "ecosystem", "compare", "rings", "naics", "processes", "bands", "qcew"):
            self.assertEqual(page.count(f'href="#{anchor}"'), 1, anchor)
            self.assertEqual(page.count(f'id="{anchor}"'), 1, anchor)                  # the target exists, once

    def test_counts_carry_unit_and_filter(self):
        idx = self.read("index.html")
        cards = re.findall(r'<div class="big">([\d,]+)</div><div class="unit">([^<]+)</div>'
                           r'<div class="filter">([^<]+)</div>', idx)
        self.assertEqual(len(cards), idx.count('class="big"'))
        self.assertGreaterEqual(len(cards), 6)
        for num, unit, filt in cards:
            self.assertTrue(re.search(r"rows", unit), unit)
            self.assertTrue(re.search(r"status|tiers|Ring 5", filt), filt)
        by_unit = {u: n for n, u, _ in cards}
        # fixture: active tier A-C sites are SITE-000001 (A) and SITE-000003 (C)
        self.assertEqual(by_unit["Site rows"], "2")
        self.assertEqual(by_unit["Ohio site rows"], "1")
        self.assertEqual(by_unit["Organization rows (parents)"], "2")
        self.assertIn("Tier U", idx)
        summit = self.read("counties/summit.html")
        self.assertIn('<strong>2</strong> active sites<br>All tiers · 1 owner', summit)
        self.assertIn('<strong>1</strong> active site<br>Tiers A–C · 1 owner', summit)
        self.assertIn('Active sites include 1 tier U candidate.', summit)
        self.assertIn('Site rows (Ohio; this county; operating status active; all tiers)', summit)
        closed = self.read("counties/cuyahoga.html")
        self.assertIn("1 site row in total, 1 with other statuses", closed)
        self.assertIn("No active site rows.", closed)
        self.assertNotIn("#SITE-000004", closed)
        self.assertIn("Tier A", summit)
        self.assertNotIn("Old Rubber - Cleveland", summit)    # closed, other county

    def test_county_comparisons_name_the_two_tier_restricted_breakdowns(self):
        summit = self.read("counties/summit.html")
        self.assertNotIn("The headline counts cover active sites in tiers A–C.", summit)
        self.assertIn("Process and employee band figures cover active sites in tiers A–C.", summit)

    def test_qcew_benchmark_is_labelled(self):
        summit = self.read("counties/summit.html")
        self.assertIn("count", summit)
        self.assertIn("not matched coverage", summit)
        self.assertIn("4,328", summit)           # 2023 employment, not the 2024 row
        self.assertNotIn("4,000", summit)
        cuy = self.read("counties/cuyahoga.html")
        self.assertIn("withheld", cuy)           # suppressed cell is not shown as zero
        self.assertIn("not a zero", self.read("counties/index.html"))

    def test_no_personal_data_published(self):
        for p in self.all_text_files():
            text = p.read_text(encoding="utf-8")
            self.assertIsNone(EMAIL_RE.search(text), f"email-like string in {p.name}")
            self.assertIsNone(PHONE_RE.search(text), f"phone-like string in {p.name}")
            for private in ("Jane Doe", "12 Elm St", "secret note", "potential_member", "potential member",
                            "internal only"):
                self.assertNotIn(private, text, f"{private!r} leaked into {p.name}")

    def test_people_only_on_institution_page(self):
        inst = self.read("orgs/ORG-000501.html")
        self.assertIn("Ada Researcher", inst)
        self.assertIn("Professor of Polymer Science", inst)
        self.assertIn("polymer synthesis, rheology", inst)
        self.assertIn('href="https://www.uakron.edu/ada"', inst)
        self.assertIn("Bo Embedded", inst)
        self.assertNotIn("bo.embedded", inst)    # URL embedding an email is not published
        for p in self.out.rglob("*.html"):
            if p.name != "ORG-000501.html":
                self.assertNotIn("Ada Researcher", p.read_text(encoding="utf-8"), p.name)
        self.assertFalse(any("PERSON" in p.name for p in self.out.rglob("*")))

    def test_experts_finder_carries_public_professional_fields_only(self):
        import json
        d = json.loads(self.read("experts.json"))
        self.assertEqual(set(d), {"insts", "people", "programs"})
        by_name = {p[0]: p for p in d["people"]}
        self.assertEqual(set(by_name), {"Ada Researcher", "Bo Embedded"})
        for p in d["people"]:
            self.assertEqual(len(p), 6)            # name, role, specialties, institution id, profile URL, engagement modes
            self.assertNotIn("@", p[4])            # a URL embedding an email is dropped
            self.assertIn(p[3], d["insts"])
        self.assertIn("rheology", by_name["Ada Researcher"][2])
        self.assertEqual(by_name["Bo Embedded"][4], "")
        for oid, row in d["insts"].items():
            self.assertEqual(len(row), 4)
            self.assertIn(row[3], {"edu", "lab", "other"})
        html = self.read("experts.html")
        self.assertIn("researcher records", html)  # unit named (AGENTS.md section 7)
        self.assertNotIn("Ada Researcher", html)   # names reach the page only through the finder data

    def test_research_fallback_and_index_are_from_the_same_build(self):
        page = self.read("experts.html")
        data = (self.out / "experts.json").read_bytes()
        digest = base64.b64encode(hashlib.sha256(data).digest()).decode()
        self.assertIn(f'data-integrity="sha256-{digest}"', page)
        self.assertIn('<meta name="referrer" content="no-referrer">', page)
        self.assertIn("window.atlasLoadIndex('experts.json'", self.read("experts.js"))
        fallback = page.split('id="xfallback">', 1)[1].split("</div>", 1)[0]
        insts = json.loads(data)["insts"]
        self.assertCountEqual(re.findall(r'href="orgs/([^"]+)\.html"', fallback), insts.keys())
        for key, (name, _, state, _) in insts.items():
            self.assertIn(f'href="orgs/{key}.html">{html_lib.escape(name)}</a>', fallback)
            if state == "OH":
                self.assertIn('value="OH" data-name="Ohio"', page)

    def test_specialty_display_labels(self):
        n = build_site.norm_specialty
        self.assertEqual(n("polyethylene_pe"), "polyethylene (PE)")
        self.assertEqual(n("injection_molding"), "injection molding")
        self.assertEqual(n("Polymer physics."), "polymer physics")
        self.assertEqual(n("BioMEMS"), "BioMEMS")
        self.assertEqual(n("other_specified_in_notes"), "")
        self.assertEqual(build_site.specs_of(["rheology", "Rheology", "polymer_physics"]), ["polymer physics", "rheology"])

    def test_crm_and_staging_references_withheld(self):
        for p in self.out.rglob("*.html"):
            text = p.read_text(encoding="utf-8")
            self.assertNotRegex(text, r"\bCRM\b", p.name)
            self.assertNotIn("staging working", text, p.name)
        org = self.read("orgs/ORG-000001.html")
        self.assertIn("https://example.com/about", org)      # the link stays
        self.assertNotIn("conflict adjudication", org)         # the prose around it never does
        self.assertNotIn("Company site", org)

    def test_tombstone_marked_with_successor_link(self):
        page = self.read("orgs/ORG-000002.html")
        self.assertIn("Tombstone record: acquired", page)
        self.assertIn("2026-01-15", page)
        self.assertIn('href="ORG-000001.html"', page)

    def test_site_ring_inherited_flagged(self):
        sites = json.loads(self.read("sites.json"))
        c = {n: i for i, n in enumerate(sites["cols"])}
        row = next(r for r in sites["rows"] if r[c["id"]] == "SITE-000002")
        self.assertEqual(row[c["ring"]], "1")
        self.assertEqual(row[c["inh"]], 1)
        self.assertIn("*", self.read("counties/summit.html"))

    def test_leaflet_is_vendored_and_osm_tiles_are_the_only_external_request(self):
        map_html = self.read("map.html")
        self.assertIn('href="vendor/leaflet/leaflet.css"', map_html)
        self.assertIn('src="vendor/leaflet/leaflet.js"', map_html)
        self.assertNotIn("unpkg.com", map_html)
        self.assertIn("tile.openstreetmap.org", self.read("map.js"))
        self.assertIn("reference data", map_html)
        pat = re.compile(r'<(?:script|link|img)\b[^>]*(?:src|href)="https?://')
        for p in self.out.rglob("*.html"):
            self.assertIsNone(pat.search(p.read_text(encoding="utf-8")), p.name)

    def test_index_provenance_and_license(self):
        idx = self.read("index.html")
        nc = '<a href="https://creativecommons.org/licenses/by-nc/4.0/" rel="noopener">CC BY-NC 4.0</a>'
        self.assertEqual(idx.count(nc), 2)  # the footer and the index licence section, label and link together
        self.assertEqual(idx.count("creativecommons.org/licenses/"), 2)  # no other licence link anywhere on the page
        self.assertIn('<meta name="description" content="Public, source-backed', idx)  # owner 2026-12-05: "public data"
        for p in self.out.rglob("*.html"):  # the shared default reaches every page and its link preview
            self.assertNotIn("open, source-backed", p.read_text(encoding="utf-8").lower(), p.name)
        self.assertIn("abc1234", idx)
        self.assertIn("2026-11-01", idx)
        self.assertIn("https://example.com/repo", idx)

    def test_css_supports_dark_mode_and_mobile(self):
        css = self.read("style.css")
        self.assertIn("prefers-color-scheme: dark", css)
        self.assertIn("max-width:600px", css)
        self.assertIn('name="viewport"', self.read("index.html"))


EVID_COLS = ["evidence_id", "record_table", "record_id", "claim_type", "claim_detail", "source_class", "source_ref",
             "observed_date", "tier_effect", "created_by", "notes"]


def make_directory_db(path):
    """The shared fixture plus four more PIC-18 organizations, an ecosystem-owned PIC-18 site and an evidence table."""
    make_db(path)
    con = sqlite3.connect(path)
    con.execute(f'CREATE TABLE "evidence" ({", ".join(chr(34) + c + chr(34) + " TEXT" for c in EVID_COLS)})')

    def ins(name, **kw):
        con.execute(f'INSERT INTO "{name}" ({",".join(kw)}) VALUES ({",".join("?" * len(kw))})', list(kw.values()))
    ins("organizations", org_id="ORG-000004", legal_name="Stark Molders", ring_primary="1", hq_city="Canton", hq_state="OH",
        status="active", verification_tier="B", employee_band_ohio="100-249", website="https://stark.example.com",
        ownership_type="family_owned", processes="extrusion")
    ins("organizations", org_id="ORG-000005", legal_name="Portage Foam", ring_primary="2", hq_city="Ravenna", hq_state="OH",
        status="active", verification_tier="B", employee_band_ohio="100-249", processes="foam_fabrication",
        ownership_type="unknown")
    ins("organizations", org_id="ORG-000006", legal_name="Medina Mystery", hq_city="Medina", hq_state="OH", status="active",
        verification_tier="C")
    ins("sites", site_id="SITE-000005", org_id="ORG-000004", site_name="Stark Molders - Canton", city="Canton", state="OH",
        county="Stark", ring_primary="1", processes="injection_molding", employee_band_site="50-99",
        operating_status="active", verification_tier="A", last_verified="2026-10-30", country="US")
    ins("sites", site_id="SITE-000006", org_id="ORG-000005", site_name="Portage Foam - Ravenna", city="Ravenna", state="OH",
        county="Portage", ring_primary="2", operating_status="active", verification_tier="B", last_verified="2026-10-30",
        country="US", street_address="500 Portage Rd")
    ins("sites", site_id="SITE-000007", org_id="ORG-000006", site_name="Medina Mystery - Medina", city="Medina", state="OH",
        county="Medina", employee_band_site="unknown", operating_status="active", verification_tier="C",
        last_verified="2026-10-30", country="US")
    ins("sites", site_id="SITE-000008", org_id="ORG-000501", site_name="Univ of Akron - Lab", city="Akron", state="OH",
        county="Summit", ring_primary="5", operating_status="active", verification_tier="A", last_verified="2026-10-30",
        country="US")
    ev = [  # (id, table, record, claim, detail, class, ref, date, effect, created_by, notes)
        ("EVD-1", "organizations", "ORG-000001", "existence", "Evil Plastics exists and operates", "own_site",
         "https://example.com/about (own site, accessed 2026-10-30)", "2026-10-30", "supports_A", "lane_Z99", "PRIVATE-NOTE-XYZ"),
        ("EVD-2", "organizations", "ORG-000001", "scope", 'page quote: "Email: sales.rep@example.com PH: 330-555-0142"', "own_site",
         "https://example.com/contact", "2026-10-29", "supports_A", "lane_Z99", ""),
        ("EVD-3", "organizations", "ORG-000001", "activity", "Jane Roe (President) and John Poe (Vice President) run the plant",
         "directory", "https://example.org/directory https://www.linkedin.com/in/jane-roe", "2026-10-28", "supports_B", "lane_Z99", ""),
        ("EVD-4", "organizations", "ORG-000001", "address", "Akron address", "directory",
         "see (staging working/x.csv) for the page", "2026-10-28", "supports_B", "lane_Z99", ""),
        ("EVD-5", "sites", "SITE-000001", "existence", "Akron plant exists", "government_filing",
         "OSHA ITA Form 300A CY2025 establishment 123456", "2026-10-30", "supports_A", "lane_Z99", ""),
        ("EVD-6", "organizations", "ORG-000004", "existence", "Stark Molders exists", "harvest_roster",
         "https://example.org/roster", "2026-10-30", "supports_B", "lane_Z99", ""),
    ]
    for e in ev:
        ins("evidence", **dict(zip(EVID_COLS, e)))
    con.commit()
    con.close()


VB_COLS = ["record_table", "record_id", "field", "value", "basis", "evidence_id", "basis_date"]


def add_value_basis(db, rows):
    con = sqlite3.connect(db)
    con.execute(f'CREATE TABLE "value_basis" ({", ".join(chr(34) + c + chr(34) + " TEXT" for c in VB_COLS)})')
    con.executemany("INSERT INTO value_basis VALUES (?,?,?,?,?,?,?)", rows)
    con.commit()
    con.close()


class ValueBasisDisplayTest(unittest.TestCase):
    """SCHEMA 4.24: the site shows each value's label and never shows a withheld value (planted: SITE-000002 blow_molding)."""
    ROWS = [("sites", "SITE-000001", "processes", "injection_molding", "stated", "EVD-1", "2026-11-24"),
            ("sites", "SITE-000002", "processes", "blow_molding", "not_found_pending_refetch", "EVD-2", "2026-11-24"),
            ("sites", "SITE-000002", "markets_served", "marine", "filing", "EVD-3", "2026-11-20"),
            ("organizations", "ORG-000001", "processes", "extrusion", "not_yet_checked", "EVD-4", "")]

    @classmethod
    def build(cls, tmp, rows):
        make_db(tmp / "f.db")
        if rows:
            add_value_basis(tmp / "f.db", rows)
        out = tmp / "site"
        build_site.build_site(tmp / "f.db", out, None, repo_url="https://example.com/repo",
                              git={"sha": "abc1234", "date": "2026-11-01", "dirty": False}, today="2026-11-01")
        return {p.relative_to(out).as_posix(): p.read_text(encoding="utf-8", errors="replace") for p in out.rglob("*") if p.is_file()}

    @classmethod
    def setUpClass(cls):
        with tempfile.TemporaryDirectory() as a, tempfile.TemporaryDirectory() as b:
            cls.plain = cls.build(Path(a), [])
            cls.labelled = cls.build(Path(b), cls.ROWS)

    def test_control_the_planted_value_is_on_the_site_without_a_basis_table(self):
        self.assertTrue(any("blow molding" in t or "blow_molding" in t for t in self.plain.values()))

    def test_withheld_value_appears_in_no_output_file(self):  # planted defect: a not_found_pending_refetch value shown
        hits = [f for f, t in self.labelled.items() if "blow molding" in t.lower() or "blow_molding" in t]
        self.assertEqual(hits, [])

    def test_other_values_stay_and_carry_their_labels(self):
        org = self.labelled["orgs/ORG-000001.html"]
        self.assertRegex(org, r"injection molding.{0,200}stated")
        self.assertRegex(org, r"extrusion.{0,400}not yet checked")
        self.assertRegex(org, r"marine.{0,400}from a filing")
        directory = json.loads(self.labelled["directory.json"])["rows"]
        row = next(r for r in directory if r["id"] == "ORG-000001")
        self.assertIn("injection molding (stated)", row["show"]["proc"])
        self.assertEqual([s["id"] for s in row["sites"]], ["SITE-000001"])  # no tier-U annex
        self.assertEqual(row["sites"][0]["proc"]["injection_molding"], "injection molding (stated)")
        self.assertEqual(row["fallback"]["proc"], {})  # no parent extrusion at the site
        self.assertIn('href="../orgs/ORG-000001.html#SITE-000001"', self.labelled["directory/summit.html"])

    def test_directory_csv_carries_the_labels(self):
        rows = list(csv.DictReader(io.StringIO(self.labelled["directory.csv"].lstrip("\ufeff"))))
        row = next(r for r in rows if r["org_id"] == "ORG-000001")
        self.assertEqual(row["processes_value_basis"], "injection molding: stated")
        self.assertIn("processes_value_basis", self.plain["directory.csv"].splitlines()[0])
        self.assertEqual(next(r for r in csv.DictReader(io.StringIO(self.plain["directory.csv"].lstrip("\ufeff"))))["processes_value_basis"], "")


class DirectoryFixtureTest(unittest.TestCase):
    """The directory page, its CSV, the county A-C column and the evidence section, against a fixture whose answers are known."""

    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        tmp = Path(cls.tmp.name)
        make_directory_db(tmp / "f.db")
        cls.out = tmp / "site"
        build_site.build_site(tmp / "f.db", cls.out, None, repo_url="https://example.com/repo",
                              git={"sha": "abc1234", "date": "2026-11-01", "dirty": False}, today="2026-11-01")
        con = sqlite3.connect(f"file:{tmp / 'f.db'}?mode=ro", uri=True)
        cls.atlas = build_site.Atlas(con)
        con.close()

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def read(self, rel):
        return (self.out / rel).read_text(encoding="utf-8")

    def option_count(self, html, facet, value):
        m = re.search(rf'name="{facet}" value="{re.escape(value)}"> <span class="t">[^<]*</span> <span class="n">(\d+)</span>', html)
        self.assertIsNotNone(m, f"{facet}={value}")
        return int(m.group(1))

    def test_one_row_per_organization_and_county_and_sites_sum_to_the_headline_set(self):
        rows = build_site.directory_rows(self.atlas)
        ids = [r["id"] for r in rows]
        self.assertEqual(len(ids), len(set(ids)))                    # each fixture organization has sites in one county
        self.assertEqual(set(ids), {"ORG-000001", "ORG-000004", "ORG-000005", "ORG-000006", "ORG-000501"})  # eco-owned site counts
        self.assertEqual(sum(r["n_sites"] for r in rows), len(build_site.pic18_active_sites(self.atlas.sites)))
        self.assertEqual(sum(r["n_sites"] for r in rows), 5)     # not the closed, tier U or Pennsylvania-Erie site rows

    def test_directory_market_labels_stay_with_the_supplying_record(self):
        a = copy.deepcopy(self.atlas)
        site = next(s for s in a.sites if s["site_id"] == "SITE-000001")
        oid = site["org_id"]
        a.orgs[oid]["markets_served"] = "medical_device"
        a.basis["organizations", oid, "markets_served", "medical_device"] = "stated"

        def row():
            return next(r for r in build_site.directory_json(build_site.directory_rows(a))["rows"] if r["id"] == oid)

        fallback = row()
        self.assertEqual(fallback["sites"][0]["mkt"], {})
        self.assertEqual(fallback["fallback"]["mkt"], {"medical_device": "medical device (stated)"})
        site["markets_served"] = "marine"
        a.sites.append({**site, "site_id": "SITE-000009"})
        a.basis["sites", site["site_id"], "markets_served", "marine"] = "filing"
        a.basis["sites", "SITE-000009", "markets_served", "marine"] = "implied"
        local = row()
        self.assertEqual(local["fallback"]["mkt"], {})
        self.assertEqual(local["tok"]["mkt"], ["marine"])
        self.assertEqual([s["mkt"]["marine"] for s in local["sites"]], ["marine (from a filing)", "marine (implied)"])

    def test_tubing_requires_a_live_company_disclosure_for_that_site(self):
        a = copy.deepcopy(self.atlas)
        site = next(s for s in a.sites if s["site_id"] == "SITE-000005")
        a.sites.append(dict(site, site_id="SITE-000099"))  # same operator and address
        urls = ["https://stark.example.com/", "https://stark.example.com/products/"]
        cap = dict(site_id=site["site_id"], org_id=site["org_id"], capability_type="product_form",
                   term="medical_tubing", provenance="company_disclosed", observed_date="2026-12-12",
                   source_ref=";".join(urls), withdrawn_date=None, review_status=None)

        def forms(**change):
            a.capabilities = [dict(cap, **change)]
            rows = build_site.directory_json(build_site.directory_rows(a))["rows"]
            return [(s["id"], f) for r in rows for s in r["sites"] for f in s.get("forms", [])]

        self.assertEqual(forms(), [(site["site_id"], {"label": "medical tubing", "date": "2026-12-12", "urls": urls})])
        for change in (dict(review_status="review_hold"), dict(withdrawn_date="2026-12-12"),
                       dict(capability_type="process"), dict(term="film_sheet"), dict(org_id="ORG-000005"),
                       dict(provenance="government_filing"), dict(observed_date="2026-02-30"), dict(source_ref=""),
                       dict(source_ref=urls[0] + ";javascript:alert(1)"), dict(source_ref=urls[0] + ";https://other.com/"),
                       dict(source_ref="https://stark.example.com@other.com/"), dict(source_ref=urls[0] + "?email=a%40b")):
            self.assertEqual(forms(**change), [], change)
        self.assertTrue(forms(term="tubing"))
        site["verification_tier"] = "U"
        self.assertEqual(forms(), [])

    def test_a_site_held_again_is_not_shown_as_closed(self):
        a = copy.deepcopy(self.atlas)
        kept, again, third = a.sites[:3]
        kept.update(site_name="Kept <Site>")
        again.update(latitude="41.0", longitude="-81.0")

        def shown(site):
            """The badge, the status field and the map's status: three places, each read alone."""
            page = build_site.site_article(site, a)
            row = next((r for r in build_site.sites_json(types.SimpleNamespace(atlas=a))["rows"] if r[0] == site["site_id"]), None)
            return re.findall(r'<span class="badge status-\w+">(.*?)</span>', page.split("</summary>")[0]), re.search(r"<dt>Operating status</dt><dd>(.*?)</dd>", page)[1], row and row[10]

        link = f'Duplicate entry: the same site as <a href="{kept["org_id"]}.html#{kept["site_id"]}">Kept &lt;Site&gt;</a>'
        for status in ("active", "closed"):  # the row that counts may itself have closed
            kept["operating_status"] = status
            for said in ("RETIRED (batch): duplicate of", "RETIRED - duplicate site row of", "DUPLICATE_OF", "folded into", "Merged into", "same facility as", "same single Akron establishment as", "the surviving site record is"):
                again.update(operating_status="closed", notes=f"{said} {kept['site_id']}. Row never deleted.")
                self.assertEqual(shown(again), (["duplicate entry"], link, "duplicate entry"), said)
        third.update(operating_status="closed", notes=f"duplicate of {again['site_id']}")  # a repeat of a repeat leads to the row that counts
        self.assertEqual(shown(third)[:2], (["duplicate entry"], link))
        for notes in ("Closed in 2020.", f"NOT a duplicate of {kept['site_id']}.", "duplicate of SITE-999999", f"duplicate of {again['site_id']}", ""):
            again["notes"] = notes
            self.assertEqual(shown(again), (["closed"], '<span class="badge status-warn">closed</span>', "closed"), notes)
        again.update(operating_status="active", notes=f"duplicate of {kept['site_id']}")
        self.assertEqual(shown(again), (["active"], '<span class="badge status-ok">active</span>', "active"))

    def test_directory_range_requires_current_site_note_and_matching_evidence(self):
        a = copy.deepcopy(self.atlas)
        site = next(s for s in a.sites if s["site_id"] == "SITE-000005")
        site.update(street_address="12 Elm Rd", zip="44701", verification_tier="C")
        vendor = "Data Axle U.S. Businesses"
        note = (f"BAND-SOURCE: employee_band_site=50-99 from {vendor} (library access), "
                "read 2026-12-06 (directory; band only, not a headcount).")
        site["notes"] = note
        ev = dict(evidence_id="EVD-999999", record_table="sites", record_id=site["site_id"], claim_type="size_band",
                  source_class="directory", tier_effect="supports_C", observed_date="2026-12-06",
                  source_ref=f"{vendor} (library access, read 2026-12-06; raw/data-axle/sample/test.csv row 1)",
                  claim_detail="employee_band_site=50-99; directory location employee size range, band only; quote: "
                               "company_name: Stark Molders; address: 12 Elm Road, Canton, OH 44701",
                  notes=None, address_role=None, created_by="fixture")
        evidence = a.evidence["sites", site["site_id"]]
        evidence.append(ev)
        self.assertIn("location estimate", build_site.site_article(site, a))
        for change in (dict(notes=""), dict(notes="OLD-" + note), dict(notes="Historical (superseded) " + note),
                       dict(notes=note.replace("12-06", "12-05")),
                       dict(employee_band_site="10-49"),
                       dict(notes=note + " BAND-SOURCE: employee_band_site=50-99 from a filing."),
                       dict(state="PA"), dict(street_address="12 Elm Rd Unit 2"), dict(zip="44702")):
            with self.subTest(change=change):
                self.assertNotIn(vendor, build_site.site_article({**site, **change}, a))
        for change in (dict(record_id="SITE-000006"), dict(record_table="organizations"), dict(claim_type="address"),
                       dict(source_class="own_site"), dict(observed_date="2026-12-05"), dict(source_ref=""),
                       dict(tier_effect="contradicts"), dict(claim_detail=ev["claim_detail"].replace("50-99", "1-9")),
                       dict(claim_detail=ev["claim_detail"].replace("_site", "_ohio"))):
            with self.subTest(change=change):
                evidence[-1] = {**ev, **change}
                self.assertNotIn(vendor, build_site.site_article(site, a))
        evidence.pop()
        self.assertNotIn(vendor, build_site.site_article(site, a))
        evidence.append(ev)
        self.assertIn(vendor, build_site.site_article(site, a))
        self.assertNotIn("raw/", build_site.site_article(site, a))
        self.assertIn(vendor, build_site.site_article({**site, "notes": "BAND-SOURCE: earlier. " + note}, a))
        self.assertNotIn(vendor, build_site.band_table([{**site, "employee_band_site": ""}], a, "Stark"))

        ctx = build_site.Ctx(a, {}, {"sha": "test", "date": "2026-12-06", "dirty": False}, "x/", "2026-12-06", "")
        # A filing can replace an estimate without changing the band, even if history comes last.
        site["notes"] = ("Current BAND-SOURCE: employee_band_site=50-99 from OSHA ITA Form 300A, "
                         "2019-12-31 (government_filing). Historical (superseded) " + note)
        rows = [r for r in build_site.directory_rows(a) if r["id"] == site["org_id"]]
        for surface, output in (
                ("profile", build_site.site_article(site, a)),
                ("directory and filtered CSV", build_site.directory_json(rows)["rows"][0]["show"]["band"]),
                ("static", build_site.directory_static_pages(ctx, rows)["stark.html"]),
                ("CSV", build_site.directory_csv(rows, "x/")),
                ("county", build_site.band_table([site], a, "Stark"))):
            with self.subTest(surface=surface):
                self.assertIn("50-99", output)
                self.assertNotIn(vendor, output)
        site["notes"] = note

        # One owner, three sites. Sharing a band does not mean sharing a source.
        a.sites.extend([{**site, "site_id": "SITE-000009", "street_address": "14 Elm Rd"},
                        {**site, "site_id": "SITE-000010", "street_address": "16 Elm Rd", "employee_band_site": "10-49"}])
        row = next(r for r in build_site.directory_rows(a) if r["id"] == site["org_id"])
        obj = build_site.directory_json([row])["rows"][0]
        self.assertIn("min50", obj["tok"]["band"])
        self.assertNotIn("min100", obj["tok"]["band"])
        text = obj["show"]["band"]
        self.assertEqual(text.count(vendor), 1)
        for number in (12, 14, 16):
            self.assertIn(f"{number} Elm Rd", text)
        static = build_site.directory_static_pages(ctx, [row])["stark.html"]
        self.assertIn(text, static)
        self.assertIn("SITE-000009 · injection molding", static)
        exported = next(csv.DictReader(io.StringIO(build_site.directory_csv([row], "x/"))))
        self.assertEqual(exported["employee_band_basis"], "site")
        self.assertEqual(exported["employee_band"], "10-49; 50-99")
        sources = json.loads(exported["employee_band_sources"])
        self.assertEqual([(r["site_id"], r["band"], r.get("source")) for r in sources],
                         [("SITE-000005", "50-99", vendor), ("SITE-000009", "50-99", None), ("SITE-000010", "10-49", None)])
        self.assertEqual(sources[0]["read_date"], "2026-12-06")
        self.assertIn("1 location estimate from " + vendor, build_site.band_table(a.sites[-2:] + [site], a, "Stark"))
        # A second, independently dated estimate must stay attached to its own address.
        second = a.sites[-1]
        second["notes"] = note.replace("50-99", "10-49").replace("12-06", "12-05")
        a.evidence["sites", second["site_id"]].append(dict(
            ev, evidence_id="EVD-999998", record_id=second["site_id"], observed_date="2026-12-05",
            source_ref=ev["source_ref"].replace("12-06", "12-05").replace("row 1", "row 2"),
            claim_detail=ev["claim_detail"].replace("50-99", "10-49").replace("12 Elm", "16 Elm")))
        row = next(r for r in build_site.directory_rows(a) if r["id"] == site["org_id"])
        text = build_site.directory_json([row])["rows"][0]["show"]["band"]
        self.assertIn("read 2026-12-05) at 16 Elm Rd", text)
        self.assertIn("read 2026-12-06) at 12 Elm Rd", text)
        self.assertEqual(text.count(vendor), 2)

    def test_employee_band_basis_is_site_then_org_then_unknown(self):
        by = {r["id"]: r["band"] for r in build_site.directory_rows(self.atlas)}
        self.assertEqual(by["ORG-000004"], (["50-99"], "site"))          # the site band wins over the org's 100-249
        self.assertEqual(by["ORG-000005"], (["100-249"], "org record"))
        self.assertEqual(by["ORG-000006"], ([], ""))                     # literal "unknown" is unknown
        shown = {r["id"]: r["show"]["band"] for r in json.loads(self.read("directory.json"))["rows"]}
        self.assertEqual(shown["ORG-000004"], "50-99 (site)")
        self.assertEqual(shown["ORG-000005"], "100-249 (org record)")
        self.assertEqual(shown["ORG-000006"], "unknown")

    def test_filter_counts_and_unknown_counts(self):
        html = self.read("directory.html")
        self.assertEqual(self.option_count(html, "band", "min50"), 2)    # 50-99 and 100-249
        self.assertEqual(self.option_count(html, "band", "min100"), 1)   # only 100-249
        self.assertEqual(self.option_count(html, "band", "_"), 3)        # ORG-000001, ORG-000006 and the ecosystem org: 5 rows - 2 with a band
        self.assertEqual(self.option_count(html, "co", "Summit"), 2)
        self.assertEqual(self.option_count(html, "proc", "injection_molding"), 2)   # site-level
        self.assertEqual(self.option_count(html, "proc", "foam_fabrication"), 1)    # org-level fallback
        self.assertEqual(self.option_count(html, "proc", "_"), 2)
        for facet in ("co", "ring", "band", "proc", "mat", "mkt", "own"):
            self.assertIn(f'name="{facet}" value="_"', html)             # every filter lists its unknown count
        self.assertIn("Unknown means nothing is recorded", html)

    def test_public_member_list_wording(self):
        self.assertIn("on the public member list", self.read("orgs/ORG-000001.html"))   # the flag, with its source link
        self.assertNotIn("public member list", self.read("orgs/ORG-000003.html"))        # absence is never stated
        for p in self.out.rglob("*.html"):
            self.assertNotRegex(p.read_text(encoding="utf-8"), r"[Nn]on-member|PIC member \(", p.name)

    def test_directory_csv(self):
        rows = list(csv.DictReader(io.StringIO(self.read("directory.csv").lstrip("\ufeff"))))
        self.assertEqual(len(rows), 5)
        by = {r["org_id"]: r for r in rows}
        self.assertEqual(by["ORG-000006"]["employee_band"], "unknown")
        self.assertEqual(by["ORG-000005"]["employee_band_basis"], "org record")
        self.assertTrue(by["ORG-000004"]["atlas_page"].endswith("/orgs/ORG-000004.html"))
        injected = build_site.directory_csv([{**build_site.directory_rows(self.atlas)[0], "name": "=HYPERLINK(1)"}], "x/")
        self.assertIn("'=HYPERLINK(1)", injected)                         # a formula is never written as a formula

    def test_every_page_links_the_release_and_the_csv(self):
        for p in self.out.rglob("*.html"):
            text = p.read_text(encoding="utf-8")
            self.assertIn("https://example.com/repo/releases/latest", text, p.name)
            self.assertIn("directory.csv", text, p.name)

    def test_footer_distinguishes_this_directory_from_a_dated_release(self):
        for name in ["index.html", "404.html", "prospects.html", "orgs/ORG-000001.html"]:
            footer = self.read(name).split("<footer", 1)[1].split("</footer>", 1)[0]
            self.assertIn("This site’s Northeast Ohio directory", footer)
            self.assertIn("CC BY-NC 4.0", footer)
            self.assertIn("Dated release on GitHub", footer)
            self.assertIn("Check its date and license", footer)
            self.assertEqual(footer.count("directory.csv"), 1)
            self.assertEqual(footer.count("releases/latest"), 1)

    def test_csv_download_is_in_the_shared_table_script(self):
        js = self.read("sortable.js")
        self.assertIn("Download these rows (CSV)", js)
        self.assertIn("r.hidden", js)                                      # exports the rows shown, not the hidden ones
        self.assertIn("data-nofilter", js)
        self.assertIn('id="dtable"', self.read("directory.html"))
        self.assertIn("data-nocsv", self.read("directory.html"))           # the page exports its own filtered rows, not the 50 on screen
        self.assertIn("hits.forEach", self.read("directory.js"))

    # ---- ATLAS-39: the public directory replaces the prospects page ----

    def fixture_summary(self):
        """County and ring tallies recomputed from the fixture's own site rows, with plain loops (no builder helper)."""
        by_county, by_ring = {}, {}
        for s in self.atlas.sites:
            if not (s["state"] == "OH" and s["county"] in build_site.PIC12 and s["operating_status"] == "active"
                    and s["verification_tier"] in ("A", "B", "C")):
                continue
            for table, key in ((by_county, s["county"]), (by_ring, s["_ring"] or "unknown")):
                orgs, n = table.get(key, (set(), 0))
                table[key] = (orgs | {s["org_id"]}, n + 1)
        return by_county, by_ring

    def summary_rows(self, html, kind):
        """{label: (organization rows, site rows)} read from the summary table whose caption starts with kind."""
        table = re.search(rf"<table[^>]*><caption>[^<]*{kind}[^<]*</caption>.*?</table>", html, re.S)
        self.assertIsNotNone(table, kind)
        out = {}
        for m in re.finditer(r'<tr><th scope="row">(?:<a [^>]*>)?([^<]+)(?:</a>)?</th><td class="num">(\d+)</td><td class="num">(\d+)</td></tr>',
                             table.group(0)):
            out[html_lib.unescape(m.group(1)).split(":")[0]] = (int(m.group(2)), int(m.group(3)))
        return out

    def test_no_prospect_or_pitch_wording_on_the_built_site(self):
        for p in self.out.rglob("*"):
            if p.is_file() and p.name != "prospects.html" and p.suffix in {".html", ".js", ".json", ".css", ".csv"} \
                    and "vendor" not in p.relative_to(self.out).parts:        # vendored libraries are not our wording ("pitch" is a camera angle)
                self.assertNotRegex(p.read_text(encoding="utf-8-sig"), r"(?i)prospect|pitch", str(p.relative_to(self.out)))

    def test_prospects_urls_still_work(self):
        stub = self.read("prospects.html")
        self.assertIn('<noscript><meta http-equiv="refresh" content="0; url=directory.html"></noscript>', stub)
        self.assertIn('<script src="prospects.js"></script>', stub)
        self.assertIn("location.search", self.read("prospects.js"))      # saved filters travel to the directory
        self.assertIn('<a href="directory.html">', stub)
        self.assertEqual((self.out / "prospects.csv").read_bytes(), (self.out / "directory.csv").read_bytes())

    def test_summary_is_the_first_content_of_the_directory(self):
        main = self.read("directory.html").split("<main", 1)[1]
        self.assertIn("Northeast Ohio polymer companies", main.split("</h1>", 1)[0])
        before_form = main.split("<form", 1)[0]
        self.assertEqual(before_form.count("<table"), 2)                    # county and ring tables, nothing else, before the filters
        self.assertTrue(before_form.index("<table") < before_form.index("</table>") < before_form.rindex("<table"))
        self.assertRegex(before_form, r"<caption>[^<]*county[^<]*</caption>")
        self.assertRegex(before_form, r"<caption>[^<]*ring[^<]*</caption>")

    def test_summary_counts_match_the_site_rows_and_name_their_unit(self):
        html = self.read("directory.html")
        by_county, by_ring = self.fixture_summary()
        for kind, expected in (("county", by_county), ("ring", by_ring)):
            got = self.summary_rows(html, kind)
            self.assertGreaterEqual(len(got), 3)
            for label, (orgs, n) in expected.items():
                key = label if kind == "county" else ("Ring not recorded" if label == "unknown" else f"Ring {label}")
                self.assertEqual(got[key], (len(orgs), n), f"{kind} {label}")
        self.assertIn("owners with an active tier A-C site row in that county or ring", html)
        self.assertIn("4 organization records and\n1 ecosystem records", html)   # the unit is the owner, with the 787 + 7 split spelled out
        total = re.search(r"<th scope=\"row\">All PIC-18</th><td class=\"num\">(\d+)</td><td class=\"num\">(\d+)</td>", html)
        self.assertEqual((int(total.group(1)), int(total.group(2))), (5, 5))
        self.assertIn("counted in each", html)                              # an organization in two counties is counted in both

    def test_directory_list_is_data_not_markup_and_capped_at_50(self):
        html = self.read("directory.html")
        self.assertEqual(html.count("<tr data-"), 0)                        # no organization row is in the page itself
        self.assertRegex(self.read("directory.js"), r"var PAGE = 50;")
        rows = json.loads(self.read("directory.json"))["rows"]
        by_county, _ = self.fixture_summary()
        self.assertEqual(len(rows), sum(len(o) for o, _ in by_county.values()))   # one entry per organization row and county
        self.assertEqual([r["co"] for r in rows], sorted(r["co"] for r in rows))   # grouped by county
        main = next(r for r in rows if r["id"] == "ORG-000001")
        self.assertIn("1 Main St, Akron, OH 44301", main["addr"])
        foam = next(r for r in rows if r["id"] == "ORG-000005")
        self.assertEqual(foam["fallback"]["proc"], {"foam_fabrication": "foam fabrication"})
        stark = next(r for r in rows if r["id"] == "ORG-000004")
        self.assertEqual(stark["addr"], ["Street not recorded, Canton, OH"])

    def test_member_badge_is_the_public_flag_only(self):
        rows = {r["id"]: r for r in json.loads(self.read("directory.json"))["rows"]}
        self.assertTrue(rows["ORG-000001"]["member"])
        self.assertFalse(rows["ORG-000004"]["member"])
        self.assertIn("PIC member", self.read("directory.js"))
        self.assertIn('name="mem" value="yes"', self.read("directory.html"))           # the filter: Yes / No, from the public flag only
        self.assertIn('name="mem" value="no"', self.read("directory.html"))
        self.assertIn('"not on the public member list" is not the same as "not a member"', self.read("directory.html"))   # the caveat, as the prospects page had it
        for p in self.out.rglob("*"):
            if p.is_file() and p.suffix in {".html", ".js", ".json", ".css", ".csv"} and p.name != "directory.html":
                self.assertNotIn("not on the public member list", p.read_text(encoding="utf-8-sig"), p.name)   # never on a record page, the CSV or the data

    def test_homepage_menu_and_footer_point_to_the_directory(self):
        home = self.read("index.html")
        self.assertEqual(home.count('href="directory.html"'), 2)            # menu and browse link
        self.assertIn('action="directory.html#find" method="get"', home)
        self.assertIn('type="search" name="q"', home)
        self.assertIn("Northeast Ohio polymer companies", home)
        self.assertIn('href="directory.csv"', self.read("search.html"))

    def test_directory_csv_has_addresses_and_the_public_flag(self):
        rows = list(csv.DictReader(io.StringIO(self.read("directory.csv").lstrip("\ufeff"))))
        self.assertEqual(len(rows), len(json.loads(self.read("directory.json"))["rows"]))
        by = {(r["org_id"], r["pic18_counties"]): r for r in rows}
        self.assertEqual(by[("ORG-000001", "Summit")]["public_member_list"], "yes")
        self.assertEqual(by[("ORG-000004", "Stark")]["public_member_list"], "")
        self.assertIn("1 Main St, Akron, OH 44301", by[("ORG-000001", "Summit")]["pic18_site_addresses"])
        self.assertEqual(by[("ORG-000004", "Stark")]["pic18_site_addresses"], "Street not recorded, Canton, OH")

    def test_every_pic18_site_street_is_in_directory_csv(self):
        """Site grain: each PIC-18 active tier A-C site row's street sits in the address cell of its owner-and-county row."""
        rows = {(r["org_id"], r["pic18_counties"]): r for r in csv.DictReader(io.StringIO(self.read("directory.csv").lstrip("\ufeff")))}
        sites = build_site.pic18_active_sites(self.atlas.sites)
        self.assertEqual(len(sites), 5)
        with_street = 0
        for s in sites:
            cell = rows[(s["org_id"], s["county"])]["pic18_site_addresses"]
            if (s.get("street_address") or "").strip():
                with_street += 1
                self.assertIn(s["street_address"].strip(), cell, s["site_id"])
            else:
                self.assertIn("Street not recorded", cell, s["site_id"])
        self.assertEqual(with_street, 2)                                   # SITE-000001 and SITE-000006 carry a street; the other three do not

    def test_without_javascript_the_directory_lists_every_row_on_static_county_pages(self):
        html = self.read("directory.html")
        noscript = "".join(re.findall(r"<noscript>(.*?)</noscript>", html, re.S))   # the shell adds a style-only one for the phone menu
        self.assertIn('href="directory.csv"', noscript)
        self.assertIn('href="directory/summit.html"', noscript)
        self.assertIn('<div id="dfind" hidden>', html)                     # search and filters stay hidden until the script runs
        self.assertNotIn("Loading the list", html)                         # the status text is the script's, not the page's
        seen = []
        for f in sorted((self.out / "directory").glob("*.html")):
            page = f.read_text(encoding="utf-8")
            rows = re.findall(r'<tr><th scope="row"><a href="../orgs/(ORG-\d+)\.html">', page)
            self.assertLessEqual(len(rows), 50, f.name)
            seen += [(r, f.stem) for r in rows]
        self.assertEqual(len(seen), len(json.loads(self.read("directory.json"))["rows"]))   # every row, once
        summit = self.read("directory/summit.html")
        self.assertIn("1 Main St, Akron, OH 44301", summit)
        self.assertIn('<span class="badge">PIC member</span>', summit)
        self.assertIn('href="../directory.html"', summit)

    def test_county_index_a_to_c_column_sums_to_the_headline(self):
        idx = self.read("counties/index.html")
        total = re.search(r'PIC-18 total</th><td></td><td class="num"><strong>([\d,]+)</strong>', idx)
        self.assertIsNotNone(total)
        self.assertEqual(int(total.group(1).replace(",", "")), len(build_site.pic18_active_sites(self.atlas.sites)))
        home = self.read("index.html")
        card = re.search(r'<div class="big">([\d,]+)</div><div class="unit">PIC-18 county site rows', home)
        self.assertEqual(card.group(1), total.group(1))
        self.assertIn("tiers A-C (headline basis)", idx)

    def test_county_pages_have_process_and_band_tables_with_unknown(self):
        stark = self.read("counties/stark.html")
        self.assertIn("Stark County site rows by process (Ohio; operating status active; tiers A-C)", stark)
        self.assertIn("Unknown (no process recorded on the site row)", stark)
        self.assertIn("Stark County site rows by employee band", stark)
        medina = self.read("counties/medina.html")
        self.assertRegex(medina, r"Unknown \(no site band and no parent band\)</th>.*?<strong>|data-sort=\"1\">1</td>")
        portage = self.read("counties/portage.html")
        self.assertRegex(portage, r'<th scope="row">100-249</th><td class="num">0</td><td class="num">1</td><td class="num">1</td>')

    def test_profile_maps_need_both_coordinates_on_the_same_nonclosed_site(self):
        geo = dict(latitude="41", longitude="-81", operating_status="unknown")
        for rows in ([], [dict(geo, operating_status="closed")], [dict(geo, longitude="bad")],
                     [dict(geo, latitude=None), dict(geo, longitude="")]):
            html = build_site.explore_links("ORG-000001", "active", rows)
            self.assertNotIn("map.html", html)
            self.assertIn("index.html#ORG-000001", html)
        self.assertIn("map.html#ORG-000501", build_site.explore_links("ORG-000501", "active", [geo]))
        for status in ("closed", "merged", "acquired"):
            self.assertEqual(build_site.explore_links("ORG-000001", status, [geo]), "")

    def test_profile_links_do_not_join_websites_or_publish_ambiguous_targets(self):
        urls = ["https://a.example", "https://b.example"]
        links = build_site.ext_link(" ; ".join(urls))
        self.assertEqual(re.findall('href="([^"]+)"', links), urls)
        for val in [" ".join(urls), "https://a.example ; https://b.example/%40", "https://a.example/%40"]:
            self.assertNotIn("href", build_site.ext_link(val))
            self.assertNotIn("%40", build_site.ext_link(val))

    def test_profile_evidence_urls_split_only_after_public_entry_checks(self):
        left = "https://a.example/site;lang=en?x=1&y=2"
        right = "https://b.example/catalog"
        def links(text):
            out = build_site.evidence_table([dict(claim_type="scope", source_ref=text)], "test")
            self.assertNotIn("PROSE", out)
            return re.findall('href="([^"]+)"', out)

        self.assertEqual(links(f"PROSE {left};{right};{left}"), [build_site.esc(left), right])
        for private in ("CRM", "staging/path", "pic-member-list", "workshop/local"):
            self.assertEqual(links(f"{private} {left};{right}"), [])
        for blocked in ("https://a.example/%2540", "https://linkedin.com/in/hidden"):
            self.assertEqual(links(f"{blocked};{right}"), [])
            self.assertEqual(links(f"{right};{blocked}"), [])

    def test_evidence_strength_is_scoped_to_the_claim(self):
        for claim, source, label, letter in (
            ("address", "government_filing", "Government filing", "A"),
            ("code", "government_filing", "Government filing", "B"),
            ("activity", "press", "News or trade press", "B"),
            ("scope", "own_site", "Company&#x27;s own site", "B"),
            ("address", "own_site", "Company&#x27;s own site", "C"),
            ("existence", "registry", "Registry record", "U"),
            ("offers_line_from", "own_site", "Company&#x27;s own site", "U"),
        ):
            with self.subTest(claim=claim, source=source, letter=letter):
                row = dict(claim_type=claim, source_class=source, tier_effect="supports_" + letter)
                table = build_site.evidence_table([row], "test")
                self.assertIn(f"<td>{label}</td><td>Tier {letter} for this claim</td>", table)

    def test_profile_contradiction_is_claim_specific(self):
        row = dict(claim_type="scope", source_class="own_site", tier_effect="contradicts")
        out = build_site.evidence_table([row], "test")
        self.assertIn("<td>Polymer scope</td><td>Company&#x27;s own site</td><td>Contradicts this claim</td>", out)
        self.assertNotIn("Contradicts the record", out)

    def test_profile_air_permits(self):
        # Use the immutable filing witnesses, including both historical citation formats.
        with (build_site.ROOT / "data/evidence_sites_OH.csv").open(encoding="utf-8-sig", newline="") as f:
            rows = {r["evidence_id"]: r for r in csv.DictReader(f) if r["source_ref"].startswith("Ohio EPA Air Services")}
        with (build_site.ROOT / "data/sites_OH.csv").open(encoding="utf-8-sig", newline="") as f:
            sites = {s["site_id"]: s for s in csv.DictReader(f)}
        pilot = rows["EVD-483452"]
        site = sites[pilot["record_id"]]

        def render(r, s=site):
            return build_site.evidence_table([r], "test", site=s)

        # Check the complete table, including the caption and everything outside the row.
        for eid, row in rows.items():
            with self.subTest(eid=eid):
                doc, permit = re.search(r"eDocument ([0-9]+), permit (P[0-9]+),", row["source_ref"]).groups()
                kind, pages, premises = re.search(
                    r"(process|material) PDF (pp?\. [0-9]+(?: and [0-9]+)?), premises PDF p\. ([0-9]+)",
                    row["source_ref"]).groups()
                label = kind.capitalize() + " in filing" + (" · Pilot unit only" if eid == "EVD-483452" else "")
                url = "https://h14221.hylandcloudgov.com/publicportal/ViewDocument.aspx?docid=" + doc
                out = render(row, sites[row["record_id"]])
                self.assertEqual(re.findall(r'href="([^"]*)"', out), [url])
                self.assertEqual(out, (
                    '<div class="table-wrap" role="region" aria-label="test" tabindex="0">'
                    '<table data-nocsv><caption>test</caption><thead><tr><th scope="col">Claim</th>'
                    '<th scope="col">Source class</th><th scope="col">Strength</th><th scope="col">Observed</th>'
                    '<th scope="col">Source</th></tr></thead><tbody>'
                    f'<tr><td>{label}</td><td>Government filing</td><td>Tier {row["tier_effect"][-1]} for this claim</td>'
                    f'<td>{row["observed_date"]}</td><td><a href="{url}" rel="noopener nofollow">'
                    f'Ohio EPA permit {permit} · eDocument {doc}</a> · PDF {pages} · Premises p. {premises}'
                    '</td></tr></tbody></table></div>'))

        for eid, doc, permit, pages, label in (
            ("EVD-483452", "3915322", "P0138488", "p. 16", "Material in filing · Pilot unit only"),
            ("EVD-483099", "4023003", "P0138283", "p. 26", "Process in filing"),
            ("EVD-483334", "4359369", "P0139216", "p. 4", "Process in filing"),
            ("EVD-483397", "4238201", "P0140443", "p. 25", "Process in filing"),
            ("EVD-483398", "1583652", "P0130064", "pp. 7 and 19", "Material in filing"),
        ):
            row = rows[eid]
            out = render(row, sites[row["record_id"]])
            self.assertIn(f"<td>{label}</td>", out)
            self.assertIn(f'href="https://h14221.hylandcloudgov.com/publicportal/ViewDocument.aspx?docid={doc}"', out)
            self.assertIn("Ohio EPA permit " + permit, out)
            self.assertIn("PDF " + pages, out)
            self.assertIn(row["observed_date"], out)
            self.assertIn("<table data-nocsv>", out)
            for hidden in ("Does the work", row["source_ref"], row["claim_detail"], eid, "quote:", "excerpt:"):
                self.assertNotIn(hidden, out)

        ref = pilot["source_ref"]
        bad = [dict(pilot, source_ref=x) for x in (
            ref.replace("3915322", "4359369"), ref.replace("P0138488", "P0138489"),
            ref.replace("16", "19"), ref.replace("2025", "2024"), ref.replace(", issued 2025-11-25", ""),
            "https://invalid.example/", ref + "; https://invalid.example/", "CRM " + ref, ref + "<script>", ref + "\n")]
        bad.append(dict(pilot, evidence_id="EVD-999999", source_ref=ref + "; https://invalid.example/"))
        for key, value in (("source_class", "own_site"), ("record_table", "organizations"),
                           ("record_id", "SITE-002130"), ("evidence_id", "EVD-483099"),
                           ("tier_effect", "contradicts"), ("observed_date", ""), ("claim_type", "activity"),
                           ("claim_detail", pilot["claim_detail"].replace("P005", "P028"))):
            bad.append(dict(pilot, **{key: value}))
        for r in bad:
            out = render(r)
            self.assertNotIn("href=", out)
            self.assertNotIn("Pilot unit", out)
            self.assertNotIn("<script>", out)
        self.assertNotIn("href=", render(pilot, None))
        self.assertNotIn("href=", render(pilot, dict(site, org_id="ORG-000001")))
        self.assertNotIn("href=", render(pilot, dict(site, materials="epoxy")))
        self.assertNotIn("href=", render(pilot, dict(site, street_address="another site")))
        for eid in ("EVD-483099", "EVD-483334"):
            row = rows[eid]
            changed = dict(row, observed_date="2025-11-25")
            self.assertNotIn("href=", render(changed, sites[row["record_id"]]))
        a = copy.deepcopy(self.atlas)
        key = ("sites", site["site_id"])
        org = {"org_id": site["org_id"]}
        for witnesses, count in [([pilot], 1), ([], 0), ([pilot, pilot], 0), ([bad[-1]], 0)]:
            a.evidence[key] = witnesses
            self.assertEqual(build_site.org_field_html(a, org, [site], "materials").count("Pilot unit only"), count)
            self.assertEqual(build_site.site_article(dict(site, _ring="1", _ring_inherited=False), a).count("Pilot unit only"), 2 * count)

    def test_profile_office_agreement(self):
        sid, oid, eid = "SITE-000155", "ORG-000155", "EVD-483459"
        url = ("https://www.eaton.com/ca/en-gb/company/policies-and-statements/"
               "eatons-global-ecommerce-trading-partner-agreement.html")
        archive = "https://web.archive.org/web/20261122023333/" + url
        site = dict(site_id=sid, org_id=oid, street_address="1000 Eaton Blvd", city="Beachwood", state="OH",
                    zip="44122", site_type="hq_only", operating_status="active", sources=url, _ring="4", _ring_inherited=False)
        row = dict(evidence_id=eid, record_table="sites", record_id=sid, claim_type="address", address_role="physical",
                   source_class="own_site", tier_effect="supports_C", observed_date="2026-12-12", source_ref=url,
                   claim_detail="Physical office street and ZIP5 in the August 2022 agreement via Wayback capture "
                                "2026-11-22, no later occupancy claim; quote: Eaton Corporation, an Ohio corporation "
                                "with offices at 1000 Eaton Blvd, Beachwood, OH 44122, USA")
        link = (eid, "2026-11-22", archive)

        def render(s=site, rows=(row,), links=(link,), name="Eaton Corporation"):
            con = sqlite3.connect(":memory:")
            self.addCleanup(con.close)
            con.execute("CREATE TABLE archive_links (evidence_id, captured_at, archive_ref)")
            con.executemany("INSERT INTO archive_links VALUES (?,?,?)", links)
            a = build_site.Atlas(con)
            a.orgs[oid] = dict(org_id=oid, legal_name=name)
            a.evidence["sites", sid] = rows
            return build_site.site_article(s, a)

        out = render()
        limit = "August 2022 agreement. Later occupancy unconfirmed."
        self.assertIn("1000 Eaton Blvd, Beachwood, OH 44122<br>" + limit + "</dd>", out)
        self.assertIn("<td>Office address · " + limit + "</td>", out)
        self.assertIn('<td>2026-12-12</td>', out)
        self.assertIn('>Archived Nov 22, 2026</a>', out)
        self.assertEqual(re.findall(r'href="([^"]+)"', out), ["#" + sid, archive, url])
        self.assertNotIn("quote:", out)
        self.assertEqual(out.count(limit), 2)

        def neutral(**change):
            with self.subTest(change=change):
                self.assertNotRegex(render(**change), r"August 2022|Later occupancy|web\.archive\.org")

        for delta in (dict(org_id="ORG-000156"), dict(zip="44100"), dict(street_address=""), dict(sources=""),
                      dict(site_type="plant"), dict(city="Cleveland"), dict(state="PA")):
            neutral(s=dict(site, **delta))
        for delta in (dict(evidence_id="EVD-425145"), dict(record_id="SITE-000156"), dict(address_role="mailing"),
                      dict(claim_detail=row["claim_detail"] + " amended"), dict(source_ref=url + "?other"),
                      dict(observed_date="2026-11-22"), dict(tier_effect="supports_B"), dict(source_class="directory")):
            neutral(rows=[dict(row, **delta)])
        for links in ([], [link, link], [("EVD-425145", *link[1:])], [(eid, "2026-11-23", archive)],
                      [(*link[:2], archive + "?other")]):
            neutral(links=links)
        neutral(name="Another owner")
        neutral(rows=[])
        neutral(rows=[row, row])
        neutral(rows=[row, dict(row, evidence_id="EVD-000001")])

    def test_profile_address_correction(self):
        citation = "OSHA ITA Form 300A CY2024; ITA record id 12345; filing year 2024"
        site = dict(site_id="SITE-900001", site_name="Test Works", street_address="12 Mill Road",
                    city="Testville", state="OH", zip="44000", sources=citation,
                    notes="Street corrected 2026-12-12. EVD-900002 places Test Works at 12 Mill Road in CY2024. "
                          "EVD-900001 gave 10 without identifying this establishment. Current occupancy remains unverified.")
        old = dict(record_table="sites", record_id=site["site_id"], evidence_id="EVD-900001", claim_type="address",
                   claim_detail="street_address 10 Mill Road, Testville, OH 44000", address_role=None,
                   source_class="own_site", tier_effect="supports_A", observed_date="2026-11-14",
                   source_ref="https://old.example/", notes="<private>")
        new = dict(old, evidence_id="EVD-900002", address_role="physical", observed_date="2024-12-31",
                   source_class="government_filing", tier_effect="supports_B", source_ref=citation + "; https://new.example/",
                   claim_detail="street_address 12 Mill Road for CY2024, correcting the 10 attribution in EVD-900001; "
                                "quote: Test Works, 12 Mill Road, Testville, OH 44000")

        def render(*rows, **changes):
            return build_site.evidence_table(rows, "test", site=dict(site, **changes))

        out = render(old, new)
        self.assertEqual(out, render(new, old))
        self.assertIn("<table data-nocsv>", out)
        self.assertEqual(re.findall(r"<tr><td>(.*?)</td>", out),
                         ["Address · Current basis · EVD-900002", "Address · Superseded · EVD-900001"])
        self.assertEqual(re.findall('href="([^"]+)"', out), ["https://new.example/", old["source_ref"]])
        for hidden in ("Test Works", "Mill Road", "quote:", "private", "Street corrected"):
            self.assertNotIn(hidden, out)

        def neutral(table):
            self.assertNotIn("Current basis", table)
            self.assertNotIn("Superseded", table)

        for rows in ([old], [new], [old, new, old], [new, old, dict(old, claim_type="code")],
                     [old, dict(new, address_role="mailing")], [dict(old, address_role="agent"), new],
                     [dict(old, claim_detail=old["claim_detail"].replace("10", "14")), new]):
            neutral(render(*rows))
        for change in (dict(record_table="organizations"), dict(record_id="SITE-900002"),
                       dict(tier_effect="contradicts"), dict(evidence_id="EVD-900003")):
            neutral(render(old, dict(new, **change)))
            neutral(render(dict(old, **change), new))
        for wrong in ("EVD-900003", "EVD-900001<script>"):
            bad = render(old, dict(new, claim_detail=new["claim_detail"].replace("EVD-900001", wrong)))
            neutral(bad)
            self.assertNotIn("<script>", bad)
        neutral(render(old, new, street_address="14 Mill Road"))
        neutral(render(old, new, site_name="Another Works"))
        neutral(render(old, new, sources=citation.replace("12345", "98765")))
        neutral(render(old, dict(new, source_ref=old["source_ref"])))
        neutral(render(old, new, notes=""))
        neutral(render(old, new, notes=site["notes"].replace("900002", "900099")))
        neutral(render(old, dict(new, evidence_id=old["evidence_id"])))
        neutral(render(old, dict(new, claim_detail=new["claim_detail"].replace("quote: Test", "quote: Other"))))
        neutral(build_site.evidence_table([old, new], "owner"))

    def test_profile_site_band_history_requires_exact_qualified_witnesses(self):
        a = copy.deepcopy(self.atlas)
        note = ("Current BAND-SOURCE: employee_band_site=50-99 from OSHA ITA Form 300A, "
                "2019-12-31 (government_filing). Witness EVD-900001. Supersedes EVD-900002 dated 2019-08-07.")
        site = dict(site_id="SITE-000005", org_id="ORG-000004", employee_band_site="50-99", notes=note)
        now = dict(evidence_id="EVD-900001", record_table="sites", record_id=site["site_id"], claim_type="size_band",
                   tier_effect="supports_B", source_class="government_filing", observed_date="2019-12-31",
                   claim_detail="employee_band_site=50-99; OSHA ITA Form 300A, filing year 2019; quote: PRIVATE",
                   source_ref="OSHA ITA Form 300A; ITA record id 1; filing year 2019; raw/private")
        old = dict(now, evidence_id="EVD-900002", observed_date="2026-11-01", source_ref="https://old.example",
                   claim_detail="employee_band_site=100-249: OSHA inspection 1 opened 2019-08-07: PRIVATE")

        def render(*rows, **changes):
            a.evidence["sites", site["site_id"]] = list(rows)
            return build_site.site_evidence(a, dict(site, **changes))

        current = "Size band · Current basis · 50-99 · EVD-900001"
        previous = "Size band · Superseded · 100-249 · EVD-900002"
        out = render(old, now)
        self.assertIn(current, out)
        self.assertIn(previous, out)
        self.assertLess(out.index(current), out.index(previous))
        for kept in ("2019-12-31", "2019-08-07", "2026-11-01", 'href="https://old.example"'):
            self.assertIn(kept, out)
        for hidden in ("PRIVATE", "raw/", "BAND-SOURCE", "data-nocsv"):
            self.assertNotIn(hidden, out)
        self.assertIn(current, render(now, notes=note.split(" Supersedes")[0]))
        same = dict(old, claim_detail=old["claim_detail"].replace("100-249", "50-99"))
        history = ("Historical (superseded) BAND-SOURCE: employee_band_site=50-99 from OSHA inspection record, "
                   "opened 2019-08-07 (government_filing; band only, not a headcount). ")
        self.assertIn("Superseded · 50-99 · EVD-900002", render(same, now, notes=history + note))
        self.assertNotIn("Current basis", render(old, now, notes=history + note))
        neutral = render(old, now, notes="")
        self.assertIn("Observation · 100-249 · EVD-900002", neutral)
        self.assertIn("Observation · 50-99 · EVD-900001", neutral)
        for change in (dict(record_id="SITE-000006"), dict(record_table="organizations"),
                       dict(claim_type="address"), dict(tier_effect="contradicts"), dict(source_class="own_site"),
                       dict(source_ref=old["source_ref"]), dict(source_ref=now["source_ref"].replace("2019", "2018")),
                       dict(observed_date="2020-12-31"), dict(claim_detail="employee_band_site=52; PRIVATE"),
                       dict(claim_detail=now["claim_detail"].replace("_site", "_ohio"))):
            self.assertNotIn("Current basis", render(old, dict(now, **change)), change)
        for html in (neutral, render(old), render(now), render(old, old, now),
                     render(dict(old, record_id="SITE-000006"), now), render(dict(old, observed_date=None), now),
                     render(old, now, employee_band_site="100-249"),
                     render(old, now, notes=note.replace("2019-08-07", "2019-01-01")),
                     render(old, now, notes=note.replace("900002", "900001")),
                     render(old, now, notes=note.replace("900001", "900002").replace("900002 dated", "900001 dated")),
                     render(old, now, notes=note + " " + note)):
            self.assertNotIn("Current basis", html)
            self.assertNotIn("Superseded", html)
        ppp = dict(old, claim_detail="employee_band_site=10-49; historical 2020 borrower-reported employment "
                   "figure, JobsReported=27, band only; quote: PRIVATE", observed_date="2020-01-01")
        historical = render(ppp, notes="")
        self.assertIn("Historical · 10-49 · EVD-900002", historical)
        self.assertNotIn("JobsReported", historical)

    def test_profile_dispute_belongs_to_the_specific_site_and_value(self):
        site = dict(self.atlas.sites[0], site_id="SITE-000545", ring_primary="1", _ring="1",
                    _ring_inherited=False, naics_primary="326199", naics_primary_source_type="researcher_inferred")
        def render(**changes):
            return build_site.site_article(dict(site, **changes), self.atlas)

        self.assertIn("Code questioned on 2026-12-11", render())
        for sid in ("019018", "014003", "016017", "016401", "016410"):
            body = render(site_id="SITE-" + sid)
            self.assertIn("Questioned on 2026-11-06", body)
            self.assertNotIn("Code questioned", body)
        self.assertNotIn("question", render(site_id="SITE-000546"))
        self.assertNotIn("Questioned on", render(ring_primary="3", _ring="3"))
        self.assertNotIn("Questioned on", render(ring_primary="", _ring_inherited=True))
        self.assertNotIn("Code questioned", render(naics_primary=""))
        self.assertNotIn("Code questioned", render(naics_primary="326111"))
        self.assertNotIn("Code questioned", render(naics_primary_source_type="government_filing"))

    def test_profile_gap_does_not_borrow_owner_or_sibling_claims(self):
        site = dict(site_id="SITE-999999", org_id="ORG-000001", sources="CRM https://hidden.invalid; https://a.example")
        gap = build_site.site_evidence(self.atlas, site)
        self.assertIn("No site claims recorded", gap)
        self.assertIn('href="#evidence">Owner evidence', gap)
        self.assertIn("https://a.example", gap)
        self.assertIn("1 source entry left out", gap)
        self.assertNotIn("hidden.invalid", gap)
        self.assertNotIn("<table", gap)
        empty = build_site.site_evidence(self.atlas, dict(site, org_id="ORG-000003", sources=None))
        self.assertIn("or its owner", empty)
        self.assertIn('href="#evidence">Owner sources', empty)
        self.assertIn("No source link recorded", empty)
        a = copy.deepcopy(self.atlas)
        a.evidence["organizations", site["org_id"]] = [dict(claim_type="offers_line_from")]
        offers = build_site.site_evidence(a, site)
        self.assertIn("The owner only has product line claims.", offers)
        self.assertIn('href="#evidence">Owner evidence', offers)
        self.assertNotIn("only has product line claims", gap)

    def test_org_page_shows_structured_evidence_only(self):
        org = self.read("orgs/ORG-000001.html")
        self.assertIn('id="evidence">Evidence (4 rows for this organization; 1 more row listed with its sites above)', org)
        for col in ("Claim", "Source class", "Strength", "Observed", "Source"):
            self.assertIn(f'<th scope="col">{col}</th>', org)
        self.assertIn("<td>Exists</td>", org)                               # claim type, not claim text
        self.assertIn("Company&#x27;s own site", org)
        self.assertIn("<td>Tier A for this claim</td>", org)
        self.assertIn('<a href="https://example.com/about" rel="noopener nofollow">https://example.com/about</a>', org)
        self.assertIn('<a href="https://example.org/directory"', org)
        self.assertIn("<td>2026-10-30</td>", org)
        for hidden in ("(own site, accessed", "linkedin.com", "lane_Z99", "PRIVATE-NOTE-XYZ", "staging", "Atlas verification wave"):
            self.assertNotIn(hidden, org)
        self.assertIn("<td>&mdash;</td>", org)                              # EVD-4 cites no link: nothing is printed instead
        self.assertIn("Roster list (a lead, not proof)", self.read("orgs/ORG-000004.html"))
        ob = self.read("orgs/ORG-000003.html")
        self.assertIn("No claim-level evidence rows are recorded", ob)       # falls back to source links
        self.assertIn('href="https://example.org/k"', ob)
        self.assertNotIn("Directory https", ob)

    def test_no_evidence_claim_text_on_any_generated_page_or_csv(self):
        details = [r["claim_detail"] for rows in self.atlas.evidence.values() for r in rows]
        self.assertGreaterEqual(len(details), 6)
        texts = [p.read_text(encoding="utf-8") for p in list(self.out.rglob("*.html")) + [self.out / "directory.csv", self.out / "directory.json"]]
        for d in details:
            for t in texts:
                self.assertNotIn(d, t)
                self.assertNotIn(build_site.esc(d), t)
        for private in ("Jane Roe", "John Poe", "sales.rep@example.com", "330-555-0142", "Akron plant exists", "Freeze"):
            for t in texts:
                self.assertNotIn(private, t)

    def test_directory_evidence_count_matches_the_page(self):
        by = {r["id"]: r["evidence"] for r in build_site.directory_rows(self.atlas)}
        self.assertEqual(by["ORG-000001"], 4 + 1)                           # four org rows + one site row
        self.assertEqual(by["ORG-000004"], 1)

    def test_street_map_and_graph_default_to_pic18(self):
        sites = json.loads(self.read("sites.json"))
        self.assertEqual(sites["cols"][6], "st")
        self.assertEqual(sites["cols"][11], "co")
        self.assertRegex(self.read("map.html"), r'id="f-pic18" checked data-counties="Ashland,Ashtabula,')
        self.assertIn("picOnly", self.read("map.js"))


class DirectoryCompaniesTest(unittest.TestCase):
    """ATLAS-40 first-user fixes: counts are companies (distinct organizations), the member filter, old ?member=no links."""

    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        tmp = Path(cls.tmp.name)
        make_directory_db(tmp / "f.db")
        con = sqlite3.connect(tmp / "f.db")
        cols = ["site_id", "org_id", "site_name", "city", "state", "county", "ring_primary", "processes", "operating_status", "verification_tier", "country"]
        con.execute(f"INSERT INTO sites ({','.join(cols)}) VALUES ({','.join('?' * len(cols))})",
                    ["SITE-000099", "ORG-000004", "Stark Molders - Akron", "Akron", "OH", "Summit", "1", "extrusion", "active", "A", "US"])
        con.commit()
        con.close()
        cls.out = tmp / "site"
        build_site.build_site(tmp / "f.db", cls.out, None, repo_url="https://example.com/repo",
                              git={"sha": "abc1234", "date": "2026-11-01", "dirty": False}, today="2026-11-01")
        cls.rows = json.loads((cls.out / "directory.json").read_text(encoding="utf-8"))["rows"]
        cls.html = (cls.out / "directory.html").read_text(encoding="utf-8")
        cls.js = (cls.out / "directory.js").read_text(encoding="utf-8")

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def option(self, facet, value):
        m = re.search(rf'name="{facet}" value="{value}"> <span class="t">[^<]*</span> <span class="n">(\d+)</span>', self.html)
        self.assertIsNotNone(m, f"{facet}={value}")
        return int(m.group(1))

    def test_an_owner_in_two_counties_is_two_rows_and_one_company(self):
        ids = [r["id"] for r in self.rows]
        self.assertEqual(ids.count("ORG-000004"), 2)
        self.assertGreater(len(ids), len(set(ids)))
        with_ext = {r["id"] for r in self.rows if "extrusion" in r["tok"]["proc"]}
        self.assertIn("ORG-000004", with_ext)
        self.assertEqual(self.option("proc", "extrusion"), len(with_ext))                 # counted once, not once per county row
        ring1_rows = [r for r in self.rows if "1" in r["tok"]["ring"]]
        self.assertEqual(self.option("ring", "1"), len({r["id"] for r in ring1_rows}))   # ORG-000004 has a ring-1 row in each county
        self.assertLess(self.option("ring", "1"), len(ring1_rows))
        self.assertEqual(self.option("co", "Summit"), len({r["id"] for r in self.rows if r["co"] == "Summit"}))

    def test_member_filter_is_the_public_flag_and_its_caveat_is_on_the_page(self):
        by = {r["id"]: r for r in self.rows}
        self.assertTrue(by["ORG-000001"]["member"])
        self.assertFalse(by["ORG-000004"]["member"])
        self.assertTrue(all("mem" not in r["tok"] for r in self.rows))                       # the data file carries no member token, least of all "no"
        self.assertIn("r.tok.mem = [r.member ? 'yes' : 'no']", self.js)                      # the filter derives from the public badge flag in the page script
        self.assertEqual(self.option("mem", "yes") + self.option("mem", "no"), len(set(by)))   # every company is one or the other, once
        self.assertIn('<div class="banner note">', self.html)
        self.assertIn('is not the same as "not a member"', self.html)
        self.assertIn("mem: 'member'", self.js)                                              # ?member=no (an old prospects link) applies the filter
        self.assertIn("location.replace('directory.html' + location.search", (self.out / "prospects.js").read_text(encoding="utf-8"))

    def test_status_line_names_companies_then_rows(self):
        self.assertIn("' companies ('", self.js)
        self.assertIn("', one per owner and county).'", self.js)
        self.assertNotIn("rows (one per owner and county).'", self.js.replace(", one per owner and county).'", ""))   # the old row-only line is gone
        self.assertIn("Counts are companies.", self.html)
        self.assertIn("var lost = Object.keys(counts[f]['_'] || {}).filter(function (id) { return !companies[id]; }).length;", self.js)   # left out = no row on the list
        self.assertIn("' with unknown ' + NAME[f] + ' in at least one county'", self.js)
        self.assertIn("Unknown in at least one county (nothing recorded)", self.html)
        self.assertIn("Every filter except the member flag", self.html)
        self.assertIn('A row with the "PIC member" badge is on the public member list. A row without it is not marked either way', self.html)
        self.assertNotIn('is marked "on the public member list" or', self.html)                # the list shows a badge for Yes only; help must not promise a row label for No
        doc = (Path(build_site.__file__).resolve().parent.parent / "docs" / "SITE_HOWTO.md").read_text(encoding="utf-8")
        self.assertIn("each lists its unknown count except the member flag", doc)


class RealDataHeadlineTest(unittest.TestCase):
    """The PIC-18 numbers on the built pages, recomputed from the canonical CSVs in data/ with the csv module alone
    (no builder helper, no SQLite): the headline, the county index total, the directory rows, the summary tables and two filter counts."""

    @classmethod
    def setUpClass(cls):
        root = build_site.ROOT
        subprocess.run([sys.executable, str(root / "scripts" / "build_sqlite.py")], check=True, capture_output=True, cwd=root)
        con = sqlite3.connect(f"file:{root / 'build' / 'polymer-atlas.db'}?mode=ro", uri=True)
        cls.atlas = build_site.Atlas(con)
        con.close()
        cls.ctx = build_site.Ctx(cls.atlas, build_site.load_qcew(build_site.DEFAULT_QCEW),
                                 {"sha": "test", "date": "2026-11-16", "dirty": False}, build_site.DEFAULT_REPO,
                                 "2026-11-16", "2026-11-16")
        cls.directory = build_site.directory_rows(cls.atlas)
        with tempfile.TemporaryDirectory() as tmp:
            integrity = build_site.write_index(Path(tmp) / "directory.json", build_site.directory_json(cls.directory))
        cls.directory_page = build_site.build_directory_page(cls.ctx, cls.directory, integrity)
        data = root / "data"

        def read(pattern):
            for f in sorted(data.glob(pattern)):
                with open(f, newline="", encoding="utf-8") as fh:
                    yield from csv.DictReader(fh)
        pic18 = set(build_site.PIC12)
        cls.sites = [r for r in read("sites_*.csv") if r["state"] == "OH" and r["county"] in pic18
                     and r["operating_status"] == "active" and r["verification_tier"] in ("A", "B", "C")]
        orgs = {r["org_id"]: r for r in read("organizations_*.csv")}
        orgs.update({r["org_id"]: r for r in read("ecosystem.csv")})
        by = {}
        for s in cls.sites:
            by.setdefault(s["org_id"], []).append(s)

        # SCHEMA 4.24: a value whose basis is not_found_pending_refetch is on no page, so the oracle drops it too (read from the CSV, not from the generator)
        withheld = {(r["record_table"], r["record_id"], r["field"], r["value"]) for r in read("value_basis.csv") if r["basis"] == "not_found_pending_refetch"}

        def tokens(v, table=None, rid=None, field="processes"):
            return {t.strip() for t in (v or "").split(";") if t.strip() and t.strip() != "unknown" and (table, rid, field, t.strip()) not in withheld}
        cls.eco_ids = {r["org_id"] for r in read("ecosystem.csv")}
        by_key = {}
        for s in cls.sites:
            by_key.setdefault((s["org_id"], s["county"]), []).append(s)
        cls.by_key = by_key                                                # one directory row per organization and county
        cls.summit_orgs = {o for o, c in by_key if c == "Summit"}
        cls.member_rows = {k for k in by_key if orgs[k[0]].get("pic_member") == "true"}
        cls.injection = set()
        for (o, c), ss in by_key.items():
            t = set().union(*(tokens(s["processes"], "sites", s["site_id"]) for s in ss)) or tokens(orgs[o].get("processes"), "organizations", o)   # site first, else org
            if "injection_molding" in t:
                cls.injection.add((o, c))
        cls.by_org = by

    def number(self, pattern, html):
        m = re.search(pattern, html)
        self.assertIsNotNone(m, pattern)
        return int(m.group(1).replace(",", ""))

    def test_headline_and_county_total_match_the_csvs(self):
        expected = len(self.sites)
        self.assertGreater(expected, 800)                                  # an empty read must fail, not pass
        home = build_site.build_index(self.ctx)
        self.assertEqual(self.number(r'<div class="big">([\d,]+)</div><div class="unit">PIC-18 county site rows', home), expected)
        idx = build_site.build_counties_index(self.ctx)
        self.assertEqual(self.number(r'PIC-18 total</th><td></td><td class="num"><strong>([\d,]+)</strong>', idx), expected)
        page = self.directory_page
        self.assertEqual(self.number(r"([\d,]+) such site rows", page), expected)

    def test_county_profiles_link_each_active_site_to_its_own_record(self):
        counties = {name: [] for name in build_site.PIC18}
        for path in sorted((build_site.ROOT / "data").glob("sites_*.csv")):
            with path.open(newline="", encoding="utf-8") as f:
                for row in csv.DictReader(f):
                    if row["state"] == "OH" and row["county"]:
                        counties.setdefault(row["county"], []).append(row)
        with (build_site.ROOT / "data/ecosystem.csv").open(newline="", encoding="utf-8") as f:
            for row in csv.DictReader(f):
                if row["state"] == "OH" and row["county"]:
                    counties.setdefault(row["county"], [])
        index = build_site.build_counties_index(self.ctx).split('<div class="county-names">')[1].split("</div>")[0]
        self.assertEqual(re.findall(r'<a href="([^"]+)">([^<]+)</a>', index),
                         [(c.lower().replace(" ", "-") + ".html", c) for c in sorted(counties)])
        for county, rows in counties.items():
            page = build_site.build_county_page(self.ctx, county)
            active = [r for r in rows if r["operating_status"] == "active"]
            ac = [r for r in active if r["verification_tier"] in ("A", "B", "C")]
            for label, group in [("All tiers", active), ("Tiers A–C", ac)]:
                self.assertIn(f'{label} · {len({r["org_id"] for r in group}):,} owner', page, county)
            expected = [(r["org_id"], r["site_id"]) for r in active]
            self.assertCountEqual(re.findall(r'href="../orgs/(ORG-\d+)\.html#(SITE-\d+)"', page), expected, county)

    def test_home_county_map_matches_the_site_shards(self):
        home = build_site.build_index(self.ctx)
        owners = {c: {s["org_id"] for s in self.sites if s["county"] == c} for c in build_site.PIC18}
        self.assertEqual(len(owners), 18)
        self.assertTrue(all(owners.values()))

        def check(html):
            self.assertIn('<time datetime="2026-11-16">2026-11-16</time>', html)
            self.assertIn(f'<strong>{len(self.by_org):,} owners</strong>', html)
            self.assertIn(f'<strong>{len(self.sites):,} active sites</strong>', html)
            picker = html.split('<svg class="county-map"', 1)[1].split('</svg>', 1)[0]
            self.assertEqual(picker.count('<a '), len(owners))
            listing = html.split('<details class="county-list">', 1)[1].split("</details>", 1)[0]
            self.assertEqual(re.findall(r'<a ([^>]+?) class="', picker),
                             re.findall(r'<a ([^>]+)>', listing))
            for county, ids in owners.items():
                start = (f'<a href="directory/{county.lower()}.html" data-county="{county}" '
                         f'aria-label="{county} County, {len(ids):,} owners"')
                self.assertIn(start, picker)
                shape = picker.split(start)[1].split('</a>')[0]
                self.assertEqual(shape.count('Z'), 2 if county == "Erie" else 1)
                self.assertIn(f'>{county}</text>', shape)
                self.assertRegex(shape, rf'<text class="total" [^>]+>{len(ids):,}</text>')

        check(home)
        for loss in ['2026-11-16', 'directory/summit.html', 'data-county="Erie"', 'class="total"']:
            with self.subTest(loss=loss), self.assertRaises(AssertionError):
                check(home.replace(loss, "", 1))

        prefix, svg = home.split('<svg class="county-map"', 1)
        for loss in ['directory/summit.html', 'data-county="Erie"']:
            with self.subTest(map_loss=loss), self.assertRaises(AssertionError):
                check(prefix + '<svg class="county-map"' + svg.replace(loss, "", 1))

    def test_home_county_list_displays_each_county_and_its_owner_count_in_order(self):
        owners = {c: {s["org_id"] for s in self.sites if s["county"] == c} for c in build_site.PIC18}
        self.assertEqual(len(owners), 18)
        expected = [f"{name} <b>{len(ids):,}</b>" for name, ids in sorted(owners.items())]

        def check(listing):
            self.assertEqual(re.findall(r'<a [^>]*>(.*?)</a>', listing, re.S), expected)

        listing = build_site.build_index(self.ctx).split('<details class="county-list">', 1)[1].split("</details>", 1)[0]
        check(listing)
        for wrong in (expected[0].split("<b>")[0] + "<b>0</b>", expected[1]):
            with self.subTest(wrong=wrong), self.assertRaises(AssertionError):
                check(listing.replace(expected[0], wrong, 1))

    def test_directory_rows_are_the_organizations_and_counties_of_those_sites(self):
        rows = build_site.directory_rows(self.atlas)
        self.assertEqual({r["id"] for r in rows}, set(self.by_org))
        self.assertEqual({(r["id"], r["county"]) for r in rows}, set(self.by_key))
        self.assertEqual(len(rows), len(self.by_key))
        self.assertGreater(len(self.by_key), len(self.by_org))             # some organizations have sites in two counties
        page = self.directory_page
        self.assertEqual(page.count("<tr data-"), 0)                       # at most 50 rows are ever drawn, by directory.js
        self.assertEqual(self.number(r"<p class=\"lede\">The Atlas holds ([\d,]+) owners", page), len(self.by_org))
        n_eco = len(set(self.by_org) & self.eco_ids)
        self.assertGreater(n_eco, 0)
        self.assertEqual(self.number(r"([\d,]+) organization records and", page), len(self.by_org) - n_eco)   # the unit's two parts
        self.assertEqual(self.number(r"([\d,]+) ecosystem records", page), n_eco)
        static = build_site.directory_static_pages(self.ctx, rows)       # the no-JavaScript path holds every row, 50 a page
        counts = [len(re.findall(r'<tr><th scope="row"><a href="../orgs/', h)) for h in static.values()]
        self.assertEqual(sum(counts), len(self.by_key))
        self.assertLessEqual(max(counts), 50)

    def test_directory_csv_carries_every_site_street(self):
        """Site grain: every PIC-18 site row's street, recomputed from the site CSVs, is in its owner-and-county row."""
        rows = {(r["org_id"], r["pic18_counties"]): r["pic18_site_addresses"]
                for r in csv.DictReader(io.StringIO(build_site.directory_csv(build_site.directory_rows(self.atlas), build_site.SITE_URL)))}
        streets = 0
        for s in self.sites:
            cell = rows[(s["org_id"], s["county"])]
            if s["street_address"].strip():
                streets += 1
                self.assertIn(s["street_address"].strip(), cell, s["site_id"])
            else:
                self.assertIn("Street not recorded", cell, s["site_id"])
        self.assertGreater(streets, 600)                                   # most site rows have a street; an empty read must fail

    def test_summary_tables_match_the_csvs(self):
        page = self.directory_page
        county = re.search(r"<caption>[^<]* by county</caption>.*?</table>", page, re.S).group(0)
        got = {m.group(1): (int(m.group(2).replace(",", "")), int(m.group(3).replace(",", "")))
               for m in re.finditer(r'<th scope="row"><a href="directory/[a-z]+\.html">([^<]+)</a></th><td class="num">([\d,]+)</td><td class="num">([\d,]+)</td>', county)}
        for c in {c for _, c in self.by_key}:
            orgs = {o for o, k in self.by_key if k == c}
            self.assertIn(f'<a href="directory/{c.lower()}.html">{c}</a>', county)
            self.assertEqual(got[c], (len(orgs), sum(len(ss) for (o, k), ss in self.by_key.items() if k == c)), c)
        self.assertEqual(sum(n for _, n in got.values()), len(self.sites))   # site rows add up to the headline
        self.assertEqual(sum(n for n, _ in got.values()), len(self.by_key))  # organization rows per county add up to the rows
        self.assertEqual(got["Summit"][0], len(self.summit_orgs))

    def test_filter_counts_match_the_csvs(self):
        pro = self.directory_page

        def option(facet, value):
            return self.number(rf'name="{facet}" value="{value}"> <span class="t">[^<]*</span> <span class="n">(\d+)</span>', pro)
        self.assertEqual(option("co", "Summit"), len(self.summit_orgs))
        self.assertEqual(option("proc", "injection_molding"), len({o for o, _ in self.injection}))   # companies, not owner-and-county rows
        self.assertEqual(option("mem", "yes"), len({o for o, _ in self.member_rows}))
        self.assertEqual(option("mem", "no"), len({o for o, _ in self.by_key}) - len({o for o, _ in self.member_rows}))
        self.assertGreater(len(self.injection), 20)
        self.assertGreater(len(self.member_rows), 10)
        listed = json.loads(json.dumps(build_site.directory_json(self.directory)))["rows"]
        self.assertEqual({(r["id"], r["co"]) for r in listed if r["member"]}, self.member_rows)   # the badge is the public flag

    def test_regional_trade_names_match_national_records_including_blanks(self):
        index = build_site.orgs_json(self.ctx)
        trade = index["cols"].index("trade")
        by_id = {r[0]: r[trade] for r in index["rows"]}
        for row in build_site.directory_json(self.directory)["rows"]:
            self.assertEqual(row["trade"], by_id[row["id"]], row["id"])

    def test_pages_stay_small(self):
        rows = build_site.directory_rows(self.atlas)
        self.assertLess(len(self.directory_page.encode()), 100_000)   # was 777 KB with every row inline
        self.assertLess(len(json.dumps(build_site.directory_json(rows)).encode()), 2_000_000)
        self.assertLess(len(build_site.directory_csv(rows, build_site.SITE_URL).encode()), 2_000_000)

    def test_no_evidence_claim_text_on_any_organization_page(self):
        """Free text cannot be made safe by a pattern filter (it names people): no claim_detail may reach any page."""
        checked = leaks = 0
        for table, recs, build in (("organizations", self.atlas.orgs, build_site.build_org_page),
                                   ("ecosystem", self.atlas.eco, build_site.build_eco_page)):
            for rec in recs.values():
                rows = list(self.atlas.evidence.get((table, rec["org_id"]), []))
                for s in self.atlas.sites_by_org.get(rec["org_id"], []):
                    rows += self.atlas.evidence.get(("sites", s["site_id"]), [])
                # Fields the page shows by design can repeat a claim: an address claim repeats the site address, and many
                # scope claims repeat the organization's one-line description. Short values (a code, a street) can also be a
                # shown field, so only longer claim text that is not one of those shown names or descriptions is checked.
                shown = " | ".join(str(rec.get(k) or "") for k in ("legal_name", "trade_names", "description_1line", "ultimate_parent_name"))
                shown += " | " + " | ".join(str(x.get("site_name") or "") for x in self.atlas.sites_by_org.get(rec["org_id"], []))
                details = {r["claim_detail"] for r in rows if r["claim_type"] != "address"
                           and len(r["claim_detail"] or "") >= 40 and r["claim_detail"] not in shown}
                if not details:
                    continue
                page = build(self.ctx, rec)
                checked += len(details)
                bad = [d for d in details if d in page or build_site.esc(d) in page]
                self.assertEqual(bad, [], f"claim text on the page of {rec['org_id']}")
                leaks += len(bad)
        self.assertGreater(checked, 5000)                                  # the guard really ran over the evidence
        csv_text = build_site.directory_csv(build_site.directory_rows(self.atlas), build_site.SITE_URL)
        for rows in self.atlas.evidence.values():
            for r in rows[:2]:
                if len(r["claim_detail"] or "") >= 40:
                    self.assertNotIn(r["claim_detail"], csv_text)

    def test_evidence_tables_print_urls_not_citation_prose(self):
        moved = build_site.evidence_table([dict(claim_type="scope", source_ref=build_site.OLD_PORTAL + "ViewDocument.aspx?docid=1201698")], "x")
        self.assertEqual(re.findall(r'href="([^"]*)"', moved), [build_site.PORTAL + "ViewDocument.aspx?docid=1201698"])
        self.assertNotIn("edocpub.epa.ohio.gov", moved)
        shown = 0
        for table, recs in (("organizations", self.atlas.orgs), ("ecosystem", self.atlas.eco)):
            for rec in recs.values():
                rows = self.atlas.evidence.get((table, rec["org_id"]), [])
                if not rows:
                    continue
                html = build_site.evidence_table(rows, "x")
                shown += 1
                self.assertNotRegex(html, r"@[A-Za-z0-9-]+\.[A-Za-z]")             # no email address in any cell or link
                self.assertNotRegex(html, r"linkedin\.com/(in|pub)/")
        self.assertGreater(shown, 1000)


NAV_LABELS = ["Find companies", "Map", "Counties", "Research & programs", "About the data"]
GRAPH_PAGES = ("index", "map", "events")


class ShellParser(HTMLParser):
    """What a page offers a visitor before its own content: stylesheet, skip link and its target, nav, landmarks."""

    def __init__(self):
        super().__init__()
        self.css, self.skip, self.nav, self.menu_buttons, self.landmarks, self.ids = [], [], [], 0, set(), set()
        self.scripts, self._in_nav, self._text, self.headers = [], False, None, 0

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if a.get("id"):
            self.ids.add(a["id"])
        if tag == "link" and a.get("rel") == "stylesheet":
            self.css.append(a.get("href", ""))
        if tag == "a" and "skip" in (a.get("class") or "").split():
            self.skip.append(a.get("href"))
        if tag in ("main", "footer"):
            self.landmarks.add(tag)
        if tag == "header":
            self.headers += 1
        if tag == "script" and a.get("src"):
            self.scripts.append(a["src"])
        if tag == "nav" and a.get("aria-label") == "Main":
            self._in_nav = True
        if tag == "a" and self._in_nav:
            self._text = []
        if tag == "button" and a.get("aria-expanded") is not None and a.get("aria-controls"):
            self.menu_buttons += 1

    def handle_endtag(self, tag):
        if tag == "nav":
            self._in_nav = False
        if tag == "a" and self._text is not None:
            self.nav.append(html_lib.unescape("".join(self._text)).strip())
            self._text = None

    def handle_data(self, data):
        if self._text is not None:
            self._text.append(data)


class SiteShellTest(unittest.TestCase):
    """ATLAS-40: every built HTML page, the three graph pages included, is the same site (one shell, one stylesheet)."""

    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        tmp = Path(cls.tmp.name)
        make_directory_db(tmp / "f.db")
        cls.out = tmp / "site"
        build_site.build_site(tmp / "f.db", cls.out, None, repo_url="https://example.com/repo",
                              git={"sha": "abc1234", "date": "2026-11-01", "dirty": False}, today="2026-11-01")
        scripts = Path(__file__).resolve().parent
        (cls.out / "graph").mkdir()
        for name, script in (("index", "build_graph.py"), ("map", "build_geo_graph.py"), ("events", "build_events_3d.py")):
            subprocess.run([sys.executable, str(scripts / script), "--out", str(cls.out / "graph" / f"{name}.html")],
                           check=True, capture_output=True)
        cls.pages = sorted(cls.out.rglob("*.html"))

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def parsed(self, path):
        p = ShellParser()
        p.feed(path.read_text(encoding="utf-8"))
        return p

    def test_the_inspected_set_has_every_kind_of_page(self):
        names = {str(p.relative_to(self.out)) for p in self.pages}
        for rel in ("index.html", "404.html", "prospects.html", "directory.html", "map.html", "search.html", "experts.html", "skyline.html",
                    "counties/index.html", "counties/summit.html", "orgs/ORG-000001.html", "orgs/ORG-000501.html",
                    "graph/index.html", "graph/map.html", "graph/events.html"):
            self.assertIn(rel, names)
        self.assertTrue(any(n.startswith("directory/") for n in names))

    def test_every_html_page_has_the_shared_stylesheet_skip_link_nav_main_and_footer(self):
        for path in self.pages:
            with self.subTest(page=str(path.relative_to(self.out))):
                p = self.parsed(path)
                self.assertEqual([c.rsplit("/", 1)[-1] for c in p.css],
                                 ["style.css", "leaflet.css"] if path.name == "map.html" and path.parent == self.out else ["style.css"])
                self.assertFalse([c for c in p.css if c.startswith("http")])
                self.assertEqual(p.skip, ["#main"])
                self.assertIn("main", p.ids)
                self.assertEqual(p.landmarks, {"main", "footer"})
                self.assertEqual(p.headers, 1)
                self.assertEqual(p.nav, NAV_LABELS)
                self.assertEqual(p.menu_buttons, 1)                      # phones: a Menu button, not a clipped strip
                text = path.read_text(encoding="utf-8")
                self.assertIn("directory.csv", text)                     # the footer's two takeaways, on every page
                self.assertIn("releases/latest", text)
                self.assertTrue(any(s.rsplit("/", 1)[-1] == "shell.js" for s in p.scripts))   # the button works on every page

    def test_graph_pages_carry_no_second_set_of_tokens_or_chrome(self):
        for name in GRAPH_PAGES:
            text = (self.out / "graph" / f"{name}.html").read_text(encoding="utf-8")
            with self.subTest(page=name):
                self.assertNotIn(":root", text)                           # tokens come from style.css only
                self.assertNotIn("@font-face", text)
                self.assertNotIn("claude:", text)
                self.assertRegex(text, r"(?s)<head>.*<title>.*</title>.*</head>.*<body")   # title in the head, not the body
                self.assertNotRegex(text, r"--ring[1-5x]")                # one Ring 1-5 palette: --r1..--r5

    def test_views_precede_content_on_every_page(self):
        routes = ["map.html", "graph/map.html", "graph/index.html", "graph/events.html", "skyline.html"]
        for path in self.pages:
            rel = path.relative_to(self.out).as_posix()
            root = "/" + build_site.SITE_URL.split("/", 3)[3] if rel == "404.html" else "../" * rel.count("/")
            text = path.read_text(encoding="utf-8")
            with self.subTest(page=rel):
                shell, main = text.split('<main id="main"', 1)
                self.assertEqual(shell.count('aria-label="Views"'), 1)
                views = shell.split('aria-label="Views"', 1)[1].split("</nav>", 1)[0]
                self.assertEqual(re.findall(r'<a href="([^"]+)"', views), [root + p for p in routes])
                self.assertEqual(views.count('aria-current="page"'), int(rel in routes))
                if rel in routes:
                    self.assertIn(f'href="{root}{rel}" aria-current="page"', views)
                if rel == "index.html":
                    self.assertIn('<details class="county-list">', main)
                    for route in routes:
                        self.assertNotIn(f'href="{route}"', main)

    def test_home_hero_is_static(self):
        home = (self.out / "index.html").read_text(encoding="utf-8")
        self.assertNotIn("three.min.js", home)
        self.assertNotIn('id="skyline"', home)
        self.assertIn("<h1", home)
        self.assertIn('href="skyline.html"', home)                          # the 3D view is one click away, on its own page
        sky = (self.out / "skyline.html").read_text(encoding="utf-8")
        self.assertIn("vendor/three.min.js", sky)                          # three.js loads there and nowhere else
        self.assertIn("skyline.js", sky)
        for rel in ("skyline.js", "skyline.json", "vendor/three.min.js"):
            self.assertTrue((self.out / rel).is_file(), rel)

    def test_no_one_row_plurals_on_any_built_page(self):
        bad = re.compile(r"\b1 (?:[a-z]+ )?(?:rows|sites|programs|organizations|institutions|researchers)\b(?! (?:per|in|with))", re.I)
        for path in self.pages:
            for m in bad.finditer(re.sub(r"<[^>]+>", " ", path.read_text(encoding="utf-8"))):
                self.fail(f"{path.relative_to(self.out)}: {m.group(0)!r}")
        # the case exists in this fixture, so the check above could have failed
        org = (self.out / "orgs" / "ORG-000004.html").read_text(encoding="utf-8")
        self.assertRegex(org, r"Sites \(1 site row[;)]")

    def test_no_site_row_wording_that_points_the_wrong_way(self):
        self.assertNotIn("more on its site rows below", (self.out / "orgs" / "ORG-000001.html").read_text(encoding="utf-8"))

    def test_table_toolbar_sits_above_the_table_with_count_download_and_copy_link(self):
        js = (self.out / "sortable.js").read_text(encoding="utf-8")
        for needle in ("Download these rows (CSV)", "Copy link", "tbar"):
            self.assertIn(needle, js)
        self.assertRegex(js, r"insertBefore\(bar, wrap\)")                 # above the table, not after it
        self.assertNotRegex(js, r"insertBefore\(p, wrap\.nextSibling\)")   # the old below-the-table download paragraph
        self.assertNotRegex(js, r"(?:rows|row match)[\"']\s*;?\s*$|\+ ['\"] rows['\"]")   # counts go through plural()

    def test_street_map_dots_read_the_same_ring_palette_as_the_key(self):
        js = (self.out / "map.js").read_text(encoding="utf-8")
        self.assertNotRegex(js, r"'[1-5x]'\s*:\s*'#")                      # no second hex palette for the dots
        self.assertIn("'--r' + k", js)                                     # they read --r1..--r5, --rx, the tokens the key uses
        css = (self.out / "style.css").read_text(encoding="utf-8")
        for k in "12345x":
            self.assertRegex(css, rf"--r{k}:#[0-9a-f]{{6}}")

    def test_atlas_wide_search_stays_one_click_from_find_companies_and_home(self):
        for rel in ("directory.html", "index.html"):
            self.assertIn('href="search.html"', (self.out / rel).read_text(encoding="utf-8"), rel)

    def test_toolbar_does_not_depend_on_sorting(self):
        js = (self.out / "sortable.js").read_text(encoding="utf-8")
        self.assertNotRegex(js, r"hasAttribute\('data-nosort'\)\) return")   # data-nosort removes the sort buttons only
        county = next((self.out / "directory").glob("*.html")).read_text(encoding="utf-8")
        self.assertRegex(county, r"<table data-nosort>")                   # the 50-row county pages get count, download and copy link
        self.assertNotIn("data-nocsv", county)
        self.assertIn('id="dtable" class="stack" data-nosort data-nofilter data-nocsv', (self.out / "directory.html").read_text(encoding="utf-8"))   # the list has its own toolbar

    @staticmethod
    def external_refs(text):
        """Every src/href on a script, link, img, iframe or source tag that names another host, read by an HTML parser
        (a regex is fooled by a '>' inside an earlier attribute value)."""
        found = []

        class P(HTMLParser):
            def handle_starttag(self, tag, attrs):
                if tag in ("script", "link", "img", "iframe", "source", "video", "audio", "embed", "object"):
                    for name, value in attrs:
                        v = (value or "").strip().lower()
                        if name in ("src", "href", "data", "poster", "srcset") and re.match(r"(?:https?:)?//", v):
                            found.append(f"<{tag} {name}={value}>")
        p = P()
        p.feed(text)
        p.close()
        return found

    def test_the_external_reference_check_catches_every_way_to_write_one(self):
        for sample in ('<script src="https://x.example/a.js"></script>', "<script src='https://x.example/a.js'></script>",
                       "<script src=https://x.example/a.js></script>", '<link rel="stylesheet" href="//x.example/a.css">',
                       "<img alt='' src='http://x.example/a.png'>", '<script defer SRC = "https://x.example/a.js">',
                       '<script title="Maps > Layers" src="https://example.invalid/lib.js"></script>',
                       "<script title='a > b' data-x=\"c > d\" src='//example.invalid/lib.js'></script>"):
            self.assertTrue(self.external_refs(sample), sample)
        for sample in ('<script src="shell.js"></script>', "<link rel='stylesheet' href='style.css'>", '<a href="https://github.com/x">x</a>',
                       '<script title="https://x.example" src="a.js"></script>'):
            self.assertFalse(self.external_refs(sample), sample)

    def test_no_page_or_script_asks_another_host_for_anything_but_osm_tiles(self):
        for path in self.pages:
            refs = self.external_refs(path.read_text(encoding="utf-8"))
            self.assertEqual(refs, [], str(path.relative_to(self.out)))
        js_pat = re.compile(r"""(?:fetch\(|importScripts\(|\.src\s*=|new URL\()\s*[`"']https?://""")
        for path in self.out.rglob("*.js"):
            if "vendor" in path.relative_to(self.out).parts:
                continue
            text = path.read_text(encoding="utf-8")
            for m in js_pat.finditer(text):
                self.assertIn("tile.openstreetmap.org", text[m.start():m.end() + 40], path.name)

    def test_vendored_libraries_are_published_with_license_and_checksums(self):
        for lib in build_site.VENDOR_LIBS:
            sums = (self.out / "vendor" / lib / "SHA256SUMS").read_text(encoding="utf-8")
            self.assertRegex(sums, r"registry integrity sha512-")
            self.assertTrue((self.out / "vendor" / lib / "LICENSE").is_file(), lib)

    def test_each_explorer_page_names_files_that_exist_and_holds_no_data(self):
        for name, boot, data in (("index", "graph.js", "graph.json"), ("map", "map-network.js", "map-network.json"),
                                 ("events", "trade-shows.js", "trade-shows.json")):
            path = self.out / "graph" / f"{name}.html"
            text = path.read_text(encoding="utf-8")
            with self.subTest(page=name):
                self.assertLess(len(text), 60_000)                        # the data is fetched on a big screen, never shipped to a phone
                self.assertNotRegex(text, r"<script(?![^>]*\bsrc=)[^>]*>")  # no inline script, no inline JSON
                libs = re.search(r'data-libs="([^"]*)"', text).group(1).split()
                self.assertEqual(re.search(r'data-boot="([^"]*)"', text).group(1), boot)
                for rel in [*libs, boot, data]:
                    self.assertTrue((path.parent / rel).is_file(), rel)   # each resolves, relative to the page
                self.assertIn('class="viz-summary"', text)                # a phone gets a summary with the ring legend
                self.assertIn("Ring 1", text)
                self.assertIn('href="../directory.html"', text)           # and the way to the company list
                self.assertIn('href="../search.html"', text)              # and to the Atlas-wide search
                self.assertNotIn("same companies", text)                  # the list is the 18 PIC counties, not every company on the graph
                self.assertIn("18 PIC counties", text)

    def test_explorer_loader_skips_phones_and_the_legend_wording(self):
        js = (self.out / "explorer.js").read_text(encoding="utf-8")
        self.assertIn("719.98", js)                                        # below 720 px: nothing is loaded
        geo = (self.out / "graph" / "map-network.js").read_text(encoding="utf-8")
        self.assertIn("if (vw < 10 || vh < 10) return;", geo)                # a hidden stage (shrunk to a phone) is not drawn
        self.assertEqual(geo.count("ctx.arc("), geo.count("Math.max(0, "))    # every arc radius is clamped at zero
        self.assertRegex(js, r"narrow\.addEventListener\('change'")        # and it loads when the window grows past 720 px (rotate, resize)
        graph = (self.out / "graph" / "graph.js").read_text(encoding="utf-8")
        self.assertNotIn("Not on the public member list", graph)           # absence from the public list is never stated (AGENTS 5.1)
        for rel in ("graph.js", "map-network.js", "trade-shows.js"):
            text = (self.out / "graph" / rel).read_text(encoding="utf-8")
            self.assertNotRegex(text, r"--ring[1-5x]")
            self.assertNotIn("producers & processors", text)               # ring names come from RINGS

    def test_every_built_script_parses(self):
        import shutil
        node = shutil.which("node")
        self.assertIsNotNone(node, "node is needed to syntax-check the built scripts")     # a missing check must not look like a pass
        scripts = [p for p in self.out.rglob("*.js") if "vendor" not in p.relative_to(self.out).parts]
        self.assertGreater(len(scripts), 10)
        for path in scripts:
            r = subprocess.run([node, "--check", str(path)], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, f"{path.relative_to(self.out)}: {r.stderr[:300]}")

    def test_phone_menu_toggles_aria_expanded(self):
        js = (self.out / "shell.js").read_text(encoding="utf-8")
        self.assertIn("aria-expanded", js)
        self.assertIn("Escape", js)

    def test_graph_pages_have_a_plain_text_route_and_a_way_back_in_the_shell(self):
        for name in GRAPH_PAGES:
            text = (self.out / "graph" / f"{name}.html").read_text(encoding="utf-8")
            with self.subTest(page=name):
                self.assertIn('<main id="main"', text)
                self.assertIn('href="../directory.html"', text)           # the company list (18 PIC counties)



def luminance(hex_color):
    c = [int(hex_color[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    c = [v / 12.92 if v <= 0.03928 else ((v + 0.055) / 1.055) ** 2.4 for v in c]
    return 0.2126 * c[0] + 0.7152 * c[1] + 0.0722 * c[2]


def contrast(a, b):
    la, lb = sorted((luminance(a), luminance(b)), reverse=True)
    return (la + 0.05) / (lb + 0.05)


class BlockingFixesTest(unittest.TestCase):
    """ATLAS-40 PR 3: addresses where the first user looks, the accessibility failures the audit measured, readable vocabulary labels."""

    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        tmp = Path(cls.tmp.name)
        make_directory_db(tmp / "f.db")
        cls.out = tmp / "site"
        build_site.build_site(tmp / "f.db", cls.out, None, repo_url="https://example.com/repo",
                              git={"sha": "abc1234", "date": "2026-11-01", "dirty": False}, today="2026-11-01")

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def read(self, rel):
        return (self.out / rel).read_text(encoding="utf-8")

    def tokens(self, css, dark):
        block = re.search(r"@media \(prefers-color-scheme: dark\)\{\s*:root\{(.*?)\}\s*\}", css, re.S).group(1) if dark else re.search(r":root\{(.*?)\}", css, re.S).group(1)
        return dict(re.findall(r"--([a-z0-9-]+):(#[0-9a-fA-F]{6})", block))

    def test_county_sites_table_has_street_and_zip_as_recorded_never_invented(self):
        html = self.read("counties/summit.html")
        self.assertIn('<th scope="col">Street address</th><th scope="col">City</th><th scope="col">ZIP</th>', html)
        self.assertIn("<td>1 Main St</td><td>Akron</td><td>44301</td>", html)                       # the recorded street and ZIP
        self.assertEqual(html.count("<td>Street not recorded</td>"), 2)                             # the two Summit rows with no street say so

    def test_street_map_data_popup_and_list_carry_the_address(self):
        data = json.loads(self.read("sites.json"))
        self.assertEqual(data["cols"][-2:], ["street", "zip"])
        by = {r[0]: r for r in data["rows"]}
        self.assertEqual(by["SITE-000001"][-2:], ["1 Main St", "44301"])
        self.assertEqual(by["SITE-000002"][-2:], ["", ""])                                          # no street recorded: empty, not guessed
        js = self.read("map.js")
        self.assertIn("'Address: '", js)
        self.assertIn("Street not recorded", js)
        self.assertIn("Show on map", js)                                                            # the keyboard route to every dot
        self.assertIn("'aria-label': 'Show on map: '", js)                                          # the accessible name starts with the visible words
        self.assertIn('id="maplist"', self.read("map.html"))

    def test_search_results_carry_the_address_of_a_single_site_organization(self):
        data = json.loads(self.read("orgs.json"))
        addr = {r[0]: r[data["cols"].index("addr")] for r in data["rows"]}
        self.assertEqual(addr["ORG-000005"], "Address: 500 Portage Rd, Ravenna, OH")
        self.assertEqual(addr["ORG-000004"], "Address: Street not recorded, Canton, OH")
        self.assertEqual(addr["ORG-000001"], "2 active site rows: addresses on its page")           # two sites: the count, not a guess at which
        self.assertEqual(addr["ORG-000002"], "")                                                    # closed: no active site row
        self.assertIn("r[C.addr]", self.read("search.js"))

    def test_search_page_does_not_steal_focus_from_the_skip_link(self):
        self.assertNotIn("autofocus", self.read("search.html"))

    def test_contrast_of_the_active_tab_and_zero_count_options_in_both_schemes(self):
        css = self.read("style.css")
        self.assertIn(".xtabs button[aria-pressed=true]{background:var(--accent);color:var(--accent-fg)}", css)
        self.assertNotRegex(css, r"label\.opt\.zero\{[^}]*opacity")
        self.assertIn("label.opt.zero{color:var(--muted)}", css)
        for dark in (False, True):
            t = self.tokens(css, dark)
            self.assertGreaterEqual(contrast(t["accent-fg"], t["accent"]), 4.5, ("active tab", dark))
            self.assertGreaterEqual(contrast(t["muted"], t["panel"]), 4.5, ("zero-count option", dark))

    def test_checkboxes_and_sort_buttons_meet_the_24px_target(self):
        css = self.read("style.css")
        self.assertIn("input[type=checkbox],input[type=radio]{width:24px;height:24px", css)
        self.assertIn(".viz input[type=checkbox]{accent-color:var(--accent);margin:0;width:24px;height:24px", css)
        self.assertRegex(css, r"th\[aria-sort\] button\.sort\{[^}]*min-height:24px")

    def test_stacked_phone_cards_take_their_hidden_sort_buttons_out_of_the_tab_order(self):
        js = self.read("sortable.js")
        self.assertRegex(js, r"tabIndex = phone\.matches && table\.classList\.contains\('stack'\) \? -1 : 0")

    def test_vocab_labels_are_schema_tokens_and_read_as_words(self):
        schema = (Path(build_site.__file__).resolve().parent.parent / "docs" / "SCHEMA.md").read_text(encoding="utf-8")
        for token in build_site.VOCAB_LABELS:
            self.assertIn(f"`{token}`", schema, token)                                              # a label for a token, never a new term
        self.assertEqual(build_site.vocab("corporation_public;llc"), "public corporation, LLC")
        self.assertEqual(build_site.vocab("automotive_unspecified"), "automotive (OEM or aftermarket not stated)")
        self.assertEqual(build_site.vocab("injection_molding;pet_petg"), "injection molding, PET / PETG")   # unmapped words and SPEC_LABELS still work

    def test_labels_show_on_the_organization_page_not_the_slug(self):
        build_site_html = self.read("orgs/ORG-000001.html")
        self.assertNotIn("corporation private", build_site_html)
        self.assertIn("private corporation", build_site_html)

    def test_directory_search_matches_street_and_city_and_keeps_the_find_fragment(self):
        js = self.read("directory.js")
        self.assertIn("r.name + ' ' + r.addr.join(' ')", js)
        self.assertIn("window.atlasUpdate(selection())", js)
        self.assertIn("selection(), location.hash", js)
        self.assertIn("var url = new URL(location.href)", self.read("shell.js"))
        self.assertIn('<label for="dq"><strong>Company, trade name or address</strong></label>', self.read("directory.html"))
        self.assertRegex(self.read("directory.html"), r'id="dq"[^>]*placeholder="Name, street, city or ZIP"')

    def test_experts_finder_has_sortable_downloadable_tables_and_one_population(self):
        js = self.read("experts.js")
        self.assertIn("window.atlasTable(t)", js)                                                   # the shared sort and toolbar on the browse table
        self.assertIn("xcsv", js)
        self.assertIn('id="xcsv"', self.read("experts.html"))
        self.assertNotIn("D.pc[", js)                                                               # the browse table counts the matched records, not all of them
        self.assertIn("window.atlasTable = function", self.read("sortable.js"))
        self.assertIn("u.set('kind', kind)", js)                                                    # Copy link holds every selection ...
        self.assertIn("u.set('view'", js)
        self.assertIn("pick('show', 'both')", js)                                                   # ... and the page reads them back

    def test_show_more_sites_keeps_keyboard_focus_and_grouped_process_labels_make_no_claim_of_both(self):
        self.assertIn("added.querySelector('a').focus()", self.read("map.js"))
        self.assertEqual(build_site.vocab("latex_dipping_foaming"), "latex dipping / foaming")   # the schema's one grouped category, not two claims
        for token in ("assembly_secondary_ops", "die_cutting_converting", "rubber_mixing_compounding", "potting_encapsulation_casting"):
            self.assertNotIn(" & ", build_site.vocab(token), token)

    def test_trade_show_space_key_leaves_focused_buttons_alone(self):
        script = (Path(build_site.__file__).resolve().parent / "build_events_3d.py").read_text(encoding="utf-8")
        self.assertIn('closest("input, select, textarea, button, a, summary, .participants")', script)

    def test_home_hero_does_not_say_all_states_for_a_count_that_includes_other_countries(self):
        home = self.read("index.html")
        self.assertNotIn("across all states", home)
        self.assertIn("all locations held, not only US states", home)



class RefuteFixesTest(unittest.TestCase):
    """ATLAS-40 PR 4: findings of the completion refute (geography labels, phone directory order, privacy filters, HOWTO claims)."""

    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        tmp = Path(cls.tmp.name)
        make_directory_db(tmp / "f.db")
        con = sqlite3.connect(tmp / "f.db")
        crm = "https://example.invalid/crm-source"
        con.execute("UPDATE organizations SET sources=? WHERE org_id='ORG-000002'", ("PIC CRM " + crm,))
        con.execute("UPDATE organizations SET sources=? WHERE org_id='ORG-000003'",
                    ("Directory https://example.org/k; CRM export https://example.invalid/crm2; staging working/x.csv",))
        con.execute("UPDATE people SET public_profile_url=?", ("https://example.invalid/profile?mail=fixture%40example.invalid",))
        con.execute("UPDATE sites SET country='CA' WHERE site_id='SITE-000006'")
        con.execute("UPDATE organizations SET description_1line=? WHERE org_id='ORG-000006'",
                    ("Designed endpoint parent (verification wave 1, lane CF adjudication s4): Fixture Co.",))
        con.execute("UPDATE organizations SET description_1line='Makes foam parts.' WHERE org_id='ORG-000005'")
        con.execute("UPDATE organizations SET website='none_found' WHERE org_id='ORG-000004'")
        con.execute("UPDATE organizations SET processes='other_specified_in_notes;extrusion' WHERE org_id='ORG-000005'")
        con.commit()
        con.close()
        cls.out = tmp / "site"
        build_site.build_site(tmp / "f.db", cls.out, None, repo_url="https://example.com/repo",
                              git={"sha": "abc1234", "date": "2026-11-01", "dirty": False}, today="2026-11-01")
        cls.crm = crm
        cls.profile = "https://example.invalid/profile?mail=fixture%40example.invalid"

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def read(self, rel):
        return (self.out / rel).read_text(encoding="utf-8")

    def test_geography_of_a_count_is_named_not_called_all_states(self):
        self.assertEqual(build_site.geo_note([{"country": "US"}, {"country": "CA"}, {"country": "GB"}]), "1 in the US, 2 elsewhere")
        for rel in ("index.html", "skyline.html"):
            self.assertNotIn("all states", self.read(rel), rel)
        home = self.read("index.html")
        self.assertRegex(home, r"Site rows by ring \(operating status active; tiers A-C; all locations held: \d+ in the US, [1-9]\d* elsewhere\)")
        self.assertRegex(self.read("skyline.html"), r"\d+ in the US, [1-9]\d* elsewhere")

    def test_directory_summary_is_a_block_that_starts_closed_on_a_phone_so_the_list_follows_the_tab_order(self):
        html = self.read("directory.html")
        self.assertIn('<details class="dsummary" id="counts" open>', html)         # open on a desktop and without JavaScript
        self.assertIn('href="#counts"', html)                                        # the way to the county counts from the top
        self.assertNotIn('href="#find"', html)                                       # no shortcut into the part that is hidden without JavaScript
        css = self.read("style.css")
        self.assertNotIn(".dpage", css)                                              # no CSS reordering: visual order is document order
        self.assertNotRegex(css, r"dsummary\{[^}]*order")
        js = self.read("directory.js")
        self.assertIn("if (summary) summary.open = false;", js)
        self.assertRegex(js, r"details\.facet'\), function \(d\) \{ d\.open = false; \}")
        self.assertLess(html.index('id="counts"'), html.index('id="dfind"'))          # document order: summary, then the finder and list

    def test_embeds_email_sees_every_encoding(self):
        for u in ("https://x.example/p?mail=a@b.example", "https://x.example/p?mail=a%40b.example", "https://x.example/p?mail=a%2540b.example"):
            self.assertTrue(build_site.embeds_email(u), u)
            self.assertIsNone(build_site.safe_href(u), u)
        self.assertFalse(build_site.embeds_email("https://x.example/people/jane-roe"))

    def test_crm_marked_sources_never_render_and_the_omitted_count_is_stated(self):
        page = self.read("orgs/ORG-000002.html")
        self.assertNotIn(self.crm, page)
        self.assertNotIn("PIC CRM", page)
        self.assertIn("1 source entry left out of this view because it refers to internal material", page)
        k = self.read("orgs/ORG-000003.html")
        self.assertIn("https://example.org/k", k)                                     # the public entry stays
        self.assertNotIn("crm2", k)
        self.assertIn("2 source entries left out of this view because they refer to internal material", k)
        for p in self.out.rglob("*.html"):
            self.assertNotIn(self.crm, p.read_text(encoding="utf-8"), p.name)

    def test_encoded_email_in_a_profile_url_is_published_nowhere(self):
        self.assertNotIn(self.profile, self.read("experts.json"))
        self.assertNotIn("fixture%40example", self.read("experts.json"))
        for p in (self.out / "orgs").glob("*.html"):
            self.assertNotIn("fixture%40example", p.read_text(encoding="utf-8"), p.name)

    def test_source_classifier_catches_routine_private_labels_and_keeps_the_public_member_list(self):
        private = ("PIC crm https://example.invalid/a", "workshop/internal/reader.csv https://example.invalid/b", "staging/x.csv https://example.invalid/c",
                   "CRM export https://example.invalid/d", "working/x.csv", "internal/notes https://example.invalid/e")
        for e in private:
            self.assertEqual(build_site.source_urls(e), [], e)
            self.assertEqual(build_site.omitted_sources(e), 1, e)
        keep = "Public PIC member list https://polymerindustrycluster.org/members; Company site https://example.com/about"
        self.assertEqual(build_site.source_urls(keep), ["https://polymerindustrycluster.org/members", "https://example.com/about"])
        self.assertEqual(build_site.omitted_sources(keep), 0)
        for ordinary in ("University course page https://example.edu/education/workshop/session.pdf",
                         "Plant page https://example.com/internal/about", "Public university workshop announcement https://example.edu/workshop", "Internal Revenue Service filing https://irs.example/f",
                         "Staging area plant page https://example.com/staging"):
            self.assertEqual(build_site.omitted_sources(ordinary), 0, ordinary)
            self.assertEqual(len(build_site.source_urls(ordinary)), 1, ordinary)
        self.assertEqual(build_site.lede("Exists only in the pic crm record."), build_site.lede("Exists only in the PIC CRM record."))
        self.assertIn("withheld", build_site.lede("Exists only in the pic crm record."))

    def test_description_with_build_wording_is_withheld_on_the_page_and_in_the_graph(self):
        leak = self.read("orgs/ORG-000006.html")
        self.assertNotIn("verification wave", leak)
        self.assertNotIn("lane CF", leak)
        self.assertIn("withheld from this view because it may refer to internal material", leak)
        ok = self.read("orgs/ORG-000005.html")
        self.assertIn('<p class="lede">Makes foam parts.</p>', ok)                        # an ordinary description still shows
        self.assertTrue(build_site.internal_wording("Designed endpoint parent (verification wave 1, lane CF adjudication s4)"))
        self.assertTrue(build_site.internal_wording("Rung 1 carried by the packet; CHANGED from wave 7"))
        self.assertFalse(build_site.internal_wording("Injection molder of automotive parts."))

    def test_source_classifier_both_directions_on_astras_six_citations(self):
        cases = [("Public university workshop announcement https://example.invalid/education/course", True),
                 ("Public PIC member list https://example.invalid/members", True),
                 ("Internal Revenue Service filing https://example.invalid/filing", True),
                 ("Staging area plant page https://example.invalid/plant", True),
                 ("workshop/internal/reader.csv https://example.invalid/private", False),
                 ("Public university course https://example.invalid/education/workshop/session.pdf", True),
                 ("AHFA workshop PDF https://www.ahfa.us/Portals/0/workshop/2024/session.pdf", True),
                 ("staging/working/x.csv", False)]
        for text, public in cases:
            self.assertEqual(build_site.omitted_sources(text), 0 if public else 1, text)
            self.assertEqual(bool(build_site.source_urls(text)), public, text)

    def test_temporary_record_ids_are_withheld_from_descriptions(self):
        for text in ("Maker of foam (NEW:MJ-07) in Ohio", "NEW:AB-123 parent"):
            self.assertTrue(build_site.internal_wording(text), text)
            self.assertIn("withheld", build_site.lede(text))
        self.assertFalse(build_site.internal_wording("Makes NEW England clam shells; ID: MJ-07"))
        import importlib.util
        spec = importlib.util.spec_from_file_location("bg", Path(build_site.__file__).resolve().parent / "build_graph.py")
        bg = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(bg)
        self.assertEqual(bg.public_description("Parent (NEW:MJ-07)"), "")

    def test_build_prose_families_are_withheld_everywhere_the_description_is_shown(self):
        import importlib.util
        spec = importlib.util.spec_from_file_location("bg", Path(build_site.__file__).resolve().parent / "build_graph.py")
        bg = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(bg)
        families = {
            "staged": ["Own site footer: 401 Milford Parkway (matches staged address)", "Staged domain still fails to resolve", "Re-derived from staged tooling"],
            "rung": ["Rung 1 (own website) carried. Own site: molding", "Rung 3 (DOL Form 5500) carried the address", "Rung 4 only; ladder rungs not reached"],
            "unchanged": ["UNCHANGED (VERIFIED B). Own site opened"],
            "browser_open": ["Own site read by browser_open: injection molding"],
            "retry": ["RETRY RECOVERED: own site now loads"],
            "requeue": ["Requeue after the timeout; maker of foam", "requeued for a second read"],
            "settling": ["Settling fact met by a dated filing", "Both settling facts obtained", "The settling primary source named in the prior fact was obtained",
                         "The settling witness is the operator's own postings", "Both settling legs now obtained"],
            "verdict": ["CHANGED (was STILL_UNCERTAIN). Own-site retry failed again", "STILL_UNCERTAIN until the filing is read"],
        }
        for family, texts in families.items():
            for text in texts:
                self.assertTrue(build_site.internal_wording(text), (family, text))
                self.assertIn("withheld", build_site.lede(text), text)
                self.assertEqual(bg.public_description(text), "", text)
                self.assertTrue(build_site.release_withheld("organizations", "description_1line", text), text)
        for ordinary in ("Anti-slip step, walkway and ladder covers", "Settling tanks and ponds for water treatment", "Changed ownership in 2019 (acquired by a family firm)", "Maker of stair treads and staircases"):
            self.assertFalse(build_site.internal_wording(ordinary), ordinary)

    def test_internal_wording_filter_is_the_blind_audit_scan(self):
        root = Path(build_site.__file__).resolve().parent.parent
        src = (root / "tasks" / "blind-audit-11-2026-11-17" / "sample.py").read_text(encoding="utf-8")
        pattern = re.search(r"^LEAK = re\.compile\((r'.*'), re\.I\)$", src, re.M).group(1)
        self.assertEqual(eval(pattern), build_site.INTERNAL_RE.pattern)                   # reused, not a second scan

    def test_raw_data_markers_are_not_shown_as_words(self):
        page = self.read("orgs/ORG-000004.html")
        self.assertNotIn("none_found", page)
        self.assertIn("No website found", page)
        five = self.read("orgs/ORG-000005.html")
        self.assertNotIn("other specified in notes", five)
        self.assertIn("other (specified in the record&#x27;s notes, which are not published)", five.replace("&#39;", "&#x27;"))
        self.assertNotIn("other specified in notes", self.read("directory.json"))

    def test_stacked_phone_headers_keep_their_names_and_their_sort_buttons_take_no_focus(self):
        css = self.read("style.css")
        self.assertNotIn("table.stack thead button.sort{display:none}", css)           # hiding the button hid the column name from screen readers
        self.assertRegex(self.read("sortable.js"), r"tabIndex = phone\.matches && table\.classList\.contains\('stack'\) \? -1 : 0")   # it just takes no focus

    def test_skyline_offers_a_real_preview_and_defers_heavy_assets_on_a_phone(self):
        html = self.read("skyline.html")
        self.assertIn('data-lib="vendor/three.min.js"', html)
        self.assertNotIn('<script src="vendor/three.min.js"', html)
        self.assertIn('<script src="skyline.js" defer', html)
        self.assertIn('id="sky-open" type="button" hidden>Open 3D', html)
        self.assertIn('<svg viewBox="-15 -20', html)
        self.assertIn('class="sky-list"', html)
        self.assertNotIn("720 px", html)
        js = self.read("skyline.js")
        self.assertIn("pointer: coarse", js)
        self.assertIn("open.addEventListener('click', load, {once: true})", js)

    def test_layout_shift_and_long_task_fixes_are_in_place(self):
        css = self.read("style.css")
        # The static directory now holds the space until the checked index arrives.
        self.assertIn("#xfallback{min-height:100vh}", css)
        self.assertIn('<div id="xfallback">', self.read("experts.html"))
        self.assertIn("#chips{min-height:5.6rem}", css)
        self.assertIn('rel="preload" href="fonts/lato-400-latin.woff2"', self.read("index.html"))
        self.assertIn("new IntersectionObserver", self.read("sortable.js"))               # pages with dozens of tables enhance them as they near the screen

    def test_howto_preview_names_every_page_that_fetches_data(self):
        doc = (Path(build_site.__file__).resolve().parent.parent / "docs" / "SITE_HOWTO.md").read_text(encoding="utf-8")
        for page in ("`directory.html`", "`experts.html`", "`skyline.html`", "`search.html`", "`map.html`"):
            self.assertIn(page, doc.split("## Preview locally")[1].split("## What is deliberately not published")[0])

    def test_skyline_controls_start_hidden_until_rendered(self):
        html = self.read("skyline.html")
        self.assertIn('<div class="sky-tools" hidden>', html)
        self.assertIn('id="sky-play">Play rotation</button>', html)
        self.assertIn('<select id="sky-area" aria-label=', html)
        self.assertIn('id="sky-detail" aria-live="polite"', html)
        self.assertIn('.sky-page [hidden]{display:none!important}', self.read("style.css"))

    def test_404_base_comes_from_the_one_site_url_constant_and_howto_says_where_it_works(self):
        from unittest.mock import patch
        with tempfile.TemporaryDirectory() as tmp:
            with patch.object(build_site, "SITE_URL", "https://example.org/atlas/"):
                build_site.build_site(Path(self.tmp.name) / "f.db", Path(tmp) / "site", None, repo_url="https://example.com/repo",
                                      git={"sha": "abc1234", "date": "2026-11-01", "dirty": False}, today="2026-11-01")
            page = (Path(tmp) / "site" / "404.html").read_text(encoding="utf-8")
        refs = re.findall(r'(?:href|src)="(/[^"]*)"', page)
        self.assertTrue(refs)
        self.assertTrue(all(r.startswith("/atlas/") for r in refs), [r for r in refs if not r.startswith("/atlas/")])   # moved with SITE_URL, nothing hardcoded
        self.assertNotIn("/polymer-atlas/", page.replace("https://example.org/atlas/", ""))
        doc = (Path(build_site.__file__).resolve().parent.parent / "docs" / "SITE_HOWTO.md").read_text(encoding="utf-8")
        self.assertIn("`404.html` takes its base from `SITE_URL`", doc)

    def test_recovery_routes_keep_the_base_and_omit_referrers_before_loading_assets(self):
        from unittest.mock import patch
        for path in ("/", "/atlas/nested/"):
            with patch.object(build_site, "SITE_URL", "https://example.org" + path):
                page = build_site.build_recovery_page(build_site.Ctx(
                    None, None, {"sha": "abc1234", "date": "2026-11-01", "dirty": False},
                    "https://example.org/repo", "2026-11-01", ""))
            for route in ("index.html", "directory.html", "search.html", "counties/index.html"):
                self.assertIn(f'href="{path}{route}"', page.split("<main", 1)[1].split("</main>", 1)[0])
            self.assertIn(f'src="{path}shell.js"', page)
        for name in ("404.html", "prospects.html"):
            self.assertIn('<meta name="referrer" content="no-referrer">', self.read(name).split("<link", 1)[0])

    def test_howto_publishing_recipes_build_the_graph_pages_and_no_claim_is_left_that_the_audit_refuted(self):
        doc = (Path(build_site.__file__).resolve().parent.parent / "docs" / "SITE_HOWTO.md").read_text(encoding="utf-8")
        self.assertNotRegex(doc, r"python3 scripts/build_site\.py\ncd build/site")
        self.assertIn("python3 scripts/build_pages.py          # the whole site", doc)
        self.assertIn("netlify deploy --dir build/pages", doc)
        for gone in ("so a phone transfers only the small page", "The only page that loads three.js;", "all links are relative, so a project sub-path works.",
                     "keeping the query string and hash (`prospects.js`, with a refresh tag for no-JavaScript)", "the script only reads"):
            self.assertNotIn(gone, doc)


class PhoneFixesTest(unittest.TestCase):
    """Owner scope 2026-12-02: the measured phone fixes. Each test runs its check on the real page, then on a copy with the defect
    planted, and the check must reject the copy."""

    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        tmp = Path(cls.tmp.name)
        make_directory_db(tmp / "f.db")
        cls.out = tmp / "site"
        build_site.build_site(tmp / "f.db", cls.out, None, repo_url="https://example.com/repo",
                              git={"sha": "abc1234", "date": "2026-11-01", "dirty": False}, today="2026-11-01")

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def read(self, rel):
        return (self.out / rel).read_text(encoding="utf-8")

    @staticmethod
    def sentences(html, cls_name="lede"):
        text = re.sub(r"<[^>]+>", "", re.search(rf'<p class="{cls_name}">(.*?)</p>', html, re.S).group(1))
        return text, len(re.findall(r"[.!?](?:\s|$)", text))

    def test_fold_marker_is_drawn_by_css_not_the_browser(self):
        def ok(css):
            return all(x in css for x in ('details.dsummary>summary::-webkit-details-marker{display:none}', "list-style:none",
                                          'details.dsummary>summary::before{content:""', "details.dsummary[open]>summary::before{transform:rotate(45deg)}"))
        css = self.read("style.css")
        self.assertTrue(ok(css))
        self.assertFalse(ok(css.replace("details.dsummary>summary::before", "details.dsummary>summary::after")))   # marker rule gone
        self.assertFalse(ok(css.replace("::-webkit-details-marker{display:none}", "::-webkit-details-marker{display:inline}")))   # WebKit's own triangle back
        self.assertIn('<details class="dsummary" id="counts" open><summary>Counts by county and ring</summary>', self.read("directory.html"))

    @staticmethod
    def swap(text, old, new):
        """A planted defect: the replace must change the text, or the plant proves nothing."""
        assert old in text, old
        return text.replace(old, new, 1)

    def test_long_pages_fold_closed_on_a_phone_and_an_anchor_opens_the_fold(self):
        js = self.read("shell.js")
        def script_ok(text):
            return all(x in text for x in ("querySelectorAll('details[data-fold]')", "max-width: 719.98px", "setFolds(false)", "setFolds(!e.matches);",
                                           "if (e.matches) window.atlasHashFolds().folds.forEach",
                                           "for (; d; d = d.parentElement && d.parentElement.closest('details')) out.push(d);",
                                           "(s && s.querySelector(':scope > details[data-fold]'))"))
        self.assertTrue(script_ok(js))
        self.assertFalse(script_ok(self.swap(js, "setFolds(false)", "setFolds(true)")))   # phones no longer start closed
        self.assertFalse(script_ok(self.swap(js, "querySelectorAll('details[data-fold]')", "querySelectorAll('details[data-nofold]')")))
        self.assertFalse(script_ok(self.swap(js, "setFolds(!e.matches);", "if (!e.matches) setFolds(true);")))   # turned back to a phone, every fold stays open
        self.assertFalse(script_ok(self.swap(js, "if (e.matches) window.atlasHashFolds()", "if (false) window.atlasHashFolds()")))   # an #anchor's fold closes with the rest
        self.assertFalse(script_ok(self.swap(js, "for (; d; d = d.parentElement && d.parentElement.closest('details')) out.push(d);", "if (d) out.push(d);")))   # only the target's own fold
        self.assertFalse(script_ok(self.swap(js, "(s && s.querySelector(':scope > details[data-fold]'))", "null")))   # #browse and #browse-h open no fold
        folds = {"counties/index.html": ("pic18", "other"), "experts.html": ("instfold",), "map.html": ("mapfilters",)}
        def page_ok(html, ids):
            return all(re.search(rf'<details class="dsummary[^"]*" id="{i}" data-fold open>', html) for i in ids)   # open without JavaScript and on desktop
        for rel, ids in folds.items():
            html = self.read(rel)
            self.assertTrue(page_ok(html, ids), rel)
            self.assertFalse(page_ok(self.swap(html, " data-fold open>", ">"), ids), rel)
        self.assertIn("var t = window.atlasHashFolds(); if (!t.folds.length) return;", self.read("sortable.js"))   # a link to anything inside a fold opens it, and the folds around that
        self.assertIn("@media (min-width:720px){details.dsummary.phone>summary{display:none}}", self.read("style.css"))   # phone-only folds show no summary beside it
        ej = self.read("experts.js")
        self.assertIn("$('instfold').open = true", ej)   # the Browse tab opens the institution fold
        def keeps(text):   # the finder keeps a fragment that targets a fold
            return "(u.toString() ? '?' + u.toString() : location.pathname) + keep" in text and "window.atlasHashFolds().folds.length ? location.hash : ''" in text
        self.assertTrue(keeps(ej))
        self.assertFalse(keeps(self.swap(ej, "location.pathname) + keep", "location.pathname)")))
        html = self.read("experts.html")
        def browse_ok(h):   # #browse and #browse-h sit beside the fold, so the fold must be the section's own child for the address to find it
            return bool(re.search(r'<section id="browse"[^>]*>\s*<h2 id="browse-h"[^>]*>[^<]*</h2>\s*<details class="dsummary phone" id="instfold" data-fold open>', h))
        self.assertTrue(browse_ok(html))
        self.assertFalse(browse_ok(self.swap(html, '<details class="dsummary phone" id="instfold"', '<div><details class="dsummary phone" id="instfold"')))
        dj = self.read("directory.js")
        self.assertIn("if (summary && location.hash === '#counts') summary.open = true;", dj)   # a link straight to #counts is not left closed by the phone rule

    def test_county_folds_keep_their_headings_in_heading_navigation(self):
        def ok(html):
            return all(f'<summary><h2>{t}</h2></summary>' in html for t in ("PIC-18 counties", "Other Ohio counties"))
        html = self.read("counties/index.html")
        self.assertTrue(ok(html))
        self.assertFalse(ok(self.swap(html, "<summary><h2>PIC-18 counties</h2></summary>", "<summary>PIC-18 counties</summary>")))
        self.assertIn("details.dsummary>summary>h2{font:inherit;margin:0;padding:0;border:0}", self.read("style.css"))   # the h2 looks like the summary text

    def test_map_caveat_is_a_closed_panel_with_one_visible_line_before_the_filters(self):
        short = "Pins are approximate (not rooftop locations)."
        def ok(html):
            m = re.search(r'<details class="dsummary note" id="coords"><summary>(.*?)</summary>(.*?)</details>', html, re.S)
            return bool(m and "approximate" in m.group(1) and len(m.group(1)) <= 60   # a short line: the browser run counts rendered lines at 390 px
                        and "interpolated from street addresses (not rooftop locations)" in " ".join(m.group(2).split())
                        and "never evidence of a site's existence" in m.group(2) and 'class="banner note"' not in html
                        and html.index('id="coords"') < html.index('<div class="filters">'))
        html = self.read("map.html")
        self.assertTrue(ok(html))
        self.assertFalse(ok(self.swap(html, 'id="coords">', 'id="coords" open>')))   # an open panel is not the closed panel
        self.assertFalse(ok(self.swap(html, short, "Pins are approximate: coordinates are reference data, interpolated from street addresses (not rooftop locations).")))   # three lines on a phone
        self.assertFalse(ok(self.swap(html, '<details class="dsummary note" id="coords">', '<div class="banner note"><details class="dsummary note" id="coords">')))

    def test_directory_opens_with_one_sentence_notes_fold_closed_below_it_and_search_before_the_notes(self):
        def ok(html):
            text, n = self.sentences(html)
            return bool(n == 1 and re.fullmatch(r"The Atlas holds [\d,]+ owners with at least one active, tier A-C site row in the 18 PIC counties\.", text)
                        and re.search(r'<p class="lede">[^<]*</p>\s*<details class="dsummary note" id="units"><summary>Units and filters</summary>.*?organization records and\n\d+ ecosystem records'
                                      r'.*?counted in each.*?</details>', html, re.S)
                        and html.index('id="dq"') < html.index('class="banner note"'))
        html = self.read("directory.html")
        self.assertTrue(ok(html))
        self.assertFalse(ok(self.swap(html, "18 PIC counties.</p>", "18 PIC counties. Each count is owners.</p>")))   # two sentences
        self.assertFalse(ok(self.swap(html, "The Atlas holds ", "")))   # no main verb
        self.assertFalse(ok(self.swap(html, "one active, tier", "one tier")))   # the filter lost "active"
        self.assertFalse(ok(self.swap(html, 'id="units">', 'id="units" open>')))   # not closed
        self.assertFalse(ok(self.swap(html, '<details class="dsummary note" id="units">', '<p>x</p><details class="dsummary note" id="units">')))   # not directly under the opening
        self.assertFalse(ok(self.swap(html, "counted in each", "counted once")))   # the note moved, it did not change
        self.assertFalse(ok(self.swap(html, '<p><label for="dq">', '<div class="banner note"></div><p><label for="dq">')))   # search after the banner

    def test_counties_index_opens_with_one_sentence_and_the_unit_notes_sit_in_a_closed_fold(self):
        def ok(html):   # the sentence states the builder's filter, ohio_counties(): Ohio site rows or ecosystem rows with a county, any status or tier
            text, n = self.sentences(html)
            return bool(n == 1 and re.fullmatch(r"County one-pagers cover the 18 PIC-18 counties and every other Ohio county with at least one site row or ecosystem organization row, of any status or tier\.", text)
                        and re.search(r'<p class="lede">[^<]*</p>\s*<details class="dsummary note" id="units"><summary>Units and filters</summary>.*?Team NEO.*?adds up to <strong>[\d,]+</strong> site rows.*?is not a zero.*?</details>', html, re.S))
        html = self.read("counties/index.html")
        self.assertTrue(ok(html))
        self.assertFalse(ok(self.swap(html, "or tier.</p>", "or tier. More follows.</p>")))
        self.assertFalse(ok(self.swap(html, "cover the", "for the")))   # no main verb
        self.assertFalse(ok(self.swap(html, " or ecosystem organization row, of any status or tier", "")))   # the filter lost its words
        self.assertFalse(ok(self.swap(html, "which is not a zero", "which is zero")))

    def test_every_page_footer_logo_keeps_its_alt_text(self):
        def ok(html):
            return bool(re.search(r'<div class="footer-brand"><img [^>]*\balt="Polymer Industry Cluster"', html))
        pages = {p.relative_to(self.out).as_posix(): p.read_text(encoding="utf-8") for p in self.out.rglob("*.html")}
        no_footer = sorted(k for k, h in pages.items() if 'class="footer-brand"' not in h)
        self.assertEqual(no_footer, [], "a page lost its footer")
        for k, h in pages.items():
            if k not in no_footer:
                self.assertTrue(ok(h), k)
        self.assertFalse(ok(self.swap(pages["index.html"], ' alt="Polymer Industry Cluster"', "")))

    def test_county_process_cells_are_one_block_of_text_and_an_empty_one_stays_empty(self):
        def cells(html):   # the Processes cell of each row of the Site rows table: its 7th <td>
            t = re.search(r"<caption>Site rows \(Ohio; this county.*?</table>", html, re.S)
            return [re.findall(r"<td>(.*?)</td>", r, re.S)[6] for r in re.findall(r"<tr><td>.*?</tr>", t.group(0), re.S)] if t else []
        def ok(c):   # a value is one span; no value is no content, which td:empty hides on a phone (a bare label would show otherwise)
            return c == "" or (c.startswith("<span>") and c.endswith("</span>") and c != "<span></span>")
        pages = {p.name: p.read_text(encoding="utf-8") for p in sorted((self.out / "counties").glob("*.html"))}
        every = [(n, c) for n, h in pages.items() for c in cells(h)]
        for n, c in every:
            self.assertTrue(ok(c), (n, c[:60]))
        full, empty = [(n, c) for n, c in every if c], [(n, c) for n, c in every if not c]
        self.assertTrue(full and empty, "the fixture needs a site row with processes and one without")
        self.assertFalse(ok(full[0][1][len("<span>"):-len("</span>")]))   # a bare value is a flex row on a phone
        self.assertFalse(ok("<span></span>"))   # an empty span shows a bare label

    def test_footer_links_the_evidence_room_and_pic_open_once_each(self):
        def ok(html):
            return all(html.count(f'href="{u}"') == 1 for u in (build_site.EVIDENCE_ROOM_URL, build_site.PIC_OPEN_URL))
        self.assertEqual(build_site.EVIDENCE_ROOM_URL, "https://polymerindustrycluster.github.io/evidence-room/")
        self.assertEqual(build_site.PIC_OPEN_URL, "https://polymerindustrycluster.github.io/")
        html = self.read("index.html")
        self.assertTrue(ok(html))
        self.assertTrue(re.search(r'<footer.*Evidence Room.*PIC Open.*</footer>', html, re.S))   # in the footer, not the body
        self.assertFalse(ok(html.replace(build_site.PIC_OPEN_URL, "https://example.com/")))   # a link missing
        self.assertFalse(ok(html + f'<a href="{build_site.EVIDENCE_ROOM_URL}">again</a>'))   # a link twice

    def test_offers_line_from_has_a_label_in_the_house_wording(self):
        def shows(claim):
            row = {"claim_type": claim, "source_class": "own_site", "tier_effect": "supports_U", "observed_date": "2026-12-01", "source_ref": ""}
            out = build_site.evidence_table([row], "cap")
            return build_site.esc(build_site.EVIDENCE_CLAIM.get(claim, claim)) in out and claim not in out
        self.assertTrue(shows("offers_line_from"))
        self.assertEqual(build_site.EVIDENCE_CLAIM["offers_line_from"], "Offers a producer's line")
        self.assertFalse(shows("made_up_claim"))   # a claim with no label would print its raw name
        data = Path(build_site.__file__).resolve().parent.parent / "data"
        seen = set()
        for f in sorted(data.glob("evidence_*.csv")):
            with f.open(encoding="utf-8") as fh:
                seen |= {r["claim_type"] for r in csv.DictReader(fh)}
        self.assertEqual(sorted(seen - set(build_site.EVIDENCE_CLAIM)), [])   # every claim type held in data/ has a label

    def test_table_labels_are_13px_or_larger_and_standalone_links_have_24px_targets(self):
        def px(css, selector):
            return float(re.search(re.escape(selector) + r"\{[^}]*?font-size:([\d.]+)rem", css).group(1)) * 16
        def target(css):
            m = re.search(r"\.hero-links a,\.downloads a,\.flinks a\{display:inline-block;min-height:(\d+)px;line-height:(\d+)px\}", css)
            return bool(m and int(m.group(1)) >= 24 and int(m.group(2)) >= 24)
        css = self.read("style.css")
        self.assertGreaterEqual(px(css, "thead th"), 13)
        for sel in ("table.stack td::before", "table.stack td.num::before"):   # the labels a phone draws in place of the clipped header row
            self.assertGreaterEqual(px(css, sel), 13, sel)
        self.assertLess(px(css.replace("td.num::before{font-size:.82rem", "td.num::before{font-size:.68rem"), "table.stack td.num::before"), 13)
        self.assertLess(px(css.replace("thead th{background:var(--panel-2);border-top:0;font-size:.82rem", "thead th{background:var(--panel-2);border-top:0;font-size:.74rem"), "thead th"), 13)
        self.assertTrue(target(css))
        self.assertFalse(target(css.replace("min-height:24px;line-height:24px", "min-height:17px;line-height:17px")))
        self.assertFalse(target(css.replace(".flinks a{", ".flink a{")))   # the footer row lost its target size


LAB_COLS = {
    "test_methods": ["method_id", "standard_code", "name", "family", "aliases", "source_ref", "observed_date", "created_by"],
    "lab_test_offerings": ["offering_id", "method_id", "host_org_id", "site_id", "program_id", "equipment_id", "material", "restrictions",
                           "access_mode", "source_ref", "observed_date", "withdrawn_date", "created_by", "request_url"],
    "lab_accreditations": ["accreditation_id", "site_id", "accreditor", "certificate_number", "standard", "scope_date", "valid_to",
                           "source_ref", "observed_date", "withdrawn_date", "created_by",
                           "commercial_code", "commercial_source", "commercial_observed_date"],
    "accreditation_scope_methods": ["scope_method_id", "accreditation_id", "method_id", "material", "restrictions", "page", "created_by"],
}
EQUIP_COLS = ["equipment_id", "host_org_id", "site_id", "program_id", "name", "equipment_class", "access_mode", "source_ref",
              "observed_date", "withdrawn_date", "created_by", "notes"]
HIDDEN = "PRIVATE-CREATOR"   # a created_by value that must never reach a page
GIT = {"sha": "abc1234", "date": "2026-11-01", "dirty": False}


def add_labs(path, tables=tuple(LAB_COLS)):
    """The fixture database plus synthetic lab tables (invented records, not data)."""
    con = sqlite3.connect(path)

    def ins(table, cols, **kw):
        con.execute(f'CREATE TABLE IF NOT EXISTS "{table}" ({", ".join(chr(34) + c + chr(34) + " TEXT" for c in cols)})')
        con.execute(f'INSERT INTO "{table}" ({",".join(kw)}) VALUES ({",".join("?" * len(kw))})', list(kw.values()))
    for t in tables:
        con.execute(f'CREATE TABLE "{t}" ({", ".join(chr(34) + c + chr(34) + " TEXT" for c in LAB_COLS[t])})')

    def m(i, code, name, aliases="", family=""):
        ins("test_methods", LAB_COLS["test_methods"], method_id=f"TST-{i:06d}", standard_code=code, name=name, aliases=aliases,
            family=family, source_ref="https://example.edu/m", created_by=HIDDEN)

    def off(i, mid, host, **kw):
        ins("lab_test_offerings", LAB_COLS["lab_test_offerings"], offering_id=f"LTO-{i:06d}", method_id=f"TST-{mid:06d}", host_org_id=host,
            source_ref="https://example.edu/offer", observed_date="2026-12-14", created_by=HIDDEN, **kw)

    def sm(i, acc, mid, **kw):
        ins("accreditation_scope_methods", LAB_COLS["accreditation_scope_methods"], scope_method_id=f"LSM-{i:06d}",
            accreditation_id=f"LAC-{acc:06d}", method_id=f"TST-{mid:06d}", created_by=HIDDEN, **kw)
    if "test_methods" in tables:
        m(1, "ASTM D638", "Tensile properties of plastics", "tensile;ASTM D-638", family="Mechanical")
        m(2, "ASTM D6380", "Fictional neighbour code")
        m(3, "ISO 527-1", "Plastics tensile, general principles")
        m(4, "ISO 527-2", "Plastics tensile, moulding and extrusion plastics")
        m(5, "", "Differential scanning calorimetry", "DSC")
        m(6, "ASTM D412", "Rubber tension", family="Mechanical")
    if "lab_test_offerings" in tables:
        off(1, 1, "ORG-000501", program_id="PROG-000001", access_mode="fee_for_service", material="plastics")
        off(2, 5, "ORG-000501", access_mode="collaboration")
        off(3, 2, "ORG-000501", access_mode="fee_for_service", withdrawn_date="2026-12-01")
        off(4, 4, "ORG-000001", site_id="SITE-000001", access_mode="not_stated")
    if "lab_accreditations" in tables:
        for i, site, wd in ((1, "SITE-000001", ""), (2, "SITE-000002", "2026-11-01")):
            ins("lab_accreditations", LAB_COLS["lab_accreditations"], accreditation_id=f"LAC-{i:06d}", site_id=site, accreditor="A2LA",
                certificate_number=f"0255.0{i}", standard="ISO/IEC 17025:2017", scope_date="2025-01-31", valid_to="2028-01-31",
                source_ref="https://example.org/scope.pdf", observed_date="2026-12-14", withdrawn_date=wd, created_by=HIDDEN)
    if "accreditation_scope_methods" in tables:
        sm(1, 1, 6, material="rubber", restrictions="Method A only", page="3")
        sm(2, 1, 3, page="4")
        sm(3, 2, 6, restrictions="Withdrawn certificate entry", page="1")
    for i, host, name, cls, acc in ((1, "ORG-000501", "Differential Scanning Calorimetry (DSC)", "dsc", "not_stated"),
                                    (2, "ORG-000001", "Capillary rheometer", "rheometer_capillary", "fee_for_service")):
        ins("equipment", EQUIP_COLS, equipment_id=f"EQP-{i:06d}", host_org_id=host, name=name, equipment_class=cls, access_mode=acc,
            source_ref="https://example.edu/eq", observed_date="2026-12-14", created_by=HIDDEN, notes="private booking note")
    con.commit()
    con.close()


# A stand-in page for labs.js: no browser, just the elements the script reads. Each query is a fresh page load.
LABS_NODE = r"""
const fs = require('fs'), vm = require('vm');
const cfg = JSON.parse(fs.readFileSync(0, 'utf8'));
function El(attrs) { this.a = attrs || {}; this.hidden = false; this.textContent = ''; this.children = []; this.open = false; }
El.prototype.getAttribute = function (k) { return this.a[k]; };
El.prototype.remove = function () {};
El.prototype.setAttribute = function (k, v) { this.a[k] = v; };
El.prototype.addEventListener = function () {};
El.prototype.appendChild = function (c) { this.children.push(c); return c; };
El.prototype.querySelector = function (sel) { return sel === '.count' ? this.count : null; };
const items = cfg.items.map(function (i) { return new El(i); });
const secs = ['o', 's', 'e'].map(function (k) { const s = new El({'data-sec': k}); s.count = new El(); return s; });
const out = [];
const gc = {textContent: '', getAttribute() { return '3'; }};   // one certificate group holding items 3 to 5
const grp = {hidden: false, open: false, querySelectorAll() { return [3, 4, 5].map(function (i) { return items[i]; }).filter(function (i) { return !i.hidden; }); }, querySelector() { return gc; }};
cfg.queries.forEach(function (c) {
  const q = new El(), acc = new El(), kind = new El(); q.value = ''; acc.value = ''; kind.value = ''; acc.options = [{value: ''}, {value: 'quote'}, {value: 'fee_for_service'}, {value: 'not_stated'}]; kind.options = [{value: ''}, {value: 's'}, {value: 'o'}];
  const byId = {labform: {elements: {q: q, access: acc, kind: kind}, addEventListener() {}}, labstatus: new El(), labnone: new El(), labvariants: new El(),
    labhost: new El(), labsites: {textContent: '{}'}, labmapbtn: new El(), labmap: new El(), labmapnote: new El(), labtiles: new El()};
  const doc = {addEventListener() {}, getElementById: function (id) { return byId[id]; }, createTextNode: function (t) { return {textContent: t}; },
    createElement: function () { return new El(); }, querySelectorAll: function (s) { return s === '.lab' ? items : s === '[data-sec]' ? secs : s === '.lab-acc' ? [grp] : []; }};
  for (const name of ['material','near','miles','state']) {
    const field = new El();
    field.name = name;
    byId.labform.elements[name] = field;
  }
  acc.options.push(...['C1','C2','C3','unknown'].map(value => ({value})));
  byId.labsites.textContent = JSON.stringify({A:[41,-81], B:[41.5,-81]});
  const search = '?' + new URLSearchParams(c);
  const ctx = {document: doc, location: {search: search, pathname: '/labs.html', hash: ''}, history: {replaceState() {}}, setTimeout: setTimeout, clearTimeout: clearTimeout, addEventListener() {},
    URLSearchParams: URLSearchParams, encodeURIComponent: encodeURIComponent};
  items.forEach(function (i) { i.hidden = false; }); grp.hidden = false; grp.open = false; secs.forEach(function (x) { x.hidden = false; });
  vm.runInNewContext(cfg.js, ctx);
  out.push({shown: items.map(function (i, n) { return i.hidden ? -1 : n; }).filter(function (n) { return n >= 0; }),
            status: byId.labstatus.textContent, group: gc.textContent, groupHidden: grp.hidden, groupOpen: grp.open, secsHidden: secs.map(function (x) { return x.hidden; }),
            links: byId.labvariants.hidden ? [] : byId.labvariants.children.map(function (x) { return x.href; }).filter(Boolean),
            variants: byId.labvariants.hidden ? [] : byId.labvariants.children.map(function (x) { return x.textContent; }).filter(function (t) { return /\(\d+\)$/.test(t); })});
});
console.log(JSON.stringify(out));
"""


class LabFinderTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.dir = Path(cls.tmp.name)
        cls.db = cls.dir / "labs.db"
        make_db(cls.db)
        con = sqlite3.connect(cls.db)
        con.execute("UPDATE sites SET latitude='41.08', longitude='-81.51' WHERE site_id='SITE-000001'")
        con.commit()
        con.close()
        add_labs(cls.db)
        cls.out = cls.dir / "site"
        cls.result = build_site.build_site(cls.db, cls.out, None, repo_url="https://example.com/repo", git=GIT, today="2026-11-01")

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def read(self, rel):
        return (self.out / rel).read_text(encoding="utf-8")

    def items(self):
        return re.findall(r'<li class="lab" ([^>]*)>(.*?)</li>', self.read("labs.html"), re.S)

    def build(self, name, fn):
        db = self.dir / f"{name}.db"
        db.unlink(missing_ok=True)
        make_db(db)
        fn(db)
        return lambda **kw: build_site.build_site(db, self.dir / name, None, git=GIT, today="2026-11-01", **kw)

    def test_page_is_well_formed_and_the_five_views_and_main_menu_are_unchanged(self):
        html_ = self.read("labs.html")
        wf = WellFormed()
        wf.feed(html_)
        wf.close()
        self.assertEqual((wf.errors, wf.stack), ([], []))
        for _, _, href in build_site.VIEWS:
            self.assertIn(f'href="{href}"', html_)
        self.assertEqual(len(build_site.NAV), 5)
        self.assertEqual(self.result["labs"], {"offers": 3, "scope": 1, "equipment": 2})

    def test_home_and_profiles_link_to_the_lab_finder(self):
        home = self.read("index.html")
        self.assertIn('href="labs.html">Lab Finder</a>', home)
        self.assertEqual(home.count('href="directory.html"'), 2)   # the existing links are untouched
        self.assertIn('href="../labs.html?host=ORG-000501"', self.read("orgs/ORG-000501.html"))   # an ecosystem host
        self.assertIn('href="../labs.html?host=ORG-000001"', self.read("orgs/ORG-000001.html"))   # an organization host
        self.assertNotIn("labs.html", self.read("orgs/ORG-000003.html"))                         # a host with no entry gets no link

    def test_three_kinds_stay_apart_and_withdrawn_rows_do_not_show(self):
        kinds = [re.search(r'data-k="(\w)"', a).group(1) for a, _ in self.items()]
        self.assertEqual({k: kinds.count(k) for k in "ose"}, {"o": 3, "s": 2, "e": 2})   # 4 offers less 1 withdrawn, 3 scope rows less 1 withdrawn certificate
        html_ = self.read("labs.html")
        for gone in ("D6380", "Fictional neighbour", "Withdrawn certificate entry", "0255.02"):
            self.assertNotIn(gone, html_)
        for shown in ("Dated accredited scope entries", "not proof of current status", "valid through 2028-01-31",
                      "Scope document dated 2025-01-31", "Method A only", "A2LA", "0255.01", "does not confirm any test or standard"):
            self.assertIn(shown, html_)

    def test_lab_material_and_access_filters_use_only_their_own_fields(self):
        self.assertEqual(build_site.lab_materials(dict(material="Rubber / plastics")), ["plastic", "rubber"])
        self.assertEqual(build_site.lab_materials(dict(material="plasticizer", name="Rubber")), [])
        for attr, _ in self.items():
            self.assertEqual('data-commercial="unknown"' in attr, 'data-k="s"' in attr)
        for field in ("near", "miles", "material", "state"):
            self.assertIn(f'id="lab{field}" name="{field}"', self.read("labs.html"))

    def test_equipment_is_listed_without_a_test_or_a_place_and_scope_has_no_access_terms(self):
        for attrs, body in self.items():
            if 'data-k="e"' in attrs:
                self.assertNotIn("data-site", attrs)
                self.assertNotIn('<span class="badge">', body)   # no standard code on an equipment listing
                self.assertIn("site not stated", body)
                self.assertEqual("data-state=" in attrs, "provider based in" in body)   # the state shown is the provider's
                for city in re.findall(r"provider based in ([^,<]+),", body):
                    self.assertIn(city, re.search(r'data-s="([^"]*)"', attrs).group(1))   # a city shown is a city found by search
            if 'data-k="s"' in attrs:
                self.assertNotIn("data-a=", attrs)

    def test_sources_and_site_links_are_the_exact_records(self):
        html_ = self.read("labs.html")
        for href in ("https://example.org/scope.pdf", "https://example.edu/offer", "orgs/ORG-000001.html#SITE-000001"):
            self.assertIn(f'href="{href}"', html_)
        offer = [b for a, b in self.items() if 'data-k="o"' in a and "Tensile properties of plastics" in b][0]
        self.assertIn("service site not pinned", offer)   # a host-level offer is not placed on any site
        self.assertNotIn("#SITE", offer)

    def test_the_map_pins_only_exact_sites_with_coordinates(self):
        pins = json.loads(re.search(r'id="labsites">(.*?)</script>', self.read("labs.html"), re.S).group(1))
        self.assertEqual(list(pins), ["SITE-000001"])
        self.assertEqual(pins["SITE-000001"][:2], [41.08, -81.51])
        for attrs, body in self.items():   # a host-level offer carries no site, so it has no pin
            if 'data-k="o"' in attrs and "service site not pinned" in body:
                self.assertNotIn("data-site", attrs)

    def test_no_private_field_reaches_the_site_and_the_page_makes_no_external_request(self):
        for p in self.out.rglob("*"):
            if p.is_file() and p.suffix in {".html", ".js", ".json", ".csv"}:
                text = p.read_text(encoding="utf-8-sig")
                self.assertNotIn(HIDDEN, text, p.name)
                self.assertNotIn("private booking note", text, p.name)
        labs = self.read("labs.html")
        self.assertIsNone(re.search(r'<(?:script|link|img)\b[^>]*(?:src|href)="https?://', labs))
        self.assertIn('href="vendor/leaflet/leaflet.css"', labs)
        self.assertEqual(re.findall(r"https?://[^'\"]+", self.read("labs.js")), ["https://tile.openstreetmap.org/{z}/{x}/{y}.png", "https://www.openstreetmap.org/copyright"])   # tiles load only when the map opens
        self.assertNotIn("fetch(", self.read("labs.js"))

    def test_profiles_with_no_lab_entries_are_byte_identical_to_a_build_without_the_tables(self):
        self.build("plain", lambda db: None)(repo_url="https://example.com/repo")
        for oid in ("ORG-000003", "ORG-000002", "ORG-000004"):
            self.assertEqual((self.dir / "plain" / "orgs" / f"{oid}.html").read_bytes(), (self.out / "orgs" / f"{oid}.html").read_bytes(), oid)
        self.assertIn("</p>\n", self.read("orgs/ORG-000501.html").split("Lab Finder: ")[1])   # a host with entries gets the pill and its own newline

    def test_search_text_holds_trade_names_and_the_page_shows_street_and_pdf_page(self):
        html_ = self.read("labs.html")
        rheo = [a for a, b in self.items() if 'data-k="o"' in a and "ORG-000001" in a][0]
        self.assertIn("Zed Rubber", rheo)                                # a held trade name of the host is searchable
        self.assertEqual(build_site.initials("National Polymer Innovation Center"), "NPIC")
        self.assertEqual(build_site.initials("Polymer Science"), "")      # fewer than three words makes no alias
        self.assertIn("1 Main St", html_)                                 # the exact site's street sits beside its name
        self.assertIn('href="https://example.org/scope.pdf#page=3"', html_)
        self.assertIn("<h1>Lab Finder</h1>", html_)
        self.assertIn('<span class="gcount" data-n="2">2 entries</span>', html_)   # the page script narrows this to "n of 2 entries match"
        self.assertIn("Testing services", html_)
        self.assertNotIn("host offer", html_)
        scope = [a for a, _ in self.items() if 'data-k="s"' in a][0]
        self.assertIn('data-c="ISO/IEC 17025:2017"', scope)              # a scope row is searchable by its certificate's standard, as a typed attribute
        self.assertNotIn("17025", re.search(r'data-s="([^"]*)"', scope).group(1))   # and never by the text a visitor could match as a code

    def test_a_pin_press_focuses_the_map_without_scrolling_and_is_attached_once(self):
        js = build_site.LABS_JS
        guard = "box.addEventListener('mousedown'"
        self.assertEqual(js.count(guard), 1)
        self.assertEqual(js.count("preventScroll: true"), 1)
        self.assertLess(js.index("function start()"), js.index(guard))      # inside start(), which runs once
        self.assertIn("ev.target.closest('.leaflet-interactive')", js)       # only a pin press, never a link or button

    def test_withdrawn_records_are_history_and_are_not_checked_against_current_links(self):
        def prep(db):
            add_labs(db)
            con = sqlite3.connect(db)
            con.executescript("UPDATE lab_test_offerings SET equipment_id='EQP-999999', program_id='PROG-999999' WHERE offering_id='LTO-000003';"
                              "DELETE FROM accreditation_scope_methods WHERE accreditation_id='LAC-000002'")
            con.commit()
            con.close()
        self.assertEqual(self.build("history", prep)(require_labs=True)["labs"], {"offers": 3, "scope": 1, "equipment": 2})

    def test_request_link_only_on_the_verified_offer(self):
        def setup(db):
            add_labs(db)
            with closing(sqlite3.connect(db)) as con, con:
                con.execute("UPDATE ecosystem SET website='https://www.uakron.edu' WHERE org_id='ORG-000501'")
                con.execute("UPDATE lab_test_offerings SET request_url='https://www.uakron.edu/npic/request' "
                            "WHERE offering_id IN ('LTO-000001','LTO-000003')")
        self.build("requests", setup)(require_labs=True)
        html_ = (self.dir / "requests/labs.html").read_text(encoding="utf-8")
        self.assertEqual(html_.count('>Request a quote</a>'), 1)
        self.assertIn('<option value="quote">Has quote link</option>', html_)
        self.assertEqual(html_.count('data-quote="1"'), 1)
        self.assertRegex(html_, r'<li [^>]*data-record="LTO-000001"[^>]*data-quote="1"')
        self.assertIn('href="https://www.uakron.edu/npic/request" rel="noreferrer nofollow"', html_)

    def test_every_service_equipment_and_scope_source_is_visible_with_its_date(self):
        for attrs, body in self.items():
            kind = re.search(r'data-k="(\w)"', attrs).group(1)
            if kind == "o":
                self.assertIn('Source: <a href="https://example.edu/offer" rel="noopener nofollow">provider page</a>, read 2026-12-14', body)
            elif kind == "e":
                self.assertIn('Source: <a href="https://example.edu/eq" rel="noopener nofollow">provider page</a>, read 2026-12-14', body)
        group = re.search(r'<details class="lab-acc">.*?</details>', self.read("labs.html"), re.S).group(0)
        self.assertIn('Source: <a href="https://example.org/scope.pdf" rel="noopener nofollow">scope document</a>, read 2026-12-14', group)
        self.assertIn('<a href="https://example.org/scope.pdf#page=3" rel="noopener nofollow">Page 3 of the scope document</a>', group)

    def test_map_tiles_send_the_origin_only_and_credit_openstreetmap_with_a_link(self):
        js = self.read("labs.js")
        self.assertEqual(js.count("referrerPolicy: 'strict-origin'"), 1)
        self.assertIn('<a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>', js)
        self.assertIn('<meta name="referrer" content="no-referrer">', self.read("labs.html"))   # the page itself still sends none
        self.assertIn('href="https://www.openstreetmap.org/copyright" rel="noopener noreferrer"', self.read("labs.html"))

    def test_without_javascript_every_entry_is_in_the_page_with_its_source(self):
        html_ = self.read("labs.html")
        self.assertIn("<noscript>", html_)
        self.assertEqual(len(self.items()), 7)
        self.assertNotIn("No public source link", html_)

    def test_older_database_has_no_lab_finder_and_a_partial_set_stops_the_build(self):
        run = self.build("old", lambda db: None)
        self.assertIsNone(run()["labs"])
        self.assertFalse((self.dir / "old" / "labs.html").exists())
        self.assertNotIn("labs.html", (self.dir / "old" / "index.html").read_text(encoding="utf-8"))
        with self.assertRaisesRegex(SystemExit, "no lab tables"):
            run(require_labs=True)
        part = self.build("part", lambda db: add_labs(db, tables=("test_methods", "lab_test_offerings")))
        with self.assertRaisesRegex(SystemExit, "incomplete, missing: lab_accreditations, accreditation_scope_methods"):
            part()

    def test_a_link_to_a_record_that_is_not_held_stops_the_build(self):
        for sql, msg in (("UPDATE lab_test_offerings SET method_id='TST-999999' WHERE offering_id='LTO-000001'", "method TST-999999"),
                         ("UPDATE lab_test_offerings SET host_org_id='ORG-999999' WHERE offering_id='LTO-000001'", "host ORG-999999"),
                         ("UPDATE lab_test_offerings SET site_id='SITE-000003' WHERE offering_id='LTO-000004'", "does not belong to host"),
                         ("UPDATE lab_accreditations SET site_id='SITE-999999' WHERE accreditation_id='LAC-000001'", "site SITE-999999"),
                         ("UPDATE lab_test_offerings SET equipment_id='EQP-000002' WHERE offering_id='LTO-000001'", "equipment EQP-000002 is bound to a different host"),
                         ("UPDATE lab_test_offerings SET equipment_id='EQP-123456' WHERE offering_id='LTO-000001'", "equipment EQP-123456 is not a held record"),
                         ("UPDATE programs SET institution_org_id='ORG-000001' WHERE program_id='PROG-000001'", "program PROG-000001 does not belong to host"),
                         ("UPDATE equipment SET program_id='PROG-000001' WHERE equipment_id='EQP-000001'; UPDATE lab_test_offerings SET equipment_id='EQP-000001' WHERE offering_id='LTO-000002'",
                          "bound to a different program"),
                         ("DELETE FROM accreditation_scope_methods WHERE accreditation_id='LAC-000001'", "certificate LAC-000001 has no scope entries")):
            def prep(db, sql=sql):
                add_labs(db)
                con = sqlite3.connect(db)
                con.executescript(sql)
                con.commit()
                con.close()
            with self.subTest(msg=msg), self.assertRaisesRegex(SystemExit, msg):
                self.build("bad", prep)()

    def test_lab_initials_require_a_domain_match(self):
        name = "Corporate Consulting & Service Instruments, Inc."
        self.assertEqual(build_site.lab_initials(name, "https://www.ccsi-inc.example/"), "CCSI")
        for url in (None, "https://ccsinfo.example/", "https://other.example/ccsi-inc"):
            self.assertEqual(build_site.lab_initials(name, url), "")

    def test_lab_search_indexes_method_family_for_both_kinds(self):
        entries = re.findall(r'<li class="lab" [^>]*>', self.read("labs.html"))
        matches = [row for row in entries if "Mechanical" in re.search(r'data-s="([^"]*)"', row)[1]]
        self.assertCountEqual([re.search(r'data-k="(.)"', row)[1] for row in matches], ["o", "s"])
        self.assertCountEqual([re.search(r'data-m="([^"]*)"', row)[1] for row in matches], ["ASTM D638", "ASTM D412"])

    def test_lab_rows_keep_their_source_ids_for_shortlists(self):
        ids = re.findall(r'data-record="([^"]+)"', self.read("labs.html"))
        self.assertCountEqual(ids, ["LTO-000001", "LTO-000002", "LTO-000004",
                                    "LSM-000001", "LSM-000002", "EQP-000001", "EQP-000002"])

    def test_scope_exclusions_display_without_becoming_search_hits(self):
        con = sqlite3.connect(self.db)
        self.addCleanup(con.close)
        atlas = build_site.Atlas(con)
        for limit in ("Part B excluded.", "Procedure D excluded.", "Excludes Sections 12.2 and 12.3."):
            row = dict(host="ORG-000001", name="Example", restrictions="Method A only. " + limit)
            html = build_site.lab_item(atlas, row, "s")
            self.assertIn("Method A only. " + limit, html.split(">", 1)[1])
            search = re.search(r'data-s="([^"]+)"', html)[1]
            self.assertIn("Method A only.", search)
            self.assertNotIn(limit, search)

    def test_field_testing_keeps_certificate_reference_only(self):
        con = sqlite3.connect(self.db)
        self.addCleanup(con.close)
        atlas = build_site.Atlas(con)
        row = dict(host="ORG-000001", name="Ozone", site={"site_id": "SITE-000001"},
                   restrictions="This laboratory performs field testing activities for these tests.")
        html = build_site.lab_item(atlas, row, "s")
        self.assertIn('data-site="SITE-000001" data-field="1"', html)
        self.assertIn("Confirm location", html)
        self.assertNotIn("#SITE-000001", html)

    def test_every_held_code_finds_its_own_entry(self):
        with open(Path(__file__).resolve().parent.parent / "data" / "test_methods.csv", newline="", encoding="utf-8") as f:
            codes = sorted({r["standard_code"] for r in csv.DictReader(f) if r["standard_code"]})
        self.assertGreater(len(codes), 300)
        held = [{"data-k": "s", "data-s": "", "data-h": "H", "data-hn": "H", "data-m": c} for c in codes] + [{"data-k": "e", "data-s": "", "data-h": "H"}] * 6
        node = shutil.which("node")
        self.assertIsNotNone(node, "node is required to test the Lab Finder search script")
        r = subprocess.run([node, "-e", LABS_NODE], capture_output=True, text=True, timeout=60,
                           input=json.dumps({"items": held, "queries": [{"q": c} for c in codes], "js": build_site.LABS_JS}))
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual([c for i, (c, a) in enumerate(zip(codes, json.loads(r.stdout), strict=True)) if i not in a["shown"]], [])

    def test_the_search_script_keeps_codes_exact(self):
        node = shutil.which("node")
        self.assertIsNotNone(node, "node is required to test the Lab Finder search script")
        # data-s is plain text only. The standard of each entry is its typed pair: m, the held method code, and c, its certificate's standard.
        rows = [("o", "Tensile properties of plastics tensile ASTM D-638 University of Akron", "H1", "fee_for_service", "ASTM D638", ""),   # 0
                ("o", "Fictional neighbour", "H1", "fee_for_service", "ASTM D6380", ""),                                                  # 1
                ("o", "Tensile 2014 edition", "H2", "not_stated", "ASTM D638-14", ""),                                                    # 2
                ("s", "Rubber tension Method A only ARDL A2LA 0255.01", "H3", "", "ASTM D412", "ISO/IEC 17025:2017"),                    # 3
                ("s", "Rubber tension Method B only ARDL A2LA 0255.01", "H3", "", "ASTM D412", "ISO/IEC 17025:2017"),                    # 4
                ("s", "Plastics tensile A2LA 0255.01", "H3", "", "ISO 527-1", "ISO/IEC 17025:2017"),                                      # 5
                ("o", "Plastics tensile", "H3", "not_stated", "ISO 527-2", ""),                                                           # 6
                ("e", "Differential Scanning Calorimetry (DSC) dsc NPIC", "H1", "not_stated", "", ""),                                    # 7
                ("o", "Rubber hardness and ISO 3750", "H1", "not_stated", "ISO 37", ""),                                                  # 8
                ("s", "Durometer Types A, D, M and OO A2LA 0255.01", "H3", "", "ASTM D2240", "ISO/IEC 17025:2017"),                       # 9
                ("o", "ACE rubber", "H4", "fee_for_service", "ASTM D297-15", ""),                                                         # 10
                ("s", "Smithers rubber A2LA 0255.02", "H3", "", "ASTM D297", "ISO/IEC 17025"),                                            # 11
                # A decoy: every standard below is only words in its name, so none may be found as a standard or a code
                ("o", "Decoy ASTM D638 ISO 17025:2017 ISO 527-1 D412 D2240 Type A certificate 17025.01 section 7", "H5", "not_stated", "", "")]   # 12
        items = []
        for k, s_, h, a, m, c in rows:
            items.append({"data-k": k, "data-s": s_, "data-h": h, "data-hn": h, "data-a": a, **({"data-m": m} if m else {}), **({"data-c": c} if c else {})})
        every = list(range(13))
        want = {"D638": [0], "ASTM D-638": [0], "D 638": [0], "d638": [0], "D6380": [1], "D638-14": [2], "D412 Method B": [4], "D412 method a": [3],
                "ISO 527-2": [6], "ISO 527": [], "dsc": [7], "tensil": [0, 2, 5, 6], "calor": [7], "akron": [0], "": every,
                "ARDL": [3, 4], "NPIC": [7], "DSC testing": [7], "tensile testing": [0, 2, 5, 6], "who does ASTM D638 testing?": [0],
                "who do ASTM D638 testing?": [0], "who does D412 method B testing?": [4], "testing": [], "Who Does": [],
                "ISO/IEC 17025:2017": [3, 4, 5, 9], "ISO 17025": [3, 4, 5, 9, 11], "17025": [3, 4, 5, 9, 11], "ISO 17025:2005": [], "ISO527-1": [5], "iso527-2": [6],
                "ISO37": [8], "ISO 37": [8], "ISO 3": [], "ISO527": [], "ISO 37:2017": [], "ISO 527-1:2017": [], "ISO37:2017": [],
                "ASTM D2240 Type DO": [], "D2240 DO": [], "D2240 Type OO": [9], "D2240 Type D": [9], "D2240 Type M": [9], "D2240 Type A": [9],
                "who do D2240 Type A testing": [9], "who do D2240 Type DO testing": [],
                "IEC527-1": [], "IEC 527-1": [], "IEC 37": [], "ISO D638": [], "ISO D2240": [], "ASTM D2240": [9], "ASTM 527-1": [], "ISO 527-1": [5],
                "IEC 17025": [3, 4, 5, 9, 11], "ISO/IEC 17025": [3, 4, 5, 9, 11], "ASTM D412": [3, 4], "ISO IEC 527-1": [],
                "Which labs do D2240 Type A testing?": [9], "Which labs do ASTM D2240 Type A testing?": [9], "Which labs do D2240 Type DO testing?": [],
                "Which labs do DSC testing?": [7], "Who does DSC testing?": [7], "who can do DSC testing": [7], "What labs do D2240 DO testing": [],
                "IEC 527": [], "ASTM 37:2017": [], "ISO D638-14": [], "ASTM D638-14": [2],
                # R3 failures: the connector words, the opening Do, and a compact authority with its code
                "ISO test method D412": [], "ISO method D412": [], "Who does ISO test method D412": [], "ISO standard D412": [], "ISO tensile D412": [],
                "ASTM test method D412": [3, 4], "ASTM method D412": [3, 4], "Who does ASTM standard D412": [3, 4], "ASTM rubber D412": [3, 4], "ISO rubber D412": [],
                "ISO test method 37": [8], "ISO standard 37": [8], "Who does ISO method 37": [8], "Do any labs test ISO test method 37": [8], "ASTM method 37": [],
                "ISO method 3": [], "ISO D412": [], "ASTM D638": [0], "ISO test method D638-14": [], "ASTM test method D638-14": [2], "ISO test method 17025": [3, 4, 5, 9, 11], "ISO tensile 527-1": [5],
                "Do any labs test ASTM D2240 Type A?": [9], "Do any labs do DSC testing?": [7], "Do ASTM D2240 Type A": [9], "Does ASTM D2240 Type OO": [9],
                "Do any labs do D2240 Type DO?": [], "Do any labs test D2240 DO": [], "Do": [], "do": [],
                "ASTMD638": [0], "ASTMD-638": [0], "ASTM D 638": [0], "D-638": [0], "astmd412": [3, 4], "ASTMD6380": [1], "ISOD412": [], "ISO/IEC17025": [3, 4, 5, 9, 11],
                "D412 ISO": [], "ASTM D412 ISO 17025": [3, 4], "ISO 17025 ASTM D412": [3, 4], "ASTM D638 ISO 17025": [], "ASTM": [0, 1, 2, 3, 4, 9, 10, 11],
                # a name, alias, restriction or certificate number holding a standard is only words
                "ASTM D638 ISO": [], "ISO 17025:2017": [3, 4, 5, 9], "ISO 3750": [], "17025.01": [12], "0255.01": [3, 4, 5, 9], "0255.02": [11], "0255": [], "A2LA": [3, 4, 5, 9, 11],
                "section 7": [12], "7": [], "Type A": [9, 12], "D2240 Type A section 7": [],
                # two codes, a code and a word, or one code twice: the exact intersection and no suggestion that could relax it
                "ISO 17025:2005 ISO 17025:2005": [], "ISO 17025:2005 rubber": [], "D638 tensile": [0], "D638 D638": [0], "ASTM D638 tensile ASTM D638-14": [],
                "ISO 527 tensile": [], "ISO 527-1 ISO 17025:2005": [],
                # a number after Section is a qualifier. A code after a qualifier word is still a code
                "Type D638": [], "Type 17025:2017": [9], "Section D638": [], "Part ISO 17025:2017": [],
                # a question word is not a method prefix, and a bare number is an exact identity
                "Do any labs do 37 testing?": [8], "Do any labs do ISO 37 testing?": [8], "37": [8], "Do 17025:2017 labs test ASTM D412?": [3, 4], "Do 17025:2017 labs": [3, 4, 5, 9],
                "IS 37": [8], "AT 37": [8], "TO 37": [8], "IN 37": [8], "Do any labs do 638 testing?": [], "D 412": [3, 4], "d-412": [3, 4], "Do any labs do D 638 testing?": [0],
                "Do any labs do ASTM D2240 Type DO testing?": [],
                # a repeated authority gets its ordinary hits and no suggestion
                "ISO ISO 17025:2005": [], "ISO 17025:2005 ISO": [], "iso Iso 17025:2005": [], "ISO ISO/IEC 17025:2005": [], "ISO/IEC ISO 17025:2005": [],
                "ISO ISO 17025:2017": [3, 4, 5, 9], "ISO IEC 17025:2005": []}
        extra = [{"q": "", "access": "fee_for_service"}, {"q": "", "host": "H3"}, {"q": "", "kind": "s"},
                 {"q": "D638", "kind": "o", "host": "H2"}, {"q": "ISO 37:2017"}, {"q": "dsc"}, {"q": "D412 Method B"},
                 {"q": "D297-15", "host": "H4", "kind": "o"}, {"q": "D297-15"}, {"q": "D638", "kind": "s"},
                 {"q": "", "kind": "o"}, {"q": "", "access": "not_stated"}, {"q": "ASTM D412 ISO 17025", "kind": "s"}, {"q": "ISO 17025 ASTM D412", "host": "H3"}]
        extra_shown = [[0, 1, 10], [3, 4, 5, 6, 9, 11], [3, 4, 5, 9, 11], [], [], [7], [4], [10], [10], [], [0, 1, 2, 6, 8, 10, 12], [2, 6, 7, 8, 12], [3, 4], [3, 4]]

        def group_faults(qs, shown, res):   # what the visitor sees of the certificate group (items 3 to 5), from the expected answers and never from the page's own flags
            self.assertEqual((len(qs), len(shown)), (len(res), len(res)))   # no case may drop out of the comparison
            bad = []
            for qd, exp, r in zip(qs, shown, res):
                mine = len({3, 4, 5} & set(exp))
                filtering = bool(re.search(r"[A-Za-z0-9]", qd["q"])) or any(qd.get(k) for k in ("host", "kind", "access"))
                state = (r["groupHidden"], r["groupOpen"], r["group"])
                if state != (mine == 0, mine > 0 and filtering, f"{mine} of 3 entries match" if mine < 3 else "3 entries"):
                    bad.append((qd, state))
            return bad

        def run(js, its, qs):
            r = subprocess.run([node, "-e", LABS_NODE], input=json.dumps({"items": its, "queries": qs, "js": js}), capture_output=True, text=True, timeout=60)
            self.assertEqual(r.returncode, 0, r.stderr)
            return json.loads(r.stdout)
        finat = [{**items[0], "data-m": code, "data-s": "FINAT peel"}
                 for code in ("FTM 1", "FTM 11", "ISO 1")] + items[3:6]
        queries = [{"q": q} for q in ("FTM 1", "FTM11", "ISO 1", "ASTM 1")]
        self.assertEqual([r["shown"] for r in run(build_site.LABS_JS, finat, queries)],
                         [[0], [1], [2], []])
        # Two rows in one scope, plus a same-method decoy with a different commercial code.
        sample = [dict(item) for item in items]
        for index, material, access, site in ((3, "rubber", "C1", "A"), (4, "plastic", "C1", "A")):
            sample[index].update({"data-commercial": access, "data-site": site, "data-material": material})
        sample.append({**sample[3], "data-commercial": "C3", "data-site": "B"})
        cases = [{"q": "D412", **f} for f in (
            dict(access="C1"), dict(access="C1", material="rubber"), dict(access="C3"),
            dict(material="rubber", near="A", miles="25"), dict(near="A", miles="50"),
            dict(access="quote"), dict(access="C1", kind="o"), dict(near="A", material="metal"))]
        self.assertEqual([r["shown"] for r in run(build_site.LABS_JS, sample, cases)],
                         [[3, 4], [3], [len(items)], [3], [3, 4, len(items)], [], [], []])
        placed = [dict(item, **{"data-state": "IN" if n % 2 else "OH"}) for n, item in enumerate(items[:6])] + items[6:7]
        self.assertEqual([r["shown"] for r in run(build_site.LABS_JS, placed, [{"state": "OH"}, {"state": "IN"}, {}])],
                         [[0, 2, 4], [1, 3, 5], [0, 1, 2, 3, 4, 5, 6]])   # a row with no state never passes a state filter
        only_equipment = [{**items[0], "data-k": "o", "data-state": "OH"}, {**items[1], "data-k": "e", "data-state": "IN"}]
        empty = "holds no testing services or dated scopes for this state yet"
        self.assertEqual([empty in r["status"] for r in run(build_site.LABS_JS, only_equipment + items[2:6], [{"state": "OH"}, {"state": "IN"}, {}])],
                         [False, True, False])
        typed = [{**items[0], "data-k": "e", "data-s": f"PHI VersaProbe {c}"}   # the type is found by words its name lacks
                 for c in ("xps", "contact_angle", "particle_size_analyzer", "uv_vis", "surface_area_porosity")]
        self.assertEqual([r["shown"] for r in run(build_site.LABS_JS, typed + items[1:6], [{"q": q, "kind": "e"} for q in (
            "XPS", "contact angle", "particle size", "UV-Vis", "surface area", "porosity")])], [[0], [1], [2], [3], [4], [4]])
        items[0]["data-quote"] = "1"
        quotes = run(build_site.LABS_JS, items, [
            {"access": "quote", "q": q} for q in ("", "D638", "D638-14", "D6380", "D297")])
        self.assertEqual([r["shown"] for r in quotes], [[0], [0], [], [], []])
        self.assertEqual(quotes[1]["links"], [])
        self.assertEqual(quotes[2]["links"], ["labs.html?q=D638&access=quote"])
        fire = [dict(items[3], **{"data-m": code, "data-s": "Flammability"})
                for code in ("FMVSS 302", "UL 94", "ISO 302", "ISO 94")]
        terms = ("FMVSS 302", "FMVSS302", "FMVSS 3020", "UL 94", "UL94", "UL test method 94",
                 "ISO 302", "ISO 94", "UL 302", "FMVSS 94", "ASTM 302")
        hits = run(build_site.LABS_JS, items + fire, [{"q": q} for q in terms])
        self.assertEqual([r["shown"] for r in hits], [[13], [13], [], [14], [14], [14], [15], [16], [], [], []])
        corrosion = dict(items[0], **{"data-m": "GMW14872", "data-s": "Cyclic corrosion"})
        queries = ["GMW14872", "GMW 14872", "GMW-14872", "ISO 14872", "ASTM 14872", "GMW 148720"]
        answers = run(build_site.LABS_JS, items + [corrosion], [{"q": q} for q in queries])
        self.assertEqual([r["shown"] for r in answers], [[13], [13], [13], [], [], []])
        codes = ["PSTC-101", "pstc 101", "PSTC101", "ASTM 101", "PSTC 1010"]
        peel = dict(items[0], **{"data-m": "PSTC-101", "data-s": "Peel adhesion"})
        results = run(build_site.LABS_JS, items + [peel], [{"q": q} for q in codes])
        self.assertEqual([r["shown"] for r in results], [[13], [13], [13], [], []])
        tapes = [dict(items[3], **{"data-m": "ASTM " + code, "data-s": "Tape"})
                 for code in ("D3330", "D3330M", "D3330M-15", "D3652M")]
        queries = ["ASTM D3330", "ASTMD3330M", "D3330M-15", "ASTM D3330/D3330M",
                   "d 3330 / d 3330m", "D3330 D3330M", "D3330/D3652M", "ISO D3330M",
                   "ISO D3330/D3330M", "D3330/D3330M-15", "D3330/D3330M ISO 17025"]
        answers = run(build_site.LABS_JS, items + tapes, [{"q": q} for q in queries])
        self.assertEqual([r["shown"] for r in answers],
                         [[13], [14], [15], [13, 14], [13, 14], [], [], [], [], [], [13, 14]])
        road = [dict(items[3], **{"data-m": code, "data-s": "Tire"}) for code in (
            "CMVSS 109", "FMVSS 109", "ECE Regulation 109", "ECE Regulation 117", "NOM 016", "SFI 15.1", "SFI 15.2",
            "ABNT NBR 6750", "FMVSS 575.104", "Ford CETP 04.04-L-414")]
        road.append(dict(items[0], **{"data-m": "ASTM D2000", "data-s": "NBR rubber hose"}))   # nitrile rubber, not the Brazilian standard
        road.append(dict(items[3], **{"data-m": "FMVSS 302"}))   # its certificate number is words, beside a dotted standard's name too
        wanted = {"CMVSS 109": [13], "cmvss-109": [13], "FMVSS 109": [14], "ECE Regulation 109": [15], "109": [13, 14, 15],
                  "ECE Regulation 117": [16], "ECE R117": [16], "ECE R 117": [16], "R117": [16], "R11": [], "FMVSS R117": [],
                  "NOM 016": [17], "NOM-016": [17], "SFI 15.1": [18], "15.2": [19], "SFI 15.3": [], "FMVSS 15.1": [],
                  "NBR 6750": [20], "ABNT NBR 6750": [20], "FMVSS 575.104": [21], "575.104": [21], "FMVSS 575": [],
                  "ABNT 6750": [20], "NBR6750": [20], "ISO 575.104": [], "CMVSS 575.104": [], "ECE 15.1": [], "NBR": [23], "NBR rubber": [23], "NBR 70": [], "nbr hose": [23],
                  "Ford CETP 04.04-L-414": [22], "CETP 04.04-L-414": [22], "04.04-L-414": [22], "Ford CETP 04.04-L-415": [],
                  "0255.01": [3, 4, 5, 9, 24], "ISO A2LA 0255.01": [3, 4, 5, 9, 24],
                  "FMVSS A2LA 0255.01": [24], "FMVSS 0255.01": [24], "A2LA 0255.01 FMVSS": [24]}
        answers = run(build_site.LABS_JS, items + road, [{"q": q} for q in wanted])
        self.assertEqual({q: r["shown"] for q, r in zip(wanted, answers)}, wanted)
        sample[3]["data-field"] = "1"
        field = run(build_site.LABS_JS, sample, [{"q": "D412", "access": "C1"},
                                                 {"q": "D412", "access": "C1", "near": "A"}])
        self.assertEqual([r["shown"] for r in field], [[3, 4], [4]])
        all_q = [{"q": q} for q in want] + extra
        got = run(build_site.LABS_JS, items, all_q)
        self.assertEqual([r["shown"] for r in got], list(want.values()) + extra_shown)   # every answer, the extras included
        self.assertEqual(group_faults(all_q, list(want.values()) + extra_shown, got), [])   # every case, filter-only included, opens or hides the group as the answers say
        by_q = dict(zip(want, got))
        for q, idx in want.items():
            self.assertEqual(by_q[q]["shown"], idx, q)
        self.assertEqual(by_q["D638"]["variants"], ["D638-14 (1)"])      # other editions are offered, never merged
        self.assertEqual(by_q["ISO 527"]["variants"], ["527-1 (1)", "527-2 (1)"])
        self.assertEqual(by_q["ISO527"], by_q["ISO 527"])                # glued and spaced forms read alike
        self.assertEqual(by_q["ISO 37:2017"]["variants"], ["37 (1)"])    # a year the data does not hold is not borrowed from another standard
        for same in ("ASTMD638", "ASTM D 638", "ASTMD-638", "D-638"):
            self.assertEqual(by_q[same]["shown"], by_q["ASTM D638"]["shown"], same)
        access, host, kind, linked, iso37, dsc, method_b, ace, open_d297, scope_only = got[len(want):len(want) + 10]
        for r, exp in zip(got[len(want) + 10:], extra_shown[10:]):
            self.assertEqual(r["shown"], exp)
        self.assertEqual(access["shown"], [0, 1, 10])    # access filter keeps that mode's services, hides scope and other modes
        self.assertEqual(host["shown"], [3, 4, 5, 6, 9, 11])
        self.assertEqual(kind["shown"], [3, 4, 5, 9, 11])
        self.assertEqual((linked["variants"], linked["links"]), (["D638-14 (1)"], ["labs.html?q=D638-14&kind=o&host=H2"]))   # links keep the filters and count within them
        self.assertEqual((ace["shown"], ace["variants"]), ([10], []))             # ACE services only: Smithers' D297 scope is not offered as a variant, so no link leads to nothing
        self.assertEqual(open_d297["variants"], ["D297 (1)"])                      # unfiltered, it is
        self.assertEqual(scope_only["variants"], [])                               # D638-14 is a service, so a scope-only view has no such variant
        self.assertEqual(by_q[""]["group"], "3 entries")                          # the group holds items 3 to 5 in this stand-in
        self.assertEqual(method_b["group"], "1 of 3 entries match")           # a filtered certificate says how many match
        self.assertEqual((dsc["groupHidden"], dsc["secsHidden"]), (True, [True, True, False]))   # empty groups and sections hide while filtering
        self.assertEqual(by_q[""]["secsHidden"], [False, False, False])
        self.assertEqual((by_q[""]["groupOpen"], method_b["groupOpen"], by_q["dsc"]["groupOpen"]), (False, True, False))   # a certificate with matches opens when the visitor filters
        self.assertEqual(by_q["17025"]["variants"], [])                   # the year on the same certificate is one credential, not a variant (both ways)
        self.assertEqual(by_q["ISO/IEC 17025:2017"]["variants"], ["17025 (5)"])   # only Smithers' fixture row lacks the year, so it is the one genuine variant
        self.assertEqual(by_q["ISO 17025"]["variants"], [])
        for typed, offered in (("ISO 527", ["527-1 (1)", "527-2 (1)"]), ("ASTM D638-14", ["D638 (1)"]), ("ISO 37:2017", ["37 (1)"])):
            self.assertEqual(by_q[typed]["variants"], offered, typed)         # genuine variants under the authority typed
        for typed in ("IEC 527", "ASTM 37:2017", "ISO D638-14", "ISO test method D638-14", "ISO test method D412", "ISO tensile D412", "ISO D412", "ISO D638"):
            self.assertEqual(by_q[typed]["variants"], [], typed)   # never an alternative from another standard body
        self.assertEqual(by_q["ISO 17025:2005"]["variants"], ["17025 (5)", "17025:2017 (4)"])   # distinct original identities, each counted as its link shows
        for combined in ("ASTM D412 ISO 17025", "ISO 17025 ASTM D412", "ISO 17025:2005 ISO 17025:2005", "ISO 17025:2005 rubber", "D638 tensile", "D638 D638",
                         "ASTM D638 tensile ASTM D638-14", "ISO 527 tensile", "ISO 527-1 ISO 17025:2005", "ISO ISO 17025:2005", "ISO 17025:2005 ISO", "iso Iso 17025:2005", "ISO ISO/IEC 17025:2005", "ISO/IEC ISO 17025:2005", "ISO ISO 17025:2017", "D412 Method B", "who does D412 method B testing?"):
            self.assertEqual((by_q[combined]["variants"], by_q[combined]["links"]), ([], []), combined)   # a search for two things is never relaxed by a suggestion
        self.assertEqual(by_q["ASTM D412 ISO 17025"]["shown"], by_q["ISO 17025 ASTM D412"]["shown"])
        for single in ("D638", "ISO 527", "ASTM D638-14", "ISO 17025:2005", "who does ASTM D638 testing?"):
            self.assertTrue(by_q[single]["variants"], single)             # a single code still gets its genuine alternatives
        # The scope filter of the real page holds only the dated certificates, so the one alternate is the dated edition and never the short spelling.
        dated = [items[i] for i in (0, 1, 2, 3, 4, 5, 9)]
        only_q = [{"q": "ISO 17025:2005", "kind": "s"}, {"q": "ISO 17025:2005"}, {"q": "17025:2017", "kind": "s"}]
        only = run(build_site.LABS_JS, dated, only_q)
        self.assertEqual(group_faults(only_q, [[], [], [3, 4, 5, 6]], only), [])
        self.assertEqual([(o["shown"], o["variants"], o["links"]) for o in only],
                         [([], ["17025:2017 (4)"], ["labs.html?q=ISO+17025%3A2017&kind=s"]), ([], ["17025:2017 (4)"], ["labs.html?q=ISO+17025%3A2017"]), ([3, 4, 5, 6], [], [])])
        two = [{"q": "ISO ISO 17025:2005", "kind": "s"}, {"q": "ISO IEC 17025:2005", "kind": "s"}, {"q": "ISO/IEC 17025:2005", "kind": "s"}, {"q": "ISO ISO/IEC 17025:2005", "kind": "s"},
               {"q": "ISO 17025:2005 ISO", "kind": "s"}, {"q": "ASTM D412 ISO 17025", "kind": "s"}, {"q": "ISO 17025 ASTM D412", "kind": "s"}, {"q": "", "kind": "s"}, {"q": "", "kind": "o"}]
        two_shown = [[], [], [], [], [], [3, 4], [3, 4], [3, 4, 5, 6], [0, 1, 2]]
        res = run(build_site.LABS_JS, dated, two)
        self.assertEqual([r["shown"] for r in res], two_shown)
        self.assertEqual(group_faults(two, two_shown, res), [])
        self.assertEqual([r["links"] for r in res][:9], [[], ["labs.html?q=ISO+IEC+17025%3A2017&kind=s"], ["labs.html?q=ISO+IEC+17025%3A2017&kind=s"], [], [], [], [], [], []])   # distinct ISO/IEC still offers the one dated edition, a repeat offers none
        # Each rule is pinned by a mutation of the real script that must change the answers.
        js = build_site.LABS_JS
        probes = ["Do any labs do 37 testing?", "Do 17025:2017 labs test ASTM D412?", "ISO ISO 17025:2005", "ISO test method 37", "Type D638", "ISO 17025:2005 ISO 17025:2005", "ISO 17025:2005 rubber", "ISO rubber D412", "7", "ASTM test method D412", "Do any labs do DSC testing?", "ASTMD638", "D412", "ISO 17025:2005", "D2240 Type DO", "section 7", "ISO 17025"]
        pool = dated + [items[7], items[8], items[12]]
        base = run(js, pool, [{"q": q} for q in probes])
        for name, old, new in (
                ("a word releases the authority", "if (AUTH[t]) { run.push(t); return; }", "if (AUTH[t]) { run.push(t); return; } if (!/\\d/.test(t)) { run.forEach(function (a) { out.push({t: a, auth: true}); }); run = []; }"),
                ("text can establish a code", "|| (m.q && !m.a.length && /^\\d+$/.test(t) && it._set[t] === 1)", "|| it._set[t] === 1"),
                ("a qualifier word lets a code match text", "/^\\d+$/.test(t) && ", ""),
                ("suggestions relax a combined search", "terms.length !== 1 || ", ""),
                ("the short spelling is offered", "})) fs[id.f] = 1; }); });", "})) { fs[id.f] = 1; fs[id.f.replace(/:\\d{4}$/, '')] = 1; } }); });"),
                ("opening Do is not filler", "(t === 'DO' && lead)", "false"),
                ("connectors are kept", "&& !/^(?:[A-Z0-9]|[A-Z]\\d)$/.test(qs[i + 1] || '');", "&& false;"),
                ("a two-digit code reads as a qualifier", "[A-Z0-9]|[A-Z]\\d)$/", "[A-Z0-9]|[A-Z]\\d|\\d\\d)$/"),
                ("a glued code is not split", "(?=[\\s-]?[A-Z]{0,2}[\\s-]?\\d)", "(?=\\d)"),
                ("DO is always filler", "(t === 'DO' && lead)", "t === 'DO'"),
                ("a question word joins the number", "function (m, p) { return NOJOIN[p] ? p + ' ' : p; }", "'$1'"),
                ("a repeated authority is suggested", "if (m.a.some(function (a, i) { return m.a.indexOf(a) !== i; })) return out;", ""),
                ("the group opens only for long queries", "if (m && filtering) g.open = true;", "if (m && filtering && terms.length >= 3) g.open = true;"),
                ("a bare number is a qualifier", "(m.q && !m.a.length", "(!m.a.length")):
            self.assertEqual(js.count(old), 1, name)
            mutated = run(js.replace(old, new), pool, [{"q": q} for q in probes])
            self.assertNotEqual(mutated, base, name)
            if name == "the short spelling is offered":   # the reversal alone: only the 2005 query changes, and it gains exactly the undated spelling
                self.assertEqual([q for q, x, y in zip(probes, mutated, base) if x != y], ["ISO 17025:2005"])
                self.assertEqual(mutated[probes.index("ISO 17025:2005")]["variants"], ["17025 (4)", "17025:2017 (4)"])
        selective = js.replace("if (m && filtering) g.open = true;", "if (m && filtering && terms.length >= 3) g.open = true;")
        self.assertNotEqual(selective, js)
        self.assertTrue(group_faults(all_q, list(want.values()) + extra_shown, run(selective, items, all_q)))   # the committed expectations refuse a group that opens for some searches only


class TestCorrectionLinks(unittest.TestCase):
    parallel_safe = True

    def test_issue_url_prefills_and_strips_embedded_email(self):
        url = build_site.issue_url("https://github.com/polymerindustrycluster/polymer-atlas/",
                                   "Correction: ORG-000001 (Acme jane@acme.com LLC)",
                                   "Record ID: ORG-000001")
        self.assertTrue(url.startswith("https://github.com/polymerindustrycluster/polymer-atlas/issues/new?"))
        self.assertNotIn("jane@acme.com", url)
        self.assertNotIn("%40", url)
        self.assertIn("ORG-000001", url)

    def test_record_feedback_and_lab_links_never_leak_notes_or_email(self):
        class FakeCtx:
            repo_url = "https://github.com/polymerindustrycluster/polymer-atlas"
        rec = {
            "org_id": "ORG-000042",
            "legal_name": "Summit Molding Inc. owner@summit.example",
            "notes": "SECRET_INTERNAL_NOTE_12345",
        }
        block = build_site.record_feedback_block(FakeCtx(), rec, "organization")
        self.assertIn("issues/new?", block)
        self.assertIn("ORG-000042", block)
        self.assertIn("Suggest a correction or update", block)
        self.assertIn('rel="noopener noreferrer"', block)
        self.assertNotIn("SECRET_INTERNAL_NOTE_12345", block)
        self.assertNotIn("owner@summit.example", block)
        self.assertNotIn("%40", block)

        lab_href = build_site.lab_submission_url(FakeCtx())
        self.assertIn("issues/new?", lab_href)
        self.assertIn("Lab+Finder", lab_href)

        res_href = build_site.researcher_feedback_url(FakeCtx(), "ORG-000501", "University of Akron")
        self.assertIn("issues/new?", res_href)
        self.assertIn("ORG-000501", res_href)


if __name__ == "__main__":
    unittest.main()
