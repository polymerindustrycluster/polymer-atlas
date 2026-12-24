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
- [ ] **[#707](https://github.com/polymerindustrycluster/polymer-atlas/pull/707) Lab equipment outside Ohio.** Branch `agent/claude-code/atlas-equipment-us-1224`, `835938ec` when this was written. SCHEMA sections 3.7 and 4.19.
  - Replay: `python3 -B tasks/equipment-national-2026-12-24/check.py --base 1e02651d`
  - Look hardest at "fee for service", which now needs a stated charge on the cited page. Claude found and fixed 60 rows without support, then about 30 more. Nobody but the builder has read the last commit.
    The weakest are 23 New Jersey Institute of Technology rows.
  - Open 80 rows at random, with at least 60 of the 77 hosts among them. Check the instrument, its class and its access words.
  - Read the State filter in `scripts/build_site.py`.
- [ ] **[#709](https://github.com/polymerindustrycluster/polymer-atlas/pull/709) Plant status.** Branch `agent/claude-code/atlas-plant-status-1224`, `fc88e638` when this was written. 28 plants: 2 closed, 3 moved away, 3 set to unknown, 20 held twice.
  - Replay: `python3 -B tasks/plant-status-2026-12-24/check.py --base 1e02651d`
  - Read all 28, and the four company merges. The README names the weak ones.
  - `ready_for_second_reader.csv` holds 129 new owners, operators, names, addresses and company merges. Each needs a second family's reading before it can become an evidence row.
- [ ] **[#710](https://github.com/polymerindustrycluster/polymer-atlas/pull/710) What companies do, from their own websites.** Branch `agent/claude-code/company-websites-1224`. A packet only: `data/` does not change. SCHEMA section 4.13.
  - In `tasks/company-websites-2026-12-24/claims.csv`, filter to `in_atlas` = `no` and `replay` = `ready`: 2,993 facts on 781 companies. Start with the 979 processes.
  - Look first for the wrong company behind a similar name, then for a product name taken as proof of a process.
  - Record each verdict in a `BINDING_PROOF.csv`. A live page works if it returns the same bytes at merge. Otherwise the row needs a web archive copy.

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
