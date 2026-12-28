#!/usr/bin/env python3
"""Check the twelve owner links at HEAD.

  check.py --base REF --store DIR

It reads the saved pages and the second reader's packet and answers again, builds data/ from the base byte for byte, and reads the finished tables without the builder."""
import hashlib, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path[:0] = [str(HERE), str(ROOT / "scripts")]
import batch_check as C  # noqa: E402
import owners as O  # noqa: E402
L, M, require = O.L, O.M, C.require
RIGHT = {  # stated here again, not read from the builder: company: (its owner, the ultimate owner's name after, the sentence that says so)
    "ORG-000102": ("ORG-002556", "AMETEK Inc.", "Today, Alpha is part of the AMETEK family of companies."),
    "ORG-000218": ("ORG-000009", "Myers Industries Inc.", "Akro-Mils® is proud to be a Myers Industries Company (NYSE: MYE)."),
    "ORG-000879": ("ORG-000878", "", "HBD/Thermoid, Inc. wholly-owned subsidiary of HBD Industries formed"),
    "ORG-000991": ("ORG-003687", "Olympus Partners", "In 2008 we were acquired by Olympus Partners and became part of Tank Holding Corp. along with tank manufacturer Snyder Industries"),
    "ORG-001405": ("ORG-001609", "LINTEC Corporation", "Acquired in February 2022 by Mactac, a LINTEC Company"),
    "ORG-001505": ("ORG-001504", "Theken Companies, LLC", "Theken Companies announces its acquisition of VisionAir Solutions from Cleveland Clinic."),
    "ORG-002346": ("ORG-001475", "", "In 2021, CMC became part of the ChromaScape LLC family"),
    "ORG-002668": ("ORG-003061", "", "As a member of PMC Group, our dedication to quality begins with our technology"),
    "ORG-004180": ("ORG-007202", "", "At Up North Plastics, Inc., a subsidiary of Poly-America, we manufacture the highest quality silage bags, grain bags, and bunker covers."),
    "ORG-004832": ("ORG-003476", "", "Since the acquisition by Inteplast Group in 2016, MTI Polyexe has achieved a twofold increase in sales"),
    "ORG-005008": ("ORG-003476", "", "Pitt Plastics is part of The Inteplast Group."),
    "ORG-007124": ("ORG-002534", "", "Wisconsin Plastic Products is acquired by Pexco LLC, a leader in custom plastic extrusions"),
}
LEFT_OUT = {  # the reader accepted these three, a reviewer showed why they are not proven: company: (the owner offered, its line)
    "ORG-000253": ("ORG-003081", "In 2020, Borchers was acquired by Milliken & Company"),
    "ORG-000576": ("ORG-000757", "In 2023, SoftLite joined the Cornerstone Building Brands family."),
    "ORG-001879": ("ORG-004220", "In 2001, Rainbow was purchased by Rex-Hide Industries and operates as a stand alone facility"),
}
WRONG = {  # the six wrong items that the reader also saw: company: (the owner offered, its line)
    "ORG-000138": ("ORG-001466", "was sold to Loctite Corporation"), "ORG-000196": ("ORG-001977", "Ravago Company, Goldsmith & Eggleton"),
    "ORG-000223": ("ORG-003876", "An MVP Group Company"), "ORG-000248": ("ORG-000003", "acquires the rubber lining division of Goodyear"),
    "ORG-001172": ("ORG-000961", "became a member of the Milacron"), "ORG-003471": ("ORG-003061", "is a subsidiary of PMC Global, Inc."),
}
READ = {"reader-answers.txt": "534cad16289701cb908bf80ff351184e101587b3fea5a2d6102f960879ed9b2d", "reader-packet.md": "7b9c2334ee7daec31330dda86a554fbdba92059bdffbe8463f1498927439a27d"}  # the packet and the answers of December 28, 2026
FOLDER = "provenance/owner-links-4-2026-12-28/"
NAMES = [FOLDER + n for n in [f"{k}.html" for k in RIGHT] + list(READ)]
COLUMNS = ["item", "org_id", "owner_id", "used", "line", "verdict", "reason", "reader", "read_on"]


def chosen(rows):
    """The builder used the sentences stated above, not another one from the same page."""
    require([(p["org_id"], p["owner_id"], p["quote"]) for p in rows] == [(k, o, q) for k, (o, _, q) in RIGHT.items()], "not the companies, owners and sentences stated here")


def as_read(name, raw):
    """The whole packet and all the answers are the ones of the reading, whatever INPUTS.sha256 says."""
    require(hashlib.sha256(raw).hexdigest() == READ[name], name + ": not the file of the reading")


