#!/usr/bin/env python3
"""Check the owner names and links at HEAD.

  check.py --base REF --store DIR

It reads the saved pages and the second reader's packet and answers again, builds data/ from the base byte for byte, and reads the finished tables without the builder."""
import hashlib, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path[:0] = [str(HERE), str(ROOT / "scripts")]
import batch_check as C  # noqa: E402
import owners5 as B  # noqa: E402
L, N, M, require = B.L, B.N, B.M, C.require
RIGHT = {  # stated here again, not read from the builder: company: (its owner's name or record, the sentence that says so)
    "ORG-000823": ("SIMONA AG", "Boltaron became a division of SIMONA AG"),
    "ORG-000900": ("Hunkar Technologies, Inc.", "In May of 2014 ILC was acquired by Hunkar Technologies, Inc."),
    "ORG-001117": ("TOPPAN Holdings Inc.", "TOPPAN Packaging Americas is part of TOPPAN Holdings Inc."),
    "ORG-001137": ("Brodie Generational Capital Partners, LLC", "Cohesive Components is owned by Brodie Generational Capital Partners"),
    "ORG-001818": ("Gapi S.p.A.", "We are a fully owned subsidiary of Gapi S.p.A. located in Castelli Calepio Italy."),
    "ORG-002193": ("SIMONA AG", "SIMONA AMERICA Industries is a subsidiary of SIMONA AG"),
    "ORG-002738": ("Compagnie de Saint-Gobain", "We are a subsidiary of Saint-Gobain"),
    "ORG-003232": ("Georg Fischer AG", "GF Building Flow Solutions , formerly Uponor, is a division of the international industrial corporation GF"),
    "ORG-003235": ("Consolidated Pipe & Supply Company, Inc.", "In 2017, High Country Fusion became a subsidiary of Birmingham, Alabama-based Consolidated Pipe & Supply (CPS)."),
    "ORG-003286": ("Altec, Inc.", "Altec, Inc. is the holding company for Altec Industries, Global Rental"),
    "ORG-003392": ("GPGI, Inc.", "Husky Technologies™ operates as a wholly owned subsidiary of GPGI, Inc."),
    "ORG-003750": ("Heatcon, Inc.", "HEATCON Composite Systems becomes a subsidiary of Heatcon, Inc."),
    "ORG-004109": ("McLaughlin Family Companies", "Owned by McLaughlin Family Companies"),
    "ORG-004127": ("ORG-007202", "Pol-Tex, a division of Poly-America, L.P."),
    "ORG-004150": ("Ali Group", "our parent company, the Ali Group, provides us with support and backing"),
    "ORG-004449": ("Trent Capital Partners", "2024 Trent Capital Partners acquires full ownership of Microporous LLC"),
    "ORG-004904": ("Zippertubing Company", "Accessible Products Company is just one division of the world wide family of companies owned by the Zippertubing Company, headquartered in Chandler Arizona."),
    "ORG-005107": ("J.B. Poindexter & Co.", "As a subsidiary of J.B. Poindexter & Co."),
    "ORG-005110": ("Khorporate Holdings, Inc.", "Mossberg Industries, Inc., a wholly-owned subsidiary of Khorporate Holdings, Inc."),
    "ORG-006119": ("Mitsuboshi Belting Ltd.", "As the North American division of Mitsuboshi Belting Ltd., we proudly manufacture and distribute premium power transmission belts"),
    "ORG-007037": ("Berkshire Hathaway Inc.", "the company was sold to CTB, Inc., a Berkshire Hathaway Company, in 2010."),
    "ORG-007043": ("Iida Industry Co., Ltd.", "Our parent company, Iida Industry Co., was founded in 1954 in Nagoya, Japan."),
    "ORG-007053": ("Husco", "Mayfair Plastics was acquired by Husco in 2026"),
    "ORG-007435": ("TransDigm Group, Inc.", "In 2018 we are acquired by The Transdigm Group, Inc."),
    "ORG-007440": ("Toray Industries, Inc.", "our acquisition by Toray Industries Inc in July 2018"),
}
LEFT_OUT = {  # items that the batch leaves out: company: (the name offered, its line, the reader's verdict)
    "ORG-001078": ("ORG-007065", "Our parent company, RheTech, is dedicated to innovation in thermoplastics", "OWNED"),
    "ORG-000420": ("SAIP Advanced Polyurethane Equipment", "SAIP Advance Polyurethane Equipment Accelerates Global Expansion by Acquiring a Majority Interest in Linden Polyurethane", "OWNED"),
    "ORG-002739": ("aluplast", "Chelsea was acquired by aluplast in 2017.", "OWNED"),
    "ORG-007065": ("HEXPOL Compounding", "2015 RheTech Inc. acquired by HEXPOL Compounding.", "NOT_TOP"),
    "ORG-004518": ("Universal Photonics, Inc.", "JH Rhodes Company, Inc. is a subsidiary of Universal Photonics, Inc.", "OWNED"),
    "ORG-003365": ("Thermal Product Solutions", "Wisconsin Oven is owned by Thermal Product Solutions", "OWNED"),
    "ORG-001815": ("Fukuvi Chemical Industry Co., Ltd.", "Fukuvi USA is a subsidiary of Fukuvi Chemical Industry Co., Ltd.", "OWNED"),
    "ORG-003187": ("Global Materials, Inc.", "Specialty Materials is acquired by Global Materials", "OWNED"),
    "ORG-001145": ("Sandusky Technologies, LLC", "Techniform Industries a Division of Sandusky Technologies, LLC", "OWNED"),
}
WRONG = {  # the wrong items that the reader also saw: company: (the name offered, its line)
    "ORG-000927": ("Bosch", "2019 Foundation of the PreBo joint venture with Bosch"),
    "ORG-001172": ("Milacron", "became a member of the Milacron"),
    "ORG-000248": ("Goodyear Tire & Rubber Co.", "acquires the rubber lining division of Goodyear"),
    "ORG-000846": ("Fletcher Building, Ltd.", "In 2007, Fletcher Building, Ltd. acquires Formica Group"),
    "ORG-000138": ("Loctite Corporation", "was sold to Loctite Corporation"),
}
READ = {"reader-packet.md": "5464a6720c1546b3f947e4810d926b3100cbe0645c18f9d29bf22fce72e9d468", "reader-answers.txt": "1c6bc67a2d11d8540c9c226cc1d149ad0f65f9d0f3e7c167b56b6c52d9607d41"}  # the packet and the answers of December 28, 2026
FOLDER = "provenance/owners-5-2026-12-28/"
NAMES = [FOLDER + n for n in [f"{k}.html" for k in RIGHT] + sorted(READ)]
COLUMNS = ["item", "org_id", "owner", "used", "line", "verdict", "reason", "reader", "read_on"]


