# Zero-Token Enrichment Queue Builder

Built by: Antigravity (Google)
Branch: `agent/antigravity/zero-token-enrichment-queues-2026-12-25`
First user: any contributor or orchestrator picking the next high-ROI zero-token or cheap-batch pass. Check use on 2027-01-25.

**Tooling only — zero edits under `data/`.**

## What `scripts/build_enrichment_queues.py` builds

Writes deterministic, ready-to-run queues to `--out-dir` (default `build/enrichment-queues/`, git-ignored) or prints JSON metrics with `--summary-only`:

1. **`value_basis_ready_waiting.csv`** (`archive-kit` `COLS`) + **`value_basis_ready_detail.csv`** + **`value_basis_multisite_review.csv`**:
   - **622** clean `replay=ready` claims (`362` unique URLs; **218** org-level matches + **404** single-active-site matches) from the Dec 24–25 website packets matching `not_yet_checked` rows in `data/value_basis.csv` (`8,897` total). **261** of those claims already have a fresh (`<670d`) capture in `data/archive_links.csv` and can replay immediately via `capture.py --look-only` before a low-cost cross-family verification pass.
   - **37** company-level claims (`25` unique orgs, `31` unique URLs, `2` with fresh archive) that matched only a site-level `not_yet_checked` row in an org with 2+ active sites are held back in `value_basis_multisite_review.csv` (`match_scope=multisite_site_only`) so `value_basis_ready_waiting.csv` never treats a company-wide quote as resolving a specific plant in a multi-site org (`3` URLs appear in both lists; `390` unique URLs total across `659` claims).
2. **`prearchived_changes_waiting.csv`** (`archive-kit` `COLS`) + **`prearchived_changes_detail.csv`**:
   - **198** net-new (`in_atlas=no`, empty Atlas field, passing R12 cert edition, own-domain, clean-quote, and `wrong_records` checks) `replay=changes` claims across **99** unique URLs whose pages **already** have a fresh capture in `data/archive_links.csv` (`80` markets, `58` processes, `40` materials, `20` edition-verified certifications).
   - Run directly with `python3 tasks/archive-kit-2026-12-25/capture.py --look-only build/enrichment-queues/prearchived_changes_waiting.csv` (needs zero Archive.org API keys).
3. **`rest_ohio_frs_streets_queue.csv`**:
   - **380** active tier A–C Rest-of-Ohio sites missing `street_address`, triaged by join route: `53` `1_site_frs_direct` (direct site-level EPA FRS IDs), `55` `2_org_registry_lead` (org-level FRS/TRI/UEI), `213` `3_org_website_only`, `59` `4_external_discovery`.
4. **`liveness_staleness_queue.csv`**:
   - **4,842** active tier A–C organizations partitioned into 12 contiguous monthly blocks (`((idx - 1) * 12 // n_orgs) + 1`): `404` orgs in Month 1 (all `1_PIC18`, oldest `last_verified` first, IDEA C-01). All `905` PIC-18 orgs sit in Months 1–3 (`404`, `403`, `98`).

## Usage & verification

```bash
python3 scripts/build_enrichment_queues.py --summary-only
python3 scripts/build_enrichment_queues.py --out-dir build/enrichment-queues
python3 -m unittest -v scripts/test_build_enrichment_queues.py
```
