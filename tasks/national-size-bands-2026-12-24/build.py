#!/usr/bin/env python3
"""Size bands for active plants outside PIC-18, from OSHA's yearly Form 300A files (SCHEMA 1 R13 source 1). Writes only under --out.

The matching and hold rules are the PIC-18 size sprint's, with the ten-year, newest-wins ruling. This file changes the frame, reads each state apart,
prints the site's own state, and adds holds: a headcount that the filing's own size class or hours contradict, an inspection in another band, a later
filing by the same company in the same city, a filer who looks like a person, and a plant that a reader found closed, moved or doubtful."""
import argparse
import csv
import hashlib
import io
import json
import re
import sys
import zipfile
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor
from datetime import date
from pathlib import Path
from types import ModuleType

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
SPRINT = HERE.parent / "pic18-size-sprint-2026-11-22/build.py"
sys.path[:0] = [str(ROOT / "scripts")]
csv.field_size_limit(10**9)
AS_OF = date(2026, 12, 24)
CUTOFF = "2016-12-24"
BY = "claude-code " + HERE.name
FAMILY = "OSHA ITA Form 300A"
NEED = ("id", "establishment_name", "establishment_id", "company_name", "ein", "street_address", "city", "state", "zip_code", "naics_code",
        "naics_year", "size", "annual_average_employees", "total_hours_worked", "year_filing_for", "date_submitted", "created_timestamp")


def sprint():
    """The sprint's rules, without its read of the Mac store's manifest."""
    text = SPRINT.read_text()
    hook = 'for ln in open(a_man := "/Volumes/johnpswan/work/GAC/polymer-atlas/atlas-store/raw/MANIFEST.sha256"):'
    assert text.count(hook) == 1, "the sprint builder changed"
    mod = ModuleType("size_sprint")
    mod.__file__ = str(SPRINT)
    exec(compile(text.replace(hook, "for ln in ():"), mod.__file__, "exec"), mod.__dict__)
    mod.CUTOFF = mod.WINDOW_LO = CUTOFF
    return mod


M = sprint()
from check_evidence_binding import Index, judge, strict_filing_verdict  # noqa: E402

STORE_DIR = "raw/osha/2026-11-22-archive-snapshot/raw/ita/"
SEAL = HERE.parent / "pic18-size-10yr-2026-11-23/INPUTS.sha256"
INSPECTIONS = HERE.parent / "osha-spine-2026-11-01"   # OSHA inspection headcounts already in the repository, to 2026-10-30
READ_AND_HELD = {   # rows a reader refused for a reason no rule above sees
    "SITE-006165": "The company's 10-Q says production ended 2025-05-31.",
    "SITE-005843": "The site note says production may have moved to Gainesville, TX after 2024.",
    "SITE-005744": "The filing is from 2017 (227 people). A 2019 news report (355) and a 2020 state record (318) for this address say more.",
    "SITE-003137": "Another company files from Suite 200 at this street in 2024 and 2025.",
    "SITE-004028": "The one filing is from 2017, at the head office of a company with several plants.",
}
CLASS_MAX = {"1": 19, "21": 99, "2": 249, "22": 249}   # OSHA's size class is the year's peak headcount, so an average cannot be above it


def keys(street, city, state):
    k = M.street_key(street)
    return ((state, k), (state, M.civic(k.split()[0]), M.squash(city))) if k else ()


def read(args):
    """Rows of one file at a street, or a house number and city, that a frame site holds."""
    path, stored, wanted = args
    zipped = path.suffix == ".zip"
    src = zipfile.ZipFile(path) if zipped else path.open("rb")
    member = src.namelist()[0] if zipped else ""
    out, total = [], 0
    with io.TextIOWrapper(src.open(member) if zipped else src, encoding="utf-8-sig", errors="replace", newline="") as f:
        reader = csv.reader(f)
        head = [h.strip().lower() for h in next(reader)]
        at = {n: head.index(n) for n in NEED if n in head}
        for n, row in enumerate(reader, 1):
            total += 1
            if len(row) != len(head):
                continue
            r = dict.fromkeys(NEED, "") | {k: row[i].strip() for k, i in at.items()}
            state = r["state"].upper()
            if any(k in wanted for k in keys(r["street_address"], r["city"], state)):
                r.update(file=stored, member=member, row=n, rid=r["id"].removesuffix(".00"), state=state,
                         submitted=r["date_submitted"] or r["created_timestamp"])
                out.append(r)
    return stored, total, out


