#!/usr/bin/env python3
"""Check the four owner links at HEAD.

  check.py --base REF --pages DIR

Reads the four saved pages and the second reader's packet and answers again, builds the change from the base commit and compares every file in data/ byte for byte, reads the finished
tables without the builder, then plants errors and must refuse each one."""
import argparse, hashlib, importlib.util, subprocess, sys, tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(HERE))
import owners as O  # noqa: E402
sys.path.remove(str(HERE))
spec = importlib.util.spec_from_file_location("second_check", ROOT / "tasks/owner-links-2-2026-12-28/check.py")
S = importlib.util.module_from_spec(spec)
spec.loader.exec_module(S)  # the second batch's check: facts, side files, and the first batch's reading of a commit
L, M, require, tree, files, side = O.L, O.M, S.require, S.tree, S.files, S.side
WANT = {"ORG-000793": "ORG-003067", "ORG-002390": "ORG-002882", "ORG-004817": "ORG-002440", "ORG-004866": "ORG-003687"}  # stated here again, not read from the builder
STORE = "provenance/owner-links-3-2026-12-28/"
INPUTS = ["ORG-000793.html", "ORG-002390.html", "ORG-002440.html", "ORG-004866.html", "reader-answers-2.txt", "reader-packet-2.md"]
ASKED = {  # the nine items that the reader saw: the company and the owner offered for it
    "Q01": ("ORG-000793", "ORG-003067"), "Q02": ("ORG-003339", "ORG-005065"), "Q03": ("ORG-002390", "ORG-002882"), "Q04": ("ORG-007212", "ORG-002882"), "Q05": ("ORG-004866", "ORG-003687"),
    "Q06": ("ORG-002730", "ORG-002913"), "Q07": ("ORG-004124", "ORG-002440"), "Q08": ("ORG-004817", "ORG-002440"), "Q09": ("ORG-000138", "ORG-000889"),
}


def verified(text, pages, into):
    """INPUTS.sha256 names exactly these six files, once each. Each is read once, held to its checksum and copied, and the check reads only the copies."""
    lines = [line.split("  ") for line in text.splitlines()]
    require([x[1:] for x in lines] == [[STORE + n] for n in INPUTS], "INPUTS.sha256 does not name the six files, once each")
    Path(into).mkdir(exist_ok=True)
    for (digest, _), name in zip(lines, INPUTS):
        raw = (pages / name).read_bytes()
        require(hashlib.sha256(raw).hexdigest() == digest, name + ": not the file that was read")
        (Path(into) / name).write_bytes(raw)
    return Path(into)


