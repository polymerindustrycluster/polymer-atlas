#!/usr/bin/env python3
"""Unit and planted-defect tests for `scripts/atlas.py lint-packet` (IDEA F-08).

Run from repo root:
  python3 -m unittest -v scripts/test_atlas_lint_packet.py
"""
import contextlib
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import atlas  # noqa: E402
import check_account_urls  # noqa: E402

GOOD_SHA = "a" * 64
GOOD_SHA2 = "b" * 64
PROOF_HDR = ",".join(atlas.LINT_PROOF_COLS)


def make_clean_packet(d: Path) -> Path:
    d.mkdir(parents=True, exist_ok=True)
    (d / "README.md").write_text("# Clean test packet\n\nBuilt by: Antigravity (Google)\n", encoding="utf-8")
    (d / "check.py").write_text("#!/usr/bin/env python3\nprint('ok')\n", encoding="utf-8")
    (d / "INPUTS.sha256").write_text(f"{GOOD_SHA}  raw/captures/sample.html\n", encoding="utf-8")
    (d / "BINDING_PROOF.csv").write_text(
        f"{PROOF_HDR}\n"
        f"EVD-999001,ORG-000001,{GOOD_SHA},https://example.com,2026-12-25,{GOOD_SHA2},12,PASS,openai,2026-12-25\n",
        encoding="utf-8",
    )
    (d / "AUDIT.md").write_text(
        "Label: test-clean-2026-12-25\nResult: PASS\nSample: 1/1\nReviewers: Codex\n",
        encoding="utf-8",
    )
    (d / "candidates.csv").write_text(
        "org_id,processes,materials,claim_type,source_class,tier_effect,source_ref,notes\n"
        "ORG-000001,injection_molding;extrusion_profile,polypropylene_pp,scope,own_site,supports_A,https://example.com,contact info@example.com\n",
        encoding="utf-8",
    )
    return d


def make_min_data(d: Path) -> Path:
    d.mkdir(parents=True, exist_ok=True)
    (d / "organizations_OH.csv").write_text(
        "org_id,legal_name,status,verification_tier\nORG-000001,Acme Polymer Inc.,active,A\n",
        encoding="utf-8",
    )
    return d


