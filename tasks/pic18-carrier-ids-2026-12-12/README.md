# PIC-18 carrier identifiers · December 12, 2026

The [packet](packet.csv) fixes three blank organization identifiers at
base #674 `934705e1023f91c88fc00ec68cd96744a1af8911`.
[Schema §4.8, S-5](../../docs/SCHEMA.md) permits exact carrier identity
only. Use the USDOT number to look up the organization. The filed address
serves only to disambiguate identity. These links supply no address,
site assignment, operating status, activity date, fleet or license claim.

## Pass journal

The [FMCSA Company Census File](https://data.transportation.gov/Trucking-and-Motorcoaches/Company-Census-File/az4n-8mr2/about_data)
has 4,533,674 records in the held export. `data_record` counts CSV records
from one after the header in `company_census_file_az4n-8mr2.csv`.
[Input checksums](INPUTS.sha256) locate the exact files. Agency metadata
dates the data to November 20. The download start and completion receipts
both say November 21, 2026, the retrieval date used for `as_of`. November
22 dates the archive snapshot.

Among 785 company owners of active tier A–C sites in PIC-18, five passed
the initial screen. Review kept the three listed here. Two remain on hold
for lack of independent corroboration or conflicting premises. Neither
enters the packet. The [November 22 reversal](../revert-batches-5-6-2026-11-22/README.md)
stands. Old associations can veto a mismatch but supply no proof.

All three require a full corporate title, explicit corporation designation,
an active carrier code and an MCS-150 date within ten years of this pass
and no later than retrieval. Compare every legal title and DBA, require
unique numbers and premises, and check street, direction, unit, city,
state and ZIP5. Existing independent checks use the following records.

| Organization | Independent record |
|---|---|
| ORG-001755 | Own-site address EVD-152351 |
| ORG-002135 | [OSHA ITA](https://www.osha.gov/Establishment-Specific-Injury-and-Illness-Data), partial CY2025 Form 300A file, data record 293, company field |
| ORG-000626 | Own-site address EVD-152161 |

Keep all 8,104 existing links byte for byte. Append the first six columns
of the three packet records in order, with an empty `site_id`. The source
screen and individual readings preceded application. No evidence,
verification tier or inclusion decision changes. A pre-pass copy preserves
the original bytes. To reverse on a copy, verify the exact suffix, remove
it and require equality with the base blob.

## Replay

From a clean checkout of the pass head with base history and the store
mounted, run the following command. The earlier packet reader imports
DuckDB. Only the original CSVs and receipts supply the source checks.

    uv run --offline --with duckdb==2.0.1 python -IBu tasks/pic18-carrier-ids-2026-12-12/check.py --store "$ATLAS_STORE"

The replay checks the three decisions, input seals, row counts,
conflicts, exclusions by exact append, whole-tree scope and reversal.
It does not select new candidates or decide the two holds. Negative
controls cover owner and locator changes, aliases, registration form,
age, collisions, premises, malformed CSV, prior-link loss and site use.
