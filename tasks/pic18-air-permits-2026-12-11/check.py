"""Replay the seven named Ohio EPA witnesses at the five authorized premises."""
import argparse
import csv
from collections import defaultdict
from datetime import date
from pathlib import Path
import runpy
import subprocess

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
BASE = "8c103b800f5dc7d8deb9f7974ea50b7c6b17fc81"
AS_OF = date(2026, 12, 11)
prior = runpy.run_path(str(HERE.parent / "p2-air-permits-2026-11-23/check.py"))
git, parse, require, sha, unique, csv_bytes, gate = (
    prior[k] for k in ("git", "parse", "require", "sha", "unique", "csv_bytes", "gate"))
SITES, EVIDENCE, BASIS = prior["SITES"], prior["EVIDENCE"], "data/value_basis.csv"
from atlas import reserved_ids
from matching import same_street, same_zip5
import value_basis

# Pin the exact wording and page pairs that were read, including the same-day currency check.
PACKET = "c386f4ac23870679b8ab88c042b1a0f865fb405c769622dc597bb31997d09932"
INPUTS = "d2861b6821cc53f62aa94fc14da2199cb03f21bc25306559f5bea68d0d5c741c"


def documents(store):
    seal = (HERE / "INPUTS.sha256").read_bytes()
    require(sha(seal) == INPUTS, "changed or missing input seal")
    with (store / "INDEX.csv").open(newline="", encoding="utf-8-sig") as f:
        handling = {r["snapshot"]: r["handling"] for r in csv.DictReader(f) if r["source"] == "permits-oh-air"}
    require(all(handling.get(day) == "public" for day in ("2026-11-22", "2026-11-23")), "check handling")
    raw = prior["inputs"](seal, store)
    entries = {}
    for path, data in raw.items():
        if path.endswith(".csv"):
            for row in parse(data):
                key = row.get("document_id") or row["docid"]
                require(key not in entries, f"{key}: duplicate document index")
                entries[key] = (row.get("facility_id") or row["premise"], row.get("document_date") or row["issue_date"],
                                row["sha256"])
    docs = {}
    for path, data in raw.items():
        if path.endswith(".pdf"):
            facility, docid = Path(path).stem.split("_")
            premise, issued, digest = entries[docid]
            require(facility == premise and sha(data) == digest, f"{docid}: mismatched index")
            require(issued == max(day for fid, day, _ in entries.values() if fid == premise),
                    f"{docid}: later filing at these premises")
            text = subprocess.check_output(["pdftotext", "-layout", "-", "-"], input=data).decode()
            docs[docid] = (facility, issued, [" ".join(p.split()) for p in text.split("\f")])
    require(len(docs) == 6 and all(docs["4359366"][2][i] == docs["4359369"][2][i] for i in (4, 22)),
            "missing document or conflicting Title V pages")
    return docs


def verify(r, docs, idx):
    sid, oid, docid = r["site_id"], r["org_id"], r["docid"]
    site = idx.sites[sid]
    process = r["field"] == "processes"
    tiers = ("A", "B") if process else ("A", "B", "C")
    require(site["org_id"] == oid and site["state"] == "OH" and site["county"] in prior["PIC18"]
            and site["operating_status"] == "active" and site["verification_tier"] in tiers
            and site[r["field"]] == "", f"{sid}: site ineligible")
    require(gate.name_key(r["holder"]) in idx.org_keys(oid) and same_street(site["street_address"], r["street"])
            and gate.squash(site["city"]) == gate.squash(r["city"]) and same_zip5(site["zip"], r["zip"]),
            f"{sid}: operator or premises mismatch")
    facility, issued, pages = docs[docid]
    authority = pages[int(r["premises_page"]) - 1]
    begin, end = date.fromisoformat(issued), date.fromisoformat(r["expires"])
    require(facility == r["facility_id"] and issued == r["issued"] and begin <= AS_OF < end
            and f"Issue Date: {begin:%m/%d/%Y} Effective Date: {begin:%m/%d/%Y} Expiration Date: {end:%m/%d/%Y}" in authority,
            f"{docid}: wrong facility or term")
    require(f"Authorization Facility ID: {facility}" in authority and "This document constitutes issuance" in authority
            and f'to: {r["holder"]} {r["street"]} {r["city"]}, OH {r["zip"]} ' in authority,
            f"{docid}: issuance or address missing")
    require(bool(r["second_page"] and r["second_excerpt"]) == (docid in {"1583652", "3056606", "4359369"}),
            f"{docid}: missing or unexpected paired excerpt")
    refs, excerpts = [], []
    for page, quote in [(r["page"], r["excerpt"]), (r["second_page"], r["second_excerpt"])]:
        if not page and not quote:
            continue
        require(quote and 1 <= int(page) <= len(pages) and quote in pages[int(page) - 1],
                f"{docid}: excerpt missing from page {page}")
        refs.append(page)
        excerpts.append(f'"{quote}"')
    for page in set(refs + [r["premises_page"]]):
        text = pages[int(page) - 1]
        title = "Final Title V Permit" if docid == "4359369" else "Final Permit-to-Install and Operate"
        require(all(s in text for s in (title, f'Permit Number: {r["permit"]}', f"Facility ID: {facility}",
                                        f"Effective Date: {begin:%m/%d/%Y}")), f"{docid}: page identity changed")
    kind = "process" if process else "material"
    numbers = list(dict.fromkeys(refs))
    locator = ("p. " if len(numbers) == 1 else "pp. ") + " and ".join(numbers)
    ev = dict(evidence_id=r["evidence_id"], record_table="sites", record_id=sid,
              claim_type="activity" if process else "scope",
              claim_detail=f'{r["field"]} {r["value"]} named in site permit; {kind} excerpt: {" / ".join(excerpts)}; '
                           f'quote: permittee: {r["holder"]}; address: {r["street"]}, {r["city"]}, OH {r["zip"]}',
              source_class="government_filing",
              source_ref=f'Ohio EPA Air Services eDocument {docid}, permit {r["permit"]}, issued {issued}, '
                         f'{kind} PDF {locator}, premises PDF p. {r["premises_page"]}',
              observed_date=issued, tier_effect="supports_" + site["verification_tier"], created_by="codex " + HERE.name,
              notes="Permit read 2026-12-11. This witness records permit authorization only.", address_role="")
    verdict, = gate.judge_all([dict(ev, _at=EVIDENCE)], idx, strict_as_of=AS_OF)
    require(verdict["verdict"] == "PASS", f'{sid}: {verdict["reason"]}')
    return ev


