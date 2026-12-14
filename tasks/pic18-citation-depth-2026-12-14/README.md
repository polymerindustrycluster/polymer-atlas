# PIC-18 company attributes from archive and live pages, 2026-12-14

Built by: Claude Sonnet 5.5 (Anthropic)

Claimed by atlas-1214-depth on 2026-12-14 for ATLAS-33. First user: John at PIC. Check use by 2026-12-21.

## What changes

17 values on 15 Ohio organizations, at company level: 8 `markets_served`, 8 `materials`, 1 `processes`. Each has one own-site scope evidence row (EVD-483497 to EVD-483514 except EVD-483499, which is dropped, see below), one archive link, and, for markets and the process, one generated `stated` basis row (9 rows; materials adds none, SCHEMA §4.24). The owner approved the 18-claim review set on 2026-12-14; review then dropped one pair. Eight of the 17 fill a company field that was blank (materials on six companies, the process on one, markets on one). The other nine add to values the company already holds. No site cell, tier, status, plant or grade changes.

| Company | Added |
|---|---|
| Baker Plastics (ORG-000240) | materials: acrylic_pmma |
| Chemsultants (ORG-000274) | materials: coatings, thermosets |
| Corrosion Resistant Technologies (ORG-000289) | materials: composites_frp, pvc |
| Duo-Corp (ORG-000312) | markets: agriculture |
| Parker Rust-Proof of Cleveland (ORG-002174) | materials: coatings |
| Profile Plastics (ORG-000525) | process: extrusion_profile |
| Spunfab (ORG-000586) | materials: thermoplastics |
| Stroup & Son (ORG-002014) | materials: pvc |
| Convertapax (ORG-000751) | markets: food_processing_foodservice |
| Dudick (ORG-001667) | markets: medical_healthcare_general |
| GBSA (ORG-000189) | markets: medical_healthcare_general |
| Jerico Plastic Industries (ORG-000909) | markets: appliances |
| MRP Solutions (ORG-000074) | markets: cosmetics_personal_care |
| Neff-Perkins (ORG-000458) | markets: automotive_unspecified |
| Swagelok (ORG-000156) | markets: energy_oil_gas |

## Scope of each claim

- Convertapax and GBSA: the quote is the body list directly under the "Industries Served" and "Industries we serve" headings; the check requires that heading text immediately before the list and that the list sits in body text, not in the heading. Convertapax's food tag rests on its explicit "Institutional Food Industry" item, which the check requires in the quote; GBSA's Medical item gives the medical tag. No food-grade or device claim.
- Corrosion Resistant Technologies: the page offers "PVC/FRP" as one combined term; both tags come from it. It says the company supplies tanks and equipment; it claims no manufacturing and no grade.
- Jerico: Appliances is the last item of the quoted applications-and-markets list; nothing else on the list is taken.
- Duo-Corp: the agricultural market is named for its utility sliders only.
- Swagelok: the sentence is the "About Swagelok" company description on a news page; it describes the company, not a plant or a site.
- Profile Plastics: the opening sentence names extruded products with simple and complex profiles.
- Baker, Chemsultants, Parker, Spunfab, Stroup: each tag is the material the page's own sentence names. Chemsultants' coatings and thermosets are development services (and thermoset adhesives); Parker applies coatings and does not claim to formulate them; Stroup offers PVC belts and does not claim to make PVC. Stroup's "rubber" is not taken.
- MRP: the page names personal care; the vocabulary tag pairs it with cosmetics, and the page makes no cosmetics claim.
- Thinnest pairs, which a reviewer may drop one by one without touching the rest: Stroup (an offered material), Chemsultants coatings (development, not production) and Parker coatings (applicator).

A quote shows what the page says on its capture date. It says nothing about plants, volumes, current activity or other pages.

## Dropped: EVD-483499 (GBSA, food_processing_foodservice)

The first commit also carried GBSA ORG-000189 food_processing_foodservice as EVD-483499, from the list item "Food & Beverage" under "Industries we serve". Review found that "Food & Beverage" alone does not tell food processing or foodservice from food packaging (SCHEMA §3.3 and §4.4; `tasks/markets-certs-tier1-round7-2026-11-06/holds.csv` lines 102 and 104 withdrew the same words for two other companies), and the profile would have shown "food processing & foodservice". The pair is removed with its evidence row, proof, archive link and basis row. EVD-483499 is retired and never reused; every other id and proof is unchanged, so the ids skip it. No replacement tag is added. What would settle it: an explicit narrower statement on a GBSA page, such as food processing or foodservice customers named in body text. GBSA keeps its medical market. `build.py` now requires one of "food processing", "food service", "foodservice" or "institutional food" in a quote for this tag, and `check.py` shows the old rule passing the GBSA pair and the new rule refusing it.

## V-65

