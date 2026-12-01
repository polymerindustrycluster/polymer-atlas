#!/usr/bin/env python3
"""Build and replay the owner-approved process fills."""
import argparse
from collections import defaultdict
import csv
import hashlib
import io
from pathlib import Path
import re
import runpy
import subprocess
import sys
import tempfile
import time

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
BASE = "deefece014ce32166ceb02645ba7c0236cbd511a"
DAY = "2026-12-01"
LABEL = "codex " + HERE.name
C = Path.home() / ".bb/thread-storage/thr_9i2c6byhcz/2026-11-06-atlas"
PACKET = C / "persist/heldpage-reread-2026-12-01"
PAIRS = {
    ("ORG-000081", "hose_belting_manufacturing"): ("novex", "https://novexinc.com/"),
    ("ORG-000081", "molding_unspecified"): ("products", "https://novexinc.com/products/"),
    ("ORG-000407", "fabrication_unspecified"): ("ami", "https://amisurfaces.com/"),
}
ROWS = ("owner", "value", "url", "capture", "live_sha256", "archive_sha256", "live_offset", "archive_offset", "status")
READS = ("owner", "value", "url", "reader_family", "reader_date", "verdict", "quote")
CLAIMS = ("table", "record_id", "field", "verdict", "evidence_id")
INPUTS = ("READS.csv", "CAPTURES.csv", "HELD.csv", "PREREG.md")
template = runpy.run_path(str(HERE.parent / "linkedin-market-ownsite-2026-11-26/build.py"))
git, parse, encode, read_csv, write_csv = (template[k] for k in ("git", "parse", "encode", "read_csv", "write_csv"))

import check_evidence_binding as gate
from export_vocab import literal_constants
from site_corpus import Corpus, challenged
import value_basis


class Body(gate._Text):
    SKIP = gate._Text.SKIP | {"h1", "h2", "h3", "h4", "h5", "h6"}
    SKIP_ROLES = gate._Text.SKIP_ROLES | {"heading"}


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def check_pair(pair, reads, url, website, captures):
    owner, value = pair
    if value not in literal_constants()["PROCESSES"]:
        raise ValueError("value outside PROCESSES")
    if not gate.own_domain(gate.host_path(url), gate.host_path(website)):
        raise ValueError("page outside the owner's domain")
    if len(reads) != 2 or {gate.family_of_text(r["reader_family"]) for r in reads} != {"google", "openai"}:
        raise ValueError("expected both independent readers")
    if any((r["owner"], r["value"], r["url"], r["reader_date"], r["verdict"]) !=
           (owner, value, url, DAY, "STATED") for r in reads):
        raise ValueError("reading differs from the approved pair")
    if reads[0]["quote"] != reads[1]["quote"]:
        raise ValueError("readers did not save the same quote")
    quote = reads[0]["quote"]
    if len(quote) < 20 or re.search(r"@|\d{3}[-. ]\d{3}[-. ]\d{4}", quote):
        raise ValueError("quote fails publication screen")
    offsets = []
    for raw in captures:
        text = gate.capture_text(raw)
        if text.count(quote) != 1:
            raise ValueError("quote does not replay exactly once")
        body = Body()
        body.feed(raw.decode())
        body.close()
        if quote not in gate.norm_space(" ".join(body.main or body.parts)):
            raise ValueError("quote occurs only in a heading")
        offsets.append(str(text.index(quote)))
    return quote, offsets


def prepare(folder):
    owners = {r["org_id"]: set(r["pass_tokens"].split(";")) for r in read_csv(PACKET / "owners.csv")
              if r["org_id"] in {o for o, _ in PAIRS}}
    live = {(r["owner"], r["token"]): r for r in read_csv(PACKET / "live-hash.csv")
            if (r["owner"], r["token"]) in PAIRS}
    assert {(o, v) for o, vals in owners.items() for v in vals} == set(live) == set(PAIRS)
    reads = defaultdict(list)
    families = {"gemini": "Gemini 4 Hydrogen (Google)", "codex": "Codex GPT-6.2 Astra (OpenAI)"}
    for r in read_csv(PACKET / "reads.csv"):
        pair = r["present_as"], r["value"]
        if pair in PAIRS and r["verdict"] == "STATED":
            assert r["verbatim"] == r["vocab_ok"] == "True" and live[pair]["url"] == r["url"]
            reads[pair].append(dict(zip(READS, (*pair, r["url"], families[r["reader"]], DAY, "STATED", r["quote"]))))
    info, held = [], []
    for pair, (name, url) in PAIRS.items():
        live_raw = (folder / f"{name}.html").read_bytes()
        archived = (folder / f"archive-{name}.html").read_bytes()
        capture = (folder / f"{name}.url").read_text().strip()
        status = "admitted"
        live_offset = archive_offset = ""
        website = template["locate"](BASE, pair[0])[1]["website"]
        _, (live_offset,) = check_pair(pair, reads[pair], url, website, [live_raw])
        try:
            _, (archive_offset,) = check_pair(pair, reads[pair], url, website, [archived])
        except ValueError as e:
            status = "held"
            held.append(dict(owner=pair[0], value=pair[1], reason=f"fresh Wayback id_ response: {e}"))
        info.append(dict(zip(ROWS, (*pair, url, capture, digest(live_raw), digest(archived), live_offset, archive_offset, status))))
    write_csv(HERE / "READS.csv", [r for pair in PAIRS for r in reads[pair]], READS)
    write_csv(HERE / "CAPTURES.csv", info, ROWS)
    write_csv(HERE / "HELD.csv", held, ("owner", "value", "reason"))


