#!/usr/bin/env python3
"""Plant check for the library directory band gate route (SCHEMA §4.13, v1.22.0).

For each leg that guards a planted defect, copy scripts/ to a temp root, turn that one leg off, run the tests in a subprocess
that records each test's outcome (ok, fail, error, skip), and read the outcomes. A mutation is CAUGHT only when every test it
names RAN and FAILED on an assertion whose message carries the text the mutation names. Anything else about the run is an
ERROR and the runner exits 1 and names it: a test that errors, is skipped, or is missing (named or not, in the control or in a
mutation run); a test that appears from nowhere; a mutation that does not match once. The unmodified copy runs first and must
pass with no failure, error or skip. Then the runner plants (RUNNER_PLANTS) run: runs the runner itself must flag, each with the
outcome it must report (a crashed validator is not a catch; a skipped end-to-end test is an error).

  python3 tasks/gate-directory-band-2026-12-05/mutations.py [name ...]     # no name: all, 4 at a time; a few minutes
  python3 tasks/gate-directory-band-2026-12-05/mutations.py --report [name ...]   # print each failing test's message, to choose the text

Two legs are not mutated alone because another leg repeats them: the ZIP5 equality in directory_values_held (judge()'s ZIP5 leg
already FAILs a differing ZIP5) and the licensed-name test on the locator in validate.py V-23 (directory_form_problem rejects it
first; `v23_whole_ref_and_locator_off` turns both off).
"""
import json
import re
import shutil
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
GATE, VAL, TEST = "check_evidence_binding.py", "validate.py", "test_check_evidence_binding.py"
T = "test_check_evidence_binding.LibraryDirectoryRoute"
V = "test_validate.ValidatorMutationTests"
V22 = f"{V}.test_v22_the_library_directory_band_row_is_the_only_directory_size_band_form_admitted"
V23 = f"{V}.test_v23_the_library_directory_row_names_data_axle_only_in_its_literal_prefix"
V2223 = f"{V}.test_v22_v23_the_clean_directory_row_passes_the_whole_validator"
VH = f"{V}.test_v22_every_evidence_shard_has_the_same_header"
VAL_TESTS = [V22, V23, V2223, VH]
g = lambda old, new: (GATE, old, new)
v = lambda old, new: (VAL, old, new)
t = lambda old, new: (TEST, old, new)
mt = lambda old, new: ("matching.py", old, new)
CONTROL_TESTS = [T, *VAL_TESTS]
FORM_LEG = 'not gate.directory_form_problem(r, zip_required=True)'
PAIR = 'directory_band = directory_form and (te == "supports_C" and site_tier in ("A", "B", "C") or te == "supports_U" and site_tier == "U")'
# name: ([(file in scripts/, old, new), ...], [(test, text its assertion message must carry), ...], tests to run)
M = {
    "route_off": ([g('directory = ev["source_class"] == "directory" and ev["claim_type"] == "size_band"', 'directory = False')],
                  [('test_correct_row_passes_only_on_the_base_revision', "!= ('PASS', 'directory_band_bound')"), ('test_parent_name_fails', "!= ('FAIL', 'parent_name_lead')")], [T]),
    "needs_base_off": ([g('if not final and not _alone:', 'if False:')], [('test_correct_row_passes_only_on_the_base_revision', "('PASS', '') != ('PASS', 'directory_band_bound')")], [T]),
    "needs_base_only_when_head_passes": ([g('if not final and not _alone:', 'if not final and not _alone and judge(ev, idx, final=True)[0] == "PASS":')],
                                         [('test_a_same_pr_edit_of_the_site_or_operator_is_held_never_failed', 'wanted HELD directory_identity_changed_in_pr')], [T]),
    "table_off": ([g('if ev["record_table"] != "sites":  # an organization row', 'if False:  # an organization row')], [('test_only_employee_band_site_on_a_site_row', "!= ('UNINSPECTABLE', 'directory_record_table')")], [T]),
    "date_off": ([g('if not ref or not _iso_date(ref[1]) or LICENSED', 'if not ref or LICENSED')], [('test_source_ref_form', 'read 2026-13-45')], [T]),
    "path_off": ([g('r"(raw/data-axle/[A-Za-z0-9_]', 'r"(raw/[a-z-]+/[A-Za-z0-9_]')], [('test_source_ref_form', 'raw/other/')], [T]),
    "dotdot_off": ([g('(raw/data-axle/[A-Za-z0-9_][A-Za-z0-9_.-]*/[A-Za-z0-9_][A-Za-z0-9_.-]*) row', '(raw/data-axle/[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+) row')],
                   [('test_source_ref_form', 'raw/data-axle/..')], [T]),
    "row_number_off": ([g(r'''row (?:0|[1-9][0-9]*)\)")''', r'''row \w+\)")''')], [('test_source_ref_form', 'row ten)')], [T]),
    "locator_licensed_off": ([g(' or LICENSED_SOURCE.search(ref[2])', '')], [('test_source_ref_form', 'ZoomInfo.csv row 17)')], [T]),
    "detail_exact_off": ([g('DIRECTORY_DETAIL.fullmatch(ev["claim_detail"])  # employee_band_ohio', 'DIRECTORY_DETAIL.match(ev["claim_detail"])  # employee_band_ohio')],
                         [('test_a_headcount_or_any_extra_field_in_the_quote', '; employees: 25')], [T]),
    "ohio_band_off": ([g('r"employee_band_site=(?P<band>', 'r"employee_band_(?:site|ohio)=(?P<band>')], [('test_only_employee_band_site_on_a_site_row', "('PASS', 'directory_band_bound') != ('UNINSPECTABLE', 'directory_claim_detail')")], [T]),
    "band_vocab_off": ([g('form["band"] not in {name for name, _, _ in ATLAS_BANDS}', 'False')], [('test_only_employee_band_site_on_a_site_row', "('PASS', 'directory_band_bound') != ('UNINSPECTABLE', 'directory_claim_detail')")], [T]),
    "blank_name_street_city_off": ([g('or not all(form[k].strip() for k in ("name", "street", "city"))', '')], [('test_a_blank_quoted_field_is_off_form', "{'name': ' '}")], [T]),
    "notes_off": ([g('if ev.get("notes"):', 'if False:')], [('test_nothing_rides_along_in_notes_role_or_date', "'directory_notes')")], [T]),
    "address_role_off": ([g('if ev.get("address_role"):\n        return "directory_address_role"', 'if False:\n        return "directory_address_role"')], [('test_nothing_rides_along_in_notes_role_or_date', "!= ('UNINSPECTABLE', 'directory_address_role')")], [T]),
    "observed_date_off": ([g('if ev.get("observed_date") != ref[1]:', 'if False:')], [('test_nothing_rides_along_in_notes_role_or_date', "!= ('UNINSPECTABLE', 'directory_observed_date')")], [T]),
    "tier_ab_off": ([g('if effect in ("supports_A", "supports_B"):', 'if False:')], [('test_tier_effect_ceiling', "!= ('FAIL', 'directory_tier_effect_above_ceiling')")], [T]),
    "tier_effect_vocab_off": ([g('if effect not in ("supports_C", "supports_U"):', 'if False:')], [('test_tier_effect_ceiling', "!= ('UNINSPECTABLE', 'directory_tier_effect')")], [T]),
    "c_on_tier_u_off": ([g('if effect == "supports_C" and tier == "U":', 'if False:')], [('test_tier_effect_ceiling', "('PASS', 'directory_band_bound') != ('FAIL', 'directory_tier_effect_above_ceiling')")], [T]),
    "supports_u_off": ([g('if effect == "supports_U" and tier != "U":', 'if False:')], [('test_tier_effect_ceiling', 'wanted HELD directory_supports_u_off_tier_u')], [T]),
    "tier_unreadable_off": ([g('if tier not in ("A", "B", "C", "U"):', 'if False:')], [('test_a_record_field_that_cannot_be_read_never_passes', 'wanted HELD directory_record_tier_unreadable')], [T]),
    "blank_fields_off": ([g('''    if (not all((rec.get(k) or "").strip() for k in ("street_address", "city"))
            or not record_zip5(rec.get("zip"))):''', '    if False:')], [('test_zip', 'wanted HELD directory_record_street_city_or_zip_unreadable')], [T]),
    "zip_unreadable_off": ([g('or not record_zip5(rec.get("zip"))', 'or not (rec.get("zip") or "").strip()')],
                           [('test_a_record_field_that_cannot_be_read_never_passes', 'wanted HELD directory_record_street_city_or_zip_unreadable')], [T]),
    "label_name_off": ([g('    if strict:\n        held = idx.org_keys(own_org)', '    if ppp:\n        held = idx.org_keys(own_org)')],
                       [('test_name_plus_extra_words_or_a_site_label_fails', "!= ('FAIL', 'name_not_held')")], [T]),  # shared with PPP: the site-label leg is the held-key set
    "extra_words_off": ([g('elif not strict and not qkeys & held and table == "sites"', 'elif not ppp and not qkeys & held and table == "sites"')],
                        [('test_name_plus_extra_words_or_a_site_label_fails', "!= ('FAIL', 'name_not_held')")], [T]),
    "parent_off": ([g('reasons.append("parent_name_lead")', 'pass')], [('test_parent_name_fails', "!= ('FAIL', 'parent_name_lead')")], [T]),
    "street_off": ([g('why = street_reason(rec.get("street_address"), p["addr"])', 'why = ""')], [('test_street_and_suite', "!= ('FAIL', 'street_differs')")], [T]),
    "suite_off": ([g('units_seen = designators_compare(unit_text(rec.get("street_address"), directory), unit_text(street_part(p["addr"]), directory))', 'units_seen = "equal"')], [('test_street_and_suite', 'wanted HELD designator_not_on_both_sides')], [T]),
    "zip_missing_off": ([g('holds.append(f"{tag}_quote_zip_missing")', 'pass')], [('test_zip', 'wanted HELD directory_quote_zip_missing')], [T]),
    "zip_differs_off": ([g('reasons.append(f"{tag}_zip_differs")', 'pass')], [('test_zip', "!= ('FAIL', 'directory_zip_differs')")], [T]),
    "city_off": ([g('reasons.append(f"{tag}_city_differs")', 'pass')], [('test_city', "!= ('FAIL', 'directory_city_differs')")], [T]),
    "value_check_off": ([g('if directory and not directory_values_held(ev, rec, idx):', 'if False:')], [('test_each_quoted_value_equals_a_held_value', "!= ('HELD', 'directory_quote_not_held_value')")], [T]),
    "value_name_off": ([g('name_spelling(form["name"]) in held and ', 'True and ')], [('test_each_quoted_value_equals_a_held_value', "!= ('HELD', 'directory_quote_not_held_value')")], [T]),
    "value_street_off": ([g('street_spelling(form["street"]) == street_spelling(rec.get("street_address"))', 'True')], [('test_each_quoted_value_equals_a_held_value', "!= ('HELD', 'directory_quote_not_held_value')")], [T]),
    "value_city_off": ([g('fold(form["city"]) == fold(rec.get("city"))', 'True')], [('test_each_quoted_value_equals_a_held_value', "!= ('HELD', 'directory_quote_not_held_value')")], [T]),
    # v1.22.1, owner ruling 2026-12-06 14:33: the spelling fold must not read more than spelling as equal
    "spelling_name_ending_dropped": ([g('" ".join(words[:end] + [NAME_ENDINGS.get(w, w) for w in words[end:]])', '" ".join(words[:end])')],
                                     [('test_what_spelling_does_not_fold_stays_held_or_fails', 'an ending on the held side only')], [T]),
    "spelling_name_ending_anywhere": ([g('    end = len(words)\n', '    end = 0\n')],
                                      [('test_what_spelling_does_not_fold_stays_held_or_fails', 'a long ending that is not at the end')], [T]),
    "spelling_street_by_street_key": ([g('street_spelling(form["street"]) == street_spelling(rec.get("street_address"))', 'street_key(form["street"]) == street_key(rec.get("street_address"))')],
                                      [('test_what_spelling_does_not_fold_stays_held_or_fails', "an ordinal's suffix cut")], [T]),
    "spelling_street_suffix_off": ([g('SUFFIX.get(t, t) for t in line[:cut].replace(".", "").split()', 't for t in line[:cut].replace(".", "").split()')],
                                   [('test_spelling_passes', 'street suffix and direction')], [T]),
    "spelling_street_period_off": ([g('line[:cut].replace(".", "").split()', 'line[:cut].split()')],
                                   [('test_spelling_passes', 'street periods')], [T]),
    # #609 round 1: the suite or unit part is exact, and only ASCII punctuation is a space in a name
    "spelling_unit_split_off": ([g('cut = unit.start() if unit else len(line)', 'cut = len(line)')],
                                [('test_what_spelling_does_not_fold_stays_held_or_fails', 'a period moved inside a suite')], [T]),
    "spelling_unit_part_read_as_street": ([g('.split()), line[cut:]', '.split()), " ".join(SUFFIX.get(t, t) for t in line[cut:].replace(".", "").split())')],
                                          [('test_what_spelling_does_not_fold_stays_held_or_fails', 'a suffix word inside a suite part')], [T]),
    "spelling_name_any_mark_is_a_space": ([g('marks = "[" + re.escape(string.punctuation) + "]"', 'marks = r"[^\\w\\s]|_"')],
                                          [('test_what_spelling_does_not_fold_stays_held_or_fails', 'a symbol that is not ASCII punctuation')], [T]),
    "street_comma_off": ([g('(?P<street>[^;,]+?)', '(?P<street>[^;]+?)')], [('test_the_street_group_holds_no_comma', "!= ('UNINSPECTABLE', 'directory_claim_detail')")], [T]),
    "band_field_absent_off": ([g('band = base.get("employee_band_site")', 'band = base.get("employee_band_site") or ""')],
                              [('test_a_record_field_that_cannot_be_read_never_passes', 'wanted HELD directory_band_field_absent_at_base')], [T]),
    "band_blank_off": ([g('if band.strip():', 'if False:')], [('test_band_already_set_at_the_base_is_held', 'wanted HELD directory_band_not_blank_at_base')], [T]),
    "identity_off": ([g('if directory_ident(base_idx, base) != directory_ident(idx, head):', 'if False:')],
                     [('test_a_same_pr_edit_of_the_site_or_operator_is_held_never_failed', 'wanted HELD directory_identity_changed_in_pr')], [T]),
    "ident_names_off": ([g('held = tuple(sorted(directory_names(idx, site.get("org_id"))))', 'held = ()')],
                        [('test_the_name_must_be_held_at_the_base_and_at_the_head', 'wanted HELD directory_identity_changed_in_pr')], [T]),
    "ident_tier_off": ([g('"city", "state", "verification_tier"))', '"city", "state"))')],
                       [('test_a_same_pr_edit_of_the_site_or_operator_is_held_never_failed', 'wanted HELD directory_identity_changed_in_pr')], [T]),
    "ident_zip_off": ([g('            record_zip5(site.get("zip")), held)', '            "", held)')],
                      [('test_a_same_pr_edit_of_the_site_or_operator_is_held_never_failed', 'wanted HELD directory_identity_changed_in_pr')], [T]),
    "base_judge_off": ([g('for index in (base_idx, idx):', 'for index in (idx, idx):')],
                       [('test_the_base_verdict_stands_when_nothing_in_the_identity_changed', 'wanted HELD passes_on_two_records')], [T]),
    "head_judge_off": ([g('for index in (base_idx, idx):', 'for index in (base_idx, base_idx):')],
                       [('test_the_base_verdict_stands_when_nothing_in_the_identity_changed', 'wanted HELD passes_on_two_records')], [T]),
    "site_at_base_off": ([g('base, head = base_idx.sites.get(rid), idx.sites.get(rid)', 'base, head = base_idx.sites.get(rid, idx.sites.get(rid)), idx.sites.get(rid)')],
                         [('test_site_not_held_at_the_base_is_held', 'wanted HELD directory_site_not_at_base')], [T]),
    "two_records_off": ([g('        if others:\n            info["also_passes_on"]', '        if False:\n            info["also_passes_on"]')],
                        [('test_the_same_quote_on_two_sites_is_held', 'wanted HELD passes_on_two_records')], [T]),
    "two_records_tier_off": ([g('tier_legs=not _alone', 'tier_legs=True')], [('test_the_same_quote_on_a_site_of_another_tier_is_held', 'wanted HELD passes_on_two_records')], [T]),
    "locator_off": ([g('if any(e["record_id"] != rid and directory_locators(e.get("source_ref")) & directory_locators(ev["source_ref"]) for e in all_evs):', 'if False:')],
                    [('test_one_cited_row_fills_one_site', 'wanted HELD directory_locator_cited_for_another_record'), ('test_the_same_private_row_cited_for_two_sites_is_held_whatever_the_date_or_spelling', 'wanted HELD directory_locator_cited_for_another_record')], [T]),
    "locator_base_rows_off": ([g('[*base_evs, *head_evs]', '[*head_evs]')], [('test_one_cited_row_fills_one_site', 'wanted HELD directory_locator_cited_for_another_record'), ('test_the_same_private_row_cited_for_two_sites_is_held_whatever_the_date_or_spelling', 'wanted HELD directory_locator_cited_for_another_record')], [T]),
    "locator_head_rows_off": ([g('[*base_evs, *head_evs]', '[*base_evs]')], [('test_one_cited_row_fills_one_site', 'wanted HELD directory_locator_cited_for_another_record'), ('test_the_same_private_row_cited_for_two_sites_is_held_whatever_the_date_or_spelling', 'wanted HELD directory_locator_cited_for_another_record')], [T]),
    "prefix_alone_opens": ([g('fam = DIRECTORY_FAMILY if directory else family_of(src)', 'fam = DIRECTORY_FAMILY if src.startswith(DIRECTORY_PREFIX) else family_of(src)')],
                           [('test_other_directory_rows_stay_unread', "('PASS',) != ('UNINSPECTABLE',)")], [T]),
    "v22_exception_off": ([v(PAIR, 'directory_band = False and directory_form')], [(V2223, 'row carries supports_C on a site of tier A, B or C')], VAL_TESTS),
    "v22_form_off": ([v(FORM_LEG, 'True')], [(V22, 'raised no V-22 size_band message')], VAL_TESTS),
    "v22_zip_off": ([v(FORM_LEG, 'not gate.directory_form_problem(r)')], [(V22, 'raised no V-22 size_band message')], VAL_TESTS),
    "v22_pairing_off": ([v(PAIR, 'directory_band = directory_form')], [(V22, 'raised no V-22 tier-pairing message')], VAL_TESTS),
    "v22_pair_c_off": ([v('te == "supports_C" and site_tier in ("A", "B", "C")', 'te == "supports_C"')], [(V22, 'raised no V-22 tier-pairing message')], VAL_TESTS),
    "v22_pair_u_off": ([v('te == "supports_U" and site_tier == "U"', 'te == "supports_U"')], [(V22, 'raised no V-22 tier-pairing message')], VAL_TESTS),
    "v22_missing_site_off": ([v('site_tier in ("A", "B", "C")', 'site_tier != "U"')], [(V22, 'raised no V-22 tier-pairing message')], VAL_TESTS),
    "v23_exception_off": ([v('sref.removeprefix(gate.DIRECTORY_REF_PREFIX) if directory_band else sref', 'sref')], [(V2223, 'names a licensed-class source')], VAL_TESTS),
    "v23_exception_wide": ([v('sref.removeprefix(gate.DIRECTORY_REF_PREFIX) if directory_band else sref', '"" if sc == "directory" else sref')], [(V23, 'names a licensed source and raised no V-23 message')], VAL_TESTS),
    "v23_whole_ref_and_locator_off": ([v('sref.removeprefix(gate.DIRECTORY_REF_PREFIX) if directory_band else sref', '"" if directory_band else sref'),
                                       g(' or LICENSED_SOURCE.search(ref[2])', '')], [(V23, 'names a licensed source and raised no V-23 message')], VAL_TESTS),

    # round 2 (Codex #602, findings 1-5): each leg is turned off alone
    "width_off": ([g('if None in ev or None in ev.values():', 'if False:')], [('test_nothing_rides_along_in_any_cell', 'short row')], CONTROL_TESTS),  # a 13th cell is also off columns_off's leg since round 3
    "url_off": ([g('if any(URL_IN_CELL.search(v) for v in ev.values() if isinstance(v, str)):', 'if False:')],
                [('test_nothing_rides_along_in_any_cell', 'URL leading created_by'), (V22, 'https://example.org Invented Resin Works Inc')], CONTROL_TESTS),  # created_by URLs also fail directory_label since round 3
    "www_off": ([g('r"\\b[a-z][a-z0-9+.-]*://|\\bwww\\.|\\bmailto:", re.I)', 'r"\\b[a-z][a-z0-9+.-]*://|\\bmailto:", re.I)')], [('test_nothing_rides_along_in_any_cell', 'bare www in created_by')], [T]),
    "row_leading_zero_off": ([g('row (?:0|[1-9][0-9]*)\\)")', 'row [0-9]+\\)")')], [('test_source_ref_form', 'row 017)')], [T]),
    "locator_whole_ref": ([g('directory_locators(e.get("source_ref")) & directory_locators(ev["source_ref"])', 'e.get("source_ref") == ev["source_ref"]')],
                          [('test_the_same_private_row_cited_for_two_sites_is_held_whatever_the_date_or_spelling', 'another read date')], [T]),
    "locator_form_only": ([g('row ([0-9]+)")  # looser', 'row ([1-9][0-9]*)")  # looser')],
                             [('test_the_same_private_row_cited_for_two_sites_is_held_whatever_the_date_or_spelling', 'row 41 and row 041')], [T]),
    "names_derived": ([g('return {fold(n) for n in (org.get("legal_name"), *tokens_semicolon(org.get("trade_names"))) if fold(n)}',
                         'return {fold(n) for n in record_names(org) if fold(n)}')],
                      [('test_the_name_is_a_literal_held_name_never_a_derived_alias_or_an_office_name', 'wanted HELD directory_quote_not_held_value')], [T]),
    "names_trade_off": ([g('(org.get("legal_name"), *tokens_semicolon(org.get("trade_names")))', '(org.get("legal_name"),)')],
                        [('test_the_name_is_a_literal_held_name_never_a_derived_alias_or_an_office_name', "a trade name, split on ';' and folded")], [T]),
    "zip_placeholder_off": ([g('or not record_zip5(rec.get("zip"))', 'or not re.fullmatch(r"\\d{5}(-\\d{4})?", (rec.get("zip") or "").strip())')],
                            [('test_the_unknown_zip_placeholder_is_unreadable', 'wanted HELD directory_record_street_city_or_zip_unreadable')], [T]),
    "suite_slash_off": ([g('return (street or "").replace("/", "-") if directory else street', 'return street')],
                        [('test_a_different_suite_fails_and_the_same_suite_does_not', '500/B for 500/A')], [T]),
    # Codex #602 round 3 (G1, G2, G4): each new leg off in turn
    "columns_off": ([g('if set(ev) - {"_at"} != set(EVIDENCE_HEADER):', 'if False:')], [('test_a_named_column_or_a_value_in_created_by_is_off_form', 'named column')], [T]),
    "created_by_off": ([g('if not directory_label(ev.get("created_by") or ""):', 'if False:')],
                       [('test_a_named_column_or_a_value_in_created_by_is_off_form', 'headcount in created_by'), (V22, "'created_by': 'employee_count=25 review-fixture'")], CONTROL_TESTS),
    "harness_family_off": ([g('bool(family_of_text(t[0])) and all(w in harness_words()', 'all(w in harness_words()')], [('test_a_named_column_or_a_value_in_created_by_is_off_form', 'harness words of no family')], [T]),
    "scheme_off": ([g('r"\\b[a-z][a-z0-9+.-]*://|\\bwww\\.|\\bmailto:", re.I)', 'r"https?://|\\bwww\\.", re.I)')],
                   [('test_a_named_column_or_a_value_in_created_by_is_off_form', 'ftp URL in created_by')], [T]),
    "locators_first_only": ([g('return {(m[1], int(m[2])) for m in DIRECTORY_LOCATOR.finditer(ref or "")}', 'return {(m[1], int(m[2])) for m in [DIRECTORY_LOCATOR.search(ref or "")] if m}')],
                            [('test_every_cited_row_counts_whatever_the_order', 'wanted HELD directory_locator_cited_for_another_record')], [T]),
    "zip_ascii_off": ([g('OH(?: (?P<zip>[0-9]{5}))?")', 'OH(?: (?P<zip>\\d{5}))?")')], [('test_fullwidth_digits_and_the_placeholder_never_bind', 'fullwidth zeros quoted')], [T]),
    "matching_zip_ascii_off": ([mt('([0-9]{5})(?:[-\\s]?[0-9]{4})', '(\\d{5})(?:[-\\s]?\\d{4})')],
                               [('test_fullwidth_digits_and_the_placeholder_never_bind', 'wanted HELD directory_record_street_city_or_zip_unreadable')], [T]),
    "zip_required_placeholder_off": ([g('zip_required and not record_zip5(form["zip"] or "")', 'zip_required and not form["zip"]')],
                                     [('test_fullwidth_digits_and_the_placeholder_never_bind', 'the placeholder quoted gets no validator exception'), (V22, "OH 00000")], CONTROL_TESTS),
    # Codex #602 round 4
    "harness_words_off": ([g('all(w in harness_words() for w in t[0].lower().split("-"))', 'True')], [('test_a_named_column_or_a_value_in_created_by_is_off_form', 'model name inside a harness word')], [T]),
    "loader_header_guard_off": ([g('if (len(set(header)) != len(header) or "_at" in header', 'if (False')], [('test_an_at_column_fails_closed', 'an _at column was read')], [T]),
    "validator_header_off": ([v('elif flds != all_fields:', 'elif False:')], [(VH, 'a named extra column in one evidence shard raised no V-22 message')], VAL_TESTS),
}


