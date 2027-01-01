#!/usr/bin/env python3
"""Build zero-token high-ROI enrichment queues from existing canonical data and Dec 24-25 packets.

Never modifies any file under data/. Writes outputs to --out-dir (default: build/enrichment-queues/,
which is git-ignored) or prints a live summary with --summary-only.

Produces four deterministic, immediately actionable queues:
  1. value_basis_ready_waiting.csv    (archive-kit COLS) + value_basis_ready_detail.csv
     + value_basis_multisite_review.csv:
       Dec 24-25 `replay=ready` (`in_atlas=yes`, `openai_reader=not sent`) claims that
       resolve `not_yet_checked` entries in data/value_basis.csv (org-level matches and
       single-active-site matches). Company-level quotes matching only a site-level row
       in an org with 2+ active sites are held back in value_basis_multisite_review.csv.
  2. prearchived_changes_waiting.csv  (archive-kit COLS) + prearchived_changes_detail.csv:
       Net-new (`in_atlas=no`) Dec 24-25 `replay=changes` claims whose URL ALREADY has a
       fresh (<670d) capture in data/archive_links.csv — ready for `capture.py --look-only`
       with zero Save Page Now keys!
  3. rest_ohio_frs_streets_queue.csv:
       Active tier A-C Rest-of-Ohio sites missing `street_address`, prioritized by direct
       site-level EPA FRS registry IDs, org-level FRS/TRI/UEI IDs, and held org website.
  4. liveness_staleness_queue.csv:
       Active tier A-C organizations ordered for staggered monthly 1/12 re-verification
       rotation (IDEA C-01: oldest `last_verified`, PIC-18 first, missing site activity).

Stdlib + repo canonical scripts only.
"""
import argparse
import csv
import datetime as dt
import io
import json
import re
import sys
import urllib.parse
from collections import Counter, defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import check_evidence_binding as ceb  # noqa: E402
import facts  # noqa: E402
from people_url import url_has_account  # noqa: E402
import regions  # noqa: E402

ARCHIVE_KIT_COLS = ("url", "quote", "record_id", "claim_type", "claim_detail", "page_sha256")
VB_DETAIL_COLS = list(ARCHIVE_KIT_COLS) + [
    "field", "term", "packet", "org_vb_match", "site_vb_matches",
    "active_site_count", "match_scope", "has_fresh_archive", "archive_captured_at", "archive_ref",
]
ARCHIVE_MARGIN_DAYS = 60  # matches tasks/archive-kit-2026-12-25/capture.py MARGIN
EMPTY = {"", "none_found", "unknown", "n/a"}

CLAIM_TYPE_BY_FIELD = {
    "processes": "activity",
    "materials": "activity",
    "markets_served": "activity",
    "certifications": "activity",
}

# SCHEMA R12: ISO / IATF / AS9100 certification quotes must name an edition or revision
CERT_EDITION = {
    "iso_9001": r"9001\s*[:\-–]\s*(19|20)\d\d",
    "iso_14001": r"14001\s*[:\-–]\s*(19|20)\d\d",
    "iso_13485": r"13485\s*[:\-–]\s*(19|20)\d\d",
    "iso_45001": r"45001\s*[:\-–]\s*(19|20)\d\d",
    "iso_17025": r"17025\s*[:\-–]\s*(19|20)\d\d",
    "iatf_16949": r"16949\s*[:\-–]\s*(19|20)\d\d",
    "as9100": r"9100\s*[:\-–,(]*\s*(rev(ision|\.)?\s*)?([A-D]\b|(19|20)\d\d)",
}

CONTACT_RE = re.compile(r"[\w.+-]+@[\w-]+\.\w|\(?\d{3}\)?[-. ]\d{3}[-. ]\d{4}")


def page_key(url: str):
    """Scheme/www/trailing-slash-insensitive key matching check_evidence_binding.same_page()."""
    try:
        u = ceb.capture_url(url)
        return u.hostname.removeprefix("www."), u.path.rstrip("/"), u.query
    except ValueError:
        return None


