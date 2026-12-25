# Merges wait for the paperwork

On December 25, 2026 the owner chose "Yes, block merges": a pull request that lacks its queue claim, its sources, matching
row counts or its reviews cannot merge until that is fixed. The required check `pr-rules` now tests all four. No GitHub
setting changes. `CONTRIBUTING.md` shows the lines to write.

| Rule | Blocks | Planted errors (`scripts/test_pr_paperwork.py`) |
|---|---|---|
| Claim | no claim line added to `tasks/QUEUE.md`, and none named that stands there | `TestClaim` |
| Sources | a `data/` change with no `Sources:` line, an id that is not in the register or not on `docs/SOURCES.md`, a source not marked pulled, or evidence from a site or named source that no pulled and listed entry mentions | `TestSources` |
| Row counts | a `Rows:` line that is missing or differs from the diff in any table | `TestRows` |
| Reviews | fewer families than AGENTS.md section 2a rule 4 asks for at the current head, or a refusal there | `TestReviews`, `TestCollected` |

What the check cannot read fails the run. So do two open pull requests on one commit, because GitHub keeps a result per commit.

## When it runs

It runs when a pull request opens, gets a commit or has its description edited, and when a member adds, edits or deletes a
comment. A comment run starts from `main`, looks up the pull request's current head and replaces the `pr-rules` result on it.
Only the pull request's number passes from the event to a command. The text is read through the API and matched to patterns.

- **Merging `main` in** keeps the records. The check repeats the merge on the commit that was read and wants the same files. A
  conflict settled by hand needs new records, except in `tasks/QUEUE.md`, where the pull request's own lines must be the same.
- **Docs-only and bot pull requests** need a claim and one review. On a branch that does not name its builder, the
  description says `Built by: <model> (<company>)`.
- **Forks** get the same rules. Fork runs remain untested.

## Replay on past pull requests

The rules ran on all 44 pull requests from 680 to 723, with each one's description and comments. Merged ones
were judged with the comments they had when they merged.

| Rule | Would have blocked | Right | Wrong |
|---|---|---|---|
| Claim | 10 | 10: 686, 687, 708, 711 to 716 and 719 have no claim in the queue | 0 |
| Reviews | 33 | 33: no record, fixes nobody read, a refusal that stood, or one family on a data change | 0 |
| Sources | 28 data changes | 0 | 28: the line did not exist yet |
| Row counts | 28 data changes | 0 | 28: the line did not exist yet |

- Ten data changes and one other (680 to 685 and 688 to 692) had the reviews they needed and pass that rule as they stand.
- The first run also blocked claims that name the task in the queue line's text, a claim line with no id, a record written as
  "Verdict at <commit>: APPROVE", and SAM.gov, which the register holds under other words. All four now pass.
- No evidence row in the replay came from a source missing from the register.
- In 11 of the 24 merged data changes, a row count in the diff does not appear anywhere in the description.

## What it cannot see

- **Whether a record is true.** All harnesses post from one GitHub account, so a builder can write any record, its own family's
  included. Only separate accounts with GitHub-required reviews stop that, and only the owner can set them up.
- **Who wrote a waiver.** The check finds the "review waiver" line in `DECISIONS.md`. Whoever merges must see that the owner
  gave it, as with the size waiver.
- **Sources outside evidence rows.** A company's own site and a news site each count under one register entry, so a new one
  raises nothing. In other tables the check relies on the `Sources:` line, and it cannot tell that a line omits a source that is registered.
- **Rows outside tables.** Data files that are not CSV tables in `data/` are listed and not counted.
- **Review rounds and findings.** It reads the verdict, not the reasoning. `Review: mechanical` is checked only for no added
  evidence rows and a `check.py`.
- **Its own first comment run.** GitHub runs comment events from `main`, so that path runs for the first time after the merge.
