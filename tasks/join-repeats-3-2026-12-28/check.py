#!/usr/bin/env python3
"""Check the three joined companies and their plants at HEAD.

  check.py --base REF --store DIR

It needs pdftotext."""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path[:0] = [str(HERE), str(ROOT / "scripts")]
import batch_check as C  # noqa: E402
import join as N  # noqa: E402
require, DAY = C.require, "2026-12-28"
RIGHT = {  # stated here again, not read from the builder: the company, the status, its date, the repeat plant and its place, the plant that stays and its place, the company's EPA numbers after
    "ORG-002571": ("ORG-002616", "merged", DAY, "SITE-002559", ("416 School Lane", "Norristown", "PA"), "SITE-002605", ("435 School Ln.", "Plymouth Meeting", "PA"), {"110000961086", "110041235703"}),
    "ORG-002457": ("ORG-002462", "acquired", "2015-12-08", "SITE-002441", ("149 Devereaux Dr.", "Latrobe", "PA"), "SITE-002446", ("149 Devereux Dr.", "Latrobe", "PA"), {"110059180693", "110070266269"}),
    "ORG-002063": ("ORG-000717", "acquired", "2016-09-12", "SITE-002062", ("980 Deneen Ave", "Monroe", "OH"), "SITE-000775", ("980 Deneen Ave.", "Monroe", "OH"), set()),
}
TO = {"ORG-002063": "ORG-006250"}  # KLW points to its buyer, BWAY, whose own record points to Mauser
NAMES = {"ORG-002457": "Ci Medical Technologies"}  # the trade name it gains
PERMIT = ("EVD-410569", "SITE-002559", "NPDES:PA0050016", "at 416 SCHOOL LANE, NORRISTOWN, PA")  # EPA's side of the permit that ties Optinova's two streets
PAGES, ITA = "provenance/join-repeats-3-2026-12-28/", "raw/osha/2026-11-22-archive-snapshot/raw/ita/ITA_300A_Summary_Data_2025_partial.csv"
SHOWN = {  # the words that each proof must have, in order
    "ORG-002571": [("optinova-factsheet.pdf", "Applicant Name Optinova Valley Forge Inc. Facility Name Optinova Plymouth Meeting Facility Applicant Address 435 School Lane Facility Address 435 School Lane"),
                   ("optinova-factsheet.pdf", "NPDES Permit No. PA0050016 Optinova Plymouth Meeting")],
    "ORG-002457": [("3025390", "company_name: Technimark; establishment_name: Classic Industries; address: 149 Devereux Drive, Latrobe, PA 15650"),
                   ("biospace-ci.html", "Ci Medical was founded in 1971 as Classic Industries, Inc."), ("technimark-ci.html", "Technimark acquires Ci Medical Technologies 8 December, 2015")],
    "ORG-002063": [("klw-bway-prnewswire.html", "ATLANTA , Sept. 12, 2016 /PRNewswire/ -- BWAY Corporation, a Stone Canyon Industries, LLC company and leading North American manufacturer of rigid metal and plastic containers, "
                    "announced today that it acquired KLW Plastics from KODA Enterprises Group"), ("klw-bway-prnewswire.html", "KLW Plastics is headquartered in Monroe, Ohio"),
                   ("3116144", "company_name: Mauser Packaging Solutions; establishment_name: BWAY Corporation-Monroe; address: 980 Deneen Ave., Monroe, OH 45050")],
}
FILES = [PAGES + n for n in ("biospace-ci.html", "klw-bway-prnewswire.html", "optinova-factsheet.pdf", "technimark-ci.html")] + [ITA]
MAY = {"gone": {"status", "status_date", "successor_org_id", "last_verified", "sources", "notes"}, "company": {"notes"}, "repeat": {"operating_status", "last_verified", "sources", "notes"}, "stays": {"last_verified", "sources", "notes"}}


def shown(read):
    """The proofs hold the words stated here, and the builder rests on those and no others."""
    for old, want in SHOWN.items():
        require([(Path(p).name if p != ITA else at.split()[-1], words) for p, at, words in N.JOINS[old][7]] == want, old + ": the builder rests on other proof than the one stated")
        for name, words in want:
            text = read[ITA].get(name, "") if name.isdigit() else read[PAGES + name]
            require(words == text if name.isdigit() else words in text, f"{old}: {name} does not show it")


