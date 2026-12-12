"""Replay nine populated PIC-18 size reviews at the pinned base, including the superseded sources."""
import argparse
from collections import Counter, defaultdict
import csv
from datetime import date
import hashlib
import io
from pathlib import Path
import re
import runpy
from tempfile import TemporaryDirectory
import zipfile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
BASE = "be5ab3d5b93efd8a4c015ffd48c93400b4fa6650"
old = runpy.run_path(str(HERE.parent / "pic18-filing-bands-2026-12-11/check.py"))
B, M, gate, git, parse, require, unique, csv_bytes, compare, SITES, EVIDENCE, DAY, CUTOFF = (
    old[k] for k in ("B", "M", "gate", "git", "parse", "require", "unique", "csv_bytes", "compare",
                     "SITES", "EVIDENCE", "DAY", "CUTOFF"))
PPP = HERE.parent / "ppp-size-bands-rerun-2026-11-26"
loan = runpy.run_path(str(PPP / "build.py"))
from atlas import reserved_ids
from matching import same_street, same_zip5, units, buildings

# Site, stored band, old witness/date, original ITA record and establishment IDs, CY, reviewed band.
REVIEW = {
    "SITE-000085": ("10-49", "", "", "2393852", "428313", "2023", "10-49"),
    "SITE-000184": ("50-99", "", "", "2092752", "552882", "2022", "50-99"),
    "SITE-000200": ("10-49", "", "", "2498948", "856116", "2024", "10-49"),
    "SITE-000248": ("10-49", "EVD-376039", "2021-01-26", "2189956", "819152", "2023", "50-99"),
    "SITE-000401": ("50-99", "EVD-376078", "2020-04-10", "2953565", "1438394", "2025", "10-49"),
    "SITE-000458": ("100-249", "EVD-376092", "2021-03-16", "3008646", "48195", "2025", "50-99"),
    "SITE-000487": ("100-249", "EVD-020337", "2019-08-07", "854936.00", "224756", "2019", "50-99"),
    "SITE-001632": ("100-249", "EVD-483251", "2020-04-13", "2483078", "750208", "2023", "50-99"),
    "SITE-001860": ("50-99", "EVD-376206", "2021-01-28", "2625676", "1294493", "2024", "10-49"),
}


def inputs(store):
    manifest = old["hashes"]()
    loans = []
    for line in (PPP / "INPUTS.sha256").read_text().splitlines():
        digest, path = line.split("  ")
        data = (store / path).read_bytes()
        require(hashlib.sha256(data).hexdigest() == digest, "prior PPP receipt mismatch")
        loans.extend(parse(data))
        manifest[path] = digest
    require(len(loans) == 1953 and all(map(loan["safe"], loans)), "PPP retained yield or type")
    require((HERE / "INPUTS.sha256").read_text().splitlines() ==
            [f"{h}  {p}" for p, h in manifest.items()], "input manifest mismatch")
    return unique(loans, lambda r: r["LoanNumber"], "loans")


def premises(s, idx, name, street, city, state, zipcode):
    held = s["street_address"]
    return (gate.name_key(name) in idx.org_keys(s["org_id"]) and same_street(held, street)
            and units(held) == units(street) and buildings(held) == buildings(street)
            and city.strip().casefold() == s["city"].casefold() and state == s["state"] == "OH"
            and same_zip5(s["zip"], zipcode))


