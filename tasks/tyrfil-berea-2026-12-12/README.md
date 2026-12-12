# Berea polyurethane source correction · 2026-12-12

## Pass journal

One existing material key, CAP-000348, SITE-000279, ORG-000262, polyurethane_pu. Compare e9e2b2917ede7268d7d44412d12b9cda06e0ff8e. Before application the integrator saved both files to be changed, checked the old assertion against the two national TRI Basic extracts, read the three operator pages listed in CAPTURES.csv and rejected the original attribution. The pass changes provenance, source_ref, observed_date and notes only. Retain the original creator and the original source and date in the supersession history. No hold, allocation, tier, evidence, relationship or activity change.

## Reading under §§3.6 and 4.15

The operator's May 7, 2024 article identifies TyrFil flatproofing as foam fill, locates foam fill manufacturing at its Berea plant and describes the branded material as polyurethane. Read those passages together, not the separate US-wide development statement or recycling reference. In the normalized text, check the date at character 58 and product, plant, manufacturing and material at 1337, 1563, 1619 and 2044 respectively. The June capture agrees. The observation is the December 12 read of that dated disclosure. It makes no claim of present operations, resin synthesis, volume or other products.

The article identifies the plant by locality. The operator's separate July contact capture at offset 585 ties Carlisle TyrFil to 140 Sheldon Rd, Berea OH 44017. The held operator also has the Carlisle Polyurethane Systems name, matching the filing at that exact address. EVD-483146 identifies the name on the door only. Its original November archive returned a redirect in the preceding check. This pass does not count it as replayed or replace it. The direct July URL and seal stand separately.

For facility 44017THCLC140SH the two reporting-year 2023 entries (27066, 30114 of 78647) and three 2024 entries (21879, 51974, 62310 of 77295) report only 325211. These are one-based logical data records excluding the header. The prior reference to 326150 is unsupported. Neither the operator name nor the classification establishes this material.

## Recheck

Run `python3 -BI tasks/tyrfil-berea-2026-12-12/check.py` at the application revision with ATLAS_STORE pointing to the indexed store, the base Git object available and network access to the three explicit URLs. No other web locations are needed. Read the handling index first. Use only business columns. INPUTS.sha256 pins the extracts and capture metadata. The replay checks raw archive bytes and normalized text, and requires the live text to match even if its surrounding HTML changes. Missing inputs, redirects and changed passages fail. No captures are distributed.

Compare the complete data delta, before and after program matches, raw SQLite and both release formats. Only the date changes in one organization rollup. Replacing the corrected row with its predecessor must restore the original bytes. For an exact reversal at this revision restore that one line from the base, retaining all unrelated history.

## Measured effect

The replay retained 599 other records, 41 independent capability holds, 14 site tag holds and 559 available capability records in both release formats. All 428 Ohio and 2,617 nationwide site–program matches were identical. The organization rollup retained 308 groups. Only the Berea operator's polyurethane observation date changed, from 2023-12-31 to 2026-12-12. Reversal reproduced the base bytes. The validation check is independent of the source reading.