def chosen(rows):
    """The builder used the sentences stated above, not another one from the same page."""
    require([(p["org_id"], p["owner"], p["quote"]) for p in rows] == [(k, *v) for k, v in RIGHT.items()], "not the companies, owners and sentences stated here")


def as_read(name, raw):
    """The whole packet and all the answers are the ones of the reading, whatever INPUTS.sha256 says."""
    require(hashlib.sha256(raw).hexdigest() == READ[name], name + ": not the file of the reading")


def facts(base, head, rows, proof):
    """What the names and links may and may not change, read from the finished tables."""
    diff, now = C.changed(base, head, "organizations"), C.records(head, "organizations")
    links = {kid: owner for kid, (owner, _) in RIGHT.items() if owner in now}
    require(diff.keys() == RIGHT.keys(), f"not the companies of this batch: {sorted(diff.keys() ^ RIGHT.keys())}")
    for kid, (was, r, columns) in diff.items():
        field, other = ("parent_org_id", "ultimate_parent_name")[::1 if kid in links else -1]  # a link leaves the owner at the top blank here: neither owner's record names one
        require(columns == {field} and (was[field], r[field], r[other]) == ("", RIGHT[kid][0], ""), kid + ": not named or linked as stated")
        require(r["status"] == "active" and (kid not in links or now[links[kid]][1]["status"] == "active"), kid + ": it or its owner is not active")
    shards = {now[kid][0] for kid in RIGHT}
    C.untouched(base, head, shards | {"evidence_" + s for s in shards} | {"archive_links.csv", "relationships.csv"})
    evidence = sorted((r for s in shards for r in C.added(base, head, "evidence_" + s)), key=lambda r: r["record_id"])
    require([(r["record_table"], r["record_id"], r["claim_type"], r["source_class"], r["source_ref"], r["claim_detail"], r["tier_effect"], r["created_by"]) for r in evidence]
            == [("organizations", p["org_id"], "parent", "own_site", p["page"], f"{'parent_org_id' if p['org_id'] in links else 'ultimate_parent_name'} {RIGHT[p['org_id']][0]}; quote: {RIGHT[p['org_id']][1]}", "supports_C", L.LABEL) for p in rows], "not one evidence row for each owner")
    require(sorted((r["from_org_id"], r["relationship_type"], r["to_org_id"], r["effective_from"]) for r in C.added(base, head, "relationships.csv")) == sorted((o, "parent_of", k, "") for k, o in links.items()), "not one new edge for each link")
    require(sorted((r["evidence_id"], r["archive_ref"], r["captured_at"]) for r in C.added(base, head, "archive_links.csv"))
            == sorted((e["evidence_id"], f"https://web.archive.org/web/{p['copy']}/{p['page']}", L.day(p["copy"])) for e, p in zip(evidence, rows)), "not one archive copy for each evidence row")
    require(proof == N.proofs(evidence, rows), "BINDING_PROOF.csv is not for these rows")