# Runs in the temp copy: one outcome per test (a failing subTest reaches addSubTest, never addFailure).
DRIVER = r"""
import json, sys, unittest

class Result(unittest.TestResult):
    def __init__(self):
        super().__init__()
        self.seen = {}
    def note(self, test, kind, text=""):
        self.seen.setdefault(test.id(), []).append([kind, text])
    def addSuccess(self, test):
        self.note(test, "ok")
    def addFailure(self, test, err):
        self.note(test, "fail", self._exc_info_to_string(err, test))
    def addError(self, test, err):
        self.note(test, "error", self._exc_info_to_string(err, test))
    def addSkip(self, test, reason):
        self.note(test, "skip", reason)
    def addExpectedFailure(self, test, err):
        self.note(test, "error", "expected failure")
    def addUnexpectedSuccess(self, test):
        self.note(test, "error", "unexpected success")
    def addSubTest(self, test, subtest, err):
        if err is not None:
            kind = "fail" if issubclass(err[0], test.failureException) else "error"
            self.note(test, kind, subtest._subDescription() + " " + self._exc_info_to_string(err, test))

def walk(suite):
    for t in suite:
        yield from walk(t) if isinstance(t, unittest.TestSuite) else [t]

suite = unittest.defaultTestLoader.loadTestsFromNames(sys.argv[1:])
loaded = [t.id() for t in walk(suite)]
result = Result()
suite.run(result)
print("\nRESULT " + json.dumps({"loaded": loaded, "seen": result.seen}))
"""


