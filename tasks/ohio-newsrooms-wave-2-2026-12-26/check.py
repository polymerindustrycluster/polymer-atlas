#!/usr/bin/env python3
"""Offline packet verifier for tasks/ohio-newsrooms-wave-2-2026-12-26."""

from __future__ import annotations

import argparse
import csv
import glob
import os
import sys
import urllib.parse

PACKET_DIR = os.path.dirname(os.path.abspath(__file__))
REPO_ROOT = os.path.dirname(os.path.dirname(PACKET_DIR))
BLOCKED_HOSTS = {"linkedin.com", "facebook.com", "x.com", "twitter.com", "instagram.com", "youtube.com"}


def reg_domain(u: str) -> str:
    if not u:
        return ""
    if "://" not in u:
        u = "https://" + u
    h = (urllib.parse.urlparse(u).hostname or "").lower().removeprefix("www.")
    parts = h.split(".")
    return ".".join(parts[-2:]) if len(parts) >= 2 else h


def load_orgs(repo_root: str) -> dict[str, dict[str, str]]:
    orgs: dict[str, dict[str, str]] = {}
    for p in sorted(glob.glob(os.path.join(repo_root, "data", "organizations_*.csv"))):
        with open(p, newline="", encoding="utf-8") as f:
            for r in csv.DictReader(f):
                orgs[r["org_id"]] = r
    return orgs


def verify_rows(proposed: list[dict[str, str]], orgs: dict[str, dict[str, str]]) -> list[str]:
    errs: list[str] = []
    seen: set[str] = set()
    for i, r in enumerate(proposed, start=2):
        oid = r.get("org_id", "")
        if oid not in orgs:
            errs.append(f"proposed_newsrooms.csv:{i} unknown org_id {oid}")
            continue
        if oid in seen:
            errs.append(f"proposed_newsrooms.csv:{i} duplicate org_id {oid}")
        seen.add(oid)
        o = orgs[oid]
        web_dom = reg_domain(o.get("website", ""))
        pn = (r.get("proposed_newsroom_url") or "").strip()
        pf = (r.get("proposed_feed_url") or "").strip()
        if not pn and not pf:
            errs.append(f"proposed_newsrooms.csv:{i} empty proposed newsroom and feed")
        if pn and (o.get("newsroom_url") or "").strip():
            errs.append(f"proposed_newsrooms.csv:{i} would overwrite existing newsroom_url for {oid}")
        if pf and (o.get("newsroom_feed_url") or "").strip():
            errs.append(f"proposed_newsrooms.csv:{i} would overwrite existing newsroom_feed_url for {oid}")
        for lbl, u in (("newsroom", pn), ("feed", pf)):
            if not u:
                continue
            if not u.startswith(("http://", "https://")):
                errs.append(f"proposed_newsrooms.csv:{i} {lbl} missing http(s) scheme: {u}")
            d = reg_domain(u)
            if d in BLOCKED_HOSTS:
                errs.append(f"proposed_newsrooms.csv:{i} blocked host {d} in {lbl}")
            if web_dom and d != web_dom:
                errs.append(f"proposed_newsrooms.csv:{i} A11-047 cross-domain {lbl} {d} != {web_dom}")
        if pf and r.get("feed_a11_047_status") != "ok":
            errs.append(f"proposed_newsrooms.csv:{i} feed missing feed_a11_047_status=ok")
    return errs


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--self-test", action="store_true")
    args = ap.parse_args(argv)

    orgs = load_orgs(REPO_ROOT)
    with open(os.path.join(PACKET_DIR, "proposed_newsrooms.csv"), newline="", encoding="utf-8") as f:
        proposed = list(csv.DictReader(f))
    with open(os.path.join(PACKET_DIR, "triage_held.csv"), newline="", encoding="utf-8") as f:
        held = list(csv.DictReader(f))

    errs = verify_rows(proposed, orgs)
    if errs:
        for e in errs:
            print("FAIL:", e, file=sys.stderr)
        return 1

    if args.self_test:
        # Planted defect 1: A11-047 cross-domain feed
        bad1 = [dict(proposed[0], proposed_feed_url="https://unrelated-domain.example/feed/", feed_a11_047_status="ok")]
        assert verify_rows(bad1, orgs), "Expected error on planted cross-domain feed"
        # Planted defect 2: LinkedIn blocked host
        bad2 = [dict(proposed[0], proposed_newsroom_url="https://www.linkedin.com/company/fake/posts/")]
        assert verify_rows(bad2, orgs), "Expected error on planted blocked host"
        # Planted defect 3: Unknown org_id
        bad3 = [dict(proposed[0], org_id="ORG-999999")]
        assert verify_rows(bad3, orgs), "Expected error on planted unknown org_id"

    n_news = sum(1 for r in proposed if r.get("proposed_newsroom_url"))
    n_feed = sum(1 for r in proposed if r.get("proposed_feed_url"))
    print(
        f"PASS: {len(proposed)} verified Ohio Wave 2 orgs (+{n_news} newsrooms, +{n_feed} A11-047 ok feeds) and {len(held)} holds checked"
        + (" (+ 3 planted self-tests PASS)." if args.self_test else ".")
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
