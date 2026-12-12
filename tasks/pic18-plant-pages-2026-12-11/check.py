"""Replay two public plant pages, three separate own-site proofs and the entire pass."""
import argparse
from collections import defaultdict
from datetime import date
from pathlib import Path
import runpy

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
BASE = "78a80c3c5cec08a986e56de648e2e035411a5e20"
DAY = "2026-12-11"
LABEL = "codex " + HERE.name
SEAL = "020e5ff159bab53ce797d218f0d378058bf2961664995daaa05e0186c9af3981"
prior = runpy.run_path(str(HERE.parent / "p2-air-permits-2026-11-23/check.py"))
git, parse, require, sha, unique, csv_bytes, gate = (
    prior[k] for k in ("git", "parse", "require", "sha", "unique", "csv_bytes", "gate"))
SITES, EVIDENCE = prior["SITES"], prior["EVIDENCE"]
ARCHIVES, BASIS = "data/archive_links.csv", "data/value_basis.csv"
from atlas import reserved_ids
from matching import same_street
from site_corpus import challenged
import value_basis

MIDDLE, MENTOR = "SITE-000661", "SITE-003465"
NOTES = {MIDDLE: "Universal Plastics lists injection molding and structural foam at Middlefield",
         MENTOR: "Henkel identifies construction materials as a market for its Mentor products"}


class Body(gate._Text):
    # Follow the earlier re-read pass: a heading alone cannot supply the quote.
    SKIP = gate._Text.SKIP | {"h1", "h2", "h3", "h4", "h5", "h6"}
    SKIP_ROLES = gate._Text.SKIP_ROLES | {"heading"}


def plant(site, text, start, quote):
    require(text.count(quote) == 1 and text[start:start + len(quote)] == quote, "quote misplaced or repeated")
    if site["site_id"] == MIDDLE:
        heading = "Universal Plastics – Middlefield"
        address = "15285 South State Ave. Middlefield, OH 44062"
        following = "Universal Plastics – Latrobe"
        require(text.count(heading) == text.count(address) == text.count(following) == 1
                and text.index(heading) < text.index(address) < start < text.index(following)
                and same_street(site["street_address"], "15285 South State Ave.")
                and (site["city"], site["zip"]) == ("Middlefield", "44062"), "wrong location block")
    else:
        context = "Henkel Adhesives Technologies’ Mentor, Ohio facility"
        require(site["site_id"] == MENTOR and site["city"] == "Mentor" and 0 <= text.find(context) < start
                and quote.startswith("The Mentor facility manufactures products")
                and "construction material and supply manufacturers" in text[start:start+400], "wrong market context")


def has_page(r, site, raw, quote, live):
    text = gate.capture_text(raw)
    require(not challenged(200, raw.decode()) and sha(text.encode()) == r["main_text_sha256"],
            "blocked or changed main text")
    body = Body()
    body.feed(raw.decode())
    body.close()
    require(quote in gate.norm_space(" ".join(body.main or body.parts)), "heading-only quote")
    plant(site, text, int(r["live_offset" if live else "archive_offset"]), quote)
    if live:
        print(site["site_id"], "live main text identical, original HTML digest matches:", sha(raw) == r["live_sha256"])
    else:
        require(sha(raw) == r["archive_sha256"], "Wayback bytes changed")
    return text


def require_scope(key):
    if key[0] == MIDDLE:
        require(key[1] == "processes" and key[2] in {"foam_molding_structural", "injection_molding"},
                "unreviewed Middlefield claim")
    else:
        require(key == (MENTOR, "markets_served", "construction_building_products"), "outside the reviewed claims")


def inputs():
    seal = (HERE / "INPUTS.sha256").read_bytes()
    require(sha(seal) == SEAL, "reviewed packet manifest differs")
    files = prior["inputs"](seal, ROOT)
    receipts, reads = (list(parse(files[str((HERE / p).relative_to(ROOT))])) for p in ("CAPTURES.csv", "READS.csv"))
    key = lambda r: (r["site_id"], r["field"], r["value"])
    evidence = unique(receipts, key, "capture")
    reviewers = unique(reads, lambda r: (*key(r), gate.family_of_text(r["reader_family"])), "reader")
    require(len(evidence) == 3 and len(reviewers) == 6, "unexpected claims or readings")
    return evidence, reviewers


