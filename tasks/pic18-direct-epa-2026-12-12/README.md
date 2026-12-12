# Direct EPA lookup keys for 15 PIC-18 sites · December 12, 2026

## Pass journal

Base `e34eacfc014d21541534f26e64271bf6a6418529`. Save byte copies of
the registry, claim ledger and decision log before applying this pass.
The [owner decision](../../DECISIONS.md#2026-12-12--direct-epa-checks-for-16-pic-18-identifiers)
limits this check to the 16 keys marked `1` in [scope.csv](scope.csv).
Append only the first six fields of [packet.csv](packet.csv), in order,
to `data/registry_links.csv`. Keep all 8,083 existing rows unchanged.
No other data edits. The 8,099 rows include 135 RCRA handler IDs and
22 NPDES permit numbers across the Atlas.

Among 879 active tier A–C sites in PIC-18, RCRA coverage rises from
105 sites to 119 and NPDES coverage from 18 to 20. The number with
either identifier rises from 109 to 124. Dover Chemical gains one of
each. Seven recipient sites are tier A, three B and five C. These
identifiers support filing lookup only. They do not establish permit
validity, current operations or compliance.

## Why the old decision stands

[The earlier packet](../pic18-epa-identifiers-2026-11-22/README.md)
required a returning link to reproduce the basis in the #465
quarantine. Of the 23 basis discrepancies in #477, 22 originally
relied on an FRS match. On the original frame, 20 failed the FRS
name test and two failed the FRS street test. The latter two used
a dotted direction in the FRS record. The direct program records
preserve NW. The remaining key, SITE-001577, had a direct basis
but also failed the held-name test. Keep that objection.

The seven exclusions comprise that key, both SITE-002130 numbers
and the SITE-003470 number lacking a current held operator match,
SITE-000273 and SITE-001744 with conflicting FRS names, and the
SITE-000521 RCRA number with a different operator and street in
another program. The NPDES key at SITE-000521 has a separate,
uncontested program record. The second program using the Dover
RCRA number agrees on the operator, site and FRS key.

## Source and review

Read the original [EPA ECHO downloads](https://echo.epa.gov/files/echodownloads/)
in the November 22 snapshot. The [source register](../../docs/sources_registry.csv)
dates retrieval to November 21 (`epa-echo`, `last_pull`). Use that
date for `as_of`. December 12 is the replay date. No new retrieval.

For each program ID, `src_path` gives the ZIP relative to `raw/` and
the member after `!`. `src_sha256` covers the ZIP and `src_row` the
one-based CSV record after the header. The only affirmative basis
is `echo_join_name_street_exact` in RCRA_FACILITIES or ICIS_FACILITIES.
Require the held operator's legal or trade name, civic street including
direction and units, city, state and ZIP5. Check county where supplied.
No former operator, parent, site-only name or shared-premises exception.

FRS is a conflict check. In `frs_downloads.zip`, `program_rows` lists
every occurrence of the literal ID in `FRS_PROGRAM_LINKS.csv`, including
other programs. `frs_row` locates `frs_id` in `FRS_FACILITIES.csv` using
the same counting convention. The program and ID must point uniquely
back to the existing FRS key for the same operator and site. Review
the names and notes individually. For RFD the program names the
current company and the FRS label names it first. A historical alias
cannot qualify. The two EPA files describe related records.

## Offline replay

From the clean pass head with Git history and the store mounted, run

    uv run --offline --with duckdb==2.0.1 python -IBu tasks/pic18-direct-epa-2026-12-12/check.py --store "$ATLAS_STORE"

The checker verifies [input hashes](INPUTS.sha256) and scans all four
raw CSV members. It uses the #477 matching functions with the shared
unit parser at its current location. The earlier module imports DuckDB.
Replay uses no database or observation index. It checks the original
frame at `393c3895`, the current records, the seven exclusions, the
exact append and planted failures. Reversal on a copy must recover
the original bytes. For a later rollback check for intervening edits
before removing only the 16 specified links.