def facts(base, head):
    C.untouched(base, head, {"organizations_NC.csv", "organizations_OH.csv", "organizations_PA.csv", "sites_OH.csv", "sites_PA.csv", "registry_links.csv", "relationships.csv"})
    orgs, sites = C.changed(base, head, "organizations"), C.changed(base, head, "sites")
    require(orgs.keys() == {i for o, r in RIGHT.items() for i in (o, r[0])} and sites.keys() == {i for r in RIGHT.values() for i in (r[3], r[5])}, "not the records stated")
    links = {}
    for r in C.rows(C.within(head, "registry_links.csv")):
        links.setdefault((r["org_id"], r["site_id"]), set()).add(r["registry_id"])
    for old, (new, status, day, again, at, stays, held, numbers) in RIGHT.items():
        for i, (a, b, cols), part, other in ((old, orgs[old], "gone", new), (new, orgs[new], "company", old), (again, sites[again], "repeat", stays), (stays, sites[stays], "stays", again)):
            require(cols == MAY[part] | ({"trade_names"} if part == "gone" and old in NAMES else set()), f"{i}: changed {sorted(cols)}")
            require(b["notes"].startswith(a["notes"].rstrip()) and b["sources"].startswith(a["sources"]), i + ": an old note or source went")
            require(other in b["notes"][len(a["notes"].rstrip()):], i + ": its note does not name the other record")
            require(b["last_verified"] == DAY or part == "company", i + ": not dated")
        gone, twin, kept = orgs[old][1], sites[again][1], sites[stays][1]
        require((gone["status"], gone["status_date"], gone["successor_org_id"], orgs[new][1]["status"]) == (status, day, TO.get(old, new), "active"), old + ": does not point to its company")
        require(old not in NAMES or gone["trade_names"].split("; ") == [*filter(None, orgs[old][0]["trade_names"].split("; ")), NAMES[old]], old + ": its later name is not a trade name")
        require(old not in TO or [C.records(head, "organizations")[TO[old]][1][k] for k in ("status", "successor_org_id")] == ["merged", new], old + ": its buyer does not lead to its company")
        require((twin["operating_status"], twin["org_id"], kept["operating_status"], kept["org_id"]) == ("closed", old, "active", new), old + ": its plant is not held once, by its company")
        require("not a plant closing" in twin["notes"], again + ": its note does not say that the plant still runs")
        require((N.place(sites[again][0]), N.place(sites[stays][0])) == (at, held), old + ": a plant is not at the place stated")  # as it was: MAY and the old note keep it so
        require((links.get((old, again), set()), links.get((new, stays), set())) == (set(), numbers), old + ": its EPA numbers are not on the plant that stays")
    permit = [r for r in C.rows(C.within(head, "evidence_sites_PA.csv")) if r["evidence_id"] == PERMIT[0]]
    require(len(permit) == 1 and permit[0]["record_id"] == PERMIT[1] and all(w in permit[0]["claim_detail"] for w in PERMIT[2:]), "EPA's row does not tie permit PA0050016 to the other street")
    edges = [tuple(r[k] for k in ("from_org_id", "relationship_type", "to_org_id", "effective_from", "effective_to")) for r in C.added(base, head, "relationships.csv")]
    require(edges == [(o, "merged_into" if r[1] == "merged" else "successor_of", TO.get(o, r[0]), "", "") for o, r in RIGHT.items()], "relationships.csv: not the three new edges")
    was, now = (C.table(C.within(d, "registry_links.csv"))[1] for d in (base, head))
    follow = {r[3]: (r[0], r[5]) for r in RIGHT.values()}
    require([r | dict(zip(("org_id", "site_id"), follow.get(r["site_id"], (r["org_id"], r["site_id"])))) for r in was] == now, "registry_links.csv: more than the links of the three plants changed")


