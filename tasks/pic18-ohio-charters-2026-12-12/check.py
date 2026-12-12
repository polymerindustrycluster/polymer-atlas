"""Read-only replay of the December 12 Ohio charter pass. Run at its clean Git head."""
import argparse
import csv
import hashlib
import io
import re
import subprocess
import sys
import zipfile
from collections import Counter, defaultdict
from pathlib import Path

if not __debug__:
    raise SystemExit("Run without -O")

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from regions import PIC18

BASE = "54be4731c27eca6274dbc36a404c444f70aede75"
TABLE = "data/registry_links.csv"
CHARTER = "OHIO_SOS_CHARTER"
# IDs only, sorted and joined by LF. Keep the finite screen separate from the reading.
SCREEN = "b0b324d9556c1bebbd636c7724fec296f16637e10aade56ed7c15e61c533eb4e"
SELECTED = "8f5b54a8daa7ea12c11d7e943c29bd9346a7cd613a24ce88d8d004321d110a74"
PROOF = "org_id registered_name entity_number entity_type as_of session_line results_line report_line".split()


def git(*args):
    return subprocess.check_output(["git", *args], cwd=ROOT)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def records(data):
    reader = csv.DictReader(io.StringIO(data.decode("utf-8-sig"), newline=""), strict=True)
    assert reader.fieldnames and len(set(reader.fieldnames)) == len(reader.fieldnames), "header"
    rows = list(reader)
    assert rows and all(None not in r and None not in r.values() for r in rows), "malformed CSV"
    return rows


def index(rows, key):
    by_id = {r[key]: r for r in rows}
    assert "" not in by_id and len(rows) == len(by_id), "missing or duplicate key"
    return by_id


def inputs(bundle):
    manifest = (HERE / "INPUTS.sha256").read_bytes()
    assert digest(manifest) == "be27a3affc590d59d518b6819d0dcac748de0bd176da0dc8e26f851b33f786ae", "input list"
    archive, *members = manifest.decode().splitlines()
    data = bundle.read_bytes()
    assert digest(data) == archive[:64], "bundle checksum"
    files = {}
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        for entry in members:
            sha, path = entry.split("  raw/")
            assert z.namelist().count(path) == 1, "missing or repeated source"
            content = z.read(path)
            assert digest(content) == sha, "member checksum"
            files[Path(path).name] = content
    assert files.pop("SHA256SUMS").decode().splitlines() == [
        digest(data) + "  " + name for name, data in files.items()
    ], "original manifest"
    return files


def sessions(files, results):
    report = files["record.md"].decode().splitlines()
    # Session order in the original manifest. The last two split frame batch 7.
    headings = (18, 24, 30, 37, 46, 52, 58, 64, 70, 83, 121, 142, 160, 173, 198, 216)
    names = [name for name in files if name.startswith("batch")]
    assert len(names) == len(headings), "skipped session"
    seen = defaultdict(list)
    for name, heading in zip(names, headings):
        title = report[heading - 1]
        assert title.startswith("## Batch " + name[5]), "session heading"
        day, = re.findall(r"2026-12-\d\d", title)
        for n, line in enumerate(files[name].decode().splitlines(), 1):
            fields = [s.strip() for s in line.split("|")]
            if name == "batch4-part2.txt":
                fields = fields[0].split(" ", 1) + fields[1:]
            assert len(fields) == 12, "malformed session line"
            if (name, n) == ("batch1-phone.txt", 1):
                assert fields[0] == "—"
                fields[0] = "ORG-000084"
            # Only identity, registration and conflict fields. Never use filing contacts.
            seen[fields[0]].append((fields[:7], fields[10:], day, f"{name}:{n}", heading))
    assert seen.keys() == results.keys(), "session coverage"
    assert {k for k, v in seen.items() if len(v) != 1} == {
        "ORG-000084", "ORG-000132", "ORG-000147", "ORG-000485"
    }, "unexpected repeat"
    for k, readings in seen.items():
        last, history, *_ = readings[-1]
        r = results[k]
        assert last == [k, r["atlas_name"], r["verdict"], r["entity_number"],
                        r["registered_name"], r["entity_type"], r["status"]], "registration mismatch"
        if k == "ORG-000084":  # detail follow-up, outside the screen
            assert len(readings) == 2 and readings[0][0] == last
        else:
            assert history == [r["prior_names"], r["notes"]], "history mismatch"
            if len(readings) > 1:
                first, final = readings
                assert first[0][:3] == [k, last[1], "NOT_FOUND"] and last[2] == "FOUND"
    return seen


def stem(s):
    # Collision alarm only. Never use a stripped title to qualify a registration.
    return re.sub("[^a-z0-9]", "", re.sub(r"\b(the|inc|llc|corp|co)\b", "", s.lower()))


