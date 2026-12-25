# Audit record: corrections from the late second reading

Label: claude-code late-review-fixes-2026-12-25
Result: PASS
Sample: all 101 instruments whose access or class changes, read against the saved pages. The dates, page notes, trade name and log lines are checked by `check.py` only.
Reviewers: OpenAI GPT-6.2 Sol, December 25, 2026; Claude (Anthropic), the builder, read every refusal. No separate Claude reviewer has read this change.

OpenAI read each of the 101 rows twice: once with the value on main, once with the corrected value. It accepted 99 corrected rows whole. For
EQP-000678 it accepted the access and doubts the class (the page says "Twin screw extruder", the row says twin-screw compounder), which this change does not touch. For EQP-000252 it accepted the
access and refused the old class; the new class, `other_specified_in_notes`, is ours and matches how #707 records the same instrument.

It also reviewed the code and notes. Its one point about the data, that an air permit record marked closed does not prove a closed plant, was right, and that evidence row was taken out.
