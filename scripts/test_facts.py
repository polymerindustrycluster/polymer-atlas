"""Facts in data/facts/: writing them into data/ and out again, and a planted error in a facts-only batch for each check."""
import contextlib, csv, hashlib, io, json, subprocess, sys, tempfile, unittest
from datetime import date
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
import atlas
import audit_evidence_coverage
import build_graph
import build_harness_scorecard
import build_site
import check_evidence_binding as gate
import check_pr_rules as rules
import check_row_loss as loss
import export_release
import facts
import facts_dolt
import review_pr
from integrate import delta_compare
from test_check_pr_rules import gh_says

TODAY = date.today().isoformat()
PAGE = "https://acme.example/about"
SAVED = "https://web.archive.org/web/20261220000000/" + PAGE
CAPTURED = SAVED.replace("/https", "id_/https")
QUOTE = "Acme Polymer molds nylon gears for cars."
CAPTURE = f"<main>{QUOTE}</main>".encode()
LABEL = "claude-code company-materials-x"
FOLDER = "tasks/company-materials-x/"
BATCH = "data/facts/company-materials-x.csv"


def fact(**kw):
    return dict.fromkeys(facts.COLS, "") | dict(record_id="ORG-000001", field="materials", value="nylon_pa", basis="quoted", source_class="own_site",
                                                source_ref=PAGE, quote=QUOTE, archive_ref=SAVED, captured_on="2026-12-20", observed_on=TODAY,
                                                tier="A", in_record="yes", batch=LABEL) | kw


BARE = dict.fromkeys(("source_class", "source_ref", "quote", "archive_ref", "captured_on", "observed_on", "tier"), "")  # no source of its own
OLD = [fact(value="epoxy", evidence_id="EVD-000001", batch="claude-code old-lane", quote="", basis="listed", archive_ref="", captured_on="", observed_on="2026-01-01"),
       fact(value="nylon_pa", record_id="SITE-000001", basis="unproven", batch="before-facts", **BARE)]
OLD_FORM = dict(evidence_id="EVD-000001", form="3", claim_type="scope", address_role="", archived_by="")


def table(cols, rows):
    out = io.StringIO()
    w = csv.DictWriter(out, cols, lineterminator="\n", extrasaction="ignore")
    w.writeheader()
    w.writerows(rows)
    return out.getvalue()


class Tree(unittest.TestCase):
    """A small Atlas whose main holds two facts; `batch` adds a facts-only batch on a branch."""

    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        self.write("data/organizations_OH.csv", "org_id,legal_name,trade_names,processes_other_note,materials_other_note,employee_band_ohio,website,notes,pic_member\n"
                                                "ORG-000001,Acme Polymer,,,,,https://acme.example/,,\n")
        self.write("data/sites_OH.csv", "site_id,org_id,site_name,processes_other_note,materials_other_note,employee_band_site,street_address,city,state\n"
                                        "SITE-000001,ORG-000001,Acme,,,,1 Main St,Akron,OH\n")
        self.write("data/archive_links.csv", table(facts.ARCHIVE, []))
        for name, head in {"ecosystem": "org_id,legal_name", "programs": "program_id,name", "registry_links": "org_id,registry,registry_id,match_basis,as_of,site_id",
                           "lab_accreditations": "site_id", "accreditation_scope_methods": "accreditation_id", "test_methods": "method_id,name"}.items():
            self.write(f"data/{name}.csv", head + "\n")
        self.write("data/evidence_sites_OH.csv", table(facts.EVIDENCE, [dict.fromkeys(facts.EVIDENCE, "") | dict(
            evidence_id="EVD-000002", record_table="sites", record_id="SITE-000001", claim_type="existence", claim_detail="A plant", source_class="own_site", source_ref=PAGE, created_by="old")]))
        self.write("data/facts/before.csv", table(facts.COLS, OLD))
        self.write(facts.FORMS_FILE, table(facts.FORM_COLS, [OLD_FORM]))
        self.write("docs/schema/vocab.json", json.dumps({"vocabularies": {n: {"values": v} for n, v in {
            "PROCESSES": ["injection_molding"], "RING3_PROCESSES": [], "MATERIALS": ["nylon_pa", "epoxy", "abs"], "MARKETS": [], "CERTS": []}.items()}}))
        self.write("docs/sources_registry.csv", "source_id,source_name,status\nown_sites,Company pages,pulled\n")
        self.write("docs/SOURCES.md", "| Company pages | x |\n")
        self.write("tasks/QUEUE.md", "- [ ] `claimed:claude-code 2026-12-29` `facts-x`\n")
        self.write("tasks/old-lane/README.md", "Built by: Claude\n")
        self.write("tasks/a/AUDIT.md", "Label: claude-code old-lane; old\nResult: PASS\nSample: all\nReviewers: two\n")
        self.write(rules.BASELINE, "# none\n")
        self.write(".gitignore", "build/\ndata/value_basis.csv\ndata/facts-as-filled.json\n")
        self.git("init", "-q", "-b", "main")
        self.commit()
        self.git("checkout", "-q", "-b", "pr")

    def write(self, path, text):
        p = self.root / path
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text)

    def git(self, *args):
        return subprocess.run(["git", "-C", str(self.root), "-c", "user.name=t", "-c", "user.email=t@example.org", *args],
                              check=True, capture_output=True, text=True).stdout.strip()

    def commit(self):
        self.git("add", "-A")
        self.git("commit", "-qm", "x")

    def batch(self, *new, proofs=None, **proof):
        self.write(BATCH, table(facts.COLS, new))
        self.write(FOLDER + "README.md", "Built by: Claude\n")
        self.write(FOLDER + "check.py", "pass\n")
        rows = []
        for e in facts.as_evidence(facts.texts(self.root))[0]:
            if e["created_by"] == LABEL:
                rows.append(dict(evidence_id=e["evidence_id"], record_id=e["record_id"], claim_sha256=gate.claim_sha256(e), capture=CAPTURED,
                                 capture_date="2026-12-20", capture_sha256=hashlib.sha256(CAPTURE).hexdigest(), quote_offset=0, verdict="VERIFIED",
                                 reader_family="Gemini", reader_date=TODAY) | proof)
        self.write(FOLDER + "BINDING_PROOF.csv", table(gate.PROOF_COLS, rows if proofs is None else proofs))
        self.commit()

    def guard(self):
        """The row-loss check of the working tree against main."""
        out = io.StringIO()
        with contextlib.redirect_stdout(out), mock.patch.object(loss, "ROOT", self.root), mock.patch.object(sys, "argv", ["x", "--base", "main"]):
            return loss.main(), out.getvalue()


