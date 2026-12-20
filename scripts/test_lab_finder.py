"""Lab Finder checker (SCHEMA §4.25, V-71): one valid fixture, then one planted defect per rule."""
import copy
import sys
import unittest
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import lab_finder as L  # noqa: E402

TODAY = date(2026, 12, 14)
ORGS = {"ORG-1": "https://www.uakron.edu/", "ORG-2": "https://lab.example.com", "ORG-3": ""}
SITES = {"SITE-1": "ORG-1", "SITE-2": "ORG-1", "SITE-3": "ORG-2"}
PROGRAMS = {"PROG-1": "ORG-1", "PROG-2": "ORG-2"}
EQUIPMENT = [{"equipment_id": "EQP-000001", "host_org_id": "ORG-1", "site_id": "SITE-1", "program_id": "PROG-1"},
             {"equipment_id": "EQP-000002", "host_org_id": "ORG-1", "site_id": "", "program_id": ""},
             {"equipment_id": "EQP-000003", "host_org_id": "ORG-2", "site_id": "", "program_id": ""}]

METHOD_A = {"method_id": "TST-000001", "standard_code": "ASTM D256", "name": "Izod impact, Method A",
            "family": "impact", "aliases": "Izod;notched Izod", "source_ref": "https://www.astm.org/d0256",
            "observed_date": "2026-12-14", "created_by": "test"}
METHOD_B = dict(METHOD_A, method_id="TST-000002", name="Izod impact, Method B")
OFFER = {"offering_id": "LTO-000001", "method_id": "TST-000001", "host_org_id": "ORG-1", "site_id": "SITE-1",
         "program_id": "PROG-1", "equipment_id": "EQP-000001", "material": "thermoplastics", "restrictions": "",
         "access_mode": "fee_for_service", "source_ref": "https://polymer.uakron.edu/testing", "request_url": "",
         "observed_date": "2026-12-14", "withdrawn_date": "", "created_by": "test"}
ACC = {"accreditation_id": "LAC-000001", "site_id": "SITE-1", "accreditor": "A2LA", "certificate_number": "00123.01",
       "standard": "ISO/IEC 17025:2017", "scope_date": "2025-03-01", "valid_to": "2027-03-31",
       "source_ref": "https://portal.a2la.org/scopepdf/00123.pdf", "observed_date": "2026-12-14",
       "withdrawn_date": "", "created_by": "test"}
SCOPE = {"scope_method_id": "LSM-000001", "accreditation_id": "LAC-000001", "method_id": "TST-000001",
         "material": "plastics", "restrictions": "Method A only", "page": "2", "created_by": "test"}


def tables(methods=(METHOD_A, METHOD_B), offers=(OFFER,), accs=(ACC,), scopes=(SCOPE,)):
    rows = {"test_methods": methods, "lab_test_offerings": offers, "lab_accreditations": accs,
            "accreditation_scope_methods": scopes}
    return {n: (list(L.FIELDS[n]), [dict(r) for r in rows[n]]) for n in L.FIELDS}


def run(t, equipment=EQUIPMENT):
    return L.check(t, ORGS, SITES, PROGRAMS, equipment, TODAY)


def edit(table, **change):
    t = tables()
    t[table][1][0].update(change)
    return t


