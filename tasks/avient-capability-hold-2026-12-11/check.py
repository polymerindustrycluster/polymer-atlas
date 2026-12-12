"""Verify the issuer table, exact historical delta, queries, program matches and release."""
from collections import Counter
from contextlib import closing, redirect_stdout
import io
from pathlib import Path
import runpy
import sqlite3
import subprocess
import sys
from tempfile import TemporaryDirectory
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
BASE = "ac3e0f6daa8ae300d907e47bc80a4e8e3b6720d7"
SEAL = "b3bc187cdaa6970a38d0852731cb4c60cbebac0e1f0bcbd7ae1e142ae9f8f799"
PDF = "https://www.avient.com/sites/default/files/2026-03/453482_P41011_AVIENT_2025%20AR_PROOF_rev2_MS_Low-Res.pdf"
PDF_SHA = "e811f147e00a5eeabdfd937f32ca1de4cad3f16cf0a706af2ec6e43387dde1ef"
FILING = "https://www.sec.gov/Archives/edgar/data/1122976/000112297626000039/avnt-20251231.htm"
IDS = {f"CAP-{n:06d}" for n in range(64, 106) if n != 88}
prior = runpy.run_path(str(HERE.parent / "pic18-bound-capabilities-2026-12-11/check.py"))
CAPS, git, parse, require, sha, unique, csv_bytes, gate, reject = (
    prior[k] for k in "CAPS git parse require sha unique csv_bytes gate reject".split())
import atlas
import atlas_mcp_server as mcp
import build_sqlite
import export_release as release
import match_program_capabilities as pm
import value_basis
from build_echo_spine import STATE_NAMES
from regions import PIC18


def source(places):
    pdf = gate.fetch_url(PDF)
    require(sha(pdf) == PDF_SHA, "changed issuer report")
    page = subprocess.run(["pdftoppm", "-singlefile", "-png", "-f", "24", "-l", "24", "-r", "180", "-"],
                          input=pdf, capture_output=True, check=True).stdout
    text = subprocess.run(["tesseract", "stdin", "stdout", "--psm", "6"], input=page,
                          capture_output=True, check=True).stdout.decode()
    lines = [" ".join(line.split()) for line in text.splitlines()]
    start = lines.index("Specialty Engineered Materials Color, Additives and Inks") + 1
    require("ITEM 2. PROPERTIES" in lines and "14 AVIENT CORPORATION" in lines and
            any("design center/lab" in line and "(b)" in line for line in lines), "unverified page or footnote")
    for p in places:
        name = f"{p['city']}, {p['state']}"
        if p["kind"] == "lab_b":
            require(name + " (b)" in text, name)
            continue
        n = int(p["ordinal"])
        line = lines[start + n - 1]
        value = f"{n}. {name}"
        require(line.count(value) == 1 and line.startswith(value) == (p["segment"] == "SEM"), name)
    print("Issuer PDF digest and Item 2 verified, 31 numbered US entries and three labs")


def expected(old, sites):
    pins = (HERE / "INPUTS.sha256").read_bytes()
    require(sha(pins) == SEAL, "review inputs changed")
    prior["air"]["prior"]["inputs"](pins, ROOT)
    places = pm.read_rows(HERE / "places.csv")
    locations = unique(places, lambda r: (r["city"], STATE_NAMES[r["state"]]), "US place")
    packet = pm.index_unique(pm.read_rows(HERE / "review.csv"), "capability_id")
    require(set(packet) == IDS == {c["capability_id"] for c in old if FILING in c["source_ref"]}, "wrong scope")
    require(len({r["site_id"] for r in packet.values()}) == 29, "wrong site count")
    source(places)
    finding = Counter()
    rows = []
    segments = {"SEM": "Specialty Engineered Materials", "CAI": "Color, Additives and Inks"}
    for c in old:
        cid = c["capability_id"]
        row = dict(c, review_status="")
        rows.append(row)
        if cid not in IDS:
            continue
        site = sites[c["site_id"]]
        city, state = site["city"], site["state"]
        p = locations.get((city, state), {})
        actual = p.get("segment", "")
        stated = next((k for k, name in segments.items() if name in c["notes"]), "")
        result = ("No literal city" if not p else "No explicit segment in note" if not stated else
                  "Segment only" if actual == stated else "Segment mismatch")
        finding[result] += 1
        require(c["org_id"] == site["org_id"] == "ORG-000001" and c["provenance"] == "government_filing"
                and not c["withdrawn_date"] and packet[cid] == dict(
                    capability_id=cid, site_id=c["site_id"], city=city, state=state, term=c["term"],
                    pic18=str(state == "OH" and site["county"] in PIC18), note_segment=stated,
                    table_segment=actual, row=p.get("ordinal", ""), finding=result), f"{cid}: source join")
        place = (f"Item 2 lists {city} under {segments[actual]} (entry {p['ordinal']})."
                 if p else f"Item 2 has no literal entry for {city}, {state}.")
        correction = " Earlier segment assignment incorrect." if result == "Segment mismatch" else ""
        if cid == "CAP-000101":
            correction += " The earlier Item 1 reference lacks separate plant proof."
        row.update(review_status="review_hold", provenance="company_disclosed",
                   notes=f"Review hold. {place}{correction} The filing table does not establish this plant capability.")
    require(finding == {"No literal city": 4, "Segment mismatch": 9, "Segment only": 18,
                        "No explicit segment in note": 10}, "finding counts")
    print("41 claims at 29 sites", dict(finding))
    return rows


