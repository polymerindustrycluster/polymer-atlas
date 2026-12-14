# PIC-18 web market values, third packet, 2026-12-14

Built by: Claude Sonnet 5.5 (Anthropic)

Claimed by atlas-1214-market13 on 2026-12-14 for ATLAS-33. First user: John at PIC. Check use by 2026-12-21.

## What changes

Twelve `markets_served` values on five Ohio organizations, each with one own-site scope evidence row (EVD-483484 to EVD-483493, EVD-483495 and EVD-483496; EVD-483494 is retired, see below), one archive link and one generated `stated` basis row. All five company market fields were blank, so the packet adds five company-level first values; three owners (Grafix, Poly Source, Winsell) also held no market on any site. The owner approved the set on 2026-12-14; this version drops one pair after review.

- Grafix (ORG-000358, tier B): aerospace_defense, automotive_aftermarket, dental, food_processing_foodservice, medical_healthcare_general, from the industrial applications page. Aerospace is named, defense is not; the page names automotive manufacturers and the aftermarket, and only the aftermarket tag is taken. One sentence ("Medical and Dental applications") backs both dental and the general healthcare tag; it names no device. Bakers, chocolatiers, cake decorators and caterers back the food tag. Its one site (SITE-000383) holds no market.
- JACO (ORG-000391, tier A): aerospace_defense, chemical_mining_metals_processing, water_wastewater, all from one FAQ answer ("chemical processing, aircraft and aerospace, plumbing, automotive, water treatment, and OEM manufacturers"). The tags are read no wider than the words: no defense, no mining or metals, no wastewater. Automotive is in the sentence and its site already holds automotive_unspecified; it is not added. The one site (SITE-000420) holds appliances, automotive_unspecified and electronics_electrical, so none of the three new tags repeats a site claim.
- Poly Source (ORG-000505, tier A): plastics_rubber_processors, from case study 1, where the customer is "a major film manufacturer" and the case ends "The customer was very impressed". The food processor in case 2 is a supplier on the page ("The supplier was impressed") and case 3 is a "client"; neither is added. Its site (SITE-000537) holds no market.
- Precision Foam (ORG-000515, tier B): construction_building_products, medical_healthcare_general. The quote is the whole cell under the table header "Industries Include:" (Packaging, OEM, Automotive Electronics, Furniture/Furnishings, Building/Construction/Architectural, Government and Military, Medical, Consumer). The next column, "Applications Include:", is a different cell and backs nothing. Of the cell's other entries only these two are taken: "Furniture/Furnishings" does not name office furniture, so furniture_office is not taken. The one site (SITE-000549) holds automotive_unspecified, which is not repeated. The archive link keeps the www host of the capture, as SCHEMA §4.22 holds.
- Winsell (ORG-001591, tier B): plastics_rubber_processors, from the homepage block "Our Customers Say...": a molder that processes Winsell granite resin and describes the molded parts. This is the thinnest pair. The quote does not name the speaker's trade; the block heading and the attribution line outside the quote do. A reviewer who wants the quote to name it should drop this one pair; nothing else depends on it. The attribution (a named person) is not recorded anywhere in the packet. The one site (SITE-001663) holds no market.

Grafix, Poly Source and Winsell are first coverage at every level: no organization field and no site holds a market. JACO and Precision Foam have site claims only, and none of the new tags repeats them. By the controller's build count, seven of the twelve values change the directory filter and five show on the company profile only.

The packet also removes two lines from `scripts/validate_debt_baseline.json`: ORG-000505 (tier A) and ORG-000515 (tier B) leave the V-65 list, because each new `supports_A` or `supports_B` evidence row ends its debt (SCHEMA §4.13). The validator shows no V-65 warning for either after the change and no other entry moves. The V-65 count of baselined rows falls from 1320 to 1318. No other script changes.

Each statement names a customer industry of the company. No claim covers a plant, a sale, a device or current activity. Tiers and every other value stay as they were.

## Retired: EVD-483494

The first commit (8bef6609) also carried ORG-000515 furniture_office as EVD-483494. Review found that "Furniture/Furnishings" does not establish furniture (office): "office" appears nowhere on the page, and the profile would have shown "furniture (office)". The pair is removed with its evidence row, proof, archive link and basis row. EVD-483494 is retired and never reused; the other twelve keep their numbers, so the ids are not contiguous. `build.py` refuses any `furniture_office` quote that lacks the word "office", including the pair in place of another tag, and `check.py` shows both the old pass and the new refusal. Precedent: `tasks/pic18-market-scale-1-2026-11-18/README.md` (line 87) and `tasks/pic18-market-scale-2-2026-11-18/README.md`. No label changes.

## Archive pages

