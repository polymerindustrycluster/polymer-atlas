# W50 docs, 2026-12-03

Claimed `atlas-w50-docs` 2026-12-03 (`tasks/QUEUE.md`). Branch `agent/claude-code/w50-docs-2026-12-03`. Docs only; no `data/` file changed.

## What changed

- `docs/ACQUISITION.md`: one experiments-log row for the 2026-12-02 Muse capture pilot (rejected; under both stop lines).
- `tasks/acquisition-record-2026-11-24/check.py`: its packet list gains `muse-capture-pilot-2026-12-02`, so that row resolves.
- `docs/ci/README.md`: a paragraph on repository Actions policy 20157, which lets `pr-rules` run on `pull_request_target`.
- `DECISIONS.md`, appended: the 2026-12-02 18:41 Muse exception to the declared user agent, the 2026-12-02 23:15 Actions policy, the 2026-12-03 scripts audit and cleanup rulings, and a correction naming the owner as the decider of the 2026-12-02 14:19 entry (Codex FOLLOW-UP on #597).
- `tasks/docs-entry-2026-12-02/README.md`: "116 lines removed" now says nonblank lines (Codex FOLLOW-UP on #597).

## Check

`python3 tasks/w50-docs-2026-12-03/check.py [base-ref]` (default `origin/main`, compared at the fork point) judges the commit `HEAD`, never the working folder. It fails unless `git status` reports nothing and writes no warning (files git ignores are not part of the commit); every git call exits 0 with nothing on stderr; `HEAD:DECISIONS.md` is the base bytes plus appended UTF-8 text holding each new heading as a whole line; `mb..HEAD` changes only the named files and this folder; parsed by the acquisition checker's own parser as committed at HEAD, the experiments log is the base log plus one 7-cell row whose Where cell names the packet; and that committed checker finds no problem in `HEAD:docs/ACQUISITION.md`, with every path it names looked up in the HEAD tree.

`python3 tasks/w50-docs-2026-12-03/check.py --plants` refuses to start unless `git status` succeeds on a clean tree. It then plants ten defects, one at a time, in a temp clone of HEAD; each must fail its check, and the clean clone must pass. The temp clone is removed even when a plant fails.

| plant | fails |
|---|---|
| an earlier DECISIONS entry edited | (1) |
| an extra changed file, `README.md` | (2) |
| the new packet dropped from the acquisition-record packet list | (4) |
| the Muse row moved below the experiments log | (3) |
| an earlier entry edited in the commit, restored only in the working folder | (tree) |
| an invalid UTF-8 byte in the appended Muse entry | (1) |
| the committed checker rejects the packet; the working copy hides it (`assume-unchanged`) | (4) |
| the Muse row split by a bare carriage return before its Where cell | (3) |
| HEAD's acquisition checker blob unreadable, working copy intact | (4) |
| the committed acquisition checker exits 0 at import | (4) |

Codex round 1 (REFUTE at a22ddd8c) found the first version read the working folder, trusted the acquisition check's exit code alone, decoded loosely and ignored `git status` errors in `--plants`. All of that is fixed above; it also found two overstatements in the prose, fixed in `DECISIONS.md` and `docs/ACQUISITION.md`.

Codex round 2 (REFUTE at b09b1366) found the check still ran the working copy of the acquisition checker and parsed rows with a different splitter. It now loads that checker from HEAD and uses its parser; the last three plants cover those findings.

Codex round 3 (REFUTE at a8ea1cba): a committed checker that exits at import raised `SystemExit`, which escaped the handler. The handler now catches it; the tenth plant covers it. The plant clone now uses `--no-local`, so it has its own object store.
