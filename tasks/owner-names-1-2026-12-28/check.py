#!/usr/bin/env python3
"""Check the owner names at HEAD.

  check.py --base REF --store DIR

It reads the saved pages and the second reader's packet and answers again, builds data/ from the base byte for byte, and reads the finished tables without the builder."""
import hashlib, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path[:0] = [str(HERE), str(ROOT / "scripts")]
import batch_check as C  # noqa: E402
import names as N  # noqa: E402
L, M, require = N.L, N.M, C.require
RIGHT = {  # stated here again, not read from the builder: company: (its owner's name, the sentence that says so)
    "ORG-000431": ("Masco Corporation", "In 2017, Mercury Plastics became part of Masco Corporation"),
    "ORG-000473": ("CRH plc", "Our parent company, CRH, is a fortune 500 organization"),
    "ORG-000556": ("AESSE Investments, Ltd.", "SACO AEI Polymers is part of a global conglomerate of companies owned by AESSE Investments, Ltd."),
    "ORG-000683": ("Arkema S.A.", "As part of Arkema, a global leader in specialty materials, Bostik"),
    "ORG-000698": ("BASF SE", "BASF Corporation, headquartered in Florham Park, New Jersey, is the North American affiliate of BASF SE"),
    "ORG-000907": ("Illinois Tool Works Inc.", "Evercoat, part of Illinois Tool Works Inc. (ITW)"),
    "ORG-000979": ("Nihon Plast Co., Ltd.", "is a Tier 1 automotive supplier and a wholly owned subsidiary of Nihon Plast Co., Ltd."),
    "ORG-000983": ("Flexible Packaging Partners", "the company was acquired by Flexible Packaging Partners (FPP) in February 2025"),
    "ORG-001108": ("Sekisui Kasei Co., Ltd.", "Sekisui Kasei U.S.A. Inc., a subsidiary of Sekisui Kasei Co., Ltd."),
    "ORG-001115": ("Silgan Holdings Inc.", "Silgan Plastics is part of the Silgan Holdings family of companies."),
    "ORG-001193": ("Audia Group", "Washington Penn is part of the Audia group of companies."),
    "ORG-001532": ("Heraeus Group", "In 2021, Norwood Medical was acquired by the Heraeus Group"),
    "ORG-001893": ("Grupo Verzatec", "now operating as part of Grupo Verzatec, SeaGate Plastics"),
    "ORG-002039": ("TER Group", "# employees 2025: 516 owned by Ter Group"),
    "ORG-002135": ("Tidal Vision", "ASI is part of Tidal Vision"),
}
LEFT_OUT = {  # items that the batch leaves out: company: (the name offered, its line, the reader's verdict)
    "ORG-000265": ("CCL Industries Inc.", "As part of CCL Industries, CCL Label is the global leader in premium labeling", "OWNED"),  # another company controls that owner
    "ORG-000438": ("Orbia", "As part of Orbia, Vestolit delivers globally through nine production sites", "OWNED"),  # another company controls that owner
    "ORG-001690": ("Alexium International", "Microtek Laboratories, now part of Alexium International", "OWNED"),  # another company controls that owner
    "ORG-000251": ("Ningbo Shuangma Machinery Industry Co., Ltd.", "BOLE Machinery is a unit of Chenglu Group which is a subsidiary of Ningbo Shuangma Machinery Industry Co. Ltd.", "OWNED"),
    "ORG-000257": ("Alpek", "As part of Alpek, we are backed by a global industrial group", "UNSURE"),
    "ORG-000817": ("Elite Biomedical Solutions", "As a subsidiary of Elite Biomedical Solutions", "OWNED"),
    "ORG-000900": ("Hunkar Technologies, Inc.", "In May of 2014 ILC was acquired by Hunkar Technologies, Inc.", "OWNED"),
    "ORG-001106": ("Seidensha Electronics Co., Ltd.", "SEDECO USA was founded in November, 2005 and is the North American subsidiary of Seidensha Electronics Co., Ltd.", "OWNED"),
}
WRONG = {  # the wrong items that the reader also saw: company: (the name offered, its line)
    "ORG-000138": ("Loctite Corporation", "was sold to Loctite Corporation"), "ORG-000248": ("Goodyear Tire & Rubber Co.", "acquires the rubber lining division of Goodyear"),
    "ORG-000846": ("Fletcher Building, Ltd.", "In 2007, Fletcher Building, Ltd. acquires Formica Group"), "ORG-000927": ("Bosch", "2019 Foundation of the PreBo joint venture with Bosch"),
    "ORG-001172": ("Milacron", "became a member of the Milacron"),
}
READ = {"reader-packet.md": "b0632a2a12efe9e72ac26b4f5210f9ed23969952448ed2a4928a86eec27dbf30", "reader-answers.txt": "81ed7514039d08b2d00cb1bdcd093c532bd62fa8c917cd21131ca5b14065f904"}  # the packet and the answers of December 28, 2026
FOLDER = "provenance/owner-names-1-2026-12-28/"
NAMES = [FOLDER + n for n in [f"{k}.html" for k in RIGHT] + sorted(READ)]
COLUMNS = ["item", "org_id", "owner", "used", "line", "verdict", "reason", "reader", "read_on"]


def chosen(rows):
    """The builder used the sentences stated above, not another one from the same page."""
    require([(p["org_id"], p["owner"], p["quote"]) for p in rows] == [(k, *v) for k, v in RIGHT.items()], "not the companies, owners and sentences stated here")


