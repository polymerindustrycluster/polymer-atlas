# Audit record: instruments moved out of "other"

Label: claude-code equipment-classes-2026-12-25
Result: PASS
Sample: 909 of the 910 rows in the "other" class, by name and notes. EQP-000252 was not read; pull request 725 put it there after the readings. All 230 moves come from the 909.
Reviewers: OpenAI GPT-6.2 Sol, December 25, 2026, reading blind; Claude (Anthropic), the builder, made the first reading.

OpenAI chose a type for 263 rows and Claude for 245. They agree on 235. 230 of those move, and 5 are held because OpenAI was not sure. 38 more are held because the two differ. The other 636 rows read stay
under "other" in both readings.

Added December 26, 2026: 62 notes on moved rows lose the words saying that no type fits, and nine are held. Claude chose the cuts. `check.py` lists the exact phrase edits allowed and refuses any other change to those notes. The readings above did not cover the cuts.
