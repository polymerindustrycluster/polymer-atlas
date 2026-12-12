"""Recheck the seven PIC-18 mixing labels and two site disclosures at this revision."""
if not __debug__:
    raise SystemExit("Run without -O")

from contextlib import closing, redirect_stdout
import csv
from datetime import datetime
import io
import os
from pathlib import Path
import runpy
import shutil
import sqlite3
import sys
from tempfile import TemporaryDirectory
from time import sleep
from unittest.mock import patch
from zipfile import ZipFile
from zoneinfo import ZoneInfo

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
DATA = ROOT / "data"
BASE = "0246837dc9ebcbfe31c0d7fc0a08f18027f2d42d"
SEAL = "798e7dbc74c7d757b01bc9cf67546530ef23d273c168df0ac5647e8eacc4598a"
CAPS = "data/site_capabilities.csv"
TERM, DAY = "rubber_mixing_compounding", "2026-12-12"
POLY, WOOSTER = "SITE-000539", "SITE-000672"
READ = HERE.parent / "reread-labels-2026-11-26"
prior = runpy.run_path(str(HERE.parent / "pic18-plant-pages-2026-12-11/check.py"))
git, sha, parse, csv_bytes, Body, gate = (prior[k] for k in "git sha parse csv_bytes Body gate".split())
import atlas
import build_sqlite
import export_release as release
import match_program_capabilities as pm
from matching import same_street
from regions import PIC18
import site_corpus
import value_basis as vb


def reject(fn, *args):
    try:
        fn(*args)
    except (ValueError, AssertionError):
        return
    raise AssertionError(f"missed defect in {fn.__name__}")


def location(site, owner, name, street, city, state, zipcode):
    assert gate.name_key(name) == gate.name_key(owner["legal_name"])
    assert street and same_street(street, site["street_address"])
    assert (city.upper(), state, zipcode) == (site["city"].upper(), "OH", site["zip"])


# Member, full data count and one-based logical record positions (header excluded).
# Distinct facility/establishment IDs are cross-checks, never a registry join.
SOURCES = {
    "ICIS-AIR_downloads.zip": ("ICIS-AIR_FACILITIES.csv", 280600,
        {"OH0000000228000190": (209970, POLY, "110000385805"),
         "OH0000000285030378": (206872, WOOSTER, "110009619207")}),
    "state_single_oh.zip": ("STATE_SINGLE_OH.CSV", 104966,
        {"110009619207": (89464, WOOSTER, "WAYNE COUNTY RUBBER INC."),
         "110071334141": (89497, WOOSTER, "WOOSTER ELASTOMERS LLC")}),
    "ITA_300A_Summary_Data_2023.zip": ("ITA 300A Summary Data 2023 through 12-31-2024_v2.csv", 394234,
        {"2206230": (101087, WOOSTER, "1068556"), "2478200": (372243, WOOSTER, "1238073")}),
    "ITA_300A_Summary_Data_2024.zip": ("ITA_300A_Summary_Data_2024_through_12-31-2025_v2.csv", 398620,
        {"2635364": (134058, WOOSTER, "1068556")}),
}


def business(r, member, extra, site, owner):
    if member.startswith("ICIS"):
        assert r["REGISTRY_ID"] == extra
        fields = "FACILITY_NAME STREET_ADDRESS CITY STATE ZIP_CODE"
    elif member.startswith("STATE"):
        assert r["PRIMARY_NAME"] == extra and r["LOCATION_ADDRESS"] == "1205 E BOWMAN ST"
        assert (r["CITY_NAME"], r["STATE_CODE"], r["POSTAL_CODE"]) == ("WOOSTER", "OH", "44691")
        assert "Wayne County Rubber" in pm.tokens(owner["trade_names"])
        return
    else:
        assert r["year_filing_for"] == member.replace("_", " ").split()[4] and r["establishment_id"] == extra
        assert r["company_name"] == "Wooster Elastomers"
        fields = "establishment_name street_address city state zip_code"
    location(site, owner, *(r[k] for k in fields.split()))


