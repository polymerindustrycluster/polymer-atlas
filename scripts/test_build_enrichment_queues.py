#!/usr/bin/env python3
"""Unit and planted-defect tests for scripts/build_enrichment_queues.py."""
import csv
import datetime as dt
import json
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import build_enrichment_queues as beq  # noqa: E402


def make_fixture_repo(base: Path) -> Path:
    repo = base / "repo"
    (repo / "data").mkdir(parents=True)
    (repo / "tasks" / "company-websites-2026-12-24").mkdir(parents=True)

    # Organizations
    with (repo / "data" / "organizations_OH.csv").open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=[
            "org_id", "legal_name", "status", "verification_tier", "hq_state",
            "website", "processes", "materials", "markets_served", "certifications", "last_verified",
        ], lineterminator="\n")
        w.writeheader()
        w.writerow({
            "org_id": "ORG-000001", "legal_name": "Acme Polymer LLC", "status": "active",
            "verification_tier": "A", "hq_state": "OH", "website": "https://acmepolymer.com",
            "processes": "injection_molding", "materials": "", "markets_served": "",
            "certifications": "", "last_verified": "2026-10-15",
        })
        w.writerow({
            "org_id": "ORG-000002", "legal_name": "Questioned Corp", "status": "active",
            "verification_tier": "B", "hq_state": "OH", "website": "https://questioned.com",
            "processes": "", "materials": "", "markets_served": "",
            "certifications": "", "last_verified": "2026-11-01",
        })

    # Sites (one PIC-18 blank street -> excluded; two Rest-OH blank streets -> included)
    with (repo / "data" / "sites_OH.csv").open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=[
            "site_id", "org_id", "site_name", "city", "state", "county", "zip",
            "street_address", "operating_status", "verification_tier", "last_activity_date",
        ], lineterminator="\n")
        w.writeheader()
        # PIC-18 (Summit) -> must NOT appear in Rest-of-Ohio queue
        w.writerow({
            "site_id": "SITE-000001", "org_id": "ORG-000001", "site_name": "Akron Plant",
            "city": "Akron", "state": "OH", "county": "Summit", "zip": "44308",
            "street_address": "", "operating_status": "active", "verification_tier": "A", "last_activity_date": "",
        })
        # Rest-of-Ohio (Franklin) with direct site FRS -> route 1_site_frs_direct
        w.writerow({
            "site_id": "SITE-000002", "org_id": "ORG-000001", "site_name": "Columbus Plant",
            "city": "Columbus", "state": "OH", "county": "Franklin", "zip": "43215",
            "street_address": "", "operating_status": "active", "verification_tier": "B", "last_activity_date": "",
        })
        # Rest-of-Ohio (Hamilton) already has a street -> excluded
        w.writerow({
            "site_id": "SITE-000003", "org_id": "ORG-000001", "site_name": "Cincy Plant",
            "city": "Cincinnati", "state": "OH", "county": "Hamilton", "zip": "45202",
            "street_address": "100 Main St", "operating_status": "active", "verification_tier": "A", "last_activity_date": "2025-05-01",
        })

    # Registry links
    with (repo / "data" / "registry_links.csv").open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=["org_id", "registry", "registry_id", "match_basis", "as_of", "site_id"], lineterminator="\n")
        w.writeheader()
        w.writerow({"org_id": "ORG-000001", "registry": "FRS", "registry_id": "110000123456",
                    "match_basis": "exact", "as_of": "2026-11-01", "site_id": "SITE-000002"})

    # Archive links: one fresh (within 670d of 2026-12-25), one expired (2023)
    with (repo / "data" / "archive_links.csv").open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=["evidence_id", "archive_ref", "captured_at", "created_by"], lineterminator="\n")
        w.writeheader()
        w.writerow({
            "evidence_id": "EVD-000001",
            "archive_ref": "https://web.archive.org/web/20260601120000/http://www.acmepolymer.com/about/",
            "captured_at": "2026-06-01", "created_by": "seed",
        })
        w.writerow({
            "evidence_id": "EVD-000002",
            "archive_ref": "https://web.archive.org/web/20230101120000/https://acmepolymer.com/stale",
            "captured_at": "2023-01-01", "created_by": "seed",
        })

    # value_basis.csv
    with (repo / "data" / "value_basis.csv").open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=["record_table", "record_id", "field", "value", "basis", "evidence_id", "basis_date"], lineterminator="\n")
        w.writeheader()
        w.writerow({
            "record_table": "organizations", "record_id": "ORG-000001", "field": "processes",
            "value": "injection_molding", "basis": "not_yet_checked", "evidence_id": "", "basis_date": "",
        })

    # wrong_records.csv
    with (repo / "tasks" / "company-websites-2026-12-24" / "wrong_records.csv").open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=["org_id", "note"], lineterminator="\n")
        w.writeheader()
        w.writerow({"org_id": "ORG-000002", "note": "record in question"})

    # claims.csv with clean rows + planted bad rows
    claim_cols = [
        "org_id", "name", "field", "term", "in_atlas", "replay", "scope", "plant_city",
        "url", "quote", "second_reader", "page_sha256", "quote_offset", "openai_reader", "openai_reason",
    ]
    with (repo / "tasks" / "company-websites-2026-12-24" / "claims.csv").open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=claim_cols, lineterminator="\n")
        w.writeheader()
        # Clean Queue 1 hit (value_basis ready + fresh archive via same_page!)
        w.writerow({
            "org_id": "ORG-000001", "name": "Acme Polymer LLC", "field": "processes", "term": "injection_molding",
            "in_atlas": "yes", "replay": "ready", "scope": "company", "plant_city": "",
            "url": "https://acmepolymer.com/about",
            "quote": "Acme Polymer specializes in custom precision injection molding for industrial parts.",
            "second_reader": "confirmed", "page_sha256": "a" * 64, "quote_offset": "10", "openai_reader": "not sent", "openai_reason": "",
        })
        # Clean Queue 2 hit (net-new replay=changes on freshly archived URL, edition-verified cert)
        w.writerow({
            "org_id": "ORG-000001", "name": "Acme Polymer LLC", "field": "certifications", "term": "iso_9001",
            "in_atlas": "no", "replay": "changes", "scope": "company", "plant_city": "",
            "url": "https://acmepolymer.com/about",
            "quote": "Our Akron plant maintains ISO 9001:2015 certification across all molding lines.",
            "second_reader": "confirmed", "page_sha256": "a" * 64, "quote_offset": "10", "openai_reader": "not sent", "openai_reason": "",
        })
        # Planted defect 1: ISO 9001 without edition year (SCHEMA R12) -> must drop!
        w.writerow({
            "org_id": "ORG-000001", "name": "Acme Polymer LLC", "field": "certifications", "term": "iso_14001",
            "in_atlas": "no", "replay": "changes", "scope": "company", "plant_city": "",
            "url": "https://acmepolymer.com/about",
            "quote": "We are proud to be ISO 14001 certified for environmental management.",
            "second_reader": "confirmed", "page_sha256": "a" * 64, "quote_offset": "10", "openai_reader": "not sent", "openai_reason": "",
        })
        # Planted defect 2: expired archive link -> must NOT enter Queue 2!
        w.writerow({
            "org_id": "ORG-000001", "name": "Acme Polymer LLC", "field": "materials", "term": "polypropylene_pp",
            "in_atlas": "no", "replay": "changes", "scope": "company", "plant_city": "",
            "url": "https://acmepolymer.com/stale",
            "quote": "We process engineered polypropylene resins in high-volume runs.",
            "second_reader": "confirmed", "page_sha256": "b" * 64, "quote_offset": "0", "openai_reader": "not sent", "openai_reason": "",
        })
        # Planted defect 3: PII email in quote -> must drop!
        w.writerow({
            "org_id": "ORG-000001", "name": "Acme Polymer LLC", "field": "markets_served", "term": "automotive_oem",
            "in_atlas": "no", "replay": "changes", "scope": "company", "plant_city": "",
            "url": "https://acmepolymer.com/about",
            "quote": "Email bob@acmepolymer.com for automotive OEM custom molding quotes.",
            "second_reader": "confirmed", "page_sha256": "a" * 64, "quote_offset": "0", "openai_reader": "not sent", "openai_reason": "",
        })
        # Planted defect 4: org in wrong_records.csv -> must drop!
        w.writerow({
            "org_id": "ORG-000002", "name": "Questioned Corp", "field": "materials", "term": "pvc",
            "in_atlas": "no", "replay": "changes", "scope": "company", "plant_city": "",
            "url": "https://acmepolymer.com/about",
            "quote": "Questioned Corp manufactures flexible PVC extrusions for construction.",
            "second_reader": "confirmed", "page_sha256": "a" * 64, "quote_offset": "0", "openai_reader": "not sent", "openai_reason": "",
        })
        # Planted defect 5: off-domain URL -> must drop!
        w.writerow({
            "org_id": "ORG-000001", "name": "Acme Polymer LLC", "field": "materials", "term": "nylon_pa",
            "in_atlas": "no", "replay": "changes", "scope": "company", "plant_city": "",
            "url": "https://othercompany.com/about",
            "quote": "Acme Polymer molds glass-filled nylon components for industrial pumps.",
            "second_reader": "confirmed", "page_sha256": "a" * 64, "quote_offset": "0", "openai_reader": "not sent", "openai_reason": "",
        })
        # Planted defect 6: query-string URL -> must drop!
        w.writerow({
            "org_id": "ORG-000001", "name": "Acme Polymer LLC", "field": "materials", "term": "abs",
            "in_atlas": "no", "replay": "changes", "scope": "company", "plant_city": "",
            "url": "https://acmepolymer.com/about?page=2",
            "quote": "Acme Polymer molds ABS housings for electronic enclosures.",
            "second_reader": "confirmed", "page_sha256": "a" * 64, "quote_offset": "0", "openai_reader": "not sent", "openai_reason": "",
        })

    return repo


