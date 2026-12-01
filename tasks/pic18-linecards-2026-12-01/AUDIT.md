# Census audit of the PIC-18 distributor line offers

Label: codex pic18-linecards-2026-12-01
Result: PASS
Sample: Census of all 13 line offers carrying this label in data/line_offers.csv at merge d957c0ff (OFFER-000002 to OFFER-000017, 13 IDs) and their 13 evidence rows (EVD-483354 to EVD-483369, 13 IDs), which sit in the distributors' HQ shards: data/evidence_organizations_OH.csv 4, _NC 2, _TX 7. Each row has a link in data/archive_links.csv (13). The check fetched each row's pinned Wayback id_ capture and replayed its quote.
Reviewers: atlas-p1-controller-3, Claude Opus 5.5 (Anthropic). Codex GPT-6.2 Sol (OpenAI) built the batch. Gemini 4 Hydrogen and Claude Opus reviewed PR #589 over two rounds: both REFUTE at a0ac178, both APPROVE at 72e77ca.

At merge d957c0ff, the `data/` tree has the same Git tree ID (49128b84) as the PR head 778fbd0f. The PR's diffs against main at the reviewed head 72e77ca and at 778fbd0f differ only in the controller packet list in the acquisition-record check, which took a merge from main.

**What the batch added**
- 13 `offers_line_from` offers on 3 PIC-18 distributors: ORG-000030 has 2, ORG-000059 has 7, ORG-000360 has 4.
- Their 13 own-site evidence rows and 13 archive links.
- 1 offer links a producer the Atlas holds. The other 12 carry only the producer name as quoted.

These offers change no process, materials, market or size value.

**Checks**
- **The batch's own check:** at 0b68d3c and again at 778fbd0f, `python3 -I tasks/pic18-linecards-2026-12-01/check.py` exited 0.
  - It fetched and hash-verified the 10 distinct pinned id_ captures and replayed every quote.
  - It caught 11 of 11 planted defects. These cover the Kommerling contradiction, reader verdicts, HELD coverage, line fragments, observed_date against the capture date, and the archive pin.
- **The binding gate on the PR:** it judged all 13 rows PASS (web_proof_replayed), with 0 FAIL, 0 HELD and 0 READ_REQUIRED.
- **The provenance check:** it found all 13 rows under the one label.
- **The coverage audit:** `scripts/audit_evidence_coverage.py` rejected the new claim type until #591 (merged 3d03d65f). With that fix in place, the batch passes `validate`.

## What this audit is not

It covers the 13 merged offers and their pinned captures. It does not cover:
- whether each card still says the same thing today;
- the 60 hold entries in HELD.csv in the task folder (59 distinct distributor–producer pairs: 56 held whole, and 3 entries that hold single lines of admitted pairs);
- the reviewers' open FOLLOW-UPs on PR #589, which are on the PR and the board.