def main():
    a = C.arguments(__doc__)
    with C.commits(a.base, frozen=("tasks/plant-operators-", "tasks/join-repeats-2"), changes=("scripts/validate_debt_baseline.json",)) as (base, head, built, scratch):
        listed = (HERE / "INPUTS.sha256").read_bytes().decode()
        read = N.texts(C.inputs(listed, FILES, a.store))
        shown(read)
        N.proven(read)
        facts(base, head)
        moved = []
        C.rebuilt(head, built, lambda: moved.append(N.apply(built)))
        require(C.rows(HERE / "REMOVALS.csv") == moved[0], "REMOVALS.csv is not what the builder writes")

        P = C.Planted()
        P.inputs(listed, FILES, a.store)
        for old, want in SHOWN.items():
            for name, words in want:
                path = ITA if name.isdigit() else PAGES + name
                lost = read[ITA] | {name: read[ITA][name] + "x"} if name.isdigit() else read[path].replace(words, "")
                P.refuse(f"{old}: {name} does not show it", lambda: shown(read | {path: lost}))
                P.refuse("does not have the words", lambda: N.proven(read | {path: lost}))
        shard = {i: p for stem in ("organizations", "sites") for i, (p, _) in C.records(head, stem).items()}
        was = {i: r for stem in ("organizations", "sites") for i, (_, r) in C.records(base, stem).items()}
        now = {i: r for stem in ("organizations", "sites") for i, (_, r) in C.records(head, stem).items()}
        key = lambda i: "site_id" if i.startswith("SITE") else "org_id"
        cell = lambda i, **new: C.damaged(head, shard[i], C.put(key(i), i, **new), lambda: facts(base, head))
        old_data, new_data = C.tree(a.base, scratch / "old"), C.tree("HEAD", scratch / "new")
        for old, (new, status, day, again, at, stays, held, numbers) in RIGHT.items():
            for wrong in ({"status": "closed"}, {"status_date": "2026-01-01"}, {"successor_org_id": "ORG-000003"}):
                P.refuse(old + ": does not point to its company", lambda: cell(old, **wrong))
            P.refuse(old + ": its plant is not held once", lambda: cell(again, operating_status="idle"))
            for i in (old, new, again, stays):
                P.refuse(i + ": changed", lambda: cell(i, verification_tier="U"))
                P.refuse(i + ": an old note", lambda: cell(i, notes="Joined."))
                P.refuse(i + ": its note does not name", lambda: cell(i, notes=was[i]["notes"] + " Joined."))
            P.refuse(again + ": its note does not say", lambda: cell(again, notes=now[again]["notes"].replace("not a plant closing", "")))
            for i in (again, stays):  # a place that was wrong before and after the change: no column differs, so only the place can show it
                street = {"street_address": "1 Elsewhere Ave"} if was[i]["street_address"] else {"notes": None}
                for wrong in (street, {"city": "Elsewhere"}, {"state": "ZZ"}):
                    def change(r, wrong=wrong):
                        return r if r["site_id"] != i else r | (wrong if "notes" not in wrong else {"notes": r["notes"].replace("Street: ", "Street: 1 Elsewhere Ave, ")})
                    P.refuse(old + ": a plant is not at the place stated", lambda: C.damaged(old_data, shard[i], change, lambda: C.damaged(new_data, shard[i], change, lambda: facts(old_data, new_data))))
                    P.refuse(old + ": the records are not as they were read", lambda: C.damaged(old_data, shard[i], change, lambda: N.apply(old_data)))
            P.refuse("not the three new edges", lambda: C.damaged(head, "relationships.csv", C.put("from_org_id", old, effective_from="2016-01-01"), lambda: facts(base, head)))
            P.refuse("not the three new edges", lambda: C.damaged(head, "relationships.csv", C.drop("from_org_id", old), lambda: facts(base, head)))
            if numbers:
                P.refuse(old + ": its EPA numbers", lambda: C.damaged(head, "registry_links.csv", C.drop("site_id", stays), lambda: facts(base, head)))
        P.refuse("registry_links.csv: more than the links", lambda: C.damaged(head, "registry_links.csv", C.drop("registry_id", C.rows(C.within(head, "registry_links.csv"))[0]["registry_id"]), lambda: facts(base, head)))
        P.refuse("ORG-002457: its later name", lambda: cell("ORG-002457", trade_names="Ci Medical"))
        P.refuse("ORG-002063: does not point to its company", lambda: cell("ORG-002063", successor_org_id="ORG-000717"))
        P.refuse("not the three new edges", lambda: C.damaged(head, "relationships.csv", C.put("from_org_id", "ORG-002063", to_org_id="ORG-000717"), lambda: facts(base, head)))
        for wrong in ({"successor_org_id": "ORG-000003"}, {"status": "active"}):  # wrong before and after, so that no column differs
            change = C.put("org_id", "ORG-006250", **wrong)
            P.refuse("ORG-002063: its buyer does not lead", lambda: C.damaged(old_data, shard["ORG-006250"], change, lambda: C.damaged(new_data, shard["ORG-006250"], change, lambda: facts(old_data, new_data))))
            P.refuse("ORG-002063: its buyer's record does not point", lambda: C.damaged(old_data, shard["ORG-006250"], change, lambda: N.apply(old_data)))
        for a_, b_ in (("PA0050016", "PA0050017"), ("416 SCHOOL LANE", "418 SCHOOL LANE")):  # another permit, or another street, in EPA's row before and after
            change = lambda r: r | {"claim_detail": r["claim_detail"].replace(a_, b_)} if r["evidence_id"] == PERMIT[0] else r
            P.refuse("EPA's row does not tie", lambda: C.damaged(old_data, "evidence_sites_PA.csv", change, lambda: C.damaged(new_data, "evidence_sites_PA.csv", change, lambda: facts(old_data, new_data))))
        text = read[PAGES + "optinova-factsheet.pdf"]
        P.refuse("ORG-002571: optinova-factsheet.pdf does not show it", lambda: shown(read | {PAGES + "optinova-factsheet.pdf": text.replace("PA0050016", "PA0050017")}))
        P.refuse("a table changed that the batch does not touch", lambda: C.damaged(head, "programs.csv", lambda r: r | {"status": "x"}, lambda: facts(base, head)))
    print(f"PASS three companies joined, each plant held once; {sum(map(len, SHOWN.values()))} proofs read again; data/ rebuilt byte for byte; {P.done()} planted errors refused")


if __name__ == "__main__":
    main()
