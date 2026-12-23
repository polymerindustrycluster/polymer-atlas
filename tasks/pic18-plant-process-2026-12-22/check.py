"""Rebuild the changed data tables from the pinned base and put every row through the merge check and the two blind readings."""
import argparse
from datetime import date
from pathlib import Path
import re
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
# Reuse the earlier batch's body reading, hold scan and byte-preserving CSV helpers.
sys.path.insert(0, str(HERE.parent / "pic18-gap-mining-2026-12-14"))
import build as prior  # noqa: E402
from build import gate, require, sha, base_blob, parse, encode, append_csv, value_basis  # noqa: E402

BASE = "ed54b606991e3e7de4cdb546bb26f7b114a4f4e2"
DAY = "2026-12-22"
LABEL = "claude-code " + HERE.name
FIRST_ID = 484623  # above main (EVD-483539) and above the ids open pull requests #686 and #687 use
TABLES = {"organizations": ("data/organizations_OH.csv", "org_id", "data/evidence_organizations_OH.csv"),
          "sites": ("data/sites_OH.csv", "site_id", "data/evidence_sites_OH.csv")}
ARCHIVES, BASIS = "data/archive_links.csv", "data/value_basis.csv"
COLS = ["item", "table", "record_id", "value", "url", "capture", "capture_sha256", "quote_offset", "live_url", "live_sha256",
        "quote", "plant_capture", "plant_sha256", "plant_words"]
RECEIPT_COLS = ["file", "url", "fetched_utc", "sha256", "bytes"]
FOLDER = f"provenance/{HERE.name}/"
READ_COLS = ["item", "kind", "company", "level", "value", "quote", "openai", "openai_reason", "google", "google_reason"]
# The quote must hold the value's own words, so no other term can be swapped in.
WORDS = {"injection_molding": r"custom injection molding", "mold_tool_making": r"mold and die making staff",
         "tooling_repair_maintenance": r"responsible for mold .*maintenance", "additive_dry_blending": r"powder blends .*polymer additives",
         "dyeing_finishing": r"FINISHER for Textiles", "coating_formulation": r"coating formulations|paints and coatings|liquid coatings",
         "pigment_colorant_dispersion": r"manufactures .*pigment dispersions", "die_cutting_converting": r"die-cutting|materials converter",
         "fluoropolymer_lining": r"manufacturing .*fluoropolymer linings",
         "plastics_fabrication_welding": r"welding|post-extrusion fabrication", "regrind_pelletizing": r"granulation process .*recycling"}


class WholePage(gate._Text):
    """The merge check drops footers, where most companies print their address."""
    SKIP = {"head", "script", "style", "noscript", "template"}
    CHROME = re.compile(r"(?!)")
    SKIP_ROLES = frozenset()


class Blocks(gate._Text):
    """Marks where a paragraph, list item or other block starts or ends."""
    TAGS = frozenset("article br dd div dl dt h1 h2 h3 h4 h5 h6 li ol p section table td th tr ul".split())

    def handle_starttag(self, tag, attrs):
        super().handle_starttag(tag, attrs)
        self.mark(tag)

    def handle_endtag(self, tag):
        super().handle_endtag(tag)
        self.mark(tag)

    def mark(self, tag):
        if tag in self.TAGS:
            self.parts.append("\x1e")


def in_one_block(raw, quote):
    page = Blocks()
    page.feed(raw.decode("utf-8", "replace"))
    page.close()
    return any(quote in gate.norm_space(b) for b in " ".join(page.parts).split("\x1e"))


def whole_page(raw):
    page = WholePage()
    page.feed(raw.decode("utf-8", "replace"))
    page.close()
    return gate.norm_space(" ".join(page.parts))


def saved_pages(cands):
    """(file, address, digest) of every page the values cite. The role and the digest name the file, so an archived and a live
    copy with the same bytes stay two files."""
    roles = (("capture", "capture", "capture_sha256"), ("capture", "plant_capture", "plant_sha256"), ("live", "live_url", "live_sha256"))
    return {(f"{role}-{c[digest][:16]}.bin", c[url], c[digest]) for c in cands for role, url, digest in roles if c[url]}


