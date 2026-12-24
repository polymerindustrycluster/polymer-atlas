# Audit record: plants that closed, moved, or were held twice

Label: claude-code plant-status-2026-12-24
Result: PASS
Sample: all 34 plants in the first version, each read by one separate Claude reviewer together with the pages it cites. The same reviewer then re-checked the fixed version, commit 89b88f96.
Reviewers: Claude (Anthropic), one separate reviewer session, December 24, 2026. No reviewer from another model family has read this batch.

The reviewer found no ruling factually wrong, but refused the first version until it was fixed. Eleven duplicates left a company active with no open plant, two kept the thinner row, and
like moves were treated differently. The author then merged four company records, held seven duplicates and two moves, turned three pairs round, set two plants to unknown, and corrected two
company descriptions. The reviewer said the six rows marked weak should be applied.

The reviewer then re-checked the fixed version and found no wrong plant or company status. It asked for small fixes: a README line that was false for three companies, a check that counted
unknown plants as open, missing leads, and clearer wording for Pannier. It also said the cited page supports `unknown` for SITE-002746 (TaraTape).

**These last edits have not been reviewed.** They are the fixes above, SITE-002746 set to unknown, and one more quote in the note on SITE-002594 (Gateway). For them, PASS rests on
`check.py`: the data matches a rebuild from the base commit, 18 planted errors are refused, and every quote was found on its saved page.
