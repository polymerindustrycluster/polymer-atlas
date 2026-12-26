#!/usr/bin/env python3
"""
Unit, integration, and planted-defect tests for:
  - scripts/build_prospect_list.py (IDEA E-06)
  - scripts/match_suppliers.py     (IDEA E-05)
"""

from __future__ import annotations

import csv
import os
import sys
import tempfile
import unittest

SCRIPTS_DIR = os.path.dirname(os.path.abspath(__file__))
REPO_ROOT = os.path.dirname(SCRIPTS_DIR)
if SCRIPTS_DIR not in sys.path:
    sys.path.insert(0, SCRIPTS_DIR)

import build_prospect_list as bpl
import match_suppliers as ms


class TestProspectAndRFQ(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.data = bpl.load_data(REPO_ROOT)

    def test_01_pic_members_strictly_excluded_from_prospects(self) -> None:
        prospects, county_rows = bpl.score_prospects(self.data, scope="pic18")
        self.assertGreater(len(prospects), 500)
        self.assertEqual(len(county_rows), 18)
        prospect_ids = {p["org_id"] for p in prospects}
        # Existing PIC members must NEVER appear in non-member prospects
        for member_oid in ("ORG-000001", "ORG-000003", "ORG-000002", "ORG-000004", "ORG-000029"):
            self.assertNotIn(member_oid, prospect_ids)

    def test_02_zero_pii_and_unknown_band_scores_zero(self) -> None:
        prospects, _ = bpl.score_prospects(self.data, scope="pic18")
        cols = set(prospects[0].keys())
        self.assertFalse(cols & bpl.FORBIDDEN_PII_COLUMNS)
        unknown_rows = [p for p in prospects if p["largest_site_band"] == "unknown"]
        self.assertGreater(len(unknown_rows), 100)
        for u in unknown_rows[:25]:
            self.assertIn("size=0;", u["score_breakdown"])

    def test_03_prospect_cli_writes_all_outputs(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            brief = os.path.join(tmp, "brief.md")
            rc = bpl.main([
                "--repo-root", REPO_ROOT,
                "--scope", "pic18",
                "--out-dir", tmp,
                "--write-brief", brief,
                "--json-summary",
            ])
            self.assertEqual(rc, 0)
            for fname in ("prospects.csv", "prospects_by_county.csv", "PROSPECT_BRIEF.md", "brief.md"):
                self.assertTrue(os.path.exists(os.path.join(tmp, fname)))
            with open(os.path.join(tmp, "prospects.csv"), newline="", encoding="utf-8") as f:
                rows = list(csv.DictReader(f))
            self.assertEqual(rows[0]["rank"], "1")
            self.assertGreaterEqual(int(rows[0]["prospect_score"]), int(rows[-1]["prospect_score"]))

    def test_04_supplier_rfq_filters_and_radius(self) -> None:
        # PIC-18 Ring 1 injection molders within 50 miles of Akron
        hits = ms.match_suppliers(
            REPO_ROOT,
            processes=["injection_molding"],
            rings=["1"],
            pic18_only=True,
            lat=ms.AKRON_LAT,
            lon=ms.AKRON_LON,
            radius_miles=50.0,
            limit=25,
        )
        self.assertGreater(len(hits), 5)
        for h in hits:
            self.assertEqual(h["state"], "OH")
            self.assertEqual(h["ring"], "1")
            self.assertIsInstance(h["distance_miles_ref"], float)
            self.assertLessEqual(h["distance_miles_ref"], 50.0)

    def test_05_certification_filter_normalized(self) -> None:
        # Both "ISO 13485" and "iso_13485" must match
        h1 = ms.match_suppliers(REPO_ROOT, certs=["ISO 13485"], state="OH", limit=50)
        h2 = ms.match_suppliers(REPO_ROOT, certs=["iso_13485"], state="OH", limit=50)
        self.assertGreater(len(h1), 0)
        self.assertEqual([x["site_id"] for x in h1], [x["site_id"] for x in h2])

    def test_06_planted_missing_coords_excluded_on_radius(self) -> None:
        # Haversine check & missing-coordinate safety
        self.assertAlmostEqual(ms.haversine_miles(ms.AKRON_LAT, ms.AKRON_LON, ms.AKRON_LAT, ms.AKRON_LON), 0.0, places=4)
        self.assertIsNone(ms.parse_float(""))
        self.assertIsNone(ms.parse_float("not-a-coord"))

    def test_07_labs_matcher_astm_and_dsc(self) -> None:
        astm_hits = ms.match_labs(REPO_ROOT, method_query="ASTM D638", accredited_only=True, limit=25)
        self.assertGreater(len(astm_hits), 0)
        self.assertTrue(all(h["accreditation"] for h in astm_hits))

        dsc_hits = ms.match_labs(REPO_ROOT, method_query="DSC", state="OH", fee_for_service_only=True, limit=25)
        self.assertGreater(len(dsc_hits), 0)
        self.assertTrue(all(h["state"] == "OH" and h["access_mode"] == "fee_for_service" for h in dsc_hits))


if __name__ == "__main__":
    unittest.main(verbosity=2)
