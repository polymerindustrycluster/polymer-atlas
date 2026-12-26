#!/usr/bin/env python3
"""Offline unit tests for scripts/build_fdi_and_freshness_brief.py."""

from __future__ import annotations

import json
import os
import sys
import tempfile
import unittest

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO_ROOT, "scripts"))

import build_fdi_and_freshness_brief as fdi  # noqa: E402


class TestFdiAndFreshness(unittest.TestCase):
    def test_01_fdi_country_inference_and_us_exclusion(self) -> None:
        all_orgs = {
            "ORG-US": {"org_id": "ORG-US", "legal_name": "Goodyear Tire & Rubber", "hq_country": "US", "ultimate_parent_name": "The Goodyear Tire & Rubber Co.", "stock_ticker": "GT"},
            "ORG-SE": {"org_id": "ORG-SE", "legal_name": "HEXPOL Compounding", "hq_country": "US", "ultimate_parent_name": "HEXPOL AB", "stock_ticker": ""},
            "ORG-JP": {"org_id": "ORG-JP", "legal_name": "Shin-Etsu Silicones of America", "hq_country": "US", "ultimate_parent_name": "Shin-Etsu Chemical Co., Ltd.", "stock_ticker": ""},
            "ORG-DE": {"org_id": "ORG-DE", "legal_name": "Roechling Industrial", "hq_country": "US", "ultimate_parent_name": "Röchling Group", "stock_ticker": ""},
        }
        self.assertEqual(fdi.infer_fdi_country(all_orgs["ORG-US"], all_orgs), ("", "", ""))
        self.assertEqual(fdi.infer_fdi_country(all_orgs["ORG-SE"], all_orgs)[0], "SE")
        self.assertEqual(fdi.infer_fdi_country(all_orgs["ORG-JP"], all_orgs)[0], "JP")
        self.assertEqual(fdi.infer_fdi_country(all_orgs["ORG-DE"], all_orgs)[0], "DE")

    def test_02_live_repo_rotation_is_complete_balanced_and_prioritized(self) -> None:
        data = fdi.analyze_repo(REPO_ROOT)
        rot = data["freshness"]["rotation_rows"]
        self.assertEqual(len(rot), data["active_orgs"])
        self.assertEqual(len({r["org_id"] for r in rot}), data["active_orgs"])
        summary = data["freshness"]["rotation_summary"]
        self.assertEqual(len(summary), 12)
        counts = [v["total"] for v in summary.values()]
        self.assertLessEqual(max(counts) - min(counts), 2)
        # All monitor_watch and PIC members must land in Q1 (2027-01..2027-03)
        for r in rot:
            if r["cohort"] == "WATCH_OR_MEMBER":
                self.assertIn(r["rotation_month"], ("2027-01", "2027-02", "2027-03"))
        # Ohio FDI footprint must find major Japanese/German/French/Swedish anchors
        self.assertGreaterEqual(data["fdi"]["oh_fdi_sites_total"], 50)

    def test_03_cli_writes_markdown_json_and_csv(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            md_path = os.path.join(tmp, "brief.md")
            js_path = os.path.join(tmp, "metrics.json")
            csv_path = os.path.join(tmp, "rotation.csv")
            rc = fdi.main(["--repo-root", REPO_ROOT, "--out-md", md_path, "--out-json", js_path, "--out-rotation-csv", csv_path])
            self.assertEqual(rc, 0)
            with open(md_path, encoding="utf-8") as f:
                txt = f.read()
            self.assertIn("Foreign Direct Investment", txt)
            self.assertIn("2027-01", txt)
            with open(js_path, encoding="utf-8") as f:
                parsed = json.load(f)
            self.assertIn("fdi", parsed)
            self.assertTrue(os.path.exists(csv_path))


if __name__ == "__main__":
    unittest.main(verbosity=2)
