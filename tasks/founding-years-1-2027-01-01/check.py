#!/usr/bin/env python3
"""Replay founding years from a clean, stripped commit and the private Atlas store.

  python3 tasks/founding-years-1-2027-01-01/check.py --base REF --store DIR

REF is main before this batch. DIR holds the paths in INPUTS.sha256, including
178 archived pages, the source rows with exclusions, and four readings. No network.
"""
import hashlib
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "scripts"))
import batch_check as C
import check_evidence_binding as gate
import facts as F
import years as B

require = C.require
BASELINE = "scripts/validate_debt_baseline.json"
MANIFEST = "cf5cab23af8daf342605a37c2e22103e28e11eb25c3b19906474c1611a90ebe7"
RIGHT = {
    "ORG-000013": ('1946', 'E&T Plastics was founded in 1946.'),
    "ORG-000043": ('2009', 'Founded in 2009 out of a small garage on S. Broadway in Akron, Alterra has grown into an industry leader'),
    "ORG-000053": ('1974', 'Founded in 1974, Sovereign Chemical Company initially concentrated on the production and sale of proprietary antioxidants and antiozonants'),
    "ORG-000082": ('1948', 'In 1948, Merryweather Foam Latex Company was founded'),
    "ORG-000088": ('1883', 'PPG was founded in 1883'),
    "ORG-000108": ('1939', 'is privately owned and began operations in 1939'),
    "ORG-000133": ('1916', 'started our company in 1916, we’ve been dedicated to manufacturing quality products'),
    "ORG-000156": ('1947', 'founded Swagelok in July of 1947'),
    "ORG-000157": ('1886', 'Since our inception in 1886, we have been innovating and finding solutions.'),
    "ORG-000176": ('1960', 'a subsidiary of Meridian Industries, Inc., was founded in 1960.'),
    "ORG-000189": ('1979', 'GBSA started in 1979 as a distributor of v-seals.'),
    "ORG-000193": ('1984', 'when he established TMI in 1984.'),
    "ORG-000210": ('2008', 'Addipel was founded in 2008'),
    "ORG-000226": ('2005', 'ALTTRAN was founded in 2005'),
    "ORG-000232": ('1985', '1985 Applied Medical Technology, Inc. is formed'),
    "ORG-000266": ('2022', 'Founded in 2022 with funding from the Defense Logistics Agency, CermeTech'),
    "ORG-000276": ('1980', 'Turtle Plastics was founded in Cleveland, Ohio in 1980'),
    "ORG-000288": ('1986', 'a leader in the manufacture and marketing of quality physical testing instruments, was founded in 1986'),
    "ORG-000293": ('1987', 'on July 13, 1987, Creative Millwork was born'),
    "ORG-000297": ('1951', 'Founded in 1951, dar-tech, inc. has grown into one of the major manufacturers’ representatives and distributors of specialty chemicals'),
    "ORG-000306": ('1976', 'Dinesol Plastics, established in 1976, was a small plastic injection molding company'),
    "ORG-000311": ('1979', 'Drummond Corporation began in 1979 in the corner of a garage'),
    "ORG-000315": ('1971', '1971 Founded in Middlesboro, KY, manufacturing water and gas products'),
    "ORG-000319": ('1955', '1955 EL Stone is Founded'),
    "ORG-000330": ('1981', 'From our inception in 1981 ESI has been recognized as an industry leader'),
    "ORG-000361": ('1964', 'Founded in 1964. A family run business'),
    "ORG-000373": ('1958', 'Founded in 1958, IER was one of the first molders of fluoroelastomers'),
    "ORG-000381": ('1989', 'Integrated Chemical Concepts Incorporated being established on April 12, 1989'),
    "ORG-000383": ('1993', 'From its humble beginnings in 1993, IDEAS INC.'),
    "ORG-000386": ('1922', 'Founded in 1922, ITEN Industries started with a powerful idea'),
    "ORG-000391": ('1949', 'started the company in 1949 when plastics were just starting to gain popularity'),
    "ORG-000397": ('1946', 'Johnson Bros. Rubber Co. was established in 1946'),
    "ORG-000403": ('1945', 'Since our beginning in 1945, Karman Rubber Company has experienced steady and continuous growth.'),
    "ORG-000420": ('1985', 'Linden Polyurethane was founded in 1985 in Cuyahoga Falls, Ohio'),
    "ORG-000434": ('1996', 'MCI Technologies was founded in 1996 and is headquartered in Mentor, Ohio with manufacturing locations in both Ohio and Shanghai.'),
    "ORG-000446": ('1997', 'founded MMI Textiles in September 1997'),
    "ORG-000458": ('1946', 'With a rich history dating back to our establishment in 1946'),
    "ORG-000460": ('2009', 'Founded in 2009, Newko Polymers is a trusted partner'),
    "ORG-000466": ('1974', 'Founded in 1974, North American Coating Laboratories has consistently led the way'),
    "ORG-000480": ('1925', 'Established in 1925, Palmer Holland is an employee-owned North American specialty chemical and ingredient distributor'),
    "ORG-000508": ('1996', 'Polymer 5 is a privately held company established in 1996'),
    "ORG-000525": ('1993', 'We are a small family-owned business founded in 1993 in Hartville, Ohio.'),
    "ORG-000529": ('1945', 'From our humble beginnings in 1945 as a mold shop Prospect has grown'),
    "ORG-000531": ('1956', 'Q‑Lab has been located in the Cleveland area since its founding in 1956'),
    "ORG-000548": ('1982', 'Rico Products was founded in 1982'),
    "ORG-000561": ('1963', 'Savage Engineering was founded in 1963'),
    "ORG-000587": ('1982', 'In 1982, T.L. Squire & Co., Inc. opened its doors'),
    "ORG-000592": ('1972', 'Sun State Plastics was started in 1972'),
    "ORG-000613": ('1935', 'founded The Trexler Rubber Company in 1935'),
    "ORG-000629": ('1992', 'Founded in 1992, Walton Plastics Inc.'),
    "ORG-000634": ('1985', 'David Wolfe Design was started in 1985 as a plastic injection mold design firm.'),
    "ORG-000643": ('1961', '31 Incorporated was founded in 1961'),
    "ORG-000711": ('2012', 'Bryan Plastics Processing, LLC was founded in 2012'),
    "ORG-000723": ('1986', 'Founded in 1986 as Central Roller'),
    "ORG-000758": ('1997', 'Founded in 1997, CRG Defense'),
    "ORG-000794": ('1924', 'DimcoGray was originally founded in 1924 as a plastics molder.'),
    "ORG-000796": ('2004', 'DK MANUFACTURING ESTABLISHED IN 2004'),
    "ORG-000800": ('1975', 'Doyle Shamrock Industries has been a key player in the plastic injection molding industry since its establishment in 1975.'),
    "ORG-000822": ('1968', 'EMI was established in 1968'),
    "ORG-000835": ('1983', 'Incorporated in 1983, Fiber-Tech Industries, Inc.'),
    "ORG-000849": ('1975', 'We opened our doors in 1975'),
    "ORG-000874": ('1994', 'We were founded in 1994'),
    "ORG-000922": ('2009', 'ESTABLISHED IN 2009 KMAK Group'),
    "ORG-000953": ('2012', 'Founded in 2012, Mechanical Resources Corp'),
    "ORG-000960": ('1989', 'Midwest Plastics was established in 1989'),
    "ORG-001011": ('1976', 'Founded in 1976, PCPI began manufacturing with one machine'),
    "ORG-001038": ('2009', 'Established in 2009 in Sidney, Ohio, Polyfill, LLC has been growing since the day we opened our doors.'),
    "ORG-001080": ('2004', 'Founded in 2004, Ridge Corporation had one simple goal.'),
    "ORG-001094": ('1948', 'Rubber-Seal started in 1948 focused on providing solutions to the automotive aftermarket'),
    "ORG-001173": ('1983', 'Founded in Springfield, Ohio in 1983, United Fiberglass has grown'),
    "ORG-001468": ('1983', 'Founded in 1983 , our firm began as a contract “toll” coating house'),
    "ORG-001560": ('2017', 'a privately held organization established in 2017'),
    "ORG-001562": ('1979', 'Bay Corporation was founded in 1979.'),
    "ORG-001564": ('1968', 'In 1968, when the company was formed'),
    "ORG-001569": ('1978', 'Founded in 1978, Pleasant Precision is focused on building high quality'),
    "ORG-001584": ('2009', 'Incorporated in 2009'),
    "ORG-001683": ('1939', 'Kardol was founded in 1939 to manufacture car appearance products.'),
    "ORG-001772": ('1969', 'AKRON CENTRAL ENGRAVING MOLD & MACHINE COMPANY, INC. was founded in 1969 and is located in Akron, Ohio.'),
    "ORG-001966": ('1948', 'an independent company since our beginning in 1948'),
    "ORG-002048": ('2013', 'Founded in 2013, TrueChoicePack (TCP) is a total solutions provider'),
    "ORG-002402": ('1987', 'Mold Specialties, Inc. was established in 1987'),
    "ORG-002502": ('1973', '1973 Year Established'),
    "ORG-002593": ('1849', 'Quint Company was founded in 1849'),
    "ORG-002645": ('1969', 'Incorporated in 1969, Fusion Coatings, Inc is considered a pioneer in powder coating applications.'),
    "ORG-002890": ('2013', 'Founded 2013 Elk Grove, CA Headquarters Fort Lawn, SC United States'),
    "ORG-002927": ('1947', 'Founded in 1947 as a contract engineering and prototyping company'),
    "ORG-002939": ('1987', 'Structural Composites was founded in 1987'),
    "ORG-002982": ('2005', 'Performance Additives was formed in 2005'),
    "ORG-003051": ('1952', 'The Clinton Instrument Company was founded in 1952'),
    "ORG-003063": ('1987', 'Renkert Oil LLC, founded in 1987'),
    "ORG-003090": ('1880', 'The company that he started in 1880 is still run by his descendants'),
    "ORG-003143": ('2020', 'Launched in January 2020, Valex Group began supplying nitrile latex'),
    "ORG-003145": ('1902', 'Established in 1902, American Packaging Corporation (APC)'),
    "ORG-003183": ('1994', 'Amfine Chemical Corporation is a strategic joint venture of ADEKA Corporation, Mitsubishi Corporation and Mitsubishi Corporation (Americas) founded in 1994.'),
    "ORG-003205": ('2009', 'Launched in April 2009, Altera Polymers is a privately held company'),
    "ORG-003272": ('2006', 'Founded in 2006, we’ve grown to become a trusted industry name'),
    "ORG-003275": ('1985', 'in 1985, Thermetic Products began'),
    "ORG-003296": ('2015', 'CAP was started in 2015'),
    "ORG-003322": ('1959', '1959 Year Established'),
    "ORG-003416": ('2004', 'Plustech Inc. was established in September 2004 as a joint venture between Sodick Co. Ltd. and Yamazen Corporation'),
    "ORG-003455": ('2014', 'WYNCA USA WAS FOUNDED IN THE FALL OF 2014.'),
    "ORG-003527": ('1952', 'Established in 1952 and renamed in 2008'),
    "ORG-003559": ('1988', '38 Years · 6 Facilities · 200M Lbs/Year · Est. 1988'),
    "ORG-003588": ('1979', '1979 ADVANCED Plastics Inc. opens for industrial sales and distribution.'),
    "ORG-003597": ('1972', 'Dixie Rubber was founded in 1972 as an industrial rubber supply company.'),
    "ORG-003629": ('1951', 'founded Cambro Manufacturing in 1951 in Los Angeles, California'),
    "ORG-003663": ('1952', 'Peabody Engineering, founded in 1952 in Gardena, CA'),
    "ORG-003703": ('1995', 'JTW International was founded in 1995'),
    "ORG-003760": ('1977', 'Monroe Mold was founded in 1977'),
    "ORG-003785": ('1999', 'Founded in February 1999, Bergen International was created by former employees and agents of a major chemicals company'),
    "ORG-003808": ('2011', '2011 Orbetron is founded by'),
    "ORG-003831": ('1971', 'Arakawa Chemical (USA) Inc. was established in 1971 as a cornerstone of Arakawa Chemical Industries, Ltd.'),
    "ORG-003871": ('2008', 'Integrated Control Technologies (ICT) was established in 2008 with locations in Dallas and Houston, TX.'),
    "ORG-003924": ('2001', 'Established in 2001, Nucleus has become a trusted partner for businesses in over 100 countries'),
    "ORG-003998": ('1998', '1998 RAHN USA Corp. founded in the United States'),
    "ORG-004006": ('2021', 'we started from the ground up in 2021'),
    "ORG-004017": ('1989', 'Specialty Silicone Products, Inc. ( A HEICO Company ) was founded in 1989'),
    "ORG-004059": ('1988', 'Altec Engineering, Inc. (“Altec”) was established in 1988 in Elkhart, Indiana.'),
    "ORG-004132": ('2015', 'Founded in 2015, Talon brings fiberglass and composite expertise'),
    "ORG-004135": ('1901', 'Bemis Manufacturing Company is a family-owned business established in 1901.'),
    "ORG-004162": ('2001', 'When founded in 2001, DUNA-USA Inc. was new only to the American domestic market.'),
    "ORG-004205": ('1971', 'Established in 1971, UPI has built its reputation on superior product performance'),
    "ORG-004281": ('1969', 'Founded in 1969, Mesa Fully Formed has proudly served the valley'),
    "ORG-004358": ('1977', 'Belmark was founded in 1977 in De Pere, WI'),
    "ORG-004365": ('1995', 'Feb. 1995 – Carter Millwork founded in Lexington, North Carolina'),
    "ORG-004378": ('1984', 'Founded in 1984, Coulter is a pioneer in the coating industry.'),
    "ORG-004386": ('1969', 'Dicar Inc. was founded in 1969'),
    "ORG-004409": ('1949', 'Founded in 1949, Grand Rapids Foam Technologies is a family-owned business'),
    "ORG-004461": ('1986', 'Founded in 1986 with the former Standard Products Company and Nishikawa Rubber Company (NRC)'),
    "ORG-004547": ('1987', 'Killeen Marble is a family-owned and operated business, established in 1987.'),
    "ORG-004560": ('1990', 'Founded in 1990 out of research lab at Penn State University, Polymer Chemistry Innovations'),
    "ORG-004575": ('1981', 'Synray is a privately owned chemical manufacturing company that was established in 1981.'),
    "ORG-004577": ('1978', 'W & W FIBERGLASS TANK CO. was formed in May of 1978.'),
    "ORG-004582": ('1976', 'Established in 1976, CAAP stands as a revered family-owned and operated manufacturer'),
    "ORG-004599": ('1988', 'Founded in 1988 as a member of the global artience group, LioChem'),
    "ORG-004825": ('1999', 'Yellowstone Plastics was founded in 1999 in Idaho Falls, ID'),
    "ORG-004872": ('1983', 'Premier Plastics was founded in 1983'),
    "ORG-005109": ('1989', 'Toray Resin Co., incorporated in 1989'),
    "ORG-006119": ('1973', 'Established in November 1973, MBL (USA) Corporation'),
    "ORG-006199": ('1994', 'Established in 1994, we are an agile Plastics Injection Molding company'),
    "ORG-006253": ('1982', 'MIRO Industries, Inc. was established in 1982'),
    "ORG-007005": ('2013', 'Founded in 2013, Belmont Engineered Plastics is a veteran-owned, full-service injection molding company'),
    "ORG-007032": ('1984', 'PTI is a privately held company, founded in 1984'),
    "ORG-007041": ('1978', 'R.L. Adams Plastics, Inc. was founded in 1978'),
    "ORG-007056": ('1988', 'they established 21st Century Plastics Corporation in Potterville, Michigan in 1988.'),
    "ORG-007104": ('1961', 'Founded in 1961 and mastering our craft ever since'),
    "ORG-007117": ('1958', 'Plastocon was founded in 1958.'),
    "ORG-007301": ('1993', '1993 Lacerta Group, LLC. is founded'),
    "ORG-007409": ('1954', 'We are a well-established company that was started in 1954'),
    "ORG-007424": ('1963', 'Founded in 1963, Emerald Packaging'),
    "ORG-007601": ('1975', 'Maclan started in 1975 providing'),
    "ORG-007731": ('2002', 'Founded in 2002 under the Daggett Companies umbrella, Pride Solutions, LLC'),
    "ORG-007816": ('1947', 'Mercury Paint is a family-run business founded in 1947'),
    "ORG-007912": ('1949', 'The company was founded in 1949 as a manufacturer of high performance industrial coatings.'),
    "ORG-008111": ('1998', 'Sanderson Pipe was established in 1998'),
    "ORG-008202": ('1967', 'From humble beginnings in 1967, RussTech has grown into a worldwide company'),
    "ORG-009003": ('1986', 'TG Missouri Corporation was established on April 1, 1986'),
    "ORG-009010": ('1931', 'Since our founding in 1931, U.S. Paint has delivered'),
    "ORG-009019": ('1956', 'Founded in 1956, Wikoff began as a small ink and coatings manufacturer'),
}


