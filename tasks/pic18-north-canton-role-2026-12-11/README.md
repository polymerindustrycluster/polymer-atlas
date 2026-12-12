# Physical use at North Canton, 2026-12-11

Built by: Codex (OpenAI)

## Pass journal

Scope at base `0eff5bd55b270d6eceec2550758aa16148415379` is SITE-000545
under ORG-000511 only. Apply R1 and R9 in SCHEMA §1, §4.5 and §5.3.
Correct the site type from `manufacturing_plant` to
`warehouse_distribution` only on exact operator and parcel replay.
Append two own-site observations, two source URLs, a note and one
inclusion hold. Keep ring, NAICS, tier, status, address, activity dates
and every prior claim unchanged. The integrator backed up the four
existing files before the pass.

## Why the type changes

[Locations](https://www.polymerpkg.com/locations/) identifies Polymer
Packaging at 9239 Akcan Cir. NW, North Canton, Ohio 44720. The direction
and locality match the held HQ witness EVD-399487 at 9239 Akcan Circle
N.W. The North Canton section identifies sales, customer service,
warehousing and distribution. The operator places manufacturing in a
separate section for Allendale, Michigan. The November 16 location
capture listed in [the earlier manifest](../pic18-links-corpus-2026-11-16/manifest.csv)
and the current page have identical normalized main text.

[The operator's facility description](https://www.polymerpkg.com/who-we-are-at-polymer-packaging/)
reports approximately 33,000 square feet of warehouse and distribution
space at North Canton. It also separates the functions of the two sites.
These are current site disclosures. Corporate product descriptions and
the inherited code cannot locate manufacturing at this address.

The [Stark County Auditor parcel query](https://scgisa.starkcountyohio.gov/arcgis/rest/services/Auditor/StarkCountyParcels/FeatureServer/0/query?where=PIN%3d%272014477%27&returnGeometry=false&outFields=PIN%2cTAXYR%2cSITE_ADDRESS%2cCLASSIFICATION%2cLAND_USE_CODE%2cLAND_USE_DESCRIPTION%2cTAX_DISTRICT_NAME%2cUpdatedDate%2cLAST_PROPERTY_INSPECTION_DATE&f=json&resultRecordCount=5)
returned one commercial warehouse, PIN 2014477, code 480, at the same
street number, direction, city and ZIP5. The public record was updated
December 11, 2026 and records an inspection on October 30, 2024.
The 2027 label identifies the tax roll. The December 11 read used only
the nine public parcel attributes listed in the query. This is a check
on physical use only. The parcel cannot establish an operator or owner.
It stays in the journal because the binding gate has no government web
route for parcel activity.

Taken together, the stated warehouse space and the county’s land
use support warehousing and distribution as the dominant physical
function under R1. The building total and warehouse share are unknown.
The HQ, sales and customer service functions remain in notes. An
office-only designation under §5.3 would miss the documented warehouse.

R9 calls for a physical correction and a hold where scope is in doubt.
As for [SITE-014003](../creation-error-corrections-2026-11-06/README.md)
and [SITE-016017](../creation-error-corrections-2-2026-11-06/README.md),
the single inclusion entry leaves ring and scope to the owner. It also
flags researcher-inferred NAICS 326199. Keeping these cells preserves the
prior record while their applicability remains unresolved. There is no
change to ownership, processes, markets, materials, status or tier.

## Replay

Run at the pass commit with the base available.

```sh
python3 -I tasks/pic18-north-canton-role-2026-12-11/check.py
```

`INPUTS.sha256` pins the live readings and the limited parcel projection.
The two direct HTTPS proofs use the exact December 11 responses. UTC
receipts fall on December 12. The main-text offsets are 397 and 5145.
Each quotation occurs once in body text with headings excluded. The
independent Gemini reading covers the supplied site passages and parcel
facts. The integrator separately checked the full location text, both
pages, EVD-399487 and the schema. The parcel replay compares the nine
projected fields including the dates and reports byte equality separately.
Missing sources, changed web bytes and changed parcel facts stop replay.

Among 879 active A–C PIC-18 sites under 792 owners, the count with
`manufacturing_plant` changes from 629 to 628 sites (574 to 573 owners).
The count with `warehouse_distribution` changes from 45 to 46 sites
(44 to 45 owners). Both overall sets of IDs remain unchanged.

## Public archive copies

Section 4.22 also requires independent public archive references for
both new URL rows. The links use the actual indexed timestamps. Their
dates follow UTC even when the Ohio read falls on the preceding day.
The proof rows bind to the live operator pages. The check independently
fetches both Wayback copies with the original-response modifier and
requires their pinned bytes, identical main text, location boundaries
and quote offsets. A page reached only through another URL fails.
