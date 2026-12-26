# Review Packet: PIC-18 Newsrooms & RSS Feeds Wave 1 (`2026-12-26`)

- **Branch:** `agent/antigravity/pic18-newsrooms-wave-1-2026-12-26`
- **Scope:** Read-only review packet under `tasks/` (**0 changes under `data/`**; ready for the integrator to apply to `data/organizations_*.csv` and usable immediately via `scripts/watch_signals.py --extra-sources`).
- **Schema rule:** `docs/SCHEMA.md` §4.4 (v1.11, `B-NEWS`) & Validator `V-58` + Blind Audit 11 `A11-047`.

---

## Coverage Lift (Non-Member Active PIC-18 Organizations)

Polled **322** active non-member PIC-18 organizations (`142` Wave-1a feed discovery on orgs already carrying `newsroom_url` + `180` Wave-1b top Ring 1–2 / sized PIC-18 orgs lacking `newsroom_url`), capped politely at `<= 4–5` fetches per organization (`AGENTS.md §2 rule 8`).

| Metric (PIC-18 Non-Member Active Orgs) | Before (`main`) | Wave-1 Verified Additions | After Integration |
| :--- | :---: | :---: | :---: |
| Own-domain `newsroom_url` (`V-58 PASS`) | `199` | **`+47`** | **`246`** (`+23.6%`) |
| Live RSS/Atom `newsroom_feed_url` (`A11-047 ok`) | `58` | **`+102`** | **`160`** (**`2.76×` lift!**) |

Notable companies unlocked in Wave 1 include **PPG Industries**, **The Sherwin-Williams Company**, **Myers Industries**, **Vibrantz Technologies**, **Trelleborg Sealing Profiles**, **LANXESS Rhein Chemie**, **Amcor Flexibles**, **ASK Chemicals**, **Johns Manville**, **Day-Glo Color Corp**, **Americhem** (RSS), **Chemsultants** (RSS), **Kent Displays** (RSS), **Eagle Elastomer**, **Aptyx**, **Sterilite**, **Flambeau** (RSS), **Extrudex** (RSS), **Greenbridge** (RSS), and **HP Manufacturing** (RSS).

## Packet Contents

1. **[`proposed_newsrooms.csv`](proposed_newsrooms.csv)** — `125` PIC-18 organizations (`+47` HTTP 200 own-domain `newsroom_url`, `+102` HTTP 200 valid RSS/Atom `newsroom_feed_url` passing `A11-047` own-domain item overlap). Two non-newsroom marketing/brochure candidates (`ORG-001777`, `ORG-000414`) were hand-pruned during quality audit.
2. **[`triage_held.csv`](triage_held.csv)** — Honest disposition of the remaining `197` polled orgs, including **2 `A11_047_DOMAIN_MISMATCH_LEAD` M&A/redirect discoveries** (`ORG-001859` OEM/Miller → `ilpeaindustries.com`; `ORG-001461` Stuchell Products → `cpipp.com`), `9` bot-walled hosts (`AGENTS.md §2 rule 8`), `32` fetch errors, and `154` sites with no public newsroom/feed found.
3. **[`check.py`](check.py)** — Deterministic offline verifier with 3 planted-defect self-tests.

## Verification

```bash
python3 tasks/pic18-newsrooms-wave-1-2026-12-26/check.py --self-test
python3 scripts/validate.py
```
