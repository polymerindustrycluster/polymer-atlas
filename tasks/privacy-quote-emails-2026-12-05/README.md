# Individual email addresses cut from evidence rows (owner ruling 2026-12-05)

Built by: Claude Code Opus 5.5 (the controller), by script, plus one reading of the cut addresses (below).

Claimed in `tasks/QUEUE.md`. AGENTS.md section 6 bars individual email addresses. Codex's review of the licence PR (#603)
found such addresses in evidence quotes. The 2026-11-22 ruling left those rows unedited and sent the remedy to the owner.
Owner ruling 2026-12-05, "Cut the address in place (Recommended)": each individual's address is replaced in place by
`[email removed]`, and nothing else in the row changes. This is a narrow privacy exception to append-only evidence. The
binding gate passes over such a row (PR #604, "Small gate route first").

## What changes

26 addresses in 26 evidence rows, 6 shards: `evidence_people.csv` 15; `evidence_sites_TX.csv` 4; `evidence_sites_MO.csv`,
`evidence_sites_NJ.csv`, `evidence_sites_WI.csv` 2 each; `evidence_organizations_OH.csv` 1. By column: `claim_detail` 19,
`source_ref` 6 (plain text, not a URL), `notes` 1. No row is added, removed or moved, and no other byte changes.

Kept: an address whose local part is a role word (`ROLE` in `cut.py`, such as `info@`, `sales@`, `welcome@`) or a company
mailbox found by reading (`SHARED`: a product line's info box, a hiring department, two regional offices). AGENTS.md
section 6 lets a quote keep a company's role address. Codex's round-1 review found 6 such mailboxes among the first 33
cuts; the controller read all 33 and found a seventh (`welcome@`). Those 7 rows are now unchanged from `main`.

## Check

`python3 tasks/privacy-quote-emails-2026-12-05/check.py` judges the commit from the repository root, wherever it is run.
It reads every file with `git show`, takes `ROLE` and `SHARED` from `cut.py` as committed, and refuses a tree with an
uncommitted or untracked file. It fails when:

- a file other than a modified `data/evidence_*.csv`, `tasks/QUEUE.md`, `DECISIONS.md` (appended to only) or this folder
  changed;
- a changed shard is not, byte for byte, its base text with each individual's address replaced by `[email removed]`;
- any evidence shard at HEAD holds an individual's address, in plain form or written `name [at] host` (`PARKED` rows
  excepted, by owner ruling);
- it read no evidence shard.

It prints counts and `path:line` only, and masks any address-shaped text in what it prints.

`python3 tasks/privacy-quote-emails-2026-12-05/plants.py` plants each defect in a throwaway worktree and requires the
expected new FAIL line, run from the repository root and (all but the per-row plants) from this folder, with no `@` in
the output. It takes `cut.py` as committed and masks everything it prints. 33 of 33 are caught:
a role address cut; one individual's address restored; a lone CR in a shard the cut leaves alone; two cut rows swapped;
quotes added around a field; an extra space in a cut line; an edit to a line with no address; a shard left uncut;
an existing `DECISIONS.md` line edited; a `name [at] host` address in a row not parked; an LF inside a quoted cell made
a CR; each of the 7 company-mailbox rows cut, one plant per row; an address in a file name (masked in the output); an untracked evidence shard; and `ROLE` edited
on disk behind `git update-index --assume-unchanged` (the result does not change).

`python3 tasks/privacy-quote-emails-2026-12-05/controls.py` undoes one fix at a time, as the reviewers did, and requires
`plants.py` to fail without printing any address-shaped text: `check.py` reading with newline translation; `check.py`
printing unmasked; the round-1 classifier with its 33 cuts. HEAD as committed must pass, masked. A `cut.py` edit hidden
behind `assume-unchanged`, which drops the word that keeps the role plant's address, must leave `plants.py`'s whole
output unchanged. `controls.py --selftest` plants the two defects Codex's rounds 3 and 4 found in `plants.py` (its report
unmasked; the role plant reading `cut.py` from the working copy, which moves the plant to another row and still scores
33 of 33) and requires `controls.py` to fail on each.

`cut.py` works on the raw file text, so quoting, line endings and row order stay as they are; run again, it cuts nothing.

## Parked (owner ruling 2026-12-06, "Park it, gate change next")

- `EVD-399726` (`evidence_people.csv`) holds one individual's address written `name [at] host`. When the ruling was
  made, the gate's cut route knew only plain addresses, so cutting it would have failed the gate; #606 has since added
  the route for this row. The ruling keeps it out of this PR, and `check.py` lists it in `PARKED`. No other evidence row holds
  an address in that form; 22 "word at host" phrases are prose.
- `EVD-423801`, `EVD-423802` (`evidence_sites_NJ.csv`) and `EVD-423902`, `EVD-423903` (`evidence_sites_TX.csv`, labelled
  `Mob.`, found by Codex's round 2) also quote an individual's mobile number. The email ruling does not cover them.
- Per the ruling, a small gate PR (#606, merged) lets the cut route pass over a `name [at] host` address and a labelled
  mobile number cut in place, only in these 5 rows; the 5-row cut follows this PR. The rulings are in `DECISIONS.md`.

## Limits

- Release v2026.11.14 still holds the addresses and cannot be recalled; the next release replaces it.
- The site shows only the URLs in `sources`; none of these addresses sat inside a URL, so the site showed none of them.
- The binding gate compares parsed rows, so it cannot see a byte change that parses the same (a moved row, added quotes,
  a CR for an LF inside a cell). `check.py` guards those bytes for this PR; the gate's blindness is a follow-up.
- Outside the evidence shards and this folder, tracked files hold 160 address-shaped strings, matched line by line with
  `check.py`'s two patterns (97 in `tasks/`, 63 in `scripts/`, test fixtures included, 24 of them from #606's gate
  tests; this folder's own files add 6). 83 remain (61 in `tasks/`, 22 in `scripts/`) after dropping local parts in
  `ROLE` or `SHARED`, no-reply addresses, and domains with an `example` label. Which are
  individuals' needs a reading. A follow-up.
- `EVD-003526`, the row that rests on OpenCorporates alone, is a separate repair.
