#!/usr/bin/env python3
"""Rebuild the late-review corrections from the base commit and compare. --write writes the tables."""
import argparse
import csv
import io
import subprocess
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
DAY, BY = "2026-12-25", "claude-code " + HERE.name
MODES = {"fee_for_service", "collaboration", "not_stated"}
MAX = {"data/equipment.csv": {"equipment_class", "access_mode", "observed_date", "notes"}, "data/organizations_OH.csv": {"trade_names", "notes"}}


def require(ok, why):
    if not ok:
        raise SystemExit("FAIL " + why)


def table(raw):
    return list(csv.DictReader(io.StringIO(raw.decode("utf-8-sig"), newline="")))


def read(name):
    return table((HERE / name).read_bytes())


def dump(rows, raw):
    out = io.StringIO(newline="")
    w = csv.DictWriter(out, list(rows[0]), lineterminator="\r\n" if b"\r\n" in raw[:4000] else "\n")
    w.writeheader()
    w.writerows(rows)
    return out.getvalue().encode()


def quote(permit):
    """The permit's own fields, in the order the evidence check reads."""
    p = permit
    return f'{p["name"]}; {p["street"]}, {p["city"]}, {p["state"]} {p["zip"]}; {p["system"]} {p["source_id"]}, facility status {p["status"]}'


def replay(base, corrections, evidence, log, permits):
    """base: {path: rows}. Returns the same tables with every correction made; refuses a correction that does not fit what is held."""
    new = {p: [dict(r) for r in rows] for p, rows in base.items()}
    index = {p: {next(iter(r.values())): r for r in rows} for p, rows in new.items()}
    seen = set()
    for c in corrections:
        at = f'{c["record"]} {c["field"]}'
        row = index.get(c["file"], {}).get(c["record"])
        require(row is not None, at + ": no such row")
        require(c["field"] in MAX.get(c["file"], ()), at + ": not a field this packet may change")
        require(at not in seen, at + ": corrected twice")
        require(row[c["field"]] == c["old"] and c["old"] != c["new"], at + ": the old value is not the one held")
        require(c["why"] and c["url"], at + ": no reason or page")
        if c["field"] == "access_mode":
            require(c["new"] in MODES, at + ": unknown access")
            require((c["new"] == "not_stated") != bool(c["quote"]), at + ": access needs the words that state it, and only then")
        if c["field"] in ("notes", "trade_names"):
            require(c["new"].startswith(c["old"]), at + ": may only add to what is held")
        seen.add(at)
        row[c["field"]] = c["new"]
    by_site = {p["site_id"]: p for p in permits}
    for e in evidence:
        p, path = by_site.get(e["record_id"]), e.pop("file") if "file" in e else None
        rows = new[path]
        require(all(e["evidence_id"] != r["evidence_id"] for q, rr in new.items() if "evidence" in q for r in rr), e["evidence_id"] + ": already used")
        require(p and p["status"] == "Permanently Closed" and e["claim_detail"].endswith("quote: " + quote(p)), e["evidence_id"] + ": does not repeat the permit")
        require(e["tier_effect"] == "contradicts" and e["created_by"] == BY, e["evidence_id"] + ": not a contradicting row of this packet")
        rows.append({k: e.get(k, "") for k in rows[0]})
    held = {r["entity"] for r in base["data/inclusion_log.csv"]}
    for x in log:
        require(x["entity"] not in held, x["entity"] + ": already logged")
        new["data/inclusion_log.csv"].append(dict(x))
    return new


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--base", required=True)
    ap.add_argument("--write", action="store_true")
    a = ap.parse_args()
    corrections, evidence, log, permits = read("corrections.csv"), read("evidence_rows.csv"), read("inclusion_rows.csv"), read("epa_permits.csv")
    paths = sorted({c["file"] for c in corrections} | {e["file"] for e in evidence} | {"data/inclusion_log.csv"})
    raw = {p: subprocess.run(["git", "show", f"{a.base}:{p}"], cwd=ROOT, check=True, capture_output=True).stdout for p in paths}
    base = {p: table(b) for p, b in raw.items()}
    fresh = lambda **k: [base, corrections, [dict(e) for e in evidence], log, permits]
    new = replay(*fresh())
    for p in paths:
        out = dump(new[p], raw[p])
        if a.write:
            (ROOT / p).write_bytes(out)
        require((ROOT / p).read_bytes() == out, p + " differs from the replay")
    fee = next(i for i, c in enumerate(corrections) if c["field"] == "access_mode" and c["new"] == "fee_for_service")
    none = next(i for i, c in enumerate(corrections) if c["field"] == "access_mode" and c["new"] == "not_stated")
    note = next(i for i, c in enumerate(corrections) if c["field"] == "notes" and c["old"])
    swap = lambda i, **k: [*corrections[:i], corrections[i] | k, *corrections[i + 1:]]
    ev = lambda **k: [dict(evidence[0]) | k]
    planted = [
        ("words that state it", [base, swap(fee, quote=""), [], log, permits]),
        ("words that state it", [base, swap(none, quote="contract laboratory"), [], log, permits]),
        ("unknown access", [base, swap(fee, new="paid"), [], log, permits]),
        ("not the one held", [base, swap(none, old="member_access"), [], log, permits]),
        ("may only add", [base, swap(note, new="Rewritten."), [], log, permits]),
        ("not a field", [base, swap(note, field="source_ref"), [], log, permits]),
        ("no such row", [base, swap(note, record="EQP-999999"), [], log, permits]),
        ("corrected twice", [base, [*corrections, corrections[note]], [], log, permits]),
        ("already used", [base, [], ev(evidence_id=base[evidence[0]["file"]][0]["evidence_id"]), log, permits]),
        ("does not repeat the permit", [base, [], ev(claim_detail="quote: closed"), log, permits]),
        ("does not repeat the permit", [base, [], ev(), log, [p | {"status": "Operating"} for p in permits]]),
        ("not a contradicting row", [base, [], ev(tier_effect="supports_C"), log, permits]),
        ("already logged", [base, [], [], [log[0] | {"entity": base["data/inclusion_log.csv"][0]["entity"]}], permits]),
    ]
    for label, args in planted:
        try:
            replay(*args)
        except SystemExit as stop:
            require(label in str(stop), f"planted error refused for another reason: {stop}, not {label}")
        else:
            raise SystemExit("FAIL a planted error passed: " + label)
    print(f"PASS {len(corrections)} cells on {len({c['record'] for c in corrections})} records, {len(evidence)} contradicting rows, {len(log)} log lines, {len(planted)} planted errors refused")


if __name__ == "__main__":
    main()
