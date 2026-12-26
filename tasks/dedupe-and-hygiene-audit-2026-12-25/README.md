# Structural Dedupe & Data Hygiene Audit Packet — 2026-12-25

Built by: Antigravity (Google)
Branch: `agent/antigravity/dedupe-and-hygiene-audit-packet-2026-12-25`
First user: the integrator of record and reviewers prioritizing dedupe, mechanical hygiene, and residual-shard verification passes. Check use on 2027-01-25.

## Scope & Zero `data/` Edits

Read-only deterministic audit across all **5,026 organization rows** (`data/organizations_*.csv`) and **7,196 site rows** (`data/sites_*.csv`) on `main` (`0321576`) using `scripts/atlas.py`'s canonical `street_key()` and `domain_key()` normalizers. Modifies **zero** files under `data/`; every queue is strictly a review/lead packet.

## Generated Queues (`SUMMARY.json`)

| File | Unit & Filter | Count | Next Action |
|---|---|---:|---|
| `same_org_duplicate_sites.csv` | active site clusters with identical `org_id` + `street_key` + `city` + `state` | **1** (`ORG-000360` H.B. Chemical: `SITE-000385` & `SITE-004436`, Twinsburg OH) | Verify & tombstone duplicate site in a single-purpose dedupe PR |
| `cross_org_shared_addresses.csv` | active site clusters at identical `street_key` + `city` + `state` across `>=2` `org_id`s | **40** (**37** `unlinked_review_lead`, **3** `linked_parent_group`) | Triage co-located tenants vs unmerged acquisitions/splits |
| `shared_domain_active_orgs.csv` | non-platform website domains shared by `>=2` active orgs (`atlas.domain_key`) | **56** (**30** `unlinked_split_lead`, **26** `linked_parent_child`) | Verify whether unlinked pairs belong under one parent (`AGENTS.md` §3 step 1) |
| `site_vocab_whitespace.csv` | `sites_*.csv` rows with leading/trailing whitespace in `processes`, `materials`, or `markets_served` | **13** cells (`8` `materials`, `5` `processes`) | Pure mechanical trim PR (eligible for 1 Codex review) |
| `non_http_and_placeholder_websites.csv` | `organizations_*.csv` rows with non-`http(s)` `website` values | **198** (**16** literal `none_found`, **182** bare domains without scheme) | Review clearing `none_found` placeholders and normalizing bare domains under §4.4 website rules |
| `residual_us_single_state_leads.csv` | `organizations_US.csv` residual rows (`270` total) whose held sites all sit in 1 US state | **250** leads | **LEAD_ONLY:** verify HQ via primary source before moving shard (`SCHEMA.md` Appendix C §3 forbids inferring HQ from site state) |

Also noted from `scripts/validate.py` on `main` (`0321576`): **1** stale grandfathered `V-68` entry (`organizations:ORG-002056:e40df5bc`) already passes and can be pruned from `scripts/validate_debt_baseline.json` in a future cleanup pass.

## Replay & Planted-Defect Verification

```bash
python3 tasks/dedupe-and-hygiene-audit-2026-12-25/check.py
python3 tasks/dedupe-and-hygiene-audit-2026-12-25/check.py --self-test
```
