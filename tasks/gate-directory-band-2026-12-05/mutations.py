#!/usr/bin/env python3
"""Plant check for the library directory band gate route (SCHEMA §4.13, v1.22.0).

For each leg that guards a planted defect, copy scripts/ to a temp root, turn that one leg off, run the tests, and require the
named test to fail. The unmodified copy runs first and must pass. Every replacement must match exactly once (a miss is an error,
never a silent skip). Exit 0 only if the control passes and every mutation is caught.

  python3 tasks/gate-directory-band-2026-12-05/mutations.py [name ...]     # no name: all; ~4 minutes, most of it validate.py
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
VAL_TESTS = [f"{V}.test_v22_v23_library_directory_band_row_is_the_only_directory_form_admitted",
             f"{V}.test_v22_v23_the_clean_directory_row_passes_the_whole_validator"]
FORM = "directory_form_problem"
# name: (file, [(old, new), ...], tests that must fail, tests to run)
M = {
    "route_off": (GATE, [('directory = ev["source_class"] == "directory" and ev["claim_type"] == "size_band"', 'directory = False')],
                  ["test_correct_row_passes_only_on_the_base_revision", "test_parent_name_fails"], [T]),
    "needs_base_off": (GATE, [('if directory and not at_base and not _alone:', 'if False:')], ["test_correct_row_passes_only_on_the_base_revision"], [T]),
    "table_off": (GATE, [('if ev["record_table"] != "sites":  # an organization row', 'if False:  # an organization row')], ["test_only_employee_band_site_on_a_site_row"], [T]),
    "date_off": (GATE, [('if not ref or not _iso_date(ref[1]):', 'if not ref:')], ["test_source_ref_form"], [T]),
    "path_off": (GATE, [('r"raw/data-axle/[A-Za-z0-9_]', 'r"raw/[a-z-]+/[A-Za-z0-9_]')], ["test_source_ref_form"], [T]),
    "dotdot_off": (GATE, [('raw/data-axle/[A-Za-z0-9_][A-Za-z0-9_.-]*/[A-Za-z0-9_][A-Za-z0-9_.-]* row', 'raw/data-axle/[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+ row')], ["test_source_ref_form"], [T]),
    "detail_exact_off": (GATE, [('DIRECTORY_DETAIL.fullmatch(ev["claim_detail"])  # employee_band_ohio', 'DIRECTORY_DETAIL.match(ev["claim_detail"])  # employee_band_ohio')],
                         ["test_a_headcount_or_any_extra_field_in_the_quote", "test_zip"], [T]),
    "ohio_band_off": (GATE, [('r"employee_band_site=(?P<band>', 'r"employee_band_(?:site|ohio)=(?P<band>')], ["test_only_employee_band_site_on_a_site_row"], [T]),
    "band_vocab_off": (GATE, [('form["band"] not in {name for name, _, _ in ATLAS_BANDS}', 'False')], ["test_only_employee_band_site_on_a_site_row"], [T]),
    "tier_ceiling_off": (GATE, [('if effect in ("supports_A", "supports_B") or effect == "supports_C" and tier_u:', 'if False:'),
                                ('if effect not in ("supports_C", "supports_U"):', 'if False:')], ["test_tier_effect_ceiling"], [T]),
    "c_on_tier_u_off": (GATE, [('or effect == "supports_C" and tier_u:', ':')], ["test_tier_effect_ceiling"], [T]),
    "supports_u_off": (GATE, [('if effect == "supports_U" and (rec.get("verification_tier") or "").strip() != "U":', 'if False:')], ["test_tier_effect_ceiling"], [T]),
    "blank_fields_off": (GATE, [('if not all((rec.get(k) or "").strip() for k in ("street_address", "city")) or not zip5(rec.get("zip")):', 'if False:')],
                         ["test_zip"], [T]),
    "label_name_off": (GATE, [('    if strict:\n        held = idx.org_keys(own_org)', '    if ppp:\n        held = idx.org_keys(own_org)')],
                       ["test_name_plus_extra_words_or_a_site_label_fails"], [T]),  # shared with PPP: the site-label leg is the held-key set
    "extra_words_off": (GATE, [('elif not strict and not qkeys & held and table == "sites"', 'elif not ppp and not qkeys & held and table == "sites"')],
                        ["test_name_plus_extra_words_or_a_site_label_fails"], [T]),
    "parent_off": (GATE, [('reasons.append("parent_name_lead")', 'pass')], ["test_parent_name_fails"], [T]),
    "street_off": (GATE, [('why = street_reason(rec.get("street_address"), p["addr"])', 'why = ""')], ["test_street_and_suite"], [T]),
    "suite_off": (GATE, [('units_seen = designators_compare(rec.get("street_address"), street_part(p["addr"]))', 'units_seen = "equal"')], ["test_street_and_suite"], [T]),
    "zip_missing_off": (GATE, [('holds.append(f"{tag}_quote_zip_missing")', 'pass')], ["test_zip"], [T]),
    "zip_differs_off": (GATE, [('reasons.append(f"{tag}_zip_differs")', 'pass')], ["test_zip"], [T]),
    "city_off": (GATE, [('reasons.append(f"{tag}_city_differs")', 'pass')], ["test_city"], [T]),
    "base_judge_off": (GATE, [('judge(ev, base_idx, at_base=True)', 'judge(ev, idx, at_base=True)')],
                       ["test_street_city_zip_or_name_added_or_changed_in_the_same_pr_is_held"], [T]),
    "band_blank_off": (GATE, [('if (base.get("employee_band_site") or "").strip():', 'if False:')], ["test_band_already_set_at_the_base_is_held"], [T]),
    "identity_off": (GATE, [('if ident(base) != ident(head) or not name_keys([name]) & idx.org_keys(head["org_id"]):', 'if False:')],
                     ["test_street_city_zip_or_name_added_or_changed_in_the_same_pr_is_held"], [T]),
    "site_at_base_off": (GATE, [('if base is None or head is None:', 'if head is None:')], ["test_site_not_held_at_the_base_is_held"], [T]),
    "two_records_off": (GATE, [('        if others:\n            info["also_passes_on"]', '        if False:\n            info["also_passes_on"]')],
                        ["test_the_same_quote_on_two_sites_is_held"], [T]),
    "prefix_alone_opens": (GATE, [('fam = DIRECTORY_FAMILY if directory else family_of(src)', 'fam = DIRECTORY_FAMILY if src.startswith(DIRECTORY_PREFIX) else family_of(src)')],
                           ["test_other_directory_rows_stay_unread"], [T]),
    "v22_exception_off": (VAL, [('directory_band = sc == "directory" and r["claim_type"] == "size_band" and not gate.directory_form_problem(r)', 'directory_band = False')],
                          ["test_v22_v23_library_directory_band_row_is_the_only_directory_form_admitted"], VAL_TESTS),
    "v23_exception_off": (VAL, [('if not directory_band and re.search(', 'if re.search(')],
                          ["test_v22_v23_library_directory_band_row_is_the_only_directory_form_admitted"], VAL_TESTS),
    "v23_exception_wide": (VAL, [('if not directory_band and re.search(', 'if sc != "directory" and re.search(')],
                           ["test_v22_v23_library_directory_band_row_is_the_only_directory_form_admitted"], VAL_TESTS),
    "v22_form_off": (VAL, [('directory_band = sc == "directory" and r["claim_type"] == "size_band" and not gate.directory_form_problem(r)',
                            'directory_band = sc == "directory" and r["claim_type"] == "size_band"')],
                     ["test_v22_v23_library_directory_band_row_is_the_only_directory_form_admitted"], VAL_TESTS),
    "v22_zip_off": (VAL, [('not gate.directory_form_problem(r, zip_required=True)', 'not gate.directory_form_problem(r)')],
                    ["test_v22_v23_library_directory_band_row_is_the_only_directory_form_admitted"], VAL_TESTS),
    "v22_ceiling_off": (VAL, [('if directory_band and te not in ("supports_C", "supports_U"):', 'if False:')],
                        ["test_v22_v23_library_directory_band_row_is_the_only_directory_form_admitted"], VAL_TESTS),
}


def run(file, edits, tests):
    """Exit code and the names of the failed tests, from a temp root holding a copy of scripts/ with `edits` applied to `file`."""
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        shutil.copytree(ROOT / "scripts", root / "scripts", ignore=shutil.ignore_patterns("__pycache__"))
        for entry in ROOT.iterdir():
            if entry.name not in ("scripts", ".git") and not (root / entry.name).exists():
                (root / entry.name).symlink_to(entry)  # data/, tasks/, docs/ are read, never written
        text = (root / "scripts" / file).read_text()
        for old, new in edits:
            if text.count(old) != 1:
                sys.exit(f"mutation does not match once ({text.count(old)}x): {old[:70]!r}")
            text = text.replace(old, new)
        (root / "scripts" / file).write_text(text)
        p = subprocess.run([sys.executable, "-m", "unittest", *tests], cwd=root / "scripts", capture_output=True, text=True)
        return p.returncode, set(re.findall(r"^(?:FAIL|ERROR): (\w+)", p.stderr, re.M))


def main(names):
    code, failed = run(GATE, [], [T, *VAL_TESTS] if not names or any(M[n][0] == VAL for n in names) else [T])
    print(f"control (unmodified copy): exit {code}, failed {sorted(failed)}")
    bad = code != 0
    for name in names or M:
        file, edits, expect, tests = M[name]
        code, failed = run(file, edits, tests)
        caught = code != 0 and set(expect) <= failed
        bad |= not caught
        print(f"{'caught  ' if caught else 'SURVIVED'} {name:20s} exit {code}; failed: {', '.join(sorted(failed)) or 'none'}")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