def original(s, history, idx, loans, inspections):
    sid = s["site_id"]
    stored, eid, day, *_, band = REVIEW[sid]
    require(s["employee_band_site"] == stored and {r["evidence_id"] for r in history} ==
            ({eid} if eid else set()), f"{sid}: prior history differs")
    if not eid:
        require(not day and stored == band and "BAND-SOURCE:" not in s["notes"], f"{sid}: witness only")
        return ""
    ev, = history
    require(ev["record_id"] == sid and ev["source_class"] == "government_filing" and
            ev["tier_effect"] == "supports_B" and loan["BAND_IN_CLAIM"].search(ev["claim_detail"])[1] == stored,
            f"{sid}: historical claim differs")
    if eid == "EVD-020337":
        r, = [r for r in inspections if r["rid"] == "344227111"]
        require(ev["source_ref"].endswith("?id=" + r["rid"]) and r["open_date"][:10] == day and
                loan["band"](r["nr_in_estab"]) == stored and premises(s, idx, r["estab_name"],
                r["site_address"], r["site_city"], r["site_state"], r["site_zip"]), "inspection mismatch")
        return f"raw/{r['file']}!{r['member']}@{r['row']} id={r['rid']}"
    number = re.search(r"LoanNumber (\d+)", ev["source_ref"])[1]
    r = loans[number]
    require(loan["loan_date"](r) == ev["observed_date"] == day and loan["band"](r["JobsReported"]) == stored
            and sum(v["org_id"] == s["org_id"] for v in idx.sites.values()) == 1 and premises(s, idx,
            r["BorrowerName"], r["BorrowerAddress"], r["BorrowerCity"], r["BorrowerState"], r["BorrowerZip"]),
            f"{sid}: prior loan mismatch")
    return "SBA PPP LoanNumber " + number


def chronology(stored, day, band, newer, peers):
    require(CUTOFF <= newer <= DAY, "outside window")
    require((not day and stored == band) or (stored != band and CUTOFF <= day < newer), "not a correction")
    require(all(M.source_date(e) and M.source_date(e) < newer for e in peers), "tied or later filing")


def verify_form(s, idx, row, raw):
    sid = s["site_id"]
    _, _, _, rid, establishment, year, band = REVIEW[sid]
    require(raw["id"] == row["rid"] == rid and raw["establishment_id"].removesuffix(".00") == establishment
            and raw["year_filing_for"].removesuffix(".00") == year and M.size_flag(raw) == "consistent"
            and loan["band"](raw["annual_average_employees"]) == band, f"{sid}: original ID, date or band")
    fields = ("establishment_name", "street_address", "city", "state", "zip_code")
    require(all(raw[k] == row[k] for k in fields) and premises(s, idx, *(raw[k] for k in fields))
            and not gate.private_filing_name(raw["establishment_name"]) and not M.personal(raw["establishment_name"])
            and gate.name_key(raw["company_name"]) in idx.org_keys(s["org_id"]), f"{sid}: exact operator or place")


def forms(store, selected):
    # The Ohio projection omits establishment_id. Re-read the original ITA members.
    targets = defaultdict(dict)
    for sid, row in selected.items():
        targets[row["file"], row["member"]][int(row["row"])] = sid
    found, ids = {}, Counter()
    keys = {r["rid"] for r in selected.values()}
    for (path, member), wanted in targets.items():
        src = store / "raw" / path
        with zipfile.ZipFile(src) if member else src.open("rb") as f:
            with io.TextIOWrapper(f.open(member) if member else f, encoding="utf-8-sig", newline="",
                                  errors="replace") as stream:
                reader = csv.reader(stream)
                header = [k.lower() for k in next(reader)]
                pos = header.index("id")
                for i, values in enumerate(reader, 1):
                    if values and values[pos] in keys:
                        ids[values[pos]] += 1
                    if i in wanted:
                        require(len(values) == len(header), "incomplete ITA row")
                        found[wanted[i]] = dict(zip(header, values))
    require(found.keys() == REVIEW.keys() and ids == Counter(r["rid"] for r in selected.values()), "ITA coverage")
    return found


