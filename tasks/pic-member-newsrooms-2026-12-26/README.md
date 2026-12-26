# Review Packet: PIC Member Newsrooms & RSS Feeds (`2026-12-26`)

- **Branch:** `agent/antigravity/pic-member-newsroom-packet-2026-12-26`
- **Scope:** Read-only review packet under `tasks/` (**0 changes under `data/`**; ready for the integrator to apply to `data/organizations_*.csv` and usable immediately via `scripts/watch_signals.py --extra-sources`).
- **Schema rule:** `docs/SCHEMA.md` §4.4 (v1.11, owner battery `B-NEWS` 2026-11-04) & Validator `V-58`. `newsroom_url` and `newsroom_feed_url` are navigation and monitoring aids, never evidence by themselves.

---

## Coverage Lift (36 PIC Organization Members in `data/members.csv`)

| Metric | Before (`main`) | Proposed Additions | After Integration |
| :--- | :---: | :---: | :---: |
| PIC Org Members with `newsroom_url` | `10 / 36` (`27.8%`) | **`+14`** | **`24 / 36` (`66.7%`)** |
| PIC Org Members with `newsroom_feed_url` (RSS/Atom) | `3 / 36` (`8.3%`) | **`+12`** | **`15 / 36` (`41.7%`)** |
| PIC Ecosystem Members in overlay (`proposed_ecosystem_newsrooms.csv`) | `0` | **`+9` newsrooms (`+4` RSS)** | Immediate `--extra-sources` support |

Every proposed `newsroom_url` returned **HTTP 200** live on `2026-12-26` and passes `V-58` exact same-registrable-domain parity against the organization's canonical `website`. Every proposed `newsroom_feed_url` returned **HTTP 200** valid RSS 2.0 XML with **100% own-domain item overlap** (Blind Audit 11 `A11-047` check).

---

## Packet Files

1. **[`proposed_newsrooms.csv`](proposed_newsrooms.csv)** — 18 PIC organization members (`14` new `newsroom_url`, `12` new `newsroom_feed_url` across `data/organizations_OH.csv` and `data/organizations_US.csv`). Covers flagship partners including **Goodyear**, **Parker Hannifin**, **Lubrizol**, **LyondellBasell**, **Smithers-Oasis**, **Synthomer**, **Seaman Corporation**, **Ferriot**, **Ace Laboratories**, **Alterra**, **E-BEAM Services**, **NovationSi**, **AES**, **G3 Machinery**, **Aropha**, **National Polymer**, **PolyKinetix**, and **Finite Fiber**.
2. **[`proposed_ecosystem_newsrooms.csv`](proposed_ecosystem_newsrooms.csv)** — 9 verified PIC ecosystem members (`Rubber Division ACS`, `Greater Akron Chamber`, `ACESS`, `Barberton Community Foundation`, `University of Akron CEPS`, `Bounce Innovation Hub`, `Case Western Reserve University`, `City of Akron`, `Kent State AMLCI`). Because `data/ecosystem.csv` does not carry `newsroom_url`/`newsroom_feed_url` columns, this CSV plugs directly into `scripts/watch_signals.py --extra-sources` without a schema change.
3. **[`triage_held_members.csv`](triage_held_members.csv)** — Honest disposition of the remaining 11 PIC organization members:
   - **1 `BOT_WALL_REVERIFY`:** `Smithers` (`https://www.smithers.com/news` returned HTTP 403 from VM egress; re-verify from residential egress per `AGENTS.md §2 rule 8`).
   - **2 `DOMAIN_MIGRATION_LEAD`:** `Harwick Standard` (`harwickstandard.com` timed out; active site at `harwick.com`) and `BioVerde` (`bioverde.us` migrating to `bioverdegroup.com`) — queue own-site website evidence updates first before filling `newsroom_url` under `V-58`.
   - **1 `LOCALE_SPA_NEWSROOM`:** `Kumho Tire` (US path redirects to `/en/index.do`).
   - **7 `NO_PUBLIC_NEWSROOM_PAGE`:** Small B2B members whose sites loaded cleanly with no public news/blog/RSS section within the 6-fetch cap.
4. **[`check.py`](check.py)** — Deterministic offline verifier with planted-defect self-tests.

---

## Verification

```bash
python3 tasks/pic-member-newsrooms-2026-12-26/check.py --self-test
python3 scripts/validate.py
```
