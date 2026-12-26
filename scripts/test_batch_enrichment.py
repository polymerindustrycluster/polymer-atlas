#!/usr/bin/env python3
"""Unit and planted-defect tests for scripts/batch_enrich.py and scripts/packet_integrator.py.

Per AGENTS.md §2a rule 4, every guard this tooling enforces is tested with an explicit
planted defect proving the check rejects it, plus a full end-to-end synthetic round-trip
whose resulting BINDING_PROOF.csv is verified directly against check_evidence_binding.proof_problem().
"""
import csv
import hashlib
import json
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import batch_enrich as be  # noqa: E402
import check_evidence_binding as ceb  # noqa: E402
import packet_integrator as pi  # noqa: E402


SAMPLE_HTML_ACME = (
    b"<!doctype html><html><body><main>"
    b"<h1>Acme Polymer Molding LLC</h1>"
    b"<p>Our Akron plant specializes in custom injection molding and blow molding of polypropylene parts "
    b"for automotive OEM and medical device customers across North America.</p>"
    b"<p>We hold ISO 9001 quality certification at our manufacturing facility.</p>"
    b"</main></body></html>"
)

SAMPLE_HTML_BETA = (
    b"<!doctype html><html><body><main>"
    b"<h1>Beta Elastomers Corp</h1>"
    b"<p>Beta Elastomers Corp manufactures silicone gaskets via compression molding and liquid silicone "
    b"rubber processing for aerospace and defense applications.</p>"
    b"</main></body></html>"
)

SAMPLE_HTML_PII = (
    b"<!doctype html><html><body><main>"
    b"<p>Contact john.smith@acmepolymer.com for custom injection molding quotes today.</p>"
    b"<p>Call Mob: 330-555-0199 for blow molding engineering support right away.</p>"
    b"<p>Reach sales@acmepolymer.com for custom injection molding quotes and polyolefin parts.</p>"
    b"</main></body></html>"
)


def make_mini_repo(base: Path) -> tuple[Path, Path]:
    """Create a self-contained temporary repo layout + outside captures directory."""
    repo = base / "repo"
    captures = base / "outside_captures"
    (repo / "data").mkdir(parents=True)
    (repo / "tasks" / "removed-sample").mkdir(parents=True)
    captures.mkdir(parents=True)

    # Write minimal organizations_OH.csv
    org_cols = [
        "org_id", "legal_name", "trade_names", "status", "verification_tier",
        "ring_primary", "website", "hq_city", "hq_state", "processes",
        "materials", "markets_served", "certifications",
    ]
    with (repo / "data" / "organizations_OH.csv").open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=org_cols, lineterminator="\n")
        w.writeheader()
        w.writerow({
            "org_id": "ORG-000001", "legal_name": "Acme Polymer Molding LLC", "trade_names": "",
            "status": "active", "verification_tier": "A", "ring_primary": "1",
            "website": "https://acmepolymer.com", "hq_city": "Akron", "hq_state": "OH",
            "processes": "", "materials": "", "markets_served": "", "certifications": "",
        })
        w.writerow({
            "org_id": "ORG-000002", "legal_name": "Beta Elastomers Corp", "trade_names": "",
            "status": "active", "verification_tier": "B", "ring_primary": "1",
            "website": "https://betaelastomers.com", "hq_city": "Cleveland", "hq_state": "OH",
            "processes": "compression_molding", "materials": "", "markets_served": "", "certifications": "",
        })
        w.writerow({
            "org_id": "ORG-000003", "legal_name": "Gamma Polymer Lab Inc", "trade_names": "",
            "status": "active", "verification_tier": "A", "ring_primary": "3",
            "website": "https://gammapolymerlab.com", "hq_city": "Kent", "hq_state": "OH",
            "processes": "", "materials": "", "markets_served": "", "certifications": "",
        })

    # Write minimal evidence_organizations_OH.csv with max EVD-000100
    with (repo / "data" / "evidence_organizations_OH.csv").open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=pi.EVIDENCE_COLS, lineterminator="\n")
        w.writeheader()
        w.writerow({
            "evidence_id": "EVD-000100", "record_table": "organizations", "record_id": "ORG-000001",
            "claim_type": "existence", "claim_detail": "Seed existence row",
            "source_class": "own_site", "source_ref": "https://acmepolymer.com/",
            "observed_date": "2026-10-30", "tier_effect": "supports_A",
            "created_by": "seed", "notes": "", "address_role": "",
        })

    # Write a REMOVALS.csv reserving EVD-000500 (must skip gap and allocate EVD-000501+!)
    with (repo / "tasks" / "removed-sample" / "REMOVALS.csv").open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=["table", "key", "reason"], lineterminator="\n")
        w.writeheader()
        w.writerow({"table": "evidence", "key": "EVD-000500", "reason": "quarantined"})

    # Write empty archive_links.csv
    with (repo / "data" / "archive_links.csv").open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=pi.ARCHIVE_COLS, lineterminator="\n")
        w.writeheader()

    return repo, captures


