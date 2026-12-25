#!/usr/bin/env python3
"""Turn packet.csv and companies.csv into corrections.csv and the changed data files. Without --write it changes nothing and prints the counts."""
import argparse
import csv
import io
import re
import subprocess
import sys
import tarfile
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
DAY = "2026-12-24"
CELLS = ("record_id", "field", "old", "new")


def git(*args):
    return subprocess.run(["git", "-C", str(ROOT), *args], check=True, capture_output=True).stdout


def table(raw):
    return list(csv.DictReader(io.StringIO(raw.decode("utf-8"), newline="")))


def csv_bytes(rows, cols):
    out = io.StringIO(newline="")
    w = csv.DictWriter(out, list(cols), lineterminator="\n")
    w.writeheader()
    w.writerows(rows)
    return out.getvalue().encode("utf-8")


def shards(base):
    """{path: (bytes, rows)} for every site and company file at the base commit."""
    paths = [p for p in git("ls-tree", "--name-only", base, "data/").decode().split() if re.fullmatch(r"data/(sites|organizations)_[A-Z]+\.csv", p)]
    return {p: (raw, table(raw)) for p in paths for raw in [git("show", f"{base}:{p}")]}


def held_rows(base_shards, key):
    """{id: row} for the sites (key site_id) or the companies (key org_id)."""
    kind = {"site_id": "data/sites_", "org_id": "data/organizations_"}[key]
    return {r[key]: dict(r) for path, (_, rows) in base_shards.items() if path.startswith(kind) for r in rows}


def cited(p):
    return [(p[f"url_{i}"], p[f"quote_{i}"]) for i in (1, 2, 3) if p[f"url_{i}"]]


def corrections(packet, sites):
    """The cells each packet row changes, in packet order."""
    out, kept_seen = [], set()
    for p in packet:
        sid, row = p["site_id"], sites[p["site_id"]]
        cell = lambda field, old, new, site=sid: out.append(dict(record_id=site, field=field, old=old, new=new))
        new = "unknown" if p["action"] == "unknown" else "closed"
        cell("operating_status", row["operating_status"], new)
        if p["action"] != "duplicate" and row["employee_band_site"]:
            cell("employee_band_site", row["employee_band_site"], "")
        cell("last_verified", row["last_verified"], DAY)
        for url in dict.fromkeys(u for u, _ in cited(p)):
            if url not in row["sources"].split("; "):
                cell("sources", "(append)", url)
        (url, quote), *more = cited(p)
        source = f'status_source={url}: "{quote}".' + "".join(f' Also {u}: "{q}".' for u, q in more)
        if p["action"] == "duplicate":
            kept = sites[p["kept_site"]]
            cell("notes", "(append)", f"{DAY}: RETIRED (plant-status-{DAY}): duplicate of {kept['site_id']} ({kept['site_name']}) - same establishment ({p['why']}; {row['city']}, "
                 f"{row['state']}); closed as a merged-duplicate tombstone (pass-16 Tredegar precedent); the plant itself is held once, as {kept['site_id']}. "
                 f"status_date={DAY} (the day this row was retired, not a plant closing); {source} Row never deleted.")
            if kept["site_id"] not in kept_seen and kept["last_verified"] != DAY:
                cell("last_verified", kept["last_verified"], DAY, kept["site_id"])
            kept_seen.add(kept["site_id"])
            cell("notes", "(append)", f"{DAY}: absorbs duplicate site {sid} ({row['site_name']}; type {row['site_type']}, tier {row['verification_tier']}, status "
                 f"{row['operating_status']} before this fold) - same establishment ({p['why']}) (plant-status-{DAY}); the folded row stays as a tombstone.", kept["site_id"])
        else:
            moved = ": the business moved away" if p["action"] == "moved" else ""
            cell("notes", "(append)", f"Status corrected {DAY} from active to {new}{moved}. status_date={p['status_date']} ({p['date_note']}); {source} {p['why']}")
    return out


def company_corrections(companies, orgs):
    """The cells companies.csv changes. A merged company keeps its row and points to the company that is kept."""
    out = []
    for c in companies:
        oid, row = c["org_id"], orgs[c["org_id"]]
        cell = lambda field, old, new, org=oid: out.append(dict(record_id=org, field=field, old=old, new=new))
        said = f'{c["url"]}: "{c["quote"]}"'
        if c["action"] == "describe":
            cell(c["field"], row[c["field"]], c["new_value"])
            cell("notes", "(append)", f"{DAY}: {c['field']} corrected (plant-status-{DAY}). {c['why']} Source: {said}.")
            continue
        status, day = ("merged", DAY) if c["action"] == "merge" else ("unknown", c["status_date"])
        cell("status", row["status"], status)
        cell("status_date", row["status_date"], day)
        cell("last_verified", row["last_verified"], DAY)
        if c["url"] not in row["sources"].split("; "):
            cell("sources", "(append)", c["url"])
        if c["action"] == "merge":
            kept = orgs[c["successor"]]
            cell("successor_org_id", row["successor_org_id"], kept["org_id"])
            cell("notes", "(append)", f"{DAY}: duplicate record consolidated into {kept['org_id']} ({kept['legal_name']}): {c['why']}. Source: {said}. "
                 f"Kept as a tombstone, never deleted; its retired plant row stays linked here (plant-status-{DAY}).")
            cell("last_verified", kept["last_verified"], DAY, kept["org_id"])
            cell("notes", "(append)", f"{DAY}: absorbs duplicate record {oid} ({row['legal_name']}) (plant-status-{DAY}).", kept["org_id"])
        else:
            cell("notes", "(append)", f"Status corrected {DAY} from {row['status']} to unknown. status_date={day} ({c['date_note']}); status_source={said}. {c['why']}")
    return out


