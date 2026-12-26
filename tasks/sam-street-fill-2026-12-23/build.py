#!/usr/bin/env python3
"""Run the rest-of-Ohio street builder again with the SAM.gov extract as a source it may quote (SCHEMA §4.13, v1.24.3)."""
import argparse
import importlib.util
import json
import re
import subprocess
import sys
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "scripts"))


def module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


T = module("rest_ohio", HERE.parent / "rest-ohio-street-fill-2026-12-23" / "build.py")
T.HERE = HERE  # its loader labels and writes the packet by folder
HOLDS = {"SITE-001739"}  # Delaware Paint: the record says Franklin County and the Census geocoder puts the street in Union
OTHER_SOURCE = {"SITE-000720"}  # Rheinmetall, St. Marys: OSHA supplies its street, free since #709 retired its twin SITE-003870
JUDGED = {"street_fill", "street_in_another_county", "unit_on_a_plant_record", "business_premises_not_shown"}
UNIT = re.compile(r"\b(?:ste|suite|unit|rm|room|fl|floor)(?:\b|\d)|#", re.I)


def load():
    """The merged builder, which already compares SAM.gov streets but could not quote one."""
    n = T.load()
    n.SAM, n.SEEN = {}, []
    quote, evidence, decide = n.source_and_quote, n.evidence, n.street_decision

    def source_and_quote(w, name):
        if w["kind"] != "sam":
            return quote(w, name)
        code, evs = n.SAM[w["ref"]][1:]
        # The first name is the legal name; the route never quotes the trade name.
        return "SAM.gov public extract", (f"legal_name: {w['names'][0]}; physical_address: {w['street']}, {w['city']}, OH {w['zip']}; "
                                          f"sam_extract_code: {code}; evs_source: {evs or '—'}")

    def cite(w, *args):
        ev = evidence(w, *args)
        if w["kind"] == "sam":
            day = re.search(r"_(\d{4})(\d\d)(\d\d)_", w["ref"]).groups()
            ev.update(claim_detail="SAM.gov physical address; quote: " + source_and_quote(w, "")[1], notes="",
                      source_ref=f"SAM.gov public extract {'-'.join(day)}, UEI {n.SAM[w['ref']][0]}, last updated {w['date']} ({w['ref']})")
        return ev

    def remember(candidates, occupied, **kw):
        if not kw:
            n.SEEN.append(list(candidates))
        return decide(candidates, occupied, **kw)

    n.source_and_quote, n.evidence, n.street_decision = source_and_quote, cite, remember
    return n


def sam_ids(store):
    """UEI, extract code and address source of every Ohio registration, by raw row."""
    query = """SELECT 'raw/' || src_path || '@' || src_row AS ref, f001_unique_entity_id AS uei, f006_sam_extract_code AS code,
               f122_entity_evs_source AS evs FROM read_parquet('sam/sam_entities.parquet') WHERE k_site_state='OH'"""
    run = subprocess.run(["duckdb", "-batch", "-json", "-c", query], cwd=store / "lake/2026-11-22", text=True, capture_output=True, check=True)
    return {r["ref"]: (r["uei"], r["code"], (r["evs"] or "").strip()) for r in json.loads(run.stdout)}


def own_pages(n, base, sites):
    """The held own-website rows on a site or its organization, by site."""
    owner, pages = {}, {}
    for s in sites.values():
        owner.setdefault(s["org_id"], []).append(s["site_id"])
    for r in n.G.rows(base, "evidence_*.csv"):
        if r["source_class"] == "own_site":
            for sid in [r["record_id"]] if r["record_table"] == "sites" else owner.get(r["record_id"], []):
                pages.setdefault(sid, []).append(r)
    return pages


def prints_street(n, quote, street, city):
    """The quote carries the street, whole, in front of the city."""
    number = street.split()[0]
    return any(n.same_street(m[1].strip(" ,."), street)
               for m in re.finditer(rf"(?<![\w-])({re.escape(number)}\s[^;|]{{3,60}}?)[\s,]+{re.escape(city)}\b", quote, re.I))


