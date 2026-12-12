"""Replay four ZIP witnesses on the live and indexed pages. Compare the entire pass."""
from datetime import date
from pathlib import Path
import re
import runpy

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
BASE = "a81f67cff39f06d04f0a96458660ee6824228983"
DAY = "2026-12-11"
LABEL = "codex " + HERE.name
SEAL = "181d2b14e9c4e274a81a14974601468a3eee9b9a74dd445667b3a52f668185a0"
old = runpy.run_path(str(HERE.parent / "pic18-operator-pages-2026-12-11/check.py"))
git, parse, require, sha, unique, csv_bytes, gate, Body, reject, prior = (
    old[k] for k in ("git", "parse", "require", "sha", "unique", "csv_bytes", "gate", "Body", "reject", "prior"))
SITES, EVIDENCE, ARCHIVES = (old[k] for k in ("SITES", "EVIDENCE", "ARCHIVES"))
from atlas import reserved_ids, street_key
from matching import same_street, units, buildings
import site_corpus

CF, QBM, RTS, FAULL = "SITE-000056", "SITE-000209", "SITE-001719", "SITE-001913"
# Separate the location label from the street quote. CF's existing proof includes its label.
ADDRESSES = {
    CF: ("Shipping/Receiving ", "2748 2nd Street Suite C", "Cuyahoga Falls", "44221"),
    QBM: ("QBM Ohio ", "32861 Pin Oak Parkway – Suite C", "Avon Lake", "44012"),
    RTS: ("USA Office ", "2900 Industrial Park Drive", "Austinburg", "44010"),
    FAULL: ("Faull & Son, Inc. ", "515 Holford Ave.", "Niles", "44446"),
}
HOLDS = {
    "SITE-000064": "No readable main text confirming the address.",
    "SITE-000429": "No live address match on the checked page.",
    "SITE-001673": "Possible commercial mailbox. Physical occupancy unresolved.",
    "SITE-001721": "No live address match on the checked page.",
    "SITE-001767": "No live address match on the checked page.",
    "SITE-001796": "Encoding and boilerplate ambiguity. No stable body replay.",
}


def inputs():
    manifest = (HERE / "INPUTS.sha256").read_bytes()
    require(sha(manifest) == SEAL, "review manifest changed")
    files = prior["inputs"](manifest, ROOT)
    captures, reads = [unique(parse(files[str((HERE / name).relative_to(ROOT))]), lambda r: r["site_id"], name)
                       for name in ("CAPTURES.csv", "READS.csv")]
    require(captures.keys() == reads.keys() == ADDRESSES.keys(), "missing or extra source")
    return captures, reads


def address(r, s, idx, quote, codes):
    sid = r["site_id"]
    label, street, city, zipcode = ADDRESSES[sid]
    full = street + (", " if sid == RTS else " ") + city + ", OH " + zipcode
    require(sid == s["site_id"] and r["org_id"] == s["org_id"] and
            gate.name_key(r["operator"]) in idx.org_keys(s["org_id"]), "wrong party or site")
    require(s["city"] == city and s["state"] == "OH" and same_street(s["street_address"], street)
            and units(s["street_address"]) == units(street) and buildings(s["street_address"]) == buildings(street),
            "wrong street, direction, city or suite")
    require(codes == {zipcode} and r["zip"] == zipcode and quote == (label + full if sid == CF else full)
            and not gate.web_street_reason(s["street_address"], quote), "conflicting ZIP or nonphysical address")


def location(text, pos, label):
    require(text[:pos].endswith(label), "location label mismatch")


def pages(r, quote, archive, live):
    sid = r["site_id"]
    label, _, _, zipcode = ADDRESSES[sid]
    require(archive and live and sha(archive) == r["archive_sha256"], "missing source or changed archive")
    a, b = gate.capture_text(archive), gate.capture_text(live)
    require(sha(a.encode()) == r["archive_main_sha256"], "archive text drift")
    offset = int(r["live_offset"])
    if sid == CF:
        # Only the form label at 237:242 on the archived page varies in the live response.
        end = 242 + len(b) - len(a)
        require(b[:237] == a[:237] and b[end:] == a[242:] and re.fullmatch("[a-zA-Z ]{1,40}", b[237:end])
                and "P.O. Box 272 Cuyahoga Falls, OH 44222 " + quote in b, "CF address block changed")
        offset = int(r["archive_offset"]) + len(b) - len(a)
    else:
        require(sha(b.encode()) == r["live_main_sha256"], "live text drift")
        require((len(a) >= 726 and b[-726:] == a[-726:]) if sid == QBM else a == b, "different address context")
    for raw, text, pos, url in ((archive, a, int(r["archive_offset"]), r["capture"]), (live, b, offset, r["url"])):
        html = raw.decode()
        require(not site_corpus.challenged(200, html) and not site_corpus.private_page(url, html), "blocked page")
        body = Body()
        body.feed(html)
        body.close()
        prose = gate.norm_space(" ".join(body.main or body.parts))
        require(text.count(quote) == prose.count(quote) == 1 and text.startswith(quote, pos),
                "shifted, repeated or boilerplate quote")
        if sid != CF:
            location(text, pos, label)
        require(set(re.findall(r"\b44[0-9]{3}\b", text)) == ({zipcode, "44222"} if sid == CF else {zipcode}),
                "unexpected ZIP")
    print(sid, "live/archive offsets", offset, r["archive_offset"], "live HTML hash unchanged", sha(live) == r["live_sha256"])


