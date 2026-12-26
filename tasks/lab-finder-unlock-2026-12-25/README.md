# Lab Finder Unlock Packet (from `testing-labs-2026-12-25`)

Built by: Antigravity (Google)
Branch: `agent/antigravity/lab-finder-unlock-packet-2026-12-25`
First user: PIC staff or a manufacturer searching Lab Finder for commercial and university polymer tests. Check use on 2027-01-25.

**Review packet only — zero edits under `data/`.**

PR #717 already processed the `150` `fee_for_service` method-matched offers on existing Atlas hosts (`98` landed as `LTO-000240..000337`, `52` held). This deterministic packet structures the remaining **2,093** OpenAI-confirmed offers from `tasks/testing-labs-2026-12-25/offers.csv` (`2,243` total confirmed offers) into four concrete, dedupe-checked unlock workstreams.

## Summary counts (reproduced by `build.py` / `check.py`)

| Workstream file | Rows | What it unlocks |
|---|---:|---|
| `missing_org_labs.csv` | **39** labs (`39` `CLEAR_CREATE`, `0` near-match collisions across all 5 `atlas.py dedupe()` steps) | Adding `33` labs unlocks **470** method-matched offers immediately (**302** `fee_for_service`), and **1,336** total confirmed offers once methods are mapped. |
| `blank_website_hosts.csv` | **7** existing Atlas hosts (6 universities in `ecosystem.csv` + `ORG-003723` Troy Polymers) | Filling 7 blank `website` cells unblocks **99** confirmed offers currently failing V-71 `own_page` (`18` `fee_for_service` + `19` `not_stated` method-matched + `62` unmapped). |
| `not_stated_rule2_queue.csv` | **102** confirmed `not_stated` offers (`43` others held in `not_stated_held.csv`) | All 102 mechanically pass V-71 (`own_page`, `url_problem`, formatting, non-duplicate) and exclude the README's weakest-evidence labs (Aspen Research 23, PolyInsight 1); ready for SCHEMA §4.25 Rule 2 reading. |
| `missing_methods_triage.csv` | **615** distinct normalized standard codes (`6` flagged as material specs, not tests) | Covers **854** confirmed coded offers, ranked by frequency (top: `ASTM E831` 10, `ASTM D3039` 8, `ASTM D732` 8, `ASTM D2990` 7, `ASTM D7028` 7, `ASTM D2344` 6, `ASTM D4440` 6). |

## Recommended landing sequence (highest ROI first)

1. **7 blank-website fixes (`blank_website_hosts.csv`):** Fastest unlock — 6 major universities (`ORG-001284` OSU, `ORG-001314` UC, `ORG-001315` UDayton, `ORG-001316` UToledo, `ORG-001318` Walsh, `ORG-002780` Penn College) plus `ORG-003723` Troy Polymers immediately unblock 99 offers (18 already-confirmed `fee_for_service` offers from PR #717's held set).
2. **Top `1_HIGH_FFS` missing commercial labs (`missing_org_labs.csv`):** Creating Ring 3 org records (with own-site existence/scope evidence + Wayback captures) for the top 10 `fee_for_service` commercial labs (`Applus+ DatapointLabs`, `Assured Testing`, `CRT Labs`, `Cambridge Polymer Group`, `DDL`, `WMT&R`, `TRI Environmental`, `IMR Test Labs`, `Jordi Labs`, `VTEC`) unlocks **245** `fee_for_service` method-matched offers in one shot.
3. **Top missing ASTM/ISO test methods (`missing_methods_triage.csv`):** Adding the top ~40 non-spec codes (all appearing at ≥3 labs) unlocks ~170+ additional offers immediately.
4. **SCHEMA §4.25 Rule 2 blind reading on `not_stated_rule2_queue.csv` (`102` rows):** Run via `scripts/batch_enrich.py` or two-family read to separate true customer test offers from equipment/capability lists.

## Verification

```bash
python3 tasks/lab-finder-unlock-2026-12-25/build.py
python3 tasks/lab-finder-unlock-2026-12-25/check.py
python3 tasks/lab-finder-unlock-2026-12-25/check.py --self-test
```
