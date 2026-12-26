# Polymer Workforce Supply vs. Demand Brief (`D-08`), Federal Cluster Anchors Audit (`D-10`), & Circularity / OCS Scout (`D-04` / `A-07`)

- **Branch:** `agent/antigravity/workforce-brief-anchors-circularity-2026-12-26`
- **Date:** `2026-12-26`
- **Scope:** Read-only generator, reproducible review brief, source scout, and audit packet (**0 changes under `data/`**).

## Deliverables

1. **Polymer Workforce Supply vs. Demand Brief (`IDEA D-08`):**
   - `scripts/build_workforce_brief.py` & `scripts/test_workforce_brief.py` (`5/5` tests passing, including Ohio researcher/ORCID totals, blank-as-unknown completions, IPEDS 2023 state rates, and fail-closed missing file/column checks).
   - `docs/reviews/POLYMER_WORKFORCE_BRIEF_2026-12-26.md` joining BLS QCEW 2023–2024 NAICS 326 county/state demand & wages (`22,696` published PIC-18 employment excl. 2 suppressed counties), BLS/FRED 2026-09 macro wages (`$31.9/hr` all employees, `$26.4/hr` production), `data/programs.csv` (`251` active records: `119` degree, `66` center, `37` certificate, `13` training, `9` lab_facility, `4` course, `3` apprenticeship; `40` of `251` reporting `latest_completions`, `211` blank/unknown), `data/ipeds_completions.csv` + `data/ipeds_institutions.csv` (`4,378` awards in `2023`, `0` unmapped), and `data/people.csv` + `data/people_identifiers.csv` (`1,614` researchers; `160` in Ohio via `institution_org_id` join; `816` linked ORCID records).
2. **Federal Cluster Anchors Audit (`IDEA D-10`):**
   - [`federal_anchors_audit.csv`](federal_anchors_audit.csv): `29` Manufacturing USA, EDA Tech Hub, NIST MEP, and circularity anchors (`13` already held in `data/ecosystem.csv`, `12` `UNVERIFIED_CANDIDATE_LEAD` entries with no saved captures yet, plus `4` holds including the 2026 Ohio MEP transition for TechSolve & FASTLANE).
3. **Circularity Layer Baseline (`IDEA D-04`) & Operation Clean Sweep Scout (`IDEA A-07`):**
   - [`circularity_baseline_sites.csv`](circularity_baseline_sites.csv): `140` active tier A–C Atlas sites matching circularity terms in `processes`, `materials`, or `site_type` (`92` actual recycling/regrind/pyrolysis/recovery/pelletizing sites + `48` recycled-content-only sites; `49` additional `notes`-only matches excluded).
   - [`ocs_and_circularity_scout.md`](ocs_and_circularity_scout.md): Bounded route & terms scout for `opcleansweep.org/what-is-ocs/member-directory/` (`HOLD_PENDING_TERMS_CHECK` after HTTP 403 on `plasticsindustry.org/terms-of-use/` per `AGENTS.md §2 rule 8 & §5`; participant names omitted until terms are read).
4. **Offline Verifier:** [`check.py`](check.py) (rebuilds the full 140-row circularity set from `data/sites_*.csv`; `--self-test` covers 5 planted defects including 130-of-140 row truncation, added bogus row, and altered row field).

## Verification

```bash
python3 scripts/test_workforce_brief.py
python3 tasks/federal-anchors-and-circularity-2026-12-26/check.py --self-test
python3 scripts/validate.py
python3 scripts/check_row_loss.py --base main
```
