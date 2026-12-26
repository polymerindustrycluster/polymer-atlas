# Harness & Audit Scorecard — 2026-12-25

> Generated deterministically by `scripts/build_harness_scorecard.py` from canonical `data/evidence_*.csv`, `data/organizations_*.csv`, `data/sites_*.csv`, `data/archive_links.csv`, `tasks/*/AUDIT.md`, `tasks/working-rules-2026-11-22/audit_baseline.txt`, and `scripts/validate_debt_baseline.json`. Every count names its unit and filter (`AGENTS.md` §7). Harness buckets are assigned mechanically from `created_by` strings. **Scope limit:** IDEA `F-09` stays **open** — this report tracks audit-gate receipt coverage, archive links, and provenance counts, not blind-audit agreement or field-error rates by harness.

## 1. Audit Gate & Provenance Summary

| Metric | Unit & Filter | Count |
|---|---|---:|
| Evidence rows | all `data/evidence_*.csv` rows | 49,008 |
| Distinct evidence `created_by` labels | non-empty `created_by` values across `evidence_*.csv` | 416 |
| `AUDIT.md` receipt files | files matching `tasks/*/AUDIT.md` (`2` malformed) | 76 |
| Labels with `AUDIT.md` `Result: PASS` | distinct `created_by` labels on `evidence_*.csv` | 60 |
| Evidence rows under `Result: PASS` labels | rows (% of all `evidence_*.csv` rows) | 1,596/49,008 (3.3%) |
| Labels with `AUDIT.md` `Result: FAIL` | distinct `created_by` labels on `evidence_*.csv` | 0 |
| Evidence rows under `Result: FAIL` labels | rows (% of all `evidence_*.csv` rows) | 0/49,008 (0.0%) |
| Exempted labels (2026-11-22 baseline) | distinct `created_by` labels exempted, not audited post-baseline | 356 |
| Evidence rows under exempted labels (2026-11-22 baseline) | rows (% of all `evidence_*.csv` rows) | 47,412/49,008 (96.7%) |
| Post-baseline labels lacking `PASS`/`FAIL` `AUDIT.md` | distinct `created_by` labels not in 2026-11-22 exemption baseline | 0 |
| Evidence rows under post-baseline labels lacking `PASS`/`FAIL` `AUDIT.md` | rows (% of all `evidence_*.csv` rows) | 0/49,008 (0.0%) |
| Wayback `archive_links.csv` rows | 1:1 archived evidence IDs | 7,180 |
| Grandfathered validator debt entries | total entries in `scripts/validate_debt_baseline.json` | 2,150 |

Notes: `Result: FAIL` is `0` partly by gate design — a `FAIL` receipt blocks a data PR from merging into `main`, so it is a merge-gate check, not a harness quality score. Zero post-baseline labels lacking `AUDIT.md` does not mean all rows are audited: 47,412/49,008 (96.7%) sit under labels exempted on 2026-11-22.

## 2. Scorecard by Harness Family (`created_by` classification)

Classification rules (first match, case-insensitive): `antigravity` → `claude`/`opus`/`sonnet` → `codex`/`gpt`/`openai` → `grok` → `spaghetti`/`integrator`/`pass-*` → `named_lane_or_other` (or `blank`).

| Harness Family | Evidence Rows | Rows (`PASS` / `FAIL` / Exmpt / No-Aud) | Labels (`PASS` / `FAIL` / Exmpt / No-Aud) | URL Evd Archived | Org Rows (Tier A/B/C/U) | Site Rows (Tier A/B/C/U) |
|---|---:|---|---|---:|---|---|
| `claude_code` | 18,830 | 1,320/0/17,510/0 | 82 (22/0/60/0) | 4,189/14,693 (28.5%) | 374 (0/0/374/0) | 538 (0/123/415/0) |
| `named_lane_or_other` | 14,444 | 70/0/14,374/0 | 173 (7/0/166/0) | 48/8,939 (0.5%) | 77 (0/0/77/0) | 162 (0/42/120/0) |
| `integrator_or_spaghetti` | 7,104 | 6/0/7,098/0 | 85 (1/0/84/0) | 2,743/6,172 (44.4%) | 3,415 (667/2129/566/53) | 4,929 (872/3080/918/59) |
| `grok` | 5,436 | 0/0/5,436/0 | 13 (0/0/13/0) | 0/2,994 (0.0%) | 1,159 (391/491/265/12) | 1,438 (111/91/836/400) |
| `codex` | 3,194 | 200/0/2,994/0 | 63 (30/0/33/0) | 200/3,079 (6.5%) | 1 (0/0/0/1) | 129 (0/38/91/0) |