def replay(cache, store):
    loans = inputs(store)
    idx = gate.Index.load(BASE)
    sites = list(idx.sites.values())
    owners = gate.rows(BASE, "organizations_*.csv") + gate.rows(BASE, "ecosystem.csv")
    orgs = unique(owners, lambda r: r["org_id"], "owners")
    for r in owners:
        r.setdefault("legal_name", r.get("name", ""))
    active, streets = Counter(), defaultdict(list)
    for s in sites:
        if s["operating_status"] == "active":
            active[s["org_id"]] += 1
            if s["street_address"]:
                s["_held"] = M.held_names(s, orgs)
                streets[M.street_key(s["street_address"])].append(s)
    history = defaultdict(list)
    used = reserved_ids(ROOT / "tasks")["EVD"] | {r["evidence_id"] for r in gate.rows(BASE, "archive_links.csv")}
    for ev in gate.rows(BASE, "evidence_*.csv"):
        used.add(ev["evidence_id"])
        if ev["record_table"] == "sites" and ev["claim_type"] == "size_band":
            history[ev["record_id"]].append(ev)
    first = max(int(i.split("-")[1]) for i in used) + 1
    require(first == 483417, "allocation changed")
    inspectors = M.rd(cache / "insp_oh.csv")
    indexes = B.index_filings(cache)
    picks, packets, claims, changes, evidence = {}, [], [], {}, []
    for sid, (stored, old_id, day, rid, establishment, year, band) in REVIEW.items():
        s = idx.sites[sid]
        require(s["county"] in M.PIC18 and s["verification_tier"] in {"A", "B", "C"} and
                s["operating_status"] == "active" and len(streets[M.street_key(s["street_address"])]) == 1,
                f"{sid}: frame or competing site")
        locator = original(s, history[sid], idx, loans, inspectors)
        matches, notes = {}, {}
        for kind, index in indexes.items():
            matches[kind], notes[kind] = M.classify(s, s["_held"], index)
        result, _ = B.decide(s, matches, active, streets, notes, CUTOFF)
        require(result[0] == "fill", f"{sid}: R13 matcher held")
        e = result[1]["e"]
        require(e["kind"] == "ita" and e["r"]["rid"] == rid and result[1]["name_match"] == "exact"
                and B.filing_band(e) == band and M.source_date(e) == year + "-12-31", f"{sid}: selection")
        picks[sid] = e["r"]
        peers = [p for ix in indexes.values() for p in ix[0][M.street_key(s["street_address"])] if p is not e]
        peers += [p for group in notes.values() for _, p, _ in group]
        chronology(stored, day, band, M.source_date(e), peers)
        entry, ev = B.candidate(s, result[1], old["hashes"]())
        eid = f"EVD-{first + len(evidence):06d}"
        require(eid not in used, "retired evidence ID")
        ev.update(evidence_id=eid, created_by="codex " + HERE.name,
                  source_ref=f"OSHA ITA Form 300A; ITA record id {rid.removesuffix('.00')}; filing year {year}; "
                             f"{entry['source_file']}!{e['r']['member']}@{e['r']['row']}",
                  notes=f"Read {DAY} from the 2026-11-22 OSHA snapshot. Band only.")
        verdict, = gate.judge_all([dict(ev, _at=EVIDENCE)], idx, strict_as_of=date.fromisoformat(DAY))
        require(verdict["verdict"] == "PASS", f"{sid}: {verdict['reason']}")
        evidence.append(ev)
        verdict = "corrected" if old_id else "confirmed"
        claims.append(dict(table="sites", record_id=sid, field="employee_band_site", verdict=verdict, evidence_id=eid))
        packets.append(dict(evidence_id=eid, previous_band=stored, previous_evidence=old_id, previous_date=day,
                            previous_locator=locator, establishment_id=establishment, **entry))
        text = s["notes"]
        if "BAND-SOURCE:" in text:
            require(old_id == "EVD-020337" and day in text, "unexpected prior label")
            text = text.replace("BAND-SOURCE:", "Historical (superseded) BAND-SOURCE:", 1)
        current = f"Current {entry['band_source_note']} Witness {eid}."
        if old_id:
            current += f" Supersedes {old_id} dated {day}."
        changes[sid] = dict(employee_band_site=band, notes=(text + " " if text else "") + current)
    raw = forms(store, picks)
    for sid, row in picks.items():
        verify_form(idx.sites[sid], idx, row, raw[sid])
    old_sites, old_ev = (git("show", f"{BASE}:{p}") for p in (SITES, EVIDENCE))
    rows = list(parse(old_sites))
    require(csv_bytes(rows, list(rows[0])) == old_sites and len(changes) == 9, "base or yield")
    updated = [dict(s, **changes.get(s["site_id"], {})) for s in rows]
    outputs = {SITES: csv_bytes(updated, list(rows[0])),
               EVIDENCE: old_ev + csv_bytes(evidence, parse(old_ev).fieldnames, with_header=False),
               "packet.csv": csv_bytes(packets, list(packets[0])),
               "CLAIMS_CHECKED.csv": csv_bytes(claims, list(claims[0]))}
    return outputs, (idx, picks, raw)


