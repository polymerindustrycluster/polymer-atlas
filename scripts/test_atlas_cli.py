"""Tests for scripts/atlas.py. Fixture CSV trees are built in a tempdir; only the
last test touches the real data/ (read-only smoke test)."""
import contextlib
import csv
import hashlib
import importlib.util
import io
import shutil
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

HERE = Path(__file__).resolve().parent
SPEC = importlib.util.spec_from_file_location("atlas", HERE / "atlas.py")
atlas = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(atlas)

ORG_COLS = ["org_id", "legal_name", "trade_names", "successor_org_id", "hq_city", "hq_state", "website",
            "status", "verification_tier", "notes"]
ECO_COLS = ["org_id", "legal_name", "city", "state", "website", "status", "verification_tier", "notes"]
SITE_COLS = ["site_id", "org_id", "site_name", "city", "state", "zip", "street_address", "operating_status",
             "verification_tier", "site_group_id", "country", "processes_other_note", "materials_other_note", "notes"]
EVD_COLS = ["evidence_id", "record_table", "record_id", "claim_type", "source_class", "observed_date",
            "tier_effect", "source_ref"]
REL_COLS = ["relationship_id", "from_org_id", "relationship_type", "to_org_id", "basis"]
REG_COLS = ["org_id", "registry", "registry_id", "match_basis", "as_of"]