def places(state, city, zip_code):
    return {(state, M.squash(city)), (state, zip_code[:5])} - {(state, "")}


def read_company(args):
    """Every filing in one file by a candidate's company (tax number, or a held or filed name) in the candidate's city or ZIP, whatever the street."""
    path, wanted = args
    zipped = path.suffix == ".zip"
    src, out = zipfile.ZipFile(path) if zipped else path.open("rb"), []
    with io.TextIOWrapper(src.open(src.namelist()[0]) if zipped else src, encoding="utf-8-sig", errors="replace", newline="") as f:
        reader = csv.reader(f)
        head = [h.strip().lower() for h in next(reader)]
        at = [head.index(n) for n in ("state", "city", "zip_code", "ein", "establishment_name", "company_name", "annual_average_employees", "year_filing_for")]
        for row in reader:
            if len(row) != len(head):
                continue
            state, city, zip_code, ein, name, company, count, year = (row[i].strip() for i in at)
            near = {c[0]: c for p in places(state.upper(), city, zip_code) for c in wanted.get(p, ())}
            if near:
                named = {M.name_key(name), M.name_key(company)} - {""}
                out += [(sid, int(year[:4]), M.num(count)) for sid, tax, held in near.values() if (tax and tax == tax_number(ein)) or named & held]
    return out


def tax_number(ein):
    digits = "".join(c for c in ein.removesuffix(".00") if c.isdigit())
    return digits if len(digits) == 9 and len(set(digits)) > 2 else ""


def in_frame(s):
    return (s["employee_band_site"] in ("", "unknown") and s["operating_status"] == "active" and s["verification_tier"] in ("A", "B", "C") and s["country"] in ("", "US")
            and len(s["state"]) == 2 and not (s["state"] == "OH" and s["county"] in M.PIC18))


def store_names(store):
    """{file on disk: its sealed name in the shared store}. OSHA renamed the files; the bytes must be the sealed November copies."""
    sealed = {h: p.removeprefix(STORE_DIR) for h, p in (ln.split("  ", 1) for ln in SEAL.read_text().splitlines()) if p.startswith(STORE_DIR)}
    names = {p: sealed.pop(hashlib.sha256(p.read_bytes()).hexdigest()) for p in sorted(store.iterdir()) if p.suffix in (".zip", ".csv")}
    assert not sealed, f"missing files: {sorted(sealed.values())}"
    return names


def named_person(name, org):
    """The sprint's guard against an individual's name, except the company's own legal name ("Inc." and the like ignored)."""
    return M.personal(name) and M.name_key(name) != M.name_key(org["legal_name"])


def inspections():
    """{site: [(open date, headcount)]} and {(state, city or ZIP): [(open date, headcount, names)]} from the November 1 inspection packet."""
    est = {r["est_key"]: r for r in M.rd(INSPECTIONS / "establishments.csv") if r["nr_latest_valid_open_date"]}
    fact = lambda r: (r["nr_latest_valid_open_date"], M.num(r["nr_in_estab_latest_valid"]))
    by_site, by_place = defaultdict(list), defaultdict(list)
    for r in M.rd(INSPECTIONS / "site_matches.csv"):
        if r["verdict"] == "MATCH_SITE" and r["est_key"] in est:
            by_site[r["site_id"]].append(fact(est[r["est_key"]]))
    for r in est.values():
        for place in places(r["state"], r["city"], r["zip"]):
            by_place[place].append((*fact(r), [r["name"], *r["name_variants"].split(";")]))
    return by_site, by_place


def inspected(s, r, held, by_site, by_place):
    """Inspections of this company in this city. The street is ignored, because it is often typed differently; the only effect is to hold a size back."""
    filer = {M.name_key(r["establishment_name"]), M.name_key(r["company_name"])} - {""}
    return by_site[s["site_id"]] + [(day, n) for p in places(s["state"], s["city"], s["zip"]) for day, n, names in by_place[p]
                                    if M.name_class(held, names)[0] != "not_held" or filer & {M.name_key(x) for x in names}]


def filing(r):
    year = M.year_of(dict(kind="ita", r=r))
    return year, f"{FAMILY} CY{year}; ITA record id {r['rid']}; filing year {year}; {STORE_DIR}{r['file']}!{r['member']}@{r['row']}"


