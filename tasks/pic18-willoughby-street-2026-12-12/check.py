"""Replay the Willoughby address, dependent activity and complete change at the pass commit."""
if not __debug__:
    raise SystemExit("Run without -O")

import argparse
import csv
from collections import Counter
from datetime import date
import hashlib
import io
from pathlib import Path
import re
import runpy
import zipfile

HERE = Path(__file__).resolve().parent
ROOT, TASK = HERE.parents[1], "tasks/" + HERE.name
BASE = "0a82dc66fd1ae1eea99974ec49870d38420a5702"
FILL = "d03caf2d0f99eef6cf6266304c787029aa58d4fd"
SEAL = "489bdb1f403432b482f20ccba6d88af34b0452f47c7a6a20660b2b1081210d37"
SID, ORG, EID = "SITE-000281", "ORG-000264", "EVD-483449"
OLD, STREET = "4300 Hamann Parkway", "4366 Hamann Parkway"
DAY, PERIOD = "2026-12-12", "2024-12-31"
URL = "https://www.osha.gov/sites/default/files/ITA_300A_Summary_Data_2024_through_12-31-2025.zip"
src = runpy.run_path(str(HERE.parent / "pic18-activity-supplement-2026-12-12/check.py"))
prior, dl = src["prior"], src["dl"]
gate, git, parse, unique, require, csv_bytes, SITES, EVIDENCE = (
    prior[k] for k in ("gate", "git", "parse", "unique", "require", "csv_bytes", "SITES", "EVIDENCE"))
from atlas import reserved_ids

# ID -> original establishment ID, data record (excluding header), street number.
FOUR = {"2597439": ("1284587", 100604, "4300"), "2597406": ("1284600", 100617, "4429"),
        "2597479": ("1284632", 100644, "4366"), "2597568": ("1284654", 100664, "4413")}
ALL = FOUR | {"2187984": ("854047", 84292, "4300"), "3088527": ("1284587", 211296, "4300"),
              "3088690": ("1432932", 271810, "4300")}


def reject(label, func, *args):
    try:
        func(*args)
    except SystemExit:
        print("Rejected", label)
        return
    raise SystemExit("escaped control: " + label)


def scan(store):
    pins = (HERE / "INPUTS.sha256").read_bytes()
    require(hashlib.sha256(pins).hexdigest() == SEAL, "input list changed")
    raw = src["inputs"](store)  # Original public handling rule, 11 seals and default extracts.
    manifest = set((store / "raw/MANIFEST.sha256").read_text().splitlines())
    for line in pins.decode().splitlines():
        h, path = line.split("  ")
        if path in raw:
            require(h == raw[path], "wrong OSHA version")
            continue
        if path.startswith("raw/"):
            require(f"{h}  ./{path[4:]}" in manifest, "unsealed metadata")
        data = ((store if path.startswith("raw/") else ROOT) / path).read_bytes()
        require(hashlib.sha256(data).hexdigest() == h, path)
        if path.endswith("download_ita.py"):
            require(f'("ITA_300A_Summary_Data_2024.zip", "{URL}")'.encode() in data, "download mapping")
    records, inspections, ids = [], {}, Counter()
    counts, ohio, streams = Counter(), Counter(), 0
    for path, digest in raw.items():
        file, ita = store / path, "/ita/" in path
        with file.open("rb") as f:
            require(hashlib.file_digest(f, "sha256").hexdigest() == digest, file.name)
            f.seek(0)
            with zipfile.ZipFile(f) if file.suffix == ".zip" else f as z:
                for member in sorted(z.namelist()) if z is not f else [""]:
                    streams += 1
                    with io.TextIOWrapper(z.open(member) if member else f, encoding="utf-8-sig",
                                          errors="replace", newline="") as stream:
                        rows = csv.reader(stream)
                        cols = [k.lower() for k in next(rows)]
                        require(len(set(cols)) == len(cols) and "" not in cols, "header")
                        keys = ("id", "state", "city", "street_address", "establishment_name", "company_name") if ita else (
                            "activity_nr", "site_state", "site_city", "site_address", "estab_name", "estab_name")
                        key, state, city, street, name, company = map(cols.index, keys)
                        for n, row in enumerate(rows, 1):
                            if not row:
                                continue
                            counts[ita] += 1
                            rid = row[key].strip()
                            if ita and rid in ALL:
                                ids[rid] += 1
                            if row[state].strip().upper() != "OH":
                                continue
                            ohio[ita] += 1
                            near = row[city].strip().upper() == "WILLOUGHBY" and re.search(
                                r"\b(4300|4366|4413|4429)\b.*HAM", row[street], re.I)
                            if not (near or re.search(r"CAST[ .-]*NYLON", row[name] + " " + row[company], re.I)):
                                continue
                            fields = dict(zip(cols, map(str.strip, row), strict=True))
                            if ita:
                                r = src["project"](fields, src["ITA"], member, n)
                                require(r["period"] in file.name, "wrong release")
                                records.append(r)
                            else:
                                require(rid not in inspections, "duplicate inspection")
                                inspections[rid] = (fields["open_date"][:10], fields["site_address"])
    require(streams == 16 and counts == {True: 3206055, False: 5212415}
            and ohio == {True: 144237, False: 205924} and ids == Counter(list(ALL)), "incomplete or repeated IDs")
    require(len(inspections) == 18 and inspections["314808379"] == ("2010-08-19", "4300 HAMANN PARKWAY")
            and inspections["347039398"] == ("2023-10-18", "4300 HAMMON PKWY")
            and max(d for d, _ in inspections.values()) < PERIOD, "inspection history")
    print("16 streams, national and Ohio totals verified, 18 inspection leads")
    return records


