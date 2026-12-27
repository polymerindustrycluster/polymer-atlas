# Ohio Medical Polymer & Device openFDA `FDA_FEI` Crosswalk (2026-12-26)

Review-only registry-expansion packet covering `IDEAS_AND_RESOURCES.md` **B-12** (`FDA_FEI` registry crosswalk) and **E-05** (medical polymer supplier discovery). Zero canonical files under `data/` are edited by this PR.

## Why This Matters
`data/registry_links.csv` holds **2 `FDA_FEI` rows** at the PR snapshot revision, despite Ohio hosting medical polymer molding, foam, elastomer, nitrile glove, tubing, and surgical-device manufacturing.

## Source & Strict Binding
- **Source:** Official, public, zero-auth openFDA Medical Device Registration & Listing API (`https://api.fda.gov/device/registrationlisting.json?search=registration.state_code:OH+AND+registration.status_code:1`), originally queried on `2026-12-26`.
- **Offline packet scope:** The original packet capture (`d5988c7403b42de6ef2ea4a89c5ac5df5b19ec15`) held **`87`** unique FEIs across `48` proposed and `45` lead rows (`93` bindings). After strict legal-name matching, this revised packet retains **`86`** unique FEIs across **`38`** proposed and **`54`** lead rows (`92` bindings; `48` unique lead FEIs). The single dropped binding is `ORG-000869` / `SITE-000937` / FEI `3016261131` (`Guardian Medical` vs `GUARDIAN MEDICAL USA, INC`) because `usa` is now preserved. **No raw openFDA API response JSON is retained in this repo.** Offline checks verify packet consistency against the frozen manifest only; they cannot prove live statewide coverage, independently re-verify any registration, or confer registry approval.
- **Strict binding rule (`scripts/scout_openfda_fei.py`):** Matches require BOTH exact normalized street + city (non-PO-box civic key, no conflicting suite/building designators; `PRKWY` normalized to `pkwy`) AND an exact legal-name or `dba`-segment match (stripping only legal entity suffixes and `the`, preserving words such as `usa`, `medical`, `bioscience`, `plastics`, `foam`, and `manufacturing`). `name_overlap` uses max Jaccard similarity across individual operator name forms. Street-number fallbacks, ambiguous multi-site/multi-owner FEIs, and FEIs already linked to another organization are diverted to `review_leads.csv`. HTTP errors, truncation, or skip caps fail closed in `fetch_state_fda_feis`.

## Files
- `proposed_fda_feis.csv` — **`38`** proposed new Ohio `FDA_FEI` establishment links (10 previously proposed rows moved to `review_leads.csv` under the stricter matcher):
  - **PIC-18 examples** (per `AGENTS.md §8` and `scripts/regions.py`): **Merryweather Foam (`SITE-000082`, Summit, 1 FEI; `3033332675` held as review lead)**, **Kent Elastomer Products (`SITE-000183`, Portage; `SITE-001396`, Summit)**, **STERIS Endoscopy (`SITE-001616`, Lake)**, **Applied Medical Technology (`SITE-000246`, Cuyahoga)**, **Zimmer Surgical (`SITE-001599`, Tuscarawas)**, **Coltene/Whaledent (`SITE-001577`, Summit)**, **Julius Zorn (`SITE-001578`, Summit)**, and **SPR Therapeutics (`SITE-001590`, Cuyahoga; FDA owner-operator field shows `Medtronic, Inc.`)**.
  - **Statewide Ohio examples (outside PIC-18):** **American Nitrile Operations (`SITE-001602`, Franklin)**, **DimcoGray (`SITE-000858`, Montgomery)**, and **ProAmpac (`SITE-000722`, Hamilton)**.
- `review_leads.csv` — **`54`** held lead rows (`48` unique FEIs), including missing-street sites, same-street multi-tenant collisions, street-spelling/alternate-address conflicts (`Health-Mor` `1 American Road` vs `1 American Way`, `FARETEC`, `Thermo Fisher`, `Bionix`), and unresolved operator variants (`Tosoh USA` vs `Tosoh Bioscience`, `So-Low`, `Dott Products`, `ValenSil`, `DEM Manufacturing`, `Merryweather Medical`). Note: `ORG-000869` / `SITE-000937` (`3016261131`, `Guardian Medical` vs `GUARDIAN MEDICAL USA, INC`) drops out of exact-name lead lookup once `usa` is preserved.
- `expected_packet_manifest.json` — frozen manifest derived from the original 87-FEI packet CSVs at `d5988c7403b42de6ef2ea4a89c5ac5df5b19ec15` (not a raw API response). Records all 87 original FEI records, all 93 original bindings, the 1 dropped binding (`3016261131`), and the expected `38` proposed / `54` lead key sets.
- `check.py` — offline verifier checking CSV headers/row integrity, reconciling exact counts (`87 - 1 = 86`), comparing every stable identity/street/FEI/registration/URL field against `expected_packet_manifest.json`, rejecting duplicate FEIs and collisions with `data/registry_links.csv`, recomputing match eligibility from the independent frozen 87-FEI manifest and canonical Atlas tables (`--self-test` verifies 15 planted defects). Packet controls only; no registry approvals.

## Verification
```bash
python3 scripts/test_scout_openfda_fei.py
python3 tasks/ohio-fda-fei-crosswalk-2026-12-26/check.py --self-test
```
