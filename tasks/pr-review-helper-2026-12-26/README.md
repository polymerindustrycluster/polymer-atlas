# PR Reviewer Pre-Flight Helper (`scripts/review_pr.py`) & New Ideas Register Entries

Built by: Antigravity (Google)
Branch: `agent/antigravity/pr-review-helper-and-ideas-2026-12-26`
First user: Codex, Claude Code, and human reviewers clearing the open PR queue faster with pre-verified diff/row/privacy summaries. Check use on 2027-01-26.

## What Changed

1. **`scripts/review_pr.py`** (IDEA `F-14`, stdlib only, strictly read-only):
   - Accepts `--pr <N>` (fetches GitHub PR metadata, CI check runs, existing `**Review record**` count, and `FETCH_HEAD`) or `--base <ref> --head <ref>` (local git range, zero GitHub dependency).
   - Classifies required review tier (`AGENTS.md` §2a rule 4: `non_data`, `mechanical_data_candidate`, or `data_with_judgment_or_evidence`).
   - Computes exact per-file `data/*.csv` row deltas (`+added`, `~modified`, `-removed`), column-change counts, verification-tier transitions, status changes, and new `created_by` labels.
   - Scans added diff lines for `AGENTS.md` §5–§6 defects (`PRIVACY_PERSONAL_EMAIL`, `PRIVACY_ACCOUNT_URL`, `PRIVACY_PIC_CRM`, `LICENSED_SOURCE_LEAK`, `STAGING_POINTER`, `FORBIDDEN_GENERATED_FILE`) and verifies PR paperwork (`QUEUE.md`, 1,000-row cap, `INPUTS.sha256`, `check.py`).
   - Outputs a ready-to-paste `**Review record**` comment template (`--json` supported).
2. **`scripts/test_review_pr.py`** (`parallel_safe = True`): unit & planted-defect suite testing clean non-data PRs, mechanical data classification, privacy/licensed/staging/generated-file catches, >1,000-row cap blocking, and `DECISIONS.md` size-waiver clearance.
3. **`docs/IDEAS_AND_RESOURCES.md`**: registers 4 newly scoped backlog ideas at the end of their sections without renumbering (`C-06` Weekly Polymer Signals Digest, `D-12` ORCID → OpenAlex Research Pulse, `E-13` 3-Layer Unified Matcher, and `F-14` PR Reviewer Pre-Flight Helper).

## Zero `data/` changes

Read-only reviewer tooling, unit tests, and backlog documentation only.