def expected(store):
    packet = (HERE / "packet.csv").read_bytes()
    require(sha(packet) == PACKET, "changed or incomplete reading packet")
    rows = list(parse(packet))
    docs, idx = documents(store), gate.Index.load(BASE)
    used = set(unique(gate.rows(BASE, "evidence_*.csv"), lambda e: e["evidence_id"], "base evidence"))
    used.update(r["evidence_id"] for r in gate.rows(BASE, "archive_links.csv"))
    used.update(reserved_ids(ROOT / "tasks")["EVD"])
    first = max(int(k.split("-")[1]) for k in used) + 1
    require([r["evidence_id"] for r in rows] == [f"EVD-{first+i:06d}" for i in range(7)], "allocation mismatch")
    evidence = [verify(r, docs, idx) for r in rows]
    require({r["docid"] for r in rows} == docs.keys() - {"4359366"}, "wrong document set")
    mutations(rows, docs, idx)
    changes, claims = defaultdict(dict), {}
    for r in rows:
        sid, field = r["site_id"], r["field"]
        values = changes[sid]
        values[field] = ";".join(filter(None, (values.get(field), r["value"])))
        values["notes"] = (idx.sites[sid]["notes"] + " " if idx.sites[sid]["notes"] else "") + (
            f'Ohio EPA permit {r["permit"]}, issued {r["issued"]}, names {r["description"]} (authorization only).')
        claims.setdefault(sid, dict(zip(prior["CLAIMS"], ("sites", sid, field, "corrected", r["evidence_id"]))))
    sites = git("show", f"{BASE}:{SITES}")
    old = git("show", f"{BASE}:{EVIDENCE}")
    reader = parse(sites)
    original = list(reader)
    require(len(changes) == 5 and changes.keys() <= {s["site_id"] for s in original}
            and csv_bytes(original, reader.fieldnames) == sites and old.endswith(b"\n"), "unsafe shard update")
    updated = [dict(s, **changes.get(s["site_id"], {})) for s in original]
    return {SITES: csv_bytes(updated, reader.fieldnames),
            EVIDENCE: old + csv_bytes(evidence, parse(old).fieldnames, with_header=False),
            "CLAIMS_CHECKED.csv": csv_bytes(claims.values(), prior["CLAIMS"])}


def mutations(rows, docs, idx):
    for label, index, overrides in [
        ("operator", 0, dict(holder="Trans-foam")),
        ("street", 0, dict(street="6020 POWDERMILL RD.")),
        ("city", 1, dict(city="Kent")),
        ("ZIP", 0, dict(zip="44241")),
        ("swapped PDF", 2, dict(docid="4359369")),
        ("wrong page", 0, dict(page="5")),
        ("wrong unit", 0, dict(excerpt=rows[0]["excerpt"].replace("P002", "P003"))),
        ("expired", 1, dict(expires="2026-12-10")),
        ("missing applicability", -1, dict(second_page="", second_excerpt="")),
        ("wrong applicability", -1, dict(second_excerpt=rows[-1]["second_excerpt"].replace("P904", "P901"))),
    ]:
        try:
            verify(dict(rows[index], **overrides), docs, idx)
        except SystemExit as exc:
            print("Rejected", label, exc)
        else:
            raise SystemExit(f"accepted planted {label}")


def compare(path, actual, expected):
    require(actual == expected, f"{path}: replay differs")


def check(files):
    for path, data in files.items():
        try:
            compare(path, data.rsplit(b"\n", 2)[0] + b"\n", data)
        except SystemExit:
            print("Rejected dropped row in", path)
        else:
            raise SystemExit(f"{path}: loss control failed")
    for path, data in files.items():
        compare(path, ((ROOT if path.startswith("data/") else HERE) / path).read_bytes(), data)
    require(set(git("diff", "--name-only", BASE, "--", "data").decode().splitlines()) == {SITES, EVIDENCE, BASIS},
            "unexpected data paths")
    # Only the new process has a generated basis. Preserve every old row byte for byte.
    new = (ROOT / BASIS).read_bytes()
    line = b"sites,SITE-000601,processes,compounding_unspecified,filing,EVD-483397,2026-08-20\n"
    require(new.count(line) == 1 and new.replace(line, b"") == git("show", f"{BASE}:{BASIS}"), "unexpected basis delta")
    problems, info = value_basis.check()
    require(not problems, f"basis generation differs: {problems[:3]}")
    print("PASS: 5 premises, 7 witnesses, 5 blank cells, 1 filing basis, complete delta and controls")
    print("Unrelated page-store checks unavailable:", info["stated_not_replayed"], "stated quotes")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--store", type=Path, required=True)
    check(expected(parser.parse_args().store))
