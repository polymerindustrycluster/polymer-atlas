# Packet Pre-Flight Linter (`scripts/atlas.py lint-packet`, IDEA F-08)

Built by: Antigravity (Google)
Branch: `agent/antigravity/atlas-lint-packet-2026-12-25`
First user: any AI harness or human contributor validating a `tasks/<folder>/` packet before opening a PR. Check use on 2027-01-25.

## What this adds

Adds a read-only `lint-packet` subcommand to `scripts/atlas.py`:

```bash
python3 scripts/atlas.py lint-packet tasks/<folder> [--strict] [--json]
```

Checks enforced locally in <1 second:
1. `README.md` presence and `Built by:` line (error when `BINDING_PROOF.csv` or `VALUE_VERDICTS.csv` is present).
2. `check.py` presence when `BINDING_PROOF.csv` or `INPUTS.sha256` is present (`AGENTS.md` §2a rule 2).
3. `INPUTS.sha256` format and safe POSIX path grammar (matching `scripts/check_pr_rules.py` rule 6).
4. `BINDING_PROOF.csv` exact 10-column `PROOF_COLS` header, SHA-256 hex, non-negative integer offsets, ISO dates, and non-empty `verdict`/`reader_family`.
5. `AUDIT.md` required fields (`Label:`, `Result: PASS|FAIL`, `Sample:`, `Reviewers:`) and `FAIL` detection.
6. Privacy & source guards (`AGENTS.md` §5–§6): personal (non-role) emails, V-62 account URLs via `scripts/check_account_urls.py` (backed by `scripts/people_url.py`; ignores bracketed prose while failing closed on malformed URL tokens), direct/mobile phone lines and extensions, V-50 PIC CRM mentions, V-60 licensed-only source domains, and V-67 staging pointers in source columns.
7. Controlled-vocabulary checks against `docs/schema/vocab.json` (respecting `RING3_PROCESSES` and `RESEARCH_SUPPLEMENT`).
8. Held record-ID existence checks across `data/` (including `record_id` prefixes via `pk_columns()` and `LINT_PREFIX_TABLES`) and 1,000-row PR size-cap warnings (`AGENTS.md` §2a rule 5).
9. Recursive `*.csv` scanning (skipping hidden and `__pycache__` dirs), CSV header-width errors with overflow-cell privacy scanning, empty-CSV / header-only `BINDING_PROOF.csv` warnings, and explicit reporting of skipped non-CSV tabular files (such as `.tsv`) and scan scope/limits.

## Zero `data/` changes

Read-only CLI subcommand and unit/planted-defect tests only (`scripts/test_atlas_lint_packet.py`).
