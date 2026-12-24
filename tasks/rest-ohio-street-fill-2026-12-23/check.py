#!/usr/bin/env python3
"""Rebuild the packet, replay every cited raw row with the November check, and compare the applied data byte for byte."""
import argparse
import importlib.util
import shutil
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import build as T

W = T.load()
sys.modules["build"] = W  # the November check imports its builder by this name
spec = importlib.util.spec_from_file_location("november_check", T.NOVEMBER / "check.py")
C = importlib.util.module_from_spec(spec)
spec.loader.exec_module(C)
require = C.require


def replay(store, facts):
    """November's replay. Filing numbers come from the raw rows here, never from the cache the build read."""
    raw_rows, W.FILING_IDS = C.raw_rows, {}

    def with_ids(*args):
        rows = raw_rows(*args)
        W.HEADQUARTERS = {ref for ref, r in rows.items() if isinstance(r, dict) and "headquarter" in (r.get("establishment_name") or "").lower()}
        W.FILING_IDS.update((ref, r.get("activity_nr") or r.get("id")) for ref, r in rows.items() if isinstance(r, dict))
        return rows

    C.raw_rows = with_ids
    return C.replay(store, facts)


def with_activity(base, edits, evidence):
    """A new street lets scripts/derive_last_activity.py date the site, so its output belongs to the same change."""
    files = street_data(base, edits, evidence)
    path = "data/sites_OH.csv"
    old, new = files[path]
    with tempfile.TemporaryDirectory() as folder:
        for shard in (T.ROOT / "data").glob("sites_*.csv"):
            shutil.copy(shard, folder)
        shard = Path(folder, "sites_OH.csv")
        shard.write_bytes(new)
        subprocess.run([sys.executable, "-B", T.ROOT / "scripts/derive_last_activity.py", "--data-dir", folder],
                       check=True, stdout=subprocess.DEVNULL)
        dated = shard.read_bytes()
    changed = {a.split(b",", 1)[0].decode() for a, b in zip(new.splitlines(), dated.splitlines(), strict=True) if a != b}
    require(changed <= {e["site_id"] for e in edits}, "an activity date moved on a site this batch does not fill")
    print(f"{len(changed)} of the filled sites gain an activity date")
    return files | {path: (old, dated)}


street_data, C.expected_data = C.expected_data, with_activity


def judge_rows(idx, frame, edits, evidence, witnesses, bands):
    occupied = {W.street_key(s["street_address"]) for s in idx.sites.values() if s["street_address"]}
    filled = {r["site_id"]: r for r in frame if r["result"] == "street_fill"}
    require(set(filled) == {e["site_id"] for e in edits}, "edits do not match the filled sites")
    for edit in edits:
        current = [witnesses[ref] for ref in filled[edit["site_id"]]["current_witness_refs"].split("|")]
        require(W.street_decision(current, occupied)[0] == "eligible", edit["site_id"] + ": raw filings disagree")
        idx.sites[edit["site_id"]]["street_address"] = edit["street_address"]
    want = {(s, "address") for s in filled} | {(s, "size_band") for s, r in filled.items() if r["band"]}
    require(sorted(want) == sorted((e["record_id"], e["claim_type"]) for e in evidence), "evidence rows do not match the edits")
    for e in evidence:
        row, size = filled[e["record_id"]], e["claim_type"] == "size_band"
        w = witnesses[row["band_ref" if size else "address_ref"]]
        band = row["band"] if size else ""
        require(not size or band == bands[w["ref"]], e["record_id"] + ": wrong band for the filed headcount")
        expected = W.evidence(w, W.safe_name(idx, idx.sites[e["record_id"]], w), e["record_id"], band)
        require(expected | {"evidence_id": e["evidence_id"]} == e, e["record_id"] + ": evidence differs from the raw row")
        require(W.G.judge(e, idx)[0] == "PASS", e["record_id"] + ": the binding gate does not pass this row")


