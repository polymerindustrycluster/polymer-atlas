#!/usr/bin/env python3
"""Read-only PR review pre-flight helper for Polymer Atlas (IDEA F-14).

Summarizes any PR or git commit range into a compact, machine-verified reviewer brief:
  - Review tier required (AGENTS.md §2a rule 4: non-data / mechanical Codex / 2-family data)
  - Exact per-table data/ CSV row, column, tier, status, and created_by deltas
  - PR paperwork & rule checks (QUEUE.md claim, 1,000-row cap, INPUTS.sha256, check.py)
  - Diff-wide privacy (AGENTS.md §6), licensed-source (V-60), staging-pointer (V-67), and forbidden-path scan
  - Optional live validation (`--run-checks`) and a pre-filled `**Review record**` template

Stdlib only. Strictly read-only (never edits repo files or posts to GitHub).

Usage:
  python3 scripts/review_pr.py --base origin/main --head HEAD [--run-checks] [--json]
  python3 scripts/review_pr.py --pr 739 [--json] [--out /tmp/review-739.md]
"""
from __future__ import annotations

import argparse
import csv
import datetime as _dt
import io
import json
import re
import subprocess
import sys
from collections import Counter
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent

MAX_EVIDENCE_ROWS = 1000
MAX_REGISTRY_LINKS = 1000

EMAIL_RE = re.compile(r"(?<![A-Za-z0-9._%+-])([A-Za-z0-9._%+-]+)@([A-Za-z0-9.-]+\.[A-Za-z]{2,})\b")
ROLE_LOCAL = {
    "info", "sales", "contact", "support", "service", "customerservice", "customer-service",
    "help", "inquiries", "inquiry", "hello", "office", "admin", "hr", "careers", "jobs",
    "media", "press", "news", "pr", "marketing", "billing", "orders", "quotes", "quote",
    "rfq", "lab", "labs", "testing", "quality", "ehs", "safety", "compliance", "privacy",
    "legal", "webmaster", "noreply", "no-reply", "general", "feedback", "plastics",
    "polymers", "research", "admissions", "events", "membership", "members", "techsupport",
    "technical", "engineering", "purchasing", "procurement", "export", "import", "shipping",
}
TEST_SAFE_DOMAINS = {"example.com", "example.org", "example.net", "private.example"}
ACCOUNT_URL_RE = re.compile(r"(?:\?u=|/~|\?unid=|researchdirectory\.uc\.edu/p/)", re.I)
CRM_RE = re.compile(r"\b(?:pic\s+crm|crm\s+export)\b", re.I)
LICENSED_RE = re.compile(r"(?:plasticsnews\.com|rubbernews\.com|zoominfo\.com|hoovers\.com|\bdnb\.com)", re.I)
STAGING_RE = re.compile(r"(?:^|[\s(,])(?:staging/|/tmp/|/Users/|/home/|[A-Za-z]:\\)", re.I)

ALLOWED_TOP_FILES = {"README.md", "DECISIONS.md", "AGENTS.md", "CONTRIBUTING.md", "LICENSE"}
ALLOWED_TOP_DIRS = {"data", "docs", "scripts", "tasks"}

PK_BY_TABLE = {
    "organizations": "org_id",
    "sites": "site_id",
    "evidence": "evidence_id",
    "ecosystem": "org_id",
    "people": "person_id",
    "programs": "program_id",
    "equipment": "equipment_id",
    "events": "event_id",
    "event_participation": "participation_id",
    "relationships": "relationship_id",
    "site_capabilities": "capability_id",
    "members": "member_row_id",
    "line_offers": "offer_id",
    "test_methods": "method_id",
    "lab_test_offerings": "offering_id",
    "lab_accreditations": "accreditation_id",
    "accreditation_scope_methods": "scope_method_id",
    "archive_links": "evidence_id",
}


def table_of_data_path(rel_path: str) -> str:
    name = Path(rel_path).name
    if name.startswith("organizations_"):
        return "organizations"
    if name.startswith("sites_"):
        return "sites"
    if name.startswith("evidence_"):
        return "evidence"
    return Path(rel_path).stem