ORG-000240 (Baker, tier A) was in the V-65 baseline; its new supports_A evidence ends the debt. Before the line was removed, `scripts/validate.py` reported "1 baselined rows now pass — remove ... ORG-000240", and after removal it reports none. V-65 baselined rows fall from 1318 to 1317. The drop of EVD-483499 does not affect it (Baker's evidence is unrelated). No other script changes.

## Archive and live pages

Each of 16 pages has a pinned Wayback `id_` capture (dated 2025-10-09 to 2026-11-24, inside two years of the read day) and a live copy read on 2026-12-14 UTC. For all 16 the extracted body text of the live page equals the capture's, so each quote sits once at the same offset in both. The binding gate runs on the public archive bytes. Receipts for both copies (32 files) are pinned by sha256 in `build.py` and stored privately; the repo carries only the pins.

## Readings

`READS.csv` holds two readings per pair, both VERIFIED on 2026-12-14. The controller thread supplied the OpenAI-family reading of all 18 proposed claims (17 kept; signed `openai`; I did not run that reader). I read the same saved pages and wrote the second reading, and I assessed each claim before keeping it. The binding proof cites the OpenAI reading, a different family from mine. These are readings, not PR approvals; Codex and Gemini reviews at the PR head are recorded separately.

## Replay

`python3 -IB tasks/pic18-citation-depth-2026-12-14/check.py --saved DIR --binding-gate` replays offline from the 32 pinned receipts; with no `--saved` it fetches the 16 archived pages and the 16 live pages with the declared transport. The quote must appear once, in body text outside headings, at its pinned offset in the archive and in the live page; the live extracted-text hash is pinned. With a fresh fetch the live page's raw bytes may differ from the saved copy; only its extracted text and the quote are held to the pins (the saved copy is held to exact bytes). Live cues read the live offset, not the archive offset. The hold scan reads every `*HELD*`, `*HOLD(S)*`, `*REMOVALS*`, `*NEGATIVES*` and `*WITHDRAW*` CSV in `tasks/` at the base, including `holds.csv` and `HOLDS.csv`, for a line naming the owner and the value. Limit: that scan is literal. A hold that names the owner and field but not the value (for example "markets_served ... STILL_UNCERTAIN") is not read by it; `build.py` lists such lines and stops unless each is acknowledged. The one acknowledged case is Duo-Corp ORG-000312 `markets_served` in `tasks/pic18-markets-3-2026-11-16/holds.csv` and `tasks/pic18-markets-certs-2026-11-16/holds.csv` (line 148): its settling fact is an exact-entity own-product narrative naming a market, and the Duo-Corp quote (utility sliders for the agricultural market) is that narrative; the check requires its cue. No literal hold conflicts with any of the 17 pairs. Further tests: every value needs one of its scope words in the quote, so a tag cannot be swapped in; per-claim cues (above) read the text around the quote; no value may already sit on the company or on any of its sites; the check fails on missing, swapped, reformatted or altered receipts, a wrong date or URL, a blank or extra cell, a repeated or orphan reading, an unplanned changed path, a lost row, or a basis that differs. It writes nothing; `build.py` has no apply step. It contains no `assert` statement, proven by parsing both files, so `python3 -O` runs the same tests. In binding mode `git commit-tree` writes one temporary, unreferenced Git object (no ref, file or data change). Only untracked `skills/` is ignored. The folder must hold exactly its ten files. The check plants defects and requires each to fail for its own reason.

## Journal

Base `cfb8de66ac4c56e5191ae4e13bb27bfbbba43fe4` (#681). Two commits: the first pass (8ab31be9), then the review round above, which dropped EVD-483499 and added the holds and live-offset fixes before any evidence was changed. The original pre-pass copies serve both. Pre-pass copies of the six files below were taken before the first data edit (the queue copy is the base file). Evidence ids start above the base maximum (EVD-483496) and above every reserved id; EVD-483494 stays retired. Files before the pass:
- `data/organizations_OH.csv`: 4f4c4e151bd5092a2aff33b2cc5f9a94d75c01696a6024d612d71328c5115d51
- `data/evidence_organizations_OH.csv`: 231c7f8c804f4c611780eaba1a8342265f319e6c916adca1d273d38a179dd8d6
- `data/archive_links.csv`: de65ce5339f76de830a6a2293846594e1cef95d848c23ad2410642e2c1b972c6
- `data/value_basis.csv`: eb55b8b8056ca7f008eb87cf3f176d4a3a863f6c8e0e11a9a193c9d98d65242a
- `scripts/validate_debt_baseline.json`: a1edc0f1739adfb26b5545a27b4b2017297b77131b6c50742023ee614d231c6d
- `tasks/QUEUE.md`: cf771696a322a9183c8b54850ee7caec764a8a9b6fd532b36c8615fcd96a9a04

The baseline file's digest after this packet is `79bb6525c357cf4213d720ce496d9c36caef21af72649df4fe54f761b74c87b1`.

Limits: the public fresh replay was not run by the builder (no network in this pass); a clean-checkout replay needs `--saved` with the private receipts or the public fetch.

Rollback: revert the commit, or restore the six files from their pre-pass copies (put the ORG-000240 line back in the V-65 list in its sorted place), delete this folder, then rerun validation and the row-loss review. Later changes stay.
