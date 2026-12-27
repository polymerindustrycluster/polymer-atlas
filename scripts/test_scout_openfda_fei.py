#!/usr/bin/env python3
"""Offline unit tests for scripts/scout_openfda_fei.py."""

from __future__ import annotations

import io
import json
import os
import sys
import unittest
import urllib.error
from unittest import mock

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO_ROOT, "scripts"))

import scout_openfda_fei as sof  # noqa: E402


def _est(
    fei: str,
    name: str,
    street: str,
    city: str,
    owner: str | None = None,
) -> dict[str, object]:
    return {
        "fei_number": fei,
        "registration_number": fei,
        "fda_name": name,
        "owner_operator": name if owner is None else owner,
        "address_line_1": street,
        "city": city,
        "reg_expiry_year": "2026",
        "est_types": {"Manufacture Medical Device"},
        "product_codes": {"ABC"},
        "device_names": ["Test Device"],
    }


class TestScoutOpenFdaFei(unittest.TestCase):
    def test_01_street_normalization_and_suite_stripping(self) -> None:
        self.assertEqual(sof.norm_street("22901 Millcreek Blvd, Suite 500"), "22901 millcreek blvd")
        self.assertEqual(sof.norm_street("22901 MILLCREEK BOULEVARD STE 500"), "22901 millcreek blvd")
        self.assertEqual(sof.norm_street("3890 Mogadore Industrial Parkway"), "3890 mogadore industrial pkwy")
        self.assertTrue(sof.streets_match("3890 Mogadore Industrial Parkway", "3890 MOGADORE INDUSTRIAL PRKWY"))
        self.assertFalse(sof.streets_match("7893 Enterprise Dr", "7893 Other Street"))
        self.assertFalse(sof.streets_match("1 American Road, Ste 1250", "1 American Way"))
        self.assertFalse(sof.streets_match("100 Main St Ste A", "100 Main St Ste B"))
        self.assertFalse(sof.streets_match("PO Box 123", "PO Box 123"))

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
            "3003715548": _est("3003715548", "MERRYWEATHER FOAM, INC.", "11 BROWN STREET", "Barberton"),
            "3099999999": _est("3099999999", "UNRELATED BIOTECH TENANT CORP", "500 Industrial Park Drive Suite B", "Mentor", "Unrelated Holdings"),
        }
        verified, leads = sof.match_establishments(fda, sites_with_orgs, existing_fei=set())
        self.assertEqual(len(verified), 1)
        self.assertEqual(verified[0]["fda_fei"], "3003715548")
        self.assertEqual(verified[0]["match_basis"], "exact_street_city_and_name")
        self.assertEqual(verified[0]["name_overlap"], "1.00")
        self.assertEqual(len(leads), 1)
        self.assertEqual(leads[0]["fda_fei"], "3099999999")
        self.assertEqual(leads[0]["match_basis"], "exact_street_city_name_review")

    def test_03_rejects_contradictory_street_even_with_matching_number(self) -> None:
        sites_with_orgs = [
            (
                {"site_id": "SITE-001617", "org_id": "ORG-001551", "street_address": "7893 Enterprise Dr", "city": "Mentor", "county": "Lake", "ring_primary": "4"},
                {"org_id": "ORG-001551", "legal_name": "Volk Optical Inc.", "certifications": ""},
            ),
            (
                {"site_id": "SITE-001573", "org_id": "ORG-001509", "street_address": "1 American Road, Ste 1250", "city": "Brooklyn", "county": "Cuyahoga", "ring_primary": "4"},
                {"org_id": "ORG-001509", "legal_name": "Health-Mor, Inc", "certifications": ""},
            ),
        ]
        fda = {
            "1000122772": _est("1000122772", "VOLK OPTICAL INC.", "7893 Other Street", "Mentor"),
            "3003007759": _est("3003007759", "Health-Mor, Inc", "1 American Way", "Brooklyn"),
        }
        verified, leads = sof.match_establishments(fda, sites_with_orgs, existing_fei=set())
        self.assertEqual(verified, [])
        self.assertEqual(len(leads), 2)
        self.assertTrue(all(r["match_basis"] == "exact_name_city_street_conflict" for r in leads))

    def test_04_holds_distinct_operators_sharing_one_brand_word(self) -> None:
        self.assertEqual(sof.norm_name("Tosoh USA, Inc."), "tosoh usa")
        self.assertEqual(sof.norm_name("Tosoh Bioscience, Inc."), "tosoh bioscience")
        self.assertFalse(sof.exact_operator_match("Tosoh USA, Inc.", "TOSOH BIOSCIENCE, INC.", "TOSOH BIOSCIENCE"))
        self.assertAlmostEqual(sof.name_overlap("Tosoh USA, Inc.", "TOSOH BIOSCIENCE, INC.", "TOSOH BIOSCIENCE"), 1 / 3, places=2)
        sites_with_orgs = [
            (
                {"site_id": "SITE-003583", "org_id": "ORG-003142", "street_address": "3600 Gantz Road", "city": "Grove City", "county": "Franklin", "ring_primary": "2"},
                {"org_id": "ORG-003142", "legal_name": "Tosoh USA, Inc.", "certifications": ""},
            ),
        ]
        fda = {"3005529799": _est("3005529799", "TOSOH BIOSCIENCE, INC.", "3600 Gantz Rd", "Grove City", "TOSOH BIOSCIENCE")}
        verified, leads = sof.match_establishments(fda, sites_with_orgs, existing_fei=set())
        self.assertEqual(verified, [])
        self.assertEqual(len(leads), 1)
        self.assertEqual(leads[0]["match_basis"], "exact_street_city_name_review")
        self.assertEqual(leads[0]["name_overlap"], "0.33")

    def test_05_holds_ambiguous_multi_owner_and_existing_other_org_fei(self) -> None:
        sites_with_orgs = [
            (
                {"site_id": "SITE-900001", "org_id": "ORG-900001", "street_address": "100 Main St", "city": "Akron", "county": "Summit", "ring_primary": "1"},
                {"org_id": "ORG-900001", "legal_name": "Alpha Mold LLC", "certifications": ""},
            ),
            (
                {"site_id": "SITE-900002", "org_id": "ORG-900002", "street_address": "100 Main St", "city": "Akron", "county": "Summit", "ring_primary": "1"},
                {"org_id": "ORG-900002", "legal_name": "Alpha Mold LLC", "certifications": ""},
            ),
            (
                {"site_id": "SITE-900003", "org_id": "ORG-900003", "street_address": "200 Oak Ave", "city": "Akron", "county": "Summit", "ring_primary": "1"},
                {"org_id": "ORG-900003", "legal_name": "Beta Plastics LLC", "certifications": ""},
            ),
        ]
        fda = {
            "3000000001": _est("3000000001", "ALPHA MOLD LLC", "100 Main Street", "Akron"),
            "3000000002": _est("3000000002", "BETA PLASTICS LLC", "200 Oak Ave", "Akron"),
        }
        verified, leads = sof.match_establishments(fda, sites_with_orgs, existing_fei={("ORG-999999", "3000000002")})
        self.assertEqual(verified, [])
        bases = {r["fda_fei"]: r["match_basis"] for r in leads}
        self.assertEqual(bases["3000000001"], "ambiguous_multi_site_fei_review")
        self.assertEqual(bases["3000000002"], "fei_already_linked_other_org")

    def test_06_fetch_fails_closed_on_http_error_and_skip_cap(self) -> None:
        http_err = urllib.error.HTTPError("https://api.fda.gov/test", 500, "err", hdrs=None, fp=None)  # type: ignore[arg-type]
        with mock.patch("urllib.request.urlopen", side_effect=http_err):
            with self.assertRaisesRegex(RuntimeError, "HTTP 500"):
                sof.fetch_state_fda_feis("OH", delay=0.0)

        page = {
            "meta": {"results": {"total": 2}},
            "results": [{"registration": {"fei_number": "3000000001", "state_code": "OH"}}],
        }

        class _FakeResp(io.BytesIO):
            def __enter__(self) -> "_FakeResp":
                return self

            def __exit__(self, *args: object) -> None:
                self.close()

        with mock.patch("urllib.request.urlopen", return_value=_FakeResp(json.dumps(page).encode("utf-8"))):
            with self.assertRaisesRegex(RuntimeError, "capped"):
                sof.fetch_state_fda_feis("OH", delay=0.0, max_skip=1)

        empty_after_one = [
            _FakeResp(json.dumps(page).encode("utf-8")),
            _FakeResp(json.dumps({"meta": {"results": {"total": 2}}, "results": []}).encode("utf-8")),
        ]
        with mock.patch("urllib.request.urlopen", side_effect=empty_after_one):
            with self.assertRaisesRegex(RuntimeError, "incomplete"):
                sof.fetch_state_fda_feis("OH", delay=0.0)

    def test_07_dba_and_prkwy_valid_controls_still_match(self) -> None:
        sites_with_orgs = [
            (
                {"site_id": "SITE-001396", "org_id": "ORG-000176", "street_address": "3890 Mogadore Industrial Parkway", "city": "Mogadore", "county": "Summit", "ring_primary": "1"},
                {"org_id": "ORG-000176", "legal_name": "Kent Elastomer Products", "certifications": ""},
            ),
            (
                {"site_id": "SITE-000858", "org_id": "ORG-000794", "street_address": "900 DIMCO WAY", "city": "Centerville", "county": "Montgomery", "ring_primary": "1"},
                {"org_id": "ORG-000794", "legal_name": "DimcoGray Company", "certifications": ""},
            ),
        ]
        fda = {
            "3004995608": _est("3004995608", "KENT ELASTOMER PRODUCTS, INC", "3890 MOGADORE INDUSTRIAL PRKWY", "MOGADORE"),
            "3007428065": _est("3007428065", "DIMCOGRAY CORP. DBA DG MEDICAL", "900 Dimco Way", "Centerville"),
        }
        verified, leads = sof.match_establishments(fda, sites_with_orgs, existing_fei=set())
        self.assertEqual(len(verified), 2)
        self.assertEqual(leads, [])
        self.assertTrue(all(r["match_basis"] == "exact_street_city_and_name" for r in verified))
        self.assertTrue(all(r["name_overlap"] == "1.00" for r in verified))


if __name__ == "__main__":
    unittest.main(verbosity=2)
