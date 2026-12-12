"""Replay the Akron P005 material association and the four held counterexamples."""
import argparse
import csv
from datetime import date
import json
from pathlib import Path
import re
import runpy
import subprocess

if not __debug__:
    raise SystemExit("Run without -O")

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
BASE = "e34eacfc014d21541534f26e64271bf6a6418529"
READ = date(2026, 12, 12)
air = runpy.run_path(str(HERE.parent / "p2-air-permits-2026-11-23/check.py"))
git, parse, sha, csv_bytes, require, gate, SITES, EVIDENCE = (
    air[k] for k in ("git", "parse", "sha", "csv_bytes", "require", "gate", "SITES", "EVIDENCE"))
from atlas import reserved_ids
from matching import same_street, same_zip5

SID = "SITE-001792"
PACKET = "8d117e674851806b157f8dfbea6bae7b8ecd29ee389be12fcd2df3f2a02cee38"
INPUTS = "371a1cf4020cae7f75224a16bbc72d62fc66a749a21de5aa982f3a4598b2bad3"


def sources(store, idx, evidence):
    seal = (HERE / "INPUTS.sha256").read_bytes()
    require(sha(seal) == INPUTS, "changed source list")
    with (store / "INDEX.csv").open(newline="", encoding="utf-8-sig") as f:
        handling = {r["snapshot"]: r["handling"] for r in csv.DictReader(f) if r["source"] == "permits-oh-air"}
    require(all(handling.get(day) == "public" for day in ("2026-11-22", "2026-11-23")), "check handling")
    lines = seal.splitlines(keepends=True)
    raw = air["inputs"](b"".join(lines[:9]), store)
    prior = air["inputs"](b"".join(lines[9:]), ROOT)
    bound = [r for name, blob in prior.items() if name.endswith("sites.csv")
             for r in parse(blob) if r["strict_bind"] == "BOUND"]
    cited = {e["record_id"] for e in evidence if re.search(r"eDocument |edocpub\.epa\.ohio\.gov", e["source_ref"], re.I)}
    frame = {}
    for row in bound:
        sid = row["site_id"]
        s = idx.sites[sid]
        if (s["operating_status"] == "active" and s["verification_tier"] in ("A", "B", "C")
                and s["county"] in air["PIC18"] and s["state"] == "OH" and not s["materials"]
                and sid not in cited and (row["newest_expiry"] == "none printed"
                                         or date.fromisoformat(row["newest_expiry"]) >= READ)):
            require(s["org_id"] == row["org_id"] and row["verdict"] == "STILL_UNCERTAIN", sid)
            frame[sid] = row["newest_permit"]
    require(len({r["site_id"] for r in bound}) == 23 and frame == {
        "SITE-000590": "P0136852", "SITE-001397": "P0138912", SID: "P0138406",
        "SITE-001893": "P0133031", "SITE-002079": "P0137820"}, "changed screen")
    hashes = json.loads(next(v for k, v in prior.items() if k.endswith(".json")))
    index = {}
    for name, blob in raw.items():
        if name.endswith(".csv"):
            for r in parse(blob):
                key = r.get("document_id") or r["docid"]
                require(key not in index, "duplicate index entry")
                index[key] = (r.get("facility_id") or r["premise"], r.get("document_date") or r["issue_date"], r["sha256"])
    require({k for k, v in index.items() if v[0] == "1677010000"} == {"2322961", "3915322", "3958223"},
            "changed Akron filings")
    pages = {}
    for name, blob in raw.items():
        if not name.endswith(".pdf"):
            continue
        facility, doc = Path(name).stem.split("_")
        h = hashes[doc]
        require(index[doc] == (facility, h["issue_date"], sha(blob)) and facility == h["facility_id"]
                and sha(blob) == h["pdf_sha256"] and len(blob) == h["bytes"] and h["url"].endswith("docid=" + doc)
                and (h["site_id"] == SID or frame[h["site_id"]] == h["permit_number"]), doc)
        text = subprocess.check_output(["pdftotext", "-layout", "-", "-"], input=blob)
        require(sha(text) == h["text_sha256"], "incomplete or changed PDF extraction " + doc)
        # Preserve blank physical pages. Only the final form feed ends the document.
        pages[doc] = [" ".join(p.split()) for p in text.decode().removesuffix("\f").split("\f")]
    return pages