Attribution note: `named_lane_or_other` holds 14,444/49,008 evidence rows (29.5%) and `integrator_or_spaghetti` holds 7,104/49,008 (14.5%) — 21,548/49,008 (44.0%) combined are not attributed to a specific model harness, so family comparisons are partial.

Archive-link caveat (`SCHEMA.md` §4.22): `URL Evd Archived` spans all URL evidence rows, including pre-v1.17 rows (`EVD-400501` and below: 4,181/32,828 archived, 12.7%), where a missing archive link "asserts nothing". Post-v1.17 rows (`> EVD-400501`): 2,999/3,049 archived (98.4%).

## 3. Top 20 Evidence `created_by` Labels by Row Volume

| `created_by` Label | Harness Family | Evidence Rows | Audit Gate Status |
|---|---|---:|---|
| `claude-code-integration-prep-2026-11-01` | `claude_code` | 6,592 | `exempted` |
| `grok-skimpy-wave` | `grok` | 4,963 | `exempted` |
| `claude-code size-band-evidence-2026-11-03` | `claude_code` | 1,996 | `exempted` |
| `spaghetti-burndown-batch2-2026-11-21` | `integrator_or_spaghetti` | 1,728 | `exempted` |
| `claude-code mi-strong-wave-2026-11-04` | `claude_code` | 1,071 | `exempted` |
| `atlas-L6-corr-ca-tx` | `named_lane_or_other` | 996 | `exempted` |
| `spaghetti evidence-backfill-w1-2026-11-19` | `integrator_or_spaghetti` | 734 | `exempted` |
| `claude-code ca-strong-wave-2026-11-04` | `claude_code` | 678 | `exempted` |
| `codex atlas-L7-corr-fl-ga` | `codex` | 628 | `exempted` |
| `edgar-majors-step2-H2` | `named_lane_or_other` | 598 | `exempted` |
| `p2-apply (integrator)` | `integrator_or_spaghetti` | 574 | `exempted` |
| `claude-code ma-strong-wave-2026-11-04` | `claude_code` | 514 | `exempted` |
| `claude-code mn-strong-wave-2026-11-04` | `claude_code` | 513 | `exempted` |
| `spaghetti-burndown-batch1-2026-11-21` | `integrator_or_spaghetti` | 507 | `exempted` |
| `claude-code national-size-bands-2026-12-24` | `claude_code` | 480 | `PASS` |
| `claude-code il-strong-wave-2026-11-04` | `claude_code` | 460 | `exempted` |
| `claude-code wi-strong-wave-2026-11-04` | `claude_code` | 429 | `exempted` |
| `claude-code in-national-pilot-2026-11-04` | `claude_code` | 413 | `exempted` |
| `claude-code-evd-osha-lane` | `claude_code` | 371 | `exempted` |
| `claude-code tx-strong-wave-2026-11-04` | `claude_code` | 359 | `exempted` |

## 4. Grandfathered Validator Debt Baseline (`scripts/validate_debt_baseline.json`)

| Rule | Baselined Entries |
|---|---:|
| `V-45` | 36 |
| `V-46` | 182 |
| `V-47` | 7 |
| `V-48` | 20 |
| `V-49` | 6 |
| `V-50` | 0 |
| `V-51` | 0 |
| `V-55` | 0 |
| `V-60` | 36 |
| `V-65` | 1,300 |
| `V-67` | 63 |
| `V-68` | 500 |
| **Total** | **2,150** |
