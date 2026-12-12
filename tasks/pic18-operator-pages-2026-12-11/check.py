"""Replay the eight operator statements on live HTTPS and Wayback, then compare the entire pass."""
from collections import defaultdict
from datetime import date
from pathlib import Path
import runpy

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
BASE = "6fa13ed7351b7d1f7fc7101c7c7032dd9889fd79"
DAY = "2026-12-11"
LABEL = "codex " + HERE.name
SEAL = "e20423b7293d2a195b6bdf077cad7581ccb3fa7d7fb2d6eda2f0038b6783bebe"
plants = runpy.run_path(str(HERE.parent / "pic18-plant-pages-2026-12-11/check.py"))
prior = plants["prior"]
git, parse, require, sha, unique, csv_bytes, gate, Body, value_basis = (
    plants[k] for k in ("git", "parse", "require", "sha", "unique", "csv_bytes", "gate", "Body", "value_basis"))
SITES, EVIDENCE, ARCHIVES, BASIS = (plants[k] for k in ("SITES", "EVIDENCE", "ARCHIVES", "BASIS"))
from atlas import reserved_ids
from matching import same_street, units, buildings
from site_corpus import challenged

APOLLO, COMDESS, AMI, SPROSTY = "SITE-000245", "SITE-001733", "SITE-000436", "SITE-000623"
# Operator, Atlas street, city, prior ZIP, corroborating address and the literal held address fragment.
PLANTS = {
    APOLLO: ("Apollo Plastics, Inc.", "7555 Tyler Blvd Unit 11", "Mentor", "44060", "EVD-340413",
             "7555 Tyler Blvd Unit 11 Mentor, OH 44060"),
    COMDESS: ("Comdess Company, Inc.", "8733 Wooster Pike", "Seville", "", "EVD-340233",
              "8733 Wooster Pike , Seville, OH 44273"),
}
NOTES = {
    APOLLO: "Apollo lists custom injection molding, ultrasonic welding, mold making, assembly and PVC at Unit 11",
    COMDESS: "Comdess describes molding inserts and assembling products. Its contact page gives ZIP 44273",
}
HELD = [
    (APOLLO, "processes", "insert_overmolding", "Joined text obscures the boundary with a product label."),
    (APOLLO, "processes", "extrusion_film_blown", "No blown-film statement."),
    (APOLLO, "processes", "printing_decorating_plastics", "Hot stamping lacks an explicit plastic substrate."),
    (APOLLO, "markets_served", "medical_healthcare_general", "Joined product text does not establish a market."),
    (APOLLO, "street_address", "Unit 10", "The current site page states Unit 11. Suite 10 is historical."),
    (COMDESS, "materials", "pvc", "Graphics on vinyl products do not establish use of PVC as an input."),
    (COMDESS, "materials", "polyethylene_pe", "Graphics on polyethylene products do not establish resin use."),
    (COMDESS, "processes", "rotational_molding", "Equipment history does not specify current production."),
    (COMDESS, "processes", "foam_molding_structural", "Foam walls and cores do not specify structural foam molding."),
    (SPROSTY, "materials", "polypropylene_pp", "No explicit polypropylene use at Smithville."),
    (SPROSTY, "processes", "printing_decorating_plastics", "Historical Wooster work does not settle the current substrate."),
    (SPROSTY, "markets_served", "agriculture", "No explicit agricultural market for the Smithville plant."),
    (AMI, "processes", "fabrication_unspecified", "Shared premises only. The public site record attributes this to Plant 1 without support."),
    (AMI, "processes", "injection_molding", "Cultured marble products do not state injection molding."),
    (AMI, "employee_band_site", "combined plants", "No combined establishment size supported."),
]


def inputs():
    manifest = (HERE / "INPUTS.sha256").read_bytes()
    require(sha(manifest) == SEAL, "reviewed manifest differs")
    sealed = prior["inputs"](manifest, ROOT)
    captures, reads = [list(parse(sealed[str((HERE / name).relative_to(ROOT))]))
                       for name in ("CAPTURES.csv", "READS.csv")]
    require(len(captures) == 8 and len(reads) == 16, "missing row")

    def key(r):
        return r["site_id"], r["field"], r["value"]

    return (unique(captures, key, "claim"),
            unique(reads, lambda r: (*key(r), gate.family_of_text(r["reader_family"])), "reading"))


def premises(site, idx, held):
    sid, oid = site["site_id"], site["org_id"]
    name, street, city, zipcode, eid, fragment = PLANTS[sid]
    address = held[eid]
    require(site["city"] == city and site["zip"] == zipcode and site["site_type"] == "manufacturing_plant"
            and gate.name_key(name) in idx.org_keys(oid)
            and all(fn(site["street_address"]) == fn(street) for fn in (units, buildings))
            and same_street(site["street_address"], street), f"{sid}: wrong plant")
    require([s["site_id"] for s in idx.sites.values()
             if s["org_id"] == oid or same_street(s["street_address"], street)] == [sid], "competing site")
    require(address["record_id"] == sid and address["claim_type"] == "address"
            and address["source_class"] == "own_site" and fragment in address["notes"], "address mismatch")


