# Audit of the certificates batch

Label: claude-code company-certifications-2026-12-29
Result: PASS
Sample: all 52 facts of `data/facts/company-certifications-2026-12-29.csv`, 41 organizations.
Reviewers: Google Gemini (gemini-helium-high), blind reader of every fact on December 29, 2026 (UTC), with 19 planted errors, none accepted; OpenAI (GPT), reader of every fact on December 25, 2026; Claude (Anthropic), the builder, reader of every accepted sentence.

The add-records tool wrote the facts file. It changed no other table.

One record stood on the validator's list of records without the evidence it needs. It has it now, so it is off `scripts/validate_debt_baseline.json`.
