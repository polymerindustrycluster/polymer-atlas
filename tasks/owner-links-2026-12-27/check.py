#!/usr/bin/env python3
"""Check the nine owner links at HEAD.

  check.py --base REF --lists DIR

Reads the five saved SEC lists again, builds the change from the base commit and compares every file in data/ byte for byte, reads the finished
tables without the builder, then plants errors and must refuse each one. DIR holds the lists named in INPUTS.sha256."""
import argparse, hashlib, io, subprocess, sys, tarfile, tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(HERE))
import build as B  # noqa: E402

FILLED = {"parent_org_id", "ultimate_parent_name"}


def require(ok, why):
    if not ok:
        sys.exit("FAIL " + why)


def tree(ref, folder):
    raw = subprocess.run(["git", "archive", ref, "data"], cwd=ROOT, check=True, capture_output=True).stdout
    tarfile.open(fileobj=io.BytesIO(raw)).extractall(folder, filter="data")
    return Path(folder) / "data"


def files(data):
    return {str(p.relative_to(data)): p.read_bytes() for p in data.rglob("*") if p.is_file()}


def added(base, head, name):
    """The rows that a table gained; every row it had must still be there, in the same order."""
    old, new = B.table(base / name), B.table(head / name)
    have = {tuple(r.values()) for r in old}
    gained = [r for r in new if tuple(r.values()) not in have]
    require([r for r in new if tuple(r.values()) in have] == old, name + ": a row that was there changed or went")
    return gained


def facts(base, head, rows):
    """What the links may and may not change, read from the finished tables."""
    was, now = B.orgs(base), B.orgs(head)
    want = {r["org_id"]: r for r in rows}
    require(was.keys() == now.keys() and all(was[i][0].name == now[i][0].name for i in was), "a company record was added, lost or moved")
    for i, (_, r) in now.items():
        changed = {k for k, v in r.items() if v != was[i][1][k]}
        if i not in want:
            require(not changed, f"{i}: changed {sorted(changed)}")
            continue
        owner = now[want[i]["owner_id"]][1]
        require(changed <= FILLED and r["parent_org_id"] == owner["org_id"] and not was[i][1]["parent_org_id"], i + ": not linked as the packet says")
        require(r["ultimate_parent_name"] == (was[i][1]["ultimate_parent_name"] or owner["legal_name"]), i + ": the owner's name is not the one held")
        require(not owner["parent_org_id"], i + ": its owner has an owner")
    evidence = [r for f in sorted(base.glob("evidence_*.csv")) for r in added(base, head, f.name)]
    require(sorted((r["record_id"], r["claim_type"], r["source_ref"], r["claim_detail"]) for r in evidence)
            == sorted((r["org_id"], "parent", r["list_url"], f"parent_org_id {r['owner_id']}; quote: {r['quote']}") for r in rows), "not one evidence row for each link")
    require(sorted((r["from_org_id"], r["relationship_type"], r["to_org_id"]) for r in added(base, head, "relationships.csv"))
            == sorted((r["owner_id"], "parent_of", r["org_id"]) for r in rows), "not one new edge for each link")
    require([(r["evidence_id"], r["archive_ref"].split("/", 5)[5]) for r in added(base, head, "archive_links.csv")]
            == sorted((r["evidence_id"], r["source_ref"]) for r in evidence), "not one archive copy for each evidence row")
    require([(r["org_id"], r["registry"], r["registry_id"]) for r in added(base, head, "registry_links.csv")]
            == [("ORG-002440", "SEC_CIK", "0000007431"), ("ORG-002556", "SEC_CIK", "0001037868")], "not the two SEC numbers")
    proof = {r["record_id"]: r for r in B.table(HERE / "BINDING_PROOF.csv")}
    require(sorted(r["record_id"] for r in B.table(HERE / "BINDING_PROOF.csv")) == sorted(want), "BINDING_PROOF.csv does not hold each company once")
    readings(B.table(HERE / "readings.csv"), rows)
    for r in evidence:
        i = r["record_id"]
        require(proof[i]["evidence_id"] == r["evidence_id"] and proof[i]["claim_sha256"] == B.gate.claim_sha256(r) and proof[i]["capture_sha256"] == want[i]["list_sha256"], i + ": the proof is for another row")
        require(proof[i]["verdict"] == "VERIFIED", i + ": the proof does not say verified")


