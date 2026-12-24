#!/usr/bin/env python3
"""Size bands for active plants outside PIC-18 from OSHA inspection headcounts (SCHEMA 1 R13 source 2), where no Form 300A filing set one.

The headcounts are the ones already in the repository (tasks/osha-spine-2026-11-01). OSHA's ten yearly Form 300A files are read only to hold a size back:
a filing at the street, or by the company in the city, that is as new and gives another band, or that shows another company there. Writes only under --out."""
import argparse
import csv
import importlib.util
import json
import re
import sys
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
FILED = HERE.parent / "national-size-bands-2026-12-24"
spec = importlib.util.spec_from_file_location("filed_sizes", FILED / "build.py")
F = sys.modules["filed_sizes"] = importlib.util.module_from_spec(spec)
spec.loader.exec_module(F)
M = F.M
from check_evidence_binding import filing_words  # noqa: E402

BY = "claude-code " + HERE.name
FAMILY = "OSHA inspection"
BANDS = ("1-9", "10-49", "50-99", "100-249", "250-499", "500-999", "1000-4999", "5000+")
CLOSED = re.compile(r"\b(?:clos(?:ed|ing|ure)|shut(?:ting)? down|relocat\w+|moved (?:to|from)|consolidat\w+|vacat\w+|bankrupt\w*|liquidat\w+|idled|ceas\w+)\b", re.I)
READ_AND_HELD = {   # sizes a reader refused or doubted for a reason no rule here sees
    "SITE-006032": "Hood Packaging's own plant list, last edited in March 2025, no longer has Grand Forks.",
    "SITE-002850": "The parent filed for bankruptcy in 2023, and a union vote and a benefit plan show a much smaller plant than 53 people.",
}
APART = 1.25   # a filing a year older in another band holds a size when the counts differ by a quarter: the inspection may cover one shift or building


def headcount(e):
    return M.num(e["nr_in_estab_latest_valid"] or "0")


def names_of(e):
    return [e["name"], *filter(None, e["name_variants"].split(";"))]


def related(names, held, own):
    """The filer is this company under some name: a held name, the inspected name, or a name that contains all the words of either.
    A recorded parent counts too, so a parent's filing can hold a size back but never set one."""
    if M.name_class(held, names)[0] != "not_held" or {M.name_key(n) for n in names} & {M.name_key(n) for n in own}:
        return True
    words = [set(filing_words(n)) for n in names if n]
    known = [set(filing_words(n)) for n in [*own, *(k for k, v in held.items() if not v.startswith("parent:"))]]
    return any(k and (k <= w or w and w <= k) for k in known for w in words)


def evidence(s, e, band):
    day = e["nr_latest_valid_open_date"]
    quote = f"{e['name']}, {e['street']}, {e['city']}, {e['state']} {e['zip']}"
    return dict(evidence_id="", record_table="sites", record_id=s["site_id"], claim_type="size_band",
                claim_detail=f"employee_band_site={band}; {FAMILY}, filing year {day[:4]}; quote: {quote}", source_class="government_filing",
                source_ref=f"{FAMILY} {e['nr_latest_valid_activity_nr']} opened {day}", observed_date=day, tier_effect="supports_B", created_by=BY,
                notes=f"Read {F.AS_OF} from tasks/{F.INSPECTIONS.name}/establishments.csv, row {e['est_key']}.", address_role="")


def differs(count, other):
    return M.band_of(count) != M.band_of(other)


