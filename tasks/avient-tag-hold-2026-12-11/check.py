"""Offline replay of the December 11 tag decision. Run on this change's tree."""
from collections import Counter
from contextlib import closing, redirect_stdout
import csv
import io
from pathlib import Path
import sqlite3
import subprocess
import sys
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
BASE = "f7637fa51d144055e341125a55cbbb559524bf83"
DATA = ROOT / "data"
REVIEW = "tasks/avient-capability-hold-2026-12-11/review.csv"
sys.path.insert(0, str(ROOT / "scripts"))
import atlas
import atlas_mcp_server as agent
import build_graph
import build_site as web
import build_sqlite
import export_release as release
import match_program_capabilities as programs
import value_basis as vb

OWNER = "ORG-000001"
AVON = "SITE-000001"
FIELDS = {"processes": "color_masterbatch", "materials": "inks_colorants_masterbatch"}
SITES = {f"SITE-{n:06d}" for n in range(2874, 2881)}
KEYS = {("sites", sid, f, v) for sid in SITES for f, v in FIELDS.items()}


def git(*args):
    return subprocess.check_output(["git", *args], cwd=ROOT)


def same(actual, expected, label):
    if actual != expected:
        raise AssertionError(label)


def reject(label, actual, expected):
    try:
        same(actual, expected, label)
    except AssertionError:
        print("rejected", label)
        return
    raise AssertionError("undetected " + label)


def sites(rows):
    return programs.index_unique(rows, "site_id")


def project(raw, keys):
    result = {sid: row.copy() for sid, row in raw.items()}
    for _, sid, field, token in keys:
        parts = result[sid][field].split(";")
        same(parts.count(token), 1, sid + " original " + field)
        parts.remove(token)
        result[sid][field] = ";".join(parts)
    return result


def history():
    same(git("diff", "--name-only", BASE, "--", "data", REVIEW), b"", "base data or review changed")
    same(git("ls-files", "--others", "--", "data"), b"", "unexpected data files")
    raw = sites(vb.table_rows(DATA, "sites"))
    caps = programs.index_unique(vb.read_csv(DATA / "site_capabilities.csv"), "capability_id")
    review = programs.index_unique(vb.read_csv(ROOT / REVIEW), "capability_id")
    held = {k for k, c in caps.items() if atlas.capability_held(c)}
    same(held, set(review), "CAP hold IDs")
    same((len(held), len(caps) - len(held)), (41, 559), "CAP counts")
    exact = set()
    for cid, entry in review.items():
        cap = caps[cid]
        sid = entry["site_id"]
        site = raw[sid]
        same((cap["site_id"], cap["term"], cap["org_id"], site["org_id"]),
             (sid, entry["term"], OWNER, OWNER), cid)
        field = {"process": "processes", "material": "materials"}.get(cap["capability_type"])
        if field and cap["term"] in site[field].split(";"):
            exact.add(("sites", sid, field, cap["term"]))
    same(exact, KEYS | {("sites", AVON, "processes", FIELDS["processes"])}, "overlap")
    for sid in SITES:
        same((raw[sid]["state"] != "OH", "pass 16" in raw[sid]["notes"]), (True, True), sid)
    labels = {vb.KEY(r): r for r in vb.read_csv(DATA / "value_basis.csv")}
    for key in exact:
        if key[2] == "processes":
            same(tuple(labels[key][k] for k in ("basis", "evidence_id", "basis_date")),
                 ("not_yet_checked", "", ""), str(key))
        else:
            same(key in labels, False, "fabricated material basis")
    same(Counter(vb.SITE_TAG_HOLDS), Counter(KEYS), "exact keys with multiplicity")
    first, *rest = sorted(KEYS)
    for defect, wrong in [("missing key", rest), ("duplicate", [first, first, *rest]),
                          ("wrong site", [("sites", AVON, *first[2:]), *rest]),
                          ("wrong field", [(*first[:2], "processes", first[3]), *rest]),
                          ("wrong token", [(*first[:3], "thermoplastics"), *rest])]:
        reject(defect, Counter(wrong), Counter(KEYS))
    public = project(raw, KEYS)
    sid = first[1]
    reject("leak", project(raw, rest), public)
    reject("sibling loss", {**public, sid: dict(public[sid], materials="")}, public)
    reject("history erased", public, raw)
    for removed in [set(), KEYS, *({k} for k in sorted(KEYS))]:
        copy = [r.copy() for r in raw.values()]
        with patch.object(vb, "SITE_TAG_HOLDS", tuple(KEYS - removed)):
            vb.strip_withheld(copy, "sites", "site_id")
        same(sites(copy), project(raw, KEYS - removed), "reversible projection " + str(removed))
    print(len(raw), "site records compared in full, 14 individual lifts and full undo")
    return raw, public, caps, held


