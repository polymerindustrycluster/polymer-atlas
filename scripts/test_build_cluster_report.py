#!/usr/bin/env python3
"""Unit and planted-defect tests for scripts/build_cluster_report.py (IDEA E-09).

Run from repo root:
  python3 -m unittest -v scripts/test_build_cluster_report.py
"""
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import build_cluster_report as bcr  # noqa: E402
import regions  # noqa: E402

EMAIL_RE = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")

MINIMAL_TABLES = {
    "ecosystem.csv": "org_id\nECO-1\n",
    "people.csv": "person_id,status\nPERSON-1,\n",
    "programs.csv": "program_id\nPROG-1\n",
    "equipment.csv": "equipment_id,host_org_id,access_mode\nEQP-1,ORG-000001,fee_for_service\n",
    "test_methods.csv": "method_id\nTM-1\n",
    "lab_test_offerings.csv": "offering_id,host_org_id,access_mode,withdrawn_date\nLTO-1,ORG-000001,fee_for_service,\n",
    "lab_accreditations.csv": "accred_id,withdrawn_date\nLAC-1,\n",
    "accreditation_scope_methods.csv": "scope_method_id\nLSM-1\n",
    "registry_links.csv": "link_id\nRL-1\n",
    "archive_links.csv": "archive_id\nAL-1\n",
    "value_basis.csv": "basis\nstated\n",
    "events.csv": "event_id\nEVT-1\n",
    "event_participation.csv": "participation_id\nEVP-1\n",
    "ipeds_completions.csv": "year,awards\n2023,12\n",
    "ipeds_institutions.csv": "unitid\n100001\n",
    "evidence_ecosystem.csv": "evidence_id,source_class\nEVD-1,own_site\n",
    "evidence_people.csv": "evidence_id,source_class\nEVD-2,own_site\n",
    "evidence_programs.csv": "evidence_id,source_class\nEVD-3,own_site\n",
    "evidence_organizations_OH.csv": "evidence_id,source_class\nEVD-4,own_site\n",
    "evidence_sites_OH.csv": "evidence_id,source_class\nEVD-5,own_site\n",
}


def _make_minimal_repo(root: Path, *, gdp_year: str = "2026") -> None:
    (root / "data").mkdir(parents=True)
    (root / "docs" / "denominators").mkdir(parents=True)
    (root / "docs" / "indicators").mkdir(parents=True)
    (root / "data" / "organizations_OH.csv").write_text(
        "org_id,legal_name,ring_primary,status,verification_tier\n"
        "ORG-000001,Acme Polymer,1,active,A\n",
        encoding="utf-8",
    )
    (root / "data" / "sites_OH.csv").write_text(
        "site_id,org_id,state,county,naics_primary,naics_primary_source_type,ring_primary,operating_status,verification_tier,processes,materials,markets_served,employee_band_site\n"
        "SITE-000001,ORG-000001,OH,Summit,326199,researcher_inferred,,active,A,injection_molding,polypropylene_pp,automotive_unspecified,50-99\n",
        encoding="utf-8",
    )
    for name, content in MINIMAL_TABLES.items():
        (root / "data" / name).write_text(content, encoding="utf-8")

    qcew_county_rows = ["year,industry_code,own_code,area_title,annual_avg_estabs,annual_avg_emplvl,avg_annual_pay"]
    for county in regions.PIC18:
        qcew_county_rows.append(f"2024,326,5,\"{county} County, Ohio\",10,100,60000")
    (root / "docs" / "denominators" / "qcew_county_polymer_ohio_pa_2023_2024.csv").write_text(
        "\n".join(qcew_county_rows) + "\n", encoding="utf-8"
    )
    (root / "docs" / "denominators" / "qcew_state_polymer_2023_2024.csv").write_text(
        "year,industry_code,own_code,area_title,annual_avg_estabs,annual_avg_emplvl\n"
        "2024,326,5,U.S. TOTAL,1000,50000\n"
        "2024,326,5,Ohio -- Statewide,500,25000\n",
        encoding="utf-8",
    )
    (root / "docs" / "denominators" / "cbp_size_classes_polymer.csv").write_text(
        "geo_level,geo_usps,geo_name,size_code,naics,county_context_status,estab,employment\n"
        "county,OH,Summit County,all,3252,published,1,10\n"
        "county,OH,Summit County,all,3261,published,2,20\n"
        "county,OH,Summit County,all,3262,published,3,30\n",
        encoding="utf-8",
    )
    (root / "docs" / "denominators" / "cfs_ohio_shipments_2022.csv").write_text(
        "domain,metric,value,estimate_cv_pct\n"
        "Ohio origin including exports,value,1000000000,5.0\n"
        "Ohio origin including exports,weight,1000000,6.0\n",
        encoding="utf-8",
    )
    ind_rows = ["series_id,title,geo,latest_date,latest_value,units,source"]
    for sid in bcr.WANTED_INDICATORS:
        val = "1000" if sid == "SAGDP2-33@00000" else ("100" if sid == "SAGDP2-33@39000" else "10")
        ind_rows.append(f"{sid},Series {sid},US,{gdp_year}-01-01,{val},Units,SRC")
    (root / "docs" / "indicators" / "catalog.csv").write_text(
        "\n".join(ind_rows) + "\n", encoding="utf-8"
    )


