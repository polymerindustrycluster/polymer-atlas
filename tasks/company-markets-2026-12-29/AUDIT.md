# Audit of the markets batch, half 1

Label: claude-code company-markets-2026-12-29
Result: PASS
Sample: all 488 facts of `data/facts/company-markets-2026-12-29.csv`, 233 organizations.
Reviewers: Google Gemini (gemini-helium-high), blind reader of every fact on December 29, 2026 (UTC), with 114 planted errors in both halves together, one accepted; OpenAI (GPT), reader of every fact on December 25, 2026; Claude (Anthropic), the builder, reader of every accepted sentence.

The add-records tool wrote the facts file. It changed no other table.

15 records stood on the validator's list of records without the evidence they need. They have it now, so they are off `scripts/validate_debt_baseline.json`.
