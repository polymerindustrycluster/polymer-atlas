"""Replay only the frozen A2 files. Never print directory values."""
from collections import Counter, defaultdict
import csv
import hashlib
import io
import json
from pathlib import Path
import runpy
import sys
from tempfile import TemporaryDirectory
from types import SimpleNamespace

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
b = SimpleNamespace(**runpy.run_path(str(HERE.parent / "band-fill-directory-2026-12-06/build.py")))
from atlas import reserved_ids

g = b.g
BASE = "f7637fa51d144055e341125a55cbbb559524bf83"
DAY = "2026-12-06"
PATH = "raw/data-axle/2026-12-06-address-search"
FRAME = "b9ddd1e840aeba087470ded3798d4a8e9da83c205ce8ed0849e89d878467ab32"
PAIRS = "a6c259e4e1bcb4c1e2cf184f9aa28097d1c08fa20c21453f2cdba55fd4568cf5"
SITES = (218, 1791, 465, 4436, 28, 438, 479, 303, 1506, 2963, 1839, 3406, 485,
         566, 1682, 436, 1561, 1522, 12, 1945, 128, 75, 574, 648, 1579)
TARGETS = {"SITE-000303": "B08.csv", "SITE-000012": "B19.csv"}
PRIOR = HERE.parent / "pic18-size-review-2026-12-11"
LABEL = "codex " + HERE.name


def require(ok, reason):
    if not ok:
        raise SystemExit(reason)


def rejects(test, message):
    try:
        test()
    except SystemExit as error:
        require(str(error) == message, "wrong rejection")
    else:
        raise SystemExit("missed defect: " + message)


def controls(idx, ev):
    for field, bad in (("name", "Unheld Alias LLC"), ("street", " Suite 999"), ("zip", "00000")):
        quote = ev["claim_detail"]
        form = g.DIRECTORY_DETAIL.fullmatch(quote)
        a, z = form.span(field)
        change = quote[:z] + bad if field == "street" else quote[:a] + bad
        trial = dict(ev, claim_detail=change + quote[z:])
        require(g.judge(trial, idx, final=True)[0] != "PASS", "identity defect passed")
    other = dict(ev, record_id="SITE-000385")
    require(g.directory_result(ev, idx, idx, [ev, other])[1] == "directory_locator_cited_for_another_record",
            "duplicate locator passed")
    require(b.band_of_range("9 to 10") is None and b.band_of_range("10 to 49") == "10-49",
            "range boundary")
    rejects(lambda: rows(b"a,a\n1,2\n"), "invalid header")
    rejects(lambda: rows(b"a,b\n1\n"), "invalid row")


def sha(blob):
    return hashlib.sha256(blob).hexdigest()


def rows(blob):
    reader = csv.reader(io.StringIO(blob.decode("utf-8-sig"), newline=""), strict=True)
    keys = next(reader, [])
    require(keys and all(k.strip() for k in keys) and len(keys) == len(set(keys)), "invalid header")
    result = []
    for r in reader:
        require(len(r) == len(keys), "invalid row")
        result.append(dict(zip(keys, r)))
    return result


def exports(idx):
    folder = b.STORE / PATH
    with (b.STORE / "INDEX.csv").open(encoding="utf-8-sig", newline="") as f:
        entry, = [r for r in csv.DictReader(f) if r["source"] == "data-axle" and r["snapshot"] == folder.name]
    require(entry["handling"].startswith("LICENSED") and entry["files"] == "25", "store classification changed")
    inputs = (HERE / "INPUTS.sha256").read_bytes()
    *data, priority = inputs.split(b"\n", 25)
    require(sha(b"\n".join(data) + b"\n") == "dee666725bdc37ec5cfa8dd07c0289179606fbd153a6f554d1102dbe5e602696"
            and priority == (PRIOR / "INPUTS.sha256").read_bytes(), "input list changed")
    blobs = {}
    for line in data:
        digest, path = line.decode().split("  ")
        blob = (b.STORE / path).read_bytes()
        require(sha(blob) == digest, "changed A2 input")
        blobs[Path(path).name] = blob
    require(set(blobs) == {p.name for p in folder.iterdir()}, "A2 file set changed")
    failed, = rows(blobs.pop("ROUTE_FAILURES.csv"))
    require((failed["unit"], failed["page_count"], failed["file"]) == ("B14", "-1", ""), "route failure")
    lookups = rows(blobs.pop("LOOKUPS.csv"))
    seals = blobs.pop("SHA256SUMS").decode().splitlines()
    blobs.pop("README.md")
    require(sorted(seals) == sorted(f"{sha(v)}  {k}" for k, v in blobs.items()), "download seals")
    frame = io.StringIO(newline="")
    writer = csv.writer(frame)
    writer.writerow(["unit", "site_id", "org_id", "city", "zip5", "street_number"])
    records, outcomes = {}, Counter()
    for i, (n, log) in enumerate(zip(SITES, lookups, strict=True), 1):
        unit, sid = f"B{i:02}", f"SITE-{n:06}"
        s = idx.sites[sid]
        z, number = g.record_zip5(s["zip"]), s["street_address"].split()[0]
        writer.writerow([unit, sid, s["org_id"], s["city"], z, number])
        require(s["state"] == "OH" and not s["employee_band_site"] and log["unit"] == unit
                and log["query"] == "addr" and log["pulled_at"].startswith(DAY), "lookup or site changed")
        count, file = int(log["page_count"]), log["file"]
        if count == 0 or count > 25:
            require(not file, "unexpected export")
            outcomes["zero" if not count else "broad"] += 1
            continue
        require(file == unit + ".csv", "wrong unit")
        batch = rows(blobs.pop(file))
        require(len(batch) == count and all(len(r) == 30 for r in batch), "export yield")
        require(any(g.record_zip5(r["ZIP Code"]) == z and r["Address"].split()[:1] == [number]
                    for r in batch), "unreached address")
        for j, r in enumerate(batch, 1):
            records[file, j] = (sid, r)
    require(sha(frame.getvalue().encode()) == FRAME and len(lookups) == len(set(SITES)) == 25, "draw changed")
    require(not blobs and outcomes == {"zero": 3, "broad": 1} and len(records) == 82, "incomplete A2 replay")
    return records