def inventory_problem(cands, listed, receipts):
    """INPUTS.sha256 and the receipts name every page the values cite and nothing else."""
    pages = saved_pages(cands)
    tasks = {f"tasks/{HERE.name}/{n}" for n in ("CANDIDATES.csv", "HELD.csv", "READS.csv", "SPEC.md")}
    if set(listed) != {FOLDER + name for name, _, _ in pages} | {FOLDER + "RECEIPTS.csv"} | tasks:
        return "INPUTS.sha256 does not list exactly this batch's files"
    if any(listed[FOLDER + name] != digest for name, _, digest in pages):
        return "INPUTS.sha256 and the values disagree on a page"
    if {(r["file"], r["url"], r["sha256"]) for r in receipts} != pages:
        return "a page has no receipt for its address and role"
    return ""


def manifest():
    lines = [line.split("  ") for line in (HERE / "INPUTS.sha256").read_text().splitlines()]
    listed = {path: digest for digest, path in lines}
    require(len(listed) == len(lines), "INPUTS.sha256 repeats a file")
    return listed


def bodies(cands, listed, store):
    """URL -> bytes, each page from its own file or address, and the receipts. A live page read again may change, but must still
    hold the sentence. The public route has no receipts file, so it builds them from the values."""
    pages = saved_pages(cands)
    receipts = (prior.read_csv(store / FOLDER / "RECEIPTS.csv", RECEIPT_COLS) if store
                else [dict(file=name, url=url, sha256=digest) for name, url, digest in pages])
    problem = inventory_problem(cands, listed, receipts)
    require(not problem, problem)
    saved = {}
    for path, digest in listed.items():
        folder = ROOT if path.startswith("tasks/") else store
        if folder:
            saved[path] = (folder / path).read_bytes()
            require(sha(saved[path]) == digest, f"changed input {path}")
    out = {url: saved[FOLDER + name] if store else gate.fetch_url(url) for name, url, _ in pages}
    require(all(sha(out[url]) == digest for name, url, digest in pages if name.startswith("capture-")), "archived bytes differ")
    return out, receipts


def key(r):
    return r["table"], r["record_id"], r["value"]


def operator(c, idx):
    """The company that operates the record. A plant's row and a company's own row both name it in org_id."""
    return idx.orgs[idx.record(c["table"], c["record_id"])["org_id"]]["legal_name"]


def reading_problem(cands, reads, idx):
    """Both readers accepted every value that goes in, for this company, and neither accepted two or more of the known wrong items."""
    by = {r["item"]: r for r in reads}
    wrong = [r for r in reads if r["kind"] == "known wrong"]
    if (len(by), len(reads), len(wrong)) != (43, 43, 13):
        return "reading count"
    for reader in ("openai", "google"):
        if sum(r[reader] != "REFUSE" for r in wrong) >= 2:
            return f"{reader} accepted too many wrong items"
    for c in cands:
        r, level = by[c["item"]], {"sites": "plant", "organizations": "company"}[c["table"]]
        if ((r["kind"], r["company"], r["level"], r["value"], r["quote"], r["openai"], r["google"])
                != ("value", operator(c, idx), level, c["value"], c["quote"], "ACCEPT", "ACCEPT")):
            return f"{c['item']} was not accepted by both readers for this company"
    return ""


def page_problem(c, pages):
    q, arch, live = c["quote"], pages[c["capture"]], pages[c["live_url"]]
    text, now = gate.capture_text(arch), gate.capture_text(live)
    if not re.search(WORDS.get(c["value"], r"(?!)"), q):
        return "the quote does not name the value"
    if text.count(q) != 1 or text.find(q) != int(c["quote_offset"]) or now.count(q) != 1:
        return "the sentence is not once on both pages"
    if not (in_one_block(arch, q) and in_one_block(live, q)):
        return "the quote runs across two paragraphs or list items"
    if not (prior.in_body(arch, q) and prior.in_body(live, q) and prior.same_reading(arch, text, q, text.find(q))):
        return "the sentence is a heading or is hidden"
    if prior.CONTACT.search(q):
        return "contact data in the quote"
    return ""


