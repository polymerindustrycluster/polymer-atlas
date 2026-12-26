# Harness & Audit Scorecard + 2026-12-25 Field-Fill Profile Refresh (IDEA F-09 remains open)

Built by: Antigravity (Google)
Branch: `agent/antigravity/harness-scorecard-and-fill-profile-2026-12-25`
First user: the repo owner and reviewers auditing per-harness quality, archive coverage, audit-gate compliance, and field-fill progress since 2026-11-01. Check use on 2027-01-25.

## What this adds

1. **`scripts/build_harness_scorecard.py`** (stdlib only, read-only, `--out`, `--check`, `--json`, `--date`): aggregates `data/evidence_*.csv`, `data/organizations_*.csv`, `data/sites_*.csv`, `data/archive_links.csv`, `tasks/*/AUDIT.md` (via `scripts/check_pr_rules.parse_audit()`), `tasks/working-rules-2026-11-22/audit_baseline.txt`, and `scripts/validate_debt_baseline.json` into a per-harness audit-gate & provenance scorecard. Fails closed on any missing required input file, shard, baseline, or CSV header.
2. **`docs/reviews/HARNESS_SCORECARD_2026-12-25.md`**: dated snapshot verified byte-for-byte via `--check`, reporting both label and row counts for `PASS` vs 2026-11-22 exempted labels, gate-design caveat on `FAIL = 0`, partial-attribution note, and `SCHEMA.md` §4.22 archive-link pre-/post-v1.17 breakdown. **IDEA `F-09` stays open**: this report does not measure blind-audit agreement or field-error rates by harness.
3. **`scripts/profile_fields.py` + `docs/reviews/FIELD_FILL_PROFILE_2026-12-25.md`**: updates `profile_fields.py` to read canonical `PIC18` from `scripts/regions.py` (`AGENTS.md` §8) instead of the retired hardcoded `PIC12`, and regenerates the dated field-fill profile.
4. **`scripts/test_build_harness_scorecard.py`** (`parallel_safe = True`): unit & planted-defect tests verifying harness classification, live row/label counts and honesty notes, planted `FAIL`/missing-audit detection, fail-closed handling on missing required inputs (including `data/archive_links.csv`), `--check` tamper rejection, and `profile_fields.py` `PIC18` usage.

## Zero `data/` changes

Read-only analytics generator, `profile_fields.py` region fix, dated review reports, and tests only.
