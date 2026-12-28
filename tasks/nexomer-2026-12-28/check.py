#!/usr/bin/env python3
"""Check that NEXOMER is held once at HEAD, under its own name.

  check.py --base REF --store DIR"""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path[:0] = [str(HERE), str(ROOT / "scripts")]
import batch_check as C  # noqa: E402
import nexomer as N  # noqa: E402
require = C.require
KEPT, REPEAT, DAY = "ORG-003746", "ORG-003545", "2026-12-28"  # stated here again, not read from the builder
PLACES = {  # where each plant is held, and the filing that G-3 Chickadee made for it
    "SITE-002861": ("1485 E Archwood Ave", "Akron", "OH", "44306", "3142856", "Archwood; address: 1484 E. Archwood Ave."),
    "SITE-002868": ("2000 Goodyear Dr", "Houston", "TX", "77017", "3146779", "G-3 Chickadee Purchaser, LLC; address: 2000 Goodyear Drive"),
    "SITE-002870": ("11241 Interstate Hwy 10", "Beaumont", "TX", "77705", "3244741", "Beaumont Chemical; address: 11357 IH10 at Smith Rd"),
}
PAIRS = {"SITE-002861": ("SITE-003983", "NEXOMER R&D Facility"), "SITE-002868": ("SITE-003981", "NEXOMER Houston Plant"), "SITE-002870": ("SITE-003982", "NEXOMER Beaumont Plant")}
REPEATS = {again: stays for stays, (again, _) in PAIRS.items()}
PAGES = ["provenance/nexomer-2026-12-28/nexomer-" + n + ".html" for n in ("locations", "newsroom", "rebrand")]
OSHA = "raw/osha/2026-11-22-archive-snapshot/raw/ita/ITA_300A_Summary_Data_2025_partial.csv"
SHOWN = [  # which file must have which words
    (PAGES[0], "NEXOMER R&D Facility NEXOMER Beaumont Plant NEXOMER Houston Plant"),
    (PAGES[1], 'polymer chemicals business ("Goodyear Chemical" or the "Business")'),
    (PAGES[2], "G-3 Chickadee, the polymer chemicals business acquired from The Goodyear Tire & Rubber Company by an affiliate of Gemspring Capital, today announced its rebranding as NEXOMER Engineered Materials"),
    (PAGES[2], "NEXOMER operates manufacturing facilities in Houston and Beaumont, Texas, and a research and development center in Akron, Ohio."),
    *((OSHA, f"company_name: G-3 Chickadee Purchaser, LLC; establishment_name: {said}, {city}, {state} {code}") for _, city, state, code, _, said in PLACES.values()),
]
CHANGED = {  # record: the only columns that may differ, and what those that count must hold
    KEPT: ({"legal_name", "trade_names", "entity_type", "last_verified", "sources", "notes"},
           {"legal_name": "G-3 Chickadee Purchaser, LLC", "trade_names": "NEXOMER Engineered Materials;NEXOMER;G-3 Chickadee;Goodyear Chemical", "entity_type": "llc", "last_verified": DAY}),
    REPEAT: ({"status", "status_date", "successor_org_id", "last_verified", "sources", "notes"}, {"status": "merged", "status_date": DAY, "successor_org_id": KEPT, "last_verified": DAY}),
    **{i: ({"site_name", "last_verified", "sources", "notes"}, {"site_name": name, "last_verified": DAY}) for i, (_, name) in PAIRS.items()},
    **{i: ({"operating_status", "last_verified", "sources", "notes"}, {"operating_status": "closed", "last_verified": DAY}) for i in REPEATS},
}
NAMED = {KEPT: REPEAT, REPEAT: KEPT, **{i: again for i, (again, _) in PAIRS.items()}, **REPEATS}  # the record that each one's new note must name