class FillAndStrip(Tree):
    def cell(self, path, column):
        with open(self.root / "data" / path, newline="") as fh:
            return next(csv.DictReader(fh))[column]

    def committed(self):
        return {p.relative_to(self.root).as_posix(): p.read_bytes() for p in (self.root / "data").rglob("*.csv")}

    def refused(self, call, words):
        with self.assertRaises(facts.FactError) as e:
            call(self.root)
        self.assertIn(words, str(e.exception))

    def test_fill_writes_what_the_other_scripts_read_and_strip_takes_it_out_exactly(self):
        self.batch(fact())
        before = self.committed()
        facts.fill(self.root)
        self.assertEqual(self.cell("organizations_OH.csv", "materials"), "epoxy;nylon_pa")
        self.assertEqual(self.cell("sites_OH.csv", "materials"), "nylon_pa")
        with open(self.root / "data/evidence_organizations_OH.csv", newline="") as fh:
            old, new = csv.DictReader(fh)
        self.assertEqual(old["claim_detail"], "organizations.materials includes epoxy (org scope, own-site disclosure)")
        self.assertEqual((new["claim_detail"], new["claim_type"], new["source_class"]), (f"Materials: nylon_pa (Wayback capture); quote: {QUOTE}", "scope", "own_site"))
        self.assertRegex(new["evidence_id"], r"^FCT-[0-9A-F]{12}$")
        self.assertEqual(self.cell("archive_links.csv", "evidence_id"), new["evidence_id"])
        self.assertTrue((self.root / "data/value_basis.csv").exists())
        facts.strip(self.root)
        self.assertEqual(self.committed(), before)

    def test_a_fact_added_after_fill_is_not_taken_for_a_hand_edit(self):
        facts.fill(self.root)
        self.write(BATCH, table(facts.COLS, [fact()]))
        facts.fill(self.root)
        self.assertEqual(self.cell("organizations_OH.csv", "materials"), "epoxy;nylon_pa")

    def test_a_cell_edited_by_hand_is_refused_and_nothing_is_written(self):
        facts.fill(self.root)
        p = self.root / "data/organizations_OH.csv"
        whole = p.read_text()
        p.write_text(whole.replace("epoxy", "epoxy;epoxy"))
        self.refused(facts.strip, "'epoxy;epoxy'")
        p.write_text(whole.replace("epoxy", "epoxy;abs"))
        before = self.committed()
        self.refused(facts.strip, "ORG-000001 materials: 'epoxy;abs', from the facts 'epoxy'")
        self.assertEqual(self.committed(), before)

    def test_a_copied_row_edited_lost_or_doubled_by_hand_is_refused(self):
        self.batch(fact())
        facts.fill(self.root)
        for name in ("evidence_organizations_OH.csv", "archive_links.csv"):
            p = self.root / "data" / name
            whole = p.read_text()
            last = whole.splitlines(keepends=True)[-1]
            for text, words in ((whole.replace(last, last.replace(LABEL, "x")), f"{name} FCT-"), (whole.replace(last, ""), "is gone or doubled"), (whole + last, "is gone or doubled")):
                p.write_text(text)
                self.refused(facts.strip, words)
                self.assertEqual(p.read_text(), text)
            p.write_text(whole)
        facts.strip(self.root)

    def test_changes_overlooks_what_fill_wrote_and_nothing_else(self):
        self.batch(fact())
        facts.fill(self.root)
        self.assertEqual(facts.changes(self.root), [])
        site = self.root / "data/sites_OH.csv"
        site.write_text(site.read_text().replace("SITE-000001", "SITE-000002"))
        self.assertRaises(facts.FactError, facts.changes, self.root)  # its material now stands on another record
        site.write_text(site.read_text().replace("SITE-000002", "SITE-000001"))
        self.write("data/events.csv", "event_id\n")
        self.assertEqual(facts.changes(self.root), ["data/events.csv"])
        with open(self.root / BATCH, "a") as fh:
            fh.write("\n")
        self.assertCountEqual(facts.changes(self.root), ["data/events.csv", BATCH])

    def test_a_script_that_reads_the_columns_stops_without_them(self):
        with self.assertRaises(SystemExit) as e:
            facts.require_filled(self.root / "data")
        self.assertIn("facts.py fill", str(e.exception))
        facts.fill(self.root)
        facts.require_filled(self.root / "data")
        shard = self.root / "data/organizations_OH.csv"
        whole = shard.read_text()
        shard.write_text(whole.replace(",markets_served,", ",markets,"))
        self.assertRaises(SystemExit, facts.require_filled, self.root / "data")  # one of the four columns is gone
        shard.write_text(whole)
        self.write(BATCH, table(facts.COLS, [fact()]))
        self.assertRaises(SystemExit, facts.require_filled, self.root / "data")  # filled before this fact came

    def test_no_reader_of_facts_or_evidence_runs_on_a_tree_without_them(self):
        data = self.root / "data"
        with mock.patch.object(build_graph, "DATA", data):
            for read in (build_graph.build_graph, lambda: atlas.main(["--data-dir", str(data), "next-id", "EVD"]), lambda: audit_evidence_coverage.inventory(data),
                         lambda: build_harness_scorecard.collect_scorecard(self.root)):
                with self.assertRaises(SystemExit) as e:
                    read()
                self.assertIn("facts.py fill", str(e.exception))

    def test_a_table_that_fill_could_not_put_back_is_refused_before_it_writes(self):
        shard = self.root / "data/organizations_OH.csv"
        good = shard.read_text()
        for text, words in ((good.replace("org_id,", "sort_id,org_id,").replace("ORG-000001,", "ORG-000002,ORG-000001,"), "the first column must be org_id"),
                            (good.replace("org_id,legal_name,", "org_id,website,"), "no column may stand twice"),
                            (good.replace("Acme Polymer", '"Acme Polymer"'), "write it with csv.writer"), (good.replace("\n", "\r\n"), "write it with csv.writer")):
            shard.write_bytes(text.encode())
            before = self.committed()
            self.refused(facts.fill, words)
            self.assertEqual(self.committed(), before)
        shard.write_text(good)
        self.write("data/evidence_organizations_OH.csv", table(facts.EVIDENCE, []))  # a shard with a header only is not one that fill made
        before = self.committed()
        facts.fill(self.root)
        facts.strip(self.root)
        self.assertEqual(self.committed(), before)

    def test_fill_names_a_retired_fact_of_an_unknown_record(self):
        self.write(BATCH, table(facts.COLS, [fact(record_id="ORG-000009", in_record="no")]))
        self.refused(facts.fill, "ORG-000009")

    def test_check_refuses_a_filled_tree_a_copy_and_a_lost_row(self):
        facts.check(self.root)
        facts.fill(self.root)
        self.refused(facts.check, "is filled")
        facts.strip(self.root)
        shard = self.root / "data/evidence_sites_OH.csv"
        kept = shard.read_text()
        for eid, claim, words in (("EVD-000003", "Materials: abs; quote: x", "belongs in data/facts/"), ("EVD-000001", "A plant", "stands in data/ and in the facts")):
            shard.write_text(kept + f"{eid},sites,SITE-000001,scope,{claim},own_site,{PAGE},,supports_A,x,,\n")
            self.refused(facts.check, words)
        shard.write_text(kept + f"FCT-0123456789AB,sites,SITE-000001,existence,A plant,own_site,{PAGE},,supports_A,x,,\n")
        self.refused(facts.check, "belongs in data/facts/")  # an id made for a fact, without the fact
        named = "EVD-000004,sites,SITE-000001,scope,The plant molds nylon_pa parts,own_site,x,,supports_A,x,,\n"
        shard.write_text(kept + named)
        for record, value, eid, ok in (("SITE-000001", "nylon_pa", "EVD-000004", True), ("SITE-000001", "nylon_pa", "EVD-000009", False), ("ORG-000001", "nylon_pa", "EVD-000004", False),
                                       ("SITE-000001", "abs", "EVD-000004", False)):
            self.write(BATCH, table(facts.COLS, [fact(record_id=record, value=value, basis="mentioned", evidence_id=eid, **BARE)]))
            facts.check(self.root) if ok else self.refused(facts.check, f"no evidence row {eid} names {value} for {record}")

    def test_rows_the_schema_refuses(self):
        for change in (dict(value="nylon"), dict(field="colour"), dict(record_id="ORG-000009"), dict(quote=""), dict(source_ref=""), dict(source_class=""), dict(tier=""), dict(tier="Z"),
                       dict(basis="sure"), dict(in_record=""), dict(batch=""), dict(basis="unproven"), dict(evidence_id="EVD-000007"), dict(basis="unproven", in_record="no", **BARE)):
            with self.subTest(change):
                self.write(BATCH, table(facts.COLS, [fact(**change)]))
                self.refused(facts.check, BATCH)

    def test_files_that_cannot_be_read_whole(self):
        good = table(facts.COLS, [fact()])
        for text, words in ((good + "ORG-000001,materials\n", "2 cells"), (good.replace("record_id", "record"), "header"), (good + good.split("\n", 1)[1], "the same fact stands at")):
            with self.subTest(words):
                self.write(BATCH, text)
                self.refused(facts.check, words)
        self.write(BATCH, good)
        self.write("data/facts/Notes.txt", "x")
        self.refused(facts.check, "is not a facts file")
        (self.root / "data/facts/Notes.txt").unlink()
        (self.root / "data/facts/linked.csv").symlink_to(self.root / BATCH)
        self.refused(facts.check, "is a link")
        (self.root / "data/facts/linked.csv").unlink()
        (self.root / "data/facts").rename(self.root / "elsewhere")
        (self.root / "data/facts").symlink_to("../elsewhere")
        self.refused(facts.check, "is a link")
        self.commit()
        self.refused(lambda root: facts.texts(root, "HEAD"), "is not a plain file")

    def test_the_same_source_twice_and_a_form_that_hides_a_quote(self):
        self.write(BATCH, table(facts.COLS, [fact(value="epoxy")]))  # OLD holds it from this page under EVD-000001
        self.refused(facts.check, "the same fact stands at")
        self.write(BATCH, table(facts.COLS, []))
        self.write(facts.FORMS_FILE, table(facts.FORM_COLS, [OLD_FORM, OLD_FORM | dict(form="1")]))
        self.refused(facts.check, "names an evidence_id twice")
        self.write(facts.FORMS_FILE, table(facts.FORM_COLS, [OLD_FORM]))
        self.write("data/facts/before.csv", table(facts.COLS, [OLD[0] | dict(basis="quoted", quote="X"), OLD[1]]))
        self.refused(facts.check, "is written without its quote")

    def test_a_fact_about_a_record_that_is_not_there_stops_fill_before_it_writes(self):
        self.write(BATCH, table(facts.COLS, [fact(record_id="ORG-000009")]))
        before = self.committed()
        with self.assertRaises((facts.FactError, KeyError)):
            facts.fill(self.root)
        self.assertEqual(self.committed(), before)

    def test_a_term_that_is_not_on_the_list_stops_fill_before_it_writes(self):
        self.batch(fact(value="unobtainium"), proofs=[])
        before = self.committed()
        with self.assertRaises(facts.FactError) as e:
            facts.fill(self.root)
        self.assertIn("unobtainium", str(e.exception))
        self.assertEqual(self.committed(), before)

    def test_a_build_from_before_a_fact_was_removed_is_old(self):
        data, build = self.root / "data", self.root / "build"
        db = build / "atlas.db"
        self.batch(fact())
        facts.fill(self.root)
        for name in ("atlas.db", *(f"{t}_all.csv" for t in export_release.SHARDED)):
            self.write(f"build/{name}", "x\n")
        self.assertTrue(facts.is_current(data))
        (self.root / BATCH).unlink()
        self.assertFalse(facts.is_current(data))
        self.assertFalse(export_release.build_is_current(data, build, db))
        self.assertRaises(SystemExit, facts.require_filled, data)

    def test_a_table_put_back_after_fill_is_not_taken_for_a_filled_one(self):
        self.batch(fact())
        for name in ("evidence_organizations_OH.csv", "archive_links.csv", "organizations_OH.csv"):
            with self.subTest(name):
                facts.fill(self.root)
                self.assertTrue(facts.is_current(self.root / "data"))
                path = self.root / "data" / name
                filled = path.read_text()
                path.unlink() if name.startswith("evidence_") else path.write_text(self.git("show", f"HEAD:data/{name}") + "\n")
                self.assertFalse(facts.is_current(self.root / "data"))
                path.write_text(filled)

    def test_the_pages_call_a_filled_tree_clean_and_a_hand_edit_not(self):
        self.batch(fact())
        facts.fill(self.root)
        self.assertFalse(build_site.git_info(self.root)["dirty"])
        self.write("data/programs.csv", "program_id,name\nPRG-1,x\n")
        self.assertTrue(build_site.git_info(self.root)["dirty"])

    def test_two_branches_never_make_the_same_id(self):
        ids = {facts.fact_id(fact(**k)) for k in ({}, dict(value="abs"), dict(record_id="SITE-000001"), dict(source_ref=PAGE + "/2"), dict(field="processes"))}
        self.assertEqual(len(ids), 5)
        self.assertEqual(facts.fact_id(fact()), facts.fact_id(fact(quote="other words", batch="other")))


