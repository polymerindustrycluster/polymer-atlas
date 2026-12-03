# W50 docs, 2026-12-03

Claimed `atlas-w50-docs` 2026-12-03 (`tasks/QUEUE.md`). Branch `agent/claude-code/w50-docs-2026-12-03`. Docs only; no `data/` file changed.

## What changed

- `docs/ACQUISITION.md`: one experiments-log row for the 2026-12-02 Muse capture pilot (rejected; under both stop lines).
- `tasks/acquisition-record-2026-11-24/check.py`: its packet list gains `muse-capture-pilot-2026-12-02`, so that row resolves.
- `docs/ci/README.md`: a paragraph on repository Actions policy 20157, which lets `pr-rules` run on `pull_request_target`.
- `DECISIONS.md`, appended: the 2026-12-02 18:41 Muse exception to the declared user agent, the 2026-12-02 23:15 Actions policy, the 2026-12-03 scripts audit and cleanup rulings, and a correction naming the owner as the decider of the 2026-12-02 14:19 entry (Codex FOLLOW-UP on #597).
- `tasks/docs-entry-2026-12-02/README.md`: "116 lines removed" now says nonblank lines (Codex FOLLOW-UP on #597).

## Check

`python3 tasks/w50-docs-2026-12-03/check.py [base-ref]` (default `origin/main`, compared at the fork point) judges the commit `HEAD`, never the working folder. It fails unless `git status` reports nothing and writes no warning (files git ignores are not part of the commit); every git call exits 0 with nothing on stderr; `HEAD:DECISIONS.md` is the base bytes plus appended UTF-8 text holding each new heading as a whole line; `mb..HEAD` changes only the named files and this folder; the experiments-log table is the base table plus one row whose last cell names the packet; and the acquisition-record check exits 0 reporting exactly that many rows.

`python3 tasks/w50-docs-2026-12-03/check.py --plants` refuses to start unless `git status` succeeds on a clean tree. It then commits six defects, one at a time, in a temp clone of HEAD; each must fail its check, and the clean clone must pass. The temp clone is removed even when a plant fails.

| plant | fails |
|---|---|
| an earlier DECISIONS entry edited | (1) |
| an extra changed file, `README.md` | (2) |
| the new packet dropped from the acquisition-record packet list | (4) |
| the Muse row moved below the experiments log | (3) |
| an earlier entry edited in the commit, restored only in the working folder | (tree) |
| an invalid UTF-8 byte in the appended Muse entry | (1) |

Codex round 1 (REFUTE at a22ddd8c) found the first version read the working folder, trusted the acquisition check's exit code alone, decoded loosely and ignored `git status` errors in `--plants`. All of that is fixed above; it also found two overstatements in the prose, fixed in `DECISIONS.md` and `docs/ACQUISITION.md`.