def _parse_csv(text: str) -> tuple[list[str], list[dict[str, str]]]:
    if not text.strip():
        return [], []
    rdr = csv.DictReader(io.StringIO(text.replace("\r\n", "\n"), newline=""))
    return list(rdr.fieldnames or []), list(rdr)


def _row_key(row: dict[str, str], table: str, cols: list[str]) -> str:
    pk = PK_BY_TABLE.get(table)
    if pk and pk in row:
        return row[pk]
    if table == "registry_links":
        return "|".join(row.get(c, "") for c in ("org_id", "registry", "registry_id", "site_id"))
    if table == "people_identifiers":
        return "|".join(row.get(c, "") for c in ("person_id", "identifier_type", "identifier_id"))
    if table == "value_basis":
        return "|".join(row.get(c, "") for c in ("record_table", "record_id", "field", "value"))
    return "|".join(row.get(c, "") for c in cols[:3])


def analyze_csv_diff(base_text: str, head_text: str, rel_path: str) -> dict[str, Any]:
    """Compute exact row, column, tier, status, and created_by deltas for one data/*.csv file."""
    table = table_of_data_path(rel_path)
    b_cols, b_rows = _parse_csv(base_text)
    h_cols, h_rows = _parse_csv(head_text)
    cols = h_cols or b_cols

    b_map = {_row_key(r, table, b_cols): r for r in b_rows}
    h_map = {_row_key(r, table, h_cols): r for r in h_rows}

    added_keys = [k for k in h_map if k not in b_map]
    removed_keys = [k for k in b_map if k not in h_map]
    common_keys = [k for k in h_map if k in b_map]

    col_changes: Counter[str] = Counter()
    tier_changes: Counter[str] = Counter()
    status_changes: Counter[str] = Counter()
    added_tiers: Counter[str] = Counter()
    new_created_by: Counter[str] = Counter()
    modified_keys: list[str] = []

    status_col = "operating_status" if table == "sites" else "status"

    for k in added_keys:
        r = h_map[k]
        if "verification_tier" in r:
            added_tiers[r.get("verification_tier") or "(blank)"] += 1
        if "created_by" in r and (r.get("created_by") or "").strip():
            new_created_by[r["created_by"].strip()] += 1

    for k in common_keys:
        br, hr = b_map[k], h_map[k]
        diffs = [c for c in cols if br.get(c, "") != hr.get(c, "")]
        if not diffs:
            continue
        modified_keys.append(k)
        for c in diffs:
            col_changes[c] += 1
        if "verification_tier" in diffs:
            tier_changes[f"{br.get('verification_tier','')}->{hr.get('verification_tier','')}"] += 1
        if status_col in diffs:
            status_changes[f"{br.get(status_col,'')}->{hr.get(status_col,'')}"] += 1

    return {
        "file": rel_path,
        "table": table,
        "header_changed": bool(b_cols and h_cols and b_cols != h_cols),
        "rows_added": len(added_keys),
        "rows_removed": len(removed_keys),
        "rows_modified": len(modified_keys),
        "columns_changed": dict(col_changes.most_common()),
        "added_tiers": dict(added_tiers),
        "tier_changes": dict(tier_changes),
        "status_changes": dict(status_changes),
        "new_created_by": dict(new_created_by),
        "sample_ids": (added_keys + modified_keys)[:5],
    }


