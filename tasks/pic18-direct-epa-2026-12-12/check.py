"""Replay only the December 12 direct EPA checks from the original ECHO ZIPs."""
import argparse
from collections import Counter, defaultdict
import csv
from functools import cache
from hashlib import file_digest, sha256
import io
from pathlib import Path
import re
import runpy
import subprocess
import sys
from unittest.mock import patch
from zipfile import ZipFile

if not __debug__:
    raise SystemExit("Run without -O")

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
BASE = "adc846e3357c7e46c6b6fa2823d75f84f47d5c1a"
TABLE = "data/registry_links.csv"
EARLIER = HERE.parent / "pic18-epa-identifiers-2026-11-22"
sys.path.insert(0, str(ROOT / "scripts"))
from atlas import notes_candidate_key
import matching as m
import check_evidence_binding as gate
import derive_last_activity

# #477 imported the unit parser from its former home, before the move to matching.
assert Path.cwd() == ROOT, "run at repository root"
with patch.object(derive_last_activity, "_units", m.units, create=True):
    old = runpy.run_path(str(EARLIER / "build.py"))

RCRA, NPDES = old["RCRA"], old["NPDES"]
PROGRAM = {RCRA: "RCRAINFO", NPDES: "NPDES"}
KEY = ("site_id", "registry", "registry_id")
SOURCES = {
    RCRA: ("rcra_downloads.zip", "RCRA_FACILITIES.csv", 1636947),
    NPDES: ("npdes_downloads.zip", "ICIS_FACILITIES.csv", 1262081),
    "cross": ("frs_downloads.zip", "FRS_PROGRAM_LINKS.csv", 4530350),
    "frs": ("frs_downloads.zip", "FRS_FACILITIES.csv", 3378544),
}
SNAPSHOT = "raw/echo/2026-11-22-archive-snapshot/raw/"


def rows(data):
    reader = csv.DictReader(io.StringIO(data.decode("utf-8-sig"), newline=""), strict=True)
    assert reader.fieldnames and len(set(reader.fieldnames)) == len(reader.fieldnames), "header"
    records = list(reader)
    assert records and all(None not in r and None not in r.values() for r in records), "malformed CSV"
    return records


def scope(data):
    assert sha256(data).hexdigest() == "9f00936feebf2109df0868efaa94c0a52b3600f9233a34c8b931c669f6d1c2d0", "authorization"
    chosen = {tuple(r[k] for k in KEY): r["authorized"] == "1" for r in rows(data)}
    assert len(chosen) == 23 and sum(chosen.values()) == 16
    return chosen


@cache
def manifest():
    data = (HERE / "INPUTS.sha256").read_bytes()
    assert sha256(data).hexdigest() == "cd7743c2476848e12af2f4e1d9bd30488ca4ed46bc013d09be866b5e493c0cc9", "manifest"
    result = {}
    for line in data.decode().splitlines():
        seal, path = line.split("  ")
        if path.startswith(SNAPSHOT):
            result[Path(path).name] = seal
        else:
            assert sha256((ROOT / path).read_bytes()).hexdigest() == seal, path
    assert result.keys() == {s[0] for s in SOURCES.values()}
    return result


def select(z, kind, field, wanted):
    _, member, total = SOURCES[kind]
    assert z.namelist().count(member) == 1, "missing or repeated member"
    with z.open(member) as raw:
        reader = csv.reader(io.TextIOWrapper(raw, encoding="utf-8-sig", newline=""), strict=True)
        header = next(reader)
        assert len(header) == len(set(header)), "header"
        col = header.index(field)
        found, n, blanks = [], 0, 0
        for n, row in enumerate(reader, 1):
            if not row:
                blanks += 1
                continue
            assert len(row) == len(header), (member, n)
            if row[col] in wanted:
                found.append((n, dict(zip(header, row))))
        print(member, field, n, "records,", blanks, "empty,", len(found), "selected")
        assert n == total and not blanks and found, "incomplete file"
        return found


def verify_archive(stream, seal):
    assert file_digest(stream, "sha256").hexdigest() == seal, "archive checksum"


