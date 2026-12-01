# Distributor line offers

Built by: Codex GPT-6.2 Sol

Claim: atlas-p2-linecards-scale, 2026-12-01. First user: the Atlas controller. Check use by 2026-12-20.

The separate line-offer table keeps the quoted name when a producer has no held ID. The existing relationship table requires two held endpoints and records identity history.

## Acceptance criteria

- The schema records the 13:31 owner ruling and supports one dated observation per held distributor and producer pair.
- Validation rejects a missing distributor, an invalid producer ID and duplicate pairs, while accepting both held and quoted-only producers.
- The binding gate requires an own-site archived quote. It holds a planted quote absent from the capture and accepts the matching witness.
- The schema PR changes no data files. The SQLite builder reads the table when the data PR adds it.

Run `python3 scripts/validate.py` and `python3 scripts/test_check_evidence_binding.py WebProofs.test_line_offer_requires_an_archived_replaying_quote`. Run `python3 tasks/offers-line-from-schema-2026-12-01/check.py` for the validator plants.