def _scan_text_value(
    content: str,
    cur_file: str,
    findings: list[dict[str, str]],
    *,
    is_data: bool,
    is_task_csv: bool,
    is_test: bool,
    context_label: str = "",
) -> None:
    prefix = f"{context_label}: " if context_label else ""
    for m in EMAIL_RE.finditer(content):
        local, dom = m.group(1).lower(), m.group(2).lower()
        if local in ROLE_LOCAL:
            continue
        if is_test and dom in TEST_SAFE_DOMAINS:
            continue
        if is_data or is_task_csv or not is_test:
            findings.append({"severity": "BLOCKING", "code": "PRIVACY_PERSONAL_EMAIL", "file": cur_file,
                             "detail": f"{prefix}non-role email added ({local[0]}***@{dom}) — check AGENTS.md §6"})

    if (is_data or is_task_csv) and ACCOUNT_URL_RE.search(content):
        findings.append({"severity": "BLOCKING", "code": "PRIVACY_ACCOUNT_URL", "file": cur_file,
                         "detail": f"{prefix}personal-account URL pattern (?u=, /~, ?unid=, researchdirectory.uc.edu/p/) added (V-62)"})

    if (is_data or is_task_csv) and CRM_RE.search(content):
        findings.append({"severity": "BLOCKING", "code": "PRIVACY_PIC_CRM", "file": cur_file,
                         "detail": f"{prefix}PIC CRM reference added (V-50)"})

    if (is_data or is_task_csv) and LICENSED_RE.search(content):
        findings.append({"severity": "BLOCKING", "code": "LICENSED_SOURCE_LEAK", "file": cur_file,
                         "detail": f"{prefix}licensed-only source domain cited in data/ or task CSV (AGENTS.md §5, V-60)"})

    if is_data and STAGING_RE.search(content):
        findings.append({"severity": "BLOCKING", "code": "STAGING_POINTER", "file": cur_file,
                         "detail": f"{prefix}local/staging path pointer in data/ cell (V-67): {content[:80]!r}"})


def scan_data_cells(data_pairs: dict[str, tuple[str, str]]) -> list[dict[str, str]]:
    """Scan ONLY newly added rows and newly modified cell values in data/*.csv (never untouched legacy cells)."""
    findings: list[dict[str, str]] = []
    for rel_path, (base_text, head_text) in sorted(data_pairs.items()):
        table = table_of_data_path(rel_path)
        b_cols, b_rows = _parse_csv(base_text)
        h_cols, h_rows = _parse_csv(head_text)
        cols = h_cols or b_cols
        b_map = {_row_key(r, table, b_cols): r for r in b_rows}
        for r in h_rows:
            k = _row_key(r, table, h_cols)
            br = b_map.get(k)
            if br is None:
                for col in cols:
                    val = (r.get(col) or "").strip()
                    if val:
                        _scan_text_value(val, rel_path, findings, is_data=True, is_task_csv=False, is_test=False,
                                         context_label=f"{k}.{col}")
            else:
                for col in cols:
                    val = (r.get(col) or "").strip()
                    if val and val != (br.get(col) or "").strip():
                        _scan_text_value(val, rel_path, findings, is_data=True, is_task_csv=False, is_test=False,
                                         context_label=f"{k}.{col}")
    return findings


def scan_added_lines(diff_text: str, changed_files: list[str], *, skip_data_csv: bool = False) -> list[dict[str, str]]:
    """Scan added lines in a unified diff and changed paths for privacy/licensed/staging/path defects."""
    findings: list[dict[str, str]] = []

    for f in changed_files:
        parts = Path(f).parts
        if f.endswith(".db") or f.endswith("_all.csv") or (parts and parts[0] == "build"):
            findings.append({"severity": "BLOCKING", "code": "FORBIDDEN_GENERATED_FILE", "file": f,
                             "detail": "generated build/, .db, or *_all.csv artifact must never be committed (AGENTS.md §1)"})
        elif len(parts) == 1 and f not in ALLOWED_TOP_FILES:
            findings.append({"severity": "WARN", "code": "UNEXPECTED_ROOT_FILE", "file": f,
                             "detail": "root-level file outside standard repo layout"})
        elif len(parts) > 1 and parts[0] not in ALLOWED_TOP_DIRS:
            findings.append({"severity": "WARN", "code": "UNEXPECTED_TOP_DIR", "file": f,
                             "detail": f"top-level directory {parts[0]!r} is outside data/, docs/, scripts/, tasks/"})

    cur_file = ""
    for line in diff_text.splitlines():
        if line.startswith("+++ b/"):
            cur_file = line[6:].strip()
            continue
        if not line.startswith("+") or line.startswith("+++"):
            continue
        if skip_data_csv and cur_file.startswith("data/") and cur_file.endswith(".csv"):
            continue
        content = line[1:]
        is_test = bool(re.search(r"(^|/)test_[^/]+\.py$", cur_file)) or cur_file.endswith("/check.py")
        is_data = cur_file.startswith("data/")
        is_task_csv = cur_file.startswith("tasks/") and cur_file.lower().endswith(".csv")
        _scan_text_value(content, cur_file, findings, is_data=is_data, is_task_csv=is_task_csv, is_test=is_test)

    # Deduplicate identical (code, file, detail) triples while preserving order
    seen = set()
    uniq = []
    for item in findings:
        key = (item["code"], item["file"], item["detail"])
        if key not in seen:
            seen.add(key)
            uniq.append(item)
    return uniq


