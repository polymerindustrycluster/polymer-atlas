"""Recompute this pass from the sealed OSHA files and compare the complete application."""
import argparse
import csv
import runpy
import subprocess
import sys
from collections import Counter, defaultdict
from datetime import date
from pathlib import Path
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
BASE = "e2c30e94c0515cd855355d1d0a9d75bdcdc6d981"
DAY, CUTOFF = "2026-12-11", "2016-12-11"
OLD = HERE.parent / "pic18-size-10yr-2026-11-23"
prior = runpy.run_path(str(OLD / "check.py"))
B, gate = prior["B"], prior["gate"]
M = B.M
git, parse, unique, require, csv_bytes = (prior[k] for k in ("git", "parse", "unique", "require", "csv_bytes"))
SITES, EVIDENCE = prior["SITE_SHARD"], prior["EVIDENCE_SHARD"]
from atlas import reserved_ids
from matching import same_zip5

# Only these two exact ITA business filings have separate proof for the name screen.
BUSINESSES = {
    "SITE-000450": ("3224888", "little tikes", "ORG-000421", "Little Tikes, 2180 Barlow Road, Hudson, OH 44236",
                    "EVD-421340", "EVD-421341"),
    "SITE-001599": ("992480.00", "Zimmer Surgical", "ORG-001534", "Zimmer Surgical, Inc. 200 West Ohio Avenue Dover, OH 44622",
                    "EVD-425052", "EVD-425053"),
}
HOLDS = {
    "SITE-000034": "same_year_other_establishment",
    "SITE-000250": "multiple_operations_and_later_inspection",
    "SITE-000365": "same_year_other_establishment",
    "SITE-000528": "same_year_other_establishment",
    "SITE-000532": "ita_multiple_establishments_at_street",
    "SITE-001455": "licensed_brand_not_operator",
    "SITE-003108": "city_and_unit_conflict",
}


def hashes():
    lines = (HERE / "INPUTS.sha256").read_text().splitlines()
    original = [s for s in (OLD / "INPUTS.sha256").read_text().splitlines() if "  raw/osha/" in s]
    require(len(lines) == 11 and sorted(lines) == sorted(original), "OSHA input seal changed")
    return {name: digest for digest, name in (s.split("  ") for s in lines)}


def extract(store, cache):
    manifest = hashes()
    with (store / "INDEX.csv").open(encoding="utf-8-sig", newline="") as f:
        handling = [r["handling"] for r in csv.DictReader(f) if r["source"] == "osha"
                    and r["snapshot"] == "2026-11-22-archive-snapshot"]
    require(handling == ["public"], "OSHA snapshot is not public")
    folder = store / "raw/osha/2026-11-22-archive-snapshot/raw/ita"
    require({p.relative_to(store).as_posix() for p in folder.iterdir() if p.suffix in (".csv", ".zip")}
            == {p for p in manifest if "/ita/" in p}, "unsealed ITA files")
    subprocess.run(["shasum", "-a", "256", "-c", str(HERE / "INPUTS.sha256")], cwd=store, check=True)
    for source, total in (("ita", 144237), ("insp", 205924)):
        subprocess.run([sys.executable, "-I", "-B", str(B.SPRINT / "extract_oh.py"),
                        str(store / "raw"), str(cache), source], check=True)
        with (cache / f"{source}_oh.csv").open(newline="", encoding="utf-8") as f:
            require(sum(1 for _ in csv.reader(f)) == total + 1, f"{source} Ohio yield changed")


def commercial(site, entry, held):
    sid = site["site_id"]
    rid, name, owner, quote, existence, address = BUSINESSES[sid]
    require(entry["kind"] == "ita" and entry["r"]["rid"] == rid and entry["names"] == [name]
            and site["org_id"] == owner, f"{sid}: different filing or operator")
    for eid, claim in ((existence, "existence"), (address, "address")):
        row = held[eid]
        require(row["record_table"] == "organizations" and row["record_id"] == owner and row["claim_type"] == claim
                and row["source_class"] == "own_site" and row["tier_effect"] == "supports_B"
                and quote in row["claim_detail"], f"{eid}: missing commercial proof")
    if sid == "SITE-000450":
        row = held["EVD-340100"]
        require(row["record_id"] == sid and row["source_class"] == "own_site" and row["claim_type"] == "address"
                and "2180 Barlow Road, Hudson, OH; own-page ZIP 44236" in row["claim_detail"], "site proof differs")


