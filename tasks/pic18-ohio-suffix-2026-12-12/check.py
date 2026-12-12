"""Offline replay of the 22 Ohio suffix checks authorized December 12."""
import argparse
import csv
import io
from collections import Counter, defaultdict
from pathlib import Path
import re
import runpy

if not __debug__:
    raise SystemExit("Run without -O")

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
BASE = "3034e2f1a4187ed1298babe516650221fd35f545"
ORIGINAL = HERE.parent / "pic18-ohio-charters-2026-12-12"
previous = runpy.run_path(str(ORIGINAL / "check.py"))
git, records, index = (previous[k] for k in ("git", "records", "index"))
TABLE = previous["TABLE"]
APPROVED = ["ORG-" + s for s in """
000120 000124 000181 000189 000240 000263 000267 000321 000340 000378 000384
000410 000419 000500 000505 000512 000752 000917 001381 001390 001526 001539
""".split()]
HEADER = "org_id legal_name registered_name entity_number entity_type as_of session_line results_line report_line".split()


def suffix(title):
    m = re.fullmatch(r"(.*[^\s,]),? (INC\.?|L\.?L\.?C\.?)", title.strip().upper())
    if m:
        return m[1], m[2].replace(".", "")


def match(a, b):
    return bool(suffix(a)) and suffix(a) == suffix(b)


def collision_key(name):
    return re.sub("[^a-z0-9]", "", name.lower())


def verify(owner, result, flagged, related, labels, numbers, held, old_ids):
    k = owner["org_id"]
    name, title = owner["legal_name"], result["registered_name"]
    number = result["entity_number"]
    assert k == result["atlas_org_id"] and name == result["atlas_name"], "input label"
    assert title == title.upper() and match(name, title) and name.strip().upper() != title.strip(), "literal words"
    assert result["verdict"] == "FOUND" and result["status"] == "Active", "registration"
    assert owner["status"] == "active" and k not in flagged and k not in related, "conflict"
    assert result["prior_names"] in ("", "-"), "prior name"
    assert labels[collision_key(title)] == {k}, "name collision"
    assert re.fullmatch("[A-Z]*[0-9]+", number) and numbers[number.lstrip("0")] == 1, "number"
    assert k not in held and number.lstrip("0") not in old_ids, "held"
    form = "corporation" if suffix(name)[1] == "INC" else "llc"
    kinds = {"corporation": ("CORPORATION FOR PROFIT", "FOREIGN CORPORATION"),
             "llc": ("DOMESTIC LIMITED LIABILITY COMPANY", "FOREIGN LIMITED LIABILITY COMPANY")}
    assert owner["entity_type"] == form and result["entity_type"].upper() in kinds[form], "form"


def screen(files, before, keys):
    frame = index(records(files["frame.csv"]), "atlas_org_id")
    hits = index(records(files["results.csv"]), "atlas_org_id")
    flags = index(records(files["adjudication-flags.csv"]), "atlas_org_id")
    assert len(frame) == 984 and len(hits) == 700 and list(hits) == list(frame)[:700]
    assert len(flags) == 73 and flags.keys() <= hits.keys()
    assert sum(t["verdict"] == "FOUND" for t in hits.values()) == 596
    readings = previous["sessions"](files, hits)
    data = ROOT / "data"
    owners = index([r for p in [*data.glob("organizations_[A-Z]*.csv"), data / "ecosystem.csv"]
                    for r in records(p.read_bytes())], "org_id")
    sites = defaultdict(list)
    for s in records((data / "sites_OH.csv").read_bytes()):
        if (s["county"] in previous["PIC18"] and s["state"] == "OH" and s["operating_status"] == "active"
                and s["verification_tier"] in ("A", "B", "C")):
            sites[s["org_id"]].append(s["verification_tier"])
    links = records(before)
    held = index([r for r in links if r["registry"] == "OHIO_SOS_CHARTER"], "org_id")
    old_ids = {r["registry_id"].lstrip("0") for r in held.values()}
    assert len(links) == 8061 and len(held) == len(old_ids) == 123
    assert len(sites) == 792 and len(sites.keys() & held.keys()) == 102
    assert len(held.keys() & frame.keys()) == 104
    assert all(held[k]["registry_id"] == hits[k]["entity_number"] for k in held.keys() & frame.keys())
    labels, stems = defaultdict(set), defaultdict(set)
    removals = ROOT / "tasks/lei-link-removals-2026-11-19/REMOVALS.csv"
    related = {r["key"].split("|")[0] for r in records(removals.read_bytes())}
    for k, r in owners.items():
        for title in [r["legal_name"], *r.get("trade_names", "").split(";")]:
            labels[collision_key(title)].add(k)
            stems[previous["stem"](title)].add(k)
        for col in ("parent_org_id", "parent_institution_org_id", "successor_org_id"):
            if r.get(col):
                related.update((k, r[col]))
    for k, r in hits.items():
        labels[collision_key(r["registered_name"])].add(k)
    numbers = Counter(r["entity_number"].lstrip("0") for r in hits.values())
    proof = {}
    for k in keys:
        o, t = owners[k], hits[k]
        assert k in sites and frame[k]["atlas_name"] == o["legal_name"], "frame"
        assert stems[previous["stem"](t["registered_name"])] == {k}, "competing title"
        verify(o, t, flags, related, labels, numbers, held, old_ids)
        (_, _, day, loc, heading), = readings[k]
        proof[k] = [k, o["legal_name"], t["registered_name"], t["entity_number"], t["entity_type"],
                    day, loc, str(list(hits).index(k) + 2), str(heading)]
    return proof


