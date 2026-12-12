"""Replay the nine site facts, full capability delta and both consumers."""
import argparse
from contextlib import closing, redirect_stdout
import io
import os
from pathlib import Path
import runpy
import shutil
import sqlite3
from tempfile import TemporaryDirectory
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
BASE = "be5ab3d5b93efd8a4c015ffd48c93400b4fa6650"
CAPS = "data/site_capabilities.csv"
DAY = "2026-12-11"
SEAL = "f5e13d02cec028c8e1a7997ed657850ac86ed3b3fdb0dcb01953b38e6a6fa966"
air = runpy.run_path(str(HERE.parent / "pic18-air-permits-2026-12-11/check.py"))
web = runpy.run_path(str(HERE.parent / "pic18-plant-pages-2026-12-11/check.py"))
git, parse, require, sha, unique, csv_bytes, gate = (
    air[k] for k in ("git", "parse", "require", "sha", "unique", "csv_bytes", "gate"))
import build_sqlite
import match_program_capabilities as pm
import value_basis
from atlas import reserved_ids
from export_vocab import literal_constants


def reject(label, fn, *args):
    try:
        fn(*args)
    except SystemExit as exc:
        if label == "held":
            require(str(exc) == "SITE-001891: withheld", "held control failed for another reason")
        print("Rejected", label, exc)
    else:
        raise SystemExit(f"accepted planted {label}")


def replay(store):
    seal = (HERE / "INPUTS.sha256").read_bytes()
    raw = (air["HERE"] / "INPUTS.sha256").read_bytes()
    require(sha(seal) == SEAL and raw and seal.endswith(raw), "changed input pins")
    air["prior"]["inputs"](seal[:-len(raw)], ROOT)
    # Each original replay has its own application tree. Later ZIP fills are unrelated.
    sources = {}
    current = pm.index_unique(pm.read_rows(ROOT / air["EVIDENCE"]), "evidence_id")
    for prior, commit, args, packet in [
            (air, web["BASE"], (store,), "packet.csv"),
            (web, "aa7ac30d8c4f5049d31c1f4952b03454e0583d18", (), "CAPTURES.csv")]:
        files = prior["expected"](*args)
        for path, blob in files.items():
            rel = path if path.startswith("data/") else (prior["HERE"] / path).relative_to(ROOT)
            require(blob == git("show", f"{commit}:{rel}"), f"{rel}: original replay differs")
        rebuilt = pm.index_unique(parse(files[prior["EVIDENCE"]]), "evidence_id")
        for r in pm.read_rows(prior["HERE"] / packet):
            if r["field"] in ("processes", "materials"):
                eid = r["evidence_id"]
                require(eid not in sources, "ambiguous witness")
                require(current[eid] == rebuilt[eid], f"{eid}: changed witness")
                sources[eid] = r
    require(set(sources) == {f"EVD-{n}" for n in range(483397, 483406)}, "incomplete source set")
    return sources, current


