#!/usr/bin/env python3
"""Unit and planted-defect tests for scripts/build_harness_scorecard.py and profile_fields.py region source.

Run from repo root:
  python3 -m unittest -v scripts/test_build_harness_scorecard.py
"""
import argparse
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import build_harness_scorecard as bhs  # noqa: E402
import profile_fields as pf  # noqa: E402
import regions  # noqa: E402


def _make_fixture(root: Path) -> None:
    (root / "data").mkdir(parents=True)
    (root / "tasks" / "batch-a").mkdir(parents=True)
    (root / "tasks" / "batch-b").mkdir(parents=True)
    (root / "tasks" / "working-rules-2026-11-22").mkdir(parents=True)
    (root / "scripts").mkdir(parents=True)
    (root / "scripts" / "validate_debt_baseline.json").write_text(
        json.dumps({"rules": {"V-65": ["x"]}}), encoding="utf-8"
    )
    (root / "tasks" / "working-rules-2026-11-22" / "audit_baseline.txt").write_text(
        "# baseline\nlegacy-exempt-label\n", encoding="utf-8"
    )
    (root / "data" / "evidence_organizations_OH.csv").write_text(
        "evidence_id,record_table,record_id,claim_type,claim_detail,source_class,source_ref,observed_date,tier_effect,created_by,notes\n"
        "EVD-400502,organizations,ORG-000001,existence,ok,own_site,https://a.example,2026-12-25,supports_A,codex-batch-a,\n"
        "EVD-000002,organizations,ORG-000002,existence,ok,own_site,https://b.example,2026-12-25,supports_A,claude-batch-b,\n"
        "EVD-000003,organizations,ORG-000003,existence,ok,own_site,https://c.example,2026-12-25,supports_A,grok-unaudited,\n"
        "EVD-000004,organizations,ORG-000004,existence,ok,own_site,https://d.example,2026-12-25,supports_A,legacy-exempt-label,\n",
        encoding="utf-8",
    )
    evd_hdr = "evidence_id,record_table,record_id,claim_type,claim_detail,source_class,source_ref,observed_date,tier_effect,created_by,notes\n"
    (root / "data" / "evidence_sites_OH.csv").write_text(
        evd_hdr + "EVD-000005,sites,SITE-000001,existence,ok,own_site,direct_note,2026-12-25,supports_B,legacy-exempt-label,\n",
        encoding="utf-8",
    )
    for idx, name in enumerate(bhs.SINGLETON_EVIDENCE, 6):
        (root / "data" / name).write_text(
            evd_hdr + f"EVD-00000{idx},other,REC-{idx},existence,ok,own_site,direct_note,2026-12-25,supports_B,legacy-exempt-label,\n",
            encoding="utf-8",
        )
    (root / "data" / "organizations_OH.csv").write_text(
        "org_id,verification_tier,created_by\nORG-000001,A,codex-batch-a\n", encoding="utf-8"
    )
    (root / "data" / "sites_OH.csv").write_text(
        "site_id,verification_tier,created_by\nSITE-000001,B,codex-batch-a\n", encoding="utf-8"
    )
    (root / "data" / "archive_links.csv").write_text(
        "evidence_id,archive_ref,captured_at,created_by\n"
        "EVD-400502,https://web.archive.org/web/20261225000000/https://a.example,2026-12-25,codex-batch-a\n",
        encoding="utf-8",
    )
    (root / "tasks" / "batch-a" / "AUDIT.md").write_text(
        "Label: codex-batch-a\nResult: PASS\nSample: 1/1\nReviewers: Claude\n", encoding="utf-8"
    )
    (root / "tasks" / "batch-b" / "AUDIT.md").write_text(
        "Label: claude-batch-b\nResult: FAIL\nSample: 1/1\nReviewers: Codex\n", encoding="utf-8"
    )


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

    def test_live_scorecard_row_counts_and_honesty_notes(self):
        data = bhs.collect_scorecard(ROOT)
        t = data["totals"]
        self.assertGreater(t["evidence_rows"], 40000)
        self.assertGreater(t["audit_files"], 50)
        self.assertEqual(t["post_baseline_no_audit_labels"], 0)
        self.assertEqual(t["audit_fail_labels_in_evidence"], 0)
        self.assertEqual(
            t["audit_pass_rows"] + t["audit_fail_rows"] + t["exempted_rows"] + t["post_baseline_no_audit_rows"],
            t["evidence_rows"],
        )
        self.assertGreater(t["exempted_rows"], t["audit_pass_rows"])
        md = bhs.render_markdown(data, "2026-12-25")
        self.assertIn("## 2. Scorecard by Harness Family", md)
        self.assertIn("`claude_code`", md)
        self.assertIn("IDEA `F-09` stays **open**", md)
        self.assertIn("partly by gate design", md)
        self.assertIn("asserts nothing", md)
        self.assertIn("Post-baseline labels lacking `PASS`/`FAIL` `AUDIT.md`", md)
        self.assertIn(f"{t['audit_pass_rows']:,}/{t['evidence_rows']:,}", md)

    def test_planted_fail_audit_and_missing_audit_label_detected(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            _make_fixture(root)
            data = bhs.collect_scorecard(root)
            t = data["totals"]
            self.assertEqual(t["audit_pass_labels_in_evidence"], 1)
            self.assertEqual(t["audit_fail_labels_in_evidence"], 1)
            self.assertEqual(t["exempted_labels_in_evidence"], 1)
            self.assertEqual(t["post_baseline_no_audit_labels"], 1)
            self.assertEqual(t["audit_pass_rows"], 1)
            self.assertEqual(t["audit_fail_rows"], 1)
            self.assertEqual(t["exempted_rows"], 5)
            self.assertEqual(t["post_baseline_no_audit_rows"], 1)
            self.assertEqual(t["url_post_v117"], 1)
            self.assertEqual(t["archived_post_v117"], 1)
            self.assertEqual(t["url_pre_v117"], 3)
            self.assertEqual(t["archived_pre_v117"], 0)
            self.assertEqual(data["families"]["codex"]["archived_url_evidence_rows"], 1)
            self.assertEqual(data["families"]["claude_code"]["audited_fail_labels"], 1)
            self.assertEqual(data["families"]["grok"]["no_audit_labels"], 1)

            bad_md = root / "bad.md"
            bad_md.write_text("# Tampered scorecard\n", encoding="utf-8")
            proc = subprocess.run(
                [sys.executable, str(ROOT / "scripts" / "build_harness_scorecard.py"),
                 "--date", "2026-12-25", "--check", str(bad_md)],
                capture_output=True, text=True,
            )
            self.assertNotEqual(proc.returncode, 0)
            self.assertIn("CHECK FAILED", proc.stderr)

    def test_missing_required_inputs_fail_closed(self):
        missing_targets = [
            "data/archive_links.csv",
            "data/evidence_organizations_OH.csv",
            "data/evidence_sites_OH.csv",
            "data/evidence_ecosystem.csv",
            "data/evidence_people.csv",
            "data/evidence_programs.csv",
            "data/organizations_OH.csv",
            "data/sites_OH.csv",
            "tasks/working-rules-2026-11-22/audit_baseline.txt",
            "scripts/validate_debt_baseline.json",
        ]
        for rel in missing_targets:
            with self.subTest(missing=rel):
                with tempfile.TemporaryDirectory() as td:
                    root = Path(td)
                    _make_fixture(root)
                    (root / rel).unlink()
                    with self.assertRaises(FileNotFoundError):
                        bhs.collect_scorecard(root)

        # Single missing state shard while another state shard remains must fail parity
        for drop_rel, expected in (
            ("data/sites_PA.csv", "sites_PA.csv"),
            ("data/evidence_organizations_PA.csv", "evidence_organizations_PA.csv"),
        ):
            with self.subTest(single_shard_missing=drop_rel):
                with tempfile.TemporaryDirectory() as td:
                    root = Path(td)
                    _make_fixture(root)
                    evd_hdr = "evidence_id,record_table,record_id,claim_type,claim_detail,source_class,source_ref,observed_date,tier_effect,created_by,notes\n"
                    (root / "data" / "organizations_PA.csv").write_text(
                        "org_id,verification_tier,created_by\nORG-000002,A,codex-batch-a\n", encoding="utf-8"
                    )
                    (root / "data" / "evidence_organizations_PA.csv").write_text(
                        evd_hdr + "EVD-000010,organizations,ORG-000002,existence,ok,own_site,direct_note,2026-12-25,supports_A,codex-batch-a,\n",
                        encoding="utf-8",
                    )
                    (root / "data" / "sites_PA.csv").write_text(
                        "site_id,verification_tier,created_by\nSITE-000002,B,codex-batch-a\n", encoding="utf-8"
                    )
                    (root / "data" / "evidence_sites_PA.csv").write_text(
                        evd_hdr + "EVD-000011,sites,SITE-000002,existence,ok,own_site,direct_note,2026-12-25,supports_B,codex-batch-a,\n",
                        encoding="utf-8",
                    )
                    (root / drop_rel).unlink()
                    with self.assertRaisesRegex(FileNotFoundError, expected):
                        bhs.collect_scorecard(root)

        # Header-only (0-row) archive_links.csv must fail closed
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            _make_fixture(root)
            (root / "data" / "archive_links.csv").write_text(
                "evidence_id,archive_ref,captured_at,created_by\n", encoding="utf-8"
            )
            with self.assertRaisesRegex(ValueError, "Empty CSV"):
                bhs.collect_scorecard(root)

        # Label in both PASS and FAIL receipts must count under FAIL only, never double-counted
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            _make_fixture(root)
            (root / "tasks" / "batch-a-fail").mkdir(parents=True)
            (root / "tasks" / "batch-a-fail" / "AUDIT.md").write_text(
                "Label: codex-batch-a\nResult: FAIL\nSample: 1/1\nReviewers: Codex\n", encoding="utf-8"
            )
            t = bhs.collect_scorecard(root)["totals"]
            self.assertEqual(t["audit_pass_labels_in_evidence"], 0)
            self.assertEqual(t["audit_fail_labels_in_evidence"], 2)

        # CLI --out and --check must also exit non-zero when archive_links.csv is removed or header-only
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            _make_fixture(root)
            (root / "scripts" / "build_harness_scorecard.py").write_text(
                (ROOT / "scripts" / "build_harness_scorecard.py").read_text(encoding="utf-8"),
                encoding="utf-8",
            )
            (root / "scripts" / "check_pr_rules.py").write_text(
                (ROOT / "scripts" / "check_pr_rules.py").read_text(encoding="utf-8"),
                encoding="utf-8",
            )
            (root / "data" / "archive_links.csv").write_text(
                "evidence_id,archive_ref,captured_at,created_by\n", encoding="utf-8"
            )
            script = root / "scripts" / "build_harness_scorecard.py"
            for flag in ("--out", "--check"):
                target = root / "scorecard.md"
                target.write_text("placeholder\n", encoding="utf-8")
                proc = subprocess.run(
                    [sys.executable, str(script), "--date", "2026-12-25", flag, str(target)],
                    capture_output=True, text=True,
                )
                self.assertNotEqual(proc.returncode, 0, f"{flag} unexpectedly succeeded on empty archive_links.csv")
                self.assertIn("archive_links.csv", proc.stderr)

    def test_profile_fields_uses_canonical_pic18_from_regions(self):
        self.assertEqual(pf.PIC18, {c.lower() for c in regions.PIC18})
        self.assertEqual(len(pf.PIC18), 18)
        self.assertEqual(pf.REGION_LABEL, regions.REGION_LABEL)
        self.assertFalse(hasattr(pf, "PIC12"))
        report = pf.build_report(argparse.Namespace(date="2026-12-25"))
        self.assertIn("PIC-18", report)
        self.assertNotIn("PIC-12", report)


if __name__ == "__main__":
    unittest.main()
