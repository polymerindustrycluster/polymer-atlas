"""The one move into data/facts/: main holds columns and rows, and the branch moves them. Each plant changes something on the way. Goes when facts_move.py goes."""
import subprocess, sys, unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
import facts
import facts_move
import test_facts
from test_facts import BARE, OLD, OLD_FORM, PAGE, SAVED, fact, rules, table

LANE = "claude-code old-lane"
OLDER = [*OLD, fact(value="abs", evidence_id="EVD-000005", archive_ref="", captured_on="", batch=LANE), fact(value="nylon_pa", in_record="no", evidence_id="EVD-000006", batch=LANE)]
FORMS = [OLD_FORM, OLD_FORM | dict(evidence_id="EVD-000005", form="2"), OLD_FORM | dict(evidence_id="EVD-000006", form="2", archived_by="claude-code saver")]
FACTS, SITES = "facts/before-2026-12-29.csv", "evidence_sites_OH.csv"


class TheMove(test_facts.Tree):
    def setUp(self):
        super().setUp()
        self.git("checkout", "-q", "main")
        self.write("data/facts/before.csv", table(facts.COLS, OLDER))
        self.write(facts.FORMS_FILE, table(facts.FORM_COLS, FORMS))
        facts.fill(self.root)
        for p in ("data/facts/before.csv", facts.FORMS_FILE, "data/" + facts.AS_FILLED):
            (self.root / p).unlink()
        self.write("data/ipeds/raw.json", "{}\n")
        self.write("tasks/saver/AUDIT.md", "Label: claude-code saver\nResult: PASS\nSample: all\nReviewers: two\n")
        self.git("add", "-A", "-f", "--", "data", "tasks")
        self.git("commit", "-qm", "as it was")
        self.git("checkout", "-q", "-B", "pr")
        self.moved = facts_move.moved(facts.tree(self.root, "main"))
        self.put({})
        self.commit()

    def put(self, changed):
        """data/ as the move leaves it, but for the changed files; None leaves a file out."""
        files = self.moved | changed
        for p in [p for p in (self.root / "data").rglob("*") if p.is_file()]:
            p.unlink()
        for name, content in files.items():
            if content is not None:
                self.write("data/" + name, content.decode())
        self.git("add", "-A", "-f", "--", "data")

    def refused(self, name, changed, words, code=1):
        """The gate refuses the change (1), or cannot read it (2), and so do the PR rules."""
        with self.subTest(name):
            self.put(changed)
            self.git("commit", "-qm", name)
            got, out = test_facts.GateOnFacts.gate(self)
            self.assertEqual(got, code, out)
            self.assertIn(words, out)
            self.rules_refuse()

    def pr_rules(self):
        """(exit code, output) of the PR rules on the branch, with two approvals, an audit, inputs and a description in order."""
        head, out = self.git("rev-parse", "pr"), []
        notes = [dict(created_at=str(i), association="MEMBER", body=f"**Review record**\nModel: {m}\nHead: {head}\nVerdict: APPROVE") for i, m in enumerate(("OpenAI", "Google"))]
        with mock.patch.object(rules, "REPO", self.root), mock.patch.object(rules, "gh_json", test_facts.gh_says(head, comments=notes)):
            f = rules.collect(1, "main")
        rows = rules.paper.rows_line({k: v for k, v in f.get("table_rows", {}).items() if any(v)})
        return rules.run(f | dict(body=f"Built by: Claude\nClaim: facts-x\nSources: own_sites\n{rows}"), out.append), "\n".join(out)

    def rules_refuse(self):
        code, out = self.pr_rules()
        self.assertEqual(code, 1, out)
        self.assertRegex(out, "COULD NOT COLLECT: (the move into data/facts/ differs|reading the pull request's files)")

    def edit(self, name, old, new):
        content = self.moved[name].decode()
        self.assertEqual(content.count(old), 1, content)
        return {name: content.replace(old, new).encode()}

    def facts(self, change):
        """The facts file with change(row) for each row: a list of rows, or the row as it is."""
        rows = [n for f in facts.parse(FACTS, self.moved[FACTS].decode(), facts.COLS) for n in change(f)]
        return {FACTS: table(facts.COLS, rows).encode()}

    def test_the_move_passes(self):
        code, out = test_facts.GateOnFacts.gate(self)
        self.assertEqual(code, 0, out)
        self.assertIn("0 rows added or changed", out)
        code, out = self.pr_rules()
        self.assertEqual(code, 0, out)
        self.assertEqual(self.guard()[0], 0)
        got = facts.parse(FACTS, self.moved[FACTS].decode(), facts.COLS)
        self.assertEqual({tuple(f[c] for c in facts.COLS) for f in got}, {tuple(f[c] for c in facts.COLS) for f in OLDER})
        self.assertEqual(self.moved["facts/legacy/forms.csv"].decode(), table(facts.FORM_COLS, FORMS))
        self.assertNotIn("value_basis.csv", self.moved)

    def test_the_script_writes_the_same_files_and_only_once(self):
        self.git("checkout", "-q", "main")
        run = lambda: subprocess.run([sys.executable, "-B", "scripts/facts_move.py"], cwd=self.root, capture_output=True, text=True)
        for name in ("facts_move.py", "facts.py", "facts.sql"):
            self.write("scripts/" + name, (Path(__file__).parent / name).read_text())
        first = run()
        self.assertEqual(first.returncode, 0, first.stderr)
        self.assertEqual(facts.tree(self.root), self.moved)
        self.assertIn("not as committed", run().stderr)
        self.commit()
        self.assertIn("exists already", run().stderr)

    def test_a_fact_that_the_move_does_not_make(self):
        abs_ = lambda **kw: self.facts(lambda f: [f | kw if f["value"] == "abs" else f])
        plus = lambda **kw: self.facts(lambda f: [f, fact(**kw)] if f["value"] == "abs" else [f])
        for name, changed in {
                "an unproven fact beside a quoted one": plus(value="abs", basis="unproven", batch="claude-code nowhere", **BARE),
                "a value the record did not hold": plus(value="hdpe", basis="unproven", batch="before-facts", **BARE),
                "a new quoted fact": plus(value="hdpe"),
                "text in a note": abs_(note="seen at a fair"),
                "another saved page": abs_(archive_ref=SAVED, captured_on="2026-12-20"),
                "a date without a page": abs_(captured_on="2026-12-29"),
                "a held value retired": abs_(in_record="no"),
                "a retired quote that proves a new value": self.facts(lambda f: [f | dict(in_record="yes")]),
                "another order": {FACTS: table(facts.COLS, reversed(facts.parse(FACTS, self.moved[FACTS].decode(), facts.COLS))).encode()}}.items():
            self.refused(name, changed, f"data/{FACTS}: " + ("the order" if name == "another order" else "the move does not make: "))

    def test_a_fact_lost_on_the_way(self):
        self.refused("a value", self.facts(lambda f: [] if f["basis"] == "unproven" else [f]), "is missing: SITE-000001,materials,nylon_pa")
        self.assertIn("SITE-000001|materials|nylon_pa", self.guard()[1])
        self.refused("every fact", self.facts(lambda f: []), "no fact of its own has the id EVD-000001", 2)
        self.refused("every fact and form", self.facts(lambda f: []) | {"facts/legacy/forms.csv": table(facts.FORM_COLS, []).encode()}, "is missing: ORG-000001,materials,abs")
        self.assertEqual(self.guard()[0], 1)
        self.refused("the facts file", {FACTS: None}, "no fact of its own has the id", 2)

    def test_a_source_left_in_the_old_tables(self):
        row = facts.as_evidence({f"data/{n}": c.decode() for n, c in self.moved.items() if n.startswith("facts/")})[0]
        name = next(n for n in self.moved if n.startswith("evidence_org"))
        _, held = facts.rows_of(name, self.moved[name])
        kept = {name: facts.table_bytes(facts.EVIDENCE, held + [[e[c] for c in facts.EVIDENCE] for e in row if e["evidence_id"] == "EVD-000005"])}
        forms = self.edit("facts/legacy/forms.csv", "EVD-000005,2,scope,,\n", "")
        for how, now in (("called mentioned", [fact(value="abs") | BARE | dict(basis="mentioned", batch="before-facts", evidence_id="EVD-000005")]), ("left out", [])):
            self.refused(how, kept | forms | self.facts(lambda f: now if f["value"] == "abs" else [f]), "is missing: ORG-000001,materials,abs,quoted")

    def test_the_forms_file(self):
        forms = "facts/legacy/forms.csv"
        self.refused("an invented archiver", self.edit(forms, "EVD-000005,2,scope,,\n", "EVD-000005,2,scope,,CRM\n"), "names who saved a page, and the fact has none", 2)
        self.refused("an unused form", {forms: self.moved[forms] + b"EVD-000002,invalid,invalid,,invented\n"}, "'invalid' is not a form", 2)
        self.refused("a number from the end", self.edit(forms, "EVD-000005,2,", "EVD-000005,-8,"), "'-8' is not a form", 2)
        self.refused("no file", {forms: None}, "a new fact leaves evidence_id blank", 2)
        self.refused("another archiver", self.edit(forms, "claude-code saver", "CRM"), "EVD-000006,2,scope,,CRM")
        self.refused("another claim type", self.edit(forms, "EVD-000005,2,scope", "EVD-000005,2,address"), "EVD-000005,2,address")

    def test_anything_else_in_data(self):
        self.refused("ordinary evidence", self.edit(SITES, "A plant", "A big plant"), "A big plant")
        self.refused("a record", self.edit("organizations_OH.csv", "Acme Polymer", "Acme Polymers"), "Acme Polymers")
        self.refused("a row for a saved page", {"archive_links.csv": self.moved["archive_links.csv"] + f"EVD-000002,{PAGE},2026-12-20,x\n".encode()}, "EVD-000002")
        self.refused("the made table kept", {"value_basis.csv": facts.tree(self.root, "main")["value_basis.csv"]}, "data/value_basis.csv: the move does not make this file")
        self.refused("a new file", {"facts/empty.csv": table(facts.COLS, []).encode()}, "data/facts/empty.csv: the move does not make this file")
        self.refused("a file that is no table", {"ipeds/raw.json": b"[]\n"}, "data/ipeds/raw.json")
        self.refused("a file the Mac makes", {"ipeds/.DS_Store": b"x"}, "data/ipeds/.DS_Store: the move does not make this file")

    def test_git_holds_other_bytes_than_the_checkout(self):
        self.write(".gitattributes", "data/*.csv working-tree-encoding=ISO-8859-1\n")
        self.git("checkout", "-q", "main")
        self.write("data/" + SITES, (self.root / "data" / SITES).read_text().replace("A plant", "A café"))
        self.git("commit", "-qam", "an accent")
        self.git("checkout", "-q", "-B", "pr")
        self.moved = facts_move.moved(facts.tree(self.root, "main"))
        self.write(".gitattributes", "data/*.csv working-tree-encoding=ISO-8859-1\n")
        self.put({})
        self.commit()
        self.assertEqual(facts.tree(self.root), self.moved)
        self.assertNotEqual(facts.tree(self.root, "pr"), self.moved)
        for mode in ("--new-since", "--verify-proofs", "--provenance-since"):
            code, out = test_facts.GateOnFacts.gate(self, mode=mode)
            self.assertEqual(code, 2, out)
            self.assertIn("data/ in the checkout differs from data/ in git", out)
        self.rules_refuse()

    def test_data_is_a_link(self):
        (self.root / "data").rename(self.root / "tables")
        (self.root / "data").symlink_to("tables", target_is_directory=True)
        self.commit()
        code, out = test_facts.GateOnFacts.gate(self)
        self.assertEqual(code, 2, out)
        self.assertIn("data is a link", out)
        self.rules_refuse()
        for ref in (None, "pr"):
            self.assertRaises(facts.FactError, facts.texts, self.root, ref)
            self.assertRaises(facts.FactError, facts.tree, self.root, ref)


if __name__ == "__main__":
    unittest.main()