def sources(store, keys):
    seals = manifest()
    nums = {n for s, r, n in keys}
    assert len(nums) == len(keys)
    direct, cross, facilities = defaultdict(list), defaultdict(list), defaultdict(list)
    for kind in (RCRA, NPDES, "cross"):
        file = SOURCES[kind][0]
        path = store / SNAPSHOT / file
        with path.open("rb") as stream:
            verify_archive(stream, seals[file])
            with ZipFile(stream) as z:
                if kind != "cross":
                    key = old["FACILITIES"][kind][1]
                    for i, row in select(z, kind, key, nums):
                        direct[row[key]].append((i, kind, row))
                    continue
                for i, row in select(z, kind, "PGM_SYS_ID", nums):
                    cross[row["PGM_SYS_ID"]].append((i, row))
                anchors = {r["REGISTRY_ID"] for links in cross.values() for _, r in links}
                for i, row in select(z, "frs", "REGISTRY_ID", anchors):
                    facilities[row["REGISTRY_ID"]].append((i, row))
                assert facilities.keys() == anchors, "missing FRS record"
    assert direct.keys() == cross.keys() == nums, "incomplete key coverage"
    return direct, cross, facilities


def history(keys):
    def key(r):
        return tuple(r[f] for f in KEY)

    leads = defaultdict(list)
    for r in old["read"](EARLIER / "leads.csv"):
        leads[key(r)].append(r["reason"])
    problem = "original_match_basis_not_reproduced"
    assert {k for k, why in leads.items() if problem in why} == keys.keys(), "#477 frame"
    removed = [r for r in old["read"](old["QUARANTINE"]) if key(r) in keys]
    assert len(removed) == len(keys) and {key(r) for r in removed} == keys.keys()
    frame = {r["site_id"]: r["org_id"] for r in old["read"](EARLIER / "frame.csv")}
    for r in removed:
        sid = r["site_id"]
        separate = sid == "SITE-001577"
        assert frame[sid] == r["org_id"]
        assert r["match_basis"] == (old["EXACT"] if separate else old["ANCHOR"])
        assert leads[key(r)] == (["name_not_held", problem] if separate else [problem])
    return frame


def core(kind, row):
    return tuple(row[k] for k in old["FACILITIES"][kind][1:])


def earlier(index, sid, fields):
    site = index.sites[sid]
    notes = [site["notes"], index.orgs[site["org_id"]]["notes"]]
    return old["binding_reason"](site, old["owner_fields"](site, index.orgs), notes, fields)


def place(site, street, city, state, zipcode, extra, county):
    assert not extra and "," not in street and state == site["state"] == "OH", "premises"
    assert notes_candidate_key(street) == notes_candidate_key(site["street_address"]), "street"
    assert m.designators_compare(site["street_address"], street) == "equal", "unit"
    assert old["zip5"](zipcode) and m.same_zip5(site["zip"], zipcode), "ZIP"
    assert not gate.strict_place_reason(site, f"{street}, {city}, {state} {zipcode}"), "place"
    assert county.removesuffix(" COUNTY") == site["county"].upper(), "county"


def comparable(title):
    forms = {"corp": "corporation", "co": "company"}
    return tuple(forms.get(word, word) for word in old["name_key"](title))


def frs_title(sid, title, operator):
    # Only a conflict check. The FRS annotations were read individually.
    title = re.sub(r" \(\d{10}\)$", "", title)
    if sid == "SITE-001510":
        return title.startswith(operator + " FORMERLY ")
    if sid == "SITE-001682":
        return title == "MORGAN ADHESIVES COMPANY (MACTAC)" and operator == "MACTAC"
    if sid == "SITE-001688":
        title = title.removesuffix(", PARFLEX DIVISION")
    if sid == "SITE-001703":
        title = title.removesuffix(" COPLEY, OH")
    return comparable(title) == comparable(operator)


FIELDS = [*old["FIELDS"], "src_path", "src_sha256", "src_row", "frs_id", "program_rows", "frs_row"]


