"""The daily release reads each new fact's page once, and shows no fact whose page it could not read or that lacks the quote."""
import contextlib, csv, hashlib, io, json, shutil, sqlite3, sys, unittest, urllib.error
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
import build_site, build_sqlite
import check_evidence_binding as gate
import facts
import release_facts
import test_facts
from test_validate import run_validator
from test_facts import CAPTURE, FOLDER, PAGE, SAVED, Tree, fact


def page(n):
    return dict(source_ref=f"{PAGE}/{n}", archive_ref=f"{SAVED}/{n}")


class Release(Tree):
    def many(self, n, **change):
        """n facts from n pages, each with its own proof."""
        new = [fact(value="abs", **page(i)) | change.get(f"f{i}", {}) for i in range(n)]
        self.batch(*new)
        proofs = self.root / FOLDER / "BINDING_PROOF.csv"
        head, *lines = proofs.read_text().splitlines()
        order = {facts.fact_id(f): i for i, f in enumerate(new)}
        proofs.write_text("\n".join([head, *(line.replace(test_facts.CAPTURED, f"{test_facts.CAPTURED}/{order[line.split(',')[0]]}") for line in lines)]) + "\n")

    def release(self, answers=lambda url: CAPTURE, before=None, minutes=240):
        """Run the release with a simulated clock, archive and previous site."""
        asked, out, made = [], io.StringIO(), self.root / "build/release.json"
        made.unlink(missing_ok=True)
        clock = mock.Mock()
        clock.monotonic.side_effect = lambda: sum(c.args[0] for c in clock.sleep.call_args_list)
        previous = (urllib.error.HTTPError("x", 404, "x", {}, None) if before is None else io.BytesIO(json.dumps(before).encode()))

        def fetch(url):
            asked.append(url)
            answer = answers(url)
            if isinstance(answer, Exception):
                raise answer
            return answer
        with (contextlib.redirect_stdout(out), mock.patch.object(gate, "TREE", self.root),
              mock.patch.object(gate, "fetch_url", fetch), mock.patch.object(release_facts, "time", clock),
              mock.patch.object(urllib.request, "urlopen", side_effect=[previous])):
            code = release_facts.main(["--tree", str(self.root), "--out", str(made), "--minutes", str(minutes)])
        return code, out.getvalue(), json.loads(made.read_text()) if made.exists() else None, asked

    def shown(self):
        return {f["source_ref"] for f in facts.load(facts.texts(self.root)) if f["value"] == "abs"}

    def test_next_day_only_the_late_page_is_read(self):
        self.many(3)
        whole = (self.root / test_facts.BATCH).read_text()
        code, out, state, _ = self.release(lambda url: TimeoutError("silent") if url.endswith("/1") else CAPTURE)
        self.assertEqual((code, len(state["read"]), len(state["waiting"])), (0, 2, 1), out)
        self.assertIn("silent", out)
        self.assertEqual(self.shown(), {f"{PAGE}/0", f"{PAGE}/2"})
        self.write(test_facts.BATCH, whole)
        code, out, state, asked = self.release(before=state)
        self.assertEqual((code, asked, len(state["read"]), state["waiting"], len(self.shown())),
                         (0, [test_facts.CAPTURED + "/1"], 3, {}, 3), out)

    def test_changed_quote_page_or_claim_needs_a_fresh_read(self):
        self.batch(fact())
        before = self.release()[2]
        later = test_facts.CAPTURED.replace("000000id_", "010000id_")
        for change, capture in ((dict(quote="Acme Polymer molds nylon gears for ships."), test_facts.CAPTURED),
                                (dict(archive_ref=later.replace("id_/", "/")), later),
                                (dict(tier="B"), test_facts.CAPTURED)):
            with self.subTest(change):
                self.batch(fact(**change), capture=capture)
                code, out, state, asked = self.release(before=before)
                self.assertEqual((code, asked, len(state["left_out"])), (0, [capture], int("quote" in change)), out)

    def test_a_changed_archive_link_cannot_reuse_the_old_proof(self):
        self.batch(fact())
        before = self.release()[2]
        self.batch(fact(archive_ref=SAVED.replace("000000/", "010000/")))
        code, out, state, asked = self.release(before=before)
        self.assertEqual((code, asked, state["read"], len(state["left_out"])), (0, [], [], 1), out)

    def test_a_fact_without_a_saved_copy_was_read_at_the_merge(self):
        self.batch(fact(value="abs", archive_ref="", captured_on=""), capture=PAGE)
        code, out, state, asked = self.release(lambda url: b"<main>changed since</main>")
        self.assertEqual((code, asked, state["left_out"], len(self.shown())), (0, [], {}, 1), out)

    def test_live_page_cannot_stand_for_the_saved_copy(self):
        self.batch(fact(value="abs"), capture=PAGE)
        code, out, state, asked = self.release()
        self.assertEqual((code, asked, len(state["left_out"]), self.shown()), (0, [], 1, set()), out)

    def test_http_failures_wait_and_wrong_bytes_never_pass(self):
        self.many(5)
        fetch = gate.fetch_url
        with (mock.patch.object(gate.socket, "getaddrinfo", return_value=[(None, None, None, None, ("93.184.216.34", 443))]),
              mock.patch.object(gate.http.client, "HTTPSConnection") as connect):
            response = connect.return_value.getresponse.return_value.__enter__.return_value
            response.getheader.side_effect = lambda key, default: SAVED.replace("2026", "2025") if key == "Location" else default
            response.read.return_value = CAPTURE + b" "

            def answer(url):
                response.status = (302, 404, 429, 503, 200)[int(url.rsplit("/", 1)[1])]
                return fetch(url)
            code, out, state, asked = self.release(answer)
        self.assertEqual((code, len(state["waiting"]), len(state["left_out"]), self.shown()), (0, 4, 1, set()), out)
        for i, status in enumerate((302, 404, 429, 503)):
            self.assertIn(f"HTTP {status}", state["waiting"][facts.fact_id(fact(value="abs", **page(i)))])
        self.assertIn("capture_sha256", next(iter(state["left_out"].values())))
        self.assertEqual(connect.return_value.request.call_count, len(asked))

    def test_no_page_answers(self):
        self.many(3)
        code, _, state, _ = self.release(lambda url: TimeoutError("silent"))
        self.assertEqual((code, len(state["waiting"]), self.shown()), (0, 3, set()))

    def test_stop_counts_answered_pages_only_and_needs_three_over_five_percent(self):
        for n, bad, stops in ((60, 3, False), (59, 3, True), (2, 2, False), (3, 3, True)):
            with self.subTest(n=n, bad=bad):
                self.many(n + 1, **{f"f{i}": dict(quote="Acme Polymer molds nylon gears for ships.") for i in range(bad)})
                whole = (self.root / test_facts.BATCH).read_text()
                code, out, state, _ = self.release(lambda url: TimeoutError() if url.endswith(f"/{n}") else CAPTURE)
                self.assertEqual((code, state is None), (int(stops), stops), out)
                if stops:
                    self.assertIn(f"{bad} of the {n} pages", out)
                    self.assertEqual((self.root / test_facts.BATCH).read_text(), whole)
                else:
                    self.assertEqual((len(state["left_out"]), len(state["waiting"]), len(self.shown())), (bad, 1, n - bad))
                    self.write(test_facts.BATCH, whole)
                    code, out, again, asked = self.release(before=state)
                    self.assertEqual((code, asked), (0, [f"{test_facts.CAPTURED}/{n}"]), out)
                    self.assertEqual(again["left_out"], state["left_out"])

    def test_three_bad_quotes_on_one_page_count_once(self):
        self.batch(*(fact(value=v, quote="Acme Polymer molds nylon gears for ships.", **page(0))
                     for v in ("abs", "nylon_pa", "epoxy")), capture=test_facts.CAPTURED + "/0")
        code, out, state, asked = self.release()
        self.assertEqual((code, len(asked)), (0, 1), out)
        self.assertEqual(len(state["left_out"]), 3)

    def test_no_proof_is_left_out_but_no_page_answered(self):
        self.many(3)
        (self.root / FOLDER / "BINDING_PROOF.csv").unlink()
        code, out, state, asked = self.release()
        self.assertEqual((code, asked, self.shown()), (0, [], set()), out)
        self.assertEqual(list(state["left_out"].values()), ["no proof line"] * 3)

    def test_first_run_but_no_empty_truncated_foreign_or_failed_manifest(self):
        self.many(1)
        code, out, state, asked = self.release()
        self.assertEqual((code, len(asked)), (0, 1), out)
        for data in (b"", json.dumps(state).encode()[:-1], b'{"read":[]}', json.dumps(state | dict(site="elsewhere")).encode(),
                     json.dumps(state | dict(read="corrupt")).encode(), json.dumps(state | dict(read=["bad"])).encode(),
                     json.dumps(state | dict(rejected=state["read"])).encode()):
            with self.subTest(data=data), mock.patch.object(urllib.request, "urlopen", return_value=io.BytesIO(data)), self.assertRaises(ValueError):
                release_facts.read_before(release_facts.SITE)
        with (urllib.error.HTTPError("x", 500, "x", {}, None) as error,
              mock.patch.object(urllib.request, "urlopen", side_effect=error), self.assertRaises(urllib.error.HTTPError)):
            release_facts.read_before(release_facts.SITE)

    def test_time_runs_out_halfway(self):
        self.many(30)
        code, out, state, asked = self.release(minutes=1)
        self.assertEqual((code, len(asked), len(state["read"]), len(state["waiting"])), (0, 15, 15, 15), out)
        self.assertEqual(self.shown(), {f"{PAGE}/{i}" for i in range(15)})

    def test_retry_must_fit_in_the_time_left(self):
        self.many(3)
        code, out, state, asked = self.release(lambda url: TimeoutError() if url.endswith("/2") else CAPTURE, minutes=1)
        self.assertEqual((code, len(asked), len(state["read"]), len(state["waiting"])), (0, 3, 2, 1), out)
        self.assertEqual(self.shown(), {f"{PAGE}/0", f"{PAGE}/1"})

    def test_zero_minutes_drops_a_removed_fact_and_keeps_a_waiting_one_out(self):
        self.many(3)
        before = self.release(lambda url: TimeoutError() if url.endswith("/2") else CAPTURE)[2]
        self.write(test_facts.BATCH, test_facts.table(facts.COLS, [fact(value="abs", **page(i)) for i in (1, 2)]))
        self.commit()
        code, out, state, asked = self.release(before=before, minutes=0)
        self.assertEqual((code, asked, state["waiting"], self.shown()), (0, [], {next(iter(before["waiting"])): "could not inspect capture: no time left today"}, {PAGE + "/1"}), out)
        self.assertEqual([k.split()[0] for k in state["read"]], [facts.fact_id(fact(value="abs", **page(1)))])
        self.assertEqual(state["commit"], self.git("rev-parse", "HEAD"))


