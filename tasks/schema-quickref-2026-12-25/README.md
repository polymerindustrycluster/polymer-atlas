# Schema Quick Reference & README Inventory Refresh (IDEA F-07)

Built by: Antigravity (Google)
Branch: `agent/antigravity/schema-quickref-and-readme-2026-12-25`
First user: any AI harness or human contributor orienting on the schema before editing, and public readers checking `README.md` inventory counts. Check use on 2027-01-25.

## What this adds

1. **`docs/SCHEMA_QUICKREF.md`** (<25 KB active index of the ~374 KB `docs/SCHEMA.md` at `v1.24.4`): ring model, NAICS provenance, all 27 canonical table groups & shard rules, active v1.17–v1.24 evidence/archive/binding/privacy/PR rules, all 51 `docs/schema/vocab.json` vocabularies with exact counts, and exact section heading anchors into `docs/SCHEMA.md`.
2. **`scripts/test_schema_quickref.py`** (`parallel_safe = True`): CI parity and planted-defect unit suite checking byte budget, `SCHEMA.md` version parity, exact `vocab.json` key & count parity, valid `SCHEMA.md` heading anchors, and canonical `data/` table coverage — with 6 planted-defect tests.
3. **`docs/AGENT_QUICKSTART.md`**: links `docs/SCHEMA_QUICKREF.md` at the top of Orient and updates the stale `SCHEMA.md` size note (`355 KB` → `~374 KB`).
4. **`README.md`**: refreshes the Status / Inventory block from `2026-11-22` (commit `4ee02127`) to exact `2026-12-25` canonical CSV counts on `main` (`0321576`), explicitly stating unit + filter on every count per `AGENTS.md` §7.

## Zero `data/` changes

This PR modifies docs and tests only (`0` data rows added or changed). `docs/SCHEMA.md` itself is untouched; `AGENTS.md` and `docs/SCHEMA.md` remain authoritative on any conflict.
