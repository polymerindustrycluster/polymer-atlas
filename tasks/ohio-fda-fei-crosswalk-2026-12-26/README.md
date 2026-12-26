# Ohio Medical Polymer & Device openFDA `FDA_FEI` Crosswalk (2026-12-26)

Review-only registry-expansion packet covering `IDEAS_AND_RESOURCES.md` **B-12** (`FDA_FEI` registry crosswalk) and **E-05** (medical polymer supplier discovery). Zero canonical files under `data/` are edited by this PR.

## Why This Matters
`data/registry_links.csv` currently holds only **2 `FDA_FEI` rows** across the entire 5,026-organization Atlas, despite Ohio hosting dense medical polymer molding, foam, elastomer, nitrile glove, tubing, and surgical-device manufacturing.

## Live Source & Strict Binding
- **Source:** Official, public, zero-auth openFDA Medical Device Registration & Listing API (`https://api.fda.gov/device/registrationlisting.json?search=registration.state_code:OH+AND+registration.status_code:1`), fetched on `2026-12-26`: **`5,126 / 5,126`** active Ohio records (`368` unique active Ohio FEIs).
- **Strict binding rule (`scripts/scout_openfda_fei.py`):** Matches require BOTH exact normalized street + city (or exact normalized operator name + city + street number) AND operator/owner name overlap `>= 0.50` to prevent industrial-park multi-tenant collisions.

## Files
- `proposed_fda_feis.csv` — **`48`** hand-verified new Ohio `FDA_FEI` establishment links (expanding `FDA_FEI` coverage **25×** from `2 → 50`), including PIC-18 polymer/medical sites such as **Merryweather Foam (`SITE-000082`, 2 FEIs)**, **Kent Elastomer Products (`SITE-000183` & `SITE-001396`)**, **Dott Products (`SITE-000327`)**, **DEM Manufacturing (`SITE-000320`)**, **STERIS Endoscopy (`SITE-001616`)**, **Applied Medical Technology (`SITE-000246`)**, **Zimmer Surgical (`SITE-001599`)**, **Coltene/Whaledent (`SITE-001577`)**, **Julius Zorn (`SITE-001578`)**, **ValenSil (`SITE-001570`)**, **American Nitrile Operations (`SITE-001602`)**, **DimcoGray (`SITE-000858`)**, **ProAmpac (`SITE-000722`)**, and **SPR Therapeutics (`SITE-001590`, also surfacing an FDA owner-operator M&A lead: `Medtronic, Inc.`)**.
- `review_leads.csv` — **`45`** held leads where Atlas sites lack a street address or where a same-street multi-tenant / parent-name check is required before binding.
- `check.py` — offline verifier confirming every `site_id` belongs to its `org_id` in `data/sites_OH.csv`, digits-only FEIs, zero collisions with `data/registry_links.csv`, `name_overlap >= 0.50`, and valid openFDA query URLs (`--self-test` verifies 2 planted defects).

## Verification
```bash
python3 scripts/test_scout_openfda_fei.py
python3 tasks/ohio-fda-fei-crosswalk-2026-12-26/check.py --self-test
```
