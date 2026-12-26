#!/usr/bin/env python3
"""SEC EDGAR CIK verification & 8-K/6-K Material Events scanner for Polymer Atlas.

Read-only against canonical data/ files. Produces review packets (proposed SEC_CIK /
SEC_CIK_PARENT_FILER links + held candidates) and dated 8-K/6-K material event digests
for Marcom and Atlas maintenance triage (AGENTS.md §2a, §4).

Respects SEC fair-access policy (< 6 req/s, descriptive User-Agent header).
"""

from __future__ import annotations

import argparse
import csv
import glob
import gzip
import json
import os
import re
import sys
import time
import urllib.error
import urllib.request
from typing import Any

DEFAULT_USER_AGENT = "PolymerIndustryCluster-Atlas/1.0 (atlas@polymerindustrycluster.org)"

CORP_STOP = re.compile(
    r"\b(inc|incorporated|corp|corporation|co|company|llc|ltd|limited|lp|llp|plc|"
    r"nv|sa|ag|gmbh|the|holdings|holding|group|international|americas|america|"
    r"usa|us|north|industries|technologies|solutions|products|materials|systems|enterprises)\b"
)

# Non-manufacturing software/finance/real-estate SIC prefixes that trigger a false-positive
# hold when matching by name alone without ticker+industry verification (e.g. Vertex seals vs VERX tax software).
NON_INDUSTRIAL_SIC_PREFIXES = ("60", "61", "62", "63", "64", "65", "67", "737")

ITEM_CATALOG: dict[str, tuple[str, str, str]] = {
    "1.01": ("Material Definitive Agreement", "marcom_and_atlas", "partnership_or_agreement"),
    "1.02": ("Termination of Material Agreement", "atlas_maintenance_lead", "contract_termination"),
    "1.03": ("Bankruptcy or Receivership", "atlas_maintenance_lead", "bankruptcy_insolvency"),
    "2.01": ("Completion of Acquisition or Disposition of Assets", "marcom_and_atlas", "ma_acquisition_divestiture"),
    "2.05": ("Costs Associated with Exit or Disposal Activities", "atlas_maintenance_lead", "restructuring_plant_exit"),
    "2.06": ("Material Impairments", "atlas_maintenance_lead", "material_impairment"),
    "5.01": ("Changes in Control of Registrant", "atlas_maintenance_lead", "change_in_control"),
    "5.02": ("Departure/Appointment of Directors or Principal Officers", "marcom_and_atlas", "leadership_change"),
    "8.01": ("Other Events", "marcom_watch", "other_material_event"),
}


def norm_name(s: str) -> str:
    s = re.sub(r"[^a-z0-9\s]", " ", (s or "").lower())
    return re.sub(r"\s+", " ", s).strip()


def norm_core(s: str) -> str:
    s = CORP_STOP.sub(" ", norm_name(s))
    return re.sub(r"\s+", " ", s).strip()


