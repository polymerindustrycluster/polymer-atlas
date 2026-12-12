# PIC-18 federal recipient identifiers · December 12, 2026

Add two organization UEIs to the 8,102 registry links at #670
`49fe9296048b1702becaa4415791b904a6384ce7`. The [packet](packet.csv)
and [input seals](INPUTS.sha256) preceded the append. The first six
columns are the entire registry delta. Both site IDs stay blank.
The remaining columns locate the independent business address and
the two original government records used for each comparison.

## Source and identity checks

[Schema §4.8](../../docs/SCHEMA.md) requires the verbatim government
identifier. The public SAM entity extract and the USAspending recipient
field must repeat the same key. Neither a name, an address, a parent ID
nor a place of performance supplies one. Check the full legal name
including its suffix, the held operator and its business street, unit,
city, state and ZIP. Compare the official recipient and raw legal name
fields. The two sources may share upstream information.

* **Kent Displays, Inc.** (ORG-001394, tier B). EVD-399478 on
  SITE-001437 identifies the operator and location. EVD-483410 also
  gives the site and the expanded corporate suffix. SAM line 594090
  shares the street but has a different entity, key and legal name
  without a matching alternate name. Only line 422460 matches the
  operator. Do not assume sole occupancy. The same UEI came off the
  registry in #465 with the entire #458 batch. This comparison starts
  from the government files. It restores no withdrawn evidence.
* **FARETEC, Inc.** (ORG-001556, tier A). The operator document in
  EVD-399445 on SITE-001622 specifies Unit 6. EVD-483250 independently
  records the unit. Exclude FY2024 member 3 row 560921 and member 4
  row 530427. Both omit the unit at the same street and ZIP. Neither
  identifies another unit. Member 5 row 618181 and SAM line 606294
  both specify Unit 6.

The [November 16 ruling](../owner-rulings-2026-11-16/README.md)
permitted filtered UEI links. The November 22 [decisions](../../DECISIONS.md)
retained the D&B and update-date exclusions and withdrew batches 5
and 6 in full. Only the public monthly file is used here. The
[source register](../../docs/sources_registry.csv) records the
SAM retrieval on November 22, 2026, both at the original #458 entry
and at this pass base. The nested ZIP holds one DAT dated November 1,
the edition date printed in its header and trailer. The hashes identify
the stored ZIP and its actual member. The outer download wrapper is
not the replay input. The contract actions predate the initial registration
dates in this SAM file. These are identifiers as reported in the
retrieved data. The comparison establishes neither the identifier in
use at award nor present status, work, employment or funding.

## Pass journal and replay

The initial screen covered 21 unlinked organizations with active A–C
sites in PIC-18. Leave the other 19 unchanged, including unresolved
charter continuity, related operators on shared premises and legal
suffix gaps. The integrator backed up the registry and queue, tested
the two source records and exclusions before writing, then appended
only the two packet rows. No other data file changes. Removing that
suffix must recover every original byte. No tier or inclusion changes.

Use a clean checkout of the pass head with Git history and the original
store, from the repository root. The offline environment follows the
[sponsor check](../pic18-sponsor-ids-2026-12-12/README.md).

```sh
uv run --offline --with duckdb==2.0.1 python -IBu tasks/pic18-federal-recipient-ids-2026-12-12/check.py --store "$ATLAS_STORE"
```

SAM lines count the header as line 1. Of 911,820 records, exclude
27 malformed rows, 466 flagged rows and two date failures before
identity matching. Count key repetitions before exclusions. For the
November 6, 2026 edition of FY2024 Contracts, member 1 means
`FY2024_All_Contracts_Full_20261106_1.csv`, and so on. Count logical
records after each header. Read all seven members and 6,709,181
transactions. The two keys select 19 transactions on 18 distinct
award keys. The replay checks every selected locator and key,
including the two exclusions. It rejects a competing alias,
a wrong or reused identifier, changed operator, street or unit,
a mistaken registration or retrieval date, a missing match or
altered input, any other data delta and a failed reversal.
