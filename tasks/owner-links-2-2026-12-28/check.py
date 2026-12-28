#!/usr/bin/env python3
"""Check the five owner links at HEAD.

  check.py --base REF --pages DIR

Reads the four saved pages and the second reader's packet and answers again, builds the change from the base commit and compares every file in data/ byte for byte, reads the finished
tables without the builder, then plants errors and must refuse each one."""
import argparse, csv, hashlib, io, subprocess, sys, tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path[:0] = [str(HERE), str(ROOT / "tasks/owner-links-2026-12-27")]
import links as L  # noqa: E402
M = L.M
sys.path.remove(str(HERE))
import check as first  # noqa: E402
require, tree, files, added = first.require, first.tree, first.files, first.added


def facts(base, head, rows, proof):
    """What the links may and may not change, read from the finished tables."""
    was, now, want = M.orgs(base), M.orgs(head), {r["org_id"]: r for r in rows}
    require(was.keys() == now.keys() and all(was[i][0].name == now[i][0].name for i in was), "a company record was added, lost or moved")
    for i, (_, r) in now.items():
        changed = {k for k, v in r.items() if v != was[i][1][k]}
        if i not in want:
            require(not changed, f"{i}: changed {sorted(changed)}")
            continue
        owner = now[want[i]["owner_id"]][1]
        require(changed <= first.FILLED and r["parent_org_id"] == owner["org_id"] and not was[i][1]["parent_org_id"], i + ": not linked as the packet says")
        require(r["ultimate_parent_name"] == (was[i][1]["ultimate_parent_name"] or owner["ultimate_parent_name"] or owner["legal_name"]), i + ": the owner's name is not the one held")
    evidence = sorted((r for f in sorted(head.glob("evidence_*.csv")) for r in added(base, head, f.name)), key=lambda r: r["record_id"])
    require([(r["record_id"], r["claim_type"], r["source_class"], r["source_ref"], r["claim_detail"]) for r in evidence]
            == [(r["org_id"], "parent", r["source_class"], r["page"], f"parent_org_id {r['owner_id']}; quote: {r['quote']}") for r in rows], "not one evidence row for each link")
    require(sorted((r["from_org_id"], r["relationship_type"], r["to_org_id"]) for r in added(base, head, "relationships.csv"))
            == sorted((r["owner_id"], "parent_of", r["org_id"]) for r in rows), "not one new edge for each link")
    ids = {r["record_id"]: r["evidence_id"] for r in evidence}
    require(sorted((r["evidence_id"], r["archive_ref"], r["captured_at"]) for r in added(base, head, "archive_links.csv"))
            == sorted((ids[r["org_id"]], f"https://web.archive.org/web/{r['copy']}/{r['page']}", L.day(r["copy"])) for r in rows), "not one archive copy for each evidence row")
    require(proof == L.proofs(evidence, rows), "BINDING_PROOF.csv is not for these rows")


def side(path, text=None):
    """A side file's rows. Written out again they must give the same file, so a doubled column, a spare cell or a short row cannot hide."""
    text = path.read_bytes().decode("utf-8") if text is None else text
    body = list(csv.DictReader(io.StringIO(text, newline="")))
    again = io.StringIO(newline="")
    w = csv.DictWriter(again, list(body[0]), lineterminator="\n", extrasaction="ignore")
    w.writeheader()
    w.writerows(body)
    require(again.getvalue() == text, path.name + ": its rows do not give the file back")
    return body


INPUTS = ["ORG-002556.html", "ORG-003516.html", "ORG-003635.html", "ORG-004840.html", "reader-answers.txt", "reader-packet.md"]


def verified(text, pages, into):
    """INPUTS.sha256 names exactly these six files, once each. Each is read once, held to its checksum and copied, and the check reads only the copies."""
    lines = [line.split("  ") for line in text.splitlines()]
    require([x[1:] for x in lines] == [["provenance/owner-links-2-2026-12-28/" + n] for n in INPUTS], "INPUTS.sha256 does not name the four pages and the two reading files, once each")
    Path(into).mkdir(exist_ok=True)
    for (digest, _), name in zip(lines, INPUTS):
        raw = (pages / name).read_bytes()
        require(hashlib.sha256(raw).hexdigest() == digest, name + ": not the file that was read")
        (Path(into) / name).write_bytes(raw)
    return Path(into)


