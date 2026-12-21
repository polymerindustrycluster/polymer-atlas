#!/usr/bin/env python3
"""Packet check for neo-pic18-slice-b-2026-12-20."""
import argparse, csv, hashlib, json, pathlib, sys
ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
import check_evidence_binding as ceb

TASK_DIR = pathlib.Path(__file__).resolve().parent
CREATED_BY = 'grok neo-pic18-slice-b-2026-12-20'
EXPECTED_EVD = ['EVD-484500', 'EVD-484501', 'EVD-484502', 'EVD-484503', 'EVD-484504', 'EVD-484505', 'EVD-484506', 'EVD-484507']
EXPECTED_CAP = ['CAP-002300', 'CAP-002301', 'CAP-002302', 'CAP-002303', 'CAP-002304', 'CAP-002305', 'CAP-002306']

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
    assert len(proofs) == 6, f"expected 6 proofs, got {len(proofs)}"
    for p in proofs:
        ev = evs[p["evidence_id"]]
        assert p["record_id"] == ev["record_id"]
        payload = json.dumps([
            ev["record_table"], ev["claim_type"], ev["claim_detail"],
            ev["observed_date"], ev["source_ref"], ev["source_class"], ev["tier_effect"]
        ], ensure_ascii=False, separators=(",", ":")).encode("utf-8")
        assert hashlib.sha256(payload).hexdigest() == p["claim_sha256"], f"claim_sha256 mismatch on {p['evidence_id']}"
        if args.fetch:
            import gzip, urllib.request
            req = urllib.request.Request(p["capture"], headers={"User-Agent": "polymer-atlas-binding-check/1.0"})
            with urllib.request.urlopen(req, timeout=30) as resp:
                raw = resp.read()
                enc = (resp.headers.get("Content-Encoding") or "").lower()
                data = gzip.decompress(raw) if "gzip" in enc or raw[:2] == bytes([0x1f, 0x8b]) else raw
            assert hashlib.sha256(data).hexdigest() == p["capture_sha256"], f"capture_sha256 mismatch on {p['evidence_id']}"
            quote = ev["claim_detail"].split("quote:", 1)[1].strip()
            off = int(p["quote_offset"])
            actual = ceb.capture_text(data)[off:off + len(quote)]
            assert actual == quote, f"quote mismatch on {p['evidence_id']}: {actual!r} != {quote!r}"
            print(f"REPLAY OK: {p['evidence_id']} ({p['record_id']}) offset={off} sha={p['capture_sha256'][:12]}")

    print(f"OK — neo-pic18-slice-b-2026-12-20: {len(evs)} evidence rows, {len(caps)} capabilities, {len(proofs)} binding proofs verified.")

if __name__ == "__main__":
    main()
