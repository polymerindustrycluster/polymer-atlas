# Source registry and documentation reconciliation

Claimed by `atlas-p2-docs-truth` on 2026-12-01. The Atlas controller uses this packet to verify the registry and the documentation against `a6f8d8bc`.

## Store reconciliation

Of 41 in-scope top-level raw folders, 40 occur in the archive manifest. The live `map-listings` shelf is documented by the map-street packet from PR #552. An exact path comparison found zero explicit shared-store locations among the 90 original registry rows. The reconciled registry covers all 41 folders and retains all 90 source IDs. Twenty rows describe distinct held pulls. Other folders are covered by explicit locations on existing records, including equivalent pulls previously represented by older staging paths. The registry cites manifest line numbers. Where both exist, the metadata receipts and checksum inventories were hashed and matched against their manifest entries.

The following counts are distinct tracked files containing the candidate archive path, a payload filename, or a source identifier in the pinned tree. An identifier match can be a mention or an earlier copy. `used_for` in the registry gives the disposition after checking those matches and the acquisition experiments log.

| Added registry row | Matching scripts | Matching docs | Matching task files |
|---|---:|---:|---:|
| bea-input-output | 0 | 0 | 0 |
| census-asm | 0 | 1 | 0 |
| census-bds | 0 | 0 | 0 |
| census-cfs | 0 | 0 | 0 |
| census-trade | 0 | 0 | 0 |
| econ-census | 0 | 1 | 0 |
| epa-neshap | 0 | 0 | 0 |
| epa-rcrainfo | 0 | 0 | 0 |
| epa-tri-basic | 0 | 2 | 1 |
| epa-tri-plus | 0 | 2 | 0 |
| ita-adcvd-orders | 0 | 0 | 0 |
| lodes | 0 | 0 | 0 |
| nhtsa | 0 | 0 | 0 |
| nih-exporter | 0 | 0 | 0 |
| ohio-epa-scrap-tire | 0 | 0 | 13 |
| ohio-tca | 0 | 3 | 8 |
| osha-sir | 1 | 0 | 27 |
| patentsview | 0 | 2 | 8 |
| permits-oh-air | 0 | 0 | 7 |
| usitc-adcvd | 0 | 0 | 0 |

The OSHA count includes shared `raw/osha/` references to earlier OSHA products. The Severe Injury Reports and Ohio TCA trials ran in a controller packet and are recorded on December 1 in [the acquisition experiments log](../../docs/ACQUISITION.md#3-experiments-log). The air-permit packet checks read the held files directly. The map-capture path appears in one script file, one docs file and four task files. Its readers are the binding gate and the task replay.

## Checks

Set `STORE` to the shared Atlas store root. Run `python3 -I tasks/docs-truth-2026-12-01/check.py --store "$STORE"` locally. The production archive manifest is required even when supplying a fixture. Besides the real run, use `--manifest` with a copy that appends a valid checksum line under a new folder, and `--registry` with a copy containing an extra ID at the SAM extract location and a conflicting status. Each fixture must exit 1 with its specific diagnostic. The absent-store run must also exit 1.

The controller's `pic18_unknown.py` at `a6f8d8bc` reproduces the three owner-level gaps. The same pinned frame was used for street, website and navigation cells and the process/market value-basis keys. Organization, ecosystem and site IDs and scoped value keys were checked for uniqueness. Validate the documents with `python3 tasks/acquisition-record-2026-11-24/check.py` and the Atlas with `python3 scripts/validate.py`.
