# Pass journal

- 2026-12-14. Claimed the task. Added the four tables with a header and no rows, with the validator rule, release
  registration and schema section. The tables were empty headers before the data pass, so the backup of every file the data
  pass writes is its header line.
- 2026-12-14. Verified the six source files against the packet's pinned SHA-256 and the controller's receipts. Wrote the
  rows once with a private writer that validates all four tables first and writes all four files or none. The writer is not
  part of this folder, so no later run can overwrite a later contribution.
- IDs run from 000001 in packet order: methods, then offers (methods that have an offer), accreditations in packet order,
  scope rows (methods that have a scope). The base held no row in any of the four tables.
- Dates use the Eastern date 2026-12-14 for every source (01:57 to 01:59 UTC on 2026-12-15).
- Each method's `source_ref` is the scope's source when the method has a scope and the offer's source when it has only an offer.
- Nothing outside the four tables and this folder changed. `check_row_loss.py` reports no keyed row removed.

## Data-only pass and whole change

- **Data-only pass.** The pilot rows (61 in four files), their packet, hashes and replay. It writes no existing row and has
  no data-only undo (see README, "Reversal and later changes").
- **Whole change.** The pass above plus the four empty-header tables, validator rule V-71, release and build registration,
  schema section 4.25, the decisions entry and the queue claim. It lands as one change and reverses only as one change.
- 2026-12-14. The own-domain test for an offer's source now uses the evidence gate's own-domain rule (registrable domain,
  three labels under a country second level, host and path on a shared platform). Contact strings in a link's path or query,
  plain or percent-escaped, and malformed ports or links, are rejected. A scope page range cannot descend.
- 2026-12-14. Review corrections to nine offer rows (LTO-000001, -005, -006, -010 to -015) and to the replay. LTO-000002 and -004 keep their row and gain fuller provider fragments. Material
  now reads as the provider prints it, the exclusion and measurements stay literal, and the NPIC general material statement is
  pinned for all six NPIC offers. The replay requires each of these. IDs, references and every other row are unchanged.
  A scope-only method offered as a service and a quote invitation removed from the page text are now planted as such.
  Contact data in link parameters and `;` in accreditation fields are rejected.

