# Scripts cleanup, 2026-12-03

Claimed `atlas-scripts-cleanup` 2026-12-03 (`tasks/QUEUE.md`). Branch `agent/claude-code/scripts-cleanup-2026-12-03`. No `data/` file changed. No behaviour change.

Source: audit `scripts-unused-2026-12-03` (controller folder), sections 6 and 7 and "Proposed deletions" A and C.

## Owner rulings

- 2026-12-03 11:30, "Small PR": remove about 20 lines of dead code and retire one-off tools; Codex-only review. Controller correction before work: `integrate/repro_main_push.py` stays, because `test_integrate.py` (`PushGuardTests`) runs it to prove `push_guard.sh` blocks a push to main.
- 2026-12-03 12:10, after the builder found the audit wrong on both remaining tools:
  - `scripts/apply_p1_crm_scrub.py`, "Keep it": it is the integrator's hash-checked, all-or-nothing `edits.csv` apply tool. 20 task folders use it, 2026-11-01 to 2026-11-22. Its retirement commit is reverted.
  - `scripts/build_changelog.py`, "Keep it as parked": it builds the change feed (IDEAS C-04, PR #193), but no CI job or page publishes it. `tasks/change-feed-2026-11-06/check_real_history.py` imports it. Its retirement commit is reverted, and the C-04 row in `docs/IDEAS_AND_RESOURCES.md` now says parked.

## What changed

- 13 dead names and the always-true `if evidence or True:` in `validate.py`, listed in `check.py` (`REMOVED`) with their base lines.
- `docs/IDEAS_AND_RESOURCES.md`: the C-04 row now says the feed is parked.
- The retirement commits stay in history; each has a revert commit after it. Both tools are byte-identical to base.
- Left alone on purpose: `regions.py`, `value_basis.py`, `site_corpus.py`, `check_evidence_binding.py`, `test_check_evidence_binding.py`, `build_ipeds_completions.py`, the unused-parameter items, and the PROVENANCE and UNSURE files.

## Check

`python3 tasks/scripts-cleanup-2026-12-03/check.py [base-ref]` (default `origin/main`; compares with the fork point). It fails with exit 1, naming each problem, unless:

- (i) the three kept files (`apply_p1_crm_scrub.py`, `build_changelog.py`, `test_build_changelog.py`) are byte-identical to base;
- (ii) the C-04 row says "Parked 2026-12-03" and names `scripts/build_changelog.py`;
- (iii) each removed name had no reader at base and has no new match at head in scripts/ and tasks/**/*.py. A match in its own file, or in a file that names its module, is a reader; the other matches are only listed. This folder is searched too, except `check.py` and `plants.py`, which name the removed names on purpose. A `git grep` error or warning fails the check;
- (iv) `python3 -m compileall -q scripts` passes;
- (v) the diff touches only the named files, this folder, one added line in `tasks/QUEUE.md` and one changed line in `docs/IDEAS_AND_RESOURCES.md`;
- (vi) `validate.py` equals its base AST minus the wrapper and two names turned into `_`;
- (scan) every file and directory the head scan meets can be read: an unlistable directory, any symlink (the repo tracks none; checked before the `.py` name filter) or an unreadable file fails. `__pycache__` is walked like any other directory. Binary files, bytecode included, are read but not searched, as `git grep -I` does;
- (git) every git command exits 0 with nothing on stderr. Codex round 1 found three silent passes (a `git grep` that exits 0 after an unreadable blob, a skipped task folder, `git ls-files` warnings from an unreadable directory); plants h to k cover them. Codex round 2 found two more (a `.py` inside `__pycache__` was never read; a directory symlink with an unreachable target fell into the `.py` name filter); plants l to o cover them, and plant h now asserts that `git grep` exits 0 with `unable to read` before the check runs.

`plants.py` plants one defect at a time in a temp clone of HEAD. `check.py` must exit 1 and fail at least the check the plant targets.

## Results (at the PR head)

| command | exit | result |
|---|---|---|
| `check.py origin/main` | 0 | PASS, 0 problems at base 592bcc73 |
| plant a: a byte added to the kept `apply_p1_crm_scrub.py` | 1 | fails (i), (v) |
| plant b: C-04 back to "landed" | 1 | fails (ii) |
| plant c: a second use of `coreP` in `build_osha_ita.py` | 1 | fails (iii) |
| plant d: an extra changed file, `regions.py` | 1 | fails (v) |
| plant e: a changed message inside the dedented `validate.py` block | 1 | fails (vi) |
| plant f: an unreadable directory `scripts/zz_locked` (chmod 000) | 1 | fails (scan) |
| plant g: a dangling link `scripts/zz_dangling.py` | 1 | fails (scan), (v) |
| plant h: base blob `mb:scripts/run_tests.py` missing from a repack of the clone (`git grep` warns `unable to read`, exits 0) | 1 | fails (iii) |
| plant i: this folder's `plants.py` made unreadable | 1 | fails (scan) |
| plant j: a new helper in this folder that imports `FAVICON` | 1 | fails (iii) |
| plant k: an untracked file in an unreadable `docs/zz_locked` | 1 | fails (v) |
| plant l: a `.py` in this folder's `__pycache__` that imports `FAVICON` | 1 | fails (iii) |
| plant m: the same file made unreadable | 1 | fails (scan) |
| plant n: a directory symlink `review_helpers` whose target was removed | 1 | fails (scan) |
| plant o: a directory symlink `review_helpers` whose target's parent is unreadable | 1 | fails (scan) |
| `plants.py`, clean clone of the real change | 0 | PASS |
| `python3 scripts/validate.py` | 0 | OK, validation passed |
| `python3 scripts/run_tests.py` | 0 | 888 tests in 10 shards, 0 shards failed (same count as origin/main) |

## Lines

Against the fork point, whitespace ignored, `scripts/`: 7 lines added, 17 removed. Seven names were renamed to `_` or trimmed from an import or tuple, so their lines stay.

## Follow-ups (not in this PR)

- `tasks/change-feed-2026-11-06/check_real_history.py` is not named `check.py`, so `run_task_checks.py` never runs it.
- The audit's other proposals (duplicate helpers, the UNSURE trio, `liveness_sweep.py`) wait for their own rulings.
