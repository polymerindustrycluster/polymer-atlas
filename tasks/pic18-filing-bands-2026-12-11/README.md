# Dated OSHA bands for PIC-18 sites, 2026-12-11

## Pass journal

At base `e2c30e94c0515cd855355d1d0a9d75bdcdc6d981`, 426 of 879 active tier
A–C PIC-18 establishments lacked a site band. The earlier owner filter
would search 329 of them. This pass checks all 426, including the 97
whose owner or sibling already had a band. The owner measure counts
distinct operators of those 879 sites with neither an Ohio organization
band nor a known band on any of their active A–C sites in the region.

The pre-pass census fixed the scope in `packet.csv`. Fill nine empty
`employee_band_site` cells in `data/sites_OH.csv`, append the dated
`BAND-SOURCE` note to each, and append EVD-483388 through EVD-483396
to `data/evidence_sites_OH.csv`. The nine sites are two A, two B and
five C. Each new government filing supports B for its size claim. Keep
all tiers, statuses, organization fields, prior notes and evidence,
derived values and other claims intact. Private pre-pass copies cover
the original shards and queue.

| Site | ITA year | Band | Operator check |
| --- | ---: | --- | --- |
| SITE-000443 | 2025 | 50-99 | Koroseal Interior Products, corporate suffix |
| SITE-000450 | 2025 | 250-499 | Little Tikes, commercial proof below |
| SITE-000565 | 2025 | 100-249 | Prospect Mold and Die Company, held trade name |
| SITE-000627 | 2025 | 100-249 | Steere, held trade name |
| SITE-000666 | 2022 | 100-249 | Venture Plastics, Inc., legal name |
| SITE-001487 | 2024 | 50-99 | Thogus Products Company, legal name |
| SITE-001599 | 2019 | 250-499 | Zimmer Surgical, commercial proof below |
| SITE-001829 | 2025 | 10-49 | Foundation Industries, corporate suffix, unit B retained |
| SITE-001873 | 2016 | 50-99 | Enpress LLC, company field matches the held trade name |

The site count with a missing band falls from 426 to 417. The number
of owners missing size falls from 322 to 320 of 792. ORG-000421 and
ORG-001534 gain coverage through their sites. The other seven operators
already had an Ohio organization band. No size passes between records.

## Source and selection

The public OSHA snapshot of 2026-11-22 has ten ITA inputs including
partial CY2025, plus the inspection archive. See `INPUTS.sha256`.
Rows in the packet use one-based data ordinals within a CSV or ZIP
member. The ID is the form record ID. The 2019 file prints the numeric
ID with a trailing .00, retained in the locator. Use the evidence
reference for the integer ID and the exact member and ordinal.

The 2026-11-23 dated ten-year ruling in DECISIONS.md and SCHEMA §1 R13
supersedes the five-year limit. Use the earlier ten-year matcher with
2016-12-11 inclusive, 31 December of the ITA filing year and inspection
open dates. Newer contradictory qualifying filings displace older ones.
The years describe the observed bands. In particular the 2016 filing
qualifies by 20 days on this pass. All nine winners use annual-average
bands from Form 300A. No inspection supplies a band.

Each winner has a unique ITA ID in the Ohio extract, a held operator
name, consistent company field where present, matching civic street
and unit, city and ZIP5, and no unresolved competing or later filing.
The strict filing check also has to pass. At 880 B West Waterloo the
2025 filing matches the directional and unit. Older inspections with
a different street form supply no band. At Pin Oak Parkway only the
Thogus operator matches. The filing cannot size SITE-000592.

Two business names triggered the prior personal-name screen. These
are the only two individually verified exceptions for this pass.

- ITA 3224888 prints “little tikes” at 2180 Barlow Rd, Hudson, OH
  44236. ORG-000421's EVD-421340 and EVD-421341 give the business
  and address together. EVD-340100 confirms the street and ZIP on
  SITE-000450. The filing names Little Tikes. The other operator
  at that address on SITE-000454 has a different name. Prior years
  include another name and different bands. Only the single 2025
  establishment filing supplies this band.
- ITA 992480 names Zimmer Surgical at 200 West Ohio Avenue, Dover,
  OH 44622. The company field and ORG-001534's EVD-425052 and
  EVD-425053 identify Zimmer Surgical, Inc. at that address. Four
  annual filings through 2019 agree on the band.

## Holds

A row in `holds.csv` with no source date is the site's reason for
remaining blank. The 417 such rows and nine packet rows partition the
frame. Dated rows separately record 111 stale and 52 displaced filing
matches, including matches on held sites. They may overlap a site
disposition. Source rows are one-based data ordinals. A newer date
records the defeating observation in the matcher, which can itself
lose to another filing. No rejected name or count appears here.

- SITE-000034, SITE-000365 and SITE-000528 have other establishments
  at the same address in the selected year. SITE-000250 has multiple
  operations and a later inspection under a different name. Each needs
  evidence separating the establishments.
- SITE-000532 has multiple establishments including a building-specific
  record. SITE-001455 needs proof that the operator runs the licensed
  brand at this site. SITE-003108 has a city and unit conflict and
  did not clear the name screen.
- SITE-000075 lacks a matching street designator. SITE-002964 has
  two possible records. SITE-000309 has a city conflict. SITE-000357
  and SITE-001282 need an operator name match. The remaining site
  reasons follow the earlier ten-year matcher.

## Reproduction

Run from the repository root at this pass, with the read-only Atlas
store mounted and temporary space outside the repository.

```sh
python3 tasks/pic18-filing-bands-2026-12-11/check.py --store "$ATLAS_STORE"
```

The checker verifies the input seals, re-extracts 144,237 Ohio ITA and
205,924 Ohio inspection observations, and reconstructs both shards and
the three CSVs in this folder from the base. It checks both sides of
the cutoff and plants changes in memory. The initial judge accepts a
changed ZIP with the same city. The strict judge and the byte replay
both reject it. Replay also rejects a wrong operator, date, locator,
ID or band, and the loss of a site, witness or checked claim.
