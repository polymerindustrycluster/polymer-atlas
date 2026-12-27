# Audit of the Ohio permit process batch

Label: claude-code ohio-permit-process-2026-12-26
Result: PASS
Sample: all 11 rows (EVD-485801 to EVD-485811), 7 plants and 7 permits.
Reviewers: OpenAI Codex (deep) and Google Gemini Helium (High).

Both approved commit a70a7cb45f59dddd893f0d1f45fd5278fb58c99e. In round 1 Codex refused the batch at 15 values. Three Roppe values had been restored after a refusal,
spray-up at Plas-Tanks was not proved, the rows lacked the retrieval date, and the check passed several planted errors. The four values are now held, the
date is on every row, and the check refuses those errors.
