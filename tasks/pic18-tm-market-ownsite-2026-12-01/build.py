#!/usr/bin/env python3
"""Apply the approved market pairs from pinned Wayback bytes."""
import argparse
from collections import defaultdict
import csv
import hashlib
import importlib.util
import io
from pathlib import Path
import re
import subprocess
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
LABEL = f"codex {HERE.name}"
OBSERVED = "2026-12-01"
HEADING_HOLDS = {("ORG-001494", "chemical_mining_metals_processing"), ("ORG-001494", "energy_oil_gas")}
HEADING_REASON = "market only in a heading (2026-12-01 ruling: a title or headline is not a statement)"
TEMPLATE = HERE.parent / "linkedin-market-ownsite-2026-11-26" / "build.py"
spec = importlib.util.spec_from_file_location("market_packet_template", TEMPLATE)
template = importlib.util.module_from_spec(spec)
spec.loader.exec_module(template)
from check_evidence_binding import capture_text, capture_url, claim_sha256, ARCHIVE_RE, PROOF_COLS, host_path, own_domain, same_page, family_of_text

git, parse, encode = template.git, template.parse, template.encode
read_csv, write_csv, pinned = template.read_csv, template.write_csv, template.pinned
CLAIM_COLS = ("table", "record_id", "field", "verdict", "evidence_id")
CAND_COLS = template.CAND_COLS
CONTACT = re.compile(r"[\w.%+-]+@[\w.-]+\.[A-Za-z]{2,}|(?:\+?1[ .-]?)?\(?\d{3}\)?[ .-]*\d{3}[ .-]*\d{4}\b|\b\d{1,6}\s+(?:(?:[\w.'-]+)\s+){1,6}(?:street|avenue|road|lane|drive|boulevard|court|place|terrace|way|st|ave|rd|ln|dr|blvd|ct)\b", re.I)
INPUTS = ("SPEC.csv", "READS.csv", "CANDIDATES.csv", "HELD.csv", "NEGATIVES.csv")


def key(row):
    return row["owner"], row["value"]


def base_ref():
    return git("merge-base", "HEAD", "origin/main").decode().strip()


def input_files():
    return "".join(f"{hashlib.sha256((HERE / name).read_bytes()).hexdigest()}  {(HERE / name).relative_to(ROOT)}\n"
                   for name in INPUTS)


def verify_witness(row, website, captures):
    owner, value = key(row)
    if value not in template.market_vocabulary():
        raise ValueError(f"{owner}: value outside MARKETS")
    capture_url(row["url"])
    capture_url(row["capture"])
    if not website or not own_domain(host_path(row["url"], preserve_path=True), host_path(website, preserve_path=True)):
        raise ValueError(f"{owner}: page is outside the owner's domain")
    match = ARCHIVE_RE.fullmatch(row["capture"])
    if not match or not match[2] or not same_page(match[3], row["url"]):
        raise ValueError(f"{owner}: archive must capture the cited page")
    day = f"{match[1][:4]}-{match[1][4:6]}-{match[1][6:8]}"
    if day != row["capture_date"] or not "2024-12-01" <= day <= OBSERVED:
        raise ValueError(f"{owner}: capture date is outside the window")
    if not re.fullmatch(r"[a-f0-9]{64}", row["capture_sha256"]):
        raise ValueError(f"{owner}: malformed capture digest")
    text = capture_text(pinned(row["capture_sha256"], *captures))
    offset, quote = int(row["quote_offset"]), row["quote"]
    if offset < 0 or len(quote) < 20 or CONTACT.search(quote) or "█" in quote or text[offset:offset+len(quote)] != quote:
        raise ValueError(f"{owner}: quote does not replay safely at its offset")


def verify_pair(candidate, reads, website, captures):
    if key(candidate) in HEADING_HOLDS:
        raise ValueError(HEADING_REASON)
    if len(reads) != 2 or {family_of_text(r["reader_family"]) for r in reads} != {"google", "openai"}:
        raise ValueError(f"{candidate['owner']}: pair must have both independent readers")
    for read in reads:
        if key(read) != key(candidate) or (read["verdict"], read["reader_date"]) != ("VERIFIED", OBSERVED):
            raise ValueError(f"{candidate['owner']}: reading is not verified on the measured pair")
        verify_witness(read, website, captures)
    verify_witness(candidate, website, captures)
    independent = next(r for r in reads if family_of_text(r["reader_family"]) == "google")
    if candidate != {k: independent[k] for k in CAND_COLS}:
        raise ValueError(f"{candidate['owner']}: published quote differs from the independent family's reading")
    return independent


def append_csv(base, path, rows):
    old = git("show", f"{base}:{path}")
    ending = "\r\n" if old.endswith(b"\r\n") else "\n"
    cols = next(csv.reader(io.StringIO(old.decode())))
    stream = io.StringIO(newline="")
    csv.DictWriter(stream, cols, lineterminator=ending).writerows(rows)
    return old + stream.getvalue().encode()