def plants(base, frame, edits, evidence, witnesses, bands):
    """Each altered packet must be refused for the stated reason."""
    e, other = evidence[0], next(x for x in evidence if x["record_id"] != evidence[0]["record_id"])
    band = next(r for r in frame if r["band"])
    swap = {"10-49": "50-99"}.get(band["band"], "10-49")
    cases = (
        ("evidence differs", edits, [e | {"claim_detail": other["claim_detail"]}, *evidence[1:]], frame),
        ("does not pass|raw filings|evidence differs", [edits[0] | {"street_address": "1 Planted Road"}, *edits[1:]], evidence, frame),
        ("evidence rows do not match", edits, evidence[1:], frame),
        ("wrong band", edits, evidence, [r | {"band": swap} if r is band else r for r in frame]),
    )
    for reason, bad_edits, bad_evidence, bad_frame in cases:
        try:
            judge_rows(W.snapshot(base), bad_frame, bad_edits, bad_evidence, witnesses, bands)
        except SystemExit as stop:
            require(any(r in str(stop) for r in reason.split("|")), f"planted error refused for another reason: {stop}")
        else:
            raise SystemExit("a planted error passed: " + reason)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--base", required=True)
    ap.add_argument("--store", type=Path, default=T.STORE)
    ap.add_argument("--cache", type=Path, default=T.CACHE)
    mode = ap.add_mutually_exclusive_group()
    mode.add_argument("--packet-only", action="store_true")
    mode.add_argument("--apply", action="store_true")
    a = ap.parse_args()
    frame, edits, evidence, facts = (W.B.rd(T.HERE / name) for name in T.FILES)
    first = int(evidence[0]["evidence_id"][4:])
    require(first > max(int(r["evidence_id"][4:]) for r in W.G.rows(a.base, "evidence_*.csv")), "evidence ids are not new")
    hashing = ThreadPoolExecutor(1).submit(C.hashes, a.store, facts)
    for name, new, old in zip(T.FILES, T.build(W, a.base, a.store, a.cache, first), (frame, edits, evidence)):
        require([{k: str(v) for k, v in r.items()} for r in new] == old, name + " differs from a full rebuild")
    require([r["site_id"] for r in frame] == T.site_list(W.snapshot(a.base).sites.values()), "the site list is incomplete")
    require({f["ref"] for f in facts} == {f["ref"] for f in T.cited(frame, {f["ref"]: f for f in facts})}, "unused witness")
    witnesses, bands = replay(a.store, facts)
    hashed = hashing.result()
    named = {r["result"] for r in frame if W.HEADQUARTERS & set(r["current_witness_refs"].split("|"))}
    require("filing_names_a_headquarters" in named and "street_fill" not in named, f"a headquarters filing filled a plant's street: {named}")
    judge_rows(W.snapshot(a.base), frame, edits, evidence, witnesses, bands)
    idx = W.snapshot(a.base)
    occupied = {W.street_key(s["street_address"]) for s in idx.sites.values() if s["street_address"]}
    require(T.note_agrees("Street: 2103 Industrial Drive", "2103 Industrial Drive")
            and not T.note_agrees("Street: 2103 Industrial Drive", "222 N. Union Street")
            and not T.note_agrees("Street: 1222 Elm", "222 N. Union Street"), "a sister plant's street passed")
    twin = [dict(site_id=s, result=r, address_ref=a, current_witness_refs=a or "raw/2")
            for s, r, a in (("A", "street_fill", "raw/1"), ("B", "no_bindable_address_quote", ""))]
    require(T.shared_streets(twin, {"raw/1": "1 elm", "raw/2": "1 elm"}) == {"A"}
            and not T.shared_streets(twin, {"raw/1": "1 elm", "raw/2": "2 elm"}), "a street two sites claim passed")
    C.controls(idx, witnesses, occupied, next(r for r in frame if r["result"] == "street_fill"))
    plants(a.base, frame, edits, evidence, witnesses, bands)
    print(f"{len(frame)} sites, {len(edits)} streets, {sum(bool(e['employee_band_site']) for e in edits)} size bands, "
          f"{len(evidence)} evidence rows, {len(facts)} raw rows replayed, {hashed} input files hashed, 4 altered packets refused")
    C.data_gate(a.base, edits, evidence, a.apply, a.packet_only)


if __name__ == "__main__":
    main()
