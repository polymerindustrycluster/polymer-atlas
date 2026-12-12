"""Reproduce two organization UEIs from SAM PUBLIC V2 and FY2024 recipient rows."""
import argparse
from collections import Counter
import csv
from hashlib import sha256
import io
from pathlib import Path
import re
import runpy
from zipfile import ZipFile

if not __debug__:
    raise SystemExit("Run without -O")

HERE = Path(__file__).resolve().parent
prior = runpy.run_path(str(HERE.parent / "pic18-direct-epa-2026-12-12/check.py"))
git, rows, encode, reject, gate, m, verify = (prior[k] for k in
    ("git", "rows", "encode", "reject", "gate", "m", "verify_archive"))
BASE = "49fe9296048b1702becaa4415791b904a6384ce7"
TABLE = "data/registry_links.csv"
SAM = "SAM_PUBLIC_UTF-8_MONTHLY_V2_20261101_408dc50804f5434894ba3cc3ed4b914b.dat"
KENT, FARE = "ORG-001394", "ORG-001556"
OMIT = {(3, 560921), (4, 530427)}  # same base street, no unit


def inputs(store):
    pins = (HERE / "INPUTS.sha256").read_bytes()
    assert sha256(pins).hexdigest() == "cad408393aa239c681c1b94a4495643b0aa4f7d1d08b5ba34b6b8616079e0710", "pins"
    manifest = (store / "raw/MANIFEST.sha256").read_text().splitlines()
    files = []
    for line in pins.decode().splitlines():
        seal, path = line.split("  ")
        if path.startswith("raw/"):
            assert manifest.count(seal + "  ./" + path[4:]) == 1, "store manifest"
            files.append((store / path, seal))
        else:
            assert sha256(Path(path).read_bytes()).hexdigest() == seal, path
    sam, fy, (receipt, digest) = files
    data = receipt.read_bytes()
    assert sha256(data).hexdigest() == digest
    assert data.decode().splitlines().count(fy[1]+"  "+fy[0].name) == 1, "edition"
    return sam, fy


def spelling(s):
    return re.sub(r"[^A-Z0-9]", "", s.upper())  # retain legal suffixes


def title(org, name):
    assert spelling(name) == spelling(org["legal_name"]), "legal operator"


def place(site, street, line2, city, state, zipcode):
    held = site["street_address"]
    assert (city.upper(), state, zipcode) == (site["city"].upper(), site["state"], site["zip"]), "place"
    assert not line2 and m.same_street(held, street) and m.designators_compare(held, street) == "equal", "street"
    assert m.units(held) == m.units(street) and m.buildings(held) == m.buildings(street), "street"


def identity(idx, proof):
    addresses = rows(Path("data/evidence_sites_OH.csv").read_bytes())
    for r in proof:
        o, t = r["org_id"], r["witness_site"]
        a, s = idx.orgs[o], idx.sites[t]
        assert a["status"] == s["operating_status"] == "active" and s["org_id"] == o
        assert a["entity_type"] == "corporation" and not a["successor_org_id"] and not a["parent_org_id"]
        assert {i for i in idx.tables["organizations"] if gate.name_key(a["legal_name"]) in idx.org_keys(i)} == {o}
        assert [i for i, x in idx.sites.items() if x["org_id"] == o] == [t]
        e, = [x for x in addresses if x["evidence_id"] == r["address_evidence"]]
        assert e["record_id"] == t and e["claim_type"] == "address"
        assert spelling(a["legal_name"]) in spelling(e["notes"])
        assert all(s[k] in e["notes"] for k in ("street_address", "city", "state", "zip"))


def registration(v, org, site, key):
    assert v[0] == key, "verbatim UEI"
    assert v[5] == "A" and v[21] == "USA" and v[27] == "2L", "registration"
    assert v[23] != "Y" and "D&B" not in v[121].upper() and "20220404" <= v[9] <= "20261101", "filter"
    title(org, v[11])
    place(site, *(v[j] for j in range(15, 20)))


def rival(names, legal, dba):
    assert not names.intersection((gate.name_key(legal), gate.name_key(dba))), "rival"