def plan(base, captures):
    frame, candidates, held, reads = (read_csv(HERE / (f + ".csv")) for f in ("SPEC", "CANDIDATES", "HELD", "READS"))
    included, excluded = {key(r) for r in candidates}, {key(r) for r in held}
    measured = included | excluded
    if len(frame) != 10 or {key(r) for r in frame} != included or len(included) != len(candidates) or len(included) != 10:
        raise ValueError("SPEC must match the ten unique admitted pairs")
    if len(measured) != 12 or len({o for o, _ in measured}) != 5 or len(held) != 2 or excluded != HEADING_HOLDS:
        raise ValueError("the two heading-only pairs must be held across the five-owner measurement")
    if {key(r) for r in reads} != included or any(r["reason"] != HEADING_REASON for r in held):
        raise ValueError("reads must cover exactly the candidates and the holds must state the heading reason")
    orgs = {o: template.locate(base, o) for o in {o for o, _ in included}}
    if any(org["markets_served"].strip() for _, org in orgs.values()):
        raise ValueError("a candidate owner already has markets_served on the base")
    by_pair = defaultdict(list)
    for read in reads:
        by_pair[key(read)].append(read)
    evidence_paths = [p for p in git("ls-tree", "--name-only", base, "data/").decode().split()
                      if re.fullmatch(r"data/evidence_[A-Za-z_]+\.csv", p)]
    greatest = max(int(r["evidence_id"].split("-")[1]) for path in evidence_paths
                   for r in csv.DictReader(io.StringIO(git("show", f"{base}:{path}").decode(), newline="")))
    data, by_shard, cells, archives, proofs, claims = {}, defaultdict(list), defaultdict(dict), [], [], []
    # Reserve the original IDs for the two withdrawn pairs.
    ids = {pair: n for n, pair in enumerate(sorted(measured), greatest + 1)}
    for c in sorted(candidates, key=key):
        owner, value = key(c)
        path, org = orgs[owner]
        read = verify_pair(c, by_pair[owner, value], org["website"], captures)
        eid = f"EVD-{ids[owner, value]:06d}"
        cells[path].setdefault(owner, []).append(value)
        evidence = dict(evidence_id=eid, record_table="organizations", record_id=owner, claim_type="scope",
                        claim_detail=f"Markets served: {value} (Wayback capture); quote: {c['quote']}",
                        source_class="own_site", source_ref=c["url"], observed_date=OBSERVED, tier_effect=f"supports_{org['verification_tier']}",
                        created_by=LABEL, notes="", address_role="")
        shard = path.removeprefix("data/organizations_")
        by_shard[f"data/evidence_organizations_{shard}"].append(evidence)
        archives.append(dict(evidence_id=eid, archive_ref=re.sub(r"(\d{14})id_/", r"\1/", c["capture"]), captured_at=c["capture_date"], created_by=LABEL))
        proofs.append(dict(evidence_id=eid, record_id=owner, claim_sha256=claim_sha256(evidence), capture=c["capture"],
                           capture_date=c["capture_date"], capture_sha256=c["capture_sha256"], quote_offset=c["quote_offset"],
                           verdict="VERIFIED", reader_family=read["reader_family"], reader_date=read["reader_date"]))
        claims.append(dict(table="organizations", record_id=owner, field="markets_served", verdict="corrected", evidence_id=eid))
    for path, changes in cells.items():
        header, rows, ending = parse(git("show", f"{base}:{path}"))
        for row in rows:
            if row["org_id"] in changes:
                row["markets_served"] = ";".join(sorted(changes[row["org_id"]]))
        data[path] = encode(rows, header, ending)
    for path, rows in by_shard.items():
        data[path] = append_csv(base, path, rows)
    data["data/archive_links.csv"] = append_csv(base, "data/archive_links.csv", archives)
    return data, proofs, claims, orgs


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true", required=True)
    ap.add_argument("--captures", type=Path, required=True)
    a = ap.parse_args()
    data, proofs, claims, orgs = plan(base_ref(), [a.captures])
    for path, contents in data.items():
        (ROOT / path).write_bytes(contents)
    write_csv(HERE / "BINDING_PROOF.csv", proofs, PROOF_COLS)
    write_csv(HERE / "CLAIMS_CHECKED.csv", claims, CLAIM_COLS)
    (HERE / "INPUTS.sha256").write_text(input_files())
    subprocess.check_call([sys.executable, str(ROOT / "scripts/value_basis.py")], cwd=ROOT)
    print(f"Applied {len(proofs)} owner-tag pairs on {len(orgs)} PIC-18 owners")


if __name__ == "__main__":
    main()
