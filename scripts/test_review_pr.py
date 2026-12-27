#!/usr/bin/env python3
"""Unit and planted-defect tests for scripts/review_pr.py (IDEA F-14).

Run from repo root:
  python3 -m unittest -v scripts/test_review_pr.py
"""
import io
import json
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stderr
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import review_pr as rp  # noqa: E402


class TestReviewPr(unittest.TestCase):
    parallel_safe = True

    def test_clean_non_data_pr_brief(self):
        pkt = rp.build_review_packet(
            changed_files=["scripts/review_pr.py", "tasks/QUEUE.md", "tasks/x/README.md"],
            diff_text="+++ b/scripts/review_pr.py\n+print('hello info@example.com')\n",
            data_pairs={},
            task_readmes={"tasks/x/README.md": "Built by: Antigravity (Google)\n"},
            added_decisions_lines=[],
            pr_meta={"number": 749, "title": "Review helper", "branch": "agent/antigravity/review", "head_sha": "abc1234567", "body": "Built by: Antigravity\nClaim: x\nSources: repo\n"},
        )
        self.assertEqual(pkt["review_tier"]["tier"], "non_data")
        self.assertEqual(pkt["review_tier"]["required_reviews"], 1)
        self.assertEqual(pkt["blocking_findings"], [])
        self.assertEqual(pkt["warnings"], [])
        md = rp.render_markdown(pkt)
        self.assertIn("**Review record**", md)
        self.assertIn("0 BLOCKING Findings", md)

    def test_mechanical_data_pr_classification_and_column_delta(self):
        base_csv = "org_id,legal_name,hq_country,status,verification_tier\nORG-000001,Acme Inc,USA,active,A\n"
        head_csv = "org_id,legal_name,hq_country,status,verification_tier\nORG-000001,Acme Inc,US,active,A\n"
        pkt = rp.build_review_packet(
            changed_files=["data/organizations_OH.csv", "tasks/clean/check.py", "tasks/QUEUE.md"],
            diff_text="+++ b/data/organizations_OH.csv\n+ORG-000001,Acme Inc,US,active,A\n",
            data_pairs={"data/organizations_OH.csv": (base_csv, head_csv)},
            task_readmes={},
            added_decisions_lines=[],
            pr_meta={"branch": "agent/antigravity/hq", "head_sha": "11111111", "body": "Built by: Antigravity\nClaim: x\nSources: repo\n"},
        )
        self.assertEqual(pkt["review_tier"]["tier"], "mechanical_data_candidate")
        self.assertEqual(pkt["review_tier"]["required_reviews"], 2)
        self.assertIn("Exception", pkt["review_tier"]["rule"])
        self.assertIn("Codex", pkt["review_tier"]["rule"])
        self.assertEqual(pkt["data_summary"]["rows_modified"], 1)
        self.assertEqual(pkt["data_summary"]["per_file"][0]["columns_changed"], {"hq_country": 1})
        self.assertEqual(pkt["blocking_findings"], [])

    def test_planted_privacy_licensed_staging_and_generated_file_defects(self):
        diff = (
            "+++ b/data/evidence_sites_OH.csv\n"
            "+EVD-999001,sites,SITE-000001,scope,call jdoe@acme.com https://plasticsnews.com/top staging/raw.csv https://campus.invalid/~sample PIC CRM,own_site,https://acme.com,2026-12-26,supports_A,lbl,\n"
        )
        findings = rp.scan_added_lines(diff, ["data/evidence_sites_OH.csv", "build/polymer-atlas.db"])
        codes = {f["code"] for f in findings}
        self.assertIn("PRIVACY_PERSONAL_EMAIL", codes)
        self.assertIn("PRIVACY_ACCOUNT_URL", codes)
        self.assertIn("PRIVACY_PIC_CRM", codes)
        self.assertIn("LICENSED_SOURCE_LEAK", codes)
        self.assertIn("STAGING_POINTER", codes)
        self.assertIn("FORBIDDEN_GENERATED_FILE", codes)

    def test_planted_over_1000_evidence_rows_without_waiver_and_missing_inputs(self):
        hdr = "evidence_id,record_table,record_id,claim_type,claim_detail,source_class,source_ref,observed_date,tier_effect,created_by,notes\n"
        head = hdr + "".join(
            f"EVD-{i:06d},sites,SITE-000001,existence,ok,own_site,https://a.example,2026-12-26,supports_A,batch,\n"
            for i in range(1, 1002)
        )
        pkt = rp.build_review_packet(
            changed_files=["data/evidence_sites_OH.csv", "tasks/QUEUE.md"],
            diff_text="",
            data_pairs={"data/evidence_sites_OH.csv": (hdr, head)},
            task_readmes={},
            added_decisions_lines=[],
            pr_meta={"branch": "agent/x/big-batch", "head_sha": "22222222", "body": "Built by: X\nClaim: y\nSources: z\n"},
        )
        self.assertEqual(pkt["review_tier"]["tier"], "data_with_judgment_or_evidence")
        self.assertEqual(pkt["review_tier"]["required_reviews"], 2)
        codes = {f["code"] for f in pkt["blocking_findings"]}
        self.assertIn("PR_SIZE_CAP", codes)
        self.assertIn("MISSING_INPUTS_SHA256", codes)
        self.assertIn("MISSING_TASK_CHECK_PY", codes)

    def test_size_waiver_in_decisions_clears_cap(self):
        notes = rp.check_paperwork(
            pr_body="Built by: X\nClaim: y\nSources: z\n",
            changed_files=["data/evidence_sites_OH.csv", "tasks/QUEUE.md", "tasks/b/INPUTS.sha256", "tasks/b/check.py", "DECISIONS.md"],
            evd_added=1200,
            reg_added=0,
            added_decisions_lines=["- Owner approved size waiver for branch=agent/x/big-batch"],
            branch="agent/x/big-batch",
        )
        self.assertEqual([n for n in notes if n["severity"] == "BLOCKING"], [])

    def test_untouched_legacy_cell_not_flagged_but_newly_edited_cell_is(self):
        base_csv = "org_id,legal_name,hq_country,notes\nORG-000001,Acme Inc,USA,legacy ref https://dnb.com/old\n"
        head_clean = "org_id,legal_name,hq_country,notes\nORG-000001,Acme Inc,US,legacy ref https://dnb.com/old\n"
        head_bad = "org_id,legal_name,hq_country,notes\nORG-000001,Acme Inc,US,new leak https://plasticsnews.com/list\n"
        diff_clean = "+++ b/data/organizations_OH.csv\n+ORG-000001,Acme Inc,US,legacy ref https://dnb.com/old\n"

        pkt_ok = rp.build_review_packet(
            changed_files=["data/organizations_OH.csv", "tasks/clean/check.py", "tasks/QUEUE.md"],
            diff_text=diff_clean,
            data_pairs={"data/organizations_OH.csv": (base_csv, head_clean)},
            task_readmes={},
            added_decisions_lines=[],
            pr_meta={"branch": "agent/x/hq", "head_sha": "33333333", "body": "Built by: X\nClaim: y\nSources: z\n"},
        )
        self.assertEqual(pkt_ok["blocking_findings"], [])

        pkt_bad = rp.build_review_packet(
            changed_files=["data/organizations_OH.csv", "tasks/clean/check.py", "tasks/QUEUE.md"],
            diff_text=diff_clean,
            data_pairs={"data/organizations_OH.csv": (base_csv, head_bad)},
            task_readmes={},
            added_decisions_lines=[],
            pr_meta={"branch": "agent/x/hq", "head_sha": "33333333", "body": "Built by: X\nClaim: y\nSources: z\n"},
        )
        self.assertIn("LICENSED_SOURCE_LEAK", {f["code"] for f in pkt_bad["blocking_findings"]})

    def test_template_truthful_for_blocking_failed_pending_missing_and_green(self):
        hdr = "org_id,legal_name,hq_country,notes\n"
        base_csv = hdr + "ORG-000001,Acme Inc,USA,\n"
        head_bad = hdr + "ORG-000001,Acme Inc,USA,contact alice@acme.com\n"
        pkt_bad = rp.build_review_packet(
            changed_files=["data/organizations_OH.csv", "tasks/QUEUE.md"],
            diff_text="+++ b/data/organizations_OH.csv\n+ORG-000001,Acme Inc,USA,contact alice@acme.com\n",
            data_pairs={"data/organizations_OH.csv": (base_csv, head_bad)},
            task_readmes={},
            added_decisions_lines=[],
            pr_meta={"number": 901, "title": "Bad", "branch": "agent/x/bad", "head_sha": "deadbeef00", "body": "Built by: X\nClaim: c\nSources: s\n"},
            checks_run={"validate": "FAILURE", "pr-rules": "FAILURE"},
        )
        md_bad = rp.render_markdown(pkt_bad)
        self.assertIn("- **Verdict:** REFUTE", md_bad)
        self.assertNotIn("APPROVE", md_bad)
        self.assertNotIn("(0 blocking)", md_bad)
        self.assertNotIn("CI green", md_bad)
        self.assertIn("(1 blocking)", md_bad)
        self.assertIn("2 failed", md_bad)

        # Missing CI checks: must not emit APPROVE or CI green
        pkt_clean = rp.build_review_packet(
            changed_files=["scripts/x.py", "tasks/QUEUE.md"],
            diff_text="",
            data_pairs={},
            task_readmes={},
            added_decisions_lines=[],
            pr_meta={"number": 902, "title": "Clean", "branch": "agent/x/c", "head_sha": "1234567890", "body": "Built by: X\nClaim: c\nSources: s\n"},
            checks_run={},
        )
        md_missing = rp.render_markdown(pkt_clean)
        self.assertNotIn("APPROVE", md_missing)
        self.assertNotIn("CI green", md_missing)
        self.assertIn("CI unverified", md_missing)

        # Pending CI check: must not emit APPROVE or CI green
        pkt_clean["checks_run"] = {"validate": "PENDING", "pr-rules": "SUCCESS"}
        md_pending = rp.render_markdown(pkt_clean)
        self.assertNotIn("APPROVE", md_pending)
        self.assertNotIn("CI green", md_pending)
        self.assertIn("1 pending", md_pending)

        # Passing control: 0 blocking + all checks pass
        pkt_clean["checks_run"] = {"validate": "SUCCESS", "pr-rules": "PASS"}
        md_green = rp.render_markdown(pkt_clean)
        self.assertIn("- **Verdict:** APPROVE | REFUTE", md_green)
        self.assertIn("(0 blocking)", md_green)
        self.assertIn("CI green (2 passed)", md_green)

    def _init_checks_repo(self, repo: Path) -> tuple[str, str, str]:
        def g(*args: str) -> None:
            subprocess.run(["git", *args], cwd=repo, check=True, capture_output=True)

        g("init", "-b", "main")
        g("config", "user.email", "t@example.com")
        g("config", "user.name", "Test")
        (repo / "scripts").mkdir()
        (repo / "data").mkdir()
        (repo / "scripts" / "validate.py").write_text(
            "import pathlib, sys\n"
            "p = pathlib.Path(__file__).resolve().parent.parent / 'data' / 'flag.csv'\n"
            "sys.exit(0 if 'OK' in p.read_text() else 1)\n",
            encoding="utf-8",
        )
        (repo / "scripts" / "check_row_loss.py").write_text(
            "import sys\n"
            "assert '--head' in sys.argv, 'missing --head'\n"
            "sys.exit(0)\n",
            encoding="utf-8",
        )
        (repo / "data" / "flag.csv").write_text("id,val\n1,OK\n", encoding="utf-8")
        g("add", ".")
        g("commit", "-m", "clean main")
        base_sha = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=repo, text=True).strip()

        g("checkout", "-b", "good-head")
        (repo / "data" / "flag.csv").write_text("id,val\n1,OK-UPDATED\n", encoding="utf-8")
        g("add", ".")
        g("commit", "-m", "good head")
        good_sha = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=repo, text=True).strip()

        g("checkout", "main")
        g("checkout", "-b", "bad-head")
        (repo / "data" / "flag.csv").write_text("id,val\n1,BAD\n", encoding="utf-8")
        g("add", ".")
        g("commit", "-m", "bad head")
        bad_sha = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=repo, text=True).strip()

        g("checkout", "main")
        return base_sha, good_sha, bad_sha

    def test_run_checks_materializes_target_head_not_working_tree(self):
        with tempfile.TemporaryDirectory() as td:
            repo = Path(td)
            base_sha, good_sha, bad_sha = self._init_checks_repo(repo)
            with mock.patch.object(rp, "ROOT", repo):
                pkt_bad = rp.inspect_git_range(base_sha, bad_sha, run_checks=True)
                pkt_good = rp.inspect_git_range(base_sha, good_sha, run_checks=True)
            branch_after = subprocess.check_output(
                ["git", "rev-parse", "--abbrev-ref", "HEAD"], cwd=repo, text=True
            ).strip()
            self.assertEqual(branch_after, "main")
            self.assertEqual(pkt_bad["checks_run"]["validate.py"], "FAIL (exit 1)")
            self.assertEqual(pkt_bad["checks_run"]["check_row_loss.py"], "PASS")
            self.assertEqual(pkt_good["checks_run"]["validate.py"], "PASS")
            self.assertEqual(pkt_good["checks_run"]["check_row_loss.py"], "PASS")

    def test_inspect_github_pr_refuses_fetch_head_sha_mismatch_and_accepts_match(self):
        with tempfile.TemporaryDirectory() as td:
            repo = Path(td)
            def g(*args: str) -> None:
                subprocess.run(["git", *args], cwd=repo, check=True, capture_output=True)

            g("init", "-b", "main")
            g("config", "user.email", "t@example.com")
            g("config", "user.name", "Test")
            (repo / "data").mkdir()
            (repo / "data" / "organizations_OH.csv").write_text("org_id,notes\nORG-1,clean\n", encoding="utf-8")
            g("add", ".")
            g("commit", "-m", "base")
            g("update-ref", "refs/remotes/origin/main", "HEAD")

            g("checkout", "-b", "pr-x")
            (repo / "data" / "organizations_OH.csv").write_text(
                "org_id,notes\nORG-1,email alice@acme.com\n", encoding="utf-8"
            )
            g("add", ".")
            g("commit", "-m", "pr-x bad")
            pr_x_sha = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=repo, text=True).strip()

            g("checkout", "main")
            g("checkout", "-b", "other-pr")
            (repo / "data" / "organizations_OH.csv").write_text(
                "org_id,notes\nORG-1,harmless\n", encoding="utf-8"
            )
            g("add", ".")
            g("commit", "-m", "other clean")
            other_sha = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=repo, text=True).strip()
            g("checkout", "main")

            gh_reply = json.dumps({
                "number": 888, "title": "PR X", "body": "Built by: X\nClaim: x\nSources: s\n",
                "baseRefName": "main", "headRefName": "agent/x/bad", "headRefOid": pr_x_sha,
                "comments": [], "statusCheckRollup": [],
            })
            orig_git = rp._git

            def stub_git(args, cwd=None, check=True):
                if args and args[0] == "fetch":
                    return ""
                return orig_git(args, cwd=repo if cwd is None else cwd, check=check)

            # Mismatch: FETCH_HEAD points to other_sha while GitHub reports pr_x_sha
            (repo / ".git" / "FETCH_HEAD").write_text(f"{other_sha}\t\tbranch 'other-pr'\n", encoding="utf-8")
            with mock.patch.object(rp, "ROOT", repo), \
                 mock.patch("subprocess.check_output", return_value=gh_reply), \
                 mock.patch.object(rp, "_git", side_effect=stub_git):
                with self.assertRaisesRegex(ValueError, "SHA mismatch"):
                    rp.inspect_github_pr(888)
                err = io.StringIO()
                with redirect_stderr(err):
                    rc = rp.main(["--pr", "888"])
                self.assertEqual(rc, 2)
                self.assertIn("SHA mismatch", err.getvalue())

            # Missing/invalid headRefOid must also fail closed
            gh_missing = json.dumps({
                "number": 888, "title": "PR X", "body": "",
                "baseRefName": "main", "headRefName": "agent/x/bad", "headRefOid": "",
                "comments": [], "statusCheckRollup": [],
            })
            with mock.patch.object(rp, "ROOT", repo), \
                 mock.patch("subprocess.check_output", return_value=gh_missing):
                with self.assertRaisesRegex(ValueError, "missing or invalid GitHub headRefOid"):
                    rp.inspect_github_pr(888)

            # Matching control: FETCH_HEAD == pr_x_sha -> succeeds and detects alice@acme.com
            (repo / ".git" / "FETCH_HEAD").write_text(f"{pr_x_sha}\t\tbranch 'pr-x'\n", encoding="utf-8")
            with mock.patch.object(rp, "ROOT", repo), \
                 mock.patch("subprocess.check_output", return_value=gh_reply), \
                 mock.patch.object(rp, "_git", side_effect=stub_git):
                pkt_ok = rp.inspect_github_pr(888)
            self.assertEqual(pkt_ok["pr"]["head_sha"], pr_x_sha)
            self.assertIn("PRIVACY_PERSONAL_EMAIL", {f["code"] for f in pkt_ok["blocking_findings"]})

    def test_privacy_direct_phone_overflow_email_ragged_rows_and_people_url(self):
        hdr = "evidence_id,claim_detail,notes,source_url\n"
        head_phone = hdr + "EVD-1,ok,direct line (216) 555-0199 ext 12; cell 216-555-0142,https://acme.com\n"
        f_phone = rp.scan_data_cells({"data/evidence_OH.csv": (hdr, head_phone)})
        self.assertIn("PRIVACY_DIRECT_PHONE", {f["code"] for f in f_phone})

        # Diff line check for direct/mobile phone cues
        f_diff_phone = rp.scan_added_lines(
            "+++ b/data/evidence_OH.csv\n+EVD-1,ok,mobile: 330.555.0188,https://acme.com\n",
            ["data/evidence_OH.csv"],
        )
        self.assertIn("PRIVACY_DIRECT_PHONE", {f["code"] for f in f_diff_phone})

        # Overflow cell email from unquoted comma + ragged row flag
        head_overflow = hdr + "EVD-2,foo,bar,https://acme.com,overflow alice@acme.com\n"
        f_overflow = rp.scan_data_cells({"data/evidence_OH.csv": (hdr, head_overflow)})
        overflow_codes = {f["code"] for f in f_overflow}
        self.assertIn("PRIVACY_PERSONAL_EMAIL", overflow_codes)
        self.assertIn("RAGGED_CSV_ROW", overflow_codes)

        # Short ragged row
        head_short = hdr + "EVD-3,too few cols\n"
        f_short = rp.scan_data_cells({"data/evidence_OH.csv": (hdr, head_short)})
        self.assertIn("RAGGED_CSV_ROW", {f["code"] for f in f_short})

        # Shared scripts/people_url.py catches percent-encoded ~ and unid= using disclosure-safe hosts
        head_v62 = (
            hdr
            + "EVD-4,ok,see bio,https://campus.invalid/%7Esample\n"
            + "EVD-5,ok,see bio,https://example.com/?unid=sample123\n"
        )
        f_v62 = rp.scan_data_cells({"data/evidence_OH.csv": (hdr, head_v62)})
        self.assertEqual([f["code"] for f in f_v62], ["PRIVACY_ACCOUNT_URL", "PRIVACY_ACCOUNT_URL"])

        # Mocked delegation verifies URL columns route through people_url.has_account_identifier
        # without placing a literal university account URL in test fixtures.
        seen_urls: list[str] = []

        def fake_people_url(cell: str) -> bool:
            seen_urls.append(cell)
            return cell.endswith("/p/sample")

        head_delegated = (
            hdr
            + "EVD-5a,ok,see bio,https://directory.invalid/p/sample\n"
            + "EVD-5b,ok,see bio,https://directory.invalid/p/<placeholder>\n"
        )
        with mock.patch.object(rp, "_people_has_account_identifier", side_effect=fake_people_url):
            f_delegated = rp.scan_data_cells({"data/evidence_OH.csv": (hdr, head_delegated)})
        self.assertEqual(
            seen_urls,
            ["https://directory.invalid/p/sample", "https://directory.invalid/p/<placeholder>"],
        )
        self.assertEqual([f["code"] for f in f_delegated], ["PRIVACY_ACCOUNT_URL"])

        # Passing controls: switchboard phone, quoted comma, placeholder V-62 URL, bracketed prose
        head_clean = (
            hdr
            + 'EVD-6,ok,"main switchboard (216) 555-0100, [note]",https://researchdirectory.uc.edu/p/<shortname>\n'
        )
        self.assertEqual(rp.scan_data_cells({"data/evidence_OH.csv": (hdr, head_clean)}), [])

    def test_deleted_data_rows_emit_warning(self):
        base_csv = "org_id,legal_name\nORG-1,Acme\nORG-2,Beta\n"
        head_csv = "org_id,legal_name\nORG-1,Acme\n"
        pkt = rp.build_review_packet(
            changed_files=["data/organizations_OH.csv", "tasks/QUEUE.md"],
            diff_text="",
            data_pairs={"data/organizations_OH.csv": (base_csv, head_csv)},
            task_readmes={},
            added_decisions_lines=[],
            pr_meta={"branch": "agent/x/rm", "head_sha": "1234567890", "body": "Built by: X\nClaim: c\nSources: s\n"},
        )
        self.assertEqual(pkt["data_summary"]["rows_removed"], 1)
        self.assertIn("DATA_ROWS_REMOVED", {w["code"] for w in pkt["warnings"]})
        self.assertEqual(pkt["blocking_findings"], [])


    def test_duplicate_ci_check_names_do_not_collapse(self):
        with tempfile.TemporaryDirectory() as td:
            repo = Path(td)

            def g(*args: str) -> None:
                subprocess.run(["git", *args], cwd=repo, check=True, capture_output=True)

            g("init", "-b", "main")
            g("config", "user.email", "t@example.com")
            g("config", "user.name", "Test")
            (repo / "scripts").mkdir()
            (repo / "scripts" / "x.py").write_text("print(1)\n", encoding="utf-8")
            g("add", ".")
            g("commit", "-m", "base")
            g("update-ref", "refs/remotes/origin/main", "HEAD")
            g("checkout", "-b", "pr")
            (repo / "scripts" / "x.py").write_text("print(2)\n", encoding="utf-8")
            g("add", ".")
            g("commit", "-m", "head")
            sha = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=repo, text=True).strip()
            (repo / ".git" / "FETCH_HEAD").write_text(f"{sha}\t\tbranch 'pr'\n", encoding="utf-8")
            orig_git = rp._git

            def stub_git(args, cwd=None, check=True):
                if args and args[0] == "fetch":
                    return ""
                return orig_git(args, cwd=repo if cwd is None else cwd, check=check)

            def run_rollup(rollup: list[dict[str, str]]) -> tuple[dict, str]:
                gh_reply = json.dumps({
                    "number": 749, "title": "Dup checks",
                    "body": "Built by: X\nClaim: c\nSources: s\n",
                    "baseRefName": "main", "headRefName": "agent/x/dup",
                    "headRefOid": sha, "comments": [], "statusCheckRollup": rollup,
                })
                with mock.patch.object(rp, "ROOT", repo), \
                     mock.patch("subprocess.check_output", return_value=gh_reply), \
                     mock.patch.object(rp, "_git", side_effect=stub_git):
                    pkt = rp.inspect_github_pr(749)
                return pkt, rp.render_markdown(pkt)

            # Fail then pass: both preserved, REFUTE, never CI green
            pkt_fp, md_fp = run_rollup([
                {"name": "validate", "conclusion": "FAILURE"},
                {"name": "validate", "conclusion": "SUCCESS"},
            ])
            self.assertEqual(pkt_fp["checks_run"], {"validate #1": "FAILURE", "validate #2": "SUCCESS"})
            self.assertIn("- **Verdict:** REFUTE", md_fp)
            self.assertIn("CI failed (1 failed, 1 passed)", md_fp)
            self.assertNotIn("APPROVE", md_fp)
            self.assertNotIn("CI green", md_fp)

            # Reverse (pass then fail): both preserved, REFUTE, never CI green
            pkt_pf, md_pf = run_rollup([
                {"name": "validate", "conclusion": "SUCCESS"},
                {"name": "validate", "conclusion": "FAILURE"},
            ])
            self.assertEqual(pkt_pf["checks_run"], {"validate #1": "SUCCESS", "validate #2": "FAILURE"})
            self.assertIn("- **Verdict:** REFUTE", md_pf)
            self.assertIn("CI failed (1 failed, 1 passed)", md_pf)
            self.assertNotIn("APPROVE", md_pf)
            self.assertNotIn("CI green", md_pf)

            # Genuine success: unique name keeps original key; duplicate all-pass shows both
            pkt_ok1, md_ok1 = run_rollup([{"name": "validate", "conclusion": "SUCCESS"}])
            self.assertEqual(pkt_ok1["checks_run"], {"validate": "SUCCESS"})
            self.assertIn("- **Verdict:** APPROVE | REFUTE", md_ok1)
            self.assertIn("CI green (1 passed)", md_ok1)

            pkt_ok2, md_ok2 = run_rollup([
                {"name": "validate", "conclusion": "SUCCESS"},
                {"name": "validate", "conclusion": "SUCCESS"},
            ])
            self.assertEqual(pkt_ok2["checks_run"], {"validate #1": "SUCCESS", "validate #2": "SUCCESS"})
            self.assertIn("- **Verdict:** APPROVE | REFUTE", md_ok2)
            self.assertIn("CI green (2 passed)", md_ok2)

            # Pending alongside pass: both preserved, HOLD, never APPROVE or CI green
            pkt_pend, md_pend = run_rollup([
                {"name": "validate", "status": "IN_PROGRESS"},
                {"name": "validate", "conclusion": "SUCCESS"},
            ])
            self.assertEqual(pkt_pend["checks_run"], {"validate #1": "IN_PROGRESS", "validate #2": "SUCCESS"})
            self.assertIn("- **Verdict:** HOLD (CI unverified) | REFUTE", md_pend)
            self.assertIn("1 pending, 1 passed", md_pend)
            self.assertNotIn("APPROVE", md_pend)
            self.assertNotIn("CI green", md_pend)

            # Key collision safety: literal "validate #2" does not overwrite numbered entry
            collided = rp._collect_status_checks([
                {"name": "validate", "conclusion": "FAILURE"},
                {"name": "validate", "conclusion": "SUCCESS"},
                {"name": "validate #2", "conclusion": "FAILURE"},
            ])
            self.assertEqual(len(collided), 3)
            self.assertEqual(sorted(collided.values()), ["FAILURE", "FAILURE", "SUCCESS"])


if __name__ == "__main__":
    unittest.main()
