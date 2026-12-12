"""Replay two organization-only carrier IDs from the original Company Census."""
import argparse
import csv
from datetime import date
from hashlib import sha256
import io
import json
from pathlib import Path
import re
import runpy

if not __debug__:
    raise SystemExit("Run without -O")

HERE = Path(__file__).resolve().parent
BASE = "934705e1023f91c88fc00ec68cd96744a1af8911"
TABLE = "data/registry_links.csv"
prior = runpy.run_path(str(HERE.parent / "pic18-direct-epa-2026-12-12/check.py"))
git, rows, encode, reject, gate, m = (prior[k] for k in ("git", "rows", "encode", "reject", "gate", "m"))
OWN = {"ORG-001755": "EVD-152351", "ORG-000626": "EVD-152161"}
HELD = "ORG-002135"


def pinned(name, digest):
    raw = (HERE / name).read_bytes()
    assert sha256(raw).hexdigest() == digest, name
    return raw


def packet():
    raw = pinned("packet.csv", "b41f546e2accdd4caf254f604d92c1ec89f2000a5ffc6a9ea3f1ea27d29367cf")
    links = rows(raw)
    assert len(links) == len({r["registry_id"] for r in links}) == 2
    assert {r["org_id"] for r in links} == set(OWN)
    assert all(r["registry"] == "USDOT" and not r["site_id"] and r["as_of"] == "2026-11-21" for r in links)
    return links


class Sealed(io.RawIOBase):
    """Hash the bytes actually parsed, including the header and original line endings."""
    def __init__(self, stream):
        self.stream = stream
        self.digest = sha256()

    def readable(self):
        return True

    def readinto(self, buf):
        n = self.stream.readinto(buf)
        self.digest.update(memoryview(buf)[:n])
        return n


def records(stream):
    reader = csv.reader(io.TextIOWrapper(io.BufferedReader(stream, 1 << 20), encoding="utf-8-sig",
                                        newline=""), strict=True)
    head = next(reader)
    assert len(head) == len(set(head)) and all(head), "header"
    yield head
    for row in reader:
        assert len(row) == len(head), "width"
        yield row


def sealed(entry, total):
    path, digest = entry
    with path.open("rb") as f:
        raw = Sealed(f)
        for n, row in enumerate(records(raw)):
            yield row
        assert raw.digest.hexdigest() == digest, "source checksum"
        assert n == total, "source count"
        print(path.name, n, "records, SHA-256 verified")


def witness(site, e):
    assert (e["record_id"], e["source_class"], e["claim_type"]) == (
        site["site_id"], "own_site", "address"), "witness"
    text = " " + m.squash(e["claim_detail"]) + " "
    assert all(" " + m.squash(site[k]) + " " in text
               for k in ("street_address", "city", "state", "zip")), "corroboration"


def premises(idx, links):
    evidence = {r["evidence_id"]: r for r in rows(Path("data/evidence_sites_OH.csv").read_bytes())}
    result = {}
    for link in links:
        oid = link["org_id"]
        org = idx.orgs[oid]
        assert org["entity_type"] == "corporation" and org["status"] == "active"
        assert not any(org[k] for k in ("parent_org_id", "ultimate_parent_name", "trade_names", "successor_org_id"))
        assert not any(o["successor_org_id"] == oid for o in idx.tables["organizations"].values())
        sid, = [k for k, s in idx.sites.items() if s["org_id"] == oid]
        site = idx.sites[sid]
        assert site["state"] == "OH" and site["county"] in prior["old"]["PIC18"]
        assert site["operating_status"] == "active" and site["verification_tier"] in ("A", "B", "C")
        assert not prior["old"]["historical_name"](org["legal_name"], [org["notes"], site["notes"]])
        names = idx.held_keys("sites", sid)
        assert {k for k in idx.orgs if names & idx.org_keys(k)} == {oid}
        assert {k for k in idx.sites if names & idx.held_keys("sites", k)} == {sid}
        street = m.street_key(site["street_address"])
        assert m.has_civic_number(street) and idx.street_sites(street) == {sid}
        e = evidence[OWN[oid]]
        witness(site, e)
        reject("witness", witness, site, dict(e, record_id=""))
        reject("corroboration", witness, site, dict(e, claim_detail=""))
        result[oid] = org["legal_name"], site
    return result