def facts(base, head, rows, proof):
    """What the links may and may not change, read from the finished tables."""
    diff, now = C.changed(base, head, "organizations"), C.records(head, "organizations")
    require(diff.keys() == RIGHT.keys(), f"not the twelve companies: {sorted(diff.keys() ^ RIGHT.keys())}")
    for kid, (was, r, columns) in diff.items():
        require(columns <= {"parent_org_id", "ultimate_parent_name"} and not was["parent_org_id"] and (r["parent_org_id"], r["ultimate_parent_name"]) == RIGHT[kid][:2], kid + ": not linked as stated")
        require(r["status"] == now[RIGHT[kid][0]][1]["status"] == "active", kid + ": it or its owner is not active")
    shards = {now[kid][0] for kid in RIGHT}
    C.untouched(base, head, shards | {"evidence_" + s for s in shards} | {"archive_links.csv", "relationships.csv"})
    evidence = sorted((r for s in shards for r in C.added(base, head, "evidence_" + s)), key=lambda r: r["record_id"])
    require([(r["record_table"], r["record_id"], r["claim_type"], r["source_class"], r["source_ref"], r["claim_detail"], r["tier_effect"], r["created_by"]) for r in evidence]
            == [("organizations", p["org_id"], "parent", "own_site", p["page"], f"parent_org_id {RIGHT[p['org_id']][0]}; quote: {RIGHT[p['org_id']][2]}", "supports_C", O.L.LABEL) for p in rows], "not one evidence row for each link")
    require(sorted((r["from_org_id"], r["relationship_type"], r["to_org_id"], r["effective_from"]) for r in C.added(base, head, "relationships.csv"))
            == sorted((owner, "parent_of", kid, "") for kid, (owner, _, _) in RIGHT.items()), "not one new edge for each link")
    require(sorted((r["evidence_id"], r["archive_ref"], r["captured_at"]) for r in C.added(base, head, "archive_links.csv"))
            == sorted((e["evidence_id"], f"https://web.archive.org/web/{p['copy']}/{p['page']}", L.day(p["copy"])) for e, p in zip(evidence, rows)), "not one archive copy for each evidence row")
    require(proof == L.proofs(evidence, rows), "BINDING_PROOF.csv is not for these rows")


def readings(read, rows, asked, answers, held):
    """Google read twenty-one items, six of them wrong. Each reading is the saved answer word for word, about the records and the line that the saved packet showed. It called fifteen owned, three of which the batch leaves out, and none of the six."""
    require(all(list(r) == COLUMNS for r in read), "readings.csv does not have its nine columns")
    require([" | ".join((r["item"], r["verdict"], r["reason"])) for r in read] == answers.splitlines(), "readings.csv is not the saved answers")
    shown = dict(part.split("\n", 1) for part in asked.split("\n### ")[1:])
    require([r["item"] for r in read] == list(shown), "the readings are not for the items of the saved packet")
    page = {p["org_id"]: p for p in rows}
    require(sorted((r["org_id"], r["owner_id"], r["used"], r["line"]) for r in read) == sorted([(k, o, "yes", q) for k, (o, _, q) in RIGHT.items()] + [(k, o, "left out", q) for k, (o, q) in LEFT_OUT.items()]
            + [(k, o, "no", q) for k, (o, q) in WRONG.items()]), "not the twenty-one companies, owners and lines")
    for r in read:
        company, owner, proof, text = shown[r["item"]].split("\n")[:4]
        require(company.startswith(f"COMPANY RECORD: {held[r['org_id']][1]['legal_name']} | ") and owner.startswith(f"PROPOSED OWNER, as held: {held[r['owner_id']][1]['legal_name']} | "), r["item"] + ": the saved packet shows another record")
        require(text.startswith("THE TEXT: ") and r["line"] in text.removeprefix("THE TEXT: ") and (r["reader"], r["read_on"]) == ("gemini-helium-high", L.DAY), r["item"] + ": not the text, reader or day of the reading")
        if r["used"] == "yes":
            p = page[r["org_id"]]
            require(f"own page {p['page']}, archived {L.day(p['copy'])}" in proof, r["item"] + ": the saved packet shows another proof")
        require((r["verdict"] == "OWNED") == (r["used"] != "no"), r["item"] + ": the reader's verdict does not fit its use")


