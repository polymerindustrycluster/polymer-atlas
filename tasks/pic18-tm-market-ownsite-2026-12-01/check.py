#!/usr/bin/env python3
"""Replay both reads and compare the resulting PR data against the pinned base."""
import argparse
from collections import Counter
import csv
import io
from pathlib import Path
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parent))
import build
from check_evidence_binding import decode_capture
from site_corpus import Corpus, challenged
from value_basis import COLS as BASIS_COLS


def csv_rows(contents):
    return csv.DictReader(io.StringIO(contents.decode(), newline=""))


def archive_bytes(candidates, folder):
    """Fetch only the packet's pinned Wayback URLs with the site corpus transport."""
    corpus = Corpus(folder / "transport")
    for url, digest in sorted({(r["capture"], r["capture_sha256"]) for r in candidates}):
        if not build.ARCHIVE_RE.fullmatch(url) or "id_/" not in url:
            raise ValueError("expected a pinned Wayback id_ URL")
        r = corpus.request(url, 1)
        if r["exit"] or r["code"] != 200 or challenged(r["code"], r["raw"].decode("utf-8", "replace")):
            raise ValueError(f"archive replay failed with HTTP {r['code']}, curl exit {r['exit']}")
        path = folder / f"{digest}.html"
        path.write_bytes(decode_capture(r["raw"], ""))
        build.pinned(digest, folder)


def template_check(base, captures):
    data, proofs, claims, orgs = build.plan(base, captures)
    changed = set(build.git("diff", "--name-only", base, "--", "data/").decode().splitlines())
    assert changed == set(data) | {"data/value_basis.csv"}, "changed data paths differ from the planned paths"
    for path, expected in data.items():
        assert (build.ROOT / path).read_bytes() == expected, f"{path}: differs from the reconstructed build"
    assert build.read_csv(build.HERE / "BINDING_PROOF.csv") == proofs
    assert build.read_csv(build.HERE / "CLAIMS_CHECKED.csv") == claims
    assert (build.HERE / "INPUTS.sha256").read_text() == build.input_files()
    basis = "data/value_basis.csv"
    def tally(blob):
        return Counter(tuple(row[k] for k in BASIS_COLS) for row in csv_rows(blob))
    before = tally(build.git("show", f"{base}:{basis}"))
    after = tally((build.ROOT / basis).read_bytes())
    admitted = [c for c in claims if c["verdict"] == "corrected"]
    candidates = sorted(build.read_csv(build.HERE / "CANDIDATES.csv"), key=build.key)
    assert build.HEADING_HOLDS.isdisjoint(map(build.key, candidates))
    assert set(map(build.key, build.read_csv(build.HERE / "HELD.csv"))) == build.HEADING_HOLDS
    assert {"EVD-483300", "EVD-483301"}.isdisjoint(c["evidence_id"] for c in claims)
    expected = Counter(("organizations", c["record_id"], "markets_served", p["value"],
                        "stated", c["evidence_id"], build.OBSERVED) for c, p in zip(admitted, candidates, strict=True))
    assert not (before - after) and after - before == expected, "expected only one new stated basis per value"
    print(f"Clean replay PASS: {len(candidates)} owner-tag pairs on {len(orgs)} owners, 2 reads per pair")
    return candidates, orgs, proofs


def plants(candidate, website, captures):
    reads = [r for r in build.read_csv(build.HERE / "READS.csv") if build.key(r) == build.key(candidate)]
    bad_quote = dict(reads[0], quote="This quote is absent from the pinned capture.")
    bad_market = dict(reads[0], value="made_up_market")
    wrong_domain = dict(reads[0], url="https://unrelated.example/")
    # The original quote replays, but its market words are the tile heading.
    quote = "Oil & Gas/Petrochemical When you're drilling large and deep holes, Allied Machine has the answers."
    text = build.capture_text(build.pinned(candidate["capture_sha256"], *captures))
    headline = dict(candidate, value="energy_oil_gas", quote=quote, quote_offset=str(text.index(quote)))
    build.verify_witness(headline, website, captures)
    headline_reads = [dict(r, **headline) for r in reads]
    cases = [
        ("heading-only market", build.HEADING_REASON, lambda: build.verify_pair(headline, headline_reads, website, captures)),
        ("bad quote", "quote does not replay", lambda: build.verify_witness(bad_quote, website, captures)),
        ("one reader", "both independent readers", lambda: build.verify_pair(candidate, reads[:1], website, captures)),
        ("unknown tag", "outside MARKETS", lambda: build.verify_witness(bad_market, website, captures)),
        ("foreign domain", "outside the owner's domain", lambda: build.verify_witness(wrong_domain, website, captures)),
    ]
    for name, expected, run in cases:
        try:
            run()
        except ValueError as error:
            assert expected in str(error), f"{name} failed for a different reason"
        else:
            raise AssertionError(f"missed plant: {name}")
        print(f"Plant caught: {name}")
    print(f"Planted defects: {len(cases)}/{len(cases)} caught")


def binding_gate(base, captures, proofs):
    import check_evidence_binding as gate
    paths = {p["capture"]: p["capture_sha256"] for p in proofs}
    gate.fetch_url = lambda url: build.pinned(paths[url], *captures)
    assert not build.git("status", "--porcelain", "--", "data/", str(build.HERE.relative_to(build.ROOT))), "commit the checked data and packet first"
    head = build.git("rev-parse", "HEAD").decode().strip()
    merge = build.git("commit-tree", f"{head}^{{tree}}", "-p", base, "-p", head, "-m", "Local binding gate replay").decode().strip()
    rc = gate.main(["--new-since", base, "--head", merge, "--pr-head", head])
    if rc:
        raise SystemExit(rc)


def main():
    ap = argparse.ArgumentParser()
    source = ap.add_mutually_exclusive_group(required=True)
    source.add_argument("--captures", type=Path)
    source.add_argument("--fetch", action="store_true")
    ap.add_argument("--binding-gate", action="store_true")
    args = ap.parse_args()
    base = build.base_ref()
    with tempfile.TemporaryDirectory(prefix="tm-market-replay-") as tmp:
        captures = [args.captures or Path(tmp)]
        if args.fetch:
            archive_bytes(build.read_csv(build.HERE / "READS.csv"), captures[0])
        candidates, orgs, proofs = template_check(base, captures)
        first = candidates[0]
        plants(first, orgs[first["owner"]][1]["website"], captures)
        if args.binding_gate:
            binding_gate(base, captures, proofs)


if __name__ == "__main__":
    main()
