#!/usr/bin/env python3
"""Plant check for the library directory band gate route (SCHEMA §4.13, v1.22.0).

For each leg that guards a planted defect, copy scripts/ to a temp root, turn that one leg off, run the tests, and require every
named test to FAIL on an assertion. A test that ERRORS (an exception) is not a catch: the runner lists it and the mutation
stands as SURVIVED. The unmodified copy runs first and must pass. Every replacement must match exactly once (a miss is an error,
never a silent skip). Exit 0 only if the control passes and every mutation is caught.

  python3 tasks/gate-directory-band-2026-12-05/mutations.py [name ...]     # no name: all; a few minutes

Two legs are not mutated alone because another leg repeats them: the ZIP5 equality in directory_values_held (judge()'s ZIP5 leg
already FAILs a differing ZIP5) and the licensed-name test on the locator in validate.py V-23 (directory_form_problem rejects it
first; `v23_whole_ref_and_locator_off` turns both off).
"""
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
GATE, VAL = "check_evidence_binding.py", "validate.py"
T = "test_check_evidence_binding.LibraryDirectoryRoute"
V = "test_validate.ValidatorMutationTests"
V22 = f"{V}.test_v22_the_library_directory_band_row_is_the_only_directory_size_band_form_admitted"
V23 = f"{V}.test_v23_the_library_directory_row_names_data_axle_only_in_its_literal_prefix"
V2223 = f"{V}.test_v22_v23_the_clean_directory_row_passes_the_whole_validator"
VAL_TESTS = [V22, V23, V2223]
g = lambda old, new: (GATE, old, new)
v = lambda old, new: (VAL, old, new)
FORM_LEG = 'not gate.directory_form_problem(r, zip_required=True)'
PAIR = 'directory_band = directory_form and (te == "supports_C" and site_tier in ("A", "B", "C") or te == "supports_U" and site_tier == "U")'
# name: ([(file, old, new), ...], tests that must FAIL, tests to run)
M = {
    "route_off": ([g('directory = ev["source_class"] == "directory" and ev["claim_type"] == "size_band"', 'directory = False')],
                  ["test_correct_row_passes_only_on_the_base_revision", "test_parent_name_fails"], [T]),
    "needs_base_off": ([g('if not final and not _alone:', 'if False:')], ["test_correct_row_passes_only_on_the_base_revision"], [T]),
    "needs_base_only_when_head_passes": ([g('if not final and not _alone:', 'if not final and not _alone and judge(ev, idx, final=True)[0] == "PASS":')],
                                         ["test_a_same_pr_edit_of_the_site_or_operator_is_held_never_failed"], [T]),
    "table_off": ([g('if ev["record_table"] != "sites":  # an organization row', 'if False:  # an organization row')], ["test_only_employee_band_site_on_a_site_row"], [T]),
    "date_off": ([g('if not ref or not _iso_date(ref[1]) or LICENSED', 'if not ref or LICENSED')], ["test_source_ref_form"], [T]),
    "path_off": ([g('r"(raw/data-axle/[A-Za-z0-9_]', 'r"(raw/[a-z-]+/[A-Za-z0-9_]')], ["test_source_ref_form"], [T]),
    "dotdot_off": ([g('(raw/data-axle/[A-Za-z0-9_][A-Za-z0-9_.-]*/[A-Za-z0-9_][A-Za-z0-9_.-]*) row', '(raw/data-axle/[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+) row')],
                   ["test_source_ref_form"], [T]),
    "row_number_off": ([g(r'''row \d+\)")''', r'''row \w+\)")''')], ["test_source_ref_form"], [T]),
    "locator_licensed_off": ([g(' or LICENSED_SOURCE.search(ref[2])', '')], ["test_source_ref_form"], [T]),
    "detail_exact_off": ([g('DIRECTORY_DETAIL.fullmatch(ev["claim_detail"])  # employee_band_ohio', 'DIRECTORY_DETAIL.match(ev["claim_detail"])  # employee_band_ohio')],
                         ["test_a_headcount_or_any_extra_field_in_the_quote"], [T]),
    "ohio_band_off": ([g('r"employee_band_site=(?P<band>', 'r"employee_band_(?:site|ohio)=(?P<band>')], ["test_only_employee_band_site_on_a_site_row"], [T]),
    "band_vocab_off": ([g('form["band"] not in {name for name, _, _ in ATLAS_BANDS}', 'False')], ["test_only_employee_band_site_on_a_site_row"], [T]),
    "blank_name_street_city_off": ([g('or not all(form[k].strip() for k in ("name", "street", "city"))', '')], ["test_a_blank_quoted_field_is_off_form"], [T]),
    "notes_off": ([g('if ev.get("notes"):', 'if False:')], ["test_nothing_rides_along_in_notes_role_or_date"], [T]),
    "address_role_off": ([g('if ev.get("address_role"):\n        return "directory_address_role"', 'if False:\n        return "directory_address_role"')], ["test_nothing_rides_along_in_notes_role_or_date"], [T]),
    "observed_date_off": ([g('if ev.get("observed_date") != ref[1]:', 'if False:')], ["test_nothing_rides_along_in_notes_role_or_date"], [T]),
    "tier_ab_off": ([g('if effect in ("supports_A", "supports_B"):', 'if False:')], ["test_tier_effect_ceiling"], [T]),
    "tier_effect_vocab_off": ([g('if effect not in ("supports_C", "supports_U"):', 'if False:')], ["test_tier_effect_ceiling"], [T]),
    "c_on_tier_u_off": ([g('if effect == "supports_C" and tier == "U":', 'if False:')], ["test_tier_effect_ceiling"], [T]),
    "supports_u_off": ([g('if effect == "supports_U" and tier != "U":', 'if False:')], ["test_tier_effect_ceiling"], [T]),
    "tier_unreadable_off": ([g('if tier not in ("A", "B", "C", "U"):', 'if False:')], ["test_a_record_field_that_cannot_be_read_never_passes"], [T]),
    "blank_fields_off": ([g('''    if (not all((rec.get(k) or "").strip() for k in ("street_address", "city"))
            or not RECORD_ZIP.fullmatch((rec.get("zip") or "").strip())):''', '    if False:')], ["test_zip"], [T]),
    "zip_unreadable_off": ([g('or not RECORD_ZIP.fullmatch((rec.get("zip") or "").strip())', 'or not zip5(rec.get("zip"))')],
                           ["test_a_record_field_that_cannot_be_read_never_passes"], [T]),
    "label_name_off": ([g('    if strict:\n        held = idx.org_keys(own_org)', '    if ppp:\n        held = idx.org_keys(own_org)')],
                       ["test_name_plus_extra_words_or_a_site_label_fails"], [T]),  # shared with PPP: the site-label leg is the held-key set
    "extra_words_off": ([g('elif not strict and not qkeys & held and table == "sites"', 'elif not ppp and not qkeys & held and table == "sites"')],
                        ["test_name_plus_extra_words_or_a_site_label_fails"], [T]),
    "parent_off": ([g('reasons.append("parent_name_lead")', 'pass')], ["test_parent_name_fails"], [T]),
    "street_off": ([g('why = street_reason(rec.get("street_address"), p["addr"])', 'why = ""')], ["test_street_and_suite"], [T]),
    "suite_off": ([g('units_seen = designators_compare(rec.get("street_address"), street_part(p["addr"]))', 'units_seen = "equal"')], ["test_street_and_suite"], [T]),
    "zip_missing_off": ([g('holds.append(f"{tag}_quote_zip_missing")', 'pass')], ["test_zip"], [T]),
    "zip_differs_off": ([g('reasons.append(f"{tag}_zip_differs")', 'pass')], ["test_zip"], [T]),
    "city_off": ([g('reasons.append(f"{tag}_city_differs")', 'pass')], ["test_city"], [T]),
    "value_check_off": ([g('if directory and not directory_values_held(ev, rec, idx):', 'if False:')], ["test_each_quoted_value_equals_a_held_value"], [T]),
    "value_name_off": ([g('fold(form["name"]) in names and ', 'True and ')], ["test_each_quoted_value_equals_a_held_value"], [T]),
    "value_street_off": ([g('fold(form["street"]) == fold(rec.get("street_address"))', 'True')], ["test_each_quoted_value_equals_a_held_value"], [T]),
    "value_city_off": ([g('fold(form["city"]) == fold(rec.get("city"))', 'True')], ["test_each_quoted_value_equals_a_held_value"], [T]),
    "street_comma_off": ([g('(?P<street>[^;,]+?)', '(?P<street>[^;]+?)')], ["test_the_street_group_holds_no_comma"], [T]),
    "band_field_absent_off": ([g('band = base.get("employee_band_site")', 'band = base.get("employee_band_site") or ""')],
                              ["test_a_record_field_that_cannot_be_read_never_passes"], [T]),
    "band_blank_off": ([g('if band.strip():', 'if False:')], ["test_band_already_set_at_the_base_is_held"], [T]),
    "identity_off": ([g('if directory_ident(base_idx, base) != directory_ident(idx, head):', 'if False:')],
                     ["test_a_same_pr_edit_of_the_site_or_operator_is_held_never_failed"], [T]),
    "ident_names_off": ([g('held = tuple(sorted({fold(n) for n in record_names(idx.orgs.get(site.get("org_id"), {}))}))', 'held = ()')],
                        ["test_the_name_must_be_held_at_the_base_and_at_the_head"], [T]),
    "ident_tier_off": ([g('"city", "state", "verification_tier"))', '"city", "state"))')],
                       ["test_a_same_pr_edit_of_the_site_or_operator_is_held_never_failed"], [T]),
    "ident_zip_off": ([g('            zip5(site.get("zip")), held)', '            "", held)')],
                      ["test_a_same_pr_edit_of_the_site_or_operator_is_held_never_failed"], [T]),
    "base_judge_off": ([g('for index in (base_idx, idx):', 'for index in (idx, idx):')],
                       ["test_the_base_verdict_stands_when_nothing_in_the_identity_changed"], [T]),
    "head_judge_off": ([g('for index in (base_idx, idx):', 'for index in (base_idx, base_idx):')],
                       ["test_the_base_verdict_stands_when_nothing_in_the_identity_changed"], [T]),
    "site_at_base_off": ([g('base, head = base_idx.sites.get(rid), idx.sites.get(rid)', 'base, head = base_idx.sites.get(rid, idx.sites.get(rid)), idx.sites.get(rid)')],
                         ["test_site_not_held_at_the_base_is_held"], [T]),
    "two_records_off": ([g('        if others:\n            info["also_passes_on"]', '        if False:\n            info["also_passes_on"]')],
                        ["test_the_same_quote_on_two_sites_is_held"], [T]),
    "two_records_tier_off": ([g('tier_legs=not _alone', 'tier_legs=True')], ["test_the_same_quote_on_a_site_of_another_tier_is_held"], [T]),
    "locator_off": ([g('if any(e["source_ref"] == ev["source_ref"] and e["record_id"] != rid for e in all_evs):', 'if False:')],
                    ["test_one_cited_row_fills_one_site"], [T]),
    "locator_base_rows_off": ([g('[*base_evs, *head_evs]', '[*head_evs]')], ["test_one_cited_row_fills_one_site"], [T]),
    "locator_head_rows_off": ([g('[*base_evs, *head_evs]', '[*base_evs]')], ["test_one_cited_row_fills_one_site"], [T]),
    "prefix_alone_opens": ([g('fam = DIRECTORY_FAMILY if directory else family_of(src)', 'fam = DIRECTORY_FAMILY if src.startswith(DIRECTORY_PREFIX) else family_of(src)')],
                           ["test_other_directory_rows_stay_unread"], [T]),
    "v22_exception_off": ([v(PAIR, 'directory_band = False and directory_form')], ["test_v22_v23_the_clean_directory_row_passes_the_whole_validator"], VAL_TESTS),
    "v22_form_off": ([v(FORM_LEG, 'True')], [V22], VAL_TESTS),
    "v22_zip_off": ([v(FORM_LEG, 'not gate.directory_form_problem(r)')], [V22], VAL_TESTS),
    "v22_pairing_off": ([v(PAIR, 'directory_band = directory_form')], [V22], VAL_TESTS),
    "v22_pair_c_off": ([v('te == "supports_C" and site_tier in ("A", "B", "C")', 'te == "supports_C"')], [V22], VAL_TESTS),
    "v22_pair_u_off": ([v('te == "supports_U" and site_tier == "U"', 'te == "supports_U"')], [V22], VAL_TESTS),
    "v22_missing_site_off": ([v('site_tier in ("A", "B", "C")', 'site_tier != "U"')], [V22], VAL_TESTS),
    "v23_exception_off": ([v('sref.removeprefix(gate.DIRECTORY_REF_PREFIX) if directory_band else sref', 'sref')], [V2223], VAL_TESTS),
    "v23_exception_wide": ([v('sref.removeprefix(gate.DIRECTORY_REF_PREFIX) if directory_band else sref', '"" if sc == "directory" else sref')], [V23], VAL_TESTS),
    "v23_whole_ref_and_locator_off": ([v('sref.removeprefix(gate.DIRECTORY_REF_PREFIX) if directory_band else sref', '"" if directory_band else sref'),
                                       g(' or LICENSED_SOURCE.search(ref[2])', '')], [V23], VAL_TESTS),
}