class ToolsOnFacts(Tree):
    def test_the_integration_check_compares_facts_by_value_and_source(self):
        self.batch(fact(), fact(value="abs"))
        self.assertEqual(sum(family == "facts" for family, _ in delta_compare.rows(self.root, "HEAD")), 4)

    def test_two_facts_of_one_record_are_carried_over_one_by_one(self):
        two = [OLD[0], fact(value="abs", batch="claude-code old-lane")]
        self.git("checkout", "-q", "main")
        self.write("data/facts/before.csv", table(facts.COLS, two))
        self.commit()
        self.git("update-ref", "refs/remotes/origin/main", "main")
        self.git("checkout", "-q", "-B", "pr")
        self.write("data/facts/before.csv", table(facts.COLS, [two[0], two[1] | dict(note="read again")]))
        self.commit()
        self.git("checkout", "-q", "main")
        with mock.patch.dict(sys.modules, delta_compare=delta_compare):
            from integrate import cell_replay
        cell_replay.replay("pr", self.root)
        with open(self.root / "data/facts/before.csv", newline="") as fh:
            self.assertEqual({r["value"]: r["note"] for r in csv.DictReader(fh)}, {"epoxy": "", "abs": "read again"})

    def test_the_review_helper_does_not_count_an_old_form_as_evidence(self):
        forms = table(facts.FORM_COLS, [OLD_FORM])
        packet = review_pr.build_review_packet(changed_files=[facts.FORMS_FILE], diff_text="", data_pairs={facts.FORMS_FILE: ("", forms)}, task_readmes={},
                                               added_decisions_lines=[], pr_meta=dict(branch="pr", head_sha="2" * 8, body=""))
        self.assertEqual(packet["data_summary"]["evidence_rows_added"], 0)

    def test_the_review_helper_counts_a_fact_as_evidence(self):
        self.batch(fact())
        packet = review_pr.build_review_packet(changed_files=[BATCH, FOLDER + "check.py"], diff_text="", data_pairs={BATCH: ("", (self.root / BATCH).read_text())}, task_readmes={},
                                               added_decisions_lines=[], pr_meta=dict(branch="pr", head_sha="2" * 8, body=""))
        self.assertEqual(packet["data_summary"]["evidence_rows_added"], 1)
        self.assertEqual(packet["review_tier"]["required_reviews"], 2)
        self.assertIn("MISSING_INPUTS_SHA256", {f["code"] for f in packet["blocking_findings"]})

    def test_the_dolt_proof_reads_the_forms_file(self):
        self.write(facts.FORMS_FILE, "not,a,form\n")
        with mock.patch.object(facts_dolt, "dolt", side_effect=AssertionError("started Dolt")):
            self.assertRaisesRegex(facts.FactError, "the header must be", facts_dolt.prove, self.root)