def expected():
    captures, readings = inputs()
    base, idx = gate.Index.load(BASE), gate.Index.load()
    held = unique(gate.rows(BASE, "evidence_*.csv"), lambda r: r["evidence_id"], "evidence")
    links = unique(gate.rows(BASE, "archive_links.csv"), lambda r: r["evidence_id"], "links")
    used = held.keys() | links.keys() | reserved_ids(ROOT / "tasks")["EVD"]
    first = 1 + max(int(k[4:]) for k in used)
    require(first == 483435, "unexpected allocation including retired IDs")
    original = git("show", f"{BASE}:{SITES}")
    reader = parse(original)
    sites = unique(reader, lambda r: r["site_id"], "Ohio sites")
    require(csv_bytes(sites.values(), reader.fieldnames) == original, "site round trip")
    for sid in ADDRESSES.keys() | HOLDS.keys():
        s = sites[sid]
        require(s["county"] in prior["PIC18"] and s["state"] == "OH" and s["operating_status"] == "active"
                and s["verification_tier"] in {"A", "B", "C"} and s["street_address"] and not s["zip"],
                f"{sid}: unexpected frame")
    cache, evs, proofs, archives, claims = {}, [], [], [], []
    def fetch(url):
        if url not in cache:
            cache[url] = gate.fetch_url(url)
        return cache[url]

    for sid, r in captures.items():
        s, read = sites[sid], readings[sid]
        eid, quote = r["evidence_id"], read["quote"]
        require(read["evidence_id"] == eid and read["verdict"] == "VERIFIED" and read["reader_date"] == DAY
                and gate.family_of_text(read["reader_family"]) == "google", "missing independent reading")
        prior_ev = held[r["prior_id"]]
        require(prior_ev["record_id"] == sid and prior_ev["claim_type"] == "address"
                and prior_ev["source_class"] == "own_site" and gate.same_page(prior_ev["source_ref"], r["url"]),
                "prior witness mismatch")
        codes = {code for ev in held.values() if ev["record_id"] == sid and ev["claim_type"] == "address"
                 for code in re.findall(r"\b44[0-9]{3}\b", ev["claim_detail"] + " " + ev["notes"])}
        address(r, s, base, quote, codes)
        require([k for k, site in base.sites.items() if street_key(site["street_address"]) ==
                 street_key(s["street_address"])] == [sid], "competing Atlas address")
        if sid == CF:
            folder = "tasks/note-street-lookup-2026-11-26"
            proof, = [p for p in parse(git("show", f"{BASE}:{folder}/BINDING_PROOF.csv")) if p["evidence_id"] == eid]
            builder = gate.builder_family(git("show", f"{BASE}:{folder}/README.md"))
            ev, link = prior_ev, links[eid]
            require(eid == ev["evidence_id"] == "EVD-483296" and ev["claim_detail"].partition("quote: ")[2] == quote
                    and ev["source_ref"] == r["url"], "different CF witness")
        else:
            builder = gate.builder_family((HERE / "README.md").read_bytes())
            require(builder == "openai" and eid == f"EVD-{first + len(evs):06d}" and eid not in used, "allocation")
            ev = dict(evidence_id=eid, record_table="sites", record_id=sid, claim_type="address",
                      claim_detail=f'zip {r["zip"]} on the live page; identical wording in Wayback capture {r["capture_date"]}; quote: {quote}',
                      source_class="own_site", source_ref=r["url"], observed_date=DAY,
                      tier_effect="supports_" + s["verification_tier"], created_by=LABEL, notes="ZIP only.", address_role="")
            proof = dict(evidence_id=eid, record_id=sid, claim_sha256=gate.claim_sha256(ev), capture=r["capture"],
                         capture_date=r["capture_date"], capture_sha256=r["archive_sha256"], quote_offset=r["archive_offset"],
                         verdict=read["verdict"], reader_family=read["reader_family"], reader_date=read["reader_date"])
            link = dict(evidence_id=eid, archive_ref=r["capture"].replace("id_/", "/", 1),
                        captured_at=r["capture_date"], created_by=LABEL)
            evs.append(ev)
            proofs.append(proof)
            archives.append(link)
        require(proof["capture"] == r["capture"] and proof["quote_offset"] == r["archive_offset"]
                and proof["capture_date"] == r["capture_date"] and gate.judge(ev, idx)[:2] ==
                ("READ_REQUIRED", "mechanics_clear"), f"{eid}: street or proof mismatch")
        why = gate.proof_problem(proof, ev, idx, base, link, date.fromisoformat(ev["observed_date"]), builder, fetch)
        require(not why, f"{eid}: {why}")
        raw, live = cache[r["capture"]], fetch(r["url"])
        pages(r, quote, raw, live)
        controls(r, s, base, quote, codes, raw, live)
        s["zip"] = r["zip"]
        if r["url"] not in s["sources"].split(";"):
            s["sources"] += (";" if s["sources"] else "") + r["url"]
        label = {CF: "shipping and receiving", QBM: "QBM Ohio", RTS: "USA Office", FAULL: "Faull & Son"}[sid]
        s["notes"] += (" " if s["notes"] else "") + f'ZIP {r["zip"]} from {label} address ({eid}, checked {DAY}).'
        claims.append(("sites", sid, "zip", "corrected", eid))
    require(len(cache) == 8 and len(evs) == 3, "missing replay")
    claims.extend(("sites", sid, "zip", "held", "") for sid in HOLDS)

    def append(path, additions):
        data = git("show", f"{BASE}:{path}")
        require(data.endswith(b"\n"), "incomplete base")
        return data + csv_bytes(additions, parse(data).fieldnames, with_header=False)

    return {SITES: csv_bytes(sites.values(), reader.fieldnames), EVIDENCE: append(EVIDENCE, evs),
            ARCHIVES: append(ARCHIVES, archives), "BINDING_PROOF.csv": csv_bytes(proofs, gate.PROOF_COLS),
            "CLAIMS_CHECKED.csv": csv_bytes([dict(zip(prior["CLAIMS"], r)) for r in claims], prior["CLAIMS"]),
            "HELD.csv": csv_bytes([dict(site_id=k, reason=v) for k, v in HOLDS.items()], ["site_id", "reason"])}


