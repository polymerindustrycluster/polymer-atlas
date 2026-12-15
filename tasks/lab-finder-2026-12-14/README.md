# Lab Finder pilot, 2026-12-14

Task claimed in `tasks/QUEUE.md` as `claimed:atlas-lab-finder-1214`. Schema: [SCHEMA §4.25](../../docs/SCHEMA.md). Decision:
[DECISIONS.md, 2026-12-14](../../DECISIONS.md).

## What this adds

Four new tables, no change to any existing row. The pilot rows come from six public pages read on 2026-12-14.

| Table | Rows | IDs |
|---|---|---|
| `test_methods` | 26 | TST-000001 to TST-000026 |
| `lab_test_offerings` | 15 | LTO-000001 to LTO-000015 |
| `lab_accreditations` | 2 | LAC-000001, LAC-000002 |
| `accreditation_scope_methods` | 18 | LSM-000001 to LSM-000018 |

Hosts: Akron Rubber Development Laboratory (ORG-000029), ACE Laboratories (ORG-001480) and the University of Akron's
National Polymer Innovation Center (ORG-000501, PROG-000022). Accreditation scopes: two A2LA certificates at SITE-000028
and SITE-000047.

- An offer rests on a page of the host's own domain. Nothing is inferred from a scope, an equipment list or an example.
- The ACE row is one generic rubber tensile offer. It names no standard, no site and no accreditation.
- ARDL offers carry no site (the pages name none). Each scope names one site, the certificate's printed address.
- Offer material is a phrase the provider's own listing prints (the replay checks it). LTO-000001 keeps the printed
  "except Elongation at Yield" and says the exception is not uniform and elongation at yield is not confirmed. LTO-000005
  names tensile properties and modulus, hot or cold, as printed. LTO-000002 cites the "Vulcanized Rubber and Thermoplastic
  Elastomers" titles for tension, elongation and modulus.
- The NPIC material "Polymer materials" rests on one general statement on the testing page ("across a range of polymer
  materials and applications"). The page names no material for any single service, so no narrower material is recorded.
- The NPIC offers cite the page's "Request a Quote" button for `fee_for_service` and the equipment rows EQP-000001, -003, -005
  and -007 that already hold the same lines. Air permeability and electrical conductivity have no equipment row.
- ASTM D412 is the plain method for the ARDL page and the same standard under "Method A only" on the scope, as printed.
- `valid_to` and `scope_date` are printed dates. No status follows from them.

## Files

- `packet.json`: the reviewed extracts. Methods, offers and scope rows with their exact page fragments.
- `INPUTS.sha256`: the six source files by SHA-256, at `raw/lab-finder/2026-12-14/<file>` in the shared store.
- `check.py`: the named proof. It replays every locator and the rows from the six files, compares the whole CSV with the
  rows the packet implies, runs the validator, and plants the defects below.
- `JOURNAL.md`, `AUDIT.md`: the pass journal and the integrator's census.

## Replay

```
python3 -IB tasks/lab-finder-2026-12-14/check.py --saved DIR     # DIR holds the six files
python3 -IB tasks/lab-finder-2026-12-14/check.py --store PATH    # PATH/raw/lab-finder/2026-12-14/<file>
```

The check pins the SHA-256 of `packet.json` and `INPUTS.sha256` and compares the data with the commit before the pilot
(`3f2fb472a456`, full SHA in `check.py`). No network. Without either option the check exits 2 and inspects nothing. HTML text comes from
`check_evidence_binding.capture_text`. PDF text comes from `pdftotext -layout`, split into pages before whitespace is
collapsed.

The planted defects, each caught for its own reason. In the rows: a wrong site, a standard with a missing suffix or part
(`D41`, `D63`, `ISO 527`), a Method B qualifier, a dropped qualifier, an invented section, a wrong printed end date, a lost
leading zero, a wrong or missing page, an offer from another host's domain, equipment of another line or host, a standard on
a method with none, a quote fragment with the wrong access mode, a fee-for-service offer with no quote fragment, the quote
invitation removed from the page text, contact data in a locator, a weakened printed exclusion, a dropped printed modulus or
elongation, a material the provider text does not state, the host-wide material clause dropped, a swapped scope method, a
changed suffix, an offer moved to a site, a program link, a lost leading zero in the tree, an extra offering row, a dropped
scope row and a changed source link. A scope-only method offered as a service, once citing the certificate and once with the
certificate wording passed off as a host page, replaces a real offer so the row count stays 15. In the inputs: a changed
source hash, a missing source file, an unpinned file, a changed `packet.json` or `INPUTS.sha256`, a duplicate JSON key and
a duplicate, blank or extra CSV column. The expired-scope rule is planted against the validator alone. Contact data in link
parameters and `;` in accreditation fields are planted in `scripts/test_lab_finder.py`.

## Reversal and later changes

Rows are never deleted. History protections (`check_row_loss.py`, SCHEMA §4.25) refuse a pass that removes a keyed row
without a dated removal record, and the Pages build can require the lab tables (`--require-labs`). So there is no
data-only undo.

- **A wrong or outdated row.** Add a dated `withdrawn_date` and, where a better row exists, add it as a new row. A later
  pass reads the page again and withdraws or supersedes in the normal way. IDs are never reused.
- **A wrong source.** Withdraw the rows that rest on it and name the reason in that pass's journal.
- **The whole feature.** Reverse it as one reviewed change that takes out together the four tables, the validator rule, the
  release and build registration, the Pages build option, the schema section and this folder. Make that change on top of
  the current tree, and leave every later change by another pass or PR in place. Do not undo another PR to do it.

This pass wrote data rows to four new files only. It changed no row of any existing table.