class GateOnFacts(Tree):
    def gate(self, capture=CAPTURE, mode="--new-since"):
        out, branch = io.StringIO(), self.git("rev-parse", "--abbrev-ref", "HEAD")
        self.git("checkout", "-q", "-B", "merged", "main")
        self.git("merge", "-q", "--no-ff", "-m", "merge", branch)  # as GitHub does before the gate runs
        with contextlib.redirect_stdout(out), mock.patch.object(gate, "ROOT", self.root), mock.patch.object(gate, "TREE", self.root), \
                mock.patch.object(gate, "fetch_url", return_value=capture), mock.patch.object(gate, "paced", lambda f: f):
            code = gate.main([mode, "main"])
        self.git("checkout", "-q", branch)
        return code, out.getvalue()

    def test_a_good_batch_passes_and_each_fact_is_judged(self):
        self.batch(fact(), fact(value="abs"))
        code, out = self.gate()
        self.assertEqual(code, 0, out)
        self.assertIn("2 rows added or changed", out)
        self.assertIn("2 PASS", out)
        self.assertEqual(self.gate(mode="--provenance-since")[0], 0)

    def test_a_quote_the_page_does_not_print(self):
        self.batch(fact(quote="Acme Polymer molds nylon gears for ships."))
        code, out = self.gate()
        self.assertEqual(code, 1, out)
        self.assertIn("the quote is not at that offset", out)

    def test_a_page_that_is_not_the_companys(self):
        self.batch(fact(source_ref="https://other.example/about", archive_ref=SAVED.replace("acme.example", "other.example")), capture=CAPTURED.replace("acme.example", "other.example"))
        code, out = self.gate()
        self.assertEqual(code, 1, out)

    def test_a_fact_without_a_proof(self):
        self.batch(fact(), proofs=[])
        code, out = self.gate()
        self.assertEqual(code, 1, out)
        self.assertIn("no proof line", out)

    def test_a_batch_without_a_folder(self):
        self.batch(fact(batch="claude-code nowhere"))
        self.assertEqual(self.gate(mode="--provenance-since")[0], 1)

    def test_a_new_value_without_a_quote(self):
        for change in (dict(basis="unproven", **BARE), dict(basis="mentioned", evidence_id="EVD-000002", **BARE)):
            with self.subTest(change["basis"]):
                self.batch(fact(value="abs", **change))
                code, out = self.gate()
                self.assertEqual(code, 1, out)
                self.assertIn("ORG-000001 materials abs is new and no quoted fact states it", out)

    def test_an_unproven_fact_beside_a_proven_value(self):
        self.batch(fact(value="epoxy", basis="unproven", **BARE))
        self.assertIn("ORG-000001 materials epoxy is new and no quoted fact states it", self.gate()[1])

    def test_a_new_fact_with_an_old_id(self):
        self.write(facts.FORMS_FILE, table(facts.FORM_COLS, [OLD_FORM, dict(evidence_id="EVD-000003", form="1", claim_type="scope", address_role="", archived_by="")]))
        self.batch(fact(evidence_id="EVD-000003", archive_ref=""))
        code, out = self.gate()
        self.assertEqual(code, 1, out)
        self.assertIn("EVD-000003 is not on the base", out)

    def test_a_retired_fact_taken_up_again_or_moved_to_another_saved_page_is_read_again(self):
        self.git("checkout", "-q", "main")
        self.batch(fact(), fact(value="abs", in_record="no"))
        listed = OLD[0] | dict(in_record="no")
        self.write("data/facts/before.csv", table(facts.COLS, [listed, OLD[1]]))
        self.commit()
        self.git("checkout", "-q", "-B", "pr")
        for new, words in (((fact(), fact(value="abs")), "1 rows added or changed"), ((fact(archive_ref=SAVED.replace("20261220", "20261221")), fact(value="abs", in_record="no")), "1 rows added or changed"),
                           ((fact(in_record="no"), fact(value="abs", in_record="no")), "0 rows added or changed")):
            self.write(BATCH, table(facts.COLS, new))
            self.commit()
            self.assertIn(words, self.gate()[1])
        self.write("data/facts/before.csv", table(facts.COLS, OLD))
        self.commit()
        code, out = self.gate()
        self.assertEqual(code, 1, out)
        self.assertIn("ORG-000001 materials epoxy is new and no quoted fact states it", out)

    def test_an_edited_old_fact_is_judged_again(self):
        self.write("data/facts/before.csv", table(facts.COLS, [OLD[0] | dict(tier="B"), OLD[1]]))
        self.commit()
        code, out = self.gate()
        self.assertEqual(code, 1, out)
        self.assertIn("1 rows added or changed", out)

    def test_a_facts_file_that_cannot_be_read(self):
        self.batch(fact())
        self.write(BATCH, (self.root / BATCH).read_text() + "ORG-000001\n")
        self.commit()
        code, out = self.gate()
        self.assertEqual(code, 2, out)

    def test_moving_rows_into_facts_adds_and_loses_nothing(self):
        """The conversion itself: main holds columns and rows, the branch holds facts."""
        self.git("checkout", "-q", "main")
        facts.fill(self.root)
        for p in ("data/facts/before.csv", facts.FORMS_FILE):
            (self.root / p).unlink()
        self.git("add", "-A", "--", "data")
        self.git("commit", "-qm", "as it was")
        self.git("checkout", "-q", "-b", "convert")
        self.write("data/facts/before.csv", table(facts.COLS, OLD))
        self.write(facts.FORMS_FILE, table(facts.FORM_COLS, [OLD_FORM]))
        facts.strip(self.root)
        self.commit()
        code, out = self.gate()
        self.assertEqual(code, 0, out)
        self.assertIn("0 rows added or changed", out)
        self.assertEqual(self.guard()[0], 0)
        self.write("data/facts/before.csv", table(facts.COLS, OLD[:1]))  # a value that no evidence row names, lost on the way
        self.assertIn("SITE-000001|materials|nylon_pa", self.guard()[1])