def archive_url_problem(url: str) -> str:
    """Same safety bar as tasks/archive-kit-2026-12-25/capture.py url_problem()."""
    try:
        u = ceb.capture_url(url)
        plain = urllib.parse.unquote(url)
        if u.query or "?" in url:
            return "query_string"
        if url_has_account(url):
            return "personal_account_url"
        if "@" in plain or "mailto:" in plain.lower():
            return "contains_at_or_mailto"
        if ceb.site_corpus.linkedin_url(url) or re.search(r"https?:/", u.path, re.I) or "." not in u.hostname:
            return "not_own_public_page"
    except ValueError:
        return "invalid_url"
    return ""


def load_fresh_archives(archive_links_path: Path, today: dt.date) -> dict[tuple, tuple[str, str]]:
    """Return {page_key: (newest_captured_at, archive_ref)} for captures inside 730-MARGIN days."""
    cutoff = (today - dt.timedelta(days=730 - ARCHIVE_MARGIN_DAYS)).strftime("%Y%m%d")
    until = (today + dt.timedelta(days=1)).strftime("%Y%m%d")
    best: dict[tuple, tuple[str, str, str]] = {}
    if not archive_links_path.is_file():
        return {}
    with archive_links_path.open(newline="", encoding="utf-8") as fh:
        for r in csv.DictReader(fh):
            ref = (r.get("archive_ref") or "").strip()
            m = ceb.ARCHIVE_RE.fullmatch(ref)
            if not m:
                continue
            ts, orig = m[1], m[3]
            if not (cutoff <= ts[:8] <= until):
                continue
            pk = page_key(orig)
            if pk is None:
                continue
            day = f"{ts[:4]}-{ts[4:6]}-{ts[6:8]}"
            prev = best.get(pk)
            if prev is None or ts > prev[0]:
                best[pk] = (ts, day, ref)
    return {pk: (day, ref) for pk, (_, day, ref) in best.items()}


def load_orgs_and_sites(data_dir: Path):
    facts.require_filled(data_dir)
    orgs, sites = {}, {}
    sites_by_org = defaultdict(list)
    for p in sorted(data_dir.glob("organizations_*.csv")):
        with p.open(newline="", encoding="utf-8") as fh:
            for r in csv.DictReader(fh):
                r["_shard"] = p.name
                orgs[r["org_id"]] = r
    for p in sorted(data_dir.glob("sites_*.csv")):
        with p.open(newline="", encoding="utf-8") as fh:
            for r in csv.DictReader(fh):
                r["_shard"] = p.name
                sites[r["site_id"]] = r
                sites_by_org[r["org_id"]].append(r)
    return orgs, sites, sites_by_org


def load_dec24_claims(tasks_dir: Path) -> tuple[list[dict], set[str]]:
    claims = []
    wrong_orgs = set()
    for folder in ("company-websites-2026-12-24", "company-websites-round-two-2026-12-25"):
        d = tasks_dir / folder
        cpath = d / "claims.csv"
        if cpath.is_file():
            with cpath.open(newline="", encoding="utf-8") as fh:
                for r in csv.DictReader(fh):
                    r["_packet"] = folder
                    claims.append(r)
        wpath = d / "wrong_records.csv"
        if wpath.is_file():
            with wpath.open(newline="", encoding="utf-8") as fh:
                for r in csv.DictReader(fh):
                    if (r.get("org_id") or "").strip():
                        wrong_orgs.add(r["org_id"].strip())
    return claims, wrong_orgs


def cert_quote_problem(term: str, quote: str) -> str:
    if term in ("ul_recognized", "nsf_certified_products"):
        return "product_approval_not_company_cert"
    if term == "fda_registered" and re.search(r"510\s*\(?k", quote, re.I):
        return "fda_510k_product_not_registration"
    if term in CERT_EDITION and not re.search(CERT_EDITION[term], quote, re.I):
        return "cert_missing_edition_r12"
    return ""