def readings(read, rows):
    """The second reader read each company's own line once and called it owned."""
    require([(r["org_id"], r["owner_id"], r["line"]) for r in read] == [(r["org_id"], r["owner_id"], r["quote"]) for r in rows], "readings.csv does not hold each line once")
    for r in read:
        require(r["verdict"] == "OWNED" and r["reason"] and r["reader"].startswith("gemini") and r["read_on"], r["org_id"] + ": the second reader did not call it owned, or a part of the reading is blank")


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--base", required=True)
    ap.add_argument("--lists", type=Path, required=True)
    a = ap.parse_args()
    git = lambda *x: subprocess.run(["git", *x], cwd=ROOT, check=True, capture_output=True, text=True).stdout
    require(not git("status", "--porcelain"), "the working tree is not clean, and this check reads HEAD")
    require(not [p for p in git("diff", "--name-only", a.base + "...HEAD").split() if p.startswith("scripts/")], "scripts/ differs from the base")
    inputs = dict(reversed(line.split("  ")) for line in (HERE / "INPUTS.sha256").read_text().splitlines())
    require({Path(p).stem for p in inputs} == set(B.LISTS), "INPUTS.sha256 does not name the four lists")
    for path, digest in inputs.items():
        require(hashlib.sha256((a.lists / Path(path).name).read_bytes()).hexdigest() == digest, path + ": not the list that was read")
    with tempfile.TemporaryDirectory() as t:
        base, head, built = tree(a.base, t + "/base"), tree("HEAD", t + "/head"), tree(a.base, t + "/built")
        rows = B.packet(a.lists)
        require(rows == B.table(HERE / "packet.csv"), "packet.csv is not what the lists give")
        facts(base, head, rows)
        B.apply(built, rows)
        want, got = files(built), files(head)
        require(want == got, f"data/ differs from the rebuild: {sorted(n for n in want.keys() | got.keys() if want.get(n) != got.get(n))}")

        planted = 0

        def refuse(why, act):
            nonlocal planted
            try:
                act()
            except SystemExit as e:
                require(why in str(e), f"planted error {why!r} was refused for another reason: {e}")
                planted += 1
            else:
                sys.exit(f"FAIL planted error passed: {why}")

        def damaged(name, change):
            """The finished tables with one table changed."""
            keep = (head / name).read_bytes()
            body = B.table(head / name)
            B.write(head / name, list(body[0]), [r for r in (change(dict(r)) for r in body) if r])
            try:
                facts(base, head, rows)
            finally:
                (head / name).write_bytes(keep)

        def link(kid, owner, name):
            keep = B.LINKS.get(kid)
            B.LINKS[kid] = (owner, name)
            try:
                return B.packet(a.lists)
            finally:
                B.LINKS.pop(kid) if keep is None else B.LINKS.update({kid: keep})

        first = rows[0]
        shard = B.orgs(head)[first["org_id"]][0].name
        on = lambda key, i, **new: lambda r: r | new if r[key] == i else r
        refuse("0 lines of the list name", lambda: link("ORG-000714", "ORG-000006", "Buckhorn Inc."))   # another owner's list
        refuse("0 lines of the list name", lambda: link("ORG-000714", "ORG-000009", "Buckhorn"))         # only part of the listed name
        refuse("it has an owner already", lambda: B.apply(built, rows))
        refuse("not linked as the packet says", lambda: damaged(shard, on("org_id", first["org_id"], parent_org_id="ORG-000006")))
        refuse("not linked as the packet says", lambda: damaged(shard, on("org_id", first["org_id"], website="https://example.com")))
        refuse("the owner's name is not the one held", lambda: damaged(shard, on("org_id", first["org_id"], ultimate_parent_name="Another Owner")))
        refuse("ORG-000005: changed", lambda: damaged(shard, on("org_id", "ORG-000005", notes="")))
        refuse("added, lost or moved", lambda: damaged(shard, lambda r: None if r["org_id"] == "ORG-000005" else r))
        refuse("not one new edge", lambda: damaged("relationships.csv", lambda r: None if r["to_org_id"] == first["org_id"] and r["relationship_type"] == "parent_of" else r))
        refuse("a row that was there changed or went", lambda: damaged("relationships.csv", on("relationship_id", "REL-000400", to_org_id="ORG-000003")))
        refuse("not the two SEC numbers", lambda: damaged("registry_links.csv", on("registry_id", "0001037868", registry_id="0001037869")))
        refuse("not one archive copy", lambda: damaged("archive_links.csv", lambda r: r | {"archive_ref": r["archive_ref"].replace("mye-ex21", "mye-ex23")}))
        refuse("not one evidence row", lambda: damaged("evidence_" + shard, lambda r: None if r["record_id"] == first["org_id"] and r["claim_type"] == "parent" else r))
        refuse("not one evidence row", lambda: damaged("evidence_" + shard, lambda r: r | {"claim_detail": r["claim_detail"].replace("ORG-000009", "ORG-000006")} if r["record_id"] == first["org_id"] else r))
        read = B.table(HERE / "readings.csv")
        refuse("did not call it owned", lambda: readings([read[0] | {"verdict": "SOLD"}, *read[1:]], rows))
        refuse("a part of the reading is blank", lambda: readings([read[0] | {"reason": ""}, *read[1:]], rows))
        refuse("does not hold each line once", lambda: readings([read[0] | {"line": read[1]["line"]}, *read[1:]], rows))
        refuse("does not hold each line once", lambda: readings([read[0] | {"verdict": "SOLD"}, *read], rows))
        refuse("a note questions its owner", lambda: B.apply(built, [first | {"org_id": "ORG-002390", "owner_id": "ORG-002882"}]))   # Technetics: the plant was sold
        require(files(head) == got, "a planted error stayed in the tables")
    print(f"PASS {len(rows)} links, each on a line of the owner's list read again; data/ rebuilt byte for byte; {planted} planted errors refused")


if __name__ == "__main__":
    main()
