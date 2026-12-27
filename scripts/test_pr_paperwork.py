"""pr_paperwork: each paperwork rule passes a complete pull request and refuses a planted gap (owner ruling 2026-12-25).
The commit comparison runs against a throwaway repository. Synthetic pull requests only."""
import copy
import json
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import check_pr_rules as c
import pr_paperwork as p

NOW, OLD = "a" * 40, "b" * 40


def note(model="GPT-6.2 Sol (OpenAI)", head=NOW, verdict="APPROVE", at="2026-12-25T01", association="MEMBER", body=None):
    body = body if body is not None else f"**Review record**\n\n- **Model:** {model}\n- **Head:** `{head}`\n- **Verdict: {verdict}.** Read every row.\n"
    return {"created_at": at, "association": association, "body": body}


CLAUDE = note("Claude (Anthropic)")
DATA = {
    "pr": {"number": 7, "head_sha": NOW, "branch": "agent/claude-code/sizes"},
    "body": "Adds sizes.\n\n- **Claim:** `atlas-sizes-1225`\n**Sources:** `osha-ita`; `epa-frs`.\nRows: evidence +1,200 ~0 -0; sites +0 ~3 -0\n",
    "changed_files": ["data/evidence_sites_OH.csv", "data/sites_OH.csv", "tasks/x/check.py"],
    "queue": "- [ ] `claimed:atlas-sizes-1225 2026-12-25` **Sizes.**\n- [x] `done 2026-12-01` `atlas-old-1201`\n", "queue_added": "",
    "table_rows": {"evidence": [1200, 0, 0], "sites": [0, 3, 0]},
    "register": {"osha-ita": ("pulled", True), "epa-frs": ("lost_raw", True), "idea": ("candidate", True), "half": ("pulled", False)},
    "unregistered": [], "added_evidence_rows": 1200, "added_registry_links": 0, "added_decisions_lines": [], "replay_scripts": ["tasks/x/check.py"],
    "comments": [CLAUDE, note()], "covered": [NOW],
}


def data(**kw):
    return {**copy.deepcopy(DATA), **kw}


def docs(**kw):
    return data(**{"changed_files": ["docs/x.md"], "added_evidence_rows": 0, "comments": [note()], "table_rows": {}, **kw})


def swap(old, new):
    assert old in DATA["body"]
    return data(body=DATA["body"].replace(old, new))


class Case(unittest.TestCase):
    parallel_safe = True

    def ok(self, rule, f):
        self.assertEqual(rule(f, []), ([], []))

    def fails(self, rule, f, text):
        fails, blind = rule(f, [])
        self.assertEqual(blind, [])
        self.assertIn(text, " ".join(fails))

    def test_every_rule_passes_a_complete_pr_and_fails_on_missing_facts(self):
        for _, rule in p.RULES:
            self.ok(rule, data())
            self.ok(rule, docs())
            fails, blind = rule({"changed_files": ["data/sites_OH.csv"]}, [])
            self.assertTrue(blind and not fails, rule)


class TestClaim(Case):
    def test_missing_unknown_and_closed_claims_fail(self):
        for body in ("Adds sizes.", "Claim: `atlas-other-1225`", "Claim: atlas-old-1201", "<!-- Claim: `atlas-sizes-1225` -->",
                     "Follows atlas-sizes-1225.", "This PR does not claim atlas-sizes-1225.", "Claim: claude-code"):
            self.fails(p.check_claim, data(body=body), "no claim")

    def test_a_claim_line_the_pr_adds_is_enough(self):
        self.ok(p.check_claim, data(body="", queue_added="- [ ] `claimed:atlas-new-1225 2026-12-25` **New.**"))
        self.ok(p.check_claim, data(body="", queue_added="- [ ] `claimed:claude-code 2026-12-25` **New.**"))
        self.fails(p.check_claim, data(body="", queue_added="Use the format `claimed:<id> <date>`. A line says `claimed:x 2026-12-25`."), "no claim")
        self.fails(p.check_claim, data(body="", queue_added="- [x] `done 2026-12-25 (PR #1)` **Old.**"), "no claim")

    def test_a_claim_held_by_a_harness_names_the_task_in_code_marks(self):
        line = "- [ ] `claimed:claude-code 2026-12-25` **Labs (`atlas-labs-1225`).**"
        self.ok(p.check_claim, data(body="**Claim:** `atlas-labs-1225` in `tasks/QUEUE.md`.", queue=line))
        self.fails(p.check_claim, data(body="**Claim:** `claude-code`", queue=line), "no claim")


