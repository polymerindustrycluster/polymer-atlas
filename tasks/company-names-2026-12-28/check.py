#!/usr/bin/env python3
"""Check the nine company names at HEAD.

  check.py --base REF --store DIR

Reads the OSHA file and the held evidence rows again, builds the change from the base commit and compares every file in data/ byte for byte, reads the finished tables without the builder,
then plants errors and must refuse each one. DIR is the atlas store."""
import argparse, hashlib, importlib.util, sys, tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(HERE))
import names as N  # noqa: E402
spec = importlib.util.spec_from_file_location("plants_check", ROOT / "tasks/plant-operators-2026-12-28/check.py")
F = importlib.util.module_from_spec(spec)
spec.loader.exec_module(F)  # how the plant batch's check reads a commit's tables
J, B, require, git, files, tree = N.J, N.B, F.require, F.git, F.files, F.tree
RIGHT = {  # stated here again, not read from the builder
    "ORG-002330": "DSM Biomedical, Inc.", "ORG-002342": "Precise Plastics, Inc.", "ORG-002345": "Novares US LLC", "ORG-002607": "Marvel Marking Products LLC", "ORG-002619": "Ultra-Poly Corporation",
    "ORG-002629": "Brentwood Industries, Inc.", "ORG-002709": "Finzer Roller, Inc.", "ORG-006180": "American Sealants, Inc.", "ORG-006218": "SpillTech Environmental, Inc.",
}
INPUT = "raw/osha/2026-11-22-archive-snapshot/raw/ita/ITA_300A_Summary_Data_2025_partial.csv"


def verified(text, store, into):
    """INPUTS.sha256 names exactly OSHA's file for 2025. It is read once, held to its checksum and copied; everything after this reads only the copy."""
    require([x.split("  ")[1:] for x in text.splitlines()] == [[INPUT]], "INPUTS.sha256 does not name the one file, once")
    raw = (store / INPUT).read_bytes()
    require(hashlib.sha256(raw).hexdigest() == text.split()[0], INPUT + ": not the file that was read")
    (into / INPUT).parent.mkdir(parents=True, exist_ok=True)
    (into / INPUT).write_bytes(raw)
    return into


