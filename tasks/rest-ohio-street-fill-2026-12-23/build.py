#!/usr/bin/env python3
"""Run the 2026-11-22 PIC-18 street builder on every active Ohio site without a street, under the strict filing rules of 2026-12-01."""
import argparse
import csv
import io
import re
import subprocess
from collections import Counter
from datetime import date
from pathlib import Path
from types import ModuleType, SimpleNamespace

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
NOVEMBER = HERE.parent / "pic18-street-fill-2026-11-22"
STORE = Path("/Volumes/johnpswan/work/GAC/polymer-atlas/atlas-store")
CACHE = STORE / "scratch/claude-code/laptop-archive-2026-12-05/persist/size-sprint-2026-11-22/cache"
AS_OF = date(2026, 12, 23)
OFFICES = {"SITE-000948"}  # Hexion: a plant record, and its filings name the Columbus headquarters (Codex, 2026-12-23)
FILES = ("frame.csv", "edits.csv", "evidence_rows.csv", "witnesses.csv")


def load():
    """November's build.py with its 121-site assertion replaced by this frame."""
    text = (NOVEMBER / "build.py").read_text()
    hook = 'assert len(frame) == len({r["site_id"] for r in frame}) == 121'
    assert text.count(hook) == 1, "the November builder changed"
    mod = ModuleType("november")
    mod.__file__ = str(NOVEMBER / "build.py")
    exec(compile(text.replace(hook, "frame = FRAME(sites)"), mod.__file__, "exec"), mod.__dict__)
    mod.HERE, mod.BY = HERE, "claude-code " + HERE.name
    mod.FRAME = lambda sites: [dict(site_id=s) for s in site_list(sites.values())]
    meet_strict_gate(mod)
    return mod


def meet_strict_gate(mod):
    """The gate has asked more of filings since 2026-12-01: an operator's name, the site's city and ZIP, a filing number and a period."""
    gate, osha, evidence, safe_name, fact = mod.G, mod.osha, mod.evidence, mod.safe_name, mod.fact
    mod.FILING_IDS, mod.STREETS = {}, {}

    def judge(ev, idx, **kw):
        verdict = gate.judge(ev, idx, **kw)
        if verdict[0] != "PASS":
            return verdict
        return gate.strict_filing_verdict(ev, idx, AS_OF) or verdict

    def fact_with_street(w):
        mod.STREETS[w["ref"]] = mod.street_key(w["street"])
        return fact(w)

    def osha_with_id(entry):
        w = osha(entry)
        mod.FILING_IDS[w["ref"]] = entry["r"]["rid"]
        return w

    def cite(w, *args):
        ev = evidence(w, *args)
        if w["kind"] in ("ita", "insp"):
            number, day = mod.FILING_IDS[w["ref"]], w["date"]
            label = (f"OSHA ITA Form 300A; ITA record id {number}; filing year {day[:4]}" if w["kind"] == "ita"
                     else f"OSHA inspection {number}; opened {day}")
            ev["source_ref"] = f"{label}; {w['ref']}"
        return ev

    def operator_first(idx, site, w):
        own = idx.org_keys(site["org_id"])
        return safe_name(idx, site, w | {"names": sorted(w["names"], key=lambda n: mod.name_key(n) not in own)})

    mod.G = SimpleNamespace(**vars(gate) | {"judge": judge})
    mod.osha, mod.evidence, mod.safe_name, mod.fact = osha_with_id, cite, operator_first, fact_with_street


def site_list(sites):
    return sorted(s["site_id"] for s in sites if s["state"] == "OH" and s["operating_status"] == "active"
                  and s["verification_tier"] in ("A", "B", "C") and not s["street_address"].strip())


def build(november, base, store, cache, first):
    """November's packet with four holds: a headquarters filing on a plant record, a street another listed site's filings also name, a filed house number
    the record's notes do not carry, and a size band already held."""
    rows, edits, evidence, _ = november.build(base, store, cache, first)
    text = subprocess.check_output(["git", "show", f"{base}:data/sites_OH.csv"], text=True, cwd=ROOT)
    sites = {r["site_id"]: r for r in csv.DictReader(io.StringIO(text))}
    twins = shared_streets(rows, november.STREETS)
    dropped = twins | OFFICES | {e["site_id"] for e in edits if not note_agrees(sites[e["site_id"]]["notes"], e["street_address"])}
    banded = {s for s, r in sites.items() if r["employee_band_site"] not in ("", "unknown")}
    for row in rows:
        if row["site_id"] in dropped:
            row.update(result="filing_names_a_headquarters" if row["site_id"] in OFFICES else "duplicate_site_lead" if row["site_id"] in twins else "notes_name_another_street", address_ref="", band="", band_ref="", band_disposition="")
        elif row["band"] and row["site_id"] in banded:
            row.update(band="", band_ref="", band_disposition="band_already_held")
    edits = [e | ({"employee_band_site": ""} if e["site_id"] in banded else {}) for e in edits if e["site_id"] not in dropped]
    evidence = [e for e in evidence if e["record_id"] not in dropped and (e["claim_type"] == "address" or e["record_id"] not in banded)]
    for i, e in enumerate(evidence, first):
        e["evidence_id"] = f"EVD-{i:06d}"
    return rows, edits, evidence


def shared_streets(rows, streets):
    """Filled sites whose street also appears in the current filings of another listed site."""
    named = {r["site_id"]: {streets[ref] for ref in r["current_witness_refs"].split("|") if ref} for r in rows}
    return {r["site_id"] for r in rows if r["result"] == "street_fill"
            and any(streets[r["address_ref"]] in keys for site, keys in named.items() if site != r["site_id"])}


def note_agrees(notes, street):
    """A sister plant's filing carries another house number than the one the record was created with."""
    return re.search(rf"(?<!\d){re.escape(street.split()[0])}(?!\d)", notes) is not None


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--base", required=True)
    ap.add_argument("--first", type=int, required=True)
    ap.add_argument("--store", type=Path, default=STORE)
    ap.add_argument("--cache", type=Path, default=CACHE)
    a = ap.parse_args()
    november = load()
    witnesses = {}
    fact = november.fact
    november.fact = lambda w: witnesses.setdefault(w["ref"], fact(w))
    rows, edits, evidence = build(november, a.base, a.store, a.cache, a.first)
    facts = cited(rows, witnesses)
    for name, table in zip(FILES, (rows, edits, evidence, facts)):
        november.write(HERE / name, table)
    manifest = november.inputs(a.store)
    (HERE / "INPUTS.sha256").write_text("".join(f"{manifest[p[4:]]}  {p}\n" for p in input_files(november, facts)))
    print(dict(Counter(r["result"] for r in rows)), "bands", sum(bool(r["band"]) for r in rows), "evidence rows", len(evidence))


def cited(rows, witnesses):
    """The facts a row cites: a dropped band takes its own witness with it."""
    refs = {ref for r in rows for ref in [*r["current_witness_refs"].split("|"), r["address_ref"], r["band_ref"]] if ref}
    return [witnesses[ref] for ref in sorted(refs)]


def input_files(november, facts):
    files = {november.ref_file(ref) for f in facts for ref in (f["ref"], f["event_ref"]) if ref}
    if any(f["kind"] == "permit" for f in facts):
        files.add("raw/permits-oh-air/2026-11-22/manifest.csv")
    return sorted(files)


if __name__ == "__main__":
    main()
