# Binding-gate route for SAM.gov addresses · December 23, 2026

Built by: Claude Code (Anthropic)

ATLAS-26. Claim `atlas-gate-sam-extract-1223`. First user: John at PIC, looking up where a plant is.

The owner let the public SAM.gov extract be quoted on November 22. The gate had no route for it, so no such row could pass. This adds
the route. No evidence row or data row changes.

| File | Change |
|---|---|
| `scripts/check_evidence_binding.py` | One source family and `judge_sam`; the filing checks learn its record number and date |
| `scripts/test_check_evidence_binding.py` | `SamExtractRoute`, 12 tests |
| `docs/SCHEMA.md` | v1.24.3, §4.13: the row format and rules |
| `DECISIONS.md` | The owner's answer |

## What it refuses

Each of these is a planted test: a D&B-sourced record, a blank source marker, an update before April 4, 2022, an expired registration, a
missing or altered citation, a missing or extra field, a mailing address, the SAM.gov API, a claim other than address or existence, an
organization row, and a wrong name, street, city or ZIP. A site label, a parent's name and an address that fits two records also fail.
One test switches `judge_sam` off and shows that the defects it owns then pass.

Reviewers refuted the company-code route in PR #675 with mixed citations and free text that contradicted the quote. The same attacks were
run here, and free text did pass, so the row's form is now fixed: empty notes and one set phrase before the quote. A path outside the SAM
folder, an extract dated in the future and an observed date that differs from the update are refused too.

**Review round 1 (Codex, deep, December 23): REFUTE at `64dc025f`, nine false passes.** All nine are now planted tests: text hidden in the
trade name, a missing legal name, another company's legal name, a dropped word, a path with no file, a mailing address role, a malformed
ZIP, suite 500/A against 500/B, and a SAM.gov record cited behind FMCSA's name. The last one also passed on `main`, for any claim. The
quote must now match one strict form, without the trade name, and the street is compared whole.

Follow-up, not fixed: the "extract dated in the future" test reads today's date, so a replay set to an earlier date can accept a later extract.

Not checked here: whether the cited line really holds the quoted record. The data batch must replay every row against the stored file.

The extract has two D&B markers. The first, "D&B Open Data Flag", never reads Y in the November 1 file, so the November test on it could
never fire. The gate reads the second, "Entity EVS Source": 466 records say D&B and about 81,000 are blank.

## What it opens

- **Blank Ohio streets:** 55 sites have SAM.gov as the only agreeing source. 30 pass this route and the street batch's own holds, 2 of them
  in PIC-18. Of the other 25: 8 differ in city or ZIP, 5 share a street with another site or conflict with their notes, 4 may be a
  person, 3 have an expired registration, 3 have a blank source marker and 2 match only by a trade name.
- **The Smithers lab in Ravenna:** its registration passes (Smithers MSE Inc., updated December 24, 2025).
- **Existing evidence:** all 48,083 rows get the same verdict before and after.

For the 30 streets SAM.gov is the only source. A registration is the entity's own statement, and it can name an office. The data batch
that uses this route gets its own review.

## Check

```sh
cd scripts && python3 -B -m unittest test_check_evidence_binding.SamExtractRoute
```
