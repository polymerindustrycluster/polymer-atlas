# Circularity Layer Baseline (`IDEA D-04`) & Operation Clean Sweep Source Scout (`IDEA A-07`)

- **Date:** `2026-12-26`
- **Scope:** Read-only audit + bounded source scout (**0 changes under `data/`**).

---

## 1. Current Atlas Circularity Layer Baseline (`D-04`)

`docs/IDEAS_AND_RESOURCES.md` (`D-04`) notes *"Only about 62 recycling site rows exist"* from the November 2026 snapshot. A live audit of `main` (`0321576`) across all active tier A–C sites matching circularity terms (`recycl*`, `pyrolysis`, `regrind`, `reclaim`, `pcr`, `circular`, `devulcan*`, `depolymer*`, `pelletiz*` in `processes`, `materials`, `site_type`, or `site_notes`) finds:

- **Total active tier A–C circularity sites:** **`140`** (full extract in [`circularity_baseline_sites.csv`](circularity_baseline_sites.csv))
- **By value-chain ring:** Ring 1 (`80`), Ring 2 (`23`), Ring 3 (`37`)
- **Top states:** **Ohio `64` (`45.7%`)**, **Pennsylvania `22` (`15.7%`)**, California `7`, Indiana `5`, North Carolina `5`, Alabama `4`, Georgia `3`, Oregon `3`, Tennessee `3`, Idaho `2`, plus `22` across other states.
- **National gap signal:** Outside Ohio and Pennsylvania (`86` of `140` sites = `61.4%`), the national circularity layer is still thin — making public EPA Recycling Infrastructure data and verified resin-stewardship rosters high-leverage national backfill routes.

---

## 2. Operation Clean Sweep (`A-07`) — Bounded Route & Terms Scout

- **Program:** Operation Clean Sweep (`OCS` / `OCS Blue` / `OCS Logistics` / `OCS Rail` / `OCS Base Tier` / `OCS Supporter`), jointly administered by the Plastics Industry Association (PLASTICS) and American Chemistry Council (ACC).
- **Public directory URL:** `https://opcleansweep.org/what-is-ocs/member-directory/`
- **Route inspection (`2026-12-26`):**
  - Directory page returned **HTTP 200** (`115 KB`, unauthenticated public page).
  - `https://opcleansweep.org/robots.txt` allows public pages and `/wp-admin/admin-ajax.php`.
  - The public table exposes `Company`, `Member Type` (`Blue`, `Base Tier`, `Logistics`, `Rail`, `Supporter`), `Classification`, `Location`, and `Additional Facilities` via its public front-end directory endpoint.
  - Visible examples confirmed from public search snippets include existing Atlas / PIC companies such as **Americhem, Inc.** (`Base Tier`), **Amware Cotter Warehouses, LLC** (`Logistics`, PIC member), **Dow Chemical Company** (`Blue`), **DuPont de Nemours, Inc.** (`Base Tier`), **Eastman Chemical Company** (`Blue`), **Dart Container Corp.** (`Blue`), and **Americas Styrenics LLC** (`Blue`).
- **Terms-of-Use gate (`AGENTS.md §2 rule 8 & §5`):**
  - The directory footer links to `https://www.plasticsindustry.org/terms-of-use/`.
  - Fetching `https://www.plasticsindustry.org/terms-of-use/` from this VM returned **HTTP 403** (`availability signal`, never bypassed).
  - **Scout Verdict:** **`HOLD_PENDING_TERMS_CHECK`** (matching the discipline of `tasks/source-scout-3-2026-11-06/iaf/README.md` and `association/README.md`). Do **not** bulk-harvest or redistribute the OCS directory into `data/relationships.csv` (`member_of`) until a human/residential fetch verifies `plasticsindustry.org/terms-of-use/` permits public factual indexing of participant company names (and until **Operation Clean Sweep** is added to `data/ecosystem.csv` per `federal_anchors_audit.csv`).
- **Zero-terms-risk alternative already live:** Companies self-reporting `Operation Clean Sweep` / `OCS Blue` membership on their **own websites** or in **own-domain press releases** (`scripts/watch_signals.py`, PR #750) are `own_site` evidence and admissible immediately without any third-party directory terms dependency.