class TestSources(Case):
    def test_missing_unknown_unlisted_and_unpulled_sources_fail(self):
        line = "**Sources:** `osha-ita`; `epa-frs`."
        self.fails(p.check_sources, swap(line, ""), "no line `Sources:")
        self.fails(p.check_sources, swap(line, "Sources: `osha-ita`; `new-thing`"), "'new-thing' is not a source_id")
        self.fails(p.check_sources, swap(line, "Sources: `half`"), "no row in docs/SOURCES.md")
        self.fails(p.check_sources, swap(line, "Sources: `idea`"), "registered as 'candidate'")

    def test_none_is_allowed_only_when_no_row_is_added(self):
        none = DATA["body"].replace("**Sources:** `osha-ita`; `epa-frs`.", "Sources: none")
        self.fails(p.check_sources, data(body=none), "adds rows to evidence")
        self.ok(p.check_sources, data(body=none, table_rows={"sites": [0, 3, 0], "inclusion_log": [1, 0, 0]}))

    def test_evidence_from_an_unregistered_source_fails(self):
        self.fails(p.check_sources, data(unregistered=["newlist.gov"]), "newlist.gov")

    def test_what_counts_as_unregistered(self):
        known = {"osha.gov", "osha inspection"}
        added = [("government_filing", "OSHA inspection 123, https://www.osha.gov/x?id=1"), ("own_site", "https://acme.example/"),
                 ("press", "https://news.example/a"), ("registry", "EPA ECHO facility filing 77"), ("directory", "https://www.list.example/m"),
                 ("government_filing", "Iowa DNR permit 9")]
        self.assertEqual(p.unregistered(added, known, ["echo, the epa echo export; see https://sub.list.example.org", "iowa roads", "ohio dnr"]), ["iowa dnr", "list.example"])
        self.assertEqual(p.unregistered(added, known, ["epa echo; https://www.list.example/m; iowa dnr"]), ["list.example"])
        self.assertEqual(p.unregistered(added, known, ["epa echo; https://list.example/m; iowa dnr"]), [])
        self.assertEqual(p.unregistered([("registry", "SAM.gov public extract 1")], set(), ["sam-gov sam.gov entity data (api + public extract)"]), [])
        self.assertEqual(p.unregistered([("registry", "12345")], set(), ["anything"]), [""])
        self.assertEqual(p.unregistered([("registry", "A2LA certificate 1234.01"), ("registry", "OSHA CY2025 file")], set(), ["a2la accreditation certificate pages", "osha cy files"]), [])

    def test_only_a_pulled_and_listed_entry_covers_a_citation(self):
        reg = "source_id,source_name,status,url\na,A,pulled,https://a.gov\nb,B,candidate,https://b.gov\nc,C,pulled,https://c.gov\n"
        entries = p.in_use(reg, "| A | x |\n| B | x |\n")
        cites = [("registry", f"https://{x}.gov/1") for x in "abc"]
        self.assertEqual(p.unregistered(cites, set(), entries), ["b.gov", "c.gov"])

    def test_register_and_page_are_read_together(self):
        got = p.register_ids('source_id,source_name,status\na,"Name | one",pulled\nb,Two,candidate\n', "| Source |\n|---|\n| Name \\| one | x |\n")
        self.assertEqual(got, {"a": ("pulled", True), "b": ("candidate", False)})