def _copy_cli_sandbox(dst: Path) -> None:
    shutil.copytree(ROOT / "data", dst / "data")
    shutil.copytree(ROOT / "docs", dst / "docs")
    shutil.copytree(ROOT / "scripts", dst / "scripts")


class TestBuildClusterReport(unittest.TestCase):
    parallel_safe = True

    def test_live_report_structure_honesty_and_privacy(self):
        md = bcr.build_report(ROOT, report_date="2026-12-25")
        for heading in (
            "## 1. Executive Snapshot",
            "## 2. Northeast Ohio (PIC-18) County Profile",
            "## 3. National Footprint vs BLS QCEW 2024",
            "## 4. Macro Economic Pulse",
            "## 5. Capabilities, Markets & Establishment Size Profile",
            "## 6. Testing Infrastructure, Equipment & Academic Talent Layer",
            "## 7. Evidence, Archive & Provenance Health",
        ):
            self.assertIn(heading, md)
        for county in regions.PIC18:
            self.assertIn(f"| {county} |", md)
        # Mandatory AGENTS.md §7 honesty caveats
        self.assertIn("not matched-facility coverage", md)
        self.assertIn("never read as zero", md)
        # Capability fill/blank counts disclosed for national and PIC-18 (resilient to live data growth)
        self.assertRegex(md, r"\| `processes` \| [\d,]+ of [\d,]+ filled \(\d+\.\d+%\); [\d,]+ blank \| [\d,]+ of [\d,]+ filled \(\d+\.\d+%\); [\d,]+ blank \|")
        self.assertRegex(md, r"\| `materials` \| [\d,]+ of [\d,]+ filled \(\d+\.\d+%\); [\d,]+ blank \| [\d,]+ of [\d,]+ filled \(\d+\.\d+%\); [\d,]+ blank \|")
        self.assertRegex(md, r"\| `markets_served` \| [\d,]+ of [\d,]+ filled \(\d+\.\d+%\); [\d,]+ blank \| [\d,]+ of [\d,]+ filled \(\d+\.\d+%\); [\d,]+ blank \|")
        self.assertRegex(md, r"Top Markets \(All; [\d,]+ of [\d,]+ filled; [\d,]+ blank\)")
        self.assertRegex(md, r"Top Markets \(PIC-18; [\d,]+ of [\d,]+ filled; [\d,]+ blank\)")
        # Section 2 NAICS source basis, ring inheritance, and people status honesty
        self.assertRegex(md, r"NAICS source basis for the [\d,]+ PIC-18 `326\*` sites")
        self.assertRegex(md, r"\*\*[\d,]+ of [\d,]+\*\* \(\d+\.\d+%\) are `researcher_inferred`")
        self.assertRegex(md, r"Ring inheritance \(blank site `ring_primary`\):\*\* \*\*[\d,]+\*\* of [\d,]+ PIC-18, \*\*[\d,]+\*\* of [\d,]+ Ohio, and \*\*[\d,]+\*\* of [\d,]+")
        self.assertRegex(md, r"non-deceased rows \(`[\d,]+` total: `[\d,]+` `status=active`, `[\d,]+` blank `status`, `[\d,]+` `status=deceased`\)")
        self.assertNotIn("incl. deceased", md)
        # IPEDS awards sum must be > 0 (not misreading column name)
        self.assertNotIn("CIPs = `0`", md)
        # Canonical EMPLOYEE_BANDS populated (not miskeyed)
        self.assertIn("| `10-49` |", md)
        self.assertIn("**Total active A–C sites**", md)
        # Privacy (AGENTS.md §6): zero email addresses in generated public report
        self.assertEqual(EMAIL_RE.findall(md), [])

    def test_committed_snapshot_exists_and_clean(self):
        snap = ROOT / "docs" / "reviews" / "STATE_OF_THE_CLUSTER_2026-12-25.md"
        self.assertTrue(snap.is_file())
        txt = snap.read_text(encoding="utf-8")
        self.assertIn("# State of the Polymer Cluster — 2026-12-25", txt)
        # Dated 2026-12-25 snapshot exact disclosure checks (immutable snapshot, not live data)
        self.assertIn("410 of 6,455 filled (6.4%); 6,045 blank", txt)
        self.assertIn("182 of 877 filled (20.8%); 695 blank", txt)
        self.assertIn("Top Markets (All; 410 of 6,455 filled; 6,045 blank)", txt)
        self.assertIn("Top Markets (PIC-18; 182 of 877 filled; 695 blank)", txt)
        self.assertIn("NAICS source basis for the 453 PIC-18 `326*` sites", txt)
        self.assertIn("**394 of 453**", txt)
        self.assertIn("Ring inheritance (blank site `ring_primary`):** **18** of 877 PIC-18, **26** of 1,483 Ohio, and **181** of 6,455", txt)
        self.assertIn("non-deceased rows (`1,614` total: `0` `status=active`, `1,614` blank `status`, `0` `status=deceased`)", txt)
        self.assertNotIn("incl. deceased", txt)
        self.assertEqual(EMAIL_RE.findall(txt), [])

    def test_dynamic_computation_and_planted_tamper_rejected(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            _make_minimal_repo(root, gdp_year="2026")
            md1 = bcr.build_report(root, report_date="2026-12-25")
            self.assertIn("| Summit | 1 | 1 |", md1)
            self.assertIn("| `50-99` | 1 | 1 |", md1)
            self.assertIn("(2026 BEA SAGDP2):** **10.00%**", md1)
            self.assertIn("1 of 1 filled (100.0%); 0 blank", md1)
            self.assertIn("**1** of 1 PIC-18, **1** of 1 Ohio, and **1** of 1", md1)
            self.assertIn("**1 of 1** (100.0%) are `researcher_inferred` (1) or `directory_assigned` (0)", md1)

            # Adding a second site with blank capabilities updates counts and fill disclosure
            (root / "data" / "sites_OH.csv").write_text(
                "site_id,org_id,state,county,naics_primary,naics_primary_source_type,ring_primary,operating_status,verification_tier,processes,materials,markets_served,employee_band_site\n"
                "SITE-000001,ORG-000001,OH,Summit,326199,researcher_inferred,,active,A,injection_molding,polypropylene_pp,automotive_unspecified,50-99\n"
                "SITE-000002,ORG-000001,OH,Summit,326199,government_filing,1,active,B,,,,\n",
                encoding="utf-8",
            )
            md2 = bcr.build_report(root, report_date="2026-12-25")
            self.assertIn("| Summit | 2 | 2 |", md2)
            self.assertIn("1 of 2 filled (50.0%); 1 blank", md2)
            self.assertNotEqual(md1, md2)

            # Planted defect: CLI --check must reject a tampered report file
            tampered_p = root / "tampered.md"
            live_md = bcr.build_report(ROOT, report_date="2026-12-25")
            tampered_p.write_text(live_md.replace("Summit", "Summit-TAMPERED", 1), encoding="utf-8")
            proc = subprocess.run(
                [sys.executable, str(ROOT / "scripts" / "build_cluster_report.py"),
                 "--date", "2026-12-25", "--check", str(tampered_p)],
                capture_output=True, text=True,
            )
            self.assertNotEqual(proc.returncode, 0)
            self.assertIn("CHECK FAILED", proc.stderr)

    def test_missing_and_empty_inputs_fail_explicitly(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            _make_minimal_repo(root)

            # Missing required CSV (data/people.csv)
            (root / "data" / "people.csv").unlink()
            with self.assertRaisesRegex(FileNotFoundError, "people.csv"):
                bcr.build_report(root, report_date="2026-12-25")

            # Empty required CSV (header only)
            (root / "data" / "people.csv").write_text("person_id,status\n", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "empty CSV"):
                bcr.build_report(root, report_date="2026-12-25")
            (root / "data" / "people.csv").write_text("person_id,status\nPERSON-1,\n", encoding="utf-8")

            # Missing sole site shard fails on empty shard glob
            (root / "data" / "sites_OH.csv").unlink()
            with self.assertRaisesRegex(FileNotFoundError, r"no shards matching sites_\*\.csv"):
                bcr.build_report(root, report_date="2026-12-25")
            (root / "data" / "sites_OH.csv").write_text(
                "site_id,org_id,state,county,naics_primary,naics_primary_source_type,ring_primary,operating_status,verification_tier,processes,materials,markets_served,employee_band_site\n"
                "SITE-000001,ORG-000001,OH,Summit,326199,researcher_inferred,,active,A,injection_molding,polypropylene_pp,automotive_unspecified,50-99\n",
                encoding="utf-8",
            )

            # Missing one site shard when others remain fails shard parity
            (root / "data" / "evidence_sites_PA.csv").write_text(
                "evidence_id,source_class\nEVD-6,own_site\n", encoding="utf-8"
            )
            with self.assertRaisesRegex(FileNotFoundError, "sites_PA.csv"):
                bcr.build_report(root, report_date="2026-12-25")
            (root / "data" / "evidence_sites_PA.csv").unlink()

            # Missing QCEW state benchmark
            qcew_state = root / "docs" / "denominators" / "qcew_state_polymer_2023_2024.csv"
            qcew_state.unlink()
            with self.assertRaisesRegex(FileNotFoundError, "qcew_state_polymer_2023_2024.csv"):
                bcr.build_report(root, report_date="2026-12-25")

            # Restore QCEW state and verify mismatched GDP years are both disclosed
            qcew_state.write_text(
                "year,industry_code,own_code,area_title,annual_avg_estabs,annual_avg_emplvl\n"
                "2024,326,5,U.S. TOTAL,1000,50000\n"
                "2024,326,5,Ohio -- Statewide,500,25000\n",
                encoding="utf-8",
            )
            cat_p = root / "docs" / "indicators" / "catalog.csv"
            cat_txt = cat_p.read_text(encoding="utf-8").replace(
                "SAGDP2-33@00000,Series SAGDP2-33@00000,US,2026-01-01",
                "SAGDP2-33@00000,Series SAGDP2-33@00000,US,2025-01-01",
            )
            cat_p.write_text(cat_txt, encoding="utf-8")
            md_mismatch = bcr.build_report(root, report_date="2026-12-25")
            self.assertIn("(OH 2026 / US 2025 BEA SAGDP2):", md_mismatch)

    def test_cli_out_and_check_fail_on_missing_people_shard_and_qcew(self):
        cases = (
            ("data/people.csv", "people.csv"),
            ("data/sites_PA.csv", "sites_PA.csv"),
            ("docs/denominators/qcew_state_polymer_2023_2024.csv", "qcew_state_polymer_2023_2024.csv"),
        )
        for rel_path, expected in cases:
            with self.subTest(missing=rel_path), tempfile.TemporaryDirectory() as td:
                sandbox = Path(td)
                _copy_cli_sandbox(sandbox)
                out_md = sandbox / "report.md"
                (sandbox / rel_path).unlink()

                proc_out = subprocess.run(
                    [sys.executable, str(sandbox / "scripts" / "build_cluster_report.py"),
                     "--date", "2026-12-25", "--out", str(out_md)],
                    capture_output=True, text=True,
                )
                self.assertNotEqual(proc_out.returncode, 0)
                self.assertIn(expected, proc_out.stderr)
                self.assertFalse(out_md.exists())

                out_md.write_text("stale report\n", encoding="utf-8")
                proc_check = subprocess.run(
                    [sys.executable, str(sandbox / "scripts" / "build_cluster_report.py"),
                     "--date", "2026-12-25", "--check", str(out_md)],
                    capture_output=True, text=True,
                )
                self.assertNotEqual(proc_check.returncode, 0)
                self.assertIn("CHECK FAILED", proc_check.stderr)
                self.assertIn(expected, proc_check.stderr)


if __name__ == "__main__":
    unittest.main()
