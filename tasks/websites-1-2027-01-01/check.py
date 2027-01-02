#!/usr/bin/env python3
"""Replay websites from a clean, stripped commit and the private Atlas store.

  python3 tasks/websites-1-2027-01-01/check.py --base REF --store DIR

REF is main before this batch. DIR holds the paths in INPUTS.sha256, including
48 archived pages, the source rows with exclusions, and two readings. No network.
"""
import hashlib
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "scripts"))
import batch_check as C
import check_evidence_binding as gate
import facts as F
import websites as B

require = C.require
MANIFEST = "ec299888223223b8e3e082c2ea657a235229bfe48b20f70395bb20cd279fe0d4"
RIGHT = {
    "ORG-002339": ('https://formtech.com/', 'Formtech Enterprises, Inc. 7301 Klier Drive Fairview, PA 16415'),
    "ORG-002434": ('https://www.bergad.com/', 'Bergad Specialty Foams & Composites 11858 State Route 85 Kittanning, PA 16201'),
    "ORG-002618": ('https://www.adamsmfg.com/', 'Adams Manufacturing 109 West Park Road Portersville, PA'),
    "ORG-002709": ('https://www.finzerroller.com/', 'Finzer Roller Willow Street Finzer Roller Willow Street 2 Brooks Avenue Willow Street, Pennsylvania 17584'),
    "ORG-002737": ('https://www.caplugs.com/', 'Caplugs Pennsylvania 7090 Edinboro Road Erie, PA 16509'),
    "ORG-002753": ('https://matrixtoolinc.com/', 'Matrix Tool, Inc., founded in 1972, is a second-generation high precision tool shop and technology-leading injection molder located in Fairview, PA.'),
    "ORG-003723": ('https://www.troypolymers.com/', 'Troy Polymers, Inc. 900 E. Mandoline Ave. Madison Heights, MI 48071'),
    "ORG-004072": ('https://www.tecspecialty.com/', 'TEC Specialty Products LLC 1105 S. Frontenac Street, Aurora, IL 60504'),
    "ORG-004192": ('https://plenco.com', 'Plastics Engineering Company 3518 Lakeshore Road, P.O. Box 758 Sheboygan, WI'),
    "ORG-004196": ('https://uniformcolor.com/', 'Uniform Color Headquarters 942 Brooks Avenue Holland, MI 49423'),
    "ORG-004413": ('https://www.fiberdome.com/', 'Fiberdome Products, LLC. Mailing/Shipping Address 865 East Stony Road Lake Mills, WI 53551'),
    "ORG-004615": ('https://www.unionspecialtiesinc.com/', 'Union Specialties, Inc. Three Malcolm Hoyt Drive Newburyport, Massachusetts 01950'),
    "ORG-004909": ('https://plasticoid.com/', 'The Plasticoid Company 249 West High Street • Elkton, Maryland 21921'),
    "ORG-004985": ('https://frlusa.com/', 'Fluoropolymer Resources LLC 6 Industrial Park Road North Windham, CT 06256'),
    "ORG-005022": ('https://i2-tech.com/', 'Innovative Injection Technologies, Inc 2360 Grand Ave West Des Moines Iowa'),
    "ORG-005023": ('https://www.plasticsunlimited.com/', 'Plastics Unlimited is an industry-leading, globally-present, technologically innovative, and aw ard-winning plastic parts manufacturer. We operate out of a 130,000-square-foot facility in Preston, Iowa.'),
    "ORG-005032": ('https://www.custom-pak.com/', 'Custom-Pak 1401 Lake Street Dewitt, IA 52742'),
    "ORG-006159": ('https://www.criticalprocess.com/', 'Critical Process Filtration, Inc. ADDRESS One Chestnut Street Nashua, New Hampshire 03060'),
    "ORG-006181": ('http://worldpakllc.com/', 'WorldPak Flexible Packaging, LLC 300 East Parr Blvd. || Reno, NV 89512'),
    "ORG-006254": ('https://www.walkertapeco.com/', 'Walker Tape® 9312 S Prosperity Rd West Jordan, UT 84081'),
    "ORG-006255": ('https://www.kaddas.com/', 'Kaddas Enterprises Inc. 255 N. Apollo Road, Suite 500 Salt Lake City, UT 84116'),
    "ORG-007310": ('http://newenglandplastics.com/', 'New England Plastics Corp. 126 Duchaine Blvd., New Bedford, MA 02745'),
}


def chosen(rows):
    require([(p["org_id"], p["website"], p["quote"]) for p in rows] ==
            [(k, w, q) for k, (w, q) in RIGHT.items()], "wrong company, website or quote")