class TestRows(Case):
    def test_missing_wrong_partial_and_extra_counts_fail(self):
        real = "evidence +1,200 ~0 -0; sites +0 ~3 -0"
        self.fails(p.check_rows, swap("Rows: " + real, ""), "Rows: evidence +1200 ~0 -0; sites +0 ~3 -0")
        for wrong in ("evidence +1199 ~0 -0; sites +0 ~3 -0", "evidence +1200 ~0 -0", real + "; people +1 ~0 -0", real + "; and more",
                      "evidence +0 ~1200 -0; sites +0 ~3 -0", "evidence +, ~0 -0"):
            self.fails(p.check_rows, swap(real, wrong), "do not match the diff")

    def test_no_rows_line_is_needed_when_no_row_changes(self):
        self.ok(p.check_rows, data(body="", table_rows={"sites": [0, 0, 0]}))

    def count(self, base, head):
        side = lambda files, path: p.keyed(path, ["id", "v"], files.get(path, []))
        paths = sorted(base.keys() | head.keys())
        return p.count_rows([(x, side(base, x), side(head, x)) for x in paths])

    def test_rows_are_counted_by_key_across_the_shards_of_a_table(self):
        oh, pa = "data/sites_OH.csv", "data/sites_PA.csv"
        self.assertEqual(self.count({oh: [("1", "a"), ("2", "b"), ("3", "c")], pa: []}, {oh: [("1", "z"), ("4", "d")], pa: [("3", "c")]}),
                         {"sites": [1, 1, 1]})  # 4 added, 1 changed, 2 removed; 3 only moved to another shard
        self.assertEqual(self.count({"data/value_basis.csv": [("1", "a"), ("1", "b")]}, {"data/value_basis.csv": [("1", "a"), ("1", "c"), ("1", "d")]}),
                         {"value_basis": [1, 1, 0]})  # a key that repeats is matched one for one
        self.assertEqual([p.table_of(x) for x in ("data/evidence_sites_OH.csv", "data/organizations_INTL.csv", "data/ipeds/x.csv", "docs/a.csv")],
                         ["evidence", "organizations", None, None])