def judge(key, frame, idx, prior, held, data):
    sid, reg, num = key
    direct, cross, facilities = data
    site = idx.sites[sid]
    oid = frame[sid]
    org = idx.orgs[oid]
    assert site["org_id"] == prior.sites[sid]["org_id"] == oid and not org["successor_org_id"], "recipient"
    assert org["status"] == site["operating_status"] == "active"
    assert site["county"] in old["PIC18"] and site["verification_tier"] in ("A", "B", "C")
    assert not any(r["registry_id"] == num for r in held), "clashing identifier"
    assert len(direct[num]) == 1, "direct cardinality"
    line, kind, row = direct[num][0]
    rid, name, street, city, state, zipcode = fields = core(kind, row)
    assert kind == reg and rid == num and re.fullmatch("OH[A-Z0-9]{10}" if reg == RCRA else "OH[0-9]{7}", rid), "program key"
    assert row.get("ACTIVITY_LOCATION", state) == state, "state"
    matches = [r for _, r in cross[num] if r["PGM_SYS_ACRNM"] == PROGRAM[reg]]
    assert len(matches) == 1, "program cardinality"
    record = matches[0]
    anchor = record["REGISTRY_ID"]
    assert [(r["org_id"], r["site_id"]) for r in held if r["registry"] == "FRS"
            and r["registry_id"] == anchor] == [(oid, sid)], "held anchor"
    assert len(facilities[anchor]) == 1, "FRS cardinality"
    fl, f = facilities[anchor][0]
    fid, label, road, town, st, postal = facility = core("FRS", f)
    assert fid == anchor and record["PGM_SYS_ID"] == num, "reverse key"
    assert record["PRIMARY_NAME"] == name and record["LOCATION_ADDRESS"] == street, "program disagreement"
    assert record["POSTAL_CODE"] == zipcode and record["CITY_NAME"] == city, "program locality"
    if reg == NPDES:
        assert row["COUNTY_CODE"] == record["FIPS_CODE"] and row["COUNTY_CODE"], "county code"
    place(site, street, city, state, zipcode, row.get("SUPPLEMENTAL_ADDRESS_TEXT", ""), record["COUNTY_NAME"])
    assert m.same_street(site["street_address"], street)
    assert m.street_key(site["street_address"]) == m.street_key(street)
    for other in idx.sites.values():
        if other["site_id"] != sid and other["state"] == state:
            assert notes_candidate_key(other["street_address"]) != notes_candidate_key(street), "second premises"
    # Replay why #477 could not reproduce the quarantined basis on its own frame.
    separate = sid == "SITE-001577"
    assert earlier(prior, sid, fields) == ("name_not_held" if separate else ""), "earlier direct test"
    expected = "street_mismatch" if sid == "SITE-000863" else "name_not_held"
    assert earlier(prior, sid, facility) == ("" if separate else expected), "earlier FRS test"
    if separate:
        assert earlier(idx, sid, fields) == "name_not_held"
        return "prior objection"
    assert not earlier(idx, sid, fields), "current direct test"
    if gate.strict_operator_reason([name], oid, idx, "sites", sid):
        return "operator"
    labels = [org["legal_name"], *org["trade_names"].split(";")]
    assert any(old["names_match"](old["name_key"](name), old["name_key"](s)) for s in labels), "held title"
    place(site, road, town, st, postal, "", f["FAC_COUNTY"])
    if not frs_title(sid, label, name):
        return "FRS title"
    for _, x in cross[num]:
        if x["REGISTRY_ID"] != anchor:
            (_, other), = facilities[x["REGISTRY_ID"]]
            assert other["REGISTRY_ID"] == x["REGISTRY_ID"] and x["PGM_SYS_ID"] == num
            assert other["FAC_STREET"] == x["LOCATION_ADDRESS"] != street
            assert other["FAC_NAME"] == x["PRIMARY_NAME"] != name
            return "second location"
        assert x["PGM_SYS_ID"] == num and comparable(x["PRIMARY_NAME"]) == comparable(name), "operator conflict"
        place(site, x["LOCATION_ADDRESS"], x["CITY_NAME"], x["STATE_CODE"], x["POSTAL_CODE"],
              x["SUPPLEMENTAL_LOCATION"], x["COUNTY_NAME"])
    filename, member, _ = SOURCES[reg]
    return [oid, reg, num, old["EXACT"], "2026-11-21", sid, SNAPSHOT[4:] + filename + "!" + member,
            manifest()[filename], str(line), anchor, ";".join(str(i) for i, _ in cross[num]), str(fl)]


