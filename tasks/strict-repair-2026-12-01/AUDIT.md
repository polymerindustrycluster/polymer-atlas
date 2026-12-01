# Census audit of the strict filing repairs

Label: codex strict-repair-2026-12-01
Result: PASS
Sample: Census of all 31 evidence rows carrying this label at merge da752b09 (EVD-483312 to EVD-483342: 6 in data/evidence_organizations_OH.csv, 25 in data/evidence_sites_OH.csv). Each row was judged by the binding gate and then by its strict filing verdict at the merge.
Reviewers: atlas-p1-controller-3, Claude Opus 5.5 (Anthropic). Codex GPT-6.2 Sol (OpenAI) built the batch; Gemini 4 Hydrogen and Claude Opus reviewed PR #587.

The `data/` tree at merge da752b09 has the same Git tree ID (ef166432) as the head 8cb92fb3, which is the reviewed head 18b544d0 with main merged in and this repo's census audit of PR #583 added; the added data lines against main are identical, line for line, to the reviewed delta. The batch appended 31 evidence rows. Each answers one row on the strict-gate repair list (tasks/strict-gate-defaults-2026-12-01/repair.csv) and names it; the 40 original rows are unchanged, and the 9 rows that could not be cured stay as owner questions in the PR. No record value or tier changed.

On a fresh checkout of 18b544d0 with the held store mounted, `shasum -a 256 -c tasks/strict-repair-2026-12-01/REPAIR_PLAN.sha256` passed and `python3 -I tasks/strict-repair-2026-12-01/check.py` exited 0: it rebuilt the 40 dispositions from held raw files, caught 3 of 3 planted defects (wrong filing year, another filing's identifier, unheld operator) and the strict binding gate passed all 31 rows. At the merge, `python3 scripts/check_evidence_binding.py --all` reported the 31 rows PASS, and `judge()` followed by `strict_filing_verdict(as_of 2026-12-01)` returned PASS for all 31.

## What this audit is not

It does not re-read the held filings by hand, and it does not settle the 9 owner questions. The check pins its base to 920ccec4, so its replay runs at 18b544d0.
