# W50 second witnesses, 2026-12-11

Built by: Codex (OpenAI)

## Pass journal and census

Two filings corroborate six fields. Neither passes the full site
address gate. All published values and every evidence row remain
unchanged. No new evidence label, ID, archive link or tier change.

The [December 2 decision](../../DECISIONS.md#2026-12-02--1546-pr-596-merge-now-fix-scripts)
assigned these two cases from the [December 2 recheck](../strict-repair-2026-12-01/RECHECK-2026-12-02.csv).
The December 1 strict filing defaults and 17:23 hold ruling still
apply. The recheck searched for agreement with each field. Admission
under SCHEMA §4.13 also requires agreement on the whole site match.

- **SITE-000042, tier C, EVD-483006.** OSHA ITA CY2020 filing 1297995
  for establishment 708605 agrees on 3835 Copley Rd., OH and 44321.
  The filing prints Copley. The site records Akron. The ordinary street
  and ZIP match passes, then the strict city check fails. The filing
  cannot settle locality. Its physical line 207009 is CSV record 206919
  excluding the header.
- **SITE-000610, tier U, EVD-483115.** CY2016 filing 20370 for
  establishment 67077 agrees on Avon, OH and 44011. The site has no
  street to compare. The ordinary OSHA address check fails even with
  the complete printed address. The blank-street place-only route
  requires a county-bearing registry witness. This ITA filing cannot
  use that route. Physical line 19833 is CSV record 19832. The period
  ends 2016-12-31. Its ten-year eligibility runs through 2026-12-31
  inclusive. From 2027-01-01 it also fails on age.

[HELD.csv](HELD.csv) identifies the original rows and locators.
[CLAIMS_CHECKED.csv](CLAIMS_CHECKED.csv) lists each held field with
no new evidence ID. The census covers both candidates and zero
admitted rows. The integrator backed up the existing claim ledger and
Ohio site evidence before replay. The earlier verdicts remain in their
original packets.

## Reproduce

Set `ATLAS_STORE` to the shared store root. Run from the clean pass
commit with base `ccd3fe733493dc7675a049893fa9ef6165348435` available.

```sh
python3 -I tasks/strict-witness-w50-2026-12-11/check.py --store "$ATLAS_STORE"
```

The check reads committed blobs, compiles the Python sources, verifies
both input digests, reads the original filing lines and calls the binding
gate on both candidates using the day of execution. The two cutoff dates
are boundary tests only. It verifies that the entire data delta is empty.
Ignored files are outside the scan. A passing replay confirms both holds.