class TheMove(Tree):
    """main holds columns and rows, and the branch moves them into facts. Each plant adds, drops or changes something on the way."""

    def setUp(self):
        super().setUp()
        self.git("checkout", "-q", "main")
        extra = [fact(value="abs", evidence_id="EVD-000005", archive_ref="", captured_on="", batch="claude-code old-lane"), fact(value="nylon_pa", in_record="no", evidence_id="EVD-000006", archive_ref="", captured_on="", batch="claude-code old-lane")]
        self.forms = [OLD_FORM, *(OLD_FORM | dict(evidence_id=i, form="2") for i in ("EVD-000005", "EVD-000006"))]
        self.old = [*OLD, *extra]
        self.put(self.old)
        facts.fill(self.root)
        for p in ("data/facts/before.csv", facts.FORMS_FILE, "data/" + facts.AS_FILLED):
            (self.root / p).unlink()
        self.git("add", "-A", "--", "data")
        self.git("commit", "-qm", "as it was")
        self.git("checkout", "-q", "-B", "pr")
        facts_dir = self.root / "data/facts"
        self.put(self.old)
        facts.strip(self.root)
        self.assertTrue(facts_dir.is_dir())
        self.commit()

    def put(self, rows, forms=None):
        self.write("data/facts/before.csv", table(facts.COLS, rows))
        self.write(facts.FORMS_FILE, table(facts.FORM_COLS, forms or self.forms))

    def added(self):
        with mock.patch.object(rules, "REPO", self.root):
            return rules.added_without_source("main", "pr")

    def test_the_move_passes(self):
        code, out = GateOnFacts.gate(self)
        self.assertEqual((code, self.added()), (0, 0), out)
        self.assertIn("0 rows added or changed", out)
        self.assertEqual(self.guard()[0], 0)

    def test_what_the_move_does_not_make(self):
        epoxy, nylon, abs_, retired = self.old
        for name, rows, words in (
                ("an unproven fact beside a quoted one", [*self.old, fact(value="abs", basis="unproven", batch="claude-code nowhere", **BARE)], "the move does not make it"),
                ("a value the record did not hold", [*self.old, fact(value="hdpe", basis="unproven", batch="before-facts", **BARE)], "the move does not make it"),
                ("text in the note of an unproven fact", [epoxy, nylon | dict(note="seen at a fair"), abs_, retired], "the move does not make it"),
                ("a new quoted fact", [*self.old, fact(value="hdpe")], "is not the row that stood before the move"),
                ("another saved page", [epoxy, nylon, abs_ | dict(archive_ref=SAVED, captured_on="2026-12-20"), retired], "EVD-000005 is not the row"),
                ("a retired quote that proves a new value", [epoxy, nylon, abs_, retired | dict(in_record="yes")], "the move does not make it"),
                ("a held value retired", [epoxy, nylon, abs_ | dict(in_record="no"), retired], "the move does not make it"),
                ("a value lost", [epoxy, abs_, retired], "is missing from the facts")):
            with self.subTest(name):
                self.put(rows)
                self.commit()
                code, out = GateOnFacts.gate(self)
                self.assertEqual(code, 1, out)
                self.assertIn(words, out)
                self.assertGreater(self.added(), 0)

    def test_a_date_without_a_page(self):
        epoxy, nylon, abs_, retired = self.old
        self.put([epoxy, nylon, abs_ | dict(captured_on="2026-12-29"), retired])
        self.commit()
        code, out = GateOnFacts.gate(self)
        self.assertEqual(code, 1, out)
        self.assertIn("EVD-000005: stands in the facts, and the move does not make it", out)
        self.assertGreater(self.added(), 0)

    def test_a_source_left_in_the_old_tables(self):
        epoxy, nylon, abs_, retired = self.old
        rows, _ = facts.as_evidence(facts.texts(self.root))
        path = next((self.root / "data").glob("evidence_organizations_*.csv"), self.root / "data/evidence_organizations_OH.csv")
        header, held = facts.read_table(path) if path.exists() else (facts.EVIDENCE, [])
        self.write(path.relative_to(self.root).as_posix(), table(facts.EVIDENCE, [*(dict(zip(header, r)) for r in held), *(r for r in rows if r["evidence_id"] == "EVD-000005")]))
        forms = [f for f in self.forms if f["evidence_id"] != "EVD-000005"]
        for name, now in (("called mentioned", [abs_ | BARE | dict(basis="mentioned", batch="before-facts", evidence_id="EVD-000005")]), ("left out", [])):
            with self.subTest(name):
                self.put([epoxy, nylon, *now, retired], forms)
                self.commit()
                code, out = GateOnFacts.gate(self)
                self.assertEqual(code, 1, out)
                self.assertIn("ORG-000001 materials abs quoted EVD-000005: is missing from the facts", out)
                self.assertGreater(self.added(), 0)

    def test_every_value_gone(self):
        self.put([f | dict(in_record="no") for f in self.old if f["source_ref"]])
        code, out = self.guard()
        self.assertEqual(code, 1, out)
        self.assertIn("ORG-000001|materials|abs", out)


