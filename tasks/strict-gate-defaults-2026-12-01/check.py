#!/usr/bin/env python3
"""Offline admission replay for the strict gate. All records and quotes are synthetic."""
import argparse
import contextlib
import csv
import io
import sys
import tempfile
from datetime import date
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))
import check_evidence_binding as gate

AS_OF = date(2026, 12, 1)


def fixtures():
    owner = dict(org_id="O", legal_name="Fictional Resin Works LLC")
    site = dict(site_id="S", org_id="O", site_name="Fictional Molding Division", street_address="1 Test Rd",
                city="Akron", state="OH", zip="44305", country="US", operating_status="active")
    other_owner = dict(owner, org_id="M", legal_name="Fictional Multiple Sites Inc")
    idx = gate.Index([site, dict(site, site_id="M1", org_id="M", street_address="2 Test Rd"),
                      dict(site, site_id="M2", org_id="M", street_address="3 Test Rd")], [owner, other_owner])
    address = "1 Test Rd, Akron, OH 44305"
    ita_ref = "OSHA ITA Form 300A CY2023 establishment 12345"
    ita_quote = f"{owner['legal_name']}, {address}"
    ita = dict(source_ref=ita_ref, source_class="government_filing", claim_detail="quote: " + ita_quote,
               record_table="sites", record_id="S", claim_type="size_band", observed_date="2026-11-30",
               created_by="strict-gate-defaults-2026-12-01")
    org = dict(ita, record_table="organizations", record_id="O")
    echo = dict(org, source_ref="EPA ECHO RCRAInfo facility OHD000000001", source_class="registry",
                claim_type="existence", claim_detail=f"quote: {owner['legal_name']}; {address}; FRS registry")
    ppp = dict(org, source_ref="SBA PPP LoanNumber 0000000123 (public_150k_plus_240930.csv, release 2024-09-30)",
               observed_date="2020-04-05",
               claim_detail=f"quote: borrower_name: {owner['legal_name']}; business_type: Corporation; address: {address}")

    plants = [
        ("a-id", ita, {"source_ref": ita_ref.removesuffix(" establishment 12345")}, "a:record_id_missing"),
        ("a-period", ita, {"source_ref": ita_ref.replace(" CY2023", ""),
                           "claim_detail": ita["claim_detail"].replace("quote:", "source date 2023-12-31; quote:")},
         "a:period_missing"),
        ("b-site-city", ita, {"claim_detail": "quote: " + ita_quote.replace("Akron", "Canton")}, "b:city_differs"),
        ("b-site-zip", ita, {"claim_detail": "quote: " + ita_quote.replace("44305", "44306")}, "b:zip_differs"),
        ("b-org-city", org, {"claim_detail": "quote: " + ita_quote.replace("Akron", "Canton")}, "b:city_differs"),
        ("b-org-zip", org, {"claim_detail": "quote: " + ita_quote.replace("44305", "44306")}, "b:zip_differs"),
        ("b-org-multiple", org, {"record_id": "M", "claim_detail": "quote: " + ita_quote.replace(
            owner["legal_name"], other_owner["legal_name"]).replace("1 Test", "2 Test")}, "b:not_one_active_site"),
        ("c-site-label", ita, {"claim_detail": "quote: " + ita_quote.replace(owner["legal_name"], site["site_name"])},
         "c:name_not_an_operator_name"),
        ("d-class", ita, {"source_class": "registry"}, "d:class_registry_not_government_filing"),
        ("e-old-echo", echo, {"observed_date": "2016-11-30"}, "e:older_than_10y"),
        ("e-old-ita", ita, {"source_ref": ita_ref.replace("CY2023", "CY2015")}, "e:older_than_10y"),
    ]

    def row(label, ev):
        return dict(ev, evidence_id=label, _at="synthetic fixture")

    changed = {label: row(label, original | changes) for label, original, changes, _ in plants}
    controls = {label: row(label, ev) for label, ev in (("pass-ita", ita), ("pass-ppp", ppp), ("pass-echo", echo))}
    unchanged = row("untouched", changed["e-old-echo"])
    base = [unchanged, row("d-class", ita)]  # exercise an edit as well as new rows
    head = [unchanged, *changed.values(), *controls.values()]
    expected = {label: ("HELD" if label == "b-org-multiple" else "FAIL", "strict:" + reason)
                for label, _, _, reason in plants}
    return idx, base, head, expected, controls


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--original", action="store_true", help="expect the original gate to pass all plants")
    args = parser.parse_args()
    idx, base, head, plants, controls = fixtures()
    with tempfile.TemporaryDirectory() as work:
        out = Path(work) / "verdicts.csv"
        with patch.object(gate, "resolve_base", return_value="fixture-base"), \
             patch.object(gate, "rows", side_effect=lambda ref, pattern: (
                 (base if ref else head) if pattern == "evidence_*.csv" else [])), \
             patch.object(gate.Index, "load", return_value=idx), \
             patch.object(gate, "date", wraps=date) as clock, \
             patch.object(gate, "fetch_url", side_effect=AssertionError("unexpected fetch")), \
             contextlib.redirect_stdout(io.StringIO()):
            clock.today.return_value = AS_OF
            code = gate.main(["--new-since", "fixture-base", "--out", str(out)])
        with out.open(newline="") as handle:
            verdicts = {r["evidence_id"]: (r["verdict"], r["reason"]) for r in csv.DictReader(handle)}
    assert verdicts.keys() == plants.keys() | controls.keys(), verdicts.keys()
    for ev in head[1:]:
        assert gate.judge(ev, idx)[0] == "PASS", ev["evidence_id"]
    for label, expected in plants.items():
        got = verdicts[label]
        assert (got[0] == "PASS" if args.original else got == expected), (label, got, expected)
    for label in controls:
        assert verdicts[label][0] == "PASS", (label, verdicts[label])
    assert code == (0 if args.original else 1), code
    print(f"{'Original gate passed' if args.original else 'Strict gate caught'} {len(plants)}/{len(plants)} plants. "
          f"{len(controls)}/{len(controls)} controls passed. Untouched row was outside the gate.")


if __name__ == "__main__":
    main()