def expected(live=False):
    receipts, readers = inputs()
    base, idx = gate.Index.load(BASE), gate.Index.load()
    held = unique(gate.rows(BASE, "evidence_*.csv"), lambda r: r["evidence_id"], "existing evidence")
    used = set(held) | {r["evidence_id"] for r in gate.rows(BASE, "archive_links.csv")} | reserved_ids(ROOT / "tasks")["EVD"]
    first = 1 + max(int(k[4:]) for k in used)
    builder = gate.builder_family((HERE / "README.md").read_bytes())
    require(builder == "openai", "wrong or absent builder")
    cache, claims, changes = {}, {}, defaultdict(dict)
    evidence, proofs, links, basis = [], [], [], []

    def fetch(url):
        if url not in cache:
            cache[url] = gate.fetch_url(url)
        return cache[url]

    for key, r in receipts.items():
        require_scope(key)
        sid, field, value = key
        eid, site = r["evidence_id"], base.sites[sid]
        require(eid == f"EVD-{first+len(evidence):06d}" and site["org_id"] == r["org_id"]
                and site["operating_status"] == "active" and site["state"] == "OH"
                and site["county"] in prior["PIC18"] and site[field] == "", f"{sid}: allocation or site changed")
        if sid == MIDDLE:
            address = held["EVD-395020"]
            require(gate.name_key("Universal Plastics – Middlefield") in base.org_keys(r["org_id"])
                    and address["record_id"] == sid and address["claim_type"] == "address"
                    and address["source_ref"] == r["url"] and "15285 South State Ave. Middlefield, OH 44062" in address["notes"],
                    "missing held name or address")
        else:
            require([s["site_id"] for s in base.sites.values() if s["org_id"] == r["org_id"]
                     and s["state"] == "OH" and gate.squash(s["city"]) == "mentor"
                     and s["operating_status"] == "active"] == [MENTOR], "ambiguous Mentor site")
        google, codex = (readers[(*key, family)] for family in ("google", "openai"))
        quote = google["quote"]
        require(20 <= len(quote) <= 200 and all((a["quote"], a["reader_date"], a["verdict"]) ==
                (quote, DAY, "VERIFIED") for a in (google, codex)), "reading mismatch")
        ev = dict(evidence_id=eid, record_table="sites", record_id=sid, claim_type="scope",
                  claim_detail=f'{field} {value} on the live page; identical wording in Wayback capture {r["capture_date"]}; quote: {quote}',
                  source_class="own_site", source_ref=r["url"], observed_date=DAY,
                  tier_effect="supports_" + site["verification_tier"], created_by=LABEL,
                  notes="Plant-specific statement read on the operator page and replayed on Wayback.", address_role="")
        proof = dict(evidence_id=eid, record_id=sid, claim_sha256=gate.claim_sha256(ev), capture=r["capture"],
                     capture_date=r["capture_date"], capture_sha256=r["archive_sha256"], quote_offset=r["archive_offset"],
                     verdict=google["verdict"], reader_family=google["reader_family"], reader_date=google["reader_date"])
        link = dict(evidence_id=eid, archive_ref=r["capture"].replace("id_/", "/", 1),
                    captured_at=r["capture_date"], created_by=LABEL)
        require(gate.judge(ev, idx)[:2] == ("READ_REQUIRED", "mechanics_clear"), f"{eid}: website mismatch")
        problem = gate.proof_problem(proof, ev, idx, base, link, date.fromisoformat(DAY), builder, fetch)
        require(not problem, f"{eid}: {problem}")
        text = has_page(r, site, cache[r["capture"]], quote, False)
        if live:
            require(has_page(r, site, fetch(r["url"]), quote, True) == text, "live page differs")
        changes[sid].setdefault(field, []).append(value)
        claims.setdefault(sid, dict(zip(prior["CLAIMS"], ("sites", sid, field, "corrected", eid))))
        basis.append(dict(zip(value_basis.COLS, ("sites", sid, field, value, "stated", eid, DAY))))
        evidence.append(ev)
        proofs.append(proof)
        links.append(link)
        if len(evidence) == 1:
            controls(site, text, quote, proof, ev, idx, base, link, builder, fetch)

    def append(path, additions):
        original = git("show", f"{BASE}:{path}")
        require(original.endswith(b"\n"), f"{path}: incomplete record")
        return original + csv_bytes(additions, parse(original).fieldnames, with_header=False)

    original = git("show", f"{BASE}:{SITES}")
    reader = parse(original)
    sites = list(reader)
    require(csv_bytes(sites, reader.fieldnames) == original and changes.keys() == NOTES.keys(), "unsafe site delta")
    for s in sites:
        sid = s["site_id"]
        if sid in changes:
            for field, tokens in changes[sid].items():
                s[field] = ";".join(sorted(tokens))
            s["notes"] += (" " if s["notes"] else "") + NOTES[sid] + f" (operator page read {DAY})."
    return {SITES: csv_bytes(sites, reader.fieldnames), EVIDENCE: append(EVIDENCE, evidence),
            ARCHIVES: append(ARCHIVES, links), "BINDING_PROOF.csv": csv_bytes(proofs, gate.PROOF_COLS),
            "CLAIMS_CHECKED.csv": csv_bytes(claims.values(), prior["CLAIMS"]),
            "BASIS.csv": csv_bytes(basis, value_basis.COLS)}


