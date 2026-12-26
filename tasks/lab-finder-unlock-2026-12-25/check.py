#!/usr/bin/env python3
"""Replay & planted-defect verifier for tasks/lab-finder-unlock-2026-12-25/.

Rebuilds every CSV from canonical data/ and tasks/testing-labs-2026-12-25/ in memory,
asserts byte-for-byte parity with the committed CSVs and SUMMARY.json, checks README.md
headline counts against SUMMARY.json, and enforces semantic invariants across both
dedupe completeness (AGENTS.md §3) and SCHEMA §4.25 offer readiness.

Run `--self-test` to verify planted defects are caught.
"""
import argparse
import csv
import io
import json
import re
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import build as builder  # noqa: E402

VALID_DEDUPE_STATUSES = ("CLEAR_CREATE", "CHECK_NEAR_MATCH", "INCOMPLETE_DEDUPE")
EXPECTED_FILES = (
    ("missing_org_labs.csv", "missing_org_labs", builder.MISSING_ORG_COLS),
    ("missing_org_own_page_failures.csv", "missing_org_own_page_failures", builder.OWN_PAGE_FAIL_COLS),
    ("missing_methods_triage.csv", "missing_methods_triage", builder.MISSING_METHOD_COLS),
    ("not_stated_rule2_queue.csv", "not_stated_rule2_queue", builder.RULE2_COLS),
    ("not_stated_held.csv", "not_stated_held", builder.HELD_NS_COLS),
    ("blank_website_hosts.csv", "blank_website_hosts", builder.BLANK_WEB_COLS),
)


def encode_csv(rows: list[dict], cols: list[str]) -> bytes:
    buf = io.StringIO()
    w = csv.DictWriter(buf, fieldnames=cols, lineterminator="\n", extrasaction="ignore")
    w.writeheader()
    w.writerows(rows)
    return buf.getvalue().encode("utf-8")


def read_csv_rows(path: Path) -> list[dict]:
    with path.open(newline="", encoding="utf-8") as fh:
        return list(csv.DictReader(fh))


def _check_missing_org_rows(out_dir: Path, summary: dict) -> list[str]:
    errors = []
    path = out_dir / "missing_org_labs.csv"
    if not path.is_file():
        return errors
    rows = read_csv_rows(path)
    seen_labs = set()
    counts = {s: 0 for s in VALID_DEDUPE_STATUSES}
    matched_ok = matched_fail = ffs_ok = ffs_fail = top10_ffs = 0
    top10 = set(builder.TOP10_NAMED_LABS)
    for i, r in enumerate(rows, 2):
        lid = r.get("lab", "")
        if lid in seen_labs:
            errors.append(f"missing_org_labs.csv:{i}: duplicate lab {lid}")
        seen_labs.add(lid)
        status = r.get("dedupe_status", "")
        if status not in VALID_DEDUPE_STATUSES:
            errors.append(f"missing_org_labs.csv:{i}: invalid dedupe_status {status!r}")
        else:
            counts[status] += 1
        skipped = (r.get("dedupe_skipped_steps") or "").strip()
        if (not (r.get("street") or "").strip() or skipped) and status == "CLEAR_CREATE":
            errors.append(f"missing_org_labs.csv:{i}: incomplete dedupe marked CLEAR_CREATE ({lid})")
        if "matched_own_page_ok" not in r or "matched_own_page_fail" not in r:
            errors.append(f"missing_org_labs.csv:{i}: missing own_page breakdown columns")
            continue
        m_all = int(r["matched_offers"])
        m_ok, m_fail = int(r["matched_own_page_ok"]), int(r["matched_own_page_fail"])
        f_all = int(r["ffs_matched_offers"])
        f_ok, f_fail = int(r["ffs_matched_own_page_ok"]), int(r["ffs_matched_own_page_fail"])
        if m_ok + m_fail != m_all:
            errors.append(f"missing_org_labs.csv:{i}: own_page split {m_ok}+{m_fail}!={m_all} ({lid})")
        if f_ok + f_fail != f_all:
            errors.append(f"missing_org_labs.csv:{i}: ffs own_page split {f_ok}+{f_fail}!={f_all} ({lid})")
        matched_ok += m_ok
        matched_fail += m_fail
        ffs_ok += f_ok
        ffs_fail += f_fail
        if lid in top10:
            top10_ffs += f_ok
    if summary:
        if sum(counts.values()) != summary.get("missing_org_labs_total"):
            errors.append("missing_org_labs.csv: dedupe status counts do not sum to missing_org_labs_total")
        if counts["CLEAR_CREATE"] != summary.get("missing_org_clear_create"):
            errors.append("missing_org_labs.csv: CLEAR_CREATE count differs from SUMMARY.json")
        if counts["INCOMPLETE_DEDUPE"] != summary.get("missing_org_incomplete_dedupe"):
            errors.append("missing_org_labs.csv: INCOMPLETE_DEDUPE count differs from SUMMARY.json")
        if matched_ok != summary.get("missing_org_matched_own_page_ok"):
            errors.append("missing_org_labs.csv: matched_own_page_ok total differs from SUMMARY.json")
        if matched_fail != summary.get("missing_org_matched_own_page_fail"):
            errors.append("missing_org_labs.csv: matched_own_page_fail total differs from SUMMARY.json")
        if ffs_ok != summary.get("missing_org_ffs_matched_own_page_ok"):
            errors.append("missing_org_labs.csv: ffs_matched_own_page_ok total differs from SUMMARY.json")
        if ffs_fail != summary.get("missing_org_ffs_matched_own_page_fail"):
            errors.append("missing_org_labs.csv: ffs_matched_own_page_fail total differs from SUMMARY.json")
        if top10_ffs != summary.get("top10_named_labs_ffs_matched"):
            errors.append(f"missing_org_labs.csv: top10 fee-match sum {top10_ffs} != SUMMARY.json {summary.get('top10_named_labs_ffs_matched')}")
        part_sum = (
            summary.get("missing_org_matched_own_page_fail", 0)
            + summary.get("missing_org_matched_incomplete_dedupe", 0)
            + summary.get("missing_org_matched_weak_clear_dedupe", 0)
            + summary.get("missing_org_matched_clear_nonweak_candidates", 0)
        )
        if part_sum != summary.get("missing_org_matched_offers"):
            errors.append(f"SUMMARY.json: missing-org matched partition {part_sum} != {summary.get('missing_org_matched_offers')}")
    return errors


