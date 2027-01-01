# A batch of facts through Dolt

Built by: OpenAI Codex and Claude Code (Anthropic).

Owner rulings 2026-12-29 (`DECISIONS.md`): Dolt becomes the master copy after one real batch has passed its route and
planted errors are caught. Until the owner's switch is recorded there, GitHub is the master copy, and this route runs on
copies only. Card: ATLAS-87.

- `scripts/dolt_route.py` takes one batch from a local copy, runs the checkers of a trusted GitHub checkout on it, asks for
  an APPROVE from OpenAI and one from Google for exactly that content, merges it and signs a receipt. `release-check` stops
  at any commit on the main copy without a valid receipt. Its header shows the commands.
- `scripts/test_dolt_route.py` plants the errors on made-up data. `--real BASE HEAD FOLDER BODY` puts a batch that GitHub
  has through the route on temporary copies, and compares every file under `data/` and `tasks/` with GitHub's.

**The first real batch, December 31, 2026:** the 52 certificates of #808. It merged in 37 seconds; 6,598 files came out equal
byte for byte. The same batch with one quote changed, with one proof line missing, and with a REFUTE from Google was
refused each time, and the main copy stayed as it was. To repeat it, save the description of #808 to a file, then:

    python3 scripts/test_dolt_route.py --real 1548eb2b 1ba8d9c5 company-certifications-2026-12-29 <that file>

**Corrections and removals.** Give the batch a new folder and label. A held fact keeps its label. You can change
`quote`, `archive_ref` or `in_record`. Change `captured_on` or `observed_on` only when the quote or saved copy
changes on the same row. The capture date must match the saved copy. Put proof lines for
new facts, changed quotes or copies, and quoted facts taken up again in the new folder's `BINDING_PROOF.csv`.
The route checks archived own-site proofs and leaves page reading to release. Approvals cover both versions of
an edited fact, every fact taken out and all new batch files. A second proposal that touches the same fact must
start again from the merged copy.

For removals and changes from yes to no, list the keys from `check_row_loss.py` in `REMOVALS.csv` with the header
`table,key,reason`. Include evidence and archive keys when those rows go too. The route refuses missing or spare
keys. A removal alone needs only that file, `README.md` and `AUDIT.md`. Earlier batch files stay unchanged.

Run `python3 -W ignore scripts/test_dolt_route.py --mixed` on a copy of the full Atlas. The test adds two facts,
removes one, turns one from yes to no and shortens one quote with a later copy and both dates updated.
It checks the receipt and compares every file under
`data/` and `tasks/` with a separate local Git commit. The readings and approvals are test inputs.

**What the route does not carry yet:** the claim line in `tasks/QUEUE.md` must be on GitHub first; `check.py` stays out,
because the route takes no code. A company that leaves the list in
`scripts/validate_debt_baseline.json` is taken off on GitHub.

**Open before the switch:** how GitHub gets the receipts and the public key; who may write at DoltHub, key change, backup
and outages there. The approvals are self-reported records, as on GitHub.