def delta(old, sites):
    rows = expected(old, sites)
    full = csv_bytes(rows, rows[0])
    compare = prior["air"]["compare"]
    for label, change in [("unreviewed lift", dict(review_status="", notes="")),
                          ("source swap", dict(source_ref=rows[87]["source_ref"])),
                          ("segment swap", dict(notes=rows[65]["notes"])),
                          ("wrong ID", dict(capability_id="CAP-000088"))]:
        altered = list(rows)
        altered[63] = dict(rows[63], **change)
        reject(label, compare, CAPS, csv_bytes(altered, rows[0]), full)
    reject("row loss", compare, CAPS, csv_bytes(rows[:-1], rows[0]), full)
    compare(CAPS, (ROOT / CAPS).read_bytes(), full)
    require(git("diff", "--name-only", BASE, "--", "data").decode().splitlines() == [CAPS]
            and not git("ls-files", "--others", "--", "data"), "unexpected data delta")
    return rows


def matches(old, rows, sites):
    data = ROOT / "data"
    owners = value_basis.table_rows(data, "organizations") + pm.read_rows(data / "ecosystem.csv")
    programs = pm.read_rows(data / "programs.csv")
    vocab = pm.vocabulary(ROOT / "scripts/validate.py")
    original = [dict(r, review_status="") for r in old]
    retained = [r for r in original if r["capability_id"] not in IDS]
    for state, n, loss in [(None, 2639, 22), ("OH", 428, 0)]:
        def result(caps):
            return pm.match(sites.values(), programs, owners, caps, vocab, state, state)

        def pairs(report):
            return unique(report["matches"], lambda m: (m["site_id"], m["program_id"]), "pair")

        before = pairs(result(original))
        report = pm.report(ROOT, state, state)
        after = pairs(report)
        expected_report = result(retained)
        require(all(report[k] == v for k, v in expected_report.items()), "unexpected match or diagnostic")
        lost = before.keys() - after.keys()
        require(len(before) == n and len(lost) == loss and before == {**after, **{k: before[k] for k in lost}}
                and all({c["capability_id"] for c in before[k]["capability_evidence"]} <= IDS for k in lost),
                "unrelated pair loss or change")
        # Simulate replacement proof on one original key, never a second ID.
        lifted = [dict(r, review_status="", notes="Replacement plant proof", source_ref="https://example.org/plant")
                  if r["capability_id"] == "CAP-000065" else r for r in rows]
        want = {k for k in lost if k[0] == "SITE-000001"}
        require(pairs(result(lifted)).keys() == after.keys() | want, "individual reversal")
        print(state or "All states", "pairs", n, "->", len(after), "lost sites", len({s for s, _ in lost}),
              "restored by one key", len(want))
    return retained


