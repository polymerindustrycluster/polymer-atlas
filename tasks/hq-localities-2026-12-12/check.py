"""Rebuild the five HQ corrections from the reviewed pages and Census results."""
if not __debug__:
    raise SystemExit("Run without -O")

from collections import Counter
from copy import deepcopy
from datetime import date
import json
from pathlib import Path
import runpy
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
TASK = HERE.relative_to(ROOT).as_posix()
BASE = "95b1d646e29a675cad2b024f6b7534708dc7d6f7"
DAY = "2026-12-12"
LABEL = "codex " + HERE.name
SEAL = "207ec30bc20cd68ad082f5ad08c14fb9588dd569965cfb4c50658e97ac505362"
prior = runpy.run_path(str(HERE.parent / "pic18-operator-zip-2026-12-11/check.py"))
git, parse, require, sha, unique, csv_bytes, gate, reject = (
    prior[k] for k in ("git", "parse", "require", "sha", "unique", "csv_bytes", "gate", "reject"))
from atlas import reserved_ids, shard_of
from regions import PIC18

TRANS, INTRA, EXCEL, JM, SLES, HOLD = ("ORG-" + n for n in
    ("000105", "000384", "000668", "000911", "001776", "000149"))
MOVED = {TRANS: 10, INTRA: 2, EXCEL: 1, JM: 5}
PRIOR = {TRANS: "pilot/ORG-000105/web-1", INTRA: "known/ORG-000384/supplement/web-1",
         JM: "known/ORG-000911/location"}
ADJACENT = "41d36a0a83967422ecd0800dc627e2a8b9cbab628e0dbab0b8502b0833969cfb"


def held(path, url, digest):
    meta = json.loads((path / "meta.json").read_bytes())
    raw = (path / "body").read_bytes()
    require(meta["url"] == meta["final_url"] == url and meta["status"] == "ok"
            and int(meta["http_status"]) == 200 and meta["sha256"] == sha(raw) == digest, path.name)
    return raw


def county(r, data):
    result = json.loads(data)["result"]
    src = result["input"]
    require(sha(data) == r["census_sha256"] and src["address"] == {"address": r["query"]}
            and src["benchmark"]["benchmarkName"] == "Public_AR_Current"
            and src["vintage"]["vintageName"] == "Current_Current", "Census query")
    match, = result["addressMatches"]
    area, = match["geographies"]["Counties"]
    require(match["matchedAddress"] == r["matched"] and area["BASENAME"] == r["county"]
            and area["GEOID"] == area["STATE"] + area["COUNTY"] == r["fips"]
            and match["addressComponents"]["state"] == r["state"]
            and match["addressComponents"]["city"] == r["city"].upper(), "Census county or place")


def pages(r, folder, live, archive):
    oid = r["record_id"]
    quote = r["quote"]
    a, b = gate.capture_text(live), gate.capture_text(archive)
    require(sha(archive) == r["archive_sha256"], "changed archive")
    for text, offset in ((a, r["live_offset"]), (b, r["archive_offset"])):
        require(text.count(quote) == 1 and text.index(quote) == int(offset), "HQ quote or offset")
    if oid == EXCEL:
        # A contact form label varies after the headquarters block.
        require(a[:760] == b[:760] and a.endswith(b[765:]) and a.lower().count("headquarters") == 1,
                "Arlington context")
    else:
        require(sha(a.encode()) == r["main_sha256"], "live main text drift")
    if oid == SLES:
        for raw, text in ((live, a), (archive, b)):
            require(b"Recycling Locations in Canton &amp; Alliance, Ohio | Slesnick Recycling" in raw
                    and quote + " Alliance Processing & Drop Off" in text, "Alliance role or Ohio title")
    if oid in PRIOR:
        original = held(folder / PRIOR[oid], r["url"], r["prior_sha256"])
        require(a == b == gate.capture_text(original), "historic page differs")
    if oid == JM:
        require(a.index("717 17th Street Denver, CO 80202") == 183, "Denver address")
    if oid == TRANS:
        body = held(folder / "pilot/ORG-000105/web-3", "https://www.transcendia.com/locations", ADJACENT)
        require(gate.capture_text(body).index("250 S. Northwest Hwy, Suite 201 Park Ridge , IL 60068") == 1126,
                "Park Ridge location")
    print(oid, "both passages verified, live SHA-256", sha(live), "main text", sha(a.encode()))


