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
import facts  # noqa: E402

URL_RE = re.compile(r"https?://\S+", re.I)
ARCHIVE_RULE_CUTOFF = 400501  # SCHEMA.md §4.22 v1.17 archive-at-capture threshold
SINGLETON_EVIDENCE = ("evidence_ecosystem.csv", "evidence_people.csv", "evidence_programs.csv")
REQUIRED_EVD_COLS = {"evidence_id", "created_by", "source_ref", "tier_effect", "source_class"}
REQUIRED_RECORD_COLS = {"created_by", "verification_tier"}
REQUIRED_ARCHIVE_COLS = {"evidence_id"}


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


def _evd_num(evd_id: str) -> int:
    s = (evd_id or "").strip()
    if s.startswith("EVD-") and s[4:].isdigit():
        return int(s[4:])
    return 0


def _pct(num: int, den: int) -> str:
    return f"{num / den * 100:.1f}%" if den else "—"


def read_csv(
    path: Path, required_cols: set[str] | None = None, *, require_nonempty: bool = True
) -> list[dict]:
    if not path.is_file():
        raise FileNotFoundError(f"Missing required input file: {path}")
    with path.open(newline="", encoding="utf-8") as fh:
        rdr = csv.DictReader(fh)
        if not rdr.fieldnames:
            raise ValueError(f"Missing CSV header in required input: {path}")
        if required_cols:
            missing = sorted(required_cols - set(rdr.fieldnames))
            if missing:
                raise ValueError(f"Missing required columns {missing} in {path}")
        rows = list(rdr)
    if require_nonempty and not rows:
        raise ValueError(f"Empty CSV (0 data rows) in required input: {path}")
    return rows


def verify_shard_parity(data_dir: Path) -> None:
    org_paths = sorted(data_dir.glob("organizations_*.csv"))
    site_paths = sorted(data_dir.glob("sites_*.csv"))
    ev_org_paths = sorted(data_dir.glob("evidence_organizations_*.csv"))
    ev_site_paths = sorted(data_dir.glob("evidence_sites_*.csv"))
    for label, paths in (
        ("organizations_*.csv", org_paths),
        ("sites_*.csv", site_paths),
        ("evidence_organizations_*.csv", ev_org_paths),
        ("evidence_sites_*.csv", ev_site_paths),
    ):
        if not paths:
            raise FileNotFoundError(f"No required shard files found matching: {data_dir / label}")
    for name in SINGLETON_EVIDENCE:
        p = data_dir / name
        if not p.is_file():
            raise FileNotFoundError(f"Missing required singleton evidence shard: {p}")

    org_tags = {p.stem.removeprefix("organizations_") for p in org_paths}
    ev_org_tags = {p.stem.removeprefix("evidence_organizations_") for p in ev_org_paths}
    site_tags = {p.stem.removeprefix("sites_") for p in site_paths}
    ev_site_tags = {p.stem.removeprefix("evidence_sites_") for p in ev_site_paths}
    missing = (
        [f"organizations_{t}.csv" for t in sorted(ev_org_tags - org_tags)]
        + [f"evidence_organizations_{t}.csv" for t in sorted(org_tags - ev_org_tags)]
        + [f"sites_{t}.csv" for t in sorted(ev_site_tags - site_tags)]
        + [f"evidence_sites_{t}.csv" for t in sorted(site_tags - ev_site_tags)]
    )
    if missing:
        raise FileNotFoundError(f"Shard parity mismatch in {data_dir}; missing: {', '.join(missing)}")


def read_shards(data_dir: Path, pattern: str, required_cols: set[str] | None = None) -> list[dict]:
    paths = sorted(data_dir.glob(pattern))
    if not paths:
        raise FileNotFoundError(f"No required shard files found matching: {data_dir / pattern}")
    rows = []
    for p in paths:
        rows.extend(read_csv(p, required_cols, require_nonempty=True))
    return rows


def read_audit_receipts(tasks_dir: Path) -> tuple[set[str], set[str], int, int]:
    paths = sorted(tasks_dir.glob("*/AUDIT.md"))
    if not paths:
        raise FileNotFoundError(f"No AUDIT.md receipt files found under: {tasks_dir}")
    audit_pass: set[str] = set()
    audit_fail: set[str] = set()
    audit_invalid = 0
    for p in paths:
        labels, result, why_not = check_pr_rules.parse_audit(p.read_text(encoding="utf-8", errors="replace"))
        if why_not or not result:
            audit_invalid += 1
            continue
        if result == "PASS":
            audit_pass |= labels
        elif result == "FAIL":
            audit_fail |= labels
    return audit_pass, audit_fail, len(paths), audit_invalid


