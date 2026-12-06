# Five evidence rows: a bracketed address and four mobile numbers cut (owner rulings 2026-12-06)

Built by: Claude Code Opus 5.5 (the controller), by script. No reading decides what is cut.

Claimed in `tasks/QUEUE.md`. AGENTS.md section 6 bars individuals' email addresses and mobile numbers. #605 cut 26
individuals' plain addresses from evidence rows (owner ruling 2026-12-05, "Cut the address in place"). Codex's reviews of
#605 found 5 rows that the gate's cut route did not cover: `EVD-399726` holds an individual's address written
`name [at] host`, and `EVD-423801`, `EVD-423802`, `EVD-423902` and `EVD-423903` quote an individual's mobile number
after a `Mobil:` or `Mob.` label. Owner ruling 2026-12-06 07:16, "Park it, gate change next (Recommended)", held them
for a gate change; ruling 08:54, "Only the 5 rows (Recommended)", limited that change (#606) to these 5 rows. Both
rulings are in `DECISIONS.md`.

## What changes

5 stretches in 5 evidence rows, 3 shards: `evidence_people.csv` 1 (`EVD-399726`, `notes`: the address becomes
`[email removed]`); `evidence_sites_NJ.csv` 2 and `evidence_sites_TX.csv` 2 (`claim_detail`: the number becomes
`[phone removed]`; the label stays). No row is added, removed or moved, and no other byte changes. Verification tiers
are unchanged. Sources used: none (no fetch).

Not cut: the `Telefon` numbers in `EVD-423801` and `EVD-423802`. Neither ruling covers them; whether they are a
switchboard (which a quote may keep) or a direct line needs a reading. A follow-up.

## Check

`python3 tasks/privacy-cut-at-mobile-2026-12-06/check.py` judges the commit from the repository root, wherever it is run.
It reads every file with `git show`, loads the binding gate from `git archive HEAD scripts/` (never the working copy),
and refuses a tree with an uncommitted or untracked file. It fails when:

- a file other than a modified `data/evidence_*.csv`, `tasks/QUEUE.md`, `DECISIONS.md` (appended to only) or this folder
  changed;
- a changed shard is not, byte for byte, its base text with each `name [at] host` address and labelled mobile number
  (the gate's `cut_spans`, judged as a named row; plain addresses excepted) replaced by its marker;
- the rows changed are not exactly the 5 the rulings name, or the gate at HEAD would re-gate one;
- any evidence shard at HEAD still holds such an address or number;
- it read no evidence shard.

It prints counts, evidence IDs and `path:line` only, masked.

`python3 tasks/privacy-cut-at-mobile-2026-12-06/plants.py` plants each defect in a throwaway worktree and requires its
own new FAIL line, run from the repository root and from this folder, with no address or number in the output: the
`Telefon` number cut too, one of the 5 left uncut, the label cut with the number, the wrong marker, a sixth row changed,
two cut rows swapped, a lone CR, an LF made a CR inside a quoted cell, an `[at]` address or a labelled mobile number in
another row, an edited `DECISIONS.md` line, a file outside the scope, and an untracked shard; and an edit to the gate
behind `assume-unchanged` must change nothing. `python3 tasks/privacy-cut-at-mobile-2026-12-06/controls.py` undoes each
of `check.py`'s guards in turn (the gate from HEAD's archive, byte reads, the expected rows) and requires `plants.py` to
fail.

## Limits

- The gate's route passes over these forms only in the 5 named rows (#606). The forms were judged in every evidence row
  before #606 merged: they match only these 5.
- `check.py` and the gate use the same `cut_spans`, so a defect in it would reach both. #606's tests and its review cover
  the forms; this folder covers the cut.
