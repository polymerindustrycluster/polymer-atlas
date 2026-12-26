#!/usr/bin/env python3
"""Offline unit & reconciliation tests for scripts/build_workforce_brief.py (IDEA D-08)."""

from __future__ import annotations

import os
import shutil
import sys
import tempfile
import unittest

SCRIPTS_DIR = os.path.dirname(os.path.abspath(__file__))
REPO_ROOT = os.path.dirname(SCRIPTS_DIR)
if SCRIPTS_DIR not in sys.path:
    sys.path.insert(0, SCRIPTS_DIR)

import build_workforce_brief as bwb
import regions


def _copy_minimal_repo(dst: str) -> None:
    os.makedirs(os.path.join(dst, "data"), exist_ok=True)
    os.makedirs(os.path.join(dst, "docs", "indicators"), exist_ok=True)
    os.makedirs(os.path.join(dst, "docs", "denominators"), exist_ok=True)
    for rel in (
        "docs/indicators/catalog.csv",
        "docs/denominators/qcew_county_polymer_ohio_pa_2023_2024.csv",
        "docs/denominators/qcew_state_polymer_2023_2024.csv",
        "data/ecosystem.csv",
        "data/organizations_OH.csv",
        "data/sites_OH.csv",
        "data/programs.csv",
        "data/ipeds_completions.csv",
        "data/ipeds_institutions.csv",
        "data/people.csv",
        "data/people_identifiers.csv",
    ):
        shutil.copy2(os.path.join(REPO_ROOT, rel), os.path.join(dst, rel))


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
        pub_emp = sum(r["emp24"] for r in m["county_rows"] if r["emp24"] is not None)
        self.assertEqual(pub_emp, 22696)

    def test_02_ohio_researchers_and_orcid_totals(self) -> None:
        self.assertEqual(bwb.PIC18_COUNTIES, set(regions.PIC18))
        m = bwb.compute_workforce_metrics(REPO_ROOT)
        # Resilient invariants on live data (exact snapshot counts checked below and on fixture)
        self.assertGreaterEqual(m["people_total"], 1600)
        self.assertGreaterEqual(m["people_oh"], 150)
        self.assertEqual(m["people_unmatched_state"], 0)
        self.assertGreaterEqual(m["orcid_count"], 800)
        self.assertGreater(m["orcid_unique_people"], 0)
        self.assertLessEqual(m["orcid_unique_people"], m["orcid_count"])

    def test_03_blank_awards_stay_unknown_and_ipeds_state_rates(self) -> None:
        m = bwb.compute_workforce_metrics(REPO_ROOT)
        self.assertGreaterEqual(m["programs_total"], 250)
        self.assertEqual(
            m["programs_reporting_total"] + m["programs_blank_awards"],
            m["programs_total"],
        )
        self.assertGreater(m["programs_reporting_total"], 0)
        self.assertGreater(m["programs_blank_awards"], 0)
        self.assertEqual(sum(m["prog_by_type"].values()), m["programs_total"])
        self.assertGreaterEqual(len(m["oh_progs"]), 30)
        self.assertIn("degree", m["prog_by_type"])
        self.assertIn("center", m["prog_by_type"])

        by_st = {s["state"]: s for s in m["state_qcew"]}
        self.assertGreaterEqual(m["ipeds_latest_year"], 2023)
        self.assertEqual(m["ipeds_latest_unmapped"], 0)
        # Any state with zero reporting program records must stay None, never 0.
        for s in m["state_qcew"]:
            if s["programs_reporting"] == 0:
                self.assertIsNone(s["latest_awards"], f"{s['state']} leaked 0 for blank completions")
        self.assertGreater(by_st["OH"]["ipeds_awards"] or 0, 0)
        self.assertGreater(by_st["CA"]["ipeds_awards"] or 0, 0)
        self.assertGreater(by_st["TX"]["ipeds_awards"] or 0, 0)
        self.assertGreater(by_st["IN"]["ipeds_awards"] or 0, 0)
        self.assertGreater(by_st["TN"]["ipeds_awards"] or 0, 0)
        self.assertGreater(by_st["OH"]["ipeds_awards_per_10k_jobs"] or 0.0, 0.0)

        # Dated snapshot preserves verified 2026-12-26 figures.
        snap_path = os.path.join(REPO_ROOT, "docs", "reviews", "POLYMER_WORKFORCE_BRIEF_2026-12-26.md")
        with open(snap_path, encoding="utf-8") as f:
            snap = f.read()
        self.assertIn("`40` of `251`", snap)
        self.assertIn("119 degree", snap)
        self.assertIn("66 center", snap)
        self.assertIn("9 lab_facility", snap)
        self.assertIn("`160`", snap)
        self.assertIn("`816`", snap)
        self.assertNotIn("highest-leverage workforce investment", snap)

    def test_04_fails_closed_on_missing_file_column_empty_and_shard_parity(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            _copy_minimal_repo(tmp)
            os.remove(os.path.join(tmp, "data", "people_identifiers.csv"))
            with self.assertRaises(FileNotFoundError):
                bwb.compute_workforce_metrics(tmp)

        with tempfile.TemporaryDirectory() as tmp:
            _copy_minimal_repo(tmp)
            ppl_path = os.path.join(tmp, "data", "people.csv")
            with open(ppl_path, encoding="utf-8") as f:
                lines = f.readlines()
            # Drop institution_org_id column header and verify fail-closed ValueError.
            lines[0] = lines[0].replace("institution_org_id", "renamed_col")
            with open(ppl_path, "w", encoding="utf-8") as f:
                f.writelines(lines)
            with self.assertRaises(ValueError):
                bwb.compute_workforce_metrics(tmp)

        # Header-only (0-row) required CSV must fail closed
        with tempfile.TemporaryDirectory() as tmp:
            _copy_minimal_repo(tmp)
            with open(os.path.join(tmp, "data", "people_identifiers.csv"), "w", encoding="utf-8") as f:
                f.write("person_id,identifier_type,identifier_id\n")
            with self.assertRaisesRegex(ValueError, "empty CSV"):
                bwb.compute_workforce_metrics(tmp)

        # Missing single organization shard relative to evidence_organizations_*.csv fails closed
        with tempfile.TemporaryDirectory() as tmp:
            _copy_minimal_repo(tmp)
            with open(os.path.join(tmp, "data", "evidence_organizations_DE.csv"), "w", encoding="utf-8") as f:
                f.write("evidence_id\nEVD-1\n")
            with self.assertRaisesRegex(FileNotFoundError, "organizations_DE.csv"):
                bwb.compute_workforce_metrics(tmp)

    def test_05_cli_renders_markdown_and_json_and_synthetic_exact_math(self) -> None:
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
            self.assertNotIn("highest-leverage workforce investment", txt)
            self.assertIn("IPEDS 2023 Awards (6-CIP)", txt)
            self.assertTrue(os.path.exists(js_path))

        # Synthetic exact-value regression test (immune to live data additions)
        with tempfile.TemporaryDirectory() as tmp:
            _copy_minimal_repo(tmp)
            with open(os.path.join(tmp, "data", "ecosystem.csv"), "w", encoding="utf-8") as f:
                f.write("org_id,legal_name,state\nECO-1,Akron U,OH\nECO-2,Hoosier U,IN\n")
            with open(os.path.join(tmp, "data", "organizations_OH.csv"), "w", encoding="utf-8") as f:
                f.write("org_id,hq_state\nORG-1,OH\n")
            with open(os.path.join(tmp, "data", "people.csv"), "w", encoding="utf-8") as f:
                f.write("person_id,institution_org_id\nP-1,ECO-1\nP-2,ORG-1\nP-3,ECO-2\n")
            with open(os.path.join(tmp, "data", "people_identifiers.csv"), "w", encoding="utf-8") as f:
                f.write("person_id,identifier_type,identifier_id\nP-1,orcid,0000-0001\nP-3,orcid,0000-0003\n")
            with open(os.path.join(tmp, "data", "programs.csv"), "w", encoding="utf-8") as f:
                f.write(
                    "program_id,institution_org_id,program_name,program_type,cip_code,level,"
                    "latest_completions,completions_year,county,state,status,apprenticeship_registered,employer_custom_training\n"
                    "PR-1,ECO-1,Polymer Sci,degree,14.3201,bachelor,12,2023,Summit,OH,active,,\n"
                    "PR-2,ECO-1,Polymer Ctr,center,unspecified,none,,2023,Summit,OH,active,,\n"
                    "PR-3,ECO-2,Hoosier Lab,lab_facility,unspecified,none,,2023,Marion,IN,active,,\n"
                )
            ms = bwb.compute_workforce_metrics(tmp)
            self.assertEqual(ms["people_total"], 3)
            self.assertEqual(ms["people_oh"], 2)
            self.assertEqual(ms["people_unmatched_state"], 0)
            self.assertEqual(ms["orcid_count"], 2)
            self.assertEqual(ms["programs_total"], 3)
            self.assertEqual(ms["programs_reporting_total"], 1)
            self.assertEqual(ms["programs_blank_awards"], 2)
            self.assertEqual(ms["prog_by_type"], {"center": 1, "degree": 1, "lab_facility": 1})
            by_st = {s["state"]: s for s in ms["state_qcew"]}
            self.assertEqual(by_st["OH"]["latest_awards"], 12)
            self.assertIsNone(by_st["IN"]["latest_awards"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
