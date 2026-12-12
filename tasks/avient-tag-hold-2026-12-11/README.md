# Hold 14 site tags and keep their history

On December 11, 2026 at 22:28 EST the owner held two specific tags on
each of seven Avient sites outside Ohio. The [decision](../../DECISIONS.md)
and [schema §4.24](../../docs/SCHEMA.md) govern the holds. The exact
keys live in [SITE_TAG_HOLDS](../../scripts/value_basis.py).

## What the records show

We joined all 41 capability holds in the [plant review](../avient-capability-hold-2026-12-11/review.csv)
to the same operator and site, comparing process to process and material
to material. Eight processes and seven materials matched exactly. Seven
sites had both tags when pass 16 added the records on October 30. The
matching capability claims cite the same Item 2 facility list. That
shared source cannot corroborate itself. The record history does not
establish which field supplied which.

| Site | Facility | Process match | Material match |
|---|---|---|---|
| SITE-002874 | Holden, MA | CAP-000074 | CAP-000075 |
| SITE-002875 | Mooresville, NC | CAP-000076 | CAP-000077 |
| SITE-002876 | Kennesaw, GA | CAP-000078 | CAP-000079 |
| SITE-002877 | Vonore, TN | CAP-000080 | CAP-000081 |
| SITE-002878 | Albion, MI | CAP-000082 | CAP-000083 |
| SITE-002879 | New Hope, MN | CAP-000084 | CAP-000085 |
| SITE-002880 | Phoenix, AZ | CAP-000086 | CAP-000087 |

The [Item 2 review](../avient-capability-hold-2026-12-11/README.md)
covers Avient's FY2025 Form 10-K, accession 0001122976-26-000039.
The table lists six cities in the Color, Additives and Inks segment.
It has no literal entry for New Hope. TRI identifies facilities.
Neither source establishes `color_masterbatch` or
`inks_colorants_masterbatch` at these sites. No new page reading,
evidence row or capability change follows. A hold says nothing about
whether the plant operates or has that capability.

Avon Lake (SITE-000001) already had the process on October 28
(`84cee102`, `data/sites.csv`). It stays visible as `not_yet_checked`.
No other site, company, sibling tag or claim inherits these holds.

## Application and reversal

The source tags first appear for the seven sites at `59d14071`.
The baseline for this change is `f7637fa51d144055e341125a55cbbb559524bf83`.
The shards, raw local SQLite tables and basis rows retain their history.
Ordinary lookups and merged exports exclude the listed tags. Releases
also omit the seven corresponding process basis rows. Keep the 41
capability holds separate. Leave past publications unchanged.

To release one tag, supply a dated primary source tying that exact
value to the plant. Record the evidence and review, remove only that
key in the reviewed change, regenerate outputs and check its siblings.

Run the offline replay on this change's tree with the base commit
available. It compares the full site projection and raw history,
exercises the website and query paths, builds a disposable release
and tests one-key and full reversal. Defect tests use copies only.

```sh
python3 -BI tasks/avient-tag-hold-2026-12-11/check.py
```
