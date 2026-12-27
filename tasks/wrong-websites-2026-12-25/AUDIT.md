# Audit record: five websites cleared

Label: claude-code wrong-websites-2026-12-25
Result: PASS
Sample: All eight candidates. Each was read by two Claude readers and by OpenAI's model, against the copies of these pages read on December 24. The pages in `sources.csv` were read again on December 27 and hold the same quotes. The five that all three agreed on are changed.
Reviewers: OpenAI GPT-6.2 Sol (second family); a second Claude reader. Claude is also the builder.

This change adds no evidence row and no `created_by` value. The two Form 5500-SF filings in the ORG-002170 notes were read by script from the public data file.

On December 27 OpenAI's model reviewed the pull request on the new copies and supported all five removals. It refused three things, now fixed: the plant's tier (U, not C), a street taken from a mailing address, and a description over 180 characters.
