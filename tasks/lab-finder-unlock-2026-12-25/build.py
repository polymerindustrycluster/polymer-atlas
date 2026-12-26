#!/usr/bin/env python3
"""Build the deterministic Lab Finder unlock review packet from tasks/testing-labs-2026-12-25/.

Produces five review-ready artifacts (zero data/ edits):
  1. missing_org_labs.csv       — all missing-org labs with confirmed offers, dedupe-checked
                                  against all Atlas shards via scripts/atlas.py dedupe()
  2. missing_methods_triage.csv — all distinct normalized missing standard codes across
                                  confirmed coded offers, ranked by lab/offer unlock value
  3. not_stated_rule2_queue.csv — confirmed method-matched not_stated offers on existing
                                  Atlas hosts that mechanically pass V-71 own_page/url rules
  4. not_stated_held.csv        — method-matched not_stated offers held (blank Atlas website,
                                  already landed, or weak/stale evidence flag)
  5. blank_website_hosts.csv    — existing Atlas hosts whose blank website blocks V-71
                                  on confirmed offers

Stdlib + repo canonical scripts (atlas.py, lab_finder.py) only.
"""
import csv
import io
import json
import os
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
if str(ROOT / "scripts") not in sys.path:
    sys.path.insert(0, str(ROOT / "scripts"))

import atlas  # noqa: E402
import lab_finder  # noqa: E402

SRC_DIR = ROOT / "tasks" / "testing-labs-2026-12-25"

# Labs explicitly called out in tasks/testing-labs-2026-12-25/README.md ("Weakest evidence")
WEAK_EVIDENCE_LABS = {
    "LAB-008": "few details (TUV Rheinland)",
    "LAB-009": "undated Google Sites pages (Associated Polymer Labs)",
    "LAB-017": "2017 list 'periodically has used' + expired ANAB cert (Aspen Research)",
    "LAB-025": "names partners as testers (Endurica)",
    "LAB-027": "sold indoor tire testing to Smithers (Standards Testing Laboratories)",
    "LAB-036": "IL/FL address conflict (AM Testing)",
    "LAB-073": "2019 flyer (GTI Energy)",
    "LAB-085": "pages from 2013 (Eden Research)",
    "LAB-087": "few details (Calspan)",
    "LAB-091": "pages from 2014 / unknown site status (PolyInsight)",
}

# Material specifications / classification systems (not test methods) to flag in method triage
KNOWN_SPEC_CODES = {
    "ASTM D2000", "ASTM D4000", "ASTM D4101", "ASTM D4976", "ASTM D5927",
    "ASTM D6400", "ASTM D6868", "ASTM D7408", "ISO 1043",
}
SPEC_NAME_RE = re.compile(r"\b(?:specification|classification\s+system|nomenclature|terminology|guide\s+for)\b", re.I)


def norm_code(code: str) -> str:
    s = re.sub(r"\s+", " ", (code or "").strip()).upper()
    s = re.sub(r"\b(ASTM|ISO|UL|SAE|IEC|DIN|EN|JIS|TAPPI|MIL|AATCC|NFPA|FMVSS)\s+([A-Z])\s+(\d)", r"\1 \2\3", s)
    return s


def code_family(code: str) -> str:
    m = re.match(r"^([A-Z]+)\b", code)
    if not m:
        return "OTHER"
    tok = m.group(1)
    if tok in ("ASTM", "ISO", "UL", "SAE", "IEC", "DIN", "EN", "JIS", "TAPPI", "MIL", "AATCC", "NFPA", "FMVSS", "USP", "FDA", "EPA"):
        return tok
    return "OTHER"


def norm_text(s: str) -> str:
    return re.sub(r"\s+", " ", (s or "").strip()).lower()


def write_csv(path: Path, rows: list[dict], cols: list[str]) -> None:
    buf = io.StringIO()
    w = csv.DictWriter(buf, fieldnames=cols, lineterminator="\n", extrasaction="ignore")
    w.writeheader()
    w.writerows(rows)
    path.write_bytes(buf.getvalue().encode("utf-8"))