def against(e, count, filed, company, inspected):
    """What another OSHA source says against the headcount, or ''. filed: (year, count, is this company, tax number, contradicts itself) at the plant;
    company: (year, count) in the city; inspected: (date, count, is this company) at the plant."""
    day, year = e["nr_latest_valid_open_date"], int(e["nr_latest_valid_open_date"][:4])
    apart = lambda n, ratio: n > 0 and differs(count, n) and max(n, count) >= ratio * min(n, count)
    own = [f for f in filed if f[2]]
    if any(y >= year and n > 0 and differs(count, n) for y, n, _, _, bad in own if not bad):
        return "filing_as_new_in_another_band"
    if any(y >= year - 1 and n > 0 and differs(count, n) for y, n, _, _, bad in own if bad):
        return "filing_that_contradicts_itself_disagrees"
    if any(y == year - 1 and apart(n, APART) for y, n, _, _, _ in own):
        return "filing_a_year_older_far_apart"
    before, after = ({tax for y, _, _, tax, _ in own if tax and (y > year) == late} for late in (False, True))
    if before and after and not before & after:
        return "tax_number_changed_since"
    other = max((y for y, _, mine, _, _ in filed if not mine), default=0)
    if other >= year and other > max((y for y, *_ in own), default=0):
        return "another_company_filed_later"
    if any(d > day and not mine for d, _, mine in inspected):
        return "another_company_inspected_later"
    if any(mine and d[:4] >= str(year - 1) and apart(n, 1.5) for d, n, mine in inspected):
        return "inspections_disagree"
    if any(y >= year and n > 0 and differs(count, n) for y, n in company):
        return "company_filed_later_in_another_band"
    return ""


def same_building(s, street, city, zip_code):
    """The site's street, or its house number in its city under another spelling of the street."""
    if not M.city_ok(s, city, zip_code):
        return False
    ours, theirs = M.street_key(s["street_address"]).split(), M.street_key(street).split()
    return M.same_street(s["street_address"], street) or bool(ours and theirs and M.civic(ours[0]) == M.civic(theirs[0]))