def match(owner, title, street, city, state, postal):
    name, site = owner
    assert title.isascii() and m.squash(name) == m.squash(title), "operator"
    assert state == "OH" and m.squash(site["city"]) == m.squash(city), "locality"
    assert re.fullmatch(r"\d{5}(-\d{4})?", postal) and postal[:5] == site["zip"], "ZIP"
    held = site["street_address"]
    assert not re.search(r"[,#/;]", street) and m.same_street(held, street), "street"
    assert m.designators_compare(held, street) == "equal", "unit"


def dispute(owner, nearby):
    assert [(n, r["establishment_ID"]) for n, r in nearby] == [
        (293, "43199"), (269574, "1430466")], "ITA premises"
    a, b = (r for _, r in nearby)
    assert a["year_filing_for"] == b["year_filing_for"] == "2025"
    fields = ("street_address", "city", "state", "zip_code")
    assert all(a[k] == b[k] for k in fields), "ITA address"
    match(owner, a["company_name"], *(a[k] for k in fields))
    assert a["ein"] and a["ein"] == b["ein"], "shared key"
    assert a["naics_code"] and b["naics_code"] and a["naics_code"] != b["naics_code"], "industry"
    title = m.squash(owner[0])
    assert all(m.squash(label) not in ("", title)
               for label in (a["establishment_name"], b["establishment_name"], b["company_name"])), "title"


def corroborate(entry, idx, owners):
    # Look for other establishments at the premises, independent of establishment ID.
    held, = [s for s in idx.sites.values() if s["org_id"] == HELD]
    addresses = {(s["zip"], m.street_key(s["street_address"])): oid
                 for oid, (_, s) in owners.items()}
    addresses[held["zip"], m.street_key(held["street_address"])] = HELD
    assert len(addresses) == 3
    it = sealed(entry, 400288)
    head = next(it)
    state, postal, street = map(head.index, ("state", "zip_code", "street_address"))
    nearby = []
    comparisons = 0
    for n, row in enumerate(it, 1):
        if row[state] != "OH":
            continue
        oid = addresses.get((row[postal][:5], m.street_key(row[street])))
        if not oid:
            continue
        r = dict(zip(head, row, strict=True))
        if oid == HELD:
            nearby.append((n, r))
        else:
            comparisons += 1
            titles = {m.squash(r[k]) for k in ("company_name", "establishment_name") if r[k]}
            assert titles == {m.squash(owners[oid][0])}, "competing title"
    owner = idx.orgs[HELD]["legal_name"], held
    dispute(owner, nearby)
    reject("ITA premises", dispute, owner, nearby[:1])
    reject("ITA premises", dispute, owner, nearby + [(400288, dict(nearby[1][1], establishment_ID="0"))])
    for field, bad, reason in (("establishment_ID", "43199", "ITA premises"), ("ein", "", "shared key"),
                               ("company_name", owner[0], "title"), ("naics_code", nearby[0][1]["naics_code"], "industry")):
        reject(reason, dispute, owner, [nearby[0], (269574, nearby[1][1] | {field: bad})])
    print("ITA records at the two retained premises", comparisons)
    print("HOLD", HELD, "two conflicting ITA records at the premises")


def carrier(owner, link, n, r):
    assert str(n) == link["data_record"] and r["DOT_NUMBER"] == link["registry_id"], "locator"
    assert not r["DBA_NAME"] and (r["BUSINESS_ORG_ID"], r["BUSINESS_ORG_DESC"]) == ("3", "CORPORATION"), "form"
    assert r["STATUS_CODE"] == "A" and r["PHY_COUNTRY"] == "US" and "C" in r["CARSHIP"].split(";"), "carrier"
    assert r["CARRIER_OPERATION"] in ("A", "B", "C"), "operation"
    assert not r["PRIOR_REVOKE_DOT_NUMBER"] and r["PRIOR_REVOKE_FLAG"] in ("", "N"), "revocation"
    assert re.fullmatch(r"\d{8}", r["MCS150_DATE"]) and (
        date.fromisoformat(r["ADD_DATE"]) <= date.fromisoformat(r["MCS150_DATE"])
        and date(2016, 12, 12) <= date.fromisoformat(r["MCS150_DATE"]) <= date.fromisoformat(link["as_of"])
    ), "filing"
    match(owner, r["LEGAL_NAME"], r["PHY_STREET"], r["PHY_CITY"], r["PHY_STATE"], r["PHY_ZIP"])


def challenge(hits, target):
    assert all(hits[k] == [v] for k, v in target.items()), "collision"