def witness(r, org):
    eid, oid = r["evidence_id"], r["record_id"]
    cap = r["capture"]
    stamp = gate.ARCHIVE_RE.fullmatch(cap)[1]
    captured = date(int(stamp[:4]), int(stamp[4:6]), int(stamp[6:8])).isoformat()
    place = f'{r["city"]}, {r["state"]}'
    detail = f'HQ {place} on the live page, identical wording in Wayback capture {captured}'
    if oid == INTRA:
        detail = "US entity " + detail
    note = f'Census Geocoder {r["fips"]} ({r["county"]}) at {r["matched"]}.'
    if oid == TRANS:
        note += " Street from https://www.transcendia.com/locations."
    ev = dict(evidence_id=eid, record_table="organizations", record_id=oid, claim_type="address",
              claim_detail=detail + "; quote: " + r["quote"], source_class="own_site", source_ref=r["url"],
              observed_date=DAY, tier_effect="supports_" + org["verification_tier"], created_by=LABEL,
              notes=note, address_role="physical")
    proof = dict(evidence_id=eid, record_id=oid, claim_sha256=gate.claim_sha256(ev), capture=cap,
                 capture_date=captured, capture_sha256=r["archive_sha256"], quote_offset=r["archive_offset"],
                 verdict=r["verdict"], reader_family=r["reader_family"], reader_date=r["reader_date"])
    link = dict(evidence_id=eid, archive_ref=cap.replace("id_/", "/", 1), captured_at=captured, created_by=LABEL)
    return ev, proof, link


def project(folder):
    manifest = (HERE / "INPUTS.sha256").read_bytes()
    require(sha(manifest) == SEAL, "review inventory differs")
    files = prior["prior"]["inputs"](manifest, ROOT)
    rows = unique(parse(files[TASK + "/CAPTURES.csv"]), lambda r: r["record_id"], "readings")
    require(list(rows) == [*MOVED, SLES], "missing or extra reading")
    builder = gate.builder_family((HERE / "README.md").read_bytes())
    require(builder == "openai", "builder")
    base = gate.Index.load(BASE)
    idx = deepcopy(base)
    used = {r["evidence_id"] for mask in ("evidence_*.csv", "archive_links.csv") for r in gate.rows(BASE, mask)}
    used.update(reserved_ids(ROOT / "tasks")["EVD"])
    first = 1 + max(int(k[4:]) for k in used)
    proofs, links, witnesses, inclusions, claims = [], [], [], [], []
    for i, (oid, r) in enumerate(rows.items()):
        org = idx.orgs[oid]
        eid = r["evidence_id"]
        require(eid == f"EVD-{first+i:06d}" and org["legal_name"] == r["name"]
                and (org["hq_city"], org["hq_state"], org["hq_county"], org["hq_country"], org["hq_in_scope"])
                == (r["old_city"], "OH", r["old_county"], "US", "ne_ohio"), "allocation or base identity")
        if oid == SLES:
            result = files[TASK + "/canton.json"]
        else:
            path = folder / ("county-" + oid)
            url = json.loads((path / "meta.json").read_bytes())["url"]
            require(url.startswith("https://geocoding.geo.census.gov/geocoder/geographies/onelineaddress?"),
                    "wrong Census endpoint")
            result = held(path, url, r["census_sha256"])
        county(r, result)
        for key in ("city", "state", "county", "fips", "matched"):
            reject("wrong " + key, county, dict(r, **{key: "other"}), result)
        scope = "national_us" if r["state"] != "OH" else "ne_ohio"
        require(scope == "national_us" or r["county"] in PIC18, "regional scope")
        for key, value in dict(hq_city=r["city"], hq_state=r["state"], hq_county=r["county"], hq_in_scope=scope).items():
            if org[key] != value:
                org[key] = value
                claims.append(("organizations", oid, key, "corrected", eid))
        ev, proof, link = witness(r, org)
        require(gate.judge(ev, idx)[:2] == ("READ_REQUIRED", "mechanics_clear"), "wrong website or claim")
        require(gate.judge(dict(ev, source_ref="https://example.org/wrong"), idx)[0] == "FAIL",
                "accepted other domain")
        archive = gate.fetch_url(r["capture"])
        fault = gate.proof_problem(proof, ev, idx, base, link, date.fromisoformat(DAY), builder,
                                   {r["capture"]: archive}.__getitem__)
        require(not fault, f"{eid}: {fault}")
        live = gate.fetch_url(r["url"])
        pages(r, folder, live, archive)
        reject("changed archive", pages, r, folder, live, archive + b" ")
        reject("wrong address", pages, dict(r, quote=r["quote"] + " elsewhere"), folder, live, archive)
        reject("shifted quote", pages, dict(r, live_offset="9999"), folder, live, archive)
        explanation = f'{r["old_city"]}, OH superseded for HQ only.'
        if oid == SLES:
            explanation += " The Alliance processing label conflicts with its hq_only tag."
        if oid == INTRA:
            explanation += " US entity only, no worldwide HQ claim."
        org["notes"] += f' HQ {r["city"]}, {r["state"]} ({eid}, Census {r["fips"]}). {explanation}'
        inclusions.append(dict(date=DAY, entity=oid + " " + org["legal_name"], researcher=LABEL,
            decision=f'Correct HQ to {r["city"]}, {r["state"]} ({r["county"]}), {scope}',
            rule_cited="SCHEMA §4.4 and Appendix C §4", notes=eid + ". " + explanation + " Sites unchanged."))
        proofs.append(proof)
        links.append(link)
        witnesses.append(ev)
    claims.extend(("organizations", HOLD, "hq_" + k, "held", "") for k in ("city", "state", "county", "in_scope"))
    header = ("table", "record_id", "field", "verdict", "evidence_id")
    out = {TASK + "/BINDING_PROOF.csv": csv_bytes(proofs, gate.PROOF_COLS),
           TASK + "/CLAIMS_CHECKED.csv": csv_bytes([dict(zip(header, row, strict=True)) for row in claims], header)}
    for path, new in (("data/inclusion_log.csv", inclusions), ("data/archive_links.csv", links)):
        history = git("show", f"{BASE}:{path}")
        out[path] = history + csv_bytes(new, parse(history).fieldnames, with_header=False)
    return out | shards(idx, witnesses)


