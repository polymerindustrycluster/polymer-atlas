# Audit record: testing and pilot equipment outside Ohio

Label: claude-code equipment-national-2026-12-24
Result: PASS
Sample: every one of the 2,494 rows was read by the OpenAI reader against the page it cites. Before that, Claude opened 60 rows drawn at random (seed 20261224) and a second Claude reviewer opened 80.
Reviewers: OpenAI (GPT), all rows, December 25, 2026; Claude (Anthropic), separate reader sessions and the integrator, December 24 and 25, 2026.

The OpenAI reader accepted 1,929 of 2,572 rows as built. Claude readers opened the other 643 again; 565 were kept after a fix or a second reading by OpenAI, and 78 are held in
[holds.csv](holds.csv). [readings.csv](readings.csv) ties each accepted reading to the row. A check with 54 planted false claims, run on the reader before this work, caught 53; the 54th turned out
to be true.

What this does not show: Claude wrote the OpenAI reader's instructions and saved the pages it read. The integrator who ran the review also built the batch. OpenAI also reviewed the code and notes three times and
approved the last version. It left two notes on `check.py`: `--write` trusts the base commit it is given, and a reading without its row is not reported.

The Claude checks came first. Of the 60 rows, 59 held, and the one wrong access mode was fixed with three more like it. The second Claude reviewer found 60 rows wrongly marked "fee for
service" and errors in classes and names; all were fixed. A script matched all 4,044 quotes in the final rows to a saved copy of the page they cite.

The weakest evidence, the pages that were not read and what was left out are in [README.md](README.md) and [holds.csv](holds.csv).