def agency(raw, filename, sites, owners):
    member, count, targets = SOURCES[filename]
    ita = member.startswith("ITA")
    key = "id" if ita else "PGM_SYS_ID" if member.startswith("ICIS") else "REGISTRY_ID"
    keep = {"REGISTRY_ID", "FACILITY_NAME", "STREET_ADDRESS", "CITY", "STATE", "ZIP_CODE",
            "PRIMARY_NAME", "LOCATION_ADDRESS", "CITY_NAME", "STATE_CODE", "POSTAL_CODE",
            "company_name", "establishment_name", "establishment_id", "year_filing_for",
            "street_address", "city", "state", "zip_code"}
    seen = set()
    with ZipFile(io.BytesIO(raw)) as z:
        assert z.namelist().count(member) == 1
        with z.open(member) as f:
            rows = csv.reader(io.TextIOWrapper(f, encoding="utf-8-sig" if ita else "latin1", newline=""), strict=True)
            cols = next(rows)
            assert len(cols) == len(set(cols))
            k = cols.index(key)
            for n, cells in enumerate(rows, 1):
                assert len(cells) > k
                rid = cells[k]
                if rid not in targets:
                    continue
                ordinal, sid, extra = targets[rid]
                assert n == ordinal and rid not in seen and len(cells) == len(cols)
                seen.add(rid)
                site = sites[sid]
                fields = {h: cells[i] for i, h in enumerate(cols) if h in keep}
                args = (member, extra, site, owners[site["org_id"]])
                business(fields, *args)
                if ita:
                    reject(business, dict(fields, year_filing_for="2022"), *args)
                    reject(business, dict(fields, establishment_id=""), *args)
                elif member.startswith("ICIS"):
                    reject(business, dict(fields, STREET_ADDRESS="1 Other St"), *args)
                    reject(business, dict(fields, FACILITY_NAME="Other"), *args)
    assert n == count and seen == targets.keys()
    print(member, n, "records,", len(seen), "business rows verified")


def inputs(sites, owners):
    store = Path(os.environ["ATLAS_STORE"])
    manifest = set((store / "raw/MANIFEST.sha256").read_text().splitlines())
    pins = (HERE / "INPUTS.sha256").read_bytes()
    assert sha(pins) == SEAL, "changed pins"
    used = set()
    for line in pins.decode().splitlines():
        digest, name = line.split("  ")
        public = name.startswith("raw/")
        if public:
            assert digest + "  ./" + name[4:] in manifest
        raw = ((store if public else ROOT) / name).read_bytes()
        assert sha(raw) == digest, name
        if public:
            agency(raw, Path(name).name, sites, owners)
            used.add(Path(name).name)
    assert used == SOURCES.keys()


def passages(sid, quote, text, body):
    spans = ([(204, "custom rubber-dispersion compounding"), (959, "Located in the industrial hub of Middlefield, Ohio"),
              (1176, "It houses state-of-the-art mixing"), (1203, quote), (1296, "Rubber-mixing mills")]
             if sid == POLY else [(146, "established in 1991 as Wayne County Rubber."), (190, quote),
                                   (263, "located in the original Rubbermaid building in Wooster, Ohio."),
                                   (325, "We manufacture orders of all sizes")])
    assert sid in (POLY, WOOSTER)
    for offset, phrase in spans:
        assert phrase and text.startswith(phrase, offset) and body.count(phrase) == 1, (sid, offset)


def page(sid, raw, url, quote, digest):
    html = raw.decode()
    assert not site_corpus.challenged(200, html) and not site_corpus.private_page(url, html)
    text = gate.capture_text(raw)
    assert sha(text.encode()) == digest, f"{sid} changed text"
    parser = Body()
    parser.feed(html)
    parser.close()
    body = gate.norm_space(" ".join(parser.main or parser.parts))
    passages(sid, quote, text, body)
    reject(passages, sid, quote, text, body.replace(quote, ""))
    reject(passages, sid, quote, text[:200], body)
    reject(passages, sid, quote, text, "Our company mixes rubber")


