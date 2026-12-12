"""Rebuild the historical bands in memory from two full public releases."""
import argparse
import csv
import hashlib
import io
import json
import runpy
import subprocess
import sys
import urllib.request
from collections import Counter, defaultdict
from datetime import date
from pathlib import Path

if not __debug__:
    raise SystemExit("Run without -O")

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
BASE = "46ecdc245382bcc7da2be6ccca12adf51e899245"
DAY = date(2026, 12, 12)
LABEL = "codex pic18-ppp-bands-2026-12-12"
PRIOR = ROOT / "tasks/ppp-size-bands-2026-11-16"
sys.path.insert(0, str(ROOT / "scripts"))
import atlas
import check_evidence_binding as gate
import matching
from regions import PIC18

old = runpy.run_path(str(PRIOR / "build.py"))
band, approved = old["band"], old["loan_date"]
FRAME = {f"ORG-{n:06}": f"SITE-{i:06}" for n, i in
         [(60, 60), (389, 417), (601, 640), (790, 854), (1922, 1913),
          (1972, 1966), (2156, 2113), (2163, 2120)]}


def git(*args):
    return subprocess.check_output(["git", *args], cwd=ROOT)


def same_site(r, s):
    x, y = s["street_address"], r["BorrowerAddress"]
    return (r["BorrowerState"] == s["state"] == "OH" and r["BorrowerCity"]
            and s["city"].casefold() == r["BorrowerCity"].casefold()
            and x and y and atlas.street_key(x) == atlas.street_key(y)
            and matching.same_street(x, y) and matching.designators_compare(x, y) == "equal"
            and matching.units(x) == matching.units(y) and matching.buildings(x) == matching.buildings(y)
            and (not s["zip"] or s["zip"][:5] == r["BorrowerZip"][:5]))


