# PIC-18 web market values, 2026-12-14

Built by: Claude Sonnet 5.5 (Anthropic)

Claimed by atlas-1214-markets on 2026-12-14 for ATLAS-33. First user: the PIC analyst. Check use by 2026-12-21.

## What changes

Fourteen `markets_served` values on seven organizations, each with one own-site scope evidence row, one archive link and one generated `stated` basis row (EVD-483460 to EVD-483473; EVD-483459 belongs to another pending batch).

First coverage, six values on three owners that held no market before: Nordson Corporation (ORG-000142, tier C: electronics_electrical, medical_healthcare_general), Boardman Molded Products (ORG-000250, tier B: electronics_electrical, agriculture, telecom_datacom), Zeiger Industries (ORG-000641, tier A: plastics_rubber_processors). The page names processors that use injection molding machines; the tag claims no more. These three should move the PIC-18 market-unknown count from 296 to 293.

Additions to held values, eight values on four owners, no change to the unknown count: Polystar Containment (ORG-000513: agriculture, construction_building_products), Seal Master (ORG-000177: food_processing_foodservice), Astro Manufacturing & Design (ORG-001781: cosmetics_personal_care, electronics_electrical, food_processing_foodservice), Paramont Machine Company (ORG-001027: chemical_mining_metals_processing, food_processing_foodservice).

Each statement names a customer industry of the company. No claim covers a plant, a sale or current activity. Tiers and every other value stay as they were. The packet holds nothing back inside its scope. The shortlist pairs outside the fourteen are not touched.

## Archive and live pages

- Nordson, two values: archive only. The 2026-12-07 capture is the proof; the live page answered HTTP 403 on 2026-12-14.
- The other six owners, twelve values: a pinned archive capture and a live replay. The quote appears once in each, and the live text hash and offset of the 2026-12-14 reading are pinned in `CANDIDATES.csv`.
- Polystar's live offset (1188) differs from its archive offset (1186). Boardman's live bytes differ from its capture; the text is the same.
- Astro's and Paramont's captures were made on 2026-12-14 with the owner's approval; the others are earlier captures. Astro's live bytes equal its capture. Paramont's live bytes differ; the text is the same.

## Readings

`READS.csv` holds two readings per pair, both VERIFIED on 2026-12-14: Codex (OpenAI) read the page text independently; the builder read the same stored originals and signed its own decisions. The binding proof cites the OpenAI reading, a different family from the builder. For Paramont the two quotes are full paragraphs, not headings. The chemical paragraph also names oil and gas; that value was already held and is not added.

## Replay

`python3 -I tasks/pic18-markets-2026-12-14/check.py --binding-gate` fetches the archived and live pages with the declared transport. `--saved DIR` replays offline from `ORG-NNNNNN-capture.bin/.json` and `-live.bin/.json` files. Both modes require the quote in the page body, outside headings, on the archive and on the live response, and the pinned live text hash and offset, so a changed live page fails the check and needs a new reading. The check also fails on missing or altered inputs, wrong CSV headers, citations that differ within an owner, swapped sources, a repeated quote, a held value, an unplanned changed path, a lost row or a basis that differs. Only untracked `skills/` is ignored. It uses no `assert`, so `python3 -O` runs the same tests. `--saved` also requires all 14 retrieval receipts (the Nordson live receipt too, with its exact URL and HTTP 403 error), each observed on 2026-12-14 UTC, under one pinned hash. It rebuilds from the pinned base only and writes nothing; `build.py` is a read-only library with no apply step. It rejects blank, missing and extra cells, readings without a pair and pairs without a reading, and requires that exactly Nordson is archive-only.

## Journal

Base `a76dc3ea7150948b942014495392bee0e3e1ed13`. Stage 1 added nine pairs on five owners (commit 4e5d2681); stage 2 adds the Astro and Paramont pairs and removes the temporary hold list.

File digests before stage 1 (base):
- `tasks/QUEUE.md`: 93b3172df77c0ba260a8ee3ebf21ee1c5ccdcc9b22c94e109be2a56314796e20
- `data/organizations_OH.csv`: 0a3b3d3f54959d4acb48ef98ba5d6d392f1d191e94644903bee04a1c981de013
- `data/evidence_organizations_OH.csv`: bb779d0124762a7c173e50070647acc49043599d87b69009854575c897e5439f
- `data/archive_links.csv`: 3d3b845b41a974558c5ad9ad29eeeeebb4d7f5d6d2142ec3dd42283569e82cf2
- `data/value_basis.csv`: 324a64dc8e9949e042f3dba85323cfb9427c6c2ccc89eb6b946f2a0fb221f44f
File digests before stage 2 (commit 4e5d2681):
- `tasks/QUEUE.md`: accb59eb795f3ef65c8f1d00444179e6d8db0104b92ea078f13fbd62925fb7f0
- `data/organizations_OH.csv`: 2e12e870dc55ba836ddb2ec50338ff3b843e7e0de5feda286a7e4809617d0d91
- `data/evidence_organizations_OH.csv`: 682b588c8131332eb0c427f9a0fb5c4a03148b6e0c09dc3c22c8a01ebe653937
- `data/archive_links.csv`: 944eaef2a95cb2ab141180951f694ffcbdace7ffdb55ae490fe4155f671bf0c2
- `data/value_basis.csv`: bdb23f200b02aa86a01e43c54456a80e0a20fe864f3f0d97ef51155632ed3efc

Rollback: Revert this PR on a new branch and rerun validation and the row-loss review. Keep later changes intact.
