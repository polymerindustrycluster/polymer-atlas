# Headquarters localities · 2026-12-12

Built by: Codex (OpenAI)

## Pass journal

At `95b1d646e29a675cad2b024f6b7534708dc7d6f7`, six organization
records have a conflict between the recorded headquarters and a
company page. Five have both a direct statement of headquarters and
a Census county match to the street. The sixth remains open. These
are corrections to the Atlas, with no claim that an office moved.

| Organization | Prior HQ in Ohio | Supported HQ | Physical county or equivalent (FIPS) | Evidence | Shard and earlier witnesses moved |
| --- | --- | --- | --- | --- | --- |
| ORG-000105 Transcendia Inc. | Strongsville, Cuyahoga | Park Ridge, IL | Cook 17031 | EVD-483443 | OH → IL, 10 |
| ORG-000384 Intralox, L.L.C. | Twinsburg, Summit | New Orleans, LA | Jefferson Parish 22051 | EVD-483444 | OH → LA, 2 |
| ORG-000668 American Excelsior Company | Norwalk, Huron | Arlington, TX | Tarrant 48439 | EVD-483445 | OH → TX, 1 |
| ORG-000911 Johns Manville | Milan, Erie | Denver, CO | Denver 08031 | EVD-483446 | OH → CO, 5 |
| ORG-001776 S. Slesnick Company | Alliance, Stark | Canton, OH | Stark 39151 | EVD-483447 | OH retained |

SCHEMA §4.4 assigns the first four headquarters to `national_us`.
Stark remains in PIC-18 and Canton retains `ne_ohio`. Appendix C §4
and §4.13 place each organization and its earlier witnesses together.
We backed up all touched files before the pass. The destinations retain
ID order. Unrelated rows retain their earlier order, including existing
inversions in Ohio evidence. The five locality findings appear in the
inclusion log. No organization changed name, parent, status, tier,
website or verification date. No site, street or coordinate changed.

## What the evidence establishes

- **Transcendia.** The [About page](https://www.transcendia.com/about-us)
  explicitly identifies Park Ridge. The November 24 [locations page](https://www.transcendia.com/locations)
  supplies 250 S. Northwest Hwy at offset 1126. The street query omits
  the suite. This checks Cook County only. Strongsville remains SITE-000104.
- **Intralox.** [Locations](https://www.intralox.com/locations) lists
  multiple regional offices. This entry concerns the named US entity
  only. New Orleans is its stated address locality. Census places 301
  Plantation Road in Jefferson Parish. No municipal boundary, worldwide
  headquarters or parent claim follows. Twinsburg remains SITE-000410.
- **American Excelsior.** The [contact page](https://americanexcelsior.com/contact-us/)
  gives the corporate headquarters at 850 Avenue H East. The home page
  does not supply the quote. Norwalk SITE-000719 retains its unknown
  operating status.
- **Johns Manville.** [Locations](https://www.jm.com/en/our-company/jm-locations/)
  names the company's own headquarters. The address at offset 183 is
  717 17th Street. No inference about Berkshire Hathaway or the facilities
  in Milan and Defiance.
- **Slesnick.** [Locations](https://www.slesnick.com/about-us/locations)
  identifies Slesnick Recycling headquarters at 700 3rd Street S.E.,
  Canton. The title names Ohio. The separate Alliance processing label
  conflicts with the existing `hq_only` site tag. SITE-001855 and
  SITE-002050 retain their roles and blank streets. The different
  Canton street in a 2021 filing remains unsettled.
- **HELD — ORG-000149 Indelco Plastics Corp.** The
  [locations page](https://indelco.com/locations/) labels Minneapolis
  as HQ. A filing for the same street and ZIP names another employer
  and St. Louis Park. Three Census queries returned no match. Establish
  the operator and physical locality and county before changing Euclid,
  OH or clearing Cuyahoga. This hold confirms none of those fields.

## Sources and replay

`CAPTURES.csv` pairs the exact company passage with its live and archived
offsets, digests, reader and Census query, result and hash. The reader
checked the passages, their reported context and the street-level county
results on December 12. The observation date records the live read.
`BINDING_PROOF.csv` pins the indexed Wayback original bytes and dates
under §§4.13 and 4.22. All five passages occur once on each cited page.

The first, second and fourth companies have identical normalized main
text across the held November copy, live page and archive. Johns Manville
live HTML changed between reads. The American Excelsior live main text
had 1,148 characters on the earlier read and 1,145 on replay. The latter
and the archive differ at a form label starting at 760, after the same
HQ passage at 514. The Slesnick November 21 archive has the same HQ
passage at 301 as the live page at 319. Its historical original uses HTTP.
Full-page equality is unnecessary for these two passages.

The [Census Geocoder](https://geocoding.geo.census.gov/geocoder/geographies/onelineaddress)
returned one matching street and county per admitted address, using
`Public_AR_Current`, `Current_Current` and the Counties layer. Four
responses date from November 24. The fifth, `canton.json`, is the
December 12 public business query result. No county rests on a ZIP or
mailing city alone.

From the clean pass commit, set `HQ_CAPTURES` to the held November 24
`p1-hq-class-2026-11-24` captures directory. It must contain the four
county responses, the three earlier company pages and Transcendia's
locations page with their metadata. No Census request is repeated.

```sh
python3 -I -B tasks/hq-localities-2026-12-12/check.py "$HQ_CAPTURES"
```

This reads each live source and each indexed archive once, verifies
the county results and bindings, rebuilds the changed files from the
base and compares the entire change. Missing data, changed archive
bytes and altered locality, quote, party, grain, history, links or hold
fail the replay. Live HTML can vary under the main-text checks above.
The check requires an unoptimized Python interpreter.
