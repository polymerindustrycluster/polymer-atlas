# Polymer Workforce Supply vs. Demand Brief (`D-08`), Federal Cluster Anchors Audit (`D-10`), & Circularity / OCS Scout (`D-04` / `A-07`)

- **Branch:** `agent/antigravity/workforce-brief-anchors-circularity-2026-12-26`
- **Date:** `2026-12-26`
- **Scope:** Read-only generator, reproducible review brief, source scout, and audit packet (**0 changes under `data/`**).

## Deliverables

1. **Polymer Workforce Supply vs. Demand Brief (`IDEA D-08`):**
   - `scripts/build_workforce_brief.py` & `scripts/test_workforce_brief.py` (`3/3` tests passing).
   - `docs/reviews/POLYMER_WORKFORCE_BRIEF_2026-12-26.md` joining BLS QCEW 2023–2024 NAICS 326 county/state demand & wages (`22,696` published PIC-18 employment excl. 2 suppressed counties), BLS/FRED 2026-09 macro wages (`$31.90/hr` all employees, `$26.40/hr` production), `data/programs.csv` (`253` programs), `data/ipeds_completions.csv`, and `data/people.csv` (`1,614` researchers).
2. **Federal Cluster Anchors Audit (`IDEA D-10`):**
   - [`federal_anchors_audit.csv`](federal_anchors_audit.csv): `29` Manufacturing USA, EDA Tech Hub, NIST MEP, and circularity anchors (`13` already held in `data/ecosystem.csv`, `12` HTTP-200 verified missing candidates including LIFT, RAPID, CESMII, MxD, CIFT, MEP@CSCC, Catalyst Connection, MMTC, Purdue MEP, WMEP, NC State IES, and Operation Clean Sweep, plus `4` honest holds including the 2026 Ohio MEP transition for TechSolve & FASTLANE).
3. **Circularity Layer Baseline (`IDEA D-04`) & Operation Clean Sweep Scout (`IDEA A-07`):**
   - [`circularity_baseline_sites.csv`](circularity_baseline_sites.csv): `140` active tier A–C Atlas circularity sites (`64` OH, `22` PA; `80` Ring 1, `23` Ring 2, `37` Ring 3).
   - [`ocs_and_circularity_scout.md`](ocs_and_circularity_scout.md): Bounded route & terms scout for `opcleansweep.org/what-is-ocs/member-directory/` (`HOLD_PENDING_TERMS_CHECK` after HTTP 403 on `plasticsindustry.org/terms-of-use/` per `AGENTS.md §2 rule 8 & §5`).
4. **Offline Verifier:** [`check.py`](check.py) (`--self-test` with 2 planted defects).

## Verification

```bash
python3 scripts/test_workforce_brief.py
python3 tasks/federal-anchors-and-circularity-2026-12-26/check.py --self-test
python3 scripts/validate.py
python3 scripts/check_row_loss.py --base main
```
