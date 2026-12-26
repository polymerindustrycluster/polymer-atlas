#!/usr/bin/env python3
"""Tests for scripts/atlas_mcp_server.py.

Calls the tools against fixtures and an isolated build from the real CSVs.
The tests never need or change build/polymer-atlas.db.  The one
wiring test (build_server) is skipped if the `mcp` package is not installed.

    python3 -m unittest scripts/test_atlas_mcp_server.py
"""
import contextlib
import csv
import hashlib
import io
import json
import os
import shutil
import sqlite3
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
import atlas_mcp_server as srv  # noqa: E402

ORG_COLS = ["org_id", "legal_name", "trade_names", "parent_org_id", "ring_primary", "hq_city",
            "hq_state", "website", "status", "successor_org_id", "verification_tier"]
SITE_COLS = ["site_id", "org_id", "site_name", "site_type", "street_address", "city", "state",
             "zip", "county", "ring_primary", "naics_primary", "processes", "processes_other_note", "materials", "materials_other_note",
             "operating_status", "verification_tier"]
ECO_COLS = ["org_id", "legal_name", "city", "state", "website", "status", "verification_tier",
            "parent_institution_org_id"]
PEOPLE_COLS = ["person_id", "full_name", "institution_org_id", "program_org_id", "role",
               "role_as_published", "research_specialties", "public_profile_url", "sources",
               "verification_tier", "last_verified", "secret_email"]  # extra col must never leak
PROG_COLS = ["program_id", "institution_org_id", "program_name", "program_type", "level",
             "credential_types", "unit_department", "description_1line", "research_areas",
             "specialty_processes", "specialty_materials", "admissions_status", "city", "state",
             "county", "status", "url", "sources", "verification_tier", "last_verified"]
EVD_COLS = ["evidence_id", "record_table", "record_id", "claim_type", "claim_detail",
            "source_class", "source_ref", "observed_date", "tier_effect"]
REL_COLS = ["relationship_id", "from_org_id", "relationship_type", "to_org_id", "effective_from",
            "effective_to", "basis", "source_ref"]
REG_COLS = ["org_id", "registry", "registry_id", "match_basis", "as_of"]
CAP_COLS = ["capability_id", "site_id", "org_id", "capability_type", "term", "provenance",
            "source_ref", "observed_date", "withdrawn_date"]
EVT_COLS = ["event_id", "name", "organizer_org_id"]
EVP_COLS = ["participation_id", "event_id", "org_id", "edition_year", "role", "verification_tier"]


def _make(con, name, cols, rows):
    con.execute(f'CREATE TABLE {name} ({", ".join(c + " TEXT" for c in cols)})')
    con.executemany(f'INSERT INTO {name} VALUES ({",".join("?" * len(cols))})', rows)


def build_fixture(path: Path) -> None:
    con = sqlite3.connect(path)
    _make(con, "organizations", ORG_COLS, [
        ("ORG-000001", "Acme Plastics Inc", "Acme; Acme Molding", None, "1", "Akron", "OH", "https://acme-plastics.com", "active", None, "A"),
        ("ORG-000002", "Acme Holdings LLC", None, None, "3", "Dallas", "TX", "https://acmeholdings.example", "active", None, "B"),
        ("ORG-000003", "Beta Rubber Co", None, "ORG-000002", "1", "Canton", "OH", None, "active", None, "B"),
        ("ORG-000004", "100% Poly_mer", None, None, "2", "Erie", "PA", None, "closed", "ORG-000001", "U"),
    ])
    _make(con, "sites", SITE_COLS, [
        ("SITE-000001", "ORG-000001", "Acme Akron", "manufacturing_plant", "1 Main St", "Akron", "OH", "44301", "Summit", "1", "326199", "injection_molding;extrusion", "", "thermoplastics", "", "active", "A"),
        ("SITE-000002", "ORG-000001", "Acme Canton", "manufacturing_plant", "2 Main St", "Canton", "OH", "44702", "Stark", None, "326199", "blow_molding", "", "thermoplastics;elastomers_rubber", "", "active", "B"),
        ("SITE-000003", "ORG-000003", "Beta Canton", "manufacturing_plant", "3 Main St", "Canton", "OH", "44702", "Stark", "1", "326211", "extrusion_profile", "", "elastomers_rubber", "", "closed", "B"),
        ("SITE-000004", "ORG-000002", "Acme Dallas HQ", "headquarters", "4 Main St", "Dallas", "TX", "75001", "Dallas", "3", "551114", None, "", None, "", "active", "B"),
        ("SITE-000005", "ORG-000001", "Acme Erie", "manufacturing_plant", "5 Main St", "Erie", "PA", "16501", "Erie", "1", "3261", "inject_ion", "", None, "", "active", "C"),
    ])
    _make(con, "ecosystem", ECO_COLS, [
        ("ORG-000501", "University of Akron", "Akron", "OH", "https://uakron.edu", "active", "A", None),
        ("ORG-000502", "Akron Polymer Training Center", "Akron", "OH", None, "active", "U", "ORG-000501"),
    ])
    _make(con, "people", PEOPLE_COLS, [
        ("PERSON-000001", "Ada Lovelace", "ORG-000501", "PROG-000001", "professor", "Professor of Polymer Science",
         "polymer_synthesis;recycling_circularity", "https://uakron.edu/ada", "https://uakron.edu/ada", "A", "2026-10-29", "ada@private.example"),
        ("PERSON-000002", "Grace Hopper", "ORG-000501", None, "associate_professor", "Associate Professor",
         "coatings", "https://uakron.edu/grace", "https://uakron.edu/grace", "A", "2026-10-29", "grace@private.example"),
    ])
    _make(con, "programs", PROG_COLS, [
        ("PROG-000001", "ORG-000501", "Polymer Engineering BS", "degree", "bachelor", "bs", "Engineering", "Polymer engineering degree",
         "polymer_synthesis", "extrusion", "thermoplastics", "admitting", "Akron", "OH", "Summit", "active", "https://uakron.edu/p", "https://uakron.edu/p", "A", "2026-10-30"),
        ("PROG-000002", "ORG-000501", "Marine Biology", "degree", "bachelor", "bs", "Biology", "Fish", None, None, None, "admitting", "Akron", "OH", "Summit", "active", None, "x", "B", "2026-10-30"),
    ])
    con.execute("CREATE VIEW institution_programs AS SELECT p.*, e.legal_name AS institution_name "
                "FROM programs p LEFT JOIN ecosystem e ON e.org_id = p.institution_org_id")
    _make(con, "evidence", EVD_COLS, [
        ("EVD-000001", "organizations", "ORG-000001", "existence", "Acme exists", "own_site", "https://acme-plastics.com", "2026-10-30", "supports_A"),
        ("EVD-000002", "sites", "SITE-000001", "existence", "plant exists", "own_site", "https://acme-plastics.com/akron", "2026-10-30", "supports_A"),
        ("EVD-000003", "organizations", "ORG-000002", "existence", "Holdings exists", "sos", "https://sos.example", "2026-10-30", "supports_B"),
    ])
    _make(con, "relationships", REL_COLS, [
        ("REL-000001", "ORG-000002", "parent_of", "ORG-000003", None, None, "generated", "organizations.csv"),
    ])
    _make(con, "registry_links", REG_COLS, [("ORG-000001", "LEI", "ABC123", "exact", "2026-10-28")])
    _make(con, "site_capabilities", CAP_COLS, [
        ("CAP-000001", "SITE-000001", "ORG-000001", "process", "injection_molding", "company_disclosed", "https://acme-plastics.com", "2026-10-29", None),
        ("CAP-000002", "SITE-000002", "ORG-000001", "material", "elastomers_rubber", "company_disclosed", "https://acme-plastics.com", "2026-10-29", None),
        ("CAP-000003", "SITE-000003", "ORG-000003", "material", "elastomers_rubber", "directory_assigned", "https://dir.example", "2026-10-29", "2026-10-31"),
    ])
    con.execute("CREATE VIEW org_capability_rollup AS SELECT org_id, capability_type, term, count(*) AS site_count, "
                "max(observed_date) AS latest_observed_date FROM site_capabilities GROUP BY org_id, capability_type, term")
    _make(con, "events", EVT_COLS, [("EVT-000001", "NPE", "ORG-000501")])
    _make(con, "event_participation", EVP_COLS, [("EPA-000001", "EVT-000001", "ORG-000001", "2024", "exhibitor", "B")])
    con.commit()
    con.close()


