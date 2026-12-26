# Merge-check route for A2LA certificates · December 26, 2026

Built by: Claude Code (Anthropic)

ATLAS-26. Claim `atlas-a2la-certificate-route-1226`. First user: a PIC staff member looking for an Ohio test lab.

The owner ruled on December 26 that an official A2LA accreditation certificate may prove what a new lab does. The merge check had no route
for one, so no such row could pass. This adds the route. No evidence row or data row changes.

| File | Change |
|---|---|
| `scripts/check_evidence_binding.py` | One source family and `judge_a2la`; the filing checks learn its number and date; `Index` loads `lab_accreditations` |
| `scripts/test_check_evidence_binding.py` | `A2laCertificateRoute`, 9 tests |
| `docs/SCHEMA.md` | v1.24.9, §4.13: the row format and rules |
| `DECISIONS.md` | Ruling 1 of December 26 is in force |

## What it refuses

Each is a planted test: a claim other than a site's scope, another source class, a calibration scope, free text beside the quote, a missing or
extra field, a citation with a part missing or altered, an A2LA citation behind another agency's name, a read date before the scope or in the
future, a certificate that had expired when read, a scope older than ten years, and a certificate whose number, dates or site differ from
`lab_accreditations` or that is withdrawn there. A wrong name, street, unit, city or ZIP, a parent's name, a lab label in place of the operator, and
an address that fits two sites also fail. One test switches `judge_a2la` off and shows that the defects it owns then pass.

## What it cannot see

- **The PDF.** The gate reads no stored file. The data batch's `check.py` must find each quoted part in the file named by its SHA-256, and a reviewer reruns it.
- **Two rows, one author.** The accreditation match catches a slip, not an invented certificate, because one change can write both rows.
- **A certificate withdrawn later.** The row says what was true on the day it was read. `lab_accreditations.withdrawn_date` records the rest.

## Tried on the real certificate

The Smithers lab in Ravenna (certificate 0363.03) was built on a branch from this one, with its address and existence from SAM.gov. All three evidence
rows pass. That batch gets its own pull request and two reviews.

## Check

```sh
cd scripts && python3 -B -m unittest test_check_evidence_binding.A2laCertificateRoute
```
