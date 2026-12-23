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
READ_COLS = ["item", "kind", "company", "level", "value", "quote", "openai", "openai_reason", "google", "google_reason"]
# The quote must hold the value's own words, so no other term can be swapped in.
WORDS = {"injection_molding": r"custom injection molding", "mold_tool_making": r"mold and die making staff",
         "tooling_repair_maintenance": r"responsible for mold .*maintenance", "additive_dry_blending": r"powder blends .*polymer additives",
         "dyeing_finishing": r"FINISHER for Textiles", "coating_formulation": r"coating formulations|paints and coatings|liquid coatings",
         "pigment_colorant_dispersion": r"manufactures .*pigment dispersions", "die_cutting_converting": r"die-cutting|materials converter",
         "fluoropolymer_lining": r"manufacturing .*fluoropolymer linings", "plastics_fabrication_welding": r"welding",
         "regrind_pelletizing": r"granulation process .*recycling"}


class WholePage(gate._Text):
    """The merge check drops footers, where most companies print their address."""
    SKIP = {"head", "script", "style", "noscript", "template"}
    CHROME = re.compile(r"(?!)")
    SKIP_ROLES = frozenset()


def whole_page(raw):
    page = WholePage()
    page.feed(raw.decode("utf-8", "replace"))
    page.close()
    return gate.norm_space(" ".join(page.parts))


def bodies(cands, store):
    """URL -> bytes. The archived bytes are pinned. A live page read again may change, but must still hold the sentence."""
    want = {c["capture"]: c["capture_sha256"] for c in cands} | {c["plant_capture"]: c["plant_sha256"] for c in cands if c["plant_capture"]}
    live = {c["live_url"]: c["live_sha256"] for c in cands}
    if store:
        held = {}
        for line in (HERE / "INPUTS.sha256").read_text().splitlines():
            digest, path = line.split("  ")
            blob = ((ROOT if path.startswith("tasks/") else store) / path).read_bytes()
            require(sha(blob) == digest, f"changed input {path}")
            held[digest] = blob
        out = {url: held[digest] for url, digest in (want | live).items()}
    else:
        out = {url: gate.fetch_url(url) for url in want | live}
    require(all(sha(out[url]) == digest for url, digest in want.items()), "archived bytes differ")
    return out


def readings(cands, reads):
    """Both readers accepted every value that goes in, and neither accepted two or more of the ten known wrong items."""
    by = {r["item"]: r for r in reads}
    wrong = [r for r in reads if r["kind"] == "known wrong"]
    require(len(by) == len(reads) == 39 and len(wrong) == 10, "reading count")
    for reader in ("openai", "google"):
        require(sum(r[reader] != "REFUSE" for r in wrong) < 2, f"{reader} accepted too many wrong items")
    for c in cands:
        r = by[c["item"]]
        require((r["kind"], r["level"], r["value"], r["quote"], r["openai"], r["google"]) ==
                ("value", {"sites": "plant", "organizations": "company"}[c["table"]], c["value"], c["quote"], "ACCEPT", "ACCEPT"),
                f"{c['item']} was not accepted by both readers")


def page_problem(c, pages):
    q, arch, live = c["quote"], pages[c["capture"]], pages[c["live_url"]]
    text, now = gate.capture_text(arch), gate.capture_text(live)
    if not re.search(WORDS.get(c["value"], r"(?!)"), q):
        return "the quote does not name the value"
    if text.count(q) != 1 or text.find(q) != int(c["quote_offset"]) or now.count(q) != 1:
        return "the sentence is not once on both pages"
    if not (prior.in_body(arch, q) and prior.in_body(live, q) and prior.same_reading(arch, text, q, text.find(q))):
        return "the sentence is a heading or is hidden"
    if prior.CONTACT.search(q):
        return "contact data in the quote"
    return ""


def plant_problem(c, site, sites, pages):
    if [r["site_id"] for r in sites if r["org_id"] == site["org_id"]] != [site["site_id"]]:
        return "the Atlas holds another plant for this company"
    words, page = c["plant_words"], whole_page(pages[c["plant_capture"]])
    if not words or words not in page or not re.search(rf"\b{re.escape(site['city'])}\b", page):
        return "the company's page does not print this plant's address or town"
    return ""