def adjudicate(records):
    by_id = unique(records, lambda r: r["source_id"], "filing")
    require(by_id.keys() == ALL.keys(), "wrong filing census")
    for rid, (est, n, num) in ALL.items():
        r = by_id[rid]
        year, submitted = (("2024", "2025-01-31") if rid in FOUR else
                           ("2023", "2024-01-31") if rid == "2187984" else ("2025", "2026-02-18"))
        company, name = "Cast Nylons Limited", ("Cast Nylon " if num == "4300" else "Cast Nylons ") + num
        if rid == "2187984":
            company = name = "Cast Nylons LLC"
        if rid == "3088690":
            company, name = "Mitsubishi Chemical Advanced Materials, Inc.", "MCAM Willoughby"
        suffix = "Pkwy" if num in ("4429", "4413") or rid == "3088690" else "Parkway"
        require((r["establishment_id"], r["ordinal"], r["period"], src["submitted"](r["submitted"]),
                 r["company"], r["name"], r["street"], r["city"], r["state"], r["zip"]) ==
                (est, str(n), year, submitted, company, name, f"{num} Hamann {suffix}", "Willoughby", "OH", "44094"),
                "establishment, filing date or premises " + rid)
    return by_id["2597479"]


def history(r, idx):
    def sites(rev):
        return {s["site_id"]: s for s in parse(git("show", f"{rev}:{SITES}")) if s["org_id"] == ORG}
    pre, post = sites(FILL + "^"), sites(FILL)
    require(pre.keys() == {SID, "SITE-000282", "SITE-000463"} and not pre[SID]["street_address"]
            and pre["SITE-000463"]["street_address"] == OLD and not pre["SITE-000282"]["street_address"]
            and post == pre | {SID: dict(pre[SID], street_address=OLD)}, "prior fill history")
    org = idx.orgs[ORG]
    require(org["legal_name"] == "Cast Nylons, LTD" and r["name"] in org["trade_names"].split("; ")
            and post[SID]["site_name"] == idx.sites[SID]["site_name"]
            and [k for k, s in idx.sites.items() if s["site_name"] == r["name"]] == [SID]
            and pre[SID]["site_name"] == r["name"] and STREET in pre[SID]["notes"] and URL in pre[SID]["sources"],
            "establishment identity predating the fill")
    held = unique(gate.rows(BASE, "evidence_*.csv"), lambda x: x["evidence_id"], "evidence")
    prev = held["EVD-399442"]
    require(prev["record_id"] == SID and prev["claim_type"] == "address"
            and prev["claim_detail"] == "street_address 4300 Hamann Parkway, Willoughby, OH 44094"
            and prev["notes"] == "quote: 4300 Hamann Parkway | Willoughby, OH 44094"
            and git("show", f"{FILL}:{EVIDENCE}").count(b"EVD-399442,sites,SITE-000281,") == 1, "prior citation")
    used = held.keys() | reserved_ids(ROOT / "tasks")["EVD"] | {x["evidence_id"] for x in gate.rows(BASE, "archive_links.csv")}
    require(EID == f'EVD-{1 + max(int(k[4:]) for k in used):06d}', "allocation")
    original, = [x for x in parse(dl.ITA.read_bytes()) if x["record_id"] == SID]
    require(original["match_tier"] == "A" and original["matched_estab_name"] == r["name"]
            and original["street_as_printed"] == r["street"] and original["witness_date_latest"] == r["period"]
            and "establishment_id 1284632;" in original["witness_detail"], "historical ITA key")


