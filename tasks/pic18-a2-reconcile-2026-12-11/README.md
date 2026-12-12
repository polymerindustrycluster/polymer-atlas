# A2 · two existing matches for site size

Pass journal, December 11, 2026. Built by Codex (OpenAI). Base
`3bf68731642a4898600300728ab8a2ef77595187`.

## Scope and result

Data Axle U.S. Businesses, library access, read December 6, 2026.
Each result is a **directory estimate for one location**, expressed as
an Atlas band only. It has the lowest priority under [R13 source 5](../../docs/SCHEMA.md).
Any qualifying filing replaces it. Neither band measures current employment.

| Blank filled | Owner | Evidence | Effect |
|---|---|---|---|
| SITE-000303 | ORG-000745 | EVD-483440 | supports_C |
| SITE-000012 | ORG-000013 | EVD-483441 | supports_C |

Both sites remain tier C. The two site rows change only in
`employee_band_site` and a dated `BAND-SOURCE` note. Two new site
witnesses carry the directory name, date and exact file and row.
The notes and evidence carry the attribution in the canonical and merged
tables. The site profile and regional directory label current directory
bands as location estimates with the Data Axle name and December 6 read
date. The regional directory CSV keeps the site basis and records the
source and read date by location in `employee_band_sources`.
No owner field changes. Among 879 active tier A–C PIC-18 sites, size
unknown falls from 417 to 415. Among their 792 owners (organizations and
ecosystem entities), those with neither an Ohio owner band nor a band
on any such site fall from 320 to 318.

## Frozen pilot

The December 4–6 rulings allow labelled blank bands with spelling-only
identity checks (§4.13). The [December 6 A2 stop](../../docs/ACQUISITION.md)
stands. Two of 25 sites passed, below five required to search more sites.
This pass uses only the original observations. It adds no lookup,
code expansion, name reading, legal-name substitution or later sample.

The preregistration and frame seals checked before application. Restricting
the earlier ranked frame of 270 sites to Ohio gives 201 sites on 189 owners.
Skipping the first draw's owners and taking one site per remaining owner
in rank order reproduces all 25 units. The checker reconstructs the
sealed draw from base addresses, including ZIP5 where the site has ZIP+4.
A route failure before B14 yielded no count or download. Its successful
retry counts once. Three searches returned zero, one was too broad and 21
returned files. All 21 reached the queried ZIP5 and street number.
The 82 export rows give the following reconciliation.

| Pair population | PASS | FAIL | HELD |
|---|---:|---:|---:|
| Original unit, company or legal name, 12 pairs | 2 | 8 | 2 |
| Company name, all Ohio blanks, 13 pairs | 2 | 9 | 2 |

The original eight failures comprise six names and two streets. One
unit-designator hold and one two-record collision remain holds. Eleven
pairs recur with identical verdicts and reasons. The legal-name-only pair
drops from the second comparison. Two pairs outside the draw enter that
comparison only, one failed name and one collision. Neither can qualify.
The pair seal hashes the sorted site ID, file, ordinal, verdict and reason
tuples from the original score using Python's default JSON encoding.
The evidence locators use the actual address-search snapshot.

## Reproduction

Run at the pass commit in a clean checkout with the base in history.
Set `ATLAS_STORE` to the authorized store root. No input is optional.

```sh
python3 -I -B tasks/pic18-a2-reconcile-2026-12-11/check.py
```

The checker reads the sealed exports by script, reruns the current gate,
requires a unique street and a single band for the entire range, and
compares all data bytes to the projection from the base. It reuses the
December 6 band parser and writer and the December 11 filing replay.
Neither street appears in the checked Ohio OSHA extracts or retained
PPP inputs. Neither site or owner has a prior size witness. This test
covers those holdings only. Negative controls cover duplicate locators,
an unheld name, a suite, ZIP, range boundaries and malformed CSV.

The integrator backed up the queue and both shards before editing.
Evidence allocation follows the maximum across shards, archive links
and retired IDs. All other records and earlier holds stand. The audit
covers the whole new label. The private exports stay in the store.