def census(entry, fields, owners, links):
    def compact(text):
        return re.sub("[^A-Z0-9]", "", text.upper())

    numbers = {r["registry_id"]: r for r in links}
    names, streets, hits = {}, {}, {}
    for num, link in numbers.items():
        name, s = owners[link["org_id"]]
        names[compact(name)] = num
        streets[m.street_key(s["street_address"])] = num
    assert len(names) == len(streets) == 2
    it = sealed(entry, 4533674)
    head = next(it)
    assert head == fields and len(fields) == 147
    dot, legal, dba, state, road, city, zipcode = map(head.index, (
        "DOT_NUMBER", "LEGAL_NAME", "DBA_NAME", "PHY_STATE", "PHY_STREET", "PHY_CITY", "PHY_ZIP"))
    seen = bytearray(10**8)  # USDOT has at most eight digits (V-6).
    selected = ("DOT_NUMBER LEGAL_NAME DBA_NAME BUSINESS_ORG_ID BUSINESS_ORG_DESC STATUS_CODE "
                "PHY_COUNTRY CARSHIP CARRIER_OPERATION PRIOR_REVOKE_DOT_NUMBER PRIOR_REVOKE_FLAG "
                "ADD_DATE MCS150_DATE PHY_STREET PHY_CITY PHY_STATE PHY_ZIP").split()
    found = {}
    for n, row in enumerate(it, 1):
        num = row[dot]
        assert num.isascii() and num.isdigit() and 0 < len(num) <= 8 and int(num) and not seen[int(num)], "number"
        seen[int(num)] = 1
        for col in (legal, dba):
            key = compact(row[col])
            if key in names:
                hits.setdefault(key, []).append(num)
        if row[state] == "OH":
            addr = m.street_key(row[road])
            if addr in streets:
                site = owners[numbers[streets[addr]]["org_id"]][1]
                if m.squash(row[city]) == m.squash(site["city"]) or row[zipcode][:5] == site["zip"]:
                    hits.setdefault(addr, []).append(num)
        if num in numbers:
            link = numbers[num]
            r = {k: row[head.index(k)] for k in selected}
            carrier(owners[link["org_id"]], link, n, r)
            found[num] = n, r
    assert sum(seen) == 4533674 and found.keys() == numbers.keys(), "population"
    challenge(hits, names | streets)
    for key in (next(iter(names)), next(iter(streets))):
        reject("collision", challenge, hits | {key: hits[key] + ["another"]}, names | streets)
    return found


def veto(codes, leads):
    assert all(codes.get(num) == oid and verdict == "PASS"
               for _, num, oid, verdict in leads), "prior conflict"
    assert sorted(key for key, *_ in leads) == [
        "EVD-452646", "EVD-453602", "EVD-453603", "EVD-453779", "EVD-453780"], "history coverage"


def history(idx, links):
    removed = HERE.parent / "revert-batches-5-6-2026-11-22/quarantine"
    assert not any(r["registry"] == "USDOT" for r in rows((removed / "registry_links.csv").read_bytes()))
    codes = {r["registry_id"]: r["org_id"] for r in links}
    leads = []
    for r in rows((removed / "evidence_leads.csv").read_bytes()):
        if r["source"] != "FMCSA Company Census bulk file":
            continue
        num = re.search(r"USDOT (\d+)", r["source_ref"])[1]
        oid = r["record_id"]
        if r["record_table"] == "sites":
            oid = idx.sites[oid]["org_id"]
        if num in codes or oid in codes.values():
            leads.append((r["evidence_id"], num, oid, r["verdict"]))
    veto(codes, leads)
    reject("history coverage", veto, codes, leads[1:])
    reject("prior conflict", veto, codes, [(*leads[0][:3], "FAIL"), *leads[1:]])