def replay(keys, idx, prior, held, data):
    frame = history(keys)
    excluded = Counter()
    packet = []
    for k, permitted in keys.items():
        verdict = judge(k, frame, idx, prior, held, data)
        if isinstance(verdict, str):
            assert not permitted, (k, verdict)
            excluded[verdict] += 1
        else:
            assert permitted, "unauthorized"
            packet.append(verdict)
    assert excluded == {"operator": 3, "prior objection": 1, "FRS title": 2, "second location": 1}
    assert Counter(r[1] for r in packet) == {RCRA: 14, NPDES: 2} and len({r[5] for r in packet}) == 15
    return packet


def encode(records):
    out = io.StringIO()
    csv.writer(out, lineterminator="\n").writerows(records)
    return out.getvalue().encode()


def delta(before, after, packet):
    assert (HERE / "packet.csv").read_bytes() == encode([FIELDS, *packet]), "packet"
    addition = encode([r[:6] for r in packet])
    assert after.endswith(addition) and after[:-len(addition)] == before, "append or reversal"


def reject(reason, fn, *args):
    try:
        fn(*args)
    except AssertionError as e:
        assert str(e) == reason, (reason, str(e))
    else:
        raise AssertionError("accepted defect " + reason)


def controls(keys, idx, prior, held, data, packet, before, after):
    direct, cross, facilities = data
    frame = history(keys)
    first, second = list(keys)[:2]
    _, reg, num = first
    (line, _, row), = direct[num]
    (j, x), = cross[num]
    fid = x["REGISTRY_ID"]
    (l, facility), = facilities[fid]

    def test(d=direct[num], c=cross[num], f=facilities[fid], links=held):
        changed = direct | {num: d}, cross | {num: c}, facilities | {fid: f}
        return judge(first, frame, idx, prior, links, changed)

    assert test() == packet[0]
    reject("direct cardinality", test, [])
    reject("direct cardinality", test, direct[num] * 2)
    reject("program key", test, direct[second[2]])
    reject("program cardinality", test, direct[num], [])
    reject("program cardinality", test, direct[num], cross[num] * 2)
    reject("FRS cardinality", test, direct[num], cross[num], [])
    reject("clashing identifier", test, direct[num], cross[num], facilities[fid], [*held, {"registry_id": num}])
    reject("held anchor", test, direct[num], cross[num], facilities[fid], [r for r in held if r["registry_id"] != fid])
    reject("program disagreement", test, [(line, reg, dict(row, FACILITY_NAME="OTHER"))])
    reject("earlier direct test", test, [(line, reg, dict(row, FACILITY_NAME="OTHER"))],
           [(j, dict(x, PRIMARY_NAME="OTHER"))])
    reject("earlier FRS test", test, direct[num], cross[num], [(l, dict(facility, FAC_STREET="2 NEW ROAD"))])
    assert test(f=[(l, dict(facility, FAC_NAME="OTHER"))]) == "FRS title"
    extra = dict(x, PGM_SYS_ACRNM="SEMS")
    reject("operator conflict", test, direct[num], [*cross[num], (j, dict(extra, PRIMARY_NAME="OTHER"))])
    reject("street", test, direct[num], [*cross[num], (j, dict(extra, LOCATION_ADDRESS="2 NEW RD"))])
    reject("premises", test, direct[num], [(j, dict(x, SUPPLEMENTAL_LOCATION="Unit 2"))])
    alternate = next(r for _, r in cross["OHD049388051"] if r["PGM_SYS_ACRNM"] == "SEMS")
    assert test(c=[*cross[num], (j, dict(alternate, PGM_SYS_ID=num))]) == "second location"
    assert judge(("SITE-000521", RCRA, "OHD049388051"), frame, idx, prior, held, data) == "second location"
    site = idx.sites["SITE-000863"]
    address = ["3676 DAVIS ROAD NW", "DOVER", "OH", "44622", "", "TUSCARAWAS"]
    place(site, *address)
    for field, value, reason in [(0, "3676 Davis Road", "street"), (0, "3676 Davis Rd NW Ste 2", "unit"),
                                 (1, "COPLEY", "place"), (2, "PA", "premises"), (3, "", "ZIP"),
                                 (3, "44274", "ZIP"), (5, "SUMMIT", "county")]:
        reject(reason, place, site, *address[:field], value, *address[field+1:])
    reject("authorization", scope, (HERE / "scope.csv").read_bytes().replace(b",0\n", b",1\n", 1))
    reject("unauthorized", replay, keys | {first: False}, idx, prior, held, data)
    reject("archive checksum", verify_archive, io.BytesIO(b"damaged"), manifest()[SOURCES[RCRA][0]])
    reject("packet", delta, before, after, packet[1:])
    one, two = after[len(before):].splitlines(keepends=True)[:2]
    for bad in [after.replace(one, b""), after.replace(one, two), after + one,
                after.replace(one, one.replace(old["EXACT"].encode(), old["ANCHOR"].encode())),
                after.replace(one, one.replace(num.encode(), b"OHD049388051")),
                after.replace(before.splitlines(keepends=True)[1], b"", 1), after.replace(b"1181191", b"1181192")]:
        reject("append or reversal", delta, before, bad, packet)


