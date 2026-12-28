#!/usr/bin/env python3
"""Check the four joined records at HEAD.

  check.py --base REF --store DIR

Reads the proofs again, builds the change from the base commit and compares every file in data/ byte for byte, reads the finished tables without the builder, then plants errors and must
refuse each one. DIR is the atlas store. It needs pdftotext."""
import argparse, importlib.util, sys, tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(HERE))
import join as N  # noqa: E402
spec = importlib.util.spec_from_file_location("plants_check", ROOT / "tasks/plant-operators-2026-12-28/check.py")
F = importlib.util.module_from_spec(spec)
spec.loader.exec_module(F)  # how the plant batch's check reads a commit's tables
J, B, require, git, files, tree = N.J, N.B, F.require, F.git, F.files, F.tree
RIGHT = {  # stated here again, not read from the builder: the company, the status, its date, the plant
    "ORG-002191": ("ORG-002673", "merged", "2026-12-28", "SITE-002153"), "ORG-002283": ("ORG-002673", "merged", "2026-12-28", "SITE-002253"), "ORG-002288": ("ORG-002221", "merged", "2026-12-28", "SITE-002259"),
    "ORG-005029": ("ORG-000853", "acquired", "2020-02-25", ""),
}
PIG = "https://newpig.scene7.com/is/content/NewPig/pdfs/ISO%5F9001%5F25.pdf"
SHOWN = {  # and the proof of each: its address and its words
    "ORG-002191": (PIG, "New Pig Corporation 649 Burns Ave, Altoona, Pennsylvania, 16601"), "ORG-002283": (PIG, "NEW PIG CORPORATION 102 Pig Service Lane, Duncansville, Pennsylvania 16635"),
    "ORG-002288": ("OSHA ITA Form 300A CY2025 record 2919434", "company_name: Crayola LLC; establishment_name: Forks II; address: 4800 Kesslersville Road, Easton, PA"),
    "ORG-005029": ("https://www.fxi.com/news_1", "February 25, 2020 – FXI today announced that it has successfully completed its previously announced merger with Innocor"),
}
LINKS = {"ORG-002191|FRS|110072236721|SITE-002153", "ORG-002288|FRS|110022795732|SITE-002259"}
TOUCHED = {"organizations_IA.csv", "organizations_OH.csv", "organizations_PA.csv", "sites_PA.csv", "registry_links.csv", "relationships.csv"}

DEBT, PASS_NOW = "scripts/validate_debt_baseline.json", ("ORG-002283", "ORG-002288")  # validate.py lists these two as passing its rule V-65 once they are joined


def trimmed(text):
    for i in PASS_NOW:
        require(text.count(f'   "{i}",\n') == 1, i + ": not once in the list of old faults")
        text = text.replace(f'   "{i}",\n', "")
    return text


def shown(rows):
    for r in rows:
        require((r["proof"], r["proof_text"]) == SHOWN[r["org_id"]], r["org_id"] + ": rests on another proof than the one stated")
    require([r["org_id"] for r in rows] == list(RIGHT), "not one proof for each record")


