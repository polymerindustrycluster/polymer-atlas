# Weekly strict filing repairs

Built by: Codex GPT-6.2 Sol (OpenAI)

The December 1 weekly repair batch covers the 40 evidence IDs on the [strict-gate repair list](../strict-gate-defaults-2026-12-01/repair.csv). The first pass found 22 curable rows and 18 holds. It treated some OSHA ITA filing identifiers as establishment identifiers. The sealed repair plan distinguishes the raw filing `id` from the facility's `establishment_id` and records 31 curable rows and 9 holds. The filing and establishment columns are checked separately. Both keys can occur in notes or in different citations to the same OSHA record.

This pass appends one answer per curable original row. Each answer keeps the claim type, record, and tier effect. The evidence shards keep the original rows byte for byte. [REPAIR_PLAN.csv](REPAIR_PLAN.csv) names the held source and outcome for every original. The hold columns show exact current values whose only same-record ledger witness is one row, and values with no same-record witness outside the unresolved set. A count of ledger witnesses describes provenance already in the tree. No old witness is re-admitted by that count.

## Replay

Run `shasum -a 256 -c tasks/strict-repair-2026-12-01/REPAIR_PLAN.sha256`, then `python3 -I tasks/strict-repair-2026-12-01/check.py`. The check reads the held raw files, recreates the plan, verifies the input checksums and compares the full append-only delta. It tests a different filing year, another filing's ID, and a quoted operator name the record does not hold. The held-source comparison rejects the first two by matching the cited fields to the original filing. The binding gate also rejects the operator plant. The clean additions run through the strict binding gate.

The pass journal is the sealed plan, the input checksum list and the exact reconstruction check. Each new evidence row names the earlier evidence ID it answers. No record value is changed.