def run(edits, tests):
    """{"loaded": test ids, "seen": {id: [[outcome, text], ...]}} from a temp root holding a copy of scripts/ with `edits` applied."""
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        shutil.copytree(ROOT / "scripts", root / "scripts", ignore=shutil.ignore_patterns("__pycache__"))
        for entry in ROOT.iterdir():
            if entry.name not in ("scripts", ".git") and not (root / entry.name).exists():
                (root / entry.name).symlink_to(entry)  # data/, tasks/, docs/ are read, never written
        for file, old, new in edits:
            path = root / "scripts" / file
            text = path.read_text()
            if text.count(old) != 1:
                raise RuntimeError(f"edit does not match once in {file} ({text.count(old)}x): {old[:70]!r}")
            path.write_text(text.replace(old, new))
        p = subprocess.run([sys.executable, "-c", DRIVER, *tests], cwd=root / "scripts", capture_output=True, text=True)
    line = next((ln for ln in reversed(p.stdout.splitlines()) if ln.startswith("RESULT ")), None)
    if line is None:  # the test process died before it reported
        return {"loaded": [], "seen": {"<test process>": [["error", (p.stderr or p.stdout)[-600:]]]}}
    return json.loads(line[len("RESULT "):])


def expects(entry):
    """[(test, text)] of a mutation; a bare test name has no text yet (--report only)."""
    return [(e, None) if isinstance(e, str) else tuple(e) for e in entry[1]]


