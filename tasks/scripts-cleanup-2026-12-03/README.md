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

`python3 tasks/scripts-cleanup-2026-12-03/check.py [base-ref]` (default `origin/main`; compares with the fork point). It judges the commit `HEAD`, never the working folder (owner ruling 2026-12-03 15:23, "Check the commit"), and fails with exit 1, naming each problem, unless:

- (tree) the working tree is clean (no uncommitted, untracked or unreadable file); `HEAD` holds only regular files under `scripts/` and `tasks/` (no symlink or submodule); no `.py` there is binary, since `git grep -I` would skip it. Files git ignores are not part of the commit and are not checked;
- (i) the three kept files (`apply_p1_crm_scrub.py`, `build_changelog.py`, `test_build_changelog.py`) are byte-identical at `HEAD` and base;
- (ii) the C-04 row at `HEAD` says "Parked 2026-12-03" and names `scripts/build_changelog.py`;
- (iii) each removed name had no reader at base and has no new match at `HEAD` in `scripts/` and `tasks/**/*.py`, both searched with the same `git grep`. A match in its own file, or in a file that names its module, is a reader; the other matches are only listed. This folder's `check.py` and `plants.py` name the removed names on purpose; their matches are not counted;
- (iv) `python3 -m compileall -q scripts` passes;
- (v) `mb..HEAD` touches only the named files, this folder, one added line in `tasks/QUEUE.md` and one changed line in `docs/IDEAS_AND_RESOURCES.md`;
- (vi) `validate.py` at `HEAD` equals its base AST minus the wrapper and two names turned into `_`;
- (git) every git command exits 0 (or 1 for a `git grep` with no match) with nothing on stderr.

Codex rounds 1 to 3 found 3, 2 and 1 silent passes, all in the earlier walk of the working folder; the walk is gone.

`plants.py` refuses to start unless `git status` succeeds on a clean tree. It plants one defect at a time in a temp clone of HEAD, committing it unless the plant targets the working folder. `check.py` must exit 1 and fail the check the plant targets; the clean clone must pass. The temp clone is removed even when a plant fails.

## Results (at the PR head)

| command | exit | result |
|---|---|---|
| `check.py origin/main` | 0 | PASS, 0 problems at base 241fd620 |
| plant a: a byte added to the kept `apply_p1_crm_scrub.py`, committed | 1 | fails (i), (v) |
| plant b: C-04 back to "landed", committed | 1 | fails (ii) |
| plant c: a second use of `coreP` in `build_osha_ita.py`, committed | 1 | fails (iii) |
| plant d: an extra changed file, `regions.py`, committed | 1 | fails (v) |
| plant e: a changed message inside the dedented `validate.py` block, committed | 1 | fails (vi) |
| plant f: an unreadable untracked directory `scripts/zz_locked` | 1 | fails (tree) |
| plant g: an untracked dangling link `scripts/zz_dangling.py` | 1 | fails (tree) |
| plant h: base blob `mb:scripts/run_tests.py` missing from a repack of the clone (`git grep` warns `unable to read`, exits 0; asserted first) | 1 | fails (iii), (tree) |
| plant i: this folder's `plants.py` made unreadable | 1 | fails (tree) |
| plant j: a committed helper in this folder that imports `FAVICON` | 1 | fails (iii) |
| plant k: an untracked file in an unreadable `docs/zz_locked` | 1 | fails (tree) |
| plant l: a `.py` in this folder's `__pycache__` importing `FAVICON`, force-added and committed | 1 | fails (iii) |
| plant m: a committed directory symlink `review_helpers` | 1 | fails (tree) |
| plant n: a committed `.py` holding a NUL byte and `FAVICON` | 1 | fails (tree) |
| plant o: a `coreP` use committed, then undone in the working folder only | 1 | fails (iii), (tree) |
| `plants.py`, clean clone of the real change | 0 | PASS |
| `python3 scripts/validate.py` | 0 | OK, validation passed |
| `python3 scripts/run_tests.py` | 0 | 892 tests in 10 shards, 0 shards failed (origin/main 241fd620 has 892: #598 added 4) |

## Lines

Against the fork point, whitespace ignored, `scripts/`: 7 lines added, 17 removed. Seven names were renamed to `_` or trimmed from an import or tuple, so their lines stay.

## Follow-ups (not in this PR)

- `tasks/change-feed-2026-11-06/check_real_history.py` is not named `check.py`, so `run_task_checks.py` never runs it.
- The audit's other proposals (duplicate helpers, the UNSURE trio, `liveness_sweep.py`) wait for their own rulings.