def run(store, data):
    orgs, sites = M.load_atlas(data)
    frame = [s for s in sorted(sites, key=lambda s: s["site_id"]) if F.in_frame(s) and M.same_street(s["street_address"], s["street_address"])]
    est = [e for e in M.rd(F.INSPECTIONS / "establishments.csv") if e["street"]]
    by_street, by_name, shared = defaultdict(list), defaultdict(list), defaultdict(list)
    for e in est:
        by_street[e["state"], M.street_key(e["street"])].append(e)
        by_name[M.name_key(e["name"])].append(e)
    for s in sites:
        if s["operating_status"] == "active" and s["street_address"]:
            shared[s["state"], M.street_key(s["street_address"])].append(s)
    binding = F.Index(sites, orgs.values())
    earlier = {h["site_id"]: h["reason"] for h in M.rd(FILED / "holds.csv")}
    candidates, holds = [], []
    in_state = defaultdict(list)
    for e in est:
        in_state[e["state"]].append(e)
    for s in frame:
        held = M.held_names(s, orgs)
        here = [e for e in by_street[s["state"], M.street_key(s["street_address"])] if M.same_street(s["street_address"], e["street"]) and M.city_ok(s, e["city"], e["zip"])]
        mine = [e for e in here if headcount(e) > 0 and M.name_class(held, [e["name"]])[0] not in ("not_held", "parent_name_lead")]
        if not mine:
            continue
        e = max(mine, key=lambda e: (e["nr_latest_valid_open_date"], e["est_key"]))
        count, base = headcount(e), dict(site_id=s["site_id"], org_id=s["org_id"], state=s["state"])
        band = M.band_of(count)
        verdict, why = F.judge(ev := evidence(s, e, band), binding)[:2]
        if verdict == "PASS" and (strict := F.strict_filing_verdict(ev, binding, F.AS_OF)):
            verdict, why = strict
        seen = [BANDS.index(b) for b in e["bands_seen"].split(";") if b in BANDS]
        twin = [o for o in shared[s["state"], M.street_key(s["street_address"])] if o["site_id"] != s["site_id"] and M.city_ok(s, o["city"], o["zip"])]
        total = [o for o in by_name[M.name_key(e["name"])] if count >= 50 and headcount(o) == count and M.squash(o["city"]) != M.squash(e["city"])]
        hold = ("refused_by_a_reader" if s["site_id"] in READ_AND_HELD or earlier.get(s["site_id"]) == "refused_by_a_reader"
                else "older_than_ten_years" if e["nr_latest_valid_open_date"] < F.CUTOFF
                else "binding_" + why if verdict != "PASS"
                else "private_looking_name" if F.named_person(e["name"], orgs[s["org_id"]])
                else "count_under_10_or_over_999" if not 10 <= count <= 999
                else "several_establishments_at_street" if earlier.get(s["site_id"]) == "ita_multiple_establishments_at_street" or twin
                else "inspections_disagree" if seen and max(seen) - min(seen) > 1
                else "same_count_at_another_plant" if total
                else "record_mentions_a_closure_or_move" if CLOSED.search(s["notes"] + " " + s.get("site_name", ""))
                else "")
        if hold:
            holds.append(base | dict(reason=hold))
        else:
            candidates.append((base, s, e, band, held, here, ev))
    wanted = {k for _, s, *_ in candidates for k in F.keys(s["street_address"], s["city"], s["state"])}
    filed, near, company, stored = defaultdict(list), defaultdict(list), defaultdict(list), F.store_names(store)
    with ProcessPoolExecutor(5) as pool:
        for _, _, got in pool.map(F.read, [(p, n, wanted) for p, n in stored.items()]):
            for r in got:
                if r["establishment_name"]:
                    filed[r["state"]].append(r)
    at_plant = {}
    for _, s, e, _, held, _, _ in candidates:
        rows = []
        for r in filed[s["state"]]:
            if same_building(s, r["street_address"], r["city"], r["zip_code"]):
                mine = related([r["establishment_name"], r["company_name"]], held, names_of(e))
                if mine or M.same_street(s["street_address"], r["street_address"]):
                    x = dict(kind="ita", r=r)
                    rows.append((M.year_of(x), M.count_of(x), mine, F.tax_number(r["ein"]), M.count_of(x) > 0 and bool(F.doubtful_count(r))))
        at_plant[s["site_id"]] = rows
        names = {k for k, v in held.items() if not v.startswith("parent:")} | {M.name_key(n) for n in names_of(e)} - {""}
        for tax in {tax for _, _, mine, tax, _ in rows if mine and tax} or {""}:
            for place in F.places(s["state"], s["city"], s["zip"] or e["zip"]):
                near[place].append((s["site_id"] + "|" + tax, tax, names))
    with ProcessPoolExecutor(5) as pool:
        for got in pool.map(F.read_company, [(p, dict(near)) for p in stored]):
            for sid, year, count in got:
                company[sid.partition("|")[0]].append((year, count))
    packet, evs = [], []
    for base, s, e, band, held, here, ev in candidates:
        own, rows, count = names_of(e), at_plant[s["site_id"]], headcount(e)
        others = [(o["latest_inspection"], headcount(o), mine) for o in in_state[s["state"]] if o is not e and same_building(s, o["street"], o["city"], o["zip"])
                  for mine in [related(names_of(o), held, own)] if mine or o in here]
        if why := against(e, count, rows, company[s["site_id"]], others):
            holds.append(base | dict(reason=why))
            continue
        agree = any(mine and n > 0 and not bad and not differs(count, n) and abs(y - int(e["nr_latest_valid_open_date"][:4])) <= 1 for y, n, mine, _, bad in rows)
        packet.append(base | dict(tier=s["verification_tier"], band=band, inspection=e["nr_latest_valid_activity_nr"], opened=e["nr_latest_valid_open_date"],
                                  est_key=e["est_key"], a_filing_within_a_year_agrees="yes" if agree else ""))
        evs.append(ev)
    holds.sort(key=lambda h: h["site_id"])
    assert len({p["inspection"] for p in packet}) == len(packet), "one inspection sizes two sites"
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
    (a.out / "INPUTS.sha256").write_text((FILED / "INPUTS.sha256").read_text())
    count = lambda key, rows=packet: dict(sorted(Counter(str(r[key]) for r in rows).items()))
    counts = dict(sites_with_a_street=n, with_a_matching_inspection=len(packet) + len(holds), filled=len(packet), organizations=len({p["org_id"] for p in packet}),
                  states=len({p["state"] for p in packet}), held=len(holds), by_band=count("band"), by_tier=count("tier"),
                  by_year=dict(sorted(Counter(p["opened"][:4] for p in packet).items())), filing_agrees=sum(p["a_filing_within_a_year_agrees"] == "yes" for p in packet),
                  holds=count("reason", holds))
    (a.out / "counts.json").write_text(json.dumps(counts, indent=1) + "\n")
    print(json.dumps(counts, indent=1))


if __name__ == "__main__":
    main()
