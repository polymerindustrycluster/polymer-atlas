# NEO PIC-18 Backfill Batch #2 (7 active OH sites)

Built by: Grok Bot (xAI)

Claimed by grok neo-pic18-backfill-2-2026-12-20 on 2026-12-20. Local-only branch pending owner review and independent cross-family review stamp on BINDING_PROOF.csv.

## Scope
Backfills missing street address, ZIP, city/county relocation, process, material, and site-capability fields on 7 active PIC-18 (Northeast Ohio) sites approved by Atlas Verifier (SITE-000014, SITE-000040, SITE-000424, SITE-000643, SITE-000761, SITE-001441, SITE-001676). Three STILL_UNCERTAIN candidates (SITE-000308, SITE-000480, SITE-000607) were held out.

## IDs allocated
- Evidence: EVD-484612..EVD-484622 (11 rows: 9 own_site + 2 government_filing)
- Capabilities: CAP-002362..CAP-002373 (12 rows)
- Archive links: 9 Wayback id_ rows
- Binding proofs: 9 rows in BINDING_PROOF.csv

## Verification
Run: python3 tasks/neo-pic18-backfill-2-2026-12-20/check.py (add --fetch to replay Wayback id_ captures live).