def _check_own_page_failures(out_dir: Path, summary: dict) -> list[str]:
    errors = []
    path = out_dir / "missing_org_own_page_failures.csv"
    if not path.is_file():
        return errors
    rows = read_csv_rows(path)
    if summary and len(rows) != summary.get("missing_org_matched_own_page_fail"):
        errors.append(
            f"missing_org_own_page_failures.csv: {len(rows)} rows != SUMMARY.json "
            f"missing_org_matched_own_page_fail ({summary.get('missing_org_matched_own_page_fail')})"
        )
    for i, r in enumerate(rows, 2):
        issue = builder.offer_own_page_issue((r.get("url") or "").strip(), (r.get("listed_website") or "").strip())
        if not issue:
            errors.append(f"missing_org_own_page_failures.csv:{i}: URL passes own_page ({r.get('lab')} {r.get('url')})")
        elif issue != (r.get("failure_reason") or "").strip():
            errors.append(f"missing_org_own_page_failures.csv:{i}: failure_reason {r.get('failure_reason')!r} != {issue!r}")
    return errors


def _check_methods_triage(out_dir: Path, summary: dict) -> list[str]:
    errors = []
    path = out_dir / "missing_methods_triage.csv"
    if not path.is_file():
        return errors
    rows = read_csv_rows(path)
    for i, r in enumerate(rows, 2):
        if "existing_org_own_page_ok_offers" not in r or "existing_org_blocked_offers" not in r:
            errors.append(f"missing_methods_triage.csv:{i}: missing host own_page breakdown columns")
            continue
        tot = int(r["total_confirmed_offers"])
        ex = int(r["existing_org_offers"])
        ex_ok = int(r["existing_org_own_page_ok_offers"])
        ex_blk = int(r["existing_org_blocked_offers"])
        miss = int(r["missing_org_offers"])
        if ex + miss != tot:
            errors.append(f"missing_methods_triage.csv:{i}: {ex}+{miss}!={tot} ({r['norm_code']})")
        if ex_ok + ex_blk != ex:
            errors.append(f"missing_methods_triage.csv:{i}: host split {ex_ok}+{ex_blk}!={ex} ({r['norm_code']})")
    if summary and rows and "existing_org_own_page_ok_offers" in rows[0]:
        top40 = [r for r in rows if r["likely_spec_flag"] == "no"][:builder.TOP40_NONSPEC_COUNT]
        checks = (
            ("top40_nonspec_total_offers", sum(int(r["total_confirmed_offers"]) for r in top40)),
            ("top40_nonspec_existing_org_offers", sum(int(r["existing_org_offers"]) for r in top40)),
            ("top40_nonspec_existing_org_own_page_ok", sum(int(r["existing_org_own_page_ok_offers"]) for r in top40)),
            ("top40_nonspec_existing_org_blocked", sum(int(r["existing_org_blocked_offers"]) for r in top40)),
            ("top40_nonspec_missing_org_offers", sum(int(r["missing_org_offers"]) for r in top40)),
        )
        for key, actual in checks:
            if actual != summary.get(key):
                errors.append(f"missing_methods_triage.csv: {key} {actual} != SUMMARY.json {summary.get(key)}")
    return errors