def controls(expected, idx, picks, raw):
    def reject(label, fn, *args):
        try:
            fn(*args)
        except SystemExit:
            print("Rejected", label)
            return
        raise SystemExit("escaped control: " + label)

    sid = "SITE-000401"
    site, row = idx.sites[sid], raw[sid]
    for field, bad in (("id", "11111"), ("establishment_id", "11111"), ("year_filing_for", "2018"),
                       ("street_address", "1 Other Road"), ("street_address", row["street_address"] + " Unit 1"),
                       ("city", "Columbus"), ("zip_code", "44060"), ("establishment_name", "Different LLC"),
                       ("company_name", "Other LLC"), ("annual_average_employees", "1")):
        reject(field, verify_form, site, idx, picks[sid], dict(row, **{field: bad}))
    reject("wrong site", verify_form, idx.sites["SITE-000458"], idx, picks[sid], row)
    for label, before, after in (("older", "2021-01-01", "2019-12-31"),
                                 ("undated", "", "2023-12-31"),
                                 ("future", "2021-01-01", "2027-12-31")):
        reject(label, chronology, "10-49", before, "50-99", after, [])
    for when in ("2025-12-31", "2026-01-01"):
        peer = dict(kind="insp", r=dict(open_date=when))
        reject("peer " + when, chronology, "50-99", "2020-04-10", "10-49", "2025-12-31", [peer])
    for path, data in expected.items():
        reject("omission " + path, compare, expected, path, b"".join(data.splitlines(keepends=True)[:-1]))
    for path, prefix, original, replacement in (
        (EVIDENCE, b"EVD-483421,", b"id 2953565", b"id 3008646"),
        (EVIDENCE, b"EVD-483421,", b"size_band", b"address"),
        (SITES, b"SITE-000401,", b"10-49", b"50-99"),
        (SITES, b"SITE-000401,", b"44023", b"44024"),
        (SITES, b"SITE-000487,", b"Historical (superseded) ", b""),
        (SITES, b"SITE-000486,", b"50-99", b"100-249"),
    ):
        data = expected[path]
        line = next(r for r in data.splitlines(keepends=True) if r.startswith(prefix))
        reject(original.decode(), compare, expected, path, data.replace(line, line.replace(original, replacement, 1), 1))


def check(expected):
    for path, data in expected.items():
        compare(expected, path, ((ROOT if path.startswith("data/") else HERE) / path).read_bytes())
    require(git("diff", "--name-only", BASE, "--", "data").decode().splitlines() == [EVIDENCE, SITES]
            and not git("ls-files", "--others", "--exclude-standard", "--", "data"), "other data changes")
    print("PASS: 6 corrections, 3 unchanged bands, 9 witnesses. Complete data delta matches.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--store", type=Path, required=True, help="read-only Atlas store root")
    store = parser.parse_args().store.resolve()
    with TemporaryDirectory() as tmp:
        old["extract"](store, Path(tmp))
        outputs, context = replay(Path(tmp), store)
    controls(outputs, *context)
    check(outputs)
