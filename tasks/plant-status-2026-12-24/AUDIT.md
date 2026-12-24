# Audit record: plants that closed, moved, or were held twice

Label: claude-code plant-status-2026-12-24
Result: PASS
Sample: all 34 plants in the first version, each read by one separate Claude reviewer together with the pages it cites.
Reviewers: Claude (Anthropic), one separate reviewer session, December 24, 2026. No reviewer from another model family has read this batch.

The reviewer found no ruling factually wrong, but refused the first version until it was fixed. Eleven duplicates left a company active with no open plant, two kept the thinner row, and
like moves were treated differently. The author then merged four company records, held seven duplicates and two moves, turned three pairs round, set two plants to unknown, and corrected two
company descriptions. The reviewer said the six rows marked weak should be applied.

**Nobody but the author has read the fixed version,** including the four company merges, the two plants set to unknown and the changed scripts. PASS rests on the reviewer's reading of the
first version and on `check.py`: the data matches a rebuild from the base commit, 17 planted errors are refused, and every quote was found on its saved page.
