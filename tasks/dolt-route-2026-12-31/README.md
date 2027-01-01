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

**What the route does not carry yet:** the claim line in `tasks/QUEUE.md` must be on GitHub first; `check.py` stays out,
because the route takes no code (it only starts `packet_integrator.py verify`); a company that leaves the list in
`scripts/validate_debt_baseline.json` is taken off on GitHub. It adds new own-website facts; it does not correct or remove one.

**Open before the switch:** how GitHub gets the receipts and the public key; who may write at DoltHub, key change, backup
and outages there; corrections and removals. The approvals are self-reported records, as on GitHub.
