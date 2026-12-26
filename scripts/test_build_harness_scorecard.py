#!/usr/bin/env python3
"""Unit and planted-defect tests for scripts/build_harness_scorecard.py (IDEA F-09).

Run from repo root:
  python3 -m unittest -v scripts/test_build_harness_scorecard.py
"""
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import build_harness_scorecard as bhs  # noqa: E402


class TestBuildHarnessScorecard(unittest.TestCase):
    parallel_safe = True

    def test_classify_harness_buckets(self):
        self.assertEqual(bhs.classify_harness("claude-code national-size-bands-2026-12-24"), "claude_code")
        self.assertEqual(bhs.classify_harness("codex atlas-L7-corr-fl-ga"), "codex")
        self.assertEqual(bhs.classify_harness("grok-skimpy-wave"), "grok")
        self.assertEqual(bhs.classify_harness("pass-13 integrator (spaghetti subagent)"), "integrator_or_spaghetti")
        self.assertEqual(bhs.classify_harness("antigravity-batch-1225"), "antigravity")
        self.assertEqual(bhs.classify_harness("edgar-majors-step2-H2"), "named_lane_or_other")
        self.assertEqual(bhs.classify_harness(""), "blank")

    def test_live_scorecard_and_zero_unaudited_or_fail_on_main(self):
        data = bhs.collect_scorecard(ROOT)
        t = data["totals"]
        self.assertGreater(t["evidence_rows"], 40000)
        self.assertGreater(t["audit_files"], 50)
        # Main tree currently satisfies AGENTS §2a rule 5
        self.assertEqual(t["unaudited_labels_in_evidence"], 0)
        self.assertEqual(t["audit_fail_labels_in_evidence"], 0)
        md = bhs.render_markdown(data, "2026-12-25")
        self.assertIn("## 2. Scorecard by Harness Family", md)
        self.assertIn("`claude_code`", md)

    def test_planted_fail_audit_and_unaudited_label_detected(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            (root / "data").mkdir()
            (root / "tasks" / "batch-a").mkdir(parents=True)
            (root / "tasks" / "batch-b").mkdir(parents=True)
            (root / "scripts").mkdir()
            (root / "scripts" / "validate_debt_baseline.json").write_text(
                json.dumps({"rules": {"V-65": ["x"]}}), encoding="utf-8"
            )
            (root / "data" / "evidence_organizations_OH.csv").write_text(
                "evidence_id,record_table,record_id,claim_type,claim_detail,source_class,source_ref,observed_date,tier_effect,created_by,notes\n"
                "EVD-000001,organizations,ORG-000001,existence,ok,own_site,https://a.example,2026-12-25,supports_A,codex-batch-a,\n"
                "EVD-000002,organizations,ORG-000002,existence,ok,own_site,https://b.example,2026-12-25,supports_A,claude-batch-b,\n"
                "EVD-000003,organizations,ORG-000003,existence,ok,own_site,https://c.example,2026-12-25,supports_A,grok-unaudited,\n",
                encoding="utf-8",
            )
            (root / "data" / "archive_links.csv").write_text(
                "evidence_id,archive_url,archived_date\nEVD-000001,https://web.archive.org/web/20261225000000/https://a.example,2026-12-25\n",
                encoding="utf-8",
            )
            (root / "tasks" / "batch-a" / "AUDIT.md").write_text(
                "Label: codex-batch-a\nResult: PASS\nSample: 1/1\nReviewers: Claude\n", encoding="utf-8"
            )
            (root / "tasks" / "batch-b" / "AUDIT.md").write_text(
                "Label: claude-batch-b\nResult: FAIL\nSample: 1/1\nReviewers: Codex\n", encoding="utf-8"
            )
            data = bhs.collect_scorecard(root)
            self.assertEqual(data["totals"]["audit_pass_labels_in_evidence"], 1)
            self.assertEqual(data["totals"]["audit_fail_labels_in_evidence"], 1)
            self.assertEqual(data["totals"]["unaudited_labels_in_evidence"], 1)
            self.assertEqual(data["families"]["codex"]["archived_url_evidence_rows"], 1)
            self.assertEqual(data["families"]["claude_code"]["audited_fail_labels"], 1)
            self.assertEqual(data["families"]["grok"]["unaudited_labels"], 1)

            # Planted tamper check on CLI --check
            bad_md = root / "bad.md"
            bad_md.write_text("# Tampered scorecard\n", encoding="utf-8")
            proc = subprocess.run(
                [sys.executable, str(ROOT / "scripts" / "build_harness_scorecard.py"),
                 "--date", "2026-12-25", "--check", str(bad_md)],
                capture_output=True, text=True,
            )
            self.assertNotEqual(proc.returncode, 0)
            self.assertIn("CHECK FAILED", proc.stderr)


if __name__ == "__main__":
    unittest.main()