def write_capture(captures: Path, html: bytes) -> str:
    sha = hashlib.sha256(html).hexdigest()
    (captures / f"{sha}.html").write_bytes(html)
    return sha


class TestBatchEnrichmentAndIntegrator(unittest.TestCase):
    parallel_safe = True

    def test_capture_cache_inside_repo_is_refused(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo, _ = make_mini_repo(Path(tmp))
            inside = repo / "captures_bad"
            inside.mkdir()
            with self.assertRaises(ValueError):
                be.ensure_outside_repo(inside, repo)

    def test_privacy_guard_planted_defects(self):
        self.assertTrue(be.check_quote_privacy("Contact john.smith@acmepolymer.com for molding"))
        self.assertTrue(be.check_quote_privacy("Email jane [at] acmepolymer.com for details"))
        self.assertTrue(be.check_quote_privacy("Call Mob: 330-555-0199 for engineering help"))
        self.assertTrue(be.check_quote_privacy("Reach our engineer at ext. 4412 for details"))
        self.assertTrue(be.check_quote_privacy("Redacted block ████ in quote"))
        self.assertTrue(be.check_quote_privacy("Line one\nLine two"))
        # Role mailbox and ordinary business prose are allowed
        self.assertEqual(be.check_quote_privacy("Reach sales@acmepolymer.com for custom injection molding quotes"), "")
        self.assertEqual(be.check_quote_privacy("Our Akron plant specializes in custom injection molding"), "")

    def test_ring3_process_vocab_enforced(self):
        vocab = be.load_vocab()
        ring1 = be.allowed_values("processes", "1", vocab)
        ring3 = be.allowed_values("processes", "3", vocab)
        self.assertIn("injection_molding", ring1)
        self.assertNotIn("testing_lab", ring1)
        self.assertIn("testing_lab", ring3)

    def test_parse_all_provider_batch_shapes(self):
        # OpenAI
        cid, payload, err = be.parse_batch_response_line({
            "custom_id": "V1",
            "response": {"status_code": 200, "body": {"choices": [{"message": {"content": '{"verdict":"STATED"}'}}]}},
        })
        self.assertEqual((cid, payload, err), ("V1", {"verdict": "STATED"}, ""))
        # Anthropic
        cid, payload, err = be.parse_batch_response_line({
            "custom_id": "V2",
            "result": {"type": "succeeded", "message": {"content": [{"type": "text", "text": '```json\n{"verdict":"WRONG"}\n```'}]}},
        })
        self.assertEqual((cid, payload, err), ("V2", {"verdict": "WRONG"}, ""))
        # Gemini
        cid, payload, err = be.parse_batch_response_line({
            "key": "V3",
            "response": {"candidates": [{"content": {"parts": [{"text": '{"verdict":"NOT_STATED"}'}]}}]},
        })
        self.assertEqual((cid, payload, err), ("V3", {"verdict": "NOT_STATED"}, ""))
        # Generic
        cid, payload, err = be.parse_batch_response_line({"custom_id": "V4", "output": {"claims": []}})
        self.assertEqual((cid, payload, err), ("V4", {"claims": []}, ""))

    def test_end_to_end_pipeline_with_planted_negatives_and_binding_gate_replay(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            repo, captures = make_mini_repo(base)
            work = base / "work"
            work.mkdir()

            sha_acme = write_capture(captures, SAMPLE_HTML_ACME)
            sha_beta = write_capture(captures, SAMPLE_HTML_BETA)
            sha_pii = write_capture(captures, SAMPLE_HTML_PII)

            frame_csv = work / "frame.csv"
            with frame_csv.open("w", newline="", encoding="utf-8") as fh:
                w = csv.DictWriter(fh, fieldnames=["record_table", "record_id", "url", "capture", "capture_date", "capture_sha256"])
                w.writeheader()
                w.writerow({
                    "record_table": "organizations", "record_id": "ORG-000001",
                    "url": "https://acmepolymer.com/capabilities/",
                    "capture": "https://web.archive.org/web/20261220120000id_/https://acmepolymer.com/capabilities/",
                    "capture_date": "2026-12-20", "capture_sha256": sha_acme,
                })
                w.writerow({
                    "record_table": "organizations", "record_id": "ORG-000002",
                    "url": "https://betaelastomers.com/about/",
                    "capture": "https://web.archive.org/web/20261221120000id_/https://betaelastomers.com/about/",
                    "capture_date": "2026-12-21", "capture_sha256": sha_beta,
                })
                w.writerow({
                    "record_table": "organizations", "record_id": "ORG-000001",
                    "url": "https://acmepolymer.com/contact/",
                    "capture": "https://web.archive.org/web/20261220120000id_/https://acmepolymer.com/contact/",
                    "capture_date": "2026-12-20", "capture_sha256": sha_pii,
                })

            # Step 1: prepare-extract (Gemini Flash)
            rc = be.main([
                "--repo-root", str(repo), "prepare-extract",
                "--frame", str(frame_csv), "--captures", str(captures),
                "--provider", "gemini", "--model", "gemini-2.5-flash-lite",
                "--out-dir", str(work),
            ])
            self.assertEqual(rc, 0)
            self.assertTrue((work / "EXTRACT_BATCH.jsonl").is_file())

            # Mock Family A (google) batch output containing valid claims + planted bad claims
            ext_out = work / "EXTRACT_OUT.jsonl"
            mock_ext = [
                {
                    "key": "EXT-000001-ORG-000001",
                    "response": {"candidates": [{"content": {"parts": [{"text": json.dumps({"claims": [
                        # Valid process
                        {"field": "processes", "value": "injection_molding", "scope": "record",
                         "quote": "Our Akron plant specializes in custom injection molding and blow molding of polypropylene parts",
                         "reason": "explicit"},
                        # Valid cert
                        {"field": "certifications", "value": "iso_9001", "scope": "record",
                         "quote": "We hold ISO 9001 quality certification at our manufacturing facility.",
                         "reason": "explicit"},
                        # Planted bad: Ring 3 process on Ring 1 org -> must drop!
                        {"field": "processes", "value": "testing_lab", "scope": "record",
                         "quote": "Our Akron plant specializes in custom injection molding and blow molding of polypropylene parts",
                         "reason": "wrong ring"},
                        # Planted bad: invented vocab token -> must drop!
                        {"field": "processes", "value": "mega_extrusion_9000", "scope": "record",
                         "quote": "Our Akron plant specializes in custom injection molding and blow molding of polypropylene parts",
                         "reason": "invented"},
                        # Planted bad: quote too short (<20 chars) -> must drop!
                        {"field": "processes", "value": "blow_molding", "scope": "record",
                         "quote": "blow molding", "reason": "short"},
                        # Planted bad: hallucinated quote not on page -> must drop!
                        {"field": "materials", "value": "pvc", "scope": "record",
                         "quote": "We extrude rigid PVC pipe all day long in Akron Ohio",
                         "reason": "hallucinated"},
                    ]})}]}}]},
                },
                {
                    "key": "EXT-000002-ORG-000002",
                    "response": {"candidates": [{"content": {"parts": [{"text": json.dumps({"claims": [
                        # Already held on ORG-000002 -> must drop!
                        {"field": "processes", "value": "compression_molding", "scope": "record",
                         "quote": "Beta Elastomers Corp manufactures silicone gaskets via compression molding",
                         "reason": "duplicate"},
                        # Valid material
                        {"field": "materials", "value": "silicones", "scope": "record",
                         "quote": "Beta Elastomers Corp manufactures silicone gaskets via compression molding",
                         "reason": "explicit"},
                    ]})}]}}]},
                },
                {
                    "key": "EXT-000003-ORG-000001",
                    "response": {"candidates": [{"content": {"parts": [{"text": json.dumps({"claims": [
                        # Planted PII: personal email -> must drop!
                        {"field": "processes", "value": "blow_molding", "scope": "record",
                         "quote": "Contact john.smith@acmepolymer.com for custom injection molding quotes today.",
                         "reason": "pii email"},
                        # Planted PII: mobile phone -> must drop!
                        {"field": "processes", "value": "thermoforming_pressure", "scope": "record",
                         "quote": "Call Mob: 330-555-0199 for blow molding engineering support right away.",
                         "reason": "pii phone"},
                    ]})}]}}]},
                },
            ]
            ext_out.write_text("\n".join(json.dumps(x) for x in mock_ext) + "\n", encoding="utf-8")

            # Step 2: ingest-extract
            rc = be.main([
                "--repo-root", str(repo), "ingest-extract",
                "--manifest", str(work / "EXTRACT_MANIFEST.csv"),
                "--batch-output", str(ext_out), "--captures", str(captures),
                "--builder-family", "google", "--builder-model", "gemini-2.5-flash-lite",
                "--out-dir", str(work),
            ])
            self.assertEqual(rc, 0)
            with (work / "CANDIDATES.csv").open(newline="", encoding="utf-8") as fh:
                cands = list(csv.DictReader(fh))
            with (work / "DROPPED_EXTRACT.csv").open(newline="", encoding="utf-8") as fh:
                drops = list(csv.DictReader(fh))
            # Exactly 3 clean candidates survive; all 7 bad/duplicate/PII claims dropped for their exact reasons
            self.assertEqual(len(cands), 3)
            self.assertEqual(len(drops), 7)
            drop_reasons = [r["drop_reason"].split(":")[0] for r in drops]
            self.assertEqual(drop_reasons.count("value_not_in_vocab_for_ring_1"), 2)
            self.assertIn("quote_under_20_chars", drop_reasons)
            self.assertIn("quote_not_in_capture_text", drop_reasons)
            self.assertIn("already_held_on_record", drop_reasons)
            self.assertIn("quote_contains_individual_email", drop_reasons)
            self.assertIn("quote_contains_direct_or_mobile_phone", drop_reasons)

            # Step 3a: prepare-verify MUST refuse same family (google == google)!
            with self.assertRaises(ValueError):
                be.main([
                    "--repo-root", str(repo), "prepare-verify",
                    "--candidates", str(work / "CANDIDATES.csv"), "--captures", str(captures),
                    "--provider", "gemini", "--reader-family", "gemini", "--model", "gemini-2.5-flash",
                    "--out-dir", str(work),
                ])

            # Step 3b: prepare-verify with OpenAI (cross-family) + 3 planted negatives
            rc = be.main([
                "--repo-root", str(repo), "prepare-verify",
                "--candidates", str(work / "CANDIDATES.csv"), "--captures", str(captures),
                "--provider", "openai", "--reader-family", "openai", "--model", "gpt-4o-mini",
                "--min-plants", "3", "--seed", "42", "--out-dir", str(work),
            ])
            self.assertEqual(rc, 0)

            with (work / "PLANTS_KEY.csv").open(newline="", encoding="utf-8") as fh:
                key_rows = list(csv.DictReader(fh))
            self.assertEqual(sum(1 for r in key_rows if r["is_plant"] == "true"), 3)
            self.assertEqual(sum(1 for r in key_rows if r["is_plant"] == "false"), 3)

            # Step 4a: Test stop-line failure when Family B falsely accepts planted negatives!
            bad_vrf = work / "VERIFY_BAD.jsonl"
            bad_lines = [
                {"custom_id": r["item_id"], "response": {"status_code": 200, "body": {"choices": [
                    {"message": {"content": json.dumps({"verdict": "STATED", "reason": "rubber-stamped"})}}
                ]}}}
                for r in key_rows
            ]
            bad_vrf.write_text("\n".join(json.dumps(x) for x in bad_lines) + "\n", encoding="utf-8")
            rc = be.main([
                "--repo-root", str(repo), "score-verify",
                "--candidates", str(work / "CANDIDATES.csv"), "--plants-key", str(work / "PLANTS_KEY.csv"),
                "--batch-output", str(bad_vrf), "--captures", str(captures),
                "--reader-family", "openai", "--reader-model", "gpt-4o-mini", "--reader-date", "2026-12-25",
                "--out-dir", str(work),
            ])
            self.assertEqual(rc, 2)
            self.assertFalse((work / "ADMITTED.csv").exists())

            # Step 4b: Good verifier catches all 3 plants (0/3 FAR), admits 2 real, escalates 1
            good_vrf = work / "VERIFY_GOOD.jsonl"
            real_seen = 0
            good_lines = []
            for r in key_rows:
                if r["is_plant"] == "true":
                    v = "NOT_STATED"
                else:
                    real_seen += 1
                    v = "IMPLIED" if real_seen == 3 else "STATED"
                good_lines.append({
                    "custom_id": r["item_id"],
                    "response": {"status_code": 200, "body": {"choices": [
                        {"message": {"content": json.dumps({"verdict": v, "reason": "checked"})}}
                    ]}},
                })
            good_vrf.write_text("\n".join(json.dumps(x) for x in good_lines) + "\n", encoding="utf-8")
            rc = be.main([
                "--repo-root", str(repo), "score-verify",
                "--candidates", str(work / "CANDIDATES.csv"), "--plants-key", str(work / "PLANTS_KEY.csv"),
                "--batch-output", str(good_vrf), "--captures", str(captures),
                "--reader-family", "openai", "--reader-model", "gpt-4o-mini", "--reader-date", "2026-12-25",
                "--out-dir", str(work),
            ])
            self.assertEqual(rc, 0)
            self.assertTrue((work / "ADMITTED.csv").is_file())
            scorecard = json.loads((work / "SCORECARD.json").read_text(encoding="utf-8"))
            self.assertEqual(scorecard["gate_status"], "PASS")
            self.assertEqual(scorecard["admitted_count"], 2)
            self.assertEqual(scorecard["escalate_count"], 1)
            self.assertEqual(scorecard["plants_false_accept"], 0)

            # Step 5: Dry-run plan + apply via packet_integrator.py
            rc = pi.main([
                "--repo-root", str(repo), "plan",
                "--packet-dir", str(work), "--captures", str(captures),
                "--task-folder", "pilot-batch-2026-12-25",
                "--label", "antigravity pilot-batch-2026-12-25",
                "--builder-family", "google", "--observed-date", "2026-12-25",
            ])
            self.assertEqual(rc, 0)
            self.assertFalse((repo / "tasks" / "pilot-batch-2026-12-25").exists())

            rc = pi.main([
                "--repo-root", str(repo), "apply",
                "--packet-dir", str(work), "--captures", str(captures),
                "--task-folder", "pilot-batch-2026-12-25",
                "--label", "antigravity pilot-batch-2026-12-25",
                "--builder-family", "google", "--observed-date", "2026-12-25",
            ])
            self.assertEqual(rc, 0)

            # Verify ID allocator respected tasks/removed-sample/REMOVALS.csv (EVD-000500) -> allocated EVD-000501+!
            task_dir = repo / "tasks" / "pilot-batch-2026-12-25"
            with (task_dir / "BINDING_PROOF.csv").open(newline="", encoding="utf-8") as fh:
                proofs = list(csv.DictReader(fh))
            self.assertEqual([p["evidence_id"] for p in proofs], ["EVD-000501", "EVD-000502"])

            # Step 6: packet_integrator verify passes with exact byte replay
            self.assertEqual(pi.verify_task_dir(task_dir, captures, repo_root=repo), [])

            # Step 7: Cross-check directly with check_evidence_binding.proof_problem()!
            ev_rows = {}
            with (repo / "data" / "evidence_organizations_OH.csv").open(newline="", encoding="utf-8") as fh:
                for r in csv.DictReader(fh):
                    ev_rows[r["evidence_id"]] = r
            arch_rows = {}
            with (repo / "data" / "archive_links.csv").open(newline="", encoding="utf-8") as fh:
                for r in csv.DictReader(fh):
                    arch_rows[r["evidence_id"]] = r
            with (repo / "data" / "organizations_OH.csv").open(newline="", encoding="utf-8") as fh:
                orgs_list = list(csv.DictReader(fh))
            idx = ceb.Index([], orgs_list)
            cap_by_url = {
                "https://web.archive.org/web/20261220120000id_/https://acmepolymer.com/capabilities/": SAMPLE_HTML_ACME,
                "https://web.archive.org/web/20261221120000id_/https://betaelastomers.com/about/": SAMPLE_HTML_BETA,
            }
            for pr in proofs:
                ev = ev_rows[pr["evidence_id"]]
                prob = ceb.proof_problem(
                    pr, ev, idx, idx, arch_rows.get(pr["evidence_id"]),
                    ceb.proof_date("2026-12-25"), "google", lambda u: cap_by_url[u],
                )
                self.assertEqual(prob, "", f"check_evidence_binding.proof_problem failed: {prob}")

            # Step 8: Planted tamper tests on verify_task_dir (must catch every defect!)
            # 8a: Tamper quote_offset in BINDING_PROOF.csv
            orig_proof_bytes = (task_dir / "BINDING_PROOF.csv").read_bytes()
            tampered_proofs = [dict(p) for p in proofs]
            tampered_proofs[0]["quote_offset"] = str(int(tampered_proofs[0]["quote_offset"]) + 1)
            pi.write_csv_atomic(task_dir / "BINDING_PROOF.csv", tampered_proofs, ceb.PROOF_COLS)
            errs = pi.verify_task_dir(task_dir, captures, repo_root=repo)
            self.assertTrue(any("quote mismatch" in e for e in errs), errs)
            (task_dir / "BINDING_PROOF.csv").write_bytes(orig_proof_bytes)

            # 8b: Tamper INPUTS.sha256 target file
            orig_spec = (task_dir / "PACKET_SPEC.json").read_bytes()
            (task_dir / "PACKET_SPEC.json").write_bytes(orig_spec + b" ")
            errs = pi.verify_task_dir(task_dir, captures, repo_root=repo)
            self.assertTrue(any("digest mismatch" in e for e in errs), errs)
            (task_dir / "PACKET_SPEC.json").write_bytes(orig_spec)

            # 8c: Tamper reader_family to collide with builder_family
            tampered_proofs = [dict(p) for p in proofs]
            tampered_proofs[0]["reader_family"] = "google"
            pi.write_csv_atomic(task_dir / "BINDING_PROOF.csv", tampered_proofs, ceb.PROOF_COLS)
            errs = pi.verify_task_dir(task_dir, captures, repo_root=repo)
            self.assertTrue(any("distinct known families" in e for e in errs), errs)
            (task_dir / "BINDING_PROOF.csv").write_bytes(orig_proof_bytes)

    def test_integrator_planted_defects_archive_and_cap(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            repo, captures = make_mini_repo(base)
            work = base / "work"
            work.mkdir()
            sha_acme = write_capture(captures, SAMPLE_HTML_ACME)
            text = ceb.capture_text(SAMPLE_HTML_ACME)
            quote = "Our Akron plant specializes in custom injection molding and blow molding of polypropylene parts"
            offset = text.index(quote)

            def write_pair(cap_url: str, cap_date: str, url: str = "https://acmepolymer.com/capabilities/"):
                cand = {
                    "candidate_id": "CND-000001", "record_table": "organizations", "record_id": "ORG-000001",
                    "org_id": "ORG-000001", "field": "processes", "value": "injection_molding",
                    "scope": "record", "url": url, "capture": cap_url, "capture_date": cap_date,
                    "capture_sha256": sha_acme, "quote_offset": str(offset), "quote": quote,
                    "builder_family": "google", "builder_model": "gemini-2.5-flash", "extract_reason": "ok",
                }
                read = {
                    "candidate_id": "CND-000001", "record_table": "organizations", "record_id": "ORG-000001",
                    "field": "processes", "value": "injection_molding", "url": url, "capture": cap_url,
                    "capture_date": cap_date, "capture_sha256": sha_acme, "quote_offset": str(offset),
                    "quote": quote, "verdict": "VERIFIED", "raw_verdict": "STATED",
                    "reader_family": "openai", "reader_model": "gpt-4o-mini",
                    "reader_date": "2026-12-25", "reader_reason": "ok",
                }
                pi.write_csv_atomic(work / "ADMITTED.csv", [cand], be.CANDIDATE_COLS)
                pi.write_csv_atomic(work / "READS.csv", [read], be.READ_COLS)

            # Defect 1: Wayback capture older than 2 years -> rejected
            write_pair("https://web.archive.org/web/20231201120000id_/https://acmepolymer.com/capabilities/", "2023-12-01")
            with self.assertRaisesRegex(ValueError, "2-year window"):
                pi.build_plan(work, captures, "t-old", "antigravity t-old", "2026-12-25", "google", repo_root=repo)

            # Defect 2: Wayback capture missing id_ -> rejected
            write_pair("https://web.archive.org/web/20261220120000/https://acmepolymer.com/capabilities/", "2026-12-20")
            with self.assertRaisesRegex(ValueError, "id_ form"):
                pi.build_plan(work, captures, "t-noid", "antigravity t-noid", "2026-12-25", "google", repo_root=repo)

            # Defect 3: Non-Wayback capture without --allow-live -> rejected
            write_pair("https://acmepolymer.com/capabilities/", "2026-12-20")
            with self.assertRaisesRegex(ValueError, "non-Wayback"):
                pi.build_plan(work, captures, "t-live", "antigravity t-live", "2026-12-25", "google", repo_root=repo)

            # Defect 4: Off-domain URL -> rejected
            write_pair("https://web.archive.org/web/20261220120000id_/https://evil.example/capabilities/",
                       "2026-12-20", url="https://evil.example/capabilities/")
            with self.assertRaisesRegex(ValueError, "outside organization domain"):
                pi.build_plan(work, captures, "t-dom", "antigravity t-dom", "2026-12-25", "google", repo_root=repo)

            # Defect 5: Over PR size cap (>1000) -> rejected
            write_pair("https://web.archive.org/web/20261220120000id_/https://acmepolymer.com/capabilities/", "2026-12-20")
            with self.assertRaisesRegex(ValueError, "chunk_size"):
                pi.build_plan(work, captures, "t-cap", "antigravity t-cap", "2026-12-25", "google",
                              repo_root=repo, chunk_size=1001)


if __name__ == "__main__":
    unittest.main()