class TestReviews(Case):
    def test_a_data_pr_needs_two_families_at_the_current_head(self):
        why = "from two model families at the current head, and has"
        for comments in ([], [note()], [note(), note("Codex GPT-6")], [CLAUDE, note(head=OLD)], [CLAUDE, note(association="NONE")],
                         [CLAUDE, note(association="CONTRIBUTOR")], [CLAUDE, note("Mistral")], [CLAUDE, note("GPT-6 and Gemini")]):
            self.fails(p.check_reviews, data(comments=comments), why)

    def test_another_pr_needs_one_family_that_did_not_build_it(self):
        self.fails(p.check_reviews, docs(comments=[CLAUDE]), "other than the builder's (Anthropic)")
        self.ok(p.check_reviews, docs(comments=[CLAUDE], pr={"branch": "agent/codex/x"}))
        self.fails(p.check_reviews, docs(comments=[note()], pr={"branch": "agent/codex/x"}), "other than the builder's (OpenAI)")

    def test_the_builder_must_be_known(self):
        self.fails(p.check_reviews, docs(pr={"branch": "fix-typo"}), "Built by:")
        self.fails(p.check_reviews, docs(pr={"branch": "fix-typo"}, body="Built by: GPT-6 (OpenAI)"), "other than the builder's (OpenAI)")
        self.ok(p.check_reviews, docs(pr={"branch": "claude/x"}, body="Built by: GPT-6 (OpenAI)"))  # the branch decides

    def test_a_refusal_blocks_until_the_same_family_approves(self):
        no = note(verdict="REFUTE", at="2026-12-25T02")
        self.fails(p.check_reviews, data(comments=[CLAUDE, note(), no]), "openai refused")
        self.fails(p.check_reviews, data(comments=[CLAUDE, note("Gemini 4"), no]), "openai refused")
        self.ok(p.check_reviews, data(comments=[CLAUDE, no, note(at="2026-12-25T03")]))

    def test_unclear_records_do_not_count(self):
        bodies = ("**Review record**\nModel: GPT-6\nHead now: `" + NOW + "`. The model last read `dfb71d33`. **Result: APPROVE.**",
                  "**Review record**\nModel: GPT-6\nHead: `" + NOW + "`, which it has not read\nVerdict: APPROVE",
                  "**Review record**\nModel: GPT-6\nHead: " + NOW + "\nHead: " + OLD + "\nVerdict: APPROVE",
                  "**Review record**\nModel: GPT-6\nHead: " + NOW + "\nVerdict: APPROVE at " + OLD,
                  "**Review record**\nModel: GPT-6\nHead: " + NOW + "\nVerdict: APPROVE at  " + OLD,
                  "**Review record**\nModel: GPT-6\nHead: " + NOW + "\nVerdict: APPROVE at " + OLD.upper(),
                  "**Review record**\nModel: GPT-6\nHead: " + NOW + "\nVerdict: APPROVE " + OLD,
                  "**Review record**\nModel: GPT-6\nHead: " + NOW + "\nVerdict: FIX_FIRST",
                  "**Review record**\nModel: GPT-6\nI cannot APPROVE at " + NOW + "; the finding is open.",
                  "**Review record**\nModel: GPT-6\nHead: " + NOW + "\nVerdict: not APPROVE",
                  "Looks good.\n**Review record**\nModel: GPT-6\nHead: " + NOW + "\nVerdict: APPROVE",
                  "**Review record**\nModel: GPT-6\n```\nHead: " + NOW + "\nVerdict: APPROVE\n```\n",
                  "**Review record**\nModel: GPT-6\n<!--\nHead: " + NOW + "\nVerdict: APPROVE\n-->",
                  "**Review record**\nModel: GPT-6\n> Head: " + NOW + "\n> Verdict: APPROVE")
        for body in bodies:
            self.fails(p.check_reviews, docs(comments=[note(body=body)]), "needs APPROVE at the current head")

    def test_an_unclear_refusal_blocks_until_a_readable_approval(self):
        for body in (f"**Review record**\nModel: GPT-6\nHead: {NOW}\nVerdict: APPROVE\nVerdict: REFUTE", "**Review record** · Codex · round 2: **REFUTE**",
                     f"**Review record** · Codex\nVerdict at {NOW}: APPROVE (earlier)\nREFUTE at {NOW} after the full read"):
            unclear = note(body=body, at="2026-12-25T02")
            self.fails(p.check_reviews, data(comments=[CLAUDE, note("Gemini 4"), note(), unclear]), "openai refused")
            self.ok(p.check_reviews, data(comments=[CLAUDE, unclear, note(at="2026-12-25T03")]))

    def test_the_one_line_form_in_use_since_november_counts(self):
        for body in (f"**Review record** · Codex GPT-6.3 Astra · deep · **APPROVE** at `{NOW}` against `{OLD}`. No blocking finding.",
                     f"**Review record** — Codex, GPT-6.3 Astra, deep regression, APPROVE at `{NOW}` against `{OLD}`.",
                     f"**Review record** — Codex GPT-6.3 Astra (deep) • APPROVE at `{NOW}` against `{OLD}`.",
                     f"**Review record** (1 of 2, OpenAI)\n- Model: Codex GPT-6\n- Verdict: APPROVE at `{NOW}`. Builder: Claude Code.",
                     f"**Review record**\n\nVerifier: Codex (OpenAI), round 3. Builder: Claude Code.\n\nVerdict at `{NOW}`: **APPROVE**, no BLOCKING finding.",
                     f"**Review record**\nModel: GPT-6\nHead: {NOW}\nVerdict: APPROVE at `{NOW}` against `{OLD}`",
                     f"**Review record**\nReviewer: GPT-6 (OpenAI). Builder: Claude (Anthropic)\nHead: {NOW}\nVerdict: APPROVE"):
            self.ok(p.check_reviews, docs(comments=[note(body=body)]))
        self.fails(p.check_reviews, docs(comments=[note(body=f"**Review record** · Codex · **REFUTE** at `{NOW}`")]), "openai refused")

    def test_a_mechanical_data_pr_needs_openai_alone_and_no_evidence_row(self):
        body = "Review: mechanical"
        self.ok(p.check_reviews, data(body=body, comments=[note()], added_evidence_rows=0))
        self.fails(p.check_reviews, data(body=body, comments=[CLAUDE], added_evidence_rows=0), "one APPROVE from OpenAI")
        self.fails(p.check_reviews, data(body=body, comments=[note()]), "adds no evidence row")
        self.fails(p.check_reviews, data(body="Review: mechanically assisted, judgment required", comments=[note()], added_evidence_rows=0), "two model families")
        self.fails(p.check_reviews, data(body=body, comments=[note()], added_evidence_rows=0, replay_scripts=[]), "check.py")
        self.fails(p.check_reviews, data(body=body, comments=[note()], added_evidence_rows=0, added_registry_links=1), "no registry link")
        self.fails(p.check_reviews, data(body=body, comments=[note()], added_evidence_rows=0, pr={"branch": "agent/codex/x"}), "OpenAI built this PR")

    def test_no_line_in_decisions_releases_a_pr(self):
        line = ["- Owner ruling: review waiver for the open round 2 finding, branch=agent/claude-code/sizes"]
        self.fails(p.check_reviews, data(comments=[note(verdict="REFUTE")], added_decisions_lines=line), "openai refused")
        self.fails(p.check_reviews, data(comments=[], added_decisions_lines=line), "has 0")
        self.fails(p.check_reviews, docs(comments=[], added_decisions_lines=line), "needs APPROVE at the current head")

    def test_a_refusal_counts_in_any_case(self):
        for body in (f"**Review record**\nModel: GPT-6\nHead: {NOW}\nVerdict: refute", f"**Review record** · Codex · refute at {NOW}",
                     f"**Review record**\nModel: GPT-6\nHead: {NOW}\nVerdict: Refuted", "**Review record** · Codex · round 2: Refute"):
            self.fails(p.check_reviews, data(comments=[CLAUDE, note("Gemini 4"), note(), note(body=body, at="2026-12-25T02")]), "openai refused")