def facts(base, head):
    """What the change may and may not touch, read from the finished tables."""
    was, now = files(base), files(head)
    other = {n for n in was.keys() | now.keys() if was.get(n) != now.get(n)} - {"organizations_NV.csv", "organizations_PA.csv", "organizations_RI.csv"}
    require(not other, f"a table changed that the names do not touch: {sorted(other)}")
    old, new = J.shards(base, "organizations"), J.shards(head, "organizations")
    require([(i, p.name) for i, (p, _) in old.items()] == [(i, p.name) for i, (p, _) in new.items()], "a company record was added, lost or moved")
    for i, (_, b) in new.items():
        a = old[i][1]
        changed = {k for k in b if a[k] != b[k]}
        if i not in RIGHT:
            require(not changed, f"{i}: changed {sorted(changed)}")
            continue
        require({"legal_name", "trade_names", "last_verified", "notes"} <= changed <= {"legal_name", "trade_names", "last_verified", "notes", "sources"}, f"{i}: changed {sorted(changed)}")
        require(b["legal_name"] == RIGHT[i], i + ": not the name stated")
        require(b["trade_names"].split("; ")[-1] == a["legal_name"] and b["trade_names"].startswith(a["trade_names"]), i + ": the old label is not among its other names")
        tail = b["notes"][len(a["notes"].rstrip()):]
        require(b["notes"].startswith(a["notes"].rstrip()) and a["legal_name"] in tail and RIGHT[i] in tail and b["sources"].startswith(a["sources"]), i + ": its note does not give both names")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--base", required=True)
    ap.add_argument("--store", type=Path, required=True)
    a = ap.parse_args()
    require(not git("status", "--porcelain"), "the working tree is not clean, and this check reads HEAD")
    require(not [p for p in git("diff", "--name-only", a.base + "...HEAD").decode().split() if p.startswith(("scripts/", "tasks/plant-operators-", "tasks/join-repeats-"))], "scripts/ or an earlier batch differs from the base")
    with tempfile.TemporaryDirectory() as t:
        t = Path(t)
        listed = (HERE / "INPUTS.sha256").read_text()
        store = verified(listed, a.store, t / "store")
        base, head, built = tree(a.base, t / "base"), tree("HEAD", t / "head"), tree(a.base, t / "built")
        every = B.rows_of(Path(INPUT).name, (store / INPUT).read_bytes())
        require(len(every) == F.FILED[Path(INPUT).name], "not the filings that were counted by line")
        rows = N.packet(store, base)
        J.write(t / "packet.csv", N.PACKET, rows)
        require((t / "packet.csv").read_bytes() == (HERE / "packet.csv").read_bytes(), "packet.csv: not what the builder writes")
        require({r["org_id"]: r["new_name"] for r in rows} == RIGHT, "not the nine names stated")
        facts(base, head)
        require(N.apply(built, rows) == len(RIGHT), "the builder did not change nine records")
        want = files(built)
        require(want == files(head), "data/ differs from the rebuild")
        require(N.apply(built, rows) == 0 and files(built) == want, "a second run changes something")

        planted, near = 0, [f for f in every if f["id"] in {r["proof"] for r in rows}]

        def refuse(why, act):
            nonlocal planted
            try:
                act()
            except SystemExit as e:
                require(why in str(e), f"planted error {why!r} was refused for another reason: {e}")
                planted += 1
            else:
                sys.exit(f"FAIL planted error passed: {why}")

        def damaged(oid, **new):
            """The finished tables with one record changed."""
            path = J.shards(head, "organizations")[oid][0]
            keep = path.read_bytes()
            B.edit(path, "org_id", lambda r: new if r["org_id"] == oid else {})
            try:
                facts(base, head)
            finally:
                path.write_bytes(keep)

        def chosen(oid, filing=None, **new):
            """The builder's choice, or one OSHA filing, changed."""
            was, read = N.NAMES[oid], B.rows_of
            old, name, proof = was
            N.NAMES[oid] = (old, new.pop("name", name), new.pop("proof", proof))
            B.rows_of = lambda *_: [f | (new if f["id"] == filing else {}) for f in near]
            try:
                N.packet(store, base)
            finally:
                N.NAMES[oid], B.rows_of = was, read

        refuse("does not name the one file", lambda: verified(listed * 2, a.store, t / "x"))
        refuse("not the file that was read", lambda: verified("0" * 64 + listed[64:], a.store, t / "x"))
        for oid, name in RIGHT.items():
            proof = N.NAMES[oid][2]
            refuse("does not give the name", lambda: chosen(oid, name="Another Company, Inc."))
            refuse(oid + ": not the name stated", lambda: damaged(oid, legal_name="Another Company, Inc."))
            refuse(oid + ": the old label", lambda: damaged(oid, trade_names="Another label"))
            refuse(oid + ": its note", lambda: damaged(oid, notes="Renamed."))
            refuse(oid + ": changed", lambda: damaged(oid, status="closed"))
            if not proof.startswith("EVD-"):
                refuse("not about this company", lambda: chosen(oid, proof, street_address="1 Elsewhere Avenue"))
                refuse("does not give the name", lambda: chosen(oid, proof, company_name="Another Tenant", establishment_name="Another Tenant"))
            else:
                refuse("not about this company", lambda: chosen(oid, proof="EVD-005079"))
        again = tree(a.base, t / "again")
        path = J.shards(again, "organizations")["ORG-002629"][0]
        B.edit(path, "org_id", lambda r: {"legal_name": "Finzer Roller, Inc."} if r["org_id"] == "ORG-002399" else {})
        refuse("holds the name already", lambda: N.apply(again, rows))
        B.edit(path, "org_id", lambda r: {"legal_name": "Finzer Roller"} if r["org_id"] == "ORG-002709" else {})
        refuse("not as it was read", lambda: N.apply(again, rows))
        refuse("ORG-002399: changed", lambda: damaged("ORG-002399", notes="x"))
        require(files(head) == want, "a planted error stayed in the tables")
    print(f"PASS {len(RIGHT)} companies named, each on its proof read again; data/ rebuilt byte for byte; {planted} planted errors refused")


if __name__ == "__main__":
    main()