def read_baseline_labels(baseline_p: Path) -> set[str]:
    if not baseline_p.is_file():
        raise FileNotFoundError(f"Missing required audit baseline file: {baseline_p}")
    labels: set[str] = set()
    for ln in baseline_p.read_text(encoding="utf-8").splitlines():
        s = ln.strip()
        if s and not s.startswith("#"):
            labels.add(s)
    return labels


def read_debt_baseline(debt_p: Path) -> dict[str, int]:
    if not debt_p.is_file():
        raise FileNotFoundError(f"Missing required validator debt baseline: {debt_p}")
    raw_debt = json.loads(debt_p.read_text(encoding="utf-8"))
    rules = raw_debt.get("rules")
    if not isinstance(rules, dict):
        raise ValueError(f"Invalid debt baseline (missing 'rules' mapping): {debt_p}")
    return {rule: len(items) for rule, items in sorted(rules.items())}


def _audit_status(lbl: str, audit_pass: set[str], audit_fail: set[str], exempted: set[str]) -> str:
    if lbl in audit_fail:
        return "FAIL"
    if lbl in audit_pass:
        return "PASS"
    if lbl in exempted:
        return "exempted"
    return "no_audit"


def collect_scorecard(repo_root: Path = ROOT) -> dict:
    data_dir = repo_root / "data"
    facts.require_filled(data_dir)
    tasks_dir = repo_root / "tasks"

    verify_shard_parity(data_dir)
    evds = read_shards(data_dir, "evidence_*.csv", REQUIRED_EVD_COLS)
    orgs = read_shards(data_dir, "organizations_*.csv", REQUIRED_RECORD_COLS)
    sites = read_shards(data_dir, "sites_*.csv", REQUIRED_RECORD_COLS)
    arch_rows = read_csv(data_dir / "archive_links.csv", REQUIRED_ARCHIVE_COLS)
    arch_ids = {r.get("evidence_id", "").strip() for r in arch_rows if r.get("evidence_id")}

    audit_pass, audit_fail, audit_files, audit_invalid = read_audit_receipts(tasks_dir)
    exempted = read_baseline_labels(tasks_dir / "working-rules-2026-11-22" / "audit_baseline.txt")
    debt_by_rule = read_debt_baseline(repo_root / "scripts" / "validate_debt_baseline.json")

    fam_evd = defaultdict(lambda: {
        "evidence_rows": 0, "labels": set(), "url_rows": 0, "archived_url_rows": 0,
        "tier_effects": Counter(), "source_classes": Counter(),
        "status_rows": Counter(), "status_labels": defaultdict(set),
    })
    label_rows = Counter()
    all_evd_labels: set[str] = set()
    status_rows_total = Counter()
    url_pre = url_pre_arch = url_post = url_post_arch = 0

    for r in evds:
        lbl = (r.get("created_by") or "").strip()
        fam = classify_harness(lbl)
        st = _audit_status(lbl, audit_pass, audit_fail, exempted)
        d = fam_evd[fam]
        d["evidence_rows"] += 1
        d["status_rows"][st] += 1
        status_rows_total[st] += 1
        d["tier_effects"][r.get("tier_effect", "")] += 1
        d["source_classes"][r.get("source_class", "")] += 1
        if URL_RE.search(r.get("source_ref") or ""):
            evd_id = r.get("evidence_id", "").strip()
            is_arch = evd_id in arch_ids
            d["url_rows"] += 1
            if is_arch:
                d["archived_url_rows"] += 1
            if _evd_num(evd_id) > ARCHIVE_RULE_CUTOFF:
                url_post += 1
                url_post_arch += int(is_arch)
            else:
                url_pre += 1
                url_pre_arch += int(is_arch)
        if lbl:
            d["labels"].add(lbl)
            d["status_labels"][st].add(lbl)
            label_rows[lbl] += 1
            all_evd_labels.add(lbl)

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

    families_out = {}
    for fam in sorted(set(fam_evd) | set(fam_orgs) | set(fam_sites)):
        ed, od, sd = fam_evd[fam], fam_orgs[fam], fam_sites[fam]
        families_out[fam] = {
            "evidence_rows": ed["evidence_rows"],
            "distinct_evidence_labels": len(ed["labels"]),
            "url_evidence_rows": ed["url_rows"],
            "archived_url_evidence_rows": ed["archived_url_rows"],
            "audited_pass_labels": len(ed["status_labels"]["PASS"]),
            "audited_fail_labels": len(ed["status_labels"]["FAIL"]),
            "exempted_labels": len(ed["status_labels"]["exempted"]),
            "no_audit_labels": len(ed["status_labels"]["no_audit"]),
            "audited_pass_rows": ed["status_rows"]["PASS"],
            "audited_fail_rows": ed["status_rows"]["FAIL"],
            "exempted_rows": ed["status_rows"]["exempted"],
            "no_audit_rows": ed["status_rows"]["no_audit"],
            "org_rows": od["rows"],
            "org_tiers": dict(od["tiers"]),
            "site_rows": sd["rows"],
            "site_tiers": dict(sd["tiers"]),
            "tier_effects": dict(ed["tier_effects"]),
        }

    top_labels = [
        {
            "label": lbl,
            "harness": classify_harness(lbl),
            "evidence_rows": cnt,
            "audit_status": _audit_status(lbl, audit_pass, audit_fail, exempted),
        }
        for lbl, cnt in label_rows.most_common(20)
    ]

    return {
        "totals": {
            "evidence_rows": len(evds),
            "distinct_evidence_labels": len(all_evd_labels),
            "org_rows": len(orgs),
            "site_rows": len(sites),
            "archive_links": len(arch_ids),
            "url_evidence_rows": url_pre + url_post,
            "archived_url_evidence_rows": url_pre_arch + url_post_arch,
            "url_pre_v117": url_pre,
            "archived_pre_v117": url_pre_arch,
            "url_post_v117": url_post,
            "archived_post_v117": url_post_arch,
            "audit_files": audit_files,
            "audit_invalid": audit_invalid,
            "audit_pass_labels_in_evidence": len((all_evd_labels - audit_fail) & audit_pass),
            "audit_fail_labels_in_evidence": len(all_evd_labels & audit_fail),
            "exempted_labels_in_evidence": len((all_evd_labels - audit_pass - audit_fail) & exempted),
            "post_baseline_no_audit_labels": len(all_evd_labels - audit_pass - audit_fail - exempted),
            "audit_pass_rows": status_rows_total["PASS"],
            "audit_fail_rows": status_rows_total["FAIL"],
            "exempted_rows": status_rows_total["exempted"],
            "post_baseline_no_audit_rows": status_rows_total["no_audit"],
            "debt_baseline_total": sum(debt_by_rule.values()),
        },
        "families": families_out,
        "top_evidence_labels": top_labels,
        "debt_by_rule": debt_by_rule,
    }


