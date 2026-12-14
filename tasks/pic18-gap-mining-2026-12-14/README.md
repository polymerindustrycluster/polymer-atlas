# PIC-18 company attributes, gap mining, 2026-12-14

Built by: Claude Sonnet 5.5 (Anthropic)

Claimed by atlas-1214-gap on 2026-12-14 for ATLAS-33. First user: John at PIC. Check use by 2026-12-21.

## What changes

21 values on 11 organizations, at company level: 17 `materials`, 1 `processes`, 3 `markets_served`. Each has one own-site scope evidence row (EVD-483516 to EVD-483536, in key order; EVD-483515 is retired), one archive link and, for processes and markets, one generated `stated` basis row (4; materials adds none, SCHEMA §4.24). The owner authorized a 23-term set on 2026-12-14. I read each term on the saved pages and held one back (below); review round 1 then dropped a second (ARDL calendering, below). Seven company material cells and one process cell were blank at both company and site level (WV is the partial case: its materials cell is new while its processes are held). No site cell, tier, status, plant, grade or certification changes. Ohio owners write to the Ohio shards; ORG-000030 (Piedmont, NC) and ORG-000059 (Laird, TX) write to the NC and TX organization and evidence shards, where their records sit.

| Company | Added |
|---|---|
| WV International (ORG-000148) | materials: polycarbonate_pc, nylon_pa, abs, acetal_pom, thermoplastic_elastomers_tpe_tpu |
| Palmer Holland (ORG-000480) | materials: coatings |
| North American Seal & Supply (ORG-000468) | materials: elastomers_rubber |
| Delco (ORG-001383) | processes: mold_tool_making |
| Laird Plastics (ORG-000059, TX) | materials: polyethylene_pe, pvc, abs, peek_high_performance, fluoropolymers |
| Akron Belting & Supply (ORG-001630) | materials: pvc, polyurethane_pu, elastomers_rubber |
| Piedmont Plastics (ORG-000030, NC) | materials: polypropylene_pp |
| G2 Materials (ORG-001817) | materials: adhesives_sealants |
| Next Generation Plastics (ORG-000041) | markets: plastics_rubber_processors |
| GBSA (ORG-000189) | markets: rv_powersports_trailers |
| Technoform (ORG-000600) | markets: aerospace_defense |

## Held back

ARDL calendering (ORG-000029), dropped after review round 1. The page says "laboratory scale" mixing with calendering capabilities and does not say which material is calendered; SCHEMA §3.1 separates plastics `calendering` from `rubber_calendering`, so the page does not show plastics calendering. EVD-483515 is retired and never reused; the other ids keep their numbers and ORG-000029 is untouched.

Akron Belting nylon_pa (ORG-001630). The list item is "Nylon Core Belting": nylon names the core of a belt, not a belt material the company stocks as nylon, and its three sibling items (PVC, polyurethane, rubber belting) name the belt material. Held as doubtful. A page that offers nylon belting or nylon as a material would settle it.

## Scope of each claim

- WV: the five resins are the list directly under the "Products" heading ("Nylon, polycarbonate, PC/ABS, acetal, ABS, PBT, PC/PBT and TPE"). Supplied resins; no grade and no process claim. TPE maps to the tag that also covers TPU; the page names TPE only.
- Palmer Holland: its own statement that it delivers specialty polymers, coatings, additives and functional materials, on its food-and-nutrition page. No producer or line named.
- North American Seal: its home-page sentence calls it a distributor/fabricator of rubber products.
- Delco: it builds and repairs molds with its own toolmakers; a company capability, no plant named.
- Laird: the stocked-materials sentence names HDPE and LDPE (polyethylene), PVC, ABS, PEEK and PTFE (fluoropolymers); inventory, not manufacture.
- Akron Belting: the list that follows "In-stock belting types include:" names PVC, polyurethane and rubber belting; stocked belts, not material manufacture.
- Piedmont: a product card "Piedmont Plastics supplies durable fluted polypropylene sheets"; supplied, not made.
- G2: "All cuts ... can be offered with or without adhesive", in its Die Cutting paragraph; adhesive is optional on die-cut parts. No adhesive manufacture. This is the thinnest pair and may be dropped alone.
- Next Generation: its /our-story/ page says it serves buyers and sellers of plastic scrap and excess inventory, including plastics molders. No named customer.
- GBSA: the body list directly under "Industries we serve" names RV. Only RV is taken; the list's food item was dropped earlier (#682).
- Technoform: names the aircraft manufacturing industry among sectors it supplies; defense is not named.

A quote shows what a page says on its capture date. It says nothing about plants, supply lines, grades or certifications.

## Holds checked

The literal scan of every hold, held, removals, negatives and withdraw CSV in `tasks/` finds two matches, both unrelated line cards in `tasks/pic18-linecards-2026-12-01/HELD.csv`: line 36 (ORG-000480 Clariant, a principal URL that contains the word "coatings") and line 37 (ORG-000148 Hoffman, where "abs" sits inside "page-absent"). `build.py` excepts those two exact lines and nothing else; an edit of either line, or any other line, stops the build, and `check.py` plants both. The field-only scan (cells equal to the owner and the field) finds one hold that applies: Next Generation ORG-000041 `markets_served` in `tasks/pic18-markets-certs-2026-11-16/holds.csv` line 23. Its settling fact is an exact-entity own narrative naming a market; the /our-story/ sentence is that narrative, so no conflict. G2's `markets_served` hold (`tasks/pic18-markets-certs-2-2026-11-16/holds.csv` line 293) is on another field, and the word "materials" in its URL ("g2materials") is not a materials cell; a plant shows that line does not hold materials. The scan is literal and a hold that names neither the value nor the field is not read; the earlier limit in #682 stands.

