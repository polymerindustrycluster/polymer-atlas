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
6. Privacy & source guards (`AGENTS.md` §5–§6): personal (non-role) emails, V-62 account URLs, V-50 PIC CRM mentions, V-60 licensed-only source domains, and V-67 staging pointers in source columns.
7. Controlled-vocabulary checks against `docs/schema/vocab.json` (respecting `RING3_PROCESSES` and `RESEARCH_SUPPLEMENT`).
8. Held record-ID existence checks across `data/` and 1,000-row PR size-cap warnings (`AGENTS.md` §2a rule 5).

## Zero `data/` changes

Read-only CLI subcommand and unit/planted-defect tests only (`scripts/test_atlas_lint_packet.py`).
