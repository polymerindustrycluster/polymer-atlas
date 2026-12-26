# Owner-Ruling Battery Pack — 2026-12-25

Built by: Antigravity (Google)
Branch: `agent/antigravity/owner-battery-2026-12-25`
First user: the repo owner, deciding four queued architecture, rollout, and release rulings (`AGENTS.md` §2 rule 9). Check use on 2027-01-25.

> **Reply format:** Answer each item with a letter (e.g., `B1: A, B2: A, B3: A, B4: A`, or `"All A"`). No code, schema, or data rule changes until you rule; approved items land in dedicated follow-up PRs.

---

## Summary Table

| Item | Question | Recommended | Projected LLM Spend | Cheaper / Zero-Token Path |
|---|---|---|---|---|
| **B1** | Decouple V-66 Wayback Save Page Now from PR merge? | **A** — Immutable SHA-256 capture store at merge + async Wayback daemon mirror | $0 (CI/script change) | PR #735 pre-seeding already clears 252 waiting URLs (436 facts) at $0 |
| **B2** | Authorize National OSHA Form 300A Wave-1 across the thinnest major polymer states? | **A** — Pilot 1 state (MI or IN), then roll out remaining 11 states <25% QCEW 326 ratio | $0 extraction (deterministic filings); 1 Codex mechanical review / ≤1,000-row PR | Single-state pilot first before scaling |
| **B3** | Authorize the 3-step Lab Finder scale-up (`337` → `~850+` live offerings) from PR #736? | **A** — Step 1 (7 blank websites) + Step 2 (top 10 commercial labs, +245 offers) + Step 3 (top ~40 non-spec ASTM/ISO methods + Batch API Rule-2 pass) | ~$0.10–$0.25 total via Batch API (`gemini-2.5-flash` / `gpt-4o-mini`) for 102 `not_stated` rows; $0 for Steps 1–2 | Run Steps 1 & 2 only ($0 LLM tokens, +344 offers) |
| **B4** | Release cadence after 32 post-`v2026.12.20` PRs & ISO-2 `hq_country` validator guard? | **A** — Cut `v2026.12.31` after current PR wave merges + add non-baselined ISO-2 `hq_country` check in `validate.py` (after PR #739 lands) | $0 | Cut release immediately without waiting for open PRs |

---

## Item B1 — V-66 Archive-at-Capture: Decouple Wayback Save Page Now from PR Merge

### Evidence & Bottleneck
- Under `docs/SCHEMA.md` §4.22 (V-66, v1.17), every new URL-citing evidence row above `EVD-400501` requires a Wayback Machine row in `data/archive_links.csv` in the same PR.
- On `main` (`0321576`), `tasks/archive-kit-2026-12-25/waiting/` holds **11 waiting lists** totaling **4,883 verified fact-URL rows across 2,718 unique URLs** (processes 566, materials 797, markets 1,252, certifications 199, websites 4, owners 271, founding years 719, researchers 731, company fixes 91, new-source plants 199, websites every state 54) that are **already extracted and reviewed**, blocked solely by Internet Archive Save Page Now rate limits and transient 429/5xx walls.
- PR #735 (`archive-kit-reuse-and-daemon-2026-12-25`) mitigates this by pre-seeding from existing `data/archive_links.csv` rows via `same_page()` (immediately clearing **252 waiting URLs / 436 facts**) and adding unattended `--daemon` retry mode. Even with that fix, ~2,466 waiting URLs remain gated on external third-party availability — and national backfill (14,375 QCEW NAICS 326 establishments) will multiply that queue by 5–10×.
- Meanwhile, `scripts/check_evidence_binding.py` already enforces deterministic byte/offset replay against immutable captured text (`tasks/<folder>/BINDING_PROOF.csv` + `INPUTS.sha256`).

### Options
- **(A) Recommended — Immutable SHA-256 capture store at merge + async Wayback mirror:** Amend `docs/SCHEMA.md` §4.22 (V-66) so a PR may merge when each URL-citing evidence row carries either (i) a verified `data/archive_links.csv` Wayback row **or** (ii) a checksummed capture entry in the shared capture store referenced in `tasks/<folder>/INPUTS.sha256` and replayed by `BINDING_PROOF.csv`. Run `archive-kit --daemon` asynchronously post-merge to backfill `data/archive_links.csv` on a rolling schedule, tracking unmirrored URLs in `scripts/nightly_watch.py`.
- **(B) Keep synchronous Wayback mandatory at PR merge:** Keep V-66 unchanged and rely on PR #735's `archive-kit --daemon` running on the owner's machine to clear the 2,466 remaining URLs and future queues before PRs can merge.
- **(C) Narrow exemption for `value_basis` re-reads only:** Allow existing already-captured `site_corpus` pages (`659` ready `value_basis` claims in PR #737) to land without new Wayback saves, while keeping synchronous V-66 for new web discovery batches.

---

## Item B2 — National OSHA Form 300A Wave-1 Rollout (12 Major Polymer States Under 25% QCEW Ratio)

### Evidence & Baseline (`main` `0321576` vs BLS QCEW 2024 Private NAICS 326)
- The national backfill freeze outside PIC-18 was lifted on 2026-12-24 (`DECISIONS.md`).
- Across the United States, canonical `data/sites_*.csv` holds **3,097 active tier A–C site rows with `naics_primary` starting `326`** against **14,375 private BLS QCEW 2024 NAICS 326 establishments** (**21.5%** count ratio; *note per `AGENTS.md` §7: count ratios are not matched-facility coverage*).
- While Ohio (**792 / 917 = 86.4%**) and Pennsylvania (**395 / 644 = 61.3%**) are deeply covered, **12 major polymer states** (`≥400` QCEW 2024 NAICS 326 establishments) sit below 25%:

| State | Atlas Active A–C `326*` Sites | QCEW 2024 Private `326` Estabs | Count Ratio | Atlas Active A–C Sites (All NAICS) |
|---|---:|---:|---:|---:|
| **CA** | 75 | 1,284 | 5.8% | 192 |
| **FL** | 50 | 828 | 6.0% | 115 |
| **IL** | 68 | 806 | 8.4% | 197 |
| **TX** | 107 | 971 | 11.0% | 396 |
| **SC** | 51 | 445 | 11.5% | 125 |
| **NY** | 50 | 424 | 11.8% | 111 |
| **GA** | 75 | 538 | 13.9% | 181 |
| **MI** | 121 | 780 | 15.5% | 258 |
| **TN** | 69 | 417 | 16.5% | 128 |
| **WI** | 87 | 453 | 19.2% | 172 |
| **NC** | 103 | 455 | 22.6% | 220 |
| **IN** | 128 | 514 | 24.9% | 228 |

- Existing deterministic tooling (`scripts/build_osha_ita.py`) plus open PR #731 (*"Let a new plant or company rest on its OSHA filing"*) allows new NAICS `326*` / `3252*` plants and parent orgs to enter directly from official bulk OSHA ITA Form 300A filings — **zero Wayback dependency (named federal filing, V-66 exempt)** and **$0 LLM extraction cost**.
- **Projected token spend (`AGENTS.md` §2a rule 8a):** **$0** for deterministic Python packet generation (`scripts/build_osha_ita.py` + `scripts/atlas.py dedupe-check`). Review spend is **1 Codex review per ≤1,000-evidence-row PR** (~50k–150k input tokens / ~$0.25–$0.75 per state PR) if PR #731 lands as a scripted rule, or 2-family review if manual dedupe judgment is needed (~2×). Cheaper alternative: pilot **1 state** first (e.g., **MI** or **IN**, adjacent to OH/PA) to measure false-duplicate and contractor-guard rates before running all 12 states.

### Options
- **(A) Recommended — 1-state pilot (MI or IN), then Wave-1 across all 12 states:** Wait for PR #731 to merge, run a 1-state deterministic OSHA Form 300A pilot packet (`≤1,000` evidence rows) with planted-defect checks and audit it before scaling to the remaining 11 states in 1-state PR chunks.
- **(B) Great Lakes corridor only (MI, IN, IL, WI):** Restrict Wave-1 national plant creation to the 4 Great Lakes states bordering OH/PA first, deferring CA/TX/FL/Southeast until Great Lakes coverage exceeds 50%.
- **(C) Enrichment-only on existing national sites:** Hold new national plant creation and only run zero-token enrichment on the 4,972 active non-OH sites already in `data/sites_*.csv`.

---

## Item B3 — Lab Finder 3-Step Scale-Up (`337` → `~850+` Live Test Offerings, Using PR #736 Packet)

### Evidence (`tasks/lab-finder-unlock-2026-12-25/` in PR #736)
On `main` (`0321576`), `data/lab_test_offerings.csv` holds **337 live offerings** across **491 `test_methods`** and **16 live `lab_accreditations`**. PR #736's deterministic audit of the existing December 24–25 testing-lab research packets (`tasks/lab-finder-review-2026-12-24/` and `tasks/lab-offers-2026-12-25/`) identified four concrete, gated unlocks:

1. **7 blank host websites (`blank_website_hosts.csv`):** 7 already-held Atlas organizations lack a `website` value, blocking **99 already-parsed test offerings** (including 18 held `fee_for_service` rows). *(Note: 6 of the 7 hosts are outside Ohio, so filling their websites also benefits from open PR #726 `"websites-every-state"`.)*
2. **39 missing-org commercial & academic labs (`missing_org_labs.csv`):** Every one of the 39 cleared `scripts/atlas.py dedupe-check` with `0` hits (`CLEAR_CREATE`). **33 of the 39** immediately unlock **470 method-matched offerings** (**302 `fee_for_service`**); just the **top 10 commercial `fee_for_service` labs** unlock **245 offerings**.
3. **102 clean `not_stated` access-mode offers (`not_stated_rule2_queue.csv`):** Offers whose lab page lacked an explicit `fee_for_service` label (excluding 43 explicitly held rows), ready for a stateless Rule-2 check via `scripts/batch_enrich.py` (PR #734) on saved captures.
4. **615 missing method codes (`missing_methods_triage.csv`):** Blocking **854 parsed offers** (only 6 are material specs to exclude; the top ~40 genuine non-spec test methods — e.g., `ASTM E831`, `ASTM D3039`, `ASTM D732`, `ASTM D2990`, `ASTM D7028`, `ASTM D2344`, `ASTM D4440` — unlock a large share of commercial polymer testing pages).

- **Projected token spend (`AGENTS.md` §2a rule 8a):**
  - Steps 1 & 2 (blank websites + creating Ring 3 orgs + adding top ~40 test methods from saved captures): **$0 LLM extraction** (deterministic from existing PR #736 CSVs + own-site `BINDING_PROOF.csv` replay; review spend = standard 2-family `data/` review on small PRs).
  - Step 3 (Rule-2 `access_mode` classification on 102 `not_stated` rows via `scripts/batch_enrich.py` Batch API): ~150k input + ~15k output tokens = **~$0.05 on `gemini-2.5-flash` Batch API** or **~$0.02 on `gpt-4o-mini` Batch API** (vs ~$1.50+ in interactive agent sessions).

### Options
- **(A) Recommended — Execute all 3 steps in sequence (small, single-purpose PRs):**
  1. Fill the 7 blank host websites (after PR #726 lands) and land the 99 unblocked offerings.
  2. Create Ring 3 orgs for the **top 10 commercial `fee_for_service` labs** first (+245 offerings), verify quality, then expand to the remaining 23 `CLEAR_CREATE` labs.
  3. Add the **top ~40 non-spec ASTM/ISO test methods** to `data/test_methods.csv` and run the $0.05 Batch API Rule-2 pass on the 102 clean `not_stated` rows.
- **(B) Zero-LLM-token subset only (Steps 1 & 2):** Fill the 7 websites and create the top 10 commercial labs (+344 offerings, $0 LLM extraction), deferring new `test_methods.csv` entries and the 102 `not_stated` Rule-2 pass.
- **(C) Ohio-only Lab Finder focus:** Only admit Ohio hosts from the PR #736 queues and keep non-Ohio labs as leads.

---

## Item B4 — Dated Release Timing & `hq_country` ISO-2 Validator Guard

### Evidence
1. **Release staleness:** The latest GitHub Release is **`v2026.12.20`** (2026-12-20). Since then, **32 PRs** have merged to `main` — adding **3,171 equipment rows** (599 OH + 2,572 national), **144 Lab Finder test offerings**, **818 OSHA plant size bands**, **167 site activity dates**, **204 Census counties**, **103 OH streets**, and **330 trade show rows**, plus lifting the national backfill freeze. Another wave of ~15 open PRs (#718–#740) is in review right now.
2. **`hq_country` ISO 3166-1 alpha-2 guard (`IDEA B-10`):** `sites_*.csv` `country` is already 100% ISO alpha-2 (`US`, `CA`, `GB`), and `docs/SCHEMA.md` §4.5 (v1.6.4) documents ISO alpha-2 there. PR #739 mechanically normalizes the last **101** non-ISO-2 `hq_country` cells across 29 `organizations_*.csv` shards (`USA` 53, `United States` 45, `Germany` 1, `India` 1, `Netherlands` 1; 177 blank rows untouched). Today `scripts/validate.py` V-57 only checks that non-USPS `hq_state` has a non-empty `hq_country`; without a validator check, future PRs can reintroduce `"USA"` or `"United States"`. Per `AGENTS.md` §2 rule 9, adding a new validator check + §4.4 schema note requires an owner ruling.

### Options
- **(A) Recommended — Cut `v2026.12.31` after the Dec 25 PR wave lands + add non-baselined ISO-2 `hq_country` check:** Merge the current open PR wave (#718–#740, incl. `hq_country` cleanup #739 and site correction links #738), add a non-baselined `hq_country` ISO 3166-1 alpha-2 check to `scripts/validate.py` (allowing blank or 2-letter uppercase ISO alpha-2) + dated note in `docs/SCHEMA.md` §4.4, and cut GitHub Release **`v2026.12.31`** via `scripts/export_release.py` (with 30-day non-use review on `2027-01-31`).
- **(B) Cut `v2026.12.26` immediately from current `main` (`0321576`), skip validator rule:** Ship the 32 already-merged PRs to public downloaders today without waiting for the open PR wave, and leave `hq_country` ISO-2 as convention only (no `validate.py` rule).
- **(C) Wait on release until OSHA Wave-1 (Item B2) and Lab Finder scale-up (Item B3) land:** Hold the next GitHub Release for a larger January milestone (`v2027.01.15`), while still adding the ISO-2 `hq_country` validator check after PR #739 merges.
