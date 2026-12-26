# Company News & Signals Monitor + Marcom Digest (`scripts/watch_signals.py`)

Implements **IDEA C-06** and supplies the in-repo runner for **C-03** (owner battery 2026-11-04 `B-NEWS` dry-run-to-PR ruling, SCHEMA v1.11 `newsroom_url` / `newsroom_feed_url`).

The monitor is **zero-LLM-cost** (pure Python 3.12 standard library, zero `pip` dependencies) and **strictly read-only against `data/`**: it never writes to canonical CSV tables and never auto-changes any organization or site status (`AGENTS.md §3`).

---

## Two-Lane Architecture

Every polling run reads canonical `data/organizations_*.csv`, `data/sites_*.csv`, `data/members.csv`, and `data/registry_links.csv` (`SEC_CIK`), classifies announcements deterministically via [scripts/signal_rules.json](../scripts/signal_rules.json), and separates outputs into two lanes:

| Lane | Audience | Output Files | Rules |
| :--- | :--- | :--- | :--- |
| **Lane A — Marcom Digest** | PIC Marcom & Membership teams | `marcom_digest.md`, `marcom_digest.html`, `marcom_feed.xml` | Grouped by **PIC Members → Watch-Flagged → PIC-18 → Rest of Ohio → National** and categorized (`Expansion & Investment`, `Sustainability & Circularity`, `Product & Tech Innovation`, `Awards & Milestones`, `Partnerships & Events`, `General Company News`). |
| **Lane B — Atlas Maintenance Queue** | Atlas verifiers & integrators | `atlas_leads.csv`, `feed_health.csv`, `run_summary.json` | Flags M&A/rebrands, closures/layoffs/WARN notices, new facilities/relocations, SEC `8-K` material events (Items `1.01`, `1.03`, `2.01`, `2.05`, `5.03`), and `monitor_watch=true` liveness signals as **review leads only**. Checks Blind Audit 11 (`A11-047`) own-domain feed overlap. |

---

## Quickstart Commands

### 1. Instant Zero-Network Coverage Check
See how many active organizations in each priority tier have `website`, `newsroom_url`, `newsroom_feed_url`, and `SEC_CIK`:

```bash
python3 scripts/watch_signals.py coverage
```

### 2. Validate Configurable Keyword Rules (`scripts/signal_rules.json`)
Verifies all regexes and asserts mandatory `AGENTS.md §4–§5` blocked hosts (`linkedin.com`, `plasticsnews.com`, `rubbernews.com`, `dnb.com`, `zoominfo.com`):

```bash
python3 scripts/watch_signals.py validate-rules
```

### 3. Run a Weekly Marcom Digest + Atlas Lead Sweep
Poll PIC Members + PIC-18 RSS feeds + SEC EDGAR public filings + own-domain HTML newsrooms (with `--state-file` so subsequent weekly runs emit **only new items**):

```bash
python3 scripts/watch_signals.py run \
  --cohort pic-18 \
  --days 14 \
  --include-sec \
  --include-html-newsrooms \
  --state-file /tmp/atlas_signals_state.json \
  --out-dir /tmp/atlas_signals_out
```

Optional overlays:
- `--extra-sources tasks/pic-member-newsrooms-2026-12-26/proposed_newsrooms.csv` — overlay staged review-packet newsrooms in memory before they merge into `data/`.
- `--warn-csv /path/to/ohio_warn.csv` — match an Ohio ODJFS (or multi-state) WARN CSV against Atlas organizations and trade names (works with `--offline` too). Per `AGENTS.md §3`, WARN notices emit `closure_layoff_warn` leads only and never settle status on their own.
- `--cohort pic-members|watch|pic-18|ohio|all` — focus on PIC members only, PIC-18, all Ohio, or the full national cluster.

### 4. Politely Discover Missing Own-Domain Newsrooms & RSS Feeds
Inspect a cohort's websites (respecting the `AGENTS.md §2 rule 8` effort cap of `<= 6` fetches per organization, `V-58` same-registrable-domain checks, and `A11-047` feed-item domain overlap checks):

```bash
python3 scripts/watch_signals.py discover \
  --cohort pic-members \
  --missing-only \
  --max-fetches 6 \
  --out /tmp/discovered_newsrooms.csv
```

---

## Porting Keywords from PIC InnovationOS or Marcom Campaigns

All categories, regex keywords, SEC `8-K` item mappings, and noise filters live in [scripts/signal_rules.json](../scripts/signal_rules.json). To add a new marcom campaign topic (e.g., *Rubber-to-Metal Bonding*, *Circular Packaging*, *Ohio Tech Hub*) or port rules from PIC InnovationOS:

1. Edit `marcom_categories` or `noise_exclusions` in `scripts/signal_rules.json` (never remove mandatory `blocked_hosts`).
2. Run `python3 scripts/watch_signals.py validate-rules` and `python3 scripts/test_watch_signals.py`.
3. Re-run `watch_signals.py run` to regenerate `marcom_digest.md`, `marcom_digest.html`, and `marcom_feed.xml`.

---

## Protocol & Safety Guardrails

- **Strictly read-only on `data/`:** `watch_signals.py` never writes inside `data/`.
- **Licensed & LinkedIn hard block (`AGENTS.md §4–§5`):** Requests to `blocked_hosts` (and redirects onto them) are refused before hitting the network.
- **No bot-wall or CAPTCHA bypass:** HTTP `401`/`403`/`429` or challenge interstitials are recorded honestly in `feed_health.csv` (`blocked_or_bot_wall` / `bot_wall_challenge`), never retried or circumvented (`AGENTS.md §2 rule 8`).
- **SEC EDGAR fair access:** Uses an explicit descriptive `User-Agent` and per-host pacing (`>= 0.22s` spacing, well below SEC's 10 req/s ceiling).
- **V-58 & A11-047 parity:** Discovered `newsroom_url` candidates must share the organization website's registrable domain (`V-58`), and RSS/Atom feeds are audited for own-domain item overlap (`Blind Audit 11 A11-047`).