class TheQuote(Tree):
    """The evidence row can read the same while the quote in the fact is another."""

    def setUp(self):
        super().setUp()
        self.git("checkout", "-q", "main")
        self.held = OLD[0] | dict(basis="quoted", quote=QUOTE, note="page read twice")
        self.put(self.held, "2")
        self.commit()
        self.git("checkout", "-q", "-B", "pr")
        self.rows = facts.as_evidence(facts.texts(self.root))

    def put(self, held, form):
        self.write("data/facts/before.csv", table(facts.COLS, [held, OLD[1]]))
        self.write(facts.FORMS_FILE, table(facts.FORM_COLS, [OLD_FORM | dict(form=form)]))

    def test_a_form_that_drops_the_quote(self):
        whole = f'Quote: "{QUOTE}" | page read twice'
        for change in (dict(quote="org scope, own-site disclosure"), dict(quote="", basis="listed")):
            with self.subTest(change):
                self.put(self.held | dict(note=whole) | change, "3")
                self.assertRaisesRegex(facts.FactError, "without its quote", facts.as_evidence, facts.texts(self.root))
                self.commit()
                self.assertNotEqual(GateOnFacts.gate(self)[0], 0)

    def test_a_quote_that_runs_into_the_note(self):
        self.put(self.held | dict(quote=QUOTE + '" | page', note="x"), "2")
        self.assertRaisesRegex(facts.FactError, "runs into the note", facts.as_evidence, facts.texts(self.root))

    def test_another_quote_is_judged_again(self):
        self.put(self.held | dict(quote=QUOTE.replace("cars", "ships")), "2")
        self.commit()
        code, out = GateOnFacts.gate(self)
        self.assertEqual(code, 1, out)

    def test_a_form_without_an_id(self):
        self.write(facts.FORMS_FILE, table(facts.FORM_COLS, [OLD_FORM | dict(form="2"), OLD_FORM | dict(evidence_id="")]))
        self.assertRaisesRegex(facts.FactError, "a row without one", facts.as_evidence, facts.texts(self.root))


