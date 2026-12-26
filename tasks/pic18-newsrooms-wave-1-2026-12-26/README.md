# Review Packet: PIC-18 Newsrooms & RSS Feeds Wave 1 (`2026-12-26`)

- **Branch:** `agent/antigravity/pic18-newsrooms-wave-1-2026-12-26`
- **Scope:** Read-only review packet under `tasks/` (**0 changes under `data/`**; ready for the integrator to apply to `data/organizations_*.csv` and usable immediately via `scripts/watch_signals.py --extra-sources`).
- **Schema rule:** `docs/SCHEMA.md` §4.4 (v1.11, `B-NEWS`) & Validator `V-58` + Blind Audit 11 `A11-047`.

---

## Coverage Lift (Active Non-Member PIC-18 Organizations)

Unit and filter (`AGENTS.md §§7–8`): **populated organization rows** in `data/organizations_*.csv` where `status == "active"`, the organization owns ≥1 site in `data/sites_OH.csv` with `operating_status == "active"`, `verification_tier` in `{A, B, C}`, and `county` in `scripts/regions.py` `PIC18`, and `org_id` is absent from `data/members.csv` (**`750`** organizations on merge base `0321576c` and `main @ 225a72ce`: `780` active PIC-18 site-owning organizations minus `30` members).

Polled **322** active non-member PIC-18 organizations (`142` Wave-1a feed discovery on orgs already carrying `newsroom_url` + `180` Wave-1b top Ring 1–2 / sized PIC-18 orgs lacking `newsroom_url`), capped politely at `<= 4–5` fetches per organization (`AGENTS.md §2 rule 8`).

| Metric (Active Non-Member PIC-18 Org Rows) | Before (`0321576c` / `225a72ce`) | Wave-1 Verified Additions | After Integration |
| :--- | :---: | :---: | :---: |
| Cohort (eligible active non-member PIC-18 orgs) | `750` | `—` | `750` |
| Own-domain `newsroom_url` (`V-58 PASS`) | `201` (`199` distinct URLs) | **`+45`** | **`246`** (`+22.4%`; `32.8%` of cohort) |
| Live RSS/Atom `newsroom_feed_url` (`A11-047 ok`) | `59` | **`+101`** | **`160`** (**`2.71×` lift**; `21.3%` of cohort) |

Notable companies unlocked in Wave 1 include **PPG Industries**, **The Sherwin-Williams Company**, **Myers Industries**, **Vibrantz Technologies**, **Trelleborg Sealing Profiles**, **ASK Chemicals**, **Johns Manville**, **Day-Glo Color Corp**, **Americhem** (RSS), **Chemsultants** (RSS), **Kent Displays** (RSS), **Eagle Elastomer**, **Aptyx**, **Sterilite**, **Flambeau** (RSS), **Extrudex** (RSS), **Greenbridge** (RSS), and **HP Manufacturing** (RSS).

## Packet Contents

1. **[`proposed_newsrooms.csv`](proposed_newsrooms.csv)** — `122` PIC-18 organizations (`+45` HTTP 200 own-domain `newsroom_url`, `+101` HTTP 200 valid RSS/Atom `newsroom_feed_url` passing `A11-047` own-domain item overlap). Two non-newsroom marketing/brochure candidates (`ORG-001777`, `ORG-000414`) were hand-pruned during quality audit, and three parent-domain child orgs (`ORG-000119`, `ORG-000665`, `ORG-000547`) were moved to `triage_held.csv` as `PARENT_NEWSROOM_HOLD` under `SCHEMA.md` §4.4 (`B-NEWS`).
2. **[`triage_held.csv`](triage_held.csv)** — Honest disposition of the remaining `200` polled orgs, including **2 `A11_047_DOMAIN_MISMATCH_LEAD` M&A/redirect discoveries** (`ORG-001859` OEM/Miller → `ilpeaindustries.com`; `ORG-001461` Stuchell Products → `cpipp.com`), **`3` `PARENT_NEWSROOM_HOLD` child holds** (`ORG-000119` Mechanical Rubber Ohio LLC, `ORG-000665` Amcor Flexibles North America, `ORG-000547` LANXESS Rhein Chemie), `9` bot-walled hosts (`AGENTS.md §2 rule 8`), `32` fetch errors, `153` `NO_NEWSROOM_FOUND`, and `1` `FOUND_NEWSROOM_ONLY` (`ORG-000414`).
3. **[`check.py`](check.py)** — Deterministic offline verifier enforcing CSV row widths, uniqueness, disjointness, canonical PIC-18 non-member eligibility across both lists, ancestor URL/domain exclusion (`SCHEMA.md` §4.4 `B-NEWS`), and `README.md` coverage totals, with 10 planted-defect self-tests.

## Verification

```bash
python3 tasks/pic18-newsrooms-wave-1-2026-12-26/check.py --self-test
python3 scripts/validate.py
```
