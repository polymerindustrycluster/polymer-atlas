# PIC-18 own-site materials

Built by: Codex GPT-6.2 Sol

Claimed by atlas-p2-materials-pilot on 2026-12-01. The first user is the Atlas controller. Check use by 2026-12-20.

The pilot and its scale produced 44 owner-material pairs on 23 PIC-18 owners. Both readers accepted zero of the three new scale negatives. One required Codex Astra scale read timed out. The experiment is in `docs/ACQUISITION.md`.

## Acceptance

Use organization grain, as PR #571 did for markets. Each admitted pair needs two matching independent readings, a body sentence naming the material and the exact independent quote on a recent Wayback id_ copy. Preserve every other row and value. SCHEMA §4.24 generates value basis for processes and markets. Materials adds no basis row.

## Result

Wayback downloads yielded 20 saved pages from 28 quoted source pages. The packet admits 10 owner-material pairs and holds 34. `HELD.csv` gives the site-corpus row locator and reason for each withheld pair. `SPEC.csv` accounts for the full 44-pair input. `INPUTS.sha256` pins the public packet tables. The quote and archive hashes in the tables pin the relevant stored captures. Raw bytes stay outside the repo.

Run `python3 -I tasks/pic18-materials-ownsite-2026-12-01/check.py --base $(git merge-base HEAD origin/main)` to verify the packet, exact data delta and five planted defects. A head with admitted pairs also needs the decoded Wayback files under `--captures` and the original corpora under `--held-root`. Add `--binding-gate` to replay the trusted gate on local captures. The synthetic heading-only case passes byte replay and then fails the body-sentence test.
