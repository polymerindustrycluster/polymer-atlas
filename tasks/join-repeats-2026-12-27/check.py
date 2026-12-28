#!/usr/bin/env python3
"""Check the 18 joined company records at HEAD.

  check.py --base REF --store DIR

Reads OSHA's files again and writes packet.csv anew, builds the change from the base commit and compares every file in data/ byte for byte, then
plants errors and must refuse each one. DIR holds the three Form 300A files named in INPUTS.sha256."""
import argparse, csv, hashlib, io, subprocess, sys, tarfile, tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(HERE))
import build as B  # noqa: E402


def require(ok, why):
    if not ok:
        sys.exit("FAIL " + why)


def tree(ref, folder):
    """data/ and scripts/ of a commit, in a scratch folder."""
    raw = subprocess.run(["git", "archive", ref, "data", "scripts"], cwd=ROOT, check=True, capture_output=True).stdout
    tarfile.open(fileobj=io.BytesIO(raw)).extractall(folder, filter="data")
    return Path(folder) / "data"


def files(data):
    return {str(p.relative_to(data)): p.read_bytes() for p in data.rglob("*") if p.is_file()}


def differences(built, head):
    return sorted(n for n in built.keys() | head.keys() if built.get(n) != head.get(n))


def facts(base, head, rows):
    """What the join may and may not do, read from the finished tables without the builder."""
    was, now = ({s: B.shards(d, s) for s in ("organizations", "sites")} for d in (base, head))
    for s in was:
        require(was[s].keys() == now[s].keys(), f"{s}: a record was added or lost")
        require(all(was[s][i][0].name == now[s][i][0].name for i in was[s]), f"{s}: a record changed its shard")
    pairs = {r["retired"]: r for r in rows}
    require(len(pairs) == len(rows) == len(B.PAIRS), "packet.csv does not hold each pair once")
    kept = {r["survivor"] for r in rows}
    require({(i, r["retired_name"], r["survivor_name"]) for i, r in pairs.items()} == {(r["id"], r["name"], r["compared_with"]) for r in B.table(HERE / "readings.csv") if r["answer"] == "SAME" and r["id"] not in B.WITHDRAWN}, "the pairs are not the ones that the second reader called one company")
    require(not kept & pairs.keys(), "a record is joined to a record that is itself retired")
    tier1 = {"tier1_qualifier", "tier1_qualifier_basis"}
    for i, (_, r) in now["organizations"].items():
        changed = {k for k, v in r.items() if v != was["organizations"][i][1][k]}
        if i in pairs:
            require(changed <= {"status", "status_date", "successor_org_id", "last_verified", "sources", "notes"} and r["status"] == "merged" and r["successor_org_id"] == pairs[i]["survivor"], i + ": not joined as the packet says")
            require(pairs[i]["record_id"] in r["sources"], i + ": the filing is not among its sources")
        else:
            require(changed <= ({"notes"} | tier1 if i in kept else tier1), f"{i}: changed {sorted(changed)}")   # derive_tier1.py alone writes these two columns
    moved = {r["site_id"]: r for r in rows}
    for i, (_, r) in now["sites"].items():
        changed = {k for k, v in r.items() if v != was["sites"][i][1][k]}
        require(changed == {"org_id", "last_verified", "notes"} and r["org_id"] == moved[i]["survivor"] if i in moved else not changed, f"{i}: changed {sorted(changed)}")
    require(not [i for i, (_, r) in now["sites"].items() if r["org_id"] in pairs], "a plant still sits under a retired record")
    for name in ("registry_links.csv", "site_capabilities.csv"):   # the same rows, with only the company of a moved plant changed
        old, new = B.table(base / name), B.table(head / name)
        for r in old:
            if r["site_id"] in moved:
                require(r["org_id"] == moved[r["site_id"]]["retired"], f"{name}: a third company holds a row of {r['site_id']}")
                r["org_id"] = moved[r["site_id"]]["survivor"]
        require(old == new, name + ": something else changed")
    old, new = B.table(base / "relationships.csv"), B.table(head / "relationships.csv")
    require(new[:len(old)] == old and {(r["from_org_id"], r["relationship_type"], r["to_org_id"]) for r in new[len(old):]} == {(i, "merged_into", r["survivor"]) for i, r in pairs.items()}
            and len(new) == len(old) + len(pairs), "relationships.csv: not one new edge for each pair")


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--base", required=True)
    ap.add_argument("--store", type=Path, required=True)
    a = ap.parse_args()
    require(not subprocess.run(["git", "status", "--porcelain"], cwd=ROOT, check=True, capture_output=True).stdout, "the working tree is not clean, and this check reads HEAD")
    changed = subprocess.run(["git", "diff", "--name-only", a.base + "...HEAD"], cwd=ROOT, check=True, capture_output=True, text=True).stdout.split()
    require(not [p for p in changed if p.startswith("scripts/")], "scripts/ differs from the base, so the rebuild would use other rules")
    require({Path(line.split("  ")[1]).name for line in (HERE / "INPUTS.sha256").read_text().splitlines()} == set(B.FILES), "INPUTS.sha256 does not name OSHA's three files")
    for line in (HERE / "INPUTS.sha256").read_text().splitlines():
        digest, path = line.split("  ")
        require(hashlib.sha256((a.store / Path(path).name).read_bytes()).hexdigest() == digest, path + ": not the file that was read")
    with tempfile.TemporaryDirectory() as t:
        base, head = tree(a.base, t + "/base"), tree("HEAD", t + "/head")
        rows = B.packet(a.store, base)
        require(rows == B.table(HERE / "packet.csv"), "packet.csv is not what OSHA's files give")
        facts(base, head, rows)
        built = tree(a.base, t + "/built")
        edges, moved = B.apply(built, rows)
        require(len(edges) == len(rows), "not every pair was joined")
        require(sorted(moved, key=lambda r: r["key"]) == B.table(HERE / "REMOVALS.csv"), "REMOVALS.csv differs")
        subprocess.run([sys.executable, "-B", str(ROOT / "scripts/derive_tier1.py"), "--data-dir", str(built), "--write", "--refresh-basis"], check=True, capture_output=True)
        want = files(built)
        require(not differences(want, files(head)), f"data/ differs from the rebuild: {differences(want, files(head))}")
        require(B.apply(built, rows) == ([], []) and files(built) == want, "a second run changes something")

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
            """The finished tables with one row changed or dropped."""
            with tempfile.TemporaryDirectory() as d:
                data = Path(d) / "data"
                data.mkdir()
                for n, raw in files(head).items():
                    (data / n).parent.mkdir(parents=True, exist_ok=True)
                    (data / n).write_bytes(raw)
                body = B.table(data / name)
                header = list(body[0])
                B.write(data / name, header, [r for r in (change(dict(r)) for r in body) if r])
                facts(base, data, rows)

        refuse("the second reader called one company", lambda: facts(base, head, [r | {"retired": "ORG-002474"} if r is rows[-1] else r for r in rows]))
        refuse("the second reader called one company", lambda: facts(base, head, [r | {"survivor": "ORG-000003", "survivor_name": "The Goodyear Tire & Rubber Company"} if r is rows[-1] else r for r in rows]))
        lost = files(head)
        lost.pop("ipeds/raw_ipeds_national.json")
        require(differences(want, lost) == ["ipeds/raw_ipeds_national.json"], "planted error passed: a file lost from a folder inside data/")
        planted += 1
        first = rows[0]
        shard, site_shard = (B.shards(head, s)[i][0].name for s, i in (("organizations", first["retired"]), ("sites", first["site_id"])))
        on = lambda key, i, **new: lambda r: r | new if r[key] == i else r
        refuse("a record was added or lost", lambda: damaged(shard, lambda r: None if r["org_id"] == first["retired"] else r))
        refuse("not joined as the packet says", lambda: damaged(shard, on("org_id", first["retired"], successor_org_id="ORG-000003")))
        refuse("not joined as the packet says", lambda: damaged(shard, on("org_id", first["retired"], legal_name="Another Name")))
        refuse("the filing is not among its sources", lambda: damaged(shard, on("org_id", first["retired"], sources="a plant list")))
        refuse("changed", lambda: damaged(site_shard, on("site_id", first["site_id"], org_id=first["retired"])))
        other = next(i for i, (p, _) in B.shards(head, "sites").items() if p.name == site_shard and i not in {r["site_id"] for r in rows})
        refuse(other + ": changed", lambda: damaged(site_shard, on("site_id", other, street_address="1 Main St")))
        refuse("registry_links.csv: something else changed", lambda: damaged("registry_links.csv", on("site_id", "SITE-002345", org_id="ORG-000003")))
        refuse("not one new edge for each pair", lambda: damaged("relationships.csv", on("from_org_id", first["retired"], to_org_id="ORG-000003")))
        for old, new in ((first["retired"], "ORG-000003"), ("ORG-006235", "ORG-001408")):   # a pair that no filing supports
            keep = B.PAIRS[old]
            B.PAIRS[old] = new
            refuse("no filing at", lambda: B.packet(a.store, base))
            B.PAIRS[old] = keep
    print(f"PASS {len(rows)} records joined, each on an OSHA filing read again; data/ rebuilt byte for byte; {planted} planted errors refused")


if __name__ == "__main__":
    main()
