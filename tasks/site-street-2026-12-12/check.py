"""python3 -B tasks/site-street-2026-12-12/check.py build/pages

Compare a complete street map build with the public shards, including every target.
"""
import csv
import json
import re
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, "scripts")
from regions import PIC18


def records(table):
    seen = set()
    for path in sorted(Path("data").glob(table + "_*.csv")):
        with path.open(encoding="utf-8-sig") as src:
            for row in csv.DictReader(src):
                key = row["site_id" if table == "sites" else "org_id"]
                assert key not in seen, key
                seen.add(key)
                yield row


def reconcile(root):
    data = json.loads((root / "sites.json").read_text())
    assert data["cols"] == "id lat lon name org city st ring inh tier status co street zip".split()
    owners = {r["org_id"]: r for r in records("organizations")}
    with open("data/ecosystem.csv", encoding="utf-8-sig") as src:
        owners.update({r["org_id"]: dict(r, ring_primary="5") for r in csv.DictReader(src)})
    sites = list(records("sites"))
    expected, missing, region = {}, set(), []
    for s in sites:
        sid, oid = s["site_id"], s["org_id"]
        active = s["operating_status"] == "active" and s["state"] == "OH" and s["county"] in PIC18
        if not s["latitude"] and not s["longitude"]:
            if active:
                missing.add(sid)
            continue
        ring = s["ring_primary"] or owners[oid]["ring_primary"]
        assert data["orgs"][oid] == owners[oid]["legal_name"]
        expected[sid] = [sid, round(float(s["latitude"]), 5), round(float(s["longitude"]), 5),
                         s["site_name"], oid, s["city"], s["state"], ring, int(not s["ring_primary"] and bool(ring)),
                         s["verification_tier"], s["operating_status"], s["county"], s["street_address"].strip(), s["zip"]]
        if active:
            region.append(expected[sid])
    assert expected and region and len(expected) == len(data["rows"])
    assert {r[0]: r for r in data["rows"]} == expected
    assert set(data["orgs"]) == {r[4] for r in expected.values()}
    targets = {s["site_id"]: s["org_id"] for s in sites if s["site_id"] in expected or s["site_id"] in missing}
    for oid in set(targets.values()):
        page = (root / "orgs" / (oid + ".html")).read_text()
        for sid in re.findall('id="(SITE-[0-9]+)"', page):
            if sid in targets:
                assert targets.pop(sid) == oid
    assert not targets, list(targets)[:4]
    positions = Counter(tuple(r[1:3]) for r in region)
    print(len(data["rows"]), "mapped of", len(sites), "sites. Active PIC-18 mapped", len(region),
          "owners", len({r[4] for r in region}), "tiers", Counter(r[9] for r in region),
          "positions", len(positions), Counter(positions.values()), "unmapped", len(missing),
          "of which A-C", sum(s["site_id"] in missing and s["verification_tier"] in ("A", "B", "C") for s in sites))
    return data, missing


if __name__ == "__main__":
    root = Path(sys.argv[1])
    data, missing = reconcile(root)
    index = (root / "map-sites.html").read_text()
    mapped, extra = index.split('id="unmapped"')
    for body, ids in [(mapped, {r[0] for r in data["rows"]}), (extra, missing)]:
        links = re.findall('href="orgs/(ORG-[0-9]+).html#(SITE-[0-9]+)"', body)
        assert len(links) == len(ids) and {sid for _, sid in links} == ids
        assert set(links) == {(s["org_id"], s["site_id"]) for s in records("sites") if s["site_id"] in ids}
    print("All mapped IDs, data fields, profile anchors and static index links agree")