def evidence(site, r, band):
    year, ref = filing(r)
    quote = f"{r['establishment_name']}, {r['street_address']}, {r['city']}, {r['state']} {r['zip_code']}"
    return dict(evidence_id="", record_table="sites", record_id=site["site_id"], claim_type="size_band",
                claim_detail=f"employee_band_site={band}; {FAMILY}, filing year {year}; quote: {quote}", source_class="government_filing", source_ref=ref,
                observed_date=f"{year}-12-31", tier_effect="supports_B", created_by=BY, notes=f"Read {AS_OF}.", address_role="")


def doubtful_count(r):
    """The filing contradicts its own headcount: above its size class, or outside 1,000 to 3,500 hours a person. A blank or zero total says nothing."""
    count, hours = M.count_of(dict(kind="ita", r=r)), M.num(r["total_hours_worked"])
    if count > CLASS_MAX.get(r["size"].removesuffix(".00"), count):
        return "headcount_above_size_class"
    return "" if not hours or 1000 <= hours / count <= 3500 else "hours_do_not_fit_headcount"


def decide(site, eq, notes, active, streets):
    """The ten-year rule: a newer filing in another band replaces an older one, whatever the distance. -> (result, replaced filings)"""
    ok = [(e, M.source_date(e), M.band_of(M.count_of(e))) for e, rank, _ in eq
          if M.RANK[rank] >= M.LEVELS["suffix"] and M.fresh(e) and M.count_of(e) > 0]
    old = []
    for e, day, band in ok:
        if newer := sorted((d, b) for _, d, b in ok if d > day and b != band):
            old.append((e, band, (int(newer[0][0][:4]), newer[0][1])))
    dropped = {id(e) for e, *_ in old}
    kept = {"ita": [t for t in eq if id(t[0]) not in dropped], "insp": [], "f5500": []}
    near = {"ita": b} if (b := M.would_be_band("ita", notes)) else {}
    return M.evaluate(site, "suffix", kept, active, streets, near, {"ita": notes}), old


def reason(s, got, eq, notes, org, binding):
    """Why the street's own filings give no size, or '' when they set one."""
    if got[0] == "hold":
        return "stale_over_10_years" if got[1] == "stale_over_5_years" else got[1]
    if got[0] == "none":
        return "street_near_differs" if notes else "name_not_held" if eq else "no_filing_at_street"
    r = got[1]["e"]["r"]
    if named_person(r["establishment_name"], org):
        return "private_looking_filer"
    verdict, why = judge(ev := evidence(s, r, got[1]["band"]), binding)[:2]
    if verdict == "PASS" and (strict := strict_filing_verdict(ev, binding, AS_OF)):
        verdict, why = strict
    return "binding_" + why if verdict != "PASS" else doubtful_count(r)


def contradicted(sid, year, count, seen, later):
    """What another source for the same company in the same city says against the size, or ''."""
    band = M.band_of(count)
    differs = [(day, n) for day, n in seen if n > 0 and M.band_of(n) != band]
    if any(day > f"{year}-12-31" for day, _ in differs):
        return "newer_inspection_in_another_band"
    if any(day >= f"{year - 1}-01-01" and max(n, count) >= 1.5 * min(n, count) for day, n in differs):
        return "recent_inspection_in_another_band"
    if any(y > year and n > 0 and M.band_of(n) != band for y, n in later):
        return "company_filed_later_in_another_band"
    return "refused_by_a_reader" if sid in READ_AND_HELD else ""


