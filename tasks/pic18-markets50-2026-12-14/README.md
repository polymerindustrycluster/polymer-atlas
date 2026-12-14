# PIC-18 web market values, second packet, 2026-12-14

Built by: Claude Sonnet 5.5 (Anthropic)

Claimed by atlas-1214-market50 on 2026-12-14 for ATLAS-33. First user: John at PIC. Check use by 2026-12-21.

## What changes

Ten `markets_served` values on five Ohio organizations, each with one own-site scope evidence row (EVD-483474 to EVD-483483), one archive link and one generated `stated` basis row. All five held no market before, at the company or on any site, so the packet adds five first-coverage owners and moves the PIC-18 market-unknown count (owners of active A-C sites) from 293 to 288.

- HKB Enterprises (ORG-000037, tier A): electronics_electrical, medical_healthcare_general, chemical_mining_metals_processing, aerospace_defense. One sentence lists "electronics, medical, steel, rubber, power generation, banking and security, military, and machinery". Steel supports the metals-processing half of its tag and military the defense half of aerospace_defense; neither tag is read wider. Rubber, power generation, banking and security, and machinery are in the sentence but outside this packet's ten pairs and are not added.
- Polycase (ORG-000322, tier A): electronics_electrical, from "over 65 years of continuous service to the electronics and electrical industries".
- SurgTech (ORG-001563, tier B): medical_healthcare_general. The thinnest pair: the sentence says the company works with distributors, doctors and healthcare professionals to provide the industry with products, and does not say "customers". The quote keeps the page's typo ("he industry"). A reviewer who reads it as not naming customers should drop this one pair; nothing else depends on it.
- M-Line (ORG-001640, tier A): aerospace_defense (aerospace named; defense is not), automotive_unspecified (no OEM or aftermarket split), medical_healthcare_general (no device claim), from "Our Industries include aerospace, medical, automotive, instrumentation and more." Instrumentation is not added.
- US Molding Machinery (ORG-002131, tier B): tire_rubber_goods, from "our customers in the rubber products industry". The page names no tire customers; the tag is read as rubber goods.

The packet also removes one line from `scripts/validate_debt_baseline.json`: ORG-001640 leaves the V-65 list, because M-Line's new `supports_A` evidence ends its debt (SCHEMA §4.13). The V-65 count of baselined rows falls from 1321 to 1320. No other script changes.

Each statement names a customer industry of the company. No claim covers a plant, a sale or current activity. Tiers and every other value stay as they were. The #679 packet and its journal are not touched.

## Archive and live pages

- Four owners (HKB, SurgTech, M-Line, US Molding), nine values: archive only. The packet relies on dated archives alone for these four. It includes no live receipts for them.
- Polycase, one value: a pinned archive capture and a live replay. The quote appears once in each at offset 386, and the live text hash is pinned in `CANDIDATES.csv`. The live bytes differ from the capture; the extracted text is the same.
- Captures date from 2026-03-04 to 2026-11-17, all inside two years of the read day. A capture shows the page on its capture date, not today.

## Readings

`READS.csv` holds two readings per pair, both VERIFIED on 2026-12-14. The controller thread supplied the OpenAI-family reading of each pair (signed `openai`; I did not run or check that reader). The builder, Claude Sonnet 5.5, read the same stored originals and wrote its own reading and the scope notes above. The binding proof cites the OpenAI reading, a different family from the builder's. These are readings, not PR approvals: Codex and Gemini review records at the PR head are separate and are not recorded here.

## Replay

`python3 -I tasks/pic18-markets50-2026-12-14/check.py --binding-gate` fetches the five archived pages and the Polycase live page with the declared transport. `--saved DIR` replays offline from the six pinned receipt pairs (`ORG-NNNNNN-capture|live.bin/.json`). The quote must appear once, in the page body outside headings, in each archive and in the Polycase live page, with the pinned live text hash and offset. The check also fails on missing, altered or reformatted inputs, wrong CSV headers, a blank or extra cell, citations that differ within an owner, swapped sources, a repeated quote, an owner that already holds a market, an unplanned changed path, a lost row or a basis that differs. `--saved` requires exactly six receipts, each pinned by its own sha256 and observed on 2026-12-14 UTC, no repeated JSON key, no extra field, and no other file named `ORG-*` in the directory; a live receipt for any owner but Polycase counts as unexpected. It rebuilds from the pinned base only and writes nothing; `build.py` is a read-only library with no apply step. It uses no `assert`, so `python3 -O` runs the same tests. Only untracked `skills/` is ignored. The heading test reads `role` as a case-blind token list, so `role="heading "`, a tab, capitals or a second token still count as a heading; the check proves each variant passed the first commit's test and fails now. The baseline file must equal the pinned base minus that one line, byte for byte. The packet folder must hold exactly its ten files, tracked or not ignored; any other file fails. It plants 49 defects and requires each to fail for its own stated reason.

## Journal

Base `5489f1831041f80e779328c322abeddd095c0156` (#679). One pass, one commit. Pre-pass copies of the five files below were taken before the first edit. The baseline file's digest before this packet was `e93cd50531b09f14370f0f7aa119591f1628768b687a2dd222ec4c8e9f2604b5` (unchanged from the base).

File digests before the pass:
- `tasks/QUEUE.md`: 259d48feb35a41822285ba19facde255431e36d4f86576e05b94b367bb3a7727
- `data/organizations_OH.csv`: e34897b380e65ec30c2f2989fc7d98f9ebc6b1e5727e51b9cc435d0ec4e7c8fa
- `data/evidence_organizations_OH.csv`: 4e01f48e373487bba66fc65049925ba2e467bb99cb3e42d516f12efad39fc5e9
- `data/archive_links.csv`: d26bdf085082ac1a5bf01c4c26c73677aed61f0955b016c4d4891608c4c3b827
- `data/value_basis.csv`: 69c5336dee185a9ec5e7e29e9c5a77b4b6e433a9d0df7758c3a1a32dc527f307

Evidence ids start above the base maximum (EVD-483473) and above every id a `REMOVALS.csv` retires. A search of local branch refs for ids above that maximum found none; branches not fetched here were not searched.

Limits: the pairs are what these five pages say about customer industries on their capture dates. They say nothing about plants, volumes, current activity or other industries on the same pages. The quote files and receipts live in a private store outside the repo, so a clean-checkout replay needs `--saved` with those files or the public fetch.

Review round 1 (one commit on 498f8ac2): removed the ORG-001640 line from the V-65 baseline (digest before `e93cd50531b09f14370f0f7aa119591f1628768b687a2dd222ec4c8e9f2604b5`, after `ecf5f6979bab516b52522fa47e51fb13bb98e3c50a1266572e48abc870366672`); made the task heading test role-token aware; restricted the folder to ten files; extended the checker and its plants. Data, inputs and shared scripts are otherwise unchanged. A pre-round copy of the baseline and of this folder's README, build.py and check.py was taken first.

Rollback: revert the commits, or restore the five data and queue files from their pre-pass copies, restore `scripts/validate_debt_baseline.json` (put the ORG-001640 line back in the V-65 list, after `ORG-001632`), and delete this folder; then rerun validation and the row-loss review. Later changes stay.