def screen(site, result, manifest, idx, held):
    sid = site["site_id"]
    if sid in HOLDS:
        return None, HOLDS[sid]
    if result[0] != "fill":
        return None, result[1] if result[0] == "hold" else "no_eligible_filing"
    entry = result[1]["e"]
    if entry["kind"] != "ita":
        return None, "inspection_requires_review"
    if sid in BUSINESSES:
        commercial(site, entry, held)
    elif M.personal(entry["names"][0]):
        return None, "private_looking_filer"
    filing = entry["r"]
    packet, ev = B.candidate(site, result[1], manifest)
    require(CUTOFF <= packet["source_date"] <= DAY and M.size_flag(filing) == "consistent", f"{sid}: date or size")
    # Report the form's record ID, not an establishment ID. CY2019 renders integer IDs with .00.
    rid = filing["rid"].removesuffix(".00")
    require(rid.isdecimal(), f"{sid}: invalid ITA record ID")
    ev["created_by"] = "codex " + HERE.name
    ev["source_ref"] = (f"OSHA ITA Form 300A; ITA record id {rid}; filing year {packet['filing_year']}; "
                        f"{packet['source_file']}!{filing['member']}@{filing['row']}")
    verdict, = gate.judge_all([dict(ev, _at=EVIDENCE)], idx, strict_as_of=date.fromisoformat(DAY))
    if verdict["verdict"] != "PASS":
        return None, verdict["reason"]
    if not (same_zip5(entry["zip"], site["zip"]) and M.squash(entry["city"]) == M.squash(site["city"])):
        return None, "city_or_zip_differs"
    company = filing["company_name"].strip()
    if company and gate.name_key(company) not in idx.org_keys(site["org_id"]):
        return None, "company_not_held"
    return (packet, ev), ""


def replay(cache):
    manifest = hashes()
    sites = gate.rows(BASE, "sites_*.csv")
    unique(sites, lambda s: s["site_id"], "base sites")
    owners = gate.rows(BASE, "organizations_*.csv") + gate.rows(BASE, "ecosystem.csv")
    orgs = unique(owners, lambda r: r["org_id"], "base owners")
    for owner in owners:
        owner.setdefault("legal_name", owner.get("name", ""))
    held = unique(gate.rows(BASE, "evidence_*.csv"), lambda r: r["evidence_id"], "base evidence")
    used = set(held) | {r["evidence_id"] for r in gate.rows(BASE, "archive_links.csv")} | reserved_ids(ROOT / "tasks")["EVD"]
    first = max(int(k.split("-")[1]) for k in used) + 1
    require(first == 483388, "evidence high-water mark changed")
    idx = gate.Index.load(BASE)
    active = Counter(s["org_id"] for s in sites if s["operating_status"] == "active")
    streets = defaultdict(list)
    for s in sites:
        if s["operating_status"] == "active" and s["street_address"].strip():
            s["_held"] = M.held_names(s, orgs)
            streets[M.street_key(s["street_address"])].append(s)
    pic = [s for s in sites if s["operating_status"] == "active" and s["verification_tier"] in ("A", "B", "C")
           and s["state"] == "OH" and s["county"] in M.PIC18]
    frame = [s for s in pic if s["employee_band_site"] in ("", "unknown")]
    require((len(pic), len(frame), *M.frame(orgs, sites)[1:]) == (879, 426, 792, 322), "base frame differs")
    indexes = B.index_filings(cache)
    with (cache / "ita_oh.csv").open(newline="", encoding="utf-8") as f:
        ids = Counter(r["rid"].removesuffix(".00") for r in csv.DictReader(f))
    packets, evidence, claims, holds, changes = [], [], [], [], {}
    for s in sorted(frame, key=lambda r: r["site_id"]):
        sid = s["site_id"]
        if not M.same_street(s["street_address"], s["street_address"]):
            holds.append(dict(site_id=sid, reason="no_civic_street"))
            continue
        matches, notes = {}, {}
        for kind, index in indexes.items():
            matches[kind], notes[kind] = M.classify(s, s["_held"], index)
        result, losers = B.decide(s, matches, active, streets, notes, CUTOFF)
        # Keep rejected observations distinct from the site's single disposition. No filer text on holds.
        for rows in matches.values():
            for e, rank, _ in rows:
                if M.RANK[rank] >= M.LEVELS["suffix"] and not M.fresh(e) and B.filing_band(e):
                    holds.append(dict(site_id=sid, reason="stale_over_10_years", source=e["kind"],
                                      source_date=M.source_date(e), source_row=e["r"]["row"]))
        for old, newer in losers:
            holds.append(dict(site_id=sid, reason="newer_contradicting_filing", source=old["kind"],
                              source_date=M.source_date(old), source_row=old["r"]["row"],
                              newer_source=newer["kind"], newer_date=M.source_date(newer), newer_row=newer["r"]["row"]))
        approved, reason = screen(s, result, manifest, idx, held)
        if not approved:
            if reason == "no_eligible_filing":
                reason = next((kind for rows in notes.values() for kind, _, _ in rows),
                              "name_not_held" if any(matches.values()) else "no_filing_at_street")
            holds.append(dict(site_id=sid, reason=reason))
            continue
        p, ev = approved
        entry = result[1]["e"]
        require(p["name_match"] == "exact" and ids[entry["r"]["rid"].removesuffix(".00")] == 1
                and gate.name_key(entry["names"][0]) in idx.org_keys(s["org_id"]),
                f"{sid}: nonunique ID or operator")
        require([e for rows in matches.values() for e, _, _ in rows if M.source_date(e) >= p["source_date"]] == [entry]
                and all(M.source_date(e) < p["source_date"] for rows in notes.values() for _, e, _ in rows),
                f"{sid}: competing or later filing")
        eid = f"EVD-{first + len(packets):06d}"
        require("BAND-SOURCE:" not in s["notes"] and eid not in used, f"{sid}: prior band or ID conflict")
        packets.append(dict(evidence_id=eid, **p))
        evidence.append(dict(ev, evidence_id=eid))
        claims.append(dict(zip(prior["CLAIMS"], ("sites", sid, "employee_band_site", "corrected", eid))))
        changes[sid] = dict(employee_band_site=p["band"], notes=(s["notes"] + " " if s["notes"] else "") + p["band_source_note"])
    print("Admitted", [(p["site_id"], p["band"]) for p in packets])
    print("Site holds", Counter(r["reason"] for r in holds if "source_date" not in r))
    after = [dict(s, **changes.get(s["site_id"], {})) for s in sites]
    print("Owners and unknown after", M.frame(orgs, after)[1:])
    require(len([r for r in holds if "source_date" not in r]) == 417
            and set(BUSINESSES) <= changes.keys() and changes.keys().isdisjoint(HOLDS), "dispositions differ")
    require(len(changes) == len(packets) == len({p["row_locator"] for p in packets}) == 9
            and M.frame(orgs, after)[1:] == (792, 320), "application yield differs")
    old_sites = git("show", f"{BASE}:{SITES}")
    old_evidence = git("show", f"{BASE}:{EVIDENCE}")
    rows = parse(old_sites)
    require(csv_bytes(list(rows), rows.fieldnames) == old_sites, "site CSV does not round-trip")
    updated = [dict(r, **changes.get(r["site_id"], {})) for r in parse(old_sites)]
    return {SITES: csv_bytes(updated, rows.fieldnames),
            EVIDENCE: old_evidence + csv_bytes(evidence, parse(old_evidence).fieldnames, with_header=False),
            "packet.csv": csv_bytes(packets, list(packets[0])),
            "CLAIMS_CHECKED.csv": csv_bytes(claims, prior["CLAIMS"]),
            "holds.csv": csv_bytes(holds, ("site_id", "reason", "source", "source_date", "source_row",
                                          "newer_source", "newer_date", "newer_row"))}