def readings(read, rows, asked, answers, held):
    """Google read nine items blind, four of them wrong or unproven. Each reading is the saved answer word for word, for the company and the owner whose records the saved packet showed, on a line of the text it showed. The four used ones say OWNED for this owner and this whole line; no wrong one does. Rohm and Haas Chemicals, on Dow's list, is right but not used: the gate holds it."""
    require(all(list(r) == S.COLUMNS for r in read), "readings.csv does not have its nine columns")
    require([(r["item"], (r["org_id"], r["owner_id"])) for r in read] == list(ASKED.items()), "the readings are not for the nine companies and owners that were asked about")
    require([" | ".join((r["item"], r["verdict"], r["reason"])) for r in read] == answers.splitlines(), "readings.csv is not the saved answers")
    shown = dict(part.split("\n", 1) for part in asked.split("\n### ")[1:])
    require(list(shown) == list(ASKED), "the saved packet does not hold the nine items")
    for r in read:
        lines = shown[r["item"]].split("\n")
        for n, start, org in ((0, "COMPANY RECORD: ", r["org_id"]), (1, "PROPOSED OWNER, as held: ", r["owner_id"])):
            require(lines[n].startswith(f"{start}{held[org][1]['legal_name']} | "), f"{r['item']}: the saved packet does not show the record of {org}")
        require(lines[2].startswith("PROOF: ") and lines[3].startswith("THE TEXT: ") and r["line"].strip() and r["line"] in lines[3] and r["used"] in ("yes", "no") and (r["reader"], r["read_on"]) == ("gemini-helium-high", L.DAY), r["org_id"] + ": not the line, reader or day of the reading")
    used = sorted((r for r in read if r["used"] == "yes"), key=lambda r: r["org_id"])
    require([(r["org_id"], r["owner_id"]) for r in used] == [(r["org_id"], r["owner_id"]) for r in rows], "the used readings are not the links")
    for r, p in zip(used, rows):
        proof = shown[r["item"]].split("\n")[2]
        require("Exhibit 21" in proof if p["source_class"] == "government_filing" else f"own page {p['page']}, archived {L.day(p['copy'])}" in proof, r["org_id"] + ": the saved packet names another proof")
        require(r["verdict"] == "OWNED" and p["quote"] == r["line"], r["org_id"] + ": the second reader did not call this line owned")
    require(all(r["verdict"] != "OWNED" for r in read if r["used"] == "no" and r["org_id"] != "ORG-002730"), "the second reader called a wrong item owned")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--base", required=True)
    ap.add_argument("--pages", type=Path, required=True)
    a = ap.parse_args()
    git = lambda *x: subprocess.run(["git", *x], cwd=ROOT, check=True, capture_output=True, text=True).stdout
    require(not git("status", "--porcelain"), "the working tree is not clean, and this check reads HEAD")
    require(not [p for p in git("diff", "--name-only", a.base + "...HEAD").split() if p.startswith(("scripts/", "tasks/owner-links-2026-", "tasks/owner-links-2-"))], "scripts/ or an earlier batch differs from the base")
    with tempfile.TemporaryDirectory() as t:
        base, head, built = tree(a.base, t + "/base"), tree("HEAD", t + "/head"), tree(a.base, t + "/built")
        listed = (HERE / "INPUTS.sha256").read_text(encoding="utf-8")
        pages = verified(listed, a.pages, t + "/pages")
        rows, proof, read = L.packet(pages), side(HERE / "BINDING_PROOF.csv"), side(HERE / "readings.csv")
        asked, answers = ((pages / n).read_text(encoding="utf-8") for n in ("reader-packet-2.md", "reader-answers-2.txt"))
        require(rows == side(HERE / "packet.csv"), "packet.csv is not what the pages give")
        require({r["org_id"]: r["owner_id"] for r in rows} == WANT, "not the four links that were chosen")
        S.facts(base, head, rows, proof)
        held = M.orgs(base)
        plants = [r for p in sorted(base.glob("sites_*.csv")) for r in M.table(p)]
        noted_on = [(sorted(o for o, (_, r) in held.items() if s in r["notes"]), [(r["site_id"], r["org_id"]) for r in plants if s in r["notes"]]) for s in O.SETTLED]
        require(noted_on == [(["ORG-002882"], []), (["ORG-002440"], [("SITE-002423", "ORG-004124")])], f"a settled sentence stands on another record: {noted_on}")
        readings(read, rows, asked, answers, held)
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
            keep, body = (head / name).read_bytes(), M.table(head / name)
            M.write(head / name, list(body[0]), [r for r in (change(dict(r)) for r in body) if r])
            try:
                S.facts(base, head, rows, proof)
            finally:
                (head / name).write_bytes(keep)

        def noted(org, text):
            """The tables before the change, with one more sentence in a company's note."""
            again = tree(a.base, t + "/again-" + org)
            f = M.orgs(again)[org][0]
            body = M.table(f)
            M.write(f, list(body[0]), [r | ({"notes": r["notes"] + text} if r["org_id"] == org else {}) for r in body])
            L.apply(again, rows)

        def choice(table, key, value):
            keep = table[key]
            table[key] = value
            try:
                L.packet(pages)
            finally:
                table[key] = keep

        on = lambda key, i, **new: lambda r: r | new if r[key] == i else r
        for bad in (listed + listed.splitlines()[0] + "\n", listed.split("\n", 1)[1]):
            refuse("once each", lambda: verified(bad, a.pages, t + "/x"))
        for name in INPUTS:
            digest = next(x.split("  ")[0] for x in listed.splitlines() if x.endswith("/" + name))
            refuse(name + ": not the file that was read", lambda: verified(listed.replace(digest, "0" * 64), a.pages, t + "/x"))
        for kid, (owner, url, copy, _) in L.PAGES.items():
            refuse("the sentence 0 times", lambda: choice(L.PAGES, kid, (owner, url, copy, "was acquired by Another Holding Corp.")))
        for kid, (owner, _) in M.LINKS.items():
            refuse("0 lines of the list name", lambda: choice(M.LINKS, kid, (owner, "Another Company LLC")))
        for org in ("ORG-002882", "ORG-002440", "ORG-004817"):  # the two settled sentences do not hide another doubt
            refuse("questions the ownership", lambda: noted(org, " It divested this company in 2026."))
        refuse("it has an owner already", lambda: L.apply(built, rows))
        for kid, owner in WANT.items():
            shard = M.orgs(head)[kid][0].name
            refuse("not linked as the packet says", lambda: damaged(shard, on("org_id", kid, parent_org_id="ORG-000006")))
            refuse("not linked as the packet says", lambda: damaged(shard, on("org_id", kid, website="https://example.com")))
            refuse("the owner's name is not the one held", lambda: damaged(shard, on("org_id", kid, ultimate_parent_name="Another Owner")))
            refuse("not one new edge", lambda: damaged("relationships.csv", lambda r: None if (r["from_org_id"], r["to_org_id"]) == (owner, kid) else r))
            refuse("not one evidence row", lambda: damaged("evidence_" + shard, lambda r: None if r["record_id"] == kid and r["created_by"] == L.LABEL else r))
        refuse("not one archive copy", lambda: damaged("archive_links.csv", on("evidence_id", proof[0]["evidence_id"], captured_at="2024-01-01")))
        refuse("ORG-000005: changed", lambda: damaged(M.orgs(head)["ORG-000005"][0].name, on("org_id", "ORG-000005", notes="")))
        refuse("added, lost or moved", lambda: damaged(M.orgs(head)["ORG-000005"][0].name, lambda r: None if r["org_id"] == "ORG-000005" else r))
        refuse("not for these rows", lambda: S.facts(base, head, rows, [proof[0] | {"quote_offset": "1"}, *proof[1:]]))
        spot = next(n for n, r in enumerate(read) if r["used"] == "yes")
        trap = next(n for n, r in enumerate(read) if r["used"] == "no")
        swap = lambda at, **new: [r | new if n == at else r for n, r in enumerate(read)]
        said = lambda at, verdict: answers.replace(f"{read[at]['item']} | {read[at]['verdict']}", f"{read[at]['item']} | {verdict}")
        reads = lambda rs, text=answers, packet=asked: lambda: readings(rs, rows, packet, text, held)
        refuse("nine columns", reads([{k: v for k, v in r.items() if k != "reason"} for r in read]))
        refuse("not the saved answers", reads(swap(spot, verdict="SOLD")))
        refuse("not the line, reader or day", reads(swap(spot, line="Another company")))
        for n in range(len(read)):  # every item, the traps too
            for bad in ({"org_id": ""}, {"org_id": "ORG-000005"}, {"owner_id": " "}, {"owner_id": "ORG-000005"}):
                refuse("not for the nine companies and owners", reads(swap(n, **bad)))
            q = read[n]["item"]
            whole = next(part for part in asked.split("\n### ")[1:] if part.startswith(q + "\n"))
            cut = whole.split("\n")
            for without in (1, 2):  # the packet without the company's record, then without the owner's
                refuse("does not show the record", reads(read, packet=asked.replace(whole, "\n".join(cut[:without] + ["-"] + cut[without + 1:]))))
            refuse(q + ": the saved packet does not show the record", reads(read, packet=asked.replace(whole, f"{q}\n{read[n]['line']}\n-\n-\n")))
        refuse("does not hold the nine items", reads(read, packet=asked.split("\n### Q09")[0]))
        refuse("names another proof", reads(read, packet=asked.replace("own page https://technetics.com/about/culture/", "own page https://example.com/")))
        refuse("did not call this line owned", reads(swap(spot, line=read[spot]["line"][:20])))
        refuse("did not call this line owned", reads(swap(spot, verdict="SOLD"), said(spot, "SOLD")))
        refuse("called a wrong item owned", reads(swap(trap, verdict="OWNED"), said(trap, "OWNED")))
        refuse("the used readings are not the links", reads(swap(spot, used="no")))
        require(files(head) == got, "a planted error stayed in the tables")
    print(f"PASS {len(rows)} links, each on a page read again; data/ rebuilt byte for byte; {planted} planted errors refused")


if __name__ == "__main__":
    main()