def extract_built_by(pr_body: str, task_readmes: dict[str, str]) -> str:
    for text in [pr_body, *task_readmes.values()]:
        m = re.search(r"^\s*(?:[-*]\s*)?(?:\*\*)?Built by:(?:\*\*)?\s*(\S[^\n]*)", text or "", re.M | re.I)
        if m:
            return m.group(1).strip()
    return "(not stated)"


def classify_review_tier(changed_files: list[str], evd_added: int, reg_added: int) -> dict[str, Any]:
    touches_data = any(f.startswith("data/") for f in changed_files)
    has_check_py = any(re.match(r"^tasks/[^/]+/check\.py$", f) for f in changed_files)
    if not touches_data:
        return {
            "tier": "non_data",
            "required_reviews": 1,
            "rule": "1 review record from a model family other than the builder's (AGENTS.md §2a rule 4)",
        }
    if evd_added == 0 and reg_added == 0 and has_check_py:
        return {
            "tier": "mechanical_data_candidate",
            "required_reviews": 1,
            "rule": "Eligible for 1 Codex (OpenAI) review if pure scripted rule with zero judgment and planted-defect check (2026-11-24 ruling); otherwise 2 model families",
        }
    return {
        "tier": "data_with_judgment_or_evidence",
        "required_reviews": 2,
        "rule": "2 review records from distinct model families at current head SHA (AGENTS.md §2a rule 4)",
    }


def check_paperwork(
    pr_body: str,
    changed_files: list[str],
    evd_added: int,
    reg_added: int,
    added_decisions_lines: list[str],
    branch: str,
) -> list[dict[str, str]]:
    notes: list[dict[str, str]] = []
    if "tasks/QUEUE.md" not in changed_files:
        notes.append({"severity": "WARN", "code": "NO_QUEUE_CLAIM", "detail": "tasks/QUEUE.md not updated in this diff (AGENTS.md §2 rule 1)"})

    if evd_added > MAX_EVIDENCE_ROWS or reg_added > MAX_REGISTRY_LINKS:
        waived = any(
            branch and re.search(r"size waiver", ln, re.I) and branch in re.findall(r"\bbranch=(\S+)", ln)
            for ln in added_decisions_lines
        )
        if not waived:
            notes.append({
                "severity": "BLOCKING", "code": "PR_SIZE_CAP",
                "detail": f"adds {evd_added} evidence rows / {reg_added} registry links (>1,000 cap) without DECISIONS.md size waiver for branch={branch!r}",
            })

    if evd_added > 0 or reg_added > 0:
        if not any(re.match(r"^tasks/[^/]+/INPUTS\.sha256$", f) for f in changed_files):
            notes.append({"severity": "BLOCKING", "code": "MISSING_INPUTS_SHA256",
                          "detail": "adds evidence/registry links without tasks/<folder>/INPUTS.sha256 (AGENTS.md §2a rule 6)"})
        if not any(re.match(r"^tasks/[^/]+/check\.py$", f) for f in changed_files):
            notes.append({"severity": "BLOCKING", "code": "MISSING_TASK_CHECK_PY",
                          "detail": "adds evidence/registry links without tasks/<folder>/check.py (AGENTS.md §2a rule 2)"})

    if pr_body:
        for field in ("Built by:", "Sources:", "Claim:"):
            if not re.search(re.escape(field), pr_body, re.I):
                notes.append({"severity": "WARN", "code": "PR_BODY_FIELD", "detail": f"PR description missing {field!r}"})
    return notes