def held(packet, evidence):
    pages = Path(os.environ["ATLAS_PAGES"])
    errors = []
    urls = vb.load_page_urls(READ, errors)
    assert not errors
    labels = pm.read_rows(READ / "VALUE_VERDICTS.csv")
    captures = pm.read_rows(HERE / "CAPTURES.csv")
    archives = pm.read_rows(DATA / "archive_links.csv")
    jobs = []
    for sid, item in packet.items():
        ev = evidence[item["evidence_id"]]
        v, = [r for r in labels if (r["record_id"], r["field"], r["value"]) == (sid, "processes", TERM)]
        assert (v["owner"], v["record_table"], v["class"], v["grain"]) == (item["org_id"], "sites", "STATED", "plant")
        assert (ev["record_id"], ev["record_table"], ev["claim_type"], ev["source_class"]) == (sid, "sites", "scope", "own_site")
        assert TERM in ev["claim_detail"] and not vb.replay(v, pages), f"{sid} held evidence"
        url, requested = urls[v["page_sha256"]]
        assert ev["source_ref"].replace("http://", "https://", 1) == url
        if item["decision"] != "admit":
            continue
        path = pages / v["page_path"]
        mf, = [m for m in vb.read_csv(path.parent / "manifest.csv") if m["sha256"] == v["page_sha256"]]
        assert (mf["org_id"], mf["status"], mf["url"], mf["final_url"] or mf["url"]) == (item["org_id"], "ok", url, url)
        assert not requested and v["page_path"] == "pic18-corpus-2026-11-16/" + mf["raw_file"]
        arc, = [a for a in archives if a["evidence_id"] == ev["evidence_id"]]
        stamp = arc["archive_ref"].split("/web/")[1].split("/")[0]
        assert datetime.strptime(stamp, "%Y%m%d%H%M%S").date().isoformat() == arc["captured_at"]
        assert arc["archive_ref"] == f"https://web.archive.org/web/{stamp}/{url}"
        site_pages = [c for c in captures if c["site_id"] == sid]
        assert len({c["main_sha256"] for c in site_pages}) == 1
        page(sid, path.read_bytes(), url, v["quote"], site_pages[0]["main_sha256"])
        for role, link in [("live", url), ("archive", f"https://web.archive.org/web/{stamp}id_/{url}")]:
            c, = [r for r in captures if (r["site_id"], r["role"]) == (sid, role)]
            assert c["url"] == link and c["read_utc"].endswith("+00:00")
            assert datetime.fromisoformat(c["read_utc"]).astimezone(ZoneInfo("America/New_York")).date().isoformat() == DAY
            jobs.append((c, url, v["quote"]))
    assert len(jobs) == len(captures) == 4
    print("Seven held labels and two original plant pages verified")
    return jobs


def web(jobs):
    for c, url, quote in jobs:
        sid, role = c["site_id"], c["role"]
        raw = gate.fetch_url(c["url"])
        page(sid, raw, url, quote, c["main_sha256"])
        assert role != "archive" or sha(raw) == c["sha256"], f"{sid} archive changed"
        print(sid, role, "text verified, original HTML digest matches:", sha(raw) == c["sha256"], flush=True)
        sleep(1)


def key(c):
    return c["site_id"], c["capability_type"], c["term"]


def validate_claim(c, item, site, owner, url, occupied, hidden):
    sid = site["site_id"]
    assert item["decision"] == "admit" and item["site_id"] == sid and c["capability_id"] == item["capability_id"]
    assert key(c) == (sid, "process", TERM) and key(c) not in occupied
    assert ("sites", sid, "processes", TERM) not in hidden
    assert c["org_id"] == site["org_id"] == item["org_id"] == owner["org_id"]
    assert owner["status"] == "active" and not owner["successor_org_id"] and site["site_type"] == "manufacturing_plant"
    assert gate.website_domain_matches(url, owner["website"]) and c["source_ref"] == url and url.startswith("https://")
    assert c["provenance"] == "company_disclosed" and c["observed_date"] == DAY
    assert c["withdrawn_date"] == c["review_status"] == ""


