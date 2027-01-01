# Contributing

Humans and AI agents follow the same rules: **AGENTS.md is the protocol**
(track it on the Kaneo board, claim it in `tasks/QUEUE.md`, branch + PR for every change —
campaign mode was retired 2026-11-03 (AGENTS.md §2) — dedupe first,
provenance on everything, validate before you push). The board is private.
Outside PIC, open a GitHub issue to ask for a correction or a removal.

**What the required check `pr-rules` reads.** Put these lines in the pull
request's description. The last two are only for a pull request that changes
`data/`; when one is missing or wrong, the check prints the line to use.

```
Claim: `atlas-my-task`
Sources: `osha-ita-300a`; `company-websites`
Rows: evidence +153 ~0 -0; sites +0 ~153 -0
```

- **Claim** names a line `claimed:<id> <date>` in `tasks/QUEUE.md`, on `main` or
  added by the pull request.
- **Sources** are `source_id` values from `docs/sources_registry.csv`, each with
  its row in `docs/SOURCES.md`. Write `none` when no row is added.
- **Rows** gives added, changed and removed rows for each table. All evidence
  files count as `evidence`, and all files in `data/facts/` as `facts`.

Each reviewing model posts one comment, for the commit it read:

```
**Review record**
Model: GPT-6.2 Sol (OpenAI)
Head: <commit SHA>
Verdict: APPROVE
```

Then say what was checked. The verdict is `APPROVE` or `REFUTE`. A pull request
that changes `data/` needs two model families, or OpenAI alone with the line
`Review: mechanical` when OpenAI did not build it, it adds no evidence row and no
registry link, and it adds or changes a `tasks/<folder>/check.py` (AGENTS.md section 2a, rule 4). Any other needs one family that
did not build it. After a change to what was reviewed, every required family
posts again; a clean merge of `main` keeps the records. The branch name `agent/<harness>/<task>` says who built
it; on another branch, add `Built by: <model> (<company>)`.

Data license: CC BY-NC 4.0 for original compiled content (from the commit that adds it to main; owner ruling 2026-12-05); code/scripts MIT.
Licensed third-party datasets are never republished here — see
AGENTS.md §5.