def build_review_packet(
    *,
    changed_files: list[str],
    diff_text: str,
    data_pairs: dict[str, tuple[str, str]],
    task_readmes: dict[str, str],
    added_decisions_lines: list[str],
    pr_meta: dict[str, Any] | None = None,
    checks_run: dict[str, str] | None = None,
) -> dict[str, Any]:
    pr_meta = pr_meta or {}
    csv_diffs = [analyze_csv_diff(b, h, p) for p, (b, h) in sorted(data_pairs.items())]

    evd_added = sum(d["rows_added"] for d in csv_diffs if d["table"] == "evidence")
    reg_added = sum(d["rows_added"] for d in csv_diffs if d["table"] == "registry_links")
    total_rows_added = sum(d["rows_added"] for d in csv_diffs)
    total_rows_removed = sum(d["rows_removed"] for d in csv_diffs)
    total_rows_modified = sum(d["rows_modified"] for d in csv_diffs)

    built_by = extract_built_by(pr_meta.get("body", ""), task_readmes)
    tier_info = classify_review_tier(changed_files, evd_added, reg_added)
    diff_findings = scan_data_cells(data_pairs) + scan_added_lines(
        diff_text, changed_files, skip_data_csv=bool(data_pairs)
    )
    paperwork_findings = check_paperwork(
        pr_meta.get("body", ""),
        changed_files,
        evd_added,
        reg_added,
        added_decisions_lines,
        pr_meta.get("branch", ""),
    )

    blocking = [f for f in diff_findings + paperwork_findings if f["severity"] == "BLOCKING"]
    warnings = [f for f in diff_findings + paperwork_findings if f["severity"] != "BLOCKING"]

    return {
        "generated_utc": _dt.datetime.now(_dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "pr": {
            "number": pr_meta.get("number"),
            "title": pr_meta.get("title", ""),
            "branch": pr_meta.get("branch", ""),
            "head_sha": pr_meta.get("head_sha", ""),
            "base_ref": pr_meta.get("base_ref", ""),
            "existing_review_records": pr_meta.get("existing_review_records", 0),
        },
        "built_by": built_by,
        "review_tier": tier_info,
        "file_counts": {
            "total_changed": len(changed_files),
            "data_files": sum(1 for f in changed_files if f.startswith("data/")),
            "script_files": sum(1 for f in changed_files if f.startswith("scripts/")),
            "doc_files": sum(1 for f in changed_files if f.startswith("docs/") or f == "README.md"),
            "task_files": sum(1 for f in changed_files if f.startswith("tasks/")),
        },
        "data_summary": {
            "rows_added": total_rows_added,
            "rows_removed": total_rows_removed,
            "rows_modified": total_rows_modified,
            "evidence_rows_added": evd_added,
            "registry_links_added": reg_added,
            "tables_touched": sorted({d["table"] for d in csv_diffs}),
            "per_file": csv_diffs,
        },
        "blocking_findings": blocking,
        "warnings": warnings,
        "checks_run": checks_run or {},
        "changed_files": changed_files,
    }


def render_markdown(pkt: dict[str, Any]) -> str:
    pr = pkt["pr"]
    rt = pkt["review_tier"]
    fc = pkt["file_counts"]
    ds = pkt["data_summary"]
    hdr = f"PR #{pr['number']} — {pr['title']}" if pr.get("number") else f"Branch `{pr.get('branch') or 'HEAD'}` vs `{pr.get('base_ref') or 'base'}`"

    lines = [
        f"# PR Review Pre-Flight Brief: {hdr}",
        "",
        f"- **Head SHA:** `{pr.get('head_sha') or 'unknown'}`",
        f"- **Built by:** {pkt['built_by']}",
        f"- **Review tier:** `{rt['tier']}` — {rt['rule']}",
        f"- **Existing `**Review record**` comments on PR:** {pr.get('existing_review_records', 0)}",
        f"- **Files changed:** {fc['total_changed']} total (`data/` {fc['data_files']}, `scripts/` {fc['script_files']}, `docs/` {fc['doc_files']}, `tasks/` {fc['task_files']})",
        f"- **Data row delta:** +{ds['rows_added']} added, ~{ds['rows_modified']} modified, -{ds['rows_removed']} removed (evidence +{ds['evidence_rows_added']}, registry links +{ds['registry_links_added']})",
        "",
    ]

    if pkt["blocking_findings"]:
        lines.append("## BLOCKING Findings (Must Fix Before Approve)")
        lines.append("")
        for f in pkt["blocking_findings"]:
            loc = f" (`{f['file']}`)" if f.get("file") else ""
            lines.append(f"- **[{f['code']}]**{loc}: {f['detail']}")
        lines.append("")
    else:
        lines.append("## Pre-Flight Automated Scan: 0 BLOCKING Findings")
        lines.append("")

    if pkt["warnings"]:
        lines.append("## Warnings / Follow-Up Notes")
        lines.append("")
        for w in pkt["warnings"]:
            loc = f" (`{w['file']}`)" if w.get("file") else ""
            lines.append(f"- **[{w['code']}]**{loc}: {w['detail']}")
        lines.append("")

    if ds["per_file"]:
        lines.append("## `data/` Per-File Row & Column Delta")
        lines.append("")
        lines.append("| File | Table | +Added | ~Modified | -Removed | Columns Changed | Sample IDs |")
        lines.append("|---|---|---:|---:|---:|---|---|")
        for d in ds["per_file"]:
            cols_s = ", ".join(f"`{k}` ({v})" for k, v in list(d["columns_changed"].items())[:5]) or "—"
            ids_s = ", ".join(f"`{x}`" for x in d["sample_ids"]) or "—"
            lines.append(f"| `{d['file']}` | `{d['table']}` | {d['rows_added']} | {d['rows_modified']} | {d['rows_removed']} | {cols_s} | {ids_s} |")
        lines.append("")

    if pkt["checks_run"]:
        lines.append("## Checks Verified")
        lines.append("")
        for k, v in pkt["checks_run"].items():
            lines.append(f"- `{k}`: {v}")
        lines.append("")

    sha_short = (pr.get("head_sha") or "<head-sha>")[:10]
    lines.extend([
        "## Ready-to-Paste Review Record Template",
        "",
        "```markdown",
        "**Review record**",
        f"- **Reviewer:** <Model Name> (<Model Family — must differ from {pkt['built_by']}>)",
        f"- **Head SHA:** `{sha_short}`",
        "- **Verdict:** APPROVE | REFUTE",
        f"- **Checked:** diff across {fc['total_changed']} file(s) (data rows: +{ds['rows_added']}/~{ds['rows_modified']}/-{ds['rows_removed']}), privacy/licensed/staging scan (0 blocking), CI green.",
        "- **Findings:** None (or list BLOCKING / FOLLOW-UP items).",
        "```",
        "",
    ])
    return "\n".join(lines)


def _git(args: list[str], cwd: Path = ROOT, check: bool = True) -> str:
    proc = subprocess.run(["git", *args], cwd=cwd, capture_output=True, text=True)
    if check and proc.returncode != 0:
        raise RuntimeError(f"git {' '.join(args)} failed: {proc.stderr.strip()}")
    return proc.stdout


def _git_show_optional(ref: str, rel_path: str, cwd: Path = ROOT) -> str:
    proc = subprocess.run(["git", "show", f"{ref}:{rel_path}"], cwd=cwd, capture_output=True, text=True)
    return proc.stdout if proc.returncode == 0 else ""


def inspect_git_range(base_ref: str, head_ref: str, pr_meta: dict[str, Any] | None = None, run_checks: bool = False) -> dict[str, Any]:
    mb = _git(["merge-base", base_ref, head_ref]).strip()
    head_sha = _git(["rev-parse", head_ref]).strip()
    changed_files = [ln.strip() for ln in _git(["diff", "--name-only", f"{mb}..{head_ref}"]).splitlines() if ln.strip()]
    diff_text = _git(["diff", "--unified=0", f"{mb}..{head_ref}"])

    data_pairs: dict[str, tuple[str, str]] = {}
    task_readmes: dict[str, str] = {}
    for f in changed_files:
        if f.startswith("data/") and f.endswith(".csv"):
            data_pairs[f] = (_git_show_optional(mb, f), _git_show_optional(head_ref, f))
        elif re.match(r"^tasks/[^/]+/README\.md$", f):
            task_readmes[f] = _git_show_optional(head_ref, f)

    added_decisions: list[str] = []
    if "DECISIONS.md" in changed_files:
        d_diff = _git(["diff", "--unified=0", f"{mb}..{head_ref}", "--", "DECISIONS.md"])
        added_decisions = [ln[1:] for ln in d_diff.splitlines() if ln.startswith("+") and not ln.startswith("+++")]

    meta = dict(pr_meta or {})
    meta.setdefault("base_ref", base_ref)
    meta.setdefault("head_sha", head_sha)
    if not meta.get("branch"):
        meta["branch"] = _git(["rev-parse", "--abbrev-ref", head_ref]).strip()

    checks: dict[str, str] = {}
    if run_checks:
        for label, cmd in (
            ("validate.py", [sys.executable, str(ROOT / "scripts" / "validate.py")]),
            ("check_row_loss.py", [sys.executable, str(ROOT / "scripts" / "check_row_loss.py"), "--base", base_ref]),
        ):
            p = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True)
            checks[label] = "PASS" if p.returncode == 0 else f"FAIL (exit {p.returncode})"

    return build_review_packet(
        changed_files=changed_files,
        diff_text=diff_text,
        data_pairs=data_pairs,
        task_readmes=task_readmes,
        added_decisions_lines=added_decisions,
        pr_meta=meta,
        checks_run=checks,
    )