def plan(old, sites, owners, evidence, packet):
    basis = pm.read_rows(DATA / "value_basis.csv")
    selected = {s["site_id"] for s in sites.values() if s["state"] == "OH" and s["county"] in PIC18
                and s["operating_status"] == "active" and s["verification_tier"] in pm.TIERS
                and TERM in pm.tokens(s["processes"])}
    stated = pm.index_unique([b for b in basis if b["record_table"] == "sites" and b["record_id"] in selected
                              and b["field"] == "processes" and b["value"] == TERM and b["basis"] == "stated"], "record_id")
    assert stated.keys() == packet.keys() == {f"SITE-{n:06d}" for n in (186, 187, 202, 240, 456, 539, 672)}
    assert TERM in pm.vocabulary(ROOT / "scripts/validate.py")["process"]
    ids = set(pm.index_unique(old, "capability_id")) | atlas.reserved_ids(ROOT / "tasks")["CAP"]
    assert "CAP-001000–001999" in git("show", f"{BASE}:tasks/QUEUE.md").decode()
    first = 1 + max(1999, max(int(cid[4:]) for cid in ids))
    occupied = {key(c): c for c in old}
    assert len(occupied) == len(old) == 600 and first == 2013
    additions = []
    for sid, item in packet.items():
        site = sites[sid]
        assert item["org_id"] == site["org_id"] and item["evidence_id"] == stated[sid]["evidence_id"]
        existing = occupied.get((sid, "process", TERM))
        if sid == "SITE-000240":
            assert item["decision"] == "preserve" and item["capability_id"] == existing["capability_id"] == "CAP-000488"
            assert existing["org_id"] == site["org_id"] and not existing["review_status"] and not existing["withdrawn_date"]
            continue
        assert existing is None
        if sid not in (POLY, WOOSTER):
            assert item["decision"] == "hold" and not item["capability_id"]
            continue
        owner = owners[site["org_id"]]
        local = [s for s in sites.values() if s["state"] == "OH" and s["city"].casefold() == site["city"].casefold()]
        assert sum(s["org_id"] == site["org_id"] for s in local) == 1
        assert sum(bool(s["street_address"]) and same_street(site["street_address"], s["street_address"]) for s in local) == 1
        url = evidence[item["evidence_id"]]["source_ref"]
        c = dict(capability_id=f"CAP-{first + len(additions):06d}", site_id=sid, org_id=site["org_id"],
                 capability_type="process", term=TERM, provenance="company_disclosed", source_ref=url,
                 observed_date=DAY, withdrawn_date="", created_by="codex " + HERE.name, notes=item["scope"], review_status="")
        args = (item, site, owner, url)
        hidden = vb.withheld_keys(basis)
        validate_claim(c, *args, occupied, hidden)
        for field, bad in [("org_id", "ORG-000179"), ("site_id", "SITE-000186"), ("term", "rubber_extrusion"),
                           ("source_ref", ""), ("observed_date", "2025-12-12"), ("review_status", "review_hold"),
                           ("withdrawn_date", DAY), ("provenance", "government_filing")]:
            reject(validate_claim, dict(c, **{field: bad}), *args, occupied, hidden)
        reject(validate_claim, c, *args, {key(c): dict(c, review_status="review_hold")}, hidden)
        reject(validate_claim, c, *args, occupied, {("sites", sid, "processes", TERM)})
        additions.append(c)
    assert [c["site_id"] for c in additions] == [POLY, WOOSTER]
    assert pm.read_rows(HERE / "CLAIMS_CHECKED.csv") == [
        dict(table="site_capabilities", record_id=c["capability_id"], field="term", verdict="verified", evidence_id="")
        for c in additions]
    return additions


def delta(original, additions, actual):
    assert actual == original + csv_bytes(additions, next(parse(original)), with_header=False), "not the exact two additions"
    assert actual.rsplit(b"\n", 3)[0] + b"\n" == original, "rollback loss"


def programs(sites, owners, old, additions):
    courses = pm.read_rows(DATA / "programs.csv")
    vocab = pm.vocabulary(ROOT / "scripts/validate.py")
    for state, count, ids in [("OH", 428, (8, 9)), ("", 2617, (8, 9, 51))]:
        def pairs(rows):
            matches = pm.match(sites.values(), courses, owners.values(), rows, vocab, state, state)["matches"]
            index = {(m["site_id"], m["program_id"]): m for m in matches}
            assert len(index) == len(matches)
            return index
        before, after = pairs(old), pairs(old + additions)
        assert len(before) == count and all(after.get(k) == m for k, m in before.items())
        assert after.keys() - before.keys() == {(c["site_id"], f"PROG-{i:06d}") for c in additions for i in ids}
        for c in additions:
            proof = {k: c[k] for k in ("capability_id", "capability_type", "term", "provenance", "source_ref", "observed_date")}
            for i in ids:
                m = after[c["site_id"], f"PROG-{i:06d}"]
                assert m["operator_id"] == c["org_id"] and m["capability_evidence"] == [proof]
                assert m["exact_terms"] == [dict(axis="process", term=TERM)]
        for change in [dict(withdrawn_date=DAY), dict(review_status="review_hold")]:
            assert pairs(old + [dict(c, **change) for c in additions]) == before
        def counts(d):
            return len(d), len({s for s, _ in d}), len({m["operator_id"] for m in d.values()})
        print(state or "National", "pairs, sites, operators", counts(before), "->", counts(after))