def facts(base, head):
    """What the joins may and may not change, read from the finished tables."""
    was, now = files(base), files(head)
    other = {n for n in was.keys() | now.keys() if was.get(n) != now.get(n)} - TOUCHED
    require(not other, f"a table changed that the joins do not touch: {sorted(other)}")
    kept, plants = {r[0] for r in RIGHT.values()}, {r[3]: (old, r[0]) for old, r in RIGHT.items() if r[3]}
    for stem in ("organizations", "sites"):
        old, new = J.shards(base, stem), J.shards(head, stem)
        require([(i, p.name) for i, (p, _) in old.items()] == [(i, p.name) for i, (p, _) in new.items()], f"{stem}: a record was added, lost or moved")
        for i, (_, b) in new.items():
            a = old[i][1]
            changed, tail = {k for k in b if a[k] != b[k]}, b["notes"][len(a["notes"].rstrip()):]
            want = {"status", "status_date", "successor_org_id", "last_verified", "sources", "notes"} if i in RIGHT else {"notes"} if i in kept else {"org_id", "last_verified", "sources", "notes"} if i in plants else set()
            require(changed == want, f"{i}: changed {sorted(changed)}")
            require(b["notes"].startswith(a["notes"].rstrip()) and b["sources"].startswith(a["sources"]), i + ": an old note or source went")
            if i in RIGHT:
                require((b["successor_org_id"], b["status"], b["status_date"]) == RIGHT[i][:3] and RIGHT[i][0] in tail, i + ": not joined as stated")
            if i in kept:
                require(all(o in tail for o, r in RIGHT.items() if r[0] == i), i + ": its note does not name the record that points to it")
            if i in plants:
                require((a["org_id"], b["org_id"]) == plants[i] and plants[i][0] in tail, i + ": not at the company stated")
    require(not [i for i, (_, s) in J.shards(head, "sites").items() if s["org_id"] in RIGHT], "a plant still sits under a joined record")
    old = J.table(base / "registry_links.csv")
    require([r | ({"org_id": plants[r["site_id"]][1]} if r["site_id"] in plants else {}) for r in old] == J.table(head / "registry_links.csv"), "registry_links.csv: something else changed")
    require({"|".join((r["org_id"], r["registry"], r["registry_id"], r["site_id"])) for r in old if r["site_id"] in plants} == LINKS, "not the two registry links that were read")
    require(sorted((r["from_org_id"], r["relationship_type"], r["to_org_id"], r["effective_from"]) for r in F.added(base, head, "relationships.csv"))
            == [(o, "merged_into" if r[1] == "merged" else "successor_of", r[0], "") for o, r in sorted(RIGHT.items())], "relationships.csv: not one new edge for each record")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--base", required=True)
    ap.add_argument("--store", type=Path, required=True)
    a = ap.parse_args()
    require(not git("status", "--porcelain"), "the working tree is not clean, and this check reads HEAD")
    require([p for p in git("diff", "--name-only", a.base + "...HEAD").decode().split() if p.startswith(("scripts/", "tasks/plant-operators-", "tasks/join-repeats-2026-"))] == [DEBT], "scripts/ or an earlier batch differs from the base")
    fork = git("merge-base", a.base, "HEAD").decode().strip()
    require(git("show", "HEAD:" + DEBT).decode() == trimmed(git("show", f"{fork}:{DEBT}").decode()), "the list of old faults lost more or less than the two records that now pass")
    with tempfile.TemporaryDirectory() as t:
        t = Path(t)
        listed = (HERE / "INPUTS.sha256").read_text()
        texts = {p: N.words(p, raw) for p, raw in N.verified(listed, a.store).items()}  # the only read of the proofs: everything after this uses these words
        require(len(texts[N.OSHA]) == F.FILED[Path(N.OSHA).name], "not the filings that were counted by line")
        base, head, built = tree(a.base, t / "base"), tree("HEAD", t / "head"), tree(a.base, t / "built")
        rows = N.packet(texts, base)
        shown(rows)
        facts(base, head)
        moved = N.apply(built, rows)
        for name, header, body in (("packet.csv", N.PACKET, rows), ("REMOVALS.csv", ["table", "key", "reason"], moved)):
            J.write(t / name, header, body)
            require((t / name).read_bytes() == (HERE / name).read_bytes(), name + ": not what the builder writes")
        want = files(built)
        require(want == files(head), "data/ differs from the rebuild")
        require(N.apply(built, rows) is None and files(built) == want, "a second run changes something")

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
            keep, body = (head / name).read_bytes(), J.table(head / name)
            J.write(head / name, list(body[0]), [r for r in (change(dict(r)) for r in body) if r])
            try:
                facts(base, head)
            finally:
                (head / name).write_bytes(keep)

        on = lambda key, i, **new: lambda r: r | new if r[key] == i else r
        lines = listed.splitlines()
        for bad in (listed + lines[0] + "\n", "\n".join(lines[1:]), listed.replace("  ", " x  ", 1), listed.replace("\n", " x\n", 1), ""):
            refuse("does not name each proof once", lambda: N.verified(bad, a.store))
        for line in lines:
            refuse("not the file that was read", lambda: N.verified(listed.replace(line[:64], "0" * 64), a.store))
        for old, (new, status, day, site) in RIGHT.items():
            path, quote = N.JOINS[old][4], N.JOINS[old][6]
            lost = {k: v.replace(quote, "") for k, v in texts[path].items()} if path == N.OSHA else texts[path].replace(quote, "")
            refuse(old + ": the proof does not have the words", lambda: N.packet(texts | {path: lost}, base))
            shard = J.shards(head, "organizations")[old][0].name
            refuse(old + ": not joined as stated", lambda: damaged(shard, on("org_id", old, successor_org_id="ORG-000003")))
            refuse(old + ": not joined as stated", lambda: damaged(shard, on("org_id", old, status="closed")))
            refuse(old + ": not joined as stated", lambda: damaged(shard, on("org_id", old, status_date="2026-01-01")))
            refuse(old + ": changed", lambda: damaged(shard, on("org_id", old, legal_name="Another Name")))
            refuse(old + ": an old note", lambda: damaged(shard, on("org_id", old, notes="Joined.")))
            refuse("not one new edge", lambda: damaged("relationships.csv", on("from_org_id", old, to_org_id="ORG-000003")))
            refuse("not one new edge", lambda: damaged("relationships.csv", on("from_org_id", old, effective_from="2020-02-25")))
            for other in (o for o in RIGHT if o != old):
                refuse(old + ": rests on another proof", lambda: shown([r | dict(zip(("proof", "proof_text"), SHOWN[other])) if r["org_id"] == old else r for r in rows]))
            refuse("not one proof for each record", lambda: shown([r for r in rows if r["org_id"] != old]))
            again = tree(a.base, t / f"again-{old}")
            J.write(again / shard, list(J.table(again / shard)[0]), [on("org_id", old, legal_name="Another Name")(r) for r in J.table(again / shard)])
            refuse(old + ": the records are not as they were read", lambda: N.apply(again, rows))
            if site:
                refuse(site + ": ", lambda: damaged("sites_PA.csv", on("site_id", site, org_id="ORG-000003")))
                refuse(site + ": changed", lambda: damaged("sites_PA.csv", on("site_id", site, operating_status="closed")))
        for kept in sorted({r[0] for r in RIGHT.values()}):
            refuse(kept + ": its note", lambda: damaged(J.shards(head, "organizations")[kept][0].name, on("org_id", kept, notes=J.shards(base, "organizations")[kept][1]["notes"] + " Joined.")))
        refuse("something else changed", lambda: damaged("registry_links.csv", on("site_id", "SITE-002153", org_id="ORG-002191")))
        refuse("added, lost or moved", lambda: damaged("organizations_PA.csv", lambda r: None if r["org_id"] == "ORG-002191" else r))
        refuse("do not touch", lambda: damaged("site_capabilities.csv", lambda r: r | {"notes": "x"}))
        require(files(head) == want, "a planted error stayed in the tables")
    print(f"PASS {len(RIGHT)} records joined, each on its proof read again; data/ rebuilt byte for byte; {planted} planted errors refused")


if __name__ == "__main__":
    main()