def shards(idx, witnesses):
    out = {}
    for prefix, key in (("organizations", "org_id"), ("evidence_organizations", "evidence_id")):
        records, header = {}, None
        for state in ("OH", "IL", "LA", "TX", "CO"):
            path = f"data/{prefix}_{state}.csv"
            blob = git("show", f"{BASE}:{path}")
            reader = parse(blob)
            group = unique(reader, lambda r: r[key], path)
            header = header or reader.fieldnames
            require(csv_bytes(group.values(), header) == blob, "base round trip or header")
            records[state] = group
        if key == "org_id":
            for oid in (*MOVED, SLES):
                records["OH"][oid] = {k: idx.orgs[oid][k] for k in records["OH"][oid]}
        else:
            old = [r for r in records["OH"].values() if r["record_id"] in MOVED]
            require(Counter(r["record_id"] for r in old) == MOVED, "missing earlier evidence")
            records["OH"].update({e["evidence_id"]: e for e in witnesses})
        for rid, record in list(records["OH"].items()):
            oid = record["org_id" if key == "org_id" else "record_id"]
            if oid not in MOVED:
                continue  # Older placement discrepancies on other records are outside this pass.
            org = idx.orgs[oid]
            tag = shard_of("org", org["hq_state"], org["hq_country"])[0]
            require(tag != "OH" and rid not in records[tag], "unexpected move or collision")
            records[tag][rid] = records["OH"].pop(rid)
        for state, group in records.items():
            # The Ohio evidence shard already contains inversions. Preserve its existing order.
            order = group if state == "OH" else sorted(group)
            out[f"data/{prefix}_{state}.csv"] = csv_bytes([group[k] for k in order], header)
    return out


def compare(wanted, actual):
    require(wanted == actual, "incomplete or unrelated change")


def controls(files):
    for path, key, rid, cell, value in (
        ("organizations_OH", "org_id", HOLD, "hq_county", ""),
        ("organizations_IL", "org_id", TRANS, "trade_names", "Indelco"),
        ("organizations_LA", "org_id", INTRA, "website", "https://www.jm.com/"),
        ("evidence_organizations_TX", "evidence_id", "EVD-483445", "record_table", "sites"),
        ("evidence_organizations_CO", "evidence_id", "EVD-016723", None, None),
        ("archive_links", "evidence_id", "EVD-483447", None, None),
    ):
        original = files["data/" + path + ".csv"]
        rows = list(parse(original))
        target, = [r for r in rows if r[key] == rid]
        if cell:
            target[cell] = value
        else:
            rows.remove(target)
        reject((cell or "lost row") + " " + rid, compare, original, csv_bytes(rows, list(rows[0])))
    claims = files[TASK + "/CLAIMS_CHECKED.csv"]
    reject("omitted hold", compare, claims, b"".join(s for s in claims.splitlines(True) if HOLD.encode() not in s))


def main():
    if len(sys.argv) != 2:
        raise SystemExit("Pass the held November 24 captures directory")
    require(not git("status", "--porcelain", "-z", "--untracked-files=all"), "dirty checkout")
    require(git("merge-base", BASE, "HEAD").decode().strip() == BASE, "wrong base")
    expected = project(Path(sys.argv[1]))
    controls(expected)
    queue = "tasks/QUEUE.md"
    paths = set(expected) | {queue} | {TASK + "/" + name for name in (
        "check.py", "README.md", "AUDIT.md", "CAPTURES.csv", "INPUTS.sha256", "canton.json")}
    require(set(git("diff", "--name-only", "--no-renames", "-z", BASE, "HEAD").decode().split("\0")) == paths | {""},
            "unexpected paths")
    for path in paths:
        current = git("show", "HEAD:" + path)
        require(git("ls-tree", "-z", "HEAD", "--", path).startswith(b"100644 blob ")
                and current == (ROOT / path).read_bytes(), "changed or missing blob")
        if path in expected:
            compare(expected[path], current)
        if path == queue:
            line, = [s for s in current.splitlines(True) if b"claimed:atlas-1211-hq " in s]
            compare(git("show", f"{BASE}:{queue}"), current.replace(line, b""))
    print("PASS five headquarters, five Census county results, one hold, 18 earlier witnesses moved, exact delta")


if __name__ == "__main__":
    main()
