# Circularity Layer Baseline (`IDEA D-04`) & Operation Clean Sweep Source Scout (`IDEA A-07`)

- **Date:** `2026-12-26`
- **Scope:** Read-only audit + bounded source scout (**0 changes under `data/`**).

---

## 1. Current Atlas Circularity Layer Baseline (`D-04`)

`docs/IDEAS_AND_RESOURCES.md` (`D-04`) notes *"Only about 62 recycling site rows exist"* from the November 2026 snapshot. A live audit of `main` (`0321576`) across all active tier A–C sites matching circularity terms (`recycl`, `pyrolysis`, `regrind`, `reclaim`, `pcr`, `circular`, `devulcan`, `depolymer`, `pelletiz`, case-insensitive) in the three structured columns **`processes`**, **`materials`**, and **`site_type`** (there is no `site_notes` column in `data/sites_*.csv`) finds:

- **Total active tier A–C sites matching `processes`, `materials`, or `site_type`:** **`140`** (full extract in [`circularity_baseline_sites.csv`](circularity_baseline_sites.csv)). Another **`49` active tier A–C sites** match these terms only in `notes` and are excluded from the 140-row extract.
- **Recycling/regrind facilities vs. recycled-content-only sites:**
  - **Actual recycling, regrind, pyrolysis, recovery, or pelletizing sites (`processes` or `site_type` match):** **`92`** — Ring 1 (`45`), Ring 2 (`12`), Ring 3 (`35`); top states: OH `44`, PA `19`, CA `5`, TN `3`, AL `2`, IN `2`, NV `2`, OR `2`, plus `13` in other states.
  - **Recycled-content-only sites (`recycled_content_pcr_pir` in `materials`, no recycling/regrind process or `site_type`):** **`48`** — Ring 1 (`35`), Ring 2 (`11`), Ring 3 (`2`); top states: OH `20`, NC `4`, IN `3`, PA `3`, AL `2`, CA `2`, GA `2`, ID `2`, NY `2`, plus `8` in other states.
- **Combined 140-row breakdown:**
  - **By value-chain ring:** Ring 1 (`80`), Ring 2 (`23`), Ring 3 (`37`)
  - **Top states:** **Ohio `64` (`45.7%`)**, **Pennsylvania `22` (`15.7%`)**, California `7`, Indiana `5`, North Carolina `5`, Alabama `4`, Georgia `3`, Oregon `3`, Tennessee `3`, Idaho `2`, plus `22` across other states.
- **National gap signal:** Outside Ohio and Pennsylvania (`86` of `140` sites = `61.4%`; `63` of `92` recycling/regrind sites = `68.5%`), the national circularity layer is still thin. Public EPA Recycling Infrastructure data and verified resin-stewardship rosters remain useful national backfill routes.

---

## 2. Operation Clean Sweep (`A-07`) — Bounded Route & Terms Scout

- **Program:** Operation Clean Sweep (`OCS` / `OCS Blue` / `OCS Logistics` / `OCS Rail` / `OCS Base Tier` / `OCS Supporter`), jointly administered by the Plastics Industry Association (PLASTICS) and American Chemistry Council (ACC).
- **Public directory URL:** `https://opcleansweep.org/what-is-ocs/member-directory/`
- **Route inspection (`2026-12-26`):**
  - Directory page returned an unauthenticated public response (no capture saved in this packet).
  - `https://opcleansweep.org/robots.txt` allows public pages and `/wp-admin/admin-ajax.php`.
  - The public table exposes `Company`, `Member Type` (`Blue`, `Base Tier`, `Logistics`, `Rail`, `Supporter`), `Classification`, `Location`, and `Additional Facilities` via its public front-end directory endpoint.
  - Participant company names are intentionally omitted here while directory terms remain unreviewed.
- **Terms-of-Use gate (`AGENTS.md §2 rule 8 & §5`):**
  - The directory footer links to `https://www.plasticsindustry.org/terms-of-use/`.
  - Fetching `https://www.plasticsindustry.org/terms-of-use/` from this VM returned **HTTP 403** (availability signal, never bypassed).
  - **Scout Verdict:** **`HOLD_PENDING_TERMS_CHECK`** (matching the discipline of `tasks/source-scout-3-2026-11-06/iaf/README.md` and `association/README.md`). Do **not** extract, list, bulk-harvest, or redistribute participant names from the OCS directory until a human/residential fetch verifies `plasticsindustry.org/terms-of-use/` permits public factual indexing (and until the OCS anchor lead in `federal_anchors_audit.csv` is captured and added to `data/ecosystem.csv`).
- **Zero-terms-risk alternative already live:** Companies self-reporting `Operation Clean Sweep` / `OCS Blue` membership on their **own websites** or in **own-domain press releases** (`scripts/watch_signals.py`, PR #750) are `own_site` evidence and admissible immediately without any third-party directory terms dependency.
