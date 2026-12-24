#!/usr/bin/env python3
"""Size bands for active plants from OSHA Form 300A filings that name the plant with a label and the company in their own field (SCHEMA 4.13, v1.24.4).

It covers every state, PIC-18 included, and only plants still without a size. It reuses the matching, reading and hold rules of the two earlier size
batches of the same day and adds the holds a company field needs: a filing or inspection in the same building by another firm or in another band, however
the street is typed; several plants at one street; a label that is not the plant; a headcount that the company also filed for another address; a jump
from the year before; and any filing older than OLDEST, because nearly every size the reviewers refused rested on one. Writes only under --out."""
import argparse
import csv
import difflib
import importlib.util
import io
import json
import re
import sys
import zipfile
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
INSPECTED = HERE.parent / "national-inspection-sizes-2026-12-24"
spec = importlib.util.spec_from_file_location("inspected_sizes", INSPECTED / "build.py")
T = sys.modules["inspected_sizes"] = importlib.util.module_from_spec(spec)
spec.loader.exec_module(T)
F, M = T.F, T.M

BY = "claude-code " + HERE.name
OLDEST = 2025   # the newest filing year: a plant that did not file in it may have closed, shrunk or been sold
PIC18_HOLDS = HERE.parent / "pic18-filing-bands-2026-12-11/holds.csv"
NOT_THE_PLANT = re.compile(r"\b(?:warehouse|distribution|dist|office|offices|sales|logistics|headquarters|hq|corporate|admin\w*|r ?& ?d|research|transport\w*|trucking|"
                           r"fleet|field|staffing|temp\w*|contract\w*|retail|store|service center)\b", re.I)
TOTAL = re.compile(r"\b(?:all|total|combined|consolidated|company ?wide|enterprise|plants|locations|facilities|sites|both)\b", re.I)
# an earlier size batch held the plant for its name alone; any other doubt it had about the plant still stands
NAME_ONLY = {"name_not_held", "later_filing_other_name", "binding_name_not_held", "binding_strict:c:name_not_an_operator_name"}
OLD_FILING = {"stale_over_10_years", "superseded_by_later_filing", "newer_contradicting_filing"}   # said of one filing in the PIC-18 file, not of the plant
MOVED = re.compile(r"\b(?:mov(?:e|es|ed|ing)|sold|divest\w*)\b", re.I)
READ_AND_HELD = {   # sizes a reader doubted for a reason no rule here sees
    "SITE-003714": "The site is a headquarters, and the count may include staff who work elsewhere.",
    "SITE-008184": "The 2025 filing is under Sonoco, the owner before TOPPAN.",
    "SITE-010460": "The filing is for a division sold to Ringmetall in 2026.",
}


def facts(r):
    x = dict(kind="ita", r=r)
    return M.year_of(x), M.count_of(x)


def own_name(held, name):
    return bool(name) and M.name_class(held, [name])[0] in ("exact", "corporate_suffix_only")


def evidence(s, r, band):
    row = F.evidence(s, r, band)
    quote = f"company_name: {r['company_name']}; establishment_name: {r['establishment_name']}; address: {r['street_address']}, {r['city']}, {r['state']} {r['zip_code'][:5]}"
    return row | dict(created_by=BY, claim_detail=row["claim_detail"].partition("quote: ")[0] + "quote: " + quote)


def choose(mine):
    """(the newest filing, '') or (None, why). mine: this company's filings at the street."""
    year = max(facts(r)[0] for r in mine)
    top = [r for r in mine if facts(r)[0] == year]
    if len({M.name_key(r["establishment_name"]) for r in top}) > 1 or len({M.band_of(facts(r)[1]) if facts(r)[1] > 0 else "" for r in top}) > 1:
        return None, "several_filings_at_street_in_newest_year"
    best = max(top, key=lambda r: (r["submitted"], r["row"]))
    return (best, "") if facts(best)[1] > 0 else (None, "newest_filing_has_no_headcount")


def street_words(street):
    """The street's own words: no house number, direction, suffix word or unit."""
    return [w for w in M.street_key(street).split()[1:] if w not in M.DIRS and w not in M.SUFX and len(w) > 1]


