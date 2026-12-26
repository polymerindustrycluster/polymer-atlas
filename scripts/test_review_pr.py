#!/usr/bin/env python3
"""Unit and planted-defect tests for scripts/review_pr.py (IDEA F-14).

Run from repo root:
  python3 -m unittest -v scripts/test_review_pr.py
"""
import sys
import unittest
from pathlib import Path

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
        self.assertEqual(pkt["review_tier"]["required_reviews"], 1)
        self.assertEqual(pkt["data_summary"]["rows_modified"], 1)
        self.assertEqual(pkt["data_summary"]["per_file"][0]["columns_changed"], {"hq_country": 1})
        self.assertEqual(pkt["blocking_findings"], [])

    def test_planted_privacy_licensed_staging_and_generated_file_defects(self):
        diff = (
            "+++ b/data/evidence_sites_OH.csv\n"
            "+EVD-999001,sites,SITE-000001,scope,call jdoe@acme.com https://plasticsnews.com/top staging/raw.csv https://uni.edu/~jdoe PIC CRM,own_site,https://acme.com,2026-12-26,supports_A,lbl,\n"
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


if __name__ == "__main__":
    unittest.main()
