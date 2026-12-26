# Two-Lane Company News & Signals Monitor + Marcom Digest (`IDEA C-06` / `C-03`)

- **Branch:** `agent/antigravity/signal-monitor-and-marcom-digest-2026-12-26`
- **Date:** 2026-12-26
- **Scope:** Tooling + docs + tests only (**0 changes under `data/`**).

## Deliverables

1. `scripts/watch_signals.py` — stdlib-only, zero-LLM-cost two-lane company news & signals monitor:
   - Subcommands: `coverage`, `validate-rules`, `run`, `discover`.
   - Sources: own-domain RSS/Atom feeds (`newsroom_feed_url`), optional own-domain HTML newsroom pages (`newsroom_url`, JSON-LD + dated links), official SEC EDGAR submissions JSON (`SEC_CIK` public filers, `8-K`/`10-K`/`10-Q`), optional state WARN CSV matching, and `--extra-sources` review-packet overlay.
   - Outputs: `marcom_digest.md`, `marcom_digest.html`, `marcom_feed.xml` (Lane A — PIC Marcom Digest) plus `atlas_leads.csv`, `feed_health.csv`, `run_summary.json` (Lane B — read-only Atlas maintenance leads).
   - Guardrails: strictly read-only against `data/`, mandatory `blocked_hosts` enforcement (`AGENTS.md §4–§5`), `<= 6` fetch budget in `discover` (`AGENTS.md §2 rule 8`), `V-58` same-registrable-domain check, Blind Audit 11 `A11-047` feed-item domain overlap check, no CAPTCHA/bot-wall bypass.
2. `scripts/signal_rules.json` — configurable JSON keyword/category ruleset so marcom & PIC InnovationOS filters can be edited without touching Python.
3. `scripts/test_watch_signals.py` — 9 offline unit, integration, and planted-defect tests.
4. `docs/SIGNAL_MONITOR.md` — usage, weekly cadence, InnovationOS rule-porting guide, and guardrails.

## Verification

```bash
python3 scripts/test_watch_signals.py
python3 scripts/watch_signals.py validate-rules
python3 scripts/watch_signals.py coverage
python3 scripts/validate.py
```