def sql(con, table):
    con.row_factory = sqlite3.Row
    return [{k: v or "" for k, v in dict(row).items()} for row in con.execute(f"SELECT * FROM {table}")]


def lookups(db, raw, public, caps, held):
    tables = atlas.load_tables(DATA)
    agent.configure(db)
    same(agent.get_record("CAP-000088")["record"]["source_ref"], caps["CAP-000088"]["source_ref"], "EPA")
    same({r["capability_id"] for r in atlas.visible_rows(tables["site_capabilities"])},
         caps.keys() - held, "visible IDs")
    for sid in sorted(SITES | {AVON}):
        cli = atlas.show(tables, sid)
        mcp = agent.get_record(sid)
        same(cli["records"][0]["fields"], public[sid], "CLI " + sid)
        same({k: v or "" for k, v in mcp["record"].items()}, public[sid], "agent " + sid)
        same(cli["capabilities"], [], "CLI holds")
        same(mcp["capabilities"], [], "agent holds")
        if sid != AVON:
            same(cli["referenced_by"]["value_basis.record_id"]["rows"], 1, "CLI basis references")
    for field, token in FIELDS.items():
        arg = "process" if field == "processes" else "material"
        for status in ("active", "any"):
            want = [r for r in public.values() if token in r[field].split(";")
                    and (status == "any" or r["operating_status"] == status)]
            want.sort(key=lambda r: (r["state"], r["county"], r["site_id"]))
            result = agent.find_sites(**{arg: token}, operating_status=status, limit=agent.MAX_LIMIT)
            same(result["total_matching"], len(want), field + " total")
            same([r["site_id"] for r in result["rows"]], [r["site_id"] for r in want], field + " order")
            print(field, status, len(want), "sites")
    raw_sql = agent.run_select("SELECT * FROM sites WHERE site_id BETWEEN 'SITE-002874' AND 'SITE-002880'")
    same(sites([{k: v or "" for k, v in r.items()} for r in raw_sql["rows"]]),
         {sid: raw[sid] for sid in SITES}, "raw research SQL")
    for state, count in ((None, 2617), ("OH", 428)):
        matches = programs.report(ROOT, state, state)["matches"]
        control = programs.match(public.values(), vb.read_csv(DATA / "programs.csv"),
                                 vb.table_rows(DATA, "organizations") + vb.read_csv(DATA / "ecosystem.csv"),
                                 [c for cid, c in caps.items() if cid not in held],
                                 programs.vocabulary(ROOT / "scripts/validate.py"), state, state)
        same(matches, control["matches"], "program pairs")
        same(len(matches), count, "pair count")
        print(state or "National", count, "eligible site-program pairs")


