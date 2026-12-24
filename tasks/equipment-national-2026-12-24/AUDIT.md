# Audit record: testing and pilot equipment outside Ohio

Label: claude-code equipment-national-2026-12-24
Result: PASS
Sample: 60 of the 2,577 rows then in the batch, drawn at random with seed 20261224, opened on the live source page and read. Every row had already been read by a second reader who tried to refute it.
Reviewers: Claude (Anthropic), separate reader sessions and the integrator, December 24, 2026. No reviewer from another model family has read this batch.

59 of the 60 held. One access mode was wrong and was corrected, with three more of the same kind in the same lab. All 4,337 quotes in the final 2,572 rows were matched by script to a saved copy
of the page they cite. The integrator who drew the sample also built the batch, so the sample is not an independent review.

A fresh Claude reviewer then read the batch and said fix first. It found 60 rows wrongly marked "fee for service" (40 at Oak Ridge, 20 at North Dakota State), plus errors in classes, names
and notes. The integrator checked each finding against the saved page and fixed it, or recorded in the README why the row stands. Five entries that name no instrument were held, so the batch is
now 2,572 rows. The reviewer then checked the fixes and opened 40 more fee rows. It read 39, and one did not state a fee. The integrator then required a charge on the page for every fee row, moved 29 rows to
"not stated" and two back to "fee for service". The reviewer has not read this last round.

The weakest evidence, the pages that were not read and what was left out are in [README.md](README.md) and [holds.csv](holds.csv).