def judge(result, ids, expect, control=False):
    """(problems, caught). problems: every skip, error, missing or unexpected test (and every failure, in the control), each
    named. caught: every named test ran and failed on an assertion that carries its text. ids: the tests this run must hold."""
    seen, problems = result["seen"], []
    for tid, outcomes in sorted(seen.items()):
        for kind, text in outcomes:
            if kind in ("skip", "error"):
                problems.append(f"{kind.upper()} {tid}: {text.strip().splitlines()[-1][:160] if text.strip() else ''}")
            elif kind == "fail" and "VALIDATOR_INCOMPLETE" in text:  # a crash or a parse error: the check under test never ran
                problems.append(f"INCOMPLETE {tid}: the validator did not run to its end")
            elif kind == "fail" and control:
                problems.append(f"FAIL {tid}")
    problems += [f"MISSING {tid}" for tid in sorted(set(ids or result["loaded"]) - set(seen))]
    if ids:
        problems += [f"UNEXPECTED {tid}" for tid in sorted(set(seen) - set(ids))]
    caught = True
    for short, text in expect:
        found = [tid for tid in seen if tid == short or tid.endswith("." + short)]
        if len(found) != 1:
            problems.append(f"NAMED TEST {short} did not run exactly once")
        elif not text:
            problems.append(f"NO FAILURE TEXT named for {short}")
        elif not any(kind == "fail" and text in msg and "VALIDATOR_INCOMPLETE" not in msg for kind, msg in seen[found[0]]):
            caught = False
    return problems, caught