def build_all_queues(repo_root: Path = ROOT, today: dt.date | None = None) -> dict:
    today = today or dt.date.today()
    data_dir = repo_root / "data"
    tasks_dir = repo_root / "tasks"
    pic18 = set(regions.PIC18)

    orgs, sites, sites_by_org = load_orgs_and_sites(data_dir)
    fresh_archives = load_fresh_archives(data_dir / "archive_links.csv", today)
    claims, wrong_orgs = load_dec24_claims(tasks_dir)

    # Load value_basis not_yet_checked index
    vb_org_nyc = set()  # (org_id, field, value)
    vb_site_nyc_by_org = defaultdict(set)  # (org_id, field, value) -> {site_id, ...}
    vb_total_nyc = 0
    vb_path = data_dir / "value_basis.csv"
    if vb_path.is_file():
        with vb_path.open(newline="", encoding="utf-8") as fh:
            for r in csv.DictReader(fh):
                if (r.get("basis") or "").strip() != "not_yet_checked":
                    continue
                vb_total_nyc += 1
                tbl = r["record_table"].strip()
                rid = r["record_id"].strip()
                fld = r["field"].strip()
                val = r["value"].strip()
                if tbl == "organizations":
                    vb_org_nyc.add((rid, fld, val))
                elif tbl == "sites" and rid in sites:
                    vb_site_nyc_by_org[(sites[rid]["org_id"], fld, val)].add(rid)

    # Queue 1 & Queue 2 from Dec 24-25 claims
    active_site_counts = {
        oid: sum(1 for s in sites_by_org.get(oid, []) if s.get("operating_status") == "active")
        for oid in orgs
    }
    vb_ready_detail = []
    vb_ready_waiting = []
    vb_multisite_review = []
    vb_seen = set()

    prearch_detail = []
    prearch_waiting = []
    prearch_seen = set()

    for r in claims:
        if (r.get("openai_reader") or "").strip() != "not sent":
            continue
        if (r.get("scope") or "").strip() != "company" or (r.get("plant_city") or "").strip():
            continue
        oid = (r.get("org_id") or "").strip()
        org = orgs.get(oid)
        if not org or org.get("status") != "active" or oid in wrong_orgs:
            continue
        field = (r.get("field") or "").strip()
        term = (r.get("term") or "").strip()
        if field not in CLAIM_TYPE_BY_FIELD or not term:
            continue
        url = (r.get("url") or "").strip().split("#")[0]
        quote = ceb.norm_space(r.get("quote") or "")
        if len(quote) < 20 or CONTACT_RE.search(quote) or archive_url_problem(url):
            continue
        org_web = (org.get("website") or "").strip()
        if not org_web or org_web.lower() in EMPTY:
            continue
        try:
            if not ceb.own_domain(ceb.host_path(url, preserve_path=True), ceb.host_path(org_web, preserve_path=True)):
                continue
        except ValueError:
            continue
        if field == "certifications" and cert_quote_problem(term, quote):
            continue

        pk = page_key(url)
        arch = fresh_archives.get(pk) if pk else None
        replay = (r.get("replay") or "").strip()
        in_atlas = (r.get("in_atlas") or "").strip()
        claim_detail = f"{field}={term}; quote: {quote}"
        wait_row = {
            "url": url,
            "quote": quote,
            "record_id": oid,
            "claim_type": CLAIM_TYPE_BY_FIELD[field],
            "claim_detail": claim_detail,
            "page_sha256": (r.get("page_sha256") or "").strip(),
        }

        # Queue 1: replay=ready & in_atlas=yes that matches not_yet_checked in value_basis.csv.
        # Hold back company-scope quotes that match only a site-level row in multi-site orgs.
        if replay == "ready" and in_atlas == "yes" and field in ("processes", "markets_served"):
            org_hit = (oid, field, term) in vb_org_nyc
            site_hits = sorted(vb_site_nyc_by_org.get((oid, field, term), ()))
            if org_hit or site_hits:
                k = (oid, field, term, url)
                if k not in vb_seen:
                    vb_seen.add(k)
                    active_count = active_site_counts.get(oid, 0)
                    if org_hit:
                        match_scope = "org"
                    elif active_count >= 2:
                        match_scope = "multisite_site_only"
                    elif active_count == 1:
                        match_scope = "single_site"
                    else:
                        match_scope = "no_active_site"
                    detail_row = {
                        **wait_row,
                        "field": field,
                        "term": term,
                        "packet": r["_packet"],
                        "org_vb_match": "yes" if org_hit else "no",
                        "site_vb_matches": ";".join(site_hits),
                        "active_site_count": str(active_count),
                        "match_scope": match_scope,
                        "has_fresh_archive": "yes" if arch else "no",
                        "archive_captured_at": arch[0] if arch else "",
                        "archive_ref": arch[1] if arch else "",
                    }
                    if not org_hit and active_count >= 2:
                        vb_multisite_review.append(detail_row)
                    else:
                        vb_ready_waiting.append(wait_row)
                        vb_ready_detail.append(detail_row)

        # Queue 2: net-new (in_atlas=no) & replay=changes whose URL is ALREADY freshly archived!
        if replay == "changes" and in_atlas == "no" and arch is not None:
            if (org.get(field) or "").strip().lower() in EMPTY:
                k = (oid, field, term, url)
                if k not in prearch_seen:
                    prearch_seen.add(k)
                    prearch_waiting.append(wait_row)
                    prearch_detail.append({
                        **wait_row,
                        "field": field,
                        "term": term,
                        "packet": r["_packet"],
                        "archive_captured_at": arch[0],
                        "archive_ref": arch[1],
                    })

    vb_ready_waiting.sort(key=lambda r: (r["record_id"], r["claim_detail"], r["url"]))
    vb_ready_detail.sort(key=lambda r: (r["has_fresh_archive"] != "yes", r["record_id"], r["field"], r["term"]))
    vb_multisite_review.sort(key=lambda r: (r["has_fresh_archive"] != "yes", r["record_id"], r["field"], r["term"]))
    prearch_waiting.sort(key=lambda r: (r["record_id"], r["claim_detail"], r["url"]))
    prearch_detail.sort(key=lambda r: (r["record_id"], r["field"], r["term"]))

    # Queue 3: Rest-of-Ohio active tier A-C sites missing street_address joined with registry_links
    site_regs = defaultdict(lambda: defaultdict(list))
    org_regs = defaultdict(lambda: defaultdict(list))
    reg_path = data_dir / "registry_links.csv"
    if reg_path.is_file():
        with reg_path.open(newline="", encoding="utf-8") as fh:
            for r in csv.DictReader(fh):
                reg = (r.get("registry") or "").strip()
                rid = (r.get("registry_id") or "").strip()
                sid = (r.get("site_id") or "").strip()
                oid = (r.get("org_id") or "").strip()
                if sid:
                    site_regs[sid][reg].append(rid)
                elif oid:
                    org_regs[oid][reg].append(rid)

    rest_oh_streets = []
    for sid, s in sorted(sites.items()):
        if s.get("operating_status") != "active" or s.get("verification_tier") not in ("A", "B", "C"):
            continue
        if s.get("state") != "OH" or s.get("county") in pic18:
            continue
        if (s.get("street_address") or "").strip().lower() not in EMPTY:
            continue
        oid = s["org_id"]
        org = orgs.get(oid) or {}
        web = (org.get("website") or "").strip()
        has_web = bool(web and web.lower() not in EMPTY and web.startswith(("http://", "https://")))
        s_frs = sorted(set(site_regs[sid].get("FRS", [])))
        o_frs = sorted(set(org_regs[oid].get("FRS", [])))
        o_tri = sorted(set(org_regs[oid].get("TRI_TRIFID", [])))
        o_uei = sorted(set(org_regs[oid].get("UEI", [])))
        if s_frs:
            route = "1_site_frs_direct"
        elif o_frs or o_tri or o_uei:
            route = "2_org_registry_lead"
        elif has_web:
            route = "3_org_website_only"
        else:
            route = "4_external_discovery"
        rest_oh_streets.append({
            "route": route,
            "site_id": sid,
            "org_id": oid,
            "site_name": s.get("site_name", ""),
            "legal_name": org.get("legal_name", ""),
            "city": s.get("city", ""),
            "county": s.get("county", ""),
            "zip": s.get("zip", ""),
            "verification_tier": s.get("verification_tier", ""),
            "site_frs_ids": ";".join(s_frs),
            "org_frs_ids": ";".join(o_frs[:5]),
            "org_tri_ids": ";".join(o_tri[:5]),
            "org_uei_ids": ";".join(o_uei[:3]),
            "org_website": web if has_web else "",
        })
    rest_oh_streets.sort(key=lambda r: (r["route"], r["verification_tier"], r["county"], r["site_id"]))

    # Queue 4: Liveness & staleness rotation (active tier A-C organizations, IDEA C-01)
    tier_rank = {"A": 0, "B": 1, "C": 2}
    staleness = []
    for oid, o in orgs.items():
        if o.get("status") != "active" or o.get("verification_tier") not in ("A", "B", "C"):
            continue
        my_sites = [s for s in sites_by_org.get(oid, []) if s.get("operating_status") == "active"]
        in_pic18 = any(s.get("state") == "OH" and s.get("county") in pic18 for s in my_sites)
        in_oh = in_pic18 or o.get("hq_state") == "OH" or any(s.get("state") == "OH" for s in my_sites)
        geo = "1_PIC18" if in_pic18 else ("2_REST_OH" if in_oh else "3_NON_OH")
        latest_act = max(((s.get("last_activity_date") or "").strip() for s in my_sites), default="")
        web = (o.get("website") or "").strip()
        has_web = web.startswith(("http://", "https://"))
        staleness.append({
            "geo_priority": geo,
            "last_verified": (o.get("last_verified") or "").strip() or "0000-00-00",
            "latest_site_activity": latest_act,
            "verification_tier": o.get("verification_tier", ""),
            "org_id": oid,
            "legal_name": o.get("legal_name", ""),
            "hq_state": o.get("hq_state", ""),
            "active_sites": str(len(my_sites)),
            "website": web if has_web else "",
        })
    staleness.sort(key=lambda r: (
        r["geo_priority"],
        r["last_verified"],
        0 if not r["latest_site_activity"] else 1,
        tier_rank.get(r["verification_tier"], 9),
        r["org_id"],
    ))
    if staleness:
        # Contiguous 1/12th blocks so Month 1 gets PIC-18 and oldest last_verified first.
        n_orgs = len(staleness)
        for idx, r in enumerate(staleness, 1):
            r["rotation_month"] = str(((idx - 1) * 12 // n_orgs) + 1)

    route_counts = Counter(r["route"] for r in rest_oh_streets)
    summary = {
        "as_of": today.isoformat(),
        "value_basis_not_yet_checked_total": vb_total_nyc,
        "value_basis_ready_claims": len(vb_ready_detail),
        "value_basis_ready_unique_urls": len({r["url"] for r in vb_ready_detail}),
        "value_basis_ready_with_fresh_archive": sum(1 for r in vb_ready_detail if r["has_fresh_archive"] == "yes"),
        "value_basis_ready_org_matches": sum(1 for r in vb_ready_detail if r["match_scope"] == "org"),
        "value_basis_ready_single_site_matches": sum(1 for r in vb_ready_detail if r["match_scope"] == "single_site"),
        "value_basis_multisite_review_claims": len(vb_multisite_review),
        "value_basis_multisite_review_unique_orgs": len({r["record_id"] for r in vb_multisite_review}),
        "value_basis_multisite_review_unique_urls": len({r["url"] for r in vb_multisite_review}),
        "value_basis_multisite_review_with_fresh_archive": sum(
            1 for r in vb_multisite_review if r["has_fresh_archive"] == "yes"
        ),
        "prearchived_changes_claims": len(prearch_detail),
        "prearchived_changes_unique_urls": len({r["url"] for r in prearch_detail}),
        "prearchived_changes_by_field": dict(Counter(r["field"] for r in prearch_detail)),
        "rest_ohio_blank_streets_total": len(rest_oh_streets),
        "rest_ohio_blank_streets_by_route": dict(sorted(route_counts.items())),
        "liveness_rotation_active_abc_orgs": len(staleness),
        "liveness_rotation_month1_slice": sum(1 for r in staleness if r["rotation_month"] == "1"),
    }
    return {
        "value_basis_ready_waiting": vb_ready_waiting,
        "value_basis_ready_detail": vb_ready_detail,
        "value_basis_multisite_review": vb_multisite_review,
        "prearchived_changes_waiting": prearch_waiting,
        "prearchived_changes_detail": prearch_detail,
        "rest_ohio_frs_streets_queue": rest_oh_streets,
        "liveness_staleness_queue": staleness,
        "summary": summary,
    }


def write_csv(path: Path, rows: list[dict], fieldnames: tuple[str, ...] | list[str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    buf = io.StringIO()
    w = csv.DictWriter(buf, fieldnames=fieldnames, lineterminator="\n", extrasaction="ignore")
    w.writeheader()
    w.writerows(rows)
    path.write_bytes(buf.getvalue().encode("utf-8"))


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Build zero-token high-ROI enrichment queues from repo data.")
    ap.add_argument("--repo-root", type=Path, default=ROOT)
    ap.add_argument("--out-dir", type=Path, default=ROOT / "build" / "enrichment-queues")
    ap.add_argument("--as-of", default="", help="YYYY-MM-DD override for archive freshness cutoff.")
    ap.add_argument("--summary-only", action="store_true", help="Print JSON summary without writing files.")
    args = ap.parse_args(argv)

    today = dt.date.fromisoformat(args.as_of) if args.as_of else dt.date.today()
    res = build_all_queues(args.repo_root.resolve(), today=today)
    if args.summary_only:
        print(json.dumps(res["summary"], indent=2))
        return 0

    out = args.out_dir.resolve()
    out.mkdir(parents=True, exist_ok=True)
    write_csv(out / "value_basis_ready_waiting.csv", res["value_basis_ready_waiting"], ARCHIVE_KIT_COLS)
    write_csv(out / "value_basis_ready_detail.csv", res["value_basis_ready_detail"], VB_DETAIL_COLS)
    write_csv(out / "value_basis_multisite_review.csv", res["value_basis_multisite_review"], VB_DETAIL_COLS)
    write_csv(out / "prearchived_changes_waiting.csv", res["prearchived_changes_waiting"], ARCHIVE_KIT_COLS)
    write_csv(out / "prearchived_changes_detail.csv", res["prearchived_changes_detail"],
              list(ARCHIVE_KIT_COLS) + ["field", "term", "packet", "archive_captured_at", "archive_ref"])
    write_csv(out / "rest_ohio_frs_streets_queue.csv", res["rest_ohio_frs_streets_queue"],
              ["route", "site_id", "org_id", "site_name", "legal_name", "city", "county", "zip",
               "verification_tier", "site_frs_ids", "org_frs_ids", "org_tri_ids", "org_uei_ids", "org_website"])
    write_csv(out / "liveness_staleness_queue.csv", res["liveness_staleness_queue"],
              ["rotation_month", "geo_priority", "last_verified", "latest_site_activity",
               "verification_tier", "org_id", "legal_name", "hq_state", "active_sites", "website"])
    (out / "SUMMARY.json").write_text(json.dumps(res["summary"], indent=2) + "\n", encoding="utf-8")

    print(json.dumps(res["summary"], indent=2))
    print(f"\nWrote queues to {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
