# Synthetic rubber at Firestone’s Akron pilot unit

## Pass journal, 2026-12-12

Base `e34eacfc014d21541534f26e64271bf6a6418529`. At SITE-001792, fill
the blank `materials` cell with `elastomers_rubber` under SCHEMA §§3.2,
4.5 and 4.13. Append the permit citation and a pilot-only note. Append
one site scope witness, EVD-483452, supporting the existing B tier.
The association concerns a named pilot unit. It establishes no current
permit validity, production, availability, process or operating status.

## Which unit the filing names

All three final Ohio EPA filings identify Firestone Polymers, facility
1677010000, 381 W Wilbeth Road, Akron OH 44301. The held operator
ORG-001716 and its Akron site match independently of the industry code.
All three print November 8, 2027 as the expiration date. The issue and
effective dates agree within each document.

- [P0133751, May 17, 2023](https://edocpub.epa.ohio.gov/publicportal/ViewDocument.aspx?docid=2322961),
  PDF pp. 7–8 and 18. The renewal lists P005 (Synthetic Rubber Pilot
  Plant, vessels and piping) separately from P801 (fugitive components).
  Count blank PDF pages 4 and 6. Excluding them gives positions 5, 6
  and 16 in the earlier reading.
- [P0138488, November 25, 2025](https://edocpub.epa.ohio.gov/publicportal/ViewDocument.aspx?docid=3915322),
  PDF pp. 5–6 and 16. This is the deciding witness. The modification
  lists P801 and its predecessor P0133751. The leak detection and repair
  condition applies to equipment in VOC service “within emissions units
  P005 (Synthetic Rubber Pilot Plant) and P028 (E to B Pilot Plant).”
  This identifies the material at P005 without treating P801 as a
  separate rubber plant or a new authorization for P005.
- [P0138406, January 5, 2026](https://edocpub.epa.ohio.gov/publicportal/ViewDocument.aspx?docid=3958223),
  PDF pp. 3, 6–7 and 17. The facility description mentions both pilot
  plants. The installation concerns P028 alone, for ethanol to
  1,3-butadiene. It supplies no evidence of commercial rubber sales.

## Five-site screen

The November 18 and 22 permit ledgers have 23 distinct sites marked
`BOUND` in at least one ledger. Five match an active A–C Ohio site in
PIC-18 on the base with blank materials, no cited Ohio EPA eDocument
in site evidence, and a latest indexed expiry on or after December 12
or none printed. These are historical file checks. The first three
sites by ID yielded one positive material reading at Akron after
checking the same premises over time. The last two yielded none.
All five earlier process holds stand.

| Site held | Final filing and physical PDF pages | Why materials stay blank |
| --- | --- | --- |
| SITE-000590, Rogers | [P0136852](https://edocpub.epa.ohio.gov/publicportal/ViewDocument.aspx?docid=3367904), 5, 15 | The unit is a metal parts paint booth. A generic metal/plastic VOC category does not identify a polymer used there. |
| SITE-001397, Saint Gobain | [P0138912](https://edocpub.epa.ohio.gov/publicportal/ViewDocument.aspx?docid=3966767), 19, 22 | Plastic parts coating names an operation. Styrene appears as a toxic contaminant. Neither specifies the polymer material for this pass. |
| SITE-001893, PolyMet | [P0133031](https://edocpub.epa.ohio.gov/publicportal/ViewDocument.aspx?docid=2782053), 29 | The restriction prohibits processing PVC and rubber-coated material. The PDF includes two blank pages. |
| SITE-002079, BASF | [P0137820](https://edocpub.epa.ohio.gov/publicportal/ViewDocument.aspx?docid=4019278), 165 | Carbon Black Manufacture is an AP-42 emissions factor reference. It cannot establish material use. |

The seven selected PDFs reproduce the text of ten indexed readings.
PolyMet 2781977 matches 2782053. BASF 4019267 and 4019269 match 4019278
in extracted text. The replay uses one sealed public PDF per distinct
text and checks the November document index and both landing lists.

## Effect and replay

For the same 879 active tier A–C PIC-18 sites, material coverage rises
from 308 to 309. Of their 792 distinct owners, 291 → 292 have a material
on a regional site and 430 → 431 have a material on the owner or a
regional site. The public filter gives the same material counts. Only
SITE-001792 and ORG-001716 enter those covered sets. No owner row changes.
Materials fall outside the generated process and market basis.

The pre-pass copies cover both Ohio shards and the queue. The ID scan
included evidence shards, archive links and retired IDs. The preceding
maximum was EVD-483451. The filing date governs the witness, with the
December 12 reading in its note. The [packet](packet.csv) fixes the one
reading and [claims file](CLAIMS_CHECKED.csv) names the changed field.

Run from the clean pass commit with the shared public snapshots and
Poppler `pdftotext -layout` available.

```sh
python3 -IB tasks/pic18-akron-pilot-permit-2026-12-12/check.py --store "$ATLAS_STORE"
```

The check requires the pinned PDF and extracted text digests, physical
pages, filing dates, unit context and strict site binding. Changing a
unit can pass identity checks alone. Controls test that swap, the wrong
plant, operator, street, page, later filing, prohibited material and
row loss. The check reproduces both full shards and the claims file
against the base. Missing sources or a different extraction stop it.