def business_premises(n, seen, pages, street, city):
    """A second sign that the street is a workplace: an OSHA or EPA record of any age there, or the company's own website."""
    filed = (w["ref"] for w in seen if n.family(w["kind"]) in ("OSHA", "EPA") and n.same_street(w["street"], street))
    printed = (r["evidence_id"] for r in pages if prints_street(n, r["claim_detail"].partition("quote: ")[2], street, city))
    return next(filed, "") or next(printed, "")


def sam_only(rows):
    """This batch takes SAM.gov streets only. A street the merged builder took from another source failed no check; it waits for its own batch."""
    other = [r for r in rows if r["result"] == "street_fill" and "/sam/" not in r["address_ref"]]
    assert {r["site_id"] for r in other} <= OTHER_SOURCE, "a street from another source is not listed in OTHER_SOURCE"
    for r in other:
        r["result"] = "other_source"


def build(n, base, store, cache, first):
    """The merged builder's SAM.gov streets, less HOLDS, a suite on a plant record (an office), and any street that only SAM.gov places at a business."""
    n.SAM, n.SEEN[:] = sam_ids(store), []
    rows, edits, evidence = T.build(n, base, store, cache, first)
    assert len(n.SEEN) == len(rows), "the builder did not judge each site once"
    sam_only(rows)
    sites = n.snapshot(base).sites
    pages = own_pages(n, base, sites)
    for row, seen in zip(rows, n.SEEN):
        row["premises"] = ""
        if row["result"] != "street_fill":
            continue
        sid, street = row["site_id"], next(w["street"] for w in seen if w["ref"] == row["address_ref"])
        row["premises"] = business_premises(n, seen, pages.get(sid, []), street, sites[sid]["city"])
        reason = ("street_in_another_county" if sid in HOLDS
                  else "unit_on_a_plant_record" if sites[sid]["site_type"] == "manufacturing_plant" and UNIT.search(street)
                  else "" if row["premises"] else "business_premises_not_shown")
        if reason:
            row.update(result=reason, address_ref="", band="", band_ref="", band_disposition="")
    kept = {r["site_id"] for r in rows if r["result"] == "street_fill"}
    edits, evidence = [e for e in edits if e["site_id"] in kept], [e for e in evidence if e["record_id"] in kept]
    for i, e in enumerate(evidence, first):
        e["evidence_id"] = f"EVD-{i:06d}"
    # The merged batch holds the other rows. They come out the same here, so they are not written twice.
    return [r for r in rows if r["result"] in JUDGED], edits, evidence


def inputs(n, store, rows, facts):
    """The checksum line of every raw file a kept row cites, its business sign included."""
    files = {n.ref_file(ref) for ref in [f["ref"] for f in facts] + [f["event_ref"] for f in facts] + filed_signs(rows) if ref}
    manifest = n.inputs(store)
    return "".join(f"{manifest[p[4:]]}  {p}\n" for p in sorted(files))


def filed_signs(rows):
    return [r["premises"] for r in rows if r["premises"].startswith("raw/")]


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--base", required=True)
    ap.add_argument("--first", type=int, required=True)
    ap.add_argument("--store", type=Path, default=T.STORE)
    ap.add_argument("--cache", type=Path, default=T.CACHE)
    a = ap.parse_args()
    n, facts = load(), {}
    fact = n.fact
    n.fact = lambda w: facts.setdefault(w["ref"], fact(w))
    rows, edits, evidence = build(n, a.base, a.store, a.cache, a.first)
    cited = T.cited(rows, facts)
    for name, table in zip(T.FILES, (rows, edits, evidence, cited)):
        n.write(HERE / name, table)
    (HERE / "INPUTS.sha256").write_text(inputs(n, a.store, rows, cited))
    print(dict(Counter(r["result"] for r in rows)), "evidence rows", len(evidence))


if __name__ == "__main__":
    main()
