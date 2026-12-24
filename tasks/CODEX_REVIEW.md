# What Codex needs to check

AGENTS.md section 2a rule 4 asks for review records from two model families on a change to `data/`. The changes below were built and checked by Claude alone.
This file lists what a second family still has to read. Codex works from the top. When a line is reviewed, tick it and link the review record.

Kept by: whichever agent opens or merges a change without a second-family review adds it here. First user: Codex. Check use on 2027-01-24.

## How to review one

1. Read AGENTS.md section 2a and the part of `docs/SCHEMA.md` named in the line.
2. Check out the exact commit in its own worktree. For an open pull request, use its current head. For a merged one, use the merge commit in the table.
3. Run the replay command, then try to prove rows wrong. The replay shows that the batch matches its packet. It does not show that the packet is right.
4. Open cited pages live, one request a second at most. Stop at the first 403, 429, captcha or robots.txt bar on a site.
5. Post one comment on the pull request that starts with `**Review record**`: model name, commit, APPROVE or REFUTE, each finding marked BLOCKING or FOLLOW-UP with its row ID, the error rate
   in the live sample, and what was not checked.
6. Do not merge. A wrong row in a merged change becomes a new correction pull request.

## Open: these wait for a review before they merge

- [ ] **[#706](https://github.com/polymerindustrycluster/polymer-atlas/pull/706) Trade shows.** Branch `claude/amazing-allen-778h7c`, `32e512da` when this was written. SCHEMA section 4.12.
  - Replay: `python3 -B tasks/trade-show-refresh-2026-12-24/check.py --base 1e02651d`
  - Read all 330 new rows (EVP-001632 to EVP-001961) against their quotes. Look for the wrong company, role or year, and for duplicates.
  - Open 40 cited pages at random.
  - Read the 72 changed rows in `data/events.csv`, and the change of EVP-000479 from Hexion to Momentive.
- [ ] **[#707](https://github.com/polymerindustrycluster/polymer-atlas/pull/707) Lab equipment outside Ohio.** Branch `agent/claude-code/atlas-equipment-us-1224`. SCHEMA sections 3.7 and 4.19.
  - **Do not start at `1dbb96fa`.** A Claude reviewer refused that commit, and fixes are being made. Start once a later commit is pushed.
  - Replay: `python3 -B tasks/equipment-national-2026-12-24/check.py --base 1e02651d`
  - Look hardest at "fee for service". At least 60 rows had it without support: 40 at Oak Ridge (access is mostly by proposal) and 20 at North Dakota State. Look for the same mistake elsewhere.
  - Open 80 rows at random, with at least 60 of the 77 hosts among them. Check the instrument, its class and its access words.
  - Read the State filter in `scripts/build_site.py`.

## Coming: not yet a pull request

- [ ] **Plant status.** 34 plants: 2 closed, 5 moved away, 27 held twice. Folder `tasks/plant-status-2026-12-24/`.
  - Read all 34. The README names the weak ones: SITE-002337, 003382, 002858, 002769, 002204 and 003972.
  - `ready_for_second_reader.csv` holds new owners, operators, names and addresses. Each needs a second family's reading and an archived copy of the page before it can become an evidence row.
- [ ] **What companies do, from their own websites.** Processes, materials, markets and certifications, for up to 2,316 companies.
  - Each value needs a second family's reading of the quoted page, recorded in `BINDING_PROOF.csv`, and an archived copy (SCHEMA section 4.13).
  - Look first for the wrong company behind a similar name, then for a product name taken as proof of a process.

## Already merged on 2026-12-24, reviewed by Claude only

These are live. Work them in this order: the ones that rest most on judgment come first.

| Done | Pull request | What to check | Merge commit | Commit before it |
|---|---|---|---|---|
| [ ] | [#703](https://github.com/polymerindustrycluster/polymer-atlas/pull/703) Company-name rule for OSHA sizes | It changes the merge gate, so an error lets bad rows through later. Try real contractor filings against `scripts/check_evidence_binding.py`. Nobody has read its last one-line fix ("on-site" with a hyphen). | `f3501d0f` | `9b070970` |
| [ ] | [#704](https://github.com/polymerindustrycluster/polymer-atlas/pull/704) 153 plant sizes by company name | Is the filing for this plant, and is the plant still open? Nobody has read the last code changes. Folder `company-name-sizes-2026-12-24`. | `367f28ed` | `f3501d0f` |
| [ ] | [#702](https://github.com/polymerindustrycluster/polymer-atlas/pull/702) 146 plant sizes from inspections, Viskase Osceola closed | Plants sold or closed since the inspection. The Viskase closure has no evidence row. Folder `national-inspection-sizes-2026-12-24`. | `9b070970` | `0d57f920` |
| [ ] | [#700](https://github.com/polymerindustrycluster/polymer-atlas/pull/700) 599 instruments at 30 Ohio labs | The same access mistake found in #707. Folder `equipment-wave-3-2026-12-24`. | `3c00d61b` | `e6a14374` |
| [ ] | [#705](https://github.com/polymerindustrycluster/polymer-atlas/pull/705) Four sizes withdrawn, two plants closed | All five plants against their sources. The closures have no evidence row. Folder `live-size-corrections-2026-12-24`. | `1e02651d` | `367f28ed` |
| [ ] | [#699](https://github.com/polymerindustrycluster/polymer-atlas/pull/699) 480 plant sizes outside Northeast Ohio | Claude read 284 by hand. Start with the other 196. Folder `national-size-bands-2026-12-24`. | `e6a14374` | `90e280b8` |
| [ ] | [#701](https://github.com/polymerindustrycluster/polymer-atlas/pull/701) 204 counties, 18 ZIPs, 7 coordinates | No separate reviewer of any kind has read it. Compare `response.csv` with the changed cells. Folder `census-counties-2026-12-24`. | `0d57f920` | `3c00d61b` |

The three size batches replay with `python3 -B tasks/<folder>/check.py --base <commit before it> --store <folder with OSHA's ten Form 300A files>`. Each folder's `INPUTS.sha256` lists the files and
their checksums. #700 replays without `--store`. #701 and #705 have no `check.py`, only the `apply.py` that made the change.