def classify_cik_candidate(
    org: dict[str, str],
    sec_sub: dict[str, Any],
    match_basis: str,
) -> tuple[str, str, str]:
    """Return (verdict, proposed_registry, reason) for an Atlas org vs SEC submissions payload.

    verdict is one of: VERIFIED, HOLD_WRONG_INDUSTRY, HOLD_LOW_BINDING.
    proposed_registry is SEC_CIK or SEC_CIK_PARENT_FILER when VERIFIED, else empty.
    """
    sec_name = sec_sub.get("name", "")
    sec_sic = str(sec_sub.get("sic") or "").strip()
    addr = (sec_sub.get("addresses") or {}).get("business") or (sec_sub.get("addresses") or {}).get("mailing") or {}
    sec_state = (addr.get("stateOrCountry") or "").strip().upper()
    hq_state = (org.get("hq_state") or "").strip().upper()

    org_core = norm_core(org.get("legal_name", ""))
    sec_core = norm_core(sec_name)
    org_tokens = set(org_core.split())
    sec_tokens = set(sec_core.split())
    overlap = (
        len(org_tokens & sec_tokens) / max(1, min(len(org_tokens), len(sec_tokens)))
        if (org_tokens and sec_tokens)
        else 0.0
    )
    state_match = bool(hq_state and sec_state and hq_state == sec_state)

    # Guard against name-only homonym collisions with non-industrial software/financial issuers
    if not match_basis.startswith("exact_ticker:") and any(sec_sic.startswith(p) for p in NON_INDUSTRIAL_SIC_PREFIXES):
        return (
            "HOLD_WRONG_INDUSTRY",
            "",
            f"non-industrial SEC SIC {sec_sic} ({sec_sub.get('sicDescription', '')}) on name-only match",
        )

    # Subsidiary parent-filer match: exact ticker + ultimate_parent_name matches SEC entity
    ult_parent = (org.get("ultimate_parent_name") or "").strip()
    parent_tokens = set(norm_core(ult_parent).split()) if ult_parent else set()
    parent_overlap = (
        len(parent_tokens & sec_tokens) / max(1, min(len(parent_tokens), len(sec_tokens)))
        if (parent_tokens and sec_tokens)
        else 0.0
    )

    if match_basis.startswith("exact_ticker:") and overlap < 0.6:
        if parent_overlap >= 0.6:
            return (
                "VERIFIED",
                "SEC_CIK_PARENT_FILER",
                f"exact ticker + ultimate_parent_name '{ult_parent}' matches SEC '{sec_name}' (overlap={parent_overlap:.2f})",
            )
        return (
            "HOLD_LOW_BINDING",
            "",
            f"ticker collision or unconfirmed parent: org='{org.get('legal_name')}' vs sec='{sec_name}' (overlap={overlap:.2f})",
        )

    if overlap >= 0.6 and (state_match or norm_name(org.get("legal_name", "")) == norm_name(sec_name) or match_basis.startswith("exact_ticker:")):
        is_parent_filer = bool(ult_parent) and norm_core(org.get("legal_name", "")) != norm_core(sec_name) and parent_overlap >= 0.6
        reg = "SEC_CIK_PARENT_FILER" if is_parent_filer else "SEC_CIK"
        return ("VERIFIED", reg, f"overlap={overlap:.2f}, state_match={state_match}, basis={match_basis}")

    return (
        "HOLD_LOW_BINDING",
        "",
        f"overlap={overlap:.2f}, state_match={state_match} (atlas={hq_state} vs sec={sec_state})",
    )


def extract_8k_events(
    org: dict[str, str],
    cik: str,
    sec_sub: dict[str, Any],
    since_date: str,
    cik_source: str = "existing_atlas",
) -> list[dict[str, str]]:
    """Extract high-signal 8-K / 6-K filings on or after since_date (YYYY-MM-DD)."""
    tickers = ",".join(sec_sub.get("tickers") or [])
    recent = (sec_sub.get("filings") or {}).get("recent") or {}
    forms = recent.get("form") or []
    dates = recent.get("filingDate") or []
    accs = recent.get("accessionNumber") or []
    docs = recent.get("primaryDocument") or []
    items_list = recent.get("items") or []

    out: list[dict[str, str]] = []
    cik_pad = str(cik).zfill(10)
    cik_int = str(int(cik_pad))

    for i, form in enumerate(forms):
        fdate = dates[i] if i < len(dates) else ""
        if not fdate or fdate < since_date:
            continue
        if form not in ("8-K", "8-K/A", "6-K"):
            continue
        raw_items = items_list[i] if i < len(items_list) else []
        if isinstance(raw_items, str):
            raw_items = [x.strip() for x in raw_items.split(",") if x.strip()]
        matched_items = [it for it in raw_items if it in ITEM_CATALOG]
        if form.startswith("8-K") and not matched_items:
            continue

        acc = accs[i] if i < len(accs) else ""
        doc = docs[i] if i < len(docs) else ""
        acc_nodash = acc.replace("-", "")
        url = (
            f"https://www.sec.gov/Archives/edgar/data/{cik_int}/{acc_nodash}/{doc}"
            if acc_nodash and doc
            else f"https://www.sec.gov/cgi-bin/browse-edgar?action=getcompany&CIK={cik_pad}&type=8-K"
        )

        signal_tags: list[str] = []
        lane = "marcom_watch"
        for it in matched_items:
            _, ln, tag = ITEM_CATALOG[it]
            signal_tags.append(f"{it}:{tag}")
            if ln == "atlas_maintenance_lead":
                lane = "atlas_maintenance_lead"
            elif ln == "marcom_and_atlas" and lane != "atlas_maintenance_lead":
                lane = "marcom_and_atlas"
        if form == "6-K":
            signal_tags = ["6-K:foreign_issuer_material_report"]
            lane = "marcom_watch"

        out.append({
            "filing_date": fdate,
            "org_id": org.get("org_id", ""),
            "legal_name": org.get("legal_name", ""),
            "hq_state": org.get("hq_state", ""),
            "pic_member": "true" if (org.get("pic_member") or "").lower() == "true" else "false",
            "cik": cik_pad,
            "ticker": tickers,
            "cik_source": cik_source,
            "form": form,
            "items": ";".join(raw_items),
            "signal_tags": ";".join(signal_tags),
            "lane": lane,
            "accession_number": acc,
            "filing_url": url,
        })
    return out