def expected(store, old):
    sources, evidence = replay(store)
    sites = pm.index_unique(pm.read_rows(ROOT / air["SITES"]), "site_id")
    basis = pm.read_rows(ROOT / "data/value_basis.csv")
    held = value_basis.withheld_keys(basis)
    vocab = literal_constants()
    existing = pm.index_unique(old, "capability_id")
    used = set(existing) | reserved_ids(ROOT / "tasks")["CAP"]
    require("CAP-001000–001999".encode() in git("show", f"{BASE}:tasks/QUEUE.md"), "check reservation")
    first = 1 + max(1999, max(int(cid[4:]) for cid in used))
    key = lambda r: (r["site_id"], r["capability_type"], r["term"])
    occupied = unique(old, key, "prior capability")

    def check(r, src, ev):
        sid, axis, term = key(r)
        field = {"material": "materials", "process": "processes"}[axis]
        site, eid = sites[sid], r["evidence_id"]
        require(("sites", sid, field, term) not in held, f"{sid}: withheld")
        require((sid, r["org_id"], field, term, eid) == tuple(src[k] for k in
                ("site_id", "org_id", "field", "value", "evidence_id")), f"{eid}: wrong witness")
        require(site["org_id"] == r["org_id"] and site["operating_status"] == "active"
                and site["state"] == "OH" and site["county"] in air["prior"]["PIC18"]
                and site["verification_tier"] in pm.TIERS and term in pm.tokens(site[field]), f"{sid}: site changed")
        require(ev["record_table"] == "sites" and ev["record_id"] == sid and ev["evidence_id"] == eid
                and ev["tier_effect"] == "supports_" + site["verification_tier"]
                and ev["claim_detail"].startswith(f"{field} {term} "), f"{eid}: unbound")
        if "docid" in src:
            require(src["issued"] <= DAY < src["expires"] and ev["source_class"] == "government_filing"
                    and ev["observed_date"] == src["issued"], f"{eid}: permit term or class")
        else:
            require(ev["source_class"] == "own_site" and ev["source_ref"] == src["url"]
                    and dict(zip(value_basis.COLS, ("sites", sid, field, term, "stated", eid, DAY))) in basis,
                    f"{eid}: missing plant statement")
        require(key(r) not in occupied, f"{sid}: duplicate or withdrawn")
        return term in vocab["CAP_" + axis.upper()]

    packet = pm.read_rows(HERE / "packet.csv")
    require([r["evidence_id"] for r in packet] == list(sources), "packet omission or swap")
    kent = existing["CAP-001611"]
    require(key(kent) == ("SITE-000601", "process", "compounding") and not kent["withdrawn_date"]
            and kent["source_ref"].endswith("docid=4238201"), "Kent duplicate check changed")
    additions, claims = [], []
    for r in packet:
        eid = r["evidence_id"]
        src, ev = sources[eid], evidence[eid]
        if not check(r, src, ev):
            reason = "existing" if eid == "EVD-483397" else "no_term"
            require(not r["capability_id"] and r["decision"] == reason, f"{eid}: unsupported term")
            continue
        cid = f"CAP-{first+len(additions):06d}"
        require(r["decision"] == "admit" and r["capability_id"] == cid and cid not in used, "allocation")
        filing = "docid" in src
        limit = f'Authorization only. Expires {src["expires"]}. ' if filing else ""
        cap = dict(capability_id=cid, site_id=r["site_id"], org_id=r["org_id"], capability_type=r["capability_type"],
                   term=r["term"], provenance="government_filing" if filing else "company_disclosed",
                   source_ref=ev["source_ref"], observed_date=ev["observed_date"], withdrawn_date="",
                   created_by="codex " + HERE.name, notes=f'{eid}. Read {DAY}. {limit}{r["scope"]}')
        additions.append(cap)
        occupied[key(cap)] = cap
        claims.append(dict(zip(air["prior"]["CLAIMS"], ("site_capabilities", cid, "term", "verified", eid))))
    require(len(additions) == 5, "wrong admission count")
    r = packet[7]
    src, ev = sources[r["evidence_id"]], evidence[r["evidence_id"]]
    del occupied[key(r)]  # Isolate the witness tests from the duplicate guard.
    reject("held", check, dict(r, site_id="SITE-001891", org_id="ORG-001859"), src, ev)
    reject("parent only", check, r, src, dict(ev, record_table="organizations"))
    reject("wrong site", check, r, src, dict(ev, record_id="SITE-000601"))
    reject("wrong operator", check, dict(r, org_id="ORG-001128"), src, ev)
    reject("unbound term", check, dict(r, term="blow_molding"), src, ev)
    reject("swapped evidence", check, packet[2], sources["EVD-483399"], evidence["EVD-483400"])
    occupied[key(r)] = additions[-1]
    reject("duplicate", check, r, src, ev)
    occupied[key(r)] = dict(additions[-1], withdrawn_date=DAY)
    reject("withdrawn", check, r, src, ev)
    return additions, csv_bytes(claims, air["prior"]["CLAIMS"])


