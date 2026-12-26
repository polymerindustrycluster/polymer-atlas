"""Rebuild the batch from its base, replay every page, then plant errors and see each refused.

python3 -B check.py --store STORE [--base REF] [--write]"""
import argparse
import importlib.util
import sys
from datetime import date
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
# Reuse the approved website batch's page reading and byte-preserving CSV helpers.
spec = importlib.util.spec_from_file_location("plant_process", ROOT / "tasks/pic18-plant-process-2026-12-22/check.py")
earlier = importlib.util.module_from_spec(spec)
sys.modules["plant_process"] = earlier
spec.loader.exec_module(earlier)
from build import gate, require, sha, base_blob, parse, encode, append_csv, value_basis  # noqa: E402
import build as prior  # noqa: E402

DAY, READ_DAY = "2026-12-26", "2026-12-24"
LABEL = f"claude-code {HERE.name}"
FOLDER = f"provenance/{HERE.name}/"
FIRST_ID = 485821  # above the permit batch (#759), which ends at EVD-485811
ORGS, EVIDENCE = "data/organizations_OH.csv", "data/evidence_organizations_OH.csv"
ARCHIVES, BASIS = "data/archive_links.csv", "data/value_basis.csv"
LABELS = {"processes": "Processes", "materials": "Materials", "markets_served": "Markets served"}
SETTLED = ("YES", "YES")
CAND = "item org_id field value url capture capture_sha256 quote_offset live_date live_sha256 quote".split()
KEY = ("org_id", "field", "value")
READ = "item kind org_id company field value url quote openai openai_reason google google_reason".split()


def reading_problem(cands, reads, held):
    """Every value that goes in was read once, accepted by both readers on this page and sentence, and is not held.
    Neither reader accepted two or more known wrong items."""
    wrong = [r for r in reads if r["kind"] == "known wrong"]
    if (len(reads), len(wrong)) != (30, 5):
        return "reading count"
    if any(sum(r[who] == "YES" for r in wrong) >= 2 for who in ("openai", "google")):
        return "a reader accepted too many known wrong items"
    if len({r["org_id"] for r in reads}) != len({(r["org_id"], r["company"]) for r in reads}):
        return "one company has two names"
    key = lambda row: tuple(row[k] for k in KEY)  # noqa: E731
    if both := {key(c) for c in cands} & {key(h) for h in held}:
        return f"{both} is both added and held"
    for c in cands:
        hit = [r for r in reads if key(r) == key(c)]
        if (len(hit) != 1 or hit[0]["item"] != c["item"] or hit[0]["kind"] != "value" or hit[0]["url"] != c["url"]
                or gate.norm_space(hit[0]["quote"]) != c["quote"] or (hit[0]["openai"], hit[0]["google"]) != SETTLED):
            return f"{c['org_id']} {c['value']} was not accepted by both readers"
    return ""


def page_problem(c, pages):
    """The sentence stands once, in the body, in one block, on the archived page and on the live page."""
    q, arch, live = c["quote"], pages[c["capture_sha256"]], pages[c["live_sha256"]]
    text, now = gate.capture_text(arch), gate.capture_text(live)
    if text.count(q) != 1 or text.find(q) != int(c["quote_offset"]) or now.count(q) != 1:
        return "the sentence is not once on both pages"
    if not (earlier.in_one_block(arch, q) and earlier.in_one_block(live, q)):
        return "the quote runs across two blocks"
    if not (prior.in_body(arch, q) and prior.in_body(live, q) and prior.same_reading(arch, text, q, text.find(q))
            and prior.same_reading(live, now, q, now.find(q))):
        return "the sentence is a heading or is hidden"
    return "contact data in the quote" if prior.CONTACT.search(q) else ""


