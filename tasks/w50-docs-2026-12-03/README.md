# W50 docs, 2026-12-03

Claimed `atlas-w50-docs` 2026-12-03 (`tasks/QUEUE.md`). Branch `agent/claude-code/w50-docs-2026-12-03`. Docs only; no `data/` file changed.

## What changed

- `docs/ACQUISITION.md`: one experiments-log row for the 2026-12-02 Muse capture pilot (rejected; under both stop lines).
- `tasks/acquisition-record-2026-11-24/check.py`: its packet list gains `muse-capture-pilot-2026-12-02`, so that row resolves.
- `docs/ci/README.md`: a paragraph on repository Actions policy 20157, which lets `pr-rules` run on `pull_request_target`.
- `DECISIONS.md`, appended: the 2026-12-02 18:41 Muse exception to the declared user agent, the 2026-12-02 23:15 Actions policy, the 2026-12-03 scripts audit and cleanup rulings, and a correction naming the owner as the decider of the 2026-12-02 14:19 entry (Codex FOLLOW-UP on #597).
- `tasks/docs-entry-2026-12-02/README.md`: "116 lines removed" now says nonblank lines (Codex FOLLOW-UP on #597).

## Check

`python3 tasks/w50-docs-2026-12-03/check.py [base-ref]` (default `origin/main`, compared at the fork point) fails unless DECISIONS.md is base plus appended text with the four new headings, only the named files changed, ACQUISITION.md gains exactly one line naming the packet, the acquisition-record check passes, and every git call exits 0 with nothing on stderr. It reads only git objects and the three files it names; it walks no directory.

`python3 tasks/w50-docs-2026-12-03/check.py --plants` makes three defects in a temp clone of HEAD; each must fail its check, and the clean clone must pass.
