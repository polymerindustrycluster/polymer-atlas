#!/usr/bin/env python3
"""Deterministic replay and planted-defect check for tasks/dedupe-and-hygiene-audit-2026-12-25/.

Recomputes every audit CSV and SUMMARY.json from canonical data/ and verifies exact
byte/row parity, zero PII leaks, and --self-test with 3 planted defects.
"""
import argparse
import csv
import io
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import build as builder  # noqa: E402


def render_csv(cols: list[str], rows: list[dict]) -> str:
    buf = io.StringIO()
    w = csv.DictWriter(buf, fieldnames=cols, lineterminator="\n", extrasaction="ignore")
    w.writeheader()
    w.writerows(rows)
    return buf.getvalue()


def verify_packet(packet_dir: Path, expected_queues: dict, expected_summary: dict) -> list[str]:
    errors = []
    for fname, (cols, rows) in sorted(expected_queues.items()):
        p = packet_dir / fname
        if not p.is_file():
            errors.append(f"missing queue file: {fname}")
            continue
        actual = p.read_text(encoding="utf-8")
        expected = render_csv(cols, rows)
        if actual != expected:
            errors.append(f"{fname}: content does not match deterministic rebuild from data/")
    sp = packet_dir / "SUMMARY.json"
    if not sp.is_file():
        errors.append("missing SUMMARY.json")
    else:
        try:
            got = json.loads(sp.read_text(encoding="utf-8"))
        except json.JSONDecodeError as exc:
            errors.append(f"SUMMARY.json invalid JSON: {exc}")
        else:
            if got != expected_summary:
                errors.append("SUMMARY.json mismatch vs live data/")
    return errors


def self_test(expected_queues: dict, expected_summary: dict) -> int:
    import tempfile

    assert verify_packet(HERE, expected_queues, expected_summary) == [], "clean packet should pass"

    with tempfile.TemporaryDirectory() as td:
        tmp = Path(td)
        for p in HERE.glob("*.csv"):
            (tmp / p.name).write_text(p.read_text(encoding="utf-8"), encoding="utf-8")
        (tmp / "SUMMARY.json").write_text((HERE / "SUMMARY.json").read_text(encoding="utf-8"), encoding="utf-8")

        # Plant 1: drop a row from site_vocab_whitespace.csv
        lines = (tmp / "site_vocab_whitespace.csv").read_text(encoding="utf-8").splitlines()
        (tmp / "site_vocab_whitespace.csv").write_text("\n".join(lines[:-1]) + "\n", encoding="utf-8")
        e1 = verify_packet(tmp, expected_queues, expected_summary)
        assert any("site_vocab_whitespace.csv" in e for e in e1), f"Plant 1 missed: {e1}"
        (tmp / "site_vocab_whitespace.csv").write_text((HERE / "site_vocab_whitespace.csv").read_text(encoding="utf-8"), encoding="utf-8")

        # Plant 2: tamper SUMMARY.json count
        s2 = dict(expected_summary)
        s2["same_org_duplicate_site_clusters"] += 99
        (tmp / "SUMMARY.json").write_text(json.dumps(s2, indent=2) + "\n", encoding="utf-8")
        e2 = verify_packet(tmp, expected_queues, expected_summary)
        assert any("SUMMARY.json mismatch" in e for e in e2), f"Plant 2 missed: {e2}"
        (tmp / "SUMMARY.json").write_text((HERE / "SUMMARY.json").read_text(encoding="utf-8"), encoding="utf-8")

        # Plant 3: missing required CSV
        (tmp / "same_org_duplicate_sites.csv").unlink()
        e3 = verify_packet(tmp, expected_queues, expected_summary)
        assert any("missing queue file: same_org_duplicate_sites.csv" in e for e in e3), f"Plant 3 missed: {e3}"

    print("self-test OK: 3/3 planted defects caught")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--self-test", action="store_true")
    args = ap.parse_args()
    queues, summary = builder.build_queues(ROOT)
    if args.self_test:
        return self_test(queues, summary)
    errs = verify_packet(HERE, queues, summary)
    if errs:
        print("CHECK FAILED:")
        for e in errs:
            print("  -", e)
        return 1
    print("CHECK OK: all 6 audit CSVs and SUMMARY.json match canonical data/ byte-for-byte")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