def append_bytes(rows, proof, selected):
    assert [r["org_id"] for r in rows] == selected, "selection"
    out = io.StringIO()
    writer = csv.writer(out, lineterminator="\n")
    for r in rows:
        k = r["org_id"]
        assert list(r) == HEADER and list(r.values()) == proof[k], "proof"
        writer.writerow([k, "OHIO_SOS_CHARTER", r["entity_number"],
                         "ohio_sos_transcript_inc_llc_punctuation_only:" + r["session_line"], r["as_of"], ""])
    return out.getvalue().encode()


def reject(reason, fn, *args):
    try:
        fn(*args)
    except AssertionError as e:
        assert str(e) == reason, "unexpected rejection"
    else:
        raise AssertionError("accepted " + reason)


def controls(proof, rows, selected, before, suffix_bytes):
    assert match("A.B. Inc", "A.B., INC.") and match("Intralox, LLC", "INTRALOX L.L.C.")
    for a, b in [("A.B. Inc.", "A. B. INC"), ("ACME Ltd", "ACME, LTD."), ("AB C Inc", "A BC INC"),
                 ("ACME Inc.", "ACME LLC"), ("A B LLC", "A  B, LLC"), ("A Inc.", "B, INC."),
                 ("X,Inc", "X INC."), ("X  LLC", "X LLC"), ("A Co. Inc", "A Co INC."),
                 ("Plastpro 2000 Inc.", "PLASTPRO, INC."), ("A. Inc", "A INC."),
                 ("A Corp", "A CORP."), ("X, LLC", "X L. L. C.")]:
        assert not match(a, b), "title control"
    a, b, *rest = rows
    k, x, y = a["org_id"], a["entity_number"], b["entity_number"]
    reject("proof", append_bytes, [dict(a, entity_number=y), dict(b, entity_number=x), *rest], proof, selected)
    reject("proof", append_bytes, [dict(b, org_id=k), dict(a, org_id=b["org_id"]), *rest], proof, selected)
    for change in [dict(entity_number="0" + x), dict(entity_number=y), dict(registered_name=b["registered_name"]),
                   dict(entity_type=""), dict(as_of=""), dict(session_line=b["session_line"]), dict(results_line=""),
                   dict(report_line="1"), dict(entity_number="12-3"), dict(legal_name=b["legal_name"])]:
        reject("proof", append_bytes, [a | change, b, *rest], proof, selected)
    for bad in [rows[1:], [a, a, *rest], [dict(a, org_id="ORG-000001"), b, *rest]]:
        reject("selection", append_bytes, bad, proof, selected)
    owner = dict(org_id=k, legal_name=a["legal_name"], status="active", entity_type="corporation")
    hit = dict(atlas_org_id=k, atlas_name=a["legal_name"], registered_name=a["registered_name"],
               entity_type=a["entity_type"], entity_number=x, verdict="FOUND", status="Active", prior_names="")
    name = collision_key(a["registered_name"])

    def test(hit=hit, flags=(), relatives=(), names={name: {k}}, numbers={x: 1}, linked=(), old=()):
        verify(owner, hit, flags, relatives, names, numbers, linked, old)

    test()
    reject("form", verify, dict(owner, entity_type="unknown"), hit, (), (), {name: {k}}, {x: 1}, (), ())
    reject("literal words", test, dict(hit, registered_name=b["registered_name"]))
    reject("input label", test, dict(hit, atlas_org_id=b["org_id"]))
    for reason, args in [("conflict", (hit, {k})), ("conflict", (hit, (), {k})),
                         ("name collision", (hit, (), (), {name: {k, b["org_id"]}})),
                         ("prior name", (dict(hit, prior_names="Other"),)),
                         ("registration", (dict(hit, status="Dead"),)), ("form", (dict(hit, entity_type="LLC"),)),
                         ("number", (hit, (), (), {name: {k}}, {x: 2})),
                         ("held", (hit, (), (), {name: {k}}, {x: 1}, {k})),
                         ("held", (hit, (), (), {name: {k}}, {x: 1}, (), {x}))]:
        reject(reason, test, *args)
    original = before + suffix_bytes
    first = suffix_bytes.splitlines(keepends=True)[0]
    for damaged in [before, original[:-1], original + first, original.replace(first, b""),
                    original.replace(first, first[:-1] + b"SITE-000001\n"),
                    original.replace(before.splitlines(keepends=True)[1], b"", 1), original.replace(b"1181191", b"1181192")]:
        reject("append or reversal", previous["delta"], before, damaged, suffix_bytes)