def lookups(db, rows, retained, sites):
    available = {r["capability_id"] for r in retained}
    tables = atlas.load_tables(ROOT / "data")
    require(set(pm.index_unique(tables["site_capabilities"].rows, "capability_id")) == available | IDS,
            "allocated ID disappeared")
    mcp.configure(db)
    for cid in sorted(IDS):
        require(not atlas.find_records(tables, cid), f"{cid}: visible primary key")
        try:
            mcp.get_record(cid)
        except mcp.AtlasError as exc:
            require(str(exc) == f"{cid} not found in site_capabilities", str(exc))
        else:
            raise SystemExit(f"{cid}: visible direct lookup")
    for sid in {r["site_id"] for r in rows if r["capability_id"] in IDS}:
        wanted = {r["capability_id"] for r in retained if r["site_id"] == sid}
        cli, agent = atlas.show(tables, sid), mcp.get_record(sid)
        for item in (cli, agent):
            require({r["capability_id"] for r in item["capabilities"]} == wanted, f"{sid}: linked capability")
        require(not (IDS & set(cli["referenced_by"].get("site_capabilities.site_id", {}).get("ids", []))),
                "site reverse references")
        require(cli["records"][0]["fields"]["processes"] == sites[sid]["processes"], "independent tags")
    owner = "ORG-000001"
    require(atlas.show(tables, owner)["referenced_by"]["site_capabilities.org_id"] == {"rows": 1, "ids": ["CAP-000088"]},
            "owner references")
    require(mcp.get_record("CAP-000088")["record"]["source_ref"].startswith("EPA TRI"), "EPA record")
    org = mcp.get_record(owner)["capability_rollup"]
    require(len(org) == 1 and org[0]["term"] == "fiber_filament" and org[0]["site_count"] == 1, "agent rollup")
    for term in {r["term"] for r in rows if r["capability_id"] in IDS}:
        result = mcp.find_capabilities(term, include_withdrawn=True, limit=mcp.MAX_LIMIT)
        wanted = [r for r in retained if term in r["term"]]
        require(result["total_matching"] == len(wanted) and result["distinct_sites_matching"] ==
                len({r["site_id"] for r in wanted}) and {r["capability_id"] for r in result["rows"]} ==
                {r["capability_id"] for r in wanted}, f"wrong search set for {term}")
    print("Direct, linked, reverse, search and owner queries passed, including CAP-000088")


def databases(folder, rows, retained, sites):
    db = folder / "polymer-atlas.db"
    bundle = folder / "release"
    with redirect_stdout(io.StringIO()):
        build_sqlite.build(db)
        with patch.multiple(release, BUILD=folder, DB=db, RELEASE=bundle), patch.object(sys, "argv", ["export_release", "--no-build"]):
            release.main()
    visible = {r["capability_id"] for r in retained}
    cols = list(rows[0])
    public = [r for r in rows if r["capability_id"] in visible]
    require(pm.read_rows(bundle / CAPS) == public, "CSV differs from all and only unaffected claims")
    groups = {}
    for r in retained:
        groups.setdefault((r["org_id"], r["capability_type"], r["term"]), []).append(r)
    expected_groups = {(*k, len({r["site_id"] for r in claims}), max(r["observed_date"] for r in claims))
                       for k, claims in groups.items()}
    for path, claims in [(db, rows), (bundle / db.name, public)]:
        with closing(sqlite3.connect(path.as_uri() + "?mode=ro", uri=True)) as con:
            raw = [tuple("" if c is None else c for c in row) for row in con.execute("SELECT * FROM site_capabilities")]
            require(sorted(raw) == sorted(tuple(r[k] for k in cols) for r in claims), "database claim drift")
            detail = con.execute("SELECT capability_id FROM site_capability_detail")
            require(sorted(r[0] for r in detail) == sorted(visible), "detail leak or loss")
            rollup = con.execute("SELECT org_id, capability_type, term, site_count, latest_observed_date FROM org_capability_rollup")
            require(sorted(rollup) == sorted(expected_groups), "rollup leak or loss")
    print("Stored", len(rows), "release", len(public), "site claims and", len(groups), "organization/type/term groups")
    lookups(db, rows, retained, sites)


def main():
    old = list(parse(git("show", f"{BASE}:{CAPS}")))
    sites = pm.index_unique(value_basis.table_rows(ROOT / "data", "sites"), "site_id")
    rows = delta(old, sites)
    retained = matches(old, rows, sites)
    with TemporaryDirectory() as folder:
        databases(Path(folder), rows, retained, sites)
    print("PASS Item 2, 41 holds, 29 sites, full data delta, match sets, lookups and release")


if __name__ == "__main__":
    main()
