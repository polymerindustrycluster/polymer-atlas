# Mechanical `hq_country` ISO 3166-1 alpha-2 Normalization (IDEA B-10)

Built by: Antigravity (Google)
Branch: `agent/antigravity/hq-country-iso2-cleanup-2026-12-25`
First user: any SQL/CSV consumer filtering organizations by `hq_country` (matching `sites.country`, which is already 100% ISO-2). Check use on 2027-01-25.

## Scope & rule

Mechanical spelling normalization of non-ISO-2 `hq_country` strings across `data/organizations_*.csv` (IDEA `B-10`, `docs/IDEAS_AND_RESOURCES.md`):

| Before | After (ISO 3166-1 alpha-2) | Organization rows |
|---|---|---:|
| `USA` | `US` | 53 |
| `United States` | `US` | 45 |
| `India` | `IN` | 1 |
| `Germany` | `DE` | 1 |
| `Netherlands` | `NL` | 1 |
| **Total** | | **101** (across 29 shards) |

- **Zero other columns edited:** no `status`, `verification_tier`, `last_verified`, `created_by`, or `sources` changed.
- **Zero evidence rows or registry links added.**
- **Zero shard moves:** verified via `scripts/atlas.py shard_of()` for all 101 rows.
- **Blank `hq_country` rows (`177`) untouched:** nothing guessed or backfilled.
- **Note on schema rule:** `docs/SCHEMA.md` §4.5 (v1.6.4) documents ISO 3166 alpha-2 for `sites.country`, Appendix C §2 treats `US`/`USA`/`United States` identically for shard placement, and §4.13 (L2042) states a purely mechanical formatting normalization mints no evidence rows. Adding a binding ISO-2 validator rule to `scripts/validate.py` is deferred to an owner-ruling battery item per `AGENTS.md` §2 rule 9.
- **Review tier (AGENTS.md §2a rule 4, 2026-11-24 ruling "One family for mechanical"):** pure scripted spelling rule, no reading/judgment, no evidence rows added, deterministic check with 4 planted defects -> eligible for 1 Codex review.

## Verification

```bash
python3 tasks/hq-country-iso2-2026-12-25/check.py --base origin/main
python3 tasks/hq-country-iso2-2026-12-25/check.py --base origin/main --self-test
python3 scripts/validate.py
python3 scripts/check_row_loss.py --base origin/main
```