def expected(cands, base):
    cols, rows, ending = parse(base_blob(base, ORGS))
    by = {r["org_id"]: r for r in rows}
    basis = parse(base_blob(base, BASIS))[1]
    evidence, proofs, links, claims = [], [], [], []
    before = {(c["org_id"], c["field"]): by[c["org_id"]][c["field"]] for c in cands}
    for n, c in enumerate(cands, FIRST_ID):
        row, field, value = by[c["org_id"]], c["field"], c["value"]
        held = [v for v in row[field].split(";") if v]
        require(not before[c["org_id"], field], f"{c['org_id']} {field} was not blank")
        require(value in prior.vocabulary(field) and value not in held, f"{value}: unknown or repeated")
        prior.prior_withdrawal(base, c["org_id"], value)
        require(not prior.field_only_holds(base, c["org_id"], field, value), f"{c['org_id']} {field}: unsettled hold")
        row[field] = ";".join(sorted([*held, value]))
        eid, stamp = f"EVD-{n}", gate.ARCHIVE_RE.fullmatch(c["capture"])[1]
        captured = date.fromisoformat(stamp[:8]).isoformat()
        ev = dict(evidence_id=eid, record_table="organizations", record_id=c["org_id"], claim_type="scope",
                  claim_detail=f"{LABELS[field]}: {value} (Wayback capture); quote: {c['quote']}", source_class="own_site", source_ref=c["url"],
                  observed_date=c["live_date"], tier_effect="supports_" + row["verification_tier"], created_by=LABEL, notes="", address_role="")
        evidence.append(ev)
        links.append(dict(evidence_id=eid, archive_ref=c["capture"].replace("id_/", "/", 1), captured_at=captured, created_by=LABEL))
        proofs.append(dict(evidence_id=eid, record_id=c["org_id"], claim_sha256=gate.claim_sha256(ev), capture=c["capture"], capture_date=captured,
                           capture_sha256=c["capture_sha256"], quote_offset=c["quote_offset"], verdict="VERIFIED", reader_family="openai", reader_date=READ_DAY))
        claims.append(dict(table="organizations", record_id=c["org_id"], field=field, verdict="corrected", evidence_id=eid))
        if field in value_basis.FIELDS:
            basis.append(dict(zip(value_basis.COLS, ("organizations", c["org_id"], field, value, "stated", eid, READ_DAY))))
    held = prior.read_csv(HERE / "HELD.csv", ["org_id", "field", "value", "why_held"])
    claims += [dict(table="organizations", record_id=h["org_id"], field=h["field"], verdict="held", evidence_id="") for h in held]
    files = {ORGS: encode(rows, cols, ending), EVIDENCE: append_csv(base, EVIDENCE, evidence), ARCHIVES: append_csv(base, ARCHIVES, links),
             BASIS: value_basis.render(sorted(basis, key=value_basis.KEY)).encode(),
             f"tasks/{HERE.name}/BINDING_PROOF.csv": encode(proofs, gate.PROOF_COLS),
             f"tasks/{HERE.name}/CLAIMS_CHECKED.csv": encode(claims, prior.CLAIM_COLS)}
    return files, evidence, proofs, links