# Runs the runner must flag: (name, edits, expect, tests, the status it must report, a word its problems must carry)
RUNNER_PLANTS = [
    ("validator_raises_before_v22_v23", [v("if evd_fields != EVD_FIELDS:", 'raise RuntimeError("planted")\nif evd_fields != EVD_FIELDS:')],
     [(V23, "names a licensed source and raised no V-23 message")],
     VAL_TESTS, "error", "INCOMPLETE"),
    ("validator_syntax_error_on_the_v23_line", [v('belongs in notes (V-23)")', 'belongs in notes (V-23)"))')],  # Codex #602 round 3, G6
     [(V23, "names a licensed source and raised no V-23 message")], VAL_TESTS, "error", "INCOMPLETE"),
    ("end_to_end_test_skipped", [t("    def test_the_pr_gate_end_to_end(self):", '    @unittest.skip("planted")\n    def test_the_pr_gate_end_to_end(self):')],
     [], CONTROL_TESTS, "error", "SKIP"),
    ("named_test_missing", [t("    def test_zip(self):", "    def test_zipped(self):"), g('holds.append(f"{tag}_quote_zip_missing")', "pass")],
     [("test_zip", "wanted HELD directory_quote_zip_missing")], [T], "error", "NAMED TEST test_zip did not run"),
]