def verify(pages, r, idx):
    def page(doc, n, *phrases):
        text = pages[doc][n - 1]
        require(all(p in text for p in phrases), f"{doc} p. {n}: missing context")

    for doc, permit, day, n in (("2322961", "P0133751", "05/17/2023", 7),
                                ("3915322", "P0138488", "11/25/2025", 5),
                                ("3958223", "P0138406", "01/05/2026", 6)):
        page(doc, n, "Final Permit-to-Install and Operate", "Authorization Facility ID: " + r["facility_id"],
             "Permit Number: " + permit, "This document constitutes issuance",
             f"Issue Date: {day} Effective Date: {day} Expiration Date: 11/08/2027",
             f'to: {r["holder"]} {r["street"]} {r["city"]}, OH {r["zip"]} ')
    page("2322961", 8, "Emissions Unit ID: P005", "Emissions Unit ID: P801")
    page("2322961", 18, "P005, Synthetic Rubber Pilot Plant - Vessels & Piping")
    page("3915322", 5, "fugitive VOC emissions (P801)", "installation of a new 1,3-butadiene pilot plant (P028)")
    page("3915322", 6, "Emissions Unit ID: P801", "Superseded Permit Number: P0133751")
    page("3958223", 6, "Initial installation of a new ethanol to 1,3-butadiene pilot plant.")
    page("3958223", 7, "Emissions Unit ID: P028 Company Equipment ID: E to B Pilot Plant")
    page("3958223", 17, "P028, E to B Pilot Plant", "Ethanol to 1,3-butadiene pilot plant")
    require("P005" not in pages["3915322"][5] and "P005" not in " ".join(pages["3958223"]), "unit conflict")
    page("3367904", 5, "miscellaneous metal parts paint booth")
    page("3367904", 15, "all miscellaneous metal/plastic parts coating operations")
    page("3966767", 19, "R006 Plastic Parts Coating Operation")
    page("3966767", 22, "Toxic Contaminant: Styrene")
    page("2782053", 29, "shall not process uncured paint, or paint sludge, paint filters, PVC, lead, plastisols, rubber-coated material")
    page("4019278", 165, "AP- 42 section Carbon Black Manufacture, Table 6.1.4")
    page(r["docid"], int(r["page"]), "Permit Number: " + r["permit"], "Facility ID: " + r["facility_id"],
         "Effective Date: 11/25/2025", "P801, Fugitive Components",
         "The leak detection and repair (LDAR) program pertains to each piece of equipment in VOC service " + r["excerpt"])
    require(r["unit"] == "P005" and r["excerpt"].startswith("within emissions units P005 (Synthetic Rubber Pilot Plant)")
            and r["site_id"] == SID and date.fromisoformat(r["issued"]) <= READ < date.fromisoformat(r["expires"]),
            "wrong unit, site or date")
    site = idx.sites[SID]
    require(site["org_id"] == r["org_id"] and gate.name_key(r["holder"]) in idx.org_keys(r["org_id"])
            and same_street(site["street_address"], r["street"]) and gate.squash(site["city"]) == gate.squash(r["city"])
            and same_zip5(site["zip"], r["zip"]) and site["verification_tier"] == "B", "wrong operator or premises")


def expected(store):
    packet = (HERE / "packet.csv").read_bytes()
    require(sha(packet) == PACKET, "changed reading")
    r, = parse(packet)
    idx = gate.Index.load(BASE)
    evidence = gate.rows(BASE, "evidence_*.csv")
    ids = set(air["unique"](evidence, lambda e: e["evidence_id"], "base evidence"))
    ids.update(e["evidence_id"] for e in gate.rows(BASE, "archive_links.csv"))
    ids.update(reserved_ids(ROOT / "tasks")["EVD"])
    require(r["evidence_id"] == f'EVD-{int(max(ids)[4:]) + 1:06d}', "allocation")
    pages = sources(store, idx, evidence)
    verify(pages, r, idx)
    for label, edit in [("unit", dict(unit="P028")), ("wrong plant", dict(site_id="SITE-001893")),
                        ("operator", dict(holder="PolyMet Recovery, LLC")), ("address", dict(street="381 E WILBETH ROAD")),
                        ("wrong page", dict(page="15")), ("P028 filing", dict(docid="3958223")),
                        ("prohibition", dict(docid="2782053", page="29", excerpt="rubber-coated material"))]:
        try:
            verify(pages, dict(r, **edit), idx)
        except SystemExit:
            print("Rejected", label)
        else:
            raise SystemExit("accepted " + label)
    ref = "Ohio EPA Air Services eDocument 3915322, permit P0138488, issued 2025-11-25"
    ev = dict(evidence_id=r["evidence_id"], record_table="sites", record_id=SID, claim_type="scope",
              claim_detail=f'materials {r["value"]} named in site permit; material excerpt: "{r["excerpt"]}"; '
                           f'quote: permittee: {r["holder"]}; address: {r["street"]}, {r["city"]}, OH {r["zip"]}',
              source_class="government_filing", source_ref=ref + ", material PDF p. 16, premises PDF p. 5",
              observed_date=r["issued"], tier_effect="supports_B", created_by="codex " + HERE.name,
              notes="Permit read 2026-12-12. P801 identifies P005 at pilot scale only. No current production or status claim.",
              address_role="")
    verdict, = gate.judge_all([dict(ev, _at=EVIDENCE)], idx, strict_as_of=READ)
    require(verdict["verdict"] == "PASS", verdict["reason"])
    old = git("show", f"{BASE}:{EVIDENCE}")
    reader = parse(git("show", f"{BASE}:{SITES}"))
    sites = air["unique"](reader, lambda s: s["site_id"], "Ohio sites")
    site = sites[SID]
    site["materials"] = r["value"]
    site["sources"] += ";" + ref
    site["notes"] += " Ohio EPA P0138488 identifies P005 as the synthetic rubber pilot plant. Permit scope only."
    claim = dict(zip(air["CLAIMS"], ("sites", SID, "materials", "corrected", ev["evidence_id"])))
    return {SITES: csv_bytes(sites.values(), reader.fieldnames),
            EVIDENCE: old + csv_bytes([ev], parse(old).fieldnames, with_header=False),
            "CLAIMS_CHECKED.csv": csv_bytes([claim], air["CLAIMS"])}


def compare(name, actual, expected):
    require(actual == expected, "unexpected delta " + name)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--store", type=Path, required=True)
    files = expected(parser.parse_args().store)
    for name, data in files.items():
        path = (ROOT if name.startswith("data/") else HERE) / name
        try:
            compare(name, data.rsplit(b"\n", 2)[0] + b"\n", data)
        except SystemExit:
            print("Rejected dropped row", name)
        else:
            raise SystemExit("loss control failed")
        compare(name, path.read_bytes(), data)
    require(set(git("diff", "--name-only", BASE, "--", "data").decode().splitlines()) == {SITES, EVIDENCE},
            "unexpected data paths")
    require(not git("ls-files", "--others", "--exclude-standard", "--", "data"), "untracked data")
    print("PASS 23 bound sites, 5 screened, 4 held, 1 pilot material, 1 witness, complete delta")