def facts(base, head):
    C.untouched(base, head, {"organizations_OH.csv", "organizations_TX.csv", "sites_OH.csv", "sites_TX.csv", "relationships.csv"})
    found = {**C.changed(base, head, "organizations"), **C.changed(base, head, "sites")}
    require(found.keys() == CHANGED.keys(), f"not the records stated: {sorted(found.keys() ^ CHANGED.keys())}")
    for i, (a, b, cols) in found.items():
        may, holds = CHANGED[i]
        tail = b["notes"][len(a["notes"].rstrip()):]
        require(cols == may, f"{i}: changed {sorted(cols)}")
        require(all(b[k] == v for k, v in holds.items()), i + ": does not hold what is stated")
        require(b["notes"].startswith(a["notes"].rstrip()) and b["sources"].startswith(a["sources"]), i + ": an old note or source went")
        require(NAMED[i] in tail, i + ": its note does not name the other record")
        require("nexomer.com/" in b["sources"][len(a["sources"]):], i + ": its new source is not the company's page")
    for i in REPEATS:
        require("not a plant closing" in found[i][1]["notes"], i + ": its note does not say that the plant still runs")
    sites = {i: s for i, (_, s) in C.records(head, "sites").items() if s["org_id"] in (KEPT, REPEAT) and s["operating_status"] != "closed"}
    require(sites.keys() == PAIRS.keys() and all(s["org_id"] == KEPT for s in sites.values()), "the company does not hold its three plants once")
    for i, place in PLACES.items():
        rows = [found[j][n] for j in (i, PAIRS[i][0]) for n in (0, 1)]
        held = [tuple(r[k] for k in ("street_address", "city", "state", "zip")) for r in rows]
        require(held[:2] == [place[:4]] * 2, i + ": not held at the place stated")
        require(held[2:] == [("", *place[1:3], "")] * 2, PAIRS[i][0] + ": its place is not the bare town of the plant that stays")
    edges = [(r["from_org_id"], r["relationship_type"], r["to_org_id"], r["effective_from"], r["effective_to"]) for r in C.added(base, head, "relationships.csv")]
    require(edges == [(REPEAT, "merged_into", KEPT, "", "")], "relationships.csv: not the one new edge")


def filed(read):
    """G-3 Chickadee filed for these three places and no other, and for Houston under the street that we hold. The other two streets differ: the README says how."""
    own = {i: words for i, words in read[OSHA].items() if "chickadee purchaser" in words.lower() or "nexomer" in words.lower()}
    require(own.keys() == {p[4] for p in PLACES.values()}, "OSHA's file does not hold just the three filings")
    street = own["3146779"].split("address: ")[1].split(",")[0]
    require(street.replace(" Drive", " Dr") == PLACES["SITE-002868"][0], "the Houston filing is for another street")


