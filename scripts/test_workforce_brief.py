#!/usr/bin/env python3
"""Offline unit & reconciliation tests for scripts/build_workforce_brief.py (IDEA D-08)."""

from __future__ import annotations

import os
import sys
import tempfile
import unittest

SCRIPTS_DIR = os.path.dirname(os.path.abspath(__file__))
REPO_ROOT = os.path.dirname(SCRIPTS_DIR)
if SCRIPTS_DIR not in sys.path:
    sys.path.insert(0, SCRIPTS_DIR)

import build_workforce_brief as bwb


class TestWorkforceBrief(unittest.TestCase):
    def test_01_pic18_counties_and_disclosure_suppression(self) -> None:
        m = bwb.compute_workforce_metrics(REPO_ROOT)
        self.assertEqual(len(m["county_rows"]), 18)
        by_c = {r["county"]: r for r in m["county_rows"]}
        # Erie and Richland are BLS disclosure-suppressed in QCEW 2024 NAICS 326
        for suppressed in ("Erie", "Richland"):
            self.assertTrue(by_c[suppressed]["suppressed24"])
            self.assertIsNone(by_c[suppressed]["emp24"])
            self.assertIsNone(by_c[suppressed]["pay24"])
        # Published PIC-18 employment matches known canonical denominator (22,696)
        pub_emp = sum(r["emp24"] for r in m["county_rows"] if r["emp24"] is not None)
        self.assertEqual(pub_emp, 22696)

    def test_02_programs_and_state_ratios(self) -> None:
        m = bwb.compute_workforce_metrics(REPO_ROOT)
        self.assertGreaterEqual(m["programs_total"], 250)
        self.assertGreaterEqual(len(m["oh_progs"]), 30)
        by_st = {s["state"]: s for s in m["state_qcew"]}
        self.assertIn("OH", by_st)
        self.assertGreater(by_st["OH"]["emp24"], 40000)
        self.assertGreater(by_st["OH"]["awards_per_10k_jobs"], 0.0)

    def test_03_cli_renders_markdown_and_json(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            md_path = os.path.join(tmp, "brief.md")
            js_path = os.path.join(tmp, "metrics.json")
            rc = bwb.main(["--repo-root", REPO_ROOT, "--out", md_path, "--json-out", js_path])
            self.assertEqual(rc, 0)
            with open(md_path, encoding="utf-8") as f:
                txt = f.read()
            self.assertIn("22,696", txt)
            self.assertIn("CIP 15.0607", txt)
            self.assertIn("Erie", txt)
            self.assertTrue(os.path.exists(js_path))


if __name__ == "__main__":
    unittest.main(verbosity=2)
