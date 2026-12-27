# Mechanical Leading-Whitespace Trim on Site Vocab Columns

Built by: Antigravity (Google)
Branch: `agent/antigravity/site-vocab-whitespace-trim-2026-12-25`
First user: any SQL/CSV/Python consumer querying `sites_*.csv` `processes` or `materials` without trimming cells first. Check use on 2027-01-25.

## Scope & Rule

Pure mechanical formatting cleanup (`docs/SCHEMA.md` §4.13 L2042 — formatting normalization alters zero claims and mints zero evidence rows): trims stray leading whitespace (`str.strip()`) from **13 cells** across **9** `data/sites_*.csv` shards (`8` `materials`, `5` `processes`, `0` `markets_served`), logged verbatim in `CHANGES.csv`.

- **Zero other columns edited:** no `status`, `verification_tier`, `last_verified`, `created_by`, `sources`, or `notes` changed.
- **Zero evidence rows or registry links added.**
- **`data/value_basis.csv` (`V-69`) invariant:** `value_basis.py` already trims tokens on read, so `value_basis.csv` remains 100% unchanged and valid.
- **Review tier (`AGENTS.md` §2a rule 4, 2026-11-24 ruling *"One family for mechanical"*):** pure scripted trim rule, zero reading/judgment, zero evidence rows added, deterministic check with 4 planted defects → eligible for **1 Codex review**.

## Verification

```bash
python3 tasks/site-vocab-whitespace-trim-2026-12-25/check.py --base origin/main
python3 tasks/site-vocab-whitespace-trim-2026-12-25/check.py --base origin/main --self-test
python3 scripts/validate.py
python3 scripts/check_row_loss.py --base origin/main
```
