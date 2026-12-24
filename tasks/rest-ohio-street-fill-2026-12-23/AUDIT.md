# Audit record: Ohio streets from dated filings

Label: claude-code rest-ohio-street-fill-2026-12-23
Result: PASS
Sample: 25 randomly sampled changed values and 25 randomly sampled evidence rows (38 sites) read by hand; all 104 streets, 39 size bands and 85 activity dates checked against the stored records.
Reviewers: Codex GPT-6.3 Astra (OpenAI), reviewing Claude Code (Anthropic), December 23, 2026.

Codex read commit `137e8fed` and refused it for one value of 104 streets: SITE-000948 (Hexion) is a plant record, and its filings name the
Columbus headquarters. That street, its evidence row and its change to the debt list are gone. A scan of the 417 filings behind the 104
streets found no other headquarters, and the checker now refuses one. This PASS applies to the 103 that remain.

Codex found no personal data. It has not re-read the repaired batch, and no second family read it: the owner said on December 23 to merge
without waiting for Gemini.