def build_tables(repo_root: Path = ROOT, src_dir: Path = SRC_DIR) -> dict:
    data_dir = repo_root / "data"
    tables = atlas.load_tables(str(data_dir))

    # Load host websites across organizations_* and ecosystem.csv
    host_website: dict[str, str] = {}
    host_name: dict[str, str] = {}
    host_table: dict[str, str] = {}
    for p in sorted(data_dir.glob("organizations_*.csv")):
        with p.open(newline="", encoding="utf-8") as fh:
            for r in csv.DictReader(fh):
                host_website[r["org_id"]] = (r.get("website") or "").strip()
                host_name[r["org_id"]] = (r.get("legal_name") or "").strip()
                host_table[r["org_id"]] = p.name
    with (data_dir / "ecosystem.csv").open(newline="", encoding="utf-8") as fh:
        for r in csv.DictReader(fh):
            host_website[r["org_id"]] = (r.get("website") or "").strip()
            host_name[r["org_id"]] = (r.get("name") or r.get("legal_name") or "").strip()
            host_table[r["org_id"]] = "ecosystem.csv"

    # Load existing test_methods and live lab_test_offerings
    with (data_dir / "test_methods.csv").open(newline="", encoding="utf-8") as fh:
        valid_methods = {r["method_id"].strip() for r in csv.DictReader(fh)}
    live_offer_keys = set()
    live_host_method = set()
    with (data_dir / "lab_test_offerings.csv").open(newline="", encoding="utf-8") as fh:
        for r in csv.DictReader(fh):
            if not (r.get("withdrawn_date") or "").strip():
                live_host_method.add((r["host_org_id"].strip(), r["method_id"].strip()))
                live_offer_keys.add((
                    r["method_id"].strip(), r["host_org_id"].strip(), r["site_id"].strip(),
                    r["program_id"].strip(), r["equipment_id"].strip(),
                    norm_text(r.get("material", "")), norm_text(r.get("restrictions", "")),
                ))

    with (src_dir / "labs.csv").open(newline="", encoding="utf-8") as fh:
        labs_by_id = {r["lab"].strip(): r for r in csv.DictReader(fh)}
    with (src_dir / "offers.csv").open(newline="", encoding="utf-8") as fh:
        all_offers = list(csv.DictReader(fh))

    confirmed_offers = [
        o for o in all_offers
        if (o.get("kind") or "").strip() == "offer" and (o.get("openai_reader") or "").strip() == "confirmed"
    ]

    # 1. Missing-org labs with confirmed offers (dedupe-checked across all shards!)
    lab_stats: dict[str, dict] = defaultdict(lambda: {
        "total": 0, "matched": 0, "ffs_matched": 0, "ffs_total": 0, "not_stated_matched": 0,
        "sample_urls": set(),
    })
    for o in confirmed_offers:
        lid = o["lab"].strip()
        st = lab_stats[lid]
        st["total"] += 1
        am = (o.get("atlas_method") or "").strip()
        mode = (o.get("access_mode") or "").strip()
        if mode == "fee_for_service":
            st["ffs_total"] += 1
        if am and am in valid_methods:
            st["matched"] += 1
            if mode == "fee_for_service":
                st["ffs_matched"] += 1
            elif mode == "not_stated":
                st["not_stated_matched"] += 1
        if (o.get("url") or "").strip():
            st["sample_urls"].add(o["url"].strip())

    missing_org_rows = []
    for lid, lab in sorted(labs_by_id.items()):
        if (lab.get("org_id") or "").strip():
            continue
        st = lab_stats.get(lid)
        if not st or st["total"] == 0:
            continue
        web = (lab.get("website") or "").strip()
        name = (lab.get("name") or "").strip()
        street = (lab.get("street") or "").strip()
        city = (lab.get("city") or "").strip()
        state = (lab.get("state") or "").strip()
        kind = (lab.get("kind") or "").strip()

        dedupe_res = atlas.dedupe(tables, domain=web or None, name=name or None,
                                  street=street or None, city=city or None, state=state or None)
        # Summarize hits across all 5 AGENTS.md §3 steps (flagging shared Google Sites host collision)
        hit_labels = []
        for st_obj in dedupe_res.get("steps", []):
            step = st_obj.get("step", "")
            for h in st_obj.get("hits", []):
                rid = h.get("id") or h.get("org_id") or h.get("site_id") or ""
                hname = h.get("name") or h.get("legal_name") or h.get("site_name") or ""
                if "sites.google.com" in web and step == 1:
                    hit_labels.append(f"SHARED_HOST_IGNORE:{rid}({hname})")
                else:
                    hit_labels.append(f"step{step}:{rid}({hname})")

        real_hits = [x for x in hit_labels if not x.startswith("SHARED_HOST_IGNORE:")]
        dedupe_status = "CHECK_NEAR_MATCH" if real_hits else "CLEAR_CREATE"

        if kind in ("university", "federal_lab"):
            target_table = "ecosystem"
            target_shard = "ecosystem.csv"
            proposed_ring = "5"
        else:
            target_table = "organizations"
            if state:
                tag, st_ok, _ = atlas.shard_of("organizations", state, "US")
                target_shard = f"organizations_{tag}.csv" if st_ok == "ok" else f"CHECK_SHARD:{tag}"
            else:
                target_shard = "NEEDS_HQ_STATE"
            proposed_ring = "3"

        weak = WEAK_EVIDENCE_LABS.get(lid, "")
        priority = "1_HIGH_FFS" if (st["ffs_matched"] > 0 and not weak) else (
            "2_METHOD_MATCHED" if (st["matched"] > 0 and not weak) else (
                "3_WEAK_REVIEW_FIRST" if weak else "4_UNMAPPED_ONLY"
            )
        )
        missing_org_rows.append({
            "priority": priority,
            "lab": lid,
            "name": name,
            "kind": kind,
            "website": web,
            "street": street,
            "city": city,
            "state": state,
            "target_table": target_table,
            "target_shard": target_shard,
            "proposed_ring": proposed_ring,
            "matched_offers": str(st["matched"]),
            "ffs_matched_offers": str(st["ffs_matched"]),
            "not_stated_matched_offers": str(st["not_stated_matched"]),
            "total_confirmed_offers": str(st["total"]),
            "dedupe_status": dedupe_status,
            "dedupe_hits": "; ".join(hit_labels[:5]),
            "weak_evidence_flag": weak,
            "unique_offer_urls": str(len(st["sample_urls"])),
        })
    missing_org_rows.sort(key=lambda r: (
        r["priority"], -int(r["matched_offers"]), -int(r["total_confirmed_offers"]), r["lab"]
    ))

    # 2. Missing test_methods triage (coded offers where atlas_method is empty)
    code_groups = defaultdict(lambda: {
        "existing_org_offers": 0, "missing_org_offers": 0, "ffs_offers": 0,
        "labs": set(), "raw_codes": Counter(), "names": Counter(),
    })
    for o in confirmed_offers:
        if (o.get("atlas_method") or "").strip():
            continue
        raw_c = (o.get("method_code") or "").strip()
        if not raw_c:
            continue
        nc = norm_code(raw_c)
        lid = o["lab"].strip()
        has_org = bool((labs_by_id[lid].get("org_id") or "").strip())
        g = code_groups[nc]
        if has_org:
            g["existing_org_offers"] += 1
        else:
            g["missing_org_offers"] += 1
        if (o.get("access_mode") or "").strip() == "fee_for_service":
            g["ffs_offers"] += 1
        g["labs"].add(lid)
        g["raw_codes"][raw_c] += 1
        if (o.get("method_name") or "").strip():
            g["names"][o["method_name"].strip()] += 1

    missing_methods_rows = []
    for nc, g in code_groups.items():
        total_o = g["existing_org_offers"] + g["missing_org_offers"]
        top_names = [n for n, _ in g["names"].most_common(3)]
        likely_spec = (nc in KNOWN_SPEC_CODES) or any(SPEC_NAME_RE.search(n) for n in top_names)
        missing_methods_rows.append({
            "norm_code": nc,
            "code_family": code_family(nc),
            "likely_spec_flag": "yes" if likely_spec else "no",
            "total_confirmed_offers": str(total_o),
            "distinct_labs": str(len(g["labs"])),
            "existing_org_offers": str(g["existing_org_offers"]),
            "missing_org_offers": str(g["missing_org_offers"]),
            "ffs_offers": str(g["ffs_offers"]),
            "sample_names": " | ".join(top_names),
            "raw_variants": "; ".join(sorted(g["raw_codes"].keys())),
        })
    missing_methods_rows.sort(key=lambda r: (
        r["likely_spec_flag"], -int(r["total_confirmed_offers"]), -int(r["distinct_labs"]), r["norm_code"]
    ))

    # 3 & 4. not_stated confirmed method-matched offers on existing Atlas hosts -> Rule 2 queue vs held
    rule2_queue = []
    not_stated_held = []
    seen_live_candidate = set()

    # 5. Blank website hosts blocking V-71 on ANY confirmed offer (matched or unmapped)
    blank_web_hosts = defaultdict(lambda: {"matched_ffs": 0, "matched_ns": 0, "unmapped": 0, "labs": set(), "lab_websites": set()})

    for o in confirmed_offers:
        lid = o["lab"].strip()
        lab = labs_by_id[lid]
        oid = (lab.get("org_id") or "").strip()
        if not oid:
            continue
        web = host_website.get(oid, "")
        am = (o.get("atlas_method") or "").strip()
        mode = (o.get("access_mode") or "").strip()
        if not web or web == "none_found":
            bw = blank_web_hosts[oid]
            bw["labs"].add(lid)
            if (lab.get("website") or "").strip():
                bw["lab_websites"].add(lab["website"].strip())
            if am and am in valid_methods:
                if mode == "fee_for_service":
                    bw["matched_ffs"] += 1
                else:
                    bw["matched_ns"] += 1
            else:
                bw["unmapped"] += 1

        if mode != "not_stated" or not (am and am in valid_methods):
            continue

        url = (o.get("url") or "").strip()
        mat = (o.get("material") or "").strip()
        rest = (o.get("restrictions") or "").strip()
        live_k = (am, oid, "", "", "", norm_text(mat), norm_text(rest))
        row = {
            "lab": lid,
            "host_org_id": oid,
            "host_name": host_name.get(oid, ""),
            "host_table": host_table.get(oid, ""),
            "method_id": am,
            "method_code": (o.get("method_code") or "").strip(),
            "method_name": (o.get("method_name") or "").strip(),
            "material": mat,
            "restrictions": rest,
            "url": url,
            "page_date": (o.get("page_date") or "").strip(),
            "where": (o.get("where") or "").strip(),
            "quote": (o.get("quote") or "").strip(),
            "weak_evidence_flag": WEAK_EVIDENCE_LABS.get(lid, ""),
            "host_method_already_in_atlas": "yes" if (oid, am) in live_host_method else "no",
        }
        # Mechanical V-71 checks (exact canonical functions)
        u_prob = lab_finder.url_problem(url)
        if not web or web == "none_found":
            row["hold_reason"] = "blank_atlas_host_website"
            not_stated_held.append(row)
        elif u_prob:
            row["hold_reason"] = f"url_problem:{u_prob}"
            not_stated_held.append(row)
        elif not lab_finder.own_page(url, web):
            row["hold_reason"] = "off_domain_from_atlas_host_website"
            not_stated_held.append(row)
        elif live_k in live_offer_keys or live_k in seen_live_candidate:
            row["hold_reason"] = "duplicate_live_key"
            not_stated_held.append(row)
        elif ";" in mat or ";" in rest:
            row["hold_reason"] = "semicolon_in_material_or_restrictions"
            not_stated_held.append(row)
        elif WEAK_EVIDENCE_LABS.get(lid):
            row["hold_reason"] = f"weak_evidence:{WEAK_EVIDENCE_LABS[lid]}"
            not_stated_held.append(row)
        else:
            seen_live_candidate.add(live_k)
            rule2_queue.append(row)

    rule2_queue.sort(key=lambda r: (r["host_org_id"], r["method_id"], r["lab"]))
    not_stated_held.sort(key=lambda r: (r["hold_reason"], r["host_org_id"], r["method_id"]))

    blank_web_rows = []
    for oid, bw in sorted(blank_web_hosts.items()):
        total_b = bw["matched_ffs"] + bw["matched_ns"] + bw["unmapped"]
        blank_web_rows.append({
            "host_org_id": oid,
            "host_name": host_name.get(oid, ""),
            "host_table": host_table.get(oid, ""),
            "labs": ";".join(sorted(bw["labs"])),
            "candidate_lab_websites": ";".join(sorted(bw["lab_websites"])),
            "blocked_matched_ffs": str(bw["matched_ffs"]),
            "blocked_matched_not_stated": str(bw["matched_ns"]),
            "blocked_unmapped": str(bw["unmapped"]),
            "total_blocked_offers": str(total_b),
        })
    blank_web_rows.sort(key=lambda r: (-int(r["total_blocked_offers"]), r["host_org_id"]))

    summary = {
        "confirmed_offers_total": len(confirmed_offers),
        "missing_org_labs_total": len(missing_org_rows),
        "missing_org_labs_with_matched_methods": sum(1 for r in missing_org_rows if int(r["matched_offers"]) > 0),
        "missing_org_matched_offers": sum(int(r["matched_offers"]) for r in missing_org_rows),
        "missing_org_ffs_matched_offers": sum(int(r["ffs_matched_offers"]) for r in missing_org_rows),
        "missing_org_all_confirmed_offers": sum(int(r["total_confirmed_offers"]) for r in missing_org_rows),
        "missing_org_clear_create": sum(1 for r in missing_org_rows if r["dedupe_status"] == "CLEAR_CREATE"),
        "missing_org_check_near_match": sum(1 for r in missing_org_rows if r["dedupe_status"] == "CHECK_NEAR_MATCH"),
        "missing_methods_distinct_codes": len(missing_methods_rows),
        "missing_methods_likely_specs": sum(1 for r in missing_methods_rows if r["likely_spec_flag"] == "yes"),
        "missing_methods_coded_offers": sum(int(r["total_confirmed_offers"]) for r in missing_methods_rows),
        "not_stated_rule2_clean_queue": len(rule2_queue),
        "not_stated_held": len(not_stated_held),
        "blank_website_hosts": len(blank_web_rows),
        "blank_website_total_blocked_offers": sum(int(r["total_blocked_offers"]) for r in blank_web_rows),
    }
    return {
        "missing_org_labs": missing_org_rows,
        "missing_methods_triage": missing_methods_rows,
        "not_stated_rule2_queue": rule2_queue,
        "not_stated_held": not_stated_held,
        "blank_website_hosts": blank_web_rows,
        "summary": summary,
    }


