"""Replay North Canton's two activity disclosures and public parcel check at this pass commit."""
from datetime import date, datetime, timezone
import json
from pathlib import Path
import runpy

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
BASE = "151a6b1ba06655264754646796a1292c95a08643"
DAY = "2026-12-11"
SEAL = "a940c55c8fafc112b13db4552f35fcf64de94e86d955af10641df207aecf532a"
SID, ORG = "SITE-000545", "ORG-000511"
LOG = "data/inclusion_log.csv"
ARCHIVES = "data/archive_links.csv"
LABEL = "codex " + HERE.name
old = runpy.run_path(str(HERE.parent / "pic18-operator-pages-2026-12-11/check.py"))
git, parse, require, sha, unique, csv_bytes, gate, Body, reject, prior, SITES, EVIDENCE = (
    old[k] for k in ("git", "parse", "require", "sha", "unique", "csv_bytes", "gate", "Body", "reject",
                     "prior", "SITES", "EVIDENCE"))
from atlas import reserved_ids
import site_corpus

ADDRESS = "Polymer Packaging, Inc. 9239 Akcan Cir. NW North Canton, Ohio 44720"
LOCAL = "Our North Canton headquarters is home to sales, customer service, and warehousing and distribution"
AREA = "Our North Canton facility includes approximately 33,000 square feet of warehouse and distribution space"


def inputs():
    manifest = (HERE / "INPUTS.sha256").read_bytes()
    require(sha(manifest) == SEAL, "changed inputs")
    files = prior["inputs"](manifest, ROOT)
    captures, parcels = (list(parse(files[str((HERE / f).relative_to(ROOT))])) for f in ("CAPTURES.csv", "PARCEL.csv"))
    require(len(captures) == 2 and len(parcels) == 1, "missing or repeated source")
    return captures, parcels[0]


def identity(s):
    require((s["site_id"], s["org_id"], s["street_address"], s["city"], s["state"], s["zip"], s["county"]) ==
            (SID, ORG, "9239 Akcan Circle N.W.", "North Canton", "OH", "44720", "Stark")
            and not gate.web_street_reason(s["street_address"], ADDRESS), "site or address mismatch")


def context(text, quote, offset):
    require(text.count(quote) == 1 and text.startswith(quote, offset), "missing, repeated or shifted quotation")
    if quote == LOCAL:
        require("our headquarters in North Canton, Ohio, and our manufacturing facility in Allendale, Michigan" in text
                and 0 <= text.find(ADDRESS) < offset < text.find("Allendale, Michigan – Manufacturing")
                and text.count(ADDRESS) == 1, "wrong location block")
    else:
        require(quote == AREA and offset < text.find("North Canton, Ohio Our headquarters supports sales, customer service, warehousing, and distribution")
                < text.find("Allendale, Michigan Our manufacturing operation"), "missing area or wrong facility")


def page(r, raw):
    require(raw and sha(raw) == r["sha256"], "unavailable or changed operator page")
    html, text = raw.decode(), gate.capture_text(raw)
    require(not site_corpus.challenged(200, html) and not site_corpus.private_page(r["url"], html)
            and sha(text.encode()) == r["main_sha256"], "blocked or changed main text")
    body = Body()
    body.feed(html)
    body.close()
    require(gate.norm_space(" ".join(body.main or body.parts)).count(r["quote"]) == 1, "missing body disclosure")
    context(text, r["quote"], int(r["quote_offset"]))
    reject("generic activity", context, text, "manufacturing", 0)
    reject("shifted quotation", context, text, r["quote"], int(r["quote_offset"]) + 1)
    reject("swapped city", context, text.replace("North Canton", "Allendale"), r["quote"], int(r["quote_offset"]))
    reject("Michigan bleed", context, text.replace("Allendale, Michigan", "North Canton, Ohio"),
           r["quote"], int(r["quote_offset"]))
    reject("truncated local functions", context, text, r["quote"][:-13], int(r["quote_offset"]))