def controls(site, text, quote, proof, ev, idx, base, link, builder, fetch):
    for key in [(MIDDLE, "processes", "blow_molding"), (MIDDLE, "markets_served", "aerospace_defense"),
                ("SITE-000667", "processes", "extrusion_profile"), ("SITE-000667", "processes", "extrusion_unspecified"),
                (MENTOR, "processes", "adhesive_sealant_formulation"), (MENTOR, "processes", "coating_formulation")]:
        try:
            require_scope(key)
        except SystemExit:
            print("Rejected unapproved claim", key[2])
        else:
            raise SystemExit(f"accepted {key}")
    other = "Blow Molding, Injection Molding"
    require(other in text, "missing Pennsylvania control")
    for name, body, q in [("Pennsylvania", text, other), ("duplicate", text + quote, quote),
                          ("wrong premises", text.replace("15285", "15286"), quote)]:
        try:
            plant(site, body, body.index(q), q)
        except SystemExit:
            print("Rejected", name)
        else:
            raise SystemExit(f"accepted {name}")
    for bad in [dict(record_id=MENTOR), dict(quote_offset="880"), dict(capture_sha256="0"*64),
                dict(reader_family="OpenAI"), dict(capture_date=DAY), dict(verdict="REJECT")]:
        why = gate.proof_problem(dict(proof, **bad), ev, idx, base, link, date.fromisoformat(DAY), builder, fetch)
        require(why, f"accepted altered {list(bad)}")
        print("Rejected", next(iter(bad)))


def check(files):
    for path, data in files.items():
        require(((ROOT if path.startswith("data/") else HERE) / path).read_bytes() == data, f"{path}: replay differs")
    require(set(git("diff", "--name-only", BASE, "--", "data").decode().splitlines()) ==
            {SITES, EVIDENCE, ARCHIVES, BASIS}, "unexpected data paths")
    old = list(parse(git("show", f"{BASE}:{BASIS}")))
    rows = sorted(old + list(parse(files["BASIS.csv"])), key=value_basis.KEY)
    require(value_basis.render(rows).encode() == (ROOT / BASIS).read_bytes(), "unexpected basis delta")
    problems, info = value_basis.check()
    require(not problems, f"basis generation differs: {problems[:3]}")
    print("PASS: 2 plants, 3 reviewed values, 3 archive links, 3 stated bases, complete data delta")
    print("Separate website corpus quotes outside this replay:", info["stated_not_replayed"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--live", action="store_true", help="also compare both current pages with the reviewed main text")
    check(expected(parser.parse_args().live))
