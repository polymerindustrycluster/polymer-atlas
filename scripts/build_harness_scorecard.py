#!/usr/bin/env python3
"""Build a deterministic Harness & Audit Scorecard from canonical CSVs and AUDIT.md receipts (IDEA F-09).

Stdlib only. Read-only against data/, tasks/*/AUDIT.md, tasks/working-rules-2026-11-22/audit_baseline.txt,
and scripts/validate_debt_baseline.json.

Usage:
  python3 scripts/build_harness_scorecard.py --date 2026-12-25 --out docs/reviews/HARNESS_SCORECARD_2026-12-25.md
  python3 scripts/build_harness_scorecard.py --date 2026-12-25 --check docs/reviews/HARNESS_SCORECARD_2026-12-25.md
  python3 scripts/build_harness_scorecard.py --json
"""
import argparse
import csv
import datetime
import json
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT / "scripts") not in sys.path:
    sys.path.insert(0, str(ROOT / "scripts"))

import check_pr_rules  # noqa: E402

URL_RE = re.compile(r"https?://\S+", re.I)


def classify_harness(label: str) -> str:
    """Deterministic bucket for a created_by label (documented in output report)."""
    s = (label or "").strip().lower()
    if not s:
        return "blank"
    if "antigravity" in s:
        return "antigravity"
    if "claude" in s or "opus" in s or "sonnet" in s:
        return "claude_code"
    if "codex" in s or "gpt" in s or "openai" in s:
        return "codex"
    if "grok" in s:
        return "grok"
    if "spaghetti" in s or "integrator" in s or s.startswith("pass-"):
        return "integrator_or_spaghetti"
    return "named_lane_or_other"


def read_shards(data_dir: Path, pattern: str) -> list[dict]:
    rows = []
    for p in sorted(data_dir.glob(pattern)):
        with p.open(newline="", encoding="utf-8") as fh:
            rows.extend(csv.DictReader(fh))
    return rows


def read_csv(path: Path) -> list[dict]:
    if not path.is_file():
        return []
    with path.open(newline="", encoding="utf-8") as fh:
        return list(csv.DictReader(fh))