def merge_links(base, companies):
    """relationships.csv with one generated link per merged company at the end (SCHEMA 4.14.2)."""
    path, by = "data/relationships.csv", f"claude-code plant-status-{DAY}"
    raw = git("show", f"{base}:{path}")
    rows = table(raw)
    n = max(int(r["relationship_id"][4:]) for r in rows)
    for c in (c for c in companies if c["action"] == "merge"):
        n += 1
        rows.append({k: "" for k in rows[0]} | {
            "relationship_id": f"REL-{n:06d}", "from_org_id": c["org_id"], "relationship_type": "merged_into", "to_org_id": c["successor"],
            "basis": f"Generated from {c['org_id']}.successor_org_id with status=merged (canonical \u00a74.4 columns), plant-status-{DAY}. Record lineage: a dedupe consolidation of "
                     "duplicate records, not a corporate merger of two distinct companies (\u00a74.14.2); the predecessor's status_date is the tombstone-pass date and is never "
                     "restated as a corporate date, so effective_from is empty.",
            "source_ref": f"organizations: {c['org_id']}.successor_org_id + status", "created_by": by, "notes": f"plant-status-{DAY}"})
    new = csv_bytes(rows, rows[0])
    assert new.startswith(raw), path + ": earlier rows changed"
    return {path: new}


def changed(base_shards, cells):
    """{path: new bytes}, only for files that change; every other row keeps its bytes."""
    todo, out = {}, {}
    for c in cells:
        todo.setdefault(c["record_id"], []).append(c)
    for path, (raw, rows) in base_shards.items():
        assert csv_bytes(rows, rows[0]) == raw, path + ": does not survive a read and write"
        hit = False
        for r in rows:
            rid = r.get("site_id") or r["org_id"]
            for c in todo.pop(rid, []):
                hit, f = True, c["field"]
                if c["old"] == "(append)":
                    sep = "; " if f == "sources" else " | "
                    assert c["new"] not in r[f].split(sep), f"{rid} {f}: already there"
                    r[f] = sep.join(filter(None, [r[f], c["new"]]))
                else:
                    assert r[f] == c["old"], f"{rid} {f}: found {r[f]!r}, expected {c['old']!r}"
                    r[f] = c["new"]
        if hit:
            out[path] = csv_bytes(rows, rows[0])
    assert not todo, f"no such record: {sorted(todo)}"
    return out


def derived(base, files):
    """Every company file, with the tier1 columns that follow from the closed sites worked out by the repository's own tool on a copy."""
    with tempfile.TemporaryDirectory() as tmp:
        with tarfile.open(fileobj=io.BytesIO(git("archive", base, "data"))) as tar:
            tar.extractall(tmp, filter="data")
        for path, new in files.items():
            (Path(tmp) / path).write_bytes(new)
        orgs = {p: p.read_bytes() for p in (Path(tmp) / "data").glob("organizations*.csv")}
        subprocess.run([sys.executable, "-B", str(ROOT / "scripts/derive_tier1.py"), "--data-dir", tmp + "/data", "--write"], check=True, capture_output=True)
        return {f"data/{p.name}": p.read_bytes() for p, raw in orgs.items() if p.read_bytes() != raw}


def everything(base):
    """(cells, {path: bytes}) for the whole change."""
    packet, companies = (table((HERE / f"{n}.csv").read_bytes()) for n in ("packet", "companies"))
    held = shards(base)
    sites, orgs = held_rows(held, "site_id"), held_rows(held, "org_id")
    cells = corrections(packet, sites) + company_corrections(companies, orgs)
    files = changed(held, cells) | merge_links(base, companies)
    return cells, files | derived(base, files)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--base", required=True, help="the commit before this change")
    ap.add_argument("--write", action="store_true")
    a = ap.parse_args()
    cells, files = everything(a.base)
    if a.write:
        (HERE / "corrections.csv").write_bytes(csv_bytes(cells, CELLS))
        for path, new in files.items():
            (ROOT / path).write_bytes(new)
    print(f"{len(cells)} cells in {len(files)} files" + (" written" if a.write else ""))


if __name__ == "__main__":
    main()
