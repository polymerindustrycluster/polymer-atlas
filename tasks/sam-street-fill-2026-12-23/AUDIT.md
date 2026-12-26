# Audit record: Ohio streets from SAM.gov

Label: claude-code sam-street-fill-2026-12-23
Result: PASS
Sample: all 14 streets, their 14 evidence rows and the one activity date, each read against the stored SAM.gov row and its second sign; all 14 counties against the Census geocoder.
Reviewers: Codex GPT-6.3 Astra (OpenAI), reviewing Claude Code (Anthropic), December 23 and 24, 2026.

Round 1 read `3cde4e8d`. Every street was right, and Codex refused the batch because `check.py` accepted a second sign from another business at
the same street. The check now requires the company's name and place, and refuses Codex's own case. Round 2 approved
`3bcc2d308e2e8a7a84554686639a490ce8931481`; no data file changed between the two.

Follow-up from round 2: the check would stop with an error on an EPA air-permit row used as a second sign. No sign here is one.