COLUMNS = ["item", "org_id", "owner_id", "used", "line", "verdict", "reason", "reader", "read_on"]


def readings(read, rows, asked, answers):
    """Google read ten items blind. Each reading is the saved answer word for word, on a line that the saved packet showed. The five used ones say OWNED for this owner and this whole line."""
    require(all(list(r) == COLUMNS for r in read), "readings.csv does not have its nine columns")
    require([" | ".join((r["item"], r["verdict"], r["reason"])) for r in read] == answers.splitlines() and len({r["org_id"] for r in read}) == len(read) == 10, "readings.csv is not the saved answers, one for each company")
    shown = dict(part.split("\n", 1) for part in asked.split("\n### ")[1:])
    for r in read:
        require(all(r[k].strip() for k in ("org_id", "owner_id", "line")) and r["line"] in shown[r["item"]] and r["used"] in ("yes", "no") and (r["reader"], r["read_on"]) == ("gemini-helium-high", L.DAY), r["org_id"] + ": not the line, reader or day of the reading")
    used = [r for r in read if r["used"] == "yes"]
    require(sorted((r["org_id"], r["owner_id"]) for r in used) == [(r["org_id"], r["owner_id"]) for r in rows], "the used readings are not the links")
    for r, p in zip(sorted(used, key=lambda r: r["org_id"]), rows):
        require(r["verdict"] == "OWNED" and p["quote"] == r["line"], r["org_id"] + ": the second reader did not call this line owned")


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--base", required=True)
    ap.add_argument("--pages", type=Path, required=True)
    a = ap.parse_args()
    git = lambda *x: subprocess.run(["git", *x], cwd=ROOT, check=True, capture_output=True, text=True).stdout
    require(not git("status", "--porcelain"), "the working tree is not clean, and this check reads HEAD")
    require(not [p for p in git("diff", "--name-only", a.base + "...HEAD").split() if p.startswith(("scripts/", "tasks/owner-links-2026-12-27/"))], "scripts/ or the first batch differs from the base")
    with tempfile.TemporaryDirectory() as t:
        base, head, built = tree(a.base, t + "/base"), tree("HEAD", t + "/head"), tree(a.base, t + "/built")
        listed = (HERE / "INPUTS.sha256").read_text(encoding="utf-8")
        pages = verified(listed, a.pages, t + "/pages")
        rows, proof, read = L.packet(pages), side(HERE / "BINDING_PROOF.csv"), side(HERE / "readings.csv")
        asked, answers = ((pages / n).read_text(encoding="utf-8") for n in ("reader-packet.md", "reader-answers.txt"))
        require(rows == side(HERE / "packet.csv"), "packet.csv is not what the pages give")
        facts(base, head, rows, proof)
        readings(read, rows, asked, answers)
        L.apply(built, rows)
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
            body = M.table(head / name)
            M.write(head / name, list(body[0]), [r for r in (change(dict(r)) for r in body) if r])
            try:
                facts(base, head, rows, proof)
            finally:
                (head / name).write_bytes(keep)

        def page(kid, **new):
            keep = L.PAGES[kid]
            L.PAGES[kid] = (keep[0], keep[1], keep[2], new["quote"])
            try:
                L.packet(pages)
            finally:
                L.PAGES[kid] = keep

        one = rows[0]
        shard = M.orgs(head)[one["org_id"]][0].name
        on = lambda key, i, **new: lambda r: r | new if r[key] == i else r
        for bad in (listed.replace("reader-answers.txt", "reader-answers.md"), "0" * 64 + "  provenance/owner-links-2-2026-12-28/reader-answers.txt\n" + listed):
            refuse("once each", lambda: verified(bad, a.pages, t + "/again"))
        refuse("reader-answers.txt: not the file that was read", lambda: verified(listed.replace(hashlib.sha256(answers.encode()).hexdigest(), "0" * 64), a.pages, t + "/again"))
        refuse("the sentence 0 times", lambda: page("ORG-003635", quote="Chem-tainer was acquired in late 2019 by Snyder Industries"))
        refuse("questions the ownership", lambda: L.apply(built, [one | {"org_id": "ORG-002390", "owner_id": "ORG-002882"}]))  # Technetics: the plant was sold
        refuse("questions the ownership", lambda: L.apply(built, [one | {"org_id": "ORG-004817", "owner_id": "ORG-002440"}]))  # 3form: its owner's record holds a plant that AHF bought
        refuse("it has an owner already", lambda: L.apply(built, rows))
        refuse("not linked as the packet says", lambda: damaged(shard, on("org_id", one["org_id"], parent_org_id="ORG-000006")))
        refuse("not linked as the packet says", lambda: damaged(shard, on("org_id", one["org_id"], website="https://example.com")))
        refuse("ORG-000005: changed", lambda: damaged(shard, on("org_id", "ORG-000005", notes="")))
        refuse("added, lost or moved", lambda: damaged(shard, lambda r: None if r["org_id"] == "ORG-000005" else r))
        refuse("not one new edge", lambda: damaged("relationships.csv", lambda r: None if r["to_org_id"] == one["org_id"] and r["relationship_type"] == "parent_of" else r))
        refuse("not one archive copy", lambda: damaged("archive_links.csv", on("evidence_id", proof[0]["evidence_id"], captured_at="2024-01-01")))
        refuse("not one evidence row", lambda: damaged("evidence_" + shard, lambda r: None if r["record_id"] == one["org_id"] and r["claim_type"] == "parent" else r))
        refuse("not for these rows", lambda: facts(base, head, rows, [proof[0] | {"quote_offset": "1"}, *proof[1:]]))
        spot = next(n for n, r in enumerate(read) if r["used"] == "yes")
        swap = lambda **new: [r | new if n == spot else r for n, r in enumerate(read)]
        reads = lambda rs, said=answers: lambda: readings(rs, rows, asked, said)
        said = (HERE / "readings.csv").read_text(encoding="utf-8")
        for why, bad in (("a doubled column", said.replace(",verdict,", ",verdict,verdict,").replace(",OWNED,", ",SOLD,OWNED,").replace(",NOT_S", ",NOT_SAME,NOT_S")),
                         ("a spare cell", said.rstrip("\n") + ",SOLD\n"), ("a doubled header", said.replace(",verdict,", ",verdict,verdict,", 1))):
            require(bad != said, why + " was not planted")
            refuse("do not give the file back", lambda: side(HERE / "readings.csv", bad))
        refuse("nine columns", reads([{k: v for k, v in r.items() if k != "reason"} for r in read]))
        refuse("not the saved answers", reads(swap(verdict="SOLD")))
        refuse("not the saved answers", reads(swap(reason=" ")))
        refuse("not the saved answers", reads([read[spot] | {"verdict": "SOLD"}, *read]))
        refuse("not the line, reader or day", reads(swap(line="Another company")))
        refuse("not the line, reader or day", reads([r | {"owner_id": ""} if r["used"] == "no" else r for r in read]))
        refuse("not the line, reader or day", reads([r | {"owner_id": " "} if r["used"] == "no" else r for r in read]))
        refuse("not the line, reader or day", reads(swap(read_on="2018-12-28")))
        refuse("did not call this line owned", reads(swap(line=read[spot]["line"][:20])))
        refuse("did not call this line owned", reads(swap(verdict="SOLD"), answers.replace(read[spot]["item"] + " | OWNED", read[spot]["item"] + " | SOLD")))
        refuse("the used readings are not the links", reads(swap(used="no")))
        require(files(head) == got, "a planted error stayed in the tables")
    print(f"PASS {len(rows)} links, each on a page read again; data/ rebuilt byte for byte; {planted} planted errors refused")


if __name__ == "__main__":
    main()