def body_check(raw, quote):
    body = Body()
    body.feed(raw.decode())
    body.close()
    require(quote in gate.norm_space(" ".join(body.main or body.parts)), "heading-only wording")


def page(r, raw, quote, live):
    text = gate.capture_text(raw)
    start = int(r["live_offset" if live else "archive_offset"])
    require(not challenged(200, raw.decode()) and sha(text.encode()) == r["main_text_sha256"],
            "blocked or changed page text")
    require(text.count(quote) == 1 and text.startswith(quote, start), "quote offset or multiplicity")
    body_check(raw, quote)
    if live:
        print(r["evidence_id"], "live text identical, HTML hash unchanged:", sha(raw) == r["live_sha256"])
    else:
        require(sha(raw) == r["archive_sha256"], "archive bytes differ")
    sid = r["site_id"]
    if sid == APOLLO:
        require("Apollo Plastics, Inc." in text and PLANTS[sid][-1] in text and "Unit 10" not in text,
                "wrong Apollo unit")
    elif sid == COMDESS:
        require("Comdess Company, Inc." in text, "wrong operator")
        if r["field"] == "zip":
            require(quote == "Comdess Company, Inc. 8733 Wooster Pike Seville, OH 44273"
                    and r["value"] == "44273", "wrong ZIP")


def expected():
    captures, reads = inputs()
    base, idx = gate.Index.load(BASE), gate.Index.load()
    held = unique(gate.rows(BASE, "evidence_*.csv"), lambda r: r["evidence_id"], "evidence")
    retired = reserved_ids(ROOT / "tasks")["EVD"]
    require("EVD-483434" in retired, "withdrawn draft ID must stay reserved")
    used = set(held) | {r["evidence_id"] for r in gate.rows(BASE, "archive_links.csv")} | (retired - {"EVD-483434"})
    first = max(int(i[4:]) for i in used) + 1
    builder = gate.builder_family((HERE / "README.md").read_bytes())
    require(builder == "openai" and first == 483426, "builder or allocation changed")
    cache, changes, claims = {}, defaultdict(dict), {}
    evidence, proofs, links, basis = [], [], [], []

    def fetch(url):
        if url not in cache:
            cache[url] = gate.fetch_url(url)
        return cache[url]

    for (sid, field, value), r in captures.items():
        site, eid = base.sites[sid], r["evidence_id"]
        require(eid not in retired and eid == f"EVD-{first+len(evidence):06d}" and site["org_id"] == r["org_id"]
                and site["operating_status"] == "active" and site["verification_tier"] in {"A", "B", "C"}
                and site["state"] == "OH" and site["county"] in prior["PIC18"] and site[field] == "",
                f"{sid}: changed ID, cohort or field")
        if sid not in changes:
            premises(site, base, held)
        google, codex = (reads[sid, field, value, family] for family in ("google", "openai"))
        quote = google["quote"]
        require(20 <= len(quote) <= 200 and all((a["quote"], a["reader_date"], a["verdict"]) ==
                (quote, DAY, "VERIFIED") for a in (google, codex)), "inconsistent readings")
        ev = dict(evidence_id=eid, record_table="sites", record_id=sid,
                  claim_type="address" if field == "zip" else "scope",
                  claim_detail=f'{field} {value} at the single site on the live page; identical wording in Wayback capture {r["capture_date"]}; quote: {quote}',
                  source_class="own_site", source_ref=r["url"], observed_date=DAY,
                  tier_effect="supports_" + site["verification_tier"], created_by=LABEL, address_role="", notes="")
        proof = dict(evidence_id=eid, record_id=sid, claim_sha256=gate.claim_sha256(ev), capture=r["capture"],
                     capture_date=r["capture_date"], capture_sha256=r["archive_sha256"], quote_offset=r["archive_offset"],
                     verdict=google["verdict"], reader_family=google["reader_family"], reader_date=google["reader_date"])
        link = dict(evidence_id=eid, archive_ref=r["capture"].replace("id_/", "/", 1),
                    captured_at=r["capture_date"], created_by=LABEL)
        require(gate.judge(ev, idx)[:2] == ("READ_REQUIRED", "mechanics_clear"), f"{eid}: website or street")
        problem = gate.proof_problem(proof, ev, idx, base, link, date.fromisoformat(DAY), builder, fetch)
        require(not problem, f"{eid}: {problem}")
        page(r, cache[r["capture"]], quote, False)
        page(r, fetch(r["url"]), quote, True)
        changes[sid].setdefault(field, []).append(value)
        claims.setdefault((sid, field, "corrected"), eid)
        if field == "processes":
            basis.append(dict(zip(value_basis.COLS, ("sites", sid, field, value, "stated", eid, DAY))))
        evidence.append(ev)
        proofs.append(proof)
        links.append(link)
        if len(evidence) == 1:
            controls(r, site, base, held, cache, quote, proof, ev, idx, link, builder, fetch)
    require(len(cache) == 6 and len(basis) == 6 and changes.keys() == PLANTS.keys(), "incomplete replay")

    def append(path, additions):
        original = git("show", f"{BASE}:{path}")
        require(original.endswith(b"\n"), f"{path}: incomplete row")
        return original + csv_bytes(additions, parse(original).fieldnames, with_header=False)

    raw = git("show", f"{BASE}:{SITES}")
    reader = parse(raw)
    sites = list(reader)
    require(csv_bytes(sites, reader.fieldnames) == raw, "site round trip")
    for s in sites:
        sid = s["site_id"]
        if sid in changes:
            for field, tokens in changes[sid].items():
                s[field] = ";".join(sorted(tokens))
            s["notes"] += (" " if s["notes"] else "") + NOTES[sid] + f" (operator page read {DAY})."
    fields = prior["CLAIMS"]
    for sid, field, value, reason in HELD:
        require(value not in changes.get(sid, {}).get(field, []), "held value admitted")
        claims[sid, field, "held"] = ""
    checked = [dict(zip(fields, ("sites", *key, eid))) for key, eid in claims.items()]
    hold_cols = ("site_id", "field", "candidate", "reason")
    retired_cols = ("table", "key", "reason")
    removals = [dict(table=table, key="EVD-483434", reason="Retire withdrawn draft Plant 1 attribution. No base row removed.")
                for table in ("evidence", "archive_links")]
    return {"REMOVALS.csv": csv_bytes(removals, retired_cols),
            SITES: csv_bytes(sites, reader.fieldnames), EVIDENCE: append(EVIDENCE, evidence),
            ARCHIVES: append(ARCHIVES, links), "BINDING_PROOF.csv": csv_bytes(proofs, gate.PROOF_COLS),
            "CLAIMS_CHECKED.csv": csv_bytes(checked, fields), "BASIS.csv": csv_bytes(basis, value_basis.COLS),
            "HELD.csv": csv_bytes([dict(zip(hold_cols, row)) for row in HELD], hold_cols)}