def expected(cands, pages):
    base = {t: parse(base_blob(BASE, path)) for t, (path, _, _) in TABLES.items()}
    sites = [r for p in prior.shards(BASE, r"data/sites_[A-Z]+\.csv") for r in parse(base_blob(BASE, p))[1]]
    basis = parse(base_blob(BASE, BASIS))[1]
    evidence, proofs, links, claims = {t: [] for t in TABLES}, [], [], []
    require([(c["table"], c["record_id"], c["value"]) for c in cands] ==
            sorted({(c["table"], c["record_id"], c["value"]) for c in cands}), "repeated or unsorted value")
    for n, c in enumerate(cands):
        table, rid, value = c["table"], c["record_id"], c["value"]
        row, = [r for r in base[table][1] if r[TABLES[table][1]] == rid]
        held = [v for v in row["processes"].split(";") if v]
        require(value in prior.vocabulary("processes") and value not in held, f"{rid} {value}: unknown or already held")
        prior.prior_withdrawal(BASE, rid, value)
        require(not prior.field_only_holds(BASE, rid, "processes", value), f"{rid}: unsettled hold")
        problem = page_problem(c, pages) or (table == "sites" and plant_problem(c, row, sites, pages))
        require(not problem, f"{rid} {value}: {problem}")
        row["processes"] = ";".join(sorted(held + [value]))
        eid, stamp = f"EVD-{FIRST_ID + n}", gate.ARCHIVE_RE.fullmatch(c["capture"])[1]
        captured = date.fromisoformat(stamp[:8]).isoformat()
        ev = dict(evidence_id=eid, record_table=table, record_id=rid, claim_type="scope",
                  claim_detail=f"Processes: {value} (Wayback capture); quote: {c['quote']}", source_class="own_site", source_ref=c["url"],
                  observed_date=DAY, tier_effect="supports_" + row["verification_tier"], created_by=LABEL, notes="", address_role="")
        evidence[table].append(ev)
        links.append(dict(evidence_id=eid, archive_ref=c["capture"].replace("id_/", "/", 1), captured_at=captured, created_by=LABEL))
        proofs.append(dict(evidence_id=eid, record_id=rid, claim_sha256=gate.claim_sha256(ev), capture=c["capture"],
                           capture_date=captured, capture_sha256=c["capture_sha256"], quote_offset=c["quote_offset"],
                           verdict="VERIFIED", reader_family="openai", reader_date=DAY))
        claims.append(dict(table=table, record_id=rid, field="processes", verdict="corrected", evidence_id=eid))
        basis.append(dict(zip(value_basis.COLS, (table, rid, "processes", value, "stated", eid, DAY))))
    files = {ARCHIVES: append_csv(BASE, ARCHIVES, links),
             BASIS: value_basis.render(sorted(basis, key=value_basis.KEY)).encode(),
             f"tasks/{HERE.name}/BINDING_PROOF.csv": encode(proofs, gate.PROOF_COLS),
             f"tasks/{HERE.name}/CLAIMS_CHECKED.csv": encode(claims, prior.CLAIM_COLS)}
    for table, (path, _, ev_path) in TABLES.items():
        cols, rows, ending = base[table]
        files |= {path: encode(rows, cols, ending), ev_path: append_csv(BASE, ev_path, evidence[table])}
    return files, evidence["organizations"] + evidence["sites"], proofs, links, sites


def refused(call):
    try:
        call()
    except SystemExit:
        return True
    return False


def main():
    p = argparse.ArgumentParser(description=__doc__)
    routes = p.add_mutually_exclusive_group(required=True)
    routes.add_argument("--store", type=Path)
    routes.add_argument("--public", action="store_true")
    cands, reads = prior.read_csv(HERE / "CANDIDATES.csv", COLS), prior.read_csv(HERE / "READS.csv", READ_COLS)
    readings(cands, reads)
    pages = bodies(cands, p.parse_args().store)
    files, evidence, proofs, links, sites = expected(cands, pages)
    for path, data in files.items():
        require((ROOT / path).read_bytes() == data, f"{path} differs from the rebuild")
    changed = set(prior.git("diff", "--name-only", BASE, "--", "data/").decode().splitlines())
    require(changed == {f for f in files if f.startswith("data/")}, "unexpected data change")

    idx, old = gate.Index.load(), gate.Index.load(BASE)
    builder = gate.builder_family((HERE / "README.md").read_bytes())
    require(builder == "anthropic", "builder")
    planted = 0
    for ev, proof, link in zip(evidence, proofs, links, strict=True):
        require(gate.judge(ev, idx)[:2] == ("READ_REQUIRED", "mechanics_clear"), "mechanics")

        def problem(pr):
            return gate.proof_problem(pr, ev, idx, old, link, date.fromisoformat(DAY), builder, pages.__getitem__)
        require(not problem(proof), f"{ev['evidence_id']}: {problem(proof)}")
        for bad in (dict(quote_offset=str(int(proof["quote_offset"]) + 1)), dict(reader_family="anthropic"), dict(record_id="ORG-000001"),
                    dict(capture_sha256="0" * 64), dict(verdict="REJECT")):
            require(problem(proof | bad), "accepted altered proof")
            planted += 1

    # Planted errors: each one must stop the build.
    held = prior.read_csv(HERE / "HELD.csv", ["table", "record_id", "field", "value", "why_held"])
    require(not {(c["table"], c["record_id"], c["value"]) for c in cands} & {(h["table"], h["record_id"], h["value"]) for h in held},
            "a held value went in")
    plant = next(c for c in cands if c["table"] == "sites")
    site = next(r for r in sites if r["site_id"] == plant["record_id"])
    twin = [*sites, dict(site, site_id="SITE-999999")]
    require(all((page_problem(plant | dict(value="blow_molding"), pages),
                 page_problem(plant | dict(quote=plant["quote"].replace("custom", "medical")), pages),
                 plant_problem(plant, site, twin, pages),
                 plant_problem(plant | dict(plant_words="1 Other Street"), site, sites, pages))), "accepted a wrong value, sentence or plant")
    flip = [r | dict(google="REFUSE") if r["item"] == plant["item"] else r for r in reads]
    lax = [r | dict(openai="ACCEPT") if r["kind"] == "known wrong" else r for r in reads]
    require(refused(lambda: readings(cands, flip)) and refused(lambda: readings(cands, lax)), "accepted a refused value or a careless reader")
    print(f"PASS {len(cands)} process values: {sum(c['table'] == 'sites' for c in cands)} on "
          f"{len({c['record_id'] for c in cands if c['table'] == 'sites'})} plants and {sum(c['table'] != 'sites' for c in cands)} on "
          f"{len({c['record_id'] for c in cands if c['table'] != 'sites'})} companies; six exact data files; {planted + 6} planted errors refused")


if __name__ == "__main__":
    main()
