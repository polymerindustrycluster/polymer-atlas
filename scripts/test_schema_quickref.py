#!/usr/bin/env python3
"""Parity and planted-defect tests for docs/SCHEMA_QUICKREF.md (IDEA F-07).

Keeps docs/SCHEMA_QUICKREF.md compact (<25 KB) and synchronized with:
  - docs/SCHEMA.md (version + every referenced section heading)
  - docs/schema/vocab.json (all 51 controlled vocabulary keys and value counts)
  - data/ canonical CSV table set

Run from repo root:
  python3 -m unittest -v scripts/test_schema_quickref.py
"""
import json
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
QUICKREF_PATH = ROOT / "docs" / "SCHEMA_QUICKREF.md"
SCHEMA_PATH = ROOT / "docs" / "SCHEMA.md"
VOCAB_PATH = ROOT / "docs" / "schema" / "vocab.json"
DATA_DIR = ROOT / "data"

MAX_BYTES = 25_000
SCHEMA_VER_RE = re.compile(r"^\*\*Version:\*\*\s+(v\d+\.\d+(?:\.\d+)?)\b", re.MULTILINE)
QUICKREF_VER_RE = re.compile(r"^\*\*SCHEMA version:\*\*\s+`(v\d+\.\d+(?:\.\d+)?)`", re.MULTILINE)
VOCAB_ROW_RE = re.compile(r"^\|\s*`([A-Z0-9_]+)`\s*\|\s*(\d+)\s*\|", re.MULTILINE)
HEADING_ROW_RE = re.compile(r"^\|\s*(\d+)\s*\|\s*`(#{2,4}\s+[^`]+)`\s*\|", re.MULTILINE)


def canonical_table_patterns(data_dir: Path) -> set[str]:
    patterns = set()
    for p in sorted(data_dir.glob("*.csv")):
        name = p.name
        if name.startswith("organizations_"):
            patterns.add("data/organizations_*.csv")
        elif name.startswith("sites_"):
            patterns.add("data/sites_*.csv")
        elif name.startswith("evidence_"):
            patterns.add("data/evidence_*.csv")
        elif name.startswith("ipeds_"):
            patterns.add("data/ipeds_*.csv")
        else:
            patterns.add(f"data/{name}")
    return patterns


def check_quickref(
    quickref_text: str,
    schema_text: str,
    vocab_data: dict,
    data_dir: Path = DATA_DIR,
) -> list[str]:
    errors: list[str] = []

    size = len(quickref_text.encode("utf-8"))
    if size > MAX_BYTES:
        errors.append(f"size budget exceeded: {size} bytes > {MAX_BYTES} bytes")

    s_ver_m = SCHEMA_VER_RE.search(schema_text)
    q_ver_m = QUICKREF_VER_RE.search(quickref_text)
    if not s_ver_m:
        errors.append("could not parse **Version:** from docs/SCHEMA.md")
    elif not q_ver_m:
        errors.append("missing **SCHEMA version:** line in docs/SCHEMA_QUICKREF.md")
    elif s_ver_m.group(1) != q_ver_m.group(1):
        errors.append(
            f"version mismatch: docs/SCHEMA.md is {s_ver_m.group(1)} while "
            f"docs/SCHEMA_QUICKREF.md cites {q_ver_m.group(1)} — update docs/SCHEMA_QUICKREF.md"
        )

    expected_vocabs = {
        key: len(meta["values"]) for key, meta in vocab_data.get("vocabularies", {}).items()
    }
    found_vocabs: dict[str, int] = {}
    for key, count_s in VOCAB_ROW_RE.findall(quickref_text):
        if key in found_vocabs:
            errors.append(f"duplicate vocabulary row in quickref: {key}")
        found_vocabs[key] = int(count_s)

    missing_vocabs = sorted(set(expected_vocabs) - set(found_vocabs))
    extra_vocabs = sorted(set(found_vocabs) - set(expected_vocabs))
    if missing_vocabs:
        errors.append(f"missing vocab.json key(s) in quickref: {missing_vocabs}")
    if extra_vocabs:
        errors.append(f"unknown vocabulary key(s) in quickref: {extra_vocabs}")
    for key in sorted(set(expected_vocabs) & set(found_vocabs)):
        if found_vocabs[key] != expected_vocabs[key]:
            errors.append(
                f"stale vocabulary count for {key}: quickref has {found_vocabs[key]}, "
                f"vocab.json has {expected_vocabs[key]}"
            )

    schema_lines = schema_text.splitlines()
    heading_rows = HEADING_ROW_RE.findall(quickref_text)
    if not heading_rows:
        errors.append("missing Section Map heading anchors in docs/SCHEMA_QUICKREF.md")
    for _line_s, heading in heading_rows:
        if not any(ln.startswith(heading) for ln in schema_lines):
            errors.append(f"broken SCHEMA.md heading anchor: {heading!r}")

    for table_pat in sorted(canonical_table_patterns(data_dir)):
        if f"`{table_pat}`" not in quickref_text:
            errors.append(f"missing canonical data table in quickref: {table_pat}")

    return errors