MISSING_ORG_COLS = [
    "priority", "lab", "name", "kind", "website", "street", "city", "state",
    "target_table", "target_shard", "proposed_ring", "matched_offers", "ffs_matched_offers",
    "not_stated_matched_offers", "total_confirmed_offers", "dedupe_status", "dedupe_hits",
    "weak_evidence_flag", "unique_offer_urls",
]
MISSING_METHOD_COLS = [
    "norm_code", "code_family", "likely_spec_flag", "total_confirmed_offers", "distinct_labs",
    "existing_org_offers", "missing_org_offers", "ffs_offers", "sample_names", "raw_variants",
]
RULE2_COLS = [
    "lab", "host_org_id", "host_name", "host_table", "method_id", "method_code", "method_name",
    "material", "restrictions", "url", "page_date", "where", "quote", "weak_evidence_flag",
    "host_method_already_in_atlas",
]
HELD_NS_COLS = RULE2_COLS + ["hold_reason"]
BLANK_WEB_COLS = [
    "host_org_id", "host_name", "host_table", "labs", "candidate_lab_websites",
    "blocked_matched_ffs", "blocked_matched_not_stated", "blocked_unmapped", "total_blocked_offers",
]


def main() -> int:
    res = build_tables()
    write_csv(HERE / "missing_org_labs.csv", res["missing_org_labs"], MISSING_ORG_COLS)
    write_csv(HERE / "missing_methods_triage.csv", res["missing_methods_triage"], MISSING_METHOD_COLS)
    write_csv(HERE / "not_stated_rule2_queue.csv", res["not_stated_rule2_queue"], RULE2_COLS)
    write_csv(HERE / "not_stated_held.csv", res["not_stated_held"], HELD_NS_COLS)
    write_csv(HERE / "blank_website_hosts.csv", res["blank_website_hosts"], BLANK_WEB_COLS)
    (HERE / "SUMMARY.json").write_text(json.dumps(res["summary"], indent=2) + "\n", encoding="utf-8")
    print(json.dumps(res["summary"], indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
