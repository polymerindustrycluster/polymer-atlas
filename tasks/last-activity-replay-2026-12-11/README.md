# Site activity replay, 2026-12-11

## Pass journal

ATLAS-34, integrator `atlas-1211-activity`, base
`3dc405711b7e41acd178f382180931398faab641`. Scope is the two fields in
[SCHEMA §4.5](../../docs/SCHEMA.md) for the 13 PIC-18 sites in
[DELTA.csv](DELTA.csv). No evidence, tier, status or street changes.

The [2026-11-22 street rule](../last-activity-street-leg-2026-11-22/README.md)
requires a tier-A match at the site's current street. The stored pairs
still matched the streets at `393c3895` (PR #463) for all 7,196 sites.
The same matcher and OSHA extracts on current streets gave 13 different
pairs. Seven affected sites gained a street, four changed streets and
two lost their streets. V-5 checks the pair's shape and allows a stale
pair. The new unit test replays every current site, including blank pairs.

Before writing, the original check reported 13 mismatches plus two street
failures on the same withdrawals. The new test also failed on 13 sites.
The integrator backed up `sites_OH.csv` privately, verified the delta on a
copy, then ran the canonical writer with its default inputs. It wrote only
Ohio. A second run made no writes.

- Ten PIC-18 sites gained dates. SITE-000336 advanced from a 2015 inspection
  to the 2025 ITA filing year.
- SITE-001416 and SITE-001725 have blank streets. Both lost their 2025 ITA
  pairs. A blank means no qualifying dated witness. Operating status stays
  unchanged. ITA dates mark the filing year's end and do not establish
  activity on December 31.
- Dated sites rose from 295 to 303 of 1,136 PIC-18 sites (Ohio, all tiers
  and statuses, `regions.PIC18`) and from 2,632 to 2,640 of 7,196 sites
  across all 50 shards. Of the 13 changed sites, five are tier A, six B
  and two C. The extract's match tier and the site's verification tier
  are separate.

## Replay

Run from the repo root at this pass with the base commit available.
[INPUTS.sha256](INPUTS.sha256) covers the 50 **pre-pass** site shards and
both held OSHA extracts. The packet check reads the old Ohio bytes from
Git and checks the other 51 inputs in place. It compares the exact changes
against the delta and restores both withdrawn pairs in a temporary copy.
The same read-only test must report just those two stale pairs.

```sh
python3 tasks/last-activity-replay-2026-12-11/check.py
python3 tasks/last-activity-street-leg-2026-11-22/check.py --base 3dc405711b7e41acd178f382180931398faab641
python3 -m unittest scripts/test_derive_last_activity.py scripts/test_matching.py
python3 scripts/validate.py
python3 scripts/check_row_loss.py --base 3dc405711b7e41acd178f382180931398faab641
```

All five commands passed. The original check also caught its independent
SITE-000001 plant. The targeted suite ran 23 tests. For a later tree, use
`python3 -m unittest scripts/test_derive_last_activity.py` to check current
data. The integrator's refresh command is `python3 scripts/derive_last_activity.py`.