class TestSchemaQuickref(unittest.TestCase):
    parallel_safe = True

    @classmethod
    def setUpClass(cls):
        cls.quickref = QUICKREF_PATH.read_text(encoding="utf-8")
        cls.schema = SCHEMA_PATH.read_text(encoding="utf-8")
        cls.vocab = json.loads(VOCAB_PATH.read_text(encoding="utf-8"))

    def test_live_quickref_passes(self):
        errs = check_quickref(self.quickref, self.schema, self.vocab, DATA_DIR)
        self.assertEqual(errs, [], "\n".join(errs))

    def test_planted_missing_vocab_fails(self):
        tampered = re.sub(r"^\| `PROCESSES` \|.*\n", "", self.quickref, flags=re.MULTILINE)
        errs = check_quickref(tampered, self.schema, self.vocab, DATA_DIR)
        self.assertTrue(any("missing vocab.json key" in e and "PROCESSES" in e for e in errs), errs)

    def test_planted_wrong_vocab_count_fails(self):
        n = len(self.vocab["vocabularies"]["PROCESSES"]["values"])
        tampered = self.quickref.replace(f"| `PROCESSES` | {n} |", f"| `PROCESSES` | {n - 1} |", 1)
        errs = check_quickref(tampered, self.schema, self.vocab, DATA_DIR)
        self.assertTrue(any("stale vocabulary count for PROCESSES" in e for e in errs), errs)

    def test_planted_stale_version_fails(self):
        tampered = QUICKREF_VER_RE.sub("**SCHEMA version:** `v1.0.0`", self.quickref, count=1)
        errs = check_quickref(tampered, self.schema, self.vocab, DATA_DIR)
        self.assertTrue(any("version mismatch" in e for e in errs), errs)

    def test_planted_broken_heading_anchor_fails(self):
        tampered = self.quickref.replace(
            "`### 4.25 Lab Finder tables`", "`### 4.99 Nonexistent section`", 1
        )
        errs = check_quickref(tampered, self.schema, self.vocab, DATA_DIR)
        self.assertTrue(any("broken SCHEMA.md heading anchor" in e for e in errs), errs)

    def test_planted_oversize_quickref_fails(self):
        tampered = self.quickref + ("\n" + "x" * 26_000)
        errs = check_quickref(tampered, self.schema, self.vocab, DATA_DIR)
        self.assertTrue(any("size budget exceeded" in e for e in errs), errs)

    def test_planted_missing_table_fails(self):
        tampered = self.quickref.replace("`data/lab_test_offerings.csv`", "`data/renamed_table.csv`", 1)
        errs = check_quickref(tampered, self.schema, self.vocab, DATA_DIR)
        self.assertTrue(any("missing canonical data table" in e and "lab_test_offerings.csv" in e for e in errs), errs)


if __name__ == "__main__":
    unittest.main()