def _check_not_stated(out_dir: Path, summary: dict) -> list[str]:
    errors = []
    qp = out_dir / "not_stated_rule2_queue.csv"
    hp = out_dir / "not_stated_held.csv"
    q_rows = read_csv_rows(qp) if qp.is_file() else []
    h_rows = read_csv_rows(hp) if hp.is_file() else []
    for i, r in enumerate(q_rows, 2):
        if r["weak_evidence_flag"].strip():
            errors.append(f"not_stated_rule2_queue.csv:{i}: weak-evidence lab leaked into clean queue ({r['lab']})")
        if ";" in r["material"] or ";" in r["restrictions"]:
            errors.append(f"not_stated_rule2_queue.csv:{i}: semicolon in material/restrictions")
    if summary and qp.is_file() and hp.is_file():
        expected_total = summary.get("not_stated_existing_org_matched_total")
        if len(q_rows) + len(h_rows) != expected_total:
            errors.append(
                f"not_stated reconciliation failed: {len(q_rows)}+{len(h_rows)} != {expected_total}"
            )
    return errors


def verify_readme(readme_path: Path, summary: dict) -> list[str]:
    if not readme_path.is_file():
        return ["missing README.md"]
    text = readme_path.read_text(encoding="utf-8")
    errors = []
    clear = summary["missing_org_clear_create"]
    inc = summary["missing_org_incomplete_dedupe"]
    fail = summary["missing_org_matched_own_page_fail"]
    top10 = summary["top10_named_labs_ffs_matched"]
    t40_tot = summary["top40_nonspec_total_offers"]
    t40_miss = summary["top40_nonspec_missing_org_offers"]
    ns_tot = summary["not_stated_existing_org_matched_total"]

    if f"`{clear}` `CLEAR_CREATE`" not in text:
        errors.append(f"README.md: missing exact `{clear}` `CLEAR_CREATE` count")
    if f"`{inc}` `INCOMPLETE_DEDUPE`" not in text:
        errors.append(f"README.md: missing exact `{inc}` `INCOMPLETE_DEDUPE` count")
    if f"**{fail}** fail `lab_finder.own_page`" not in text:
        errors.append(f"README.md: missing exact **{fail}** fail `lab_finder.own_page` count")
    m10 = re.search(r"top 10[^\n]*?\*\*(\d+)\*\*\s+`fee_for_service`", text, re.I)
    if not m10 or int(m10.group(1)) != top10:
        got = m10.group(1) if m10 else "missing"
        errors.append(f"README.md: top 10 fee-match claim {got} != {top10}")
    if f"**{t40_tot}** confirmed coded offers" not in text or f"**{t40_miss}** still lack a host" not in text:
        errors.append(f"README.md: missing top-40 non-spec breakdown ({t40_tot} total, {t40_miss} unhosted)")
    if f"**{ns_tot}** confirmed `not_stated` method-matched offers" not in text:
        errors.append(f"README.md: missing not_stated reconciliation total **{ns_tot}**")
    return errors


def verify_outputs(out_dir: Path, expected: dict) -> list[str]:
    errors = []
    for fname, key, cols in EXPECTED_FILES:
        p = out_dir / fname
        if not p.is_file():
            errors.append(f"missing {fname}")
            continue
        if p.read_bytes() != encode_csv(expected[key], cols):
            errors.append(f"{fname} differs from deterministic rebuild")

    summary = {}
    sp = out_dir / "SUMMARY.json"
    if not sp.is_file():
        errors.append("missing SUMMARY.json")
    else:
        summary = json.loads(sp.read_text(encoding="utf-8"))
        if summary != expected["summary"]:
            errors.append("SUMMARY.json differs from deterministic rebuild")

    errors.extend(_check_missing_org_rows(out_dir, expected["summary"]))
    errors.extend(_check_own_page_failures(out_dir, expected["summary"]))
    errors.extend(_check_methods_triage(out_dir, expected["summary"]))
    errors.extend(_check_not_stated(out_dir, expected["summary"]))
    errors.extend(verify_readme(out_dir / "README.md", expected["summary"]))
    return errors


