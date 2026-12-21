"""Replay the two service lists and compare the complete CSV and SQLite tables."""
import argparse
import csv
import hashlib
import io
import json
from pathlib import Path
import re
import sqlite3
import subprocess
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from check_evidence_binding import capture_text

BASE = "91e50cde750bc118d3ebe5c169b793e623d0e59c"
TABLES = {
    "test_methods": (53, "171d6e8480a775fad691a9ab315cf78574071185c20de850dc6d475129f5312c"),
    "lab_test_offerings": (57, "de262639e0fb31ae4d0525c3d4577d5d48da01fe43d6d6848b1357eb9652bc16"),
}


def require(ok, label):
    if not ok:
        raise ValueError(label)


def original(path):
    return subprocess.check_output(["git", "show", BASE + ":" + path], cwd=ROOT)


def pinned(raw, digest, label):
    require(hashlib.sha256(raw).hexdigest() == digest, label)
    return raw


def services(offers, methods, docs, pages):
    codes = []
    for offer in offers:
        method = methods[offer["method_id"]]
        key = {"ORG-000274": "chems", "ORG-001480": "ace-analysis"}[offer["host_org_id"]]
        require(offer["source_ref"] == docs[key]["url"], "provider")
        require(offer["access_mode"] == "not_stated" and not any(offer[k] for k in
                ("request_url", "site_id", "program_id", "equipment_id", "withdrawn_date")), "extension")
        if key == "chems":
            codes.append(method["standard_code"])

    body = pages["chems"].split("Physical Test Services ")[1].split(" Analytical Test Services")[0]
    printed = re.findall(r"\b(?:PSTC-\d+|FTM \d+|ASTM [A-Z] ?\d+|ISO [\d-]+:\d{4})\b", body)
    printed = [c.replace("D 3811", "D3811") for c in printed]
    require(len(set(printed)) == len(printed) == 67, "physical test census")
    old = csv.DictReader(io.StringIO(original("data/lab_test_offerings.csv").decode()))
    known = {methods[r["method_id"]]["standard_code"] for r in old if r["host_org_id"] == "ORG-000274"}
    require(len(known & set(printed)) == 15 and "ASTM D3463" in printed, "prior codes and hold")
    require(codes == [c for c in printed if c not in known and c != "ASTM D3463"]
            and len(codes) == 51, "printed order and editions")
    cards = pages["ace-analysis"].split("Types of Analytical Testing ")[1].split("Analysis on a Deeper Level")[0]
    cards = cards.strip().split(" Learn More")
    require(len(cards) == 15 and not cards[-1], "14 analytical cards")
    for offer, (index, title, term) in zip(offers[51:], (
            (0, "Chromatography ACE TP-35, ACE TP-36, ACE TP-38, ACE TP-54", "Chromatography"),
            (1, "Crosslink Density & State of Cure Solvent Swell Procedure (Flory Rehner Method)", "solvent swell"),
            (4, "Extractables Testing 21 CFR 177.2600", "Extractables"),
            (6, "ICP-OES California Proposition 65 and RoHS", "ICP-OES"),
            (11, "Titration ASTM D6869", "Titration"),
            (13, "X-Ray Fluorescene (XRF) RoHS Compliance Testing", "XRF")), strict=True):
        m = methods[offer["method_id"]]
        require(cards[index].strip().startswith(title) and term in m["name"] + m["aliases"], "card " + term)
        require(m["standard_code"] == ("ASTM D6869" if index == 11 else ""), "analytical code")


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--store", required=True, type=Path)
    p.add_argument("--db", type=Path, default=ROOT / "build/polymer-atlas.db")
    args = p.parse_args()
    docs = json.loads(original("tasks/lab-finder-2026-12-19/packet.json"))["documents"]
    pages, manifest = {}, ""
    for key in ("chems", "ace-analysis"):
        d = docs[key]
        raw = (args.store / d["path"]).read_bytes()
        pages[key] = capture_text(pinned(raw, d["sha256"], key))
        manifest += d["sha256"] + "  " + d["path"] + "\n"
    require((HERE / "INPUTS.sha256").read_bytes() == manifest.encode(), "manifest")
    con = sqlite3.connect(args.db.resolve().as_uri() + "?mode=ro", uri=True)
    for table, (n, digest) in TABLES.items():
        path = "data/" + table + ".csv"
        base = original(path)
        data = pinned((ROOT / path).read_bytes(), digest, path)
        require(data.startswith(base), "previous bytes")
        rows = list(csv.DictReader(io.StringIO(data.decode())))
        ids = [next(iter(r.values())) for r in rows]
        require(len(set(ids)) == len(ids) == len(list(csv.DictReader(io.StringIO(base.decode())))) + n, table)
        start = max(int(i[4:]) for i in ids[:-n])
        require(ids[-n:] == [ids[0][:4] + f"{i:06d}" for i in range(start+1, start+n+1)], "allocation")
        sql = con.execute("SELECT * FROM " + table)
        require([d[0] for d in sql.description] == list(rows[0]), "columns")
        require(sorted(tuple("" if v is None else str(v) for v in r) for r in sql) ==
                sorted(tuple(r.values()) for r in rows), table + " SQLite")
        if table == "test_methods":
            methods = dict(zip(ids, rows, strict=True))
        else:
            offers = rows[-n:]
    services(offers, methods, docs, pages)
    for bad in (offers[:-1], [dict(offers[0], site_id="SITE-000001")] + offers[1:],
                [dict(offers[0], request_url=offers[0]["source_ref"])] + offers[1:],
                offers[:1] + offers[:1] + offers[2:]):
        try:
            services(bad, methods, docs, pages)
        except ValueError:
            continue
        raise ValueError("accepted altered offer")
    print("PASS 67 physical codes (15 prior, 51 new, 1 held), 6 analytical services, "
          "53 added methods, 57 added offers, CSV and SQLite agree, four mutations refused")


if __name__ == "__main__":
    main()