class TestBuildEnrichmentQueues(unittest.TestCase):
    parallel_safe = True

    def test_planted_defects_and_exact_queue_outputs(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            repo = make_fixture_repo(base)
            out = base / "out"

            rc = beq.main(["--repo-root", str(repo), "--out-dir", str(out), "--as-of", "2026-12-25"])
            self.assertEqual(rc, 0)

            summary = json.loads((out / "SUMMARY.json").read_text(encoding="utf-8"))
            self.assertEqual(summary["value_basis_ready_claims"], 1)
            self.assertEqual(summary["value_basis_ready_with_fresh_archive"], 1)
            self.assertEqual(summary["prearchived_changes_claims"], 1)
            self.assertEqual(summary["prearchived_changes_by_field"], {"certifications": 1})
            self.assertEqual(summary["rest_ohio_blank_streets_total"], 1)
            self.assertEqual(summary["rest_ohio_blank_streets_by_route"], {"1_site_frs_direct": 1})
            self.assertEqual(summary["liveness_rotation_active_abc_orgs"], 2)

            # Verify archive-kit COLS header exact match on both waiting CSVs
            for fname in ("value_basis_ready_waiting.csv", "prearchived_changes_waiting.csv"):
                with (out / fname).open(newline="", encoding="utf-8") as fh:
                    rdr = csv.reader(fh)
                    header = tuple(next(rdr))
                    rows = list(rdr)
                self.assertEqual(header, beq.ARCHIVE_KIT_COLS)
                self.assertEqual(len(rows), 1)

            # Verify Rest-of-Ohio queue excludes PIC-18 (SITE-000001) and already-addressed (SITE-000003)
            with (out / "rest_ohio_frs_streets_queue.csv").open(newline="", encoding="utf-8") as fh:
                st_rows = list(csv.DictReader(fh))
            self.assertEqual([r["site_id"] for r in st_rows], ["SITE-000002"])
            self.assertEqual(st_rows[0]["site_frs_ids"], "110000123456")

            # Verify liveness rotation prioritizes PIC-18 & oldest last_verified first
            with (out / "liveness_staleness_queue.csv").open(newline="", encoding="utf-8") as fh:
                liv = list(csv.DictReader(fh))
            self.assertEqual([r["org_id"] for r in liv], ["ORG-000001", "ORG-000002"])
            self.assertEqual(liv[0]["geo_priority"], "1_PIC18")


if __name__ == "__main__":
    unittest.main()
