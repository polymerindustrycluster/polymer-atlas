#!/usr/bin/env python3
"""Offline unit & regression tests for scripts/build_fdi_and_freshness_brief.py."""

from __future__ import annotations

import csv
import json
import os
import sys
import tempfile
import unittest

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO_ROOT, "scripts"))

import build_fdi_and_freshness_brief as fdi  # noqa: E402


def _org(
    oid: str,
    legal_name: str,
    hq_country: str = "US",
    ultimate_parent_name: str = "",
    parent_org_id: str = "",
    stock_ticker: str = "",
) -> dict[str, str]:
    return {
        "org_id": oid,
        "legal_name": legal_name,
        "hq_country": hq_country,
        "ultimate_parent_name": ultimate_parent_name,
        "parent_org_id": parent_org_id,
        "stock_ticker": stock_ticker,
    }


class TestFdiAndFreshness(unittest.TestCase):
    def test_01_legal_suffixes_match_at_end_of_string(self) -> None:
        cases = [
            ("Novamont S.p.A.", "IT"),
            ("Example S.r.l.", "IT"),
            ("Example B.V.", "NL_BE_SUFFIX"),
            ("Example N.V.", "NL_BE_SUFFIX"),
            ("Example S.A.", "EU_SA_SUFFIX"),
            ("HEXPOL AB", "SE"),
            ("Shin-Etsu Chemical Co., Ltd.", "EAST_ASIA_SUFFIX"),
            ("NIPPON SHOKUBAI CO., LTD.", "EAST_ASIA_SUFFIX"),
            ("Example GmbH", "DACH_SUFFIX"),
            ("Hauschild GmbH & Co. KG", "DACH_SUFFIX"),
            ("Henkel AG & Co. KGaA", "DACH_SUFFIX"),
            ("Example plc", "UK_IE_SUFFIX"),
            ("Example A/S", "DK"),
        ]
        for parent, expected_code in cases:
            with self.subTest(parent=parent):
                o = _org("T-SFX", "US Sub LLC", ultimate_parent_name=parent)
                res = fdi.classify_ownership(o, {"T-SFX": o})
                self.assertEqual(res["status"], "foreign_detected")
                self.assertEqual(res["country_code"], expected_code)
                self.assertEqual(res["attribution_basis"], "legal_suffix")

        # Parenthetical provinces and start-of-string prefixes must never match legal suffixes.
        non_suffix_cases = [
            "Acme (Calgary, AB)",
            "Acme (Alberta, AB)",
            "AB Plastics Inc.",
            "AG Products LLC",
            "PLC Holdings Inc.",
        ]
        for parent in non_suffix_cases:
            with self.subTest(non_suffix=parent):
                o = _org("T-NSFX", "US Sub LLC", ultimate_parent_name=parent)
                res = fdi.classify_ownership(o, {"T-NSFX": o})
                self.assertNotEqual(res["status"], "foreign_detected")
                self.assertEqual(fdi.infer_fdi_country(o, {"T-NSFX": o}), ("", "", ""))

        # Corporate-name "USA" / "(U.S.A.), Inc." / "United States" must classify as parent_unstated,
        # never as foreign_detected or stated_domestic.
        us_corp_name_cases = [
            ("ORG-004185", "Anderson Development Company", "Mitsui & Co. (U.S.A.), Inc."),
            ("ORG-004203", "Nippon Chemical Texas Inc", "ENEOS USA Inc"),
            ("ORG-003395", "International Mold Steel, Inc.", "Okaya USA"),
            ("ORG-004183", "VPC Foam USA Inc", "VPC Group USA Holdings Corp"),
            ("ORG-001160", "Toledo Molding & Die, Inc.", "JVIS USA LLC"),
            ("ORG-001140", "Tamco Industries", "United States Plastic"),
        ]
        for oid, legal_name, parent in us_corp_name_cases:
            with self.subTest(org_id=oid, parent=parent):
                o = _org(oid, legal_name, ultimate_parent_name=parent)
                res = fdi.classify_ownership(o, {oid: o})
                self.assertEqual(res["status"], "parent_unstated")
                self.assertEqual(res["country_code"], "")

        # Trailing headquarters parentheticals explicitly stating US remain stated_domestic.
        for parent in ("Acme Corp (USA)", "Acme Corp (New Mexico, USA)"):
            with self.subTest(stated_domestic=parent):
                o = _org("T-US-HQ", "Acme Corp", ultimate_parent_name=parent)
                res = fdi.classify_ownership(o, {"T-US-HQ": o})
                self.assertEqual(res["status"], "stated_domestic")
                self.assertEqual(res["country_code"], "US")

    def test_02_country_substring_false_positives_rejected(self) -> None:
        non_foreign_cases = [
            "Acme (New Mexico)",
            "Widgets of New Mexico LLC",
            "Acme (New Jersey)",
            "Acme (Georgia)",
            "Acme (New England)",
            "Acme (New York)",
            "Acme (Paris, TX)",
            "Acme (Poland, OH)",
            "Acme (Brazil, IN)",
            "Acme (China Grove, NC)",
        ]
        for parent in non_foreign_cases:
            with self.subTest(parent=parent):
                o = _org("T-FP", "Acme Corp", ultimate_parent_name=parent)
                res = fdi.classify_ownership(o, {"T-FP": o})
                self.assertNotEqual(res["status"], "foreign_detected")
                self.assertEqual(fdi.infer_fdi_country(o, {"T-FP": o}), ("", "", ""))

        # Genuine explicit country tags must still match.
        positive_cases = [
            ("Acme (Mexico)", "MX"),
            ("Acme (Mexico City, Mexico)", "MX"),
            ("Tigers Polymer Corporation (Osaka, Japan; Tokyo Stock Exchange-listed)", "JP"),
            ("Magris Resources Canada Inc.", "CA"),
            ("China Jushi Co., Ltd.", "CN"),
        ]
        for parent, expected_code in positive_cases:
            with self.subTest(parent=parent):
                o = _org("T-POS", "US Sub LLC", ultimate_parent_name=parent)
                self.assertEqual(fdi.infer_fdi_country(o, {"T-POS": o})[0], expected_code)

        # Explicit US state + USA remains stated_domestic.
        nm_us = _org("T-NM-US", "Acme Corp", ultimate_parent_name="Acme Corp (New Mexico, USA)")
        self.assertEqual(fdi.classify_ownership(nm_us, {"T-NM-US": nm_us})["status"], "stated_domestic")

    def test_03_joint_ventures_and_ambiguous_ownership_separated(self) -> None:
        jv_cases = [
            _org("ORG-004202", "LACC, LLC", ultimate_parent_name="Lotte Chemical USA Corp (50%) and Westlake Corporation (50%) - joint venture; no single ultimate parent"),
            _org("ORG-003851", "Blue Polymers, LLC", ultimate_parent_name="Republic Services, Inc. / Ravago Group (JV parents)"),
            _org("ORG-004037", "BASF TotalEnergies Petrochemicals LLC", ultimate_parent_name="BASF SE / TotalEnergies SE (joint venture)"),
        ]
        for o in jv_cases:
            with self.subTest(org_id=o["org_id"]):
                res = fdi.classify_ownership(o, {o["org_id"]: o})
                self.assertEqual(res["status"], "joint_venture")
                self.assertEqual(fdi.infer_fdi_country(o, {o["org_id"]: o}), ("", "", ""))

        ambiguous_cases = [
            _org("ORG-003920", "LAS Adhesives Inc.", ultimate_parent_name="artimelt AG; Collano AG (represented principals)"),
            _org("ORG-002070", "Systech Environmental Corporation", ultimate_parent_name="Amrize (2025 Holcim North America spin-off; formerly Lafarge)"),
            _org("ORG-003034", "FB Balzanelli USA, Inc.", ultimate_parent_name="FB Balzanelli S.p.A. (Davis-Standard acquisition agreed Oct 2025)"),
        ]
        for o in ambiguous_cases:
            with self.subTest(org_id=o["org_id"]):
                res = fdi.classify_ownership(o, {o["org_id"]: o})
                self.assertEqual(res["status"], "ambiguous_or_unverified")
                self.assertEqual(fdi.infer_fdi_country(o, {o["org_id"]: o}), ("", "", ""))

    def test_04_no_unsourced_hardcoded_company_lookup(self) -> None:
        self.assertFalse(hasattr(fdi, "KNOWN_PARENT_COUNTRIES"))
        uponor = _org("ORG-003232", "Uponor North America (GF Building Flow Solutions Americas)", hq_country="US")
        self.assertEqual(fdi.classify_ownership(uponor, {"ORG-003232": uponor})["status"], "unknown")
        amcor = _org("ORG-002907", "Amcor plc", hq_country="GB")
        amcor_sub = _org("ORG-000665", "Amcor Flexibles North America, Inc.", hq_country="US", parent_org_id="ORG-002907")
        res_sub = fdi.classify_ownership(amcor_sub, {"ORG-002907": amcor, "ORG-000665": amcor_sub})
        self.assertEqual(res_sub["status"], "foreign_detected")
        self.assertEqual(res_sub["country_code"], "GB")
        self.assertEqual(res_sub["attribution_basis"], "parent_org_hq_country")

    def test_05_live_repo_counts_reconcile_and_rotation_discloses_gap(self) -> None:
        data = fdi.analyze_repo(REPO_ROOT)
        f = data["fdi"]
        # Structural invariants on live canonical data (resilient to future data PRs).
        self.assertEqual(sum(f["org_status_counts"].values()), data["active_orgs"])
        self.assertEqual(sum(f["oh_owner_status_counts"].values()), data["oh_owner_orgs"])
        self.assertEqual(sum(f["oh_site_status_counts"].values()), data["oh_active_sites"])
        self.assertGreater(data["oh_owners_no_parent_cols"], 1300)
        self.assertGreater(f["oh_owner_status_counts"]["unknown"], 1300)
        self.assertEqual(sum(f["basis_counts"].values()), f["fdi_active_orgs"])

        # US vs non-US separation and Tier A-C vs Tier U breakouts.
        self.assertEqual(data["active_sites_us"] + data["active_sites_non_us"], data["active_sites_all"])
        self.assertGreater(data["active_sites_us"], 0)
        self.assertEqual(data["active_sites_non_us"], sum(data["active_sites_non_us_by_country"].values()))
        self.assertEqual(
            data["oh_tiers"]["tiers_a_c"],
            data["oh_tiers"]["A"] + data["oh_tiers"]["B"] + data["oh_tiers"]["C"],
        )
        self.assertEqual(data["oh_tiers"]["tiers_a_c"] + data["oh_tiers"]["U"], data["oh_active_sites"])
        self.assertEqual(
            data["pic18_tiers"]["tiers_a_c"],
            data["pic18_tiers"]["A"] + data["pic18_tiers"]["B"] + data["pic18_tiers"]["C"],
        )
        self.assertEqual(data["pic18_tiers"]["tiers_a_c"] + data["pic18_tiers"]["U"], data["pic18_active_sites"])
        self.assertLessEqual(data["pic18_active_sites"], data["oh_active_sites"])

        # Rotation completeness, balance, Q1 priority, and >12m spillover accounting.
        rot = data["freshness"]["rotation_rows"]
        self.assertEqual(len(rot), data["active_orgs"])
        self.assertEqual(len({r["org_id"] for r in rot}), data["active_orgs"])
        summary = data["freshness"]["rotation_summary"]
        self.assertEqual(len(summary), 12)
        counts = [v["total"] for v in summary.values()]
        self.assertLessEqual(max(counts) - min(counts), 2)
        for r in rot:
            if r["cohort"] == "WATCH_OR_MEMBER":
                self.assertIn(r["rotation_month"], ("2027-01", "2027-02", "2027-03"))
        overdue = data["freshness"]["overdue_over_12_months"]
        self.assertEqual(overdue["total"], sum(overdue["by_last_verified_ym"].values()))

    def test_06_fail_closed_and_exact_synthetic_and_snapshot_counts(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(FileNotFoundError):
                fdi.analyze_repo(tmp)

        with tempfile.TemporaryDirectory() as tmp:
            _write_synth_repo(tmp)
            sdata = fdi.analyze_repo(tmp)
            sf = sdata["fdi"]
            self.assertEqual(sdata["active_orgs"], 12)
            self.assertEqual(sdata["active_sites_all"], 9)
            self.assertEqual(sdata["active_sites_us"], 7)
            self.assertEqual(sdata["active_sites_non_us"], 2)
            self.assertEqual(sdata["active_sites_non_us_by_country"], {"CA": 1, "GB": 1})
            self.assertEqual(sdata["oh_active_sites"], 6)
            self.assertEqual(sdata["oh_tiers"], {"A": 2, "B": 1, "C": 1, "U": 2, "tiers_a_c": 4})
            self.assertEqual(sdata["pic18_active_sites"], 4)
            self.assertEqual(sdata["pic18_tiers"], {"A": 2, "B": 1, "C": 0, "U": 1, "tiers_a_c": 3})
            self.assertEqual(sf["org_status_counts"], {
                "ambiguous_or_unverified": 1,
                "foreign_detected": 3,
                "joint_venture": 1,
                "parent_unstated": 2,
                "stated_domestic": 1,
                "unknown": 4,
            })
            self.assertEqual(sf["oh_site_status_counts"], {
                "foreign_detected": 2,
                "non_active_or_missing_org": 1,
                "parent_unstated": 1,
                "stated_domestic": 1,
                "unknown": 1,
            })
            self.assertEqual(sdata["freshness"]["overdue_over_12_months"], {
                "total": 2,
                "by_last_verified_ym": {"2026-10": 1, "2026-11": 1},
            })

        # Verify committed dated snapshot retains exact 2026-12-26 figures.
        snapshot = os.path.join(REPO_ROOT, "docs", "reviews", "OHIO_FDI_AND_FRESHNESS_BRIEF_2026-12-26.md")
        with open(snapshot, encoding="utf-8") as fh:
            snap_txt = fh.read()
        self.assertNotIn("7.4%` of Ohio", snap_txt)
        for expected in (
            "`6,835` US [`country=US`] + `8` non-US",
            "`1,483` Tiers A–C [A:381, B:523, C:579] + `388` Tier U",
            "`877` Tiers A–C [A:238, B:318, C:321] + `165` Tier U",
            "| Detected foreign-owned (`foreign_detected`) | 288 | 52 | 75 |",
            "| Stated domestic (`stated_domestic`, explicit trailing US parent tag) | 0 | 0 | 0 |",
            "| Parent recorded, country unstated (`parent_unstated`) | 651 | 216 | 295 |",
            "**`519` active organizations**",
        ):
            self.assertIn(expected, snap_txt)

    def test_07_cli_writes_outputs_and_check_passes(self) -> None:
        live = fdi.analyze_repo(REPO_ROOT)
        with tempfile.TemporaryDirectory() as tmp:
            md_path = os.path.join(tmp, "brief.md")
            js_path = os.path.join(tmp, "metrics.json")
            csv_path = os.path.join(tmp, "rotation.csv")
            rc = fdi.main(["--repo-root", REPO_ROOT, "--out-md", md_path, "--out-json", js_path, "--out-rotation-csv", csv_path])
            self.assertEqual(rc, 0)
            with open(md_path, encoding="utf-8") as f:
                txt = f.read()
            self.assertNotIn("7.4%` of Ohio", txt)
            self.assertIn(f"`{live['active_sites_us']:,}` US", txt)
            self.assertIn("Tier U", txt)
            self.assertIn(f"**`{live['freshness']['overdue_over_12_months']['total']}` active organizations**", txt)
            self.assertEqual(fdi.main(["--repo-root", REPO_ROOT, "--out-md", md_path, "--check"]), 0)
            with open(md_path, "a", encoding="utf-8") as f:
                f.write("drift\n")
            self.assertEqual(fdi.main(["--repo-root", REPO_ROOT, "--out-md", md_path, "--check"]), 1)
            with open(js_path, encoding="utf-8") as f:
                parsed = json.load(f)
            self.assertIn("fdi", parsed)
            self.assertTrue(os.path.exists(csv_path))


def _write_synth_repo(repo_root: str) -> None:
    data_dir = os.path.join(repo_root, "data")
    os.makedirs(data_dir, exist_ok=True)
    org_cols = [
        "org_id", "legal_name", "status", "hq_country", "hq_state",
        "parent_org_id", "ultimate_parent_name", "stock_ticker",
        "verification_tier", "last_verified", "monitor_watch", "pic_member",
    ]
    org_rows = [
        {"org_id": "O-01", "legal_name": "Euro Parent plc", "status": "active", "hq_country": "GB", "hq_state": "",
         "parent_org_id": "", "ultimate_parent_name": "", "stock_ticker": "", "verification_tier": "A",
         "last_verified": "2026-10-15", "monitor_watch": "true", "pic_member": "true"},
        {"org_id": "O-02", "legal_name": "Euro Sub OH", "status": "active", "hq_country": "US", "hq_state": "OH",
         "parent_org_id": "O-01", "ultimate_parent_name": "", "stock_ticker": "", "verification_tier": "A",
         "last_verified": "2026-10-15", "monitor_watch": "false", "pic_member": "false"},
        {"org_id": "O-03", "legal_name": "Nippon Sub", "status": "active", "hq_country": "US", "hq_state": "OH",
         "parent_org_id": "", "ultimate_parent_name": "NIPPON SHOKUBAI CO., LTD.", "stock_ticker": "",
         "verification_tier": "B", "last_verified": "2026-10-15", "monitor_watch": "false", "pic_member": "false"},
        {"org_id": "O-04", "legal_name": "US Trailing HQ", "status": "active", "hq_country": "US", "hq_state": "OH",
         "parent_org_id": "", "ultimate_parent_name": "Acme Corp (New Mexico, USA)", "stock_ticker": "",
         "verification_tier": "C", "last_verified": "2026-10-15", "monitor_watch": "false", "pic_member": "false"},
        {"org_id": "O-05", "legal_name": "Mitsui Sub", "status": "active", "hq_country": "US", "hq_state": "OH",
         "parent_org_id": "", "ultimate_parent_name": "Mitsui & Co. (U.S.A.), Inc.", "stock_ticker": "",
         "verification_tier": "U", "last_verified": "2026-10-15", "monitor_watch": "false", "pic_member": "false"},
        {"org_id": "O-06", "legal_name": "Eneos Sub", "status": "active", "hq_country": "US", "hq_state": "TX",
         "parent_org_id": "", "ultimate_parent_name": "ENEOS USA Inc", "stock_ticker": "",
         "verification_tier": "A", "last_verified": "2026-12-01", "monitor_watch": "false", "pic_member": "false"},
        {"org_id": "O-07", "legal_name": "JV Co", "status": "active", "hq_country": "US", "hq_state": "TX",
         "parent_org_id": "", "ultimate_parent_name": "Alpha (50%) / Beta (50%) joint venture", "stock_ticker": "",
         "verification_tier": "B", "last_verified": "2026-12-01", "monitor_watch": "false", "pic_member": "false"},
        {"org_id": "O-08", "legal_name": "Ambig Co", "status": "active", "hq_country": "US", "hq_state": "TX",
         "parent_org_id": "", "ultimate_parent_name": "Foo AG; Bar AG (represented principals)", "stock_ticker": "",
         "verification_tier": "B", "last_verified": "2026-12-01", "monitor_watch": "false", "pic_member": "false"},
        {"org_id": "O-09", "legal_name": "Unknown OH", "status": "active", "hq_country": "US", "hq_state": "OH",
         "parent_org_id": "", "ultimate_parent_name": "", "stock_ticker": "", "verification_tier": "U",
         "last_verified": "2026-12-01", "monitor_watch": "false", "pic_member": "false"},
        {"org_id": "O-10", "legal_name": "National 1", "status": "active", "hq_country": "US", "hq_state": "CA",
         "parent_org_id": "", "ultimate_parent_name": "", "stock_ticker": "", "verification_tier": "C",
         "last_verified": "2026-12-01", "monitor_watch": "false", "pic_member": "false"},
        {"org_id": "O-11", "legal_name": "National Overdue Oct", "status": "active", "hq_country": "US", "hq_state": "CA",
         "parent_org_id": "", "ultimate_parent_name": "", "stock_ticker": "", "verification_tier": "U",
         "last_verified": "2026-10-01", "monitor_watch": "false", "pic_member": "false"},
        {"org_id": "O-12", "legal_name": "National Overdue Nov", "status": "active", "hq_country": "US", "hq_state": "CA",
         "parent_org_id": "", "ultimate_parent_name": "", "stock_ticker": "", "verification_tier": "U",
         "last_verified": "2026-11-01", "monitor_watch": "false", "pic_member": "false"},
        {"org_id": "O-13", "legal_name": "Acquired Owner", "status": "acquired", "hq_country": "US", "hq_state": "OH",
         "parent_org_id": "", "ultimate_parent_name": "", "stock_ticker": "", "verification_tier": "A",
         "last_verified": "2026-10-01", "monitor_watch": "false", "pic_member": "false"},
    ]
    with open(os.path.join(data_dir, "organizations_OH.csv"), "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=org_cols)
        w.writeheader()
        w.writerows(org_rows)

    site_cols = [
        "site_id", "org_id", "operating_status", "country", "state",
        "county", "verification_tier", "last_verified",
    ]
    site_rows = [
        {"site_id": "S-01", "org_id": "O-02", "operating_status": "active", "country": "US", "state": "OH", "county": "Summit", "verification_tier": "A", "last_verified": "2026-10-15"},
        {"site_id": "S-02", "org_id": "O-03", "operating_status": "active", "country": "US", "state": "OH", "county": "Cuyahoga", "verification_tier": "B", "last_verified": "2026-10-15"},
        {"site_id": "S-03", "org_id": "O-04", "operating_status": "active", "country": "US", "state": "OH", "county": "Franklin", "verification_tier": "C", "last_verified": "2026-10-15"},
        {"site_id": "S-04", "org_id": "O-05", "operating_status": "active", "country": "US", "state": "OH", "county": "Summit", "verification_tier": "U", "last_verified": "2026-10-15"},
        {"site_id": "S-05", "org_id": "O-09", "operating_status": "active", "country": "US", "state": "OH", "county": "Hamilton", "verification_tier": "U", "last_verified": "2026-10-15"},
        {"site_id": "S-06", "org_id": "O-13", "operating_status": "active", "country": "US", "state": "OH", "county": "Summit", "verification_tier": "A", "last_verified": "2026-10-15"},
        {"site_id": "S-07", "org_id": "O-06", "operating_status": "active", "country": "US", "state": "TX", "county": "Harris", "verification_tier": "A", "last_verified": "2026-10-15"},
        {"site_id": "S-08", "org_id": "O-01", "operating_status": "active", "country": "CA", "state": "ON", "county": "", "verification_tier": "A", "last_verified": "2026-10-15"},
        {"site_id": "S-09", "org_id": "O-01", "operating_status": "active", "country": "GB", "state": "", "county": "", "verification_tier": "A", "last_verified": "2026-10-15"},
        {"site_id": "S-10", "org_id": "O-09", "operating_status": "closed", "country": "US", "state": "OH", "county": "Summit", "verification_tier": "A", "last_verified": "2026-10-15"},
    ]
    with open(os.path.join(data_dir, "sites_OH.csv"), "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=site_cols)
        w.writeheader()
        w.writerows(site_rows)

    with open(os.path.join(data_dir, "members.csv"), "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=["org_id"])
        w.writeheader()
        w.writerow({"org_id": "O-01"})


if __name__ == "__main__":
    unittest.main(verbosity=2)