def main():
    a = C.arguments(__doc__)
    with C.commits(a.base, frozen=("tasks/owner-links-2026-", "tasks/owner-links-2-", "tasks/owner-links-3-")) as (base, head, built, scratch):
        listed = (HERE / "INPUTS.sha256").read_bytes().decode()
        proofs = C.inputs(listed, NAMES, a.store)
        for name, raw in proofs.items():  # the earlier builder reads a folder, so it gets the bytes that were checked
            (scratch / Path(name).name).write_bytes(raw)
        rows, proof, read = L.packet(scratch), C.rows(HERE / "BINDING_PROOF.csv"), C.rows(HERE / "readings.csv")
        asked, answers = (proofs[FOLDER + n].decode() for n in ("reader-packet.md", "reader-answers.txt"))
        require(rows == C.rows(HERE / "packet.csv"), "packet.csv is not what the pages give")
        chosen(rows)
        for name in READ:
            as_read(name, proofs[FOLDER + name])
        held = C.records(base, "organizations")
        facts(base, head, rows, proof)
        readings(read, rows, asked, answers, held)
        C.rebuilt(head, built, lambda: O.apply(built, rows))

        P = C.Planted()
        P.inputs(listed, NAMES, a.store)
        judge = lambda: facts(base, head, rows, proof)
        spoil = lambda why, name, change: P.refuse(why, lambda: C.damaged(head, name, change, judge))
        for kid, (owner, _, _) in RIGHT.items():
            shard = held[kid][0]
            for new in ({"parent_org_id": "ORG-000005"}, {"ultimate_parent_name": "Another Owner"}, {"website": "https://example.com"}):
                spoil("not linked as stated", shard, C.put("org_id", kid, **new))
            spoil("not one new edge", "relationships.csv", lambda r: None if (r["from_org_id"], r["to_org_id"]) == (owner, kid) else r)
            spoil("not one evidence row", "evidence_" + shard, lambda r: None if r["record_id"] == kid and r["created_by"] == L.LABEL else r)
            for org in (kid, owner):  # not active before the batch, and not after
                gone = C.put("org_id", org, status="closed")
                P.refuse("it or its owner is not active", lambda: C.damaged(base, held[org][0], gone, lambda: C.damaged(head, held[org][0], gone, judge)))
        spoil("not one archive copy", "archive_links.csv", C.put("evidence_id", proof[0]["evidence_id"], captured_at="2024-01-01"))
        spoil("not the twelve companies", held["ORG-000005"][0], C.put("org_id", "ORG-000005", notes=""))
        spoil("added, lost or moved", held["ORG-000005"][0], C.drop("org_id", "ORG-000005"))
        spoil("the batch does not touch", "sites_OH.csv", C.put("site_id", "SITE-000102", notes=""))
        P.refuse("not for these rows", lambda: facts(base, head, rows, [proof[0] | {"quote_offset": "1"}, *proof[1:]]))
        def using(kid, sentence):
            keep = L.PAGES[kid]
            L.PAGES[kid] = (*keep[:3], sentence)
            try:
                chosen(L.packet(scratch))
            finally:
                L.PAGES[kid] = keep
        for kid, (_, _, quote) in RIGHT.items():
            P.refuse("the sentence 0 times", lambda: using(kid, "was acquired by Another Holding Corp."))
            text = M.gate.capture_text((scratch / f"{kid}.html").read_bytes()).replace(quote, "\n")
            real = next(t for t in (text[i:i + 40] for i in range(len(text))) if len(t) == 40 and "\n" not in t and text.count(t) == 1)
            P.refuse("sentences stated here", lambda: using(kid, real))  # words that the page has, but not the ones that name the owner
        for swap in ({"owner_id": "ORG-000005"}, {"org_id": "ORG-000005"}):
            P.refuse("sentences stated here", lambda: chosen([rows[0] | swap, *rows[1:]]))
        P.refuse("sentences stated here", lambda: chosen(rows[1:]))
        for name in READ:
            raw = proofs[FOLDER + name]
            for spoiled in (raw + b"The answer to Q01 is OWNED.\n", raw.replace(b"SOLD", b"UNSURE"), raw.replace(b"THE TEXT: ", b"THE TEXT: Sold in 2026. ") if b"THE TEXT: " in raw else raw[:-2]):
                P.refuse("not the file of the reading", lambda: as_read(name, spoiled))

        def seen(why, n, packet=asked, said=None, **new):
            P.refuse(why, lambda: readings([r | new if i == n else r for i, r in enumerate(read)], rows, packet, answers if said is None else said, held))
        for n, r in enumerate(read):
            flip = "OWNED" if r["used"] == "no" else "SOLD"
            seen("does not fit its use", n, said=answers.replace(f"{r['item']} | {r['verdict']}", f"{r['item']} | {flip}"), verdict=flip)
            seen("not the saved answers", n, verdict=flip)
            for wrong in ({"owner_id": "ORG-000005"}, {"line": "THE TEXT"}, {"line": ""}, {"line": r["line"][:12]}, {"used": "no" if r["used"] == "left out" else "left out"}):
                seen("not the twenty-one companies, owners and lines", n, **wrong)
            seen("not the text, reader or day", n, read_on="2026-01-01")
            part = next(x for x in asked.split("\n### ")[1:] if x.startswith(r["item"] + "\n"))
            seen("not the text, reader or day", n, packet=asked.replace(part, part.replace(r["line"], "Another line")))
            for start in ("COMPANY RECORD: ", "PROPOSED OWNER, as held: "):
                seen("shows another record", n, packet=asked.replace(part, part.replace(start, start + "Another ", 1)))
            if r["used"] == "yes":
                seen("shows another proof", n, packet=asked.replace(part, part.replace("own page ", "own page https://example.com/", 1)))
    print(f"PASS {len(rows)} links, each on a page read again; data/ rebuilt byte for byte; {P.done()} planted errors refused")


if __name__ == "__main__":
    main()