def readings(read, rows, asked, answers, held):
    """Google read the items blind, all labelled alike. Each reading is the saved answer word for word, about the record, the name, the page and the line that the saved packet showed. It called every used one owned, and none of the wrong ones."""
    require(all(list(r) == COLUMNS for r in read), "readings.csv does not have its nine columns")
    require([" | ".join((r["item"], r["verdict"], r["reason"])) for r in read] == answers.splitlines(), "readings.csv is not the saved answers")
    shown = dict(part.split("\n", 1) for part in asked.split("\n### ")[1:])
    require([r["item"] for r in read] == list(shown), "the readings are not for the items of the saved packet")
    page = {p["org_id"]: p for p in rows}
    require(sorted((r["org_id"], r["owner"], r["used"], r["line"]) for r in read) == sorted([(k, o, "yes", q) for k, (o, q) in RIGHT.items()] + [(k, o, "left out", q) for k, (o, q, _) in LEFT_OUT.items()] + [(k, o, "no", q) for k, (o, q) in WRONG.items()]), "not the companies, names and lines of the reading")
    for r in read:
        company, owner, source, text = shown[r["item"]].split("\n")[:4]
        require(company.startswith(f"COMPANY RECORD: {held[r['org_id']][1]['legal_name']} | ") and owner == "OWNER NAME: " + (f"{held[r['owner']][1]['legal_name']} (direct owner)" if r["owner"] in held else f"{r['owner']} (owner at the top)"), r["item"] + ": the saved packet shows another record or name")
        require(text.startswith("THE TEXT: ") and r["line"] in text.removeprefix("THE TEXT: ") and (r["reader"], r["read_on"]) == ("gemini-helium-high", L.DAY), r["item"] + ": not the text, reader or day of the reading")
        require(r["used"] != "yes" or source == f"PAGE: {page[r['org_id']]['page']}", r["item"] + ": the saved packet shows another page")
        require(r["verdict"] == LEFT_OUT[r["org_id"]][2] if r["used"] == "left out" else (r["verdict"] == "OWNED") == (r["used"] == "yes"), r["item"] + ": the reader's verdict does not fit its use")


