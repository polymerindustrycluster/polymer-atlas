# Gate route for library directory `size_band` rows

Built by: Claude Sonnet 5.5 (Claude Code), thread thr_egevepa6wf. Non-data PR: no evidence row and no data row changes.

Spec: `docs/SCHEMA.md` §1 R13 source 5 and §4.13 "Library directory `size_band` rows [v1.22.0]" (owner rulings 2026-12-04, 2026-12-05).
Code: `judge_directory`, `directory_result` and `directory_form_problem` in `scripts/check_evidence_binding.py`; the V-22 and V-23
exceptions in `scripts/validate.py`; tests `LibraryDirectoryRoute` (gate) and two `test_v22_v23_*` tests (validator).

`mutations.py` turns each guarding leg off in a temp copy of `scripts/`, runs the tests, and requires the named test to fail
(the unmodified copy must pass first). `python3 tasks/gate-directory-band-2026-12-05/mutations.py` runs all 33 mutations;
name one or more to run those. Most of the four minutes is `validate.py`.
