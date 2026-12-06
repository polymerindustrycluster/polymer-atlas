# Gate route for library directory `size_band` rows

Built by: Claude Sonnet 5.5 (Claude Code), thread thr_egevepa6wf. Non-data PR: no evidence row and no data row changes.

Spec: `docs/SCHEMA.md` §1 R13 source 5 and §4.13 "Library directory `size_band` rows [v1.22.0]" (owner rulings 2026-12-04, 2026-12-05).
Code: `judge_directory`, `judge_directory_record`, `directory_values_held`, `directory_result` and `directory_form_problem` in
`scripts/check_evidence_binding.py`; the V-22 and V-23 exceptions in `scripts/validate.py`; tests `LibraryDirectoryRoute` (gate) and
three `test_v22_*`/`test_v23_*`/`test_v22_v23_*` tests (validator).

`mutations.py` turns each guarding leg off in a temp copy of `scripts/`, runs the tests, and requires every named test to FAIL on an
assertion (the unmodified copy must pass first). A test that raises counts for nothing: the runner lists it and the mutation stands
as SURVIVED. `python3 tasks/gate-directory-band-2026-12-05/mutations.py` runs all of them; name one or more to run those.
Two legs have no mutation alone because another leg repeats them (the ZIP5 equality in `directory_values_held`, and V-23's test of
the locator, which `directory_form_problem` rejects first); the pair `v23_whole_ref_and_locator_off` turns both off.
