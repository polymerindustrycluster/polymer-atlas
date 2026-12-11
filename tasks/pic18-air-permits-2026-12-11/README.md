# Ohio EPA air permits at five PIC-18 sites

## Pass journal, 2026-12-11

Base `8c103b800f5dc7d8deb9f7974ea50b7c6b17fc81`. This pass uses only the
five final Ohio EPA permits below. Each claim describes what a dated
permit authorizes at its named premises. It does not establish current
activity, output, capacity, a market or a more specific process.

The pre-pass packet fixes seven witnesses, EVD-483397 through EVD-483403.
Fill one blank process and four blank material cells in `sites_OH.csv`
and append one permit note per site. Keep every other cell and append
the seven government filings to `evidence_sites_OH.csv`. Use the normal
generator for the single new `value_basis.csv` row. Private pre-pass
copies cover all three original shards or tables and the queue. The
ID check included archive links and retired IDs.

| Site | Permit and physical PDF pages | Authorized scope | Witness |
| --- | --- | --- | --- |
| SITE-000601, A | [P0140443](https://edocpub.epa.ohio.gov/publicportal/ViewDocument.aspx?docid=4238201) pp. 5, 25 | Schneller, Kent. The Compounding group includes P002, which blends pigments into raw compounds. Only `compounding_unspecified` qualifies. | EVD-483397 |
| SITE-000630, C | [P0130064](https://edocpub.epa.ohio.gov/publicportal/ViewDocument.aspx?docid=1583652) pp. 7, 19 | Storopack, Cleveland. P001 and the matching pellet records identify polystyrene. | EVD-483398 |
| SITE-000997, C | [P0135320](https://edocpub.epa.ohio.gov/publicportal/ViewDocument.aspx?docid=3056606) pp. 5, 15 | Kurz-Kasch, Newcomerstown, a held trade name. The two metal parts coating lines and their R001/R002 epoxy dip stations establish coatings and epoxy. | EVD-483399, EVD-483400 |
| SITE-001937, B | [P0137909](https://edocpub.epa.ohio.gov/publicportal/ViewDocument.aspx?docid=3792297) pp. 5, 16 | Trans-foam, Tallmadge. Both the authorization and P005 name polystyrene foam insulation boards. Record polymer foam and polystyrene. | EVD-483401, EVD-483402 |
| SITE-002114, A | [P0139216](https://edocpub.epa.ohio.gov/publicportal/ViewDocument.aspx?docid=4359369) pp. 5, 23 | Custom Pultrusions, Aurora. The fiberglass facility description and Subpart WWWW applicability to the listed units together establish reinforced plastic composites. | EVD-483403 |

The 2026-11-23 owner ruling, round 24 item 3, allows an expressly
named process at the exact A/B premises after a second family reads
the witness. See the [earlier permit pass](../p2-air-permits-2026-11-23/README.md).
The current compounding group supplies the process. The earlier Kent
coating hold stands. A reference to subsequent coating in P002 cannot
establish a coating line. The materials use SCHEMA §3.2 and §4.13 at
site scope. No parent changes, capability rows, status or tier changes,
activity dates or street edits follow from these permits.

Pellets alone do not establish foam at Storopack. The insulation board
description supplies no sales market. The readers disagreed on the
Aurora tank name, so the site gains no specific resin. The composite
claim requires the complete list on page 23 with page 5. A general
regulatory reference alone would fail.

## Provenance and replay

`packet.csv` links each controlled value to its witness, printed operator
and premises, issue and expiration dates, and one or two excerpts.
`CLAIMS_CHECKED.csv` has one row per changed field and points to the
first witness for that cell. The packet maps both values in each of
the two multi-value cells. Each witness supports its site's existing
tier. Issue and effective dates coincide. Page numbers count from the
first PDF page. Collapse whitespace after `pdftotext -layout`.

`INPUTS.sha256` seals two public indexes, five cited PDFs and a sixth
PDF for a currency check only. No later entry for these facilities
appears in the two snapshots. The other same-day Aurora document,
4359366, has identical normalized text on both relevant pages and
the same permit number, dates and superseded permit P0134852.
Use the final authorization pages for permit type. The November 22
index calls the Kent and Cleveland documents Title V, while each
document itself says Final Permit-to-Install and Operate. The indexes
establish file identity and date. Coverage ends with these snapshots.

Run at this pass with the store mounted read-only.

```sh
python3 -I tasks/pic18-air-permits-2026-12-11/check.py --store "$ATLAS_STORE"
```

The checker verifies hashes, identities, page pairs, terms, operator
and physical address, strict binding, ID allocation and the entire
data delta. It rejects altered names or places, a swapped document,
bad page and unit references, expiry, missing or altered applicability
and dropped rows. Run `python3 scripts/value_basis.py --check` for
the generated table alone. Only the process gains a filing basis under
SCHEMA §4.24. The material witnesses remain site scope evidence.

## Coverage

Across 879 active tier A–C sites in PIC-18 and their 792 distinct
operators, an owner lacks a value when neither its own record nor
any of its sites in this frame supplies one. Excluding withheld
values uses §4.24 before counting. No withheld value changed.

| Missing field | Sites before | Sites after | Owners before | Owners after |
| --- | ---: | ---: | ---: | ---: |
| Processes, stored | 503 | 502 | 325 | 324 |
| Processes, excluding withheld values | 506 | 505 | 329 | 328 |
| Materials, both counts | 576 | 572 | 365 | 362 |

ORG-000562 gains process coverage. ORG-000927, ORG-001943 and
ORG-002157 gain materials coverage. ORG-001128 already had a
material on its own record. The five sites comprise two A, one B
and two C sites. Two witnesses support A, two B and three C.