def _write_clean_copy(td: Path, expected: dict) -> None:
    for fname, key, cols in EXPECTED_FILES:
        (td / fname).write_bytes(encode_csv(expected[key], cols))
    (td / "SUMMARY.json").write_text(json.dumps(expected["summary"], indent=2) + "\n", encoding="utf-8")
    readme_src = HERE / "README.md"
    if readme_src.is_file():
        (td / "README.md").write_text(readme_src.read_text(encoding="utf-8"), encoding="utf-8")


def _check_logic_units() -> int:
    # Synthetic unit tests using reserved test domains only.
    skipped_res = {
        "steps": [
            {"step": 1, "skipped": None, "hits": []},
            {"step": 2, "skipped": None, "hits": []},
            {"step": 3, "skipped": "no --street", "hits": []},
            {"step": 4, "skipped": None, "hits": []},
            {"step": 5, "skipped": None, "hits": []},
        ]
    }
    status, _, skips = builder.classify_dedupe(skipped_res, "https://example.invalid/")
    assert status == "INCOMPLETE_DEDUPE" and skips == ["step3:no --street"], "skipped step 3 must not be CLEAR_CREATE"

    hit_res = {
        "steps": [
            {"step": 1, "skipped": None, "hits": []},
            {"step": 2, "skipped": None, "hits": []},
            {"step": 3, "skipped": None, "hits": [{"id": "SITE-000001", "name": "Example Site"}]},
            {"step": 4, "skipped": None, "hits": []},
            {"step": 5, "skipped": None, "hits": []},
        ]
    }
    status, hits, _ = builder.classify_dedupe(hit_res, "https://example.invalid/")
    assert status == "CHECK_NEAR_MATCH" and hits, "step 3 hit must be CHECK_NEAR_MATCH"

    clear_res = {"steps": [{"step": i, "skipped": None, "hits": []} for i in range(1, 6)]}
    status, _, skips = builder.classify_dedupe(clear_res, "https://example.invalid/")
    assert status == "CLEAR_CREATE" and not skips, "all 5 steps clear must stay CLEAR_CREATE"

    assert builder.offer_own_page_issue(
        "https://sites.google.com/a/example.invalid/lab/service",
        "https://sites.google.com/a/example.invalid/lab/index",
    ) == "off_domain_or_platform_path", "platform path mismatch must fail own_page"
    assert builder.offer_own_page_issue(
        "https://other.example.com/analysis",
        "https://www.example.invalid/",
    ) == "off_domain_or_platform_path", "different domain must fail own_page"
    assert builder.offer_own_page_issue("https://example.com/tests", "https://www.example.com/") == ""
    return 2


