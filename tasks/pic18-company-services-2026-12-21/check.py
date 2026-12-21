"""Replay the two operator pages and reconstruct the complete company-only change."""
import argparse
from datetime import date
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
# Reuse the earlier two-pass body reading, hold scan and byte-preserving CSV helpers.
sys.path.insert(0, str(HERE.parent / "pic18-gap-mining-2026-12-14"))
import build as prior
from build import gate, require, sha, base_blob, parse, encode, append_csv, value_basis

BASE = "85e82a6e7df1342d15dd585f6008b0776eeb5175"
DAY = "2026-12-21"
LABEL = "codex " + HERE.name
ORGS = "data/organizations_OH.csv"
EVIDENCE = "data/evidence_organizations_OH.csv"
ARCHIVES = "data/archive_links.csv"
BASIS = "data/value_basis.csv"
INPUTS = "044c6ac11a9ddffa5fef732ed939913eadf79385a0b7a3c97239c3de68d08a5b"
CASES = {
    "ORG-000026": ("Enterprise Rubber, Inc.", "processes", ["rubber_molding_unspecified"],
        "https://enterpriserubber.com/blogs/news/nitrile-properties-key-features-and-benefits",
        "20250912102824", "388362affefe267c9e0e865bf6693eefb76fa97094ccdf8bfab5d76c005c6790", 2878,
        "We offer a wide range of nitrile rubber components, including vibration isolators, mounts, "
        "and custom molded parts , all manufactured in the USA at our Ohio facility."),
    "ORG-000216": ("Aetna Plastics Fabrication", "materials", ["polypropylene_pp", "pvc"],
        "https://www.aetnaplastics.com/custom-fabrication/",
        "20260713221952", "b41a8356cf5c407e398664961680a5c14a347f67454395d1cdef1e4594dc409d", 8154,
        "Aetna Plastics Fabrication supplies and fabricates ventilation systems, ducts, and fittings "
        "out of PVC, CPVC, and Polypropylene."),
}


def sources(store):
    raw = (HERE / "INPUTS.sha256").read_bytes()
    require(sha(raw) == INPUTS, "changed inputs")
    bodies = {}
    if store:
        for line in raw.decode().splitlines():
            digest, path = line.split("  ")
            blob = (store / path).read_bytes()
            require(sha(blob) == digest, path)
            bodies[Path(path).name] = blob
        require(len(bodies) == 9, "input count")
    pages = {}
    for oid, (_, _, _, url, stamp, digest, offset, quote) in CASES.items():
        capture = f"https://web.archive.org/web/{stamp}id_/{url}"
        for kind, route in (("capture", capture), ("live", url)):
            body = bodies[f"{oid}-{kind}.bin"] if store else gate.fetch_url(route)
            if kind == "capture":
                require(sha(body) == digest, "archive digest")
                pages[route] = body
            text = gate.capture_text(body)
            at = text.find(quote)
            require(at >= 0 and text.count(quote) == 1 and prior.in_body(body, quote)
                    and prior.same_reading(body, text, quote, at), route)
            require(kind == "live" or at == offset, "archive offset")
            if oid == "ORG-000026":
                require("We mold seals, gaskets, hoses, mounts, and vibration isolators to your spec." in text,
                        "molding confirmation")
    return pages


def expected():
    cols, orgs, ending = parse(base_blob(BASE, ORGS))
    evidence, proofs, links, claims = [], [], [], []
    basis = parse(base_blob(BASE, BASIS))[1]
    for oid, (name, field, values, url, stamp, digest, offset, quote) in CASES.items():
        org, = [r for r in orgs if r["org_id"] == oid]
        require(org["legal_name"] == name and not org[field] and
                gate.website_domain_matches(url, org["website"]), "operator or blank")
        org[field] = ";".join(values)
        captured = date.fromisoformat(stamp[:8]).isoformat()
        ref = f"https://web.archive.org/web/{stamp}"
        for value in values:
            prior.prior_withdrawal(BASE, oid, value)
            require(not prior.field_only_holds(BASE, oid, field, value), "unsettled field")
            eid = f"EVD-{483537 + len(evidence)}"
            ev = dict(evidence_id=eid, record_table="organizations", record_id=oid, claim_type="scope",
                      claim_detail=f"{prior.LABELS[field]}: {value} (Wayback capture); quote: {quote}",
                      source_class="own_site", source_ref=url, observed_date=DAY,
                      tier_effect="supports_" + org["verification_tier"], created_by=LABEL, notes="", address_role="")
            evidence.append(ev)
            links.append(dict(evidence_id=eid, archive_ref=ref + "/" + url, captured_at=captured, created_by=LABEL))
            proofs.append(dict(evidence_id=eid, record_id=oid, claim_sha256=gate.claim_sha256(ev),
                               capture=ref + "id_/" + url, capture_date=captured, capture_sha256=digest,
                               quote_offset=str(offset), verdict="VERIFIED", reader_family="anthropic", reader_date=DAY))
            claims.append(dict(table="organizations", record_id=oid, field=field, verdict="corrected", evidence_id=eid))
            if field == "processes":
                basis.append(dict(zip(value_basis.COLS, ("organizations", oid, field, value, "stated", eid, DAY))))
    files = {ORGS: encode(orgs, cols, ending), EVIDENCE: append_csv(BASE, EVIDENCE, evidence),
             ARCHIVES: append_csv(BASE, ARCHIVES, links),
             BASIS: value_basis.render(sorted(basis, key=value_basis.KEY)).encode(),
             f"tasks/{HERE.name}/BINDING_PROOF.csv": encode(proofs, gate.PROOF_COLS),
             f"tasks/{HERE.name}/CLAIMS_CHECKED.csv": encode(claims, prior.CLAIM_COLS)}
    return files, evidence, proofs, links


def main():
    p = argparse.ArgumentParser(description=__doc__)
    routes = p.add_mutually_exclusive_group(required=True)
    routes.add_argument("--store", type=Path)
    routes.add_argument("--public", action="store_true")
    pages = sources(p.parse_args().store)
    files, evidence, proofs, links = expected()
    for path, data in files.items():
        require((ROOT / path).read_bytes() == data, path)
    changed = set(prior.git("diff", "--name-only", BASE, "--", "data/").decode().splitlines())
    require(changed == {ORGS, EVIDENCE, ARCHIVES, BASIS}, "unexpected data delta")
    idx, old = gate.Index.load(), gate.Index.load(BASE)
    for oid, (_, field, *_) in CASES.items():
        sites = [r for r in old.sites.values() if r["org_id"] == oid]
        require(sites and all(not r[field] for r in sites), "site already populated")
    builder = gate.builder_family((HERE / "README.md").read_bytes())
    require(builder == "openai", "builder")
    for ev, proof, link in zip(evidence, proofs, links, strict=True):
        require(gate.judge(ev, idx)[:2] == ("READ_REQUIRED", "mechanics_clear"), "mechanics")
        def problem(pr):
            return gate.proof_problem(pr, ev, idx, old, link, date.fromisoformat(DAY), builder, pages.__getitem__)
        require(not problem(proof), ev["evidence_id"])
        for bad in (dict(quote_offset="0"), dict(reader_family="openai"), dict(record_id="ORG-000001"),
                    dict(capture_sha256="0"*64), dict(verdict="REJECT")):
            require(problem(dict(proof, **bad)), "accepted altered proof")
    print("PASS two company fields, three values, three archived proofs, one stated basis, "
          "four exact data files, 15 rejected proof mutations")


if __name__ == "__main__":
    main()