def controls(found, owners, links):
    a, b = links
    oid = a["org_id"]
    n, row = found[a["registry_id"]]
    for field, bad, reason in [
        ("DOT_NUMBER", b["registry_id"], "locator"), ("LEGAL_NAME", "Other Inc", "operator"),
        ("DBA_NAME", "Division", "form"), ("BUSINESS_ORG_ID", "", "form"),
        ("BUSINESS_ORG_DESC", "", "form"), ("STATUS_CODE", "I", "carrier"),
        ("CARSHIP", "S", "carrier"), ("PHY_COUNTRY", "CA", "carrier"),
        ("CARRIER_OPERATION", "", "operation"), ("PRIOR_REVOKE_FLAG", "Y", "revocation"),
        ("PRIOR_REVOKE_DOT_NUMBER", "1", "revocation"), ("MCS150_DATE", "20261122", "filing"),
        ("MCS150_DATE", "20151201", "filing"), ("PHY_CITY", "Elsewhere", "locality"),
        ("PHY_STATE", "PA", "locality"), ("PHY_ZIP", "00000", "ZIP"),
        ("PHY_STREET", "1 Other Rd", "street"), ("PHY_STREET", row["PHY_STREET"]+" Suite 1", "unit"),
    ]:
        reject(reason, carrier, owners[oid], a, n, row | {field: bad})
    mailing = dict(row, MAIL_STREET=row["PHY_STREET"], CARRIER_MAILING_STREET=row["PHY_STREET"], PHY_STREET="")
    reject("street", carrier, owners[oid], a, n, mailing)
    reject("operator", carrier, owners[b["org_id"]], a, n, row)
    reject("locator", carrier, owners[oid], a, n + 1, row)
    for data, reason in [(b"a,a\n", "header"), (b"a,b\n1\n", "width")]:
        reject(reason, list, records(io.BytesIO(data)))
    try:
        list(records(io.BytesIO(b"a,b\n1,\xff\n")))
    except UnicodeDecodeError:
        pass
    else:
        raise AssertionError("accepted invalid UTF-8")
    reject("locator", carrier, owners[oid], dict(a, data_record=""), n, row)


def sources(store, links):
    pins = pinned("INPUTS.sha256", "806c8f9f9fd6693b8a414705746603777bed795f7b75019f6a2a4ec80cd1d03a")
    entries = [(store / file, digest) for digest, file in
               (line.split("  ") for line in pins.decode().splitlines())]
    meta, hashes, company, done, start, script, ita = entries

    def checked(entry):
        path, seal = entry
        data = path.read_bytes()
        assert sha256(data).hexdigest() == seal, "receipt"
        return data

    reject("receipt", checked, (start[0], "0"*64))
    assert checked(start).strip() == b"2026-11-21" and checked(done).strip() == b"2026-11-21_23:01:40"
    assert checked(hashes).decode().strip() == company[1]+"  "+company[0].name
    assert b'"A": "ACTIVE"' in checked(script)
    info = json.loads(checked(meta))
    assert info["id"] == "az4n-8mr2" and info["rowsUpdatedAt"] == 1795214435
    assert info["metadata"]["custom_fields"]["Common Core 3"]["Publisher"] == "Federal Motor Carrier Safety Administration"
    idx = gate.Index.load()
    history(idx, links)
    owners = premises(idx, links)
    corroborate(ita, idx, owners)
    found = census(company, [x["name"] for x in info["columns"]], owners, links)
    controls(found, owners, links)


def delta(before, after, suffix):
    assert after.endswith(suffix) and after[:-len(suffix)] == before, "append or reversal"


def check_head(links):
    assert not git("status", "--porcelain"), "use the clean pass head"
    git("merge-base", "--is-ancestor", BASE, "HEAD")
    files = {"README.md", "check.py", "packet.csv", "INPUTS.sha256"}
    paths = git("diff", "--no-renames", "--name-only", BASE, "HEAD").decode().splitlines()
    assert set(paths) == {TABLE, "tasks/QUEUE.md"} | {f"tasks/{HERE.name}/{f}" for f in files}
    assert sha256(git("show", "HEAD:tasks/QUEUE.md")).hexdigest() == "f3a78458142f92e5ef899cc8adbcbc34ac91fd9d5382a57b92d6d83388c5db48"
    before, after = git("show", BASE+":"+TABLE), git("show", "HEAD:"+TABLE)
    assert len(rows(before)) == 8104 and not any(r["registry"] == "USDOT" for r in rows(before))
    assert after == Path(TABLE).read_bytes() and packet() == links
    suffix = encode([list(r.values())[:6] for r in links])
    delta(before, after, suffix)
    wrong_site = encode([[*list(r.values())[:5], "SITE-000001"] for r in links])
    held = encode([[HELD, *list(links[0].values())[1:6]]])
    reject("append or reversal", delta, before, after + held, suffix)
    for r in links:
        reject("append or reversal", delta, before, before + encode([list(r.values())[:6]]), suffix)
    for bad in (before, after+suffix, after[1:], before+wrong_site):
        reject("append or reversal", delta, before, bad, suffix)
    print("PASS 2 corporate USDOT links, 8104 prior rows, byte reversal and controls")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--store", type=Path, required=True)
    links = packet()
    sources(parser.parse_args().store, links)
    check_head(links)
