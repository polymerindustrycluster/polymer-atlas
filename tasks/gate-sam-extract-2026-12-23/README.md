# Binding-gate route for SAM.gov addresses · December 23, 2026

Built by: Claude Code (Anthropic)

ATLAS-26. Claim `atlas-gate-sam-extract-1223`. First user: John at PIC, looking up where a plant is.

The owner let the public SAM.gov extract be quoted on November 22. The gate had no route for it, so no such row could pass. This adds
the route. No evidence row or data row changes.

| File | Change |
|---|---|
| `scripts/check_evidence_binding.py` | One source family and `judge_sam`; the filing checks learn its record number and date |
| `scripts/test_check_evidence_binding.py` | `SamExtractRoute`, 9 tests |
| `docs/SCHEMA.md` | v1.24.3, §4.13: the row format and rules |
| `DECISIONS.md` | The owner's answer |

## What it refuses

Each of these is a planted test: a D&B-sourced record, a blank source marker, an update before April 4, 2022, an expired registration, a
missing or altered citation, a missing or extra field, a mailing address, the SAM.gov API, a claim other than address or existence, an
organization row, and a wrong name, street, city or ZIP. A site label, a parent's name and an address that fits two records also fail.
One test switches `judge_sam` off and shows that the defects it owns then pass.

Reviewers refuted the company-code route in PR #675 with mixed citations and free text that contradicted the quote. The same attacks were
run here. Mixed citations never passed. Free text did, so the row's form is now fixed: empty notes and one set phrase before the quote.
A path outside the SAM folder, an extract dated in the future and an observed date that differs from the update are refused too.

Not checked here: whether the cited line really holds the quoted record. The data batch must replay every row against the stored file.

The extract has two D&B markers. The first, "D&B Open Data Flag", never reads Y in the November 1 file, so the November test on it could
never fire. The gate reads the second, "Entity EVS Source": 466 records say D&B and about 81,000 are blank.

## What it opens

- **Blank Ohio streets:** 55 sites have SAM.gov as the only agreeing source. 32 pass this route and the street batch's own holds, 2 of them
  in PIC-18. Of the other 23: 8 differ in city or ZIP, 5 share a street with another site or conflict with their notes, 4 may be a
  person, 3 have an expired registration and 3 have a blank source marker.
- **The Smithers lab in Ravenna:** its registration passes (Smithers MSE Inc., updated December 24, 2025).
- **Existing evidence:** all 48,083 rows get the same verdict before and after.

For the 32 streets SAM.gov is the only source. A registration is the entity's own statement, and it can name an office. The data batch
that uses this route gets its own review.

## Check

```sh
cd scripts && python3 -B -m unittest test_check_evidence_binding.SamExtractRoute
```