def candidates(records, idx, history, pilot):
    # Pilot A2 used each unit's own site and tried Legal Name second. Only Company Name may fill.
    blanks = defaultdict(list)
    for sid, site in idx.sites.items():
        if site["state"] == "OH" and not site["employee_band_site"].strip():
            blanks[g.record_zip5(site["zip"])].append(sid)
    pending = []
    for (file, n), (unit_site, r) in records.items():
        z = g.record_zip5(r["ZIP Code"])
        for sid in blanks.get(z, []) if z else []:
            s = idx.sites[sid]
            if (pilot and unit_site != sid) or g.fold(s["city"]) != g.fold(r["City"]):
                continue
            held = g.directory_names(idx, s["org_id"])
            name = r["Company Name"]
            if pilot and g.fold(name) not in held and g.fold(r["Legal Name"]) in held:
                name = r["Legal Name"]
            if g.fold(name) not in held and g.fold(r["Address"]) != g.fold(s["street_address"]):
                continue
            band = b.band_of_range(r["Location Employee Size Range"])
            require(band, "missing or cross-band range")
            note = b.claim_detail(band, name, r["Address"], r["City"], z)
            ref = f"{g.DIRECTORY_REF_PREFIX}{DAY}; {PATH}/{file} row {n})"
            tier = "supports_U" if s["verification_tier"] == "U" else "supports_C"
            ev = dict(zip(g.EVIDENCE_HEADER, (f"EVD-CAND{len(pending)}", "sites", sid, "size_band",
                          note, "directory", ref, DAY, tier, LABEL, "", ""), strict=True))
            pending.append(((sid, file, n), ev))
    all_evs = history + [ev for _, ev in pending]
    results, passed = {}, []
    for key, ev in pending:
        verdict, reason, _ = g.judge(ev, idx)
        if reason == "directory_needs_base":
            verdict, reason = g.directory_result(ev, idx, idx, all_evs)
        require(key not in results, "duplicate candidate")
        results[key] = (verdict, reason)
        if verdict == "PASS":
            passed.append(ev)
    return results, passed


def precedence(idx, history):
    review = runpy.run_path(str(PRIOR / "check.py"))
    key = review["M"].street_key
    streets = {key(idx.sites[sid]["street_address"]) for sid in TARGETS}
    owners = {idx.sites[sid]["org_id"] for sid in TARGETS}
    require(len(owners) == len(streets) == 2 and
            {sid for sid, s in idx.sites.items() if key(s["street_address"]) in streets} == TARGETS.keys(),
            "shared street")
    require(not any(e["claim_type"] == "size_band" and e["record_id"] in (owners | TARGETS.keys())
                    for e in history), "prior size evidence")
    loans = review["inputs"](b.STORE)
    require(all(key(r["BorrowerAddress"]) not in streets for r in loans.values()), "PPP at street")
    with TemporaryDirectory() as temp:
        review["old"]["extract"](b.STORE, Path(temp))
        for file, field in (("ita", "street_address"), ("insp", "site_address")):
            with (Path(temp) / (file + "_oh.csv")).open(newline="") as f:
                reader = csv.reader(f, strict=True)
                header = next(reader)
                require(header.count(field) == 1, "ambiguous address column")
                pos = header.index(field)
                require(all(len(row) == len(header) and key(row[pos]) not in streets for row in reader),
                        "OSHA at street or incomplete row")


