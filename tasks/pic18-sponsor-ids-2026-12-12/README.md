# PIC-18 sponsor identifiers · December 12, 2026

Pass base #667 `868dfad8e2c12b89f18f5fc5d88442690d6605a0`. The
[packet](packet.csv) fixes the three blank organization links before
application. Append only its first six fields, in order, to
`data/registry_links.csv`. Preserve all 8,099 prior links byte for byte.
The integrator saved the original registry and queue before edits.
Removing just the checked suffix must restore the registry exactly.

## Basis and limits

[Schema R11 and §4.8](../../docs/SCHEMA.md) require the sponsor name
and street and exactly one employer number. Compare the full legal
title including its suffix, numbered street and unit, city, state and
ZIP5 with the current record. Each street has separate Atlas support.
Use `SF_SPONS_US_ADDRESS1` only to compare with that held street.
The [November 22 mailing and December 1 filing decisions](../../DECISIONS.md)
still govern evidence. No street, site attribution, status, staffing,
ownership or occupancy claim follows from the filing. Each link belongs
to the legal organization and leaves `site_id` empty.

- **Allpass Corporation** matches in three street records. Exclude
  2024 row 222262 with a box on line two and 2025 rows 207382 and
  332968 with only boxes. None gives a different business location.
- **Herbert USA Inc** matches directly. Keep the leading zero. Its
  German parent has a different title. The held street was blank in
  #453 and filled in #486. The ITA route remains closed here.
- **Performance Additives of America LLC** matches under its own
  legal title in the 2023 file. The acquisition note does not transfer
  this identifier to a buyer or to a shorter similarly named company.
  This is a historical filing lookup only.

The earlier Form 5500 sponsor index used name and state for discovery.
It supplies no key here. All three had no EIN immediately before or
after #453 or after the #465 reversal. Keep all prior exclusions.

## Replay

Use a clean checkout of the pass head with history and the original
[sealed inputs](INPUTS.sha256). At the repository root run

```sh
uv run --offline --with duckdb==2.0.1 python -IBu tasks/pic18-sponsor-ids-2026-12-12/check.py --store "$ATLAS_STORE"
```

`sf_rows` lists `file year:one-based CSV record after the header` in
the sole CSV member of `F_5500_SF_<year>_Latest.zip`. The number must
equal the original nine-character `SF_SPONS_EIN`. The DOL retrieval
date is `dol-form-5500`'s `last_pull` in [the source registry](../../docs/sources_registry.csv).
The scan covers both EFAST2 series for 2023–25 and OSHA ITA 2016–25
(partial 2025). It checks every file hash, width and record count,
searches by names, employer numbers and streets and compares the
selected business fields and locators. ITA records can reveal conflicts
only. Missing digits in those records can trigger a comparison but
cannot supply or repair an EIN. The replay rejects a changed key,
wrong operator, changed premises, omitted or repeated match, lost
challenger, prior assignment or changed registry prefix.