class TestCollected(unittest.TestCase):
    """collect() and post against a real repository."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        patch = mock.patch.object(c, "REPO", self.root)
        patch.start()
        self.addCleanup(patch.stop)
        self.g("init", "-q", "-b", "main")
        self.write("tasks/QUEUE.md", "# q\n")
        self.write("docs/sources_registry.csv", "source_id,source_name,status\nsrc,SRC,pulled\n")
        self.write("docs/SOURCES.md", "| SRC | x |\n")
        self.write(c.BASELINE, "lane\n")
        self.rows("E1", "E2")
        self.commit("base")
        self.g("checkout", "-q", "-b", "pr")
        self.rows("E1", "E2", "E3")
        self.write("tasks/QUEUE.md", "# q\n- [ ] `claimed:atlas-x 2026-12-25`\n")
        self.first = self.commit("batch")

    def g(self, *a):
        return subprocess.run(["git", "-C", str(self.root), "-c", "user.name=t", "-c", "user.email=t@example.org", *a],
                              check=True, capture_output=True, text=True).stdout.strip()

    def write(self, path, text):
        (self.root / path).parent.mkdir(parents=True, exist_ok=True)
        (self.root / path).write_text(text)

    def rows(self, *ids, ref="SRC file 1"):
        self.write("data/evidence_X.csv", "evidence_id,source_class,source_ref,created_by\n" + "".join(f"{i},registry,{ref},lane\n" for i in ids))

    def commit(self, text):
        self.g("add", "-A")
        self.g("commit", "-qm", text)
        return self.g("rev-parse", "HEAD")

    def collect(self, comments, body="Sources: src\nRows: evidence +1 ~0 -0", twins=()):
        head = self.g("rev-parse", "HEAD")
        said = lambda path, *a: comments if path.startswith("issues/") else list(twins) if path.startswith("commits/") else {"head": {"sha": head, "ref": "agent/codex/x"}, "base": {"ref": "main"}, "body": body}
        with mock.patch.object(c, "gh_json", said):
            return c.collect(7, "main")

    def verdicts(self, f):
        self.assertEqual(f["uninspectable"], [])
        return [not any(rule(f, [])) for _, rule in p.RULES]

    def both(self, sha):
        return [note(head=sha), note("Claude", head=sha)]

    def main_moves(self, path="other.txt", text="x\n"):
        self.g("checkout", "-q", "main")
        if path.startswith("data/"):
            self.rows("E0", "E1", "E2")
        else:
            self.write(path, text)
        self.commit("main moves")
        self.g("checkout", "-q", "pr")

    def test_a_complete_pr_passes_all_four_from_git(self):
        self.assertEqual(self.verdicts(self.collect(self.both(self.first))), [True] * 4)
        self.assertEqual(self.verdicts(self.collect(self.both(self.first[:9]))), [True] * 4)

    def test_records_outlive_a_merge_of_main_and_nothing_else(self):
        self.main_moves("data/evidence_X.csv")
        self.g("merge", "-q", "--no-edit", "-X", "ours", "main")
        self.assertNotEqual(self.g("rev-parse", "HEAD"), self.first)
        self.assertIn("E0", (self.root / "data/evidence_X.csv").read_text())
        self.assertEqual(self.verdicts(self.collect(self.both(self.first))), [True] * 4)
        self.rows("E0", "E1", "E2", "E3", ref="SRC file 2")
        self.commit("a change after the review")
        self.assertEqual(self.verdicts(self.collect(self.both(self.first)))[3], False)

    def test_the_same_edit_in_another_place_is_a_new_change(self):
        self.write("x.ini", "[a]\non=no\n[b]\non=no\n")
        self.commit("settings")
        self.g("checkout", "-q", "main"); self.g("merge", "-q", "pr"); self.g("checkout", "-q", "-b", "next")
        self.write("x.ini", "[a]\non=yes\n[b]\non=no\n")
        read = self.commit("first section")
        self.write("x.ini", "[a]\non=no\n[b]\non=yes\n")
        self.commit("second section")
        self.assertEqual(self.collect(self.both(read))["covered"], [])

    def test_a_merge_that_conflicts_in_the_queue_alone_keeps_the_records(self):
        self.main_moves("tasks/QUEUE.md", "# q\n- [ ] `claimed:atlas-y 2026-12-25`\n")
        subprocess.run(["git", "-C", str(self.root), "-c", "user.name=t", "-c", "user.email=t@example.org", "merge", "-q", "main"], capture_output=True)
        self.write("tasks/QUEUE.md", "# q\n- [ ] `claimed:atlas-y 2026-12-25`\n- [ ] `claimed:atlas-x 2026-12-25`\n")
        self.commit("merge main")
        self.assertEqual(self.collect(self.both(self.first))["covered"], [self.first])
        self.write("tasks/QUEUE.md", "# q\n- [ ] `claimed:atlas-y 2026-12-25`\n- [ ] `claimed:atlas-z 2026-12-25`\n")
        self.commit("another claim")
        self.assertEqual(self.collect(self.both(self.first))["covered"], [])

    def test_a_change_hidden_in_the_merge_commit_is_seen(self):
        self.main_moves()
        self.g("merge", "-q", "--no-commit", "--no-ff", "main")
        self.write("tasks/x/check.py", "print('unread')\n")
        self.commit("merge main")
        self.assertEqual(self.collect(self.both(self.first))["covered"], [])

    def test_a_commit_outside_the_pr_never_counts(self):
        self.main_moves()
        elsewhere = self.g("rev-parse", "main")
        self.assertEqual(self.collect(self.both(elsewhere) + self.both("c" * 40) + self.both(self.first))["covered"], [self.first])

    def test_a_failed_git_read_never_drops_a_refusal(self):
        real = c._git

        def broken(*a):
            return subprocess.CompletedProcess(a, 128, "", "fatal") if a[0] == "rev-list" or a[:2] == ("merge-base", "--is-ancestor") else real(*a)
        said = [*self.both(self.first), note(head=self.first, verdict="refute", at="2026-12-25T09")]
        with mock.patch.object(c, "_git", broken):
            f = self.collect(said)
        self.assertTrue(f["uninspectable"])
        self.assertEqual(c.run(f, lambda s: None), 1)

    def test_commits_that_count_on_the_second_read_only_change_the_verdict(self):
        f = self.collect(self.both(self.first))

        def later(x):
            x["covered"] = []
        with mock.patch.object(c, "read_text", later):
            self.assertTrue(c.text_changed(f))

    def test_a_short_commit_that_names_two_is_not_read_past(self):
        with mock.patch.object(c, "git", side_effect=lambda *a: "abcdef1" + "0" * 33 + "\n" + "abcdef1" + "1" * 33 if a[0] == "rev-list" else "x"):
            with self.assertRaises(c.InspectionError):
                c.covered("main", NOW, ["abcdef1"])

    def test_an_unregistered_source_and_a_wrong_count_are_found_in_git(self):
        self.rows("E1", "E2", "E3", ref="https://new.example/list")
        sha = self.commit("another source")
        f = self.collect(self.both(sha), body="Sources: src\nRows: evidence +1 ~0 -0")
        self.assertEqual(f["unregistered"], ["new.example"])
        self.assertEqual(f["table_rows"], {"evidence": [1, 2, 0]})
        self.assertEqual(self.verdicts(f), [True, False, False, True])

    def test_a_changed_citation_alone_is_inspected(self):
        self.g("checkout", "-q", "-b", "other", "main")
        self.rows("E1", "E2", ref="https://new.example/list")
        self.commit("cite another source")
        f = self.collect([], body="Sources: none\nRows: evidence +0 ~2 -0")
        self.assertEqual((f["added_evidence_rows"], f["unregistered"]), (0, ["new.example"]))

    def test_a_failed_second_read_replaces_the_pass(self):
        f = self.collect(self.both(self.first))
        with mock.patch.object(c, "gh_json", side_effect=ValueError):
            self.assertTrue(c.text_changed(f))
            self.assertEqual(c.run(f, lambda s: None), 1)
            self.assertFalse(c.text_changed(f))

    def test_two_open_prs_on_one_commit_fail(self):
        twin = lambda number, state, sha=self.first: {"number": number, "state": state, "head": {"sha": sha}}
        self.assertEqual(self.collect([], twins=[twin(7, "open"), twin(8, "closed"), twin(9, "open", OLD)])["uninspectable"], [])
        self.assertIn("8 has the same head", self.collect([], twins=[twin(8, "open")])["uninspectable"][0])

    def test_a_crash_is_a_failure(self):
        self.write("docs/sources_registry.csv", "wrong,columns\n1,2\n")
        self.commit("break the register")
        self.assertTrue(self.collect([])["uninspectable"])
        with mock.patch.object(c, "RULES", (("x", lambda f, out: 1 / 0),)):
            self.assertEqual(c.run({}, lambda s: None), 1)

    def test_an_unreadable_text_fails_the_run(self):
        def broken(path, *a):
            if path.startswith("issues/"):
                raise ValueError
            return {"head": {"sha": self.first, "ref": "x"}, "base": {"ref": "main"}, "body": ""}
        with mock.patch.object(c, "gh_json", broken):
            f = c.collect(7, "main")
        self.assertTrue(f["uninspectable"])
        self.assertEqual(c.run(f, lambda s: None), 1)


class TestPosting(unittest.TestCase):
    parallel_safe = True

    def post(self, found, name="pr-rules", lookup=0, patch=0):
        calls = []

        def fake(cmd, **kw):
            calls.append((cmd, json.loads(kw["input"]) if kw.get("input") else None))
            return subprocess.CompletedProcess(cmd, lookup if "--jq" in cmd else patch if "PATCH" in cmd else 0, found, "")
        with mock.patch.object(c.subprocess, "run", fake), mock.patch.dict(c.os.environ, {"GITHUB_REPOSITORY": "o/r"}):
            return c.post_check(NOW, 1, "text", name), calls

    def test_a_second_verdict_on_a_head_replaces_the_first(self):
        ok, calls = self.post("42\n")
        self.assertTrue(ok)
        self.assertEqual(calls[-1][0][2:5], ["-X", "PATCH", "repos/o/r/check-runs/42"])
        self.assertNotIn("head_sha", calls[-1][1])
        self.assertEqual(calls[-1][1]["conclusion"], "failure")

    def test_the_first_verdict_is_created_and_a_failed_lookup_posts_nothing(self):
        self.assertEqual(self.post("")[1][-1][0][2:5], ["-X", "POST", "repos/o/r/check-runs"])
        ok, calls = self.post("", lookup=1)
        self.assertEqual((ok, len(calls)), (False, 1))
        self.assertEqual(len(self.post("42", "binding-gate")[1]), 1)  # the binding gate is posted as before

    def test_a_refused_replacement_posts_a_new_verdict(self):
        ok, calls = self.post("42", patch=1)
        self.assertTrue(ok)
        self.assertEqual((calls[-1][0][3], calls[-1][1]["head_sha"]), ("POST", NOW))

    def judge(self, changes, posted=True):
        f = {"pr": {"head_sha": NOW}, "base_ref": "main", "uninspectable": []}
        with mock.patch.object(c, "collect", return_value=f), mock.patch.object(c, "run", return_value=1), \
                mock.patch.object(c, "post_check", return_value=posted) as post, mock.patch.object(c, "text_changed", side_effect=changes):
            return c.main(["--pr", "7", "--post"]), post.call_count

    def test_text_that_changed_while_judging_is_judged_again(self):
        self.assertEqual(self.judge([False]), (0, 1))  # posted: the job is green, the check run carries the failure
        self.assertEqual(self.judge([True, False]), (0, 2))
        self.assertEqual(self.judge([False], posted=False), (1, 1))
        self.assertEqual(self.judge([True] * 3), (1, 4))  # still changing: the last word is a failure


if __name__ == "__main__":
    unittest.main()
