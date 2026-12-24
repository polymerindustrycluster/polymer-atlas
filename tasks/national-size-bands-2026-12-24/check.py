#!/usr/bin/env python3
"""Rebuild the packet from OSHA's files, read every cited row a second way, refuse planted errors, and compare the data byte for byte."""
import argparse
import csv
import hashlib
import io
import re
import subprocess
import sys
import tempfile
import zipfile
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import build as T

sys.path.insert(0, str(T.ROOT / "scripts"))
from atlas import reserved_ids  # noqa: E402

FILES = ("packet.csv", "evidence_rows.csv", "holds.csv", "replaced_filings.csv", "counts.json", "INPUTS.sha256")
LOCATOR = re.compile(re.escape(T.STORE_DIR) + r"(.+?)!(.*)@(\d+)$")


def require(ok, label):
    if not ok:
        raise SystemExit("FAIL " + label)


def git(*args):
    return subprocess.run(["git", *args], cwd=T.ROOT, check=True, capture_output=True).stdout


def table(raw):
    return list(csv.DictReader(io.StringIO(raw.decode("utf-8"), newline="")))


def csv_bytes(rows, like, header=True):
    out = io.StringIO(newline="")
    w = csv.DictWriter(out, list(rows[0]), lineterminator="\r\n" if b"\r\n" in like[:4000] else "\n")
    if header:
        w.writeheader()
    w.writerows(rows)
    return out.getvalue().encode()


def cited(args):
    """{ordinal: row} for the cited rows of one file, read without the builder's reader."""
    path, member, wanted = args
    found = {}
    with zipfile.ZipFile(path) if member else path.open("rb") as src:
        stream = io.TextIOWrapper(src.open(member) if member else src, encoding="utf-8-sig", errors="replace", newline="")
        for n, row in enumerate(csv.DictReader(stream), 1):
            if n in wanted:
                found[n] = {k.lower().strip(): (v or "").strip() for k, v in row.items() if k}
    return path.name, found


def band(count):
    for low, high, name in ((1, 9, "1-9"), (10, 49, "10-49"), (50, 99, "50-99"), (100, 249, "100-249"), (250, 499, "250-499"), (500, 999, "500-999"),
                            (1000, 4999, "1000-4999")):
        if low <= count <= high:
            return name
    return "5000+" if count >= 5000 else ""


def raw_rows(store, evidence):
    disk = {name: path for path, name in T.store_names(store).items()}
    wanted, members = defaultdict(set), {}
    for e in evidence:
        name, member, n = LOCATOR.search(e["source_ref"]).groups()
        wanted[name].add(int(n))
        members[name] = member
    back = {path.name: name for name, path in disk.items()}
    with ProcessPoolExecutor(5) as pool:
        return {(back[f], n): r for f, rows in pool.map(cited, [(disk[k], members[k], v) for k, v in wanted.items()]) for n, r in rows.items()}


def verify(packet, evidence, raw, sites):
    """Each value, name, street, ZIP, record number and year must be what the raw row says."""
    require(len(packet) == len(evidence), "packet and evidence differ in length")
    for p, e in zip(packet, evidence):
        sid = p["site_id"]
        name, _, n = LOCATOR.search(e["source_ref"]).groups()
        r = raw.get((name, int(n)))
        require(r is not None and (p["file"], str(p["row"])) == (name, n) and e["record_id"] == sid, sid + ": the cited row is missing")
        require(r["id"].removesuffix(".00") == p["ita_record_id"] and f"ITA record id {p['ita_record_id']};" in e["source_ref"], sid + ": record number")
        year = r["year_filing_for"].removesuffix(".00")
        require(year == str(p["filing_year"]) and e["observed_date"] == year + "-12-31", sid + ": filing year")
        quote = f"quote: {r['establishment_name']}, {r['street_address']}, {r['city']}, {r['state']} {r['zip_code']}"
        require(e["claim_detail"].endswith(quote), sid + ": the quote is not the raw row")
        require(r["state"].upper() == sites[sid]["state"], sid + ": another state")
        value, hours = float(r["annual_average_employees"].replace(",", "")), float((r["total_hours_worked"] or "0").replace(",", ""))
        require(band(int(value)) == p["band"], f"{sid}: {band(int(value))} in the raw row, {p['band']} in the packet")
        require(f"employee_band_site={p['band']}; {T.FAMILY}, filing year {year}; " in e["claim_detail"], sid + ": band or year missing from the claim")
        require(not hours or 1000 <= hours / int(value) <= 3500, sid + ": hours do not fit the headcount")
        top = {"1": 19, "21": 99, "2": 249, "22": 249}.get(r["size"].strip().removesuffix(".00"), value)
        require(value <= top, sid + ": headcount above the filing's size class")
        require(sites[sid]["employee_band_site"] in ("", "unknown"), sid + ": the size was not blank")