def plant_problem(c, sites, pages):
    site = sites[c["record_id"]]
    if sum(s["org_id"] == site["org_id"] for s in sites.values()) != 1:
        return "the Atlas holds another plant for this company"
    words, page = c["plant_words"], whole_page(pages[c["plant_capture"]])
    if not words or words not in page or not re.search(rf"\b{re.escape(site['city'])}\b", page):
        return "the company's page does not print this plant's address or town"
    return ""


def expected(cands, held, pages, sites):
    base = {t: parse(base_blob(BASE, path)) for t, (path, _, _) in TABLES.items()}
    basis = parse(base_blob(BASE, BASIS))[1]
    evidence, proofs, links, claims = [], [], [], []
    keys = [key(c) for c in cands]
    require(keys == sorted(set(keys)), "repeated or unsorted value")
    for n, c in enumerate(cands):
        table, rid, value = key(c)
        id_col = TABLES[table][1]
        row, = [r for r in base[table][1] if r[id_col] == rid]
        already = [v for v in row["processes"].split(";") if v]
        require(value in prior.vocabulary("processes") and value not in already, f"{rid} {value}: unknown or already on the record")
        prior.prior_withdrawal(BASE, rid, value)
        require(not prior.field_only_holds(BASE, rid, "processes", value), f"{rid}: unsettled hold")
        problem = page_problem(c, pages) or (table == "sites" and plant_problem(c, sites, pages))
        require(not problem, f"{rid} {value}: {problem}")
        row["processes"] = ";".join(sorted(already + [value]))
        eid, stamp = f"EVD-{FIRST_ID + n}", gate.ARCHIVE_RE.fullmatch(c["capture"])[1]
        captured = date.fromisoformat(stamp[:8]).isoformat()
        ev = dict(evidence_id=eid, record_table=table, record_id=rid, claim_type="scope",
                  claim_detail=f"Processes: {value} (Wayback capture); quote: {c['quote']}", source_class="own_site", source_ref=c["url"],
                  observed_date=DAY, tier_effect="supports_" + row["verification_tier"], created_by=LABEL, notes="", address_role="")
        evidence.append(ev)
        links.append(dict(evidence_id=eid, archive_ref=c["capture"].replace("id_/", "/", 1), captured_at=captured, created_by=LABEL))
        proofs.append(dict(evidence_id=eid, record_id=rid, claim_sha256=gate.claim_sha256(ev), capture=c["capture"],
                           capture_date=captured, capture_sha256=c["capture_sha256"], quote_offset=c["quote_offset"],
                           verdict="VERIFIED", reader_family="openai", reader_date=DAY))
        claims.append(dict(table=table, record_id=rid, field="processes", verdict="corrected", evidence_id=eid))
        basis.append(dict(zip(value_basis.COLS, (table, rid, "processes", value, "stated", eid, DAY))))
    claims += [dict(table=h["table"], record_id=h["record_id"], field=h["field"], verdict="held", evidence_id="") for h in held]
    files = {ARCHIVES: append_csv(BASE, ARCHIVES, links),
             BASIS: value_basis.render(sorted(basis, key=value_basis.KEY)).encode(),
             f"tasks/{HERE.name}/BINDING_PROOF.csv": encode(proofs, gate.PROOF_COLS),
             f"tasks/{HERE.name}/CLAIMS_CHECKED.csv": encode(claims, prior.CLAIM_COLS)}
    for table, (path, _, ev_path) in TABLES.items():
        cols, rows, ending = base[table]
        files[path] = encode(rows, cols, ending)
        files[ev_path] = append_csv(BASE, ev_path, [ev for ev in evidence if ev["record_table"] == table])
    return files, evidence, proofs, links


