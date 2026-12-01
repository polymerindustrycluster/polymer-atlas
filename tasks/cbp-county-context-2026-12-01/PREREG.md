# PIC-18 CBP county context

Owner approval 2026-12-01 at 12:52 EST. The first user is the Atlas owner.
Check use by 2026-12-08. This is a census of published county–industry
cells. It requires no sample, reader or network retrieval.

- Cross the PIC-18 counties with 2017 NAICS 3252, 3261 and 3262. Use the
  held `cbp23co.zip!cbp23co.txt` and key on `fipstate,fipscty,naics`.
  Verify the held archive against its SHA-256 and require unique keys.
- Extend the existing CBP size-class CSV's county totals with the employment
  and annual payroll values and their original noise flags. Carry no value
  for a withheld measure or an absent row. Keep the expected lookup key
  for an absent row and identify its status separately from Census flags.
- Reconcile the establishment values to the existing CSV and the held
  value-chain packet. Preserve all legacy values, row order and keys.
- Replay the checked-in CSV byte for byte. Exercise the checker on an
  altered published establishment count and a filled-in suppressed
  employment cell. This vintage has no suppressed employment cell on a
  published target row, so plant a flagged suppression in a test row.
  Also reject a filled-in absent cell from the actual target frame and
  verify that a missing raw archive returns a nonzero exit.
- Publish aggregate industry context under `docs/denominators/`. Use no
  Atlas record as an input and make no claim about individual facilities.