All five pages rest on dated archives alone; there are no live receipts. Captures date from 2026-05-09 to 2026-11-21, inside two years of the read day. A capture shows the page on its capture date, not today. The five original bodies and their fresh receipts (retrieved 2026-12-14 UTC) are in a private store outside the repo; the repo carries only the pins.

## Readings

`READS.csv` holds two readings per pair, both VERIFIED on 2026-12-14. The controller thread supplied the OpenAI-family reading of each pair (signed `openai`; I did not run that reader). The builder, Claude Sonnet 5.5, read the same stored bodies independently, including the table cells, the case-study order and the testimonial block, and wrote the second reading. The binding proof cites the OpenAI reading, a different family from the builder's. These are readings, not PR approvals: Codex and Gemini review records at the PR head are separate and are not recorded here.

## Replay

`python3 -IB tasks/pic18-markets13-2026-12-14/check.py --binding-gate` fetches the five archived pages with the declared transport. In binding mode it runs `git commit-tree`, which writes one temporary, unreferenced Git object (no ref, file or data change). `--saved DIR` replays offline from exactly five pinned `ORG-NNNNNN-capture.bin/.json` receipt pairs: each receipt is pinned by its own sha256, observed on 2026-12-14 UTC, has no repeated key and no extra field, and no other file named `ORG-*` may sit in DIR. The quote must appear once, in body text outside headings, at its pinned offset. Scope controls read the page around the quote: the Precision Foam quote must equal the industries cell of its table, the Poly Source quote must sit in a case that names a customer and not a supplier, and the Winsell quote must sit under the customers' wording. The check also fails on wrong CSV headers, a blank or extra cell, citations that differ within an owner, swapped or missing sources, a repeated quote, an owner that already holds a market, a site market that differs from the plan, an unplanned changed path, a lost row or a basis that differs. It rebuilds from the pinned base only and writes nothing; `build.py` is a read-only library with no apply step. It uses no `assert` statement and proves that by parsing both files, so `python3 -O` runs the same tests. Only untracked `skills/` is ignored. The baseline file must equal the pinned base minus those two lines, byte for byte. The folder must hold exactly its ten files; any other file fails. It plants defects and requires each to fail for its own stated reason.

## Journal

Base `f42cb88ccf2956b90978df55ff65e925fde2dd63` (#680). Two commits: the first pass, then round 1 below. Pre-pass copies of the six files below were taken before the first data edit (the queue copy is the base file; the claim line was added first). The baseline file's digest after this packet is `a1edc0f1739adfb26b5545a27b4b2017297b77131b6c50742023ee614d231c6d`.

File digests before the pass:
- `data/organizations_OH.csv`: 596da39d12b907acd2febb7a565c7d1cb293802fa6e5bf56b6cdd65b3a996f81
- `data/evidence_organizations_OH.csv`: 5f2e5ecb5aab24237961d5ac4386fba5c45ff6a2f790ba6df8684cfb12c219ef
- `data/archive_links.csv`: 2e5d93eecf5cd21e50ec066db9ee8570f94730a587c50b9b7280c635220515de
- `data/value_basis.csv`: ee84c06a4af96705c824bd59148eecd6e70972511d96986137c8e8718960839d
- `scripts/validate_debt_baseline.json`: ecf5f6979bab516b52522fa47e51fb13bb98e3c50a1266572e48abc870366672
- `tasks/QUEUE.md`: 6851583e7953f8312155319f740d72461df898b2efe65c57e7d15b4075237258

Evidence ids start above the base maximum (EVD-483483) and above every id a task folder reserves. Local branch refs were searched for higher ids; branches not fetched here were not.

Limits: the pairs are what these five pages say about customer industries on their capture dates. They say nothing about plants, volumes, current activity or other industries on the same pages. A clean-checkout replay needs `--saved` with the private receipt files or the public fetch. The public fetch was not run by the builder (no network in this pass).

Review round 1 (one corrective commit on 8bef6609, after a Codex REFUTE on EVD-483494): removed the furniture_office pair from the inputs, data, basis, archive links, proof and census; retired EVD-483494; added the word rule and its plants; separated the printed counts (five blank company fields, three owners first at both levels); stated the temporary Git object; corrected the receipt comment (five receipts, not six). Pre-round copies of the packet files and the five data and queue files were taken first. Baseline lines, the other twelve claims and their evidence are unchanged.

Rollback: revert the commit, or restore the six files from their pre-pass copies (data/organizations_OH.csv, data/evidence_organizations_OH.csv, data/archive_links.csv, data/value_basis.csv, scripts/validate_debt_baseline.json with the ORG-000505 and ORG-000515 lines back in the V-65 list in their sorted places, tasks/QUEUE.md) and delete this folder; then rerun validation and the row-loss review. Later changes stay.