class RowLossOnFacts(Tree):
    def test_a_removed_or_retired_fact_needs_a_reason(self):
        for rows, lost in ((OLD[1:], ["evidence: 1", "EVD-000001", "facts: 1"]), (OLD[:1], ["facts: 1", "SITE-000001|materials|nylon_pa"]),
                           ([OLD[0] | dict(in_record="no"), OLD[1]], ["facts: 1", "ORG-000001|materials|epoxy"])):
            with self.subTest(lost):
                self.write("data/facts/before.csv", table(facts.COLS, rows))
                code, out = self.guard()
                self.assertEqual(code, 1, out)
                for word in lost:
                    self.assertIn(word, out)
        self.write("tasks/z/REMOVALS.csv", "table,key,reason\nfacts,ORG-000001|materials|epoxy,wrong page\n")
        self.git("add", "-A")
        self.assertEqual(self.guard()[0], 0)

    def test_one_of_two_sources_gone(self):
        self.git("checkout", "-q", "main")
        self.batch(fact(value="epoxy", source_ref=PAGE + "/2"))
        self.git("checkout", "-q", "-B", "pr")
        self.write(BATCH, table(facts.COLS, [fact(value="epoxy", source_ref=PAGE + "/2", in_record="no")]))
        code, out = self.guard()
        self.assertEqual(code, 1, out)
        self.assertIn(f"facts: 1 removed, e.g. ORG-000001|materials|epoxy|{PAGE}/2|", out)

    def test_a_whole_file_gone(self):
        (self.root / "data/facts/before.csv").unlink()
        self.assertEqual(self.guard()[0], 1)