def chosen(rows):
    require([(p["org_id"], p["year_founded"], p["quote"]) for p in rows] ==
            [(k, y, q) for k, (y, q) in RIGHT.items()], "wrong company, year or quote")


def facts(base, head, rows, proof):
    diff = C.changed(base, head, "organizations")
    require(diff.keys() == RIGHT.keys(), "different companies changed")
    for k, (old, new, fields) in diff.items():
        require(fields == {"year_founded"}, k + " unrelated field changed")
        require((old["year_founded"], old["status"], new["year_founded"]) == ("", "active", RIGHT[k][0]),
                k + " wrong year or ineligible record")
    held = C.records(base, "organizations")
    shards = {held[k][0] for k in RIGHT}
    C.untouched(base, head, shards | {"evidence_" + s for s in shards} | {"archive_links.csv"})
    evidence = sorted((e for s in shards for e in C.added(base, head, "evidence_" + s)), key=lambda e: e["record_id"])
    links = sorted(C.added(base, head, "archive_links.csv"), key=lambda a: a["evidence_id"])
    require(len(rows) == len(evidence) == len(links), "missing or extra evidence or link")
    require(len(proof) == len(rows), "missing or extra proof")
    legacy, _ = F.as_evidence(F.texts(base.parent))
    last = max(int(e["evidence_id"][4:]) for e in legacy if e["evidence_id"].startswith("EVD-"))
    last = max(last, max(int(e["evidence_id"][4:]) for f in base.glob("evidence_*.csv") for e in C.rows(f)))
    prior = {e["record_id"] for s in shards for e in C.rows(base / ("evidence_" + s)) if e["claim_type"] == "existence"}
    for i, (r, e, link, p) in enumerate(zip(rows, evidence, links, proof, strict=True), 1):
        k = r["org_id"]
        year, quote = RIGHT[k]
        eid = f"EVD-{last+i:06d}"
        require((e["evidence_id"], e["record_id"], e["claim_detail"]) ==
                (eid, k, f"year_founded={year}; quote: {quote}"), k + " wrong evidence")
        effect = "supports_C" if k in prior else "supports_" + held[k][1]["verification_tier"]
        require((e["record_table"], e["claim_type"], e["source_class"], e["source_ref"], e["tier_effect"],
                 e["created_by"], e["observed_date"]) ==
                ("organizations", "existence", "own_site", r["page"], effect,
                 "codex founding-years-1-2027-01-01", "2027-01-01"), k + " wrong source")
        m = gate.ARCHIVE_RE.fullmatch(r["capture"])
        require(m and m[2] and gate.same_page(m[3], e["source_ref"]) and
                link == dict(evidence_id=eid, archive_ref=f"https://web.archive.org/web/{m[1]}/{m[3]}",
                             captured_at=r["capture_date"], created_by=e["created_by"]), k + " wrong archive")
        require(list(p) == list(gate.PROOF_COLS) and list(p.values()) ==
                [eid, k, gate.claim_sha256(e), r["capture"], r["capture_date"], r["capture_sha256"],
                 r["quote_offset"], "VERIFIED", "google", "2027-01-01"], k + " wrong proof")