def fetch_sec_json(url: str, user_agent: str = DEFAULT_USER_AGENT, delay: float = 0.18) -> Any:
    time.sleep(delay)
    req = urllib.request.Request(url, headers={"User-Agent": user_agent, "Accept-Encoding": "gzip"})
    with urllib.request.urlopen(req, timeout=15) as resp:
        raw = resp.read()
        if resp.headers.get("Content-Encoding") == "gzip" or raw[:2] == b"\x1f\x8b":
            raw = gzip.decompress(raw)
        return json.loads(raw.decode("utf-8", errors="replace"))


def load_active_orgs_and_ciks(repo_root: str) -> tuple[dict[str, dict[str, str]], dict[str, str]]:
    existing: dict[str, str] = {}
    reg_path = os.path.join(repo_root, "data", "registry_links.csv")
    with open(reg_path, newline="", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            if r.get("registry") == "SEC_CIK" and r.get("org_id") and r.get("registry_id"):
                existing[r["org_id"]] = r["registry_id"].zfill(10)

    orgs: dict[str, dict[str, str]] = {}
    for p in sorted(glob.glob(os.path.join(repo_root, "data", "organizations_*.csv"))):
        with open(p, newline="", encoding="utf-8") as f:
            for r in csv.DictReader(f):
                if r.get("status") == "active":
                    orgs[r["org_id"]] = r
    return orgs, existing


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Polymer Atlas SEC EDGAR CIK auditor & 8-K scanner")
    ap.add_argument("--repo-root", default=".", help="Path to polymer-atlas repo root")
    ap.add_argument("--since", default="2026-09-26", help="Minimum filing date (YYYY-MM-DD) for 8-K scan")
    ap.add_argument("--out-dir", required=True, help="Output directory for CSV/JSON artifacts")
    ap.add_argument("--offline-summary", action="store_true", help="Print local SEC_CIK coverage summary without network")
    args = ap.parse_args(argv)

    orgs, existing = load_active_orgs_and_ciks(args.repo_root)
    os.makedirs(args.out_dir, exist_ok=True)
    if args.offline_summary:
        active_ciks = {oid: cik for oid, cik in existing.items() if oid in orgs}
        summary = {
            "active_orgs": len(orgs),
            "active_orgs_with_sec_cik": len(active_ciks),
            "unique_ciks": len(set(active_ciks.values())),
        }
        with open(os.path.join(args.out_dir, "offline_summary.json"), "w", encoding="utf-8") as f:
            json.dump(summary, f, indent=2)
        print(json.dumps(summary, indent=2))
        return 0

    tickers_raw = fetch_sec_json("https://www.sec.gov/files/company_tickers.json")
    by_ticker: dict[str, dict[str, str]] = {}
    by_exact_norm: dict[str, dict[str, str]] = {}
    for rec in tickers_raw.values():
        cik = str(rec["cik_str"]).zfill(10)
        tk = (rec.get("ticker") or "").upper().strip()
        title = (rec.get("title") or "").strip()
        entry = {"cik": cik, "ticker": tk, "title": title}
        if tk and tk not in by_ticker:
            by_ticker[tk] = entry
        nn = norm_name(title)
        if nn and nn not in by_exact_norm:
            by_exact_norm[nn] = entry

    verified_new: list[dict[str, str]] = []
    held: list[dict[str, str]] = []
    for oid, o in sorted(orgs.items()):
        if oid in existing:
            continue
        raw_tk = (o.get("stock_ticker") or "").strip()
        clean_tk = raw_tk.upper() if re.fullmatch(r"[A-Z]{1,5}(?:[.-][A-Z])?", raw_tk.upper()) else ""
        match = None
        basis = ""
        if clean_tk and clean_tk in by_ticker:
            match = by_ticker[clean_tk]
            basis = f"exact_ticker:{clean_tk}"
        else:
            nn = norm_name(o["legal_name"])
            if nn in by_exact_norm:
                match = by_exact_norm[nn]
                basis = "exact_normalized_legal_name"
        if not match:
            continue
        try:
            sub = fetch_sec_json(f"https://data.sec.gov/submissions/CIK{match['cik']}.json")
        except Exception as exc:
            held.append({"org_id": oid, "legal_name": o["legal_name"], "candidate_cik": match["cik"], "verdict": "HOLD_FETCH_ERR", "reason": str(exc)[:120]})
            continue
        verdict, reg_type, reason = classify_cik_candidate(o, sub, basis)
        if verdict == "VERIFIED":
            addr = (sub.get("addresses") or {}).get("business") or {}
            verified_new.append({
                "org_id": oid,
                "legal_name": o["legal_name"],
                "hq_state": o.get("hq_state", ""),
                "proposed_registry": reg_type,
                "cik": match["cik"],
                "sec_ticker": ",".join(sub.get("tickers") or [match["ticker"]]),
                "sec_entity_name": sub.get("name", ""),
                "sec_sic": str(sub.get("sic") or ""),
                "sec_sic_desc": sub.get("sicDescription", ""),
                "sec_business_state": (addr.get("stateOrCountry") or "").strip().upper(),
                "match_basis": basis,
                "reason": reason,
                "evidence_url": f"https://data.sec.gov/submissions/CIK{match['cik']}.json",
            })
        else:
            held.append({
                "org_id": oid,
                "legal_name": o["legal_name"],
                "candidate_cik": match["cik"],
                "verdict": verdict,
                "reason": reason,
            })

    # Poll 8-Ks across existing + newly verified CIKs
    cik_map: dict[str, tuple[dict[str, str], str]] = {}
    for oid, cik in existing.items():
        if oid in orgs:
            cik_map[cik] = (orgs[oid], "existing_atlas")
    for v in verified_new:
        if v["cik"] not in cik_map:
            cik_map[v["cik"]] = (orgs[v["org_id"]], "new_verified_candidate")

    events: list[dict[str, str]] = []
    for cik, (o, src_kind) in sorted(cik_map.items()):
        try:
            sub = fetch_sec_json(f"https://data.sec.gov/submissions/CIK{cik}.json")
        except Exception:
            continue
        events.extend(extract_8k_events(o, cik, sub, args.since, src_kind))
    events.sort(key=lambda r: (r["filing_date"], r["lane"] == "atlas_maintenance_lead", r["org_id"]), reverse=True)

    for fname, rows in (
        ("proposed_sec_ciks.csv", verified_new),
        ("held_sec_candidates.csv", held),
        ("sec_8k_material_events.csv", events),
    ):
        if rows:
            with open(os.path.join(args.out_dir, fname), "w", newline="", encoding="utf-8") as f:
                w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
                w.writeheader()
                w.writerows(rows)
    print(f"Verified new CIKs: {len(verified_new)} | Held: {len(held)} | 8-K/6-K events: {len(events)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
