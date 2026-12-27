# Stateless Batch-API Enrichment Pipeline & Reusable Packet Integrator

Built by: Antigravity (Google). Phone and email rules, masking, replay coverage and the reader's quote repaired by Claude Code (Anthropic), 2026-12-26.
Branch: `agent/antigravity/batch-enrichment-pipeline-2026-12-25`
First user: any contributor or orchestrator running low-cost cross-family enrichment batches. Check use on 2027-01-25.

**Tooling only — touches zero files under `data/`.**

## What this adds

1. `scripts/batch_enrich.py` — offline Batch-API extraction and blind cross-family verification pipeline:
   - `estimate`: prices projected batch token/USD spend before scale-up (AGENTS.md §2a rule 8a).
   - `prepare-extract`: builds provider-native Batch API JSONL (`openai`, `anthropic`, `gemini`, `generic`) over exact `check_evidence_binding.capture_text()` main text and live controlled vocabularies (`docs/schema/vocab.json`, enforcing `RING3_PROCESSES` only on Ring 3).
   - `ingest-extract`: parses Family A batch output and deterministically filters out invented tokens, wrong-ring processes, quotes under 20 characters, off-domain URLs, obfuscated emails (AGENTS.md §6), any "@" and phone-shaped numbers and extensions (held for manual review regardless of label, DECISIONS.md 2026-12-26, with digits masked from diagnostics), already-held values, duplicates, and quotes that do not replay verbatim in `capture_text()` — before spending a verifier token.
   - `prepare-verify`: enforces cross-family separation (`builder_family != reader_family`), injects deterministic seeded planted negatives (`wrong_vocab_claim` and `other_company_quote`), and emits blind Batch API JSONL + sealed `PLANTS_KEY.csv`.
   - `score-verify`: scores Family B output against the sealed plant key; enforces the stop line (fails closed with `HOLD_BATCH` and writes no `ADMITTED.csv` if planted false accepts exceed threshold); emits `ADMITTED.csv`, `READS.csv`, `ESCALATE.csv`, `HELD.csv`, and `SCORECARD.json`. A claim is admitted only when the reader's own quote lies inside the builder's quote; any other goes to `ESCALATE.csv`. A second answer to one item holds the batch.

2. `scripts/packet_integrator.py` — one reusable, audited packet-to-PR integrator and verifier:
   - `plan` (dry-run default) and `apply`: enforces the 1,000-row PR size cap (`--chunk-size` / `--chunk-index`), allocates EVD IDs strictly above `max(data/evidence_*.csv, tasks/**/REMOVALS.csv)`, re-verifies every witness (Wayback `id_` 2-year window, SHA-256 bytes, exact `capture_text()` offset, cross-family check, ring-aware vocab, privacy guard, and phone manual-review hold), updates shards atomically with `scripts/shard_io.py` (V-36 ID-ascending, V-56 LF endings), and emits `BINDING_PROOF.csv`, `CLAIMS_CHECKED.csv`, `INPUTS.sha256`, `PACKET_SPEC.json`, `README.md`, and a thin `check.py`.
   - `plan`, `apply` and `verify` read every cell of `ADMITTED.csv`, `READS.csv`, `HELD.csv` and `SCORECARD.json`, because these files enter the repository. A cell that may hold a personal contact, an id, digest, date or scope without the form the tool writes, a candidate id that stands twice, or a column the tool does not write stops the run. Every "@" is held, a role mailbox's too, and every cell is read as written, with all its percent and HTML codes read, with "+" as a space, and with each run of marks as one space. A page address with a query, a fragment, a "+" or a percent code is always held, because it can hide a contact in more ways than a filter can list. A quote with a percent or HTML code, a `name=value` pair or a bare web address ("acme.com") is held too, and a reason or note with one is blanked, because an email needs a domain however its "@" is written. That holds 13 more of the 1,707 distinct own-site quotes on `main`. The address rules would hold 554 of the 9,526 distinct own-site `source_ref` values in `data/evidence_*.csv` on 2026-12-27; 259 of those are prose citations that name a web address, which this tool never writes. Ingest drops such a claim as `manual_review_contact_in_url`.
   - `verify`: checks that the proof, the claims, the reads and the applied evidence are exactly the rows `ADMITTED.csv` declares, that the reads are of one batch, that a scorecard, when the packet has one, passed that batch, and that no evidence id stands twice, then checks them against `data/` and `INPUTS.sha256`. Only with `--captures` does it replay the page bytes.
   - A field the table has no column for is refused: a site has no `certifications`.
   - `apply` writes one file at a time. If it stops halfway, restore `data/` from git before trying again. It does not add `value_basis.csv` rows (V-69), and live captures need archive links (V-66); run `scripts/validate.py` after it.

3. `scripts/test_batch_enrichment.py` — unit and planted-defect tests (`parallel_safe = True`). The privacy filter is a first guard, not a proof: a person still reads each quote before a merge.
   - Plants and verifies rejection/hold of: capture cache inside repo, emails in any form, phone-shaped numbers (grouped, plain digits, slash, Unicode dash, NBSP, switchboard, fax, toll-free, extensions, any country's number after "+", and seven or more digits soon after a word such as phone, mobile or office) held for manual review with masked diagnostics while 12-digit registry IDs and mold dimensions pass, redaction glyphs, Ring 3 process on Ring 1 record, out-of-vocabulary token, quote under 20 chars, hallucinated quote, duplicate/already-held value, same-family builder/reader collision, rubber-stamping verifier exceeding planted-negative stop line, Wayback capture older than 2 years, Wayback capture missing `id_`, non-Wayback capture without `--allow-live`, off-domain URL, over-cap batch (>1,000 rows), tampered `quote_offset`, tampered `INPUTS.sha256` target, and tampered `reader_family`.
   - Runs a full end-to-end synthetic round-trip and verifies the resulting `BINDING_PROOF.csv` directly against `scripts/check_evidence_binding.py`'s `proof_problem()`.

## Illustrative Batch API cost estimates (measured 2026-12-25)

| Queue | Units | Calls (incl. 10% plants) | Gemini Flash-Lite | OpenAI Mini | Anthropic Haiku |
|---|---:|---:|---:|---:|---:|
| `data/value_basis.csv` (`not_yet_checked`, 2 passes) | 8,897 | 19,574 | ~$3.06 | ~$8.83 | ~$25.45 |
| Dec 24–25 `company-websites` (`openai_reader='not sent'`, 1 verify pass) | 10,542 | 11,597 | ~$1.79 | ~$5.16 | ~$14.84 |