class Published(unittest.TestCase):
    """Run the actual builders on two disposable copies of the Atlas. Only the archive answer changes."""

    @classmethod
    def setUpClass(cls):
        tree = Release()
        tree.setUp()
        cls.addClassCleanup(tree.doCleanups)
        root = tree.root
        cls.org, cls.value = "ORG-000015", "peek_high_performance"
        source = "https://daextrusion.com/release-test"
        late = fact(record_id=cls.org, value=cls.value, source_ref=source, archive_ref=SAVED.replace(PAGE, source),
                    quote="We mold PEEK high performance parts.")
        body = f"<main>{late['quote']}</main>".encode()
        cls.eid = facts.fact_id(late)
        tree.batch(late, capture=test_facts.CAPTURED.replace(PAGE, source), capture_sha256=hashlib.sha256(body).hexdigest())
        (root / "data").rename(root / "sample")
        shutil.copytree(facts.ROOT / "data", root / "data")
        shutil.copyfile(facts.ROOT / "docs/schema/vocab.json", root / "docs/schema/vocab.json")
        for name in ("BINDING_PROOF.csv", "VALUE_VERDICTS.csv"):
            for path in (facts.ROOT / "tasks").glob("*/" + name):
                link = root / "tasks" / path.parent.name
                if not link.exists():
                    link.symlink_to(path.parent, target_is_directory=True)
        facts.strip(root)  # CI starts with filled tables.
        cls.days = []
        before = None
        for day, answer in enumerate((TimeoutError("silent"), body)):
            shutil.copyfile(root / "sample/facts" / Path(test_facts.BATCH).name, root / test_facts.BATCH)
            code, out, state, _ = tree.release(lambda url: answer, before)
            if code:
                raise AssertionError(out)
            dest = root / "build" / str(day)
            with contextlib.redirect_stdout(io.StringIO()), mock.patch.object(build_sqlite, "ROOT", root):
                facts.fill(root)
                build_sqlite.build(dest / "atlas.db")
                build_site.build_site(dest / "atlas.db", dest / "pages")
            if not day:
                cls.validation = run_validator(root / "data")
                facts.strip(root)
            cls.days.append((dest, state))
            before = state

    def test_late_fact_absent_from_site_search_downloads_and_sqlite_until_read(self):
        for shown, (dest, state) in enumerate(self.days):
            pages = dest / "pages"
            self.assertEqual(self.eid in state["waiting"], not shown)
            self.assertEqual(self.eid in {k.split()[0] for k in state["read"]}, bool(shown))
            with contextlib.closing(sqlite3.connect(dest / "atlas.db")) as con:
                for table in ("evidence", "archive_links"):
                    self.assertEqual(con.execute(f"SELECT count(*) FROM {table} WHERE evidence_id=?", (self.eid,)).fetchone()[0], shown)
                cell = con.execute("SELECT materials FROM organizations WHERE org_id=?", (self.org,)).fetchone()[0]
                self.assertEqual(self.value in (cell or "").split(";"), bool(shown))
            for name in ("directory.csv", "prospects.csv"):
                with (pages / name).open(encoding="utf-8-sig", newline="") as f:
                    row = next(r for r in csv.DictReader(f) if r["org_id"] == self.org)
                self.assertEqual("peek high performance" in row["materials"], bool(shown))
            national = json.loads((pages / "orgs.json").read_text())["rows"]
            self.assertNotIn(self.value, next(r for r in national if r[0] == self.org))  # names and addresses only
            rows = json.loads((pages / "directory.json").read_text())["rows"]
            self.assertEqual(self.value in next(r for r in rows if r["id"] == self.org)["tok"]["mat"], bool(shown))

    def test_the_validator_runs_before_facts_wait(self):
        steps = (facts.ROOT / ".github/workflows/pages.yml").read_text()
        self.assertLess(steps.index("scripts/validate.py"), steps.index("scripts/release_facts.py"))

    def test_a_tree_without_the_waiting_facts_lacks_evidence_and_nothing_else(self):
        errors = [line for line in self.validation[1].splitlines() if line.startswith("ERROR")]
        self.assertEqual([e for e in errors if "(V-65;" not in e and "(V-68;" not in e], [])
        self.assertIn("evidence rows", self.validation[1])  # the validator ran to its end

    def test_only_source_controls_company_page_and_count(self):
        counts = []
        for shown, (dest, _) in enumerate(self.days):
            pages = dest / "pages"
            self.assertEqual("PEEK (high performance)" in (pages / "orgs" / f"{self.org}.html").read_text(), bool(shown))
            rows = json.loads((pages / "directory.json").read_text())["rows"]
            count = len({r["id"] for r in rows if self.value in r["tok"]["mat"]})
            self.assertIn(f'name="mat" value="{self.value}"> <span class="t">PEEK (high performance)</span> <span class="n">{count}</span>',
                          (pages / "directory.html").read_text())
            counts.append(count)
        self.assertEqual(counts[1], counts[0] + 1)


class LaterAtTheMerge(test_facts.GateOnFacts):
    """The same planted faults with --facts-later: only what the page alone can show is left to the release."""
    def gate(self, capture=CAPTURE, mode="--new-since"):
        real = gate.main
        with mock.patch.object(gate, "main", lambda argv: real([*argv, "--facts-later"])):
            return super().gate(capture, mode)

    def test_a_quote_the_page_does_not_print(self):
        self.batch(fact(quote="Acme Polymer molds nylon gears for ships."))
        code, out = self.gate()
        self.assertEqual(code, 0, out)
        self.assertIn("page_read_at_release", out)

    def test_a_page_without_a_saved_copy_is_read_at_the_merge(self):
        self.batch(fact(archive_ref="", captured_on=""), capture=PAGE)
        self.assertEqual(self.gate()[0], 0)
        code, out = self.gate(b"<main>changed since</main>")
        self.assertEqual(code, 1, out)

    def test_a_proof_on_a_live_page_cannot_wait(self):
        self.batch(fact(), capture=PAGE)
        code, out = self.gate(b"<main>NO QUOTE HERE</main>")
        self.assertEqual(code, 1, out)
        self.assertIn("the proof must name the saved copy", out)


if __name__ == "__main__":
    unittest.main()
