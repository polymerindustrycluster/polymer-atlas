"""Replay the operator's named Alliance role and the entire change at this pass commit."""
if not __debug__:
    raise SystemExit("Run without -O")

import argparse
from datetime import date
import json
from pathlib import Path
import runpy

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
TASK = "tasks/" + HERE.name
BASE = "adc6c8f0aa72fea5d80bb72a5507edb862d05126"
SEAL = "8b1a5924fb3623f9eb1be2c1356b688dfb9c74c54da6515280b0653f72da01ce"
SID, ORG, EID = "SITE-001855", "ORG-001776", "EVD-483448"
DAY, STAMP = "2026-12-12", "2026-11-21"
LABEL = "codex " + HERE.name
old = runpy.run_path(str(HERE.parent / "pic18-north-canton-role-2026-12-11/check.py"))
git, parse, require, sha, unique, csv_bytes, gate, Body, reject, prior, SITES, EVIDENCE, ARCHIVES = (
    old[k] for k in ("git", "parse", "require", "sha", "unique", "csv_bytes", "gate", "Body", "reject",
                     "prior", "SITES", "EVIDENCE", "ARCHIVES"))
from atlas import reserved_ids
import site_corpus


def inputs():
    manifest = (HERE / "INPUTS.sha256").read_bytes()
    require(sha(manifest) == SEAL, "changed input list")
    captures, gaps, notes, inspections = prior["inputs"](manifest, ROOT).values()
    r, = parse(captures)
    g, = [x for x in parse(gaps) if x["site_id"] == SID]
    n, = [x for x in parse(notes) if x["site_id"] == SID]
    i, = [x for x in parse(inspections) if x["record_id"] == SID]
    require(g["disposition"] == "HELD" and g["gate_results"] == "2 FAIL name_not_held"
            and g["comparison_name"] == "ALLIANCE RECYCLING CENTER INC."
            and n["hold_class"] == g["prior_notes"] == "TWO_STREETS"
            and n["candidates"] == "700 3rd St SE || 15969 River St." and n["verdict"] == "STILL_UNCERTAIN"
            and i["city_as_printed"] == "CANTON" and i["street_as_printed"] == "700 3RD STREET S.E."
            and "346534290, type B, first 2021-03-29" in i["witness_detail"], "prior holds differ")
    return r


def identity(site, idx):
    org = idx.orgs[ORG]
    trade = "Slesnick Recycling — Alliance Recycling Center"
    require(org["legal_name"] == "S. Slesnick Company" and org["trade_names"] == trade
            and org["website"] == "https://slesnick.com" and org["hq_city"] == "Canton"
            and site["site_name"] == f'{org["legal_name"]} ({trade})'
            and (site["site_id"], site["org_id"], site["city"], site["state"]) == (SID, ORG, "Alliance", "OH")
            and [k for k, s in idx.sites.items() if "alliance recycling center" in s["site_name"].casefold()] == [SID]
            and {k: s["city"] for k, s in idx.sites.items() if s["org_id"] == ORG}
            == {SID: "Alliance", "SITE-002050": "Canton"}, "wrong site, operator or locality")


def context(text, quote, r):
    block = text[-422:]  # Includes breadcrumb. Testimonials before this block can move.
    require(sha(block.encode()) == r["location_block_sha256"] and text.count(quote) == 1
            and "Slesnick Recycling Headquarters 700 3rd Street S.E. Canton " + quote in block
            and quote.startswith("Alliance Processing & Drop Off - Paper, Metals & Plastic Alliance Recycling Center now processes ")
            and sha(quote.encode()) == r["quote_sha256"], "wrong place or missing role")
    return block


def page(raw, key, quote, r):
    require(raw, "missing page")
    html = raw.decode()
    require(not site_corpus.challenged(200, html) and not site_corpus.private_page(r[key], html), "blocked page")
    body = Body()
    body.feed(html)
    body.close()
    require(gate.norm_space(" ".join(body.main or body.parts)).count(quote) == 1, "missing body quote")
    text = gate.capture_text(raw)
    if key == "capture":
        require(sha(raw) == r["capture_sha256"] and text.startswith(quote, int(r["quote_offset"])), "archive drift")
    return context(text, quote, r)


