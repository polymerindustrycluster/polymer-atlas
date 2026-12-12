# PIC-18 activity witnesses · December 12, 2026

The two November 22 extracts omit dated records for six sites. This pass
keeps those extracts intact and adds six matches from the same public OSHA
archive. [SCHEMA §4.5](../../docs/SCHEMA.md) governs the two derived fields.
An inspection contributes its opening day. A 300A filing contributes the
calendar year's end and only establishes activity during that year. These
dates say nothing about present operations. A blank leaves activity unknown.

## Pass journal and source audit

Base `fab65a10e09f7dc20c44fc2f34062569d00a32b8`. The fixed screen held 76
blank and four older pairs among 879 active tier A–C sites in PIC-18.
[CLAIMS_CHECKED.csv](CLAIMS_CHECKED.csv) records each original ID in its
own source family. The ordinal counts CSV records after the header within
the named member. An empty member denotes the uncompressed partial CY2025
file. [INPUTS.sha256](INPUTS.sha256) pins all eleven archive files, both
original extracts and the four review and projection files. The receipt
counts for the 16 streams match the [earlier OSHA census](../pic18-osha-fields-2026-12-11/README.md).

| Source | National rows | Ohio rows | Located once | Applied |
| --- | ---: | ---: | ---: | ---: |
| ITA 300A, CY2016–25 | 3,206,055 | 144,237 | 25 | 5 |
| Inspections | 5,212,415 | 205,924 | 55 | 1 |

The initial four-site check accepted Kent Displays alone. SITE-000309
failed the city comparison (Cleveland versus Cleveland (Solon)).
SITE-000361 and SITE-000469 failed the operator test. Twelve altered inputs
failed. The full review checked exact operator and company, street including
unit, locality and ZIP, visit or submission, and the filing gate as of
December 12. The inclusive ten-year cutoff was December 12, 2016, with the
snapshot through November 22, 2026. Of 80 leads, 47 inspections were too
old, 15 other records failed binding or place checks and 12 more stayed
on hold after review. These include tied inspections at SITE-000538, the
brand at SITE-001455 and shared premises at SITE-001924 and SITE-002037.
The 71 remaining blanks and three earlier dates stand. No fallback picks.

The review compared nearby street variants, other Atlas sites and filings
under the same establishment IDs. The six matches below cleared the
operator and address tests. Their match tier A is distinct from site tier.
The replay checks the fixed decisions, including other records at those
streets on or after the selected period. It does not discover new candidates.

| Site | Source and period | Basis |
| --- | --- | --- |
| SITE-000608 | ITA 887391.00, 2019 | Exact company and establishment at 1150 Damar Drive. CY2020–25 use longer establishment titles that fail the operator test. No later date carries over. |
| SITE-001437 | ITA 3019916, 2025 | Same Kent address and operator as EVD-483410. ID 266755 ends in 2021 and 950083 starts in 2022. |
| SITE-001531 | Inspection 348972092, 2026-06-02 | The inspection names the operator at 350 Sprowl after the December 2024 change in EVD-170008. The older 400 Sprowl record cannot supply this date. |
| SITE-001578 | ITA 2747659, 2024 | Both names match the business at 3690 Zorn Drive (EVD-152235). ID 498884 covers earlier years only. |
| SITE-001856 | ITA 279725, 2017 | Both names match the held Anchor Industries name at the Solon site (EVD-483062). The later lead differs in street and ZIP. |
| SITE-001966 | ITA 1721764, 2021 | The held Penco Tool name and operating company agree with EVD-483063. Same establishment in 2019 and 2021. |

Pre-pass copies covered all site shards. Only the writer changed data.
[effects.csv](effects.csv) gives every before and after pair. Five blanks
gain a date and Kent advances from CY2021. The six sites comprise two
tier A and four tier B. Both withdrawn pairs at SITE-001416 and SITE-001725
remain empty. All 7,190 other pairs and every non-activity column are
unchanged. No evidence, notes, tier changes or new records.

| Population | Dated sites before → after | Owners with a dated site before → after |
| --- | ---: | ---: |
| 879 active A–C PIC-18 sites, 792 owners | 280 → 285 | 270 → 274 |
| All 7,196 sites, 4,917 owners | 2,640 → 2,645 | 2,063 → 2,067 |

## Replay at the pass revision

Use Python 3.11+ from the repository root with the pre-pass Git object and
the read-only store mounted. Set ATLAS_STORE to the store root. Missing
or changed inputs stop the replay. The filing probes run in memory.

```sh
python3 -B tasks/pic18-activity-supplement-2026-12-12/check.py --store "$ATLAS_STORE"
python3 -B -m unittest scripts/test_derive_last_activity.py scripts/test_matching.py
```

The default `python3 -B scripts/derive_last_activity.py` reads all four
sealed files before writing. Repeating it produced identical bytes.
An explicit `--inspection` or `--ita` replaces that entire family.
For historical replay use both original paths and a scratch copy via
`--data-dir`. Never use a supplement as a complete input. The earlier
passes retain their own point-in-time checks. Their exact historical
deltas apply at their respective revisions.
