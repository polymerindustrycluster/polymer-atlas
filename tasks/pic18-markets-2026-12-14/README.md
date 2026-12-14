# PIC-18 web market values, 2026-12-14

Built by: Claude Sonnet 5.5 (Anthropic)

Claimed by atlas-1214-markets on 2026-12-14 for ATLAS-33. First user: John at PIC. Check use by 2026-12-21.

## What changes

Nine `markets_served` values on five organizations, each with one own-site scope evidence row, one archive link and one generated `stated` basis row:

- Nordson Corporation (ORG-000142, tier C): electronics_electrical, medical_healthcare_general. Archive only: the live page answered HTTP 403 on 2026-12-14.
- Boardman Molded Products (ORG-000250, tier B): electronics_electrical, agriculture, telecom_datacom.
- Zeiger Industries (ORG-000641, tier A): plastics_rubber_processors. The page names processors that use injection molding machines; the tag claims no more.
- Polystar Containment (ORG-000513, tier A): agriculture, construction_building_products. Adds to three held values.
- Seal Master (ORG-000177, tier A): food_processing_foodservice. Adds to nine held values.

Each statement names a customer industry of the company. No claim covers a plant, a sale or current activity. Tiers and every other value stay as they were. Astro (ORG-001781) and Paramont (ORG-001027) are held in `HELD.csv`, unchanged. Three of the five owners (Nordson, Boardman, Zeiger) had no market value before.

## Readings

`READS.csv` holds two readings per pair, both VERIFIED on 2026-12-14: Codex (OpenAI) read the page text independently; the builder read the same originals and signed its own decisions. The binding proof cites the OpenAI reading, a different family from the builder. Evidence IDs run EVD-483460 to EVD-483468 (EVD-483459 belongs to another pending batch).

## Replay

`python3 -I tasks/pic18-markets-2026-12-14/check.py --binding-gate` fetches the five pinned `id_` captures and the four live pages with the declared transport. `--saved DIR` replays offline from `ORG-NNNNNN-capture.bin/.json` and `-live.bin/.json` files. The check fails on missing or altered inputs, swapped sources, a repeated quote, a held value, a changed tree or basis. It uses no `assert`, so `python3 -O` runs the same tests.

Live pages change. The 2026-12-14 live text hash and quote offset are pinned in `CANDIDATES.csv` and enforced with `--saved`; a fresh run requires the quote to appear once. Polystar's live offset (1188) differs from its archive offset (1186). Boardman's live HTML bytes differ from the capture; the text is the same.

## Journal

Base `a76dc3ea7150948b942014495392bee0e3e1ed13`. Pre-edit file digests:
- `tasks/QUEUE.md`: 93b3172df77c0ba260a8ee3ebf21ee1c5ccdcc9b22c94e109be2a56314796e20
- `data/organizations_OH.csv`: 0a3b3d3f54959d4acb48ef98ba5d6d392f1d191e94644903bee04a1c981de013
- `data/evidence_organizations_OH.csv`: bb779d0124762a7c173e50070647acc49043599d87b69009854575c897e5439f
- `data/archive_links.csv`: 3d3b845b41a974558c5ad9ad29eeeeebb4d7f5d6d2142ec3dd42283569e82cf2
- `data/value_basis.csv`: 324a64dc8e9949e042f3dba85323cfb9427c6c2ccc89eb6b946f2a0fb221f44f
Rollback: revert the single commit; the base tree is the pre-edit state.