def address(r, idx):
    s = idx.sites[SID]
    require((s["org_id"], s["site_name"], s["street_address"], s["city"], s["state"], s["zip"], s["verification_tier"])
            == (ORG, r["name"], OLD, r["city"], r["state"], r["zip"], "B")
            and not s["last_activity_date"] and not s["last_activity_source"], "base site differs")
    source = "OSHA ITA Form 300A CY2024; ITA record id 2597479; filing year 2024"
    ref = f"{source}; raw/osha/2026-11-22-archive-snapshot/raw/ita/ITA_300A_Summary_Data_2024.zip!{r['member']} row {r['ordinal']}; {URL}"
    quote = f"{r['name']}, {r['street']}, {r['city']}, {r['state']} {r['zip']}"
    ev = dict(evidence_id=EID, record_table="sites", record_id=SID, claim_type="address",
              claim_detail=f"street_address {STREET} for CY2024, correcting the 4300 attribution in EVD-399442; quote: {quote}",
              source_class="government_filing", source_ref=ref, observed_date=PERIOD, tier_effect="supports_B",
              created_by="codex " + HERE.name, notes=f"Read {DAY}. Establishment 1284632 submitted 2025-01-31."
              " EVD-399442 gives 4300 without identifying this establishment. No current occupancy claim.", address_role="physical")
    edits = dict(street_address=STREET, sources=s["sources"] + "; " + source,
                 notes=s["notes"] + f" Street corrected {DAY}. {EID} places Cast Nylons 4366 at {STREET} in CY2024."
                 " EVD-399442 gave 4300 without identifying this establishment. Current occupancy remains unverified.")
    s.update(edits)
    verdict, = gate.judge_all([dict(ev, _at=EVIDENCE)], idx, strict_as_of=date.today())
    require(verdict["verdict"] == "PASS", verdict["reason"])
    return edits, ev


def project(records):
    r = adjudicate(records)
    for field, bad in (("source_id", "2597439"), ("source_id", "2597478"), ("company", "Other LLC"),
                       ("name", "Cast Nylons 4300"), ("street", OLD), ("street", STREET + " Unit 2"),
                       ("submitted", "1/31/2026"), ("establishment_id", "1284587")):
        reject(field, adjudicate, [dict(x, **{field: bad}) if x is r else x for x in records])
    for x in records:
        reject("omit " + x["source_id"], adjudicate, [v for v in records if v is not x])
    idx = gate.Index.load(BASE)
    history(r, idx)
    edits, ev = address(r, idx)
    data = git("show", f"{BASE}:{EVIDENCE}")
    evidence = data + csv_bytes([ev], parse(data).fieldnames, with_header=False)
    fields = ("table", "record_id", "field", "verdict", "evidence_id")
    entries = [dict(zip(fields, ("sites", SID, *x))) for x in (
        ("street_address", "corrected", EID), ("last_activity_date", "derived", ""), ("last_activity_source", "derived", ""))]
    return edits, {EVIDENCE: evidence, TASK + "/CLAIMS_CHECKED.csv": csv_bytes(entries, fields)}