def render_markdown(data: dict, report_date: str) -> str:
    t = data["totals"]
    evd_n = t["evidence_rows"]
    named_rows = data["families"].get("named_lane_or_other", {}).get("evidence_rows", 0)
    integ_rows = data["families"].get("integrator_or_spaghetti", {}).get("evidence_rows", 0)
    unattr_rows = named_rows + integ_rows
    lines = [
        f"# Harness & Audit Scorecard — {report_date}",
        "",
        "> Generated deterministically by `scripts/build_harness_scorecard.py` from canonical "
        "`data/evidence_*.csv`, `data/organizations_*.csv`, `data/sites_*.csv`, `data/archive_links.csv`, "
        "`tasks/*/AUDIT.md`, `tasks/working-rules-2026-11-22/audit_baseline.txt`, and `scripts/validate_debt_baseline.json`. "
        "Every count names its unit and filter (`AGENTS.md` §7). Harness buckets are assigned mechanically from `created_by` strings. "
        "**Scope limit:** IDEA `F-09` stays **open** — this report tracks audit-gate receipt coverage, archive links, and provenance counts, "
        "not blind-audit agreement or field-error rates by harness.",
        "",
        "## 1. Audit Gate & Provenance Summary",
        "",
        "| Metric | Unit & Filter | Count |",
        "|---|---|---:|",
        f"| Evidence rows | all `data/evidence_*.csv` rows | {evd_n:,} |",
        f"| Distinct evidence `created_by` labels | non-empty `created_by` values across `evidence_*.csv` | {t['distinct_evidence_labels']:,} |",
        f"| `AUDIT.md` receipt files | files matching `tasks/*/AUDIT.md` (`{t['audit_invalid']}` malformed) | {t['audit_files']:,} |",
        f"| Labels with `AUDIT.md` `Result: PASS` | distinct `created_by` labels on `evidence_*.csv` | {t['audit_pass_labels_in_evidence']:,} |",
        f"| Evidence rows under `Result: PASS` labels | rows (% of all `evidence_*.csv` rows) | {t['audit_pass_rows']:,}/{evd_n:,} ({_pct(t['audit_pass_rows'], evd_n)}) |",
        f"| Labels with `AUDIT.md` `Result: FAIL` | distinct `created_by` labels on `evidence_*.csv` | {t['audit_fail_labels_in_evidence']:,} |",
        f"| Evidence rows under `Result: FAIL` labels | rows (% of all `evidence_*.csv` rows) | {t['audit_fail_rows']:,}/{evd_n:,} ({_pct(t['audit_fail_rows'], evd_n)}) |",
        f"| Exempted labels (2026-11-22 baseline) | distinct `created_by` labels exempted, not audited post-baseline | {t['exempted_labels_in_evidence']:,} |",
        f"| Evidence rows under exempted labels (2026-11-22 baseline) | rows (% of all `evidence_*.csv` rows) | {t['exempted_rows']:,}/{evd_n:,} ({_pct(t['exempted_rows'], evd_n)}) |",
        f"| Post-baseline labels lacking `PASS`/`FAIL` `AUDIT.md` | distinct `created_by` labels not in 2026-11-22 exemption baseline | {t['post_baseline_no_audit_labels']:,} |",
        f"| Evidence rows under post-baseline labels lacking `PASS`/`FAIL` `AUDIT.md` | rows (% of all `evidence_*.csv` rows) | {t['post_baseline_no_audit_rows']:,}/{evd_n:,} ({_pct(t['post_baseline_no_audit_rows'], evd_n)}) |",
        f"| Wayback `archive_links.csv` rows | 1:1 archived evidence IDs | {t['archive_links']:,} |",
        f"| Grandfathered validator debt entries | total entries in `scripts/validate_debt_baseline.json` | {t['debt_baseline_total']:,} |",
        "",
        "Notes: `Result: FAIL` is `0` partly by gate design — a `FAIL` receipt blocks a data PR from merging into `main`, so it is a merge-gate check, not a harness quality score. "
        "Zero post-baseline labels lacking `AUDIT.md` does not mean all rows are audited: "
        f"{t['exempted_rows']:,}/{evd_n:,} ({_pct(t['exempted_rows'], evd_n)}) sit under labels exempted on 2026-11-22.",
        "",
        "## 2. Scorecard by Harness Family (`created_by` classification)",
        "",
        "Classification rules (first match, case-insensitive): `antigravity` → `claude`/`opus`/`sonnet` → `codex`/`gpt`/`openai` → `grok` → `spaghetti`/`integrator`/`pass-*` → `named_lane_or_other` (or `blank`).",
        "",
        "| Harness Family | Evidence Rows | Rows (`PASS` / `FAIL` / Exmpt / No-Aud) | Labels (`PASS` / `FAIL` / Exmpt / No-Aud) | URL Evd Archived | Org Rows (Tier A/B/C/U) | Site Rows (Tier A/B/C/U) |",
        "|---|---:|---|---|---:|---|---|",
    ]
    for fam, d in sorted(data["families"].items(), key=lambda kv: (-kv[1]["evidence_rows"], kv[0])):
        url_n = d["url_evidence_rows"]
        arch_n = d["archived_url_evidence_rows"]
        arch_str = f"{arch_n:,}/{url_n:,} ({_pct(arch_n, url_n)})" if url_n else "0/0 (—)"
        row_str = f"{d['audited_pass_rows']:,}/{d['audited_fail_rows']:,}/{d['exempted_rows']:,}/{d['no_audit_rows']:,}"
        lbl_str = f"{d['distinct_evidence_labels']} ({d['audited_pass_labels']}/{d['audited_fail_labels']}/{d['exempted_labels']}/{d['no_audit_labels']})"
        ot, st = d["org_tiers"], d["site_tiers"]
        org_s = f"{d['org_rows']:,} ({ot.get('A',0)}/{ot.get('B',0)}/{ot.get('C',0)}/{ot.get('U',0)})"
        site_s = f"{d['site_rows']:,} ({st.get('A',0)}/{st.get('B',0)}/{st.get('C',0)}/{st.get('U',0)})"
        lines.append(f"| `{fam}` | {d['evidence_rows']:,} | {row_str} | {lbl_str} | {arch_str} | {org_s} | {site_s} |")

    lines.extend([
        "",
        f"Attribution note: `named_lane_or_other` holds {named_rows:,}/{evd_n:,} evidence rows ({_pct(named_rows, evd_n)}) "
        f"and `integrator_or_spaghetti` holds {integ_rows:,}/{evd_n:,} ({_pct(integ_rows, evd_n)}) — "
        f"{unattr_rows:,}/{evd_n:,} ({_pct(unattr_rows, evd_n)}) combined are not attributed to a specific model harness, so family comparisons are partial.",
        "",
        f"Archive-link caveat (`SCHEMA.md` §4.22): `URL Evd Archived` spans all URL evidence rows, including pre-v1.17 rows "
        f"(`EVD-{ARCHIVE_RULE_CUTOFF}` and below: {t['archived_pre_v117']:,}/{t['url_pre_v117']:,} archived, {_pct(t['archived_pre_v117'], t['url_pre_v117'])}), "
        f"where a missing archive link \"asserts nothing\". Post-v1.17 rows (`> EVD-{ARCHIVE_RULE_CUTOFF}`): "
        f"{t['archived_post_v117']:,}/{t['url_post_v117']:,} archived ({_pct(t['archived_post_v117'], t['url_post_v117'])}).",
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
    try:
        data = collect_scorecard(ROOT)
    except (FileNotFoundError, ValueError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1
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