## V-65

ORG-000468 (North American Seal, tier A) was in the V-65 baseline; its new supports_A evidence ends the debt. Before the line was removed `scripts/validate.py` reported it as now passing, and after removal it reports none. V-65 baselined rows fall from 1317 to 1316. No other script changes.

## Archive and live pages

Each of 11 pages has a pinned Wayback `id_` capture (dated 2025-01-27 to 2026-12-01, inside two years of the read day) and a live copy read on 2026-12-14 UTC. The quote sits once in each, in body text outside headings; the live extracted-text hash and live offset are pinned (the live offset differs from the archive offset on Laird). Receipts for both copies (22 files) are pinned by sha256 in `build.py` and stored privately; the repo carries only the pins. The binding gate runs on the public archive bytes.

## Readings

`READS.csv` holds two readings per pair, both VERIFIED on 2026-12-14. The controller thread supplied the OpenAI-family reading of all 23 proposed terms (signed `openai`; I did not run that reader). I read the saved pages and wrote the second reading for the 21 kept. The binding proof cites the OpenAI reading, a different family from mine. These are readings, not PR approvals; Codex and Gemini reviews at the PR head are recorded separately.

## Replay

`python3 -IB tasks/pic18-gap-mining-2026-12-14/check.py --saved DIR --binding-gate` replays offline from the 22 pinned receipts; with no `--saved` it fetches the 11 archived and 11 live pages with the declared transport. The archive bytes are held to their pinned sha256; the live page must be byte for byte one of the complete raw responses collected for its URL on 2026-12-14 (11 first responses and 8 second ones, pinned by sha256 in `LIVE_RAW`), and its extracted text, hash, offset and quote are held to the pins too (the saved copy is the first response). Any other live bytes fail closed, even a legitimate markup change; such a change needs a new dated, reviewed response set. Each page is also read a second time with deleted or struck text (`del`, `s`, `strike`) dropped and aria-hidden text kept: the quote must still sit once, with the same eight words on each side, in the archive and the live copy, so a negation hidden from the first reading or a struck-out term cannot pass. Every value needs a pattern from its own list in the quote, so a tag cannot be swapped in, and each claim has cues that read the page around the quote (list headings, lab scale, the Die Cutting paragraph, leading company sentences). No value may already sit on the company or on any of its sites. The check fails on missing, swapped, reformatted or altered receipts, a wrong date or URL, a blank or extra cell, a repeated or orphan reading, an unplanned changed path, a lost row, a reused retired id (EVD-483494, EVD-483499, EVD-483515) or a basis that differs. It writes nothing; `build.py` has no apply step. It contains no `assert` statement, proven by parsing both files, so `python3 -O` runs the same tests. In binding mode `git commit-tree` writes one temporary, unreferenced Git object (no ref, file or data change). Only untracked `skills/` is ignored. The folder must hold exactly its ten files. Planted defects are listed in `check.py`.

## Journal

Base `2618bfdf155ada2cf43e5ea3bc7d3d93e8f4e178` (#682). One pass; later commits on the same branch are review corrections. Pre-pass copies of the files below were taken before the first data edit. Evidence ids start above the base maximum (EVD-483514) and every reserved id; EVD-483494, EVD-483499 and EVD-483515 stay retired. Files before the pass:
- `data/organizations_OH.csv`: 1bab8a90f5ad979f92aa04c3edcb864aaf9520a7583e545f4f6512174d471c6f
- `data/organizations_NC.csv`: 56c45f1b58bc2e9bccb8e8bc1a3a879f2abf855c74a606bf2d8ffb78e6361fc3
- `data/organizations_TX.csv`: 18bf1276a650b70bffc4b4ee6a5daacfb28d34be2524c30545ddceb774709a4a
- `data/evidence_organizations_NC.csv`: 6886849a8620e490fcbf1a72a589f273beea9a23e911af86fdbbc9dee2e2911c
- `data/evidence_organizations_OH.csv`: 1d73e2f7dc271a8801e3c32b75c1b462b677157a7de2a2625401eac60a5761b3
- `data/evidence_organizations_TX.csv`: c89ab5a3435910788aad4c497a028f57fedc0774fbf2a21600ab159013fcc622
- `data/archive_links.csv`: 79cc803c957aa4e5113e1866f814b0639bb4e7c96b5626d0715953def270626a
- `data/value_basis.csv`: ce09262f518c734b010123d68746512b0f8470f24cd65b999c2aafc80d52cba9
- `scripts/validate_debt_baseline.json`: 79bb6525c357cf4213d720ce496d9c36caef21af72649df4fe54f761b74c87b1
- `tasks/QUEUE.md`: 3d565c96e4c8d473ae02f4138c3976076e898c3330762e96a359660c51a18130

The baseline file's digest after this packet is `3de3fcb7efd3056ae681c371aa438b88f697d02faca82b9cd5c2aa4328f744db`.

Limits: the public fresh replay was not run by the builder (no network in this pass). A fresh live page of a dynamic site that differs from both observed responses fails the replay even when the quote is unchanged; the saved replay is the stable one.

Rollback: revert the commit, or restore the files from their pre-pass copies (put the ORG-000468 line back in the V-65 list in its sorted place), delete this folder, then rerun validation and the row-loss review. Later changes stay.