def facts(base, head, rows, proof):
    diff = C.changed(base, head, "organizations")
    require(diff.keys() == RIGHT.keys(), "different companies changed")
    for k, (old, new, fields) in diff.items():
        require(fields == {"website"}, k + " unrelated field changed")
        require((old["website"], old["status"], new["website"]) == ("", "active", RIGHT[k][0]),
                k + " wrong website or ineligible record")
    held = C.records(base, "organizations")
    shards = {held[k][0] for k in RIGHT}
    C.untouched(base, head, shards | {"evidence_" + s for s in shards} | {"archive_links.csv"})
    evidence = sorted((e for s in shards for e in C.added(base, head, "evidence_" + s)), key=lambda e: e["record_id"])
    links = sorted(C.added(base, head, "archive_links.csv"), key=lambda a: a["evidence_id"])
    require(len(rows) == len(evidence) == len(links), "missing or extra evidence or link")
    require(len(proof) == len(rows), "missing or extra proof")
    idx = gate.Index([s for _, s in C.records(base, "sites").values()],
                     [o for _, o in held.values()], C.rows(base / "ecosystem.csv"))
    domains = {gate.website_registrable(host) for org in idx.orgs.values()
               for host, _ in gate.record_websites(idx, "organizations", org)}
    witnesses, reasons = gate.website_witnesses({k: new for k, (_, new, _) in diff.items()}, idx, evidence)
    legacy, _ = F.as_evidence(F.texts(base.parent))
    last = max(int(e["evidence_id"][4:]) for e in legacy if e["evidence_id"].startswith("EVD-"))
    last = max(last, max(int(e["evidence_id"][4:]) for f in base.glob("evidence_*.csv") for e in C.rows(f)))
    prior = {e["record_id"] for s in shards for e in C.rows(base / ("evidence_" + s)) if e["claim_type"] == "existence"}
    for i, (r, e, link, p) in enumerate(zip(rows, evidence, links, proof, strict=True), 1):
        k = r["org_id"]
        website, quote = RIGHT[k]
        eid = f"EVD-{last+i:06d}"
        domain = gate.website_registrable(gate.capture_url(website).hostname)
        require(domain and domain not in domains, k + " shared domain")
        domains.add(domain)
        require((e["evidence_id"], e["record_id"], e["claim_detail"]) ==
                (eid, k, f"website={website}; Wayback {r['capture_date']}; quote: {quote}"), k + " wrong evidence")
        require(eid in witnesses[k], k + " " + reasons[k])
        effect = "supports_C" if k in prior else "supports_" + held[k][1]["verification_tier"]
        require((e["record_table"], e["claim_type"], e["source_class"], e["source_ref"], e["tier_effect"],
                 e["created_by"], e["observed_date"]) ==
                ("organizations", "existence", "own_site", r["page"], effect,
                 "codex websites-1-2027-01-01", "2027-01-01"), k + " wrong source")
        m = gate.ARCHIVE_RE.fullmatch(r["capture"])
        require(m and m[2] and gate.same_page(m[3], e["source_ref"]) and
                link == dict(evidence_id=eid, archive_ref=f"https://web.archive.org/web/{m[1]}/{m[3]}",
                             captured_at=r["capture_date"], created_by=e["created_by"]), k + " wrong archive")
        require(list(p) == list(gate.PROOF_COLS) and list(p.values()) ==
                [eid, k, gate.claim_sha256(e), r["capture"], r["capture_date"], r["capture_sha256"],
                 r["quote_offset"], "VERIFIED", "google", "2027-01-01"], k + " wrong proof")


def main():
    a = C.arguments(__doc__)
    with C.commits(a.base) as (base, head, built, scratch):
        listed = (HERE / "INPUTS.sha256").read_bytes()
        require(hashlib.sha256(listed).hexdigest() == MANIFEST, "different sources or reader files")
        files = B.inputs(a.store)
        held = C.records(base, "organizations")
        rows, readings, left = B.packet(files, base)
        chosen(rows)
        require({r["org_id"] for r in readings if r["verdict"] == "OWN_SITE"} == RIGHT.keys(),
                "websites do not match the reading")
        for name, expected in (("packet", rows), ("readings", readings), ("left_out", left)):
            require((HERE / (name + ".csv")).read_bytes() == C.encoded(list(expected[0]), expected), name + " differs")
        proof = C.rows(HERE / "BINDING_PROOF.csv")
        facts(base, head, rows, proof)
        C.rebuilt(head, built, lambda: B.apply(built, rows))

        tests = C.Planted()
        tests.inputs(listed.decode(), list(files), a.store)
        first, second = rows[:2]
        k = first["org_id"]
        shard = held[k][0]

        def plant(why, file, change):
            tests.refuse(why, lambda: C.damaged(head, file, change, lambda: facts(base, head, rows, proof)))

        plant("wrong evidence", "evidence_" + shard, C.put("evidence_id", proof[0]["evidence_id"],
              evidence_id="EVD-487546"))  # Already held in the stripped facts.
        plant("wrong website", shard, C.put("org_id", k, website=second["website"]))
        plant("wrong evidence", "evidence_" + shard, C.put("evidence_id", proof[0]["evidence_id"],
              claim_detail=f"website={first['website']}; Wayback {first['capture_date']}; quote: {second['quote']}"))
        # The German parent's page lists its US subsidiary in Cuyahoga Falls.
        plant("different companies changed", held["ORG-001980"][0],
              C.put("org_id", "ORG-001980", website="https://www.troester.de/"))
        plant("unrelated field changed", shard, C.put("org_id", k, notes="changed elsewhere"))
        tests.refuse("missing or extra proof", lambda: facts(base, head, rows, proof[1:]))
        tests.refuse("wrong company, website or quote", lambda: chosen([first | {"quote": second["quote"]}, *rows[1:]]))
        tests.refuse("wrong proof", lambda: facts(base, head, rows, [proof[0] | {"quote_offset": "999"}, *proof[1:]]))
    print(f"PASS {len(rows)} websites, {len(left)} omissions, data/ rebuilt byte for byte, {tests.done()} planted errors refused")


if __name__ == "__main__":
    main()