def write(d, name, cols, rows):
    with open(Path(d) / name, "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=cols)
        w.writeheader()
        for r in rows:
            w.writerow({c: r.get(c, "") for c in cols})


def org(i, name, **kw):
    return {"org_id": i, "legal_name": name, "status": "active", "verification_tier": "B", **kw}


def site(i, o, street, city="Akron", state="OH", **kw):
    return {"site_id": i, "org_id": o, "site_name": f"{o} site", "street_address": street, "city": city, "state": state,
            "operating_status": "active", "verification_tier": "B", "country": "US", **kw}


class ReviewHold(unittest.TestCase):
    def test_lookup_and_references_hide_hold_but_id_scan_keeps_it(self):
        with tempfile.TemporaryDirectory() as d:
            write(d, 'sites_OH.csv', SITE_COLS, [site('SITE-000001', 'ORG-000001', '10 Main St', 'Akron')])
            cols = ['capability_id', 'site_id', 'org_id', 'capability_type', 'term', 'review_status']
            rows = [dict(zip(cols, (f'CAP-{n:06d}', 'SITE-000001', 'ORG-000001', 'process', term, status)))
                    for n, term, status in [(1, 'extrusion', ''), (2, 'compounding', 'review_hold')]]
            write(d, 'site_capabilities.csv', cols, rows)
            tables = atlas.load_tables(d)
            self.assertFalse(atlas.find_records(tables, 'CAP-000002'))
            self.assertFalse(atlas.show(tables, 'CAP-000002')['records'])
            self.assertEqual(atlas.show(tables, 'SITE-000001')['capabilities'], rows[:1])
            for rid, key in [('SITE-000001', 'site_id'), ('ORG-000001', 'org_id')]:
                self.assertEqual(atlas.show(tables, rid)['referenced_by']['site_capabilities.' + key],
                                 {'rows': 1, 'ids': ['CAP-000001']})
            self.assertEqual(len(tables['site_capabilities'].rows), 2)


def build_tree(d):
    write(d, "organizations_OH.csv", ORG_COLS, [
        org("ORG-000001", "The Acme Plastics, Inc.", trade_names="Acme; OldCo Plastics", website="https://www.acme-plastics.com/about",
            hq_city="Akron", hq_state="OH"),
        org("ORG-000004", "Beta Rubber & Polymer LLC", website="http://beta-rubber.com", hq_city="Canton", hq_state="OH",
            notes="Acquired Gamma Seals in 2020", successor_org_id="ORG-000900"),
        org("ORG-000005", "Linkedin Page Co", website="https://www.linkedin.com/company/linkedin-page-co", hq_state="OH"),
    ])
    write(d, "organizations_TX.csv", ORG_COLS, [
        org("ORG-000900", "Delta Holdings Corporation", successor_org_id="ORG-000901", hq_city="Houston", hq_state="TX",
            website="https://delta.example.com"),
        org("ORG-000901", "Epsilon Group", hq_city="Dallas", hq_state="TX", status="active"),
    ])
    write(d, "organizations_US.csv", ORG_COLS, [org("ORG-000020", "Residual Resins", website="https://us.beta-rubber.com")])
    write(d, "ecosystem.csv", ECO_COLS, [
        org("ORG-000502", "Univ Polymer Center", city="Akron", state="OH", website="https://uakron.edu/polymers")])
    write(d, "sites_OH.csv", SITE_COLS, [
        site("SITE-000001", "ORG-000001", "100 North Main Street, Suite 4", zip="44301", site_group_id="GRP-000001"),
        site("SITE-000002", "ORG-000004", "55 Oak Ave", city="Canton", zip="44702", site_group_id="GRP-000001"),
    ])
    write(d, "sites_TX.csv", SITE_COLS, [
        site("SITE-000010", "ORG-000900", "100 N Main St", city="Houston", state="TX", zip="77001"),
        site("SITE-000500", "ORG-000902", "9 Dangling Rd", city="Houston", state="TX"),   # org 902 does not exist
    ])
    write(d, "evidence.csv", EVD_COLS, [
        {"evidence_id": "EVD-000001", "record_table": "organizations", "record_id": "ORG-000001", "claim_type": "existence",
         "source_class": "own_site", "observed_date": "2026-10-01", "tier_effect": "supports_A", "source_ref": "https://x"},
        {"evidence_id": "EVD-000007", "record_table": "organizations", "record_id": "ORG-009999", "claim_type": "existence",
         "source_class": "own_site", "observed_date": "2026-10-01", "tier_effect": "supports_A", "source_ref": "https://y"},
    ])
    write(d, "relationships.csv", REL_COLS, [
        {"relationship_id": "REL-000003", "from_org_id": "ORG-000004", "relationship_type": "successor_of", "to_org_id": "ORG-000900",
         "basis": "generated"}])
    write(d, "registry_links.csv", REG_COLS, [
        {"org_id": "ORG-000001", "registry": "TRI_TRIFID", "registry_id": "44301ACME", "match_basis": "x", "as_of": "2026-10-01"}])


def run(argv, data_dir, tasks_dir=None):
    out, err = io.StringIO(), io.StringIO()
    # never the system temp dir's sibling `tasks/`: fixtures name their own folder or skip the floor
    floor = ["--tasks-dir", str(tasks_dir)] if tasks_dir else ["--no-reservation-floor"]
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        rc = atlas.main(["--data-dir", str(data_dir)] + floor + argv)
    return rc, out.getvalue(), err.getvalue()


def tree_hash(d):
    h = hashlib.sha256()
    for p in sorted(Path(d).glob("*")):
        h.update(p.name.encode() + p.read_bytes() + str(p.stat().st_mtime_ns).encode())
    return h.hexdigest()


class FixtureCase(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.d = self._tmp.name
        build_tree(self.d)


class NextIdTests(FixtureCase):
    def rep(self, prefix):
        rc, out, _ = run(["next-id", prefix, "--json"], self.d)
        self.assertEqual(rc, 0)
        return json.loads(out)["prefixes"][0]

    def test_org_namespace_spans_shards_and_ecosystem_and_never_fills_gaps(self):
        r = self.rep("ORG")
        self.assertEqual(r["max_id"], "ORG-000901")           # TX shard holds the max
        self.assertEqual(r["next_id"], "ORG-000902")          # gaps (000002, 000003...) are not reused
        self.assertEqual(r["count"], 7)                       # 3 OH + 2 TX + 1 US + 1 ecosystem
        self.assertEqual(sorted(r["pk_columns"]), ["ecosystem.org_id", "organizations.org_id"])

    def test_foreign_key_columns_do_not_count_toward_max_but_are_reported(self):
        # evidence.record_id points at ORG-009999 (no such record); sites TX points at ORG-000902
        r = self.rep("ORG")
        self.assertEqual(r["max_id"], "ORG-000901")
        self.assertIn("ORG-009999", r["referenced_above_max"])
        self.assertEqual(r["next_id"], "ORG-000902")
        self.assertEqual(r["next_id_avoiding_refs"], "ORG-010000")
        self.assertTrue(any("exceed the primary-key max" in w for w in r["warnings"]))

    def test_ids_retired_by_a_removals_manifest_are_never_offered(self):
        # EVD max in the fixture is EVD-000007; a manifest retired EVD-000040 (a removed row) and PERSON-000009
        tasks = Path(self.d) / "tasks-fixture"
        (tasks / "some-task").mkdir(parents=True)
        (tasks / "some-task" / "REMOVALS.csv").write_text(
            "table,key,reason\nevidence,EVD-000040,removed\nevidence,EVD-000012,removed\npeople,PERSON-000009,merged\n"
            "registry_links,ORG-000001|FRS|110000000001|,not an id key\n", encoding="utf-8")
        rc, out, _ = run(["next-id", "EVD", "--json"], self.d, tasks_dir=tasks)
        r = json.loads(out)["prefixes"][0]
        self.assertEqual((r["max_id"], r["max_reserved_id"], r["next_id"]), ("EVD-000007", "EVD-000040", "EVD-000041"))
        self.assertTrue(any("retired id" in w for w in r["warnings"]))
        rc, out, _ = run(["next-id", "PERSON", "--json"], self.d, tasks_dir=tasks)      # a prefix only the manifest knows
        self.assertEqual(json.loads(out)["prefixes"][0]["next_id"], "PERSON-000010")
        rc, out, _ = run(["next-id", "ORG", "--json"], self.d, tasks_dir=tasks)         # composite keys reserve nothing
        self.assertEqual(json.loads(out)["prefixes"][0]["next_id"], "ORG-000902")
        rc, out, _ = run(["next-id", "EVD", "--json"], self.d)                          # no manifest: unchanged
        self.assertEqual(json.loads(out)["prefixes"][0]["next_id"], "EVD-000008")

    def test_a_data_only_copy_fails_closed(self):
        # --data-dir <copy>/data with no sibling tasks/ and no --tasks-dir: the floor cannot be checked, so no id is offered
        root = Path(self._tmp.name) / "copy"
        shutil.copytree(self.d, root / "data", ignore=shutil.ignore_patterns("copy"))
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            rc = atlas.main(["--data-dir", str(root / "data"), "next-id", "EVD", "--json"])
        self.assertEqual(rc, 3)
        self.assertEqual(out.getvalue(), "")
        self.assertIn("reservation floor", err.getvalue())
        (root / "tasks").mkdir()                                   # a sibling tasks/ restores the check
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            rc = atlas.main(["--data-dir", str(root / "data"), "next-id", "EVD", "--json"])
        self.assertEqual(rc, 0)
        rc, out2, _ = run(["next-id", "EVD", "--json"], root / "data")             # the explicit skip
        self.assertEqual((rc, json.loads(out2)["prefixes"][0]["next_id"]), (0, "EVD-000008"))

    def test_width_preserved_and_other_prefixes_discovered(self):
        self.assertEqual(self.rep("SITE")["next_id"], "SITE-000501")
        self.assertEqual(self.rep("EVD")["next_id"], "EVD-000008")
        self.assertEqual(self.rep("REL")["next_id"], "REL-000004")
        rc, out, _ = run(["next-id", "--all", "--json"], self.d)
        self.assertEqual({p["prefix"] for p in json.loads(out)["prefixes"]}, {"ORG", "SITE", "EVD", "REL", "GRP"})

    def test_shared_group_ids_are_not_duplicates(self):
        r = self.rep("GRP")
        self.assertEqual(r["next_id"], "GRP-000002")
        self.assertEqual(r["duplicates"], {})

    def test_duplicate_primary_key_across_shards_is_flagged(self):
        write(self.d, "organizations_PA.csv", ORG_COLS, [org("ORG-000004", "Collision Corp", hq_state="PA")])
        r = self.rep("ORG")
        self.assertIn("ORG-000004", r["duplicates"])
        self.assertEqual(sorted(r["duplicates"]["ORG-000004"]), ["organizations_OH.csv", "organizations_PA.csv"])

    def test_audit_lists_dangling_references(self):
        rc, out, _ = run(["next-id", "--all", "--audit", "--json"], self.d)
        dang = json.loads(out)["dangling_references"]
        self.assertIn("ORG-009999", dang["evidence.record_id"])
        self.assertIn("ORG-000902", dang["sites.org_id"])

    def test_unknown_prefix(self):
        rc, _, err = run(["next-id", "NOPE"], self.d)
        self.assertEqual(rc, 2)
        self.assertIn("unknown prefix", err)

    def test_text_output(self):
        rc, out, _ = run(["next-id", "org"], self.d)
        self.assertEqual(rc, 0)
        self.assertIn("ORG-000902", out)


class ReadOnlyTests(FixtureCase):
    def test_no_subcommand_modifies_the_tree(self):
        before = tree_hash(self.d)
        for argv in (["next-id", "--all", "--audit"], ["dedupe-check", "--name", "Acme", "--domain", "acme-plastics.com",
                     "--street", "100 N Main"], ["show", "ORG-000001"], ["show", "SITE-000001", "--json"],
                     ["shard-of", "--hq-state", "OH"]):
            run(argv, self.d)
        self.assertEqual(before, tree_hash(self.d))


class NormalizerTests(unittest.TestCase):
    def test_domain_key(self):
        k = atlas.domain_key
        self.assertEqual(k("HTTPS://WWW.Acme.com/about?x=1"), "acme.com")
        self.assertEqual(k("acme.com:8080/"), "acme.com")
        self.assertEqual(k(""), "")
        self.assertEqual(k("https://www.linkedin.com/company/foo/"), "linkedin.com/company/foo")

    def test_name_key(self):
        k = atlas.name_key
        self.assertEqual(k("The Acme Plastics, Inc."), "acme plastics")
        self.assertEqual(k("ACME  Plastics Co."), "acme plastics")
        self.assertEqual(k("Beta Rubber & Polymer LLC"), "beta rubber and polymer")
        self.assertEqual(k("The Company"), "the company")     # never normalize to empty

    def test_site_name_key_strips_only_a_trailing_city_suffix(self):
        k = atlas.site_name_key
        self.assertEqual(k("IFS Coatings - Ardmore", "Ardmore"), "ifs coatings")
        self.assertEqual(k("IFS Coatings \u2014 ARDMORE", "Ardmore"), "ifs coatings")     # SCHEMA default uses the em dash
        self.assertEqual(k("IFS Coatings (Ardmore)", "Ardmore"), "ifs coatings")
        self.assertEqual(k("Boomerang Rubber, Inc. \u2014 Botkins (Dinsmore St. Campus)", "Botkins"), "boomerang rubber")
        self.assertEqual(k("Acme \u2014 Akron (Plant 2)", "Akron"), "acme")
        self.assertEqual(k("IFS Coatings - Annex", "Ardmore"), "ifs coatings annex")        # suffix is not the city
        self.assertEqual(k("Orange County Plastics", "Orange"), "orange county plastics")   # no separator, nothing stripped
        self.assertEqual(k("IFS Coatings - Ardmore", ""), "ifs coatings ardmore")           # no city, nothing stripped

    def test_former_names_reads_only_marked_names_in_parentheses(self):
        f = atlas.former_names
        self.assertEqual(f("Acme (formerly Bar Inc.)"), ["Bar Inc."])
        self.assertEqual(f("Acme (fka Bar)"), ["Bar"])
        self.assertEqual(f("Acme (F/K/A Bar)"), ["Bar"])
        self.assertEqual(f("Acme (previously Bar)"), ["Bar"])
        self.assertEqual(f("Acme (dba Bar Co)"), ["Bar Co"])
        self.assertEqual(f("Acme (Dba Bar) (d/b/a Baz)"), ["Bar", "Baz"])
        self.assertEqual(f("Acme (formerly: Bar & Sons, Inc.)"), ["Bar & Sons, Inc."])
        for text in ("Acme (USA), L.P.", "Acme (Ohio plant)", "Acme (former name)", "Acme (formerly)", "Acme (dbase Bar)",
                     "Acme formerly", "Acme dbas Bar", "Formerly Plastics", "", None):
            self.assertEqual(f(text), [], text)

    def test_unparenthesized_aliases(self):
        for marker in ("dba", "d/b/a", "formerly"):
            self.assertEqual(atlas.former_names(f"Acme {marker} Bar LLC"), ["Acme", "Bar LLC"])
        for text in ("Acme dbank Bar", "Acme formerlyKnown Bar", "Dbase Plastics"):
            self.assertEqual(atlas.former_names(text), [])

    def test_street_key(self):
        k = atlas.street_key
        self.assertEqual(k("100 North Main Street, Suite 4"), k("100 N. Main St"))
        self.assertEqual(k("55 Oak Avenue #12"), "55 oak ave")
        self.assertEqual(k("1200 State Road Unit B"), "1200 state rd")
        self.assertNotEqual(k("100 N Main St"), k("100 S Main St"))


class DedupeTests(FixtureCase):
    def dd(self, *argv):
        rc, out, _ = run(["dedupe-check", "--json", *argv], self.d)
        return rc, json.loads(out)

    def ids(self, res, step):
        return [h["id"] for h in res["steps"][step - 1]["hits"]]

    def test_domain_hit_stops_at_step_1_and_later_steps_still_listed(self):
        rc, res = self.dd("--domain", "http://acme-plastics.com/x", "--name", "Acme Plastics")
        self.assertEqual(rc, 1)
        self.assertEqual(res["stop_at_step"], 1)
        self.assertEqual(self.ids(res, 1), ["ORG-000001"])
        self.assertEqual(self.ids(res, 2), ["ORG-000001"])    # information-only, still reported

    def test_domain_checks_ecosystem_and_subdomains_not_platform_hosts(self):
        _, res = self.dd("--domain", "https://www.uakron.edu")
        self.assertEqual(self.ids(res, 1), ["ORG-000502"])
        _, res = self.dd("--domain", "beta-rubber.com")
        self.assertEqual(sorted(self.ids(res, 1)), ["ORG-000004", "ORG-000020"])   # exact + subdomain
        self.assertEqual({h["match"].split(":")[0] for h in res["steps"][0]["hits"]}, {"domain exact", "domain subdomain"})
        _, res = self.dd("--domain", "https://www.linkedin.com/company/other-firm")
        self.assertEqual(self.ids(res, 1), [])

    def test_name_normalization_and_trade_names(self):
        _, res = self.dd("--name", "ACME PLASTICS LLC")
        self.assertEqual(self.ids(res, 2), ["ORG-000001"])
        _, res = self.dd("--name", "oldco plastics")
        self.assertEqual(self.ids(res, 2), ["ORG-000001"])
        self.assertIn("trade_names", res["steps"][1]["hits"][0]["match"])
        _, res = self.dd("--name", "beta rubber and polymer")
        self.assertEqual(self.ids(res, 2), ["ORG-000004"])

    def test_street_in_notes(self):
        write(self.d, "sites_OH.csv", SITE_COLS, [site("SITE-000863", "ORG-000001", "", notes="Street (per Grok): 3676 Davis Road NW. Ring 3."), site("SITE-001910", "ORG-000001", "", notes="Street: 2290 Zimmerman Rd SE (mailing: PO Box 88).")])
        for street, expected in (("3676 Davis Rd NW", "SITE-000863"), ("2290 Zimmerman Road SE", "SITE-001910")):
            _, res = self.dd("--street", street)
            self.assertEqual(self.ids(res, 3), [expected])
        _, res = self.dd("--street", "676 Davis Rd NW")
        self.assertEqual(self.ids(res, 3), [])

    def test_street_candidates_after_dates_units_and_other_addresses(self):
        write(self.d, "sites_OH.csv", SITE_COLS, [
            site("SITE-000043", "ORG-000001", "",
                 notes="Commissioned 2020, 60 tpd; Tier II inventory lists 1200 E Waterloo Rd, Akron 44306."),
            site("SITE-000122", "ORG-000001", "",
                 notes="Site type provisional: suite address at 3439 W Brainard Rd per harvest."),
            site("SITE-000123", "ORG-000001", "",
                 notes="Plant at 42 North Elm Street, Akron; building entrance at 784 Oak Center Avenue SW."),
        ])
        for street, expected in (
            ("1200 E Waterloo Rd", "SITE-000043"),
            ("3439 W Brainard Rd", "SITE-000122"),
            ("42 N Elm St", "SITE-000123"),
            ("784 Oak Ctr Ave SW", "SITE-000123"),
        ):
            with self.subTest(street=street):
                _, res = self.dd("--street", street)
                self.assertEqual(self.ids(res, 3), [expected])

    def test_street_candidates_preserve_existing_notes_matches(self):
        write(self.d, "sites_OH.csv", SITE_COLS, [
            site("SITE-001175", "ORG-000001", "", notes="Street (per Grok): 3500 State Route 39."),
            site("SITE-000922", "ORG-000001", "", notes="Street (per Grok): 5060 County Road 120."),
            site("SITE-000650", "ORG-000001", "", notes="Street: 2101 Ninth Street S.W.."),
            site("SITE-001109", "ORG-000001", "", notes="Street: 963 Commercial Ave. S.E.."),
            site("SITE-010001", "ORG-000001", "", notes="Street: 2320-22 Pullman Street."),
            site("SITE-010002", "ORG-000001", "", notes="Street: 1715 US Highway South 29."),
        ])
        for street, expected in (
            ("3500 State Route 39", "SITE-001175"),
            ("5060 County Road 120", "SITE-000922"),
            ("2101 Ninth Street S.W.", "SITE-000650"),
            ("963 Commercial Ave. S.E.", "SITE-001109"),
            ("2320-22 Pullman Street", "SITE-010001"),
            ("1715 US Highway South 29", "SITE-010002"),
            ("2101 Ninth St SW", "SITE-000650"),
            ("963 Commercial Ave", "SITE-001109"),
            ("963 Commercial Ave SW", None),
        ):
            with self.subTest(street=street):
                _, res = self.dd("--street", street)
                self.assertEqual(self.ids(res, 3), [expected] if expected else [])

    def test_alias_in_legal_and_trade_names(self):
        write(self.d, "organizations_OH.csv", ORG_COLS, [org("ORG-000001", "Acme d/b/a Bar LLC", trade_names="Brand formerly Old Brand")])
        for name in ("Acme", "Bar", "Brand", "Old Brand"):
            _, res = self.dd("--name", name)
            self.assertEqual(self.ids(res, 2), ["ORG-000001"])

    def test_step4_notes_substring_and_successor_chain_to_terminal(self):
        _, res = self.dd("--name", "Gamma Seals")
        self.assertEqual(res["stop_at_step"], 4)
        h = res["steps"][3]["hits"][0]
        self.assertEqual(h["id"], "ORG-000004")
        self.assertEqual(h["successor_chain"], ["ORG-000900", "ORG-000901"])
        self.assertEqual(h["successor_end"], "terminal")
        self.assertIn("Epsilon Group", h["successor_terminal"])

    def test_successor_chain_cycle_and_dangling(self):
        by = {"A": [{"successor_org_id": "B"}], "B": [{"successor_org_id": "A"}], "C": [{"successor_org_id": "Z"}]}
        self.assertEqual(atlas.successor_chain("A", by), (["B", "A"], "cycle"))
        self.assertEqual(atlas.successor_chain("C", by), (["Z"], "dangling"))

    def test_street_match_normalizes_and_uses_locality(self):
        _, res = self.dd("--street", "100 N. Main St.", "--city", "Akron", "--state", "OH", "--zip", "44301")
        self.assertEqual(self.ids(res, 3), ["SITE-000001"])
        other = [h["id"] for h in res["steps"][2]["other_localities"]]
        self.assertEqual(other, ["SITE-000010"])              # same street text, Houston: listed, not counted
        self.assertEqual(res["steps"][2]["hits"][0]["operator"], "The Acme Plastics, Inc.")
        _, res = self.dd("--street", "100 North Main Street Suite 9")        # no locality: both count
        self.assertEqual(sorted(self.ids(res, 3)), ["SITE-000001", "SITE-000010"])

    def add_sites(self, *rows):
        write(self.d, "sites_IN.csv", SITE_COLS, [site(i, o, st, city=c, state="IN", site_name=n) for i, o, st, c, n in rows])

    def test_step5_site_name_hit_reports_operator_and_street(self):
        # modeled on the PR #170 miss ("IFS Coatings - Ardmore" under "Ifs Industries Inc."): steps 1-4 cannot see a site_name
        self.add_sites(("SITE-006097", "ORG-000001", "3430 Cypert Way", "Ardmore", "IFS Coatings - Ardmore"),
                       ("SITE-006098", "ORG-000004", "1 Elm St", "Canton", "IFS Coatings \u2014 Canton"),
                       ("SITE-006099", "ORG-000020", "2 Elm St", "Peru", "IFS Coatings (Peru)"))
        rc, res = self.dd("--name", "IFS Coatings")
        self.assertEqual((rc, res["stop_at_step"]), (1, 5))
        self.assertEqual(self.ids(res, 2) + self.ids(res, 4), [])
        self.assertEqual(self.ids(res, 5), ["SITE-006097", "SITE-006098", "SITE-006099"])
        h = res["steps"][4]["hits"][0]
        self.assertEqual((h["org_id"], h["operator"], h["street"]), ("ORG-000001", "The Acme Plastics, Inc.", "3430 Cypert Way"))
        _, out, _ = run(["dedupe-check", "--name", "IFS Coatings"], self.d)
        self.assertIn("STOP at step 5", out)
        self.assertIn("street: 3430 Cypert Way", out)

    def test_step5_near_misses_do_not_match(self):
        self.add_sites(("SITE-006097", "ORG-000001", "3430 Cypert Way", "Ardmore", "IFS Coatings Group - Ardmore"),
                       ("SITE-006098", "ORG-000004", "1 Elm St", "Canton", "IFS Coatings - Annex"),     # suffix is not the city
                       ("SITE-006099", "ORG-000020", "2 Elm St", "Peru", "Ifs Holdings - Peru"))
        _, res = self.dd("--name", "IFS Coatings")
        self.assertEqual(self.ids(res, 5), [])
        self.assertIsNone(res["stop_at_step"])
        # a query carrying its own city suffix matches a bare site_name when --city is given
        self.add_sites(("SITE-006100", "ORG-000001", "3430 Cypert Way", "Ardmore", "IFS Coatings"))
        _, res = self.dd("--name", "IFS Coatings - Ardmore", "--city", "Ardmore")
        self.assertEqual(self.ids(res, 5), ["SITE-006100"])

    def add_orgs(self, *rows):
        write(self.d, "organizations_IN.csv", ORG_COLS, [org(i, n, trade_names=t, hq_state="IN") for i, n, t in rows])

    def test_step2_hits_a_name_written_in_parentheses_for_each_form(self):
        self.add_orgs(("ORG-000101", "Alpha Plastics (formerly Anvil Moulding Corp.)", ""),
                      ("ORG-000102", "Bravo Polymers (fka Boulder Resins)", ""),
                      ("ORG-000103", "Charlie Foam (f/k/a Cedar Foam & Fabric)", ""),
                      ("ORG-000104", "Delta Seals (previously Dover Gasket)", ""),
                      ("ORG-000105", "Echo Films LLC (dba Eagle Film Works)", ""),
                      ("ORG-000106", "Foxtrot Group", "Foxtrot Group (formerly Falcon Tubing); Fox Pipe"))
        for oid, former in [("ORG-000101", "Anvil Moulding"), ("ORG-000102", "Boulder Resins"), ("ORG-000103", "Cedar Foam & Fabric"),
                            ("ORG-000104", "Dover Gasket"), ("ORG-000105", "Eagle Film Works"), ("ORG-000106", "Falcon Tubing")]:
            rc, res = self.dd("--name", former)
            self.assertEqual((rc, res["stop_at_step"], self.ids(res, 2)), (1, 2, [oid]), former)
            self.assertIn("parenthetical name", res["steps"][1]["hits"][0]["match"])
        _, res = self.dd("--name", "Alpha Plastics (formerly Anvil Moulding Corp.)")   # the full legal name still matches itself
        self.assertEqual(self.ids(res, 2), ["ORG-000101"])

    def test_step2_does_not_treat_other_parentheticals_as_names(self):
        self.add_orgs(("ORG-000101", "Golf Glass (USA), L.P.", ""), ("ORG-000102", "Hotel Hoses", "Hotel Hoses (Ohio plant); Hotel (former name)"))
        for q in ("USA", "Ohio plant", "former name"):
            _, res = self.dd("--name", q)
            self.assertEqual(self.ids(res, 2), [], q)

    def test_no_hits_exit_zero_and_requires_a_query(self):
        rc, res = self.dd("--name", "Totally Unknown Widgets", "--domain", "nowhere.invalid")
        self.assertEqual(rc, 0)
        self.assertIsNone(res["stop_at_step"])
        rc, _, err = run(["dedupe-check"], self.d)
        self.assertEqual(rc, 2)

    def test_text_output_has_stop_and_information_headers(self):
        rc, out, _ = run(["dedupe-check", "--domain", "acme-plastics.com", "--name", "Acme"], self.d)
        self.assertEqual(rc, 1)
        self.assertIn("STOP at step 1", out)
        self.assertIn("for information", out)


class ShowTests(FixtureCase):
    def test_org_shows_sites_evidence_relationships_registry(self):
        rc, out, _ = run(["show", "ORG-000001", "--json"], self.d)
        res = json.loads(out)
        self.assertEqual(rc, 0)
        self.assertEqual(res["records"][0]["file"], "organizations_OH.csv")
        self.assertEqual([s["site_id"] for s in res["sites"]], ["SITE-000001"])
        self.assertEqual([e["evidence_id"] for e in res["evidence"]], ["EVD-000001"])
        self.assertEqual(res["registry_links"][0]["registry"], "TRI_TRIFID")
        rc, out, _ = run(["show", "ORG-000900", "--json"], self.d)
        res = json.loads(out)
        self.assertEqual(res["relationships"][0]["relationship_id"], "REL-000003")
        self.assertEqual(res["successor_chain"]["chain"], ["ORG-000901"])

    def test_site_shows_parent_org_and_ecosystem_org_found(self):
        _, out, _ = run(["show", "SITE-000002", "--json"], self.d)
        self.assertEqual(json.loads(out)["parent_org"][0]["id"], "ORG-000004")
        rc, out, _ = run(["show", "ORG-000502"], self.d)
        self.assertEqual(rc, 0)
        self.assertIn("table=ecosystem", out)

    def test_missing_id_exit_1_but_reports_references(self):
        rc, out, _ = run(["show", "ORG-009999"], self.d)
        self.assertEqual(rc, 1)
        self.assertIn("evidence.record_id", out)

    def test_text_output(self):
        rc, out, _ = run(["show", "SITE-000001"], self.d)
        self.assertIn("-- parent org: ORG-000001", out)
        self.assertIn("-- evidence rows (0)", out)


class ShardOfTests(FixtureCase):
    def test_usps_states(self):
        for st, tag in (("ohio"[:2], "OH"), (" tx ", "TX"), ("DC", "DC"), ("PR", "PR")):
            self.assertEqual(atlas.shard_of("org", st, None)[:2], (tag, "ok"))
            self.assertEqual(atlas.shard_of("site", st, None)[:2], (tag, "ok"))

    def test_non_usps_state_needs_country(self):
        tag, status, note = atlas.shard_of("org", "QC", None)
        self.assertEqual((tag, status), (None, "needs_country"))
        self.assertIn("org_shard", note)
        rc, out, _ = run(["shard-of", "--hq-state", "QC"], self.d)
        self.assertEqual(rc, 3)

    def test_org_rules(self):
        self.assertEqual(atlas.shard_of("org", "QC", "CA")[:2], ("INTL", "ok"))
        self.assertEqual(atlas.shard_of("org", "", "")[:2], ("US", "ok"))
        self.assertEqual(atlas.shard_of("org", "", "United States")[:2], ("US", "ok"))
        self.assertEqual(atlas.shard_of("org", "", "BE")[:2], ("INTL", "ok"))

    def test_site_rules_have_no_residual(self):
        self.assertEqual(atlas.shard_of("site", "ON", "CA")[:2], ("INTL", "ok"))
        self.assertEqual(atlas.shard_of("site", "", "US")[:2], (None, "unplaceable"))
        self.assertEqual(atlas.shard_of("site", "ZZ", "")[:2], (None, "unplaceable"))
        rc, out, _ = run(["shard-of", "--site-state", "", "--country", ""], self.d)
        self.assertEqual(rc, 4)
        self.assertIn("UNPLACEABLE", out)

    def test_cli_reports_file_and_existence_json(self):
        rc, out, _ = run(["shard-of", "--hq-state", "TX", "--json"], self.d)
        res = json.loads(out)
        self.assertEqual((res["file"], res["file_exists"]), ("data/organizations_TX.csv", True))
        res = json.loads(run(["shard-of", "--site-state", "WY", "--json"], self.d)[1])
        self.assertEqual((res["file"], res["file_exists"]), ("data/sites_WY.csv", False))

    def test_exactly_one_state_option(self):
        self.assertEqual(run(["shard-of"], self.d)[0], 2)
        self.assertEqual(run(["shard-of", "--hq-state", "OH", "--site-state", "OH"], self.d)[0], 2)

    def test_usps_state_with_foreign_country_warns(self):
        _, _, note = atlas.shard_of("org", "CA", "CA")
        self.assertIn("WARNING", note)


class RealDataSmoke(unittest.TestCase):
    @unittest.skipUnless((HERE.parent / "data" / "organizations_OH.csv").exists(), "real data not present")
    def test_cli_runs_against_real_data(self):
        p = subprocess.run([sys.executable, str(HERE / "atlas.py"), "next-id", "ORG", "--json"], capture_output=True, text=True,
                           cwd=HERE.parent)
        self.assertEqual(p.returncode, 0, p.stderr)
        r = json.loads(p.stdout)["prefixes"][0]
        self.assertGreater(int(r["next_id"].split("-")[1]), int(r["max_id"].split("-")[1]))
        self.assertEqual(r["duplicates"], {})

    @unittest.skipUnless((HERE.parent / "data" / "organizations_OH.csv").exists(), "real data not present")
    def test_known_answer_step2_finds_reuther_through_a_former_name(self):
        # No organization is named Reuther. ORG-000453's trade_names and ORG-001935's legal_name (merged into 000453) both read
        # "Momentous Mold and Machine (formerly Reuther Mold & Manufacturing Co., Inc.)"; before the change this was a step-4
        # substring hit only. Pinned loosely: rows are tombstoned never deleted, and tidying the text into a plain trade name
        # still gives an exact step-2 match, so the intersection stays non-empty.
        p = subprocess.run([sys.executable, str(HERE / "atlas.py"), "dedupe-check", "--name", "Reuther Mold & Manufacturing", "--json"],
                           capture_output=True, text=True, cwd=HERE.parent)
        res = json.loads(p.stdout)
        self.assertTrue({"ORG-000453", "ORG-001935"} & {h["id"] for h in res["steps"][1]["hits"]})

    @unittest.skipUnless((HERE.parent / "data" / "sites_OK.csv").exists(), "real data not present")
    def test_known_answer_site_name_step5_finds_garlock(self):
        # SITE-003064 "Garlock Sealing Technologies - Palmyra" (tier A, under Enpro Inc.) is no organization's name. Only step 5
        # is pinned: a later org create named "Garlock Sealing Technologies" (what PR #243 did for IFS Coatings) must not break this.
        p = subprocess.run([sys.executable, str(HERE / "atlas.py"), "dedupe-check", "--name", "Garlock Sealing Technologies", "--json"],
                           capture_output=True, text=True, cwd=HERE.parent)
        res = json.loads(p.stdout)
        self.assertIn("SITE-003064", [h["id"] for h in res["steps"][4]["hits"]])


class StreetKey(unittest.TestCase):
    """street_key must not collapse a real street to '' (L3 finding on #164: '#6 Capper Drive' -> '' matched another blank)."""

    def test_leading_hash_building_number(self):
        self.assertEqual(atlas.street_key("#6 Capper Drive"), "6 capper dr")

    def test_unit_first_then_street(self):
        self.assertEqual(atlas.street_key("Suite 100, 200 Main St"), "200 main st")
        self.assertEqual(atlas.street_key("200 Main St, Suite 100"), "200 main st")
        self.assertEqual(atlas.street_key("200 Main St #4"), "200 main st")

    def test_digit_free_comma_street_keeps_whole_string(self):
        self.assertEqual(atlas.street_key("Ironstone House, Ironstone Way"), "ironstone house ironstone way")

    def test_digit_free_street_before_numbered_part_is_kept(self):
        # Codex on #197: SITE-016517 "Five Bottle Drive, SR 352"; postal-code control from SITE-002457/002459
        self.assertEqual(atlas.street_key("Five Bottle Drive, SR 352"), "five bottle dr sr 352")
        self.assertNotEqual(atlas.street_key("Lenni Rd., Lenni, PA 19052"), atlas.street_key("West Lenni Rd., Lenni, PA 19052"))

    def test_unit_only_is_empty(self):
        self.assertEqual(atlas.street_key("Unit 4"), "")
        self.assertEqual(atlas.street_key(""), "")


if __name__ == "__main__":
    unittest.main()