class RulesOnFacts(Tree):
    def judge(self, added=1, reviews=("OpenAI", "Google")):
        body = f"Built by: Claude\nClaim: facts-x\nSources: own_sites\nRows: facts +{added} ~0 -0\n"
        head = self.git("rev-parse", "pr")
        comments = [dict(created_at=f"2026-12-29T10:0{i}:00Z", association="MEMBER", body=f"**Review record**\nModel: {m}\nHead: {head}\nVerdict: APPROVE\n") for i, m in enumerate(reviews)]
        with mock.patch.object(rules, "REPO", self.root), mock.patch.object(rules, "gh_json", gh_says(head, body=body, comments=comments)):
            f = rules.collect(1, "main")
        out = []
        return rules.run(f, out.append), "\n".join(out), f

    def ready(self, *new):
        self.write(FOLDER + "INPUTS.sha256", "0" * 64 + "  provenance/x/page.html\n")
        self.batch(*(new or [fact()]))

    def test_a_good_batch_passes(self):
        self.ready()
        code, out, f = self.judge()
        self.assertEqual(code, 0, out)
        self.assertEqual(f["added_evidence_rows"], 1)

    def test_one_family_is_not_enough(self):
        self.ready()
        code, out, _ = self.judge(reviews=("OpenAI",))
        self.assertEqual(code, 1, out)
        self.assertIn("two model families", out)

    def test_the_size_cap_counts_facts(self):
        self.ready(*(fact(source_ref=f"{PAGE}/{i}") for i in range(rules.MAX_EVIDENCE_ROWS + 1)))
        code, out, _ = self.judge(added=1001)
        self.assertEqual(code, 1, out)
        self.assertIn("over the size cap", out)

    def test_a_batch_on_main_without_an_audit_blocks_the_next(self):
        self.git("checkout", "-q", "main")
        self.write("data/facts/earlier.csv", table(facts.COLS, [fact(value="abs", batch="claude-code earlier")]))
        self.commit()
        self.git("checkout", "-q", "pr")
        self.git("merge", "-q", "main")
        self.ready()
        code, out, _ = self.judge()
        self.assertEqual(code, 1, out)
        self.assertIn("claude-code earlier", out)

    def test_wrong_counts_no_inputs_and_an_unknown_source(self):
        self.ready()
        self.assertEqual(self.judge(added=2)[0], 1)
        self.batch(fact(source_class="registry", source_ref="Unheard Registry 7"))
        self.assertIn("unheard registry", self.judge()[1])
        (self.root / FOLDER / "INPUTS.sha256").unlink()
        self.commit()
        self.assertIn("INPUTS.sha256", self.judge()[1])

    def test_a_facts_file_that_cannot_be_read(self):
        self.ready()
        self.write(BATCH, (self.root / BATCH).read_text() + "ORG-000001\n")
        self.commit()
        self.assertEqual(self.judge()[0], 1)


if __name__ == "__main__":
    unittest.main()