def saved_pages(store, cands):
    """digest -> bytes, each file checked against INPUTS.sha256, which must list these pages and the receipts and nothing else."""
    listed = dict(reversed(x.split("  ")) for x in (HERE / "INPUTS.sha256").read_text().splitlines())
    want = {f"{FOLDER}capture-{c['capture_sha256'][:16]}.bin" for c in cands} | {f"{FOLDER}live-{c['live_sha256'][:16]}.bin" for c in cands}
    require(set(listed) == want | {FOLDER + "RECEIPTS.csv"}, "INPUTS.sha256 does not list exactly the cited pages")
    blobs = {path: (store / path).read_bytes() for path in listed}
    require(all(sha(b) == listed[p] for p, b in blobs.items()), "a stored page changed")
    receipts = {(r["file"], r["url"], r["fetched"], r["sha256"]) for r in parse(blobs.pop(FOLDER + "RECEIPTS.csv"))[1]}
    for c in cands:
        live = (f"live-{c['live_sha256'][:16]}.bin", c["url"], c["live_date"], c["live_sha256"])
        arch = {(r[0], r[1], r[3]) for r in receipts}
        require(live in receipts and (f"capture-{c['capture_sha256'][:16]}.bin", c["capture"], c["capture_sha256"]) in arch, "a page has no receipt")
    return {sha(b): b for b in blobs.values()}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--store", type=Path, required=True)
    p.add_argument("--base", help="commit the batch builds on (default: where it left origin/main)")
    p.add_argument("--write", action="store_true")
    a = p.parse_args()
    base = a.base or prior.git("merge-base", "origin/main", "HEAD").decode().strip()
    cands, reads = prior.read_csv(HERE / "CANDIDATES.csv", CAND), prior.read_csv(HERE / "READS.csv", READ)
    held = prior.read_csv(HERE / "HELD.csv", ["org_id", "field", "value", "why_held"])
    pages = saved_pages(a.store, cands)
    for problem in (reading_problem(cands, reads, held), *(page_problem(c, pages) for c in cands)):
        require(not problem, problem)
    files, evidence, proofs, links = expected(cands, base)
    if a.write:
        for path, blob in files.items():
            (ROOT / path).write_bytes(blob)
        return
    for path, blob in files.items():
        require(prior.git("show", f"HEAD:{path}") == blob, f"{path} differs from the rebuild")
    changed = set(prior.git("diff", "--name-only", base, "HEAD", "--", "data/").decode().split())
    require(changed == {f for f in files if f.startswith("data/")}, f"unexpected data change: {changed}")

    idx, old = gate.Index.load(), gate.Index.load(base)
    builder = gate.builder_family((HERE / "README.md").read_bytes())
    require(builder == "anthropic", "builder")
    by_url = {c["capture"]: pages[c["capture_sha256"]] for c in cands}
    planted = 0
    for ev, proof, link in zip(evidence, proofs, links, strict=True):
        require(gate.judge(ev, idx)[:2] == ("READ_REQUIRED", "mechanics_clear"), f"{ev['evidence_id']}: {gate.judge(ev, idx)[:2]}")

        def problem(pr):
            return gate.proof_problem(pr, ev, idx, old, link, date.fromisoformat(DAY), builder, by_url.__getitem__)
        require(not problem(proof), f"{ev['evidence_id']}: {problem(proof)}")
        for bad in (dict(quote_offset=str(int(proof["quote_offset"]) + 1)), dict(reader_family="anthropic"), dict(record_id="ORG-000001"),
                    dict(capture_sha256="0" * 64), dict(verdict="REJECT")):
            require(problem(proof | bad), f"accepted an altered proof: {bad}")
            planted += 1

    c = cands[0]
    mine = next(r for r in reads if r["item"] == c["item"])
    spare = next(r for r in reads if r["kind"] == "value" and r["org_id"] != c["org_id"])
    wrong = {k: next(r for r in reads if r["kind"] == "known wrong")[k] for k in KEY}
    live = lambda html: page_problem(c, pages | {c["live_sha256"]: html.encode()})  # noqa: E731
    split = "<body><p>{} </p><p>{}</p></body>".format(*c["quote"].split(" ", 1))
    tests = {
        "a reader refused": "both readers" in reading_problem(cands, [r | dict(google="NO") if r is mine else r for r in reads], held),
        "a known wrong value, relabelled": "both readers" in reading_problem([c | wrong, *cands[1:]], [r | wrong | dict(company=next(x["company"] for x in reads if x["org_id"] == wrong["org_id"])) if r is mine else r for r in reads], held),
        "a refusal beside a yes": "both readers" in reading_problem(cands, [mine | dict(google="NO") if r is spare else r for r in reads], held),
        "another company in the reading": "two names" in reading_problem(cands, [r | dict(company="Acme") if r is mine else r for r in reads], held),
        "a value both added and held": "both added and held" in reading_problem(cands, reads, [*held, c]),
        "a value nobody read": "both readers" in reading_problem([c | dict(value="blow_molding")], reads, held),
        "another company": "both readers" in reading_problem([c | dict(org_id="ORG-000001")], reads, held),
        "another sentence": "both readers" in reading_problem([c | dict(quote="We make tires.")], reads, held),
        "a careless reader": "too many" in reading_problem(cands, [r | dict(openai="YES") if r["kind"] == "known wrong" else r for r in reads], held),
        "a sentence gone from the live page": "not once" in live("<body><p>Moved.</p></body>"),
        "a sentence struck out on the live page": "hidden" in live(f"<body><p>Before <del>{c['quote']}</del> after</p></body>"),
        "a denial the first reading drops": "hidden" in live(f"<body><p><span aria-hidden='true'>We do not claim that</span> {c['quote']}</p></body>"),
        "a changed word": "not once" in page_problem(c | dict(quote=c["quote"][:-3] + "zzz"), pages),
        "a sentence split over two paragraphs": "two blocks" in live(split),
    }
    missed = [n for n, ok in tests.items() if not ok]
    require(not missed, f"planted errors passed: {missed}")
    count = {f: sum(c["field"] == f for c in cands) for f in LABELS}
    print(f"PASS: {len(cands)} values on {len({c['org_id'] for c in cands})} active Ohio companies {count}; {planted + len(tests)} planted errors refused")


if __name__ == "__main__":
    main()