def rollup(root):
    db = root / "build/atlas.db"
    with patch.object(build_sqlite, "ROOT", root), redirect_stdout(io.StringIO()):
        build_sqlite.build(db)
    with closing(sqlite3.connect(db.as_uri() + "?mode=ro", uri=True)) as con:
        require(con.execute("SELECT source_sha256 FROM atlas_build").fetchone() ==
                (build_sqlite.source_digest(root / "data"),), "stale build")
        return set(con.execute("SELECT * FROM org_capability_rollup"))


def consumers(old, additions, original, actual):
    data = ROOT / "data"
    sites = value_basis.table_rows(data, "sites")
    owners = value_basis.table_rows(data, "organizations") + pm.read_rows(data / "ecosystem.csv")
    programs = pm.read_rows(data / "programs.csv")
    vocab = pm.vocabulary(ROOT / "scripts/validate.py")

    def matches(rows):
        result = pm.match(sites, programs, owners, rows, vocab)
        return unique(result["matches"], lambda m: (m["site_id"], m["program_id"]), "program pair")

    before, after = matches(old), matches(list(parse(actual)))
    report = pm.report(ROOT)
    require(report["matches"] == list(after.values()) and len(before) == 384, "matcher baseline or output")
    targets = {"CAP-002001": (8, 22, 27), "CAP-002004": (2, 8, 22, 24, 25)}
    wanted = dict(before)
    for c in additions:
        cid = c["capability_id"]
        pairs = {(c["site_id"], f"PROG-{p:06d}") for p in targets.get(cid, ())}
        for pair in pairs:
            m = after.get(pair)
            require(m and pair not in before and m["operator_id"] == c["org_id"]
                    and m["exact_terms"] == [dict(axis=c["capability_type"], term=c["term"])]
                    and [e["capability_id"] for e in m["capability_evidence"]] == [cid], f"wrong fit {pair}")
            wanted[pair] = m
        reverse = [dict(x, withdrawn_date=DAY) if x == c else x for x in additions]
        require(matches(old + reverse) == {k: v for k, v in after.items() if k not in pairs}, f"{cid}: reversal")
    require(after == wanted and len(after) == 392, "lost, changed or unrelated matches")
    print("OH program pairs", len(before), "->", len(after), report["summary"])
    print("Sites with a match", len({s for s, _ in before}), "->", len({s for s, _ in after}))
    names = pm.index_unique(owners, "org_id")
    extra = {(c["org_id"], names[c["org_id"]]["legal_name"], c["capability_type"], c["term"], 1,
              c["observed_date"]) for c in additions}
    with TemporaryDirectory() as folder:
        root = Path(folder)
        shutil.copytree(data, root / "data")
        current = rollup(root)
        (root / CAPS).write_bytes(original)
        prior = rollup(root)
        withdrawn = [dict(c, withdrawn_date=DAY) for c in additions]
        (root / CAPS).write_bytes(original + csv_bytes(withdrawn, old[0], with_header=False))
        require(rollup(root) == prior, "withdrawn claims reached rollup")
    require(current == prior | extra and len(current) == len(prior) + 5, "lost or unrelated rollup rows")
    print("All organization/type/term groups", len(prior), "->", len(current), "->", len(prior), "on withdrawal")


def main(store):
    original = git("show", f"{BASE}:{CAPS}")
    old = list(parse(original))
    additions, claims = expected(store, old)
    full = original + csv_bytes(additions, old[0], with_header=False)
    actual = (ROOT / CAPS).read_bytes()
    compare = air["compare"]
    reject("row loss", compare, CAPS, full.rsplit(b"\n", 2)[0] + b"\n", full)
    compare(CAPS, actual, full)
    compare("claims", (HERE / "CLAIMS_CHECKED.csv").read_bytes(), claims)
    require(git("diff", "--name-only", BASE, "--", "data").decode().splitlines() == [CAPS]
            and not git("ls-files", "--others", "--", "data"), "unexpected data changes")
    consumers(old, additions, original, actual)
    print("PASS 9 reviewed facts, 5 capabilities, 4 exclusions, full data delta and both consumers")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--store", type=Path, default=os.getenv("ATLAS_STORE"), required=not os.getenv("ATLAS_STORE"))
    main(parser.parse_args().store)