def website(con, public):
    a = web.Atlas(con)
    with patch.object(vb, "SITE_TAG_HOLDS", ()):
        before = web.Atlas(con)
    for fn in (web.sites_json, web.orgs_json):
        same(fn(SimpleNamespace(atlas=a)), fn(SimpleNamespace(atlas=before)), fn.__name__)
    same(web.directory_rows(a), web.directory_rows(before), "PIC-18 directory")
    same(a.label_of("sites", AVON, "processes", FIELDS["processes"]), "not yet checked", "Avon Lake")
    owner, group = a.orgs[OWNER], a.sites_by_org[OWNER]
    for field, token in FIELDS.items():
        expected = {sid for sid, r in public.items() if r["org_id"] == OWNER
                    and r["operating_status"] != "closed" and token in r[field].split(";")}
        sources = web.org_field_sources(owner, group, field)[token]
        same({r["site_id"] if r else None for r in sources}, expected | {None}, "company and site sources")
    for sid in SITES:
        row = next(r for r in group if r["site_id"] == sid)
        article = web.site_article(row, a).lower()
        same("masterbatch" in article, False, "article " + sid)
        for field in FIELDS:
            same(row[field], public[sid][field], "site field")
            same(web.vocab(row[field]).lower() in article, True, "sibling in article")
    graph = build_graph.build_graph()
    with patch.object(vb, "SITE_TAG_HOLDS", ()):
        same(build_graph.build_graph(), graph, "independent graph links")
    print("website, company sources, compact indexes, directory and graph checked")


def exports(folder, raw, public, caps, held):
    db = folder / "polymer-atlas.db"
    bundle = folder / "release"
    with redirect_stdout(io.StringIO()):
        build_sqlite.build(db)
    same(sites(vb.read_csv(folder / "sites_all.csv")), public, "generated CSV")
    with closing(sqlite3.connect(db)) as con:
        same(sites(sql(con, "sites")), raw, "raw database")
        same(programs.index_unique(sql(con, "site_capabilities"), "capability_id"), caps, "CAP history")
        website(con, public)
    lookups(db, raw, public, caps, held)
    with patch.multiple(release, BUILD=folder, RELEASE=bundle, DB=db), \
            patch.object(sys, "argv", ["export_release", "--no-build"]), redirect_stdout(io.StringIO()):
        release.main()
    with closing(sqlite3.connect(bundle / db.name)) as con:
        exported = sites(sql(con, "sites"))
        same(exported, sites(vb.read_csv(bundle / "data/sites_all.csv")), "release site parity")
        for sid in SITES | {AVON}:
            same(exported[sid], {k: v for k, v in public[sid].items() if k != "notes"}, "release " + sid)
        for rows in (sql(con, "site_capabilities"), vb.read_csv(bundle / "data/site_capabilities.csv")):
            same(programs.index_unique(rows, "capability_id"), {k: caps[k] for k in caps.keys() - held}, "CAP release")
        visible = [dict(r, label=vb.LABELS[r["basis"]]) for r in vb.read_csv(DATA / "value_basis.csv")
                   if r["basis"] != vb.WITHHELD and vb.KEY(r) not in KEYS]
        for rows in (sql(con, "value_basis"), vb.read_csv(bundle / "data/value_basis.csv")):
            same(rows, visible, "release basis")
    # Corrupt generated copies only. A matching build stamp cannot excuse either defect.
    with closing(sqlite3.connect(db)) as con:
        con.execute("UPDATE sites SET processes='custom_compounding' WHERE site_id='SITE-002874'")
        con.commit()
    path = folder / "sites_all.csv"
    rows = vb.read_csv(path)
    sites(rows)["SITE-002875"]["materials"] = raw["SITE-002875"]["materials"]
    with path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=rows[0])
        writer.writeheader()
        writer.writerows(rows)
    problems = release.check_build_consistency(DATA, folder, db)
    for sid in ("SITE-002874", "SITE-002875"):
        same(any(sid in msg for msg in problems), True, "stale export or erased history " + sid)
    print("raw history, both release formats, stale export and history controls checked")


if __name__ == "__main__":
    with TemporaryDirectory() as tmp:
        exports(Path(tmp), *history())
    print("PASS 14 exact tag holds, 41 independent CAP holds and 559 available claims")