def git(*args):
    return subprocess.check_output(["git", *args])


def paths_changed(paths):
    files = {"scope.csv", "packet.csv", "check.py", "INPUTS.sha256", "README.md"}
    assert set(paths) == {TABLE, "DECISIONS.md", "tasks/QUEUE.md"} | {
        str((HERE / name).relative_to(ROOT)) for name in files}, "file scope"


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--store", required=True, type=Path)
    args = ap.parse_args()
    assert not git("status", "--porcelain"), "use the clean pass head"
    git("merge-base", "--is-ancestor", BASE, "HEAD")
    paths = git("diff", "--no-renames", "--name-only", BASE, "HEAD").decode().splitlines()
    paths_changed(paths)
    reject("file scope", paths_changed, [*paths, "data/sites_OH.csv"])
    for path, sha in [("tasks/QUEUE.md", "552ff3ccec06da5a3c7c6b3900aaad401e6e38c50586975bec5bd807fea53bba"),
                      ("DECISIONS.md", "ae81ab76a103806abfb134e31e454dac961f4c968a9c6a6a571b8dbbf90b37c3")]:
        a, b = git("show", BASE + ":" + path), git("show", "HEAD:" + path)
        assert b.startswith(a) and sha256(b[len(a):]).hexdigest() == sha, "unexpected ledger change"
    before, after = git("show", BASE + ":" + TABLE), git("show", "HEAD:" + TABLE)
    held = rows(before)
    assert len(held) == 8083 and after == Path(TABLE).read_bytes()
    source, = [r for r in rows(Path("docs/sources_registry.csv").read_bytes()) if r["source_id"] == "epa-echo"]
    assert source["last_pull"] == "2026-11-21"
    keys = scope((HERE / "scope.csv").read_bytes())
    data = sources(args.store, keys)
    idx = gate.Index.load()
    prior = gate.Index.load("393c38957112c1d52fd052bc09b8a2c246669051")
    packet = replay(keys, idx, prior, held, data)
    delta(before, after, packet)
    controls(keys, idx, prior, held, data, packet, before, after)
    print("PASS 23 former decisions checked, 14 RCRA and 2 NPDES links at 15 sites, 7 exclusions preserved")
    print("Defects rejected. Reversed table SHA256", sha256(before).hexdigest())


if __name__ == "__main__":
    main()