def main():
    a = C.arguments(__doc__)
    with C.commits(a.base, frozen=("tasks/owner-links-", "tasks/owner-names-")) as (base, head, built, scratch):
        listed = (HERE / "INPUTS.sha256").read_bytes().decode()
        proofs = C.inputs(listed, NAMES, a.store)
        for name, raw in proofs.items():  # the earlier builder reads a folder, so it gets the bytes that were checked
            (scratch / Path(name).name).write_bytes(raw)
        rows, proof, read = B.packet(scratch), C.rows(HERE / "BINDING_PROOF.csv"), C.rows(HERE / "readings.csv")
        asked, answers = (proofs[FOLDER + n].decode() for n in ("reader-packet.md", "reader-answers.txt"))
        require(rows == C.rows(HERE / "packet.csv"), "packet.csv is not what the pages give")
        chosen(rows)
        for name in READ:
            as_read(name, proofs[FOLDER + name])
        held = C.records(base, "organizations")
        facts(base, head, rows, proof)
        readings(read, rows, asked, answers, held)
        C.rebuilt(head, built, lambda: B.apply(built, rows))

        P = C.Planted()
        P.inputs(listed, NAMES, a.store)
        judge = lambda: facts(base, head, rows, proof)
        spoil = lambda why, name, change: P.refuse(why, lambda: C.damaged(head, name, change, judge))
        for kid in RIGHT:
            shard = held[kid][0]
            for new in ({"ultimate_parent_name": "Another Owner"}, {"parent_org_id": "ORG-000005"}, {"website": "https://example.com"}):
                spoil("not named or linked as stated", shard, C.put("org_id", kid, **new))
            spoil("not one evidence row", "evidence_" + shard, lambda r: None if r["record_id"] == kid and r["created_by"] == L.LABEL else r)
            gone = C.put("org_id", kid, status="closed")  # not active before the batch, and not after
            P.refuse("is not active", lambda: C.damaged(base, shard, gone, lambda: C.damaged(head, shard, gone, judge)))
        for kid, (owner, _) in RIGHT.items():
            if owner in held:
                closed = C.put("org_id", owner, status="closed")  # the owner, on both sides
                P.refuse("is not active", lambda: C.damaged(base, held[owner][0], closed, lambda: C.damaged(head, held[owner][0], closed, judge)))
                spoil("not one new edge", "relationships.csv", lambda r: None if r["to_org_id"] == kid else r)
                spoil("not one new edge", "relationships.csv", C.put("to_org_id", kid, from_org_id="ORG-000005"))
        spoil("not one archive copy", "archive_links.csv", C.put("evidence_id", proof[0]["evidence_id"], captured_at="2024-01-01"))
        spoil("not the companies of this batch", held["ORG-000005"][0], C.put("org_id", "ORG-000005", notes=""))
        spoil("added, lost or moved", held["ORG-000005"][0], C.drop("org_id", "ORG-000005"))
        spoil("the batch does not touch", "sites_OH.csv", C.put("site_id", "SITE-000102", notes=""))
        P.refuse("not for these rows", lambda: facts(base, head, rows, [proof[0] | {"quote_offset": "1"}, *proof[1:]]))
        def using(kid, sentence):
            keep = B.PAGES[kid]
            B.PAGES[kid] = (*keep[:3], sentence)
            try:
                chosen(B.packet(scratch))
            finally:
                B.PAGES[kid] = keep
        for kid, (_, quote) in RIGHT.items():
            P.refuse("does not have the sentence", lambda: using(kid, "was acquired by Another Holding Corp."))
            text = M.gate.capture_text((scratch / f"{kid}.html").read_bytes()).replace(quote, "\n")
            real = next(t for t in (text[i:i + 40] for i in range(len(text))) if len(t) == 40 and "\n" not in t and text.count(t) == 1)
            P.refuse("sentences stated here", lambda: using(kid, real))  # words that the page has, but not the ones that name the owner
        for swap in ({"owner": "Another Owner"}, {"org_id": "ORG-000005"}):
            P.refuse("sentences stated here", lambda: chosen([rows[0] | swap, *rows[1:]]))
        P.refuse("sentences stated here", lambda: chosen(rows[1:]))
        for name in READ:
            raw = proofs[FOLDER + name]
            for spoiled in (raw + b"The answer to Q01 is OWNED.\n", raw.replace(b"SOLD", b"UNSURE"), raw.replace(b"THE TEXT: ", b"THE TEXT: Sold in 2026. ") if b"THE TEXT: " in raw else raw[:-2]):
                P.refuse("not the file of the reading", lambda: as_read(name, spoiled))

        def seen(why, n, packet=asked, said=None, **new):
            P.refuse(why, lambda: readings([r | new if i == n else r for i, r in enumerate(read)], rows, packet, answers if said is None else said, held))
        for n, r in enumerate(read):
            flip = "SOLD" if r["verdict"] == "OWNED" else "OWNED"
            seen("does not fit its use", n, said=answers.replace(f"{r['item']} | {r['verdict']}", f"{r['item']} | {flip}"), verdict=flip)
            seen("not the saved answers", n, verdict=flip)
            for wrong in ({"owner": "Another Owner"}, {"line": "THE TEXT"}, {"line": ""}, {"line": r["line"][:12]}, {"used": "maybe"}):
                seen("not the companies, names and lines", n, **wrong)
            seen("not the text, reader or day", n, read_on="2026-01-01")
            part = next(x for x in asked.split("\n### ")[1:] if x.startswith(r["item"] + "\n"))
            seen("not the text, reader or day", n, packet=asked.replace(part, part.replace(r["line"], "Another line")))
            for start in ("COMPANY RECORD: ", "OWNER NAME: "):
                seen("shows another record or name", n, packet=asked.replace(part, part.replace(start, start + "Another ", 1)))
            if r["used"] == "yes":
                seen("shows another page", n, packet=asked.replace(part, part.replace("PAGE: ", "PAGE: https://example.com/", 1)))
    print(f"PASS {len(rows)} owners, each on a page read again; data/ rebuilt byte for byte; {P.done()} planted errors refused")


if __name__ == "__main__":
    main()
