#!/usr/bin/env python3
"""Packet check for neo-pic18-backfill-2-2026-12-20."""
import argparse, csv, hashlib, json, pathlib, sys
ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
import check_evidence_binding as ceb

TASK_DIR = pathlib.Path(__file__).resolve().parent
CREATED_BY = 'grok neo-pic18-backfill-2-2026-12-20'
EXPECTED_EVD = ['EVD-484612', 'EVD-484613', 'EVD-484614', 'EVD-484615', 'EVD-484616', 'EVD-484617', 'EVD-484618', 'EVD-484619', 'EVD-484620', 'EVD-484621', 'EVD-484622']
EXPECTED_CAP = ['CAP-002362', 'CAP-002363', 'CAP-002364', 'CAP-002365', 'CAP-002366', 'CAP-002367', 'CAP-002368', 'CAP-002369', 'CAP-002370', 'CAP-002371', 'CAP-002372', 'CAP-002373']

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--fetch", action="store_true", help="Fetch Wayback id_ captures and replay quotes")
    args = ap.parse_args()

    for line in (TASK_DIR / "INPUTS.sha256").read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        expected_sha, rel = line.split("  ", 1)
        actual_sha = hashlib.sha256((TASK_DIR / rel).read_bytes()).hexdigest()
        assert actual_sha == expected_sha, f"sha256 mismatch on {rel}"

    evs = {}
    with open(ROOT / "data/evidence_sites_OH.csv", newline="", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            if r["evidence_id"] in EXPECTED_EVD:
                evs[r["evidence_id"]] = r
    assert sorted(evs) == sorted(EXPECTED_EVD), f"missing evidence rows: {set(EXPECTED_EVD) - set(evs)}"

    caps = {}
    with open(ROOT / "data/site_capabilities.csv", newline="", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            if r["capability_id"] in EXPECTED_CAP:
                caps[r["capability_id"]] = r
    assert sorted(caps) == sorted(EXPECTED_CAP), f"missing capabilities: {set(EXPECTED_CAP) - set(caps)}"

    with open(TASK_DIR / "BINDING_PROOF.csv", newline="", encoding="utf-8") as f:
        proofs = list(csv.DictReader(f))
    assert len(proofs) == 9, f"expected 9 proofs, got {len(proofs)}"
    for p in proofs:
        ev = evs[p["evidence_id"]]
        assert p["record_id"] == ev["record_id"]
        payload = json.dumps([
            ev["record_table"], ev["claim_type"], ev["claim_detail"],
            ev["observed_date"], ev["source_ref"], ev["source_class"], ev["tier_effect"]
        ], ensure_ascii=False, separators=(",", ":")).encode("utf-8")
        assert hashlib.sha256(payload).hexdigest() == p["claim_sha256"], f"claim_sha256 mismatch on {p['evidence_id']}"
        if args.fetch:
            import gzip, time, urllib.request
            data = None
            for attempt in range(1, 4):
                try:
                    req = urllib.request.Request(p["capture"], headers={"User-Agent": "polymer-atlas-binding-check/1.0"})
                    with urllib.request.urlopen(req, timeout=30) as resp:
                        raw = resp.read()
                        enc = (resp.headers.get("Content-Encoding") or "").lower()
                        data = gzip.decompress(raw) if "gzip" in enc or raw[:2] == bytes([0x1f, 0x8b]) else raw
                    break
                except Exception as exc:
                    if attempt == 3:
                        raise
                    time.sleep(2 * attempt)
            assert hashlib.sha256(data).hexdigest() == p["capture_sha256"], f"capture_sha256 mismatch on {p['evidence_id']}"
            quote = ev["claim_detail"].split("quote:", 1)[1].strip()
            off = int(p["quote_offset"])
            actual = ceb.capture_text(data)[off:off + len(quote)]
            assert actual == quote, f"quote mismatch on {p['evidence_id']}: {actual!r} != {quote!r}"
            print(f"REPLAY OK: {p['evidence_id']} ({p['record_id']}) offset={off} sha={p['capture_sha256'][:12]}")

    print(f"OK — neo-pic18-backfill-2-2026-12-20: {len(evs)} evidence rows, {len(caps)} capabilities, {len(proofs)} binding proofs verified.")

if __name__ == "__main__":
    main()