def registrations(z, idx, targets):
    info, = z.infolist()
    assert info.filename == SAM and info.date_time[:3] == (2026, 11, 1)
    counts, keys, digest = Counter(), Counter(), sha256()
    names = {gate.name_key(idx.orgs[r["org_id"]]["legal_name"]) for r in targets.values()}
    streets = {m.street_key(idx.sites[r["witness_site"]]["street_address"]) for r in targets.values()}
    found, neighbors = [], []
    with z.open(info) as src:
        for n, line in enumerate(src, 1):
            digest.update(line)
            if n in (1, 911822):
                assert line.strip() == (b"BOF" if n == 1 else b"EOF")+b" PUBLIC V2 00000000 20261101 0911820 0008387"
                continue
            v = line.rstrip(b"\r\n").split(b"|")
            key = v[0].decode("ascii")
            if key in targets:
                keys[key] += 1  # include excluded and malformed duplicate keys
            if len(v) != 142:
                counts["malformed"] += 1
            elif b"D&B" in v[121].upper() or v[23].strip().upper() == b"Y":
                counts["restricted"] += 1
            elif not re.fullmatch(rb"[0-9]{8}", v[9].strip()) or v[9].strip() < b"20220404":
                counts["date"] += 1
            else:
                counts["eligible"] += 1
                if v[18].strip() != b"OH" or v[27].strip() == b"2J":
                    continue
                fields = {i: v[i].decode().strip() for i in (5, 9, 11, 12, 15, 16, 17, 18, 19, 21, 23, 27, 121)}
                if key in targets:
                    r = targets[key]
                    registration({0: key, **fields},
                                 idx.orgs[r["org_id"]], idx.sites[r["witness_site"]], r["registry_id"])
                    found.append((n, key))
                elif gate.name_key(fields[11]) in names or m.street_key(fields[15]) in streets:
                    neighbors.append(n)
                    rival(names, fields[11], fields[12])
                    reject("legal operator", title, idx.orgs[KENT], fields[11])
                    reject("rival", rival, names, fields[11], idx.orgs[KENT]["legal_name"])
                    place(idx.sites["SITE-001437"], *(fields[j] for j in range(15, 20)))
    assert n == 911822 and digest.hexdigest() == "4866d2dd81523dbc91852b3e4f80a41b6f9563232a4d85bec8f6d45f83f667c3"
    assert counts == dict(malformed=27, restricted=466, date=2, eligible=911325)
    assert keys == {k: 1 for k in targets} and neighbors == [594090], "key or premises"
    assert found == sorted((int(r["sam_line"]), k) for k, r in targets.items()), "SAM locator"


def contracts(z, idx, targets):
    stem = "FY2024_All_Contracts_Full_20261106_"
    assert sorted(z.namelist()) == [stem+str(i)+".csv" for i in range(1, 8)]
    observed = []
    for part in range(1, 8):
        with z.open(stem+str(part)+".csv") as raw:
            assert sha256(raw.readline()).hexdigest() == "8129822831851028916d9165603895619b7798da806a3b6db8330ac02a9de074"
            it = csv.reader(io.TextIOWrapper(raw, encoding="utf-8", newline=""), strict=True)
            for n, v in enumerate(it, 1):
                assert len(v) == 297, "contract width"
                key = v[48]  # recipient, never parent or performance location
                if key not in targets:
                    continue
                r = targets[key]
                a, s = idx.orgs[r["org_id"]], idx.sites[r["witness_site"]]
                assert v[54] == key and v[58] == "USA" and v[22] == "2024" and v[237].lower() not in ("t", "true", "y", "yes", "1")
                title(a, v[50])
                title(a, v[51])
                addr = (v[60], v[61], v[62], v[66], v[68][:5])
                if (part, n) in OMIT:
                    assert r["org_id"] == FARE and addr == ("1610 W JACKSON ST", "", "PAINESVILLE", "OH", "44077")
                    reject("street", place, s, *addr)
                else:
                    place(s, *addr)
                observed.append((part, n, key, v[1], v[0], v[21]))
        assert n == (709181 if part == 7 else 1000000)
    return observed


def compare(proof, found):
    for r in proof:
        loc = int(r["fy24_member"]), int(r["data_row"])
        assert loc not in OMIT and (*loc, r["registry_id"], r["award_key"], r["transaction_key"], r["action_date"]) in found, "award"
    assert len(found) == 19 and len({x[4] for x in found}) == 19 and len({x[3] for x in found}) == 18, "coverage"
    assert sha256(repr(found).encode()).hexdigest() == "5e6c80789c0ff850b1c24c172b0b74abbcbb58293b0816a6480c815c83aabf07", "locator census"


def payload(proof, date):
    assert date == "2026-11-22", "retrieval"
    suffix = encode([[r["org_id"], "UEI", r["registry_id"], "sam_exact_uei", date, ""] for r in proof])
    assert suffix == encode([list(r.values())[:6] for r in proof]), "link fields"
    return suffix


def verify_delta(before, after, suffix):
    assert after == before + suffix and after[:-len(suffix)] == before, "append and rollback"


def no_prior(links, ids):
    assert not any(r["registry"] == "UEI" and (r["org_id"] in (KENT, FARE) or r["registry_id"] in ids)
                   for r in links), "assigned"


