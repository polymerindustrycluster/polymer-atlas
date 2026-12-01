# PIC-18 trademark leads with own-site market evidence

Built by: Codex GPT-6.2 Sol

Claimed by atlas-p2-tm-market-ownsite on 2026-12-01. First user is the Atlas controller. Check use by 2026-12-20.

The 2026-12-01 11:50 owner ruling requested a check of 27 PIC-18 owners with a market gap. The sealed measurement reached its data PR threshold. Gemini 4 Hydrogen and Codex GPT-6.2 Astra read the own pages independently. USPTO terms guided the search. The quotes in this task come from the owners' websites.

## Acceptance criteria

Apply only owner-tag pairs that passed the sealed measurement and have both reads plus a replayable Wayback capture dated within two years of observation. Hold each pair without a usable archive copy. Append one own-site scope evidence row, an archive index row, a proof and a generated stated basis row for each value added. Check that only the admitted owner cells change and that no existing evidence, basis or archive rows change. The packet check must catch a bad quote, a missing reader, an unknown tag and a foreign domain. Verify the binding gate and the PR rules before opening the PR.

## Evidence

The build fills 10 market tags on five PIC-18 owners with active tier A–C sites. Each value has one own-site scope evidence row at the owner’s held tier, one Wayback archive link and one generated `stated` basis row. For the two tier-A owners, directly stated own-site scope supports A under §4.13 and V-25. The three tier-B owners’ rows support B. The capture hashes and both readers' exact quote offsets are in the packet. The binding proof uses the Gemini reading, which comes from a different model family than the builder. The two Kinetico pairs now have a Wayback copy that replays both readers' quotes. The control read recovered two of three masked positives and found zero matching STATED tags across the three negatives.

`INPUTS.sha256` pins the packet CSVs. The decoded capture hashes in `READS.csv` pin the raw snapshots at the cited Wayback URLs. The snapshots can contain personal data, so the packet stores the selected quotes and replays raw bytes from temporary storage.

Run `python3 -I tasks/pic18-tm-market-ownsite-2026-12-01/check.py --fetch --binding-gate` to fetch the five pinned captures and replay the packet. Use `--captures DIR` with decoded `<sha256>.html` files for an offline run. The test checks both readings per pair, detects unwanted changes to the full data files, and catches five planted defects.
