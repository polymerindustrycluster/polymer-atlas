# Individual email addresses cut from evidence rows (owner ruling 2026-12-05)

Built by: Claude Code Opus 5.5 (the controller), by script; no model read any row.

Claimed in `tasks/QUEUE.md`. AGENTS.md section 6 bars individual email addresses. Codex's review of the licence PR (#603)
found such addresses in evidence quotes. The 2026-11-22 ruling left those rows unedited and sent the remedy to the owner.
Owner ruling 2026-12-05, "Cut the address in place (Recommended)": each individual's address is replaced in place by
`[email removed]`, and nothing else in the row changes. This is a narrow privacy exception to append-only evidence. The
binding gate passes over such a row (PR #604, "Small gate route first").

## What changes

33 addresses in 33 evidence rows, 11 shards: `evidence_people.csv` 15; `evidence_sites_TX.csv` 4; `evidence_sites_IL.csv`,
`_MO`, `_NJ`, `_OH`, `_WI` 2 each; `evidence_organizations_OH.csv`, `evidence_organizations_PA.csv`, `evidence_sites_FL.csv`,
`evidence_sites_TN.csv` 1 each. By column: `claim_detail` 25, `source_ref` 6 (plain text, "… contact <address>; …"), `notes`
2. Role addresses (`info@`, `sales@` and the other local parts in `cut.py`'s `ROLE`) stay, as AGENTS.md section 6 allows in a
quote. No row is added or removed and no other cell changes.

## Check

`python3 tasks/privacy-quote-emails-2026-12-05/check.py` judges the commit (it fails on a dirty tree) against the merge
base with `origin/main`. It fails when an evidence shard at HEAD holds any address-shaped text whose local part is not a
role word; when any changed line differs from the base other than by whole addresses replaced with `[email removed]`;
when a line count changes; or when a file other than a modified `data/evidence_*.csv`, `tasks/QUEUE.md` or this folder changes. It prints
counts and `path:line` only, never values. Five planted defects each fail it: one address restored, an extra space in a
cut line, an uncommitted edit to `README.md`, an edit to a line with no address, and a change to `DECISIONS.md`.

`cut.py` applies the cut; run again on the result, it cuts nothing. It uses the binding gate's whole-address pattern
(`EMAIL_TEXT`); `check.py` uses that pattern for the cut test and a wider one for the scan for leftover addresses.

## Limits

- Release v2026.11.14 still holds the addresses and cannot be recalled; the next release replaces it.
- The live site never shows quote text, so it showed none of these addresses.
- `EVD-003526`, the row that rests on OpenCorporates alone, is a separate repair.