def snapshot(root, content):
    data, build = root / "data", root / "build"
    (root / CAPS).write_bytes(content)
    caps = pm.index_unique(list(parse(content)), "capability_id")
    held_ids = {f"CAP-{i:06d}" for i in range(64, 106) if i != 88}
    assert {k for k, c in caps.items() if c["review_status"]} == held_ids
    live = {k: c for k, c in caps.items() if k not in held_ids and not c["withdrawn_date"]}
    db, out = build / "polymer-atlas.db", build / "release"
    with patch.object(build_sqlite, "ROOT", root), redirect_stdout(io.StringIO()):
        build_sqlite.build(db)
    with patch.multiple(release, DATA=data, BUILD=build, DB=db, RELEASE=out), \
            patch.object(sys, "argv", ["export_release", "--no-build"]), redirect_stdout(io.StringIO()):
        release.main()
    assert pm.index_unique(pm.read_rows(out / CAPS), "capability_id") == live
    groups = []
    for path, expected in [(db, caps), (out / db.name, live)]:
        with closing(sqlite3.connect(path)) as con:
            groups.append(set(con.execute("SELECT * FROM org_capability_rollup")))
            con.row_factory = sqlite3.Row
            rows = [{k: v or "" for k, v in dict(r).items()} for r in con.execute("SELECT * FROM site_capabilities")]
            assert pm.index_unique(rows, "capability_id") == expected
            if path != db:
                for _, sid, field, term in vb.SITE_TAG_HOLDS:
                    row, = con.execute("SELECT * FROM sites WHERE site_id=?", (sid,))
                    assert term not in (row[field] or "").split(";")
    assert groups[0] == groups[1]
    return groups[0]


def consumers(original, actual, additions, owners):
    assert set(vb.SITE_TAG_HOLDS) == {("sites", f"SITE-{n:06d}", f, t) for n in range(2874, 2881)
                                     for f, t in (("processes", "color_masterbatch"), ("materials", "inks_colorants_masterbatch"))}
    with TemporaryDirectory() as tmp:
        root = Path(tmp)
        shutil.copytree(DATA, root / "data")
        before = snapshot(root, original)
        after = snapshot(root, actual)
        assert len(before) == 308 and len(after) == 310
        assert after == before | {(c["org_id"], owners[c["org_id"]]["legal_name"], "process", TERM, 1, DAY) for c in additions}
    tables = atlas.load_tables(DATA)
    shown = [atlas.clean(c) for c in atlas.visible_rows(tables["site_capabilities"])]
    assert shown == [c for c in parse(actual) if not c["review_status"]] and len(shown) == 561
    for c in additions:
        row, = atlas.show(tables, c["capability_id"])["records"]
        assert row["fields"] == c and c in atlas.show(tables, c["site_id"])["capabilities"]
    assert not atlas.show(tables, "CAP-000064")["records"]
    for _, sid, field, term in vb.SITE_TAG_HOLDS:
        (_, _, site), = atlas.find_records(tables, sid)
        assert term not in pm.tokens(site[field])
    print("Raw and release rollups 308 -> 310, both public formats 559 -> 561, CLI and 41/14 holds checked")


def main():
    original = git("show", f"{BASE}:{CAPS}")
    actual = (ROOT / CAPS).read_bytes()
    old = list(parse(original))
    sites = pm.index_unique(vb.table_rows(DATA, "sites"), "site_id")
    owners = pm.index_unique(vb.table_rows(DATA, "organizations") + pm.read_rows(DATA / "ecosystem.csv"), "org_id")
    evidence = pm.index_unique(pm.read_rows(DATA / "evidence_sites_OH.csv"), "evidence_id")
    packet = pm.index_unique(pm.read_rows(HERE / "packet.csv"), "site_id")
    additions = plan(old, sites, owners, evidence, packet)
    delta(original, additions, actual)
    for bad in [original, actual[:-2], actual.replace(b"CAP-000488", b"CAP-002013"), actual + actual.splitlines(True)[-1]]:
        reject(delta, original, additions, bad)
    assert git("diff", "--name-only", BASE, "--", "data").decode().splitlines() == [CAPS]
    assert not git("ls-files", "--others", "--", "data")
    inputs(sites, owners)
    jobs = held(packet, evidence)
    programs(sites, owners, old, additions)
    consumers(original, actual, additions, owners)
    web(jobs)
    print("PASS seven labels, two additions, four held out, ALTTRAN preserved and exact rollback")


if __name__ == "__main__":
    main()
