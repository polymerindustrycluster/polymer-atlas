# Audit record: plants that closed, moved, or were held twice

Label: claude-code plant-status-2026-12-24
Result: PASS
Sample: every plant and company change, read twice: by a separate Claude reviewer with the pages each cites, and by the OpenAI reader against the page text.
Reviewers: OpenAI (GPT), December 25, 2026; Claude (Anthropic), one separate reviewer session on December 24 and one on December 25, 2026.

The OpenAI reader read all 28 plants in the second version. It confirmed 10. A Claude reader opened the other 18 pages again. 11 were then confirmed by OpenAI, most after a better page or a
narrower claim, and seven duplicates are held because the two readers still disagree or no page settles it: SITE-000210, SITE-002190, SITE-002337, SITE-002858, SITE-003825, SITE-003998 and SITE-004156. The
Pannier company merge went with SITE-002337. OpenAI also read the six company changes and confirmed them; the Reichhold description lost its street address, which the page does not give.

For the plants closed or moved in a year only, OpenAI confirmed the year. December 31 is a stand-in, as the date note says.

What this does not show: Claude wrote the OpenAI reader's instructions and saved the pages it read. OpenAI also reviewed the code and notes three times. Its last open point, the wording of the date on SITE-003972, is fixed.

The first Claude review came earlier:

The reviewer found no ruling factually wrong, but refused the first version until it was fixed. Eleven duplicates left a company active with no open plant, two kept the thinner row, and
like moves were treated differently. The author then merged four company records, held seven duplicates and two moves, turned three pairs round, set two plants to unknown, and corrected two
company descriptions. The reviewer said the six rows marked weak should be applied.

The reviewer then re-checked the fixed version and found no wrong plant or company status. It asked for small fixes: a README line that was false for three companies, a check that counted
unknown plants as open, missing leads, and clearer wording for Pannier. It also said the cited page supports `unknown` for SITE-002746 (TaraTape).

Those last edits were not read by that reviewer; the OpenAI reading came after them. They are the fixes above, SITE-002746 set to unknown, and one more quote in the note on SITE-002594 (Gateway). For them, PASS rests on
`check.py`: the data matches a rebuild from the base commit, 20 planted errors are refused, and every quote was found on its saved page.
