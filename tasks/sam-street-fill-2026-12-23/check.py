#!/usr/bin/env python3
"""Rebuild the packet, read every cited row back from the stored files, and compare the applied data byte for byte."""
import argparse
import hashlib
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import build as B

W = B.load()
B.T.load = lambda: W
sys.modules["build"] = B.T  # the merged checker imports its builder by this name
R = B.module("rest_ohio_check", B.T.NOVEMBER.parent / "rest-ohio-street-fill-2026-12-23" / "check.py")
C, require = R.C, R.require
raw_rows = C.raw_rows
# Another business at Advantage Mold's street: a sign the check once accepted (Codex, 2026-12-24).
NEIGHBOR = ("SITE-001443", "raw/osha/2026-11-22-archive-snapshot/raw/OSHA_inspection.zip!2026-11-20_chunk_1.csv@668185")


def read_raw(store, frame, facts):
    """Every cited row, its business sign, and the row after one registration for the off-by-one plant."""
    sam = next(f["ref"] for f in facts if f["kind"] == "sam")
    path, _, row = sam.rpartition("@")
    after = f"{path}@{int(row) + 1}"
    refs = {f["ref"] for f in facts} | {f["event_ref"] for f in facts if f["event_ref"]} | set(B.filed_signs(frame)) | {after, NEIGHBOR[1]}
    raw = raw_rows(store, refs)
    # Field numbers as in the extract's layout: UEI, extract code, address source.
    W.SAM = {ref: (r[0], r[5].strip(), r[121].strip()) for ref, r in raw.items() if isinstance(r, list)}
    C.raw_rows = lambda _, wanted: {ref: raw[ref] for ref in wanted}
    return raw, sam, after


def filed_sign(ref, raw):
    """The names, street, city, ZIP and state of an OSHA or EPA row, read from the archive."""
    r = raw[ref]
    state = next(r[k] for k in ("site_state", "fac_state", "state", "state_code") if k in r)
    if "/osha/" in ref:
        e = W.B.unify([r], "ita" if "/ita/" in ref else "insp")[0]
        return e["names"], e["st"], e["city"], e["zip"], state
    name, street, city, zip = next(c[1:5] for c in W.EPA.values() if c[2] in r)
    return [r[name]], r[street], r[city], r[zip], state


def judge_premises(base, frame, edits, raw):
    """Each filled street has a second sign, no plant is filled at a suite, and no held site is filled."""
    idx = W.snapshot(base)
    sites = idx.sites
    pages = B.own_pages(W, base, sites)
    signs = {r["site_id"]: r["premises"] for r in frame if r["result"] == "street_fill"}
    for e in edits:
        sid, street, sign = e["site_id"], e["street_address"], signs[e["site_id"]]
        require(sid not in B.HOLDS, sid + ": a held site was filled")
        require(not (sites[sid]["site_type"] == "manufacturing_plant" and B.UNIT.search(street)), sid + ": a suite on a plant record")
        if sign.startswith("raw/"):
            names, filed, city, zip, state = filed_sign(sign, raw)
            require(W.same_street(filed, street), sid + ": the filed sign names another street")
            require(any(W.held_name(idx, sites[sid], n) for n in names), sid + ": the filed sign names another business")
            require(state == "OH" and W.B.city_ok(sites[sid], city, zip), sid + ": the filed sign is in another place")
        else:
            row = next((r for r in pages.get(sid, []) if r["evidence_id"] == sign), None)
            require(row and B.prints_street(W, row["claim_detail"].partition("quote: ")[2], street, sites[sid]["city"]),
                    sid + ": the company's page does not print this street")