def compatible(form, name, kind):
    if kind.upper() in {"CORPORATION FOR PROFIT", "FOREIGN CORPORATION"}:
        return form in {"corporation", "unknown"} and name.endswith(
            (" INC.", " INC", " INCORPORATED", " CORPORATION", " CO.", " COMPANY"))
    return (kind.upper() in {"DOMESTIC LIMITED LIABILITY COMPANY", "FOREIGN LIMITED LIABILITY COMPANY"}
            and form in {"llc", "unknown"} and name.endswith((" LLC", " LTD.")))


def screen(files, before, owners):
    frame = index(records(files["frame.csv"]), "atlas_org_id")
    results = index(records(files["results.csv"]), "atlas_org_id")
    flags = index(records(files["adjudication-flags.csv"]), "atlas_org_id")
    assert len(frame) == 984 and len(results) == 700 and list(results) == list(frame)[:700]
    assert len(flags) == 73 and flags.keys() <= results.keys()
    assert sum(r["verdict"] == "FOUND" for r in results.values()) == 596
    seen = sessions(files, results)
    held = index([r for r in records(before) if r["registry"] == CHARTER], "org_id")
    old_numbers = {r["registry_id"].lstrip("0") for r in held.values()}
    assert len(held.keys() & frame.keys()) == 35 and len(held) == len(old_numbers) == 54
    assert all(held[k]["registry_id"] == results[k]["entity_number"] for k in held.keys() & frame.keys())
    # Exclude previously documented same-name collisions. No numbers come from this list.
    removals = ROOT / "tasks/lei-link-removals-2026-11-19/REMOVALS.csv"
    prior = {r["key"].split("|")[0] for r in records(removals.read_bytes())}
    pic = defaultdict(list)
    for s in records((ROOT / "data/sites_OH.csv").read_bytes()):
        if (s["state"] == "OH" and s["operating_status"] == "active" and s["county"] in PIC18
                and s["verification_tier"] in ("A", "B", "C")):
            pic[s["org_id"]].append(s["verification_tier"])
    assert len(pic) == 792 and len(pic.keys() & held.keys()) == 33
    names = defaultdict(set)
    related = set()
    for k, o in owners.items():
        for label in [o["legal_name"], *o.get("trade_names", "").split(";")]:
            names[stem(label)].add(k)
        for key in ("parent_org_id", "successor_org_id", "parent_institution_org_id"):
            if o.get(key):
                related.update((k, o[key]))
    numbers = Counter(r["entity_number"].lstrip("0") for r in results.values())
    candidates = {}
    for line, (k, r) in enumerate(results.items(), 2):
        o = owners[k]
        number, name, kind = r["entity_number"], r["registered_name"], r["entity_type"]
        if (k not in pic or not k.startswith("ORG-") or k in held or k in flags or k in prior or k in related
                or o["status"] != "active" or r["verdict"] != "FOUND" or r["status"] != "Active"
                or r["prior_names"] not in ("", "-") or names[stem(name)] != {k}
                or numbers[number.lstrip("0")] != 1 or number.lstrip("0") in old_numbers
                or not (frame[k]["atlas_name"] == r["atlas_name"] == o["legal_name"])
                or name.strip().upper() != o["legal_name"].strip().upper()):
            continue
        assert name == name.upper() and re.fullmatch(r"[A-Z]*[0-9]+", number), "literal number or title"
        assert compatible(o["entity_type"], name, kind), "form"
        (_, _, day, loc, heading), = seen[k]
        candidates[k] = [k, name, number, kind, day, loc, str(line), str(heading)]
    assert len(candidates) == 76 and digest("\n".join(sorted(candidates)).encode()) == SCREEN, "screen"
    assert Counter(min(pic[k]) for k in candidates) == dict(A=23, B=18, C=35)
    return candidates


def append_bytes(proof, candidates):
    ids = [row["org_id"] for row in proof]
    assert len(ids) == 69 and digest("\n".join(ids).encode()) == SELECTED, "reviewed scope"
    out = io.StringIO()
    writer = csv.writer(out, lineterminator="\n")
    for row, k in zip(proof, ids):
        assert list(row) == PROOF and list(row.values()) == candidates[k], "proof fields"
        _, _, number, _, day, loc, _, _ = candidates[k]
        writer.writerow([k, CHARTER, number, "ohio_sos_transcript_exact_legal_name_compatible_form:" + loc, day, ""])
    return out.getvalue().encode()


def delta(before, after, suffix):
    assert after.endswith(suffix) and after[:-len(suffix)] == before, "append or reversal"