def run(edits, tests):
    """Exit code, the names of the tests that failed an assertion and of those that raised, from a temp root holding a copy of
    scripts/ with `edits` applied."""
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        shutil.copytree(ROOT / "scripts", root / "scripts", ignore=shutil.ignore_patterns("__pycache__"))
        for entry in ROOT.iterdir():
            if entry.name not in ("scripts", ".git") and not (root / entry.name).exists():
                (root / entry.name).symlink_to(entry)  # data/, tasks/, docs/ are read, never written
        texts = {f: (root / "scripts" / f).read_text() for f in {e[0] for e in edits}}
        for file, old, new in edits:
            if texts[file].count(old) != 1:
                sys.exit(f"mutation does not match once in {file} ({texts[file].count(old)}x): {old[:70]!r}")
            texts[file] = texts[file].replace(old, new)
        for file, text in texts.items():
            (root / "scripts" / file).write_text(text)
        p = subprocess.run([sys.executable, "-m", "unittest", *tests], cwd=root / "scripts", capture_output=True, text=True)
        found = re.findall(r"^(FAIL|ERROR): (\w+)", p.stderr, re.M)
        return p.returncode, {n for k, n in found if k == "FAIL"}, {n for k, n in found if k == "ERROR"}


def main(names):
    code, failed, errored = run([], [T, *VAL_TESTS])
    print(f"control (unmodified copy): exit {code}, failed {sorted(failed)}, errored {sorted(errored)}")
    bad = code != 0
    for name in names or M:
        edits, expect, tests = M[name]
        code, failed, errored = run(edits, tests)
        short = {e.rsplit(".", 1)[-1] for e in expect}
        caught = code != 0 and short <= failed  # an ERROR is not a catch
        bad |= not caught
        note = f"; ERRORED, not counted: {', '.join(sorted(errored))}" if errored else ""
        print(f"{'caught  ' if caught else 'SURVIVED'} {name:30s} exit {code}; failed: {', '.join(sorted(failed)) or 'none'}{note}")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
