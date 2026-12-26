# PIC Member-Recruitment Prospecting Engine (`IDEA E-06`) & Supplier/Lab RFQ Matcher (`IDEA E-05`)

- **Branch:** `agent/antigravity/prospect-engine-and-rfq-matcher-2026-12-26`
- **Date:** 2026-12-26
- **Scope:** Tooling + reproducible review brief + tests only (**0 changes under `data/`**).

## Deliverables

1. **`scripts/build_prospect_list.py` (`IDEA E-06`):**
   - Strictly read-only on `data/`, zero PII (`AGENTS.md §6`), respects the `§5.1` membership publish boundary (`data/members.csv` is the canonical membership ledger; active members are strictly excluded).
   - Scores all `750` non-member active PIC-18 organizations (`44` Tier-1 Priority Anchors, `172` Tier-2 High-Value Targets, `367` Tier-3 Core Regional, `167` Tier-4 Discovery) on a transparent 0–100 rubric (ring, canonical site size band with `unknown=0`, multi-site footprint, trade-show/lab engagement, verification tier, and public signal readiness).
   - Emits `prospects.csv`, `prospects_by_county.csv`, and `PROSPECT_BRIEF.md`.
2. **`docs/reviews/PIC18_PROSPECT_BRIEF_2026-12-26.md`:**
   - Generated snapshot from `main` (`0321576`) showing 18-county member penetration and Top 30 Tier-1 Priority Anchor prospects.
3. **`scripts/match_suppliers.py` (`IDEA E-05`):**
   - Zero-dependency CLI RFQ matcher (`suppliers` and `labs` subcommands; `--format table|json|csv`).
   - Matches active tier A–C sites by process, material, market, certification (`iso_13485`, `iatf_16949`, `as9100`, etc.), ring, county/state, size band, PIC membership, and reference-coordinate Haversine radius (`--near-akron` or `--lat/--lon --radius-miles`, explicitly labeled reference distance only per `AGENTS.md §1`).
   - Matches accredited testing labs & equipment hosts across `data/lab_test_offerings.csv`, `data/test_methods.csv`, `data/lab_accreditations.csv`, and `data/equipment.csv`.
4. **`scripts/test_prospect_and_rfq.py`:**
   - `7/7` offline unit & integration tests (member exclusion, zero-PII enforcement, unknown-band=0 scoring, radius & missing-coord handling, certification normalization, and accredited ASTM/DSC lab matching).

## Verification

```bash
python3 scripts/test_prospect_and_rfq.py
python3 scripts/validate.py
python3 scripts/check_row_loss.py --base main
```