def append(path, rows):
    old = git("show", f"{BASE}:{path}")
    fields = next(csv.reader(io.StringIO(old.decode())))
    stream = io.StringIO(newline="")
    csv.DictWriter(stream, fields, lineterminator="\r\n" if old.endswith(b"\r\n") else "\n").writerows(rows)
    return old + stream.getvalue().encode()


def expected(folder, local):
    receipts = read_csv(HERE / "CAPTURES.csv")
    reads = read_csv(HERE / "READS.csv")
    held = {(r["owner"], r["value"]) for r in read_csv(HERE / "HELD.csv")}
    assert len(receipts) == len(PAIRS) and {(r["owner"], r["value"]) for r in receipts} == set(PAIRS)
    assert len(reads) == 2 * len(PAIRS) and {(r["owner"], r["value"]) for r in reads} == set(PAIRS)
    indexed = gate.rows(BASE, "evidence_*.csv")
    assert len(indexed) == len({r["evidence_id"] for r in indexed})
    # PR #581 reserved twelve IDs on this same base.
    first = 1 + max(483308, max(int(r["evidence_id"][4:]) for r in indexed))
    ids = {pair: f"EVD-{first+i:06d}" for i, pair in enumerate(sorted(PAIRS))}
    bodies, changes, additions = {}, defaultdict(dict), defaultdict(list)
    proofs, archives, claims, basis = [], [], [], []
    corpus = Corpus(folder / "transport")
    sample = None
    for r in receipts:
        pair = r["owner"], r["value"]
        owner, value = pair
        name, url = PAIRS[pair]
        assert r["url"] == url
        match = gate.ARCHIVE_RE.fullmatch(r["capture"])
        assert match and match[2] and gate.same_page(match[3], url)
        assert match[1].startswith(DAY.replace("-", ""))
        gate.capture_url(r["capture"])
        path, org = template["locate"](BASE, owner)
        assert org["processes"] in ("", "unknown")
        pair_reads = [x for x in reads if (x["owner"], x["value"]) == pair]
        if local:
            downloaded = (folder / f"archive-{name}.html").read_bytes()
            live_raw = (folder / f"{name}.html").read_bytes()
            assert digest(live_raw) == r["live_sha256"]
            assert check_pair(pair, pair_reads, url, org["website"], [live_raw])[1] == [r["live_offset"]]
        elif pair not in held:
            response = corpus.request(r["capture"], 1)
            assert response["exit"] == 0 and response["code"] == 200
            downloaded = gate.decode_capture(response["raw"], "")
            assert not challenged(200, downloaded.decode())
            time.sleep(1)
        if pair in held:
            assert r["status"] == "held" and not r["archive_offset"]
            if local:
                assert digest(downloaded) == r["archive_sha256"]
                try:
                    check_pair(pair, pair_reads, url, org["website"], [downloaded])
                except ValueError as e:
                    assert str(e) == "quote does not replay exactly once"
                else:
                    raise AssertionError("held archive quote replayed")
            claims.append(dict(zip(CLAIMS, ("organizations", owner, "processes", "held", ""))))
            continue
        assert r["status"] == "admitted" and digest(downloaded) == r["archive_sha256"]
        quote, offsets = check_pair(pair, pair_reads, url, org["website"], [downloaded])
        assert offsets == [r["archive_offset"]]
        sample = pair, pair_reads, url, org["website"], downloaded, quote
        eid = ids[pair]
        changes[path].setdefault(owner, []).append(value)
        evidence = dict(evidence_id=eid, record_table="organizations", record_id=owner, claim_type="scope",
                        claim_detail=f"Processes: {value}; quote: {quote}", source_class="own_site",
                        source_ref=url, observed_date=DAY, tier_effect="supports_" + org["verification_tier"],
                        created_by=LABEL, notes="December 1 re-read, exact quote replayed on fresh live and Wayback copies.", address_role="")
        shard = path.removeprefix("data/organizations_")
        additions[f"data/evidence_organizations_{shard}"].append(evidence)
        proofs.append(dict(evidence_id=eid, record_id=owner, claim_sha256=gate.claim_sha256(evidence), capture=r["capture"],
                           capture_date=DAY, capture_sha256=r["archive_sha256"], quote_offset=r["archive_offset"],
                           verdict="VERIFIED", reader_family="Gemini 4 Hydrogen (Google)", reader_date=DAY))
        archives.append(dict(evidence_id=eid, archive_ref=r["capture"].replace("id_/", "/", 1), captured_at=DAY, created_by=LABEL))
        claims.append(dict(zip(CLAIMS, ("organizations", owner, "processes", "corrected", eid))))
        basis.append(("organizations", owner, "processes", value, "stated", eid, DAY))
        bodies[r["capture"]] = downloaded
    assert set(held) < set(PAIRS)
    data = {p: append(p, rows) for p, rows in additions.items()}
    data["data/archive_links.csv"] = append("data/archive_links.csv", archives)
    for path, by_owner in changes.items():
        header, rows, ending = parse(git("show", f"{BASE}:{path}"))
        for r in rows:
            if r["org_id"] in by_owner:
                r["processes"] = ";".join(sorted(by_owner[r["org_id"]]))
        data[path] = encode(rows, header, ending)
    return data, proofs, claims, basis, bodies, sample