def check_dates():
    best, stats, _, files, streets = dl.derive(ROOT / "data")
    require(len(files) == 50 and len(streets) == 7196 and len(best) == 2646 and stats["ita"] == (1901, 1726, 875)
            and stats["inspection"] == (1518, 538, 795) and best[SID] == (date.fromisoformat(PERIOD), "osha_ita", False)
            and not ({"SITE-001416", "SITE-001725"} & best.keys()), "unexpected default derivation")
    for p in files:
        for s in parse(p.read_bytes()):
            v = best.get(s["site_id"])
            require((s["last_activity_date"], s["last_activity_source"]) ==
                    ((v[0].isoformat(), v[1]) if v else ("", "")), "activity drift " + s["site_id"])
    return dict(last_activity_date=best[SID][0].isoformat(), last_activity_source=best[SID][1])


def compare(want, got):
    require(want == got, "unexpected delta")


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--store", required=True, type=Path)
    store = ap.parse_args().store
    require(not git("status", "--porcelain", "-z", "--untracked-files=all"), "dirty checkout")
    require(git("merge-base", BASE, "HEAD").decode().strip() == BASE, "wrong base")
    edits, files = project(scan(store))
    reader = parse(git("show", f"{BASE}:{SITES}"))
    sites = unique(reader, lambda x: x["site_id"], "sites")
    sites[SID].update(edits | check_dates())
    files[SITES] = csv_bytes(sites.values(), reader.fieldnames)
    for key, field, value in ((SID, "street_address", OLD), (SID, "site_name", "Cast Nylons 4300"),
                              (SID, "street_address", STREET + " Unit 1"), (SID, "last_activity_date", "2025-01-31"),
                              (SID, "site_type", "hq_only"), (SID, "last_activity_source", "osha_inspection"),
                              ("SITE-000463", "street_address", STREET), ("SITE-000282", "verification_tier", "B")):
        row = sites[key]
        before, row[field] = row[field], value
        reject(key + " " + field, compare, files[SITES], csv_bytes(sites.values(), reader.fieldnames))
        row[field] = before
    for path, data in files.items():
        reject("omit " + path, compare, data, b"".join(data.splitlines(True)[:-1]))
    for eid, field, value in ((EID, "claim_detail", "quote: 4300 Hamann Parkway"), (EID, "address_role", "mailing"),
                              (EID, "observed_date", DAY), (EID, "record_id", "SITE-000463"),
                              ("EVD-399442", "notes", "")):
        rows = list(parse(files[EVIDENCE]))
        row, = [x for x in rows if x["evidence_id"] == eid]
        row[field] = value
        reject(eid + " " + field, compare, files[EVIDENCE], csv_bytes(rows, list(row)))
    paths = set(files) | {"tasks/QUEUE.md"} | {TASK + "/" + p for p in ("INPUTS.sha256", "README.md", "AUDIT.md", "check.py")}
    require(set(git("diff", "--name-only", "--no-renames", "-z", BASE, "HEAD").decode().split("\0")) == paths | {""},
            "unexpected paths")
    for path in paths:
        current = git("show", "HEAD:" + path)
        require(git("ls-tree", "-z", "HEAD", "--", path).startswith(b"100644 blob ")
                and current == (ROOT / path).read_bytes(), path)
        if path in files:
            compare(files[path], current)
        if path == "tasks/QUEUE.md":
            line, = [s for s in current.splitlines(True) if b"claimed:atlas-1211-cast " in s]
            compare(git("show", f"{BASE}:{path}"), current.replace(line, b""))
    print("PASS 7 filings, 1 corrected street, 1 new witness, 7196 activity pairs, exact delta")


if __name__ == "__main__":
    main()
