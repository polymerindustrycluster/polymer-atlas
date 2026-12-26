# Ohio Statewide (Non-PIC-18) Ring 1–2 Newsroom & RSS Discovery — Wave 2 (2026-12-26)

Review-only discovery packet extending the Two-Lane Company News & Signals Monitor (PR #750) across Ohio polymer processors and resin/compound manufacturers outside PIC-18 (Columbus, Cincinnati, Dayton, Toledo, Findlay, Lima, Newark, Zanesville, and surrounding corridors). Zero canonical files under `data/` are edited by this PR.

## Cohort & Disjointness
- **Target cohort:** Active organizations (`status=active`) operating active Ring 1–2 sites in Ohio counties **outside PIC-18** (`data/sites_OH.csv`), with a recorded website and blank `newsroom_feed_url`.
- **Zero overlap:** Explicitly excludes all PIC members (`data/members.csv`, covered by PR #751) and all 322 PIC-18 Wave 1 organizations (covered by PR #753).
- **Polite live sweep:** `315` unique organizations swept on `2026-12-26` using the hardened `PoliteFetcher` from PR #750 (bare-domain normalized, blocked hosts refused before network, max 4 fetches/org, bot walls recorded honestly without bypass).

## Yield Summary
- **`proposed_newsrooms.csv` (`155` verified organizations, `49.2%` yield):**
  - **`+101`** live HTTP 200 own-domain `newsroom_url` additions (never overwriting existing non-empty values).
  - **`+114`** live HTTP 200 `A11-047 ok` RSS/Atom feed additions — lifting non-PIC-18 Ohio RSS coverage **3.07×** (from `55` to `169`).
  - Hand-audited URL quality: pruned 3 non-newsroom URLs (`/en/media/exhibitions-and-events`, `/faq.html`, `/our-shop/`) into `triage_held.csv`.
  - Flagged dedupe lead: `ORG-000764` and `ORG-001091` (Royal Building Products / Westlake Royal Building Products) both resolve to `westlakeroyalbuildingproducts.com/blog`.
- **`triage_held.csv` (`160` honest holds):**
  - Includes **`1` A11-047 M&A / parent-redirect lead**: `ORG-000814` (`ELASTO-TEC INC.`) redirected to `robin-industries.com` (held rather than silently adopting a parent domain).
  - Remaining holds are `NO_NEWSROOM_FOUND`, `BLOCKED_OR_BOT_WALL`, `FETCH_ERROR`, and the 3 hand-pruned non-newsroom URLs.

## Verification
```bash
python3 tasks/ohio-newsrooms-wave-2-2026-12-26/check.py --self-test
```