def check_matches():
    """Every edit of every mutation and plant must match exactly once in the real files: a stale edit stops the run before it starts."""
    bad = []
    for edits in [m[0] for m in M.values()] + [p[1] for p in RUNNER_PLANTS]:
        for file, old, _ in edits:
            n = (ROOT / "scripts" / file).read_text().count(old)
            if n != 1:
                bad.append(f"{file} {n}x: {old[:70]!r}")
    return bad


def message(text):
    """The assertion message of a failure, on one line."""
    return " ".join(text.split("AssertionError", 1)[-1].split())[:300]


def main(argv):
    report, names = "--report" in argv, [a for a in argv if not a.startswith("--")]
    if bad := check_matches():
        print("edit does not match once:", *bad, sep="\n  ")
        return 1
    control = run([], CONTROL_TESTS)
    ids = set(control["seen"])
    problems, _ = judge(control, set(), [], control=True)
    print(f"control (unmodified copy): {len(ids)} tests; problems: {problems or 'none'}")
    bad = bool(problems)
    todo = [(n, M[n]) for n in names or M]

    def mutate(item):
        name, entry = item
        return run(entry[0], entry[2])

    with ThreadPoolExecutor(4) as pool:
        for (name, entry), result in zip(todo, pool.map(mutate, todo)):
            want = {i for i in ids if any(i == tst or i.startswith(tst + ".") for tst in entry[2])}
            problems, caught = judge(result, want, expects(entry) if not report else [(s, "") for s, _ in expects(entry)])
            problems = [x for x in problems if not (report and x.startswith("NO FAILURE TEXT"))]
            status = "ERROR   " if problems else "caught  " if caught else "SURVIVED"
            if report:
                status = "ERROR   " if problems else "report  "
            bad |= status.strip() in ("ERROR", "SURVIVED")
            failed = sorted(i.rsplit(".", 1)[1] for i, o in result["seen"].items() if any(k == "fail" for k, _ in o))
            print(f"{status} {name:30s} failed: {', '.join(failed) or 'none'}" + (f"; problems: {problems}" if problems else ""))
            if report:
                for short, _ in expects(entry):
                    for tid, outcomes in result["seen"].items():
                        if tid == short or tid.endswith("." + short):
                            for kind, text in [o for o in outcomes if o[0] == "fail"][:3]:
                                print(f"           {short}: {message(text)}")
    if not names:
        with ThreadPoolExecutor(3) as pool:
            for (name, edits, expect, tests, want_status, word), result in zip(RUNNER_PLANTS, pool.map(lambda p: run(p[1], p[3]), RUNNER_PLANTS)):
                ids_p = {i for i in ids if any(i == tst or i.startswith(tst + ".") for tst in tests)}
                problems, caught = judge(result, ids_p, expect, control=False)
                status = "error" if problems else "caught" if caught else "survived"
                ok = status == want_status and (not word or any(word in x for x in problems))
                bad |= not ok
                print(f"{'flagged ' if ok else 'MISSED  '} runner plant {name}: must report {want_status}, reported {status}" + (f"; {problems}" if problems else ""))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