class WithheldValues(unittest.TestCase):
    """Plant the §4.24 defect even if a later re-read clears the real holds."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        checkout = mock.patch.object(srv, "ROOT", Path(tmp.name))
        checkout.start()
        self.addCleanup(checkout.stop)
        self.local_caps = srv.ROOT / "data/site_capabilities.csv"
        self.local_caps.parent.mkdir()
        self.local_caps.write_text("capability_id,site_id,capability_type,term,review_status\n"
                                   "CAP-000005,SITE-000002,process,injection_molding,\n")
        self.db = Path(tmp.name) / "old.db"
        build_fixture(self.db)
        con = sqlite3.connect(self.db)
        _make(con, "value_basis", ["record_table", "record_id", "field", "value", "basis"], [
            ("sites", "SITE-001891", "processes", "injection_molding", "not_found_pending_refetch"),
            ("sites", "SITE-001891", "processes", "injection_molding_lsr_silicone", "not_yet_checked"),
            ("sites", "SITE-001891", "markets_served", "dental", "not_found_pending_refetch"),
            ("organizations", "ORG-000001", "markets_served", "marine", "not_found_pending_refetch"),
            ("organizations", "ORG-000001", "processes", "lamination", "not_found_pending_refetch"),
        ])
        con.executescript("""
            ALTER TABLE sites ADD COLUMN notes TEXT;
            UPDATE sites SET notes='Injection Molding' WHERE site_id='SITE-000001';
            ALTER TABLE sites ADD COLUMN markets_served TEXT;
            UPDATE sites SET site_id='SITE-001891', processes='injection_molding; injection_molding_lsr_silicone',
                markets_served='dental;marine' WHERE site_id='SITE-000001';
            ALTER TABLE organizations ADD COLUMN markets_served TEXT;
            ALTER TABLE organizations ADD COLUMN processes TEXT;
            UPDATE organizations SET processes='lamination;injection_molding', markets_served='dental;marine'
                WHERE org_id='ORG-000001';
            ALTER TABLE evidence ADD COLUMN notes TEXT;
            UPDATE evidence SET record_id='SITE-001891', claim_detail='process: injection_molding',
                notes='Dental Equipment' WHERE evidence_id='EVD-000002';
            UPDATE evidence SET claim_detail='Injection Molding', notes='Markets: Marine'
                WHERE evidence_id='EVD-000001';
            UPDATE site_capabilities SET site_id='SITE-001891' WHERE capability_id='CAP-000001';
            INSERT INTO site_capabilities VALUES
                ('CAP-000004','SITE-001891','ORG-000001','market','dental','company_disclosed','x','2026-11-01',NULL),
                ('CAP-000005','SITE-000002','ORG-000001','process','injection_molding','company_disclosed','x','2026-10-01',NULL);
        """)
        con.close()
        srv.configure(self.db)
        self.addCleanup(srv.configure, srv.DEFAULT_DB)

    def test_legacy_site_tag_holds_before_count_and_limit(self):
        con = sqlite3.connect(self.db)
        con.executescript("""
            UPDATE sites SET site_id='SITE-002874', processes='color_masterbatch;custom_compounding',
                materials='inks_colorants_masterbatch;thermoplastics',
                notes='Color Masterbatch, custom_compounding. Band 50-99.' WHERE site_id='SITE-001891';
            UPDATE evidence SET record_id='SITE-002874', claim_detail='Inks / Colorants & Masterbatch',
                notes='color_masterbatch; sibling note' WHERE evidence_id='EVD-000002';
        """)
        con.close()
        for query in (dict(process="COLOR_MASTERBATCH"), dict(material="inks_colorants_masterbatch"),
                      dict(material="thermoplastics;inks_colorants_masterbatch")):
            found = srv.find_sites(limit=1, **query)
            self.assertEqual((found["total_matching"], found["rows"]), (0, []))
        row, = srv.find_sites(county="Summit", material="thermoplastics", limit=1)["rows"]
        record = srv.get_record("SITE-002874")
        for site in (record["record"], row):
            self.assertEqual((site["processes"], site["materials"]), ("custom_compounding", "thermoplastics"))
        self.assertIn("custom_compounding. Band 50-99.", record["record"]["notes"])
        for result in (record, srv.get_record("EVD-000002")):
            self.assertNotIn("masterbatch", str(result).lower())
            self.assertIn("sibling note", str(result))

    def test_site_001891_exact_hold_preserves_sibling_and_precedes_count_limit(self):
        for query in ("injection_molding", "INJECTION_MOLDING; injection_molding_lsr_silicone"):
            res = srv.find_sites(process=query, limit=1)
            self.assertEqual((res["total_matching"], res["rows"]), (0, []))
        for filters in ({}, {"process": "INJECTION_MOLDING_LSR_SILICONE"}):
            row, = srv.find_sites(county="Summit", **filters)["rows"]
            self.assertEqual(row["site_id"], "SITE-001891")
            self.assertEqual(row["processes"], "injection_molding_lsr_silicone")
        site = srv.get_record("SITE-001891")["record"]
        self.assertEqual((site["processes"], site["markets_served"]), ("injection_molding_lsr_silicone", "marine"))
        self.assertNotIn("Injection Molding", str(site))
        org = srv.get_record("ORG-000001")["record"]
        self.assertEqual((org["processes"], org["markets_served"]), ("injection_molding", "dental"))

    def test_capability_count_direct_id_links_and_rollup(self):
        for withdrawn in (False, True):
            res = srv.find_capabilities("injection", include_withdrawn=withdrawn, limit=1)
            self.assertEqual((res["total_matching"], res["distinct_sites_matching"]), (1, 1))
            self.assertEqual(res["rows"][0]["capability_id"], "CAP-000005")
        self.assertEqual(srv.find_capabilities("dental")["rows"], [])
        with self.assertRaises(srv.AtlasError):
            srv.get_record("CAP-000001")
        self.assertEqual(srv.get_record("SITE-001891")["capabilities"], [])
        caps = srv.get_record("ORG-000001")["capability_rollup"]
        self.assertEqual({r["term"] for r in caps}, {"injection_molding", "elastomers_rubber"})
        tag, = [r for r in caps if r["term"] == "injection_molding"]
        self.assertEqual((tag["site_count"], tag["latest_observed_date"]), (1, "2026-10-01"))

    def test_direct_and_nested_evidence_follow_release(self):
        for rid in ("SITE-001891", "ORG-000001"):
            linked, = srv.get_record(rid)["evidence"]["rows"]
            direct = srv.get_record(linked["evidence_id"])["record"]
            for row in (linked, direct):
                for col in ("claim_detail", "notes"):
                    self.assertEqual(row[col], "[withheld from this release]")

    def test_held_markets_in_direct_and_linked_notes(self):
        for token, note in (("water_wastewater", "Water / Wastewater"),
                            ("cosmetics_personal_care", "Cosmetics and Personal Care")):
            with self.subTest(token=token), contextlib.closing(sqlite3.connect(self.db)) as con:
                con.execute("INSERT INTO value_basis VALUES ('organizations','ORG-000001','markets_served',?,'not_found_pending_refetch')", (token,))
                con.execute("UPDATE evidence SET notes=? WHERE evidence_id='EVD-000001'", (note,))
                con.commit()
                linked, = srv.get_record("ORG-000001")["evidence"]["rows"]
                direct = srv.get_record("EVD-000001")["record"]
                self.assertEqual([linked["notes"], direct["notes"]], ["[withheld from this release]"] * 2)

    def test_capability_hold_legacy_and_database_union(self):
        with self.local_caps.open("a") as out:
            out.write("CAP-000002,SITE-000002,material,elastomers_rubber,review_hold\n")
        self.assertEqual(srv.as_of()["status"], "legacy")
        for include in (False, True):
            res = srv.find_capabilities("elastomers", include_withdrawn=include, limit=1)
            self.assertEqual(res["total_matching"], int(include))
            self.assertEqual(res["distinct_sites_matching"], int(include))
            self.assertEqual([r["capability_id"] for r in res["rows"]], ["CAP-000003"] if include else [])
        with self.assertRaises(srv.AtlasError):
            srv.get_record("CAP-000002")
        self.assertEqual([r["capability_id"] for r in srv.get_record("SITE-000002")["capabilities"]], ["CAP-000005"])
        self.assertEqual([r["term"] for r in srv.get_record("ORG-000001")["capability_rollup"]], ["injection_molding"])
        with contextlib.closing(sqlite3.connect(self.db)) as con:
            con.executescript("""
                ALTER TABLE site_capabilities ADD COLUMN review_status TEXT;
                UPDATE site_capabilities SET review_status='review_hold' WHERE capability_id='CAP-000005';
            """)
        with contextlib.closing(sqlite3.connect(self.db)) as con:
            con.executescript("""
                CREATE TABLE atlas_build(source_sha256, git_revision, builder_sha256, built_utc);
                INSERT INTO atlas_build VALUES ('old','old','old','2026-10-31');
            """)
        revision = mock.patch.object(srv.build_sqlite, "git_revision", return_value="new")
        revision.start()
        self.addCleanup(revision.stop)
        self.assertEqual(srv.as_of()["status"], "stale")
        self.assertEqual(srv.get_record("SITE-000002")["capabilities"], [])
        self.assertEqual(srv.find_capabilities("injection", include_withdrawn=True)["total_matching"], 0)
        self.assertEqual(srv.get_record("ORG-000001")["capability_rollup"], [])
        self.assertIn("review", srv.run_select("SELECT * FROM site_capabilities")["warning"])
        with contextlib.closing(sqlite3.connect(self.db)) as con:
            con.executescript("UPDATE site_capabilities SET review_status='unknown' WHERE capability_id='CAP-000005'")
        with self.assertRaises(srv.AtlasError):
            srv.find_capabilities("injection")

    def test_unreadable_local_hold_is_not_an_empty_list(self):
        for body in ("", "capability_id,review_status\nCAP-000002,bad\n",
                     "capability_id,site_id,capability_type,term,review_status\nCAP-000002,S,m,t\n"):
            self.local_caps.write_text(body)
            with self.assertRaises(srv.AtlasError):
                srv.find_capabilities("elastomers")
        self.local_caps.unlink()
        with self.assertRaises(srv.AtlasError):
            srv.get_record("CAP-000002")

    def test_older_build_obeys_new_local_hold_without_lifting_its_own(self):
        local = srv.ROOT / "data"
        local.mkdir(exist_ok=True)
        (local / "value_basis.csv").write_text(
            "record_table,record_id,field,value,basis\n"
            "sites,SITE-000002,processes,blow_molding,not_found_pending_refetch\n", encoding="utf-8")
        self.assertEqual(srv.find_sites(process="blow_molding")["total_matching"], 0)
        self.assertEqual(srv.find_sites(process="injection_molding")["total_matching"], 0)
        self.assertIsNone(srv.get_record("SITE-000002")["record"]["processes"])

    def test_raw_sql_explicit_and_legacy_build_warned_despite_future_mtime(self):
        os.utime(self.db, (2_000_000_000, 2_000_000_000))
        raw = srv.run_select("SELECT processes FROM sites WHERE has_token(processes, 'injection_molding')")
        self.assertEqual(len(raw["rows"]), 1)
        self.assertIn("injection_molding;", raw["rows"][0]["processes"])
        self.assertIn("withheld", raw["warning"])
        self.assertEqual(raw["as_of"]["status"], "legacy")
        self.assertIn("warning", raw["as_of"])
        self.assertIn("unknown", raw["as_of"]["cite"])


class DerivedDatabase(unittest.TestCase):
    """Use the real canonical inputs in a private build, separate from the site test's build/."""

    @classmethod
    def setUpClass(cls):
        import build_sqlite
        tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        cls.db = Path(tmp.name) / "atlas.db"
        with contextlib.redirect_stdout(io.StringIO()):
            build_sqlite.build(cls.db)
        srv.configure(cls.db)
        cls.addClassCleanup(srv.configure, srv.DEFAULT_DB)

    def test_pic18_withheld_site_processes(self):
        from regions import PIC18
        with (srv.ROOT / "data/sites_OH.csv").open(encoding="utf-8", newline="") as f:
            sites = {r["site_id"]: r for r in csv.DictReader(f)
                     if r["county"] in PIC18 and r["operating_status"] == "active" and r["verification_tier"] in ("A", "B", "C")}
        with (srv.ROOT / "data/value_basis.csv").open(encoding="utf-8", newline="") as f:
            held = [(r["record_id"], r["value"]) for r in csv.DictReader(f)
                    if r["record_table"] == "sites" and r["record_id"] in sites and r["field"] == "processes"
                    and r["basis"] == "not_found_pending_refetch"]
        if not held:
            self.skipTest("No active tier A-C PIC-18 sites with held processes in the current CSVs")
        self.assertEqual(len(held), len(set(held)))
        # Re-reads can lift real holds. The independent plant above always exercises the exact sibling case.
        for sid, value in held:
            with self.subTest(site=sid, token=value):
                self.assertIn(value, sites[sid]["processes"].split(";"))
                row = srv.get_record(sid)["record"]
                self.assertNotIn(value, (row["processes"] or "").split(";"))
                r = srv.find_sites(state="OH", county=sites[sid]["county"], process=value, limit=srv.MAX_LIMIT)
                self.assertEqual(r["total_matching"], r["returned"])
                self.assertNotIn(sid, {s["site_id"] for s in r["rows"]})

    def test_build_digest_and_backdated_source_change(self):
        data = srv.ROOT / "data"
        hashes = {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in data.glob("*.csv")}
        digest = hashlib.sha256(json.dumps(hashes, sort_keys=True).encode()).hexdigest()
        built = srv.as_of()
        self.assertEqual(built["source_sha256"], digest)
        self.assertEqual(built["status"], "current" if built["build_revision"] != "unknown" else "unverified")
        self.assertIn(digest, built["cite"])
        self.assertTrue(srv.release.build_is_current(data, self.db.parent, self.db))
        with tempfile.TemporaryDirectory() as tmp, mock.patch.object(srv, "ROOT", Path(tmp)):
            copy = Path(tmp) / "data"
            copy.mkdir()
            for p in data.glob("*.csv"):
                shutil.copy2(p, copy / p.name)
            changed = copy / "members.csv"  # neither a shard nor value_basis
            changed.write_bytes(changed.read_bytes() + b"\n")
            os.utime(changed, (1, 1))
            os.utime(self.db, (2_000_000_000, 2_000_000_000))
            self.assertFalse(srv.release.build_is_current(copy, self.db.parent, self.db))
            stale = srv.run_select("SELECT 1")["as_of"]
        self.assertEqual(stale["status"], "stale")
        self.assertIn("data", stale["warning"])
        self.assertEqual(stale["cite"], built["cite"])
        self.assertEqual(stale["db_built_utc"], built["db_built_utc"])

    def test_revision_drift_and_unavailable_checkout(self):
        built = srv.as_of()
        with mock.patch.object(srv.build_sqlite, "git_revision", return_value="unknown"):
            self.assertEqual(srv.as_of()["status"], "unverified")
        if built["build_revision"] != "unknown":
            with mock.patch.object(srv.build_sqlite, "git_revision", return_value="f" * 40):
                result = srv.as_of()
            self.assertEqual(result["status"], "stale")
            self.assertIn("git revision", result["warning"])
            self.assertEqual(result["cite"], built["cite"])


class AtlasToolTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls._tmp = tempfile.TemporaryDirectory()
        cls.db = Path(cls._tmp.name) / "fixture.db"
        build_fixture(cls.db)

    @classmethod
    def tearDownClass(cls):
        cls._tmp.cleanup()

    def setUp(self):
        srv.configure(self.db)

    # ---- provenance -------------------------------------------------------
    def test_as_of_on_every_tool(self):
        for res in (
            srv.search_organizations("acme"), srv.get_record("ORG-000001"), srv.find_sites(),
            srv.find_capabilities("rubber"), srv.find_programs(), srv.find_people(),
            srv.run_select("select 1 as x"), srv.schema_info(),
        ):
            self.assertIn("as_of", res)
            self.assertIn("git_head", res["as_of"])
            self.assertRegex(res["as_of"]["db_built_utc"], r"^\d{4}-\d\d-\d\dT")
            self.assertIn("cite", res["as_of"])

    def test_missing_db_has_helpful_error(self):
        srv.configure(Path(self._tmp.name) / "nope.db")
        with self.assertRaises(srv.AtlasError) as cm:
            srv.schema_info()
        self.assertIn("build_sqlite.py", str(cm.exception))

    # ---- search_organizations --------------------------------------------
    def test_search_name_and_trade_names(self):
        r = srv.search_organizations("acme")
        self.assertEqual(r["total_matching"], 2)
        self.assertEqual({x["org_id"] for x in r["rows"]}, {"ORG-000001", "ORG-000002"})
        r = srv.search_organizations("molding")  # trade name only
        self.assertEqual([x["org_id"] for x in r["rows"]], ["ORG-000001"])

    def test_search_filters_and_limit(self):
        self.assertEqual([x["org_id"] for x in srv.search_organizations("acme", state="tx")["rows"]], ["ORG-000002"])
        self.assertEqual([x["org_id"] for x in srv.search_organizations("acme", ring=1)["rows"]], ["ORG-000001"])
        self.assertEqual(srv.search_organizations("acme", limit=1)["returned"], 1)
        self.assertEqual(srv.search_organizations("acme", limit=1)["total_matching"], 2)

    def test_search_like_wildcards_are_literal(self):
        self.assertEqual(srv.search_organizations("%")["total_matching"], 1)  # only '100% Poly_mer'
        self.assertEqual(srv.search_organizations("poly_mer")["total_matching"], 1)
        self.assertEqual(srv.search_organizations("polyxmer")["total_matching"], 0)

    def test_search_domain_and_ecosystem(self):
        self.assertEqual(srv.search_organizations("acme-plastics.com")["rows"][0]["org_id"], "ORG-000001")
        self.assertEqual(srv.search_organizations("akron")["total_matching"], 0)
        r = srv.search_organizations("akron", include_ecosystem=True)
        self.assertEqual(r["total_matching"], 2)
        self.assertTrue(all(x["record_table"] == "ecosystem" and x["ring_primary"] == "5" for x in r["rows"]))

    def test_search_requires_query(self):
        with self.assertRaises(srv.AtlasError):
            srv.search_organizations("  ")

    # ---- get_record -------------------------------------------------------
    def test_get_org_links(self):
        r = srv.get_record("org-000002")
        self.assertEqual(r["record"]["legal_name"], "Acme Holdings LLC")
        self.assertEqual([c["org_id"] for c in r["children"]], ["ORG-000003"])
        self.assertEqual(r["sites_total"], 1)
        self.assertEqual(r["evidence"]["total"], 1)
        self.assertEqual(r["relationships"][0]["relationship_id"], "REL-000001")
        r = srv.get_record("ORG-000003")
        self.assertEqual(r["parent"]["org_id"], "ORG-000002")
        r = srv.get_record("ORG-000004")
        self.assertEqual(r["successor"]["org_id"], "ORG-000001")
        r = srv.get_record("ORG-000001")
        self.assertEqual(r["registry_links"][0]["registry"], "LEI")
        self.assertEqual(r["sites_total"], 3)
        self.assertTrue(r["capability_rollup"])
        self.assertEqual(r["event_participation"][0]["event_id"], "EVT-000001")

    def test_get_ecosystem_org(self):
        r = srv.get_record("ORG-000501")
        self.assertEqual(r["record_table"], "ecosystem")
        self.assertEqual([p["program_id"] for p in r["programs"]], ["PROG-000001", "PROG-000002"])
        self.assertEqual(r["people_total"], 2)
        r = srv.get_record("ORG-000502")
        self.assertEqual(r["parent_institution"]["org_id"], "ORG-000501")

    def test_get_other_ids(self):
        r = srv.get_record("SITE-000001")
        self.assertEqual(r["organization"]["org_id"], "ORG-000001")
        self.assertEqual(r["evidence"]["total"], 1)
        self.assertEqual(r["capabilities"][0]["term"], "injection_molding")
        self.assertEqual(srv.get_record("PROG-000001")["people"][0]["person_id"], "PERSON-000001")
        self.assertEqual(srv.get_record("EVD-000002")["subject"]["site_id"], "SITE-000001")
        self.assertEqual(srv.get_record("REL-000001")["to_org"]["org_id"], "ORG-000003")
        self.assertEqual(srv.get_record("CAP-000001")["site"]["site_id"], "SITE-000001")
        self.assertEqual(srv.get_record("EVT-000001")["participation_total"], 1)

    def test_person_record_exposes_only_public_columns(self):
        r = srv.get_record("PERSON-000001")
        self.assertEqual(set(r["record"]), set(srv.PEOPLE_PUBLIC_COLUMNS))
        self.assertNotIn("secret_email", r["record"])
        self.assertEqual(r["institution"]["org_id"], "ORG-000501")
        self.assertEqual(r["program"]["program_id"], "PROG-000001")
        # nested people lists on other records are filtered too
        for p in srv.get_record("ORG-000501")["people"] + srv.get_record("PROG-000001")["people"]:
            self.assertNotIn("secret_email", p)

    def test_get_record_errors(self):
        for bad in ("", "FOO-000001", "ORG-999999", "SITE-999999"):
            with self.assertRaises(srv.AtlasError, msg=bad):
                srv.get_record(bad)

    # ---- find_sites -------------------------------------------------------
    def ids(self, res):
        return [r["site_id"] for r in res["rows"]]

    def test_find_sites_defaults_to_active(self):
        r = srv.find_sites()
        self.assertEqual(r["total_matching"], 4)
        self.assertNotIn("SITE-000003", self.ids(r))
        self.assertEqual(srv.find_sites(operating_status="any")["total_matching"], 5)
        self.assertEqual(srv.find_sites(operating_status=None)["total_matching"], 5)
        self.assertEqual(self.ids(srv.find_sites(operating_status="closed")), ["SITE-000003"])

    def test_find_sites_geo_and_naics(self):
        self.assertEqual(self.ids(srv.find_sites(state="oh", county="Stark County")), ["SITE-000002"])
        self.assertEqual(self.ids(srv.find_sites(state="OH", county="summit")), ["SITE-000001"])
        self.assertEqual(set(self.ids(srv.find_sites(naics_prefix="3261"))), {"SITE-000001", "SITE-000002", "SITE-000005"})
        with self.assertRaises(srv.AtlasError):
            srv.find_sites(naics_prefix="32x")

    def test_find_sites_process_is_token_match_not_substring(self):
        self.assertEqual(self.ids(srv.find_sites(process="extrusion")), ["SITE-000001"])  # not extrusion_profile (closed anyway)
        self.assertEqual(self.ids(srv.find_sites(process="extrusion", operating_status="any")), ["SITE-000001"])
        self.assertEqual(self.ids(srv.find_sites(process="molding")), [])               # substring of injection_molding
        self.assertEqual(self.ids(srv.find_sites(process="injection_molding")), ["SITE-000001"])
        self.assertEqual(self.ids(srv.find_sites(process="INJECTION_MOLDING; extrusion")), ["SITE-000001"])
        self.assertEqual(self.ids(srv.find_sites(process="injection_molding;blow_molding")), [])
        self.assertEqual(self.ids(srv.find_sites(process="injectionxmolding")), [])      # '_' not a wildcard

    def test_find_sites_material_token_match(self):
        self.assertEqual(self.ids(srv.find_sites(material="elastomers_rubber")), ["SITE-000002"])
        self.assertEqual(set(self.ids(srv.find_sites(material="thermoplastics"))), {"SITE-000001", "SITE-000002"})
        self.assertEqual(self.ids(srv.find_sites(material="plastics")), [])

    def test_find_sites_ring_falls_back_to_org(self):
        # SITE-000002 has NULL ring_primary; operating org ORG-000001 is Ring 1
        self.assertIn("SITE-000002", self.ids(srv.find_sites(ring="1")))
        self.assertEqual(self.ids(srv.find_sites(ring=3)), ["SITE-000004"])

    def test_find_sites_total_vs_limit_and_unit(self):
        r = srv.find_sites(limit=1)
        self.assertEqual((r["returned"], r["total_matching"]), (1, 4))
        self.assertIn("sites", r["unit"])
        self.assertEqual(r["rows"][0]["org_name"], "Acme Plastics Inc")

    # ---- find_capabilities -----------------------------------------------
    def test_find_capabilities(self):
        r = srv.find_capabilities("rubber")
        self.assertEqual([x["capability_id"] for x in r["rows"]], ["CAP-000002"])  # CAP-3 withdrawn
        r = srv.find_capabilities("rubber", include_withdrawn=True)
        self.assertEqual(r["total_matching"], 2)
        self.assertEqual(r["distinct_sites_matching"], 2)
        self.assertEqual(srv.find_capabilities("rubber", state="TX")["total_matching"], 0)
        self.assertEqual(srv.find_capabilities("injection")["rows"][0]["org_name"], "Acme Plastics Inc")
        with self.assertRaises(srv.AtlasError):
            srv.find_capabilities("")

    # ---- find_programs / find_people -------------------------------------
    def test_find_programs(self):
        r = srv.find_programs("polymer")
        self.assertEqual([p["program_id"] for p in r["rows"]], ["PROG-000001"])
        self.assertEqual(r["rows"][0]["institution_name"], "University of Akron")
        self.assertEqual(srv.find_programs(state="OH")["total_matching"], 2)
        self.assertEqual(srv.find_programs("thermoplastics")["total_matching"], 1)
        self.assertEqual(srv.find_programs(state="TX")["total_matching"], 0)

    def test_find_people_public_columns_only(self):
        r = srv.find_people()
        self.assertEqual(r["total_matching"], 2)
        allowed = set(srv.PEOPLE_PUBLIC_COLUMNS) | {"institution_name"}
        for row in r["rows"]:
            self.assertLessEqual(set(row), allowed)
            self.assertNotIn("secret_email", row)
        self.assertNotIn("private.example", repr(r))

    def test_find_people_filters(self):
        self.assertEqual([p["full_name"] for p in srv.find_people(specialty="recycling_circularity")["rows"]], ["Ada Lovelace"])
        self.assertEqual(srv.find_people(specialty="recycling")["total_matching"], 0)  # token, not substring
        self.assertEqual(srv.find_people(institution="akron")["total_matching"], 2)
        self.assertEqual(srv.find_people(institution="ORG-000501", specialty="coatings")["rows"][0]["full_name"], "Grace Hopper")
        self.assertEqual(srv.find_people(institution="Ohio State")["total_matching"], 0)

    # ---- run_select -------------------------------------------------------
    def test_run_select_ok(self):
        r = srv.run_select("SELECT count(*) AS n FROM sites WHERE state='OH'")
        self.assertEqual(r["rows"], [{"n": 3}])
        self.assertEqual(r["columns"], ["n"])
        r = srv.run_select("WITH t AS (SELECT state FROM sites) SELECT state, count(*) c FROM t GROUP BY 1 ORDER BY 1;")
        self.assertEqual(r["returned"], 3)
        r = srv.run_select("select 'a;b' as x -- trailing comment\n;  ")
        self.assertEqual(r["rows"], [{"x": "a;b"}])
        r = srv.run_select("select site_id from sites where has_token(processes, 'extrusion')")
        self.assertEqual([x["site_id"] for x in r["rows"]], ["SITE-000001"])

    def test_run_select_row_cap(self):
        r = srv.run_select("SELECT site_id FROM sites", limit=2)
        self.assertEqual((r["returned"], r["truncated"]), (2, True))
        r = srv.run_select("SELECT site_id FROM sites", limit=10)
        self.assertEqual((r["returned"], r["truncated"]), (5, False))
        r = srv.run_select("WITH RECURSIVE n(i) AS (SELECT 1 UNION ALL SELECT i+1 FROM n WHERE i<5000) SELECT i FROM n", limit=10**6)
        self.assertEqual(r["returned"], srv.MAX_RUN_SELECT_ROWS)
        self.assertTrue(r["truncated"])

    def test_run_select_rejects_writes_and_ddl(self):
        bad = [
            "INSERT INTO sites (site_id) VALUES ('SITE-X')",
            "insert into organizations select * from organizations",
            "UPDATE sites SET city='X'",
            "DELETE FROM sites",
            "REPLACE INTO sites (site_id) VALUES ('X')",
            "DROP TABLE sites",
            "CREATE TABLE t (a)",
            "ALTER TABLE sites ADD COLUMN z",
            "ATTACH DATABASE ':memory:' AS m",
            "ATTACH DATABASE '/tmp/evil.db' AS evil",
            "DETACH DATABASE main",
            "PRAGMA query_only=OFF",
            "PRAGMA writable_schema=ON",
            "PRAGMA journal_mode=DELETE",
            "VACUUM",
            "VACUUM INTO '/tmp/copy.db'",
            "BEGIN",
            "COMMIT",
            "EXPLAIN SELECT 1",
            "",
            "   ;  ",
            "-- only a comment",
        ]
        for sql in bad:
            with self.subTest(sql=sql), self.assertRaises(srv.AtlasError):
                srv.run_select(sql)

    def test_run_select_rejects_cte_wrapped_writes(self):
        for sql in (
            "WITH t AS (SELECT 1) INSERT INTO sites (site_id) SELECT 'X' FROM t",
            "WITH t AS (SELECT 1) UPDATE sites SET city='X'",
            "WITH t AS (SELECT 1) DELETE FROM sites",
        ):
            with self.subTest(sql=sql), self.assertRaises(srv.AtlasError):
                srv.run_select(sql)
        self.assertEqual(srv.run_select("select count(*) n from sites")["rows"], [{"n": 5}])

    def test_run_select_rejects_multiple_statements(self):
        for sql in (
            "SELECT 1; SELECT 2",
            "SELECT 1; DELETE FROM sites",
            "SELECT 1;; SELECT 2",
            "SELECT 1; -- c\nSELECT 2",
            "SELECT 1 /* c */ ; /* d */ DROP TABLE sites",
            "SELECT 'x'; 'y'",
        ):
            with self.subTest(sql=sql), self.assertRaises(srv.AtlasError):
                srv.run_select(sql)

    def test_run_select_hidden_write_inside_comment_or_string_is_inert(self):
        r = srv.run_select("SELECT 'DELETE FROM sites; DROP TABLE sites' AS s /* ; DELETE FROM sites */")
        self.assertEqual(r["rows"][0]["s"], "DELETE FROM sites; DROP TABLE sites")
        self.assertEqual(srv.run_select("select count(*) n from sites")["rows"], [{"n": 5}])

    def test_connection_is_physically_read_only(self):
        con = srv._connect()
        try:
            for stmt in ("DELETE FROM sites", "CREATE TABLE zz (a)", "INSERT INTO sites (site_id) VALUES ('X')"):
                with self.subTest(stmt=stmt), self.assertRaises(sqlite3.OperationalError):
                    con.execute(stmt)
            self.assertEqual(con.execute("PRAGMA query_only").fetchone()[0], 1)
        finally:
            con.close()
        # and the file itself is untouched
        chk = sqlite3.connect(self.db)
        self.assertEqual(chk.execute("select count(*) from sites").fetchone()[0], 5)
        chk.close()

    def test_mode_ro_even_without_query_only(self):
        uri = f"file:{self.db.as_posix()}?mode=ro"
        con = sqlite3.connect(uri, uri=True)
        with self.assertRaises(sqlite3.OperationalError):
            con.execute("DELETE FROM sites")
        con.close()

    # ---- schema_info ------------------------------------------------------
    def test_schema_info(self):
        r = srv.schema_info()
        by = {t["name"]: t for t in r["tables"]}
        self.assertEqual(by["sites"]["rows"], 5)
        self.assertEqual(by["sites"]["type"], "table")
        self.assertIn("site_id", by["sites"]["columns"])
        self.assertEqual(by["institution_programs"]["type"], "view")
        self.assertIn("docs/SCHEMA.md", r["docs"]["schema"])
        self.assertIn("AGENTS.md", r["docs"]["protocol"])
        self.assertIn("unit", r["counting_honesty"])
        self.assertIn("§7", r["counting_honesty"])
        self.assertIn("read-only", r["read_only"])
        self.assertIn("PR/packet", r["read_only"])

    # ---- MCP wiring -------------------------------------------------------
    def test_build_server_registers_all_tools_read_only(self):
        try:
            import anyio
            server = srv.build_server()
        except ImportError:
            self.skipTest("mcp package not installed")
        tools = anyio.run(server.list_tools)
        self.assertEqual({t.name for t in tools}, {f.__name__ for f in srv.TOOLS})
        self.assertEqual(len(tools), 11)
        for t in tools:
            self.assertTrue(t.annotations and t.annotations.read_only_hint, t.name)