def prepare():
    proof = rows((HERE / "packet.csv").read_bytes())
    assert [r["org_id"] for r in proof] == [KENT, FARE]
    targets = {r["registry_id"]: r for r in proof}
    assert set(targets) == {"M13KBK5QKF43", "RF5RHBVJ4227"}, "keys"
    idx = gate.Index.load()
    identity(idx, proof)
    before = git("show", BASE+":"+TABLE)
    assert len(rows(before)) == 8102 and sha256(before).hexdigest() == "ce1900fec0fceac2e246960175bffcfc6a667aea3b1521512bf1122a48b41bd4"
    for ref in ("17834918^1", "3ce1cc73", BASE):
        no_prior(rows(git("show", ref+":"+TABLE)), targets)
    old = rows(git("show", "17834918:"+TABLE))
    assert [(r["org_id"], r["registry_id"]) for r in old if r["registry"] == "UEI" and
            (r["org_id"] in (KENT, FARE) or r["registry_id"] in targets)] == [(KENT, "M13KBK5QKF43")]
    for ref in ("17834918", BASE):
        source, = [r for r in rows(git("show", ref+":docs/sources_registry.csv"))
                   if r["source_id"] == "sam-entity-extracts"]
        assert source["status"] == "pulled" and source["last_pull"] == "2026-11-22", "retrieval"
    return idx, proof, targets, before, payload(proof, source["last_pull"])


def controls(idx, proof, targets, before, suffix):
    a, s = idx.orgs[FARE], idx.sites["SITE-001622"]
    fields = {0: "RF5RHBVJ4227", 5: "A", 9: "20260525", 11: "FARETEC INC",
              15: "1610 W JACKSON ST UNIT 6", 16: "", 17: "PAINESVILLE", 18: "OH",
              19: "44077", 21: "USA", 23: "", 27: "2L", 121: "E&Y"}
    registration(fields, a, s, fields[0])
    for j, value, why in [(0, fields[0].lower(), "verbatim UEI"), (5, "E", "registration"),
                          (9, "20220403", "filter"), (23, "Y", "filter"), (121, "D&B", "filter"),
                          (11, idx.orgs[KENT]["legal_name"], "legal operator"), (11, "FARETEC LLC", "legal operator"),
                          (15, "1610 W JACKSON ST", "street"), (15, "1610 W JACKSON ST UNIT 5", "street"),
                          (15, "1611 W JACKSON ST UNIT 6", "street"), (16, "B", "street"),
                          (17, "KENT", "place"), (18, "PA", "place"), (19, "44078", "place")]:
        reject(why, registration, fields | {j: value}, a, s, fields[0])
    for bad in ("2026-11-01", "2024-09-20", "2026-05-25"):
        reject("retrieval", payload, proof, bad)
    for bad in ({"site_id": "SITE-001437"}, {"match_basis": "usaspending_exact_uei"}, {"as_of": "2024-02-02"}):
        reject("link fields", payload, [proof[0] | bad, proof[1]], "2026-11-22")
    reject("assigned", no_prior, [proof[0] | {"org_id": "ORG-000009"}], targets)
    for bad in (before, before[1:]+suffix, before+suffix*2, before+suffix.lower()):
        reject("append and rollback", verify_delta, before, bad, suffix)
    reject("archive checksum", verify, io.BytesIO(b"wrong file"), "0"*64)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--store", type=Path, required=True)
    store = ap.parse_args().store
    assert not git("status", "--porcelain"), "use a clean checkout of the pass head"
    git("merge-base", "--is-ancestor", BASE, "HEAD")
    files = {"README.md", "check.py", "INPUTS.sha256", "packet.csv"}
    paths = git("diff", "--no-renames", "--name-only", BASE, "HEAD").decode().splitlines()
    assert set(paths) == {TABLE, "tasks/QUEUE.md"} | {f"tasks/{HERE.name}/{f}" for f in files}, "scope"
    assert sha256(git("show", "HEAD:tasks/QUEUE.md")).hexdigest() == "871d1d135752d9d243857da237faaaf47bf78cc5b918b132eda13deb0b22873e"
    sources = inputs(store)
    idx, proof, targets, before, suffix = prepare()
    after = git("show", "HEAD:"+TABLE)
    assert after == Path(TABLE).read_bytes()
    verify_delta(before, after, suffix)
    controls(idx, proof, targets, before, suffix)
    for (path, seal), scan in zip(sources, (registrations, contracts), strict=True):
        with path.open("rb") as f:
            verify(f, seal)
            f.seek(0)
            with ZipFile(f) as z:
                result = scan(z, idx, targets)
    compare(proof, result)
    reject("coverage", compare, proof, result+result[:1])
    reject("award", compare, proof, [])
    reject("award", compare, [proof[0] | {"data_row": "227079"}], result)
    print("PASS SAM 911820, FY24 6709181 transactions, 19 matches including 2 exclusions, 8102 + 2 links, reversal and controls")


if __name__ == "__main__":
    main()