def compare(expected, path, actual):
    require(actual == expected[path], f"{path}: differs from raw replay")


def controls(expected):
    # The initial judge allows matching city alone. Both strict binding and replay must reject a bad ZIP.
    rows = expected[EVIDENCE].splitlines(keepends=True)
    real = rows[-8]
    require(real.startswith(b"EVD-483389,sites,SITE-000450,"), "missing control filing")
    zip_row = real.replace(b"44236", b"90210")
    ev, = parse(rows[0] + zip_row)
    idx = gate.Index.load(BASE)
    strict, = gate.judge_all([dict(ev, _at=EVIDENCE)], idx, strict_as_of=date.fromisoformat(DAY))
    require(B.judge(ev, idx)[0] == "PASS" and strict["reason"] == "strict:b:zip_differs", "ZIP control failed")
    site = next(line for line in expected[SITES].splitlines(keepends=True) if line.startswith(b"SITE-000450,"))
    for label, path, change in [
        ("ZIP", EVIDENCE, zip_row),
        ("operator", EVIDENCE, real.replace(b"little tikes", b"other operator")),
        ("date", EVIDENCE, real.replace(b"2025-12-31", b"2024-12-31")),
        ("locator", EVIDENCE, real.replace(b"@256243", b"@256244")),
        ("ID", EVIDENCE, real.replace(b"id 3224888", b"id 3224889")),
        ("band", EVIDENCE, real.replace(b"250-499", b"100-249")),
        ("lost evidence", EVIDENCE, b""),
        ("site band", SITES, expected[SITES].replace(site, site.replace(b"250-499", b"100-249", 1), 1)),
        ("lost site", SITES, expected[SITES].replace(site, b"", 1)),
        ("lost claim", "CLAIMS_CHECKED.csv", b"".join(expected["CLAIMS_CHECKED.csv"].splitlines(keepends=True)[:-1])),
    ]:
        actual = expected[path].replace(real, change, 1) if path == EVIDENCE else change
        try:
            compare(expected, path, actual)
        except SystemExit:
            print("Control rejected", label)
        else:
            raise SystemExit(f"accepted planted {label}")
    for day, ok in (("2016-12-10", False), ("2016-12-11", True)):
        require(M.fresh(dict(kind="insp", r=dict(open_date=day))) == ok, "cutoff boundary failed")


def check(expected):
    for path in expected:
        compare(expected, path, ((ROOT if path.startswith("data/") else HERE) / path).read_bytes())
    changed = git("diff", "--name-only", BASE, "--", "data").decode().splitlines()
    require(changed == [EVIDENCE, SITES], "unexpected data paths")
    print("PASS: 426 sites screened, 9 bands and witnesses replayed, 417 site holds")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--store", type=Path, required=True, help="read-only Atlas store root")
    with TemporaryDirectory() as tmp:
        extract(parser.parse_args().store.resolve(), Path(tmp))
        expected = replay(Path(tmp))
    controls(expected)
    check(expected)