def controls(r, site, idx, quote, codes, raw, live):
    def bad(label, s=site, q=quote, row=r, values=codes):
        reject(label, address, row, s, idx, q, values)
    bad("wrong site", dict(site, site_id="SITE-000064"))
    bad("wrong street", dict(site, street_address="1 Other Road"))
    bad("wrong unit", dict(site, street_address=site["street_address"] + " Unit G"))
    bad("altered quote", q=quote[:-1] + "X")
    bad("operator", row=dict(r, operator="Other Company"))
    bad("conflicting ZIP", values=codes | {"44222"})
    if r["site_id"] == CF:
        bad("wrong direction", dict(site, street_address="2748 N 2nd Street Suite C"))
        reject("changed live street", pages, r, quote, raw, live.replace(b"2748", b"2749"))
        bad("secondary postal address", q="P.O. Box 272 Cuyahoga Falls, OH 44222", row=dict(r, zip="44222"))
    if r["site_id"] == QBM:
        reject("other party label", location, gate.capture_text(live).replace("QBM Ohio ", "ABC Ohio "),
               int(r["live_offset"]), ADDRESSES[QBM][0])
        bad("non-Ohio location", dict(site, city="Buffalo", state="NY"))
    reject("offset", pages, dict(r, archive_offset="1"), quote, raw, live)
    reject("blind", pages, r, quote, raw, b"")
    reject("archive drift", pages, r, quote, raw + b" ", live)


def check(files):
    def compare(path, data):
        require(files[path] == data, f"{path}: replay differs")
    for path, data in files.items():
        reject("skip " + path, compare, path, b"".join(data.splitlines(keepends=True)[:-1]))
    rows = list(parse(files[SITES]))
    for sid, field, bad in ((CF, "zip", "44222"), (QBM, "city", "Buffalo"), (RTS, "site_type", "hq_only"),
                            ("SITE-001673", "zip", "44141"), ("SITE-001733", "zip", "")):
        row, = [s for s in rows if s["site_id"] == sid]
        before, row[field] = row[field], bad
        reject(sid + " " + field, compare, SITES, csv_bytes(rows, list(row)))
        row[field] = before
    for path in files:
        compare(path, ((ROOT if path.startswith("data/") else HERE) / path).read_bytes())
    require(set(git("diff", "--name-only", BASE, "--", "data").decode().splitlines()) == {SITES, EVIDENCE, ARCHIVES}
            and not git("ls-files", "--others", "--exclude-standard", "--", "data"), "other data changes")
    print("PASS: four ZIPs, one reused and three new witnesses, six holds, complete data delta")


if __name__ == "__main__":
    check(expected())
