#!/usr/bin/env python3
"""Offline unit tests for scripts/scout_openfda_fei.py."""

from __future__ import annotations

import os
import sys
import unittest

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO_ROOT, "scripts"))

import scout_openfda_fei as sof  # noqa: E402


class TestScoutOpenFdaFei(unittest.TestCase):
    def test_01_street_normalization_and_suite_stripping(self) -> None:
        self.assertEqual(sof.norm_street("22901 Millcreek Blvd, Suite 500"), "22901 millcreek blvd")
        self.assertEqual(sof.norm_street("22901 MILLCREEK BOULEVARD STE 500"), "22901 millcreek blvd")
        self.assertEqual(sof.norm_street("3890 Mogadore Industrial Parkway"), "3890 mogadore industrial pkwy")

    def test_02_binds_exact_street_and_diverts_multi_tenant_mismatch(self) -> None:
        sites_with_orgs = [
            (
                {"site_id": "SITE-000082", "org_id": "ORG-000082", "street_address": "11 Brown St.", "city": "Barberton", "county": "Summit", "ring_primary": "1"},
                {"org_id": "ORG-000082", "legal_name": "Merryweather Foam, Inc.", "certifications": "iso_13485"},
            ),
            (
                {"site_id": "SITE-999001", "org_id": "ORG-999001", "street_address": "500 Industrial Park Dr", "city": "Mentor", "county": "Lake", "ring_primary": "1"},
                {"org_id": "ORG-999001", "legal_name": "Buckeye Molding LLC", "certifications": ""},
            ),
        ]
        fda = {
            "3003715548": {
                "fei_number": "3003715548",
                "registration_number": "1521234",
                "fda_name": "MERRYWEATHER FOAM, INC.",
                "owner_operator": "Merryweather Foam, Inc.",
                "address_line_1": "11 BROWN STREET",
                "city": "Barberton",
                "reg_expiry_year": "2026",
                "est_types": {"Manufacture Medical Device"},
                "product_codes": {"IQN"},
                "device_names": ["Support, Patient Position"],
            },
            "3099999999": {
                "fei_number": "3099999999",
                "registration_number": "1599999",
                "fda_name": "UNRELATED BIOTECH TENANT CORP",
                "owner_operator": "Unrelated Holdings",
                "address_line_1": "500 Industrial Park Drive Suite B",
                "city": "Mentor",
                "reg_expiry_year": "2026",
                "est_types": {"Manufacture Medical Device"},
                "product_codes": {"ABC"},
                "device_names": ["Test Device"],
            },
        }
        verified, leads = sof.match_establishments(fda, sites_with_orgs, existing_fei=set())
        self.assertEqual(len(verified), 1)
        self.assertEqual(verified[0]["fda_fei"], "3003715548")
        self.assertEqual(verified[0]["match_basis"], "exact_street_city_and_name")
        # Multi-tenant same-street mismatch must be diverted to leads, NEVER verified
        self.assertEqual(len(leads), 1)
        self.assertEqual(leads[0]["fda_fei"], "3099999999")
        self.assertEqual(leads[0]["match_basis"], "exact_street_city_name_review")


if __name__ == "__main__":
    unittest.main(verbosity=2)
