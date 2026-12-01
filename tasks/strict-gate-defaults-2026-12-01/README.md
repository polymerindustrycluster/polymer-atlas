# Strict filing gate defaults, stage 2

Builder is atlas-p2-strict-s2 (Codex, OpenAI). The source is the held stage 1 packet at
`persist/strict-defaults-2026-11-26/` in the controller's thread storage, including
`strict_prototype.py`, `today_verdicts.csv` and `replay.csv`. The PR adds or changes zero evidence
rows at every tier and makes no inclusion decisions.

The acceptance criteria in [PREREG.md](PREREG.md) had SHA-256
`b9ddfeb2e38c1d26834dc06a0366072dd4fad09964b6763804aaaf05f948161b` before scoring.

## Admission controls

Run `python3 tasks/strict-gate-defaults-2026-12-01/check.py`. It uses the normal `--new-since`
entry point with synthetic base and head inputs. The original gate passed all 11 planted rows.
The strict gate caught all 11 and passed all three controls. The multi-site organization was
HELD. The changed-class plant was an edit to an existing row. An identical old ECHO row in
base and head stayed outside the gate.

## Main replay for the weekly repair batch

Run `python3 scripts/check_evidence_binding.py --all --head ef701956 --out verdicts.csv` on the
original gate and on the stage 2 gate. The strict run used 2026-12-01 as the as-of date.
Both runs judged the same 47,833 evidence row IDs, each unique. The original gate's verdicts
matched the stage 1 baseline on every ID. Of the 165 original filing and registry PASS rows,
125 kept PASS and 40 failed the strict floor (37 FAIL and 3 HELD). Every other verdict stayed
the same. [Repair list](repair.csv).

Stage 1 demoted 42. Two ECHO rows, EVD-483107 and EVD-483108, passed stage 2 because their
`observed_date` satisfied the age check. Both had failed only `age_not_stated` in stage 1.
The remaining 40 IDs match the stage 1 demotions exactly.
