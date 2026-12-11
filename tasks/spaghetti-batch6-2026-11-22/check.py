"""Replay only the two SITE-003327 restorations. Pass the atlas-store root as --store."""
import argparse
import csv
import hashlib
import io
import json
import subprocess
import sys
import zipfile
from datetime import date, datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import check_evidence_binding as gate
from matching import same_street
from regions import PIC18

BASE = "eeff10ea70baa751e5feeb246cdc03a600e8334d"
ORIGINAL = "1783491852856c25828da494f4c1fb6f08d52f47"
SHARD = "data/evidence_sites_OH.csv"
DEBT = "scripts/validate_debt_baseline.json"
REVERT = ROOT / "tasks/revert-batches-5-6-2026-11-22"
IDS = ("EVD-438409", "EVD-438410")
SITE, OWNER = "SITE-003327", "ORG-003030"
HANDLER, FRS = "OHR000223412", "110071531869"
ECHO = "raw/echo/2026-11-22-archive-snapshot"
RCRA = ECHO + "/raw/rcra_downloads.zip"
LINKS = ECHO + "/raw/frs_downloads.zip"
STATE = "raw/epa-frs/2026-11-20-state-single/state_single_oh.zip"
LOG = ECHO + "/download.log"


def require(condition, problem):
    if not condition:
        raise ValueError(problem)


def at(ref, path):
    return subprocess.check_output(["git", "show", f"{ref}:{path}"], cwd=ROOT)


def inputs(store):
    with (store / "INDEX.csv").open(encoding="utf-8-sig", newline="") as f:
        index = list(csv.DictReader(f))
    manifest = (store / "raw/MANIFEST.sha256").read_text().splitlines()
    lines = (HERE / "INPUTS.sha256").read_text().splitlines()
    require(len(lines) == 4, "expected four inputs")
    for name, line in zip((RCRA, LINKS, STATE, LOG), lines):
        _, source, snapshot, *_ = name.split("/")
        handling = [r["handling"] for r in index if r["source"] == source and r["snapshot"] == snapshot]
        require(handling == ["public"], f"unapproved input {name}")
        with (store / name).open("rb") as f:
            digest = hashlib.file_digest(f, "sha256").hexdigest()
        require(line == f"{digest}  {name}" and f"{digest}  ./{name[4:]}" in manifest, f"hash mismatch {name}")


def matches(archive, member, field, value):
    with archive.open(member) as stream:
        reader = csv.reader(io.TextIOWrapper(stream, encoding="latin1", newline=""))
        header = next(reader)
        pos = header.index(field)
        hits = []
        for row in reader:
            if row[pos].strip() == value:
                hits.append(dict(zip(header, map(str.strip, row), strict=True)))
        print(f"{member}: {len(hits)} match(es) for {value}")
        return hits


def witness(store):
    inputs(store)
    line, = [s for s in (store / LOG).read_text().splitlines() if s.startswith("== rcra_downloads.zip ")]
    observed = datetime.fromisoformat(line.split()[-1]).date().isoformat()
    with zipfile.ZipFile(store / RCRA) as z:
        facility, = matches(z, "RCRA_FACILITIES.csv", "ID_NUMBER", HANDLER)
        # This handler has no dated events or code. Any hit invalidates this undated-record replay.
        for kind in ("NAICS", "EVALUATIONS", "ENFORCEMENTS", "VIOLATIONS"):
            require(not matches(z, f"RCRA_{kind}.csv", "ID_NUMBER", HANDLER), f"unexpected {kind}")
    with zipfile.ZipFile(store / LINKS) as z:
        link, = matches(z, "FRS_PROGRAM_LINKS.csv", "PGM_SYS_ID", HANDLER)
    with zipfile.ZipFile(store / STATE) as z:
        state, = matches(z, "STATE_SINGLE_OH.CSV", "REGISTRY_ID", FRS)
    require(link["PGM_SYS_ACRNM"] == "RCRAINFO" and link["REGISTRY_ID"] == FRS, "wrong program link")
    require("RCRAINFO:" + HANDLER in map(str.strip, state["PGM_SYS_ACRNMS"].split(",")), "wrong Ohio crosswalk")
    require(facility["ACTIVITY_LOCATION"] == facility["STATE_CODE"] == "OH", "wrong activity state")
    for rec in (link, state):
        for key, col in (("PRIMARY_NAME", "FACILITY_NAME"), ("LOCATION_ADDRESS", "STREET_ADDRESS"),
                         ("CITY_NAME", "CITY_NAME"), ("STATE_CODE", "STATE_CODE"), ("POSTAL_CODE", "ZIP_CODE")):
            require(rec[key] == facility[col], f"FRS mismatch on {key}")
    return facility, observed


