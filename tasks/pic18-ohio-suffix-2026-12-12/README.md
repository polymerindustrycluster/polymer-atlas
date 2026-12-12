# Ohio charter numbers for 22 PIC-18 organizations · December 12, 2026

## Pass journal

Base `3034e2f1a4187ed1298babe516650221fd35f545`. Save a byte copy of
`data/registry_links.csv` before applying this pass. The
[December 12 decision](../../DECISIONS.md#2026-12-12--ohio-registration-checks-for-22-pic-18-titles)
limits review to the IDs in [links.csv](links.csv). Of 134 records
excluded on legal name alone, 35 matched a loose comparison. Three
fell outside the suffix rule and ten had competing histories. None
of those 13 enters this pass.

The first three cases, ORG-000120, ORG-000124 and ORG-000181, matched
the two source readings and the Atlas records. The pilot rejected
altered titles, numbers, missing sources and row loss. Read the remaining
19 individually. Require the held legal name, allowing only case,
outer whitespace, the comma before Inc. or LLC and periods in that
suffix. Keep word boundaries and all other punctuation. Trade names,
prior names, parents and sites cannot supply the match.

All 22 had one matching active registration, consistent forms and
no unresolved alternative in the reviewed material. The Atlas lists
16 corporations and six LLCs. The organizations are active in the
Atlas and have 23 active tier A–C sites in PIC-18. The strongest such
site is A for six organizations, B for six and C for ten. Organization
tiers are A for 13, B for seven, C for one and U for one.

Append 22 `OHIO_SOS_CHARTER` rows in ID order with literal numbers and
empty site keys. This takes the link table from 8,061 to 8,083 rows
and Ohio charter links from 123 to 145. Of the 792 owners of active
tier A–C sites in PIC-18, 124 will have an Ohio number, up from 102.
Keep all previous bytes. No other data or tier changes. A registration
alone gives no evidence of operations.

## Source and replay

Each proof row cites the [Ohio Secretary of State Business Search](https://businesssearch.ohiosos.gov/)
by entity number. The primary readings are the original December 8–11
session transcriptions for these 22 selections. The structured results
describe the same lookups. No new portal search took place.

Under `ohio-sos-pic18-run-2026-12-07` in the private ZIP, `session_line`
gives the file and line, `results_line` the row in `results.csv` and
`report_line` the heading in `record.md` that dates the lookup (`as_of`).
Count from one, including headers. The first [checksum](INPUTS.sha256)
covers the ZIP. The remaining paths under the logical root `raw/` point
to its members, including the original manifest.

At the clean pass head with its base available, run

    python3 -B tasks/pic18-ohio-suffix-2026-12-12/check.py --bundle /path/to/private.zip

The checker reuses the [earlier reader](../pic18-ohio-charters-2026-12-12/check.py)
to verify the digests and reconcile all 16 sessions with 700 results
without extracting or running bundle contents. It checks the 22 IDs,
proof fields, eligibility, collisions, file scope and exact append.
It tests corrupted copies and removes the append in memory to recover
the original bytes. For a later reversal, check for intervening edits
before removing just those rows. Reviewers still need the original
materials to judge history and identity.
