# Audit of the Smithers Ravenna lab batch

Label: claude-code smithers-ravenna-lab-2026-12-26
Result: PASS
Sample: all rows: SITE-020006, EVD-485833 to EVD-485835, LAC-000017, TST-000492 to TST-000572, LSM-000561 to LSM-000641.
Reviewers: OpenAI Codex (deep) and Google Gemini Helium (High).

Both approved commit 4681df2e50a977a4d397b3a28d1f67b1866c80c5 in round 3. Round 1 found that the operating status, the lab process and the
certificate's limit to vehicle parts needed correcting, and that the Lab Finder could not find 41 of the 81 entries by the code they show. Round 2 found that the first search
repair broke searches for nitrile rubber (NBR) and for certificate numbers. All are fixed, each with a planted test. The rows did not change after round 2.