def scope(paths):
    packet = {str((HERE / f).relative_to(ROOT)) for f in ("README.md", "INPUTS.sha256", "check.py", "links.csv")}
    assert set(paths) == {TABLE, "DECISIONS.md", "tasks/QUEUE.md"} | packet, "file scope"


def source_controls(files, before, rows):
    a, b = rows[:2]
    source = a["session_line"].split(":")[0]
    reject("skipped session", screen, {k: v for k, v in files.items() if k != source}, before, APPROVED)
    reject("malformed session line", screen, files | {source: b"bad"}, before, APPROVED)
    x, y = a["entity_number"].encode(), b["entity_number"].encode()
    duplicate = files.copy()
    for path in (source, "results.csv"):
        assert files[path].count(x) == 1
        duplicate[path] = files[path].replace(x, y)
        reject("registration mismatch", screen, files | {path: duplicate[path]}, before, APPROVED)
    reject("number", screen, duplicate, before, APPROVED)
    reject("missing or duplicate key", index, [a, a], "org_id")


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--bundle", required=True, type=Path)
    args = ap.parse_args()
    assert not git("status", "--porcelain"), "use a clean checkout of the pass head"
    git("merge-base", "--is-ancestor", BASE, "HEAD")
    paths = git("diff", "--no-renames", "--name-only", BASE, "HEAD").decode().splitlines()
    scope(paths)
    reject("file scope", scope, [*paths, "data/sites_OH.csv"])
    for path, sha in [("tasks/QUEUE.md", "5f8b6f8926b5167129536b36ba1c0352eb8513a73867f69b19ba0a64e0c5f2e2"),
                      ("DECISIONS.md", "e076467feab24dce7dfcf3730bbdc3b2d58538a6df7a643e752513160e068418")]:
        old, new = git("show", BASE + ":" + path), git("show", "HEAD:" + path)
        assert new.startswith(old) and previous["digest"](new[len(old):]) == sha, "unexpected ledger change"
    before, after = git("show", BASE + ":" + TABLE), git("show", "HEAD:" + TABLE)
    assert (ROOT / TABLE).read_bytes() == after
    assert (HERE / "INPUTS.sha256").read_bytes() == (ORIGINAL / "INPUTS.sha256").read_bytes()
    files = previous["inputs"](args.bundle)
    proof = screen(files, before, APPROVED)
    rows = records((HERE / "links.csv").read_bytes())
    assert len(proof) == len(APPROVED) == 22
    suffix_bytes = append_bytes(rows, proof, APPROVED)
    previous["delta"](before, after, suffix_bytes)
    controls(proof, rows, APPROVED, before, suffix_bytes)
    source_controls(files, before, rows)
    print("PASS 16 sessions, 700 results, 22 punctuation-only links, 8061 prior rows intact")
    print("Negative controls rejected. Reversed table SHA256", previous["digest"](after[:-len(suffix_bytes)]))


if __name__ == "__main__":
    main()