def expected_rows(facility, observed, idx):
    site = idx.record("sites", SITE)
    require(site["org_id"] == OWNER and site["verification_tier"] == "B", "wrong operator or tier")
    name = idx.orgs[OWNER]["legal_name"]
    require(gate.name_key(name) == gate.name_key(facility["FACILITY_NAME"]), "operator mismatch")
    require(same_street(site["street_address"], facility["STREET_ADDRESS"]), "street mismatch")
    require(site["state"] == "OH" and site["county"] in PIC18 and site["city"].upper() == facility["CITY_NAME"]
            and site["zip"] == facility["ZIP_CODE"], "locality mismatch")
    quote = ("{FACILITY_NAME}; {STREET_ADDRESS}, {CITY_NAME}, {STATE_CODE} {ZIP_CODE}; "
             f"FRS registry {FRS}; RCRAInfo handler {HANDLER}; "
             "status: generator={FED_WASTE_GENERATOR}; transporter={TRANSPORTER}; "
             "active_site={ACTIVE_SITE}; tsdf={OPERATING_TSDF}; match: normalized name + street + city/state"
             ).format(**facility)
    address = "street_address {street_address}, {city}, {state} {zip}".format(**site)
    return [dict(evidence_id=eid, record_table="sites", record_id=SITE, claim_type=claim,
                 claim_detail=prefix + "; quote: " + quote, source_class="government_filing",
                 source_ref=f"EPA ECHO RCRAInfo bulk (echo.epa.gov program files), handler {HANDLER} (FRS {FRS})",
                 observed_date=observed, tier_effect="supports_B", created_by=HERE.name,
                 notes=f"Batch 6 ECHO join packet echo_p01.csv (lane observed {observed}); integrated 2026-11-22 "
                       "via packet_integrate Batch 6 ECHO join.", address_role=role)
            for eid, claim, prefix, role in ((IDS[0], "existence", f"site of '{name}' at recorded address", ""),
                                              (IDS[1], "address", address, "physical"))]


def originals():
    raw = at(ORIGINAL, SHARD).splitlines(keepends=True)
    with (REVERT / "REMOVALS.csv").open() as f:
        removed = [r["key"] for r in csv.DictReader(f) if r["table"] == "evidence" and r["key"] in IDS]
    with (REVERT / "quarantine/evidence_leads.csv").open() as f:
        leads = [r for r in csv.DictReader(f) if r["evidence_id"] in IDS]
    require(sorted(removed) == list(IDS) == [r["evidence_id"] for r in leads], "reservation mismatch")
    lines = [raw[int(r["line"]) - 1] for r in leads]
    rows = list(csv.DictReader(io.StringIO((raw[0] + b"".join(lines)).decode())))
    for row, lead in zip(rows, leads, strict=True):
        require(lead["path"] == SHARD and lead["verdict"] == "PASS" and
                all(row[k] == lead[k] for k in row.keys() & lead.keys()), "quarantine mismatch")
    return rows, b"".join(lines)


def verify(row, expected, idx):
    result, = gate.judge_all([dict(row, _at=SHARD)], idx, strict_as_of=date.today())
    require(result["verdict"] == "PASS", result["reason"])
    require(row == expected, "raw replay mismatch")


def plants(row, idx):
    for old, new, reason in (("44906", "44907", "zip_differs"), ("BUDENHEIM USA INC", "OTHER INC", "name_not_held"),
                             ("generator=3", "generator=1", "raw replay mismatch"),
                             ("; match:", "; 7 formal actions, latest 2025-08-05; match:", "raw replay mismatch")):
        changed = dict(row, claim_detail=row["claim_detail"].replace(old, new))
        try:
            verify(changed, row, idx)
        except ValueError as exc:
            require(reason in str(exc), f"wrong failure for {old}: {exc}")
        else:
            raise ValueError(f"missed plant {old}")
    print("Caught ZIP, operator, generator and invented action plants")


def check(store, base):
    idx = gate.Index.load()
    expected = expected_rows(*witness(store), idx)
    rows, delta = originals()
    for row, want in zip(rows, expected, strict=True):
        verify(row, want, idx)
    plants(rows[0], idx)
    require((ROOT / SHARD).read_bytes() == at(base, SHARD) + delta, "expected only the two original rows appended")
    actual = [r for r in gate.rows(None, "evidence_*.csv") if r["evidence_id"] in IDS]
    for row, want in zip(actual, expected, strict=True):
        row.pop("_at")
        verify(row, want, idx)
    debt = json.loads(at(base, DEBT))
    debt["rules"]["V-65"].remove(SITE)
    require(json.loads((ROOT / DEBT).read_bytes()) == debt, "unexpected baseline change")
    diff = subprocess.check_output(["git", "diff", "--name-only", base, "--", "data"], cwd=ROOT, text=True)
    require(diff.splitlines() == [SHARD], "unexpected data diff")
    print("PASS: both reserved rows match Git, raw EPA records and current strict binding. Only SITE-003327 leaves V-65.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--store", type=Path, required=True)
    parser.add_argument("--base", default=BASE)
    args = parser.parse_args()
    check(args.store, args.base)