def reject(label, fn, *args):
    try:
        fn(*args)
    except SystemExit:
        print("Rejected", label)
        return
    raise SystemExit("escaped control: " + label)


def controls(r, site, base, held, cache, quote, proof, ev, idx, link, builder, fetch):
    reject("heading only", body_check, f"<main><h2>{quote}</h2><p>Other</p></main>".encode(), quote)
    reject("unit", premises, dict(site, street_address="7555 Tyler Blvd Unit 10"), base, held)
    reject("plant", premises, dict(site, org_id=base.sites[AMI]["org_id"]), base, held)
    reject("archive drift", page, r, cache[r["capture"]] + b" ", quote, False)
    reject("live drift", page, r, cache[r["url"]] + b"<main>Different plant</main>", quote, True)
    for bad in (dict(record_id=COMDESS), dict(quote_offset="195"), dict(reader_family="OpenAI"),
                dict(capture_sha256="0"*64), dict(verdict="REJECT"), dict(capture_date=DAY)):
        reason = gate.proof_problem(dict(proof, **bad), ev, idx, base, link, date.fromisoformat(DAY), builder, fetch)
        require(reason, f"accepted altered {list(bad)}")
        print("Rejected", next(iter(bad)))


def check(files):
    previous = list(parse(git("show", f"{BASE}:{BASIS}")))
    rows = sorted(previous + list(parse(files["BASIS.csv"])), key=value_basis.KEY)
    complete = {**files, BASIS: value_basis.render(rows).encode()}

    def compare(path, data):
        require(data == complete[path], f"{path}: replay differs")

    for path, data in complete.items():
        reject("omission " + path, compare, path, b"".join(data.splitlines(keepends=True)[:-1]))
    for sid, field, token in ((APOLLO, "processes", "insert_overmolding"), (COMDESS, "materials", "pvc"),
                              (COMDESS, "zip", "44272"), (AMI, "employee_band_site", "10-49"),
                              (AMI, "processes", "fabrication_unspecified"),
                              (AMI, "site_name", "Plant 2"), (SPROSTY, "processes", "printing_decorating_plastics")):
        data = list(parse(files[SITES]))
        row, = [s for s in data if s["site_id"] == sid]
        row[field] = token
        reject(sid + " " + field, compare, SITES, csv_bytes(data, list(row)))
    reject("ID swap", compare, EVIDENCE, files[EVIDENCE].replace(b"EVD-483426,", b"EVD-483431,"))
    for path in complete:
        compare(path, ((ROOT if path.startswith("data/") else HERE) / path).read_bytes())
    require(set(git("diff", "--name-only", BASE, "--", "data").decode().splitlines()) ==
            {SITES, EVIDENCE, ARCHIVES, BASIS} and not git("ls-files", "--others", "--exclude-standard", "--", "data"),
            "unexpected data paths")
    problems, info = value_basis.check()
    require(not problems, f"basis generation differs: {problems[:3]}")
    print("PASS: 2 sites, 8 witnesses and links, 6 stated processes, 1 material, 1 ZIP, complete delta")
    print("Separate website corpus quotes outside this replay:", info["stated_not_replayed"])


if __name__ == "__main__":
    check(expected())
