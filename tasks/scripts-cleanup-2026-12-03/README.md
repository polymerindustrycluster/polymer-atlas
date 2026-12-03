# Scripts cleanup, 2026-12-03

Claimed `atlas-scripts-cleanup` 2026-12-03 (`tasks/QUEUE.md`). Branch `agent/claude-code/scripts-cleanup-2026-12-03`. No `data/` file changed. No behaviour change.

Owner ruling 2026-12-03 ("Small PR"): remove about 20 lines of dead code, retire one-off files with their tests, Codex-only review. Controller correction: `integrate/repro_main_push.py` stays, because `test_integrate.py` (`PushGuardTests`) runs it to prove `push_guard.sh` blocks a push to main. Two tools retire, not three.
Source: audit `scripts-unused-2026-12-03`, sections 6 and 7 and "Proposed deletions" A and C.

## What changed

- 13 dead names and the always-true `if evidence or True:` (validate.py), listed in `check.py` (`REMOVED`) with their base lines.
- Retired: `scripts/build_changelog.py` with `scripts/test_build_changelog.py` (9 tests); `scripts/apply_p1_crm_scrub.py` (own commit, so it can be dropped alone).
- Left alone by order: `regions.py`, `value_basis.py`, `site_corpus.py`, `check_evidence_binding.py`, `test_check_evidence_binding.py`, `build_ipeds_completions.py`, the unused-parameter items, and the PROVENANCE and UNSURE files.
- No standing doc (AGENTS.md, README.md, undated `docs/*.md`, `.github/`), script, test or CI step names either retired tool, so no doc line changed. Frozen `tasks/` files that name them stay as history. One of them imports `build_changelog`: `tasks/change-feed-2026-11-06/check_real_history.py`. It is not named `check.py`, so `run_task_checks.py` does not run it; at the task's own pass the file still exists.

## Finding for the owner: apply_p1_crm_scrub.py is not a one-off

The audit called it "likely a one-off CRM scrub" with one root (`tasks/QUEUE.md:249`). It is the `--packet-dir` apply route for hash-checked cell edits: 20 frozen task folders name it, from 2026-11-01 to 2026-11-22 (`pic18-size-sprint-2026-11-22/build_apply.py` says "the 2026-11-02 band pass's route"). No script, test, doc or CI step runs it, and git history keeps it. The ruling stands as written. To keep the tool: revert the commit `Retire apply_p1_crm_scrub.py` and take the file out of `RETIRED` in `check.py`.

## Check

`python3 tasks/scripts-cleanup-2026-12-03/check.py [base-ref]` (default `origin/main`; compares with the fork point). It fails with exit 1, naming each problem, unless:

- (i) the retired files exist at base and not at head;
- (ii) no file in scripts/, .github/, AGENTS.md, README.md or undated docs/*.md names a retired tool;
- (iii) each removed name had no reader at base and has no new match at head in scripts/ and tasks/**/*.py. A match in its own file, or in a file that names its module, is a reader. The other matches are only listed: `REGION_LABEL` has 1 (the definition in `regions.py`), `OLD` has 36 (other files' own names; none names `test_check_pr_rules`), the rest 0. The harness (`C/harness`) also has none: checked by hand, not by this script;
- (iv) `python3 -m compileall -q scripts` passes;
- (v) the diff touches only the named files, this folder, and one added line in `tasks/QUEUE.md`;
- (vi) (added) `validate.py` equals its base AST minus the wrapper and two names turned into `_`. This guards the one dedent.

`plants.py` plants one defect per check in a temp clone of HEAD and needs `check.py` to fail on that check alone.

## Results (at the PR head)

| command | exit | result |
|---|---|---|
| `check.py origin/main` | 0 | PASS, 0 problems: (i) 3 files, (ii) 114 standing files, 0 mentions, (iii) 13 names, none a reader, (iv) compileall ran, (v) 17 changed paths, 14 named, (vi) AST equal |
| `plants.py origin/main`, plant a: `import build_changelog` left in scripts/atlas.py | 1 | fails (ii) only |
| plant b: second use of `coreP` in scripts/build_osha_ita.py | 1 | fails (iii) only |
| plant c: extra changed file scripts/regions.py | 1 | fails (v) only |
| plant d: changed message inside the dedented validate.py block | 1 | fails (vi) only |
| `plants.py`, clean clone of the real change | 0 | PASS |
| `python3 scripts/validate.py` | 0 | OK — validation passed (5026 organizations, 7196 sites, 47899 evidence rows) |
| `python3 scripts/run_tests.py` | 0 | 879 tests in 10 shards, 0 failed, 1 skipped. `test_build_changelog.py` held 9 tests, so the suite drops by 9 (measured: 888 discovered at origin/main, 879 at head) |

## Lines removed (git diff against the fork point, whitespace ignored)

Code (non-test scripts): 607 net = 598 from the two retired tools (315 + 283) + 9 dead lines. Tests: 279 net = 278 (`test_build_changelog.py`) + 1. In-place edits keep their line: 7 names renamed to `_` or trimmed from an import or tuple.
