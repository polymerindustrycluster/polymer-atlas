# Audit of the materials batch, half 1

Label: claude-code company-materials-2026-12-29
Result: PASS
Sample: all 348 rows (EVD-487978 to EVD-488325), 166 organizations.
Reviewers: Google Gemini (gemini-helium-high), blind reader of every fact on December 29, 2026 (UTC), with 73 planted errors in both halves together, none accepted; OpenAI (GPT), reader of every fact on December 25, 2026; Claude (Anthropic), the builder, reader of every accepted sentence.

The add-records tool wrote the rows. It changed no line that was there before, apart from the `materials` cell of 166 records.

30 records stood on the validator's list of records without the evidence they need. They have it now, so they are off `scripts/validate_debt_baseline.json`.
