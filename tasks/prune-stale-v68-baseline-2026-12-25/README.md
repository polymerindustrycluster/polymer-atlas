# Prune Stale Passing V-68 Entry from Validator Debt Baseline

Built by: Antigravity (Google)
Branch: `agent/antigravity/prune-stale-v68-baseline-2026-12-25`
First user: `scripts/validate.py` and contributors reading validator output (clears the stale-baseline warning on `ORG-002056` and locks the shrink-only V-68 floor at `499`). Check use on 2027-01-25.

## What Changed

- Removed **1** already-passing entry (`organizations:ORG-002056:e40df5bc`) from `rules.V-68` in `scripts/validate_debt_baseline.json` (`500` → `499`, total grandfathered debt entries `2,150` → `2,149`), following the validator's explicit instruction (`WARN V-68: 1 baselined rows now pass — remove from scripts/validate_debt_baseline.json: organizations:ORG-002056:e40df5bc`) and `docs/AGENT_QUICKSTART.md` §3 (*"Fixing a baselined row shrinks the list"*).
- **Zero `data/` changes.**