def baseline(before, after):
    for org in ("ORG-000381", "ORG-000548", "ORG-000561", "ORG-001038", "ORG-002402"):
        line = f'   "{org}",\n'.encode()
        require(before.count(line) == 1, org + " missing or repeated in the base")
        before = before.replace(line, b"")
    require(after == before, "expected only the five V-65 deletions")


def main():
    a = C.arguments(__doc__)
    ref = C.git("rev-parse", "--verify", a.base + "^{commit}").decode().strip()
    with C.commits(ref, changes=(BASELINE,)) as (base, head, built, scratch):
        old = C.git("show", f"{ref}:{BASELINE}")
        baseline(old, C.git("show", "HEAD:" + BASELINE))
        listed = (HERE / "INPUTS.sha256").read_bytes()
        require(hashlib.sha256(listed).hexdigest() == MANIFEST, "different sources or reader files")
        files = B.inputs(a.store)
        held = C.records(base, "organizations")
        rows, readings, left = B.packet(files, held)
        chosen(rows)
        deferred = {"ORG-000412", "ORG-001868"}
        require(deferred <= {r["org_id"] for r in left if r["category"] == "conflict"},
                "missing conflict after the reading")
        require({r["org_id"] for r in readings if r["verdict"] == "STATED"} == RIGHT.keys() | deferred,
                "years do not match the reading")
        for name, expected in (("packet", rows), ("readings", readings), ("left_out", left)):
            require((HERE / (name + ".csv")).read_bytes() == C.encoded(list(expected[0]), expected), name + " differs")
        proof = C.rows(HERE / "BINDING_PROOF.csv")
        facts(base, head, rows, proof)
        C.rebuilt(head, built, lambda: B.apply(built, rows))

        tests = C.Planted()
        tests.refuse("expected only the five V-65 deletions", lambda: baseline(old, old))
        tests.inputs(listed.decode(), list(files), a.store)
        first, second = rows[:2]
        k = first["org_id"]
        shard = held[k][0]

        def plant(why, file, change):
            tests.refuse(why, lambda: C.damaged(head, file, change, lambda: facts(base, head, rows, proof)))

        plant("wrong evidence", "evidence_" + shard, C.put("evidence_id", proof[0]["evidence_id"],
              evidence_id="EVD-487546"))  # Already held in the stripped facts.
        plant("wrong year", shard, C.put("org_id", k, year_founded="1901"))
        plant("wrong evidence", "evidence_" + shard, C.put("evidence_id", proof[0]["evidence_id"],
              claim_detail=f"year_founded={first['year_founded']}; quote: {second['quote']}"))
        plant("different companies changed", held["ORG-000340"][0], C.put("org_id", "ORG-000340", year_founded="1947"))
        # PolyMet's page dates the merger to 2015 but also says “since 1959”.
        plant("different companies changed", held["ORG-001868"][0], C.put("org_id", "ORG-001868", year_founded="2015"))
        plant("unrelated field changed", shard, C.put("org_id", k, notes="changed elsewhere"))
        tests.refuse("missing or extra proof", lambda: facts(base, head, rows, proof[1:]))
        tests.refuse("wrong company, year or quote", lambda: chosen([first | {"quote": second["quote"]}, *rows[1:]]))
        tests.refuse("wrong proof", lambda: facts(base, head, rows, [proof[0] | {"quote_offset": "999"}, *proof[1:]]))
    print(f"PASS {len(rows)} founding years, {len(left)} omissions, data/ rebuilt byte for byte, {tests.done()} planted errors refused")


if __name__ == "__main__":
    main()
