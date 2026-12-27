# Merge-check route for A2LA certificates · December 26, 2026

Built by: Claude Code (Anthropic)

ATLAS-26. Claim `atlas-a2la-certificate-route-1226`. First user: a PIC staff member looking for an Ohio test lab.

The owner ruled on December 26 that an official A2LA accreditation certificate may prove what a new lab does. The merge check had no route
for one, so no such row could pass. This adds the route. No evidence row or data row changes.

| File | Change |
|---|---|
| `scripts/check_evidence_binding.py` | One source family and `judge_a2la`; the filing checks learn its number and date; `Index` loads the accreditation tables; a filing name variant refuses an A2LA citation |
| `scripts/test_check_evidence_binding.py` | `A2laCertificateRoute`, 12 tests |
| `docs/SCHEMA.md` | v1.24.9, §4.13: the row format and rules |
| `DECISIONS.md` | Ruling 1 of December 26 is in force |

## What it refuses

Each is a planted test: a claim other than a site's scope, another source class, a calibration scope, free text beside the quote, a missing or
extra field, a citation with a part missing or altered, an A2LA citation behind another agency's name, a read date before the scope or in the
future, a certificate that had expired when read, a scope older than ten years, and a certificate whose number, dates, test or site differ from
the accreditation tables or that is withdrawn there. A wrong name, street, unit, city or ZIP, a parent's name, a lab label in place of the operator, and
a street with a second site on it do not pass either. One test switches `judge_a2la` off and shows that the defects it owns then pass.

**Review round 1 (Codex, deep, December 26): REFUTE at `d86e85f7`, seven false passes.** All seven are now planted tests: a calibration scope under a longer
field name, text that contradicts the claim inside a field, another company with the same name but a different ending at the same street, "Bay AV" against
"Bay AVE", an unreadable ZIP, an A2LA citation behind an underscore or in a filing name variant, and a row with a cell too many or too few. The test must
now be one the accreditation tables list, and the operator must match word for word.

**Review round 2 (Codex, deep, December 26): REFUTE at `056cc330`, two gaps left.** "Way Bay AV" still passed against "Way Bay AVE", so the street must now match word for word.
A cell under an extra named column went unread, so the evidence row and the three accreditation tables must have exactly their own columns. Two follow-ups are fixed as well: the filing
name test now uses the real marker, and a SAM.gov identifier that happens to contain "A2LA" is judged as before.

**Review round 3 (Codex, deep, December 26; the owner allowed it): REFUTE at `699df24e`.** Both gaps are closed, but the SAM.gov change let "A2LA testing certificate" pass behind another
agency's name. The missed wordings are planted tests.

**Review round 4 (Codex, deep): REFUTE at `2a3cf966`.** The repair had dropped the check on the PDF's folder. Another agency's citation is now refused if it holds the letters A2LA
(outside a SAM.gov identifier), the accreditor's full name, or the folder `raw/lab-finder/`. A SAM.gov file name that holds the letters by chance is refused too: it fails safe.

Follow-ups, not fixed: a second site recorded as "123 Main St Bay 2" does not hold a certificate for "123 Main St"; the read-date limit uses today's date, so a replay set to an earlier date can accept a later read. The SAM.gov route shares older checks,
so it can still pass an unreadable site ZIP and "Bay AV" against "Bay AVE", and a filing name variant can still carry a SAM.gov citation.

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