def parcel(row, features):
    def iso(ms):
        return datetime.fromtimestamp(ms / 1000, timezone.utc).date().isoformat()
    require(len(features) == 1, "missing or ambiguous parcel")
    a = features[0]["attributes"]
    require(a["PIN"] == row["pin"] == "2014477" and " ".join(a["SITE_ADDRESS"].split()) == row["address"]
            == "9239 AKCAN CIR NW NORTH CANTON OH 44720 4581" and a["TAX_DISTRICT_NAME"] == row["district"],
            "wrong parcel or address")
    require(a["CLASSIFICATION"] == row["classification"] == "COMMERCIAL"
            and a["LAND_USE_CODE"] == row["use_code"] == "480"
            and a["LAND_USE_DESCRIPTION"] == row["description"] == "C - COMMERCIAL WAREHOUSE",
            "warehouse use unconfirmed")
    require(str(a["TAXYR"]) == row["tax_roll"] == "2027" and iso(a["UpdatedDate"]) == row["updated"] == DAY
            and iso(a["LAST_PROPERTY_INSPECTION_DATE"]) == row["inspected"] == "2024-10-30",
            "tax roll or observation dates differ")


def expected():
    rows, county = inputs()
    original = git("show", f"{BASE}:{SITES}")
    reader = parse(original)
    sites = unique(reader, lambda s: s["site_id"], "Ohio sites")
    require(csv_bytes(sites.values(), reader.fieldnames) == original, "site round trip")
    site = sites[SID]
    identity(site)
    for field, value in (("site_id", "SITE-000546"), ("org_id", "ORG-000512"), ("city", "Allendale"),
                         ("street_address", "9239 Akcan Circle S.W."), ("street_address", "9239 Akcan Circle N.W. Unit 2")):
        reject("wrong " + field, identity, dict(site, **{field: value}))
    require(site["site_type"] == "manufacturing_plant" and site["verification_tier"] == "A"
            and site["ring_primary"] == "1" and site["naics_primary"] == "326199"
            and site["naics_primary_source_type"] == "researcher_inferred", "unexpected base classification")
    base, idx = gate.Index.load(BASE), gate.Index.load()
    held = unique(gate.rows(BASE, "evidence_*.csv"), lambda r: r["evidence_id"], "evidence")
    anchor = held["EVD-399487"]
    require(anchor["record_id"] == SID and anchor["claim_type"] == "address" and anchor["source_class"] == "own_site"
            and anchor["source_ref"] == rows[1]["url"] and "polymer packaging" in base.org_keys(ORG)
            and anchor["notes"] == "quote: North Canton Location (HQ) 9239 Akcan Circle N.W. North Canton, OH 44720",
            "missing held HQ address")
    used = held.keys() | reserved_ids(ROOT / "tasks")["EVD"] | {r["evidence_id"] for r in gate.rows(BASE, "archive_links.csv")}
    first = max(int(k[4:]) for k in used) + 1
    require(first == 483438, "unexpected allocation")
    builder = gate.builder_family((HERE / "README.md").read_bytes())
    evidence, proofs, links = [], [], []
    for i, r in enumerate(rows):
        url, eid = r["url"], r["evidence_id"]
        require(r["quote"] == (LOCAL, AREA)[i] and eid == f"EVD-{first+i:06d}" and builder == "openai"
                and gate.family_of_text(r["reader_family"]) == "google" and r["reader_date"] == DAY, "reading or ID")
        raw = gate.fetch_url(url)
        page(r, raw)
        match = gate.ARCHIVE_RE.fullmatch(r["archive"])
        require(match and match[2] and gate.same_page(match[3], url), "wrong archived page")
        stamp = datetime.strptime(match[1], "%Y%m%d%H%M%S")
        archive = gate.fetch_url(r["archive"])
        page(dict(r, url=r["archive"], sha256=r["archive_sha256"]), archive)
        links.append(dict(evidence_id=eid, archive_ref=r["archive"].replace("id_/", "/", 1),
                          captured_at=stamp.date().isoformat(), created_by=LABEL))
        reject("blind page", page, r, b"")
        reject("changed page", page, r, raw + b" ")
        detail = ("North Canton HQ sales, customer service, warehousing and distribution",
                  "North Canton warehouse and distribution space")[i]
        ev = dict(evidence_id=eid, record_table="sites", record_id=SID, claim_type="activity",
                  claim_detail=f'{detail}; quote: {r["quote"]}', source_class="own_site", source_ref=url,
                  observed_date=DAY, tier_effect="supports_A", created_by=LABEL, notes="", address_role="")
        proof = dict(evidence_id=eid, record_id=SID, claim_sha256=gate.claim_sha256(ev), capture=url,
                     capture_date=DAY, capture_sha256=r["sha256"], quote_offset=r["quote_offset"],
                     verdict=r["verdict"], reader_family=r["reader_family"], reader_date=r["reader_date"])
        require(gate.judge(ev, idx)[:2] == ("READ_REQUIRED", "mechanics_clear"), "operator mismatch")
        why = gate.proof_problem(proof, ev, idx, base, None, date.fromisoformat(DAY), builder, {url: raw}.__getitem__)
        require(not why, f"{eid}: {why}")
        evidence.append(ev)
        proofs.append(proof)
        site["sources"] += ";" + url
        print(eid, url, "verified body offset", r["quote_offset"])

    raw = gate.fetch_url(county["url"])
    require(raw, "unavailable parcel")
    result = json.loads(raw)
    require(not result.get("exceededTransferLimit"), "truncated parcel response")
    features = result["features"]
    parcel(county, features)
    reject("parcel skipped", parcel, county, [])
    reject("competing parcels", parcel, county, features * 2)
    reject("tax roll as observation", parcel, dict(county, updated="2027-01-01"), features)
    for key, value in (("PIN", "2014478"), ("LAND_USE_CODE", "000"), ("SITE_ADDRESS", "9239 AKCAN CIR SW")):
        reject("bad " + key, parcel, county, [{"attributes": dict(features[0]["attributes"], **{key: value})}])
    print("Parcel projection verified. Original response digest match:", sha(raw) == county["response_sha256"])

    site["site_type"] = "warehouse_distribution"
    site["notes"] += (" 2026-12-11: North Canton combines warehousing and distribution with HQ, sales and customer service"
                      " (EVD-483438, EVD-483439). Stark County use 480 supports the physical type. Floor share unknown."
                      " The operator places manufacturing in Allendale, Michigan. Ring and inferred NAICS under review.")
    hold = dict(date=DAY, entity="Polymer Packaging, Inc. North Canton SITE-000545",
                decision="HOLD ring/scope and NAICS for owner review", rule_cited="SCHEMA §1 R1, R9, B14 and §4.5; AGENTS §2 rule 9",
                researcher=LABEL, notes="The warehouse and HQ use conflicts with the basis for Ring 1 and inferred"
                " NAICS 326199. Which ring and scope apply here, and what site code has independent support?"
                " Both values remain unresolved. " + rows[0]["url"])

    def append(path, additions):
        data = git("show", f"{BASE}:{path}")
        require(data.endswith(b"\n"), "incomplete base")
        return data + csv_bytes(additions, parse(data).fieldnames, with_header=False)

    fields = prior["CLAIMS"]
    claims = [dict(zip(fields, ("sites", SID, *r))) for r in (("site_type", "corrected", rows[0]["evidence_id"]),
              ("ring_primary", "held", ""), ("naics_primary", "held", ""))]
    return {SITES: csv_bytes(sites.values(), reader.fieldnames), EVIDENCE: append(EVIDENCE, evidence),
            LOG: append(LOG, [hold]), ARCHIVES: append(ARCHIVES, links),
            "BINDING_PROOF.csv": csv_bytes(proofs, gate.PROOF_COLS),
            "CLAIMS_CHECKED.csv": csv_bytes(claims, fields)}


def check(files):
    def compare(path, data):
        require(files[path] == data, f"{path}: replay differs")
    for path, data in files.items():
        reject("omission " + path, compare, path, b"".join(data.splitlines(keepends=True)[:-1]))
    rows = list(parse(files[SITES]))
    for sid, field, bad in ((SID, "site_type", "hq_only"), (SID, "ring_primary", "3"),
                            (SID, "naics_primary", ""), (SID, "last_activity_date", DAY),
                            ("SITE-000056", "site_type", "warehouse_distribution")):
        row, = [s for s in rows if s["site_id"] == sid]
        before, row[field] = row[field], bad
        reject(sid + " " + field, compare, SITES, csv_bytes(rows, list(row)))
        row[field] = before
    for path in files:
        compare(path, ((ROOT if path.startswith("data/") else HERE) / path).read_bytes())
    require(set(git("diff", "--name-only", BASE, "--", "data").decode().splitlines()) == {SITES, EVIDENCE, LOG, ARCHIVES}
            and not git("ls-files", "--others", "--exclude-standard", "--", "data"), "other data changes")
    print("PASS: one physical type, two operator proofs, one parcel check and one owner hold")


if __name__ == "__main__":
    check(expected())