def collect_scorecard(repo_root: Path = ROOT) -> dict:
    data_dir = repo_root / "data"
    tasks_dir = repo_root / "tasks"

    evds = read_shards(data_dir, "evidence_*.csv")
    orgs = read_shards(data_dir, "organizations_*.csv")
    sites = read_shards(data_dir, "sites_*.csv")
    arch_ids = {r.get("evidence_id", "").strip() for r in read_csv(data_dir / "archive_links.csv") if r.get("evidence_id")}

    # Parse AUDIT.md receipts using scripts/check_pr_rules.parse_audit()
    audit_pass: set[str] = set()
    audit_fail: set[str] = set()
    audit_files = 0
    audit_invalid = 0
    for p in sorted(tasks_dir.glob("*/AUDIT.md")):
        audit_files += 1
        labels, result, why_not = check_pr_rules.parse_audit(p.read_text(encoding="utf-8", errors="replace"))
        if why_not or not result:
            audit_invalid += 1
            continue
        if result == "PASS":
            audit_pass |= labels
        elif result == "FAIL":
            audit_fail |= labels

    baseline_p = tasks_dir / "working-rules-2026-11-22" / "audit_baseline.txt"
    grandfathered: set[str] = set()
    if baseline_p.is_file():
        for ln in baseline_p.read_text(encoding="utf-8").splitlines():
            s = ln.strip()
            if s and not s.startswith("#"):
                grandfathered.add(s)

    # Aggregate evidence by harness family & per created_by label
    fam_evd = defaultdict(lambda: {
        "evidence_rows": 0, "labels": set(), "url_rows": 0, "archived_url_rows": 0,
        "tier_effects": Counter(), "source_classes": Counter(),
        "audited_pass_labels": set(), "audited_fail_labels": set(),
        "grandfathered_labels": set(), "unaudited_labels": set(),
    })
    label_rows = Counter()
    all_evd_labels: set[str] = set()

    for r in evds:
        lbl = (r.get("created_by") or "").strip()
        fam = classify_harness(lbl)
        d = fam_evd[fam]
        d["evidence_rows"] += 1
        d["tier_effects"][r.get("tier_effect", "")] += 1
        d["source_classes"][r.get("source_class", "")] += 1
        if URL_RE.search(r.get("source_ref") or ""):
            d["url_rows"] += 1
            if r.get("evidence_id", "").strip() in arch_ids:
                d["archived_url_rows"] += 1
        if lbl:
            d["labels"].add(lbl)
            label_rows[lbl] += 1
            all_evd_labels.add(lbl)

    for fam, d in fam_evd.items():
        for lbl in d["labels"]:
            if lbl in audit_fail:
                d["audited_fail_labels"].add(lbl)
            elif lbl in audit_pass:
                d["audited_pass_labels"].add(lbl)
            elif lbl in grandfathered:
                d["grandfathered_labels"].add(lbl)
            else:
                d["unaudited_labels"].add(lbl)

    # Aggregate organizations & sites by created_by harness family
    fam_orgs = defaultdict(lambda: {"rows": 0, "tiers": Counter()})
    for o in orgs:
        fam = classify_harness(o.get("created_by") or "")
        fam_orgs[fam]["rows"] += 1
        fam_orgs[fam]["tiers"][o.get("verification_tier", "")] += 1

    fam_sites = defaultdict(lambda: {"rows": 0, "tiers": Counter()})
    for s in sites:
        fam = classify_harness(s.get("created_by") or "")
        fam_sites[fam]["rows"] += 1
        fam_sites[fam]["tiers"][s.get("verification_tier", "")] += 1

    # Debt baseline summary
    debt_p = repo_root / "scripts" / "validate_debt_baseline.json"
    debt_by_rule = {}
    if debt_p.is_file():
        raw_debt = json.loads(debt_p.read_text(encoding="utf-8"))
        for rule, items in sorted(raw_debt.get("rules", {}).items()):
            debt_by_rule[rule] = len(items)

    # Serialize clean summary
    families_out = {}
    all_fams = sorted(set(fam_evd) | set(fam_orgs) | set(fam_sites))
    for fam in all_fams:
        ed = fam_evd[fam]
        od = fam_orgs[fam]
        sd = fam_sites[fam]
        families_out[fam] = {
            "evidence_rows": ed["evidence_rows"],
            "distinct_evidence_labels": len(ed["labels"]),
            "url_evidence_rows": ed["url_rows"],
            "archived_url_evidence_rows": ed["archived_url_rows"],
            "audited_pass_labels": len(ed["audited_pass_labels"]),
            "audited_fail_labels": len(ed["audited_fail_labels"]),
            "grandfathered_labels": len(ed["grandfathered_labels"]),
            "unaudited_labels": len(ed["unaudited_labels"]),
            "org_rows": od["rows"],
            "org_tiers": dict(od["tiers"]),
            "site_rows": sd["rows"],
            "site_tiers": dict(sd["tiers"]),
            "tier_effects": dict(ed["tier_effects"]),
        }

    top_labels = []
    for lbl, cnt in label_rows.most_common(20):
        if lbl in audit_fail:
            st = "FAIL"
        elif lbl in audit_pass:
            st = "PASS"
        elif lbl in grandfathered:
            st = "grandfathered"
        else:
            st = "unaudited"
        top_labels.append({"label": lbl, "harness": classify_harness(lbl), "evidence_rows": cnt, "audit_status": st})

    return {
        "totals": {
            "evidence_rows": len(evds),
            "distinct_evidence_labels": len(all_evd_labels),
            "org_rows": len(orgs),
            "site_rows": len(sites),
            "archive_links": len(arch_ids),
            "audit_files": audit_files,
            "audit_invalid": audit_invalid,
            "audit_pass_labels_in_evidence": len(all_evd_labels & audit_pass),
            "audit_fail_labels_in_evidence": len(all_evd_labels & audit_fail),
            "grandfathered_labels_in_evidence": len((all_evd_labels - audit_pass - audit_fail) & grandfathered),
            "unaudited_labels_in_evidence": len(all_evd_labels - audit_pass - audit_fail - grandfathered),
            "debt_baseline_total": sum(debt_by_rule.values()),
        },
        "families": families_out,
        "top_evidence_labels": top_labels,
        "debt_by_rule": debt_by_rule,
    }