def scope(paths):
    packet = {str((HERE / f).relative_to(ROOT)) for f in ("README.md", "INPUTS.sha256", "check.py", "links.csv")}
    assert set(paths) == {TABLE, "DECISIONS.md", "tasks/QUEUE.md"} | packet, "file scope"


def negatives(files, owners, proof, candidates, before, after, suffix, paths):
    def reject(reason, fn, *args):
        try:
            fn(*args)
        except AssertionError as error:
            assert str(error) == reason, "unexpected rejection"
        else:
            raise AssertionError("accepted defect: " + reason)

    a, b, *rest = proof
    x, y = a["entity_number"], b["entity_number"]
    excluded = candidates.keys() - {row["org_id"] for row in proof}
    assert x != y and len(excluded) == 7 and any(candidates[k][2][0].isalpha() for k in excluded)
    reject("proof fields", append_bytes, [dict(a, entity_number=y), dict(b, entity_number=x), *rest], candidates)
    for change in [dict(entity_number=y), dict(entity_number="0" + x), dict(registered_name=b["registered_name"]),
                   dict(entity_type="LLC"), dict(as_of="2026-12-06"), dict(session_line=b["session_line"]),
                   dict(results_line=b["results_line"]), dict(report_line="1")]:
        reject("proof fields", append_bytes, [a | change, b, *rest], candidates)
    for wrong in [proof[1:], [a, a, *rest], [dict(a, org_id=min(excluded)), b, *rest]]:
        reject("reviewed scope", append_bytes, wrong, candidates)
    k = a["org_id"]
    for change in [dict(parent_org_id=b["org_id"]), dict(successor_org_id=b["org_id"]),
                   dict(trade_names=b["registered_name"]), dict(status="closed")]:
        reject("screen", screen, files, before, owners | {k: owners[k] | change})
    reject("form", screen, files, before, owners | {k: owners[k] | {"entity_type": "llc"}})
    source = "batch1-partial.txt"
    reject("skipped session", screen, {f: v for f, v in files.items() if f != source}, before, owners)
    reject("malformed session line", screen, files | {source: b"bad"}, before, owners)
    duplicate = files.copy()
    for path in (source, "results.csv"):
        data = files[path]
        assert data.count(x.encode()) == 1
        duplicate[path] = data.replace(x.encode(), y.encode())
        reject("registration mismatch", screen, files | {path: duplicate[path]}, before, owners)
    reject("screen", screen, duplicate, before, owners)
    first = suffix.splitlines(keepends=True)[0]
    avient = b"ORG-000001,OHIO_SOS_CHARTER,1181191,"
    assert before.count(avient) == 1
    reject("screen", screen, files, before.replace(avient, f"{k},{CHARTER},{x},".encode()), owners)
    for damaged in [after[:-1], after.replace(before.splitlines(keepends=True)[1], b"", 1), after + first,
                    after.replace(b"1181191", b"1181192"), after.replace(first, b""),
                    after.replace(first, first[:-1] + b"SITE-000025\n")]:
        reject("append or reversal", delta, before, damaged, suffix)
    reject("file scope", scope, [*paths, "data/sites_OH.csv"])


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--bundle", required=True, type=Path)
    args = ap.parse_args()
    assert not git("status", "--porcelain"), "use a clean checkout of the pass head"
    git("merge-base", "--is-ancestor", BASE, "HEAD")
    paths = git("diff", "--no-renames", "--name-only", BASE, "HEAD").decode().splitlines()
    scope(paths)
    for path, sha in [("tasks/QUEUE.md", "927aeb228e71d10477852caa6a25886ca24ec66d63e3ad8740af4d7631183a0f"),
                      ("DECISIONS.md", "aa442055d223401182c490de588bd6262af1baa07836476caee1df89e2ffd196")]:
        old, new = git("show", BASE + ":" + path), git("show", "HEAD:" + path)
        assert new.startswith(old) and digest(new[len(old):]) == sha, "unexpected ledger change"
    before, after = git("show", BASE + ":" + TABLE), git("show", "HEAD:" + TABLE)
    assert (ROOT / TABLE).read_bytes() == after
    files = inputs(args.bundle)
    shards = [*(ROOT / "data").glob("organizations_[A-Z]*.csv"), ROOT / "data/ecosystem.csv"]
    owners = index([row for p in shards for row in records(p.read_bytes())], "org_id")
    candidates = screen(files, before, owners)
    proof = records((HERE / "links.csv").read_bytes())
    suffix = append_bytes(proof, candidates)
    delta(before, after, suffix)
    negatives(files, owners, proof, candidates, before, after, suffix, paths)
    print("PASS 16 sessions, 700 results, 76 screened, 69 exact additions, 7 withheld")
    print("Negative controls rejected. Reversed table SHA256", digest(after[:-len(suffix)]))


if __name__ == "__main__":
    main()
