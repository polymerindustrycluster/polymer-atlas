"""Tests for scripts/check_evidence_binding.py.

Every case is a synthetic string shaped like a real evidence row (controller instruction 2026-11-22: no source quote
text outside data/); the comment on each case names the real row it models. Planted defects must FAIL; structured true matches
must PASS; a web quote without a replayed proof is READ_REQUIRED at best; what cannot be inspected is UNINSPECTABLE. Each Codex
finding on PR #467 has its counterexample here (the README maps finding -> test).
"""
import contextlib
import csv
import gzip
import hashlib
import http.server
import io
import json
import os
import socket
import subprocess
import tempfile
import threading
import types
import unittest
from unittest import mock
from pathlib import Path
from unittest.mock import patch

import check_evidence_binding as b
import site_corpus

ROOT = Path(__file__).resolve().parents[1]

ORGS = [
    {"org_id": "ORG-1", "legal_name": "Harbor Plastics, Inc.", "trade_names": "Lakeside Plastics", "hq_city": "Cleveland",
     "hq_state": "OH"},
    {"org_id": "ORG-2", "legal_name": "Northfield Chemical Inc.", "trade_names": "", "hq_city": "Midland", "hq_state": "MI",
     "website": "(own-site contact page)"},  # notes in the website field are not a domain
    {"org_id": "ORG-3", "legal_name": "Riverbend Medical, Inc.", "trade_names": "", "hq_city": "San Clemente",
     "hq_state": "CA"},
    {"org_id": "ORG-4", "legal_name": "Containment Systems, Inc.", "trade_names": "", "hq_city": "Conroe", "hq_state": "TX"},
    {"org_id": "ORG-5", "legal_name": "Gulfstar Enterprises LLC", "trade_names": "", "hq_city": "Houston", "hq_state": "TX"},
    {"org_id": "ORG-6", "legal_name": "Crest Chemical LP", "trade_names": "", "hq_city": "Houston", "hq_state": "TX"},
    {"org_id": "ORG-7", "legal_name": "Tamarack Rubber Company", "trade_names": "", "hq_city": "Akron", "hq_state": "OH",
     "website": "https://www.tamarackrubber.example/about"},
    {"org_id": "ORG-8", "legal_name": "Kestrel Molding LLC", "trade_names": "", "hq_city": "Troy", "hq_state": "AL",
     "website": "https://kestrelmolding.wixsite.com/home"},  # a site on a shared platform host
    {"org_id": "ORG-9", "legal_name": "Alder Composites Corporation", "trade_names": "", "hq_city": "Chula Vista",
     "hq_state": "CA"},
    {"org_id": "ORG-10", "legal_name": "Pinecrest Industries", "trade_names": "", "hq_city": "Dallas", "hq_state": "TX"},
    {"org_id": "ORG-11", "legal_name": "Pinecrest Foam LLC", "trade_names": "", "parent_org_id": "ORG-10",
     "hq_city": "Dallas", "hq_state": "TX"},
    {"org_id": "ORG-12", "legal_name": "Armacor LLC", "trade_names": "", "hq_city": "Mebane", "hq_state": "NC"},
    {"org_id": "ORG-13", "legal_name": "B R T of West Virginia", "trade_names": "", "hq_city": "Mount Hope",
     "hq_state": "WV"},
    {"org_id": "ORG-14", "legal_name": "Meridian Coatings Co.", "trade_names": "", "hq_city": "Longview", "hq_state": "TX",
     "notes": "Dated operator change: RY2024 operator Eastgate Polymers US Inc; Meridian completion July 2026."},
    {"org_id": "ORG-15", "legal_name": "Acme Polymer", "trade_names": "", "hq_city": "Center", "hq_state": "OH",
     "website": "https://acmepolymer.example/", "ultimate_parent_name": "Acme Polymer Holdings"},
    {"org_id": "ORG-16", "legal_name": "Acme Molding", "trade_names": "", "hq_city": "Dover", "hq_state": "OH",
     "website": "https://acme.pages.dev/"},
    {"org_id": "ORG-17", "legal_name": "Acme Resin LLC", "trade_names": "", "hq_city": "Dover", "hq_state": "OH",
     "ultimate_parent_name": "Acme Resin Inc"},  # Codex r3 finding 5: the parent's key equals the subsidiary's
    {"org_id": "ORG-18", "legal_name": "Zephyr Plastics Inc", "trade_names": "", "hq_city": "Dover", "hq_state": "OH",
     "ultimate_parent_name": "Zephyr Plastics Inc"},  # a self-reference is not a parent
]
SITES = [
    # two sibling sites of one operator, a few hundred metres apart (models SITE-000107 / SITE-000108)
    {"site_id": "S-CARN", "org_id": "ORG-1", "site_name": "Harbor Plastics — Cleveland", "city": "Cleveland", "state": "OH",
     "street_address": "4105 Marlowe Avenue"},
    {"site_id": "S-PROS", "org_id": "ORG-1", "site_name": "Lakeside Plastics — Cleveland", "city": "Cleveland", "state": "OH",
     "street_address": "4188 Quarry Ave E"},
    {"site_id": "S-VIC", "org_id": "ORG-2", "site_name": "Northfield — Victoria Site", "city": "Victoria", "state": "TX",
     "street_address": "3812 Old Mission Rd N"},
    {"site_id": "S-RR", "org_id": "ORG-3", "site_name": "Riverbend Medical - Round Rock Plant", "city": "Round Rock", "state": "TX",
     "street_address": "5155 N Garner Street"},
    {"site_id": "S-BAK", "org_id": "ORG-4", "site_name": "Containment Systems - Bakersfield", "city": "Bakersfield", "state": "CA",
     "street_address": "3300 Orion Dr"},
    {"site_id": "S-PAS", "org_id": "ORG-7", "site_name": "Tamarack - Pasadena Plant", "city": "Pasadena", "state": "TX",
     "street_address": "15520 Shoreline Blvd"},
    {"site_id": "S-AVON", "org_id": "ORG-7", "site_name": "Tamarack - Sheffield Lake", "city": "Sheffield Lake", "state": "OH",
     "street_address": "736 Hollis Rd"},
    {"site_id": "S-PLAQ", "org_id": "ORG-7", "site_name": "Tamarack - Plaquemine Plant", "city": "Plaquemine", "state": "LA",
     "street_address": "31840 HWY 617"},
    {"site_id": "S-EJ", "org_id": "ORG-7", "site_name": "Tamarack - East Jordan", "city": "East Jordan", "state": "MI",
     "street_address": "7150 M-88 Highway"},
    {"site_id": "S-BLANK", "org_id": "ORG-7", "site_name": "Tamarack - Wickliffe", "city": "Wickliffe", "state": "OH",
     "street_address": ""},
    {"site_id": "S-STE100", "org_id": "ORG-7", "site_name": "Tamarack - Columbus", "city": "Columbus", "state": "OH",
     "street_address": "377 Commerce Blvd, Suite 100"},
    {"site_id": "S-STE140", "org_id": "ORG-7", "site_name": "Tamarack - Raleigh", "city": "Raleigh", "state": "NC",
     "street_address": "4870 Birch Hollow Circle Suite 140"},
    {"site_id": "S-STE200", "org_id": "ORG-7", "site_name": "Tamarack - Goodyear", "city": "Goodyear", "state": "AZ",
     "street_address": "6120 S. Juniper Ln, Suite 200"},
    {"site_id": "S-BLDG", "org_id": "ORG-7", "site_name": "Tamarack - West Fenwick", "city": "West Fenwick", "state": "OH",
     "street_address": "518 Fenwick Grove Rd Building # 1"},
    {"site_id": "S-ONE", "org_id": "ORG-7", "site_name": "Tamarack - Neenah", "city": "Neenah", "state": "WI",
     "street_address": "One Heron Drive"},
    {"site_id": "S-198A", "org_id": "ORG-7", "site_name": "Tamarack - New Bern", "city": "New Bern", "state": "NC",
     "street_address": "212B Larkin Blvd"},
    {"site_id": "S-GRID", "org_id": "ORG-7", "site_name": "Tamarack - Oconomowoc", "city": "Oconomowoc", "state": "WI",
     "street_address": "N52 W24411 Cedar Plank Rd"},
    {"site_id": "S-PARK", "org_id": "ORG-7", "site_name": "Tamarack - Neodesha", "city": "Neodesha", "state": "KS",
     "street_address": "Willow Bend Industrial Park"},
    {"site_id": "S-AND", "org_id": "ORG-7", "site_name": "Tamarack - Berwick", "city": "Berwick", "state": "PA",
     "street_address": "7th & Ashcroft Lane"},
    {"site_id": "S-RANGE", "org_id": "ORG-7", "site_name": "Tamarack - Erie", "city": "Erie", "state": "PA",
     "street_address": "2201-2205 Elm St"},
    {"site_id": "S-ORD", "org_id": "ORG-7", "site_name": "Tamarack - Wadsworth", "city": "Wadsworth", "state": "OH",
     "street_address": "4417 First Street"},
    {"site_id": "S-AOC", "org_id": "ORG-8", "site_name": "Kestrel - Valparaiso", "city": "Valparaiso", "state": "IN",
     "street_address": "1180 Dorsey Ave"},
    {"site_id": "S-CT", "org_id": "ORG-8", "site_name": "Kestrel - East Haven plant", "city": "East Haven", "state": "CT",
     "street_address": "77 Marsh Street Ext"},
    {"site_id": "S-ARM", "org_id": "ORG-12", "site_name": "Armacor - Conover", "city": "Conover", "state": "NC",
     "street_address": "2380 Holland Rd"},
    {"site_id": "S-PIN", "org_id": "ORG-11", "site_name": "Pinecrest Foam - Lancaster", "city": "Lancaster", "state": "PA",
     "street_address": "4471 Tanner Dr"},
    {"site_id": "S-MER", "org_id": "ORG-14", "site_name": "Meridian - Longview", "city": "Longview", "state": "TX",
     "street_address": "2650 Prairie Blvd"},
    {"site_id": "S-CUE", "org_id": "ORG-13", "site_name": "BRT - Mount Hope", "city": "Mount Hope", "state": "WV",
     "street_address": "940 Aspen Hill Road"},
    {"site_id": "S-LET", "org_id": "ORG-7", "site_name": "Tamarack - Dunmore", "city": "Dunmore", "state": "PA",
     "street_address": "2210 C Larkspur Rd."},
    {"site_id": "S-NC", "org_id": "ORG-7", "site_name": "Tamarack - Fayetteville", "city": "Fayetteville", "state": "NC",
     "street_address": "5530 Bragg Ridge St"},
    # Codex counterexamples (review of PR #467)
    {"site_id": "S-1604", "org_id": "ORG-7", "site_name": "Tamarack - Dalton", "city": "Dalton", "state": "GA",
     "street_address": "2718 Building"},  # models EVD-431716 / SITE-002988: a building number, no street
    {"site_id": "S-BLDGA", "org_id": "ORG-7", "site_name": "Tamarack - Kent", "city": "Kent", "state": "OH",
     "street_address": "10 Industrial Pkwy Building A Suite 100"},
    {"site_id": "S-POBOX", "org_id": "ORG-7", "site_name": "Tamarack - Lima", "city": "Lima", "state": "OH",
     "street_address": "Post Office Box 12"},
    {"site_id": "S-OHIO", "org_id": "ORG-7", "site_name": "Tamarack - Marion", "city": "Marion", "state": "OH",
     "street_address": "88 Quarry Bend Rd"},
    {"site_id": "S-OAK1", "org_id": "ORG-15", "site_name": "Acme Polymer - Oak St", "city": "Dover", "state": "OH",
     "street_address": "321 Oak Street, Suite 100"},
    {"site_id": "S-OAK2", "org_id": "ORG-15", "site_name": "Acme Polymer - Oak Ave", "city": "Dover", "state": "OH",
     "street_address": "321 Oak Avenue, Suite 300"},
    {"site_id": "S-OAK3", "org_id": "ORG-15", "site_name": "Acme Polymer - Oak", "city": "Dover", "state": "OH",
     "street_address": "321 Oak Street"},
    {"site_id": "S-OAK4", "org_id": "ORG-15", "site_name": "Acme Polymer - Oak Bldg", "city": "Dover", "state": "OH",
     "street_address": "321 Oak Street, Building A"},
    {"site_id": "S-BASE", "org_id": "ORG-15", "site_name": "Acme Polymer - Basement", "city": "Dover", "state": "OH",
     "zip": "44699", "street_address": "30 Larch Way, Basement Level"},
    {"site_id": "S-LVL", "org_id": "ORG-15", "site_name": "Acme Polymer - Level", "city": "Dover", "state": "OH",
     "zip": "44699", "street_address": "40 Larch Way, Level 2"},
    {"site_id": "S-PLANT2", "org_id": "ORG-15", "site_name": "Acme Polymer - Plant 2", "city": "Dover", "state": "OH",
     "street_address": "77 Kiln Rd"},
    {"site_id": "S-PHOLD", "org_id": "ORG-15", "site_name": "Acme Polymer Holdings - Elm Works", "city": "Dover",
     "state": "OH", "county": "Tuscarawas", "street_address": "9 Elm Rd"},  # a site named for its parent
    {"site_id": "S-PAREN", "org_id": "ORG-15", "site_name": "Acme Polymer - Hub", "city": "Cleveland (Solon)",
     "state": "OH", "zip": "44139", "street_address": "5 Hub Rd"},  # a second locality in parentheses
    # Codex r3 counterexamples (synthetic)
    {"site_id": "S-TWA", "org_id": "ORG-15", "site_name": "Acme Polymer - Larch Dover", "city": "Dover", "state": "OH",
     "zip": "44699", "street_address": "640 Larch Way"},  # finding 2: one street, two plants, one ZIP
    {"site_id": "S-TWB", "org_id": "ORG-15", "site_name": "Acme Polymer - Larch Dayton", "city": "Dayton", "state": "OH",
     "zip": "44699", "street_address": "640 Larch Way"},
    {"site_id": "S-B1A", "org_id": "ORG-15", "site_name": "Acme Polymer - 1-A", "city": "Dover", "state": "OH",
     "zip": "44699", "street_address": "15 Larch Way, Bldg. 1-A"},  # finding 3
    {"site_id": "S-BN", "org_id": "ORG-15", "site_name": "Acme Polymer - North", "city": "Dover", "state": "OH",
     "zip": "44699", "street_address": "16 Larch Way, Building North"},
    {"site_id": "S-UA", "org_id": "ORG-15", "site_name": "Acme Polymer - Unit A", "city": "Dover", "state": "OH",
     "zip": "44699", "street_address": "17 Larch Way, Unit A, Room 1"},
    {"site_id": "S-SOLON", "org_id": "ORG-15", "site_name": "Acme Polymer - Solon", "city": "Cleveland (Solon)",
     "state": "OH", "zip": "44139", "street_address": "8 Aurora Rd"},  # finding 4
    {"site_id": "S-KDIV", "org_id": "ORG-15", "site_name": "Acme Polymer - Kestrel Division", "city": "Dover",
     "state": "OH", "zip": "44699", "street_address": "12 Birch Ln"},
    {"site_id": "S-ARES", "org_id": "ORG-17", "site_name": "Acme Resin - Dover", "city": "Dover", "state": "OH",
     "zip": "44699", "street_address": "20 Birch Ln"},  # finding 5
    {"site_id": "S-ZEP", "org_id": "ORG-18", "site_name": "Zephyr Plastics - Dover", "city": "Dover", "state": "OH",
     "zip": "44699", "street_address": "22 Birch Ln"},
    {"site_id": "S-ZIP", "org_id": "ORG-15", "site_name": "Acme Polymer - Zip", "city": "Dover", "state": "OH",
     "street_address": "43000 Oak Street"},
    {"site_id": "S-PAGES", "org_id": "ORG-16", "site_name": "Acme Molding - Plant", "city": "Dover", "state": "OH",
     "street_address": "12 Kiln Rd"},
]

OSHA = "OSHA inspection bulk (DOL data catalog), activity_nr 300000001"
ITA = "OSHA ITA Form 300A bulk (osha.gov/itadata), establishment_id 500001"
RCRA = "EPA ECHO RCRAInfo bulk (echo.epa.gov program files), handler XXR000000001 (FRS 110000000001)"
NPDES = "EPA ECHO ICIS-NPDES bulk (echo.epa.gov program files), facility 3600000001 (FRS 110000000002)"
TCEQ = "TCEQ Central Registry (Coastal & East Texas, data.texas.gov tzyg-j7q4), RN=RN100000001"
OHEPA = "Ohio EPA NPDES GIS layer 2 (NPDES industrial stormwater), core_place_id=500001"
NCDEQ = "NC DEQ ArcGIS (services2.arcgis.com/x) AQ_Permited_Facilities, OBJECTID=1"
FMCSA = "FMCSA Company Census bulk file (vintage 2026-11-20), USDOT 1000001"
STATE = "state-entity-files-bulk, CT/ct_business_master.csv, entity_id 0000001"
USASP = "USAspending bulk contract archives FY2015-2026 (2026-11-06 generation), recipient key AAAAAAAAAAA1"
SBIR = "SBIR/STTR bulk award file (data.www.sbir.gov), firm key ALDER COMPOSITES CORPORATION|CHULA VISTA|CA|"
ECHO_TAIL = "; FRS registry 110000000001; RCRAInfo handler XXR000000001; NAICS 326199; status: generator=1"


def permit(permittee, facility, addr, county="HARRIS"):
    return (f"permittee: {permittee}; facility: {facility}; address: {addr}; county: {county}; "
            f"permit_number(s): 90001; program(s): QQX; status(es): SYNTHETIC; source_record_key: RN=RN1")


def ev(rid, source, quote, claim="existence", table="sites", eid="EVD-T", cls="registry"):
    detail = f"synthetic claim t1; quote: {quote}" if quote is not None else "existence (own site)"
    return {"evidence_id": eid, "record_table": table, "record_id": rid, "claim_type": claim, "claim_detail": detail,
            "source_ref": source, "source_class": cls, "created_by": "test", "_at": "data/evidence_test.csv:2"}


class Verdicts(unittest.TestCase):
    parallel_safe = True

    @classmethod
    def setUpClass(cls):
        cls.idx = b.Index(SITES, ORGS)

    def check(self, row, verdict, reason=""):
        v, why, info = b.judge(row, self.idx)
        self.assertEqual((v, why), (verdict, reason), info)
        return info

    # ---- planted defects: every one must FAIL (spotcheck w1122 and the 463 review)

    def test_sibling_street_on_wrong_site_existence(self):  # EVD-427647: Carnegie quote on the Prospect site
        self.check(ev("S-PROS", OSHA, "HARBOR PLASTICS, 4105 MARLOWE AVE., CLEVELAND, OH 44199"), "FAIL",
                   "street_differs")

    def test_sibling_street_on_wrong_site_address(self):  # EVD-427648
        self.check(ev("S-PROS", OSHA, "HARBOR PLASTICS, 4105 MARLOWE AVE., CLEVELAND, OH 44199", "address"), "FAIL",
                   "street_differs")

    def test_sibling_quote_true_on_its_own_site(self):  # EVD-427645: the same quote binds to the Carnegie site
        self.check(ev("S-CARN", OSHA, "HARBOR PLASTICS, 4105 MARLOWE AVE., CLEVELAND, OH 44199"), "PASS")

    def test_swapped_quote_between_siblings_fails(self):  # planted: a correct Prospect quote moved to Carnegie
        q = "Lakeside Plastics, 4188 Quarry Avenue East, Cleveland, OH 44199"
        self.check(ev("S-PROS", ITA, q), "PASS")
        self.check(ev("S-CARN", ITA, q), "FAIL", "street_differs")

    def test_former_operator_permit(self):  # EVD-457493: former operator's permit at the held street
        self.check(ev("S-VIC", TCEQ, permit("Eastgate Polymers, Inc.", "EASTGATE VICTORIA PLANT",
                                            "3812 OLD MISSION RD N, VICTORIA, TX 77909", "VICTORIA")),
                   "FAIL", "name_not_held")

    def test_held_name_plus_other_entity_words(self):  # EVD-455899: a fleet-services affiliate is another operator
        info = self.check(ev("S-RR", TCEQ, permit("Riverbend Medical Fleet Services, LLC", "HARBORVIEW RIVERBEND MEDICAL",
                                                  "5155 N GARNER ST, ROUND ROCK, TX 78699", "WILLIAMSON")),
                          "FAIL", "name_not_held")
        self.assertIn("leading_run", info["name_alt"])

    def test_other_company_at_exact_street(self):  # EVD-449620, EVD-450128: shared FRS key, different name
        self.check(ev("S-BAK", RCRA, "OWENSBY FIBERGLAS CORP; 3300 ORION DRIVE, BAKERSFIELD, CA 93399" + ECHO_TAIL),
                   "FAIL", "name_not_held")

    def test_unheld_facility_label(self):  # EVD-457589: neither permittee nor facility label is held
        self.check(ev("S-BAK", TCEQ, permit("Belmar Manufacturing Company, Inc.", "BAKERSFIELD BELMAR",
                                            "3300 ORION DR, BAKERSFIELD, CA 93399")), "FAIL", "name_not_held")

    def test_hq_from_service_station_permit(self):  # EVD-457167 / EVD-457135: a store's permit is not an HQ
        for fac in ("CORNER AUTO SUPPLY 4417", "WESTCHASE SERVICE CENTER"):
            self.check(ev("ORG-5", TCEQ, permit("Gulfstar Enterprises LLC", fac, "9150 W KESSLER AVE, HOUSTON, TX 77099"),
                          "address", "organizations"), "FAIL", "hq_from_facility_or_permit")

    def test_hq_from_permit_named_for_company(self):  # EVD-457177: facility label names the company, still a permit
        self.check(ev("ORG-5", TCEQ, permit("Gulfstar Enterprises LLC", "GULFSTAR ENTERPRISE",
                                            "7740 HARWIN CT, HOUSTON, TX 77098"), "address", "organizations"),
                   "FAIL", "hq_from_facility_or_permit")

    def test_short_name_inside_another(self):  # first-cut token subset: a one-word brand inside another name
        for permittee in ("CREST", "BELLAIRE CREST"):
            self.check(ev("ORG-6", TCEQ, permit(permittee, "STORE 12", "16 RUSK ALY, HOUSTON, TX 77098"),
                          table="organizations"), "FAIL", "name_not_held")

    def test_permit_at_other_street(self):  # EVD-455507: an auto service centre permit filed on a plant
        self.check(ev("S-PAS", TCEQ, permit("Tamarack Rubber Company", "TAMARACK AUTO SERVICE CENTER",
                                            "622E WESTLAKE AVE, PASADENA, TX 77598"), "address"),
                   "FAIL", "street_differs")

    def test_neighbouring_number(self):  # EVD-432662: 552 vs 554 on one road
        self.check(ev("S-AVON", ITA, "Tamarack Rubber, 734 Hollis Road, Sheffield Lake, OH 44098"), "FAIL", "street_differs")

    def test_same_number_other_road(self):  # EVD-426678: the first cut passed number + generic word
        info = self.check(ev("S-PLAQ", OSHA, "TAMARACK RUBBER CO, 31840 STATE HWY 9 SOUTH, PLAQUEMINE, LA 70799"),
                          "FAIL", "street_differs")
        self.assertEqual(info["street_limit"], "same_number_other")

    def test_po_box_is_no_street(self):  # EVD-431900
        self.check(ev("S-EJ", ITA, "Tamarack Rubber Co, PO BOX 9183, East Jordan, MI 49799"), "FAIL", "quote_no_street")

    def test_city_only_permit_address(self):  # EVD-454757: Ohio EPA layer prints city + ZIP only
        self.check(ev("S-AVON", OHEPA, "permittee: Tamarack Rubber Co; address: Sheffield Lake, OH 44098; county: Lorain; "
                                       "permit_number(s): 3GR00000*BG"), "FAIL", "quote_no_street")

    def test_record_without_street(self):  # EVD-454759
        self.check(ev("S-BLANK", OHEPA, "permittee: Tamarack Rubber Co; address: 30770 Euclid Bend Blvd, Wickliffe, OH "
                                        "44099; county: Lake"), "FAIL", "record_no_street")

    def test_suite_conflict(self):  # 463 review: SITE-000514 (suite 100 vs 300), SITE-019015 (140 vs 120)
        self.check(ev("S-STE100", ITA, "Tamarack Rubber Co, 377 Commerce Blvd Suite 300, Columbus, OH 43299"),
                   "FAIL", "unit_differs")
        self.check(ev("S-STE140", OSHA, "TAMARACK RUBBER CO, 4870 BIRCH HOLLOW CIR STE 120, RALEIGH, NC 27699"),
                   "FAIL", "unit_differs")

    def test_hq_from_fmcsa_filed_address(self):  # EVD-453316: SCHEMA §4.8 S-5
        q = "Legal Name: KESTREL MOLDING LLC; DBA Name: —; Physical Address: 45 GRANGER ROAD, TROY, AL 36099; Status: ACTIVE"
        self.check(ev("ORG-8", FMCSA, q, "address", "organizations"), "FAIL", "hq_from_s5_identity_source")

    def test_hq_from_state_filing(self):  # EVD-458107: S-5 (a state filing's address may be an agent's)
        q = "legal_name: KESTREL MOLDING LLC; entity_type: Stock; principal_address: 318 LARCH DRIVE TROY, AL 36099"
        self.check(ev("ORG-8", STATE, q, "address", "organizations"), "FAIL", "hq_from_s5_identity_source")

    def test_hq_wrong_city_from_entity_source(self):  # planted: an entity-address source in another city
        q = "recipient_name: ALDER COMPOSITES CORP; recipient_uei: X; recipient_address: 9 QUILL ST, SAN DIEGO, CA 92199"
        self.check(ev("ORG-9", USASP, q, "address", "organizations"), "FAIL", "hq_city_state_differs")

    def test_leading_run_is_strict_fail(self):  # EVD-445712: held name + plant label; owner question
        info = self.check(ev("S-ARM", NPDES, "ARMACOR LLC-CONOVER PLANT; 2380 HOLLAND RD, CONOVER, NC 28699" + ECHO_TAIL),
                          "FAIL", "name_not_held")
        self.assertIn("leading_run", info["name_alt"])

    def test_facility_label_only_is_strict_fail(self):  # EVD-457497 / EVD-456891: permittee is another legal string
        info = self.check(ev("S-ARM", TCEQ, permit("Armacor APO, Inc.", "ARMACOR", "2380 HOLLAND RD, CONOVER, NC 28699")),
                          "FAIL", "name_not_held")
        self.assertIn("facility_label", info["name_alt"])

    def test_parent_name_is_strict_fail(self):  # parent's name on a subsidiary's site: a lead, never a machine bind
        self.check(ev("S-PIN", ITA, "Pinecrest Industries, 4471 Tanner Dr, Lancaster, PA 17699"), "FAIL", "parent_name_lead")

    def test_predecessor_in_notes_is_strict_fail(self):  # EVD-450005: predecessor named only in notes
        info = self.check(ev("S-MER", RCRA, "EASTGATE POLYMERS US; 2650 PRAIRIE BLVD, LONGVIEW, TX 75699" + ECHO_TAIL),
                          "FAIL", "name_not_held")
        self.assertIn("notes", info["name_alt"])

    def test_dotted_initials_is_strict_fail(self):  # EVD-445061: name_key keeps the dots' spaces
        info = self.check(ev("S-CUE", NPDES, "B.R.T. OF WEST VIRGINIA; 940 ASPEN HILL ROAD, MT. HOPE, WV 25899" + ECHO_TAIL),
                          "PASS")
        self.assertNotIn("name_alt", info)  # "b r t of west virginia" is held verbatim; spacing measured when not
        info = self.check(ev("S-CUE", NPDES, "BRT OF WEST VIRGINIA; 940 ASPEN HILL ROAD, MT. HOPE, WV 25899" + ECHO_TAIL),
                          "FAIL", "name_not_held")
        self.assertIn("spacing", info["name_alt"])

    def test_street_key_limits_are_measured_not_passed(self):  # controller: report, do not widen street_key
        self.assertEqual(self.check(ev("S-RANGE", ITA, "Tamarack Rubber, 2203 Elm St, Erie, PA 16599"), "FAIL",
                                    "street_differs")["street_limit"], "number_in_recorded_range")
        self.assertEqual(self.check(ev("S-ORD", ITA, "Tamarack Rubber, 4417 1st Street, Wadsworth, OH 44299"), "FAIL",
                                    "street_differs")["street_limit"], "number_word")

    # ---- true matches: must PASS

    def test_echo_true_match(self):  # EVD-442346
        self.check(ev("S-BAK", RCRA, "CONTAINMENT SYSTEMS INC; 3300 ORION DRIVE, BAKERSFIELD, CA 93399" + ECHO_TAIL),
                   "PASS")

    def test_permit_true_match(self):  # EVD-456335
        self.check(ev("S-PAS", TCEQ, permit("Tamarack Rubber Company", "TAMARACK RUBBER",
                                            "15520 SHORELINE BLVD, PASADENA, TX 77599")), "PASS")

    def test_fmcsa_site_true_match(self):  # EVD-454689
        q = "Legal Name: KESTREL MOLDING LLC; DBA Name: —; Physical Address: 1180 DORSEY AVENUE, VALPARAISO, IN 46399"
        self.check(ev("S-AOC", FMCSA, q), "PASS")

    def test_osha_name_is_one_name(self):  # EVD-431182 shape; Codex 5: a name field is never split on commas
        info = self.check(ev("S-AOC", ITA, "KESTREL, KESTREL MOLDING, 1180 Dorsey Ave, Valparaiso, IN 46399"), "FAIL",
                          "name_not_held")
        self.assertIn("comma_part", info["name_alt"])  # measured: an owner question, never a pass
        info = self.check(ev("S-OAK3", OSHA, "OTHER OPERATOR, ACME POLYMER, 321 OAK ST, DOVER, OH 44699"), "FAIL",
                          "name_not_held")
        self.assertIn("comma_part", info["name_alt"])

    def test_corporate_form_extension(self):  # owner ruling 2026-11-22: structured site rows whose street passes
        info = self.check(ev("S-OAK3", ITA, "Acme Polymer USA Holdings, 321 Oak St, Dover, OH 44699"), "PASS")
        self.assertEqual(info["name_basis"], "corporate_form")
        self.check(ev("S-OAK3", ITA, "Acme Polymer Services, 321 Oak St, Dover, OH 44699"), "FAIL", "name_not_held")
        self.check(ev("S-OAK3", ITA, "Acme Polymer USA, 99 Oak St, Dover, OH 44699"), "FAIL",
                   "name_not_held+street_differs")  # only when the street already passes
        self.check(ev("ORG-15", TCEQ, permit("Acme Polymer LP", "DOVER", "321 OAK ST, DOVER, OH 44699"),
                      table="organizations"), "FAIL", "name_not_held")  # no street test on an organization row
        self.check(ev("S-RR", TCEQ, permit("Riverbend Medical Fleet Services, LLC", "X", "5155 N GARNER ST, ROUND ROCK, "
                                           "TX 78699")), "FAIL", "name_not_held")  # EVD-455899 shape stays FAIL
        self.check(ev("S-PIN", ITA, "Pinecrest Industries Group, 4471 Tanner Dr, Lancaster, PA 17699"), "FAIL",
                   "parent_name_lead")  # a parent's name plus a form word
        info = self.check(ev("S-PIN", ITA, "Pinecrest Foam Holdings, 4471 Tanner Dr, Lancaster, PA 17699"), "PASS")
        self.assertEqual(info["name_basis"], "corporate_form")  # the rule as ruled: held "Pinecrest Foam" + Holdings
        self.check(ev("S-OAK3", ITA, "Acme Polymer Holdings, 321 Oak St, Dover, OH 44699"), "FAIL",
                   "parent_name_lead")  # Codex r2 finding 4: the recorded ultimate parent's own name

    def test_permittee_is_one_name(self):  # Codex 5: "Other Operator, Acme Polymer" in a permittee field
        self.check(ev("S-OAK3", TCEQ, permit("Other Operator, Acme Polymer", "DOVER", "321 OAK ST, DOVER, OH 44699")),
                   "FAIL", "name_not_held")

    def test_building_number_is_not_a_street(self):  # Codex 3: EVD-431716 / SITE-002988 shape must not pass
        self.check(ev("S-1604", OSHA, "TAMARACK RUBBER CO, 2718 BUILDING KESWICK STREET, DALTON, GA 30799"),
                   "UNINSPECTABLE", "no_civic_number")

    def test_shared_building_other_suite(self):  # Codex 3: building A with suite 100 vs suite 300
        self.check(ev("S-BLDGA", ITA, "Tamarack Rubber, 10 Industrial Pkwy Bldg A Ste 300, Kent, OH 44299"), "FAIL",
                   "unit_differs")
        self.check(ev("S-BLDGA", ITA, "Tamarack Rubber, 10 Industrial Pkwy Building A Suite 100, Kent, OH 44299"), "PASS")

    def test_spelled_out_po_box_both_sides(self):  # Codex 3: a mailbox on both sides names no place
        self.check(ev("S-POBOX", ITA, "Tamarack Rubber, Post Office Box 12, Lima, OH 45899"), "UNINSPECTABLE", "no_civic_number")

    def test_other_state_fails(self):  # Codex 3: an explicit other state is contrary evidence
        self.check(ev("S-OHIO", ITA, "Tamarack Rubber, 88 Quarry Bend Rd, Marion, TX 75699"), "FAIL", "state_differs")
        self.check(ev("S-OHIO", TCEQ, permit("Tamarack Rubber Company", "MARION", "88 QUARRY BEND RD, MARION, Texas 75699")),
                   "FAIL", "state_differs")
        self.check(ev("S-OHIO", ITA, "Tamarack Rubber, 88 Quarry Bend Rd, Marion, OH 43399"), "PASS")

    def test_designators_and_place_conflicts(self):  # owner split / Codex r2 finding 2: explicit contrary facts
        self.check(ev("S-OAK1", TCEQ, permit("Acme Polymer", "DOVER", "321 OAK ST, STE. 300, DOVER, OH 44699")),
                   "FAIL", "unit_differs")  # the dotted unit reaches the designator test
        self.check(ev("S-OAK1", ITA, "Acme Polymer, 321 Oak St, Ste. 100, Dover, OH 44699"), "PASS")
        self.check(ev("S-OAK4", TCEQ, permit("Acme Polymer", "DOVER", "321 OAK ST, BUILDING B, DOVER, OH 44699")),
                   "FAIL", "unit_differs")
        self.check(ev("S-OAK4", TCEQ, permit("Acme Polymer", "DOVER", "321 OAK ST, BLDG. A, DOVER, OH 44699")), "PASS")
        self.check(ev("S-OAK3", TCEQ, permit("Acme Polymer", "DOVER", "321 OAK ST, DAYTON, OH 45402")),
                   "FAIL", "city_differs")
        self.check(ev("S-OAK3", TCEQ, permit("Acme Polymer", "DOVER", "321 OAK ST, DOVER, TX")), "FAIL", "state_differs")
        self.check(ev("S-OAK3", TCEQ, permit("Acme Polymer", "DOVER", "321 OAK ST, FL 33101")), "FAIL",
                   "state_differs")  # "FL" after the street is Florida, not a floor
        self.check(ev("S-OAK3", TCEQ, permit("Acme Polymer", "DOVER", "321 OAK ST, DOVER OHIO")), "PASS")
        self.check(ev("S-OAK3", TCEQ, permit("Acme Polymer", "DOVER", "321 OAK ST, DAYTON")), "FAIL", "city_differs")
        self.check(ev("S-BLDG", OSHA, "TAMARACK RUBBER CO, 518 FENWICK GROVE RD BLDG 1, WEST FENWICK TWP, OH 44299"),
                   "PASS")  # "Twp" and "Mt." are spellings, not other places

    def test_parenthetical_city_and_zip5(self):  # controller ruling 2026-11-22: either city part, or equal ZIP5s
        for place in ("SOLON, OH 44139", "CLEVELAND, OH 44139", "Solon, OH", "SOLON, OH 44146", "BEDFORD, OH 44139-2201"):
            self.check(ev("S-PAREN", TCEQ, permit("Acme Polymer", "X", f"5 HUB RD, {place}")), "PASS")
        self.check(ev("S-PAREN", TCEQ, permit("Acme Polymer", "X", "5 HUB RD, BEDFORD, OH 44146")), "FAIL", "city_differs")
        self.check(ev("S-PAREN", TCEQ, permit("Acme Polymer", "X", "5 HUB RD, SOLON, PA 44139")), "FAIL", "state_differs")

    # ---- Codex round 3 on 9205837e (owner ruling 2026-11-22, "strict floor, then merge"): each counterexample is not PASS

    def test_r3_1_locality_must_match_positively(self):
        oak = lambda place: ev("S-OAK3", TCEQ, permit("Acme Polymer", "X", f"321 OAK ST{place}"))  # noqa: E731
        self.check(oak(", DAYTON, TX 44699"), "FAIL", "state_differs+city_differs")
        self.check(oak(", DAYTON, TX 44699 1234"), "FAIL", "state_differs+city_differs")  # a space ZIP+4 hides nothing
        self.check(oak(", DOVER, TX 44699 1234"), "FAIL", "state_differs")
        self.check(oak(", OH 45402"), "HELD", "held_for_reading:locality_not_matched")  # no city, another ZIP
        self.check(oak(""), "HELD", "held_for_reading:locality_not_read")  # a bare street
        self.check(oak(", DOVER, OH"), "PASS")

    def test_r3_1_historical_zip_forms_pass(self):
        # The ten historical rows that passed without the locality call (EVD-455166, EVD-455167, EVD-456396, EVD-456397,
        # EVD-458684, EVD-458685, EVD-458686, EVD-458687 with a space ZIP+4; EVD-458756, EVD-458757 ending in a dash) now
        # pass through same_locality(). Synthetic strings of the same shapes:
        for place in (", DOVER, OH 44699 1594", ", DOVER, Ohio -", ", DOVER, OH 44699-1594", ", DOVER, OH 446991594",
                      ", DOVER, OH 44699-"):
            self.check(ev("S-ZEP", TCEQ, permit("Zephyr Plastics Inc", "X", f"22 BIRCH LN{place}")), "PASS")

    def test_r3_2_one_quote_two_records(self):
        for sid in ("S-TWA", "S-TWB"):  # Dayton's permit matches Dayton by city and Dover by ZIP: it passes on neither
            info = self.check(ev(sid, TCEQ, permit("Acme Polymer", "X", "640 LARCH WAY, DAYTON, OH 44699")), "HELD",
                              "held_for_reading:passes_on_two_records")
            self.assertEqual(info["also_passes_on"], {"S-TWA": "S-TWB", "S-TWB": "S-TWA"}[sid])
        self.check(ev("S-TWA", TCEQ, permit("Acme Polymer", "X", "640 LARCH WAY, DAYTON, OH 44601")), "FAIL",
                   "city_differs")

    def test_r3_3_building_and_unit_designators(self):
        self.check(ev("S-B1A", TCEQ, permit("Acme Polymer", "X", "15 LARCH WAY, BLDG. 1-B, DOVER, OH 44699")), "FAIL",
                   "unit_differs")
        self.check(ev("S-B1A", TCEQ, permit("Acme Polymer", "X", "15 LARCH WAY, BLDG 1A, DOVER, OH 44699")), "PASS")
        self.check(ev("S-BN", TCEQ, permit("Acme Polymer", "X", "16 LARCH WAY, BUILDING SOUTH, DOVER, OH 44699")),
                   "FAIL", "unit_differs")
        self.check(ev("S-UA", TCEQ, permit("Acme Polymer", "X", "17 LARCH WAY, UNIT. B, ROOM 1, DOVER, OH 44699")), "FAIL",
                   "unit_differs")
        self.check(ev("S-UA", TCEQ, permit("Acme Polymer", "X", "17 LARCH WAY, UNIT A, RM. 2, DOVER, OH 44699")), "FAIL",
                   "unit_differs")
        self.check(ev("S-UA", TCEQ, permit("Acme Polymer", "X", "17 LARCH WAY, UNIT A, RM 1, DOVER, OH 44699")), "PASS")
        self.check(ev("S-UA", TCEQ, permit("Acme Polymer", "X", "17 LARCH WAY, UNIT A, ROOM 1, BLDG 3, DOVER, OH 44699")),
                   "HELD", "held_for_reading:designator_not_on_both_sides")  # the building is on one side only
        self.check(ev("S-OAK4", TCEQ, permit("Acme Polymer", "DOVER", "321 OAK ST, BLDG. B, DOVER, OH 44699")), "FAIL",
                   "unit_differs")  # control: Building A against Bldg. B

    def test_r3_4_parenthetical_city_is_not_a_name(self):
        self.check(ev("S-SOLON", TCEQ, permit("Solon", "X", "8 AURORA RD, SOLON, OH 44139")), "FAIL", "name_not_held")
        self.check(ev("S-SOLON", TCEQ, permit("Cleveland", "X", "8 AURORA RD, SOLON, OH 44139")), "FAIL", "name_not_held")
        self.check(ev("S-SOLON", TCEQ, permit("Acme Polymer", "X", "8 AURORA RD, SOLON, OH 44139")), "PASS")
        self.check(ev("S-KDIV", TCEQ, permit("Kestrel Division", "X", "12 BIRCH LN, DOVER, OH 44699")), "PASS")  # control

    def test_r3_5_parent_key_equal_to_own(self):
        self.check(ev("S-ARES", TCEQ, permit("Acme Resin Inc", "X", "20 BIRCH LN, DOVER, OH 44699")), "HELD",
                   "held_for_reading:name_equals_parent_key")
        self.check(ev("S-ARES", TCEQ, permit("Acme Resin LLC", "X", "20 BIRCH LN, DOVER, OH 44699")), "PASS")
        self.check(ev("S-ZEP", TCEQ, permit("Zephyr Plastics Inc", "X", "22 BIRCH LN, DOVER, OH 44699")), "PASS")

    # ---- Codex round 4 on 3e091665: two more constructed passes under the strict floor

    def test_r4_1_one_sided_street_suffix(self):  # Codex r4: EVD-999981 / SITE-999981 (S-BASE here) and two neighbours each side
        for sid, street in (("S-BASE", "30 LARCH WAY"), ("S-LVL", "40 LARCH WAY")):  # the record names a level, the quote does not
            self.check(ev(sid, TCEQ, permit("Acme Polymer", "X", f"{street}, DOVER, OH 44699")), "HELD",
                       "held_for_reading:street_suffix_unexplained")
        self.check(ev("S-BASE", TCEQ, permit("Acme Polymer", "X", "30 LARCH WAY, BASEMENT LEVEL, DOVER, OH 44699")),
                   "HELD", "held_for_reading:street_suffix_unexplained+locality_not_read")  # repeating it does not explain it
        for suffix in ("LOWER LEVEL", "MEZZANINE"):  # the quote names a level, the record does not
            self.check(ev("S-ZEP", TCEQ, permit("Zephyr Plastics Inc", "X", f"22 BIRCH LN, {suffix}, DOVER, OH 44699")),
                       "HELD", "held_for_reading:locality_not_read")
        self.check(ev("S-ZEP", TCEQ, permit("Zephyr Plastics Inc", "X", "22 BIRCH LN, DOVER, OH 44699")), "PASS")  # control

    def test_r4_2_second_state_or_zip_in_the_locality(self):  # Codex r4: EVD-999984 / SITE-999984 (S-ZEP here) and neighbours
        for place in (", DAYTON TX 75001, OH 44699", ", DAYTON TX 75001 OH 44699", ", TX, OH 44699",
                      ", DAYTON, TX 75001, OH 44699", ", DAYTON TX, OH 44699", ", DOVER, OH 44699, 44601",
                      ", DAYTON TX 75001, TOWNSHIP OF, OH 44699", ", TX, TOWNSHIP OF, OH 44699",
                      ", DAYTON TX, TOWNSHIP OF, OH 44699"):  # Codex r5: the ECHO "TOWNSHIP OF" form
            self.check(ev("S-ZEP", TCEQ, permit("Zephyr Plastics Inc", "X", f"22 BIRCH LN{place}")), "HELD",
                       "held_for_reading:locality_not_read")
        self.check(ev("S-ZEP", TCEQ, permit("Zephyr Plastics Inc", "X", "22 BIRCH LN, OH 44699, TX 75001")), "FAIL",
                   "state_differs+city_differs")  # a printed other state stays a demonstrated conflict
        self.check(ev("S-ZEP", TCEQ, permit("Zephyr Plastics Inc", "X", "22 BIRCH LN, DOVER, OH 44699")), "PASS")  # control
        self.check(ev("S-ZEP", TCEQ, permit("Zephyr Plastics Inc", "X", "22 BIRCH LN, DOVER, TOWNSHIP OF, OH 44699")),
                   "PASS")  # control: the clean ECHO "TOWNSHIP OF" form still passes

    def test_r3_6_parentheses_are_not_dropped(self):
        for name in ("Acme Polymer (operated by Quill Resins)", "Acme Polymer (Storage Division)"):
            self.check(ev("S-OAK3", TCEQ, permit(name, "X", "321 OAK ST, DOVER, OH 44699")), "HELD",
                       "held_for_reading:name_with_parenthetical")
        self.check(ev("S-OAK3", TCEQ, permit("Acme Polymer Services", "X", "321 OAK ST, DOVER, OH 44699")), "FAIL",
                   "name_not_held")
        self.check(ev("S-OAK3", TCEQ, permit("Acme Polymer USA", "X", "321 OAK ST, DOVER, OH 44699")), "PASS")
        self.check(ev("S-OAK3", TCEQ, permit("Acme Polymer", "X", "321 OAK ST (REAR), DOVER, OH 44699")), "HELD",
                   "held_for_reading:address_with_parenthetical")

    def test_bare_site_label_is_not_the_operator(self):  # owner ruling 2026-11-22, "drop generic labels only"
        for name in ("Plant 2", "Dover", "Tuscarawas County", "North Works", "Ohio"):  # labels, city, county, state
            info = self.check(ev("S-PHOLD", TCEQ, permit(name, "X", "9 ELM RD, DOVER, OH 44699")), "FAIL", "name_not_held")
            self.assertNotIn("name_basis", info, name)
        self.check(ev("S-PLANT2", TCEQ, permit("Plant 2", "X", "77 KILN RD, DOVER, OH 44699")), "FAIL", "name_not_held")
        info = self.check(ev("S-PLANT2", TCEQ, permit("Acme Polymer Plant 2", "X", "77 KILN RD, DOVER, OH 44699")), "PASS")
        self.assertEqual(info["name_basis"], "site_name_other")  # the label beside the operator's own name still binds
        info = self.check(ev("S-AVON", ITA, "Tamarack, 736 Hollis Rd, Sheffield Lake, OH 44098"), "PASS")
        self.assertEqual(info["name_basis"], "site_name_lead")  # a brand or short trading name is a held name

    def test_parent_name_is_a_lead_on_every_path(self):  # owner ruling 2026-11-22, "fail everywhere"
        for name in ("Acme Polymer Holdings", "Acme Polymer Holdings Inc"):  # in the site name, and + a form word
            self.check(ev("S-PHOLD", TCEQ, permit(name, "X", "9 ELM RD, DOVER, OH 44699")), "FAIL", "parent_name_lead")
        self.check(ev("S-PHOLD", TCEQ, permit("Acme Polymer", "X", "9 ELM RD, DOVER, OH 44699")), "PASS")

    def test_osha_four_digit_zip(self):  # EVD-430557: the ZIP lost its leading zero
        self.check(ev("S-CT", ITA, "Kestrel Molding LLC, 77 Marsh St Ext, East Haven, CT 6599"), "PASS")

    def test_osha_mangled_zips_parse(self):  # EVD-430785, EVD-431015: "317E6" and a 9-digit ZIP
        for z in ("317E6", "065991129"):
            self.check(ev("S-CT", ITA, f"Kestrel Molding LLC, 77 Marsh St Ext, East Haven, CT {z}"), "PASS")

    def test_echo_parenthetical_with_semicolon(self):  # EVD-441359: "(XYZ; FORMERLY ...)" is not a field break
        # Owner ruling 2026-11-22, "strict floor": the parenthetical is kept in the name, so the name is held only once it
        # is dropped: HELD for a reader, never PASS (was PASS before the floor).
        self.check(ev("S-BAK", RCRA, "CONTAINMENT SYSTEMS INC (CSI; FORMERLY TANKCO); 3300 ORION DR, BAKERSFIELD, "
                                     "CA 93399" + ECHO_TAIL), "HELD", "held_for_reading:name_with_parenthetical")

    def test_ampersand_and_intersection(self):  # EVD-428624
        self.check(ev("S-AND", OSHA, "TAMARACK RUBBER CO, 7TH AND ASHCROFT LANE, BERWICK, PA 18699"), "PASS")

    def test_same_suite_and_one_sided_unit(self):  # EVD-430253; a unit on one side only is no conflict, and no match
        self.check(ev("S-STE200", ITA, "Tamarack Rubber, 6120 S. Juniper Ln, Suite 200, Goodyear, AZ 85399"), "PASS")
        # Owner ruling 2026-11-22, "strict floor": a designator stated on one side only is HELD (was PASS before the floor).
        self.check(ev("S-BLDG", NPDES, "TAMARACK RUBBER CO; 518 FENWICK GROVE ROAD, WEST FENWICK TWP, OH 44299"
                      + ECHO_TAIL), "HELD", "held_for_reading:designator_not_on_both_sides")

    def test_civic_number_forms(self):  # 463 review: SITE-004431, SITE-011463, SITE-004620 are real civic numbers
        self.check(ev("S-ONE", ITA, "Tamarack Rubber Co, One Heron Dr, Neenah, WI 54999"), "PASS")
        self.check(ev("S-198A", ITA, "Tamarack Rubber Co, 212B LARKIN BLVD, New Bern, NC 28599"), "PASS")
        self.check(ev("S-GRID", OSHA, "TAMARACK RUBBER CO, N52 W24411 CEDAR PLANK ROAD, OCONOMOWOC, WI 53099"), "PASS")

    def test_org_existence_from_permit(self):  # EVD-457166: the permit witnesses the permittee's existence
        self.check(ev("ORG-5", TCEQ, permit("Gulfstar Enterprises LLC", "CORNER AUTO SUPPLY 4417",
                                            "9150 W KESSLER AVE, HOUSTON, TX 77099"), table="organizations"), "PASS")

    def test_org_existence_from_state_filing(self):  # EVD-458053
        q = "legal_name: KESTREL MOLDING LLC; entity_type: SYNTHETIC TYPE Q; status: Synthetic"
        self.check(ev("ORG-8", STATE, q, table="organizations"), "PASS")

    def test_hq_from_usaspending(self):  # EVD-459301
        q = ("recipient_name: TAMARACK RUBBER CO; recipient_uei: X; parent_recipient_name: TAMARACK RUBBER CO; "
             "recipient_address: 880 MILLRACE RD, AKRON, OH 443998219; award_count: 1")
        self.check(ev("ORG-7", USASP, q, "address", "organizations"), "PASS")

    def test_hq_from_sbir_full_state_name(self):  # EVD-458829
        q = "firm_name: ALDER COMPOSITES CORPORATION; uei: X; address: 1294 PALOMA ST STE C4, CHULA VISTA, California 91999"
        self.check(ev("ORG-9", SBIR, q, "address", "organizations"), "PASS")

    # ---- uninspectable: never PASS

    def test_no_civic_number(self):  # equal keys naming only a park cannot tell two places apart
        self.check(ev("S-PARK", ITA, "Tamarack Rubber Co, Willow Bend Industrial Park, Neodesha, KS 66799"),
                   "UNINSPECTABLE", "no_civic_number")

    def test_shifted_columns(self):  # EVD-455505: NC DEQ layer puts a region code in permittee
        q = ("permittee: 3; facility: Tamarack Rubber Company; address: 5530 Bragg Ridge Street, Fayetteville, NC 28399; "
             "county: 2600099; permit_number(s): 3705199999")
        info = self.check(ev("S-NC", NCDEQ, q), "UNINSPECTABLE", "operator_not_a_name")
        self.assertEqual(info["if_facility_operator"], "PASS")

    def test_uninspectable_classes(self):
        self.check(ev("S-NC", "https://example.com/", None), "UNINSPECTABLE", "no_quote")
        self.check(ev("PERSON-1", "https://example.edu/", "x", table="people"), "UNINSPECTABLE", "other_table")
        self.check(ev("S-NONE", ITA, "x, 1 Q St, B, OH 44199"), "UNINSPECTABLE", "record_not_found")
        self.check(ev("ORG-7", "examplecompany.com", "sells foam blocks", table="organizations"),
                   "UNINSPECTABLE", "unknown_source_family")
        self.check(ev("S-NC", RCRA, "TAMARACK RUBBER CO; NO ADDRESS PRINTED; FRS registry 1"), "UNINSPECTABLE",
                   "parse_failed")


    # ---- web quotes: FAIL or READ_REQUIRED, never PASS (controller ruling A, 2026-11-22)

    def web(self, rid, url, quote, cls="own_site", claim="existence", table="sites"):
        return ev(rid, url, quote, claim, table, cls=cls)

    def test_web_own_site_with_street_is_read_required(self):  # mechanics clear, still a reading
        self.check(self.web("S-NC", "https://careers.tamarackrubber.example/plants",
                            "Our Fayetteville plant, 5530 Bragg Ridge Street, makes hose."), "READ_REQUIRED",
                   "mechanics_clear")
        self.check(self.web("S-ONE", "http://tamarackrubber.example/neenah", "Visit us at 1 Heron Dr, Neenah",
                            claim="address"), "READ_REQUIRED", "mechanics_clear")  # number word vs digit
        self.check(self.web("S-LET", "https://www.tamarackrubber.example/", "Street Address: 2210 LARKSPUR ROAD"),
                   "READ_REQUIRED", "mechanics_clear")  # "2210 C": the letter belongs to the civic number

    def test_web_sibling_sites_one_quote(self):  # Codex 4: one quote naming the second sibling's address
        q = "Acme Polymer, 321 Oak Avenue, Suite 300, Dover OH"
        self.check(self.web("S-OAK1", "https://acmepolymer.example/sites", q), "FAIL", "unit_differs")
        self.check(self.web("S-OAK2", "https://acmepolymer.example/sites", q), "READ_REQUIRED", "mechanics_clear")
        self.check(self.web("S-OAK1", "https://acmepolymer.example/sites", "321 Oak Street, Suite 300"), "FAIL",
                   "unit_differs")  # the suite alone changed
        self.check(self.web("S-OAK3", "https://acmepolymer.example/sites", "321 Oak Avenue, Dover"), "READ_REQUIRED",
                   "mechanics_clear")  # another suffix is left to the reader: "Tampa E Blvd" must not FAIL
        self.check(self.web("S-OAK3", "https://acmepolymer.example/", "321 Tampa East Blvd"), "FAIL",
                   "street_absent_from_quote")

    def test_web_area_code_and_zip_are_not_civic_numbers(self):  # Codex 4
        self.check(self.web("S-OAK3", "https://acmepolymer.example/", "Call (321) 555-0100. Visit 99 Oak Street"),
                   "FAIL", "street_absent_from_quote")
        self.check(self.web("S-ZIP", "https://acmepolymer.example/", "12 Oak Street, Dover, OH 43000"),
                   "FAIL", "street_absent_from_quote")

    def test_web_other_operator_or_tenant_never_passes(self):  # Codex 5
        self.check(self.web("ORG-15", "https://news.example/a", "Acme Polymer Services opened a plant", cls="press",
                            table="organizations"), "READ_REQUIRED", "mechanics_clear")
        self.check(self.web("S-OAK3", "https://acmepolymer.example/history",
                            "Acme Polymer formerly ran 321 Oak Street; Neighbor Resins operates it now"),
                   "READ_REQUIRED", "mechanics_clear")
        self.check(self.web("S-PAGES", "https://other-molder.pages.dev/", "12 Kiln Rd"), "FAIL", "not_own_site")
        self.check(self.web("S-PAGES", "https://acme.pages.dev/plant", "12 Kiln Rd"), "READ_REQUIRED", "mechanics_clear")

    def test_web_platform_host_and_path(self):  # ruling A: on a platform host, host AND path must match
        self.check(self.web("ORG-8", "https://kestrelmolding.wixsite.com/home/contact", "Kestrel molds caps",
                            table="organizations"), "READ_REQUIRED", "mechanics_clear")
        for url in ("https://othermolder.wixsite.com/home", "https://kestrelmolding.wixsite.com/other",
                    "https://www.linkedin.com/company/tamarack"):
            self.check(self.web("ORG-8", url, "Kestrel molds caps", table="organizations"), "FAIL", "not_own_site")
        self.assertFalse(b.own_domain(("sites.google.com", "view/x"), ("sites.google.com", "")))  # bare root
        self.assertTrue(b.own_domain(("na.tamarack.example", ""), ("tamarack.example", "about")))

    def test_web_satellite_plant_as_hq(self):  # Codex 6: an organization address quote is always a reading
        self.check(self.web("ORG-15", "https://acmepolymer.example/contact",
                            "Our Center, OH plant; headquarters: 9 Main St, Dayton, OH", claim="address",
                            table="organizations"), "READ_REQUIRED", "mechanics_clear")

    def test_web_off_domain_and_street_failures(self):
        self.check(self.web("S-NC", "https://hosedepot.example/brands/tamarack", "5530 Bragg Ridge St, Fayetteville"),
                   "FAIL", "not_own_site")
        self.check(self.web("S-NC", "https://www.tamarackrubber.example/", "Our plant at 812 Cedar Mill Rd"),
                   "FAIL", "street_absent_from_quote")
        self.check(self.web("S-NC", "https://hosedepot.example/", "Tamarack Rubber, Fayetteville NC"),
                   "FAIL", "street_absent_from_quote+not_own_site")
        info = self.check(self.web("S-NC", "https://www.tamarackrubber.example/", "5530 Braggridge Street"),
                          "FAIL", "street_absent_from_quote")
        self.assertEqual(info.get("street_limit"), "spacing")  # measured, never passing
        info = self.check(self.web("S-NC", "https://tamarackhose.example/", "5530 Bragg Ridge St"), "FAIL", "not_own_site")
        self.assertEqual(info.get("name_alt"), "name_in_host")

    def test_web_read_required_reasons(self):
        self.check(self.web("ORG-7", "https://rubberdirectory.example/m/77", "A hose and belting maker in Akron",
                            cls="press", table="organizations"), "READ_REQUIRED", "name_absent_from_quote")
        self.check(self.web("ORG-2", "https://northfield.example/", "Northfield makes resins", table="organizations"),
                   "READ_REQUIRED", "no_record_website")
        self.check(self.web("S-BLANK", "https://www.tamarackrubber.example/", "Our Wickliffe plant"),
                   "READ_REQUIRED", "web_record_no_street")
        self.check(self.web("S-NC", "https://state.example/registry/1", "TAMARACK RUBBER CO, 5530 BRAGG RIDGE ST",
                            cls="government_filing"), "READ_REQUIRED", "web_class_untested")

    def test_no_url_row_is_ever_pass(self):  # ruling A as a property over every fixture record, class and claim
        quotes = ("Tamarack Rubber Company, 5530 Bragg Ridge Street", "Acme Polymer, 321 Oak Street, Suite 100",
                  "Kestrel Molding LLC, 1180 Dorsey Ave", "Headquarters: 880 Millrace Rd, Akron, OH")
        urls = ("https://www.tamarackrubber.example/", "https://acmepolymer.example/", "https://acme.pages.dev/",
                "https://kestrelmolding.wixsite.com/home", "https://directory.example/x")
        recs = [(s["site_id"], "sites") for s in SITES] + [(o["org_id"], "organizations") for o in ORGS]
        for rid, table in recs:
            for url in urls:
                for q in quotes:
                    for cls in ("own_site", "directory", "press", "registry", "government_filing"):
                        for claim in ("existence", "address", "scope"):
                            v = b.judge(ev(rid, url, q, claim, table, cls=cls), self.idx)[0]
                            self.assertNotEqual(v, "PASS", (rid, url, q, cls, claim))


class ProgramAndEcosystemVerdicts(unittest.TestCase):
    def test_structured_claims_bind_to_the_record_and_locality(self):
        with tempfile.TemporaryDirectory() as tmp:
            tree = Path(tmp)
            (tree / "data").mkdir()
            (tree / "data/programs.csv").write_text(
                "program_id,program_name,institution_org_id,city,state\n"
                "PROG-T1,Polymer Training Center,ORG-T1,Dover,OH\n")
            (tree / "data/ecosystem.csv").write_text(
                "org_id,legal_name,city,state,record_grain,office_name,parent_institution_org_id\n"
                "ORG-T1,Acme Institute,Dover,OH,institution,,\n"
                "ORG-T2,Acme Licensing Office,Dover,OH,office,Licensing Office,ORG-T1\n")
            with patch.object(b, "TREE", tree):
                idx = b.Index.load()
            for table, rid, name in (("programs", "PROG-T1", "Polymer Training Center"),
                                     ("ecosystem", "ORG-T1", "Acme Institute"),
                                     ("ecosystem", "ORG-T2", "Licensing Office")):
                for claim in ("existence", "scope", "address"):
                    for operator, place, verdict in (
                        (name, "Dover, OH", "PASS"),
                        ("Another Institution", "Dover, OH", "FAIL"),
                        (name, "Cleveland, OH", "FAIL"),
                        (name, "Dover, DE", "FAIL"),
                    ):
                        with self.subTest(table=table, claim=claim, operator=operator, place=place):
                            quote = f"recipient_name: {operator}; recipient_address: 100 Elm St, {place}"
                            row = ev(rid, "USAspending bulk synthetic", quote, claim, table)
                            self.assertEqual(b.judge(row, idx)[0], verdict)
                with self.subTest(table=table, claim="code"):
                    quote = f"recipient_name: {name}; recipient_address: 100 Elm St, Dover, OH"
                    row = ev(rid, "USAspending bulk synthetic", quote, "code", table)
                    self.assertEqual(b.judge(row, idx)[0], "UNINSPECTABLE")

            quote = "recipient_name: Acme Institute; recipient_address: 100 Elm St, Dover, OH"
            self.assertEqual(b.judge(ev("PROG-T1", "USAspending bulk synthetic", quote, table="programs"), idx)[0],
                             "FAIL")
            self.assertEqual(b.judge(ev("ORG-T2", "USAspending bulk synthetic", quote, table="ecosystem"), idx)[:2],
                             ("FAIL", "parent_name_lead"))
            self.assertEqual(b.judge(ev("ORG-T1", "USAspending bulk synthetic", quote, table="organizations"), idx)[:2],
                             ("UNINSPECTABLE", "record_not_found"))


class GateMechanics(unittest.TestCase):
    parallel_safe = True

    def test_any_column_edit_regates(self):  # ruling D / Codex 2: source_class and created_by edits included
        base = [ev("S-PROS", ITA, "q", eid=f"EVD-{n}") for n in range(1, 6)]
        head = [dict(base[0]), dict(base[1], record_id="S-CARN"), dict(base[2], source_class="own_site"),
                dict(base[3], created_by="lane-b"), dict(base[4], notes="x"), ev("S-CARN", ITA, "q", eid="EVD-9")]
        head[0]["_at"] = "data/evidence_moved.csv:9"  # a row that only moved shard or line is unchanged
        self.assertEqual([e["evidence_id"] for e in b.changed_rows(base, head)],
                         ["EVD-2", "EVD-3", "EVD-4", "EVD-5", "EVD-9"])
        migrated = [dict(e, address_role="") for e in base]  # a schema column added empty edits no row
        self.assertEqual(b.changed_rows(base, migrated), [])
        migrated[0]["address_role"] = "plant"  # filling it does
        self.assertEqual([e["evidence_id"] for e in b.changed_rows(base, migrated)], ["EVD-1"])

    def test_an_email_cut_alone_is_not_regated(self):  # owner ruling 2026-12-05 "Cut the address in place"
        base = [ev("S-PROS", ITA, "q", eid=f"EVD-{n}") for n in range(1, 8)]
        base[0]["claim_detail"] = "Sales: jo.lee@example.com, (330) 555-0100"
        base[1]["claim_detail"] = "Contact a.b@example.com or c.d@example.com today"
        base[2]["notes"] = "asked x.y@example.com"
        base[3]["claim_detail"] = "Contact a.b@example.com"
        base[4]["claim_detail"] = "Contact a.b@example.com"
        base[5]["claim_detail"] = "no address here"
        base[6]["source_ref"] = "TRI 12345 (public contact p.q@example.com)"
        head = [dict(base[0], claim_detail="Sales: [email removed], (330) 555-0100"),  # cut alone: passed over
                dict(base[1], claim_detail="Contact [email removed] or c.d@example.com today"),  # one of two cut: passed over
                dict(base[2], notes="asked [email removed]"),  # notes: passed over
                dict(base[3], claim_detail="Contact [email removed] at 9 Elm St"),  # cut plus a new fact: re-gated
                dict(base[4], claim_detail="Contact [email removed]", record_id="S-CARN"),  # cut plus another column: re-gated
                dict(base[5], claim_detail="no address [email removed]"),  # nothing to cut: re-gated
                dict(base[6], source_ref="TRI 12346 (public contact [email removed])")]  # cut plus a changed ID: re-gated
        self.assertEqual([e["evidence_id"] for e in b.changed_rows(base, head)], ["EVD-4", "EVD-5", "EVD-6", "EVD-7"])
        self.assertEqual([e["evidence_id"] for e in b.email_cut_rows(base, head)], ["EVD-1", "EVD-2", "EVD-3"])
        self.assertFalse(b.email_cut_only(None, b.changed_rows(base, head)[0]))  # a new row is never a cut

    def test_the_cli_lists_every_cut_row(self):  # Codex round 2 on PR #604, finding 3: main's own output, not the helper
        base = [dict(ev("S-PROS", ITA, "q", eid=f"EVD-{n}"), claim_detail=f"Write jo{n}@example.com") for n in range(1, 202)]
        head = [dict(e, claim_detail="Write [email removed]") for e in base]
        load = lambda ref, pattern: (base if ref == "BASE" else head) if pattern == "evidence_*.csv" else []
        out = io.StringIO()
        with tempfile.TemporaryDirectory() as d, mock.patch.object(b, "rows", load), \
                mock.patch.object(b, "resolve_base", lambda *a: "BASE"), mock.patch.object(b, "git", lambda *a, **k: ""), \
                contextlib.redirect_stdout(out):
            code = b.main(["--provenance-since", "main", "--tree", d])
        text = out.getvalue()
        self.assertIn("email cut: 201 evidence rows", text)
        self.assertEqual(sum(f"\n  EVD-{n} " in text for n in range(1, 202)), 201, "a passed-over row missing from main's list")
        self.assertIn("wherever the gate replays website proofs", text)
        self.assertEqual(code, 0, text)

    def test_a_cut_that_hides_another_change_is_regated(self):  # Codex round 1 on PR #604, findings 1-7
        def pair(base_changes, head_changes, drop=()):
            base = dict(ev("S-PROS", ITA, "q", eid="EVD-1"), **base_changes)
            head = {k: v for k, v in dict(base, **head_changes).items() if k not in drop}
            return [base], [head]
        cut = lambda *a, **k: [e["evidence_id"] for e in b.email_cut_rows(*pair(*a, **k))]
        regated = lambda *a, **k: [e["evidence_id"] for e in b.changed_rows(*pair(*a, **k))]
        mail = {"claim_detail": "Write pat.o'neil@example.com"}
        self.assertEqual(cut(mail, {"claim_detail": "Write [email removed]"}), ["EVD-1"])  # the whole address: a cut
        self.assertEqual(regated(mail, {"claim_detail": "Write pat.o'[email removed]"}), ["EVD-1"])  # 1: part of it stays
        url = {"source_ref": "https://acmepolymer.example/plant/42?to=pat@example.org"}
        self.assertEqual(regated(url, {"source_ref": "https:[email removed]"}), ["EVD-1"])  # round 2: a URL's host and path
        self.assertEqual(regated(url, {"source_ref": "https://acmepolymer.example/plant/42?to=[email removed]"}), ["EVD-1"])
        text = {"source_ref": "Public contact jo@example.com; parent X"}  # the repair's source_ref form: an address in text
        self.assertEqual(cut(text, {"source_ref": "Public contact [email removed]; parent X"}), ["EVD-1"])
        self.assertEqual(regated(mail, {"claim_detail": "Write [EMAIL REMOVED]"}), ["EVD-1"])  # 7: the marker is exact text
        self.assertEqual(regated(mail, {"claim_detail": "Write [email removed]", "address_role": ""}), ["EVD-1"])  # 2: added empty column
        self.assertEqual(regated(dict(mail, address_role=""), {"claim_detail": "Write [email removed]"}, drop=("address_role",)),
                         ["EVD-1"])  # 2: removed empty column
        self.assertEqual(regated(dict(mail, notes="A\nB"), {"claim_detail": "Write [email removed]"}), ["EVD-1"])  # 3: a line break
        for b_changes, h_changes, drop in ((mail, {"claim_detail": "Write pat.o'[email removed]"}, ()),
                                           (mail, {"claim_detail": "Write [EMAIL REMOVED]"}, ()),
                                           (mail, {"claim_detail": "Write [email removed]", "address_role": ""}, ()),
                                           (dict(mail, address_role=""), {"claim_detail": "Write [email removed]"}, ("address_role",)),
                                           (dict(mail, notes="A\nB"), {"claim_detail": "Write [email removed]"}, ()),
                                           (url, {"source_ref": "https:[email removed]"}, ())):
            self.assertEqual(cut(b_changes, h_changes, drop=drop), [], h_changes)  # round 2: re-gated is never also listed as a cut
        cuts = [dict(ev("S-PROS", ITA, "q", eid=f"EVD-{n}"), _at=f"data/evidence_x.csv:{n}") for n in range(1, 202)]
        report = b.email_cut_report(cuts)  # 5: every row, none left out
        self.assertTrue(report.startswith("email cut: 201 evidence rows"))
        self.assertEqual(report.count("\n  EVD-"), 201)
        self.assertIn("still replayed", report)  # 6: the line says a website witness is still read
        with tempfile.TemporaryDirectory() as tmp:  # 4: a header the loader cannot map one-to-one fails closed
            (Path(tmp) / "data").mkdir()
            old_tree = b.TREE
            try:
                b.TREE = Path(tmp)
                for header in ("evidence_id,notes,notes", "evidence_id,_at,notes", 'evidence_id,"old\rnote"', 'evidence_id,"old\nnote"'):
                    (Path(tmp) / "data" / "evidence_t.csv").write_text(header + "\nEVD-1,a,b\n", encoding="utf-8")
                    with self.assertRaises(subprocess.CalledProcessError, msg=header):
                        b.rows(None, "evidence_*.csv")
                (Path(tmp) / "data" / "evidence_t.csv").write_text("evidence_id,notes\nEVD-1,a\n", encoding="utf-8")
                self.assertEqual([r["evidence_id"] for r in b.rows(None, "evidence_*.csv")], ["EVD-1"])
            finally:
                b.TREE = old_tree

    def test_a_bracketed_at_address_and_a_labelled_mobile_number_are_cuts(self):  # owner rulings 2026-12-06 07:16, 08:54
        def judge(column, old, new, eid="EVD-423801"):  # a row the ruling names, unless eid says otherwise
            base = [dict(ev("S-PROS", ITA, "q", eid=eid), **{column: old})]
            head = [dict(base[0], **{column: new})]
            cut = [e["evidence_id"] for e in b.email_cut_rows(base, head)]
            regated = [e["evidence_id"] for e in b.changed_rows(base, head)]
            self.assertNotEqual(cut, regated, new)  # a row is one or the other, never both
            return "cut" if cut else "regated"
        at = "Lab | jo.roe [at] uni.edu | Polymer synthesis"
        tel = "Head of sales Telefon: 330-555-0100 Mobil: 330-555-0199 E-Mail: [email removed]"
        tx = "Mob. +1 (281) 5550199 jo.doe@example.com"
        cuts = ((at, "Lab | [email removed] | Polymer synthesis"),
                ("Write jo.roe [at] uni.edu.", "Write [email removed]."),  # the full stop stays
                ("jo-roe [at] mail.uni-x.edu", "[email removed]"),  # starts the cell; inner hyphens
                (tel, tel.replace("330-555-0199", "[phone removed]")),  # the label stays
                (tx, "Mob. [phone removed] [email removed]"),  # both forms in one cell
                (tx, "Mob. [phone removed] jo.doe@example.com"),
                ("Mob. +1 (281) 5550199 [email removed]", "Mob. [phone removed] [email removed]"),  # after #605's cut
                ("Mobile: 330.555.0199", "Mobile: [phone removed]"),  # each spelling
                ("Cell: (330) 555-0199", "Cell: [phone removed]"),
                ("Mob. 330 555 0199, office", "Mob. [phone removed], office"),
                ("Mobil: 3305550199 | x", "Mobil: [phone removed] | x"))
        for old, new in cuts:
            self.assertEqual(judge("notes", old, new), "cut", new)
            self.assertEqual(judge("notes", old, new, eid="EVD-1"), "regated", new)  # only the 5 rows the ruling names
        named = ("EVD-399726", "EVD-423801", "EVD-423802", "EVD-423902", "EVD-423903")  # the 07:16 ruling, DECISIONS.md
        self.assertEqual(b.NAMED_CUT_ROWS, frozenset(named))
        for eid in named:
            self.assertEqual(judge("notes", at, "Lab | [email removed] | Polymer synthesis", eid=eid), "cut", eid)
        self.assertEqual(judge("notes", "Write jo@example.com", "Write [email removed]", eid="EVD-1"), "cut")  # #604 in any row
        for old, new in ((at, "Lab | jo.[email removed] | Polymer synthesis"),  # part of the name stays
                         (at, "Lab | [email removed] uni.edu | Polymer synthesis"),  # the host stays
                         (at, "Lab | [phone removed] | Polymer synthesis"),  # the wrong marker
                         (at, "Lab | [email removed] | Polymer"),  # a cut plus another change
                         ("Lab | jo.roe (at) uni.edu", "Lab | [email removed]"),  # only "[at]"
                         ("Write jo.roe[at]uni.edu.", "Write [email removed]."),  # "[at]" needs a space each side
                         ("Write jo.roe[at] uni.edu", "Write [email removed]"),  # Codex #606 round 2, FOLLOW-UP
                         ("Write jo.roe [at]uni.edu", "Write [email removed]"),
                         ("https://uni.example/plant/42?to=jo [at] uni.edu", "https://uni.example/plant/42?to=[email removed]"),
                         ("https://x.example/a:jo [at] uni.edu", "https://x.example/a:[email removed]"),  # round 1, 3
                         ("https://x.example/a,jo [at] uni.edu", "https://x.example/a,[email removed]"),  # round 2, 3
                         ("aa\u2019jo [at] uni.edu", "aa\u2019[email removed]"),  # round 1, 5: a curly apostrophe
                         ("jo [at] mail.uni.xn--80a1b", "[email removed].xn--80a1b"),  # round 1, 5: a host label left
                         ("jo [at] a.example.xn--99a9a", "[email removed]--99a9a"),  # round 2, FOLLOW-UP
                         ("jo [at] uni..edu", "[email removed]"),  # round 1, 6: an empty host label
                         ("jo [at] uni.edu..edu", "[email removed]..edu"),  # round 2, 5-6
                         ("jo [at] uni.edu\u0301x", "[email removed]\u0301x"),  # round 2, 5-6: a combining accent
                         ("jo [at] uni.edu9", "[email removed]9"),  # round 1, 8: the host's end
                         ("jo [at] uni-.edu", "[email removed]"),  # a host label ending in a hyphen
                         ("jo [at] x.Mobile: 330-555-0199", "[email removed]: [phone removed]"),  # round 1, 7
                         ("jo [at] x.Mobile: 330-555-0199", "[email removed]: 330-555-0199"),  # round 2, 7
                         ("jo [at] x.com@y.com", "[email removed]@y.com"),
                         (tel, tel.replace("330-555-0100", "[phone removed]")),  # a number not labelled mobile
                         (tel, tel.replace("Mobil: 330-555-0199", "[phone removed]")),  # the label cut with it
                         (tel, tel.replace("330-555-0199", "330-[phone removed]")),  # part of the number stays
                         (tel, tel.replace("330-555-0199", "[PHONE REMOVED]")),  # the marker is exact text
                         (tel, tel.replace("330-555-0199", "[email removed]")),  # the wrong marker
                         ("Call 330-555-0199", "Call [phone removed]"),  # no label
                         ("mobile: 330-555-0199", "mobile: [phone removed]"),  # the label's case is exact
                         ("Fuel cell 2000-3000 hours", "Fuel cell [phone removed] hours"),  # a label word without "." or ":"
                         ("Mob.3305550199", "Mob.[phone removed]"),  # no space after the label
                         ("Mob. 55-0199", "Mob. [phone removed]"),  # too short
                         ("Mob. +49 171 1234567", "Mob. [phone removed]"),  # not a US number
                         ("Mobil: 330-5550-1", "Mobil: [phone removed]-1"),  # round 1, 1
                         ("Mobil: 330-555-01999", "Mobil: [phone removed]"),  # a number that runs on
                         ("Mobil: 330-555-0199\u20119", "Mobil: [phone removed]\u20119"),  # round 2, 1: U+2011
                         ("Mob. 330 555 0199 9 to 5", "Mob. [phone removed] 9 to 5"),  # a number that cannot end cleanly
                         ("Mob. 330-555-0199 99%", "Mob. [phone removed]%"),  # round 1, 2
                         ("Mob. 330-555-0199 99 %", "Mob. [phone removed] %"),  # round 2, 2
                         ("Mob. 330-555-0199 99 %", "Mob. [phone removed] 99 %"),
                         ("Mob. 3305550199ext", "Mob. [phone removed]ext"),
                         ("https://x.example/Mob. 3305550199", "https://x.example/Mob. [phone removed]"),  # round 1, 3
                         ("aaa_cell: 3305550199", "aaa_cell: [phone removed]"),  # round 1, 4: a field name
                         ("aaaaMobile: 330-555-0199", "aaaaMobile: [phone removed]")):  # round 1, 8: the label's left
            self.assertEqual(judge("claim_detail", old, new), "regated", new)
        with mock.patch.object(b, "CUT_FORMS", ((b.re.compile("ab"), "X"), (b.re.compile("bc"), "Y"))):
            self.assertEqual(b.cut_spans("abc", named=True), [])  # overlapping stretches: none is a cut

    def test_label_names_its_folder_exactly(self):  # ruling E
        self.assertEqual(b.label_folder("lane-a-2026-11-22"), "lane-a-2026-11-22")
        self.assertEqual(b.label_folder("claude-code lane-a-2026-11-22"), "lane-a-2026-11-22")
        for label in ("claude-code lane-a extra", "p2-apply (integrator)", "../x", "a b c", ""):
            self.assertEqual(b.label_folder(label), "", label)

    def test_provenance_rules(self):  # ruling E / Codex 7
        checks = {"lane-a": b"print('ok')\n", "lane-b": b"  \n", "lane-old": b"print(1)\n", "lane-a-2026-11-22": b"x"}
        on_base = {"lane-old"}

        def problems(labels, base_labels=()):
            rows = [dict(ev("S-PROS", ITA, "q"), created_by=c) for c in labels]
            return b.provenance_problems(rows, set(base_labels), lambda f: f in on_base,
                                         lambda f: checks.get(f, b"").strip())
        self.assertEqual(problems(["lane-a", "claude-code lane-a"]), [])
        for label, why in (("lane-b", "MISSING tasks/lane-b/check.py"),  # whitespace-only check.py
                           ("claude-code lane-a extra", "names no folder"),  # extra token
                           ("lane", "MISSING tasks/lane/check.py"),  # a prefix of a folder is not that folder
                           ("lane-a-2026-11-21", "MISSING tasks/lane-a-2026-11-21/check.py"),  # different date
                           ("codex lane-old", "already exists on the base")):  # a new label borrowing a folder
            self.assertIn(why, problems([label])[0], label)
        self.assertEqual(problems(["lane-old"], base_labels=["lane-old"]), [])  # presence only: nothing is executed

    def test_tree_reads_refuse_symlinks_and_escapes(self):  # ruling F
        with tempfile.TemporaryDirectory() as d:
            t = Path(d) / "tree"
            (t / "tasks" / "lane-a").mkdir(parents=True)
            (Path(d) / "secret").write_text("x")
            (t / "tasks" / "lane-a" / "check.py").symlink_to(Path(d) / "secret")
            (t / "tasks" / "lane-a" / "README.md").write_text("ok")
            old, b.TREE = b.TREE, t
            try:
                self.assertIsNone(b.tasks_file(None, "tasks/lane-a/check.py"))
                self.assertIsNone(b.tasks_file(None, "tasks/../secret"))
                self.assertEqual(b.tasks_file(None, "tasks/lane-a/README.md"), b"ok")
            finally:
                b.TREE = old

    def test_tree_fails_closed(self):  # ruling F: a symlinked shard
        with tempfile.TemporaryDirectory() as d:
            t = Path(d) / "tree"
            (t / "data").mkdir(parents=True)
            (Path(d) / "outside.csv").write_text("evidence_id\nEVD-1\n")
            (t / "data" / "evidence_x.csv").symlink_to(Path(d) / "outside.csv")
            with contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(b.main(["--all", "--tree", str(t)]), 2)

    def test_held_rows_fail_the_gate(self):
        with tempfile.TemporaryDirectory() as d:
            t = Path(d)
            (t / "data").mkdir()
            (t / "data" / "organizations_OH.csv").write_text(
                "org_id,legal_name,trade_names,website,hq_city,hq_state\n"
                "ORG-T1,Acme Polymer,,https://acmepolymer.example/,Dover,OH\n")
            (t / "data" / "sites_OH.csv").write_text("site_id,org_id,site_name,city,state,street_address\n")
            (t / "data" / "evidence_t.csv").write_text(
                "evidence_id,record_table,record_id,claim_type,claim_detail,source_ref,source_class,created_by\n"
                "EVD-T1,organizations,ORG-T1,existence,synthetic claim; quote: Acme Polymer makes parts.,"
                "https://acmepolymer.example/about,own_site,lane-t\n")
            head = subprocess.run(["git", "-C", str(ROOT), "rev-parse", "HEAD"], capture_output=True, text=True).stdout
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                code = b.main(["--new-since", head.strip(), "--tree", str(t)])
        self.assertEqual(code, 1, out.getvalue())
        self.assertIn("READ_REQUIRED", out.getvalue())
        self.assertIn("BINDING_PROOF.csv", out.getvalue())

    def test_report_counts_sum(self):
        res = [{"verdict": v, "reason": "", "created_by": "x", "source_family": "url"} for v in b.VERDICTS]
        with contextlib.redirect_stdout(io.StringIO()):
            b.report(res, len(b.VERDICTS))
            with self.assertRaises(AssertionError):
                b.report(res, len(b.VERDICTS) + 1)

    def test_audit_sample_admits_nothing(self):
        res = [{"evidence_id": f"EVD-{n}", "verdict": "PASS" if n % 4 else "FAIL", "created_by": "lane-a"}
               for n in range(100)]
        pick = b.audit_sample(res, 10, "7")["lane-a"]
        self.assertEqual(len(pick), 10)
        self.assertTrue(all(r["verdict"] == "PASS" for r in pick))
        self.assertEqual(pick, b.audit_sample(list(reversed(res)), 10, "7")["lane-a"])  # order-free
        self.assertNotEqual(pick, b.audit_sample(res, 10, "8")["lane-a"])  # the seed moves it


def has_commits(*shas):
    return all(subprocess.run(["git", "-C", str(ROOT), "cat-file", "-e", f"{s}^{{commit}}"],
                              capture_output=True).returncode == 0 for s in shas)


class WebProofs(unittest.TestCase):
    SOURCE = "https://acmepolymer.example/about"
    QUOTE = "Acme Polymer makes components for the automotive industry."
    CAPTURE = f"<main><p>Markets</p><p>{QUOTE}</p></main>".encode()
    FOLDER = "tasks/lane-t/"
    BASE = "0" * 40
    PR_HEAD = "1" * 40

    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.tree = Path(temp.name).resolve()
        (self.tree / "data").mkdir()
        (self.tree / self.FOLDER).mkdir(parents=True)
        (self.tree / self.FOLDER / "README.md").write_text("Built by: Codex\n")
        (self.tree / self.FOLDER / "check.py").write_text("raise SystemExit('PR script executed')\n")
        (self.tree / "data/organizations_OH.csv").write_text(
            "org_id,legal_name,trade_names,website\n"
            "ORG-T1,Acme Polymer,,https://acmepolymer.example/\n"
            "ORG-T2,Acme Polymer II,,https://acmepolymer.example/\n")
        with (self.tree / "data/organizations_OH.csv").open() as f:
            self.base_orgs = list(csv.DictReader(f))
        self.base_tables = {}
        self.ev = dict(evidence_id="EVD-T1", record_table="organizations", record_id="ORG-T1",
                       claim_type="activity", claim_detail=f"markets_served=automotive; quote: {self.QUOTE}",
                       source_ref=self.SOURCE, source_class="own_site", created_by="codex lane-t",
                       observed_date="2026-11-23", tier_effect="supports_A")
        self.proof = dict(evidence_id="EVD-T1", record_id="ORG-T1", claim_sha256=b.claim_sha256(self.ev),
                          capture=self.SOURCE, capture_date="2026-11-23", reader_date="2026-11-23",
                          capture_sha256=hashlib.sha256(self.CAPTURE).hexdigest(), quote_offset=8,
                          verdict="VERIFIED", reader_family="Gemini Hydrogen")
        self.capture = self.CAPTURE
        self.fetch_error = None

    def archive(self, timestamp, *, duplicate=False):
        day = f"{timestamp[:4]}-{timestamp[4:6]}-{timestamp[6:8]}"
        prefix = "https://web.archive.org/web/"
        indexed = f"{prefix}{timestamp}/{self.SOURCE}"
        self.proof.update(capture=f"{prefix}{timestamp}id_/{self.SOURCE}", capture_date=day)
        line = f"EVD-T1,{indexed},{day},codex lane-t\n"
        (self.tree / "data/archive_links.csv").write_text(
            "evidence_id,archive_ref,captured_at,created_by\n" + line * (2 if duplicate else 1))

    def run_gate(self, *, proof_bytes=None, mode="--verify-proofs", git_read=None, pr_head=PR_HEAD, held_proof=False):
        with (self.tree / "data/evidence_t.csv").open("w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, self.ev)
            writer.writeheader()
            writer.writerow(self.ev)
        p = self.tree / self.FOLDER / "BINDING_PROOF.csv"
        if proof_bytes is None:
            with p.open("w", newline="", encoding="utf-8") as f:
                writer = csv.DictWriter(f, b.PROOF_COLS)
                writer.writeheader()
                writer.writerow(self.proof)
        else:
            p.write_bytes(proof_bytes)
        out = io.StringIO()
        rows = b.rows
        args = [mode, self.BASE]
        if pr_head is not None:
            args.extend(["--tree", str(self.tree), "--pr-head", pr_head])

        def tree_rows(ref, pattern):
            if ref:
                return self.base_orgs if pattern == "organizations_*.csv" else self.base_tables.get(pattern, [])
            return rows(ref, pattern)

        tasks_file = b.tasks_file

        def read_task(ref, path):
            return tasks_file(None if held_proof and ref == self.BASE else ref, path)

        with (
            contextlib.redirect_stdout(out),
            patch.object(b, "tasks_file", side_effect=read_task),
            patch.object(b, "resolve_base", return_value=self.BASE),
            patch.object(b.facts, "tree", return_value={}),  # this folder is no git checkout; test_facts_move.py compares a real one
            patch.object(b, "rows", side_effect=tree_rows),
            patch.object(b, "git", side_effect=git_read, return_value=f"{self.BASE} {self.PR_HEAD}\n2026-11-23\n") as git,
            patch.object(b, "fetch_url", return_value=self.capture, side_effect=self.fetch_error) as fetch,
        ):
            code = b.main(args)
        self.git = git
        self.fetch = fetch
        return code, out.getvalue()

    def assert_held(self, problem, **kwargs):
        code, out = self.run_gate(**kwargs)
        self.assertEqual(code, 1, out)
        self.assertIn(problem, out)
        self.assertNotIn("web_proof_replayed", out)

    def test_valid_live_and_archived_proofs(self):
        for stamp in (None, "20241123013000"):  # inclusive two-calendar-year boundary
            with self.subTest(stamp=stamp):
                if stamp:
                    self.archive(stamp)
                code, out = self.run_gate()
                self.assertEqual(code, 0, out)
                self.assertIn("1 PASS", out)
                self.fetch.assert_called_once_with(self.proof["capture"])

    def test_line_offer_requires_an_archived_replaying_quote(self):
        self.ev.update(claim_type="offers_line_from", claim_detail=f"offers_line_from; quote: {self.QUOTE}",
                       tier_effect="supports_U")
        self.proof["claim_sha256"] = b.claim_sha256(self.ev)
        self.assert_held("line offer needs an archived id_ capture")
        self.archive("20261123013000")
        code, out = self.run_gate()
        self.assertEqual(code, 0, out)
        self.assertIn("1 PASS", out)
        self.capture = b"<main><p>Different text at the original source.</p></main>"
        self.proof["capture_sha256"] = hashlib.sha256(self.capture).hexdigest()
        self.assert_held("line_offer_replay_failed")
        self.assert_held("the quote is not at that offset")

    def test_program_and_ecosystem_web_rows_require_proof_replay(self):
        for table, rid, column, values in (
            ("programs", "PROG-T1", "program_id", {"program_name": "Polymer Training Center", "url": self.SOURCE}),
            ("ecosystem", "ORG-T3", "org_id", {"legal_name": "Acme Institute", "record_grain": "institution",
                                             "website": "https://acmepolymer.example/"}),
            ("ecosystem", "ORG-T4", "org_id", {"legal_name": "Acme Institute Office", "record_grain": "office",
                                             "tto_url": self.SOURCE, "website": "https://acmepolymer.example/"}),
        ):
            with self.subTest(record=rid):
                filename = f"{table}.csv"
                record = {column: rid, "city": "Dover", "state": "OH", **values}
                self.base_tables[filename] = [record]
                with (self.tree / "data" / filename).open("w", newline="") as f:
                    writer = csv.DictWriter(f, record)
                    writer.writeheader()
                    writer.writerow(record)
                self.ev.update(record_table=table, record_id=rid, claim_type="scope", source_ref=self.SOURCE)
                self.proof.update(record_id=rid, claim_sha256=b.claim_sha256(self.ev), capture=self.SOURCE)
                self.assert_held("no proof line", proof_bytes=(",".join(b.PROOF_COLS) + "\n").encode())
                code, out = self.run_gate()
                self.assertEqual(code, 0, out)
                self.assertIn("web_proof_replayed", out)
                for address, expected in (
                    ("100 Harp Lane, Dover, OH 44622", "web_proof_replayed"),
                    ("100 Harp Lane, Cleveland, OH 44114", "locality_differs"),
                    ("Acme Office 100 Harp Lane Dover, OH 44622", "locality_not_matched"),
                ):
                    with self.subTest(address=address):
                        self.ev.update(claim_type="address", claim_detail=f"campus address; quote: {address}")
                        self.capture = f"<main>{address}</main>".encode()
                        self.proof.update(claim_sha256=b.claim_sha256(self.ev), quote_offset=0,
                                          capture_sha256=hashlib.sha256(self.capture).hexdigest())
                        code, out = self.run_gate()
                        self.assertEqual(code, int(expected != "web_proof_replayed"), out)
                        self.assertIn(expected, out)
                self.ev.update(claim_type="scope", claim_detail=f"markets_served=automotive; quote: {self.QUOTE}")
                self.capture = self.CAPTURE
                self.proof.update(quote_offset=8, capture_sha256=hashlib.sha256(self.capture).hexdigest())
                if "website" not in values or values["record_grain"] == "office":
                    self.ev["source_ref"] = "https://acmepolymer.example/another-program"
                    self.proof.update(capture=self.ev["source_ref"], claim_sha256=b.claim_sha256(self.ev))
                    self.assert_held("not_own_site")
                    self.fetch.assert_not_called()

    def test_backdated_observation_cannot_admit_a_2014_archive(self):
        self.archive("20140531000000")
        self.ev["observed_date"] = "2014-06-01"
        self.proof["claim_sha256"] = b.claim_sha256(self.ev)
        self.assert_held("more than 30 days from merge commit committer date")
        self.fetch.assert_not_called()

    def test_observation_beyond_30_days_from_merge_is_held(self):
        for observed in ("2026-10-23", "2026-10-14", "2027-01-02"):
            with self.subTest(observed=observed):
                self.ev["observed_date"] = observed
                self.proof["claim_sha256"] = b.claim_sha256(self.ev)
                self.assert_held("more than 30 days from merge commit committer date")
                self.fetch.assert_not_called()

    def test_observation_within_30_days_of_merge_passes(self):
        for observed, stamp in (("2026-10-24", None), ("2026-11-13", "20241113000000")):
            with self.subTest(observed=observed):
                self.ev["observed_date"] = observed
                self.proof["claim_sha256"] = b.claim_sha256(self.ev)
                if stamp:
                    self.archive(stamp)  # Exactly two years from observed_date, older if measured from the merge.
                code, out = self.run_gate()
                self.assertEqual(code, 0, out)
                self.assertIn("1 PASS", out)
                self.git.assert_called_once_with("show", "--no-patch", "--format=%P%n%cs", "--end-of-options",
                                                 "HEAD^{commit}", "--", worktree=self.tree)
                self.fetch.assert_called_once()

    def test_forged_head_date_cannot_admit_a_proof(self):
        def git(*args, **kwargs):
            return subprocess.check_output(["git", "-C", str(self.tree), *args], text=True, **kwargs).strip()

        git("init", "-q")
        empty = git("mktree", input="")
        identity = dict(os.environ, GIT_AUTHOR_NAME="Synthetic", GIT_AUTHOR_EMAIL="synthetic@example.com",
                        GIT_COMMITTER_NAME="Synthetic", GIT_COMMITTER_EMAIL="synthetic@example.com")

        def commit(message, day, *parents):
            return git("commit-tree", empty, "-m", message, *parents,
                       env=dict(identity, GIT_AUTHOR_DATE=day, GIT_COMMITTER_DATE=day))

        forged_day = "2014-06-01T08:00:00+00:00"
        merge_day = "2026-11-23T08:00:00+00:00"
        base = commit("base", merge_day)
        forged = commit("PR head", forged_day, "-p", base)
        merge = commit("GitHub merge", merge_day, "-p", base, "-p", forged)
        git("update-ref", "HEAD", merge)
        self.archive("20140531000000")
        self.ev["observed_date"] = "2014-06-01"
        self.proof["claim_sha256"] = b.claim_sha256(self.ev)
        for mode, pr_head in (("--verify-proofs", forged), ("--new-since", None)):
            with self.subTest(mode=mode), patch.object(b, "ROOT", self.tree):
                self.assert_held("more than 30 days from merge commit committer date",
                                 git_read=b.git, pr_head=pr_head, mode=mode)
                self.fetch.assert_not_called()

    def test_unreadable_merge_fails_closed(self):
        error = subprocess.CalledProcessError(128, "git show", stderr="missing merge commit")
        code, out = self.run_gate(git_read=error)
        self.assertEqual(code, 2, out)
        self.assertIn("could not inspect proof inputs", out)
        self.fetch.assert_not_called()

    def test_nonmerge_checkout_fails_closed(self):
        code, out = self.run_gate(git_read=lambda *args, **kwargs: f"{self.BASE}\n2026-11-23\n")
        self.assertEqual(code, 2, out)
        self.assertIn("requires a two-parent merge commit", out)
        self.fetch.assert_not_called()

    def test_merge_with_wrong_second_parent_fails_closed(self):
        code, out = self.run_gate(pr_head="2" * 40)
        self.assertEqual(code, 2, out)
        self.assertIn("merge commit's second parent differs from the pinned PR head", out)
        self.fetch.assert_not_called()

    def test_repointed_row(self):
        self.ev["record_id"] = "ORG-T2"
        self.assert_held("proof record_id or claim_sha256 differs")
        self.fetch.assert_not_called()

    def test_edited_quote_or_claim(self):
        detail = self.ev["claim_detail"]
        for edited in (detail.replace("components", "parts"), detail.replace("automotive;", "medical;")):
            with self.subTest(edited=edited):
                self.ev["claim_detail"] = edited
                self.assert_held("proof record_id or claim_sha256 differs")
                self.fetch.assert_not_called()

    def test_edited_observation_date(self):
        self.ev["observed_date"] = "2026-11-22"
        self.assert_held("proof record_id or claim_sha256 differs")
        self.fetch.assert_not_called()

    def test_edited_tier_effect(self):
        self.ev["tier_effect"] = "supports_B"
        self.assert_held("proof record_id or claim_sha256 differs")
        self.fetch.assert_not_called()

    def website_fixture(self, quote="Acme Polymer operates at 12 Rubber Lane, Akron, OH 44301.",
                        *, website="https://acme.example/", source="https://locations.acme.example/akron", state="OH"):
        path = self.tree / "data/organizations_OH.csv"
        path.write_text(
            "org_id,legal_name,trade_names,website,hq_city,hq_state\n"
            f"ORG-T1,Acme Polymer,,{website},Akron,{state}\n"
            "ORG-T2,Acme Polymer II,,https://acmepolymer.example/,,\n")
        self.ev.update(source_ref=source, claim_detail=f"Akron location; quote: {quote}")
        self.capture = f"<main>{quote}</main>".encode()
        self.proof.update(capture=source, claim_sha256=b.claim_sha256(self.ev), quote_offset=0,
                          capture_sha256=hashlib.sha256(self.capture).hexdigest())

    def test_website_fill_without_evidence(self):
        self.website_fixture()
        self.ev["record_id"] = "ORG-T2"
        self.base_tables["evidence_*.csv"] = [self.ev.copy()]
        self.assert_held("no own-site evidence")
        self.fetch.assert_not_called()

    def test_website_fill_evidence_on_another_domain(self):
        self.website_fixture(source=self.SOURCE)
        self.assert_held("no same-domain own-site evidence")
        self.fetch.assert_not_called()

    def test_website_fill_quote_without_held_name(self):
        self.website_fixture("An unrelated company operates at 12 Rubber Lane, Akron, OH 44301.")
        self.assert_held("no same-domain quote contains a held name")
        self.fetch.assert_not_called()

    def test_website_fill_quote_without_ohio_locality(self):
        for quote in ("Acme Polymer makes plastic components.", "Acme Polymer operates in Akron, NY.",
                      "Acme Polymer operates in Akron, new york.", "Acme Polymer operates in Akron, ny.",
                      "Acme Polymer serves all of Ohio.", "Acme Polymer ships products to OH and PA."):
            with self.subTest(quote=quote):
                self.website_fixture(quote)
                self.assert_held("no held-name quote contains a held location")
                self.fetch.assert_not_called()

    def test_website_fill_held_proof(self):
        self.website_fixture()
        self.proof["verdict"] = "STILL_UNCERTAIN"
        self.assert_held("no own-site witness passed capture replay")
        self.fetch.assert_not_called()

    def test_website_fill_with_gate_held_observation(self):
        self.website_fixture()
        self.ev["observed_date"] = "2026-01-23"
        self.proof.update(claim_sha256=b.claim_sha256(self.ev), capture_date="2026-01-23", reader_date="2026-01-24")
        code, out = self.run_gate()
        self.assertEqual(code, 1, out)
        self.assertRegex(out, r"HELD +observed_date more than 30 days")
        self.assertIn("no own-site witness passed capture replay", out)
        self.fetch.assert_not_called()

    def test_website_fill_needs_a_held_place(self):
        for state in ("", "ON"):
            with self.subTest(state=state):
                self.website_fixture(state=state)
                self.assert_held("no held U.S. headquarters or site")
                self.fetch.assert_not_called()

    def test_website_fill_outside_ohio(self):
        # Owner ruling 2026-12-25, "Yes, every state": the record holds Akron, NY (and the plant named below).
        plant = ("site_id,org_id,site_name,city,county,state,street_address\n"
                 "SITE-T1,ORG-T1,Acme Polymer,Chester,Delaware,PA,400 Mill Road\n")
        plant += "SITE-T2,ORG-T1,Acme Polymer,Salem,,NC,\nSITE-T3,ORG-T1,Acme Polymer,Pines,,MN,\nSITE-T4,ORG-T1,Acme Polymer,Middletown,,DE,\nSITE-T5,ORG-T1,Acme Polymer,Portland,,IN,\nSITE-T6,ORG-T1,Acme Polymer,Aurora,,CO,\nSITE-T7,ORG-T1,Acme Polymer,Fairfield,,CT,\n"
        shown = ("in Akron, NY.", "in Akron, New York.", "at 12 Rubber Lane Akron, NY 14001.", "in Akron New York.", "in Chester, PA 19013.", "in Delaware County, Pennsylvania.", "IN CHESTER, PA.",
                 "at 400 Mill Road, Unit 5 Chester, PA.", "at our offices: Chester, PA.", "at 7 Elm Rd, STE 365 Chester, PA.", "for you. Acme Polymer, Chester, PA 19013",
                 "for you. Acme Polymer Inc. Chester, PA 19013", "at 9 Oak St. Suite 600. Chester, PA.", "at P.O. Box 742 Chester, PA.", "at 9 Oak St, Chester, PA.",
                 "at 400 Mill Rd. #5 Chester, PA 19013.", "| Chester, PA | 19013", "in Middletown, Delaware.", "in Portland, IN 47371.", "in Salem, NC.", "in Aurora, CO 80012.", "in Aurora, Colorado.",
                 "in Chester, PA, US.", "in Chester, PA, U.S.", "in Fairfield, CT.")
        not_shown = ("in Akron.", "in Akron, OH.", "at 12 Rubber Lane, Akron, OH 44301.", "in Akron, Ohio, not NY.", "all over NY.", "in Buffalo, NY.", "in Akron, ny or nearby.", "in Akron, West Virginia.",
                     # A town with no state never counts, not even after the held street.
                     "in Chester.", "at 400 Mill Rd., Chester.", "at 400 Mill Rd., Chester 19013.", "at 400 Mill Rd Suite 5 Chester.", "at 400 Mill Rd., Reading, PA. We ship to Chester.",
                     # Another state.
                     "in Chester, VA.", "at 400 Mill Rd., Chester, VA.", "at 400 Mill Rd., Chester / VA 23831.", "at 400 Mill Rd., Chester. Virginia 23831.", "at 400 Mill Rd., Chester, Chesterfield County, VA 23831.",
                     "in Chester, Pennsylvania County, Virginia.", "on Pennsylvania Avenue in Chester, Pennsylvania Avenue side.", "in Middletown, Delaware Co., NY.", "in Middletown, Delaware, NY.",
                     "IN PORTLAND IN THE STATE OF OREGON.", "in Chester, PA, VA and NJ.", "in Chester, PA (VA).", "in Chester, PA \u2022 VA.",
                     "ONLY IN PLANKINTON, AURORA CO. (SD) 57368.", "ONLY IN PLANKINTON, AURORA CO. 57368.", "ONLY IN PLANKINTON, AURORA CO 57368.", "ONLY IN PLANKINTON, AURORA CO57368.", "ONLY IN DENVER, COLORADO AT THE CORNER OF OAK ST AND FAIRFIELD CT.",
                     "at 12 Rubber Lane Akron NY 14001.", "in Middletown, Delaware, N.Y. 12455.", "ONLY IN PLANKINTON, AURORA CO. \u2022 SD.",
                     # A longer name that ends or starts with the held town.
                     "in West Chester, PA.", "in W. Chester, PA.", "in Ft. Chester, PA.", "at Lk. Chester, PA.", "in St. Chester, PA.", "in marcus chester, PA.", "in Marcus Chester, PA.", "in King of Chester, PA.",
                     "in Chester Springs, PA.", "in South Salem, NC.", "in Winston-Salem, NC.", "in Winston - Salem, NC 27101.", "in Winston \u2013 Salem, NC.", "in Winston\u2013Salem, NC.", "in Winston/Salem, NC.",
                     "in Circle Pines, MN 55014.", "at 400 Mill Rd., W. Chester, PA.", "at 400 Mill Rd W Chester, PA.", "at 9 Fifth Ave. W. Chester, PA.", "at 400 Mill Rd Suite W. Chester, PA.",
                     "at 400 Mill Rd Suite 5 W. Chester, PA.", "at 5 Canal Rd. | West Chester, PA.", "at 5 Canal Rd., (West Chester, PA 18042).", "at 9 Oak Rd. Center Chester, PA.", "at 9 Oak St. Chester, PA.",
                     "at 400 Mill Rd., Ste. Chester, PA.", "at 400 Mill Rd NW Chester, PA.", "for you. Acme Polymer Chester, PA", "for you. Acme Polymer West Chester, PA")
        for quote in shown + not_shown:
            with self.subTest(quote=quote):
                self.setUp()
                (self.tree / "data/sites_OH.csv").write_text(plant)
                self.website_fixture("Acme Polymer makes parts " + quote, state="NY")
                if quote in shown:
                    code, out = self.run_gate()
                    self.assertEqual(code, 0, out)
                    self.assertIn("1/1 website fills passed", out)
                else:
                    self.assert_held("no held-name quote contains a held location")

    def test_a_held_name_and_a_held_place_are_two_things(self):
        cases = (({"acme polymer", "west", "st"}, "Chester", "PA", "Acme Polymer operates in West Chester, PA 19380.", False),
                 ({"acme polymer", "west", "st"}, "Chester", "PA", "Acme Polymer operates in St. Chester, PA.", False),
                 ({"acme polymer", "west", "st"}, "Chester", "PA", "Acme Polymer operates in Chester, PA.", True),
                 ({"dallas texas plastics"}, "Dallas", "TX", "Dallas Texas Plastics operates exclusively in Austin, TX.", False),
                 ({"dallas, tx plastics", "dallas tx plastics"}, "Dallas", "TX", "Dallas, TX. Plastics operates exclusively in Austin, TX.", False),
                 ({"acme tool and die dallas tx"}, "Dallas", "TX", "Acme Tool & Die (Dallas, TX) operates exclusively in Austin.", False),
                 ({"acme tool and die dallas tx"}, "Dallas", "TX", "Acme Tool and Die (Dallas, TX) operates exclusively in Austin.", False),
                 ({"parkway and york"}, "York", "PA", "Parkway & York operates at 20 Industrial Parkway, York, PA 17401.", True),
                 ({"dallas texas plastics"}, "Dallas", "TX", "Dallas Texas Plastics operates in Dallas, Texas.", True))
        for names, city, state, quote, eligible in cases:
            idx = types.SimpleNamespace(tables={}, sites={}, held_keys=lambda *a: names, own_texts=lambda oid: set())
            org = {"org_id": "ORG-T1", "website": "https://acme.example/", "hq_city": city, "hq_state": state}
            row = {"evidence_id": "EVD-1", "record_table": "organizations", "record_id": "ORG-T1", "source_class": "own_site",
                   "source_ref": "https://acme.example/about", "claim_detail": f"legal name; quote: {quote}"}
            self.assertEqual(bool(b.website_witnesses({"ORG-T1": org}, idx, [row])[0]), eligible, quote)

    def test_ohio_town_does_not_lend_its_name_to_another_state(self):
        # Ohio stays as it was: a bare town is enough there, and only there.
        self.website_fixture("Acme Polymer operates in Akron.", state="NY")
        self.assert_held("no held-name quote contains a held location")
        self.website_fixture("Acme Polymer operates in Akron.")
        code, out = self.run_gate()
        self.assertEqual(code, 0, out)

    def test_website_fill_with_replayed_live_proof(self):
        self.website_fixture()
        code, out = self.run_gate()
        self.assertEqual(code, 0, out)
        self.assertIn("1/1 website fills passed", out)
        self.fetch.assert_called_once_with(self.proof["capture"])

    def test_website_fill_rejects_other_tenant_of_public_namespace(self):
        for suffix in ("k12.oh.us", "blogspot.com", "org.ck"):
            with self.subTest(suffix=suffix):
                self.website_fixture(website=f"https://acme.{suffix}/", source=f"https://other.{suffix}/about")
                self.assert_held("no same-domain own-site evidence")
                self.fetch.assert_not_called()

    def test_website_fill_requires_the_cited_page(self):
        self.website_fixture()
        self.proof["capture"] = "https://locations.acme.example/about"
        self.assert_held("capture differs from the row's cited page")
        self.fetch.assert_not_called()

    def test_new_organization_website_with_replayed_proof(self):
        self.base_orgs = self.base_orgs[1:]
        self.website_fixture("Acme Polymer operates at 12 Rubber Lane, Hudson, Ohio.")
        code, out = self.run_gate()
        self.assertEqual(code, 0, out)
        self.assertIn("1/1 website fills passed", out)

    def test_website_fill_with_unchanged_evidence_in_base(self):
        self.website_fixture("Acme Polymer operates in Akron.")
        self.ev["observed_date"] = "2026-01-23"
        self.proof.update(claim_sha256=b.claim_sha256(self.ev), capture_date="2026-01-23", reader_date="2026-01-24")
        self.base_tables["evidence_*.csv"] = [self.ev.copy()]
        self.assert_held("no own-site witness passed capture replay")
        self.fetch.assert_not_called()
        code, out = self.run_gate(held_proof=True)
        self.assertEqual(code, 0, out)
        self.assertIn("1/1 website fills passed", out)
        self.fetch.assert_called_once_with(self.proof["capture"])

    def test_unchanged_blanked_or_none_found_website_needs_no_evidence(self):
        for website in ("https://acmepolymer.example/", "", "none_found"):
            with self.subTest(website=website):
                self.website_fixture(website=website)
                self.base_tables["evidence_*.csv"] = [self.ev.copy()]
                code, out = self.run_gate()
                self.assertEqual(code, 0, out)
                self.fetch.assert_not_called()

    def test_edited_website_cannot_be_used_for_proof(self):
        path = self.tree / "data/organizations_OH.csv"
        path.write_text(path.read_text().replace("acmepolymer.example", "other.example"))
        self.ev["source_ref"] = "https://other.example/about"
        self.proof.update(capture=self.ev["source_ref"], claim_sha256=b.claim_sha256(self.ev))
        self.assert_held("record website differs from base")
        self.fetch.assert_not_called()

    def moved_plant(self, claim="parent", *, text=None, quote="Our plants: 88 Quillfeather Avenue, Akron, OH 44305 and Erie, PA", old=None, now=None):
        """A held plant goes from ORG-T9 to ORG-T1, on a page of ORG-T1 that prints its address."""
        plant = dict(site_id="S-T1", org_id="ORG-T9", site_name="Akron plant", street_address="88 Quillfeather Ave", city="Akron", state="OH", zip="44305")
        self.base_tables["sites_*.csv"] = [dict(plant, **(old or {}))]
        head = dict(plant, org_id="ORG-T1", **(now or {}))
        with (self.tree / "data/sites_OH.csv").open("w", newline="") as f:
            writer = csv.DictWriter(f, head)
            writer.writeheader()
            writer.writerow(head)
        self.base_orgs = [r for r in self.base_orgs if r["org_id"] != "ORG-T9"] + [dict(org_id="ORG-T9", legal_name="Sundry Rubber", trade_names="", website="https://sundry.example/")]
        self.capture = f"<main><p>Markets</p><p>{quote}</p></main>".encode()
        self.ev.update(record_table="sites", record_id="S-T1", claim_type=claim, claim_detail=f"{text or 'org_id ORG-T1'}; quote: {quote}")
        self.proof.update(record_id="S-T1", claim_sha256=b.claim_sha256(self.ev), capture_sha256=hashlib.sha256(self.capture).hexdigest())

    def test_the_right_companys_own_page_moves_a_held_plant(self):
        for claim, text in (("parent", None), ("address", "physical site street, Summit County")):
            self.moved_plant(claim, text=text)
            code, out = self.run_gate()
            self.assertEqual((code, "web_proof_replayed" in out), (0, True), out)
        self.moved_plant(old=dict(street_address="88 Quillfeather Avep.o. Box 3", zip="44309"))  # the change may tidy the street line and the ZIP
        self.assertEqual(self.run_gate()[0], 0)

    def test_a_page_that_does_not_show_the_plant_moves_nothing(self):
        kept, printed = "the plant's street, city and state must stay as they were", "the quote must print the plant's address"
        both = "Our plants: 88 Quillfeather Ave, Akron, OH 44305 and 90 Elm Street, Akron, OH 44305"
        at = lambda address: dict(quote=f"Our plants: {address}")
        for kw, why in (
            (dict(text="org_id ORG-T2"), "must open with the org_id"), (dict(text="operator"), "must open with the org_id"), (dict(text="org_id ORG-T1 and ORG-T2"), "must open with the org_id"),
            (dict(quote="Our plants are in Akron, OH and in Erie, PA."), printed), (at("90 Quillfeather Avenue, Akron, OH 44305 and Erie, PA"), printed),
            (at("88 Quillfeather Road, Akron, OH 44305"), printed), (at("88 Quillfeather Avenue NW, Akron, OH 44305"), printed), (at("88 East Quillfeather Avenue, Akron, OH 44305"), printed),
            (at("88 Quillfeather Avenue, Suite 2, Akron, OH 44305"), printed), (at("12-88 Quillfeather Avenue, Akron, OH 44305"), printed), (at("88 Quillfeather Avenue Extension, Akron, OH"), printed),
            (at("88 Quillfeather Avenue, Erie, PA 16501 and Akron, OH 44305"), printed),  # the street of one plant, the city of another
            (at("88 Quillfeather Avenue, Dayton, OH; 2 Elm St, Akron, OH"), printed), (at("88 Quillfeather Avenue, Akron, PA"), printed),
            (at("88 Quillfeather Avenue, Akron, OH 44310"), printed), (dict(quote="Our plant at 88 Quillfeather Avenue makes seals."), printed),
            (dict(quote=both, now=dict(street_address="90 Elm Street")), kept),  # both plants on one page: the move still swaps one for the other
            (dict(now=dict(street_address="88 Quillfeather Road")), kept), (dict(old=dict(street_address="88 Quillfeather Ave NW")), kept),
            (dict(now=dict(city="Erie", state="PA", zip="")), kept), (dict(old=dict(street_address="")), kept), (dict(old=dict(street_address="PO Box 3")), kept), (dict(now=dict(street_address="")), kept),
            (dict(old=dict(street_address=""), now=dict(street_address="")), printed)):
            with self.subTest(**kw):
                self.moved_plant(**kw)
                self.assert_held(why)
                self.fetch.assert_not_called()

    def test_a_page_may_print_the_address_in_other_forms(self):
        for address in ("88 Quillfeather Ave Akron Ohio", "88 QUILLFEATHER AVE. P.O. Box 160 Akron, OH 44305-1234", "2 Elm St, Erie, PA 16501 88 Quillfeather Avenue, Akron, OH"):
            self.moved_plant(quote=f"Our plants: {address}")
            code, out = self.run_gate()
            self.assertEqual((code, "web_proof_replayed" in out), (0, True), out)

    def test_two_companies_under_one_public_suffix_are_not_one_website(self):
        self.moved_plant()
        path = self.tree / "data/organizations_OH.csv"
        path.write_text(path.read_text().replace("acmepolymer.example", "acme.us.com"))
        self.base_orgs = [dict(r, website=r["website"].replace("acmepolymer.example", "acme.us.com")) for r in self.base_orgs]
        for url, want in (("https://acme.us.com/about", 0), ("https://sundry.us.com/about", 1)):
            self.ev["source_ref"] = url
            self.proof.update(capture=url, claim_sha256=b.claim_sha256(self.ev))
            code, out = self.run_gate()
            self.assertEqual((code, "not_own_site" in out), (want, bool(want)), out)

    def test_a_shared_website_lets_no_other_claim_through(self):
        self.moved_plant("scope")
        self.base_orgs = [dict(r, website="https://acmepolymer.example/") for r in self.base_orgs]
        self.assert_held("carries only parent and address rows")

    def test_a_moved_plants_page_must_be_the_new_companys_as_held_before(self):
        for url in ("https://sundry.example/about", "https://other.example/about"):  # the company it leaves, or a stranger
            self.moved_plant()
            self.ev["source_ref"] = url
            self.proof.update(capture=url, claim_sha256=b.claim_sha256(self.ev))
            code, out = self.run_gate()
            self.assertEqual((code, "not_own_site" in out), (1, True), out)
            self.fetch.assert_not_called()
        self.ev["source_ref"] = self.proof["capture"] = self.SOURCE
        self.moved_plant()
        keep = self.base_orgs
        self.base_orgs = [r for r in keep if r["org_id"] != "ORG-T1"]
        self.assert_held("the plant's new company is not on the base")
        self.base_orgs = [dict(r, website="https://older.example/") if r["org_id"] == "ORG-T1" else r for r in keep]
        self.assert_held("record website differs from base")
        self.base_orgs = keep
        for claim in ("scope", "activity"):  # the ruling covers the company and the address
            self.moved_plant(claim)
            self.assert_held("carries only parent and address rows")

    def owners_page(self, *, quote="Our brands include Acme Polymer and Harp Rubber.", claim="parent_org_id ORG-T8", child=None, owner=None, was=None, url="https://owner.example/brands", stamp="20261101000000"):
        """ORG-T1 gets the owner ORG-T8, on an archived page of ORG-T8's website. `child` and `owner` change both revisions, `was` only the base."""
        org = dict(org_id="ORG-T1", legal_name="Acme Polymer", trade_names="", website="https://acmepolymer.example/", parent_org_id="", ultimate_parent_name="")
        top = dict(org, org_id="ORG-T8", legal_name="Owner Corp", website="https://owner.example/") | (owner or {})
        org |= child or {}
        with (self.tree / "data/organizations_OH.csv").open("w", newline="") as f:
            writer = csv.DictWriter(f, org)
            writer.writeheader()
            writer.writerows([org | dict(parent_org_id="ORG-T8"), top])
        self.base_orgs = [org | (was or {}), top]
        self.capture = f"<main><p>Markets</p><p>{quote}</p></main>".encode()
        self.ev.update(claim_type="parent", claim_detail=f"{claim}; quote: {quote}", source_ref=url, tier_effect="supports_C")
        self.SOURCE = url
        if stamp:
            self.archive(stamp)
        else:
            self.proof["capture"] = url
        self.proof.update(claim_sha256=b.claim_sha256(self.ev), capture_sha256=hashlib.sha256(self.capture).hexdigest())

    def test_an_owners_page_that_names_the_company_links_it(self):
        for kw in ({}, dict(child=dict(website="")), dict(child=dict(ultimate_parent_name="Owner Corp.")), dict(owner=dict(ultimate_parent_name="Top Fund"), child=dict(ultimate_parent_name="Top Fund")),
                   dict(child=dict(trade_names="Harp Seals"), quote="In 2021 we bought Harp Seals, Inc. of Dayton.")):
            with self.subTest(**kw):
                self.owners_page(**kw)
                code, out = self.run_gate()
                self.assertEqual((code, "owner_page_proof_replayed" in out), (0, True), out)

    def test_an_owners_page_that_does_not_show_it_links_nothing(self):
        named, claim = "the quote must name the company", "the claim must name the record's parent_org_id"
        for kw, why in ((dict(quote="Our brands include Harp Rubber and Bolt Seals."), named), (dict(quote="Our brands include Acme Polymers of Ohio."), named), (dict(quote="Owner Corp makes parts for the automotive industry."), named),
                        (dict(child=dict(trade_names="Owner Corp"), quote="Owner Corp makes parts for the automotive industry."), named),  # a name that the owner holds too
                        (dict(quote="Acme Polymer is our joint venture with Bolt Rubber."), "shared ownership"), (dict(quote="We hold a 51% share of Acme Polymer in Ohio."), "shared ownership"),
                        (dict(claim="parent_org_id ORG-T9"), claim), (dict(claim="owner"), claim), (dict(claim="parent_org_id ORG-T8 since 2019"), claim),
                        (dict(was=dict(parent_org_id="ORG-T9")), "names an owner already"), (dict(was=dict(parent_org_id="ORG-T8")), "names an owner already"), (dict(was=dict(ultimate_parent_name="Bolt Holdings")), "names another company as its owner"),
                        (dict(stamp=None), "needs an archived id_ capture"), (dict(stamp="20241101000000"), "outside the two years"),
                        (dict(url="https://other.example/brands"), "not_own_site"), (dict(owner=dict(website="")), "not_own_site")):
            with self.subTest(**kw):
                self.owners_page(**kw)
                self.assert_held(why)
                self.fetch.assert_not_called()
        self.owners_page()
        self.capture = b"<main><p>Markets</p><p>Our brands include Harp Rubber.</p></main>"
        self.proof["capture_sha256"] = hashlib.sha256(self.capture).hexdigest()
        self.assert_held("the quote is not at that offset")

    def test_an_owners_website_must_be_the_one_held_before(self):
        self.owners_page()
        keep = self.base_orgs
        self.base_orgs = [r | dict(website="https://older.example/") if r["org_id"] == "ORG-T8" else r for r in keep]
        self.assert_held("record website differs from base")
        self.base_orgs = keep[:1]
        self.assert_held("must be on the base")
        self.owners_page(owner=dict(website="https://owner.us.com/"), url="https://other.us.com/brands")  # two companies under one public suffix
        self.assert_held("capture not_own_site")

    def test_an_owners_page_that_shares_the_company_links_nothing(self):
        for quote in ("Acme Polymer is co-owned by us and Bolt Rubber.", "We hold a 50/50 stake in Acme Polymer with Bolt Rubber.", "We own a 49-percent stake in Acme Polymer.",
                      "We own 49-percent of Acme Polymer in Ohio.", "Bolt Rubber and we own Acme Polymer 50/50 today.", "We own forty-nine percent of Acme Polymer.", "Acme Polymer is equally owned by both families.",
                      "We are a shareholder of Acme Polymer in Ohio.", "We bought an interest in Acme Polymer in 2021."):
            with self.subTest(quote):
                self.owners_page(quote=quote)
                self.assert_held("shared ownership")
        for quote in ("We own 100 percent of Acme Polymer today.", "Acme Polymer is a 100%-owned subsidiary.", "We own one hundred percent of Acme Polymer.", "On 5/12/2021 we bought Acme Polymer of Ohio."):
            with self.subTest(quote):
                self.owners_page(quote=quote)
                code, out = self.run_gate()
                self.assertEqual((code, "owner_page_proof_replayed" in out), (0, True), out)

    def test_an_owners_page_must_print_the_name_itself(self):
        for quote in ("Acme Corp. The polymer industry is growing.", "We bought Acme. Polymer makers like it.", "Our brands are Acme, Polymer One and Harp.", "We make Acme / Polymer goods in Ohio."):
            with self.subTest(quote):
                self.owners_page(quote=quote)
                self.assert_held("the quote must name the company")
        for name, text, held in (("The Acme Polymer Company, Inc.", "We own Acme Polymer today", True), ("Acme & Sons", "We own Acme and Sons.", True), ("St. Clair Plastics", "our St Clair Plastics plant", True),
                                 ("Akro-Mils", "AKRO MILS® bins", True), ("The Company", "Join the company.", True), ("The Company", "Join a company.", False), ("Acme Polymer", "Acme Polymerization", False), ("...", "We own it.", False)):
            with self.subTest(name=name, text=text):
                self.assertEqual(b.prints_name(text, name), held)

    def test_an_owners_page_is_not_cut_through_a_word(self):
        for page, cut in (("We wholly own Acme Polymerization LLC.", "We wholly own Acme Polymer"), ("Neoacme Polymer is a company we own.", "acme Polymer is a company we own.")):
            with self.subTest(page):
                self.owners_page(quote=cut)
                self.capture = f"<main><p>Markets</p><p>{page}</p></main>".encode()
                self.proof.update(capture_sha256=hashlib.sha256(self.capture).hexdigest(), quote_offset=b.capture_text(self.capture).index(cut))
                self.assert_held("the quote cuts through a word of the page")

    def test_a_host_inside_a_website_address_is_not_trusted(self):
        for website in ("https://owner.example/?sites=a.example,other.example", "https://owner.example/?sites=a.example;other.example", "https://owner.example/#x,https://other.example/", "https://owner.example/a,other.example"):
            with self.subTest(website):
                self.owners_page(owner=dict(website=website), url="https://other.example/brands")
                self.assert_held("not_own_site")
        self.owners_page(owner=dict(website="https://older.example/ ; https://owner.example/"))
        self.assertIn("owner_page_proof_replayed", self.run_gate()[1])

    def test_an_owners_page_replaces_no_owner_and_no_website(self):
        self.owners_page(owner=dict(ultimate_parent_name="Top Fund"), child=dict(ultimate_parent_name="Other Holdings"), was=dict(ultimate_parent_name="Top Fund"))
        self.assert_held("the change names an ultimate owner")
        self.owners_page(child=dict(website="none_found"), was=dict(website="https://owner.example/acme"))
        self.assert_held("the company's website differs from base")

    def test_an_owners_page_carries_no_other_claim(self):
        for claim in ("activity", "scope", "existence", "address"):
            self.owners_page()
            self.ev["claim_type"] = claim
            self.proof["claim_sha256"] = b.claim_sha256(self.ev)
            self.assert_held("not_own_site")
        for cls in ("press", "directory", "registry"):
            self.owners_page()
            self.ev["source_class"] = cls
            self.proof["claim_sha256"] = b.claim_sha256(self.ev)
            out = self.run_gate()[1]
            self.assertNotIn("1 PASS", out, cls)
            self.assertNotIn("owner_page", out, cls)

    def test_record_absent_from_base_is_held(self):
        self.base_orgs = []
        code, out = self.run_gate()
        self.assertEqual(code, 1, out)
        self.assertRegex(out, r"HELD +record absent from base")
        self.fetch.assert_not_called()

    def test_short_quote_is_held(self):
        self.ev["claim_detail"] = "synthetic market claim; quote: Markets"
        self.proof.update(claim_sha256=b.claim_sha256(self.ev), quote_offset=0)
        self.assert_held("quote must contain at least 20 characters")
        self.fetch.assert_not_called()

    def test_live_capture_requires_https(self):
        self.ev["source_ref"] = self.SOURCE.replace("https://", "http://")
        self.proof.update(capture=self.ev["source_ref"], claim_sha256=b.claim_sha256(self.ev))
        self.assert_held("live capture must use HTTPS")
        self.fetch.assert_not_called()

    def test_gzip_capture_by_header_and_magic(self):
        raw = gzip.compress(self.CAPTURE)
        for encoding in ("gzip", "", "identity"):
            with self.subTest(encoding=encoding):
                self.assertEqual(b.decode_capture(raw, encoding), self.CAPTURE)
        with self.assertRaises(gzip.BadGzipFile):
            b.decode_capture(self.CAPTURE, "gzip")

    def test_gzip_capture_cannot_expand_past_byte_limit(self):
        with patch.object(b, "MAX_CAPTURE_BYTES", 64):
            raw = gzip.compress(b"x" * (b.MAX_CAPTURE_BYTES + 1))
            self.assertLess(len(raw), b.MAX_CAPTURE_BYTES)
            with self.assertRaisesRegex(ValueError, "decoded capture exceeds byte limit"):
                b.decode_capture(raw, "gzip")

    def test_a_page_cut_short_is_refused(self):
        def fetch(sent, size=b"Content-Length: 20\r\n", url=self.SOURCE):
            sock = type("Sock", (), {"makefile": lambda self, *a, **k: io.BytesIO(b"HTTP/1.1 200 OK\r\n" + size + b"\r\n" + sent)})()
            response = b.http.client.HTTPResponse(sock)
            response.begin()
            with (patch.object(b.socket, "getaddrinfo", return_value=[(None, None, None, None, ("93.184.216.34", 443))]),
                  patch.object(b.http.client, "HTTPSConnection") as connect):
                connect.return_value.getresponse.return_value = response
                return b.fetch_url(url)
        self.assertEqual(fetch(b"x" * 20), b"x" * 20)
        self.assertEqual(fetch(b"x" * 20, b""), b"x" * 20)
        chunked, sec = b"Transfer-Encoding: chunked\r\n", "https://www.sec.gov/Archives/edgar/data/1/a.htm"
        self.assertEqual(fetch(b"3\r\nabc\r\n0\r\n\r\n", chunked, sec), b"abc")
        with self.assertRaises(b.http.client.IncompleteRead):
            fetch(b"3\r\nab", chunked, sec)
        with self.assertRaisesRegex(ValueError, "incomplete"):
            fetch(b"x" * 20, b"", sec)  # the SEC's page with no length at all
        with self.assertRaisesRegex(ValueError, "incomplete"):
            fetch(b"x" * 13)

    def test_a_long_replay_waits_for_archive_org(self):
        """archive.org refuses a burst (a stand-in for it here): the paced run gets through, and a page that is not there is asked for once."""
        page = "https://web.archive.org/web/20260101000000id_/https://acme.example/{}".format
        clock, reads, waits = [0], [], []

        def wait(seconds):
            clock[0] += seconds
            waits.append(seconds)

        def archive(url):
            reads.append((clock[0], url))
            if sum(clock[0] - t < 60 for t, _ in reads) > 20:
                raise ConnectionRefusedError(61, "Connection refused")
            return url.encode()
        with self.assertRaises(ConnectionRefusedError):
            for n in range(40):
                archive(page(n))
        clock[0], reads[:] = 1000, []
        get = b.paced(archive, wait)
        self.assertEqual([get(page(n)) for n in range(60)], [page(n).encode() for n in range(60)])
        self.assertEqual(waits, [4] * 59)

        cut = [0]  # as measured: 15 reads at any pace, then nothing for five minutes

        def cutting(url):
            if clock[0] < cut[0]:
                raise TimeoutError("timed out")
            reads.append(url)
            if len(reads) % 15 == 0:
                cut[0] = clock[0] + 300
            return url.encode()
        reads[:] = []
        get = b.paced(cutting, wait)
        self.assertEqual([get(page(n)) for n in range(60)], [page(n).encode() for n in range(60)])

        def run(*outcomes, url=page(1)):
            """One read for each outcome that is wanted: (what the caller got, the reads made, the waits)."""
            answers, waits, made = iter(outcomes), [], []

            def fetch(u):
                made.append(u)
                got = next(answers)
                if isinstance(got, Exception):
                    raise got
                return got
            get, out = b.paced(fetch, waits.append), []
            while len(made) < len(outcomes):
                try:
                    out.append(get(url))
                except Exception as e:
                    out.append(type(e).__name__)
            return out, waits
        busy, gone, down = ValueError("capture returned HTTP 429"), ValueError("capture returned HTTP 404"), ConnectionRefusedError()
        for refusal in (busy, down, ValueError("capture returned HTTP 503"), ValueError("capture returned HTTP 302"), b.http.client.IncompleteRead(b""), TimeoutError()):
            self.assertEqual(run(refusal, b"x"), ([b"x"], [60]), refusal)
        self.assertEqual(run(gone, b"x"), (["ValueError", b"x"], [4]))  # not a refusal: no second try
        self.assertEqual(run(*[ValueError("capture returned HTTP 302")] * 5), (["ValueError"], [60, 60, 120, 240]))  # a redirect that stays is refused
        self.assertEqual(run(down, gone, b"x"), (["ValueError", b"x"], [60, 4]))
        self.assertEqual(run(*[down] * 4, b"x", *[down] * 4, b"y"), ([b"x", b"y"], [60, 60, 120, 240, 4, 60, 60, 120, 240]))  # each page has the full patience
        self.assertEqual(run(*[down] * 7), (["ConnectionRefusedError"] * 3, [60, 60, 120, 240, 4, 4]))  # until one never comes
        self.assertEqual(run(b"x", b"y", down, url="https://acme.example/"), ([b"x", b"y", "ConnectionRefusedError"], []))  # other websites as before

    def test_a_kept_page_is_read_once_and_never_trusted_for_another(self):
        page, body = "https://web.archive.org/web/20260101000000id_/https://acme.example/", b"Acme"
        right, reads = hashlib.sha256(body).hexdigest(), []

        def read(url=page, digest=right, answer=body):
            """The page, and whether it was fetched."""
            before = len(reads)
            return b.read_page(url, digest, lambda u: reads.append(u) or answer), len(reads) > before
        with tempfile.TemporaryDirectory() as d, mock.patch.object(b, "KEPT", Path(d)):
            self.assertEqual(read(answer=b"an error page"), (b"an error page", True))  # does not match: not kept
            self.assertEqual([read(), read()], [(body, True), (body, False)])
            self.assertTrue(read(url=page + "other")[1])  # the same bytes at another address
            self.assertTrue(read(digest="0" * 64)[1])
            for kept in Path(d).iterdir():
                kept.write_bytes(b"Acne")
            self.assertEqual(read(), (body, True))  # changed on disk
            self.assertTrue(all(read(url="https://acme.example/")[1] for _ in "12"))  # a live page can change
        self.assertTrue(all(read()[1] for _ in "12"))  # without --pages

    def test_fetch_rejects_redirects_before_reading_body(self):
        for status in (301, 302):
            with (
                self.subTest(status=status),
                patch.object(b.socket, "getaddrinfo", return_value=[(None, None, None, None, ("93.184.216.34", 443))]),
                patch.object(b.http.client, "HTTPSConnection") as connect,
            ):
                response = connect.return_value.getresponse.return_value.__enter__.return_value
                response.status = status
                with self.assertRaisesRegex(ValueError, f"capture returned HTTP {status}"):
                    b.fetch_url(self.SOURCE)
                connect.assert_called_once()
                response.read.assert_not_called()

    def test_quote_only_in_page_chrome(self):
        for tag in ("header", "nav", "footer"):
            with self.subTest(tag=tag):
                self.capture = f"<main><p>Markets</p><{tag}>{self.QUOTE}</{tag}></main>".encode()
                self.proof["capture_sha256"] = hashlib.sha256(self.capture).hexdigest()
                self.assert_held("not at that offset in the capture's main text")
        self.assertEqual(b.capture_text(b'<div role="main"><div>Markets</div> Industry</div>Outside'),
                         "Markets Industry")
        self.assertEqual(b.capture_text(b'<div role="contentinfo"><div>Nested</div>Footer</div>Body'), "Body")
        self.assertEqual(b.capture_text(b'<div id="site-footer">Footer</div><p>Body</p>'), "Body")

    def test_divi_body_and_empty_main_replay(self):
        for shell in (
            '<html class="site-header-shell"><body class="et_fixed_nav et_show_nav et_header_style_left">{}</body></html>',
            '<body><main> </main>{}</body>',
        ):
            with self.subTest(shell=shell):
                self.capture = shell.format(
                    f"<header>Site Header</header><p>{self.QUOTE}</p><footer>Site Footer</footer>"
                ).encode()
                self.proof.update(capture_sha256=hashlib.sha256(self.capture).hexdigest(), quote_offset=0)
                code, out = self.run_gate()
                self.assertEqual(code, 0, out)
                self.assertIn("1 PASS", out)

    def test_empty_capture_cannot_replay(self):
        self.capture = f'<body><main> </main><footer>{self.QUOTE}</footer></body>'.encode()
        self.proof.update(capture_sha256=hashlib.sha256(self.capture).hexdigest(), quote_offset=0)
        self.assert_held("not at that offset in the capture's main text")

    def test_capture_digest_mismatch(self):
        self.capture += b"\n"
        self.assert_held("capture_sha256 does not match")

    def test_fetch_failure(self):
        self.fetch_error = TimeoutError("planted timeout")
        for mode in ("--new-since", "--verify-proofs"):
            with self.subTest(mode=mode):
                self.assert_held("could not inspect capture: planted timeout", mode=mode)
                self.fetch.assert_called_once()

    def test_archived_market_capture_older_than_two_years(self):
        self.archive("20241122000000")
        self.assert_held("outside the two years ending on observed_date")
        self.fetch.assert_not_called()

    def test_archived_existence_capture_older_than_two_years(self):
        self.ev.update(claim_type="existence", claim_detail=f"company existence; quote: {self.QUOTE}")
        self.proof["claim_sha256"] = b.claim_sha256(self.ev)
        self.archive("20130601000000")
        self.assert_held("outside the two years ending on observed_date")
        self.fetch.assert_not_called()

    def test_capture_off_record_website(self):
        self.proof["capture"] = "https://other.example/about"
        self.assert_held("capture not_own_site")
        self.fetch.assert_not_called()

    def test_duplicate_archive_evidence_id(self):
        self.archive("20261122000000", duplicate=True)
        self.assert_held("duplicate archive evidence_id EVD-T1")
        self.fetch.assert_not_called()

    def test_invalid_utf8_in_the_proof_file(self):
        self.assert_held("invalid UTF-8", proof_bytes=(",".join(b.PROOF_COLS) + "\n").encode() + b"\xff")
        self.fetch.assert_not_called()

    def test_same_family_reading_is_held(self):
        self.proof["reader_family"] = "OpenAI"
        self.assert_held("different known model families")
        self.fetch.assert_not_called()

    def test_web_street_unit_conflict_outranks_proof(self):
        (self.tree / "data/sites_OH.csv").write_text(
            "site_id,org_id,site_name,street_address\nSITE-T1,ORG-T1,Acme Polymer,52 Basin Rd Suite 22\n")
        self.ev.update(record_table="sites", record_id="SITE-T1", claim_type="address",
                       claim_detail="street; quote: Acme Polymer operates at 52 Basin Rd Suite 31.")
        self.proof.update(record_id="SITE-T1", claim_sha256=b.claim_sha256(self.ev))
        self.assert_held("unit_differs")
        self.fetch.assert_not_called()

    def test_private_capture_address_is_refused_before_connecting(self):
        with patch.object(b.socket, "getaddrinfo", return_value=[(None, None, None, None, ("127.0.0.1", 443))]), \
                patch.object(b.http.client, "HTTPSConnection") as connect:
            with self.assertRaisesRegex(ValueError, "public unicast"):
                b.fetch_url(self.SOURCE)
            connect.assert_not_called()


@unittest.skipUnless(has_commits("6a76e923", "17834918"), "known-answer commits not in this clone (CI fetches all)")
class KnownAnswer(unittest.TestCase):
    """Batch 6 (PR #458, 6a76e923..17834918) added 23,564 rows with every check green; this gate must block it."""

    def run_main(self, *args):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = b.main(list(args))
        return code, out.getvalue()

    def test_batch6_is_blocked(self):
        code, out = self.run_main("--new-since", "6a76e923", "--head", "17834918")
        self.assertEqual(code, 1)
        self.assertIn("23564 rows added or changed", out)
        self.assertIn("HELD, READ_REQUIRED or UNINSPECTABLE", out)

    def test_batch6_has_no_provenance_folder(self):
        code, out = self.run_main("--provenance-since", "6a76e923", "--head", "17834918")
        self.assertEqual(code, 1)
        self.assertIn("MISSING tasks/spaghetti-batch6-2026-11-22/check.py for created_by 'spaghetti-batch6-2026-11-22' "
                      "(23564 rows)", out)

    def test_fleet_services_row_still_fails(self):  # owner ruling 2026-11-22: the real EVD-455899 stays FAIL
        evs = {e["evidence_id"]: e for e in b.rows("17834918", "evidence_*.csv")}
        self.assertEqual(b.judge(evs["EVD-455899"], b.Index.load("17834918"))[:2], ("FAIL", "name_not_held"))

    def test_building_number_row_does_not_pass(self):  # Codex 3: the real row the #463 guard holds
        evs = {e["evidence_id"]: e for e in b.rows("17834918", "evidence_*.csv")}
        v, why, _ = b.judge(evs["EVD-431716"], b.Index.load("17834918"))
        self.assertEqual((evs["EVD-431716"]["record_id"], v, why), ("SITE-002988", "UNINSPECTABLE", "no_civic_number"))


class G8Routes(unittest.TestCase):
    def setUp(self):
        self.org = dict(org_id="O", legal_name="Harbor + Reed Materials LLC", hq_city="Cleveland", hq_state="OH")
        self.site = dict(site_id="S", org_id="O", city="Valley View", state="OH", zip="44125", county="Cuyahoga",
                         street_address="")

    def verdict(self, quote, *, ref="EPA ECHO RCRAInfo", cls="registry", claim="existence",
                table="sites", other=()):
        idx = b.Index([self.site], [self.org, *other])
        return b.judge(ev("S" if table == "sites" else "O", ref, quote, claim, table, cls=cls), idx)[:2]

    def test_registry_variant_and_blank_street(self):
        q = "facility_name: Harbor & Reed Materials, Inc.; address: 16 Canal Rd, Valley View, OH 44125; county: Cuyahoga"
        self.assertEqual(self.verdict(q), ("PASS", "registry_variant+blank_street_registry"))
        for old, new in (("Materials", "Material"), ("Valley View", "Cleveland"), ("44125", "44126"),
                         ("Cuyahoga", "Summit")):
            with self.subTest(old=old):
                self.assertNotEqual(self.verdict(q.replace(old, new))[0], "PASS")
        self.assertNotEqual(self.verdict(q, claim="scope")[0], "PASS")

    def test_postal_city_requires_exact_street_zip_and_county(self):
        self.site["street_address"] = "16 Canal Road"
        q = "facility_name: Harbor and Reed Materials LLC; address: 16 Canal Rd, Cleveland, OH 44125; county: Cuyahoga"
        self.assertEqual(self.verdict(q), ("PASS", "registry_variant+mailing_city"))
        for old, new in (("16 ", "18 "), ("44125", "44126"), ("Cuyahoga", "Summit"), ("Cleveland", "Akron")):
            with self.subTest(old=old):
                self.assertNotEqual(self.verdict(q.replace(old, new))[0], "PASS")

    def test_press_dateline_only_admits_existence_after_replay(self):
        q = "Cleveland, OH – Harbor and Reed Materials LLC announced a new facility on Friday."
        kwargs = dict(ref="https://rubberworld.com/example/", cls="press", table="organizations")
        self.assertEqual(self.verdict(q, **kwargs), ("READ_REQUIRED", "press_dateline"))
        self.assertNotEqual(self.verdict(q, claim="address", **kwargs)[1], "press_dateline")
        self.assertNotEqual(self.verdict(q.replace("Cleveland", "Akron"), **kwargs)[1], "press_dateline")

    def test_kent_wrapper_keeps_body_and_strips_chrome(self):
        data = (b'<div id="page" class="header-util-ct-3"><div class="site-header">Navigation</div>'
                b'<main>Facility Details</main><footer>Footer</footer></div>')
        self.assertEqual(b.capture_text(data), "Facility Details")
        self.assertEqual(b.capture_text(data.replace(b"<main>", b"<p>").replace(b"</main>", b"</p>")),
                         "Facility Details")

    def test_ita_prefix_is_unique_and_has_a_held_site(self):
        prefix = "Coastal Advanced Industrial Compounds Group"
        self.assertEqual(len(prefix), 43)
        self.org.update(legal_name=prefix + " Ohio, Inc.", hq_city="Valley View")
        self.site["street_address"] = "16 Canal Road"
        quote = f"company_name: {prefix}; establishment_name: Valley View Office; address: 16 Canal Rd, Valley View, OH 44125"
        kwargs = dict(ref="OSHA ITA CY2021 establishment id 123", table="organizations")
        self.assertEqual(self.verdict(quote, **kwargs), ("PASS", "ita_cy2021_unique_prefix_and_establishment"))
        other = dict(self.org, org_id="OTHER", legal_name=prefix + " Texas, Inc.")
        self.assertNotEqual(self.verdict(quote, other=[other], **kwargs)[0], "PASS")
        self.assertNotEqual(self.verdict(quote.replace(prefix, prefix[:-1]), **kwargs)[0], "PASS")
        self.assertNotEqual(self.verdict(quote.replace("16 Canal", "17 Canal"), **kwargs)[0], "PASS")

    def replay(self, row, capture, quote, text, idx):
        row.update(observed_date="2026-11-23", tier_effect="supports_C")
        original = row["source_ref"].removeprefix("SEC EDGAR ")
        proof = dict(record_id=row["record_id"], claim_sha256=b.claim_sha256(row), verdict="VERIFIED",
                     reader_family="Gemini", reader_date="2026-11-23", capture=original, capture_date="2026-11-23",
                     capture_sha256=hashlib.sha256(capture).hexdigest(), quote_offset=str(text.index(quote)))
        observed = b.proof_date(row["observed_date"])
        return b.proof_problem(proof, row, idx, idx, None, observed, "codex", lambda _: capture)

    def test_press_replay_requires_publication_date(self):
        idx = b.Index([], [self.org])
        quote = "Cleveland, OH – Harbor and Reed Materials LLC announced a new facility on Friday."
        row = ev("O", "https://rubberworld.com/example/", quote, table="organizations", cls="press")
        html = f'<head><meta property="article:published_time" content="2025-10-14T05:38:00-04:00"></head><main>{quote}</main>'
        self.assertEqual(self.replay(row, html.encode(), quote, quote, idx), "")
        self.assertIn("publication date", self.replay(row, f"<main>{quote}</main>".encode(), quote, quote, idx))

    def test_edgar_submissions_and_full_filing_require_held_cik(self):
        self.site.update(street_address="16 Canal Road", site_type="hq_only")
        link = dict(org_id="O", registry="SEC_CIK", registry_id="0000123456")
        idx = b.Index([self.site], [self.org], links=[link])
        address = dict(street1="16 CANAL RD", street2=None, city="CLEVELAND", stateOrCountry="OH", zipCode="44125")
        quote = json.dumps(address)
        capture = json.dumps(dict(cik="0000123456", addresses=dict(business=address)))
        source = "https://data.sec.gov/submissions/CIK0000123456.json"
        row = ev("S", source, quote, claim="address", cls="government_filing")
        self.assertEqual(b.judge(row, idx)[:2], ("READ_REQUIRED", "sec_edgar"))
        self.assertEqual(self.replay(row, capture.encode(), quote, capture, idx), "")
        wrong = capture.replace("0000123456", "0000123457")
        self.assertIn("linked filer", self.replay(row, wrong.encode(), quote, wrong, idx))
        row["source_ref"] = source.replace("123456", "123457")
        self.assertIn("sole held CIK", self.replay(row, wrong.encode(), quote, wrong, idx))

        business = "\t\tSTREET 1: 16 CANAL RD\n\t\tCITY: CLEVELAND\n\t\tSTATE: OH\n\t\tZIP: 44125\n"
        filing = ("<SEC-HEADER>\nFILER:\n\tCOMPANY DATA:\n\t\tCENTRAL INDEX KEY: 0000123456\n"
                  "\tBUSINESS ADDRESS:\n" + business + "</SEC-HEADER>")
        quote = b.norm_space(business)
        src = "SEC EDGAR https://www.sec.gov/Archives/edgar/data/123456/000012345626000001/0000123456-26-000001.txt"
        row = ev("S", src, quote, claim="address", cls="government_filing")
        self.assertEqual(b.judge(row, idx)[:2], ("READ_REQUIRED", "sec_edgar"))
        self.assertEqual(self.replay(row, filing.encode(), quote, b.norm_space(filing), idx), "")
        wrong = filing.replace("0000123456", "0000123457")
        self.assertIn("linked filer", self.replay(row, wrong.encode(), quote, b.norm_space(wrong), idx))


class OwnerSubsidiaryList(unittest.TestCase):
    """SCHEMA §4.13, v1.24.13: an owner's Exhibit 21 shows that it owns a company the Atlas holds."""
    SRC = "https://www.sec.gov/Archives/edgar/data/123456/000012345626000001/ex21.htm"
    LINES = [("Harbor Polymers, Inc.", "Ohio"), ("Reed Molding LLC", "Delaware", "100%")]
    INDEX = ("<div>Form 10-K - Annual report</div><div>Filing Date</div><div>2026-02-20</div><div>Period of Report</div><div>2025-12-31</div>"
             "<table><tr><td>7</td><td>EX-21.1</td><td><a>ex21.htm</a></td><td>EX-21.1</td><td>2046</td></tr></table>"
             "<span>OWNER CORP (Filer) <acronym>CIK</acronym>: <a>0000123456 (see all company filings)</a></span><p>Type: 10-K | Act: 34</p>")
    END = "<!-- END FILER DIV --></div>"

    def why(self, *, lines=LINES, quote="Harbor Polymers, Inc. Ohio", legal="Harbor Polymers Inc", trade="", owner="ORG-000002", held_cik="0000123456", base_cik=None,
            head="parent_org_id ORG-000002; quote: ", index=INDEX, note="", src=SRC, base_owner=True, capture=None, was_owner="", above="", table="", end="</html>", index_end=END, read="2026-12-27", archive=None):
        child = dict(org_id="ORG-000001", legal_name=legal, trade_names=trade, parent_org_id=was_owner, ultimate_parent_name=above)
        parent = dict(org_id="ORG-000002", legal_name="Owner Corp", trade_names="", parent_org_id="")
        links = lambda cik: [dict(org_id="ORG-000002", registry="SEC_CIK", registry_id=cik)] if cik else []
        base = b.Index([], [child, *([parent] if base_owner else [])], links=links(held_cik if base_cik is None else base_cik))
        idx = b.Index([], [dict(child, parent_org_id=owner), parent], links=links(held_cik))
        table = table or "<table>" + "".join("<tr>" + "".join(f"<td>{c}</td>" for c in line) + "</tr>" for line in lines) + "</table>"
        page = f"<html><p>{note}</p>{table}{end}".encode()
        row = dict(ev("ORG-000001", src, None, claim="parent", table="organizations", cls="government_filing"),
                   claim_detail=head + quote, observed_date="2026-12-27", tier_effect="supports_C")
        if b.judge(row, idx)[:2] != ("READ_REQUIRED", "sec_subsidiary_list"):
            return "other route"
        text = b.capture_text(page)
        proof = dict(record_id="ORG-000001", claim_sha256=b.claim_sha256(row), verdict="VERIFIED", reader_family="Gemini", reader_date=read,
                     capture=capture or src, capture_date=read, capture_sha256=hashlib.sha256(page).hexdigest(), quote_offset=str(max(0, text.find(quote))))
        return b.proof_problem(proof, row, idx, base, archive, b.proof_date("2026-12-27"), "claude", lambda url: page if url == src else (index + index_end).encode())

    def test_a_whole_line_naming_the_company_binds(self):
        self.assertEqual(self.why(), "")
        self.assertEqual(self.why(quote="Reed Molding LLC Delaware 100%", legal="Reed Molding"), "")  # the record holds the name without its ending
        self.assertEqual(self.why(quote="Reed Molding LLC Delaware 100%", legal="Plant 7", trade="Reed Molding LLC"), "")
        self.assertEqual(self.why(lines=[("Harbor Polymers, Inc.", "Ohio (USA)")], quote="Harbor Polymers, Inc. Ohio (USA)", above="Owner Corp."), "")
        self.assertEqual(self.why(note="(1) Owned 51% by Owner Corp and 49% by our joint venture partner."), "")  # a footnote to another line

    def test_planted_errors_are_refused(self):
        joint = [("Harbor Polymers, Inc.", "Ohio", "50%")]
        cases = {
            "another legal ending": (dict(legal="Harbor Polymers LLC"), "not a name the base record holds"),
            "another company": (dict(legal="Harbor Foam Inc"), "not a name the base record holds"),
            "the claim names another owner": (dict(head="parent_org_id ORG-000003; quote: "), "must name the record's parent_org_id"),
            "the record holds no owner": (dict(owner=""), "must name the record's parent_org_id"),
            "another company's filing": (dict(held_cik="0000999999"), "sole held CIK"),
            "an owner new in the PR": (dict(base_owner=False), "must be on the base"),
            "a half share": (dict(lines=joint, quote="Harbor Polymers, Inc. Ohio 50%"), "no share other than 100"),
            "the share left out of the quote": (dict(lines=joint), "one whole line"),
            "a footnote mark": (dict(lines=[("Harbor Polymers, Inc.", "Ohio", "1")], quote="Harbor Polymers, Inc. Ohio 1"), "no share other than 100"),
            "a mark on the place": (dict(lines=[("Harbor Polymers, Inc.", "Ohio*")], quote="Harbor Polymers, Inc. Ohio*"), "must show a US state"),
            "a line that is not there": (dict(quote="Harbor Polymers, Inc. Texas"), "one whole line"),
            "a list of half-owned companies": (dict(note="Companies in which ownership is 50 percent or more."), "shared ownership"),
            "a list of companies held at over half": (dict(note="Includes companies of which more than 50% is held."), "shared ownership"),
            "a list of majority-owned companies": (dict(note="Wholly-owned and majority-owned subsidiaries"), "shared ownership"),
            "a quarterly report": (dict(index=self.INDEX.replace("10-K", "10-Q")), "Form 10-K"),
            "an amended report": (dict(index=self.INDEX.replace("10-K", "10-K/A")), "Form 10-K"),
            "a second filer": (dict(index=self.INDEX + "<span>(Filer) CIK: 0000777777</span>"), "Form 10-K"),
            "another exhibit": (dict(index=self.INDEX.replace("EX-21.1", "EX-10.1")), "Exhibit 21"),
            "an old list": (dict(index=self.INDEX.replace("2025-12-31", "2024-12-31")), "too old"),
            "a list dated after the reading": (dict(index=self.INDEX.replace("2025-12-31", "2027-01-31")), "read before it was filed"),
            "an archive copy": (dict(capture="https://web.archive.org/web/20261227000000id_/" + self.SRC, archive=dict(
                archive_ref="https://web.archive.org/web/20261227000000/" + self.SRC, captured_at="2026-12-27")), "must be the cited list on sec.gov"),
            "a mark on the name": (dict(lines=[("Harbor Polymers, Inc.*", "Ohio")], quote="Harbor Polymers, Inc.* Ohio", note="* 50% owned joint venture."), "not a name the base record holds"),
            "a raised mark on the name": (dict(lines=[("Harbor Polymers, Inc.&sup1;", "Ohio")], quote="Harbor Polymers, Inc.\u00b9 Ohio"), "not a name the base record holds"),
            "a joint venture named after the place": (dict(lines=[("Harbor Polymers, Inc.", "Ohio (joint venture)")], quote="Harbor Polymers, Inc. Ohio (joint venture)"), "must show a US state"),
            "a raised mark on the place": (dict(lines=[("Harbor Polymers, Inc.", "Ohio&sup1;")], quote="Harbor Polymers, Inc. Ohio\u00b9"), "must show a US state"),
            "a cell left open before the share": (dict(table="<table><tr><td>Harbor Polymers, Inc.</td><td>Ohio</td><td>50%</tr></table>"), "cell by cell"),
            "a share in a table inside the line": (dict(table="<table><tr><td>Harbor Polymers, Inc.</td><td>Ohio</td><td><table><tr><td>50%</td></tr></table></td></tr></table>"), "cell by cell"),
            "a share that spans two lines": (dict(table='<table><tr><td>Reed Molding LLC</td><td>Ohio</td><td rowspan="2">50%</td></tr><tr><td>Harbor Polymers, Inc.</td><td>Ohio</td></tr></table>'), "cell by cell"),
            "a share outside any cell": (dict(table="<table><tr><td>Harbor Polymers, Inc.</td><td>Ohio</td>50%</tr></table>"), "cell by cell"),
            "a table cut short": (dict(table="<table><tr><td>Harbor Polymers, Inc.</td><td>Ohio</td></tr><tr><td>Reed"), "cell by cell"),
            "a table cut short between lines": (dict(table="<table><tr><td>Harbor Polymers, Inc.</td><td>Ohio</td></tr>"), "cell by cell"),
            "a page cut short after the table": (dict(end=""), "to the end of the page"),
            "a share shown as a picture": (dict(table='<table><tr><td>Harbor Polymers, Inc.</td><td>Ohio</td><td><img src="share.gif" alt="50%"></td></tr></table>'), "cell by cell"),
            "a share that opens a sentence": (dict(note="50 percent or more owned subsidiaries"), "shared ownership"),
            "a table heading over majority-owned companies": (dict(lines=[("Majority-owned subsidiaries", "State"), ("Harbor Polymers, Inc.", "Ohio")]), "shared ownership"),
            "a heading split over lines": (dict(lines=[("Majority-owned subsidiaries", "State<br>of<br>Incorporation"), ("Harbor Polymers, Inc.", "Ohio")]), "shared ownership"),
            "an index row whose document has no name": (dict(index=self.INDEX.replace("<td>EX-21.1</td><td><a>ex21.htm</a></td>", '<td>ex21.htm</td><td><a href="subs.htm"></a></td>')), "Exhibit 21"),
            "an index cut short inside a second filer": (dict(index=self.INDEX + "<div><span>SECOND CORP (Filer) <acronym>CIK</acronym>: <a>0000", index_end=""), "Form 10-K"),
            "a second filer with no number": (dict(index=self.INDEX + "<span>SECOND CORP (Filer)</span>"), "Form 10-K"),
            "an index cut short before its end": (dict(index_end=""), "Form 10-K"),
            "an index cell left open": (dict(index=self.INDEX.replace("<td>EX-21.1</td><td><a>ex21.htm</a></td>", "<td>ex21.htm</td><td><a>subs.htm</a>")), "Exhibit 21"),
            "an owner with another legal ending on the record": (dict(above="Owner LLC"), "names another company as its owner"),
            "a page of joint ventures": (dict(note="All companies below are 50% owned joint ventures."), "shared ownership"),
            "a footnote that speaks for all": (dict(note="* All companies below are 50% owned joint ventures."), "shared ownership"),
            "a hyphen of another kind": (dict(note="Majority&#8209;owned subsidiaries"), "shared ownership"),
            "a heading over joint ventures": (dict(lines=[("Joint ventures",), ("Harbor Polymers, Inc.", "Ohio")]), "shared ownership"),
            "a company between the two": (dict(note="Indirect subsidiaries held through Midco LLC"), "shared ownership"),
            "a name with more than a legal ending": (dict(legal="Harbor Polymers", lines=[("Harbor Polymers Holdings LLC", "Ohio")], quote="Harbor Polymers Holdings LLC Ohio"), "not a name the base record holds"),
            "a file only named like the exhibit": (dict(src=self.SRC.replace("ex21.htm", "EX-21.htm"), index=self.INDEX.replace("<td>EX-21.1</td><td><a>ex21.htm</a></td><td>EX-21.1</td>",
                                                   "<td>Loan guarantors</td><td><a>EX-21.htm</a></td><td>EX-10.1</td>")), "Exhibit 21"),
            "an amendment that names the form": (dict(index=self.INDEX.replace("10-K", "10-K/A") + "<p>Amendment to Form 10-K - Annual report</p>"), "Form 10-K"),
            "an SEC number new in the PR": (dict(base_cik=""), "on the base and in the change"),
            "an owner replaced": (dict(was_owner="ORG-000003"), "names an owner already"),
            "another owner named on the record": (dict(above="Midco LLC"), "names another company as its owner"),
            "a reading before the filing": (dict(read="2025-10-15"), "read before it was filed"),
        }
        for name, (change, reason) in cases.items():
            with self.subTest(name):
                self.assertIn(reason, self.why(**change))

    def test_other_sources_do_not_take_the_route(self):
        for src in ("https://example.org/ex21.htm", self.SRC + "?x=1", self.SRC.replace("www.sec.gov", "www.sec.gov.example.org")):
            with self.subTest(src):
                self.assertEqual(self.why(src=src), "other route")


class V120Routes(unittest.TestCase):
    def setUp(self):
        self.org = dict(org_id="O", legal_name="C4 Harbor Polymers LLC", trade_names="")
        self.site = dict(site_id="S", org_id="O", city="Valley View", state="OH", zip="44125",
                         street_address="", notes="")
        self.head_site = dict(self.site, street_address="160 OH-45")
        self.head_org = dict(self.org)
        self.filing = ev("S", "OSHA inspection activity_nr 300000001",
                         "C4 Harbor Polymers LLC, 160 SR 45, Valley View, OH 44125",
                         claim="address", eid="EVD-000001", cls="government_filing")
        self.filing["address_role"] = "physical"
        self.base_evidence = [self.filing]
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.store = Path(tmp.name)

    def map_row(self, *, provider="google-places", name=None, city="Valley View", street="160 OH-45"):
        name = name or self.org["legal_name"]
        if provider == "google-places":
            raw = dict(id="placeABC", displayName={"text": name},
                       postalAddress=dict(regionCode="US", administrativeArea="OH",
                                          locality=city, addressLines=[street]))
        else:
            raw = dict(type="Feature", id="placeABC",
                       properties=dict(theme="places", type="place", names={"primary": name},
                                       addresses=[dict(freeform=street, locality=city, region="US-OH", country="US")]))
        body = json.dumps(raw).encode()
        digest = hashlib.sha256(body).hexdigest()
        path = self.store / "raw" / "map-listings" / provider / (digest + ".json")
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(body)
        row = ev("S", f"{provider} placeABC", None, claim="address", cls="platform_category", eid="EVD-000002")
        detail = f"{street}; quote: name: {name}; street: {street}; city: {city}; state: OH"
        row.update(claim_detail=detail, address_role="", tier_effect="supports_C",
                   notes=f"capture_sha256: {digest}; second_source: EVD-000001")
        return row, path

    def run_gate(self, *evs, parents=(), replay=False):
        base = b.Index([self.site], [self.org, *parents])
        head = b.Index([self.head_site], [self.head_org, *parents])
        out = io.StringIO()

        def rows(ref, table):
            if table == "archive_links.csv":
                return []
            return self.base_evidence if ref == "base" else [*self.base_evidence, *evs]

        with (patch.object(b, "resolve_base", return_value="base"), patch.object(b.facts, "texts", return_value={}),
              patch.object(b, "rows", side_effect=rows),
              patch.object(b.Index, "load", side_effect=lambda ref=None: base if ref == "base" else head),
              contextlib.redirect_stdout(out)):
            status = b.main(["--verify-proofs", "base"] + (["--map-store", str(self.store)] if replay else []))
        return status, out.getvalue()

    def test_replayed_listing_and_held_filing_agree_on_route(self):
        for provider in ("google-places", "overture-maps-places"):
            with self.subTest(provider=provider):
                row, _ = self.map_row(provider=provider)
                for replay in (False, True):
                    status, output = self.run_gate(row, replay=replay)
                    self.assertEqual(status, 0, output)
                    self.assertIn("map_listing_street_bound", output)

    def test_listing_defects_block_admission(self):
        for change, reason in [
            ({"name": "Other Operator"}, "map_operator_not_held"),
            ({"city": "Cleveland"}, "map_city_or_state_differs"),
            ({"street": "161 OH-45"}, "map_second_street_differs"),
            ({"street": "160 OH-46"}, "map_second_street_differs"),
        ]:
            with self.subTest(change=change):
                row, _ = self.map_row(**change)
                self.head_site["street_address"] = row["claim_detail"].partition(";")[0]
                status, output = self.run_gate(row)
                self.assertEqual(status, 1, output)
                self.assertIn(reason, output)
        self.head_site["street_address"] = "160 OH-45"
        row, path = self.map_row()
        for change, reason in [
            ({"address_role": "mailing"}, "map_address_role"),
            ({"tier_effect": "supports_B"}, "map_claim_or_ceiling"),
            ({"claim_detail": row["claim_detail"].replace("160 OH-45;", "999 Main St;", 1)}, "map_street_not_filled_as_listed"),
        ]:
            with self.subTest(change=change):
                status, output = self.run_gate(dict(row, **change))
                self.assertEqual(status, 1, output)
                self.assertIn(reason, output)
        self.site["street_address"] = "160 SR 45"
        self.assertIn("map_base_street_already_held", self.run_gate(row)[1])
        self.site["street_address"] = ""
        self.filing["address_role"] = "mailing"
        self.assertIn("map_second_source_unbound", self.run_gate(row)[1])
        self.filing["address_role"] = "physical"
        for body in (b"invalid", None):
            if body is None:
                path.unlink()
            else:
                path.write_bytes(body)
            status, output = self.run_gate(row, replay=True)
            self.assertEqual(status, 1, output)
            self.assertIn("map_capture_unreplayable", output)

    def test_listing_requires_an_independent_base_lead(self):
        row, _ = self.map_row()
        for origin, reason in [
            ("Ohio EPA", "map_listing_street_bound"),
            ("2026-11-14 Google Maps scrape", "map_second_source_same_provider"),
            ("unknown discovery", "map_second_source_unknown_origin"),
        ]:
            with self.subTest(origin=origin):
                lead = f"Street (per {origin}): 160 State Route 45"
                self.site["notes"] = lead
                proposal = dict(row, notes=row["notes"].replace("EVD-000001", f"lead: {lead}"))
                status, output = self.run_gate(proposal)
                self.assertEqual(status, 0 if origin == "Ohio EPA" else 1, output)
                self.assertIn(reason, output)
        self.site["notes"] = ""
        self.head_site["notes"] = lead
        self.assertIn("map_second_source_unbound", self.run_gate(proposal)[1])

    def test_listing_reuses_the_dated_epa_frs_note_shape(self):
        row, _ = self.map_row()
        lead = ("Address 2026-10-28 (gov-data pipeline, EPA FRS facility 123456789012, STRONG match): "
                "160 State Route 45, Valley View, OH 44125")
        self.site["notes"] = lead + " (the sites schema has no street column, so the street address is recorded here)."
        row["notes"] = row["notes"].replace("EVD-000001", f"lead: {lead}")
        status, output = self.run_gate(row)
        self.assertEqual(status, 0, output)
        self.assertIn("map_listing_street_bound", output)

    def test_own_site_witness_requires_the_held_domain_and_street(self):
        row, _ = self.map_row()
        self.org["website"] = self.head_org["website"] = "https://example.com"
        self.filing.update(source_class="own_site", source_ref="https://example.com/contact",
                           claim_detail="quote: Address 160 State Route 45, Valley View, OH 44125")
        status, output = self.run_gate(row)
        self.assertEqual(status, 0, output)
        self.filing["source_ref"] = "https://unrelated.example"
        self.assertIn("map_second_source_unbound", self.run_gate(row)[1])

    def variant(self, label="C 4 Harbor Polymers Manufacturing Company", agency="OSHA"):
        self.site["street_address"] = self.head_site["street_address"] = "160 OH-45"
        source = ("OSHA inspection activity_nr 300000001" if agency == "OSHA"
                  else "EPA ECHO RCRAInfo handler XXR000000001")
        addr = "160 State Route 45, Valley View, OH 44125"
        quote = f"{label}, {addr}" if agency == "OSHA" else f"{label}; {addr}; facility record"
        row = ev("O", source, quote, table="organizations", eid="EVD-000002", cls="government_filing")
        self.head_org["trade_names"] = marker = f"{label} ({agency} filing name)"
        row["claim_detail"] = f"trade_names + {marker}; quote: {quote}"
        return row

    def test_filing_variant_positive_for_both_agencies(self):
        for agency in ("OSHA", "EPA"):
            with self.subTest(agency=agency):
                status, output = self.run_gate(self.variant(agency=agency))
                self.assertEqual(status, 0, output)
                self.assertIn("filing_name_variant_bound", output)

    def test_filing_variant_rejects_parent_and_missing_word(self):
        for label, reason in [
            ("C 4 Harbor Polymers Manufacturing Company", "filing_variant_parent_name"),
            ("C 4 Harbor Manufacturing Company", "filing_variant_distinctive_words_missing"),
        ]:
            with self.subTest(label=label):
                row = self.variant(label)
                self.org["parent_org_id"] = "P"
                parent = dict(org_id="P", legal_name="C4 Harbor Polymers Manufacturing LLC")
                status, output = self.run_gate(row, parents=[parent])
                self.assertEqual(status, 1, output)
                self.assertIn(reason, output)

    def test_filing_variant_rejects_unheld_street_mail_and_private_names(self):
        row = self.variant()
        detail = row["claim_detail"]
        for old, new in [("Route 45", "Route 46"), ("Valley View", "Cleveland"), ("160 State Route 45", "PO Box 16")]:
            with self.subTest(new=new):
                status, output = self.run_gate(dict(row, claim_detail=detail.replace(old, new)))
                self.assertEqual(status, 1, output)
        self.site["street_address"] = ""
        self.assertIn("filing_variant_site_not_held", self.run_gate(row)[1])
        self.org["legal_name"] = "Jane Example"
        row = self.variant("Jane Example LLC")
        status, output = self.run_gate(row)
        self.assertEqual(status, 1, output)
        self.assertIn("filing_variant_private_address_screen", output)

    def test_marked_alias_cannot_bypass_gate_without_evidence(self):
        self.variant()
        status, output = self.run_gate()
        self.assertEqual(status, 1, output)
        self.assertIn("filing variant addition has no matching evidence row", output)


class OhioRouteStreets(unittest.TestCase):
    def test_state_route_spellings_in_both_directions(self):
        for form in ("160 OH-45", "160 SR 45", "160 State Route 45"):
            with self.subTest(form=form):
                self.assertTrue(b.same_street("160 OH-45", form))
                self.assertTrue(b.same_street(form, "160 OH-45"))
                self.assertFalse(b.same_street("160 OH-46", form))
                self.assertFalse(b.same_street(form, "160 OH-46"))
                self.assertFalse(b.same_street("160 US-45", form))
        self.assertFalse(b.same_street("OH-45", "SR 45"))


class LinkedInCompanyRoute(unittest.TestCase):
    """SCHEMA §4.13 `linkedin_company`: one closed labelled field of the subject's own About section, read only in the label-line/value-line layout,
    in a capture the row names by sha256. Synthetic only; the capture shape is the one of the reviewed Muse package."""
    URL = "https://www.linkedin.com/company/harbor-plastics"
    TITLE = "[1] Harbor Plastics, Inc. | LinkedIn (" + URL + ")"
    INTRO = "Harbor Plastics molds engineered thermoplastic parts for packaging."
    PAIRS = (("Website", ""), ("Industry", "Plastics Manufacturing"), ("Company size", "5,001-10,000 employees"), ("Headquarters", "Cleveland, Ohio"),
             ("Type", "Privately Held"), ("Founded", "1986"), ("Specialties", "Injection molding, Thermoforming, Extrusion"))

    def about_page(self, *blocks, title=None, extra=""):
        """A capture whose About section is exactly `blocks` (paragraphs, a multi-line string is one paragraph) separated by blank lines."""
        return ((title or self.TITLE) + "\nPage crawled less than a minute ago (2026-11-25 14:32 UTC).\n## Plastics Manufacturing\n\n## About us\n\n" + "\n\n".join(blocks)
                + "\n\n## Locations\n\n## Updates\n\n## Similar pages\n\nOther Chemical Co\n\nChemical Manufacturing in Dayton, Ohio\n" + extra)

    def pairs(self, **change):
        return [x for label, value in self.PAIRS for x in (label, change.get(label, value)) if x != ""] if not change else [
            x for label, value in self.PAIRS for x in ((label, change[label]) if label in change else (label, value)) if x != ""]

    def page(self, title=None, intro=None, drop=(), extra="", **change):
        blocks = [intro or self.INTRO]
        for label, value in self.PAIRS:
            if label in drop:
                continue
            blocks += [label] + [change.get(label, value)] * (label in change or value != "") if False else [label, change.get(label, value)] if (label in change or value) else [label]
        return self.about_page(*blocks, title=title, extra=extra)

    def setUp(self):
        self.idx = b.Index(SITES, ORGS)
        self.store = Path(tempfile.mkdtemp(prefix="li-store-"))
        (self.store / "raw/linkedin").mkdir(parents=True)

    def capture(self, text=None):
        data = (self.page() if text is None else text).encode()
        digest = hashlib.sha256(data).hexdigest()
        (self.store / f"raw/linkedin/{digest}.txt").write_bytes(data)
        return digest

    def row(self, head="industry: Plastics Manufacturing", quote="Industry, Plastics Manufacturing", claim="activity", rid="ORG-1", url=None, table="organizations", digest=None):
        r = ev(rid, url or self.URL, "", claim, table, cls="linkedin_company")
        r["claim_detail"] = f"{head}; quote: {quote}"
        r["notes"] = f"capture_sha256: {digest}; acquisition: guest" if digest else ""
        return r

    def inputs(self, *digests):
        body = "".join(f"{d}  raw/linkedin/{d}.txt\n" for d in digests).encode()
        return lambda path: body if path == "tasks/test/INPUTS.sha256" else None

    def replay(self, row, *named, store="default"):
        result = dict(evidence_id=row["evidence_id"], reason="linkedin_needs_capture", verdict="HELD")
        b.check_linkedin_routes([result], {row["evidence_id"]: row}, self.idx, self.store if store == "default" else store, self.inputs(*named))
        return result["verdict"], result["reason"]

    def run_row(self, text=None, **kw):
        digest = self.capture(text)
        return self.replay(self.row(digest=digest, **kw), digest)

    def test_floor_fails_profile_site_grain_claim_and_personal_data(self):
        cases = {
            "profile URL": (self.row(url="https://www.linkedin.com/in/some-person"), "linkedin_profile"),
            "old public profile URL": (self.row(url="https://www.linkedin.com/pub/some-person/1/2/3"), "linkedin_profile"),
            "upper-case profile path": (self.row(url="https://www.linkedin.com/IN/some-person"), "linkedin_profile"),
            "not a LinkedIn company page": (self.row(url="https://example.org/company/harbor"), "linkedin_not_company_page"),
            "staff list under the company": (self.row(url=self.URL + "/people"), "linkedin_not_company_page"),
            "query string on the page URL": (self.row(url=self.URL + "?trk=x"), "linkedin_not_company_page"),
            "http not https": (self.row(url=self.URL.replace("https", "http")), "linkedin_not_company_page"),
            "site-grain claim": (self.row(rid="S-CARN", table="sites"), "linkedin_not_org_grain"),
            "claim type not org grain": (self.row(claim="parent"), "linkedin_claim_not_allowed"),
            "address claim that is not the HQ city": (self.row(head="street address", claim="address"), "linkedin_address_not_hq_city"),
            "hq_city with a county": (self.row(head="hq_city + hq_county (Summit)", quote="Cleveland, Summit County", claim="address"), "linkedin_address_not_hq_city"),
            "hq_city with a street in the quote": (self.row(head="hq_city Cleveland", quote="Headquarters, 123 Main Street, Cleveland, Ohio 44301", claim="address"), "linkedin_address_not_hq_city"),
            "Ohio band from a company-wide size": (self.row(head="employee_band_ohio 50-99 (self-declared)", quote="Company size, 51-200 employees", claim="size_band"), "linkedin_size_not_organization_wide"),
            "size band not named self-declared": (self.row(head="employee_band_global 5000+", quote="Company size, 5,001-10,000 employees", claim="size_band"), "linkedin_size_band_not_named_self_declared"),
            "band from a straddling bracket": (self.row(head="employee_band_global 1000-4999 (self-declared)", quote="Company size, 1,001-5,000 employees", claim="size_band"), "linkedin_size_bracket_straddles_band"),
            "band from 0-1": (self.row(head="employee_band_global 1-9 (self-declared)", quote="Company size, 0-1 employees", claim="size_band"), "linkedin_size_bracket_straddles_band"),
            "email in the quote": (self.row(quote="Industry, Plastics Manufacturing info@harbor.example"), "linkedin_personal_data"),
            "parenthesised role": (self.row(quote="Industry, Plastics Manufacturing; Jane Smith (CEO)"), "linkedin_personal_data"),
            "wrong bracket as the witness": (self.row(head="linkedin_size_bracket 5,001-10,000 (self-declared)", quote="Company size, 51-200 employees", claim="size_band"), "linkedin_size_bracket_not_in_quote"),
            "Company size alone": (self.row(head="linkedin_size_bracket 5,001-10,000 (self-declared)", quote="Company size", claim="size_band"), "linkedin_size_quote_has_no_bracket"),
            "inverted bracket claim": (self.row(head="linkedin_size_bracket 51-20 (self-declared)", quote="Company size, 51-20 employees", claim="size_band"), "linkedin_size_bracket_not_in_quote"),
            "inverted bracket as a band": (self.row(head="employee_band_global 10-49 (self-declared)", quote="Company size, 51-20 employees", claim="size_band"), "linkedin_size_bracket_straddles_band"),
        }
        for n, tail in enumerate(("Jane Smith, CEO", "CEO Jane M. Smith", "CEO Jane O'Connor", "CEO Mary-Jane Smith", "ceo Jane Smith", "CEO José García", "Plant Manager Robert Lee",
                                  "Managing Director Robert Lee", "founded by Robert Lee", "Call (216)555-0100", "Call 2165550100", "Call +1 216 555 0100", "Contact: Jane Smith")):
            cases[f"personal data {n}: {tail}"] = (self.row(quote="Industry, Plastics Manufacturing " + tail), "linkedin_personal_data")
        for name, (row, reason) in cases.items():
            with self.subTest(name):
                self.assertEqual(b.judge(row, self.idx)[:2], ("FAIL", reason))

    def test_every_judge_return_carries_its_detail_through_judge_all(self):
        rows = [self.row(claim="size_band", head="linkedin_size_bracket 5,001-10,000 (self-declared)", quote="Company size, 5,001-10,000 employees"),  # valid control
                self.row(claim="size_band", head="linkedin_size_bracket 5,001-10,000 (self-declared)", quote="Company size"),
                self.row(claim="size_band", head="linkedin_size_bracket 5,001-10,000 (self-declared)", quote="Company size, 51-200 employees"),
                self.row(claim="size_band", head="employee_band_global 1000-4999 (self-declared)", quote="Company size, 1,001-5,000 employees"),
                self.row(head="specialties: Extrusion", quote="Specialties, Extrusion")]
        for n, r in enumerate(rows):
            r["evidence_id"] = f"EVD-L{n}"
        out = {r["evidence_id"]: (r["verdict"], r["reason"]) for r in b.judge_all(rows, self.idx)}  # a three-value unpack error would lose the whole batch
        self.assertEqual(out, {"EVD-L0": ("HELD", "linkedin_needs_capture"), "EVD-L1": ("FAIL", "linkedin_size_quote_has_no_bracket"),
                               "EVD-L2": ("FAIL", "linkedin_size_bracket_not_in_quote"), "EVD-L3": ("FAIL", "linkedin_size_bracket_straddles_band"),
                               "EVD-L4": ("HELD", "linkedin_specialties_needs_reading")})

    def test_generic_title_cased_copy_is_not_personal_data(self):
        for tail in ("Contact Us Today", "Director Operations Manager", "Customer Service Manager Support Team", "Our Founder Story Page"):
            self.assertEqual(b.judge(self.row(quote="Industry, Plastics Manufacturing " + tail), self.idx)[:2], ("HELD", "linkedin_needs_capture"), tail)

    def test_a_free_description_is_held_for_reading_never_passed_by_machine(self):
        row = self.row(head="what the page says the company does", quote="Harbor Plastics molds engineered thermoplastic parts for packaging.")
        self.assertEqual(b.judge(row, self.idx)[:2], ("HELD", "linkedin_description_needs_reading"))

    def test_each_closed_field_replays_and_specialties_never_passes_by_machine(self):
        spec = {
            "industry": self.row(),
            "founded": self.row(head="founded: 1986", quote="Founded, 1986", claim="existence"),
            "size band 5000+": self.row(head="employee_band_global 5000+ (self-declared)", quote="Company size, 5,001-10,000 employees", claim="size_band"),
            "size bracket": self.row(head="linkedin_size_bracket 5,001-10,000 (self-declared)", quote="Company size, 5,001-10,000 employees", claim="size_band"),
        }
        digest = self.capture()
        for name, row in spec.items():
            with self.subTest(name):
                row["notes"] = f"capture_sha256: {digest}; acquisition: guest"
                self.assertEqual(self.replay(row, digest), ("PASS", "linkedin_company_replayed"))
        row = self.row(digest=digest, head="specialties: Extrusion", quote="Specialties, Injection molding, Thermoforming, Extrusion")
        self.assertEqual(b.judge(row, self.idx)[:2], ("HELD", "linkedin_specialties_needs_reading"))  # held at the floor, so the replay never runs
        self.assertEqual(self.replay(row, digest), ("HELD", "linkedin_specialties_needs_reading"))

    def test_the_layout_is_closed_and_a_label_word_elsewhere_is_never_a_label(self):
        jane = "Our managing director is Jane Example."
        flat = "Industry, Plastics Manufacturing, Company size, 51-200 employees, Headquarters, Cleveland, Ohio, Type, Privately Held, Founded, 1986, Specialties"
        cases = {
            "a name on the line after a value": (self.page(Industry="Plastics Manufacturing\n" + jane), dict(), "linkedin_field_ambiguous"),
            "a name on the line after Founded": (self.page(Founded="1986\n" + jane), dict(head="founded: 1986", quote="Founded, 1986", claim="existence"), "linkedin_field_ambiguous"),
            "the flattened one-line layout": (self.about_page(self.INTRO, "Website", flat), dict(), "linkedin_field_not_in_line_layout"),
            "Automotive Industry inside Specialties, no Industry field": (self.page(drop=("Industry",), Specialties="Rubber Products, Automotive Industry, Extrusion"),
                                                                           dict(head="industry: Extrusion", quote="Industry, Extrusion"), "linkedin_field_not_in_line_layout"),
            "subsidiary industry in prose, no Industry field": (self.page(drop=("Industry",), intro="Harbor Films, our subsidiary: Industry, Plastic Films."),
                                                                dict(head="industry: Plastic Films", quote="Industry, Plastic Films"), "linkedin_field_not_in_line_layout"),
            "a label that appears twice": (self.about_page(self.INTRO, "Industry", "Plastics Manufacturing", "Industry", "Resin Compounding"), dict(), "linkedin_field_ambiguous"),
            "a second About section repeating the label": (self.page(extra="").replace("## Locations", "## About us\n\nIndustry\n\nResin Compounding\n\n## Locations"), dict(), "linkedin_field_ambiguous"),
        }
        for name, (page, kw, reason) in cases.items():
            with self.subTest(name):
                self.assertEqual(self.run_row(page, **kw), ("HELD", reason))
        l_lines = ("[1] Harbor Plastics, Inc. | LinkedIn (" + self.URL + ")\nL0: ## Plastics Manufacturing\nL2: ## About us\nL4: " + self.INTRO + "\nL6: Website\nL8:\nL10: Industry\n"
                   "L12: Plastics Manufacturing\nL14: Company size, 51-200 employees, Headquarters, Cleveland, Ohio\nL16: ## Locations\n")
        self.assertEqual(self.run_row(l_lines), ("PASS", "linkedin_company_replayed"))  # the `L<n>:` capture: a gap in the numbers is a paragraph break
        consecutive = l_lines.replace("L12: Plastics Manufacturing\nL14:", "L12: Plastics Manufacturing\nL13: Our managing director is Jane Example.\nL15:")
        self.assertEqual(self.run_row(consecutive), ("HELD", "linkedin_field_ambiguous"))

    def test_the_quote_is_exactly_one_labelled_field_as_the_capture_shows_it(self):
        bad = {
            "prose before the field (Jane Example)": "Our managing director is Jane Example. Industry, Plastics Manufacturing",
            "prose after the field": "Industry, Plastics Manufacturing, Company size",
            "a second field in the quote": "Industry, Plastics Manufacturing, Company size, 5,001-10,000 employees",
            "all-uppercase quote": "INDUSTRY, PLASTICS MANUFACTURING",
            "value differs from the field": "Industry, Chemical Manufacturing",
            "short quote": "Industry",
        }
        for name, quote in bad.items():
            with self.subTest(name):
                self.assertEqual(self.run_row(quote=quote), ("FAIL", "linkedin_quote_not_exact_field"))
        self.assertEqual(self.run_row(self.page(Industry="Plastics Manufacturing "), quote="Industry,  Plastics Manufacturing"), ("PASS", "linkedin_company_replayed"))  # whitespace is normalized

    def test_each_field_value_is_closed(self):
        cases = {
            "industry not in LinkedIn's published list": (self.page(Industry="Plastic Fabrication Magic"), dict(head="industry: Plastic Fabrication Magic", quote="Industry, Plastic Fabrication Magic"), "linkedin_industry_not_listed"),
            "founded is not a year": (self.page(Founded="Since 1986"), dict(head="founded: 1986", quote="Founded, Since 1986", claim="existence"), "linkedin_founded_not_a_year"),
            "size is not a LinkedIn bracket": (self.page(**{"Company size": "51-199 employees"}), dict(head="linkedin_size_bracket 51-199 (self-declared)", quote="Company size, 51-199 employees", claim="size_band"), "linkedin_size_not_a_linkedin_bracket"),
            "size with a second number": (self.page(**{"Company size": "5,001-10,000 employees, 2,000 in Ohio"}), dict(head="linkedin_size_bracket 5,001-10,000 (self-declared)", quote="Company size, 5,001-10,000 employees, 2,000 in Ohio", claim="size_band"), "linkedin_size_not_a_linkedin_bracket"),
        }
        for name, (page, kw, reason) in cases.items():
            with self.subTest(name):
                self.assertEqual(self.run_row(page, **kw), ("HELD", reason))
        self.assertEqual(self.run_row(head="industry: Resin Compounding", quote="Industry, Plastics Manufacturing"), ("FAIL", "claim_value_not_in_field"))
        self.assertEqual(self.run_row(head="linkedin_size_bracket 51-200 (self-declared)", quote="Company size, 5,001-10,000 employees", claim="size_band"), ("FAIL", "claim_value_not_in_field"))

    def test_hq_city_is_always_held_for_reading_even_when_the_record_holds_it(self):
        """Codex round 4: a record whose hq_city was set to the page's city in the same PR must not corroborate it. No hq_city row passes by machine."""
        for held_city, page_value, city in (("North Service Alley", "North Service Alley, Ohio", "North Service Alley"), ("Cleveland", "Cleveland, Ohio", "Cleveland"),
                                            ("Cleveland", "Dayton, Ohio", "Dayton")):
            orgs = [dict(o, hq_city=held_city) if o["org_id"] == "ORG-1" else o for o in ORGS]
            self.idx = b.Index(SITES, orgs)
            row = self.row(head=f"hq_city {city}", quote=f"Headquarters, {page_value}", claim="address", digest=self.capture(self.page(Headquarters=page_value)))
            with self.subTest(page_value):
                self.assertEqual(b.judge(row, self.idx)[:2], ("HELD", "linkedin_hq_city_needs_reading"))
                self.assertEqual(self.replay(row, row["notes"].split(";")[0].split(": ")[1]), ("HELD", "linkedin_hq_city_needs_reading"))
                self.assertEqual(b.linkedin_result(row, self.idx, self.store, self.inputs(row["notes"].split(";")[0].split(": ")[1]))[:2], ("HELD", "linkedin_hq_city_needs_reading"))

    def test_a_signed_in_marker_anywhere_refuses_the_capture(self):
        self.assertEqual(self.run_row(self.page(extra="All products are designed in Ohio.\n")), ("PASS", "linkedin_company_replayed"))  # prose, not a marker
        for marker in ("You are signed in.", "Signed in as Jane", "Sign out"):
            with self.subTest(marker):
                self.assertEqual(self.run_row(self.page(extra=marker + "\n")), ("FAIL", "capture_not_guest"))
        digest = self.capture()
        row = self.row(digest=digest)
        row["notes"] = f"capture_sha256: {digest}"  # the row does not state a guest acquisition
        self.assertEqual(self.replay(row, digest), ("HELD", "linkedin_capture_not_cited"))

    def test_a_parent_roll_up_never_passes_for_its_child_even_after_name_normalization(self):
        parent = "https://www.linkedin.com/company/acme-resin"
        for rid, title, url in (("ORG-17", "Acme Resin Inc", parent), ("ORG-11", "Pinecrest Industries", "https://www.linkedin.com/company/pinecrest-industries")):
            page = self.page(title=f"[1] {title} | LinkedIn ({url})")
            verdict, reason = self.run_row(page, rid=rid, url=url)
            self.assertNotEqual(verdict, "PASS", rid)
            self.assertIn(reason, ("capture_names_parent", "linkedin_name_equals_parent_key"), rid)
        page = self.page(title=f"[1] Pinecrest Industries | LinkedIn ({url})")
        self.assertEqual(self.run_row(page, rid="ORG-10", url=url, head="founded: 1986", quote="Founded, 1986", claim="existence"), ("PASS", "linkedin_company_replayed"))

    def test_real_muse_title_variants_replay_and_the_row_names_its_capture(self):
        for title in (self.TITLE, "[4774708568839730714] Harbor Plastics, Inc. (" + self.URL + ")", "Harbor Plastics, Inc. | LinkedIn (" + self.URL + "/)"):
            with self.subTest(title=title):
                self.assertEqual(self.run_row(self.page(title=title)), ("PASS", "linkedin_company_replayed"))
        good, other = self.capture(), self.capture(self.page(Industry="Rubber Products Manufacturing"))
        row_good, row_other = self.row(digest=good), self.row(digest=other)
        for order in ((good, other), (other, good)):  # the verdict does not depend on the manifest order
            self.assertEqual(self.replay(row_good, *order), ("PASS", "linkedin_company_replayed"))
            self.assertEqual(self.replay(row_other, *order), ("FAIL", "linkedin_quote_not_exact_field"))

    def test_a_missing_or_unnamed_capture_is_held_never_passed(self):
        digest = self.capture()
        row = self.row(digest=digest)
        self.assertEqual(self.replay(row, digest, store=None), ("HELD", "linkedin_store_not_given"))
        self.assertEqual(self.replay(row), ("HELD", "linkedin_capture_not_in_inputs"))  # INPUTS.sha256 does not name the cited digest
        (self.store / f"raw/linkedin/{digest}.txt").write_bytes(self.page().encode() + b"tampered")
        self.assertEqual(self.replay(row, digest), ("HELD", "linkedin_capture_unreadable"))  # digest mismatch
        self.assertEqual(self.run_row(self.page(title="[1] Harbor Plastics | LinkedIn (https://www.linkedin.com/company/another-page)")), ("FAIL", "capture_is_another_page"))
        self.assertEqual(self.run_row(self.TITLE), ("HELD", "linkedin_field_not_in_line_layout"))  # title only, no newline: no crash

    def test_size_brackets_nest_or_set_no_band(self):
        for bracket, band in (("5,001-10,000", "5000+"), ("10,001+", "5000+"), ("0-1", ""), ("2-10", ""), ("11-50", ""), ("51-200", ""), ("201-500", ""), ("501-1,000", ""), ("1,001-5,000", ""),
                              ("51-20", ""), ("10-49", "10-49")):
            self.assertEqual(b.linkedin_bracket_band(bracket), band, bracket)

    def test_url_kinds(self):
        for url, kind in (("https://www.linkedin.com/company/acme/", "company"), ("https://uk.linkedin.com/company/acme/about", "company"),
                          ("https://www.linkedin.com/in/x", "profile"), ("https://www.linkedin.com/%69n/x", "profile"), ("https://lnkd.in/x", "other"),
                          ("https://www.linkedin.com/showcase/acme", "other"), ("https://www.linkedin.com/company/acme/people", "other")):
            self.assertEqual(b.linkedin_url_kind(url), kind, url)


class SbaPppRoute(unittest.TestCase):
    """SBA PPP size_band rows (SCHEMA §1 R13 source 4, §4.13): `borrower_name; business_type; address`, judged on the record's
    name, street and locality. Synthetic only. Planted defects must not PASS; a correct row must."""
    SRC = "SBA PPP LoanNumber 8921367107 (public_150k_plus_240930.csv, release 2024-09-30)"
    OK = "borrower_name: HARBOR RUBBER PRODUCTS INC; business_type: Corporation; address: 1070 EVANS AVE, AKRON, OH 44305"

    @classmethod
    def setUpClass(cls):
        def site(sid, oid, street, status="active", state="OH", city="Akron", zip_="44305"):
            return dict(site_id=sid, org_id=oid, site_name="Plant", city=city, state=state, zip=zip_, street_address=street,
                        operating_status=status, country="US")
        orgs = [dict(org_id=f"O-{n}", legal_name=name, trade_names="") for n, name in (
            ("ONE", "Harbor Rubber Products Inc"), ("TWO", "Harbor Rubber Products Inc"), ("MI", "Harbor Rubber Products Inc"),
            ("SUITE", "Harbor Rubber Products Inc"), ("NONE", "Harbor Rubber Products Inc"), ("LABEL", "Harbor Rubber Products Inc"),
            ("NOZIP", "Harbor Rubber Products Inc"))]
        orgs.append(dict(org_id="O-TRADE", legal_name="Tamarack Holdings Inc", trade_names="Lakeside Rubber Works; Harbor Tire"))
        cls.idx = b.Index([
            site("S-ONE", "O-ONE", "1070 Evans Ave"),
            site("S-TWO-A", "O-TWO", "1100 Evans Ave"), site("S-TWO-B", "O-TWO", "9 Other Rd"),
            site("S-MI", "O-MI", "1110 Evans Ave"), site("S-MI-OLD", "O-MI", "5 Old St", status="inactive", state="MI", city="Troy", zip_="48083"),
            site("S-SUITE", "O-SUITE", "1200 Evans Ave, Suite 500"),
            site("S-DEAD", "O-NONE", "1300 Evans Ave", status="inactive"),
            dict(site("S-LABEL", "O-LABEL", "1400 Evans Ave"), site_name="Kestrel Molding"),  # a site label that is not the operator's name
            site("S-TRADE", "O-TRADE", "1500 Evans Ave"), site("S-NOZIP", "O-NOZIP", "1600 Evans Ave", zip_="")], orgs)

    def row(self, rid, quote, table="organizations", claim="size_band", src=None, cls="government_filing"):
        return ev(rid, src or self.SRC, quote, claim=claim, table=table, cls=cls)

    def check(self, row, verdict, reason=""):
        v, why, info = b.judge(row, self.idx)
        self.assertEqual((v, why), (verdict, reason), info)

    def both(self, quote, verdict, reason="", org="O-ONE", site="S-ONE"):
        self.check(self.row(org, quote), verdict, reason)
        self.check(self.row(site, quote, table="sites"), verdict, reason)

    def fails(self, quote, reason, org="O-ONE", site="S-ONE"):
        """FAIL on both grains, the named reason among the demonstrated conflicts (a wrong city also moves the ZIP)."""
        for rid, table in ((org, "organizations"), (site, "sites")):
            v, why, info = b.judge(self.row(rid, quote, table=table), self.idx)
            self.assertEqual(v, "FAIL", (why, info))
            self.assertIn(reason, why.split("+"))

    def test_correct_row_passes_on_organization_and_site(self):
        self.both(self.OK, "PASS")

    def test_every_whitelisted_type_passes_and_the_sba_double_space_is_read(self):
        for kind in ("Corporation", "Subchapter S Corporation", "Limited  Liability Company(LLC)", "Partnership",
                     "Limited Liability Partnership"):
            self.both(self.OK.replace("Corporation;", kind + ";", 1), "PASS")

    def test_wrong_borrower_name(self):
        self.both(self.OK.replace("HARBOR RUBBER PRODUCTS INC", "KESTREL MOLDING LLC"), "FAIL", "name_not_held")

    def test_wrong_street(self):
        self.both(self.OK.replace("1070 EVANS AVE", "1090 EVANS AVE"), "FAIL", "street_differs")

    def test_wrong_city_and_zip(self):
        self.fails(self.OK.replace("AKRON, OH 44305", "CANTON, OH 44702"), "city_differs")

    def test_city_and_zip_are_not_alternatives(self):  # Codex #572 r1: same_locality accepts either, the rule is name, street and city
        self.fails(self.OK.replace("AKRON, OH 44305", "CANTON, OH 44305"), "ppp_city_differs")  # right ZIP, wrong city
        self.fails(self.OK.replace("AKRON, OH 44305", "AKRON, OH 99999"), "ppp_zip_differs")  # right city, wrong ZIP
        self.both(self.OK.replace("AKRON, OH 44305", "AKRON, OH 44305-1234"), "PASS")  # ZIP+4 agrees on ZIP5
        for quote in (self.OK.replace("AKRON, OH 44305", "AKRON, OH"), self.OK.replace("AKRON, OH 44305", "AKRON")):
            for rid, table in (("O-ONE", "organizations"), ("S-ONE", "sites")):
                v, why, _ = b.judge(self.row(rid, quote, table=table), self.idx)
                self.assertNotEqual(v, "PASS", (quote, why))

    def test_a_quote_without_a_city_is_held_even_when_the_zip_matches(self):  # Codex #572 r2: "OH 44305" passed on ZIP alone
        for quote in (self.OK.replace("AKRON, OH 44305", "OH 44305"), self.OK.replace("AKRON, OH 44305", ", OH 44305"),
                      self.OK.replace("AKRON, OH 44305", "OH, 44305")):
            self.both(quote, "HELD", "held_for_reading:ppp_quote_city_missing")
        # a record that holds no ZIP still needs the quoted city
        for rid, table in (("O-NOZIP", "organizations"), ("S-NOZIP", "sites")):
            v, why, _ = b.judge(self.row(rid, self.OK.replace("1070 EVANS AVE", "1600 EVANS AVE").replace("AKRON, OH 44305", "OH"), table=table), self.idx)
            self.assertEqual(v, "HELD", why)
            self.assertIn("ppp_quote_city_missing", why)
        # a record that holds no ZIP is judged on the city alone
        self.both(self.OK.replace("1070 EVANS AVE", "1600 EVANS AVE"), "PASS", org="O-NOZIP", site="S-NOZIP")
        self.fails(self.OK.replace("1070 EVANS AVE", "1600 EVANS AVE").replace("AKRON", "CANTON"), "city_differs", org="O-NOZIP", site="S-NOZIP")

    def test_source_ref_must_be_the_documented_form(self):  # Codex #572 r1: the prefix alone dispatched
        for ref in ("SBA PPP garbage", "SBA PPP LoanNumber 8921367107", "SBA PPP LoanNumber 8921367107 (public_150k_plus_240930.csv)",
                    "SBA PPP LoanNumber 89213671 (public_150k_plus_240930.csv, release 2024-09-30)",
                    "SBA PPP LoanNumber 8921367107 (public_150k_plus_240930.csv, release 2024-13-45)",
                    "SBA PPP LoanNumber 8921367107 (public_150k_plus_240930, release 2024-09-30)",
                    self.SRC + " extra", "SBA PPP LoanNumber 8921367107 (a b.csv, release 2024-09-30)"):
            for rid, table in (("O-ONE", "organizations"), ("S-ONE", "sites")):
                self.check(self.row(rid, self.OK, table=table, src=ref), "UNINSPECTABLE", "ppp_source_ref")

    def test_source_class_must_be_government_filing(self):  # Codex #572 r1: own_site passed without an own-site URL or capture
        for cls in ("own_site", "registry", "press", "platform_category", "linkedin_company"):  # directory: LibraryDirectoryRoute
            for rid, table in (("O-ONE", "organizations"), ("S-ONE", "sites")):
                v, why, _ = b.judge(self.row(rid, self.OK, table=table, cls=cls), self.idx)
                self.assertEqual((v, why), ("UNINSPECTABLE", "ppp_source_class") if cls != "linkedin_company" else (v, why))
                self.assertNotEqual(v, "PASS", cls)

    def test_borrower_must_be_an_operator_name_not_a_site_label(self):  # Codex #572 r1: held_keys includes the site label
        label = self.OK.replace("HARBOR RUBBER PRODUCTS INC", "KESTREL MOLDING").replace("1070", "1400")
        self.both(label, "FAIL", "name_not_held", org="O-LABEL", site="S-LABEL")
        for name in ("LAKESIDE RUBBER WORKS INC", "HARBOR TIRE LLC"):  # trade names
            self.both(self.OK.replace("HARBOR RUBBER PRODUCTS INC", name).replace("1070", "1500"), "PASS", org="O-TRADE", site="S-TRADE")
        self.both(self.OK.replace("HARBOR RUBBER PRODUCTS INC", "TAMARACK HOLDINGS INC").replace("1070", "1500"), "PASS", org="O-TRADE", site="S-TRADE")
        # the held name plus extra corporate words is not the held name here
        self.both(self.OK.replace("HARBOR RUBBER PRODUCTS INC", "HARBOR RUBBER PRODUCTS HOLDINGS INC"), "FAIL", "name_not_held")

    def test_wrong_state(self):
        self.both(self.OK.replace("OH 44305", "MI 44305"), "FAIL", "state_differs")

    def test_missing_quote(self):
        for rid, table in (("O-ONE", "organizations"), ("S-ONE", "sites")):
            self.check(self.row(rid, None, table=table), "UNINSPECTABLE", "no_quote")

    def test_individual_borrower_types_fail(self):
        for kind in ("Sole Proprietorship", "Self-Employed Individuals", "Independent Contractors", "Individual", "Non-Profit Organization", ""):
            self.both(self.OK.replace("Corporation;", kind + ";", 1), "FAIL", "ppp_individual_borrower_type")

    def test_business_type_must_be_stated(self):
        self.both("borrower_name: HARBOR RUBBER PRODUCTS INC; address: 1070 EVANS AVE, AKRON, OH 44305", "UNINSPECTABLE", "ppp_quote_fields")

    def test_extra_or_missing_fields_are_not_read(self):
        self.both(self.OK + "; jobs_reported: 24", "UNINSPECTABLE", "ppp_quote_fields")
        self.both("borrower_name: HARBOR RUBBER PRODUCTS INC; business_type: Corporation", "UNINSPECTABLE", "ppp_quote_fields")

    def test_one_sided_suite_is_held_and_a_conflicting_suite_fails(self):
        self.both(self.OK.replace("1070 EVANS AVE", "1070 EVANS AVE STE 110"), "HELD",
                  "held_for_reading:designator_not_on_both_sides")  # borrower names a suite the record lacks
        suite = self.OK.replace("1070 EVANS AVE", "1200 EVANS AVE")
        self.both(suite, "HELD", "held_for_reading:designator_not_on_both_sides", org="O-SUITE", site="S-SUITE")  # record names a suite the borrower omits
        self.both(suite.replace("AVE,", "AVE STE 110,"), "FAIL", "unit_differs", org="O-SUITE", site="S-SUITE")  # SPR Therapeutics' case
        self.both(suite.replace("AVE,", "AVE SUITE 500,"), "PASS", org="O-SUITE", site="S-SUITE")

    def test_the_same_quote_passing_on_two_site_records_is_held(self):
        idx = b.Index([dict(site_id=f"S-{n}", org_id="O-ONE", site_name="Plant", city="Akron", state="OH", zip="44305",
                            street_address="1070 Evans Ave", operating_status="active", country="US") for n in "AB"],
                      [dict(org_id="O-ONE", legal_name="Harbor Rubber Products Inc", trade_names="")])
        self.assertEqual(b.judge(self.row("S-A", self.OK, table="sites"), idx)[:2], ("HELD", "held_for_reading:passes_on_two_records"))
        self.assertEqual(b.judge(self.row("O-ONE", self.OK), idx)[:2], ("HELD", "held_for_reading:ppp_not_single_site_ohio_organization"))

    def test_only_size_band_claims_are_read(self):
        for claim in ("address", "existence", "scope", "activity"):
            self.check(self.row("S-ONE", self.OK, table="sites", claim=claim), "UNINSPECTABLE", "ppp_claim_not_size_band")

    def test_organization_must_be_single_site_and_ohio_only(self):
        hold = "held_for_reading:ppp_not_single_site_ohio_organization"
        for oid in ("O-TWO", "O-MI", "O-NONE"):  # two active sites, a held site in Michigan, no active site
            self.check(self.row(oid, self.OK), "HELD", hold)

    def test_other_tables_are_not_read(self):
        self.check(ev("O-ONE", self.SRC, self.OK, claim="size_band", table="equipment", cls="government_filing"), "UNINSPECTABLE", "other_table")

    def test_the_2026_11_16_row_format_has_no_quote_and_stays_held(self):
        row = ev("O-ONE", "https://data.sba.gov/sites/default/files/distribution/SBA-OCA-2022-07-001/public_150k_plus_240930.csv (SBA PPP LoanNumber 8921367107)",
                 None, claim="size_band", table="organizations", cls="government_filing")
        row["claim_detail"] = 'employee_band_ohio=10-49; SBA PPP BorrowerName="HARBOR RUBBER PRODUCTS INC"; JobsReported="24"'
        self.check(row, "UNINSPECTABLE", "no_quote")


class SamExtractRoute(unittest.TestCase):
    """SAM.gov public extract rows (SCHEMA §4.13): a site's address or existence. Synthetic only. Judged as CI judges an added row, with
    the strict filing checks on. Planted defects must not PASS; a correct row must."""
    SRC = "SAM.gov public extract 2026-11-01, UEI ABCDEF123456, last updated 2025-12-24 (raw/sam/2026-11-22-archive-snapshot/raw/f.dat@7)"
    OK = "legal_name: HARBOR RUBBER PRODUCTS INC.; physical_address: 1070 EVANS AVE, AKRON, OH 44305; sam_extract_code: A; evs_source: E&Y"

    @classmethod
    def setUpClass(cls):
        def site(sid, oid, street, name="Plant"):
            return dict(site_id=sid, org_id=oid, site_name=name, city="Akron", state="OH", zip="44305", street_address=street,
                        operating_status="active", country="US")
        cls.idx = b.Index([site("S-ONE", "O-ONE", "1070 Evans Ave"), site("S-LABEL", "O-ONE", "1400 Evans Ave", "Kestrel Molding"),
                           site("S-SUB", "O-SUB", "1500 Evans Ave"),
                           site("S-A", "O-TWIN", "1600 Evans Ave"), site("S-B", "O-TWIN", "1600 Evans Ave")],
                          [dict(org_id="O-ONE", legal_name="Harbor Rubber Products", trade_names="Harbor MSE"),
                           dict(org_id="O-TWIN", legal_name="Twin Tire", trade_names=""),
                           dict(org_id="O-SUB", legal_name="Tamarack Tire", trade_names="", ultimate_parent_name="Kestrel Holdings")])

    def verdict(self, quote=None, rid="S-ONE", src=None, claim="address", table="sites", cls="government_filing", **cells):
        src = src or self.SRC
        row = dict(ev(rid, src, "", claim=claim, table=table, cls=cls), notes="", address_role="physical" if claim == "address" else "",
                   claim_detail=f"SAM.gov physical address; quote: {quote or self.OK}",
                   observed_date=src.partition("last updated ")[2][:10]) | cells
        out, = b.judge_all([row], self.idx, strict_as_of=b.date(2026, 12, 23))
        return out["verdict"], out["reason"]

    def test_correct_rows_pass(self):
        for claim in ("address", "existence"):
            self.assertEqual(self.verdict(claim=claim), ("PASS", ""))
        self.assertEqual(self.verdict(self.OK.replace("RUBBER PRODUCTS INC.", "MSE INC.")), ("PASS", ""))  # a held trade name
        self.assertEqual(self.verdict(src=self.SRC.replace("2025-12-24", "2022-04-04")), ("PASS", ""))

    def test_r_sam_filter(self):  # owner rulings 2026-11-16 and 2026-11-22
        self.assertEqual(self.verdict(self.OK.replace("E&Y", "D&B")), ("FAIL", "sam_dnb_sourced"))
        self.assertEqual(self.verdict(src=self.SRC.replace("2025-12-24", "2022-04-03")), ("FAIL", "sam_updated_before_2022_04_04"))
        for blank in ("—", "0000", "none"):
            self.assertEqual(self.verdict(self.OK.replace("E&Y", blank)), ("HELD", "held_for_reading:sam_evs_source_not_stated"))

    def test_quote_must_state_every_field_once(self):
        for quote in (self.OK.replace("; evs_source: E&Y", ""), self.OK.replace("sam_extract_code: A; ", ""),
                      self.OK.replace("physical_address", "mailing_address"), self.OK + "; phone: 330", self.OK + "; evs_source: E&Y",
                      # Codex, 2026-12-23: each of these passed. Text hidden in a trade name, no legal name, another company's legal name
                      # beside a held trade name, a word the name comparison drops, and a ZIP that is not five digits.
                      self.OK.replace("INC.;", "INC.; dba_name: HARBOR MSE; registration expired; evs_source:D&B;"),
                      self.OK.replace("HARBOR RUBBER PRODUCTS INC.", "; dba_name: HARBOR MSE"),
                      self.OK.replace("HARBOR RUBBER PRODUCTS INC.", "TWIN TIRE; dba_name: HARBOR MSE"),
                      self.OK.replace("INC.", "東京 INC."), self.OK.replace("44305", "44E305"), self.OK.replace(" 44305", "")):
            self.assertEqual(self.verdict(quote), ("UNINSPECTABLE", "sam_quote_fields"), quote)
        self.assertEqual(self.verdict(self.OK.replace("code: A", "code: E")), ("HELD", "held_for_reading:sam_registration_not_active"))

    def test_citation_must_have_every_part(self):
        for src in ("SAM.gov public extract garbage", self.SRC.replace(", UEI ABCDEF123456", ""), self.SRC.replace("123456", "12345"),
                    self.SRC.replace("2025-12-24", "2025-13-24"), self.SRC.replace("2025-12-24", "2026-11-02"),  # after the extract
                    self.SRC.replace("@7", ""), self.SRC.replace("raw/sam/", "raw/osha/"), self.SRC + " extra",
                    self.SRC.replace("raw/sam/", "raw/sam/../osha/"), self.SRC.replace("2026-11-01", "2999-11-01"),
                    self.SRC.split("raw/sam/")[0] + "raw/sam/.@7)", self.SRC.replace("f.dat", "")):
            self.assertEqual(self.verdict(src=src), ("UNINSPECTABLE", "sam_source_ref"), src)
        self.assertEqual(self.verdict(observed_date="2025-12-25"), ("UNINSPECTABLE", "sam_source_ref"))

    def test_no_free_text_beside_the_quote(self):  # it could say D&B or expired while the quote says neither
        for cells in (dict(notes="evs_source: D&B"), dict(notes="registration expired"),
                      dict(claim_detail=f"SAM.gov physical address; evs_source: D&B; quote: {self.OK}"), dict(claim_detail=f"quote: {self.OK}")):
            self.assertEqual(self.verdict(**cells), ("UNINSPECTABLE", "sam_free_text"), cells)

    def test_other_sam_sources_do_not_pass(self):  # the API stays under R-SAM; the second models EVD-005659
        for src in ("SAM.gov Entity Management API, UEI ABCDEF123456", "SAM entity registration via GovTribe (Harbor Rubber Products Inc)"):
            self.assertEqual(self.verdict(src=src), ("UNINSPECTABLE", "unknown_source_family"))

    def test_another_agency_does_not_carry_a_sam_citation(self):  # passed on main before this route, for any claim
        for prefix in ("FMCSA Company Census; ", "USAspending bulk; ", "Ohio EPA "):
            for claim in ("address", "scope"):
                self.assertEqual(self.verdict(self.OK.replace("E&Y", "D&B"), src=prefix + self.SRC, claim=claim),
                                 ("UNINSPECTABLE", "sam_mixed_citation"))

    def test_physical_role_only(self):
        for claim, role in (("address", "mailing"), ("address", ""), ("address", "agent"), ("existence", "mailing")):
            self.assertEqual(self.verdict(claim=claim, address_role=role), ("UNINSPECTABLE", "sam_address_role"))

    def test_the_whole_unit_is_compared(self):
        for held, quoted, want in (("500/A", "500/A", "PASS"), ("500/A", "500/B", "FAIL"), ("500-A", "500-B", "FAIL"),
                                   ("500 A", "500 B", "FAIL"), ("500", "500 B", "FAIL"), ("5", "", "FAIL"), ("", "5", "FAIL")):
            suite = lambda x: f" Suite {x}" if x else ""
            idx = b.Index([dict(self.idx.sites["S-ONE"], street_address="1070 Evans Ave" + suite(held))], list(self.idx.orgs.values()))
            with patch.object(type(self), "idx", idx):
                self.assertEqual(self.verdict(self.OK.replace(" AVE,", " AVE" + suite(quoted).upper() + ","))[0], want, (held, quoted))

    def test_site_address_and_existence_only(self):
        why = "sam_claim_not_site_address_or_existence"
        for claim in ("scope", "activity", "liveness", "size_band", "code"):
            self.assertEqual(self.verdict(claim=claim), ("UNINSPECTABLE", why))
        self.assertEqual(self.verdict(rid="O-ONE", table="organizations"), ("UNINSPECTABLE", why))
        self.assertEqual(self.verdict(cls="registry"), ("UNINSPECTABLE", "sam_source_class"))

    def test_name_street_and_place_still_bind(self):
        for old, new, reason in (("HARBOR RUBBER PRODUCTS INC.", "KESTREL MOLDING LLC", "name_not_held"),
                                 ("1070 EVANS", "1090 EVANS", "street_differs"),
                                 ("AKRON, OH 44305", "CANTON, OH 44305", "strict:b:city_differs"),
                                 ("AKRON, OH 44305", "AKRON, OH 44702", "strict:b:zip_differs")):
            self.assertEqual(self.verdict(self.OK.replace(old, new)), ("FAIL", reason), new)
        label = self.OK.replace("HARBOR RUBBER PRODUCTS INC.", "KESTREL MOLDING").replace("1070", "1400")
        self.assertEqual(self.verdict(label, rid="S-LABEL"), ("FAIL", "strict:c:name_not_an_operator_name"))
        parent = self.OK.replace("HARBOR RUBBER PRODUCTS INC.", "KESTREL HOLDINGS").replace("1070", "1500")
        self.assertEqual(self.verdict(parent, rid="S-SUB"), ("FAIL", "parent_name_lead"))
        twin = self.OK.replace("HARBOR RUBBER PRODUCTS INC.", "TWIN TIRE").replace("1070", "1600")
        self.assertEqual(self.verdict(twin, rid="S-A"), ("HELD", "held_for_reading:passes_on_two_records"))

    def test_judge_sam_is_what_stops_its_defects(self):
        bad = [dict(quote=self.OK.replace("E&Y", "D&B")), dict(quote=self.OK.replace("E&Y", "—")),
               dict(src=self.SRC.replace("2025-12-24", "2022-04-03")), dict(quote=self.OK.replace("code: A", "code: E")),
               dict(claim="scope")]
        self.assertTrue(all(self.verdict(**k)[0] != "PASS" for k in bad))
        with patch.object(b, "judge_sam", lambda ev, rec, quote: None):
            self.assertEqual([self.verdict(**k) for k in bad], [("PASS", "")] * len(bad))


class A2laCertificateRoute(unittest.TestCase):
    """A2LA certificate rows (SCHEMA §4.13): what an accredited lab tests at one site. Synthetic only, judged as CI judges an added row.
    Planted defects must not PASS; a correct row must."""
    SRC = "A2LA certificate 0999.03, scope dated 2026-05-21, valid to 2028-03-31 (raw/lab-finder/2026-12-23-harbor/scope-0999-03.pdf)"
    OK = ("accredited tests; quote: operator: HARBOR RUBBER; address: 1070 Evans Ave., Akron, OH 44305; "
          "field: MECHANICAL; test: Tire Endurance")
    CERT = dict(accreditation_id="L-S-ONE", site_id="S-ONE", accreditor="A2LA", certificate_number="0999.03", scope_date="2026-05-21", valid_to="2028-03-31",
                withdrawn_date="")

    def index(self, certs=None, extra=(), scopes=None, method={}, **cells):
        certs = [dict(self.CERT, site_id=s, accreditation_id="L-" + s) for s in ("S-ONE", "S-SUB", "S-A")] if certs is None else certs
        scopes = [dict(accreditation_id=c["accreditation_id"], method_id="M-1", page="1") for c in certs] if scopes is None else scopes
        full = lambda table, header: [dict.fromkeys(header, "") | r for r in table]

        def site(sid, oid, street, **k):
            return dict(dict(site_id=sid, org_id=oid, site_name="Harbor Rubber - Evans Laboratory", city="Akron", state="OH", zip="44305",
                             street_address=street, operating_status="active", country="US"), **k)
        return b.Index([site("S-ONE", "O-ONE", "1070 Evans Ave", **cells), site("S-SUB", "O-SUB", "1500 Evans Ave"),
                        site("S-A", "O-TWIN", "1600 Evans Ave"), site("S-B", "O-TWIN", "1600 Evans Ave"),
                        *(site(**e) for e in extra)],
                       [dict(org_id="O-ONE", legal_name="Harbor Rubber Products", trade_names="Harbor Rubber"),
                        dict(org_id="O-INC", legal_name="Harbor Rubber Inc", trade_names=""),
                        dict(org_id="O-TWIN", legal_name="Twin Tire", trade_names=""),
                        dict(org_id="O-SUB", legal_name="Tamarack Tire", trade_names="", ultimate_parent_name="Kestrel Holdings")],
                       labs=[*map(full, (certs, scopes, [dict(method_id="M-1", name="Tire Endurance") | method, dict(method_id="M-2", name="Tire Burst")]), b.LAB_HEADERS)])

    def verdict(self, detail=None, src=None, rid="S-ONE", claim="scope", table="sites", cls="registry", idx=None, cells={}, observed_date="2026-12-26"):
        row = dict.fromkeys(b.EVIDENCE_HEADER, "") | dict(ev(rid, src or self.SRC, "", claim=claim, table=table, cls=cls),
                                                          claim_detail=detail or self.OK, observed_date=observed_date) | cells
        with patch.object(b, "date", type("Day", (b.date,), {"today": classmethod(lambda c: b.date(2026, 12, 26))})):
            out, = b.judge_all([row], idx or self.index(), strict_as_of=b.date(2026, 12, 26))
        return out["verdict"], out["reason"]

    def test_correct_rows_pass(self):
        self.assertEqual(self.verdict(), ("PASS", ""))
        self.assertEqual(self.verdict(self.OK.replace("Evans Ave.", "EVANS AVE")), ("PASS", ""))
        self.assertEqual(self.verdict(self.OK.replace("Evans Ave.", "Evans Avenue")), ("HELD", "held_for_reading:a2la_street_not_held_as_printed"))
        self.assertEqual(self.verdict(observed_date="2026-05-21"), ("PASS", ""))

    def test_a_site_scope_only(self):
        for claim in ("address", "existence", "activity", "liveness", "size_band", "code"):
            self.assertEqual(self.verdict(claim=claim), ("UNINSPECTABLE", "a2la_claim_not_site_scope"))
        self.assertEqual(self.verdict(rid="O-ONE", table="organizations"), ("UNINSPECTABLE", "a2la_claim_not_site_scope"))
        for cls in ("government_filing", "directory", "own_site"):
            self.assertEqual(self.verdict(cls=cls), ("UNINSPECTABLE", "a2la_claim_not_site_scope"))

    def test_the_form_is_exact(self):
        for old, new in (("; test: Tire Endurance", ""), ("field: MECHANICAL; ", ""), ("field: MECHANICAL", "field: CALIBRATION"),
                         ("field: MECHANICAL", "field: DIMENSIONAL CALIBRATION"), ("field: MECHANICAL", "field: MECHANICAL - WITHDRAWN"),
                         ("HARBOR RUBBER;", "HARBOR RUBBER; laboratory: another operator;"),
                         ("operator: HARBOR RUBBER; ", ""), ("operator", "customer"), (" 44305", ""), ("Endurance", "Endurance; test: Rubber"),
                         ("Endurance", "Endurance; suspended: yes"), ("Endurance", "Endurance: suspended"), ("HARBOR", "東京"),
                         ("accredited tests; ", ""), ("accredited tests; ", "accredited tests; suspended; ")):
            self.assertIn(old, self.OK)
            self.assertEqual(self.verdict(self.OK.replace(old, new))[0], "UNINSPECTABLE", new)
        for cells in (dict(notes="suspended"), dict(address_role="physical"), {None: ["withdrawn"]}, dict(tier_effect=None), dict(status="withdrawn")):
            self.assertEqual(self.verdict(cells=cells), ("UNINSPECTABLE", "a2la_form"), cells)

    def test_the_citation_has_every_part(self):
        for old, new in (("0999.03", "999.03"), (", scope dated 2026-05-21", ""), (", valid to 2028-03-31", ""), (".pdf)", ".pdf) extra"),
                         ("raw/lab-finder/", "raw/osha/"), ("2026-12-23-harbor/", "../"), (" (raw/lab-finder/2026-12-23-harbor/scope-0999-03.pdf)", "")):
            self.assertIn(old, self.SRC)
            self.assertEqual(self.verdict(src=self.SRC.replace(old, new)), ("UNINSPECTABLE", "a2la_form"), new)

    def test_dates(self):
        for src, day in ((self.SRC.replace("2026-05-21", "2026-13-21"), "2026-12-26"), (self.SRC.replace("2028-03-31", "2028-02-31"), "2026-12-26"),
                         (self.SRC, "2026-05-20"), (self.SRC, "2026-12-27"), (self.SRC, "")):
            self.assertEqual(self.verdict(src=src, observed_date=day), ("UNINSPECTABLE", "a2la_dates"), (src, day))
        self.assertEqual(self.verdict(src=self.SRC.replace("2028-03-31", "2026-12-25")), ("FAIL", "a2la_expired_when_read"))
        old = self.SRC.replace("2026-05-21", "2016-05-21")
        self.assertEqual(self.verdict(src=old, idx=self.index([dict(self.CERT, scope_date="2016-05-21")])), ("FAIL", "strict:e:older_than_10y"))

    def test_the_accreditation_table_must_agree(self):
        why = ("HELD", "held_for_reading:a2la_no_matching_accreditation")
        for change in (dict(site_id="S-SUB"), dict(accreditor="ANAB"), dict(certificate_number="0999.01"), dict(scope_date="2026-05-22"),
                       dict(valid_to="2028-03-30"), dict(withdrawn_date="2026-12-01"), dict(withdrawn_date=None), {None: ["withdrawn"]}, dict(status="withdrawn")):
            self.assertEqual(self.verdict(idx=self.index([self.CERT | change])), why, change)
        self.assertEqual(self.verdict(idx=self.index([])), why)
        self.assertEqual(self.verdict(idx=self.index(scopes=[])), why)
        self.assertEqual(self.verdict(idx=self.index(scopes=[dict(accreditation_id="L-S-ONE", method_id="M-1", status="withdrawn")])), why)
        self.assertEqual(self.verdict(idx=self.index(method=dict(status="withdrawn"))), why)
        for table, header in zip(("lab_accreditations", "accreditation_scope_methods", "test_methods"), b.LAB_HEADERS):
            with open(Path(__file__).resolve().parent.parent / "data" / f"{table}.csv", encoding="utf-8") as f:
                self.assertEqual(f.readline().strip().split(","), list(header))
        self.assertEqual(self.verdict(idx=self.index(scopes=[dict(accreditation_id="L-S-ONE", method_id="M-2", page="1")])), why)
        for test in ("No tests accredited", "Tire Endurance (NOT ACCREDITED)", "Tire Endurance, call 330 555 0100", "Tire Burst"):
            self.assertEqual(self.verdict(self.OK.replace("Tire Endurance", test)), why, test)

    def test_name_street_and_place_still_bind(self):
        name = ("HELD", "held_for_reading:a2la_operator_not_held_as_printed")
        for old, new, want in (("HARBOR RUBBER;", "KESTREL MOLDING;", name), ("HARBOR RUBBER;", "HARBOR RUBBER INC;", name),
                               ("HARBOR RUBBER;", "Evans Laboratory;", name),
                               ("1070 Evans", "1090 Evans", ("FAIL", "street_differs")), ("Evans Ave.,", "Evans Ave. Suite 5,", ("FAIL", "street_differs")),
                               ("Akron,", "Canton,", ("FAIL", "strict:b:city_differs")), ("44305", "44702", ("FAIL", "strict:b:zip_differs"))):
            self.assertIn(old, self.OK)
            self.assertEqual(self.verdict(self.OK.replace(old, new)), want, new)
        parent = self.OK.replace("HARBOR RUBBER", "KESTREL HOLDINGS").replace("1070", "1500")
        self.assertEqual(self.verdict(parent, rid="S-SUB"), name)
        self.assertNotEqual(self.verdict(idx=self.index(street_address=""))[0], "PASS")

    def test_the_street_must_be_held_as_printed(self):  # "Bay AV" and "Bay AVE" are two units
        for held, quoted, want in (("Bay AVE", "Bay AV", "HELD"), ("Bay AVE", "Bay AVE", "PASS"), ("North", "N", "HELD"), ("Suite 5", "Suite 6", "FAIL")):
            for street in ("St", "Way", "Pike", "Loop"):
                idx = self.index(street_address=f"1070 Evans {street} {held}")
                self.assertEqual(self.verdict(self.OK.replace("Evans Ave.", f"Evans {street} {quoted}"), idx=idx)[0], want, (street, held, quoted))

    def test_the_zip_must_be_read_on_both_sides(self):
        why = ("HELD", "held_for_reading:a2la_zip_not_read")
        for held, quoted in (("", "44305"), ("44E305", "44305"), ("00000", "00000"), ("44305", "00000")):
            self.assertEqual(self.verdict(self.OK.replace("44305", quoted), idx=self.index(zip=held)), why, (held, quoted))

    def test_another_site_at_the_street_is_held(self):  # whoever runs it, with or without a certificate of its own
        why = ("HELD", "held_for_reading:a2la_another_site_at_the_street")
        self.assertEqual(self.verdict(self.OK.replace("HARBOR RUBBER", "TWIN TIRE").replace("1070", "1600"), rid="S-A"), why)
        for cells in (dict(oid="O-INC"), dict(oid="O-SUB"), dict(oid="O-SUB", zip="")):
            self.assertEqual(self.verdict(idx=self.index(extra=[dict(sid="S-NEW", street="1070 Evans Ave Suite 2", **cells)])), why, cells)
        self.assertEqual(self.verdict(idx=self.index(extra=[dict(sid="S-NEW", oid="O-SUB", street="1070 Evans Ave", zip="45202")])), ("PASS", ""))

    def test_another_name_does_not_carry_an_a2la_citation(self):
        for prefix in ("FMCSA Company Census; ", "USAspending bulk; ", "Ohio EPA ", "FMCSA Company Census, source_"):
            self.assertEqual(self.verdict(src=prefix + self.SRC), ("UNINSPECTABLE", "a2la_mixed_citation"))
        variant = dict(ev("O-ONE", "OSHA inspection 123456; " + self.SRC, "", claim="existence", table="organizations", cls="government_filing"),
                       claim_detail="trade_names + Harbor Works (OSHA filing name); quote: HARBOR WORKS, 1070 Evans Ave, Akron, OH 44305")
        self.assertEqual(b.filing_variant_result(variant, self.index(), self.index(), {}, {("O-ONE", "Harbor Works (OSHA filing name)")}),
                         ("FAIL", "filing_variant_claim_or_agency"))
        self.assertEqual(self.verdict(src="ANAB " + self.SRC[5:]), ("UNINSPECTABLE", "unknown_source_family"))
        for words in ("A2LA testing certificate 0999.03", "A2LA accreditation certificate 0999.03", "source_a2la 0999.03", "A2LAcertificate 0999.03",
                      "American Association for Laboratory Accreditation certificate 0999.03", "certificate 0999.03 (raw/lab-finder/x/scope.pdf)"):
            for agency in ("FMCSA Company Census", "USAspending bulk", "SAM.gov public extract 2026-11-01, UEI FQP4SFFNHFE5"):
                self.assertEqual(self.verdict(src=f"{agency}; {words} (raw/echo/x/y.csv@7)"), ("UNINSPECTABLE", "a2la_mixed_citation"), (agency, words))
            self.assertEqual(b.filing_variant_result(dict(variant, source_ref=f"OSHA inspection 123456; {words}"), self.index(), self.index(), {},
                                                     {("O-ONE", "Harbor Works (OSHA filing name)")}), ("FAIL", "filing_variant_claim_or_agency"))
        for uei in ("FGA2LA1234AB", "FGA2LACERTAB"):   # letters inside an identifier name no accreditor
            self.assertFalse(b.names_a2la(f"SAM.gov public extract 2026-11-01, UEI {uei}, last updated 2025-12-24 (raw/sam/x/y.dat@7)"))

    def test_judge_a2la_is_what_stops_its_defects(self):
        bad = [dict(claim="existence"), dict(cells=dict(notes="suspended")), dict(observed_date="2026-05-20"),
               dict(src=self.SRC.replace("2028-03-31", "2026-12-25")), dict(idx=self.index([])),
               dict(detail=self.OK.replace("MECHANICAL", "CALIBRATION")), dict(detail=self.OK.replace("Tire Endurance", "No tests accredited")),
               dict(idx=self.index(extra=[dict(sid="S-NEW", oid="O-SUB", street="1070 Evans Ave", site_name="Tamarack")])), dict(idx=self.index(zip=""))]
        self.assertTrue(all(self.verdict(**k)[0] != "PASS" for k in bad))
        with patch.object(b, "judge_a2la", lambda ev, rec, idx: None):
            self.assertEqual([self.verdict(**k) for k in bad], [("PASS", "")] * len(bad))


class ItaCompanyRoute(unittest.TestCase):
    """OSHA Form 300A size rows that bind on company_name (SCHEMA §4.13, v1.24.4). Invented names. Each test plants one defect."""
    REF = "OSHA ITA Form 300A CY2025; ITA record id 3128984; filing year 2025; raw/osha/snap/raw/ita/ITA_2025.csv!@333696"
    ADDR = "88 Quillfeather Ave, Akron, OH 44305"
    ORGS = [dict(org_id="O-ONE", legal_name="Harbor Rubber Products, Inc.", trade_names="Lakeside Rubber Works", ultimate_parent_name="Pinecrest Group Inc"),
            dict(org_id="O-TWO", legal_name="Kestrel Molding LLC", trade_names="Kestrel")]

    @staticmethod
    def site(sid="S-ONE", oid="O-ONE", name="Harbor Rubber - Evans Works", **cells):
        return dict(dict(site_id=sid, org_id=oid, site_name=name, city="Akron", state="OH", zip="44305",
                         street_address="88 Quillfeather Avenue", operating_status="active", country="US"), **cells)

    def verdict(self, company="Harbor Rubber Products Inc", plant="Clearwater", addr=None, ref=None, detail=None, sites=None, year="2025", table="sites",
                rid="S-ONE", claim="size_band", cls="government_filing", observed=None, as_of=(2026, 12, 24)):
        row = ev(rid, (ref or self.REF).replace("2025", year), "q", claim=claim, table=table, cls=cls)
        row.update(observed_date=observed or f"{year}-12-31", claim_detail=detail or f"employee_band_site=50-99; OSHA ITA Form 300A, filing year {year}; "
                   f"quote: company_name: {company}; establishment_name: {plant}; address: {addr or self.ADDR}")
        out, = b.judge_all([row], b.Index(sites or [self.site()], self.ORGS), strict_as_of=b.date(*as_of))
        return out["verdict"], out["reason"]

    def test_company_field_binds_a_plant_label(self):
        for company in ("Harbor Rubber Products Inc", "HARBOR RUBBER PRODUCTS, INC.", "Lakeside Rubber Works"):
            self.assertEqual(self.verdict(company), ("PASS", ""), company)
        for path in ("raw/osha/snap/ITA_Data_CY2025.zip!ITA Data CY 2025.csv@92065", "raw/osha/snap/raw/ita/ITA_2025.csv!@7"):  # as OSHA names them
            self.assertEqual(self.verdict(ref=self.REF.partition("raw/")[0] + path), ("PASS", ""), path)
        for plant in ("Harbor Rubber Products Inc", "Harbor Rubber Products Co., Inc. - Evans", "Lakeside Rubber Works 2", "Akron Plant 2", "Evans Atlanta"):
            self.assertEqual(self.verdict(plant=plant), ("PASS", ""), plant)

    def test_company_must_be_the_operators_own_name(self):
        self.assertEqual(self.verdict("Kestrel Molding LLC", "Harbor Rubber Products Inc"), ("FAIL", "name_not_held"))  # a held name in the plant field only
        self.assertEqual(self.verdict("Pinecrest Group Inc"), ("FAIL", "parent_name_lead"))
        self.assertEqual(self.verdict("Harbor Rubber Products Holdings Inc"), ("FAIL", "name_not_held"))
        self.assertEqual(self.verdict("Evans Works"), ("FAIL", "name_not_held"))  # a site label is not the operator

    def test_plant_field_naming_another_company_is_held(self):
        for plant in ("Kestrel", "Kestrel Molding LLC", "Sundry Staffing Inc.", "Sundry Company", "Sundry Support Services LLC Job #34325", "Sundry LLC - Harbor", "Sundry L.L.C.",
                      "Sundry Mills L.P.", "Sundry Inc - Akron", "Sundry GmbH", "Sundry PLC", "Sundry Limited Akron", "Sundry Corp Akron", "Sundry at Harbor Rubber", "Sundry Staffing",
                      "Pinecrest Group", "Pinecrest Group Akron", "Harbor Freight Tools Inc", "Harbor Rubber Productsmith Inc", "Kestrel Akron", "Kestrel - Harbor Rubber",
                      "Harbor Rubber Products Inc / Sundry Molding LLC", "Sundry On-Site Harbor", "Sundry_Job_1", "Harbor Rubber Products Inc Evans Company",
                      *(f"Sundry {form} Akron" for form in ("Inc", "Incorporated", "LLC", "L L C", "PLLC", "Corp", "Corporation", "Co", "Company", "Ltd", "Limited", "LP", "LLP", "PLC", "GmbH", "S.A.",
                                                            "AG", "B.V.", "AB", "KG")),
                      *(f"Sundry {sign} Harbor" for sign in ("%", "@", "c/o", "at", "for", "job", "project", "staffing", "personnel", "labor", "temp", "temps", "temporary", "contract", "contractor",
                                                             "subcontractor", "on site", "onsite", "logistics", "security", "scaffolding"))):
            self.assertEqual(self.verdict(plant=plant), ("HELD", "held_for_reading:ita_establishment_names_another_company"), plant)
        with mock.patch.object(self, "ORGS", [dict(self.ORGS[0], legal_name="Harbor Contract Molding Inc")]):  # a sign inside the operator's own name
            self.assertEqual(self.verdict("Harbor Contract Molding Inc", "Harbor Contract Molding"), ("PASS", ""))
        with mock.patch.object(self, "ORGS", [self.ORGS[0], dict(self.ORGS[1], trade_names="Lakeside Rubber Works Mills")]):  # the longer name decides
            self.assertEqual(self.verdict(plant="Lakeside Rubber Works Mills 2")[0], "HELD")
            self.assertEqual(self.verdict(plant="Lakeside Rubber Works 2")[0], "PASS")
        shared = [dict(self.ORGS[0], trade_names="Lakeside Rubber Works; Pinecrest"), dict(self.ORGS[1], trade_names="Kestrel; Lakeside Rubber Works")]
        shared[0]["ultimate_parent_name"] = "Pinecrest, Inc."
        with mock.patch.object(self, "ORGS", shared):  # a name the operator and another firm, or its parent, both hold
            for plant in ("Lakeside Rubber Works", "Lakeside Rubber Works 2", "Pinecrest", "Pinecrest Akron"):
                self.assertEqual(self.verdict(plant=plant), ("HELD", "held_for_reading:ita_establishment_names_another_company"), plant)
            for plant in ("Harbor Rubber Products Inc", "Clearwater"):
                self.assertEqual(self.verdict(plant=plant), ("PASS", ""), plant)
        for cells, verdict in ((dict(status="merged", successor_org_id="O-ONE"), "PASS"), (dict(status="merged", successor_org_id="O-TWO"), "HELD"), (dict(status="acquired", successor_org_id="O-ONE"), "HELD")):
            with mock.patch.object(self, "ORGS", [*self.ORGS, dict(self.ORGS[0], org_id="O-DUP", **cells)]):  # a duplicate record merged into the operator
                self.assertEqual(self.verdict(plant="Harbor Rubber Products Inc Evans")[0], verdict, cells)
        dup = dict(org_id="O-DUP", legal_name="Kestrel Akron", trade_names="", status="merged", successor_org_id="O-ONE")
        with mock.patch.object(self, "ORGS", [*self.ORGS, dup]):  # the duplicate's longer name does not hide the other company's shorter one
            self.assertEqual(self.verdict(plant="Kestrel Akron")[0], "HELD")
        for plant in ("-", "#1", "\u5de5\u5834", "12", "\u5de5\u5834 A", "K\u0435strel", "Clearwater\nclosed"):
            self.assertEqual(self.verdict(plant=plant), ("HELD", "held_for_reading:ita_establishment_not_read"), plant)

    def test_place_must_match(self):
        for addr, why in (("90 Quillfeather Ave, Akron, OH 44305", "street_differs"), ("88 Quillfeather Ave, Akron, OH 44306", "ita_company_zip_differs"),
                          ("88 Quillfeather Ave, Barberton, OH 44305", "ita_company_city_differs"), ("88 Quillfeather Ave, Akron, PA 44305", "state_differs")):
            verdict, reason = self.verdict(addr=addr)
            self.assertEqual((verdict, why in reason), ("FAIL", True), f"{addr}: {reason}")
        for addr in ("88 Quillfeather Ave, Akron, OH", "88 Quillfeather Ave, Akron, OH 44305-1234", "88 Quillfeather Ave, Akron, OH, 44305"):
            self.assertEqual(self.verdict(addr=addr), ("UNINSPECTABLE", "ita_company_form"), addr)
        self.assertEqual(self.verdict(addr="88 Quillfeather Ave Suite 5, Akron, OH 44305"), ("HELD", "held_for_reading:designator_not_on_both_sides"))
        self.assertEqual(self.verdict(sites=[self.site(), self.site("S-TWO")]), ("HELD", "held_for_reading:passes_on_two_records"))

    def test_only_a_site_size_in_the_one_form(self):
        self.assertEqual(self.verdict(claim="parent"), ("HELD", "ita_move_needs_base"))  # a plant that changes company (ItaMoveRoute)
        for kw in (dict(claim="activity"), dict(cls="registry"), dict(table="organizations", rid="O-ONE"),
                   dict(table="organizations", rid="O-ONE", claim="address"), dict(claim="existence", cls="registry")):
            self.assertEqual(self.verdict(**kw), ("UNINSPECTABLE", "ita_company_claim_not_admitted"), kw)
        for claim in ("existence", "address", "code", "liveness", "scope"):  # a new plant's rows wait for the base revision (ItaEntryRoute)
            self.assertEqual(self.verdict(claim=claim), ("HELD", "ita_entry_needs_base"), claim)
        good = "employee_band_site=50-99; OSHA ITA Form 300A, filing year 2025; quote: company_name: Harbor Rubber Products Inc; "
        for detail in (good + f"address: {self.ADDR}", good + f"establishment_name: A; address: {self.ADDR}; county: Summit",
                       good + f"establishment_name: A; establishment_name: B; address: {self.ADDR}", good.replace("2025", "2024") + f"establishment_name: A; address: {self.ADDR}",
                       good.replace("; quote", "; moved in May; quote") + f"establishment_name: A; address: {self.ADDR}",
                       good.replace("employee_band_site", "employee_band_global") + f"establishment_name: A; address: {self.ADDR}",
                       good.replace("Harbor Rubber", "Harbor: Rubber") + f"establishment_name: A; address: {self.ADDR}", good + f"establishment_name: A: closed; address: {self.ADDR}", good + "establishment_name: A; address: 88 Quillfeather Ave: rear, Akron, OH 44305",
                       *(good.replace("50-99", band) + f"establishment_name: A; address: {self.ADDR}" for band in ("banana", "unknown", "5000+ people", "50-99 but closed in May"))):
            self.assertEqual(self.verdict(detail=detail), ("UNINSPECTABLE", "ita_company_form"), detail)
        for ref in (self.REF.replace("filing year 2025", "filing year 2024"), self.REF.partition("; raw/")[0], self.REF.replace("ITA record id 3128984; ", ""),
                    self.REF.replace("ITA_2025", "ITA_2019"), self.REF.replace("raw/osha", "raw/epa"), self.REF.replace("ITA_2025.csv!", "2025 this row is about another firm"),
                    self.REF.replace("!@", "! the plant closed in May @"), self.REF.replace(".csv!@", ".zip!the plant closed in May@"), self.REF.replace("@333696", "@0"), self.REF.replace("3128984", "1")):
            self.assertEqual(self.verdict(ref=ref), ("UNINSPECTABLE", "ita_company_form"), ref)
        self.assertEqual(self.verdict(observed="2026-12-24"), ("UNINSPECTABLE", "ita_company_form"))

    def test_the_file_named_must_be_the_filing_years(self):
        head = self.REF.partition("raw/")[0] + "raw/osha/snap-2025/"
        for path in ("ITA_2024.csv!@7", "raw/ita/ITA_300A_Summary_Data_2024_through_12-31-2025.csv!@7", "ITA_2024.zip!ITA 2025.csv@7", "ITA_2025.zip!ITA 2024.csv@7", "summary.csv!@7"):
            self.assertEqual(self.verdict(ref=head + path), ("UNINSPECTABLE", "ita_company_form"), path)
        for path in ("ITA_300A_Summary_Data_2025_through_08-31-2026.csv!@7", "ITA_2025.zip!summary.csv@7", "summary.zip!ITA 2025.csv@7"):
            self.assertEqual(self.verdict(ref=head + path), ("PASS", ""), path)

    def test_cut_fields_and_old_filings(self):
        long = "Harbor Rubber Products of Ohio and the Lakes Region and the Rivers and Hills of Summit"
        for year, width in (("2021", 42), ("2024", 74)):
            with mock.patch.object(self, "ORGS", [dict(self.ORGS[0], legal_name=long[:width], trade_names=long[:width - 1]), self.ORGS[1]]):
                self.assertEqual(self.verdict(long[:width], year=year), ("HELD", "held_for_reading:ita_field_may_be_cut"))
                self.assertEqual(self.verdict(long[:width - 1], year=year), ("PASS", ""))
                self.assertEqual(self.verdict(long[:width], year="2022"), ("PASS", ""))
        self.assertEqual(self.verdict(plant="Clearwater " * 4 + "A", year="2021"), ("HELD", "held_for_reading:ita_field_may_be_cut"))
        street = [self.site(street_address="8800 Old Quillfeather Avenue")]
        self.assertEqual(self.verdict(addr="8800 Old Quillfeather Avenue, Akron, OH 44305", sites=street, year="2021"), ("HELD", "held_for_reading:ita_field_may_be_cut"))
        self.assertEqual(self.verdict(year="2021"), ("PASS", ""))
        self.assertEqual(self.verdict(year="2016"), ("PASS", ""))
        self.assertEqual(self.verdict(year="2016", as_of=(2027, 1, 1)), ("FAIL", "strict:e:older_than_10y"))

    def test_other_form_300a_rows_read_as_before(self):
        plain = f"employee_band_site=50-99; OSHA ITA Form 300A, filing year 2025; quote: Harbor Rubber Products Inc, {self.ADDR}"
        self.assertEqual(self.verdict(detail=plain), ("PASS", ""))
        self.assertEqual(self.verdict(detail=plain.replace("Harbor Rubber Products Inc", "Clearwater")), ("FAIL", "name_not_held"))


class ItaMoveRoute(unittest.TestCase):
    """A held plant goes to the company that filed for it three years in a row (SCHEMA §4.13, v1.24.14; owner ruling 2026-12-28). Invented names.
    gate() is what the PR gate does: judge_all on the head, then the base pass. Each test plants one defect."""
    NEW = dict(org_id="O-ONE", legal_name="Harbor Rubber Products, Inc.", trade_names="Lakeside Rubber Works", ultimate_parent_name="Pinecrest Group Inc")
    OLD = dict(org_id="O-TWO", legal_name="Kestrel Molding LLC", trade_names="Kestrel")
    BOUND, SHORT = ("PASS", "ita_move_bound"), ("HELD", "ita_move_needs_three_filings")

    @staticmethod
    def filing(year, company="Harbor Rubber Products Inc", plant="Clearwater", addr=ItaCompanyRoute.ADDR, org="O-ONE", record=None, detail=None, **cells):
        row = ev("S-ONE", f"OSHA ITA Form 300A CY{year}; ITA record id {record or year * 100}; filing year {year}; raw/osha/snap/raw/ita/ITA_{year}.csv!@{year + 7}", "q",
                 claim="parent", table="sites", cls="government_filing")
        row.update(evidence_id=f"EVD-{year}-{record}", observed_date=f"{year}-12-31", tier_effect="supports_B", address_role="", notes="",
                   claim_detail=detail or f"org_id {org}; OSHA ITA Form 300A, filing year {year}; quote: company_name: {company}; establishment_name: {plant}; address: {addr}")
        return dict(row, **cells)

    def gate(self, filings=None, site=None, base_site=None, orgs=None, base_orgs=None, base_evs=(), more=(), as_of=(2026, 12, 28)):
        """The set of (verdict, reason) over the rows."""
        orgs = orgs or [self.NEW, self.OLD]
        held = ItaCompanyRoute.site(oid="O-TWO", verification_tier="B", **(base_site or {}))
        now = dict(ItaCompanyRoute.site(verification_tier="B"), **(site or {}))
        base, idx = b.Index([held], base_orgs or orgs), b.Index([now, *more], orgs)
        rows = [self.filing(y) for y in (2023, 2024, 2025)] if filings is None else filings
        results = b.judge_all(rows, idx, strict_as_of=b.date(*as_of))
        b.check_address_routes(results, {r["evidence_id"]: r for r in rows}, idx, base, base_evs, None, [*base_evs, *rows], as_of=b.date(*as_of))
        return {(r["verdict"], r["reason"]) for r in results}

    def years(self, *years, **kw):
        return self.gate([self.filing(y, record=n + 10) for n, y in enumerate(years)], **kw)

    def each(self, **cells):  # the same defect in all three rows
        return self.gate([self.filing(y, **cells) for y in (2023, 2024, 2025)])

    def test_three_filings_in_a_row_move_a_plant(self):
        self.assertEqual(self.gate(), {self.BOUND})
        self.assertEqual(self.each(company="Lakeside Rubber Works"), {self.BOUND})
        self.assertEqual(self.each(plant="Harbor Rubber Products, Inc. (Akron)"), {self.BOUND})
        self.assertEqual(self.gate(as_of=(2027, 8, 31)), {self.BOUND})  # last year's filings are not out yet

    def test_a_company_whose_legal_form_stays_in_its_name(self):  # "LP" is part of the name as matched, so the plant field names the operator and not another firm
        new = dict(self.NEW, legal_name="Harbor Rubber Solutions, LP", trade_names="")
        rows = lambda plant: [self.filing(y, company="Harbor Rubber Solutions, LP", plant=plant) for y in (2023, 2024, 2025)]
        self.assertEqual(self.gate(rows("Harbor Rubber Solutions, LP (Akron)"), orgs=[new, self.OLD]), {self.BOUND})
        for plant in ("Harbor Solutions, LP (Akron)", "Harbor Rubber Solutions Holdings, LP", "Harbor Rubber Solutions, LP / Sundry LLC", "Harbor Rubber Solutions LLC"):
            self.assertEqual(self.gate(rows(plant), orgs=[new, self.OLD]), {("HELD", "held_for_reading:ita_establishment_names_another_company")}, plant)

    def test_fewer_older_or_broken_years_are_held(self):
        for years in ((2025,), (2024, 2025), (2022, 2024, 2025), (2022, 2023, 2025), (2025, 2025, 2024), (2024, 2024, 2025), (2023, 2024, 2025, 2025), (2022, 2023, 2024), (2019, 2020, 2021)):
            self.assertEqual(self.years(*years), {self.SHORT}, years)
        self.assertEqual(self.gate(as_of=(2027, 9, 1)), {self.SHORT})  # by then the newer year is out
        self.assertFalse(b.ita_move_years([(2023, "11"), (2024, "12"), (2025, "13")], b.date(2025, 12, 28)))  # a year that has not ended
        self.assertEqual(self.each(record=2909204), {self.SHORT})  # one filing under three years
        rows = [self.filing(2023, company="Kestrel Molding LLC"), self.filing(2024), self.filing(2025)]  # one year names the company we list now
        self.assertEqual(self.gate(rows), {("FAIL", "name_not_held"), self.SHORT})

    def test_no_single_record_moves_a_plant(self):
        row = self.filing(2025, detail=f"org_id O-ONE; quote: Harbor Rubber Products Inc, {ItaCompanyRoute.ADDR}")
        for cells in ({}, dict(source_ref="OSHA inspection 12345678 opened 2025-07-01", observed_date="2025-07-01")):  # the older row form, and another OSHA source
            for kw in ({}, dict(base_orgs=[self.OLD])):
                self.assertEqual(self.gate([dict(row, **cells)], **kw), {("HELD", "moved_plant_needs_its_page_or_three_filings")}, cells)
            self.assertEqual(self.gate([dict(row, **cells)], base_site=dict(org_id="O-ONE")), {("PASS", "")}, cells)  # a plant that stays reads as before

    def test_taking_a_name_away_hides_no_conflict(self):
        rows = [self.filing(y, plant="Kestrel Akron") for y in (2023, 2024, 2025)]
        for after in (dict(self.OLD, trade_names=""), dict(self.OLD, legal_name="Evans Works", trade_names="")):
            self.assertEqual(self.gate(rows, orgs=[self.NEW, after], base_orgs=[self.NEW, self.OLD]), {("HELD", "held_for_reading:ita_establishment_names_another_company")})

    def test_the_filing_must_name_the_new_company_at_the_held_address(self):
        for cells, want in (
            (dict(company="Kestrel Molding LLC"), ("FAIL", "name_not_held")), (dict(company="Pinecrest Group Inc"), ("FAIL", "parent_name_lead")),
            (dict(plant="Kestrel Akron"), ("HELD", "held_for_reading:ita_establishment_names_another_company")),
            (dict(org="O-TWO"), ("FAIL", "ita_move_names_another_company_id")), (dict(tier_effect="supports_A"), ("FAIL", "ita_move_tier_effect_or_address_role")),
            (dict(address_role="physical"), ("FAIL", "ita_move_tier_effect_or_address_role")), (dict(notes="Sold in 2021."), ("UNINSPECTABLE", "ita_move_notes")),
            (dict(material="x"), ("UNINSPECTABLE", "ita_move_row_width")), (dict(source_class="registry"), ("UNINSPECTABLE", "ita_company_claim_not_admitted"))):
            self.assertEqual(self.each(**cells), {want}, cells)
        for addr in ("90 Quillfeather Ave, Akron, OH 44305", "88 Quillfeather Ave, Akron, OH 44306", "88 Quillfeather Ave, Barberton, OH 44305"):
            self.assertEqual({v for v, _ in self.each(addr=addr)}, {"FAIL"}, addr)

    def test_a_move_never_swaps_one_plant_for_another(self):
        for cells in (dict(street_address="5 Elm St"), dict(street_address=""), dict(street_address="88 Quillfeather Ave Suite 2"), dict(city="Barberton"), dict(zip="44306"), dict(zip="")):
            self.assertEqual(self.gate(base_site=cells), {("HELD", "ita_move_address_differs")}, cells)
        for oid in ("O-ONE", "O-TWO"):  # a second record at the street, of either company
            self.assertEqual(self.gate(more=[ItaCompanyRoute.site("S-TWO", oid)]), {("HELD", "ita_move_address_already_held")}, oid)

    def test_the_company_and_its_name_were_held_before(self):
        self.assertEqual(self.gate(base_orgs=[self.OLD]), {("HELD", "ita_move_company_not_held")})
        self.assertEqual(self.gate(base_orgs=[dict(self.NEW, legal_name="Evans Works"), self.OLD]), {("HELD", "ita_move_name_not_held_before")})
        both = dict(self.OLD, trade_names="Harbor Rubber Products")  # the company it leaves holds the name too, before the change or after it
        self.assertEqual(self.gate(base_orgs=[self.NEW, both]), {("HELD", "ita_move_name_held_by_another_company")})
        self.assertEqual(self.gate(orgs=[self.NEW, both], base_orgs=[self.NEW, self.OLD]), {("HELD", "ita_move_name_held_by_another_company")})

    def test_only_an_active_plant_that_changes_company(self):
        self.assertEqual(self.gate(base_site=dict(org_id="O-ONE")), {("HELD", "ita_move_plant_keeps_its_company")})
        self.assertEqual(self.gate(site=dict(operating_status="closed")), {("HELD", "ita_move_plant_not_active_in_us")})

    def test_a_filing_cited_for_another_record_is_held(self):
        cited = self.filing(2024, record_id="S-OLD")
        self.assertEqual(self.gate(base_evs=[dict(cited, evidence_id="EVD-OLD")]), {("HELD", "ita_move_filing_cited_for_another_record"), self.SHORT})
        self.assertEqual(self.gate(base_evs=[dict(cited, evidence_id="EVD-OLD", record_id="S-ONE", claim_type="size_band")]), {self.BOUND})  # the plant's own older row


class ItaEntryRoute(unittest.TestCase):
    """New plants and new companies on an OSHA Form 300A filing (SCHEMA §4.13, v1.24.6; owner rulings 2026-12-25). Invented names. gate() is what
    the PR gate does: judge_all on the head, then the base pass. Each test plants one defect."""
    REF, ADDR = ItaCompanyRoute.REF, "88 Quillfeather Ave, Erie, PA 16501"
    HELD = dict(org_id="O-HELD", legal_name="Harbor Rubber Products, Inc.", trade_names="Lakeside Rubber Works", ultimate_parent_name="Pinecrest Group Inc", verification_tier="A", hq_city="Akron", hq_state="OH")
    OTHER = dict(org_id="O-OTHER", legal_name="Kestrel Molding LLC", trade_names="Kestrel")
    NEW = dict(org_id="O-NEW", legal_name="Alder Composites Inc", trade_names="Alder Composites", verification_tier="C", hq_city="", hq_state="", hq_county="", hq_country="", hq_in_scope="", naics_primary="326199")
    TEXT = dict(existence="plant at this street", address="physical site street", code="naics_primary 326199", liveness="in operation during 2025", scope="NAICS 326199 as filed, no capability inference", activity="people worked at this plant in 2025", parent="held company")
    CLAIMS = ("existence", "address", "code", "liveness", "scope")

    @staticmethod
    def site(sid="S-NEW", oid="O-NEW", **cells):
        return dict(dict(site_id=sid, org_id=oid, site_name="Erie plant", city="Erie", state="PA", zip="16501", street_address="88 Quillfeather Avenue", operating_status="active",
                         country="US", verification_tier="C", naics_primary="326199", site_type="manufacturing_plant"), **cells)

    def gate(self, claim="existence", table="sites", company="Alder Composites Inc", plant="Clearwater", addr=None, text=None, site=None, more=(), org=None, base_orgs=(), base_sites=(), detail=None, others=(), base_evs=(), as_of=(2026, 12, 25), held=None, was=None, read=lambda path: None, **cells):
        """company=None quotes the establishment name alone, in the older form. others: evidence rows beside this one. held, was: O-HELD after and before the change."""
        named = f"company_name: {company}; establishment_name: {plant}; address: {addr or self.ADDR}" if company else f"{plant}, {addr or self.ADDR}"
        site, org = site or self.site(), self.NEW if org is None else org
        row = ev("O-NEW" if table == "organizations" else "S-NEW", self.REF, "q", claim=claim, table=table, cls="government_filing")
        row.update(observed_date="2025-12-31", tier_effect="supports_C", address_role="physical" if claim == "address" else "",
                   claim_detail=detail or f"{text or self.TEXT[claim]}; OSHA ITA Form 300A, filing year 2025; quote: {named}")
        row.update(cells)
        base = b.Index([self.site("S-OLD", "O-HELD", street_address="5 Elm St", city="Akron", state="OH", zip="44305"), *base_sites], [was or self.HELD, self.OTHER, *base_orgs])
        idx = b.Index([*base.sites.values(), site, *more], [held or self.HELD, self.OTHER, org])
        results = b.judge_all([row], idx, strict_as_of=b.date(2026, 12, 25))
        b.check_address_routes(results, {row["evidence_id"]: row}, idx, base, base_evs, None, [row, *others], as_of=b.date(*as_of), read=read)
        return results[0]["verdict"], results[0]["reason"]

    def held_company(self, **kw):  # a new plant of a company the Atlas holds, at any tier and with a head office
        return self.gate(**dict(dict(company="Harbor Rubber Products Inc", site=self.site(oid="O-HELD")), **kw))

    def new_company(self, **kw):  # a new company's own rows, with its name in the establishment field
        return self.gate(**dict(dict(table="organizations", plant="Alder Composites Inc"), **kw))

    BOUND = ("PASS", "ita_entry_bound")

    def test_a_new_plant_binds_on_the_company_field(self):
        for claim in self.CLAIMS:
            self.assertEqual(self.held_company(claim=claim), self.BOUND, claim)
            self.assertEqual(self.gate(claim=claim), self.BOUND, claim)  # a new company's plant, with a label in the plant field
        self.assertEqual(self.held_company(company="Lakeside Rubber Works"), self.BOUND)
        self.assertEqual(self.gate(site=self.site(verification_tier="U"), org=dict(self.NEW, verification_tier="U"), tier_effect="supports_U"), self.BOUND)

    READING = dict(org_id="O-HELD", filed_name="Alder Seals", page="https://harbor.example/plants", quote="Alder Seals, our plant in Erie", verdict="SAME", reason="the page calls it our plant", reader_family="OpenAI Codex", reader_date="2026-12-20")

    def filed_name(self, *changes, builder="Claude (Anthropic)", header=None, tail="", readme=True, name="Alder Seals", **kw):
        """O-HELD gains the name "Alder Seals" with its new plant; two readings say so, each changed by one of `changes`."""
        was = dict(self.HELD, website="https://harbor.example/")
        rows = [self.READING, dict(self.READING, reader_family="Google Gemini")]
        rows = [dict(r, **c) for r, c in zip(rows, changes)] if changes else rows
        table = "\n".join([header or ",".join(b.FILED_NAMES_COLS), *(",".join(f'"{r[c]}"' for c in b.FILED_NAMES_COLS) for r in rows)]) + "\n" + tail
        files = {"tasks/lane-t/FILED_NAMES.csv": table.encode(), "tasks/lane-t/README.md": f"Built by: {builder}\n".encode() if readme else None}
        return self.held_company(**dict(dict(company=name, created_by="claude-code lane-t", observed_date="2025-12-31", was=was, held=dict(was, trade_names=f"Lakeside Rubber Works; {name}"), read=files.get), **kw))

    def test_two_readings_let_a_filed_name_bring_a_plant_to_a_held_company(self):  # owner ruling 2026-12-28
        for claim in self.CLAIMS:
            self.assertEqual(self.filed_name(claim=claim), self.BOUND, claim)
        self.assertEqual(self.filed_name(read=lambda path: None, name="Lakeside Rubber Works"), self.BOUND)  # a name held before needs no reading

    def test_a_filed_name_without_two_agreeing_readings_is_held(self):
        held = lambda why: ("HELD", f"ita_entry_filed_name:{why}")
        few, no, late, site, unread = held("needs_two_other_model_families"), held("reader_does_not_agree"), held("reading_is_not_recent"), held("reading_is_not_of_the_companys_website"), held("readings_not_read")
        for got, want in (
            (self.filed_name({}), few), (self.filed_name({}, dict(reader_family="GPT")), few), (self.filed_name({}, dict(reader_family="Claude Opus")), few), (self.filed_name({}, dict(reader_family="a person")), few),
            (self.filed_name(builder="Gemini"), few), (self.filed_name(builder="someone"), few), (self.filed_name(readme=False), few),
            (self.filed_name({}, dict(org_id="O-OTHER")), few), (self.filed_name({}, dict(filed_name="Alder Seal")), few), (self.filed_name({}, dict(filed_name="Alder Seals 上海")), few), (self.filed_name({}, dict(filed_name="Alder Seals LLC")), few),
            (self.filed_name({}, dict(verdict="OWNER")), no), (self.filed_name({}, dict(verdict="")), unread), (self.filed_name({}, dict(reader_date="2026-12-26")), late), (self.filed_name({}, dict(reader_date="2026-11-24")), late), (self.filed_name({}, dict(reader_date="2025-12-30")), late),
            (self.filed_name(tail='"O-HELD","Alder Seals","https://harbor.example/","Alder Seals is a customer","OTHER","","xAI Grok","2026-12-20"\n'), no),  # a third reader's no stands
            (self.filed_name({}, dict(page="https://alder.example/")), site), (self.filed_name({}, dict(quote="our plant")), site),
            (self.filed_name({}, dict(page="harbor.example/plants")), site), (self.filed_name({}, dict(page="https://alder.example/?from=https://harbor.example/")), site), (self.filed_name({}, dict(page="https://harbor.example@alder.example/")), site),
            (self.filed_name(dict(page="https://alder.us.com/"), dict(page="https://alder.us.com/"), was=dict(self.HELD, website="https://harbor.us.com/")), site),  # two companies under one public suffix
            (self.filed_name({}, dict(page="https://alder.example/"), was=dict(self.HELD, website="https://harbor.example/?sites=a.example,alder.example")), site),
            (self.filed_name(was=dict(self.HELD, website="")), site), (self.filed_name(was=dict(self.HELD, website="https://older.example/")), site),
            (self.filed_name(read=lambda path: None), unread), (self.filed_name(header="org_id,filed_name"), unread), (self.filed_name(header=",".join(b.FILED_NAMES_COLS).replace("verdict,reason", "reason,verdict")), unread),
            (self.filed_name(tail='"O-HELD","Alder Seals","https://harbor.example/","Alder Seals, our plant in Erie","SAME","","Google Gemini","2026-12-20"\n'), few), (self.filed_name(tail="O-HELD,Alder Seals\n"), unread), (self.filed_name({}, dict(reader_date="soon")), unread),
            (self.filed_name(created_by="claude-code lane t x"), unread)):
            self.assertEqual(got, want)

    def test_a_reading_that_says_no_cannot_hide(self):
        line = lambda **c: ",".join(f'"{dict(self.READING, verdict="OWNER", reader_family="xAI Grok", **c)[k]}"' for k in b.FILED_NAMES_COLS) + "\n"
        for c in (dict(org_id="O-HELD "), dict(org_id=""), dict(org_id="O-NONE"), dict(filed_name=""), dict(filed_name=" Alder Seals"), dict(page=""), dict(quote="")):
            self.assertEqual(self.filed_name(tail=line(**c)), ("HELD", "ita_entry_filed_name:readings_not_read"), c)
        for c in (dict(), dict(filed_name="ALDER SEALS"), dict(filed_name="Alder Seals, L.L.C."), dict(filed_name="The Alder Seals Co.")):
            self.assertEqual(self.filed_name(tail=line(**c)), ("HELD", "ita_entry_filed_name:reader_does_not_agree"), c)
        for filed, no in (("Alder Seals PLC", "Alder Seals P.L.C."), ("Alder Seals LP", "Alder Seals Limited Partnership"), ("Alder R&D L.P.", "Alder R&D LP"), ("Alder E.S.A. LLC", "Alder ESA L.L.C.")):
            same = dict(filed_name=filed)
            self.assertEqual(self.filed_name(same, same, name=filed), self.BOUND, filed)
            self.assertEqual(self.filed_name(same, same, name=filed, tail=line(filed_name=no)), ("HELD", "ita_entry_filed_name:reader_does_not_agree"), filed)
        self.assertEqual(self.filed_name(tail=line(org_id="O-OTHER")), self.BOUND)  # a no about another company

    def test_the_builder_is_one_family_named_readably(self):
        for text in (b"Built by:\rReviewed by: Claude\r", "Built by:\u2028Reviewed by: Claude".encode(), b"Built by:\nBuilt by: Claude\n", b"Built by:\nReviewed by: Claude\n", b"Built by: Claude\nBuilt by: OpenAI\n", b"Built by: Cl\xffaude Claude\n", b"Built by: Claude and Gemini\n", b""):
            self.assertEqual(b.builder_family(text), "", text)
        for text in (b"# Title\n\n- **Built by: Claude (Anthropic)**\n", b"Built by: Claude\r\nBuilt by: Claude Code (Anthropic)\r\n"):
            self.assertEqual(b.builder_family(text), "anthropic", text)
        self.assertEqual(self.filed_name(builder="\nReviewed by: xAI Grok"), ("HELD", "ita_entry_filed_name:needs_two_other_model_families"))

    def test_an_older_quote_form_needs_a_name_held_before(self):
        site = self.site(oid="O-HELD", site_name="Alder Seals - Erie")
        named = dict(self.HELD, trade_names="Lakeside Rubber Works; Alder Seals")
        for claim in self.CLAIMS:
            self.assertEqual(self.gate(company=None, plant="Alder Seals", site=site, held=named, claim=claim), ("HELD", "ita_new_plant_name_not_held_before"), claim)
            self.assertNotEqual(self.gate(company=None, plant="Alder Seals", site=site, claim=claim)[0], "PASS", claim)  # on the plant's own label alone
        for plant in ("Lakeside Rubber Works", "Harbor Rubber Products Inc"):
            self.assertEqual(self.gate(company=None, plant=plant, site=site)[0], "PASS", plant)
        self.assertEqual(self.gate(company=None, plant="Alder Seals", site=site, held=named, base_sites=[site])[0], "PASS")  # a plant held before

    def test_the_filed_name_joins_the_trade_names(self):
        was = dict(self.HELD, website="https://harbor.example/")
        self.assertEqual(self.filed_name(held=dict(was, legal_name="Alder Seals")), ("HELD", "ita_entry_filed_name:not_among_the_trade_names"))

    def test_a_legal_ending_or_an_alias_hides_no_other_company(self):
        was, owner, other = dict(self.HELD, website="https://harbor.example/"), "ita_entry_filed_name:is_an_owners_name", "ita_entry_filed_name:held_by_another_company"
        both = dict(was, trade_names="Lakeside Rubber Works; Alder Seals", ultimate_parent_name="Alder Seals")
        self.assertEqual(self.filed_name(held=both), ("HELD", owner))  # the change makes the name both the company's and its owner's
        for held, filed in (("Alder Seals LLC", "Alder Seals L.L.C."), ("Alder Seals L.L.C.", "Alder Seals"), ("Alder Seals, Inc. (Ohio)", "Alder Seals"),
                            ("Alder Seals Plc", "Alder Seals P.L.C."), ("The Alder Seals Limited Partnership", "Alder Seals LP"), ("Alder Seals L.L.L.P.", "Alder Seals"), ("Alder Seals S.p.A.", "Alder Seals SpA"),
                            ("Alder Seals GmbH & Co. KG", "Alder Seals"), ("Alder Seals Public Limited Company", "Alder Seals plc"), ("Alder Seals Limited Liability Company", "Alder Seals, LLC"), ("Alder R&D LP", "Alder R&D L.P."), ("Alder E.S.A. LLC", "Alder E.S.A. L.L.C."), ("Alder A. B. P.L.C.", "Alder AB PLC")):
            self.assertEqual(self.filed_name(name=filed, was=dict(was, ultimate_parent_name=held)), ("HELD", owner), held)
            self.assertEqual(self.filed_name(name=filed, base_orgs=[dict(org_id="O-RIVAL", legal_name=held)]), ("HELD", other), held)
        self.assertEqual(self.filed_name(base_orgs=[dict(org_id="O-GONE", legal_name="Alder Seals LLC", status="merged", successor_org_id="O-HELD")]), self.BOUND)

    def test_no_reading_makes_an_owners_or_a_strangers_name_the_companys(self):
        was = dict(self.HELD, website="https://harbor.example/", ultimate_parent_name="Alder Seals Inc")
        self.assertNotEqual(self.filed_name(was=was)[0], "PASS")  # an owner on the base that the change drops
        self.assertEqual(self.filed_name(was=was)[1], "ita_entry_filed_name:is_an_owners_name")
        self.assertNotEqual(self.filed_name(held=dict(was, trade_names="Alder Seals"))[0], "PASS")  # an owner still named
        rival = dict(org_id="O-RIVAL", legal_name="Alder Seals LLC")
        self.assertEqual(self.filed_name(base_orgs=[rival]), ("HELD", "ita_entry_filed_name:held_by_another_company"))  # the change takes the name from the company that had it

    def test_a_new_company_enters_on_its_plant_in_any_state(self):
        for claim in ("existence", "scope", "code", "activity", "liveness"):
            self.assertEqual(self.new_company(claim=claim), self.BOUND, claim)
        for claim in ("existence", "code", "liveness", "scope"):  # with a label in the plant field (scope: owner ruling 2026-12-27)
            self.assertEqual(self.gate(claim=claim, table="organizations"), self.BOUND, claim)
        ohio = dict(site=self.site(city="Akron", state="OH", zip="44305"), addr="88 Quillfeather Ave, Akron, OH 44305")
        self.assertEqual(self.new_company(company=None, **ohio), ("PASS", ""))  # the older Ohio route is as it was
        self.assertEqual(self.gate(table="organizations", **ohio), self.BOUND)

    def test_other_claims_never_pass(self):
        self.assertEqual(self.held_company(claim="activity"), ("UNINSPECTABLE", "ita_company_claim_not_admitted"))
        self.assertEqual(self.held_company(claim="parent", text="org_id O-HELD"), ("HELD", "ita_move_plant_keeps_its_company"))  # a new plant changes no company
        self.assertEqual(self.gate(claim="address", table="organizations"), ("UNINSPECTABLE", "ita_company_claim_not_admitted"))
        for claim in ("address", "size_band", "parent"):  # a plant's street is not a head office
            self.assertEqual(self.new_company(claim=claim, text="x"), ("UNINSPECTABLE", "ita_company_claim_not_admitted"), claim)
        self.assertEqual(self.gate(claim="activity", table="organizations"), ("HELD", "ita_entry_plant_field_is_a_label"))  # only where the plant field holds the company's own name

    def test_a_plants_scope_is_the_code_as_filed_and_nothing_more(self):  # owner ruling 2026-12-27
        for asked in (self.held_company, self.gate):
            self.assertEqual(asked(claim="scope", text=self.TEXT["scope"].replace("326199", "326220")), ("FAIL", "ita_entry_code_differs"))
            for text in ("NAICS 326199", "injection molding", "NAICS 326199 as filed", self.TEXT["scope"] + "; makes polypropylene parts", "NAICS 326199: All Other Plastics Product Manufacturing"):
                self.assertEqual(asked(claim="scope", text=text), ("UNINSPECTABLE", "ita_company_form"), text)
            self.assertEqual(asked(claim="scope", tier_effect="supports_B"), ("FAIL", "ita_entry_tier_effect_or_address_role"))
        self.assertEqual(self.held_company(claim="scope", site=self.site(oid="O-HELD", verification_tier="B")), ("FAIL", "ita_entry_tier_above_c"))
        self.assertEqual(self.held_company(claim="scope", base_sites=[self.site(oid="O-HELD")]), ("HELD", "ita_entry_plant_not_new"))  # a plant the Atlas holds gains no scope this way

    def test_place_must_match(self):
        for addr, why in (("88 Quillfeather Ave, Erie, OH 16501", "state_differs"), ("88 Quillfeather Ave, Erie, PA 16502", "zip_differs"), ("88 Quillfeather Ave, Corry, PA 16501", "city_differs"),
                          ("90 Quillfeather Ave, Erie, PA 16501", "street_differs")):
            for asked in (self.held_company, self.new_company, self.gate):
                verdict, reason = asked(addr=addr)
                self.assertEqual((verdict, why in reason), ("FAIL", True), f"{addr}: {reason}")
        for asked, oid in ((self.held_company, "O-HELD"), (self.new_company, "O-NEW")):
            self.assertEqual(asked(site=self.site(oid=oid, zip="")), ("HELD", "ita_entry_plant_zip_missing"))
            for cells in (dict(operating_status="closed"), dict(country="CA")):
                self.assertNotEqual(asked(site=self.site(oid=oid, **cells))[0], "PASS", cells)

    def test_a_contact_typed_into_the_filing_is_held(self):  # 528 of OSHA's filings for 2016 to 2025 have an "@" in the street field, most in an email address
        held = ("HELD", "ita_entry_contact_or_unusual_street")
        for street in ("plant88@example.com", "88 plant@example.com", "88 plant.gmail.com", "88 Quillfeather Ave 555-010-0199", "88 Quillfeather Ave (555) 010-0199", "88 Quillfeather Ave 5550100199", "88 Quillfeather Ave +15550100199", "88 Quillfeather Ave mobile 15550100199",
                       "88 Quillfeather Ave 555_010_0199", "88 Quillfeather Ave 010-0199", "PO Box 88"):
            for asked, oid in ((self.held_company, "O-HELD"), (self.new_company, "O-NEW"), (self.gate, "O-NEW")):
                for claim in ("existence", "code", "liveness"):
                    got = asked(claim=claim, addr=f"{street}, Erie, PA 16501", site=self.site(oid=oid, street_address=street))
                    self.assertNotEqual(got[0], "PASS", (street, claim))
        self.assertEqual(self.held_company(claim="address", addr="plant88@example.com, Erie, PA 16501", site=self.site(oid="O-HELD", street_address="plant88@example.com")), held)
        for name in ("Alder @ Erie", "Alder Composites 555-010-0199"):
            org = dict(self.NEW, legal_name=name, trade_names=name)
            self.assertEqual(self.gate(company=name, org=org), held, name)
            self.assertEqual(self.gate(company=name, org=org, table="organizations"), held, name)
        self.assertEqual(self.gate(addr="88 plant.com Ave, Erie, PA 16501", site=self.site(street_address="88 plant com Ave")), held)  # the plant's street lost its dot
        self.assertEqual(self.gate(addr="5925 148th St, Erie, PA 16501", site=self.site(street_address="5925 148th Street")), self.BOUND)

    def test_a_filing_that_may_name_another_company_is_held(self):
        for plant in ("Kestrel Akron", "Sundry Molding LLC", "Sundry Staffing", "Pinecrest Group"):
            self.assertEqual(self.held_company(plant=plant), ("HELD", "held_for_reading:ita_establishment_names_another_company"), plant)
        self.assertEqual(self.gate(table="organizations", plant="Kestrel"), ("HELD", "held_for_reading:ita_establishment_names_another_company"))
        self.assertEqual(self.held_company(company="Kestrel Molding LLC"), ("FAIL", "name_not_held"))
        self.assertEqual(self.held_company(company="Pinecrest Group Inc"), ("FAIL", "parent_name_lead"))
        self.assertEqual(self.new_company(company="Sundry Staffing LLC"), ("FAIL", "name_not_held"))  # its name in the plant field of another firm's filing
        self.assertEqual(self.new_company(company=None), ("HELD", "strict:b:not_all_sites_ohio"))  # so the plant field alone never brings a company in
        twin = dict(self.NEW, trade_names="Kestrel Molding")  # the new record takes a name that a held company has
        self.assertEqual(self.gate(table="organizations", org=twin, company="Kestrel Molding LLC"), ("HELD", "ita_entry_name_held_by_another_company"))

    def test_an_address_that_another_plant_holds_is_held(self):
        for cells in (dict(), dict(operating_status="closed"), dict(city="North Erie"), dict(zip="16509"), dict(city="North Erie", zip=""), dict(oid="O-HELD")):
            other = self.site("S-OLD2", **dict(dict(oid="O-OTHER"), **cells))
            for asked in (self.held_company, self.new_company, self.gate):
                self.assertEqual(asked(more=[other], base_sites=[other]), ("HELD", "ita_entry_address_already_held"), cells)
        for state in ("pa", "PA ", "Pennsylvania", ""):
            for asked in (self.held_company, self.new_company):
                self.assertEqual(asked(site=self.site(**(dict(oid="O-HELD") if asked == self.held_company else {}), state=state))[0], "FAIL", state)
        for state in ("pa", "PA "):
            other = self.site("S-OLD2", "O-OTHER", state=state)
            self.assertEqual(self.held_company(more=[other], base_sites=[other]), ("HELD", "ita_entry_address_already_held"), state)
        self.assertEqual(self.held_company(more=[self.site("S-FAR", "O-OTHER", city="Pittsburgh", zip="15201")]), self.BOUND)

    def test_everything_a_new_company_brings_is_new(self):
        second = self.site("S-TWO", street_address="12 Birch Rd")
        for kw in (dict(), dict(plant="Clearwater")):
            self.assertEqual(self.new_company(base_orgs=[self.NEW], **kw), ("HELD", "ita_entry_company_not_new"))
            self.assertEqual(self.new_company(base_sites=[self.site(oid="O-OTHER")], **kw), ("HELD", "ita_entry_plant_not_new"))
            for bad, why in ((dict(operating_status="closed"), "plant_not_active_in_us"), (dict(country="CA"), "plant_not_active_in_us"), (dict(site_type="sales_office"), "site_is_not_a_plant")):
                self.assertEqual(self.new_company(more=[dict(second, **bad)], **kw), ("HELD", f"ita_entry_{why}"), bad)  # its other plant counts too
            self.assertEqual(self.new_company(more=[second], base_sites=[dict(second, org_id="O-OTHER")], **kw), ("HELD", "ita_entry_plant_not_new"))
        self.assertEqual(self.held_company(base_sites=[self.site(oid="O-HELD")]), ("HELD", "ita_entry_plant_not_new"))

    def test_a_new_company_may_bring_several_plants(self):  # owner ruling 2026-12-27
        second = self.site("S-TWO", street_address="12 Birch Rd", city="Corry", zip="16407", naics_primary="326220")
        birch, filing_two = "12 Birch Road, Corry, PA 16407", self.REF.replace("3128984", "3128985").replace("333696", "333697")
        rows = [ev("S-NEW", self.REF, "q", cls="government_filing"), ev("S-TWO", filing_two, "q", cls="government_filing")]  # each plant's own row
        for claim in ("existence", "code", "liveness", "scope"):
            self.assertEqual(self.new_company(claim=claim, more=[second], others=rows), self.BOUND, claim)
            self.assertEqual(self.gate(claim=claim, more=[second], others=rows), self.BOUND, claim)  # each plant's rows are judged as before
        for cells in (dict(addr="14 Birch Rd, Corry, PA 16407"), dict(addr="12 Birch Rd, Corry, PA 16501")):  # an address of neither plant
            self.assertEqual(self.new_company(more=[second], others=rows, **cells), ("HELD", "ita_entry_filing_fits_no_one_plant"), cells)
        self.assertEqual(self.new_company(more=[self.site("S-TWO")], others=rows), ("HELD", "ita_entry_filing_fits_no_one_plant"))  # two records of one plant
        self.assertEqual(self.new_company(more=[second], addr=birch, source_ref=filing_two, others=rows), self.BOUND)
        for claim in ("code", "scope"):  # the company's code is the code of the plant whose filing it quotes
            self.assertEqual(self.new_company(claim=claim, more=[second], addr=birch, source_ref=filing_two, others=rows), ("FAIL", "ita_entry_code_differs"), claim)
        third = self.site("S-THREE", street_address="7 Cedar St", city="Warren", zip="16365")
        self.assertEqual(self.new_company(more=[second, third], others=rows), self.BOUND)
        self.assertEqual(self.new_company(more=[second, dict(third, operating_status="closed")], others=rows), ("HELD", "ita_entry_plant_not_active_in_us"))

    def test_each_of_several_plants_has_its_own_filing(self):
        second = self.site("S-TWO", street_address="12 Birch Rd", city="Corry", zip="16407")
        birch, filing_two = "12 Birch Road, Corry, PA 16407", self.REF.replace("3128984", "3128985").replace("333696", "333697")
        one, two = ev("S-NEW", self.REF, "q", cls="government_filing"), ev("S-TWO", filing_two, "q", cls="government_filing")
        for asked in (self.new_company, self.gate):
            self.assertEqual(asked(more=[second], others=[one, dict(two, source_ref=self.REF)]), ("HELD", "ita_entry_filing_cited_for_another_plant"))  # the second plant's row cites the first plant's filing
            self.assertEqual(asked(more=[second], others=[one, two]), self.BOUND)
        # The next three plant what OpenAI got past the gate on 2026-12-27: a company's row quotes one plant and cites another filing.
        other = ("HELD", "ita_entry_filing_is_not_the_plants_own")
        for claim in ("existence", "code", "liveness", "scope"):
            self.assertEqual(self.new_company(claim=claim, more=[second], addr=birch, others=[one, two]), other, claim)  # the first plant's filing, the second plant's address
            self.assertEqual(self.new_company(claim=claim, more=[second], source_ref=filing_two, others=[one, two]), other, claim)
            self.assertEqual(self.new_company(claim=claim, more=[second], source_ref=self.REF.replace("3128984", "2505026"), others=[one, two]), other, claim)  # a filing that no plant cites
        self.assertEqual(self.new_company(more=[second], others=[two]), other)  # its plant cites no filing at all

    def every(self, **kw):
        """The verdicts of a held company's plant, a new company's plant and the new company itself, for the claims all three make."""
        site = kw.pop("cells", {})
        return {asked(claim=claim, site=self.site(oid="O-HELD" if asked == self.held_company else "O-NEW", **site), **kw)
                for asked in (self.held_company, self.gate, self.new_company) for claim in ("existence", "code", "liveness", "scope")}

    # The next seven plant what OpenAI got past the gate on 2026-12-27.
    def test_a_row_carries_no_unread_text(self):
        self.assertEqual(self.every(notes="Read 2026-12-25."), {self.BOUND})
        for notes in ("Makes polypropylene parts; plant88@example.com", "Read 2026-12-25. Makes polypropylene parts.", "Read 2026-13-45.", " "):
            self.assertEqual(self.every(notes=notes), {("UNINSPECTABLE", "ita_entry_notes")}, notes)
        self.assertEqual(self.every(**{"material": "polypropylene"}), {("UNINSPECTABLE", "ita_entry_row_width")})
        self.assertEqual(self.every(notes=None), {("UNINSPECTABLE", "ita_entry_row_width")})

    def test_the_whole_street_line_must_match(self):
        for held, filed in (("88 Quillfeather Ave Suite 5/A", "88 Quillfeather Ave Suite 5/B"), ("88 Quillfeather Ave Suite 5", "88 Quillfeather Ave Suite 5 makes polypropylene parts"), ("88 Quillfeather Ave", "88 Quillfeather Ave Suite 5")):
            got = self.every(cells=dict(street_address=held), addr=filed + ", Erie, PA 16501")
            self.assertNotIn("PASS", {verdict for verdict, _ in got}, filed)
        self.assertEqual(self.every(cells=dict(street_address="88 Quillfeather Avenue Suite 5/A"), addr="88 Quillfeather Ave. suite 5/A, Erie, PA 16501"), {self.BOUND})

    def test_an_edit_to_the_other_plant_frees_no_street(self):
        other = self.site("S-OLD2", "O-OTHER")
        for now in (dict(other, street_address=""), dict(other, street_address="12 Birch Rd"), dict(other, city="Corry", zip="16407")):
            self.assertEqual(self.every(more=[now], base_sites=[other]), {("HELD", "ita_entry_address_already_held")}, now)

    def test_a_filing_cited_in_any_spelling_is_used(self):
        for ref in ("OSHA Form 300A CY2025; record id 3128984; raw/osha/OSHAITA_300A_2025.csv!@12", "OSHA ITA_record_id=3128984", "osha ita record id 3128984", "ita_300a 2025 id 3,128,984"):
            row = dict(ev("S-OLD", ref, "q", cls="government_filing"))
            self.assertEqual(self.every(others=[row]), {("HELD", "ita_entry_filing_cited_for_another_plant")}, ref)
        self.assertEqual(self.every(others=[ev("S-OLD", "Capital Digital listing 3128984", "q")]), {self.BOUND})

    def test_a_label_cannot_date_the_filing(self):
        old = dict(source_ref=self.REF.replace("2025", "2015"), observed_date="2015-12-31")
        for plant in ("Clearwater", "Clearwater ITA CY2025"):
            for claim, text in (("existence", "plant at this street"), ("scope", self.TEXT["scope"])):
                detail = f"{text}; OSHA ITA Form 300A, filing year 2015; quote: company_name: Harbor Rubber Products Inc; establishment_name: {plant}; address: {self.ADDR}"
                verdict, reason = self.held_company(claim=claim, detail=detail, plant=plant, **old)
                self.assertEqual((verdict, "e:" in reason), ("FAIL", True), (plant, reason))

    def test_a_date_stated_before_the_quote_is_still_read(self):  # an older, plain-quote size row
        for stated, good in (("2015-12-31", False), ("2025-13-01", False), ("2028-12-31", False), ("2025-12-31", True)):
            row = ev("S-NEW", self.REF, "q", claim="size_band", cls="government_filing")
            row.update(observed_date="2025-12-31", tier_effect="supports_B", claim_detail=f"employee_band_site=50-99; source date {stated}; quote: Alder Composites Inc, {self.ADDR}")
            idx = b.Index([self.site()], [self.NEW])
            got = b.strict_filing_verdict(row, idx, b.date(2026, 12, 25))
            self.assertEqual(got is None, good, (stated, got))

    def test_a_zip_that_is_not_one_is_held(self):
        for held, filed in (("00000", "00000"), ("abcd16X501", "16501")):
            self.assertEqual(self.every(cells=dict(zip=held), addr=f"88 Quillfeather Ave, Erie, PA {filed}"), {("HELD", "ita_entry_plant_zip_missing")}, held)

    def test_only_a_plant_makes_things(self):
        for kind in ("hq_only", "warehouse_distribution", "sales_office", "rd_center", ""):
            self.assertEqual(self.every(cells=dict(site_type=kind)), {("HELD", "ita_entry_site_is_not_a_plant")}, kind)
        self.assertEqual(self.every(cells=dict(site_type="hq_and_plant")), {self.BOUND})

    def test_one_filing_is_one_plant(self):
        second = self.site("S-TWO", "O-HELD", street_address="12 Birch Rd")
        row = ev("S-TWO", self.REF, "q", cls="government_filing")
        for asked in (self.held_company, self.gate, self.new_company):
            self.assertEqual(asked(more=[second], others=[row]), ("HELD", "ita_entry_filing_cited_for_another_plant"))
            self.assertEqual(asked(others=[dict(row, record_table="organizations", record_id="O-OTHER")]), ("HELD", "ita_entry_filing_cited_for_another_plant"))  # another company's row alone
            self.assertEqual(asked(more=[second], others=[dict(row, source_ref=self.REF.replace("3128984", "3128985").replace("333696", "333697")), dict(row, record_id="S-NEW")]), self.BOUND)
            for older in (self.REF.replace(" CY2025", ""), "OSHA ITA Form 300A establishment filing, ITA record id 3128984", "OSHA ITA Form 300A; raw/osha/snap/raw/ita/ITA_2025.csv@333696",
                          "OSHA ITA Form 300A CY2025, record id 3128984, ITA_300A_Summary_Data_2025_partial.csv row 206173 (https://www.osha.gov/)", "OSHA ITA Form 300A CY2025, ITA_2025.csv row 333696",
                          "https://www.osha.gov/sites/default/largefiles/ITA_300A_Summary_Data_2025_through_08-31-2026.csv; id=3128984", "OSHA ITA Form 300A CY2025, ITA record id, 3128984",
                          "OSHA ITA Form 300A CY2025 establishment 77 (Acme); filing no. 3128984", "OSHA ITA Form 300A, filing year 2025, line 333696",
                          self.REF.replace("3128984", "03128984").replace("333696", "7"), self.REF.replace("333696", "0333696").replace("3128984", "77"),
                          self.REF.replace("333696", "333    696").replace("3128984", "77"), "OSHA ITA Form 300A, record 31 ...... 28984", "OSHA ITA Form 300A, filing no. 3,128,984", "OSHA ITA Form 300A CY2025, row 333,696", self.REF.replace("333696", "333 696").replace("3128984", "77"),
                          self.REF.replace("333696", "333\u202f696").replace("3128984", "77"), "OSHA ITA Form 300A, record 3 128 984", "OSHA ITA Form 300A, record 312-8984"):
                self.assertEqual(asked(others=[dict(row, record_id="S-OLD", source_ref=older)]), ("HELD", "ita_entry_filing_cited_for_another_plant"), older)
            for apart in ("OSHA ITA Form 300A CY2025, establishment_id 3128984 (https://www.osha.gov/)", "OSHA ITA Form 300A; raw/osha/snap/raw/ita/ITA_2024.csv@333696", "EPA ECHO record id 3128984"):
                self.assertEqual(asked(others=[dict(row, record_id="S-OLD", source_ref=apart)]), self.BOUND, apart)

    def test_the_companys_own_row_may_cite_another_plants_filing(self):
        def beside(said, base=False, ref=self.REF):
            row = dict(ev("O-HELD", ref, "q", table="organizations", cls="government_filing"), claim_detail=said)
            return self.held_company(**({"base_evs": [row]} if base else {"others": [row]}))
        apart = ("HELD", "ita_entry_filing_cited_for_another_plant")
        for said in ("quote: Harbor Rubber Products Inc, 5 Elm St, Akron, OH 44305", "naics_primary 326199", f"quote: Harbor Rubber Products Inc, {self.ADDR}",
                     f"at {self.ADDR}; quote: Harbor Rubber Products Inc, 5 Elm St, Akron, OH 44305"):
            self.assertEqual(beside(said), apart, said)
            self.assertEqual(beside(said, base=True), apart, said)  # also when the PR edits that citation or takes it out
        self.assertEqual(self.gate(others=[dict(ev("O-NEW", self.REF, "q", table="organizations", cls="government_filing"), claim_detail="naics_primary 326199")]), self.BOUND)  # a new company's own row
        self.assertEqual(beside("naics_primary 326199", ref=self.REF.replace("3128984", "3128985").replace("333696", "333697")), self.BOUND)

    def test_the_record_starts_at_a_low_grade(self):
        for tier in ("A", "B", ""):
            self.assertEqual(self.new_company(org=dict(self.NEW, verification_tier=tier)), ("FAIL", "ita_entry_tier_above_c"), tier)
            self.assertEqual(self.new_company(site=self.site(verification_tier=tier)), ("FAIL", "ita_entry_tier_above_c"), tier)
            self.assertEqual(self.held_company(site=self.site(oid="O-HELD", verification_tier=tier)), ("FAIL", "ita_entry_tier_above_c"), tier)
        for asked in (self.new_company, self.held_company):
            self.assertEqual(asked(tier_effect="supports_B"), ("FAIL", "ita_entry_tier_effect_or_address_role"))
        self.assertEqual(self.held_company(claim="address", address_role="mailing"), ("FAIL", "ita_entry_tier_effect_or_address_role"))

    def test_the_plant_never_fills_the_headquarters(self):
        for cell in (dict(hq_city="Erie"), dict(hq_state="PA"), dict(hq_county="Erie"), dict(hq_country="US"), dict(hq_in_scope="national_us")):
            self.assertEqual(self.new_company(org=dict(self.NEW, **cell)), ("FAIL", "ita_entry_headquarters_from_plant_filing"), cell)
            self.assertEqual(self.gate(org=dict(self.NEW, **cell)), self.BOUND, cell)  # the plant's own row says nothing about a head office that another source shows

    def test_only_the_one_form(self):
        for kw in (dict(text="plant at this street, bought in May"), dict(text="naics_primary 326199"), dict(claim="liveness", text="in operation during 2024"), dict(claim="code", text="naics_primary 32619"),
                   dict(source_ref=self.REF.replace("ITA_2025", "ITA_2019")), dict(observed_date="2026-12-24")):
            self.assertEqual(self.held_company(**kw), ("UNINSPECTABLE", "ita_company_form"), kw)
        self.assertEqual(self.held_company(claim="code", text="naics_primary 326220"), ("FAIL", "ita_entry_code_differs"))
        self.assertEqual(self.gate(claim="code", table="organizations", org=dict(self.NEW, naics_primary="326220")), ("FAIL", "ita_entry_code_differs"))
        self.assertEqual(self.new_company(claim="code", text="naics_primary 326220", org=dict(self.NEW, naics_primary="326220")), ("FAIL", "ita_entry_code_differs"))  # its plant holds 326199
        for claim in ("code", "scope"):
            self.assertEqual(self.new_company(claim=claim, text=self.TEXT[claim].replace("326199", "326220")), ("FAIL", "ita_entry_code_differs"), claim)
        self.assertEqual(self.new_company(source_ref=self.REF.replace("ITA_2025", "ITA_2019")), ("UNINSPECTABLE", "ita_company_form"))
        name = "Alder Composites of the Lakes and the Riv"  # with one more letter, as long as the CY2021 file lets the company field be
        old = dict(source_ref=self.REF.replace("2025", "2021"), observed_date="2021-12-31", detail="plant at this street; OSHA ITA Form 300A, filing year 2021; "
                   f"quote: company_name: {name}e; establishment_name: Clearwater; address: {self.ADDR}")
        self.assertEqual(self.new_company(org=dict(self.NEW, legal_name=name + "e"), **old), ("HELD", "held_for_reading:ita_field_may_be_cut"))
        old = dict(source_ref=self.REF.replace("2025", "2016"), observed_date="2016-12-31", detail="plant at this street; OSHA ITA Form 300A, filing year 2016; "
                   f"quote: company_name: Harbor Rubber Products Inc; establishment_name: Clearwater; address: {self.ADDR}")
        self.assertEqual(self.held_company(**old), self.BOUND)
        self.assertEqual(self.held_company(as_of=(2027, 1, 1), **old), ("FAIL", "strict:e:older_than_10y"))


class LibraryDirectoryRoute(unittest.TestCase):
    """Library directory size_band rows (SCHEMA §1 R13 source 5, §4.13, v1.22.0): `company_name; address`, judged on the base revision.
    Invented names and addresses only. gate() is what the PR gate does: judge_all on the head, then the base pass. Each test plants
    one defect the spec names; scripts/../tasks/gate-directory-band-2026-12-05/mutations.py turns each guarding leg off in turn
    and requires the matching test to fail."""
    REF = "Data Axle U.S. Businesses (library access, read 2026-12-05; raw/data-axle/snap-2026-12-05/oh-akron.csv row 17)"
    NAME, ADDR = "Harbor Rubber Products Inc", "88 Quillfeather Ave, Akron, OH 44305"
    ORGS = [dict(org_id="O-ONE", legal_name="Harbor Rubber Products Inc", trade_names="Lakeside Rubber Works"),
            dict(org_id="O-TWO", legal_name="Harbor Rubber Products Inc", trade_names=""),
            dict(org_id="O-KID", legal_name="Kestrel Polymer Works LLC", trade_names="", ultimate_parent_name="Kestrel Holdings Inc")]

    @classmethod
    def detail(cls, name=None, addr=None, band="10-49", field="employee_band_site", label="directory location employee size range, band only", tail=""):
        return f"{field}={band}; {label}; quote: company_name: {name or cls.NAME}; address: {addr or cls.ADDR}{tail}"

    @staticmethod
    def site(sid="S-ONE", oid="O-ONE", street="88 Quillfeather Ave", city="Akron", zip_="44305", tier="C", band="", name="Plant"):
        return dict(site_id=sid, org_id=oid, site_name=name, city=city, state="OH", zip=zip_, street_address=street,
                    verification_tier=tier, employee_band_site=band, operating_status="active", country="US")

    def row(self, detail=None, ref=None, rid="S-ONE", table="sites", effect="supports_C", cls="directory", claim="size_band", eid="EVD-T",
            observed="2026-12-05", notes="", role="", **kw):
        row = ev(rid, ref or self.REF, "q", claim=claim, table=table, cls=cls, eid=eid)
        row.update(claim_detail=detail or self.detail(**kw), tier_effect=effect, observed_date=observed, notes=notes, address_role=role)
        return row

    def gate(self, row, base=None, head=None, orgs=None, head_orgs=None, others=(), base_rows=(), eco=()):
        """(verdict, reason) the PR gate gives: judge_all on the head index, then check_address_routes on the base. others and
        base_rows: other evidence rows in the head and base trees. eco: ecosystem records, at both revisions."""
        base = [self.site()] if base is None else base
        orgs = self.ORGS if orgs is None else orgs
        idx, base_idx = b.Index(base if head is None else head, head_orgs or orgs, eco), b.Index(base, orgs, eco)
        results = b.judge_all([row], idx)
        b.check_address_routes(results, {row["evidence_id"]: row}, idx, base_idx, list(base_rows), None, [row, *others])
        return results[0]["verdict"], results[0]["reason"]

    def held(self, row, reason, **kw):
        verdict, why = self.gate(row, **kw)
        wanted = f"wanted HELD {reason}, got {verdict} {why}"
        self.assertEqual(verdict, "HELD", wanted)
        self.assertIn(reason, why, wanted)

    def test_correct_row_passes_only_on_the_base_revision(self):
        self.assertEqual(self.gate(self.row()), ("PASS", "directory_band_bound"))
        self.assertEqual(b.judge(self.row(), b.Index([self.site()], self.ORGS))[:2], ("HELD", "directory_needs_base"))  # no base, no PASS
        self.assertEqual(self.gate(self.row(name="Lakeside Rubber Works")), ("PASS", "directory_band_bound"))  # a trade name
        self.assertEqual(self.gate(self.row(), base=[self.site(zip_="44305-1234")]), ("PASS", "directory_band_bound"))  # ZIP+4 held, ZIP5 quoted
        self.assertEqual(self.gate(self.row(name="HARBOR  rubber products inc", addr="88 quillfeather AVE, AKRON, OH 44305")),
                         ("PASS", "directory_band_bound"))  # case and spacing, and since v1.22.1 spelling (test_spelling_...)
        both = [self.site(street="200 Quillfeather Ave Suite 500")]
        self.assertEqual(self.gate(self.row(addr="200 Quillfeather Ave Suite 500, Akron, OH 44305"), base=both), ("PASS", "directory_band_bound"))
        for tier in "ABC":
            self.assertEqual(self.gate(self.row(), base=[self.site(tier=tier)]), ("PASS", "directory_band_bound"), tier)  # supports_C
        self.assertEqual(self.gate(self.row(effect="supports_U"), base=[self.site(tier="U")]), ("PASS", "directory_band_bound"))

    def test_parent_name_fails(self):
        base = [self.site("S-KID", "O-KID")]
        row = self.row(rid="S-KID", name="Kestrel Holdings Inc")
        self.assertEqual(self.gate(row, base=base), ("FAIL", "parent_name_lead"))
        self.assertEqual(self.gate(self.row(rid="S-KID", name="Kestrel Polymer Works LLC"), base=base), ("PASS", "directory_band_bound"))

    def test_name_plus_extra_words_or_a_site_label_fails(self):
        self.assertEqual(self.gate(self.row(name="Harbor Rubber Products Holdings Inc")), ("FAIL", "name_not_held"))
        self.assertEqual(self.gate(self.row(name="Harbor Rubber Products Evans Avenue Plant")), ("FAIL", "name_not_held"))
        label = [self.site(name="Kestrel Molding")]  # a site label that is not the operator's name
        self.assertEqual(self.gate(self.row(name="Kestrel Molding"), base=label), ("FAIL", "name_not_held"))

    def test_street_and_suite(self):
        self.assertEqual(self.gate(self.row(addr="90 Quillfeather Ave, Akron, OH 44305")), ("FAIL", "street_differs"))
        suite = [self.site(street="200 Quillfeather Ave Suite 500")]
        self.assertEqual(self.gate(self.row(addr="200 Quillfeather Ave Suite 110, Akron, OH 44305"), base=suite), ("FAIL", "unit_differs"))  # different suite
        self.held(self.row(addr="200 Quillfeather Ave, Akron, OH 44305"), "designator_not_on_both_sides", base=suite)  # record has a suite, quote none
        self.held(self.row(addr="88 Quillfeather Ave Suite 110, Akron, OH 44305"), "designator_not_on_both_sides")  # quote has a suite, record none

    def test_zip(self):
        self.held(self.row(addr="88 Quillfeather Ave, Akron, OH"), "directory_quote_zip_missing")  # no ZIP in the quote
        self.assertEqual(self.gate(self.row(addr="88 Quillfeather Ave, Akron, OH 44302")), ("FAIL", "directory_zip_differs"))
        self.held(self.row(), "directory_record_street_city_or_zip_unreadable", base=[self.site(zip_="")])  # a record with no ZIP cannot equal the quote's
        self.assertEqual(self.gate(self.row(addr="88 Quillfeather Ave, Akron, OH 44305-1234"))[0], "UNINSPECTABLE")  # the form is ZIP5

    def test_city(self):
        self.assertEqual(self.gate(self.row(addr="88 Quillfeather Ave, Canton, OH 44305")), ("FAIL", "directory_city_differs"))  # right ZIP, wrong city
        self.assertEqual(self.gate(self.row(addr="88 Quillfeather Ave, Canton, OH 44702"))[0], "FAIL")

    def test_each_quoted_value_equals_a_held_value(self):  # Codex #602 finding 1: the folded legs let extra text and suffixes through
        value = "directory_quote_not_held_value"
        suite = [self.site(street="200 Quillfeather Ave Suite 500")]
        self.assertEqual(self.gate(self.row(addr="200 Quillfeather Ave Suite 500 headcount 25, Akron, OH 44305"), base=suite), ("HELD", value))
        slash = [self.site(street="200 Quillfeather Ave Suite 500/A")]
        self.assertEqual(self.gate(self.row(addr="200 Quillfeather Ave Suite 500/B, Akron, OH 44305"), base=slash), ("FAIL", "unit_differs"),
                         "a different suite (500/B for 500/A) FAILs, never HELD")  # Codex #602 round 2, finding 5
        self.assertEqual(self.gate(self.row(addr="88 Quillfeather Ave, Akron., OH 44305")), ("HELD", value))  # a city the legs read as equal: the city folds case and spacing only
        self.assertEqual(self.gate(self.row(name="Harbor Rubber Company Products Inc")), ("HELD", value))  # a word inserted in the held name
        # v1.22.1: a period in the street and punctuation in the name are spelling (they were HELD at v1.22.0)
        self.assertEqual(self.gate(self.row(addr="88 Quillfeather Ave., Akron, OH 44305")), ("PASS", "directory_band_bound"))
        self.assertEqual(self.gate(self.row(name="Harbor Rubber Products, Inc")), ("PASS", "directory_band_bound"))
        self.assertEqual(self.gate(self.row(name="Harbor Rubber Products Inc.")), ("PASS", "directory_band_bound"))
        # the PPP legs keep their own FAIL and HELD: the value check runs after them
        self.assertEqual(self.gate(self.row(name="Harbor Rubber Products Holdings Inc")), ("FAIL", "name_not_held"))

    def spelled(self, held_street="88 Quillfeather Ave", quote_street="88 Quillfeather Ave", held_name="Harbor Rubber Products Inc",
                quote_name="Harbor Rubber Products Inc", held_trade=""):
        """gate() on a row quoting quote_name and quote_street against a site and operator holding held_street, held_name and held_trade."""
        return self.gate(self.row(name=quote_name, addr=f"{quote_street}, Akron, OH 44305"), base=[self.site(street=held_street)],
                         orgs=[dict(org_id="O-ONE", legal_name=held_name, trade_names=held_trade)])

    def test_spelling_passes(self):  # Owner ruling 2026-12-06 14:33; SCHEMA v1.22.1. Each plant fails on the v1.22.0 gate (case: it already passed)
        passed = ("PASS", "directory_band_bound")
        for kind, kw in (("street suffix, held long", dict(held_street="88 Quillfeather Avenue")),
                         ("street suffix, quoted long", dict(quote_street="88 Quillfeather Avenue")),
                         ("street direction", dict(held_street="412 North Harlow Rd", quote_street="412 N Harlow Rd")),
                         ("street suffix and direction", dict(held_street="412 N Harlow Rd", quote_street="412 North Harlow Road")),
                         ("street periods", dict(held_street="412 N Harlow Rd", quote_street="412 N. Harlow Rd.")),
                         ("case, street and name", dict(quote_street="88 QUILLFEATHER AVE", quote_name="HARBOR RUBBER PRODUCTS INC")),
                         ("name punctuation", dict(quote_name="Harbor Rubber Products, Inc.")),
                         ("name hyphen", dict(quote_name="Harbor-Rubber Products Inc")),
                         ("& for and", dict(held_name="Harbor and Rubber Products Inc", quote_name="Harbor & Rubber Products Inc")),
                         ("and for &", dict(held_name="Harbor & Rubber Products Inc", quote_name="Harbor and Rubber Products Inc")),
                         ("Incorporated for Inc", dict(quote_name="Harbor Rubber Products Incorporated")),
                         ("Inc for Incorporated", dict(held_name="Harbor Rubber Products Incorporated")),
                         ("Corp for Corporation", dict(held_name="Harbor Rubber Products Corporation", quote_name="Harbor Rubber Products Corp")),
                         ("Company for Co", dict(held_name="Harbor Rubber Products Co", quote_name="Harbor Rubber Products Company")),
                         ("two endings", dict(held_name="Harbor Rubber Co., Inc.", quote_name="Harbor Rubber Company Incorporated")),
                         ("street suffix folds, the suite is exact", dict(held_street="64 Opalreed Road Suite B.1.23", quote_street="64 Opalreed Rd Suite B.1.23")),
                         ("apostrophe typed ' and \u2019", dict(held_name="Harbor's Rubber Products Inc", quote_name="Harbor\u2019s Rubber Products Inc"))):
            with self.subTest(kind):
                self.assertEqual(self.spelled(**kw), passed, kind)

    def test_what_spelling_does_not_fold_stays_held_or_fails(self):  # the guards the fold must not loosen; the same on v1.22.0
        value = "directory_quote_not_held_value"
        for kind, kw in (("an ending on the held side only", dict(quote_name="Harbor Rubber Products")),
                         ("an ending on the quoted side only", dict(held_name="Harbor Rubber Products", quote_name="Harbor Rubber Products Inc")),
                         ("a different ending", dict(quote_name="Harbor Rubber Products LLC")),
                         ("a long ending that is not at the end", dict(held_name="Harbor Company Rubber Inc", quote_name="Harbor Co Rubber Inc")),
                         ("a leading word added", dict(quote_name="The Harbor Rubber Products Inc")),
                         ("an ordinal's suffix cut", dict(held_street="300 5th Ave", quote_street="300 5 Ave")),
                         ("a suite cut with the words after it", dict(held_street="200 Quillfeather Ave Suite 500", quote_street="200 Quillfeather Ave Suite 500 Bay 3")),
                         # Codex #609 round 1, S1: only ASCII punctuation is a space; a symbol and an accent mark are part of the name
                         ("a symbol that is not ASCII punctuation", dict(held_name="Harbor Rubber Products", quote_name="Harbor Rubber Products\u337f")),
                         ("a combining accent", dict(held_name="Aureve", quote_name="Aureve\u0301")),
                         # S2: the suite or unit part is compared as folded text; only the street part cuts periods and reads suffixes
                         ("a period moved inside a suite", dict(held_street="64 Opalreed Road Suite B.12.3", quote_street="64 Opalreed Rd Suite B.1.23")),
                         ("a suffix word inside a suite part", dict(held_street="64 Opalreed Road Suite 7 Bay AVE", quote_street="64 Opalreed Rd Suite 7 Bay AV"))):
            with self.subTest(kind):
                self.assertEqual(self.spelled(**kw), ("HELD", value), kind)
        for kind, kw, reason in (("a different suffix kind", dict(quote_street="88 Quillfeather St"), "street_differs"),
                                 ("a different direction", dict(held_street="412 N Harlow Rd", quote_street="412 S Harlow Rd"), "street_differs"),
                                 ("a different street number", dict(quote_street="90 Quillfeather Ave"), "street_differs"),
                                 ("a reordered street", dict(held_street="412 N Harlow Rd", quote_street="412 Harlow Rd N"), "street_differs"),
                                 ("a reordered name", dict(quote_name="Rubber Harbor Products Inc"), "name_not_held"),
                                 ("a missing name word", dict(quote_name="Harbor Products Inc"), "name_not_held")):
            with self.subTest(kind):
                self.assertEqual(self.spelled(**kw), ("FAIL", reason), kind)

    def test_the_name_results_the_schema_states(self):  # Codex #609 round 1, S5: SCHEMA §4.13 and DECISIONS 2026-12-06 state these; the same on main and here
        for kind, kw, result in (("a name word added", dict(quote_name="Harbor Rubber Products Holdings Inc"), ("FAIL", "name_not_held")),
                                 ("a name word missing", dict(quote_name="Harbor Products Inc"), ("FAIL", "name_not_held")),
                                 ("a leading The added", dict(quote_name="The Harbor Rubber Products Inc"), ("HELD", "directory_quote_not_held_value")),
                                 ("a leading The dropped", dict(held_name="The Harbor Rubber Products Inc"), ("HELD", "directory_quote_not_held_value")),
                                 ("an ending word inside the name", dict(quote_name="Harbor Rubber Company Products Inc"), ("HELD", "directory_quote_not_held_value")),
                                 ("Limited against Ltd", dict(held_name="Harbor Rubber Products Limited", quote_name="Harbor Rubber Products Ltd"), ("FAIL", "name_not_held")),
                                 ("Ltd against Limited", dict(held_name="Harbor Rubber Products Ltd", quote_name="Harbor Rubber Products Limited"), ("FAIL", "name_not_held")),
                                 # Codex #609 round 2, S5: a trade name without the ending lets name_key match; the value check then folds Ltd/Limited (HELD on main)
                                 ("Ltd against Limited, trade name held", dict(held_name="Harbor Rubber Products Limited", held_trade="Harbor Rubber Products",
                                                                             quote_name="Harbor Rubber Products Ltd"), ("PASS", "directory_band_bound")),
                                 ("an apostrophe on one side only", dict(held_name="Harbor's Rubber Products Inc", quote_name="Harbors Rubber Products Inc"), ("FAIL", "name_not_held")),
                                 ("an apostrophe against a space", dict(held_name="Harbor's Rubber Products Inc", quote_name="Harbor s Rubber Products Inc"), ("HELD", "directory_quote_not_held_value"))):
            with self.subTest(kind):
                self.assertEqual(self.spelled(**kw), result, kind)

    def test_the_spelling_keys(self):  # the keys alone; Limited/Ltd reaches the gate only with a trade name without the ending held (above)
        for a, c in (("Harbor Rubber Products Limited", "harbor rubber products ltd"), ("Harbor's Rubber Inc", "HARBORS RUBBER INC"),
                     ("Harbor \u2019s Rubber Inc", "Harbor s Rubber Inc"), ("Harbor Rubber Co., Inc.", "Harbor Rubber Company Incorporated")):
            self.assertEqual(b.name_spelling(a), b.name_spelling(c), (a, c))
        for a, c in (("Harbor Rubber Inc", "Harbor Rubber LLC"), ("Harbor Rubber", "Harbor Rubber Inc"), ("Harbor Company Rubber", "Harbor Co Rubber"),
                     ("Muller Inc", "M\u00fcller Inc"), ("M\u00fcller Inc", "M\u00f6ller Inc"), ("Harbor Rubber Inc", "Rubber Harbor Inc"),
                     ("Harbor Rubber Products", "Harbor Rubber Products\u337f"), ("Aureve", "Aureve\u0301")):  # S1: a symbol and an accent mark stay
            self.assertNotEqual(b.name_spelling(a), b.name_spelling(c), (a, c))
        self.assertEqual(b.name_spelling("..."), "")  # a name of marks only is empty, and an empty name equals no held name
        self.assertEqual(b.street_spelling("412 N. Harlow Rd."), b.street_spelling("412 North Harlow Road"))
        for a, c in (("88 Main St", "88 Main Rd"), ("88 N Main St", "88 S Main St"), ("88 N Main St", "88 Main St N"), ("200 Main St Suite 5", "200 Main St"),
                     ("200 Main St, Suite 5", "200 Main St Suite 5"), ("300 5th Ave", "300 5 Ave"),
                     ("64 Opalreed Rd Suite B.1.23", "64 Opalreed Road Suite B.12.3"), ("64 Opalreed Rd Suite 7 Bay AV", "64 Opalreed Rd Suite 7 Bay AVE")):  # S2
            self.assertNotEqual(b.street_spelling(a), b.street_spelling(c), (a, c))
        self.assertEqual(b.street_spelling("64 Opalreed Rd. Suite B.1.23"), b.street_spelling("64 Opalreed Road Suite B.1.23"))

    def test_a_different_suite_fails_and_the_same_suite_does_not(self):  # Codex #602 round 2, finding 5; SCHEMA §4.13
        slash_a = [self.site(street="200 Quillfeather Ave Suite 500/A")]
        self.assertEqual(self.gate(self.row(addr="200 Quillfeather Ave Suite 500/B, Akron, OH 44305"), base=slash_a), ("FAIL", "unit_differs"), "500/B for 500/A")
        self.assertEqual(self.gate(self.row(addr="200 Quillfeather Ave Suite 500/A, Akron, OH 44305"), base=slash_a), ("PASS", "directory_band_bound"), "500/A for 500/A")
        suite = [self.site(street="200 Quillfeather Ave Suite 500")]
        self.assertEqual(self.gate(self.row(addr="200 Quillfeather Ave Suite 500 headcount 25, Akron, OH 44305"), base=suite),
                         ("HELD", "directory_quote_not_held_value"), "the same suite with extra words stays HELD")
        self.held(self.row(addr="200 Quillfeather Ave, Akron, OH 44305"), "designator_not_on_both_sides", base=slash_a)  # a suite on the record side only
        self.held(self.row(addr="200 Quillfeather Ave Suite 500/A, Akron, OH 44305"), "designator_not_on_both_sides", base=[self.site(street="200 Quillfeather Ave")])
        self.assertNotEqual(self.gate(self.row(addr="200 Quillfeather Ave Ste. 500, Akron, OH 44305"), base=suite)[0], "FAIL", "Ste. 500 is Suite 500")

    def test_nothing_rides_along_in_any_cell(self):  # Codex #602 round 2, finding 1
        wide = self.row()
        wide[None] = ["employee count: 25"]  # csv.DictReader keeps a 13th cell under the None key
        short = self.row(role=None)  # and a missing cell is None
        for what, row, reason in (("13th cell", wide, "directory_row_width"), ("short row", short, "directory_row_width"),
                                  ("URL leading created_by", dict(self.row(), created_by="https://example.org/profile test"), "directory_url"),
                                  ("URL in created_by", dict(self.row(), created_by="test; see http://example.org"), "directory_url"),
                                  ("bare www in created_by", dict(self.row(), created_by="www.example.org"), "directory_url"),
                                  ("URL in the company name", self.row(name="https://example.org Harbor Rubber Products Inc"), "directory_url")):
            with self.subTest(what):
                self.assertEqual(self.gate(row), ("UNINSPECTABLE", reason), what)

    def test_a_named_column_or_a_value_in_created_by_is_off_form(self):  # Codex #602 round 3, finding G1
        for what, row, reason in (("named column", dict(self.row(), employee_count="25"), "directory_row_width"),
                                  ("headcount in created_by", dict(self.row(), created_by="employee_count=25 review-fixture"), "directory_created_by"),
                                  ("harness word naming no family", dict(self.row(), created_by="employees-25 review-fixture"), "directory_created_by"),
                                  ("ftp URL in created_by", dict(self.row(), created_by="ftp://example.org/profile review-fixture"), "directory_url"),
                                  ("mailto in created_by", dict(self.row(), created_by="mailto:desk review-fixture"), "directory_url"),
                                  ("harness words of no family", dict(self.row(), created_by="code-cli review-fixture"), "directory_created_by"),
                                  ("model name inside a harness word", dict(self.row(), created_by="codex-employees-25 review-fixture"), "directory_created_by")):
            with self.subTest(what):
                self.assertEqual(self.gate(row), ("UNINSPECTABLE", reason), what)
        for label in ("claude dataaxle-band-fill-2026-12-06", "codex lane-a", "claude-code lane-b", "gemini-cli lane-c", "review-fixture"):
            self.assertEqual(self.gate(dict(self.row(), created_by=label)), ("PASS", "directory_band_bound"), f"plain label {label}")

    def test_an_at_column_fails_closed(self):  # Codex #602 round 4, finding 2: the loader overwrote an _at column
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / "data").mkdir()
            old_tree = b.TREE
            try:
                b.TREE = Path(tmp)
                header = ",".join([*b.EVIDENCE_HEADER, "_at"])
                (Path(tmp) / "data" / "evidence_t.csv").write_text(header + "\n" + ",".join(["x"] * 12 + ["employee_count=25"]) + "\n", encoding="utf-8")
                with self.assertRaises(subprocess.CalledProcessError, msg="an _at column was read"):
                    b.rows(None, "evidence_*.csv")
                (Path(tmp) / "data" / "evidence_t.csv").write_text(",".join(b.EVIDENCE_HEADER) + "\n" + ",".join(["x"] * 12) + "\n", encoding="utf-8")
                self.assertEqual(len(b.rows(None, "evidence_*.csv")), 1)
            finally:
                b.TREE = old_tree

    def test_every_cited_row_counts_whatever_the_order(self):  # Codex #602 round 3, finding G2
        other, path = self.site("S-TWO", street="90 Quillfeather Ave"), "raw/data-axle/snap-2026-12-05/oh-akron.csv"
        for what, theirs in (("row 18 then row 17", self.REF.replace("row 17)", f"row 18; {path} row 17)")),
                             ("row 17 then row 18", self.REF.replace("row 17)", f"row 17; {path} row 18)"))):
            with self.subTest(what):
                elsewhere = dict(self.row(rid="S-TWO", eid="EVD-T2"), source_ref=theirs)
                self.held(self.row(), "directory_locator_cited_for_another_record", base=[self.site(), other], base_rows=[elsewhere])

    def test_fullwidth_digits_and_the_placeholder_never_bind(self):  # Codex #602 round 3, finding G4
        fw_zero, fw_44305 = "\uff10" * 5, "\uff14\uff14\uff13\uff10\uff15"
        self.assertEqual(self.gate(self.row(addr=f"88 Quillfeather Ave, Akron, OH {fw_zero}"), base=[self.site(zip_=fw_zero)]),
                         ("UNINSPECTABLE", "directory_claim_detail"), "fullwidth zeros quoted")
        self.held(self.row(), "directory_record_street_city_or_zip_unreadable", base=[self.site(zip_=fw_44305)])  # a fullwidth ZIP held
        self.assertEqual(b.directory_form_problem(self.row(addr="88 Quillfeather Ave, Akron, OH 00000"), zip_required=True),
                         "directory_claim_detail", "the placeholder quoted gets no validator exception")

    def test_the_same_private_row_cited_for_two_sites_is_held_whatever_the_date_or_spelling(self):  # Codex #602 round 2, finding 2
        other = self.site("S-TWO", street="90 Quillfeather Ave")
        two = dict(base=[self.site(), other])
        for what, ours, theirs in (("another read date", self.REF, self.REF.replace("read 2026-12-05;", "read 2026-12-04;")),
                                   ("row 41 and row 041", self.REF.replace("row 17", "row 41"), self.REF.replace("row 17", "row 041")),
                                   ("row 17 and row 0017", self.REF, self.REF.replace("row 17", "row 0017"))):
            with self.subTest(what):
                elsewhere = dict(self.row(rid="S-TWO", eid="EVD-T2"), source_ref=theirs)
                self.held(self.row(ref=ours), "directory_locator_cited_for_another_record", others=[elsewhere], **two)
                self.held(self.row(ref=ours), "directory_locator_cited_for_another_record", base_rows=[elsewhere], **two)
        self.assertEqual(self.gate(self.row(ref=self.REF.replace("row 17", "row 41")), base=[self.site(), other],
                                   others=[dict(self.row(rid="S-TWO", eid="EVD-T2"), source_ref=self.REF.replace("row 17", "row 42"))]),
                         ("PASS", "directory_band_bound"), "row 42 is another row")
        self.assertEqual(self.gate(self.row(ref=self.REF.replace("raw/data-axle/snap-2026-12-05/oh-akron.csv", "raw/data-axle/snap-2026-12-05/oh-canton.csv")),
                                   base=[self.site(), other], others=[dict(self.row(rid="S-TWO", eid="EVD-T2"))]),
                         ("PASS", "directory_band_bound"), "the same row number in another file is another row")

    def test_the_name_is_a_literal_held_name_never_a_derived_alias_or_an_office_name(self):  # Codex #602 round 2, finding 3
        held = [dict(org_id="O-ONE", legal_name="Quillfeather Resin LLC dba Quill (East) Works", trade_names="")]
        self.held(self.row(name="Quill Works"), "directory_quote_not_held_value", orgs=held)  # the alias helper makes "Quill Works" out of the DBA
        self.assertEqual(self.gate(self.row(name="Quillfeather Resin LLC dba Quill (East) Works"), orgs=held), ("PASS", "directory_band_bound"), "the stored text")
        trade = [dict(org_id="O-ONE", legal_name="Quillfeather Resin LLC", trade_names="Old Quill Works;  Quill  Works ; ")]
        self.assertEqual(self.gate(self.row(name="quill works"), orgs=trade), ("PASS", "directory_band_bound"), "a trade name, split on ';' and folded")
        office = [dict(org_id="O-ONE", legal_name="Quillfeather Institute", record_grain="office", office_name="Quill Works")]
        self.held(self.row(name="Quill Works"), "directory_quote_not_held_value", orgs=[], eco=office)  # held only as an ecosystem office_name
        self.assertEqual(self.gate(self.row(name="Quillfeather Institute"), orgs=[], eco=office), ("PASS", "directory_band_bound"), "its legal name")

    def test_the_unknown_zip_placeholder_is_unreadable(self):  # Codex #602 round 2, finding 4
        self.held(self.row(addr="88 Quillfeather Ave, Akron, OH 00000"), "directory_record_street_city_or_zip_unreadable", base=[self.site(zip_="00000")])
        for zip_ in ("0000", "00000-0000", "4430", "ABCDE", " "):
            with self.subTest(zip_):
                self.held(self.row(), "directory_record_street_city_or_zip_unreadable", base=[self.site(zip_=zip_)])

    def test_the_street_group_holds_no_comma(self):
        for addr in ("88 Quillfeather Ave, Akron, Township of, OH 44305", "88 Quillfeather Ave, Suite 500, Akron, OH 44305"):
            self.assertEqual(self.gate(self.row(addr=addr)), ("UNINSPECTABLE", "directory_claim_detail"), addr)
        comma = [self.site(street="200 Quillfeather Ave, Suite 500")]  # a held street with a comma has no quote that can equal it
        self.assertEqual(self.gate(self.row(addr="200 Quillfeather Ave Suite 500, Akron, OH 44305"), base=comma)[0], "HELD")

    def test_the_name_must_be_held_at_the_base_and_at_the_head(self):  # Codex #602 finding 2
        llc = [dict(self.ORGS[0], legal_name="Harbor Rubber Products LLC")]
        self.held(self.row(name="Harbor Rubber Products LLC"), "directory_identity_changed_in_pr", orgs=self.ORGS, head_orgs=llc + self.ORGS[1:])
        self.held(self.row(name="Harbor Rubber Products Inc"), "directory_identity_changed_in_pr", orgs=self.ORGS, head_orgs=llc + self.ORGS[1:])
        added = [dict(self.ORGS[0], trade_names="Lakeside Rubber Works; Anchor Tire")]  # a name added for the operator in this PR
        self.held(self.row(), "directory_identity_changed_in_pr", orgs=self.ORGS, head_orgs=added + self.ORGS[1:])  # the quote uses a name held at both
        self.held(self.row(name="Anchor Tire"), "directory_identity_changed_in_pr", orgs=self.ORGS, head_orgs=added + self.ORGS[1:])

    def test_a_record_field_that_cannot_be_read_never_passes(self):  # Codex #602 finding 3
        self.held(self.row(), "directory_record_street_city_or_zip_unreadable", base=[self.site(zip_="44x305")])  # zip5 would read 44305
        self.held(self.row(), "directory_record_street_city_or_zip_unreadable", base=[self.site(zip_="44305-12")])
        no_band = self.site()
        del no_band["employee_band_site"]
        self.held(self.row(), "directory_band_field_absent_at_base", base=[no_band])
        for tier in ("", " ", "X", "u"):
            self.held(self.row(), "directory_record_tier_unreadable", base=[self.site(tier=tier)])

    def test_one_cited_row_fills_one_site(self):  # Codex #602 finding 4
        other = self.site("S-TWO", street="90 Quillfeather Ave")
        elsewhere = dict(self.row(rid="S-TWO", eid="EVD-T2"))  # the same locator cited for another record, in this tree
        self.held(self.row(), "directory_locator_cited_for_another_record", base=[self.site(), other], others=[elsewhere])
        self.held(self.row(), "directory_locator_cited_for_another_record", base=[self.site(), other], others=[dict(elsewhere, record_id="S-NONE")])
        self.held(self.row(), "directory_locator_cited_for_another_record", base=[self.site(), other], base_rows=[elsewhere])  # a base row counts too
        self.assertEqual(self.gate(self.row(), base=[self.site(), other], others=[dict(elsewhere, source_ref=self.REF.replace("row 17", "row 18"))]),
                         ("PASS", "directory_band_bound"))  # another locator is another row
        self.assertEqual(self.gate(self.row(), base=[self.site(), other], others=[dict(elsewhere, record_id="S-ONE")]), ("PASS", "directory_band_bound"))

    def test_the_same_quote_on_a_site_of_another_tier_is_held(self):  # Codex #602 finding 4: the other site is judged on identity alone
        for tier, effect in (("U", "supports_C"), ("C", "supports_U")):
            twin = self.site("S-TWO", tier=tier)
            self.held(self.row(effect="supports_C"), "passes_on_two_records", base=[self.site(), twin])
        self.held(self.row(effect="supports_U"), "passes_on_two_records", base=[self.site(tier="U"), self.site("S-TWO", tier="C")])

    def test_nothing_rides_along_in_notes_role_or_date(self):  # Codex #602 finding 5
        for what, row in (("a URL in notes", self.row(notes="https://example.org/profile")), ("a headcount in notes", self.row(notes="employee count: 25")),
                          ("address_role", self.row(role="physical")), ("another observed date", self.row(observed="2026-12-04")),
                          ("no observed date", self.row(observed=""))):
            with self.subTest(what):
                self.assertEqual(self.gate(row)[0], "UNINSPECTABLE")
        self.assertEqual(self.gate(self.row(notes="https://example.org/profile")), ("UNINSPECTABLE", "directory_notes"))
        self.assertEqual(self.gate(self.row(role="physical")), ("UNINSPECTABLE", "directory_address_role"))
        self.assertEqual(self.gate(self.row(observed="2026-12-04")), ("UNINSPECTABLE", "directory_observed_date"))

    def test_a_blank_quoted_field_is_off_form(self):
        for kw in (dict(name=" "), dict(addr=" , Akron, OH 44305"), dict(addr="88 Quillfeather Ave,  , OH 44305")):
            self.assertEqual(self.gate(self.row(**kw)), ("UNINSPECTABLE", "directory_claim_detail"), kw)

    def test_a_same_pr_edit_of_the_site_or_operator_is_held_never_failed(self):
        for what, base, head in (
                ("street supplied", [self.site(street="")], [self.site()]), ("street changed", [self.site(street="89 Quillfeather Ave")], [self.site()]),
                ("city supplied", [self.site(city="")], [self.site()]), ("city changed", [self.site(city="Canton")], [self.site()]),
                ("zip supplied", [self.site(zip_="")], [self.site()]), ("zip changed", [self.site(zip_="44306")], [self.site()]),
                ("tier changed", [self.site(tier="C")], [self.site(tier="B")]), ("state changed", [self.site()], [dict(self.site(), state="PA")])):
            with self.subTest(what):
                self.held(self.row(), "directory_identity_changed_in_pr", base=base, head=head)
        # Codex #602 finding 7: the quote equals the base and the head street changed: HELD, not FAIL street_differs
        self.held(self.row(), "directory_identity_changed_in_pr", base=[self.site()], head=[self.site(street="90 Quillfeather Ave")])
        self.held(self.row(addr="90 Quillfeather Ave, Akron, OH 44305"), "directory_identity_changed_in_pr", base=[self.site()],
                  head=[self.site(street="90 Quillfeather Ave")])  # the quote equals the head and not the base
        self.held(self.row(), "directory_identity_changed_in_pr", base=[self.site()], head=[self.site(oid="O-TWO")])  # same name, another operator

    def test_the_base_verdict_stands_when_nothing_in_the_identity_changed(self):
        self.assertEqual(self.gate(self.row(addr="90 Quillfeather Ave, Akron, OH 44305")), ("FAIL", "street_differs"))
        twin = [self.site(), self.site("S-TWO")]  # a twin site at the base that the head no longer holds: the base verdict (HELD) stands
        self.held(self.row(), "passes_on_two_records", base=twin, head=[self.site()])
        self.held(self.row(), "passes_on_two_records", base=[self.site()], head=twin)  # a twin added at the head: PASS needs PASS at both

    def test_band_already_set_at_the_base_is_held(self):
        for band in ("10-49", "50-99", "unknown"):
            self.held(self.row(), "directory_band_not_blank_at_base", base=[self.site(band=band)])

    def test_site_not_held_at_the_base_is_held(self):
        other = self.site("S-OTHER", street="5 Other Rd")
        self.held(self.row(), "directory_site_not_at_base", base=[other], head=[other, self.site()])  # S-ONE is new in this PR

    def test_only_employee_band_site_on_a_site_row(self):
        self.assertEqual(self.gate(self.row(field="employee_band_ohio")), ("UNINSPECTABLE", "directory_claim_detail"))
        self.assertEqual(self.gate(self.row(rid="O-ONE", table="organizations")), ("UNINSPECTABLE", "directory_record_table"))
        self.assertEqual(self.gate(self.row(band="unknown")), ("UNINSPECTABLE", "directory_claim_detail"))  # a §4.4 band, not "unknown"

    def test_tier_effect_ceiling(self):
        for effect in ("supports_B", "supports_A"):
            self.assertEqual(self.gate(self.row(effect=effect)), ("FAIL", "directory_tier_effect_above_ceiling"), effect)
        self.assertEqual(self.gate(self.row(effect="supports_C"), base=[self.site(tier="U")]), ("FAIL", "directory_tier_effect_above_ceiling"))  # a tier-U record takes supports_U
        self.assertEqual(self.gate(self.row(effect="contradicts")), ("UNINSPECTABLE", "directory_tier_effect"))
        self.held(self.row(effect="supports_U"), "directory_supports_u_off_tier_u")  # tier C record

    def test_source_ref_form(self):
        for ref in (self.REF.replace("2026-12-05;", "2026-13-45;"), self.REF.replace("2026-12-05;", "2026-02-30;"),  # not a date
                    self.REF.replace("raw/data-axle/", "raw/other/"), self.REF.replace("raw/data-axle/snap-2026-12-05", "raw/data-axle/.."),
                    self.REF.replace("raw/data-axle/snap-2026-12-05/oh-akron.csv", "oh-akron.csv"), "https://example.org/raw/data-axle/x/y",
                    self.REF.replace(" row 17", ""), self.REF.replace("library access", "web"), self.REF + " extra",
                    self.REF.replace(" row 17", " row ten"), self.REF.replace(" row 17", " row 1x"), self.REF.replace(" row 17", " row -3"),  # the row number is digits
                    self.REF.replace(" row 17", " row 017"), self.REF.replace(" row 17", " row 00"),  # without a leading zero
                    self.REF.replace("oh-akron.csv", "ZoomInfo.csv"), self.REF.replace("snap-2026-12-05", "zoominfo-2026"),  # no licensed name in the locator
                    self.REF.replace("raw/data-axle/snap-2026-12-05/oh-akron.csv", "raw/data-axle/a/b/c.csv")):
            self.assertEqual(self.gate(self.row(ref=ref)), ("UNINSPECTABLE", "directory_source_ref"), ref)

    def test_a_headcount_or_any_extra_field_in_the_quote(self):
        for tail in ("; employees: 25", "; location_employee_size_range: 20 to 49", " (25 employees)", "; naics: 326199", "; sales_volume: 1000000"):
            self.assertEqual(self.gate(self.row(tail=tail)), ("UNINSPECTABLE", "directory_claim_detail"), tail)
        self.assertEqual(self.gate(self.row(label="directory location employee size range 20 to 49"))[0], "UNINSPECTABLE")

    def test_the_same_quote_on_two_sites_is_held(self):
        two = [self.site(), self.site("S-TWO")]
        self.held(self.row(), "passes_on_two_records", base=two)

    def test_other_directory_rows_stay_unread(self):  # the Data Axle prefix alone opens nothing
        self.assertEqual(self.gate(self.row(claim="address"))[:1], ("UNINSPECTABLE",))
        self.assertEqual(self.gate(self.row(cls="registry")), ("UNINSPECTABLE", "unknown_source_family"))
        self.assertEqual(self.gate(self.row(cls="registry", claim="address")), ("UNINSPECTABLE", "unknown_source_family"))
        self.assertEqual(self.gate(self.row(ref=SbaPppRoute.SRC, detail="synthetic; quote: " + SbaPppRoute.OK))[0], "UNINSPECTABLE")

    def test_the_pr_gate_end_to_end(self):
        def run(row, base_sites, head_sites):
            base, head = b.Index(base_sites, self.ORGS), b.Index(head_sites, self.ORGS)
            rows = lambda ref, table: [] if table == "archive_links.csv" or ref == "base" else [row]
            with (patch.object(b, "resolve_base", return_value="base"), patch.object(b.facts, "texts", return_value={}), patch.object(b, "rows", side_effect=rows),
                  patch.object(b.Index, "load", side_effect=lambda ref=None: base if ref == "base" else head),
                  contextlib.redirect_stdout(io.StringIO()) as out):
                return b.main(["--verify-proofs", "base"]), out.getvalue()
        filled = [self.site(band="10-49")]  # the fill PR sets the band
        self.assertEqual(run(self.row(), [self.site()], filled)[0], 0)
        status, out = run(self.row(), [self.site(street="")], filled[:1])  # the same PR supplies the street
        self.assertEqual(status, 1, out)
        self.assertIn("directory_identity_changed_in_pr", out)


class _Public(str):
    """Stands in for ipaddress.ip_address: calls every address public so a loopback server can play a web host."""
    is_global, is_multicast, version = True, False, 4


class DeclaredUserAgent(unittest.TestCase):
    """fetch_url reads under site_corpus.UA and refuses LinkedIn pages site_corpus refuses (owner ruling 2026-12-03,
    "Route through site_corpus"); vetting, pinning, status 200 only and no redirects stay as they were."""
    parallel_safe = True
    URL = "http://pages.example/ua"

    @contextlib.contextmanager
    def web(self, vetted=True):
        """A real HTTP server on 127.0.0.1; `seen` lists the (path, User-Agent, Host) of each request it gets.
        Every name resolves to loopback and every connection goes to that server. With vetted=True the address
        check is patched to call loopback public, for this test only; vetted=False leaves the real check in place."""
        seen = []

        class Handler(http.server.BaseHTTPRequestHandler):
            def do_GET(self):
                seen.append((self.path, self.headers.get("User-Agent"), self.headers.get("Host")))
                self.send_response(301 if self.path == "/moved" else 200)
                if self.path == "/moved":
                    self.send_header("Location", "/final")
                self.send_header("Content-Length", "2")
                self.end_headers()
                self.wfile.write(b"ok")

            def log_message(self, *args):
                pass

        server = http.server.HTTPServer(("127.0.0.1", 0), Handler)
        threading.Thread(target=server.serve_forever, daemon=True).start()

        def dial(addr, timeout=None, source=None):
            conn = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            conn.settimeout(timeout)
            conn.connect(("127.0.0.1", server.server_address[1]))
            return conn

        try:
            with contextlib.ExitStack() as stack:
                stack.enter_context(patch.object(
                    b.socket, "getaddrinfo", lambda host, port, type=0: [(None, None, None, None, ("127.0.0.1", port))]))
                stack.enter_context(patch.object(b.socket, "create_connection", dial))
                if vetted:
                    stack.enter_context(patch.object(b, "ipaddress", types.SimpleNamespace(ip_address=_Public)))
                yield seen
        finally:
            server.shutdown()
            server.server_close()

    def test_declared_user_agent_is_sent(self):
        with self.web() as seen:
            self.assertEqual(b.fetch_url(self.URL), b"ok")
        # The Host header keeps the URL's hostname while the connection goes to the vetted address.
        self.assertEqual(seen, [("/ua", site_corpus.UA, "pages.example")])

    def test_only_the_sec_gets_the_contact_name(self):
        for host, agent in (("www.sec.gov", b.SEC_UA), ("data.sec.gov", b.SEC_UA), ("sec.gov.example", site_corpus.UA)):
            with self.subTest(host), self.web() as seen:
                b.fetch_url(f"http://{host}/ua")
                self.assertEqual(seen, [("/ua", agent, host)])

    def test_linkedin_non_company_pages_refused_before_any_call(self):
        refused = ("https://www.linkedin.com/in/someone", "https://www.linkedin.com/pub/someone/1/2/3",
                   "https://www.linkedin.com/company/", "https://lnkd.in/abc", "https://r.jina.ai/https://www.linkedin.com/in/x")
        with (patch.object(b.socket, "getaddrinfo", side_effect=AssertionError("DNS call")) as dns,
              patch.object(b.socket, "create_connection", side_effect=AssertionError("socket call")) as dial,
              patch.object(b.http.client, "HTTPSConnection") as https, patch.object(b.http.client, "HTTPConnection") as http_):
            for url in refused:
                with self.subTest(url=url), self.assertRaisesRegex(ValueError, "LinkedIn"):
                    b.fetch_url(url)
            for call in (dns, dial, https, http_):
                call.assert_not_called()
            # A company page is not refused by this rule: the fetch goes on to the address check and the connection.
            dns.side_effect = None
            dns.return_value = [(None, None, None, None, ("93.184.216.34", 443))]
            response = https.return_value.getresponse.return_value.__enter__.return_value
            response.status, response.read.return_value = 200, b"<p>x</p>"
            response.getheader.return_value = ""
            self.assertEqual(b.fetch_url("https://www.linkedin.com/company/acme-polymer/about"), b"<p>x</p>")
            https.assert_called_once()

    def test_private_address_still_refused(self):
        with self.web(vetted=False) as seen:
            with self.assertRaisesRegex(ValueError, "public unicast"):
                b.fetch_url(self.URL)
            self.assertEqual(seen, [], "the server was contacted")

    def test_redirect_still_not_followed(self):
        with self.web() as seen:
            with self.assertRaisesRegex(ValueError, "capture returned HTTP 301"):
                b.fetch_url("http://pages.example/moved")
        self.assertEqual([path for path, _, _ in seen], ["/moved"])


if __name__ == "__main__":
    unittest.main()