def plants(packet, evidence, raw, sites):
    p, e, key = packet[0], evidence[0], (packet[0]["file"], int(packet[0]["row"]))
    swap = lambda rows, new: [new, *rows[1:]]
    row = lambda **new: {**raw, key: raw[key] | new}
    for label, args in (
            ("in the raw row", (swap(packet, p | {"band": "5000+"}), evidence, raw, sites)),
            ("the quote is not", (packet, swap(evidence, e | {"claim_detail": e["claim_detail"].replace("quote: ", "quote: Other ")}), raw, sites)),
            (": filing year", (swap(packet, p | {"filing_year": "2015"}), evidence, raw, sites)),
            ("missing from the claim", (packet, swap(evidence, e | {"claim_detail": e["claim_detail"].replace("filing year", "year")}), raw, sites)),
            ("cited row is missing", (packet, evidence, {k: v for k, v in raw.items() if k != key}, sites)),
            ("hours do not fit", (packet, evidence, row(total_hours_worked="99999999"), sites)),
            ("above the filing's size class", (packet, evidence, row(size="1"), sites)),
            ("was not blank", (packet, evidence, raw, sites | {p["site_id"]: sites[p["site_id"]] | {"employee_band_site": "10-49"}}))):
        try:
            verify(*args)
        except SystemExit as stop:
            require(label in str(stop), f"planted error refused for another reason: {stop}")
        else:
            raise SystemExit("FAIL a planted error passed: " + label)
    # what the first two reviews found: each of these must hold a size back, and an agreeing or older source must not
    seen, late = [("2025-01-02", 40)], [(2025, 40)]
    require(T.contradicted("S", 2024, 120, seen, []) == "newer_inspection_in_another_band", "a newer inspection was ignored")
    require(T.contradicted("S", 2025, 120, [("2024-10-15", 85)], []) == "", "a close older inspection held a size")
    require(T.contradicted("S", 2025, 151, [("2024-10-15", 85)], []) == "recent_inspection_in_another_band", "a company total passed")
    require(T.contradicted("S", 2024, 120, [], late) == "company_filed_later_in_another_band", "a later filing was ignored")
    require(T.contradicted("S", 2025, 120, [("2016-01-02", 40)], late) == "", "an older source blocked a newer filing")
    site = dict(site_id="S", state="AR", city="Jonesboro", zip="72401")
    filed = dict(establishment_name="Crane Composites", company_name="Crane Composites")
    spelled = {place: [("2025-04-16", 40, ["CRANE COMPOSITES INC"])] for place in T.places("AR", "JONESBORO", "72401")}
    require(T.inspected(site, filed, {}, {"S": []}, spelled)[:1] == [("2025-04-16", 40)], "a street spelling hides an inspection")
    with tempfile.TemporaryDirectory() as tmp:
        other = Path(tmp, "f.csv")
        other.write_text("state,city,zip_code,ein,establishment_name,company_name,annual_average_employees,year_filing_for\n"
                         "AR,JONESBORO,72401,12-3456789,Valto,Valto Inc,54,2025\nAR,Jonesboro,72401,,Crane Composites Inc,,75,2024\nAR,Jonesboro,72401,,Other Co,,9,2025\n")
        wanted = {place: [("S", "123456789", {T.M.name_key("Crane Composites")})] for place in T.places("AR", "Jonesboro", "72401")}
        require(T.read_company((other, wanted)) == [("S", 2025, 54), ("S", 2024, 75)], "a later filing by the same company was missed or another company's was taken")