def project(saved):
    r = inputs()
    original = git("show", f"{BASE}:{SITES}")
    reader = parse(original)
    sites = unique(reader, lambda s: s["site_id"], "Ohio sites")
    require(csv_bytes(sites.values(), reader.fieldnames) == original, "site round trip")
    base, idx = gate.Index.load(BASE), gate.Index.load()
    site = sites[SID]
    identity(site, base)
    require(site["site_type"] == "hq_only" and site["verification_tier"] == "B"
            and not site["street_address"], "unexpected base")
    reject("Canton site", identity, sites["SITE-002050"], base)
    reject("wrong operator", identity, dict(site, org_id="ORG-000001"), base)
    held = unique(gate.rows(BASE, "evidence_*.csv"), lambda x: x["evidence_id"], "evidence")
    links = unique(gate.rows(BASE, "archive_links.csv"), lambda x: x["evidence_id"], "archives")
    used = held.keys() | links.keys() | reserved_ids(ROOT / "tasks")["EVD"]
    require(EID == r["evidence_id"] == f'EVD-{1 + max(int(k[4:]) for k in used):06d}' and r["record_id"] == SID,
            "allocation or target")
    url = r["url"]
    link = dict(evidence_id=EID, archive_ref=r["capture"].replace("id_/", "/", 1), captured_at=STAMP, created_by=LABEL)
    quote = held["EVD-422738"]["claim_detail"].partition("quote: ")[2]
    for eid, kind in (("EVD-422738", "existence"), ("EVD-422739", "address")):
        x = held[eid]
        require(x["record_id"] == SID and x["claim_type"] == kind and x["observed_date"] == "2026-11-20"
                and x["source_class"] == "own_site" and gate.same_page(x["source_ref"], url)
                and x["claim_detail"].partition("quote: ")[2] == quote
                and links[eid]["archive_ref"] == link["archive_ref"], "historical citation differs")
    hq = held["EVD-483447"]
    require(hq["record_id"] == ORG and hq["claim_type"] == "address" and hq["source_ref"] == url
            and hq["claim_detail"].endswith("quote: Slesnick Recycling Headquarters 700 3rd Street S.E. Canton"),
            "Canton headquarters witness differs")

    def read(key):
        if saved is None:
            return gate.fetch_url(r[key])
        path = saved / (ORG + "-" + key)
        raw, receipt = path.read_bytes(), json.loads(path.with_suffix(".json").read_bytes())
        digest = r["live_sha256" if key == "url" else "capture_sha256"]
        require(receipt["url"] == r[key] and receipt["time"][:10] == DAY and receipt["sha256"] == sha(raw) == digest,
                "wrong saved source or date")
        return raw

    live, archive = read("url"), read("capture")
    block = page(archive, "capture", quote, r)
    require(page(live, "url", quote, r) == block, "live and archive disagree")
    text = gate.capture_text(live)
    if sha(live) == r["live_sha256"]:
        require(text.index(quote) == int(r["live_quote_offset"]), "original live offset")
    print("live", sha(live), "offset", text.index(quote), "same 422-character location block")
    context("Earlier testimonial " + text, quote, r)
    reject("cross-city", context, text.replace("Alliance", "Canton"), quote, r)
    reject("missing quote", context, text.replace(quote, ""), quote, r)
    reject("missing place context", context, quote, quote, r)
    reject("blind page", page, b"", "url", quote, r)
    reject("archive drift", page, archive + b" ", "capture", quote, r)

    ev = dict(evidence_id=EID, record_table="sites", record_id=SID, claim_type="activity",
              claim_detail=f"Alliance Recycling Center processing and drop-off on the live page, identical wording in Wayback capture {STAMP}; quote: {quote}",
              source_class="own_site", source_ref=url, observed_date=DAY, tier_effect="supports_B",
              created_by=LABEL, notes="Site role only. No street, legal continuity, status or volume claim.", address_role="")
    proof = {k: r[k] for k in gate.PROOF_COLS if k in r}
    proof.update(claim_sha256=gate.claim_sha256(ev), capture_date=STAMP)
    builder = gate.builder_family((HERE / "README.md").read_bytes())
    require(builder == "openai" and gate.family_of_text(proof["reader_family"]) == "google"
            and proof["reader_date"] == DAY and gate.judge(ev, idx)[:2] == ("READ_REQUIRED", "mechanics_clear"),
            "reading or own-site binding")
    why = gate.proof_problem(proof, ev, idx, base, link, date.fromisoformat(DAY), builder, {r["capture"]: archive}.__getitem__)
    require(not why, str(why))
    site["site_type"] = "recycling_facility"
    site["sources"] += ";" + url
    site["notes"] += (f" Checked {DAY}. The operator names Alliance Recycling Center for processing and drop-off"
                      f" ({EID}). The street conflict and filing-name mismatch remain unresolved.")

    def append(path, row):
        data = git("show", f"{BASE}:{path}")
        require(data.endswith(b"\n"), "incomplete base")
        return data + csv_bytes([row], parse(data).fieldnames, with_header=False)

    fields = prior["CLAIMS"]
    claims = [dict(zip(fields, ("sites", SID, *x))) for x in (
        ("site_type", "corrected", EID), ("street_address", "held", ""), ("org_id", "held", ""))]
    return {SITES: csv_bytes(sites.values(), reader.fieldnames), EVIDENCE: append(EVIDENCE, ev),
            ARCHIVES: append(ARCHIVES, link), TASK + "/BINDING_PROOF.csv": csv_bytes([proof], gate.PROOF_COLS),
            TASK + "/CLAIMS_CHECKED.csv": csv_bytes(claims, fields)}


