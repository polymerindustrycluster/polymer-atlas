#!/usr/bin/env python3
"""Offline unit tests for scripts/watch_sec_edgar.py."""

from __future__ import annotations

import json
import os
import sys
import tempfile
import unittest

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO_ROOT, "scripts"))

import watch_sec_edgar as wse  # noqa: E402


class TestWatchSecEdgar(unittest.TestCase):
    def test_01_rejects_software_homonym_collision(self) -> None:
        """Vertex, Inc. (Ohio rubber seals) must NEVER bind to VERX (PA tax software, SIC 7372)."""
        org = {
            "org_id": "ORG-000174",
            "legal_name": "Vertex, Inc.",
            "hq_state": "OH",
            "ultimate_parent_name": "",
        }
        sec_sub = {
            "name": "Vertex, Inc.",
            "sic": "7372",
            "sicDescription": "Services-Prepackaged Software",
            "tickers": ["VERX"],
            "addresses": {"business": {"stateOrCountry": "PA"}},
        }
        verdict, reg, reason = wse.classify_cik_candidate(org, sec_sub, "exact_normalized_legal_name")
        self.assertEqual(verdict, "HOLD_WRONG_INDUSTRY")
        self.assertEqual(reg, "")
        self.assertIn("7372", reason)

    def test_02_rejects_stale_ticker_collision_and_accepts_parent_filer(self) -> None:
        # Stale ticker 'B' (formerly Barnes Group, now Barrick Mining) must be held
        org_stale = {
            "org_id": "ORG-003375",
            "legal_name": "Synventive Molding Solutions, Inc.",
            "hq_state": "MA",
            "ultimate_parent_name": "Barnes Group Inc.",
        }
        sec_barrick = {
            "name": "BARRICK MINING CORP",
            "sic": "1040",
            "tickers": ["B"],
            "addresses": {"business": {"stateOrCountry": ""}},
        }
        verdict, reg, _ = wse.classify_cik_candidate(org_stale, sec_barrick, "exact_ticker:B")
        self.assertEqual(verdict, "HOLD_LOW_BINDING")
        self.assertEqual(reg, "")

        # Wholly-owned subsidiary with confirmed ultimate_parent_name classifies as SEC_CIK_PARENT_FILER
        org_sub = {
            "org_id": "ORG-004247",
            "legal_name": "Lippert Components, Inc.",
            "hq_state": "IN",
            "ultimate_parent_name": "LCI Industries",
        }
        sec_lcii = {
            "name": "LCI INDUSTRIES",
            "sic": "3714",
            "tickers": ["LCII"],
            "addresses": {"business": {"stateOrCountry": "IN"}},
        }
        verdict2, reg2, _ = wse.classify_cik_candidate(org_sub, sec_lcii, "exact_ticker:LCII")
        self.assertEqual(verdict2, "VERIFIED")
        self.assertEqual(reg2, "SEC_CIK_PARENT_FILER")

    def test_03_extracts_8k_material_events_and_routes_lanes(self) -> None:
        org = {
            "org_id": "ORG-000003",
            "legal_name": "The Goodyear Tire & Rubber Company",
            "hq_state": "OH",
            "pic_member": "true",
        }
        sec_sub = {
            "tickers": ["GT"],
            "filings": {
                "recent": {
                    "form": ["8-K", "8-K", "10-Q", "8-K"],
                    "filingDate": ["2026-10-01", "2026-11-15", "2026-11-05", "2026-08-01"],
                    "accessionNumber": ["0000042582-26-000080", "0000042582-26-000095", "0000042582-26-000090", "0000042582-26-000050"],
                    "primaryDocument": ["gt-8k-oct.htm", "gt-8k-nov.htm", "gt-10q.htm", "gt-old.htm"],
                    "items": [["2.05"], ["5.02", "9.01"], [], ["2.05"]],
                }
            },
        }
        ev = wse.extract_8k_events(org, "0000042582", sec_sub, since_date="2026-09-26")
        self.assertEqual(len(ev), 2)
        self.assertEqual(ev[0]["lane"], "atlas_maintenance_lead")
        self.assertIn("2.05:restructuring_plant_exit", ev[0]["signal_tags"])
        self.assertEqual(ev[1]["lane"], "marcom_and_atlas")
        self.assertIn("5.02:leadership_change", ev[1]["signal_tags"])

    def test_04_offline_summary_cli(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            rc = wse.main(["--repo-root", REPO_ROOT, "--out-dir", tmp, "--offline-summary"])
            self.assertEqual(rc, 0)
            with open(os.path.join(tmp, "offline_summary.json"), encoding="utf-8") as f:
                data = json.load(f)
            self.assertGreaterEqual(data["active_orgs_with_sec_cik"], 70)


if __name__ == "__main__":
    unittest.main(verbosity=2)