def main():
    p = argparse.ArgumentParser(description=__doc__)
    routes = p.add_mutually_exclusive_group(required=True)
    routes.add_argument("--store", type=Path)
    routes.add_argument("--public", action="store_true")
    cands, reads = prior.read_csv(HERE / "CANDIDATES.csv", COLS), prior.read_csv(HERE / "READS.csv", READ_COLS)
    held = prior.read_csv(HERE / "HELD.csv", ["table", "record_id", "field", "value", "why_held"])
    require(not {key(c) for c in cands} & {key(h) for h in held}, "a held value went in")
    old = gate.Index.load(BASE)
    problem = reading_problem(cands, reads, old)
    require(not problem, problem)
    listed = manifest()
    pages, receipts = bodies(cands, listed, p.parse_args().store)
    files, evidence, proofs, links = expected(cands, held, pages, old.sites)
    for path, data in files.items():
        require((ROOT / path).read_bytes() == data, f"{path} differs from the rebuild")
    changed = set(prior.git("diff", "--name-only", BASE, "--", "data/").decode().splitlines())
    require(changed == {f for f in files if f.startswith("data/")}, "unexpected data change")

    idx = gate.Index.load()
    builder = gate.builder_family((HERE / "README.md").read_bytes())
    require(builder == "anthropic", "builder")
    planted = 0
    for ev, proof, link in zip(evidence, proofs, links, strict=True):
        require(gate.judge(ev, idx)[:2] == ("READ_REQUIRED", "mechanics_clear"), "mechanics")

        def proof_problem(pr):
            return gate.proof_problem(pr, ev, idx, old, link, date.fromisoformat(DAY), builder, pages.__getitem__)
        problem = proof_problem(proof)
        require(not problem, f"{ev['evidence_id']}: {problem}")
        for bad in (dict(quote_offset=str(int(proof["quote_offset"]) + 1)), dict(reader_family="anthropic"), dict(record_id="ORG-000001"),
                    dict(capture_sha256="0" * 64), dict(verdict="REJECT")):
            require(proof_problem(proof | bad), "accepted altered proof")
            planted += 1

    # Planted errors: each one must stop the build.
    plant = next(c for c in cands if c["table"] == "sites")
    twin = old.sites | {"SITE-999999": old.sites[plant["record_id"]]}
    flip = [r | dict(google="REFUSE") if r["item"] == plant["item"] else r for r in reads]
    lax = [r | dict(openai="ACCEPT") if r["kind"] == "known wrong" else r for r in reads]
    require(page_problem(plant | dict(value="blow_molding"), pages), "accepted a wrong value")
    require(page_problem(plant | dict(quote=plant["quote"].replace("plastic", "metal", 1)), pages) == "the sentence is not once on both pages",
            "accepted a wrong sentence")
    require(plant_problem(plant, twin, pages), "accepted a company with two plants")
    require(plant_problem(plant | dict(plant_words="1 Other Street"), old.sites, pages), "accepted a wrong address")
    require(reading_problem(cands, flip, old), "accepted a refused value")
    require(reading_problem(cands, lax, old), "accepted a careless reader")
    other = [r | dict(company="GRAFIX") if r["item"] == plant["item"] else r for r in reads]
    require(reading_problem(cands, other, old), "accepted a reading of another company")
    # Codex review of #690, round 1: a quote across two list items, a page missing from the list, a page with no receipt.
    mercury, = [c for c in cands if c["record_id"] == "ORG-000431"]
    first, = [r["quote"] for r in reads if r["item"] == "Q23"]
    text = gate.capture_text(pages[mercury["capture"]])
    require(page_problem(mercury | dict(quote=first, quote_offset=str(text.find(first))), pages)
            == "the quote runs across two paragraphs or list items", "accepted a quote across two list items")
    # Drop a live page whose archived copy has the same bytes: that is the gap the review found.
    dropped = next(path for path in listed if "/live-" in path and path.replace("/live-", "/capture-") in listed)
    short = {path: digest for path, digest in listed.items() if path != dropped}
    require(inventory_problem(cands, short, receipts), "accepted a page missing from the list")
    moved = [c | dict(live_url="https://example.invalid/") if c is mercury else c for c in cands]
    require(inventory_problem(moved, listed, receipts), "accepted a page with no receipt")

    plants = [c["record_id"] for c in cands if c["table"] == "sites"]
    companies = [c["record_id"] for c in cands if c["table"] == "organizations"]
    print(f"PASS {len(cands)} process values: {len(plants)} on {len(set(plants))} plants and {len(companies)} on "
          f"{len(set(companies))} companies; six exact data files; {planted + 10} planted errors refused")


if __name__ == "__main__":
    main()