def expected(base, packet, evidence):
    """{path: bytes} after the fills, on the base's own bytes."""
    changes, by_state = {}, defaultdict(list)
    for p, e in zip(packet, evidence):
        changes[p["site_id"]] = p["band"], f"BAND-SOURCE: employee_band_site={p['band']} from {T.FAMILY}, {p['filing_year']}-12-31 (government_filing)."
        by_state[p["state"]].append(e)
    out = {}
    for path in git("ls-tree", "--name-only", base, "data/").decode().split():
        if not re.fullmatch(r"data/(evidence_)?sites_[A-Z]+\.csv", path):
            continue
        old = git("show", f"{base}:{path}")
        if "evidence" in path:
            add = by_state.pop(path[-6:-4], [])
            if add:
                out[path] = old + (b"" if old.endswith(b"\n") else b"\n") + csv_bytes(add, old, header=False)
            continue
        rows = table(old)
        require(csv_bytes(rows, old) == old, path + ": does not survive a read and write")
        for r in rows:
            if r["site_id"] in changes:
                size, note = changes.pop(r["site_id"])
                r.update(employee_band_site=size, notes=" ".join(filter(None, [r["notes"], note])))
        new = csv_bytes(rows, old)
        if new != old:
            out[path] = new
    require(not changes and not by_state, "a fill has no row to land on")
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--base", required=True)
    ap.add_argument("--store", type=Path, required=True)
    ap.add_argument("--write", action="store_true", help="write the packet and the data instead of comparing them")
    a = ap.parse_args()
    with tempfile.TemporaryDirectory() as tmp:
        subprocess.run(["tar", "-x", "-C", tmp], input=git("archive", a.base, "data"), check=True)
        out = T.HERE if a.write else Path(tmp, "out")
        subprocess.run([sys.executable, "-B", T.HERE / "build.py", "--store", a.store, "--data", Path(tmp, "data"), "--out", out, "--first",
                        str(1 + max(int(i[4:]) for i in {r["evidence_id"] for f in Path(tmp, "data").glob("evidence_*.csv") for r in csv.DictReader(f.open(newline=""))}
                            | reserved_ids(str(T.ROOT / "tasks"))["EVD"]))], check=True, stdout=subprocess.DEVNULL)
        for name in FILES:
            require((out / name).read_bytes() == (T.HERE / name).read_bytes(), name + " differs from a full rebuild")
        sites = {r["site_id"]: r for f in Path(tmp, "data").glob("sites_*.csv") for r in csv.DictReader(f.open(newline="", encoding="utf-8"))}
    packet, evidence = (table((T.HERE / n).read_bytes()) for n in FILES[:2])
    raw = raw_rows(a.store, evidence)
    verify(packet, evidence, raw, sites)
    plants(packet, evidence, raw, sites)
    files = expected(a.base, packet, evidence)
    if a.write:
        for path, new in files.items():
            (T.ROOT / path).write_bytes(new)
    touched = set(git("diff", "--name-only", a.base, "--", "data/").decode().split()) | set(git("ls-files", "--others", "--", "data/").decode().split())
    require(touched == set(files), f"data files differ from the replay's list: {sorted(touched ^ set(files))[:5]}")
    for path, want in files.items():
        require((T.ROOT / path).read_bytes() == want, path + ": differs from the replay")
    print(f"PASS {len(packet)} plant sizes, {len(raw)} raw rows read again, {len(files)} data files, 8 planted errors refused and 7 newer-source cases tested; "
          f"packet sha256 {hashlib.sha256((T.HERE / 'packet.csv').read_bytes()).hexdigest()[:12]}")


if __name__ == "__main__":
    main()