def compare(want, got):
    require(want == got, "replay differs")


def controls(files):
    for path, data in files.items():
        reject("omission " + path, compare, data, b"".join(data.splitlines(True)[:-1]))
    for path, key, rid, field, value in (
        (SITES, "site_id", SID, "site_type", "manufacturing_plant"),
        (SITES, "site_id", SID, "notes", next(s["notes"].split(" The street conflict")[0]
                                            for s in parse(files[SITES]) if s["site_id"] == SID)),
        (SITES, "site_id", SID, "last_activity_date", DAY),
        (SITES, "site_id", "SITE-002050", "site_type", "recycling_facility"),
        (EVIDENCE, "evidence_id", EID, "record_id", "SITE-002050"),
        (EVIDENCE, "evidence_id", EID, "source_ref", "https://slesnick.com"),
        (EVIDENCE, "evidence_id", EID, "observed_date", STAMP),
        (EVIDENCE, "evidence_id", "EVD-422739", "claim_detail", ""),
        (ARCHIVES, "evidence_id", EID, "archive_ref", "https://slesnick.com"),
        (TASK + "/BINDING_PROOF.csv", "evidence_id", EID, "quote_offset", "378"),
    ):
        rows = list(parse(files[path]))
        row, = [x for x in rows if x[key] == rid]
        row[field] = value
        reject(rid + " " + field, compare, files[path], csv_bytes(rows, list(row)))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--saved", type=Path, help="Replay the original responses and receipts without network access")
    args = parser.parse_args()
    require(not git("status", "--porcelain", "-z", "--untracked-files=all"), "dirty checkout")
    require(git("merge-base", BASE, "HEAD").decode().strip() == BASE, "wrong base")
    files = project(args.saved)
    controls(files)
    queue = "tasks/QUEUE.md"
    paths = set(files) | {queue} | {TASK + "/" + name for name in (
        "check.py", "README.md", "AUDIT.md", "CAPTURES.csv", "INPUTS.sha256")}
    require(set(git("diff", "--name-only", "--no-renames", "-z", BASE, "HEAD").decode().split("\0")) == paths | {""},
            "unexpected paths")
    for path in paths:
        current = git("show", "HEAD:" + path)
        require(git("ls-tree", "-z", "HEAD", "--", path).startswith(b"100644 blob ")
                and current == (ROOT / path).read_bytes(), "changed or missing blob")
        if path in files:
            compare(files[path], current)
        if path == queue:
            line, = [s for s in current.splitlines(True) if b"claimed:atlas-1211-role2 " in s]
            compare(git("show", f"{BASE}:{queue}"), current.replace(line, b""))
    print("PASS one Alliance role, one activity witness, one archive link, both holds, exact delta")


if __name__ == "__main__":
    main()
