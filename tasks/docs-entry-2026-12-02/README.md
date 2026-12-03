# Docs entry points check, 2026-12-02

Command: `python3 tasks/docs-entry-2026-12-02/check.py [base-ref]` (default `origin/main`).
It compares AGENTS.md at the base ref with the working tree and fails, naming the line, unless:
(i) every removed line is an old Start-here line or sits in `docs/AGENTS_HISTORY.md` in order;
(ii) every non-blank line of the 19 revision notes sits in `docs/AGENTS_HISTORY.md`;
(iii) the only added lines are the new Start-here wording and the pointer lines;
(iv) README.md holds the live-site URL in its first 10 lines.

Results:
- Plant A, one note line deleted from AGENTS_HISTORY.md: `exit 1`, FAIL (i) and (ii) name the note.
- Plant B, one rule line changed in AGENTS.md: `exit 1`, FAIL (i) and (iii) name the line.
- Plant C, site URL moved to README line 15: `exit 1`, FAIL (iv).
- Real change: `exit 0`, 114 note lines in history, 116 nonblank lines removed (132 counting blank lines), 5 nonblank added.

Round 1 fixes (Codex REFUTE at 58e1df3a), plants each `exit 1` and the real change `exit 0`:
- B1: `check.py ''` and `check.py nosuchref` fail with "base ref empty or unresolvable".
- Plant D, old Start-here wording restored: FAIL (iii).
- Plant E, an active §3 line moved into the history file: FAIL (i) "not a revision-note line".
- The removed-line count is now labelled nonblank lines; the check also requires the new Start-here text.
