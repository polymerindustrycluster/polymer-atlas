# Library directory size-band fill, 2026-12-06

Built by: Claude Sonnet 5.5 (Claude Code), thread thr_bcaebnibsk. Base `7b2267c28292ad0b580998f807b4e80c98743953` (origin/main after #609).

Owner rulings: 2026-12-04 "Allow a labelled fill now"; 2026-12-05 "PPP-style rule (Recommended)" (SCHEMA §1 R13 source 5, §4.13 library directory paragraph); 2026-12-06 14:33 "Spelling fix, then fill (Recommended)" (gate #609).

## Rule

SCHEMA §1 R13 source 5: a Data Axle location size range, read through public-library access, fills a **blank** `employee_band_site` and never overwrites. `build.py` builds candidates as the controller's dry run did (same matcher, no second one): each Ohio site whose band is blank at base is paired with a county-export row whose city and ZIP5 equal the site's and whose company name is a name the operator holds, or whose street equals the site's. The vendor range must lie inside one §4.4 band. Main's binding gate at the base then judges each candidate (judge, then `directory_result`, with every candidate among the evidence rows), and only PASS `directory_band_bound` is kept. Each kept pair is one `size_band` evidence row in §4.13's exact form (`notes` and `address_role` empty), the blank band filled, and a `BAND-SOURCE` site note naming the vendor and the read date. Nothing else from the exports enters the repo: no headcount, range, code, ranking, description or person's name.

## Applied (unit: Ohio site records whose `employee_band_site` was blank at base)

| Change | Applied |
|---|---:|
| `sites_OH.employee_band_site`, previously blank | 18 |
| `sites_OH.notes`, `BAND-SOURCE` note appended (same 18 rows) | 18 |
| `size_band` evidence rows in `evidence_sites_OH.csv`, `EVD-483370` to `EVD-483387` (17 supports_C, 1 supports_U) | 18 |
| organization, registry, derived (`tier1_qualifier`) or any other cell | 0 |

Bands: 1-9 on 3 sites, 10-49 on 7, 50-99 on 6, 100-249 on 2. Read dates: 9 rows 2026-12-04, 9 rows 2026-12-05. No verification tier changes. `tier1_qualifier` is derived from organization bands only; no organization band changes, and `scripts/derive_tier1.py` reports 0 organizations with qualifier drift on this tree.

**Owners moved** (unit: PIC-18 owners, organizations and ecosystem entities, of active tier A to C Ohio sites, 792 in all): size unknown **335 to 322**, 13 owners moved. 17 of the 18 filled sites are active tier A to C sites in PIC-18; the 18th is outside that frame.

Candidate funnel (unit: pairs of a blank-band Ohio site and an export row): 748 export rows read from 18 county exports; 70 pairs; 0 dropped for a blank or two-band range; gate verdicts 18 PASS, 12 UNINSPECTABLE `directory_claim_detail`, 12 HELD `directory_record_street_city_or_zip_unreadable`, 7 HELD `directory_quote_not_held_value`, 3 HELD `directory_locator_cited_for_another_record`, 2 HELD `designator_not_on_both_sides`, 10 FAIL `name_not_held`, 5 FAIL `street_differs`, 1 FAIL `parent_name_lead` (`counts.json`). No name, street or range of a candidate that did not PASS is written anywhere in the repo.

## Binding gate and checks

- `python3 scripts/check_evidence_binding.py --new-since origin/main`: 18 rows read, 18 PASS, 0 FAIL, 0 HELD.
- `python3 scripts/validate.py`: passes.
- `python3 -I -B tasks/band-fill-directory-2026-12-06/check.py` (named check; needs the private store, ATLAS_STORE): judges the commit (every file read with `git show`; the gate and `build.py` loaded from `git archive HEAD`; fails on a dirty or untracked tree, any git stderr, a mode other than 100644 or 100755). It requires: only the two data shards, `tasks/QUEUE.md` (appended to) and this folder change; each changed site row differs from base only in `employee_band_site` (blank to the band) and `notes` (base notes plus the note); each added evidence row is §4.13's one form; every cited store row is re-read (company name, street, city and ZIP5 equal the quote's; the size range lies inside exactly one §4.4 band, equal to the row's and the site's); the gate passes each row; both shards equal the base plus the plan `build.py` re-derives from the base and the store, byte for byte (so a PASS pair left out fails); `fills.csv`, `counts.json` and `CLAIMS_CHECKED.csv` (one `corrected` row per filled band, equal to the changed cells) match; `INPUTS.sha256` matches the 18 exports and each snapshot's `SHA256SUMS`. It prints counts and ids only. Result at this head: PASS; plan 18 rows, store rows re-read 18, gate PASS 18; counts.json and the plan agree (18 bands on 18 sites, owners moved 13).
- `python3 -I -B tasks/band-fill-directory-2026-12-06/plants.py`: each defect committed in a throwaway `git clone --no-hardlinks` of HEAD, the plant asserted to have changed the tree, and `check.py` required to exit 1 with the plant's own new FAIL line and no quoted value in its output. Defects: a band written on a site that held one; a wrong band (site and evidence row agreeing, so only the store replay catches it); a quote that differs from its store row; an extra field in the quote; an evidence row whose site does not change; a changed byte in another site row; a cited store row that is missing; a PASS pair left out; a changed cell missing from `CLAIMS_CHECKED.csv`; a data file's mode changed; an untracked file. Result: 12 of 12 caught (the 11 defects, plus HEAD without plants passing), run at commit 660f23ac; `check.py` and `build.py` are unchanged since.

## For the controller (surfaced, not acted on)

- **Owner band differs.** For 3 of the 18 filled sites the owner's `employee_band_ohio` already holds a different band: `SITE-000114` (ORG-000115, fill 100-249, owner 10-49), `SITE-001754` (ORG-001678, fill 10-49, owner 1-9) and `SITE-000400` (ORG-000375, fill 50-99, owner 1-9). SCHEMA §1 R13 source 5 never supersedes a filing or a PPP band; the PR applies the PASS pairs as briefed and holds none.
- **Stale docs.** SCHEMA §1 R13 source 5 and §4.13 say "no band has been filled", and `docs/ACQUISITION.md` has no row for this fill. A docs follow-up PR needs a dated owner-approved revision (AGENTS.md section 2 rule 9); this PR does not touch them.
- **Completeness.** `check.py` re-derives the plan from the base and the store, so a PASS pair left out is caught while the store and the gate at HEAD are the same as at build time. It cannot see a Data Axle row the store does not hold, files git ignores, or whether a vendor range describes the plant today.
- **Evidence ids.** Allocated above the tree-wide maximum at the base (`EVD-483369`); an open PR that allocated the same range would collide, and the check fails on a tree-wide repeat.

## Inputs

`INPUTS.sha256` lists the 18 county exports in the private store (`raw/data-axle/2026-12-04/` and `2026-12-05/`, 748 location records with primary NAICS 325 or 326 for the 18 PIC-18 counties). Raw exports stay in the store (AGENTS.md section 5); this folder holds ids, bands, locators and counts only.