def as_read(name, raw):
    """The whole packet and all the answers are the ones of the reading, whatever INPUTS.sha256 says."""
    require(hashlib.sha256(raw).hexdigest() == READ[name], name + ": not the file of the reading")


def facts(base, head, rows, proof):
    """What the names may and may not change, read from the finished tables."""
    diff = C.changed(base, head, "organizations")
    require(diff.keys() == RIGHT.keys(), f"not the companies of this batch: {sorted(diff.keys() ^ RIGHT.keys())}")
    for kid, (was, r, columns) in diff.items():
        require(columns == {"ultimate_parent_name"} and (was["ultimate_parent_name"], r["ultimate_parent_name"], r["parent_org_id"]) == ("", RIGHT[kid][0], ""), kid + ": not named as stated")
        require(r["status"] == "active", kid + ": not active")
    now = C.records(head, "organizations")
    shards = {now[kid][0] for kid in RIGHT}
    C.untouched(base, head, shards | {"evidence_" + s for s in shards} | {"archive_links.csv"})
    evidence = sorted((r for s in shards for r in C.added(base, head, "evidence_" + s)), key=lambda r: r["record_id"])
    require([(r["record_table"], r["record_id"], r["claim_type"], r["source_class"], r["source_ref"], r["claim_detail"], r["tier_effect"], r["created_by"]) for r in evidence]
            == [("organizations", p["org_id"], "parent", "own_site", p["page"], f"ultimate_parent_name {RIGHT[p['org_id']][0]}; quote: {RIGHT[p['org_id']][1]}", "supports_C", L.LABEL) for p in rows], "not one evidence row for each name")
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
        require(company.startswith(f"COMPANY RECORD: {held[r['org_id']][1]['legal_name']} | ") and owner == f"OWNER NAME: {r['owner']}", r["item"] + ": the saved packet shows another record or name")
        require(text.startswith("THE TEXT: ") and r["line"] in text.removeprefix("THE TEXT: ") and (r["reader"], r["read_on"]) == ("gemini-helium-high", L.DAY), r["item"] + ": not the text, reader or day of the reading")
        require(r["used"] != "yes" or source == f"PAGE: {page[r['org_id']]['page']}", r["item"] + ": the saved packet shows another page")
        require(r["verdict"] == LEFT_OUT[r["org_id"]][2] if r["used"] == "left out" else (r["verdict"] == "OWNED") == (r["used"] == "yes"), r["item"] + ": the reader's verdict does not fit its use")


def main():
    a = C.arguments(__doc__)
    with C.commits(a.base, frozen=("tasks/owner-links-",)) as (base, head, built, scratch):
        listed = (HERE / "INPUTS.sha256").read_bytes().decode()
        proofs = C.inputs(listed, NAMES, a.store)
        for name, raw in proofs.items():  # the earlier builder reads a folder, so it gets the bytes that were checked
            (scratch / Path(name).name).write_bytes(raw)
        rows, proof, read = N.packet(scratch), C.rows(HERE / "BINDING_PROOF.csv"), C.rows(HERE / "readings.csv")
        asked, answers = (proofs[FOLDER + n].decode() for n in ("reader-packet.md", "reader-answers.txt"))
        require(rows == C.rows(HERE / "packet.csv"), "packet.csv is not what the pages give")
        chosen(rows)
        for name in READ:
            as_read(name, proofs[FOLDER + name])
        held = C.records(base, "organizations")
        facts(base, head, rows, proof)
        readings(read, rows, asked, answers, held)
        C.rebuilt(head, built, lambda: N.apply(built, rows))

        P = C.Planted()
        P.inputs(listed, NAMES, a.store)
        judge = lambda: facts(base, head, rows, proof)
        spoil = lambda why, name, change: P.refuse(why, lambda: C.damaged(head, name, change, judge))
        for kid in RIGHT:
            shard = held[kid][0]
            for new in ({"ultimate_parent_name": "Another Owner"}, {"parent_org_id": "ORG-000005"}, {"website": "https://example.com"}):
                spoil("not named as stated", shard, C.put("org_id", kid, **new))
            spoil("not one evidence row", "evidence_" + shard, lambda r: None if r["record_id"] == kid and r["created_by"] == L.LABEL else r)
            gone = C.put("org_id", kid, status="closed")  # not active before the batch, and not after
            P.refuse("not active", lambda: C.damaged(base, shard, gone, lambda: C.damaged(head, shard, gone, judge)))
        spoil("not one archive copy", "archive_links.csv", C.put("evidence_id", proof[0]["evidence_id"], captured_at="2024-01-01"))
        spoil("not the companies of this batch", held["ORG-000005"][0], C.put("org_id", "ORG-000005", notes=""))
        spoil("added, lost or moved", held["ORG-000005"][0], C.drop("org_id", "ORG-000005"))
        spoil("the batch does not touch", "sites_OH.csv", C.put("site_id", "SITE-000102", notes=""))
        P.refuse("not for these rows", lambda: facts(base, head, rows, [proof[0] | {"quote_offset": "1"}, *proof[1:]]))
        def using(kid, sentence):
            keep = L.PAGES[kid]
            L.PAGES[kid] = (*keep[:3], sentence)
            try:
                chosen(N.packet(scratch))
            finally:
                L.PAGES[kid] = keep
        for kid, (_, quote) in RIGHT.items():
            P.refuse("the sentence 0 times", lambda: using(kid, "was acquired by Another Holding Corp."))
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
    print(f"PASS {len(rows)} owner names, each on a page read again; data/ rebuilt byte for byte; {P.done()} planted errors refused")


if __name__ == "__main__":
    main()