def plants(sample):
    pair, reads, url, website, data, quote = sample
    fake = "An invented phrase that the source never contains."
    cases = [
        (pair, [dict(r, quote=fake) for r in reads], url, [data], "quote does not replay"),
        (pair, reads[:1], url, [data], "expected both independent readers"),
        ((pair[0], "unknown_process"), reads, url, [data], "value outside PROCESSES"),
        (pair, reads, "https://foreign.example/", [data], "page outside the owner's domain"),
        (pair, reads, url, [f"<main><h2>{quote}</h2><p>Other body text.</p></main>".encode()], "quote occurs only in a heading"),
    ]
    for key, pair_reads, source, captures, reason in cases:
        try:
            check_pair(key, pair_reads, source, website, captures)
        except ValueError as e:
            assert reason in str(e), str(e)
            print(f"Plant caught: {reason}")
        else:
            raise AssertionError(f"missed plant: {reason}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--captures", type=Path)
    ap.add_argument("--apply", action="store_true")
    args = ap.parse_args()
    with tempfile.TemporaryDirectory() as tmp:
        folder = args.captures or Path(tmp)
        if args.apply:
            assert args.captures
            prepare(folder)
        data, proofs, claims, basis, bodies, sample = expected(folder, bool(args.captures))
    manifest = "".join(f"{digest((HERE / f).read_bytes())}  {(HERE / f).relative_to(ROOT)}\n" for f in INPUTS)
    if args.apply:
        backups = folder / "pre-pass"
        backups.mkdir(exist_ok=True)
        for path in [*data, "data/value_basis.csv"]:
            (backups / Path(path).name).write_bytes(git("show", f"{BASE}:{path}"))
        for path, raw in data.items():
            (ROOT / path).write_bytes(raw)
        write_csv(HERE / "BINDING_PROOF.csv", proofs, gate.PROOF_COLS)
        write_csv(HERE / "CLAIMS_CHECKED.csv", claims, CLAIMS)
        write_csv(HERE / "BASIS.csv", [dict(zip(value_basis.COLS, r)) for r in basis], value_basis.COLS)
        (HERE / "INPUTS.sha256").write_text(manifest)
        subprocess.run([sys.executable, str(ROOT / "scripts/value_basis.py")], check=True, capture_output=True)
    assert set(git("diff", "--name-only", BASE, "--", "data/").decode().splitlines()) == set(data) | {"data/value_basis.csv"}
    assert all((ROOT / path).read_bytes() == raw for path, raw in data.items())
    assert read_csv(HERE / "BINDING_PROOF.csv") == proofs
    assert read_csv(HERE / "CLAIMS_CHECKED.csv") == claims
    assert read_csv(HERE / "BASIS.csv") == [dict(zip(value_basis.COLS, r)) for r in basis]
    assert (HERE / "INPUTS.sha256").read_text() == manifest
    before = set(map(tuple, csv.reader(io.StringIO(git("show", f"{BASE}:data/value_basis.csv").decode()))))
    after = set(map(tuple, csv.reader((ROOT / "data/value_basis.csv").read_text().splitlines())))
    assert before <= after and after - before == set(basis)
    plants(sample)
    gate.fetch_url = bodies.__getitem__
    if args.apply:
        gate.merge_committer_date = lambda *_: gate.proof_date(DAY)
        assert gate.main(["--new-since", BASE]) == 0
    else:
        head = git("rev-parse", "HEAD").decode().strip()
        assert not git("status", "--porcelain", "--", "data/", str(HERE.relative_to(ROOT)))
        merge = git("commit-tree", f"{head}^{{tree}}", "-p", BASE, "-p", head,
                    "-m", "Local binding gate replay").decode().strip()
        assert gate.main(["--new-since", BASE, "--head", merge, "--pr-head", head]) == 0


if __name__ == "__main__":
    main()
