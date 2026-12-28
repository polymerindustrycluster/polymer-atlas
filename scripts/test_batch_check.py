#!/usr/bin/env python3
"""batch_check must stop on each fault that reviewers found in the batches of December 2026, and on what it could not read whole."""
import hashlib, subprocess, sys, tempfile, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import batch_check as C

ORGS = b"org_id,legal_name,notes\nORG-000001,One,a\nORG-000002,Two,b\nORG-000003,Three,c\n"
LINKS = b"evidence_id,note\nEVD-000001,a\nEVD-000002,b\n"


class Case(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = Path(tmp.name)

    def stops(self, why, act, *args, **kw):
        with self.assertRaises(SystemExit) as e:
            act(*args, **kw)
        self.assertIn(why, str(e.exception))

    def data(self, name, orgs=ORGS, links=LINKS):
        d = self.dir / name
        d.mkdir()
        (d / "organizations_OH.csv").write_bytes(orgs)
        (d / "organizations_PA.csv").write_bytes(b"org_id,legal_name,notes\nORG-000009,Nine,z\n")
        (d / "archive_links.csv").write_bytes(links)
        return d


class Inputs(Case):
    def setUp(self):
        super().setUp()
        self.names = ["raw/a+b.csv", "raw/c.csv"]
        (self.dir / "raw").mkdir()
        for n in self.names:
            (self.dir / n).write_bytes(n.encode())
        self.text = "".join(f"{hashlib.sha256(n.encode()).hexdigest()}  {n}\n" for n in self.names)

    def test_gives_the_bytes_it_checked(self):
        self.assertEqual(C.inputs(self.text, self.names, self.dir), {n: n.encode() for n in self.names})

    def test_a_list_that_two_readers_could_read_in_two_ways(self):
        one, two = self.text.splitlines(keepends=True)
        for bad in (self.text + one, one, two + one, "", self.text + "\n", self.text.rstrip("\n"), self.text.replace("  ", " x  ", 1), self.text.replace("\n", " raw/other.csv\n", 1),
                    self.text.replace("  ", "   ", 1), self.text.replace("  ", "\t", 1), self.text.replace("\n", "\r\n"), self.text.replace("a+b", "aab"), self.text.upper()):
            self.stops("does not name each file once", C.inputs, bad, self.names, self.dir)
        self.stops("does not name each file once", C.inputs, "", [], self.dir)

    def test_a_file_that_changed(self):
        (self.dir / "raw/c.csv").write_bytes(b"other")
        self.stops("raw/c.csv: not the file that was read", C.inputs, self.text, self.names, self.dir)

    def test_the_planted_set_is_refused(self):
        p = C.Planted()
        p.inputs(self.text, self.names, self.dir)
        self.assertEqual(p.done(), 9)


class Tables(Case):
    def test_a_side_file_that_hides_a_cell(self):
        good = "item,verdict\nQ1,OWNED\n"
        self.assertEqual(C.rows("x.csv", good), [{"item": "Q1", "verdict": "OWNED"}])
        for bad in ("item,verdict,verdict\nQ1,SOLD,OWNED\n", good + "Q2,OWNED,SOLD\n", good + "Q2\n", good + "\n", 'item,verdict\nQ1,"OWNED\n', ""):
            self.stops("x.csv", C.rows, "x.csv", bad)

    def test_changed_names_the_cells(self):
        a, b = self.data("a"), self.data("b", ORGS.replace(b"Two,b", b"Two Inc.,b"))
        self.assertEqual({i: cols for i, (_, _, cols) in C.changed(a, b, "organizations").items()}, {"ORG-000002": {"legal_name"}})

    def test_a_record_added_lost_moved_or_reordered(self):
        a = self.data("a")
        lines = ORGS.splitlines(keepends=True)
        for n, bad in enumerate((ORGS + b"ORG-000004,Four,d\n", b"".join(lines[:3]), b"".join((lines[0], lines[2], lines[1], lines[3])))):
            self.stops("added, lost or moved", C.changed, a, self.data(f"b{n}", bad), "organizations")
        c = self.data("c", b"".join(lines[:3]))
        with open(c / "organizations_PA.csv", "ab") as fh:
            fh.write(lines[3])
        self.stops("added, lost or moved", C.changed, a, c, "organizations")

    def test_an_id_that_stands_twice(self):
        self.stops("stands twice", C.records, self.data("a", ORGS + b"ORG-000001,One,a\n"), "organizations")

    def test_added(self):
        a = self.data("a")
        self.assertEqual(C.added(a, self.data("b", links=LINKS + b"EVD-000003,c\n"), "archive_links.csv"), [{"evidence_id": "EVD-000003", "note": "c"}])
        self.assertEqual(len(C.added(a, self.data("same", links=LINKS + b"EVD-000002,b\n"), "archive_links.csv")), 1)  # a held row written again is a new row
        for n, bad in enumerate((LINKS.replace(b",b", b",x"), b"evidence_id,note\nEVD-000002,b\nEVD-000001,a\n", LINKS[:-13])):
            self.stops("a row that was there changed or went", C.added, a, self.data(f"c{n}", links=bad), "archive_links.csv")

    def test_untouched(self):
        a, b = self.data("a"), self.data("b", links=LINKS + b"EVD-000003,c\n")
        C.untouched(a, b, {"archive_links.csv"})
        self.stops("does not touch", C.untouched, a, b, {"organizations_OH.csv"})
        (b / "new.csv").write_bytes(b"x\n")
        self.stops("does not touch", C.untouched, a, b, {"archive_links.csv"})


class Rebuild(Case):
    def test_same_bytes_and_a_quiet_second_run(self):
        head, built = self.data("head", ORGS.replace(b"One", b"Uno")), self.data("built")
        path = built / "organizations_OH.csv"
        C.rebuilt(head, built, lambda: path.write_bytes(path.read_bytes().replace(b"One", b"Uno")))

    def test_another_result_or_a_second_change(self):
        head, built = self.data("head", ORGS + b"ORG-000004,Four,\n"), self.data("built")
        self.stops("differs from the rebuild: ['organizations_OH.csv']", C.rebuilt, head, built, lambda: None)
        path = built / "organizations_OH.csv"
        self.stops("a second run changes something", C.rebuilt, head, built, lambda: path.write_bytes(path.read_bytes() + b"ORG-000004,Four,\n"))


    def test_a_builder_that_stops(self):
        head, built = self.data("head"), self.data("built")
        for quiet in (0, None):
            self.stops("without a reason", C.rebuilt, head, built, lambda: sys.exit(quiet))
        self.stops("no such record", C.rebuilt, head, built, lambda: sys.exit("no such record"))
        turns = iter((None, "it has an owner already"))
        C.rebuilt(head, built, lambda: (lambda why: why and sys.exit(why))(next(turns)))  # a builder may refuse its second run
        turns = iter((False, True))
        self.stops("without a reason", C.rebuilt, head, built, lambda: next(turns) and sys.exit(0))


class PlantedErrors(Case):
    def test_only_the_stated_reason_counts(self):
        p = C.Planted()
        self.stops("no error was planted", p.done)
        p.refuse("too short", lambda: C.require(False, "too short"))
        self.assertEqual(p.done(), 1)
        self.stops("planted error passed", p.refuse, "too short", lambda: None)
        self.stops("refused for another reason", p.refuse, "too short", lambda: C.require(False, "too long"))

    def test_damaged_puts_the_table_back(self):
        d = self.data("a")
        seen = []
        judge = lambda: seen.append(C.records(d, "organizations")["ORG-000002"][1]["notes"]) or C.require(False, "judged")
        self.stops("judged", C.damaged, d, "organizations_OH.csv", C.put("org_id", "ORG-000002", notes="x"), judge)
        self.assertEqual((seen, (d / "organizations_OH.csv").read_bytes()), (["x"], ORGS))

    def test_a_planted_error_that_changes_nothing(self):
        with self.assertRaises(AssertionError):
            C.damaged(self.data("a"), "organizations_OH.csv", C.drop("org_id", "ORG-000099"), lambda: C.require(False, "judged"))


class Commits(Case):
    def setUp(self):
        super().setUp()
        self.git("init", "-q")
        for path, raw in {"data/organizations_OH.csv": ORGS, "data/sub/x.csv": b"a\n1\n", ".gitattributes": b"data/sub/x.csv export-ignore\n", "scripts/s.py": b"1\n", "tasks/early/check.py": b"1\n"}.items():
            self.put(path, raw)
        self.base = self.commit()

    def git(self, *args):
        return subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@example.com", "-c", "commit.gpgsign=false", *args], cwd=self.dir, check=True, capture_output=True, text=True).stdout.strip()

    def put(self, path, raw):
        (self.dir / path).parent.mkdir(parents=True, exist_ok=True)
        (self.dir / path).write_bytes(raw)

    def commit(self):
        self.git("add", "-A")
        self.git("commit", "-qm", "x")
        return self.git("rev-parse", "HEAD")

    def open(self, **kw):
        with C.commits(self.base, root=self.dir, **kw) as (base, head, built, scratch):
            return C.files(base), C.files(head), C.files(built), C.files(scratch)

    def test_reads_every_file_of_both_commits(self):
        self.put("data/organizations_OH.csv", ORGS + b"ORG-000004,Four,\n")
        self.put("tasks/new/check.py", b"1\n")
        self.commit()
        base, head, built, scratch = self.open(frozen=("tasks/early/",))
        self.assertEqual((base, built, scratch), ({"organizations_OH.csv": ORGS, "sub/x.csv": b"a\n1\n"},) * 2 + ({},))  # the file that git archive would leave out is there
        self.assertEqual(head, base | {"organizations_OH.csv": ORGS + b"ORG-000004,Four,\n"})

    def test_a_dirty_tree(self):
        self.put("data/organizations_ZZ.csv", ORGS)
        self.stops("not clean", self.open)

    def test_scripts_or_an_earlier_batch_changed(self):
        self.put("scripts/s.py", b"2\n")
        self.commit()
        self.stops("differs from the base: ['scripts/s.py']", self.open)
        self.open(changes=["scripts/s.py"])
        self.put("tasks/early/check.py", b"2\n")
        self.commit()
        self.stops("differs from the base", self.open, changes=["scripts/s.py"], frozen=("tasks/early/",))

    def test_a_frozen_file_that_moved_away(self):
        (self.dir / "tasks/new").mkdir()
        self.git("mv", "tasks/early/check.py", "tasks/new/check.py")
        self.commit()
        self.stops("differs from the base: ['tasks/early/check.py']", self.open, frozen=("tasks/early/",))

    def test_a_stated_change_that_is_not_there(self):
        self.stops("differs from the base", self.open, changes=["scripts/s.py"])


if __name__ == "__main__":
    unittest.main()
