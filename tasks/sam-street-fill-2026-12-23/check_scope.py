#!/usr/bin/env python3
"""Show that sam_only leaves out one street, SITE-000720, and that a street SAM.gov supplies cannot be lost without notice."""
import argparse
import copy
from pathlib import Path

import build as B


def require(ok, why):
    if not ok:
        raise SystemExit(why)


def fills(rows):
    return {r["site_id"]: r["address_ref"] for r in rows if r["result"] == "street_fill"}


def judge(merged, scope):
    """The streets before and after `scope`, which may leave out OTHER_SOURCE and nothing else."""
    rows = copy.deepcopy(merged)
    scope(rows)
    before, after = fills(merged), fills(rows)
    lost = before.keys() - after.keys()
    require(not any("/sam/" in before[s] for s in lost), "a SAM.gov street was lost")
    require(lost == B.OTHER_SOURCE, f"left out {sorted(lost)}, not {sorted(B.OTHER_SOURCE)}")
    require(all("/sam/" in ref for ref in after.values()), "a street from another source was kept")
    return before, after


def plants(merged):
    """Each altered scope or row must be refused for the stated reason."""
    sid = next(s for s, ref in fills(merged).items() if "/sam/" in ref)
    osha = next(ref for ref in fills(merged).values() if "/osha/" in ref)

    def losing(rows):
        B.sam_only(rows)
        next(r for r in rows if r["site_id"] == sid)["result"] = "planted"

    relabelled = [r | {"address_ref": osha} if r["site_id"] == sid else r for r in merged]
    cases = {"a SAM.gov street was lost": (merged, losing),
             "not listed in OTHER_SOURCE": (relabelled, B.sam_only),
             "left out []": (merged, lambda rows: None)}
    for reason, case in cases.items():
        try:
            judge(*case)
        except (AssertionError, SystemExit) as stop:
            require(reason in str(stop), f"planted error refused for another reason: {stop}")
        else:
            raise SystemExit("a planted error passed: " + reason)
    sam = next(ref for ref in fills(merged).values() if "/sam/" in ref)
    from_sam = [r | {"address_ref": sam} if r["site_id"] in B.OTHER_SOURCE else dict(r) for r in merged]
    B.sam_only(from_sam)
    require(B.OTHER_SOURCE <= fills(from_sam).keys(), "the filter works by site name, not by source")
    return len(cases)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--base", required=True)
    ap.add_argument("--store", type=Path, default=B.T.STORE)
    ap.add_argument("--cache", type=Path, default=B.T.CACHE)
    a = ap.parse_args()
    merged, scope = [], B.sam_only

    def watched(rows):
        merged.extend(copy.deepcopy(rows))
        scope(rows)

    B.sam_only = watched
    n = B.load()
    rows, edits, evidence = B.build(n, a.base, a.store, a.cache, 1)
    B.sam_only = scope
    before, after = judge(merged, scope)
    require({r["site_id"] for r in rows} == after.keys(), "a SAM.gov street left the frame without a decision")
    packet = fills(n.B.rd(B.HERE / "frame.csv"))
    require(fills(rows) == packet and {e["site_id"] for e in edits} == packet.keys(), "the packet's streets differ from this rebuild")
    require(all(e["source_ref"].startswith("SAM.gov public extract ") for e in evidence), "an evidence row quotes another source")
    refused = plants(merged)
    print(f"{len(merged)} sites, {len(before)} streets before the filter, {len(after)} after it, {len(packet)} kept by this batch's two rules")
    for sid in sorted(before.keys() - after.keys()):
        print(f"left out: {sid}, {before[sid]}")
    print(f"{refused} planted errors refused; the filter goes by source")


if __name__ == "__main__":
    main()