def plants(a, frame, edits, evidence, witnesses, facts, raw, sam, after):
    """Each altered packet must be refused for the stated reason."""
    def judge(edits=edits, evidence=evidence, frame=frame):
        R.judge_rows(W.snapshot(a.base), frame, edits, evidence, witnesses, {})
        judge_premises(a.base, frame, edits, raw)

    first, second = edits[0], edits[1]
    plant = next(e for e in edits if W.snapshot(a.base).sites[e["site_id"]]["site_type"] == "manufacturing_plant")
    fact = next(f for f in facts if f["ref"] == sam)
    neighbor = [r | {"premises": NEIGHBOR[1]} if r["site_id"] == NEIGHBOR[0] else r for r in frame]
    filed = next(r for r in frame if "OSHA_inspection" in r["premises"])
    moved = raw | {filed["premises"]: raw[filed["premises"]] | {"site_city": "Cleveland", "site_zip": "44101"}}
    swapped = [r | {"premises": second_sign(frame, first, second)} if r["site_id"] == first["site_id"] else r for r in frame]
    cases = {
        "raw data, source role or date differs|SAM role/policy": lambda: C.replay(a.store, [fact | {"ref": after}]),
        "evidence differs": lambda: judge(evidence=[evidence[0] | {"claim_detail": evidence[1]["claim_detail"]}, *evidence[1:]]),
        "evidence differs from the raw row": lambda: judge(evidence=[evidence[0] | {"observed_date": "2026-10-31"}, *evidence[1:]]),
        "evidence rows do not match": lambda: judge(evidence=evidence[1:]),
        "a suite on a plant record": lambda: judge_premises(a.base, frame, [plant | {"street_address": plant["street_address"] + " STE 9"}], raw),
        "names another street|does not print this street": lambda: judge_premises(a.base, frame, [first | {"street_address": "1 Planted Road"}], raw),
        "does not print this street|names another street": lambda: judge_premises(a.base, swapped, [first], raw),
        "names another business": lambda: judge_premises(a.base, neighbor, edits, raw),
        "is in another place": lambda: judge_premises(a.base, frame, edits, moved),
        "a held site was filled": lambda: judge_premises(a.base, [dict(site_id=s, result="street_fill", premises="") for s in B.HOLDS],
                                                         [dict(site_id=s, street_address="8455 RAUSCH DR") for s in B.HOLDS], raw),
    }
    for reason, run in cases.items():
        try:
            run()
        except SystemExit as stop:
            require(any(r in str(stop) for r in reason.split("|")), f"planted error refused for another reason: {stop}")
        else:
            raise SystemExit("a planted error passed: " + reason)
    require(W.unsafe("Example Printing Inc", "2515 Example Ave Apt 4"), "an apartment passed")
    return len(cases) + 1


def second_sign(frame, first, second):
    return next(r["premises"] for r in frame if r["site_id"] == second["site_id"])


def hashes(store, frame, facts):
    declared = (B.HERE / "INPUTS.sha256").read_text()
    require(declared == B.inputs(W, store, frame, facts), "input manifest coverage mismatch")
    lines = [line.split("  ", 1) for line in declared.splitlines()]

    def matches(line):
        with (store / line[1]).open("rb") as f:
            return hashlib.file_digest(f, "sha256").hexdigest() == line[0]
    with ThreadPoolExecutor(3) as pool:
        require(all(pool.map(matches, lines)), "a stored file does not match its checksum")
    return len(lines)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--base", required=True)
    ap.add_argument("--store", type=Path, default=B.T.STORE)
    ap.add_argument("--cache", type=Path, default=B.T.CACHE)
    mode = ap.add_mutually_exclusive_group()
    mode.add_argument("--packet-only", action="store_true")
    mode.add_argument("--apply", action="store_true")
    a = ap.parse_args()
    frame, edits, evidence, facts = (W.B.rd(B.HERE / name) for name in B.T.FILES)
    first = int(evidence[0]["evidence_id"][4:])
    require(first > max(int(r["evidence_id"][4:]) for r in W.G.rows(a.base, "evidence_*.csv")), "evidence ids are not new")
    hashing = ThreadPoolExecutor(1).submit(hashes, a.store, frame, facts)
    for name, new, old in zip(B.T.FILES, B.build(W, a.base, a.store, a.cache, first), (frame, edits, evidence)):
        require([{k: str(v) for k, v in r.items()} for r in new] == old, name + " differs from a full rebuild")
    require({f["ref"] for f in facts} == {f["ref"] for f in B.T.cited(frame, {f["ref"]: f for f in facts})}, "unused witness")
    raw, sam, after = read_raw(a.store, frame, facts)
    witnesses, bands = R.replay(a.store, facts)
    R.judge_rows(W.snapshot(a.base), frame, edits, evidence, witnesses, bands)
    judge_premises(a.base, frame, edits, raw)
    refused = plants(a, frame, edits, evidence, witnesses, facts, raw, sam, after)
    print(f"{len(frame)} candidates, {len(edits)} streets, {len(evidence)} evidence rows, {len(raw)} raw rows read back, "
          f"{hashing.result()} input files hashed, {refused} planted errors refused")
    C.data_gate(a.base, edits, evidence, a.apply, a.packet_only)


if __name__ == "__main__":
    main()