def same_house(s, street, city, zip_code):
    """The site's building under any spelling: its city or ZIP, its house number, and one street word alike ("1241 Camphausen", "5250 N Sherman St")."""
    if not M.city_ok(s, city, zip_code):
        return False
    if M.same_street(s["street_address"], street):
        return True
    ours, theirs = M.street_key(s["street_address"]).split(), M.street_key(street).split()
    if not ours or not theirs or M.civic(ours[0]) != M.civic(theirs[0]):
        return False
    a, b = street_words(s["street_address"]), street_words(street)
    return not a or not b or any(difflib.SequenceMatcher(None, x, y).ratio() >= 0.8 for x in a for y in b)


def ours(o, r, held):
    """Is filing o by the company that made the chosen filing r? By tax number, or by the company field; the plant field counts only when that is blank."""
    tax = F.tax_number(o["ein"])
    if tax and tax == F.tax_number(r["ein"]):
        return True
    if o["company_name"]:
        return T.related([o["company_name"]], held, [r["company_name"]])
    return M.name_key(o["establishment_name"]) == M.name_key(r["establishment_name"]) or own_name(held, o["establishment_name"])


def against(r, building, elsewhere, inspected):
    """What another source says against the chosen filing, or ''. building: (filing, is this company) at the same house; elsewhere: (year, headcount, ...)
    of the company's filings at other addresses; inspected: (open date, headcount, is this company) at the same house."""
    year, count = facts(r)
    other = lambda n: n > 0 and T.differs(count, n)
    jump = lambda n: other(n) and max(n, count) >= 1.5 * min(n, count)
    if any(not mine and facts(o)[0] >= year for o, mine in building):
        return "another_company_files_there"
    if any(mine and facts(o)[0] == year and M.name_key(o["establishment_name"]) != M.name_key(r["establishment_name"]) for o, mine in building):
        return "several_filings_in_the_building"
    if any(mine and facts(o)[0] > year and other(facts(o)[1]) for o, mine in building):
        return "newer_filing_in_the_building_disagrees"
    if any(facts(o)[0] == year - 1 and jump(facts(o)[1]) for o, _ in building):   # whoever filed it: a renamed filer can hide a fall
        return "year_before_far_apart"
    if any(day > f"{year}-12-31" and (other(n) or not mine) for day, n, mine in inspected):
        return "newer_inspection_of_another_company_or_band"
    if any(day >= f"{year - 1}-01-01" and jump(n) for day, n, _ in inspected):
        return "recent_inspection_in_another_band"
    if count >= 20 and any((y, n) == (year, count) for y, n, *_ in elsewhere):
        return "same_count_at_another_plant"
    return ""


def looks_like_a_person(s, org, r):
    """The sprint's guard for a person's name. A label that shares a word with the company, the plant or the city is not one."""
    if F.named_person(r["company_name"], org):
        return True
    known = {w for v in (r["company_name"], org["legal_name"], org["trade_names"], s["site_name"], s["city"]) for w in M.squash(v).split() if len(w) > 2}
    return M.personal(r["establishment_name"]) and not known & set(M.squash(r["establishment_name"]).split())


def label_problem(name):
    if TOTAL.search(name):
        return "label_reads_as_a_company_total"
    return "label_is_not_the_plant" if NOT_THE_PLANT.search(name) else ""


def read_near(args):
    """Rows of one file at a frame site's street, or its house number with its city or its ZIP, whatever state or city was typed."""
    path, stored, wanted, houses = args
    zipped = path.suffix == ".zip"
    src, out = zipfile.ZipFile(path) if zipped else path.open("rb"), []
    member = src.namelist()[0] if zipped else ""
    with io.TextIOWrapper(src.open(member) if zipped else src, encoding="utf-8-sig", errors="replace", newline="") as f:
        reader = csv.reader(f)
        head = [h.strip().lower() for h in next(reader)]
        at = {n: head.index(n) for n in F.NEED if n in head}
        for n, row in enumerate(reader, 1):
            if len(row) != len(head):
                continue
            r = dict.fromkeys(F.NEED, "") | {k: row[i].strip() for k, i in at.items()}
            state, key = r["state"].upper(), M.street_key(r["street_address"]).split()
            if key and ((M.civic(key[0]), r["zip_code"][:5]) in houses or any(k in wanted for k in F.keys(r["street_address"], r["city"], state))):
                out.append(r | dict(file=stored, member=member, row=n, rid=r["id"].removesuffix(".00"), state=state, submitted=r["date_submitted"] or r["created_timestamp"]))
    return out


