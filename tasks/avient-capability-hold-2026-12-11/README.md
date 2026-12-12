# Review of Avient plant capabilities

## Pass journal, December 11, 2026

Codex is the sole applying integrator. The pre-application base is
`ac3e0f6daa8ae300d907e47bc80a4e8e3b6720d7`. Backups of existing
files matched that base. Apply the December 11 decision to CAP-000064
through CAP-000087 and CAP-000089 through CAP-000105 only. Keep
CAP-000088, the separate EPA record. Append a blank review field to
unaffected records. Preserve every ID and key, source reference, date
and creator. Change only the review field, notes and filing authorship
on the 41 historical claims. No evidence, site, organization, tag,
status, tier, membership or address changes. No new or withdrawn claim.

The first test used the two Avon Lake records. Leaving both available
despite a hold incorrectly retained two national site/program pairs
with PROG-000065 and PROG-000162. Removing just those two claims from
the calculation preserved every other pair, including all Ohio pairs.

## Source reading

Avient's [2025 Form 10-K](https://www.sec.gov/Archives/edgar/data/1122976/000112297626000039/avnt-20251231.htm)
covers December 31, 2025. SEC submissions metadata for CIK 0001122976
identifies accession 0001122976-26-000039, filed February 17, 2026,
primary document `avnt-20251231.htm`. The metadata confirms identity
only. Read [the issuer's report](https://www.avient.com/sites/default/files/2026-03/453482_P41011_AVIENT_2025%20AR_PROOF_rev2_MS_Low-Res.pdf)
at PDF page 24 of 86, printed page 14, Item 2, Properties.

The first column covers Specialty Engineered Materials (SEM). The
other three cover Color, Additives and Inks (CAI). Read each column's
numbering separately. The numbered U.S. entries are SEM 1–11 and CAI
1–20. Footnote (b) identifies the three additional U.S. locations
as design centers or labs, outside the manufacturing count.
[places.csv](places.csv) records these distinctions. The table has
no plant-specific process, material or product column.

The [review](review.csv) records the prior notes' segment assertions
separately from the actual table. Nine explicit assignments contradict
the column heading. Bethlehem and New Hope account for four rows with
no literal city match. Do not substitute Lehigh Valley or Minneapolis.
The other 28 claims have a city match with no contradicted segment,
which still cannot establish a capability. The Greenville note's
reference to Item 1 supplies no separate site-specific proof here.
A hold makes no finding that a plant lacks a capability.

The base preserves the original notes and `government_filing` labels.
The corrected `company_disclosed` describes authorship of the cited
10-K only. The SEC hosts it. No row gains support from the correction.

## How to verify this application

Use this application tree with its Git base available. Run
`python3 -BI tasks/avient-capability-hold-2026-12-11/check.py`.
The check needs the issuer URL, Poppler's `pdftoppm`, Tesseract
with English and space for a temporary database and release. It
checks the exact issuer PDF bytes before rendering page 24 at 180 dpi.
The report's text layer is unreliable. The independent reading used
the image. OCR checks the printed page, both headings, U.S. entries
in column order and footnote (b) against the pinned transcription.
A missing page, digest mismatch or reading discrepancy stops replay.
The SEC metadata check confirmed the accession independently. Network
replay here uses only the issuer copy.

Review the column break between SEM and CAI on the printed page.
Compare each entry to the original site, operator, source and notes.
In particular, check Avon Lake at SEM 10, Norwalk at CAI 16 and both
nonliteral cities. Confirm that Greenville's historical product entry
stays held and the distinct EPA record survives. The numbered entries
and nonmanufacturing lab entries have separate labels in the packet.

The replay checks the complete data delta, original and resulting
program pairs, retained terms and evidence, individual reversal,
historical SQLite table, live detail and rollup views, agent and CLI
lookups and both release formats. The historical comparison treats
the original table as having no holds. The one-key restoration is
synthetic and never writes to the register. Run the matching CLI,
agent, release and validator tests for malformed status, duplicate
keys, legacy builds and a stale database with the same row count.
Reproduce older passes on their original commits.

For an actual restoration, provide a source that names the plant and
directly supports that exact capability. Review the replacement on
the same record ID and key under §4.15. Preserve the correction trail.
A segment label, nearby city or a blanked hold alone cannot restore it.