class Direct(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


def verify(pin, digest, size, counts):
    assert digest == pin["sha256"] and size == pin["bytes"] and counts == pin["counts"], pin["file"]


def sources(store, idx):
    pins = (HERE / "INPUTS.sha256").read_text().splitlines()
    previous = git("show", BASE + ":tasks/ppp-size-bands-rerun-2026-11-26/INPUTS.sha256")
    assert pins[:2] == previous.decode().splitlines()
    paths = [str((PRIOR / p).relative_to(ROOT)) for p in ("source_manifest.json", "build.py")]
    paths += ["scripts/" + p + ".py" for p in
              ("atlas", "matching", "check_evidence_binding", "regions", "build_form5500_spine")]
    assert pins[2:] == [hashlib.sha256(git("show", BASE + ":" + p)).hexdigest() + "  " + p for p in paths]
    for line in pins:
        digest, name = line.split("  ")
        path = (store if name.startswith("provenance/") else ROOT) / name
        assert hashlib.sha256(path.read_bytes()).hexdigest() == digest, name
    manifest = json.loads((PRIOR / "source_manifest.json").read_bytes())
    assert [m["file"] for m in manifest] == ["public_150k_plus_240930.csv", "public_up_to_150k_9_240930.csv"]
    old["loans"].__globals__["SOURCE"] = store / "provenance/ppp-loan-scout-2026-11-16"
    earlier = {r["LoanNumber"]: r for r in old["loans"]()}
    assert len(earlier) == 1953
    names, streets = defaultdict(set), defaultdict(set)
    for oid, org in idx.tables["organizations"].items():
        for _, name in atlas.org_name_fields(org):
            if atlas.name_key(name):
                names[atlas.name_key(name)].add(oid)
    for oid, sid in FRAME.items():
        streets[atlas.street_key(idx.sites[sid]["street_address"])].add(oid)
    seen, extra = set(), Counter()
    candidates, neighbors = defaultdict(list), Counter()
    for pin in manifest:
        assert pin["release"] == "2024-09-30"
        assert pin["url"] == "https://data.sba.gov/sites/default/files/distribution/SBA-OCA-2022-07-001/" + pin["file"]
        req = urllib.request.Request(pin["url"], headers={"Accept-Encoding": "identity",
                                                          "User-Agent": "Atlas public source verification"})
        counts, sha = Counter(), hashlib.sha256()
        with urllib.request.build_opener(Direct()).open(req, timeout=110) as src:
            assert src.status == 200 and src.headers.get_content_type() == "text/csv"
            size = int(src.headers["Content-Length"])
            assert size == pin["bytes"]

            def lines():
                for buf in src:
                    sha.update(buf)
                    yield buf.decode("cp1252")

            rows = csv.reader(lines(), strict=True)
            keys = next(rows)
            assert len(set(keys)) == len(keys) and all(keys)
            state = keys.index("BorrowerState")
            for n, values in enumerate(rows, 1):
                assert len(values) == len(keys), n
                counts["rows"] += 1
                if values[state] != "OH":
                    continue
                counts["ohio"] += 1
                r = dict(zip(keys, values))
                if not old["safe"](r):
                    counts["privacy_excluded_ohio"] += 1
                    continue
                key = r["LoanNumber"]
                assert key and key not in seen
                seen.add(key)
                if key in earlier:
                    assert all(r[k] == v for k, v in earlier[key].items() if k in r)
                    counts["retained"] += 1
                hits = names.get(atlas.name_key(r["BorrowerName"]), set())
                for oid in streets.get(atlas.street_key(r["BorrowerAddress"]), set()) - hits:
                    if same_site(r, idx.sites[FRAME[oid]]):
                        neighbors[oid] += 1
                for oid in hits & FRAME.keys():
                    assert hits == {oid}
                    candidates[oid].append(dict({k: r[k] for k in ("LoanNumber", "DateApproved",
                        "BorrowerName", "BorrowerAddress", "BorrowerCity", "BorrowerState",
                        "BorrowerZip", "BusinessType", "JobsReported")}, file=pin["file"], row=n,
                        retained=key in earlier))
                if len(hits) == 1 and key not in earlier:
                    oid = next(iter(hits))
                    s, _ = gate.delegated_site(idx, oid)
                    if (s and s["county"] in PIC18 and s["verification_tier"] in ("A", "B", "C") and same_site(r, s)
                            and band(r["JobsReported"]) and "2016-12-12" <= approved(r) <= DAY.isoformat()):
                        extra[oid] += 1
        verify(pin, sha.hexdigest(), size, counts)
        print(pin["file"], sha.hexdigest(), dict(counts), file=sys.stderr, flush=True)
    assert earlier.keys() <= seen and len(extra) == 13 and sum(extra.values()) == 18
    assert FRAME.keys() <= extra.keys()
    return candidates, neighbors


def evidence(r, table, rid, eid):
    day = approved(r)
    field = old["FIELDS"][table]
    return dict(evidence_id=eid, record_table=table, record_id=rid, claim_type="size_band",
                claim_detail=f'{field}={band(r["JobsReported"])}; historical {day[:4]} borrower-reported '
                f'employment figure, JobsReported={r["JobsReported"]}, band only; quote: '
                f'borrower_name: {r["BorrowerName"]}; business_type: {r["BusinessType"]}; '
                f'address: {r["BorrowerAddress"]}, {r["BorrowerCity"]}, OH {r["BorrowerZip"]}',
                source_class="government_filing",
                source_ref=f'SBA PPP LoanNumber {r["LoanNumber"]} ({r["file"]}, release 2024-09-30)',
                observed_date=day, tier_effect="supports_B", created_by=LABEL,
                notes="Historical SBA PPP approval date. Employment reference period unspecified.", address_role="")


# Site evidence for a public business premise, logical SBA data row, date, band,
# and the two allocated IDs (site, organization). None preserves a filled site.
ADMIT = {
    "ORG-002156": ("EVD-410503", 690467, "2020-04-15", "10-49", "EVD-483453", "EVD-483454"),
    "ORG-000389": ("EVD-340331", 410544, "2020-06-22", "1-9", "EVD-483455", "EVD-483456"),
    "ORG-000060": ("EVD-152023", 686084, "2021-02-10", "50-99", None, "EVD-483457"),
    "ORG-001972": ("EVD-399398", 699782, "2021-01-23", "10-49", None, "EVD-483458"),
}


def select(idx, oid, loans, neighbors, witness):
    org = idx.tables["organizations"][oid]
    s, issue = gate.delegated_site(idx, oid)
    assert not issue and s["site_id"] == FRAME[oid] and s["county"] in PIC18
    assert org["status"] == "active" and org["hq_state"] == "OH" and not org["parent_org_id"]
    assert s["site_type"] in {"tool_shop", "manufacturing_plant"} and not neighbors
    assert witness["record_id"] == s["site_id"] and s["street_address"].upper() in witness["claim_detail"].upper()
    assert sum(atlas.street_key(t["street_address"]) == atlas.street_key(s["street_address"])
               for t in idx.sites.values() if t["state"] == "OH") == 1
    keys = {atlas.name_key(n) for _, n in atlas.org_name_fields(org)}
    assert loans and len({r["LoanNumber"] for r in loans}) == len(loans)
    for r in loans:
        assert old["safe"](r) and atlas.name_key(r["BorrowerName"]) in keys and same_site(r, s)
        assert s["zip"] and r["BorrowerZip"][:5] == s["zip"][:5]
        assert not r["retained"] and band(r["JobsReported"])
        assert DAY.replace(year=DAY.year-10).isoformat() <= approved(r) <= DAY.isoformat()
    winner = max(loans, key=approved)
    assert sum(approved(r) == approved(winner) for r in loans) == 1
    legal = atlas.squash(winner["BorrowerName"])
    assert legal == atlas.squash(org["legal_name"].split(" dba ")[0]) or legal in atlas.squash(witness["claim_detail"])
    _, row, day, value, site_ev, _ = ADMIT[oid]
    assert (winner["row"], approved(winner), band(winner["JobsReported"])) == (row, day, value)
    assert s["employee_band_site"] == ("" if site_ev else value) and not org["employee_band_ohio"]
    return winner


def csv_bytes(rows):
    buf = io.StringIO()
    writer = csv.DictWriter(buf, fieldnames=list(rows[0]), lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    return buf.getvalue().encode()


def rebuild(idx, records, neighbors):
    assert records.keys() == FRAME.keys()
    assert sum(not idx.orgs[o]["employee_band_ohio"] for o in FRAME) == 8
    assert sum(not idx.sites[s]["employee_band_site"] for s in FRAME.values()) == 4
    previous = gate.rows(BASE, "evidence_*.csv")
    by_id = {e["evidence_id"]: e for e in previous}
    assert len(previous) == len(by_id) == 47983 and max(by_id) == "EVD-483452"
    assert max(atlas.reserved_ids(ROOT / "tasks")["EVD"], default="") < "EVD-483453"
    additions, packet, claims = [], [], []
    for oid, (premise, pos, day, value, site_ev, org_ev) in ADMIT.items():
        r = select(idx, oid, records[oid], neighbors.get(oid, 0), by_id[premise])
        sid = FRAME[oid]
        for e in previous:
            if e["record_id"] in (oid, sid) and e["claim_type"] == "size_band":
                prefix = "employee_band_site=" + value
                assert e["claim_detail"].startswith((prefix + ";", prefix + ":"))
        for table, rid, eid in (("sites", sid, site_ev), ("organizations", oid, org_ev)):
            if not eid:
                continue
            field = old["FIELDS"][table]
            assert idx.record(table, rid)["verification_tier"] in ("A", "B", "C")
            additions.append(evidence(r, table, rid, eid))
            packet.append(dict(evidence_id=eid, record_id=rid, org_id=oid, site_id=sid, premise=premise,
                               file=r["file"], data_row=pos, approval=day, band=value))
            claims.append(dict(table=table, record_id=rid, field=field, verdict="corrected", evidence_id=eid))
    assert [e["evidence_id"] for e in additions] == [f"EVD-{n}" for n in range(483453, 483459)]
    results = gate.judge_all([dict(e, _at=e["evidence_id"]) for e in additions], idx, strict_as_of=DAY)
    assert len(results) == 6 and all(v["verdict"] == "PASS" for v in results)
    expected = {HERE / "packet.csv": csv_bytes(packet), HERE / "CLAIMS_CHECKED.csv": csv_bytes(claims)}
    for table, field in old["FIELDS"].items():
        name = f"data/{table}_OH.csv"
        ev = f"data/evidence_{table}_OH.csv"
        base = git("show", BASE + ":" + name)
        rows = list(csv.DictReader(io.StringIO(base.decode(), newline=""), strict=True))
        assert csv_bytes(rows) == base
        added = [e for e in additions if e["record_table"] == table]
        for e in added:
            row, = [x for x in rows if x[old["KEYS"][table]] == e["record_id"]]
            assert not row[field]
            row[field] = e["claim_detail"].split(";", 1)[0].split("=")[1]
            row["notes"] += (f' BAND-SOURCE: {field}={row[field]} from historical SBA PPP loan approved '
                             f'{e["observed_date"]} ({e["evidence_id"]}, borrower-reported band only).')
        expected[ROOT / name] = csv_bytes(rows)
        prior = git("show", BASE + ":" + ev)
        header, tail = csv_bytes(added).split(b"\n", 1)
        assert prior.startswith(header + b"\n") and prior.endswith(b"\n")
        expected[ROOT / ev] = prior + tail
    return expected


def compare(expected, actual):
    assert expected.keys() == actual.keys()
    for path, wanted in expected.items():
        assert actual[path] == wanted, path.name


def rejects(fn, *args):
    try:
        fn(*args)
    except AssertionError:
        return
    raise ValueError("accepted a planted defect in " + fn.__name__)


def controls(idx, records, expected):
    oid = "ORG-002156"
    r, = records[oid]
    w = next(e for e in gate.rows(BASE, "evidence_sites_OH.csv") if e["evidence_id"] == ADMIT[oid][0])
    select(idx, oid, [r], 0, w)
    rejects(select, idx, oid, [], 0, w)
    rejects(select, idx, oid, [r], 1, w)
    rejects(select, idx, oid, [r], 0, dict(w, record_id=FRAME["ORG-000389"]))
    for change in (dict(BusinessType="Individual"), dict(BorrowerName="Other Corporation"),
                   dict(BorrowerAddress=r["BorrowerAddress"] + " Unit 9"), dict(BorrowerCity="Elsewhere"),
                   dict(BorrowerZip="99999"), dict(BorrowerState="PA"), dict(DateApproved="01/01/2015"),
                   dict(JobsReported="0"), dict(JobsReported="501"), dict(retained=True)):
        rejects(select, idx, oid, [dict(r, **change)], 0, w)
    for day in (r["DateApproved"], "02/01/2021"):
        rejects(select, idx, oid, [r, dict(r, LoanNumber="0000000000", DateApproved=day)], 0, w)
    original = idx.sites[FRAME[oid]]
    idx.sites[FRAME[oid]] = dict(original, employee_band_site="10-49")
    try:
        rejects(select, idx, oid, [r], 0, w)
    finally:
        idx.sites[FRAME[oid]] = original
    for path, body in expected.items():
        rejects(compare, expected, {**expected, path: body[:body.rstrip().rfind(b"\n")+1]})
    pin = json.loads((PRIOR / "source_manifest.json").read_bytes())[0]
    rejects(verify, pin, "0"*64, pin["bytes"], pin["counts"])
    rejects(verify, pin, pin["sha256"], pin["bytes"]-1, pin["counts"])
    rejects(verify, pin, pin["sha256"], pin["bytes"], {**pin["counts"], "rows": 1})


def check(idx, records, neighbors):
    expected = rebuild(idx, records, neighbors)
    controls(idx, records, expected)
    compare(expected, {p: p.read_bytes() for p in expected})
    changed = git("diff", "--no-renames", "--name-only", BASE, "--", "data").decode().splitlines()
    assert not git("ls-files", "--others", "--exclude-standard", "--", "data")
    assert set(changed) == {str(p.relative_to(ROOT)) for p in expected if p.parent == ROOT / "data"}
    print("PASS: 18 newly matched loans on 13 owners outside the prior 1,953. "
          "Six dated fills on four owners, six cells held. All data and defect checks passed.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--store", type=Path, required=True, help="Atlas store containing the two prior extracts")
    args = parser.parse_args()
    index = gate.Index.load(BASE)
    check(index, *sources(args.store, index))