def render_markdown(data: dict, report_date: str) -> str:
    t = data["totals"]
    lines = [
        f"# Harness & Audit Scorecard — {report_date}",
        "",
        "> Generated deterministically by `scripts/build_harness_scorecard.py` (IDEA `F-09`) from canonical "
        "`data/evidence_*.csv`, `data/organizations_*.csv`, `data/sites_*.csv`, `data/archive_links.csv`, "
        "`tasks/*/AUDIT.md`, `tasks/working-rules-2026-11-22/audit_baseline.txt`, and `scripts/validate_debt_baseline.json`. "
        "Every count names its unit and filter (`AGENTS.md` §7). Harness buckets are assigned mechanically from `created_by` strings.",
        "",
        "## 1. Audit Gate & Provenance Summary",
        "",
        "| Metric | Unit & Filter | Count |",
        "|---|---|---:|",
        f"| Evidence rows | all `data/evidence_*.csv` rows | {t['evidence_rows']:,} |",
        f"| Distinct evidence `created_by` labels | non-empty `created_by` values across `evidence_*.csv` | {t['distinct_evidence_labels']:,} |",
        f"| `AUDIT.md` receipt files | files matching `tasks/*/AUDIT.md` (`{t['audit_invalid']}` malformed) | {t['audit_files']:,} |",
        f"| Evidence labels with `AUDIT.md` `Result: PASS` | distinct `created_by` labels on `evidence_*.csv` | {t['audit_pass_labels_in_evidence']:,} |",
        f"| Evidence labels with `AUDIT.md` `Result: FAIL` | distinct `created_by` labels on `evidence_*.csv` | {t['audit_fail_labels_in_evidence']:,} |",
        f"| Grandfathered evidence labels (2026-11-22 baseline) | distinct `created_by` labels without post-baseline `AUDIT.md` | {t['grandfathered_labels_in_evidence']:,} |",
        f"| Unaudited evidence labels | distinct `created_by` labels lacking `PASS` `AUDIT.md` and not baselined | {t['unaudited_labels_in_evidence']:,} |",
        f"| Wayback `archive_links.csv` rows | 1:1 archived evidence IDs | {t['archive_links']:,} |",
        f"| Grandfathered validator debt entries | total entries in `scripts/validate_debt_baseline.json` | {t['debt_baseline_total']:,} |",
        "",
        "## 2. Scorecard by Harness Family (`created_by` classification)",
        "",
        "Classification rules (first match, case-insensitive): `antigravity` → `claude`/`opus`/`sonnet` → `codex`/`gpt`/`openai` → `grok` → `spaghetti`/`integrator`/`pass-*` → `named_lane_or_other` (or `blank`).",
        "",
        "| Harness Family | Evidence Rows | Labels (`PASS` / `FAIL` / Base / Unaud) | URL Evd Archived | Org Rows (Tier A/B/C/U) | Site Rows (Tier A/B/C/U) |",
        "|---|---:|---|---:|---|---|",
    ]
    fams = sorted(data["families"].items(), key=lambda kv: (-kv[1]["evidence_rows"], kv[0]))
    for fam, d in fams:
        url_n = d["url_evidence_rows"]
        arch_n = d["archived_url_evidence_rows"]
        arch_str = f"{arch_n:,}/{url_n:,} ({arch_n / url_n * 100:.1f}%)" if url_n else "0/0 (—)"
        lbl_str = f"{d['distinct_evidence_labels']} ({d['audited_pass_labels']}/{d['audited_fail_labels']}/{d['grandfathered_labels']}/{d['unaudited_labels']})"
        ot = d["org_tiers"]
        st = d["site_tiers"]
        org_s = f"{d['org_rows']:,} ({ot.get('A',0)}/{ot.get('B',0)}/{ot.get('C',0)}/{ot.get('U',0)})"
        site_s = f"{d['site_rows']:,} ({st.get('A',0)}/{st.get('B',0)}/{st.get('C',0)}/{st.get('U',0)})"
        lines.append(f"| `{fam}` | {d['evidence_rows']:,} | {lbl_str} | {arch_str} | {org_s} | {site_s} |")

    lines.extend([
        "",
        "## 3. Top 20 Evidence `created_by` Labels by Row Volume",
        "",
        "| `created_by` Label | Harness Family | Evidence Rows | Audit Gate Status |",
        "|---|---|---:|---|",
    ])
    for row in data["top_evidence_labels"]:
        lines.append(f"| `{row['label']}` | `{row['harness']}` | {row['evidence_rows']:,} | `{row['audit_status']}` |")

    lines.extend([
        "",
        "## 4. Grandfathered Validator Debt Baseline (`scripts/validate_debt_baseline.json`)",
        "",
        "| Rule | Baselined Entries |",
        "|---|---:|",
    ])
    for rule, n in sorted(data["debt_by_rule"].items()):
        lines.append(f"| `{rule}` | {n:,} |")
    lines.append(f"| **Total** | **{t['debt_baseline_total']:,}** |")
    lines.append("")
    return "\n".join(lines)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--date", default=None, help="Report date YYYY-MM-DD (default: today)")
    ap.add_argument("--out", default=None, help="Write Markdown scorecard to this path")
    ap.add_argument("--check", default=None, help="Check existing Markdown scorecard matches live data")
    ap.add_argument("--json", action="store_true", help="Print JSON payload instead of Markdown")
    args = ap.parse_args()

    date_str = args.date or datetime.date.today().isoformat()
    data = collect_scorecard(ROOT)
    if args.json:
        print(json.dumps(data, indent=2))
        return 0
    md = render_markdown(data, date_str)
    if args.check:
        target = Path(args.check)
        if not target.is_file() or target.read_text(encoding="utf-8") != md:
            print(f"CHECK FAILED: {target} does not match current canonical scorecard", file=sys.stderr)
            return 1
        print(f"CHECK OK: {target} matches canonical data and AUDIT.md receipts")
        return 0
    if args.out:
        out_p = Path(args.out)
        out_p.parent.mkdir(parents=True, exist_ok=True)
        out_p.write_text(md, encoding="utf-8")
        print(f"Wrote {out_p} ({len(md.encode('utf-8')):,} bytes)")
    else:
        sys.stdout.write(md)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