class TestAtlasLintPacket(unittest.TestCase):
    parallel_safe = True

    def test_clean_packet_passes_strict(self):
        with tempfile.TemporaryDirectory() as td:
            pdir = make_clean_packet(Path(td) / "pkt")
            ddir = make_min_data(Path(td) / "data")
            tables = atlas.load_tables(str(ddir))
            res = atlas.lint_packet(str(pdir), tables=tables, strict=True)
            self.assertTrue(res["ok"], res)
            self.assertEqual(res["errors"], [])
            self.assertEqual(res["warnings"], [])
            self.assertGreater(res["stats"]["vocab_cells_checked"], 0)
            self.assertEqual(res["stats"]["ids_checked"], 2)
            self.assertEqual(res["stats"]["csv_files"], 2)
            self.assertEqual(res["stats"]["skipped_tabular_files"], 0)

    def test_planted_missing_readme_and_check_py(self):
        with tempfile.TemporaryDirectory() as td:
            pdir = make_clean_packet(Path(td) / "pkt")
            (pdir / "README.md").unlink()
            (pdir / "check.py").unlink()
            res = atlas.lint_packet(str(pdir))
            codes = {e["code"] for e in res["errors"]}
            self.assertIn("MISSING_README", codes)
            self.assertIn("MISSING_CHECK_PY", codes)

    def test_planted_missing_built_by_with_binding_proof(self):
        with tempfile.TemporaryDirectory() as td:
            pdir = make_clean_packet(Path(td) / "pkt")
            (pdir / "README.md").write_text("# Packet without builder line\n", encoding="utf-8")
            res = atlas.lint_packet(str(pdir))
            self.assertIn("MISSING_BUILT_BY", {e["code"] for e in res["errors"]})

    def test_planted_bad_inputs_sha256_pathspec_and_missing_repo_file(self):
        with tempfile.TemporaryDirectory() as td:
            pdir = make_clean_packet(Path(td) / "pkt")
            (pdir / "INPUTS.sha256").write_text(
                f"{GOOD_SHA}  :README.md\n"
                f"{GOOD_SHA}  does/not/exist.csv\n"
                "shortsha  raw/x.txt\n",
                encoding="utf-8",
            )
            res = atlas.lint_packet(str(pdir))
            codes = [e["code"] for e in res["errors"]]
            self.assertEqual(codes.count("INPUTS_BAD_LINE"), 2)
            self.assertIn("INPUTS_UNKNOWN_PATH", codes)

    def test_planted_bad_binding_proof_header_and_fields(self):
        with tempfile.TemporaryDirectory() as td:
            pdir = make_clean_packet(Path(td) / "pkt")
            (pdir / "BINDING_PROOF.csv").write_text("bad,header\n1,2\n", encoding="utf-8")
            res = atlas.lint_packet(str(pdir))
            self.assertIn("PROOF_BAD_HEADER", {e["code"] for e in res["errors"]})

            (pdir / "BINDING_PROOF.csv").write_text(
                f"{PROOF_HDR}\n"
                f"EVD-1,ORG-000001,nothex,https://example.com,2026-12,{GOOD_SHA2},-5,PASS,openai,2026-12-25\n",
                encoding="utf-8",
            )
            res2 = atlas.lint_packet(str(pdir))
            codes2 = {e["code"] for e in res2["errors"]}
            self.assertIn("PROOF_BAD_SHA", codes2)
            self.assertIn("PROOF_BAD_OFFSET", codes2)
            self.assertIn("PROOF_BAD_DATE", codes2)

    def test_planted_audit_fail_and_missing_fields(self):
        with tempfile.TemporaryDirectory() as td:
            pdir = make_clean_packet(Path(td) / "pkt")
            (pdir / "AUDIT.md").write_text("Label: x\nResult: FAIL\nSample: 5\nReviewers: Codex\n", encoding="utf-8")
            res = atlas.lint_packet(str(pdir))
            self.assertIn("AUDIT_RESULT_FAIL", {e["code"] for e in res["errors"]})

    def test_planted_privacy_personal_email_account_url_and_crm(self):
        with tempfile.TemporaryDirectory() as td:
            pdir = make_clean_packet(Path(td) / "pkt")
            (pdir / "candidates.csv").write_text(
                "org_id,source_ref,notes\n"
                "ORG-000001,https://www.example.invalid/~acct9,email acct9@example.invalid from PIC CRM export\n",
                encoding="utf-8",
            )
            res = atlas.lint_packet(str(pdir))
            codes = {e["code"] for e in res["errors"]}
            self.assertIn("PRIVACY_PERSONAL_EMAIL", codes)
            self.assertIn("PRIVACY_ACCOUNT_URL", codes)
            self.assertIn("PRIVACY_PIC_CRM", codes)

    def test_planted_licensed_source_and_staging_pointer(self):
        with tempfile.TemporaryDirectory() as td:
            pdir = make_clean_packet(Path(td) / "pkt")
            (pdir / "candidates.csv").write_text(
                "org_id,source_ref\n"
                "ORG-000001,https://www.plasticsnews.com/rankings/top-100\n"
                "ORG-000001,staging/local_dump.csv\n",
                encoding="utf-8",
            )
            res = atlas.lint_packet(str(pdir))
            codes = {e["code"] for e in res["errors"]}
            self.assertIn("LICENSED_SOURCE_LEAK", codes)
            self.assertIn("STAGING_POINTER", codes)

    def test_planted_invalid_vocab_and_unknown_id_and_size_cap(self):
        with tempfile.TemporaryDirectory() as td:
            pdir = make_clean_packet(Path(td) / "pkt")
            ddir = make_min_data(Path(td) / "data")
            tables = atlas.load_tables(str(ddir))
            rows = ["evidence_id,org_id,processes\n"]
            rows.append("EVD-000001,ORG-000001,totally_fake_process\n")
            rows.append("EVD-000002,ORG-999999,injection_molding\n")
            for i in range(3, 1005):
                rows.append(f"EVD-{i:06d},ORG-000001,injection_molding\n")
            (pdir / "candidates.csv").write_text("".join(rows), encoding="utf-8")
            res = atlas.lint_packet(str(pdir), tables=tables)
            self.assertIn("INVALID_VOCAB", {e["code"] for e in res["errors"]})
            wcodes = {w["code"] for w in res["warnings"]}
            self.assertIn("UNKNOWN_RECORD_ID", wcodes)
            self.assertIn("PR_SIZE_CAP", wcodes)

    def test_planted_subfolder_csv_scanned_and_hidden_dir_counted(self):
        with tempfile.TemporaryDirectory() as td:
            pdir = make_clean_packet(Path(td) / "pkt")
            (pdir / "rows").mkdir()
            (pdir / "rows" / "candidates.csv").write_text(
                "org_id,source_ref,notes\n"
                "ORG-000001,https://www.example.invalid/~acct9,email acct9@example.invalid\n",
                encoding="utf-8",
            )
            (pdir / ".cache").mkdir()
            (pdir / ".cache" / "skip.csv").write_text("org_id\nORG-000001\n", encoding="utf-8")
            res = atlas.lint_packet(str(pdir), strict=True)
            self.assertFalse(res["ok"])
            self.assertEqual(res["stats"]["csv_files"], 3)
            self.assertEqual(res["stats"]["skipped_dirs"], 1)
            codes = {e["code"] for e in res["errors"]}
            self.assertIn("PRIVACY_PERSONAL_EMAIL", codes)
            self.assertIn("PRIVACY_ACCOUNT_URL", codes)
            files = {e["file"] for e in res["errors"]}
            self.assertIn("rows/candidates.csv:2", files)

    def test_planted_ragged_csv_errors_and_scans_overflow(self):
        with tempfile.TemporaryDirectory() as td:
            pdir = make_clean_packet(Path(td) / "pkt")
            (pdir / "candidates.csv").write_text(
                "org_id,processes,notes\n"
                "ORG-000001,injection_molding,ok,acct9@example.invalid,invented_process_xyz,https://www.example.invalid/p?x=1&u=acct9\n"
                "ORG-000001,injection_molding\n",
                encoding="utf-8",
            )
            res = atlas.lint_packet(str(pdir), strict=True)
            self.assertFalse(res["ok"])
            err_pairs = {(e["code"], e["file"]) for e in res["errors"]}
            self.assertIn(("CSV_BAD_WIDTH", "candidates.csv:2"), err_pairs)
            self.assertIn(("CSV_BAD_WIDTH", "candidates.csv:3"), err_pairs)
            self.assertIn(("PRIVACY_PERSONAL_EMAIL", "candidates.csv:2"), err_pairs)
            self.assertIn(("PRIVACY_ACCOUNT_URL", "candidates.csv:2"), err_pairs)

    def test_planted_unknown_record_id_in_proof_and_evidence(self):
        with tempfile.TemporaryDirectory() as td:
            pdir = make_clean_packet(Path(td) / "pkt")
            ddir = make_min_data(Path(td) / "data")
            tables = atlas.load_tables(str(ddir))
            (pdir / "BINDING_PROOF.csv").write_text(
                f"{PROOF_HDR}\n"
                f"EVD-999001,ORG-999999,{GOOD_SHA},https://example.com,2026-12-25,{GOOD_SHA2},12,PASS,openai,2026-12-25\n",
                encoding="utf-8",
            )
            (pdir / "evidence.csv").write_text(
                "evidence_id,record_id,claim_type,source_ref\n"
                "EVD-999002,ORG-999999,scope,https://example.com\n"
                "EVD-999003,EQP-999999,scope,https://example.com\n"
                "EVD-999004,OFFER-999999,scope,https://example.com\n",
                encoding="utf-8",
            )
            res = atlas.lint_packet(str(pdir), tables=tables, strict=True)
            self.assertFalse(res["ok"])
            warn_pairs = {(w["code"], w["file"]) for w in res["warnings"]}
            self.assertIn(("UNKNOWN_RECORD_ID", "BINDING_PROOF.csv:2"), warn_pairs)
            self.assertIn(("UNKNOWN_RECORD_ID", "evidence.csv:2"), warn_pairs)
            self.assertIn(("UNKNOWN_RECORD_ID", "evidence.csv:3"), warn_pairs)
            self.assertIn(("UNKNOWN_RECORD_ID", "evidence.csv:4"), warn_pairs)

    def test_planted_v62_account_urls_use_shared_helper_and_delegation(self):
        with tempfile.TemporaryDirectory() as td:
            pdir = make_clean_packet(Path(td) / "pkt")
            (pdir / "candidates.csv").write_text(
                "org_id,source_ref,notes\n"
                "ORG-000001,https://www.example.invalid/p?x=1&u=acct9,ok\n"
                "ORG-000001,https://www.example.invalid/p?unid=acct9,ok\n"
                "ORG-000001,https://www.example.invalid/~acct9,ok\n"
                "ORG-000001,https://www.example.invalid/p?unid=<id>,placeholder ok\n"
                "ORG-000001,https://www.example.invalid/~<acct>,placeholder ok\n",
                encoding="utf-8",
            )
            res = atlas.lint_packet(str(pdir), strict=True)
            self.assertFalse(res["ok"])
            bad_rows = {e["file"] for e in res["errors"] if e["code"] == "PRIVACY_ACCOUNT_URL"}
            self.assertEqual(bad_rows, {"candidates.csv:2", "candidates.csv:3", "candidates.csv:4"})

            # Verify generic delegation to people_url.url_has_account via check_account_urls
            # without embedding any literal university directory URL in this fixture.
            (pdir / "candidates.csv").write_text(
                "org_id,source_ref,notes\n"
                "ORG-000001,https://directory.example.invalid/p/acct9?u=acct9,delegation check\n",
                encoding="utf-8",
            )
            with mock.patch.object(check_account_urls, "url_has_account", return_value=True) as spy:
                res2 = atlas.lint_packet(str(pdir), strict=True)
            self.assertTrue(spy.called)
            self.assertFalse(res2["ok"])
            self.assertIn(("PRIVACY_ACCOUNT_URL", "candidates.csv:2"), {(e["code"], e["file"]) for e in res2["errors"]})

    def test_bracketed_prose_passes_while_mixed_prose_and_malformed_urls_fail(self):
        with tempfile.TemporaryDirectory() as td:
            pdir = make_clean_packet(Path(td) / "pkt")
            (pdir / "candidates.csv").write_text(
                "org_id,source_ref,notes\n"
                "ORG-000001,https://example.com,see [note 3]\n"
                "ORG-000001,https://example.com,quote cut at [email removed] before the name\n"
                "ORG-000001,https://example.com,contact info@example.com [verified 2026-12-25]\n"
                "ORG-000001,https://www.example.invalid/page [archived],plain note\n"
                "ORG-000001,https://example.com,see https://www.example.invalid/p?x=1&u=acct9 [note 4]\n"
                "ORG-000001,https://example.com,see (https://www.example.invalid/~acct9) in prose\n"
                "ORG-000001,https://www.example.invalid/list?filter[kind]=staff&unid=acct9,bracketed query\n"
                "ORG-000001,https://example.com,see `https://www.example.invalid/x?u=acct9`.\n"
                "ORG-000001,https://www.example.invalid/profile?next=https%3A%2F%2Fwww.example.invalid%2F~acct9,encoded\n"
                "ORG-000001,https://[bad-url,malformed scheme\n"
                "ORG-000001,//[bad-host/p,malformed scheme-relative\n",
                encoding="utf-8",
            )
            res = atlas.lint_packet(str(pdir), strict=True)
            self.assertFalse(res["ok"])
            bad_rows = {e["file"] for e in res["errors"] if e["code"] == "PRIVACY_ACCOUNT_URL"}
            self.assertEqual(bad_rows, {
                "candidates.csv:6",
                "candidates.csv:7",
                "candidates.csv:8",
                "candidates.csv:9",
                "candidates.csv:10",
                "candidates.csv:11",
                "candidates.csv:12",
            })

    def test_planted_empty_csv_header_only_proof_tsv_and_direct_phone(self):
        with tempfile.TemporaryDirectory() as td:
            pdir = make_clean_packet(Path(td) / "pkt")
            (pdir / "empty.csv").write_text("", encoding="utf-8")
            (pdir / "BINDING_PROOF.csv").write_text(f"{PROOF_HDR}\n", encoding="utf-8")
            (pdir / "extra.tsv").write_text("org_id\tnotes\nORG-000001\thello\n", encoding="utf-8")
            (pdir / "candidates.csv").write_text(
                "org_id,notes\n"
                "ORG-000001,direct line 555-0199\n"
                "ORG-000001,mobile: 555-0123\n"
                "ORG-000001,555-0144 (cell)\n"
                "ORG-000001,office 614-555-0100 ext. 441\n"
                "ORG-000001,public switchboard 614-555-0100; direct sales; fuel cell plate\n",
                encoding="utf-8",
            )
            res = atlas.lint_packet(str(pdir), strict=True)
            self.assertFalse(res["ok"])
            wcodes = {w["code"] for w in res["warnings"]}
            self.assertIn("EMPTY_CSV", wcodes)
            self.assertIn("PROOF_EMPTY", wcodes)
            self.assertIn("UNSCANNED_TABULAR", wcodes)
            self.assertEqual(res["stats"]["skipped_tsv_files"], 1)
            phone_rows = {e["file"] for e in res["errors"] if e["code"] == "PRIVACY_DIRECT_PHONE"}
            self.assertEqual(phone_rows, {
                "candidates.csv:2", "candidates.csv:3", "candidates.csv:4", "candidates.csv:5"
            })
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                rc = atlas.main([
                    "--data-dir", str(make_min_data(Path(td) / "data")),
                    "--no-reservation-floor",
                    "lint-packet", str(pdir), "--strict",
                ])
            out = buf.getvalue()
            self.assertEqual(rc, 1)
            self.assertIn("scope: recursive *.csv", out)
            self.assertIn("skipped 1 non-CSV tabular (1 .tsv)", out)

    def test_cli_json_and_real_packet_smoke(self):
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            rc = atlas.main([
                "--data-dir", str(ROOT / "data"),
                "--no-reservation-floor",
                "lint-packet", str(ROOT / "tasks" / "sized-plant-activity-2026-12-25"),
                "--json",
            ])
        payload = json.loads(buf.getvalue())
        self.assertEqual(rc, 0, payload)
        self.assertTrue(payload["ok"])
        self.assertEqual(payload["errors"], [])


if __name__ == "__main__":
    unittest.main()