def main():
    a = C.arguments(__doc__)
    with C.commits(a.base, frozen=("tasks/plant-operators-", "tasks/join-repeats-")) as (base, head, built, scratch):
        listed = (HERE / "INPUTS.sha256").read_bytes().decode()
        read = N.texts(C.inputs(listed, [*PAGES, OSHA], a.store))
        require([(p[0], p[2]) for p in N.PROOFS] == SHOWN, "the builder rests on other proof than the one stated")
        N.proven(read)
        filed(read)
        facts(base, head)
        C.rebuilt(head, built, lambda: N.apply(built))

        P = C.Planted()
        P.inputs(listed, [*PAGES, OSHA], a.store)
        for path, words in SHOWN:
            lost = {k: v.replace(words, "") for k, v in read[path].items()} if path == OSHA else read[path].replace(words, "")
            P.refuse("does not have the words", lambda: N.proven(read | {path: lost}))
        for i in PAIRS:
            P.refuse("does not hold just the three filings", lambda: filed(read | {OSHA: {k: v for k, v in read[OSHA].items() if k != PLACES[i][4]}}))
        P.refuse("does not hold just the three filings", lambda: filed(read | {OSHA: read[OSHA] | {"9": read[OSHA]["3142856"]}}))
        for street in ("2001 Goodyear Drive", "2000 Elsewhere Drive", "2000 Goodyear Ave", ""):
            P.refuse("another street", lambda: filed(read | {OSHA: read[OSHA] | {"3146779": read[OSHA]["3146779"].replace("2000 Goodyear Drive", street)}}))
        shard = {i: p for stem in ("organizations", "sites") for i, (p, _) in C.records(head, stem).items()}
        key = lambda i: "site_id" if i.startswith("SITE") else "org_id"
        damaged = lambda name, change: C.damaged(head, name, change, lambda: facts(base, head))
        cell = lambda i, **new: damaged(shard[i], C.put(key(i), i, **new))
        for i, (_, holds) in CHANGED.items():
            was = {**{k: r for k, (_, r) in C.records(base, "organizations").items()}, **{k: r for k, (_, r) in C.records(base, "sites").items()}}[i]
            now = {**{k: r for k, (_, r) in C.records(head, "organizations").items()}, **{k: r for k, (_, r) in C.records(head, "sites").items()}}[i]
            for k in holds:
                P.refuse(i + ": does not hold", lambda: cell(i, **{k: "x"}))
                P.refuse(i + ": changed", lambda: cell(i, **{k: was[k]}))
            P.refuse(i + ": changed", lambda: cell(i, verification_tier="A" if now["verification_tier"] != "A" else "B"))
            P.refuse(i + ": an old note", lambda: cell(i, notes="Joined."))
            P.refuse(i + ": an old note", lambda: cell(i, sources="x"))
            P.refuse(i + ": its note", lambda: cell(i, notes=was["notes"] + " Joined."))
            P.refuse(i + ": its new source", lambda: cell(i, sources=was["sources"] + "; x"))
            again = C.tree(a.base, scratch / i)
            P.refuse("the records are not as they were read", lambda: C.damaged(again, shard[i], C.put(key(i), i, **({"legal_name": "Another Name"} if key(i) == "org_id" else {"city": "Elsewhere"})), lambda: N.apply(again)))
        old, now = C.tree(a.base, scratch / "old"), C.tree("HEAD", scratch / "now")
        # a street that was wrong before and after the change: both commits carry it, so no column differs
        for i, reason in [(i, "not held at the place stated") for i in PAIRS] + [(i, "not the bare town") for i in REPEATS]:
            for new in ({"street_address": ""}, {"street_address": "1 Elsewhere Ave"}, {"city": "Elsewhere"}, {"state": "ZZ"}, {"zip": "00000"}):
                if i in REPEATS and new == {"street_address": ""}:
                    continue  # that is how the repeats are held
                change = C.put("site_id", i, **new)
                P.refuse(reason, lambda: C.damaged(old, shard[i], change, lambda: C.damaged(now, shard[i], change, lambda: facts(old, now))))
                P.refuse("the records are not as they were read", lambda: C.damaged(old, shard[i], change, lambda: N.apply(old)))
        for i in REPEATS:
            P.refuse(i + ": its note does not say", lambda: cell(i, notes=C.records(head, "sites")[i][1]["notes"].replace("not a plant closing", "")))
        P.refuse("not the one new edge", lambda: damaged("relationships.csv", C.put("from_org_id", REPEAT, effective_from="2026-12-14")))
        P.refuse("not the one new edge", lambda: damaged("relationships.csv", C.put("from_org_id", REPEAT, to_org_id="ORG-000003")))
        P.refuse("a record or a column was added, lost or moved", lambda: damaged(shard[REPEAT], C.drop("org_id", REPEAT)))
        P.refuse("does not touch", lambda: damaged("registry_links.csv", C.put("site_id", "SITE-002868", org_id=REPEAT)))
        again = C.tree(a.base, scratch / "link")
        P.refuse("holds a registry link", lambda: C.damaged(again, "registry_links.csv", C.put("site_id", "SITE-002868", site_id="SITE-003981"), lambda: N.apply(again)))
    print(f"PASS one company, three plants, each held once; seven proofs read again; data/ rebuilt byte for byte; {P.done()} planted errors refused")


if __name__ == "__main__":
    main()