class LabFinderToolsTests(unittest.TestCase):
    """Tests for find_lab_offerings, find_equipment, find_lab_accreditations, and get_record Lab Finder prefixes."""

    @classmethod
    def setUpClass(cls):
        cls._tmp = tempfile.TemporaryDirectory()
        cls.db = Path(cls._tmp.name) / "lab_fixture.db"
        build_fixture(cls.db)
        con = sqlite3.connect(cls.db)
        _make(con, "value_basis", ["record_table", "record_id", "field", "value", "basis"], [])
        _make(con, "test_methods", [
            "method_id", "standard_code", "name", "family", "aliases", "source_ref", "observed_date", "created_by",
        ], [
            ("TST-000001", "ASTM D638", "Tensile properties of plastics", "Mechanical", "Plastic tensile", "https://ardl.example", "2026-12-14", "test"),
            ("TST-000002", "ASTM D3418", "Transition temperatures by DSC", "Thermal", "DSC melting", "https://ardl.example", "2026-12-14", "test"),
            ("TST-000003", "ASTM D412", "Vulcanized rubber tension", "Mechanical", "Rubber tensile", "https://ardl.example", "2026-12-14", "test"),
        ])
        _make(con, "equipment", [
            "equipment_id", "host_org_id", "site_id", "program_id", "name", "equipment_class",
            "access_mode", "source_ref", "observed_date", "withdrawn_date", "created_by", "notes",
        ], [
            ("EQP-000001", "ORG-000501", None, "PROG-000001", "TA Instruments DSC Q2000", "dsc", "fee_for_service", "https://uakron.edu/lab", "2026-12-10", None, "test", "Thermal lab"),
            ("EQP-000002", "ORG-000002", "SITE-000004", None, "Instron 5969 Tensile Frame", "universal_testing_machine", "not_stated", "https://acmeholdings.example/lab", "2026-12-10", None, "test", "Dallas mechanical"),
            ("EQP-000003", "ORG-000001", "SITE-000001", None, "Retired Capillary Rheometer", "capillary_rheometer", "fee_for_service", "https://acme-plastics.com/old", "2026-10-01", "2026-12-01", "test", "Retired"),
        ])
        _make(con, "lab_test_offerings", [
            "offering_id", "method_id", "host_org_id", "site_id", "program_id", "equipment_id",
            "material", "restrictions", "access_mode", "source_ref", "observed_date", "withdrawn_date", "created_by", "request_url",
        ], [
            ("LTO-000001", "TST-000001", "ORG-000001", "SITE-000001", None, None, "Hard plastics", "", "fee_for_service", "https://acme-plastics.com/d638", "2026-12-14", None, "test", "https://acme-plastics.com/quote"),
            ("LTO-000002", "TST-000002", "ORG-000501", None, "PROG-000001", "EQP-000001", "Thermoplastics", "", "fee_for_service", "https://uakron.edu/dsc", "2026-12-14", None, "test", ""),
            ("LTO-000003", "TST-000001", "ORG-000002", "SITE-000004", None, "EQP-000002", "Polymers", "", "not_stated", "https://acmeholdings.example/d638", "2026-12-14", None, "test", ""),
            ("LTO-000004", "TST-000002", "ORG-000001", "SITE-000001", None, None, "Old offer", "", "fee_for_service", "https://acme-plastics.com/old-dsc", "2026-10-01", "2026-12-01", "test", ""),
        ])
        _make(con, "lab_accreditations", [
            "accreditation_id", "site_id", "accreditor", "certificate_number", "standard",
            "scope_date", "valid_to", "source_ref", "observed_date", "withdrawn_date", "created_by",
            "commercial_code", "commercial_source", "commercial_observed_date",
        ], [
            ("LAC-000001", "SITE-000001", "A2LA", "0255.01", "ISO/IEC 17025:2017", "2026-05-18", "2028-01-31", "https://acme-plastics.com/cert.pdf", "2026-12-14", None, "test", "C1", "https://a2la.example", "2026-12-20"),
            ("LAC-000002", "SITE-000004", "A2LA", "9999.01", "ISO/IEC 17025:2017", "2024-01-01", "2025-12-31", "https://acmeholdings.example/old.pdf", "2025-01-01", "2026-01-01", "test", "C2", "https://a2la.example", "2025-01-01"),
        ])
        _make(con, "accreditation_scope_methods", [
            "scope_method_id", "accreditation_id", "method_id", "material", "restrictions", "page", "created_by",
        ], [
            ("LSM-000001", "LAC-000001", "TST-000001", "Plastics", "", "10", "test"),
            # TST-000003 is on LAC-000001 scope ONLY (no lab_test_offerings row -> must NOT appear in find_lab_offerings!)
            ("LSM-000002", "LAC-000001", "TST-000003", "Rubber", "", "11", "test"),
            ("LSM-000003", "LAC-000002", "TST-000001", "Plastics", "", "1", "test"),
        ])
        con.commit()
        con.close()

    @classmethod
    def tearDownClass(cls):
        cls._tmp.cleanup()

    def setUp(self):
        srv.configure(self.db)

    def test_find_lab_offerings_filters_and_accreditation_independence(self):
        # Default excludes withdrawn LTO-000004 -> 3 live rows across 3 hosts
        r = srv.find_lab_offerings()
        self.assertEqual(r["total_matching"], 3)
        self.assertEqual(r["distinct_hosts_matching"], 3)
        self.assertIn("lab test offerings", r["unit"])

        # Normalized method lookup ("ASTM D 638" matches "ASTM D638"); ordered by code, host_name, offering_id
        r_m = srv.find_lab_offerings(method="ASTM D 638")
        self.assertEqual([x["offering_id"] for x in r_m["rows"]], ["LTO-000003", "LTO-000001"])
        by_id = {x["offering_id"]: x for x in r_m["rows"]}
        self.assertEqual(by_id["LTO-000001"]["live_accreditation_count"], 1)
        self.assertEqual(by_id["LTO-000003"]["live_accreditation_count"], 0)  # LAC-000002 is withdrawn

        # accredited_only=True keeps only LTO-000001
        r_acc = srv.find_lab_offerings(method="D638", accredited_only=True)
        self.assertEqual([x["offering_id"] for x in r_acc["rows"]], ["LTO-000001"])

        # SCHEMA §4.25 rule: TST-000003 (ASTM D412) is on LAC-000001 scope ONLY -> 0 offerings
        r_scope_only = srv.find_lab_offerings(method="ASTM D412")
        self.assertEqual(r_scope_only["total_matching"], 0)

        # State & access_mode & family & include_withdrawn
        r_oh = srv.find_lab_offerings(state="OH", access_mode="fee_for_service")
        self.assertEqual(r_oh["total_matching"], 2)
        r_th = srv.find_lab_offerings(family="Thermal", include_withdrawn=True)
        self.assertEqual(r_th["total_matching"], 2)

    def test_find_equipment_filters_and_withdrawn(self):
        r = srv.find_equipment()
        self.assertEqual(r["total_matching"], 2)  # excludes withdrawn EQP-000003
        self.assertEqual(r["distinct_hosts_matching"], 2)

        r_dsc = srv.find_equipment(equipment_class="dsc", state="OH", access_mode="fee_for_service")
        self.assertEqual([x["equipment_id"] for x in r_dsc["rows"]], ["EQP-000001"])

        r_all = srv.find_equipment(include_withdrawn=True)
        self.assertEqual(r_all["total_matching"], 3)

        r_host = srv.find_equipment(host_org_id="ORG-000002")
        self.assertEqual([x["equipment_id"] for x in r_host["rows"]], ["EQP-000002"])

    def test_find_lab_accreditations_filters(self):
        r = srv.find_lab_accreditations()
        self.assertEqual(r["total_matching"], 1)  # excludes withdrawn LAC-000002
        self.assertEqual(r["rows"][0]["accreditation_id"], "LAC-000001")
        self.assertEqual(r["rows"][0]["certificate_number"], "0255.01")
        self.assertEqual(r["rows"][0]["scope_method_count"], 2)

        # Finds TST-000003 (ASTM D412) on accredited scope even without an offering
        r_d412 = srv.find_lab_accreditations(method="ASTM D 412", state="OH", commercial_code="C1")
        self.assertEqual([x["accreditation_id"] for x in r_d412["rows"]], ["LAC-000001"])

        r_with = srv.find_lab_accreditations(accreditor="A2LA", include_withdrawn=True)
        self.assertEqual(r_with["total_matching"], 2)

    def test_get_record_lab_finder_and_equipment_prefixes(self):
        eq = srv.get_record("EQP-000001")
        self.assertEqual(eq["record_table"], "equipment")
        self.assertEqual(eq["host"]["org_id"], "ORG-000501")
        self.assertEqual(eq["program"]["program_id"], "PROG-000001")

        tm = srv.get_record("TST-000001")
        self.assertEqual(tm["live_offerings_total"], 2)
        self.assertEqual(tm["live_accredited_scopes_total"], 1)

        lto = srv.get_record("LTO-000001")
        self.assertEqual(lto["method"]["standard_code"], "ASTM D638")
        self.assertEqual(lto["site"]["site_id"], "SITE-000001")

        lac = srv.get_record("LAC-000001")
        self.assertEqual(lac["scope_methods_total"], 2)
        self.assertEqual(lac["organization"]["org_id"], "ORG-000001")

    def test_accreditation_requires_exact_site_and_keeps_scope_distinct(self):
        with tempfile.TemporaryDirectory() as td:
            db = Path(td) / "site_match.db"
            shutil.copy2(self.db, db)
            srv.configure(db)
            self.addCleanup(srv.configure, self.db)

            # Give offering and scope distinct restrictions to confirm separation
            with contextlib.closing(sqlite3.connect(db)) as con:
                con.execute(
                    "UPDATE lab_test_offerings SET restrictions='Offer restriction only' "
                    "WHERE offering_id='LTO-000001'"
                )
                con.execute(
                    "UPDATE accreditation_scope_methods SET restrictions='Scope footnote 1' "
                    "WHERE scope_method_id='LSM-000001'"
                )
                con.commit()

            # (a) Blank / NULL / whitespace site_id on same host with live scope -> excluded
            for bad_site in ("", None, "   ", "SITE-000005", "SITE-999999", "SITE-000004"):
                with self.subTest(site_id=bad_site):
                    with contextlib.closing(sqlite3.connect(db)) as con:
                        con.execute(
                            "UPDATE lab_test_offerings SET site_id=? WHERE offering_id='LTO-000001'",
                            (bad_site,),
                        )
                        con.commit()
                    r_acc = srv.find_lab_offerings(method="D638", accredited_only=True)
                    self.assertEqual((r_acc["total_matching"], r_acc["rows"]), (0, []))
                    r_all = srv.find_lab_offerings(method="D638")
                    lto1 = next(x for x in r_all["rows"] if x["offering_id"] == "LTO-000001")
                    self.assertEqual(lto1["live_accreditation_count"], 0)
                    rec = srv.get_record("LTO-000001")
                    self.assertNotIn("accreditations", rec)
                    self.assertNotIn("scope_methods", rec)

            # (b) Cross-org site_id (site belongs to ORG-000001, offering host is ORG-000002) -> excluded
            with contextlib.closing(sqlite3.connect(db)) as con:
                con.execute(
                    "UPDATE lab_test_offerings SET site_id='SITE-000001', host_org_id='ORG-000002' "
                    "WHERE offering_id='LTO-000001'"
                )
                con.commit()
            self.assertEqual(srv.find_lab_offerings(method="D638", accredited_only=True)["total_matching"], 0)

            # (c) Exact matching site_id (owned by host_org_id) + method -> passing control
            with contextlib.closing(sqlite3.connect(db)) as con:
                con.execute(
                    "UPDATE lab_test_offerings SET site_id='SITE-000001', host_org_id='ORG-000001' "
                    "WHERE offering_id='LTO-000001'"
                )
                con.commit()
            r_ok = srv.find_lab_offerings(method="ASTM D 638", accredited_only=True)
            self.assertEqual([x["offering_id"] for x in r_ok["rows"]], ["LTO-000001"])
            row = r_ok["rows"][0]
            self.assertEqual(row["live_accreditation_count"], 1)

            # (d) Scope restrictions and certificate dates stay distinct from offering
            self.assertEqual(row["restrictions"], "Offer restriction only")
            self.assertNotIn("Scope footnote 1", str(row))
            self.assertNotIn("scope_date", row)
            self.assertNotIn("valid_to", row)
            self.assertIn("does not confirm current accreditation status", r_ok["accreditation_note"])
            lac = srv.get_record("LAC-000001")
            self.assertEqual(lac["record"]["scope_date"], "2026-05-18")
            self.assertEqual(lac["record"]["valid_to"], "2028-01-31")
            self.assertEqual(lac["record"]["observed_date"], "2026-12-14")
            sm1 = next(x for x in lac["scope_methods"] if x["scope_method_id"] == "LSM-000001")
            self.assertEqual(sm1["restrictions"], "Scope footnote 1")

    def test_planted_missing_tables_in_legacy_db_fail_closed(self):
        with tempfile.TemporaryDirectory() as td:
            old_db = Path(td) / "legacy.db"
            build_fixture(old_db)  # lacks Lab Finder & equipment tables
            srv.configure(old_db)
            with self.assertRaises(srv.AtlasError):
                srv.find_lab_offerings()
            with self.assertRaises(srv.AtlasError):
                srv.find_equipment()
            with self.assertRaises(srv.AtlasError):
                srv.find_lab_accreditations()


if __name__ == "__main__":
    unittest.main()
