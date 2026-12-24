# Audit record: Smithers test services and the Standards Testing correction

Label: claude-code smithers-offers-2026-12-23
Result: PASS
Sample: 25 randomly sampled changed values read against the stored pages, then all 46 offers and all 6 corrections to ORG-001749 and SITE-001825 cross-checked.
Reviewers: Codex GPT-6.3 Astra (OpenAI), reviewing Claude Code (Anthropic), December 23, 2026.

Codex read commit `ab2c2782`. It found no wrong plant, no suite mismatch and no personal data, and every offer leaves the site blank.

Its verdict on that commit was REFUTE for one reason in the hold list: ISO 21396 was called a medical-device or management standard, and it
measures tire and road wear particles. It stays held, now for lack of a sourced method name. Codex has not re-read that fix. Follow-up: the
checker verifies Smithers' address but not separately the Standards Testing address on the same page. No second family read this batch: the
owner said on December 23 to merge without waiting for Gemini.
