# Gate route for library directory `size_band` rows

Built by: Claude Sonnet 5.5 (Claude Code), thread thr_egevepa6wf. Non-data PR: no evidence row and no data row changes.

Spec: `docs/SCHEMA.md` §1 R13 source 5 and §4.13 "Library directory `size_band` rows [v1.22.0]" (owner rulings 2026-12-04, 2026-12-05).
Code: `judge_directory`, `judge_directory_record`, `directory_values_held`, `directory_names`, `directory_locator`, `directory_result` and `directory_form_problem` in
`scripts/check_evidence_binding.py`; the V-22 and V-23 exceptions in `scripts/validate.py`; tests `LibraryDirectoryRoute` (gate) and
three `test_v22_*`/`test_v23_*`/`test_v22_v23_*` tests (validator).

`mutations.py` turns each guarding leg off in a temp copy of `scripts/` and runs the tests in a subprocess that records each
test's outcome (ok, fail, error, skip). A mutation is caught only when every test it names ran and failed on an assertion whose
message carries the text the mutation names. A test that errors, is skipped or is missing, named or not, in the control or in a
mutation run, is an error: the runner names it and exits 1. The unmodified copy runs first and must pass with no failure, error
or skip. Three runner plants then run, and the runner must report each as planted: a validator that raises before V-22 and V-23
run is not a catch, a skipped `test_the_pr_gate_end_to_end` is an error, and a renamed named test is an error.
`python3 tasks/gate-directory-band-2026-12-05/mutations.py` runs all of them; name one or more mutations to run those; `--report`
prints each failing test's message, to choose the text a mutation names.
Two legs have no mutation alone because another leg repeats them (the ZIP5 equality in `directory_values_held`, and V-23's test of
the locator, which `directory_form_problem` rejects first); the pair `v23_whole_ref_and_locator_off` turns both off.