def self_test(expected: dict) -> int:
    caught = _check_logic_units()
    with tempfile.TemporaryDirectory() as tmp:
        td = Path(tmp)
        _write_clean_copy(td, expected)
        assert verify_outputs(td, expected) == [], f"clean copy should pass: {verify_outputs(td, expected)}"

        # Plant 1: tamper dedupe_status to invalid value
        orig_mo = (td / "missing_org_labs.csv").read_bytes()
        (td / "missing_org_labs.csv").write_bytes(orig_mo.replace(b"CLEAR_CREATE", b"BOGUS_STATUS", 1))
        errs = verify_outputs(td, expected)
        assert any("invalid dedupe_status" in e for e in errs), "failed to catch invalid dedupe_status"
        caught += 1

        # Plant 2: Blocking 1 — mark blank-street LAB-001 as CLEAR_CREATE with skipped step erased
        (td / "missing_org_labs.csv").write_bytes(orig_mo)
        rows = read_csv_rows(td / "missing_org_labs.csv")
        for r in rows:
            if r["lab"] == "LAB-001":
                r["dedupe_status"] = "CLEAR_CREATE"
                r["dedupe_skipped_steps"] = ""
        (td / "missing_org_labs.csv").write_bytes(encode_csv(rows, builder.MISSING_ORG_COLS))
        errs = verify_outputs(td, expected)
        assert any("incomplete dedupe marked CLEAR_CREATE (LAB-001)" in e for e in errs), "failed to catch skipped-step CLEAR_CREATE"
        caught += 1

        # Plant 3: Blocking 2a — reclassify an own_page failure into matched_own_page_ok
        rows = [dict(r) for r in expected["missing_org_labs"]]
        for r in rows:
            if int(r["matched_own_page_fail"]) > 0:
                r["matched_own_page_ok"] = str(int(r["matched_own_page_ok"]) + int(r["matched_own_page_fail"]))
                r["matched_own_page_fail"] = "0"
                break
        (td / "missing_org_labs.csv").write_bytes(encode_csv(rows, builder.MISSING_ORG_COLS))
        errs = verify_outputs(td, expected)
        assert any("matched_own_page_fail total differs" in e for e in errs), "failed to catch own_page failure leak"
        (td / "missing_org_labs.csv").write_bytes(orig_mo)
        caught += 1

        # Plant 4: Blocking 2a — drop a row from missing_org_own_page_failures.csv
        orig_opf = (td / "missing_org_own_page_failures.csv").read_bytes()
        opf_rows = read_csv_rows(td / "missing_org_own_page_failures.csv")[:-1]
        (td / "missing_org_own_page_failures.csv").write_bytes(encode_csv(opf_rows, builder.OWN_PAGE_FAIL_COLS))
        errs = verify_outputs(td, expected)
        assert any("missing_org_own_page_failures.csv" in e and "rows !=" in e for e in errs), "failed to catch dropped own_page failure"
        (td / "missing_org_own_page_failures.csv").write_bytes(orig_opf)
        caught += 1

        # Plant 5: weak-evidence leak into not_stated_rule2_queue.csv
        orig_q = (td / "not_stated_rule2_queue.csv").read_bytes()
        q_rows = read_csv_rows(td / "not_stated_rule2_queue.csv")
        q_rows[0]["weak_evidence_flag"] = "2017 list"
        (td / "not_stated_rule2_queue.csv").write_bytes(encode_csv(q_rows, builder.RULE2_COLS))
        errs = verify_outputs(td, expected)
        assert any("weak-evidence lab leaked" in e for e in errs), "failed to catch weak-evidence leak"
        (td / "not_stated_rule2_queue.csv").write_bytes(orig_q)
        caught += 1

        # Plant 6: Blocking 2d — drop a row from not_stated_held.csv (break reconciliation)
        orig_h = (td / "not_stated_held.csv").read_bytes()
        h_rows = read_csv_rows(td / "not_stated_held.csv")[:-1]
        (td / "not_stated_held.csv").write_bytes(encode_csv(h_rows, builder.HELD_NS_COLS))
        errs = verify_outputs(td, expected)
        assert any("not_stated reconciliation failed" in e for e in errs), "failed to catch broken not_stated reconciliation"
        (td / "not_stated_held.csv").write_bytes(orig_h)
        caught += 1

        # Plant 7: Blocking 2c — count an unhosted offer as existing_org_own_page_ok_offers
        orig_mm = (td / "missing_methods_triage.csv").read_bytes()
        mm_rows = read_csv_rows(td / "missing_methods_triage.csv")
        mm_rows[0]["existing_org_own_page_ok_offers"] = str(int(mm_rows[0]["existing_org_own_page_ok_offers"]) + 1)
        (td / "missing_methods_triage.csv").write_bytes(encode_csv(mm_rows, builder.MISSING_METHOD_COLS))
        errs = verify_outputs(td, expected)
        assert any("host split" in e for e in errs), "failed to catch unhosted offer counted as host-ready"
        (td / "missing_methods_triage.csv").write_bytes(orig_mm)
        caught += 1

        # Plant 8: Blocking 2b — README top-10 fee-match miscount (241 -> 245)
        orig_rd = (td / "README.md").read_text(encoding="utf-8")
        bad_rd = re.sub(
            r"(top 10[^\n]*?\*\*)\d+(\*\*\s+`fee_for_service`)",
            r"\g<1>245\g<2>",
            orig_rd,
            count=1,
            flags=re.I,
        )
        assert bad_rd != orig_rd, "README.md pattern did not match for plant 8"
        (td / "README.md").write_text(bad_rd, encoding="utf-8")
        errs = verify_outputs(td, expected)
        assert any("top 10 fee-match claim 245" in e for e in errs), "failed to catch README fee-match miscount"
        (td / "README.md").write_text(orig_rd, encoding="utf-8")
        caught += 1

        # Plant 9: tamper SUMMARY.json count
        orig_s = (td / "SUMMARY.json").read_text(encoding="utf-8")
        bad_s = json.loads(orig_s)
        bad_s["missing_org_matched_offers"] += 1
        (td / "SUMMARY.json").write_text(json.dumps(bad_s, indent=2) + "\n", encoding="utf-8")
        errs = verify_outputs(td, expected)
        assert any("SUMMARY.json" in e for e in errs), "failed to catch tampered SUMMARY.json"
        (td / "SUMMARY.json").write_text(orig_s, encoding="utf-8")
        caught += 1

    print(f"self-test OK: {caught}/{caught} planted checks caught")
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
    print("CHECK OK: all Lab Finder unlock packet CSVs, SUMMARY.json, README.md, and semantic invariants passed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
