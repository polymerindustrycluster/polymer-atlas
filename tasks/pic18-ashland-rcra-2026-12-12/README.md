# Ashland site industry code · 2026-12-12

Base `0246837dc9ebcbfe31c0d7fc0a08f18027f2d42d`. This pass checked
six blank primary codes and two blank ZIPs from the [earlier filing
review](../pic18-osha-fields-2026-12-11/README.md). Its decisions on
those filings stand. EPA records support one separate code witness.

At SITE-000734, Bostik, Inc. (ORG-000683), the blank primary NAICS
becomes **325520** with source type `government_filing` and medium
confidence. No edition is stated. EVD-483442 supports B for the claim.
The site remains C. The code describes a filing classification. It
establishes neither a process nor current operation.

## Primary designation and the conflicting entry

All row numbers count data records from one after the header.

- ECHO RCRAInfo handler OHD071114375 has one facility record
  (RCRA_FACILITIES 987169) and one code (RCRA_NAICS 71251). The
  operator and 1745 Cottage Street, Ashland, OH 44805 match the held
  organization and site. Only this site matches the street and ZIP.
  Ohio FRS record 3435 confirms Ashland County and registry
  110000741886. Both existing registry links point to the same site
  and operator. The observation date is the 2026-11-22 ECHO snapshot.
  We checked it on 2026-12-12. Neither date gives a filing date.
- In BR_SITE_SUMMARY_0 the same handler, operator and address have
  PRIMARY NAICS 325520 in 2025 (186265) and 2023 (186266). Eleven older
  records through 2021 have another operator and only five digits.
  We used no code from them. The reports confirm primacy for the ECHO
  code under SCHEMA §§2.1, 4.5 and 4.13. A report alone cannot replace
  the supported ECHO citation.
- FRS_NAICS_CODES links the handler to 325520 (1213102) and TRIS
  44805SHLND1745C to both 325520 (39571) and **325110** (65302).
  FRS supplies no year or primary flag for the latter. Its history
  remains unresolved. Both the site and evidence notes retain it.
- Direct TRI Basic forms match both IDs, the operator and the premises.
  All 8 forms for 2024, 7 for 2023 and 7 for 2022 give 325520 in
  PRIMARY NAICS. All five secondary slots are empty on each form.
  No dated primary in this set contradicts the two recent reports.
  The crosswalk cannot establish a current or secondary code by itself.

## Seven fields kept blank

| Site | Field | Reason |
| --- | --- | --- |
| SITE-000062 | NAICS | Different operator and five digits only. The 2013 report cannot supply a current six-digit code. |
| SITE-003327 | NAICS | No RCRA code for the handler. FRS gives 424690 without designating a primary. |
| SITE-003622 | NAICS | No permit NAICS for OH0114511. Two RCRA codes lack primacy and the 2009 report is stale. |
| SITE-004341 | NAICS | Two registry identities, multiple codes and the earlier 325211 versus 325991 and ZIP conflicts remain unresolved. |
| SITE-004436 | NAICS | The operator fails the held-name test and 424690 lacks a primary designation. |
| SITE-001433 | ZIP | 44102 versus 44111 and LLC versus LP remain unresolved. |
| SITE-002124 | ZIP | Permit P0135276 gives 43035 and 43832 on physical pages 1 and 5. Neither settles the address. |

## Application and replay

Backups preceded the pass. The projection appends one note to the
site, fills three blank NAICS cells and appends one code witness after
the highest allocated evidence ID. No other site field, registry link,
earlier witness or derived value changes. Among 879 active A–C PIC-18
sites, blank primary codes fall from 25 to 24. Among their 792 distinct
owners, those without a code on any of these sites fall from 23 to 22.

With the read-only store mounted and `ATLAS_STORE` set to its root,
run from a clean checkout of the pass commit with Python 3.11+.

```sh
python3 -I -B tasks/pic18-ashland-rcra-2026-12-12/check.py
```

The checker verifies the seven input hashes, handling rules and full
source yields, then rebuilds the admission, checks strict binding and
compares the complete data change and both CSVs against the base.
It tests altered IDs, operator, premises, year, primary and secondary
codes, omitted proof, disclosure, edition and unrelated changes.
For the holds it checks that the earlier decisions and blank fields
remain intact. It does not repeat the wider permit and OSHA screening
or use those sources for the admission.
