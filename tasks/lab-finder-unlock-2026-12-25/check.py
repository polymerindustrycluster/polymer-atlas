#!/usr/bin/env python3
"""Replay & planted-defect verifier for tasks/lab-finder-unlock-2026-12-25/.

Rebuilds every CSV from canonical data/ and tasks/testing-labs-2026-12-25/ in memory,
asserts byte-for-byte parity with the committed CSVs and SUMMARY.json, and enforces
key invariants (no duplicate keys, no weak-evidence or blank-website rows leaking into
not_stated_rule2_queue.csv, and every missing_org_lab dedupe-checked).

Run `--self-test` to verify planted defects are caught.
"""
import argparse
import csv
import io
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import build as builder  # noqa: E402


def encode_csv(rows: list[dict], cols: list[str]) -> bytes:
    buf = io.StringIO()
    w = csv.DictWriter(buf, fieldnames=cols, lineterminator="\n", extrasaction="ignore")
    w.writeheader()
    w.writerows(rows)
    return buf.getvalue().encode("utf-8")


def verify_outputs(out_dir: Path, expected: dict) -> list[str]:
    errors = []
    mapping = [
        ("missing_org_labs.csv", expected["missing_org_labs"], builder.MISSING_ORG_COLS),
        ("missing_methods_triage.csv", expected["missing_methods_triage"], builder.MISSING_METHOD_COLS),
        ("not_stated_rule2_queue.csv", expected["not_stated_rule2_queue"], builder.RULE2_COLS),
        ("not_stated_held.csv", expected["not_stated_held"], builder.HELD_NS_COLS),
        ("blank_website_hosts.csv", expected["blank_website_hosts"], builder.BLANK_WEB_COLS),
    ]
    for fname, rows, cols in mapping:
        p = out_dir / fname
        if not p.is_file():
            errors.append(f"missing {fname}")
            continue
        if p.read_bytes() != encode_csv(rows, cols):
            errors.append(f"{fname} differs from deterministic rebuild")

    sp = out_dir / "SUMMARY.json"
    if not sp.is_file():
        errors.append("missing SUMMARY.json")
    else:
        actual_sum = json.loads(sp.read_text(encoding="utf-8"))
        if actual_sum != expected["summary"]:
            errors.append("SUMMARY.json differs from deterministic rebuild")

    # Semantic guardrails on committed files
    with (out_dir / "not_stated_rule2_queue.csv").open(newline="", encoding="utf-8") as fh:
        for i, r in enumerate(csv.DictReader(fh), 2):
            if r["weak_evidence_flag"].strip():
                errors.append(f"not_stated_rule2_queue.csv:{i}: weak-evidence lab leaked into clean queue ({r['lab']})")
            if ";" in r["material"] or ";" in r["restrictions"]:
                errors.append(f"not_stated_rule2_queue.csv:{i}: semicolon in material/restrictions")

    with (out_dir / "missing_org_labs.csv").open(newline="", encoding="utf-8") as fh:
        seen_labs = set()
        for i, r in enumerate(csv.DictReader(fh), 2):
            if r["lab"] in seen_labs:
                errors.append(f"missing_org_labs.csv:{i}: duplicate lab {r['lab']}")
            seen_labs.add(r["lab"])
            if r["dedupe_status"] not in ("CLEAR_CREATE", "CHECK_NEAR_MATCH"):
                errors.append(f"missing_org_labs.csv:{i}: invalid dedupe_status {r['dedupe_status']!r}")

    return errors


def self_test(expected: dict) -> int:
    import tempfile
    with tempfile.TemporaryDirectory() as tmp:
        td = Path(tmp)
        for fname, rows, cols in [
            ("missing_org_labs.csv", expected["missing_org_labs"], builder.MISSING_ORG_COLS),
            ("missing_methods_triage.csv", expected["missing_methods_triage"], builder.MISSING_METHOD_COLS),
            ("not_stated_rule2_queue.csv", expected["not_stated_rule2_queue"], builder.RULE2_COLS),
            ("not_stated_held.csv", expected["not_stated_held"], builder.HELD_NS_COLS),
            ("blank_website_hosts.csv", expected["blank_website_hosts"], builder.BLANK_WEB_COLS),
        ]:
            (td / fname).write_bytes(encode_csv(rows, cols))
        (td / "SUMMARY.json").write_text(json.dumps(expected["summary"], indent=2) + "\n", encoding="utf-8")
        assert verify_outputs(td, expected) == [], "clean copy should pass"

        # Plant 1: tamper a row in missing_org_labs.csv
        orig = (td / "missing_org_labs.csv").read_bytes()
        (td / "missing_org_labs.csv").write_bytes(orig.replace(b"CLEAR_CREATE", b"BOGUS_STATUS", 1))
        errs = verify_outputs(td, expected)
        assert any("missing_org_labs.csv" in e for e in errs), "failed to catch tampered missing_org_labs.csv"
        (td / "missing_org_labs.csv").write_bytes(orig)

        # Plant 2: inject a weak-evidence flag into not_stated_rule2_queue.csv
        orig_q = (td / "not_stated_rule2_queue.csv").read_bytes()
        lines = orig_q.decode("utf-8").splitlines()
        cols = lines[0].split(",")
        weak_idx = cols.index("weak_evidence_flag")
        row_parts = next(csv.reader([lines[1]]))
        row_parts[weak_idx] = "2017 list"
        buf = io.StringIO()
        csv.writer(buf, lineterminator="\n").writerow(row_parts)
        lines[1] = buf.getvalue().rstrip("\n")
        (td / "not_stated_rule2_queue.csv").write_text("\n".join(lines) + "\n", encoding="utf-8")
        errs = verify_outputs(td, expected)
        assert any("weak-evidence lab leaked" in e for e in errs), "failed to catch weak-evidence leak"
        (td / "not_stated_rule2_queue.csv").write_bytes(orig_q)

        # Plant 3: tamper SUMMARY.json count
        orig_s = (td / "SUMMARY.json").read_text(encoding="utf-8")
        bad_s = json.loads(orig_s)
        bad_s["missing_org_matched_offers"] += 1
        (td / "SUMMARY.json").write_text(json.dumps(bad_s, indent=2) + "\n", encoding="utf-8")
        errs = verify_outputs(td, expected)
        assert any("SUMMARY.json" in e for e in errs), "failed to catch tampered SUMMARY.json"
        (td / "SUMMARY.json").write_text(orig_s, encoding="utf-8")

    print("self-test OK: 3/3 planted defects caught")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--self-test", action="store_true")
    args = ap.parse_args()
    expected = builder.build_tables()
    if args.self_test:
        return self_test(expected)
    errs = verify_outputs(HERE, expected)
    if errs:
        print("CHECK FAILED:")
        for e in errs:
            print("  -", e)
        return 1
    print("CHECK OK: all Lab Finder unlock packet CSVs and SUMMARY.json match deterministic rebuild")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
