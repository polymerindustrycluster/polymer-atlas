# SEC EDGAR CIK Backfill & Q4 2026 8-K Material Events Pilot (2026-12-26)

Review-only packet covering `IDEAS_AND_RESOURCES.md` **B-12** (SEC CIK registry crosswalk) and **C-03** (live SEC EDGAR 8-K signal monitoring). Zero canonical files under `data/` are edited by this PR.

## Files
- `proposed_sec_ciks.csv` — **15** live-verified new SEC registry candidates (**10** `SEC_CIK` + **5** `SEC_CIK_PARENT_FILER`), verified against `https://data.sec.gov/submissions/CIK##########.json` on 2026-12-26.
- `held_sec_candidates.csv` — **5** honest holds/rejects (including software homonym reject `ORG-000174` Vertex seals vs. `VERX` and stale ticker `B` collision).
- `sec_8k_material_events_90d.csv` — **122** live 8-K/6-K material event filings (`2026-09-26` to `2026-12-26`) across **87** verified public polymer CIKs (`0` poll errors).
- `check.py` — offline verifier checking all org IDs, 10-digit CIK formatting, zero collisions against `data/registry_links.csv`, SEC URL provenance, and software-homonym protection (`--self-test` verifies 2 planted defects).

## Verification
```bash
python3 scripts/test_watch_sec_edgar.py
python3 tasks/sec-cik-and-8k-pilot-2026-12-26/check.py --self-test
```
