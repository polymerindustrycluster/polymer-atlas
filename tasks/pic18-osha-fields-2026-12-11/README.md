# PIC-18 site ZIPs and industry codes from OSHA records

## Pass journal, 2026-12-11

Base `be5ec66ed84e46845e1f215d998f655df618e650` includes the December 11
Census ZIP fills. The scope here is the remaining blank ZIPs and primary
NAICS fields on active tier A–C sites in PIC-18. Only an exact, dated
OSHA establishment record can fill a field. [SCHEMA §§2.1, 4.5 and 4.13](../../docs/SCHEMA.md)
and the [December 1 strict filing ruling](../../DECISIONS.md#2026-12-01--strict-filing-gate-defaults)
govern. The date window runs from 2016-12-11 through 2026-12-11 inclusive.

| Field | Blank before | With street | Fills by tier A / B / C | Blank after | Owners with no site value, before → after |
| --- | ---: | ---: | --- | ---: | ---: |
| ZIP | 78 | 23 | 1 / 3 / 1 | 73 | 67 → 62 |
| Primary NAICS | 30 | 26 | 0 / 5 / 0 | 25 | 26 → 23 |

The denominators are 879 sites and their 792 distinct owners. An owner
counts as covered if any site in that frame has that field. The ten
fills cover ten sites. The five ZIPs and three of the five codes give
their owners first coverage in this frame. One site lacks both fields,
so 108 blank fields represent 107 sites.

The earlier pilot checked three code gaps and three ZIP gaps. Three
codes and two ZIPs passed its initial match. SITE-000453 later failed the
conflict screen. SITE-000393 failed the initial operator check and
subsequently received its Census ZIP. SITE-000448 passes for ZIP only. The check reconstructs the post-Census frame and screens
all 108 fields, including the six code sites with exact inspection leads.

## What the records show

The source is the public OSHA archive of 2026-11-22. The ten ITA
Form 300A files cover CY2016–25, with CY2025 partial. They contain
3,206,055 records including 144,237 Ohio records. Six members of the
inspection archive contain 5,212,415 records including 205,924 Ohio
records. Each [packet row](packet.csv) has an original ITA record ID or
inspection activity number, its file, any member and a one-based data
row after the header. ITA establishment IDs are separate. Numeric ID
3019916 occurs once in each system. Only the ITA record supports Kent.

Of 49 gaps with a street, 36 had an Ohio street key hit (226 ITA and
138 inspection comparisons). This broad screen includes other names
and localities to find conflicts. Each witness must independently match
the held operator and civic street, units and buildings, city ignoring
case, OH and any recorded ZIP, and pass the strict binding gate. A
different ZIP at that street blocks a fill. A concurrent or newer
conflicting code also blocks it. A weaker name or a different city
cannot supply a value.

### ZIP decisions

| Site | Selected record | Reason |
| --- | --- | --- |
| SITE-000448 | ITA 2952201, CY2025 | LG Chem America Inc. matches the owner and the exact Ravenna street. Two separate ITA establishment IDs share that street and 44266. Only the America filing supplies the ZIP. No establishment, size or industry information transfers between the two. |
| SITE-001428 | ITA 3238954, CY2025 | IML Containers Ohio at the Alliance address gives 44601 in both CY2024 and CY2025. |
| SITE-001703 | Inspection 348256025, 2025-05-20 | Both May inspections state Copley and 44321, consistent with EVD-385018. Six other street hits say Akron and also give 44321. They fail the city test. No locality decision. |
| SITE-001747 | ITA 520658, CY2018 | Fastforming.com at the Rittman street gives 44270, also in both November 2018 inspections and EVD-152321. |
| SITE-001801 | Inspection 345250559, 2021-04-14 | The printed South Campbell Street in Sandusky matches the site and EVD-340608 at 44870. Later Campbell Street filings omit South and cannot serve as witnesses. |

### NAICS decisions

Each selected establishment record has one six-digit `naics_code`.
The code comes from that field alone. The three CY2025 ITA rows
state edition 2012. The inspection records give no edition. Confidence
is medium for these dated administrative classifications. A code
does not establish a manufacturing activity, process, ring or parent
classification.

| Site | Selected record | History at the street |
| --- | --- | --- |
| SITE-001419 | ITA 2920026, CY2025 | Bauer at Progress Drive reported 326199 in CY2022–25 after 333243 in CY2017–21. No Bowman Street record supplies this value. |
| SITE-001437 | ITA 3019916, CY2025 | Kent Displays reported 334418 in every CY2016–25 filing. Inspections in 2018 and 2019 carried 334419. The later filings consistently state 334418. |
| SITE-001847 | ITA 3062698, CY2025 | Nine ITA rows at North Pleasant give 332323. The other nonzero inspection codes, 332116 and 541990, date to 2006. |
| SITE-002897 | Inspection 347953002, 2024-12-30 | Avient at Norwalk has 325211. CY2024 and CY2025 ITA rows also give 325211 after earlier 325991. Their location-qualified names fail the operator check. |
| SITE-002904 | Inspection 347031122, 2023-10-13 | Myers at Wadsworth has 326199 in July and October 2023 after 325211 in July 2022. CY2022–25 ITA rows agree on 326199. The combined Myers and Akro Mils name fails binding. Older Akro-Mils rows include 333249. |

No site tier changes. Each new evidence row supports B for its specific
claim. `observed_date` carries the filing period end or inspection opening
date per §4.13. The evidence notes give the actual read date. Short
site notes identify the field, record and witness. All existing
fields outside these fills, their NAICS provenance and appended notes
remain intact.

## Holds and replay

[CLAIMS_CHECKED.csv](CLAIMS_CHECKED.csv) lists every blank field at base.
[holds.csv](holds.csv) accounts for 98 holds. Of these, 59 fields lack a
street, 13 have no Ohio street key hit, 18 have no matching operator
at that key and eight have specific exclusions. Keep the Hartville,
Cleveland and Boardman ZIP conflicts open. The Chemionics inspection
is stale with no usable code. Its filing company differs. The two
remaining exact inspection leads at Micro-Poise and Radici conflict
with later filings. The HB and Progressive names fail binding.

Run from the repository root with the base commit and read-only store
available. [INPUTS.sha256](INPUTS.sha256) pins all 11 original files.

```sh
python3 -B tasks/pic18-osha-fields-2026-12-11/check.py --store "$ATLAS_STORE"
```

The check requires the public handling designation, all input hashes
and full national and Ohio counts. It rebuilds the packet, hold and
claim lists and both complete shards. It checks every other data path
against the base. Planted errors cover a substituted SIC, wrong
record or activity, stale and future records, operator, city, unit,
ZIP and newer conflicts, overwrites, omissions and unrelated edits.