def read_firms(args):
    """(tax number or company text, year, headcount, street key, city) for every filing in one file by a wanted tax number or company text."""
    path, taxes, texts = args
    zipped = path.suffix == ".zip"
    src, out = zipfile.ZipFile(path) if zipped else path.open("rb"), []
    with io.TextIOWrapper(src.open(src.namelist()[0]) if zipped else src, encoding="utf-8-sig", errors="replace", newline="") as f:
        reader = csv.reader(f)
        head = [h.strip().lower() for h in next(reader)]
        at = [head.index(n) for n in ("ein", "company_name", "year_filing_for", "annual_average_employees", "street_address", "city")]
        for row in reader:
            if len(row) != len(head):
                continue
            ein, company, year, count, street, city = (row[i].strip() for i in at)
            hits = {t for t in (F.tax_number(ein),) if t in taxes} | {t for t in (company.upper(),) if t in texts}
            out += [(h, int(year[:4]), M.num(count), M.street_key(street), M.squash(city)) for h in hits]
    return out


def run(store, data):
    orgs, sites = M.load_atlas(data)
    frame = [s for s in sorted(sites, key=lambda s: s["site_id"]) if s["employee_band_site"] in ("", "unknown") and s["operating_status"] == "active"
             and s["verification_tier"] in ("A", "B", "C") and s["country"] in ("", "US") and len(s["state"]) == 2 and M.same_street(s["street_address"], s["street_address"])]
    shared = defaultdict(list)
    for s in sites:
        if s["operating_status"] == "active" and s["street_address"]:
            shared[s["state"], M.street_key(s["street_address"])].append(s)
    earlier = {h["site_id"]: h["reason"] for h in M.rd(T.FILED / "holds.csv")}
    earlier |= {h["site_id"]: h["reason"] for h in M.rd(PIC18_HOLDS) if h["reason"] not in NAME_ONLY | OLD_FILING}
    est = defaultdict(list)
    for e in M.rd(F.INSPECTIONS / "establishments.csv"):
        if e["street"] and e["nr_latest_valid_open_date"]:
            est[e["state"], M.civic((M.street_key(e["street"]).split() or [""])[0])].append(e)
    refused = {h["site_id"] for folder in (T.FILED, INSPECTED) for h in M.rd(folder / "holds.csv") if h["reason"] == "refused_by_a_reader"} | set(READ_AND_HELD)
    wanted, stored = {k for s in frame for k in F.keys(s["street_address"], s["city"], s["state"])}, F.store_names(store)
    houses = {(M.civic(M.street_key(s["street_address"]).split()[0]), s["zip"][:5]) for s in frame if s["zip"]}
    near = defaultdict(list)
    with ProcessPoolExecutor(5) as pool:
        for got in pool.map(read_near, [(p, n, wanted, houses) for p, n in stored.items()]):
            for r in got:
                near[M.civic(M.street_key(r["street_address"]).split()[0])].append(r)
    binding = F.Index(sites, orgs.values())
    insp_site, insp_place = F.inspections()
    candidates, holds = [], []
    for s in frame:
        held, org = M.held_names(s, orgs), orgs[s["org_id"]]
        building = [r for r in near[M.civic(M.street_key(s["street_address"]).split()[0])]
                    if (r["state"] == s["state"] or s["zip"] and r["zip_code"][:5] == s["zip"][:5]) and same_house(s, r["street_address"], r["city"], r["zip_code"])]
        mine = [r for r in building if M.same_street(s["street_address"], r["street_address"]) and own_name(held, r["company_name"])]
        if not mine:
            continue
        base = dict(site_id=s["site_id"], org_id=s["org_id"], state=s["state"])
        r, why = choose(mine)
        if earlier.get(s["site_id"], "name_not_held") not in NAME_ONLY:
            why = "held_before_for_another_reason"
        if s["site_id"] in refused:
            why = "refused_by_a_reader"
        if not why and facts(r)[0] < OLDEST:
            why = f"newest_filing_before_{OLDEST}"
        if not why:
            band = M.band_of(facts(r)[1])
            verdict, note = F.judge(ev := evidence(s, r, band), binding)[:2]
            if verdict == "PASS" and (strict := F.strict_filing_verdict(ev, binding, F.AS_OF)):
                verdict, note = strict
            twin = [o for o in shared[s["state"], M.street_key(s["street_address"])] if o["site_id"] != s["site_id"] and M.city_ok(s, o["city"], o["zip"])]
            why = ("binding_" + note if verdict != "PASS"
                   else "another_atlas_plant_at_street" if twin
                   else "private_looking_filer" if looks_like_a_person(s, org, r)
                   else label_problem(r["establishment_name"]) or F.doubtful_count(r)
                   or ("record_mentions_a_closure_or_move" if T.CLOSED.search(s["notes"] + " " + s["site_name"]) or MOVED.search(s["notes"]) else ""))
        if why:
            holds.append(base | dict(reason=why))
        else:
            candidates.append((base, s, r, band, held, building, ev))
    taxes, texts, places, later, firms = set(), set(), defaultdict(list), defaultdict(list), defaultdict(list)
    for _, s, r, _, held, building, _ in candidates:
        taxes.add(F.tax_number(r["ein"]))
        texts.add(r["company_name"].upper())
        names = {k for k, v in held.items() if not v.startswith("parent:")}
        for place in F.places(s["state"], s["city"], s["zip"] or r["zip_code"]):
            places[place].append((s["site_id"], F.tax_number(r["ein"]), names))
    with ProcessPoolExecutor(5) as pool:
        company = pool.map(F.read_company, [(p, dict(places)) for p in stored])
        firm = pool.map(read_firms, [(p, taxes - {""}, texts) for p in stored])
        for got in company:
            for sid, year, count in got:
                later[sid].append((year, count))
        for got in firm:
            for key, *rest in got:
                firms[key].append(tuple(rest))
    packet, evs = [], []
    for base, s, r, band, held, building, ev in candidates:
        year, count = facts(r)
        here = {M.street_key(o["street_address"]) for o in building}
        elsewhere = [f for key in (F.tax_number(r["ein"]), r["company_name"].upper()) for f in firms.get(key, ()) if f[2] not in here]
        around = [(o, ours(o, r, held)) for o in building]
        seen = [(e["nr_latest_valid_open_date"], M.num(e["nr_in_estab_latest_valid"] or "0"), T.related(T.names_of(e), held, [r["company_name"], r["establishment_name"]]))
                for e in est[s["state"], M.civic(M.street_key(s["street_address"]).split()[0])] if same_house(s, e["street"], e["city"], e["zip"])]
        why = against(r, around, elsewhere, seen) or F.contradicted(s["site_id"], year, count, F.inspected(s, r, held, insp_site, insp_place), later[s["site_id"]])
        if why:
            holds.append(base | dict(reason=why))
            continue
        packet.append(base | dict(tier=s["verification_tier"], band=band, filing_year=year, plant_field=r["establishment_name"], ita_record_id=r["rid"], file=r["file"], row=r["row"]))
        evs.append(ev)
    holds.sort(key=lambda h: h["site_id"])
    assert len({(p["file"], p["row"]) for p in packet}) == len(packet), "one filing sizes two sites"
    return packet, evs, holds, len(frame)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--store", type=Path, required=True, help="folder with OSHA's ten yearly Form 300A files as downloaded")
    ap.add_argument("--data", type=Path, default=ROOT / "data")
    ap.add_argument("--out", type=Path, default=HERE)
    ap.add_argument("--first", type=int, default=1, help="first free evidence number")
    a = ap.parse_args()
    packet, evs, holds, n = run(a.store, a.data)
    for i, e in enumerate(evs, a.first):
        e["evidence_id"] = f"EVD-{i:06d}"
    a.out.mkdir(parents=True, exist_ok=True)
    for name, rows in (("packet.csv", packet), ("evidence_rows.csv", evs), ("holds.csv", holds)):
        F.write(a.out / name, rows)
    (a.out / "INPUTS.sha256").write_text((T.FILED / "INPUTS.sha256").read_text())
    pic18 = {s["site_id"] for s in M.load_atlas(a.data)[1] if s["state"] == "OH" and s["county"] in M.PIC18}
    count = lambda key, rows=packet: dict(sorted(Counter(str(r[key]) for r in rows).items()))
    counts = dict(sites_with_a_street=n, with_a_matching_company_field=len(packet) + len(holds), filled=len(packet), in_pic18=sum(p["site_id"] in pic18 for p in packet),
                  organizations=len({p["org_id"] for p in packet}), states=len({p["state"] for p in packet}), held=len(holds), by_band=count("band"), by_tier=count("tier"),
                  by_year=count("filing_year"), holds=count("reason", holds))
    (a.out / "counts.json").write_text(json.dumps(counts, indent=1) + "\n")
    print(json.dumps(counts, indent=1))


if __name__ == "__main__":
    main()
