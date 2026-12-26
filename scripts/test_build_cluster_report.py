#!/usr/bin/env python3
"""Unit and planted-defect tests for scripts/build_cluster_report.py (IDEA E-09).

Run from repo root:
  python3 -m unittest -v scripts/test_build_cluster_report.py
"""
import re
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
        self.assertEqual(EMAIL_RE.findall(txt), [])

    def test_dynamic_computation_and_planted_tamper_rejected(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            (root / "data").mkdir()
            (root / "docs" / "denominators").mkdir(parents=True)
            (root / "docs" / "indicators").mkdir(parents=True)
            (root / "data" / "organizations_OH.csv").write_text(
                "org_id,legal_name,ring_primary,status,verification_tier\n"
                "ORG-000001,Acme Polymer,1,active,A\n",
                encoding="utf-8",
            )
            (root / "data" / "sites_OH.csv").write_text(
                "site_id,org_id,state,county,naics_primary,operating_status,verification_tier,processes,materials,markets_served,employee_band_site\n"
                "SITE-000001,ORG-000001,OH,Summit,326199,active,A,injection_molding,polypropylene_pp,automotive_unspecified,50-99\n",
                encoding="utf-8",
            )
            md1 = bcr.build_report(root, report_date="2026-12-25")
            self.assertIn("| Summit | 1 | 1 |", md1)
            self.assertIn("| `50-99` | 1 | 1 |", md1)

            # Adding a second site must dynamically update counts
            (root / "data" / "sites_OH.csv").write_text(
                "site_id,org_id,state,county,naics_primary,operating_status,verification_tier,processes,materials,markets_served,employee_band_site\n"
                "SITE-000001,ORG-000001,OH,Summit,326199,active,A,injection_molding,polypropylene_pp,automotive_unspecified,50-99\n"
                "SITE-000002,ORG-000001,OH,Summit,326199,active,B,injection_molding,polypropylene_pp,automotive_unspecified,\n",
                encoding="utf-8",
            )
            md2 = bcr.build_report(root, report_date="2026-12-25")
            self.assertIn("| Summit | 2 | 2 |", md2)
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


if __name__ == "__main__":
    unittest.main()