def replay():
    require(__debug__, "run without optimization")
    idx, history = g.Index.load(BASE), g.rows(BASE, "evidence_*.csv")
    used = {e["evidence_id"] for e in history} | {r["evidence_id"] for r in g.rows(BASE, "archive_links.csv")}
    used |= reserved_ids(ROOT / "tasks")["EVD"] | {"EVD-483434"}
    require(max(used, key=lambda k: int(k[4:])) == "EVD-483439", "ID allocation changed")
    records = exports(idx)
    pilot, earlier = candidates(records, idx, history, True)
    current, admitted = candidates(records, idx, history, False)
    require(len(pilot) == 12 and sha(json.dumps(sorted(k + v for k, v in pilot.items())).encode()) == PAIRS,
            "pilot dispositions changed")
    require(pilot.keys() - current.keys() == {("SITE-001561", "B17.csv", 2)}
            and current.keys() - pilot.keys() == {("SITE-000385", "B04.csv", n) for n in (1, 2)}
            and all(current[k] == pilot[k] for k in current.keys() & pilot.keys()), "candidate drift")
    require(len(earlier) == len(admitted) == 2 and len(current) == 13, "changed yield")
    require(Counter(current.values()) == {("FAIL", "name_not_held"): 7, ("FAIL", "street_differs"): 2,
            ("HELD", "held_for_reading:passes_on_two_records"): 2, ("PASS", "directory_band_bound"): 2},
            "current dispositions changed")
    fills, claims = [], []
    for i, (sid, file) in enumerate(TARGETS.items()):
        s = idx.sites[sid]
        require(s["operating_status"] == "active" and s["county"] in b.PIC18 and s["verification_tier"] == "C"
                and not idx.orgs[s["org_id"]]["employee_band_ohio"], "wrong site or owner")
        site, raw = records[file, 1]
        require(site == sid and raw["State"] == "OH" and
                sum(g.street_spelling(r["Address"]) == g.street_spelling(s["street_address"])
                    for _, r in records.values()) == 1, "wrong premises or competitor")
        ev = admitted[i]
        eid = ev["evidence_id"] = f"EVD-{483440 + i}"
        band = b.band_of_range(raw["Location Employee Size Range"])
        require(ev == dict(earlier[i], evidence_id=eid) and ev["record_id"] == sid
                and ev["source_ref"] == f"{g.DIRECTORY_REF_PREFIX}{DAY}; {PATH}/{file} row 1)"
                and ev["claim_detail"] == b.claim_detail(band, raw["Company Name"], raw["Address"],
                                                       raw["City"], raw["ZIP Code"])
                and g.directory_values_held(ev, s, idx), "witness mismatch")
        controls(idx, ev)
        fills.append(dict(site_id=sid, band=band, snapshot=DAY))
        claims.append(["sites", sid, "employee_band_site", "corrected", eid])
    precedence(idx, history)
    sites, prior, _ = b.patched(ROOT, BASE, fills)
    evidence = prior + b.serialize([], [[e[k] for k in g.EVIDENCE_HEADER] for e in admitted])
    return {b.SITE_SHARD: sites.encode(), b.EVIDENCE_SHARD: evidence.encode(),
            str(HERE.relative_to(ROOT) / "CLAIMS_CHECKED.csv"): b.serialize(
                ["table", "record_id", "field", "verdict", "evidence_id"], claims).encode()}


def git(*args):
    return b.git_bytes(ROOT, *args)


def check():
    require(not git("status", "--porcelain", "-z", "--untracked-files=all"), "dirty checkout")
    require(git("merge-base", BASE, "HEAD").decode().strip() == BASE, "wrong base")
    queue = "tasks/QUEUE.md"
    task = str(HERE.relative_to(ROOT)) + "/"
    docs = {"README.md": "ff60ea1e44fa9653d24cdd11fa585e7b0b55956fb718858d26a85b88739f8013", "AUDIT.md": "69b874940773d4529999c279d33371ac10528a17298d4245c89e0911ee758c58"}
    expected = {b.SITE_SHARD, b.EVIDENCE_SHARD, queue} | {
        task + f for f in (*docs, "INPUTS.sha256", "CLAIMS_CHECKED.csv", "check.py")}
    changed = git("diff", "--name-only", "--no-renames", "-z", BASE, "HEAD")
    require(set(changed.decode().removesuffix("\0").split("\0")) == expected, "unexpected tree delta")
    for path in expected:
        require(git("ls-tree", "-z", "HEAD", "--", path).startswith(b"100644 blob ")
                and git("show", "HEAD:" + path) == (ROOT / path).read_bytes(), "missing or changed blob")
    for name, digest in docs.items():
        require(sha(git("show", "HEAD:" + task + name)) == digest, "journal or audit changed")
    require(sha(git("show", "HEAD:" + queue)) == "ecef5cab147e91eb05f09b2eb09e0258983cdaa8b6997ba148df18537290d3f3", "unexpected queue edit")
    for path, expected_bytes in replay().items():
        require(git("show", "HEAD:" + path) == expected_bytes, "unexpected delta: " + path)
    print("PASS: 25 searches, 21 files, 82 rows, 12 pilot pairs, 13 current pairs, 2 exact fills.")
    print("Two site bands and notes, two evidence rows, no other data change. Negative controls passed.")


if __name__ == "__main__":
    check()