def run(store, data):
    orgs, sites = M.load_atlas(data)
    frame = [s for s in sorted(sites, key=lambda s: s["site_id"]) if in_frame(s)]
    active_sites = [s for s in sites if s["operating_status"] == "active"]
    active = Counter(s["org_id"] for s in active_sites)
    streets = defaultdict(lambda: defaultdict(list))
    for s in active_sites:
        if s["street_address"].strip():
            s["_held"] = M.held_names(s, orgs)
            streets[s["state"]][M.street_key(s["street_address"])].append(s)
    wanted = {k for s in frame for k in keys(s["street_address"], s["city"], s["state"])}
    rows, totals = defaultdict(list), {}
    with ProcessPoolExecutor(5) as pool:
        for name, total, got in pool.map(read, [(p, n, wanted) for p, n in store_names(store).items()]):
            totals[name] = total
            for r in got:
                if r["establishment_name"]:
                    rows[r["state"]].append(r)
    ix = {}
    for state, got in rows.items():
        entries = M.unify(got, "ita")
        for e in entries:
            e["names"] = [e["r"]["establishment_name"]]   # the company name is used only for the shared-street check
        ix[state] = M.index(entries)
    binding = Index(sites, orgs.values())
    insp_site, insp_place = inspections()
    packet, evs, holds, replaced, candidates = [], [], [], [], []
    for s in frame:
        base = dict(site_id=s["site_id"], org_id=s["org_id"], state=s["state"])
        street = s["street_address"].strip()
        if not street or not M.same_street(street, street):
            holds.append(base | dict(reason="no_civic_street" if street else "no_street"))
            continue
        held = M.held_names(s, orgs)
        eq, notes = M.classify(s, held, ix.get(s["state"], ({}, {})))
        got, old = decide(s, eq, notes, active, streets[s["state"]])
        if why := reason(s, got, eq, notes, orgs[s["org_id"]], binding):
            holds.append(base | dict(reason=why))
        else:
            candidates.append((base, s, got[1], old, held))
    wanted, later = defaultdict(list), defaultdict(list)
    for _, s, fill, _, held in candidates:
        r = fill["e"]["r"]
        names = {k for k, v in held.items() if not v.startswith("parent:")} | {M.name_key(r["establishment_name"]), M.name_key(r["company_name"])} - {""}
        for place in places(s["state"], s["city"], s["zip"] or r["zip_code"]):
            wanted[place].append((s["site_id"], tax_number(r["ein"]), names))
    with ProcessPoolExecutor(5) as pool:
        for got in pool.map(read_company, [(p, dict(wanted)) for p in store_names(store)]):
            for sid, year, count in got:
                later[sid].append((year, count))
    for base, s, fill, old, held in candidates:
        r, band = fill["e"]["r"], fill["band"]
        year = filing(r)[0]
        if why := contradicted(s["site_id"], year, M.count_of(fill["e"]), inspected(s, r, held, insp_site, insp_place), later[s["site_id"]]):
            holds.append(base | dict(reason=why))
            continue
        packet.append(base | dict(tier=s["verification_tier"], band=band, filing_year=year, name_match=fill["name_match"], ita_record_id=r["rid"],
                                  establishment_id=r["establishment_id"].removesuffix(".00"), file=r["file"], row=r["row"]))
        evs.append(evidence(s, r, band))
        for e, b, (new_year, new_band) in old:
            replaced.append(dict(site_id=s["site_id"], reason="newer_contradicting_filing", file=e["r"]["file"], row=e["r"]["row"], filing_year=filing(e["r"])[0],
                                 band=b, newer_year=new_year, newer_band=new_band))
    holds.sort(key=lambda h: h["site_id"])
    assert len({(p["file"], p["row"]) for p in packet}) == len(packet), "one filing sizes two sites"
    return packet, evs, holds, replaced, totals, len(frame)


def write(path, rows):
    with path.open("w", newline="") as f:
        w = csv.DictWriter(f, list(rows[0]), lineterminator="\n")
        w.writeheader()
        w.writerows(rows)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--store", type=Path, required=True, help="folder with OSHA's ten yearly Form 300A files as downloaded")
    ap.add_argument("--data", type=Path, default=ROOT / "data")
    ap.add_argument("--out", type=Path, default=HERE)
    ap.add_argument("--first", type=int, default=1, help="first free evidence number")
    a = ap.parse_args()
    packet, evs, holds, replaced, totals, n = run(a.store, a.data)
    for i, e in enumerate(evs, a.first):
        e["evidence_id"] = f"EVD-{i:06d}"
    a.out.mkdir(parents=True, exist_ok=True)
    for name, rows in (("packet.csv", packet), ("evidence_rows.csv", evs), ("holds.csv", holds), ("replaced_filings.csv", replaced)):
        write(a.out / name, rows)
    own = [f"{hashlib.sha256(p.read_bytes()).hexdigest()}  {p.relative_to(ROOT)}" for p in (INSPECTIONS / "establishments.csv", INSPECTIONS / "site_matches.csv")]
    (a.out / "INPUTS.sha256").write_text("".join(ln + "\n" for ln in [ln for ln in SEAL.read_text().splitlines() if STORE_DIR in ln] + own))
    count = lambda key, rows=packet: dict(sorted(Counter(str(r[key]) for r in rows).items()))
    counts = dict(frame_sites=n, filled=len(packet), organizations=len({p["org_id"] for p in packet}), states=len({p["state"] for p in packet}), held=len(holds),
                  replaced_filings=len(replaced), source_rows_read=totals, by_band=count("band"), by_year=count("filing_year"), by_tier=count("tier"),
                  holds=count("reason", holds))
    (a.out / "counts.json").write_text(json.dumps(counts, indent=1) + "\n")
    print(json.dumps(counts, indent=1))


if __name__ == "__main__":
    main()
