# Lab Finder Unlock Packet (from `testing-labs-2026-12-25`)

Built by: Antigravity (Google)
Branch: `agent/antigravity/lab-finder-unlock-packet-2026-12-25`
First user: PIC staff or a manufacturer searching Lab Finder for commercial and university polymer tests. Check use on 2027-01-25.

**Review packet only — zero edits under `data/`. All rows below are candidates, not admitted offerings.**

PR #717 already processed the `150` `fee_for_service` method-matched offers on existing Atlas hosts (`98` landed as `LTO-000240..000337`, `52` held). This deterministic packet structures the remaining **2,093** OpenAI-confirmed offers from `tasks/testing-labs-2026-12-25/offers.csv` (`2,243` total confirmed offers) into four dedupe-checked review workstreams plus an explicit `own_page` failure file.

## Summary counts (reproduced by `build.py` / `check.py`)

| Workstream file | Rows | Candidate scope and holds |
|---|---:|---|
| `missing_org_labs.csv` | **39** labs (`36` `CLEAR_CREATE`, `3` `INCOMPLETE_DEDUPE`, `0` near-match collisions across completed `atlas.py dedupe()` steps) | `LAB-001`, `LAB-008`, and `LAB-087` have blank street addresses, so canonical `atlas.dedupe()` skips step 3; they are flagged `INCOMPLETE_DEDUPE`, never `CLEAR_CREATE`. Across **470** confirmed method-matched offers (**302** `fee_for_service`), **34** fail `lab_finder.own_page` against listed websites (`26` `LAB-009`, `8` `LAB-086`; all `fee_for_service`). The remaining **436** own-page-passing candidates split into **389** on `CLEAR_CREATE` non-weak labs (`268` `fee_for_service`, `121` `not_stated`), **33** on `INCOMPLETE_DEDUPE` labs (`LAB-001` 32, `LAB-008` 1), and **14** on weak-evidence labs (`LAB-073` 13, `LAB-085` 1). Total confirmed offers across all 39 labs: **1,336** (`90` fail `own_page`: `67` `LAB-009`, `23` `LAB-086`). |
| `missing_org_own_page_failures.csv` | **34** offers | Method-matched missing-org offers that fail `lab_finder.own_page` against the lab's listed website (`26` `LAB-009` Google Sites `/index` path mismatch, `8` `LAB-086` `akinainc.com` vs `akinalytics.com`). Separated from usable candidates with zero drops. |
| `blank_website_hosts.csv` | **7** existing Atlas hosts (6 universities in `ecosystem.csv` + `ORG-003723` Troy Polymers) | Candidate fixes: filling 7 blank `website` cells removes the blank-website V-71 blocker on **99** confirmed offers (`18` `fee_for_service` + `19` `not_stated` method-matched + `62` unmapped). |
| `not_stated_rule2_queue.csv` | **102** confirmed `not_stated` offers (`43` held in `not_stated_held.csv`) | Reconciles all **145** confirmed `not_stated` method-matched offers on existing Atlas hosts (`102 + 43 = 145`, zero dropped, zero admitted). All 102 mechanically pass V-71 (`own_page`, `url_problem`, formatting, non-duplicate) and exclude the README's weakest-evidence labs (Aspen Research 23, PolyInsight 1); ready for SCHEMA §4.25 Rule 2 reading. |
| `missing_methods_triage.csv` | **615** distinct normalized standard codes (`6` flagged as material specs, not tests) | Covers **854** confirmed coded offers, ranked by frequency and split by host and `own_page` status (top: `ASTM E831` 10, `ASTM D3039` 8, `ASTM D732` 8, `ASTM D2990` 7, `ASTM D7028` 7, `ASTM D2344` 6, `ASTM D4440` 6). |

## Recommended landing sequence (candidates and remaining SCHEMA §4.25 requirements)

1. **7 blank-website candidate fixes (`blank_website_hosts.csv`):** Filling verified `website` cells for 6 universities (`ORG-001284` OSU, `ORG-001314` UC, `ORG-001315` UDayton, `ORG-001316` UToledo, `ORG-001318` Walsh, `ORG-002780` Penn College) and `ORG-003723` Troy Polymers clears the blank-website V-71 blocker on 99 confirmed candidate offers (`18` matched `fee_for_service`, `19` matched `not_stated`, `62` unmapped). Remaining requirements: verify websites with own-site evidence, run binding and review, complete Rule 2 reading for `not_stated` offers, and add method rows for unmapped codes.
2. **Top 10 named `1_HIGH_FFS` commercial labs (`missing_org_labs.csv`):** `Applus+ DatapointLabs` (35), `Assured Testing` (35), `CRT Labs` (26), `Cambridge Polymer Group` (29), `DDL` (29), `WMT&R` (25), `TRI Environmental` (17), `IMR Test Labs` (17), `Jordi Labs` (14), and `VTEC` (14) hold **241** `fee_for_service` method-matched candidate offers (`LAB-003` SGS Polymer Solutions adds `5` `fee_for_service` and `22` `not_stated` matched candidate offers). Remaining requirements per SCHEMA §4.25: Ring 3 org creation with complete 5-step dedupe, ID allocation, own-site existence and HQ evidence, Wayback captures, offer-level binding proofs, and independent review.
3. **First 40 non-spec missing test methods (`missing_methods_triage.csv`):** These 40 codes cover **173** confirmed coded offers — **50** on existing Atlas hosts (`49` pass `own_page` against the host's listed website, `1` is blocked on a blank host website; `6` `fee_for_service`, `44` `not_stated`) and **123** still lack a host (`90` `fee_for_service`, `33` `not_stated`). Adding method rows alone admits zero offers. Remaining requirements per SCHEMA §4.25: verify and add method rows, create missing host org records (with complete dedupe and evidence) for the 123 unhosted offers, fill the blank host website, run own-site evidence binding and review, and complete Rule 2 reading on `not_stated` offers.
4. **SCHEMA §4.25 Rule 2 blind reading on `not_stated_rule2_queue.csv` (`102` rows):** Run via `scripts/batch_enrich.py` or a two-family read to separate true customer test offers from equipment or capability lists.

## Verification

```bash
python3 tasks/lab-finder-unlock-2026-12-25/build.py
python3 tasks/lab-finder-unlock-2026-12-25/check.py
python3 tasks/lab-finder-unlock-2026-12-25/check.py --self-test
```
