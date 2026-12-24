# Audit record: process values from two filings

Label: claude-code pic18-filing-process-2026-12-22
Result: PASS
Sample: All 4 additions (3 process values and 1 filing name) and 25 randomly sampled supporting fields, against OSHA's original file and the EPA permit.
Reviewers: Codex GPT-6.3 Astra (OpenAI), reviewing Claude Code (Anthropic), December 23, 2026.

Codex read commit `bedbe263`. Both sources support all 4 additions, each process matches exactly one of 7,196 Atlas sites, and it found no
personal data.

Its verdict on that commit was REFUTE, for the checker and not the data: the checker accepted the reader notes without comparing their
street and filing. The checker now compares both, with a planted error for each. Codex has not re-read that fix. No second family read
this batch: the owner said on December 23 to merge without waiting for Gemini.
