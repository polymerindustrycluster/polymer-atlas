# Audit record: corrections from the late second reading

Label: claude-code late-review-fixes-2026-12-25
Result: PASS
Sample: all 99 instruments whose access or class changes, read against the saved pages. The dates, page notes, trade name and log lines are checked by `check.py` only.
Reviewers: OpenAI GPT-6.2 Sol, December 25, 2026; Claude (Anthropic), the builder, read every refusal. The coordinating Claude session then read the whole change and found two wrong corrections.

OpenAI read each of the 99 rows twice: once with the value on main, once with the corrected value. It accepted 97 corrected rows whole. For
EQP-000678 it accepted the access and doubts the class (the page says "Twin screw extruder", the row says twin-screw compounder), which this change does not touch. For EQP-000252 it accepted the
access and refused the old class; the new class, `other_specified_in_notes`, is ours and matches how #707 records the same instrument.

It also reviewed the code and notes. Its one point about the data, that an air permit record marked closed does not prove a closed plant, was right, and that evidence row was taken out.

The two wrong corrections were EQP-000757 and EQP-000758 at Miami University. OpenAI had accepted "not stated" for both, but the page tells outside users to ask for rates. They keep "fee for service". The
other 63 rows that go to "not stated" were then searched again, on every saved page of the same hosts, for a rate, fee, price, quote, charge or cost. None states one for its instrument.