class LabFinderCheck(unittest.TestCase):
    def rejects(self, t, text, equipment=EQUIPMENT):
        errs = run(t, equipment)
        self.assertTrue(any(text in e for e in errs), (text, errs))

    def test_commercial_is_a_dated_directory_fact(self):
        good = dict(commercial_code="C1", commercial_observed_date="2026-12-14",
                    commercial_source="https://customer.a2la.org/index.cfm?event=directory.detail&labPID=ABCDEF01-0000-0000-0000-000000000001")
        for code in ("C1", "C2", "C3"):
            self.assertEqual(run(edit("lab_accreditations", **dict(good, commercial_code=code))), [])
        for change in ({"commercial_code": "C4"}, {"commercial_code": ""}, {"commercial_source": ""},
                       {"commercial_observed_date": ""}, {"commercial_observed_date": "2099-12-14"},
                       {"accreditor": "ANAB"}, {"commercial_source": good["commercial_source"] + "&extra=2"}):
            self.rejects(edit("lab_accreditations", **(good | change)), "commercial")

    def test_valid_fixture_and_empty_tables_pass(self):
        self.assertEqual(run(tables()), [])
        self.assertEqual(run(tables((), (), (), ())), [])

    def test_request_page_belongs_to_the_provider(self):
        self.assertEqual(run(edit("lab_test_offerings", request_url="https://www.uakron.edu/npic/request")), [])
        for url in ("https://uakron.edu.example.org/form", "https://example.org/quote",
                    "https://user@uakron.edu/quote", "https://uakron.edu/staging/quote",
                    "https://uakron.edu/ask/name%2540example.org", "https://uakron.edu/330-555-1234",
                    "https://uakron.edu/form?to=person%40example.org", "javascript:alert(1)"):
            with self.subTest(url=url):
                self.rejects(edit("lab_test_offerings", request_url=url), "request_url")

    def test_missing_table_and_bad_header_fail_closed(self):
        t = tables()
        del t["lab_accreditations"]
        self.rejects(t, "lab_accreditations.csv: file missing")
        t = tables()
        t["test_methods"][0].reverse()
        self.rejects(t, "header does not match")

    def test_suffix_and_part_variants_stay_distinct_but_exact_duplicates_fail(self):
        self.assertEqual(run(tables(methods=(METHOD_A, METHOD_B, dict(METHOD_A, method_id="TST-000003",
                                                                          standard_code="ASTM D256-23")))), [])
        self.rejects(tables(methods=(METHOD_A, dict(METHOD_A, method_id="TST-000009", name="IZOD impact  method a"))),
                     "duplicates TST-000001")

    def test_method_text_rules(self):
        self.rejects(edit("test_methods", standard_code="ASTM"), "standard_code must start")
        self.rejects(edit("test_methods", family="a;b"), "holds ';'")
        self.rejects(edit("test_methods", name=""), "name empty")
        self.rejects(edit("test_methods", aliases="call a@b.org"), "contact data")
        self.assertEqual(run(edit("test_methods", standard_code="")), [])  # a named DSC has no code

    def test_offering_wrong_site_program_equipment_host(self):
        self.rejects(edit("lab_test_offerings", site_id="SITE-3", equipment_id="", program_id=""),
                     "site_id does not resolve to a site of host_org_id")
        self.rejects(edit("lab_test_offerings", program_id="PROG-2"), "program of host_org_id")
        self.rejects(edit("lab_test_offerings", equipment_id="EQP-000003"), "equipment belongs to another host")
        self.rejects(edit("lab_test_offerings", site_id="SITE-2"), "equipment is pinned to another site")
        self.rejects(edit("lab_test_offerings", site_id="", program_id="PROG-1"), "equipment is pinned to another site")
        self.rejects(edit("lab_test_offerings", program_id=""), "equipment is pinned to another program")
        self.rejects(edit("lab_test_offerings", equipment_id="EQP-000009"), "equipment_id does not resolve")
        self.rejects(edit("lab_test_offerings", host_org_id="ORG-9"), "host_org_id does not resolve")
        self.rejects(edit("lab_test_offerings", method_id="TST-000099"), "method_id does not resolve")

    def test_offering_unpinned_site_and_standalone_equipment_are_fine(self):
        self.assertEqual(run(edit("lab_test_offerings", site_id="", program_id="", equipment_id="EQP-000002")), [])
        self.assertEqual(run(edit("lab_test_offerings", site_id="", program_id="", equipment_id="")), [])

    def test_offering_source_must_be_hosts_own_page(self):
        self.rejects(edit("lab_test_offerings", source_ref="https://aggregator.org/x"), "not on the host's own domain")
        self.rejects(edit("lab_test_offerings", host_org_id="ORG-3", site_id="", program_id="", equipment_id=""),
                     "not on the host's own domain")
        for bad, why in (("mailto:a@b.org", "not an http(s) link"), ("https://u:p@uakron.edu/x", "credentials"),
                         ("https://uakron.edu/staging/x", "staging pointer"), ("https://uakron.edu/a b", "not an http(s)")):
            self.rejects(edit("lab_test_offerings", source_ref=bad), why)

    def test_own_domain_uses_the_gate_rule(self):
        def errs(website, source):
            t = tables(offers=(dict(OFFER, site_id="", program_id="", equipment_id="", source_ref=source),))
            return L.check(t, {**ORGS, "ORG-1": website}, SITES, PROGRAMS, EQUIPMENT, TODAY)
        self.assertTrue(errs("https://www.first.co.uk", "https://second.co.uk/tests"))  # another .co.uk company
        self.assertTrue(errs("https://sites.google.com/view/first", "https://sites.google.com/view/other/tests"))
        self.assertFalse(errs("https://www.first.co.uk", "https://customer.first.co.uk/tests"))
        self.assertFalse(errs("https://sites.google.com/view/first", "https://sites.google.com/view/first/tests"))
        self.assertTrue(errs("", "https://www.uakron.edu/x"))

    def test_contact_strings_and_malformed_links_fail_cleanly(self):
        for bad in ("https://www.uakron.edu/member/a%40b.org", "https://www.uakron.edu/member/a@b.org",
                    "https://www.uakron.edu/m/a%2540b.org", "https://www.uakron.edu/lab?email=a%40b.org",
                    "https://www.uakron.edu/lab/330-555-1234", "https://www.uakron.edu/lab?tel=330%20555%201234",
                    "https://www.uakron.edu:+testing/member", "https://www.uakron.edu:99999/x",
                    "https://www.uakron.edu:0/x", "https://[::1/x", "https://"):
            with self.subTest(bad):
                self.rejects(edit("lab_test_offerings", source_ref=bad), "source_ref")
        for good in ("https://www.uakron.edu:8443/lab", "https://portal.a2la.org/scopepdf/00123.pdf?x=7E8DC022-EA6D-41D6-B4CA"):
            self.assertEqual(L.url_problem(good), "")

    def test_contact_in_url_parameters_and_semicolon_fields(self):
        for path in (";email=lab%40example.org", ";phone=330-555-0167", ";mail=joe%2540example.com", ";mail=joe@example.com"):
            with self.subTest(path):
                self.rejects(edit("test_methods", source_ref="https://www.astm.org/d0256" + path), "source_ref carries contact data")
        self.assertEqual(run(edit("test_methods", source_ref="https://www.astm.org/d0256;ext=pub")), [])
        for key in ("accreditor", "certificate_number", "standard"):
            with self.subTest(key):
                self.rejects(edit("lab_accreditations", **{key: "one;two"}), "holds ';'")

    def test_page_ranges_cannot_descend(self):
        for bad in ("10-1", "3-2"):
            self.rejects(edit("accreditation_scope_methods", page=bad), "ascending range")
        for good in ("1-1", "1-2", "10-11"):
            self.assertEqual(run(edit("accreditation_scope_methods", page=good)), [])

    def test_offering_access_and_duplicates(self):
        self.rejects(edit("lab_test_offerings", access_mode="internal_only"), "other than internal_only")
        self.rejects(edit("lab_test_offerings", access_mode="free"), "access_mode")
        t = tables(offers=(OFFER, dict(OFFER, offering_id="LTO-000002")))
        self.rejects(t, "duplicates live row LTO-000001")
        t = tables(offers=(dict(OFFER, withdrawn_date="2026-12-14"), dict(OFFER, offering_id="LTO-000002")))
        self.assertEqual(run(t), [])  # history kept: the older row is withdrawn
        t = tables(offers=(OFFER, dict(OFFER, offering_id="LTO-000002", restrictions="Method B")))
        self.assertEqual(run(t), [])

    def test_accreditation_site_dates_and_certificate_number(self):
        self.rejects(edit("lab_accreditations", site_id=""), "site_id does not resolve")
        self.rejects(edit("lab_accreditations", site_id="SITE-9"), "site_id does not resolve")
        self.rejects(edit("lab_accreditations", valid_to="2026-01-31"), "valid_to precedes observed_date")
        self.assertEqual(run(edit("lab_accreditations", valid_to="2026-01-31", withdrawn_date="2026-12-14")), [])
        self.assertEqual(run(edit("lab_accreditations", valid_to="")), [])  # an undated end is not an expiry
        self.rejects(edit("lab_accreditations", valid_to="2025-01-01"), "valid_to precedes scope_date")
        self.rejects(edit("lab_accreditations", scope_date="2027-01-01"), "scope_date is after observed_date")
        self.rejects(edit("lab_accreditations", scope_date="2025"), "scope_date is not a full ISO date")
        self.rejects(edit("lab_accreditations", observed_date="2026-12-15"), "in the future")
        self.rejects(edit("lab_accreditations", withdrawn_date="2026-12-01"), "withdrawn_date precedes")
        for bad in ("123.0", "1.2E+05", ""):
            self.rejects(edit("lab_accreditations", certificate_number=bad), "certificate_number")
        for kept in ("0123", "00123.01", "L-0045"):
            self.assertEqual(run(edit("lab_accreditations", certificate_number=kept)), [])
        self.rejects(tables(accs=(ACC, dict(ACC, accreditation_id="LAC-000002")),
                            scopes=(SCOPE, dict(SCOPE, scope_method_id="LSM-000002", accreditation_id="LAC-000002"))),
                     "duplicates LAC-000001")

    def test_scope_rows_need_resolving_keys_page_and_a_parent_with_scope(self):
        self.rejects(edit("accreditation_scope_methods", accreditation_id="LAC-000009"), "accreditation_id does not resolve")
        self.rejects(edit("accreditation_scope_methods", method_id="TST-000009"), "method_id does not resolve")
        for bad in ("", "0", "02", "3-", "ii", "3;4"):
            self.rejects(edit("accreditation_scope_methods", page=bad), "page must be")
        self.assertEqual(run(edit("accreditation_scope_methods", page="12-14")), [])
        self.rejects(tables(scopes=()), "LAC-000001 has no accreditation_scope_methods row")

    def test_one_scope_with_three_methods_is_three_rows_and_collapsing_fails(self):
        m3 = dict(METHOD_A, method_id="TST-000003", name="Tensile", standard_code="ASTM D638")
        scopes = [SCOPE, dict(SCOPE, scope_method_id="LSM-000002", method_id="TST-000002"),
                  dict(SCOPE, scope_method_id="LSM-000003", method_id="TST-000003")]
        self.assertEqual(run(tables(methods=(METHOD_A, METHOD_B, m3), scopes=scopes)), [])
        scopes[1] = dict(SCOPE, scope_method_id="LSM-000002")
        self.rejects(tables(methods=(METHOD_A, METHOD_B, m3), scopes=scopes), "duplicates LSM-000001")

    def test_ids_shape_duplicates_and_row_shape(self):
        self.rejects(edit("lab_test_offerings", offering_id="LTO-1"), "does not match LTO-######")
        self.rejects(tables(methods=(METHOD_A, dict(METHOD_B, method_id="TST-000001"))), "duplicate method_id")
        t = tables()
        t["test_methods"][1][0]["family"] = None
        self.rejects(t, "row length differs")
        t = tables()
        t["lab_accreditations"][1][0][None] = ["extra"]
        self.rejects(t, "row length differs")
        self.rejects(edit("test_methods", created_by=""), "created_by empty")
        self.rejects(edit("test_methods", name=" Izod "), "stray whitespace")
        self.rejects(edit("lab_test_offerings", restrictions="call 330-555-1234"), "contact data")

    def test_check_is_pure(self):
        t = tables()
        before = copy.deepcopy(t)
        run(t)
        self.assertEqual(t, before)


if __name__ == "__main__":
    unittest.main()
