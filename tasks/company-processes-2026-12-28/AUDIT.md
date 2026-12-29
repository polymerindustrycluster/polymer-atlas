# Audit of the process batch

Label: claude-code company-processes-2026-12-28
Result: PASS
Sample: all 432 rows (EVD-487546 to EVD-487977), 249 organizations.
Reviewers: Google Gemini (gemini-helium-high), blind reader of every fact on December 29, 2026 (UTC), with 50 planted errors, none accepted; OpenAI (GPT), reader of every fact on December 25, 2026; Claude (Anthropic), the builder, reader of every accepted sentence.

The add-records tool wrote the rows. It changed no line that was there before, apart from the `processes` cell of 249 records and the generated table `data/value_basis.csv`.

25 of the companies stood on the validator's list of A and B records without supporting evidence. They have it now, so they are off `scripts/validate_debt_baseline.json`.