def inspect_github_pr(pr_number: int) -> dict[str, Any]:
    raw = subprocess.check_output(
        ["gh", "pr", "view", str(pr_number), "--json",
         "number,title,body,baseRefName,headRefName,headRefOid,comments,statusCheckRollup"],
        cwd=ROOT, text=True,
    )
    info = json.loads(raw)
    review_records = sum(
        1 for c in info.get("comments", [])
        if "**Review record**" in (c.get("body") or "")
    )
    checks = {}
    for chk in info.get("statusCheckRollup", []):
        name = chk.get("name") or chk.get("context") or "check"
        status = chk.get("conclusion") or chk.get("state") or chk.get("status") or "UNKNOWN"
        checks[name] = status

    # Fetch PR head ref into FETCH_HEAD (read-only on working tree)
    base_ref = f"origin/{info['baseRefName']}"
    _git(["fetch", "origin", f"pull/{pr_number}/head"])
    pr_meta = {
        "number": info["number"],
        "title": info["title"],
        "body": info.get("body", ""),
        "branch": info["headRefName"],
        "head_sha": info["headRefOid"],
        "base_ref": base_ref,
        "existing_review_records": review_records,
    }
    pkt = inspect_git_range(base_ref, "FETCH_HEAD", pr_meta=pr_meta, run_checks=False)
    pkt["checks_run"] = checks
    return pkt


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--pr", type=int, default=None, help="GitHub PR number to inspect via gh + git fetch")
    ap.add_argument("--base", default="origin/main", help="Base git ref (default: origin/main)")
    ap.add_argument("--head", default="HEAD", help="Head git ref (default: HEAD)")
    ap.add_argument("--run-checks", action="store_true", help="Run validate.py and check_row_loss.py on current tree")
    ap.add_argument("--json", action="store_true", help="Output JSON instead of Markdown")
    ap.add_argument("--out", default=None, help="Write output to file instead of stdout")
    args = ap.parse_args(argv)

    pkt = inspect_github_pr(args.pr) if args.pr is not None else inspect_git_range(args.base, args.head, run_checks=args.run_checks)
    out = json.dumps(pkt, indent=2) + "\n" if args.json else render_markdown(pkt)
    if args.out:
        Path(args.out).write_text(out, encoding="utf-8")
    else:
        sys.stdout.write(out)
    return 1 if pkt["blocking_findings"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
