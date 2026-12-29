#!/usr/bin/env python3
"""Turn checked "plant missing from the Atlas" readings into new plant records. Used by every batch from the third on: run it through the batch's own check.py.

OSHA_BATCH names the batch's folder under tasks/. Its batch.json holds what differs between batches:
  {"read": the day the readers read the pages, "built": the day the batch is built, "reviewed": {plant id: [hold reason, what a reviewer saw on the page]}}

filers   reads OSHA's files again and writes filers.csv: each plant's OSHA establishment number, and at how many other addresses its company files.
collect  reads the checked lanes, finds each plant's OSHA filings, asks the Census geocoder, and saves checked.csv, filings.csv, geo_request.csv,
         geo_response.csv, sources.csv and INPUTS.sha256 in this folder. It and filers are the only steps that read files outside the repository.
trim     writes checked.csv from the full readings, which stay in the private store: a page's words are published only where they were found again on the saved page.
         A batch with FILED_NAMES.csv (SCHEMA 4.13, v1.24.16) also gives a held company the filed name that two readers of other model families called its own.
mint     reads only this folder and a data directory, and writes packet.csv, holds.csv, evidence_rows.csv and site_rows.csv; --apply also adds the
         rows to the data directory. The evidence gate itself judges every row, and a plant with any row that does not pass is held whole."""
import argparse
import csv
import hashlib
import io
import json
import os
import re
import shutil
import subprocess
import sys
import zipfile
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor
from datetime import date
from difflib import SequenceMatcher
from functools import lru_cache
from pathlib import Path
from urllib.parse import urlsplit

HERE = Path(os.environ["OSHA_BATCH"]).resolve()
ROOT = Path(__file__).resolve().parents[2]
TASKS = ROOT / "tasks"
BATCH = json.loads((HERE / "batch.json").read_text(encoding="utf-8"))
sys.path[:0] = [str(ROOT / "scripts")]
import atlas as A  # noqa: E402
import batch_check as C  # noqa: E402
from check_evidence_binding import Index, family_of_text, ita_citation, ita_entry_result, ita_prints, judge, strict_filing_verdict  # noqa: E402

csv.field_size_limit(10**9)
for slow in ("street_key", "name_key", "squash", "notes_candidate_key", "domain_key"):   # the same strings are keyed for every candidate
    setattr(A, slow, lru_cache(None)(getattr(A, slow)))
BY = "claude-code " + HERE.name
READ, BUILT, REVIEWED = BATCH["read"], BATCH["built"], BATCH["reviewed"]
AS_OF = date.fromisoformat(BUILT)
STORE_DIR = "raw/osha/2026-11-22-archive-snapshot/raw/ita/"
SEAL = TASKS / "pic18-size-10yr-2026-11-23/INPUTS.sha256"
NAMED = HERE / "names.csv"   # a second model family's reading of the filed names, for a batch that has plants filed under another name
READINGS = HERE / "FILED_NAMES.csv"   # two readings of each filed name that a held company does not go by yet, for a batch that has such plants
VISITS = TASKS / "osha-spine-2026-11-01/establishments.csv"   # OSHA inspections already in the repository, to 2026-10-30
LABEL = re.compile(r"\b(?:warehouse|distribution|office|offices|headquarters|hq|corporate)\b", re.I)
FIPS = TASKS / "census-geocode-2026-11-16/counties.txt"
YEARS = ("2025", "2024", "2023")
BANDS = ((9, "1-9"), (49, "10-49"), (99, "50-99"), (249, "100-249"), (499, "250-499"), (999, "500-999"), (4999, "1000-4999"), (10**9, "5000+"))
CLASS_MAX = {"1": 19, "21": 99, "2": 249, "22": 249}   # OSHA's size class is the year's peak headcount: an average cannot be above it
NAICS_RING = (("326", "1"), ("325211", "1"), ("325", "2"), ("562920", "3"))   # SCHEMA section 2.2
# The Census Bureau's 2022 titles. OSHA's own phrase is the filer's pick from an index list, and often names a product the plant does not make ("Awnings" for a bottle plant).
TITLE = {
    "325211": "Plastics Material and Resin Manufacturing",
    "325212": "Synthetic Rubber Manufacturing",
    "325220": "Artificial and Synthetic Fibers and Filaments Manufacturing",
    "325510": "Paint and Coating Manufacturing",
    "325520": "Adhesive Manufacturing",
    "325991": "Custom Compounding of Purchased Resins",
    "326111": "Plastics Bag and Pouch Manufacturing",
    "326112": "Plastics Packaging Film and Sheet (including Laminated) Manufacturing",
    "326113": "Unlaminated Plastics Film and Sheet (except Packaging) Manufacturing",
    "326121": "Unlaminated Plastics Profile Shape Manufacturing",
    "326122": "Plastics Pipe and Pipe Fitting Manufacturing",
    "326130": "Laminated Plastics Plate, Sheet (except Packaging), and Shape Manufacturing",
    "326140": "Polystyrene Foam Product Manufacturing",
    "326150": "Urethane and Other Foam Product (except Polystyrene) Manufacturing",
    "326160": "Plastics Bottle Manufacturing",
    "326191": "Plastics Plumbing Fixture Manufacturing",
    "326199": "All Other Plastics Product Manufacturing",
    "326211": "Tire Manufacturing (except Retreading)",
    "326212": "Tire Retreading",
    "326220": "Rubber and Plastics Hoses and Belting Manufacturing",
    "326291": "Rubber Product Manufacturing for Mechanical Use",
    "326299": "All Other Rubber Product Manufacturing",
}
CHECKED = ("id", "lane", "verdict", "fact", "check", "check_note", "org_id", "site_id", "company_name", "website", "owner", "what_it_makes", "ring", "processes", "url", "quote", "page_sha256",
           "place_url", "place_quote", "place_page_sha256", "note", "closing_note", "second_family", "second_family_reason")
FILING = ("id", "year", "file", "member", "row", "record_id", "establishment_name", "company_name", "street_address", "city", "state", "zip_code", "naics_code", "industry_description",
          "size", "annual_average_employees", "as_listed")
HOLD = ("id", "verdict", "reason", "settled_by", "detail", "establishment_name", "company_name", "city", "state", "zip")
PACKET = ("id", "verdict", "tier", "site_id", "org_id", "new_org", "website_not_recorded", "also_queued_in", "site_name", "street_address", "city", "state", "zip", "county", "ring", "naics", "band", "filing_year", "read_as_making", "processes_read", "url", "quote", "page_sha256", "place_url", "place_quote", "place_page_sha256")
WAITING = ("url", "quote", "record_id", "claim_type", "claim_detail", "page_sha256")
LOG = ("date", "entity", "decision", "rule_cited", "researcher", "notes")
DEDUPE = ("id", "query_domain", "query_name", "query_street", "query_city", "query_state", "query_zip", "stop_at_step", "hits")
FILER = ("id", "establishment_id", "other_addresses", "other_in_town", "hours")
QUEUED = ("id", "queue", "org_id", "name", "street", "zip")
# The lanes' words -> AGENTS.md section 2 rule 8, and the fact each verdict owes when the reader left none.
VERDICT = {"plant": ("VERIFIED", ""), "plant_likely": ("STILL_UNCERTAIN", "a page that says what is made at this address"), "unknown": ("STILL_UNCERTAIN", "a page that says what this company does at this address"),
           "not_a_plant": ("REJECT", "a page shows that nothing polymer is made at this address"), "out_of_scope": ("REJECT", "what it makes is not a polymer product"),
           "gone": ("STILL_UNCERTAIN", "a dated record that production ended, and a Form 5500 check at the address: this batch closes nothing"), "held": ("DUPLICATE_OF", "")}
# Why a VERIFIED reading still does not load, and the fact or ruling that would settle it.
SETTLES = {
    "not_read_twice": "a second reader's check of the row", "a_closing_or_layoff_is_noted": "a dated source that shows the plant open, or its closing", "a_quote_is_missing": "the page's own words, for what is made and for where", "second_family_not_read": "a reading by a second model family", "second_family_wrong": "a page that settles the second reader's objection",
    "second_family_unsupported": "a page that meets the reader's objection: one that calls this address a factory, or shows that polymer products are most of what the company makes", "second_family_cannot_tell": "a readable copy of the page", "no_filing_found_at_the_street": "a federal filing at this street",
    "newest_filing_before_2024": "a 2024 or later filing, or a dated page that shows the plant running", "another_company_files_there": "which company runs the plant now",
    "filed_name_not_on_the_company_record": "proof that the filed name is the held company's own name, or that of a subsidiary with its own record",
    "filing_cited_for_another_record": "whether the record that already cites this filing, or this OSHA establishment number, is the same plant", "several_filings_at_the_street": "whether the filings are one plant or two",
    "page_is_not_the_companys_own": "saved pages on the company's own website, one that places a factory here and one that shows it makes mainly polymer products (one page may do both)",
    "another_queue_names_another_company": "which of the two companies runs the plant", "contact_detail_in_the_quote": "a quote without a contact detail", "company_record_not_found": "the right company record", "company_may_be_held": "whether the listed record is this company",
    "company_record_not_active": "the company record's present status", "street_not_plain": "a plain street address", "street_spelled_another_way": "whether the filing's street is the listed street",
    "street_held": "whether the listed record is this plant", "company_has_a_plant_in_town": "whether the company's held plant in town is this one", "name_held_in_town": "whether the listed plant is this one",
    "street_in_a_note": "whether the listed record is this plant", "twice_in_this_batch": "whether the two filings are one plant", "ring_differs_from_the_filed_code": "a ring ruling: the page and the filed industry code disagree",
    "ohio_county_not_settled": "the county, from a parcel record or an exact geocoder answer", "no_shard_for_the_state": "an owner ruling on where such a plant is filed",
    "gate_refuses_the_row": "an owner ruling: the evidence gate has no passing route for this row", "filed_code_is_not_a_makers_code": "a source other than the filing for what it makes", "filed_as_an_office_or_warehouse": "a filing or page that shows production at this address",
    "page_not_read_again": "the company's page, read again and saved", "page_gives_another_address": "which address is the plant's", "address_not_confirmed": "a page that shows this street, or an exact Census answer",
    "a_reviewer_doubts_the_address": "a page that shows production at this address", "a_reviewer_doubts_the_company": "a page that shows that polymer products are most of what the company makes",
    "page_does_not_say_which_plant": "a page that gives this street: it names only the town, where the company files from the listed address too", "next_batch": "room under the cap of 1,000 evidence rows"}
if unknown := {why for why, _ in REVIEWED.values()} - SETTLES.keys():
    raise SystemExit("batch.json holds a plant for a reason that no rule names: " + ", ".join(sorted(unknown)))
RULINGS = ("gate_refuses_the_row", "filed_name_not_on_the_company_record")
PAGE = ("page_not_read_again", "page_gives_another_address", "address_not_confirmed", "a_reviewer_doubts_the_address", "a_reviewer_doubts_the_company", "page_does_not_say_which_plant")   # asked only of plants that both model families confirmed
CONTACT = re.compile(r"[\w.+-]+@[\w-]+\.\w+|\(?\b\d{3}\)?[ .-]\d{3}[ .-]\d{4}\b")
REMOVED = "[contact removed]"   # the repository is public: no phone number or email from a page is kept
KEPT = "[in the private store]"   # nor a page's words that no check here reads: they can name a person
SEEN = (("quote", "makes"), ("place_quote", "place"))   # each quote in checked.csv and its result in reread.csv
CLOSING = re.compile(r"\b(?:clos(?:ed|ing|ure|es)|shut(?:s|ting)?[ -]?down|shutter(?:ed|ing)|lay-?offs?|laid off|WARN|ceas\w+|winding down|bankrupt\w*|chapter 11|liquidat\w+|idled?|vacat\w+)\b[^.;]{0,90}")
SUFFIX = re.compile(r"[,\s]+(?:inc|incorporated|llc|l\.l\.c|corp|corporation|co|company|ltd|limited|lp|l\.p|llp|plc)\.?$", re.I)
WORDS = dict(st="street", str="street", rd="road", ave="avenue", av="avenue", dr="drive", blvd="boulevard", ln="lane", pkwy="parkway", hwy="highway", ct="court", cir="circle", pl="place", n="north",
             s="south", e="east", w="west", ste="suite", rte="route", rt="route", ne="northeast", nw="northwest", se="southeast", sw="southwest", tr="trail", trl="trail", ter="terrace", indl="industrial")
ORDINAL = dict(first="1", second="2", third="3", fourth="4", fifth="5", sixth="6", seventh="7", eighth="8", ninth="9", tenth="10")
PLAIN = {"street", "road", "avenue", "drive", "boulevard", "lane", "parkway", "highway", "court", "circle", "place", "north", "south", "east", "west", "northeast", "northwest", "southeast", "southwest",
         "way", "trail", "terrace", "us", "state", "county", "route", "suite", "unit", "building", "bldg"}
KINDS = {"street", "road", "avenue", "drive", "boulevard", "lane", "parkway", "highway", "court", "circle", "place", "trail", "terrace", "way"}
DIRECTIONS = {"north", "south", "east", "west", "northeast", "northwest", "southeast", "southwest"}

PLACES = set("""alabama alaska arizona arkansas california colorado connecticut delaware florida georgia hawaii idaho illinois indiana iowa kansas kentucky louisiana maine maryland massachusetts michigan minnesota
    mississippi missouri montana nebraska nevada new hampshire jersey mexico york north south east west carolina dakota ohio oklahoma oregon pennsylvania rhode island tennessee texas utah vermont virginia washington
    wisconsin wyoming usa us city town al ak az ar ca co ct de fl ga hi id il in ia ks ky la me md ma mi mn ms mo mt ne nv nh nj nm ny nc nd oh ok or pa ri sc sd tn tx ut vt va wa wv wi wy""".split())
TRADE = set("""plastic plastics polymer polymers rubber resin resins composite composites foam packaging products product molding moulding extrusion extrusions coatings adhesives manufacturing mfg industries industrial
    company plant facility factory division operations main headquarters corporate office warehouse building the and of 1 2 3 4 5""".split())


def table(path):
    with open(path, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def write(path, columns, rows):
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, columns, lineterminator="\n", extrasaction="ignore")
        w.writeheader()
        w.writerows(rows)


def append(path, rows):
    """New rows go last and no row already there moves: every new id is above the highest one in use."""
    with open(path, newline="", encoding="utf-8") as f:
        columns = next(csv.reader(f))
    with open(path, "a", newline="", encoding="utf-8") as f:
        csv.DictWriter(f, columns, lineterminator="\n", extrasaction="ignore").writerows(rows)


def zip5(z):
    return re.sub(r"\D", "", z or "")[:5].zfill(5) if (z or "").strip() else ""


def street(text):
    """(house number, the street's own words): tolerant of abbreviations, directions, street types and units."""
    words = re.sub(r"[^a-z0-9 ]", " ", (text or "").lower().replace("-", " ")).split()
    if not words or not words[0][0].isdigit():
        return "", ()
    rest = [re.sub(r"^(\d+)(?:st|nd|rd|th)$", r"\1", ORDINAL.get(w, WORDS.get(w, w))) for w in words[1:]]   # "58", "58th": one street
    for i, w in enumerate(rest):
        if i and w in ("suite", "unit", "building", "bldg", "door", "dock"):
            rest = rest[:i]
            break
    return re.sub(r"[a-z]+$", "", words[0]), tuple(w for w in rest if w not in PLAIN) or tuple(rest)


def same_street(a, b):
    (n, x), (m, y) = street(a), street(b)
    return bool(n and n == m and (set(x) & set(y) or SequenceMatcher(None, "".join(x), "".join(y)).ratio() >= .75))


def whole(text):
    """A line's every word but its street type and direction, which clash() compares: "State Fair" is not "County Fair", nor "Oak Grove" "Oak Orchard"."""
    words = [WORDS.get(w, w) for w in re.findall(r"[a-z0-9]+", re.sub(r"\bu\.\s?s\.", "us", text.lower()))]
    end = next((i for i, w in enumerate(words) if i > 1 and w in ("suite", "unit", "building", "bldg", "door", "dock")), len(words))
    return [w for w in words[:end] if w not in KINDS | DIRECTIONS]


def clash(a, b):
    """True when two lines for one house number state different street types or directions: "Corporate Dr" and "Corporate Ave". One that is left out is no clash."""
    kinds, ways = [], []
    for line in (a, b):
        words = [WORDS.get(w, w) for w in re.findall(r"[a-z0-9]+", line.lower().replace(".", ""))[1:]]
        kinds.append([w for w in words if w in KINDS][-1:])
        ways.append({w for w in words if w in DIRECTIONS})
    return all(kinds) and kinds[0] != kinds[1] or all(ways) and not ways[0] & ways[1]


def telling(key, city):
    """False for a name that is only a place or only trade words: "Port Huron" or "Plastics Plant" is never a company match."""
    words = set(key.split())
    return len(key) > 3 and not words <= set(A.name_key(city).split()) | PLACES and not words <= TRADE


def readable(text):
    """OSHA filers often type in capitals. Only all-capital or all-small text is recased."""
    text = " ".join(text.split()).strip(" ,")
    if text != text.upper() and text != text.lower():
        return text
    keep = {"N", "S", "E", "W", "NE", "NW", "SE", "SW", "US", "SR", "CR", "FM", "II", "III", "IV", "USA", "LLC", "LLP", "LP", "PBI"}
    def word(w):
        bare = w.strip(".,#").upper()
        if bare in keep:
            return w.upper()
        w = w.lower()
        return w if re.match(r"\d+(st|nd|rd|th)\b", w) else re.sub(r"[a-z]", lambda m: m[0].upper(), w, count=1) if not w[:1].isdigit() else w.upper()
    return " ".join(word(w) for w in text.split())


def short(name):
    while SUFFIX.search(name):
        name = SUFFIX.sub("", name)
    return name.strip(" ,")


def band(row, hours="", seen=()):
    """The headcount band, or 'unknown' (SCHEMA 4.5) where the filing gives none, or where its size class, its hours or an inspection contradict it.
    seen: [(day, headcount)] of OSHA inspections of the company at this address. The tests are those of tasks/national-size-bands-2026-12-24."""
    try:
        n = int(float(row["annual_average_employees"] or 0))
    except ValueError:
        return "unknown"
    if n < 1 or n > CLASS_MAX.get(row["size"].removesuffix(".0"), 10**9) or float(hours or 0) and not 1000 <= float(hours) / n <= 3500:
        return "unknown"
    of = lambda count: next(b for top, b in BANDS if count <= top)
    if any(of(c) != of(n) and (day > f"{row['year']}-12-31" or day >= f"{int(row['year']) - 1}-01-01" and max(n, c) >= 1.5 * min(n, c)) for day, c in seen):
        return "unknown"
    return of(n)


# ---------------------------------------------------------------- collect

def sealed(store):
    """{year: (file on disk, its name in the shared raw store)}, matched by hash, so a renamed or changed file cannot pass."""
    names = {h: p for h, p in (ln.split("  ", 1) for ln in SEAL.read_text().splitlines()) if p.startswith(STORE_DIR)}
    out = {}
    for p in sorted(store.iterdir()):
        year = next((y for y in YEARS if f"Summary_Data_{y}" in p.name and p.suffix != ".sha256"), None)
        if year:
            h = hashlib.sha256(p.read_bytes()).hexdigest()
            out[year] = (p, names[h], h)
    assert set(out) == set(YEARS), "an OSHA file is missing"
    return out


def filings(files, wanted):
    """Every filing at a wanted house number and ZIP. wanted: {(house number, ZIP): [plant]}."""
    out = []
    for year, (path, stored, _) in files.items():
        zipped = path.suffix == ".zip"
        src = zipfile.ZipFile(path) if zipped else path.open("rb")
        member = next(n for n in src.namelist() if n.lower().endswith(".csv")) if zipped else ""
        with io.TextIOWrapper(src.open(member) if zipped else src, encoding="utf-8-sig", errors="replace", newline="") as f:
            reader = csv.reader(f)
            head = [h.strip().lower() for h in next(reader)]
            for n, cells in enumerate(reader, 1):
                if len(cells) != len(head):
                    continue
                r = dict(zip(head, (c.strip() for c in cells)))
                for plant in wanted.get((street(r["street_address"])[0], zip5(r["zip_code"])), ()):
                    if not same_street(plant["street"], r["street_address"]):
                        continue
                    out.append({k: r.get(k, "") for k in FILING} | dict(id=plant["id"], year=year, file=stored, member=member, row=n, record_id=r["id"].removesuffix(".00"),
                                                                        state=r["state"].upper(), zip_code=zip5(r["zip_code"]),
                                                                        as_listed="yes" if A.street_key(plant["street"]) == A.street_key(r["street_address"]) else ""))
    return sorted(out, key=lambda r: (r["id"], -int(r["year"]), r["row"]))


def collect(a):
    here = a.folder
    listed = [row for f in a.listed for row in json.loads(f.read_text())]   # an id is a place in the lists, joined in the order given
    rows, seen, pages = [], set(), {}
    closings = json.loads(a.closings.read_text()) if a.closings else {}
    done = {r["id"] for f in TASKS.glob("osha-plants-*/packet.csv") if f.parent not in (here, HERE) for r in table(f)}
    for lane in sorted(a.lanes.glob("*.json")):
        for r in json.loads(lane.read_text())["rows"]:
            if r["id"] in seen or r["id"] in done or not r["id"].startswith("ITA-"):
                continue
            seen.add(r["id"])
            r["verdict"], owed = VERDICT[r["verdict"]]
            r["fact"] = "" if r["verdict"] == "VERIFIED" else r.get("site_id") if r["verdict"] == "DUPLICATE_OF" else "; ".join(x for x in (owed, r.get("note") or "") if x)
            got = dict(r, lane=lane.stem, owner=(r.get("owner") or {}).get("name", "") if isinstance(r.get("owner"), dict) else r.get("owner") or "", processes=";".join(r.get("processes") or []))
            noted = CLOSING.search(" ".join(str(r.get(k) or "") for k in ("note", "check_note")))
            got["closing_note"] = closings.get(r["id"], "") or (noted[0] if noted else "")   # any word of a closing holds the plant, even one that a reader discounts
            for key, url, name in (("saved_file", "url", "page_sha256"), ("place_saved_file", "place_url", "place_page_sha256")):
                p = a.lanes.parents[2] / str(r.get(key) or "none")   # an absolute path stays as it is
                if r["verdict"] == "VERIFIED" and p.is_file() and r.get(url):
                    data = p.read_bytes()
                    got[name] = hashlib.sha256(data).hexdigest()
                    pages[got[name]] = (r[url], len(data), p)
            said = {k: "" if got.get(k) is None else " ".join(str(got.get(k, "")).split()) for k in CHECKED}
            rows.append({k: v if "url" in k or "sha256" in k else CONTACT.sub(REMOVED, v) for k, v in said.items()} | {"_": listed[int(r["id"][4:])]})
    if a.readings and a.readings.exists():
        said = json.loads(a.readings.read_text())
        for r in rows:
            r["second_family"], r["second_family_reason"] = (CONTACT.sub(REMOVED, x) for x in said.get(r["id"], ("", "")))
    plants = [r for r in rows if r["verdict"] == "VERIFIED" and r["check"]]
    files, wanted = sealed(a.store), defaultdict(list)
    for r in plants:
        e = r["_"]
        wanted[street(e["street"])[0], zip5(e["zip"])].append(dict(id=r["id"], street=e["street"]))
    found = filings(files, wanted)
    queued = []
    for path, q in ((path, q) for path in a.queue for q in table(path)):
        for plant in wanted.get((street(q["street"])[0], zip5(q["zip"])), ()):
            if same_street(plant["street"], q["street"]):
                queued.append(dict(id=plant["id"], queue=path.parent.name, org_id=q["org_id"], name=q.get("name") or q["company"], street=q["street"], zip=q["zip"]))
    write(here / "queued.csv", QUEUED, sorted(queued, key=lambda q: q["id"]))
    write(here / "checked.csv", CHECKED, [r if r["verdict"] == "VERIFIED" else {k: r[k] for k in ("id", "lane", "verdict", "fact", "check", "org_id", "site_id", "closing_note")} for r in rows])
    write(here / "filings.csv", FILING, found)
    write(here / "sources.csv", ("source_id", "url", "sha256", "bytes", "read_date", "archive_ref"),
          [dict(source_id="osha-ita-300a", url="https://www.osha.gov/Establishment-Specific-Injury-and-Illness-Data", sha256=h, bytes=p.stat().st_size, read_date=READ, archive_ref=stored) for p, stored, h in files.values()]
          + [dict(source_id="company-websites", url=u, sha256=h, bytes=n, read_date=READ, archive_ref="") for h, (u, n, _) in sorted(pages.items(), key=lambda x: x[1][0])])
    a.bundle.mkdir(parents=True, exist_ok=True)
    for h, (_, _, p) in pages.items():
        shutil.copyfile(p, a.bundle / (h + p.suffix))
    if a.geocode:
        ask = [(p["id"], readable(p["street_address"]), readable(p["city"]), p["state"], p["zip_code"]) for p in newest(found).values()]
        with open(here / "geo_request.csv", "w", newline="") as f:
            csv.writer(f, lineterminator="\n").writerows(ask)
        got = subprocess.run(["curl", "-sS", "-m", "280", "--retry", "2", "-F", f"addressFile=@{here / 'geo_request.csv'}", "-F", "benchmark=Public_AR_Current", "-F", "vintage=Current_Current",
                              "https://geocoding.geo.census.gov/geocoder/geographies/addressbatch"], check=True, capture_output=True, text=True).stdout
        back = sorted(csv.reader(io.StringIO(got)))
        assert {r[0] for r in back} == {r[0] for r in ask}, "the geocoder did not answer every plant"
        with open(here / "geo_response.csv", "w", newline="") as f:
            csv.writer(f, lineterminator="\n").writerows(back)
    (here / "INPUTS.sha256").write_text("".join(f"{h}  {stored}\n" for _, stored, h in files.values()))
    print(len(rows), "rows,", len(plants), "checked plants,", len(found), "filings,", len(pages), "pages")


def published(r, reread):
    """One reading as the public file shows it. The builder still sees that a quote exists and that a contact detail was cut from it."""
    if r["verdict"] != "VERIFIED":
        return r
    again = reread.get(r["id"], {})
    said = lambda k, seen: r[k] if again.get(seen) == "found" else " ".join([KEPT] * bool(r[k]) + [REMOVED] * (REMOVED in r[k]))
    return r | {k: REMOVED if REMOVED in r[k] else "" for k in ("owner", "note", "check_note")} | {k: said(k, seen) for k, seen in SEEN}


def trim(a):
    reread = {r["id"]: r for r in table(HERE / "reread.csv")}
    write(HERE / "checked.csv", CHECKED, [published(r, reread) for r in table(a.full)])


def door(text):
    """House number and first telling street word: a mistyped ZIP does not make a second address. A mistyped street does, so a count of doors is only near the truth and is not published on a record."""
    n, words = street(text)
    return n, words[:1]


def addresses(job):
    """One year of OSHA's file: {company name key or tax number: {(door, town, ZIP)}}, and {row: (establishment number, tax number)} for the wanted rows."""
    path, year, names, taxes, rows = job
    at, ids = defaultdict(set), {}
    src = zipfile.ZipFile(path) if path.suffix == ".zip" else None
    raw = src.open(next(n for n in src.namelist() if n.lower().endswith(".csv"))) if src else path.open("rb")
    with io.TextIOWrapper(raw, encoding="utf-8-sig", errors="replace", newline="") as f:
        reader = csv.reader(f)
        head = [h.strip().lower() for h in next(reader)]
        name, tax, est, st, work, town, code = (head.index(k) for k in ("company_name", "ein", "establishment_id", "street_address", "total_hours_worked", "city", "zip_code"))
        for n, c in enumerate(reader, 1):
            if len(c) != len(head):
                continue
            here = door(c[st]), A.squash(c[town]), zip5(c[code])
            if n in rows:
                ids[n] = (c[est].strip(), re.sub(r"\D", "", c[tax]), c[work].strip())
            if names and (key := A.name_key(c[name])) in names:
                at[key].add(here)
            if taxes and (t := re.sub(r"\D", "", c[tax])) in taxes:
                at[t].add(here)
    return at, ids


def filers(a):
    """How many other addresses each plant's company files for, by its name and by its tax number, and those with another house number in the plant's own town. The tax number itself is not kept."""
    files, found = sealed(a.store), newest(table(a.folder / "filings.csv"))
    names = {A.name_key(f["company_name"]) for f in found.values()} - {""}
    rows = {y: {int(f["row"]) for f in found.values() if f["year"] == y} for y in YEARS}
    junk = lambda t: len(t) != 9 or len(set(t)) < 3   # 000000000 and 999999999 stand for "none given"
    with ProcessPoolExecutor(3) as pool:
        one = list(pool.map(addresses, [(files[y][0], y, names, set(), rows[y]) for y in YEARS]))
        ids = {i: got[int(found[i]["row"])] for y, (_, got) in zip(YEARS, one) for i in found if found[i]["year"] == y}
        taxes = {t for _, t, _ in ids.values() if not junk(t)}
        two = list(pool.map(addresses, [(files[y][0], y, set(), taxes, set()) for y in YEARS]))
    at = defaultdict(set)
    for got, _ in one + two:
        for k, v in got.items():
            at[k] |= v
    rows = []
    for i, f in sorted(found.items()):
        mine = door(f["street_address"])
        far = {x for x in at[A.name_key(f["company_name"])] | at.get(ids[i][1], set()) if x[0] != mine}
        near = {" ".join([d[0], *d[1]]) for d, town, code in far if d[0] != mine[0] and (town == A.squash(f["city"]) or code == f["zip_code"])}
        rows.append(dict(id=i, establishment_id=ids[i][0], hours=ids[i][2], other_addresses=len({d for d, *_ in far}), other_in_town=";".join(sorted(near))))
    write(a.folder / "filers.csv", FILER, rows)
    print(len(ids), "filings read again;", sum(r["other_addresses"] > 0 for r in rows), "companies file at another address,", sum(bool(r["other_in_town"]) for r in rows), "of them in the same town")


def newest(found):
    """{plant: its newest filing at the street}, for the geocoder's question."""
    out = {}
    for r in found:
        out.setdefault(r["id"], r)
    return out


# ---------------------------------------------------------------- mint

def county_names():
    """FIPS code -> (the Atlas's usual spelling, the state)."""
    out = {}
    for line in FIPS.read_text(encoding="utf-8").splitlines()[1:]:
        short_state, state, county, _, name, *_ = line.split("|")
        out[state + county] = (name.removesuffix(" County") if name.endswith(" County") else name[:-5] + " (City)" if name.endswith(" city") else name), short_state
    return out


def place(answer, address, city, state, zip_code, names):
    """County and point from one exact Census answer at the plant's own street, city, state and ZIP; else nothing."""
    if not answer or answer[2:4] != ["Match", "Exact"]:
        return {}
    line, c, s, z = (x.strip() for x in answer[4].rsplit(",", 3))
    if whole(line) != whole(address) or clash(line, address):
        return {}
    if s != state or A.squash(c) != A.squash(city) or z != zip_code or answer[8] + answer[9] not in names:
        return {}
    lon, lat = answer[5].split(",")
    if names[answer[8] + answer[9]][1] != state:
        return {}
    return dict(county=names[answer[8] + answer[9]][0], county_source="physical_address", latitude=lat, longitude=lon, geocode_precision="address_interpolated")


def choose(rows, held):
    """(filing, '') or (None, reason). rows: the filings at the plant's house number and ZIP. held: name keys of the company."""
    top = max(r["year"] for r in rows)
    if top < "2024":
        return None, "newest_filing_before_2024"
    now = [r for r in rows if r["year"] == top]
    foreign = lambda rs: [r for r in rs if not {A.name_key(r["establishment_name"]), A.name_key(r["company_name"])} & held]
    if len(foreign(now)) == len(now):
        return None, "filed_name_not_on_the_company_record"
    if foreign(r for r in rows if r["year"] >= "2024"):
        return None, "another_company_files_there"
    if len(now) > 1:
        return None, "several_filings_at_the_street"
    return (now[0], "") if A.name_key(now[0]["company_name"]) in held else (None, "filed_name_not_on_the_company_record")


def agreed():
    """{held company: the filed names that both of its readers called its own}."""
    said = defaultdict(list)
    for r in table(READINGS) if READINGS.exists() else ():
        said[r["org_id"], r["filed_name"]].append(r["verdict"])
    out = defaultdict(list)
    for (oid, name), verdicts in said.items():
        if verdicts == ["SAME", "SAME"]:
            out[oid].append(name)
    return out


class Atlas:
    """The held records, indexed the ways a repeat can hide. names: {company: the filed names it gets if its plant loads}."""

    def __init__(self, data, names):
        self.tables = A.load_tables(data)
        for r in self.tables["organizations"].rows:
            if r["org_id"] in names:
                r["trade_names"] = ";".join(filter(None, [r["trade_names"], *names[r["org_id"]]]))
        self.sites = {r["site_id"]: r for r in self.tables["sites"].rows}
        self.orgs = {r["org_id"]: r for _, r in A.org_rows(self.tables)}
        self.idx = Index(list(self.sites.values()), [r for r in self.tables["organizations"].rows], self.tables["ecosystem"].rows, self.tables["programs"].rows, self.tables["registry_links"].rows)
        self.base = Index(list(self.sites.values()), list(self.tables["organizations"].rows), self.tables["ecosystem"].rows, self.tables["programs"].rows, self.tables["registry_links"].rows)   # never changed: the gate compares with it
        self.cited, self.numbers = [], defaultdict(set)
        for path in sorted(data.glob("evidence_*.csv")):
            for ev in table(path):
                if cited := ita_citation(ev["source_ref"]):
                    self.cited.append((ev["record_id"], cited))
                    for n in re.findall(r"establishment[ _]*(?:id)?[ :=,#]*([0-9]+)", ev["source_ref"], re.I):
                        self.numbers[str(int(n))].add(ev["record_id"])
                for text in (ev["claim_detail"], ev["notes"]):   # "ITA 73266", "(ITA 962374, 80910, 305593)"
                    for run in re.findall(r"\bITA (?:establishments? |ids? )*([0-9]{4,9}(?:(?:, | and |; )[0-9]{4,9})*)", text):
                        for n in re.findall("[0-9]+", run):
                            self.numbers[str(int(n))].add(ev["record_id"])
        self.number, self.town, self.domains = defaultdict(list), defaultdict(list), defaultdict(set)
        for s in self.sites.values():
            n = street(s["street_address"])[0]
            if n:
                self.number[n].append(s)
            self.town[s["state"], A.squash(s["city"])].append(s)
        for o in self.orgs.values():
            d = A.domain_key(o.get("website", ""))
            if d:
                self.domains[d].add(o["org_id"])

    def names(self, site):
        """Every name a plant goes by: its own, its company's, former names and parents."""
        sid = site["site_id"]
        return self.idx.site_keys(sid) | self.idx.org_keys(site["org_id"]) | self.idx.parent_keys("sites", sid)

    def repeat(self, f, names, oid):
        """(reason, the held plant that may be this one), or nothing. Doubt counts as a repeat."""
        num, city, state, z = street(f["street_address"])[0], A.squash(f["city"]), f["state"], f["zip_code"]
        for s in self.number.get(num, ()):
            near = s["state"] == state and (zip5(s["zip"]) == z or A.squash(s["city"]) == city)
            if near and (same_street(s["street_address"], f["street_address"]) or zip5(s["zip"]) == z):
                return "street_held", s["site_id"]
        for s in self.town.get((state, city), ()):
            if s["org_id"] == oid:
                return "company_has_a_plant_in_town", s["site_id"]
            mine, theirs = ({k for k in ks if telling(k, f["city"])} for ks in (names, self.names(s)))
            if mine & theirs or any(k.startswith(t + " ") or t.startswith(k + " ") for k in mine for t in theirs):
                return "name_held_in_town", s["site_id"]
        return ()


def ring_of(naics):
    return next((ring for head, ring in NAICS_RING if naics.startswith(head) and (naics in TITLE or naics == head)), "")


def rows_for(sid, f, size, oid=""):
    """The filing's evidence rows for one new plant, and for its company when that is new too (SCHEMA 4.13, v1.24.6 and v1.24.10)."""
    said = f"OSHA ITA Form 300A, filing year {f['year']}; quote: company_name: {f['company_name']}; establishment_name: {f['establishment_name']}; address: {f['street_address']}, {f['city']}, {f['state']} {f['zip_code']}"
    ref = f"OSHA ITA Form 300A CY{f['year']}; ITA record id {f['record_id']}; filing year {f['year']}; {f['file']}!{f['member']}@{f['row']}"
    says = [("existence", "plant at this street"), ("address", "physical site street"), ("scope", f"NAICS {f['naics_code']} as filed, no capability inference"),
            ("code", f"naics_primary {f['naics_code']}"), ("liveness", f"in operation during {f['year']}")] + ([("size_band", f"employee_band_site={size}")] if size not in ("", "unknown") else [])
    row = lambda table_, rid, kind, text: dict(
        evidence_id="", record_table=table_, record_id=rid, claim_type=kind, claim_detail=f"{text}; {said}", source_class="government_filing", source_ref=ref, observed_date=f"{f['year']}-12-31",
        tier_effect="supports_B" if kind == "size_band" else "supports_C", created_by=BY, notes=f"Read {READ}.", address_role="physical" if kind == "address" else "")
    return [row("sites", sid, *x) for x in says] + [row("organizations", oid, *x) for x in says if oid and x[0] in ("existence", "scope", "code", "liveness")]


def gate(rows, base, idx):
    """'' when the repository's own evidence gate passes every row, else its first reason. check.py runs the whole gate again on the finished batch."""
    for ev in rows:
        if ev["claim_type"] == "size_band":
            verdict, reason, _ = judge(ev, idx, final=True)
            if verdict == "PASS" and (strict := strict_filing_verdict(ev, idx, AS_OF)):
                verdict, reason = strict
        else:
            verdict, reason = ita_entry_result(ev, base, idx, AS_OF)
        if verdict != "PASS":
            return f"{ev['claim_type']}: {verdict} {reason}"
    return ""


def apart(name, f):
    """A name's own words: its legal form, the plant's town and state, numbers, and words for a plant taken off."""
    drop = set(A.name_key(f["city"]).split()) | {f["state"].lower(), "plant", "facility", "division"}
    return " ".join(w for w in A.name_key(name).split() if w not in drop and not w.isdigit())


def one_company(r, f, named, again):
    """The company's own names, best first, where the filing gives it another name; else []. Owner ruling 2026-12-27, "Same name or same street" (SCHEMA 4.13, v1.24.12):
    a second model family read the filing's company field as this very company, and the two names differ only in form, town or plant, or the company's page shows the filed street.
    The first readers saw the filing, so a name of theirs that the company's pages do not show proves nothing."""
    if not named or named["company_field"] != "SAME" or (named["company_name"], named["establishment_name"]) != (f["company_name"], f["establishment_name"]):
        return []
    own, on_page = [n for n in named["own_names"].split(";") if n], named["on_page"].split(";")
    if not set(own) <= set(on_page):
        return []
    return own if (again or {}).get("street") or apart(f["company_name"], f) in {apart(n, f) for n in own} - {""} else []


def company(filed, called=()):
    """A new company record, under the name on its filing, or under the name it goes by with the filed one as another. Its head office stays blank: a plant's address never stands in for it."""
    name = called[0] if called else readable(filed)
    others = {n.casefold(): n for n in (short(name), *called[1:], readable(filed)) if n.casefold() != name.casefold()}
    kind = "llc" if re.search(r"\bL\.?L\.?C\.?$", name, re.I) else "partnership" if re.search(r"\bL\.?L?\.?P\.?$", name) else "corporation" if re.search(r"\b(inc|incorporated|corp|corporation)\.?$", name, re.I) else "unknown"
    return dict(org_id="ORG-NEW", legal_name=name, trade_names=";".join(others.values()), entity_type=kind, 
                pic_relevance="potential_member", status="active", verification_tier="C", last_verified=READ, created_by=BY, monitor_watch="false", naics_confidence="medium",
                naics_primary_source_type="government_filing")


def gate_on(atlas, site, org, rows):
    """The gate's answer with the new plant, and its new company, in place for the length of the call."""
    idx, held = atlas.idx, {}
    idx.sites["SITE-NEW"] = site | {"site_id": "SITE-NEW"}
    if org:
        held = {"ORG-NEW": org}
        idx.orgs.update(held)
        idx.tables["organizations"].update(held)
    for cached in ("_by_street", "_by_key"):
        idx.__dict__.pop(cached, None)
    try:
        return gate(rows, atlas.base, idx)
    finally:
        del idx.sites["SITE-NEW"]
        for oid in held:
            idx.orgs.pop(oid), idx.tables["organizations"].pop(oid)
        for cached in ("_by_street", "_by_key"):
            idx.__dict__.pop(cached, None)


def page_doubt(r, f, again, where, census_zip, other_in_town=""):
    """(reason, detail) when the company's own pages, read again, do not bear out the filed address; else nothing."""
    if r["id"] in REVIEWED:
        return tuple(REVIEWED[r["id"]])
    if not again or (again["makes"], again["place"]) != ("found", "found"):
        return "page_not_read_again", ", ".join(sorted({again["makes"], again["place"]} - {"found"})) if again else ""
    if again["other_street"]:
        return "page_gives_another_address", r["place_quote"]
    zips = set(again["zips"].split(";")) - {""}
    if again["street"] and zips and f["zip_code"] not in zips:
        return "page_gives_another_address", f"{f['zip_code']} filed, {again['zips']} on the page"
    if not again["street"] and other_in_town:
        return "page_does_not_say_which_plant", other_in_town
    if again["street"] and (zips or census_zip == f["zip_code"]) or where:
        return ()
    return "address_not_confirmed", f["street_address"]


def settle(r, found, queued, filer, atlas, geo, counties, new, searched, reread, visits, visited, named=None):
    """(site row, filing, ring, '', '') or (None, None, '', reason, detail) for one checked plant."""
    no = lambda reason, detail="": (None, None, "", reason, detail)
    if r["verdict"] != "VERIFIED":
        return no("reading", r["site_id"])
    if r["check"] not in ("confirmed", "corrected"):
        return no("not_read_twice")
    if r["closing_note"]:
        return no("a_closing_or_layoff_is_noted", r["closing_note"])
    if not found:
        return no("no_filing_found_at_the_street")
    if not r["quote"] or not r["place_quote"]:
        return no("a_quote_is_missing")
    if any(REMOVED in r[k] for k in ("quote", "place_quote", "what_it_makes", "note")):
        return no("contact_detail_in_the_quote")
    own = A.domain_key(r["website"])
    if not own or any(not (A.domain_key(r[k]) == own or A.domain_key(r[k]).endswith("." + own)) or not r[h] for k, h in (("url", "page_sha256"), ("place_url", "place_page_sha256"))):
        return no("page_is_not_the_companys_own")
    called = one_company(r, found[0], named, reread.get(r["id"]))
    said = {A.name_key(x) for x in (r["company_name"], *called, *(v for f in found for v in (f["establishment_name"], f["company_name"]))) if telling(A.name_key(x), found[0]["city"])}
    oid = r["org_id"]
    if oid and oid not in atlas.orgs:
        return no("company_record_not_found", oid)
    if why := atlas.repeat(found[0], said, oid):   # repeats and ring conflicts first, so a plant that waits for a ruling has passed everything else
        return no(*why)
    ring = ring_of(found[0]["naics_code"])
    if not ring or ring != r["ring"]:
        return no("ring_differs_from_the_filed_code", f"{found[0]['naics_code']} and ring {r['ring'] or 'not read'}")
    if found[0]["naics_code"] not in TITLE:
        return no("filed_code_is_not_a_makers_code", found[0]["naics_code"])
    if not oid:
        holders = set().union(*(atlas.idx.key_holders(k) for k in said))
        domain = A.domain_key(r["website"])
        holders |= atlas.domains.get(domain, set()) if domain else set()
        if holders:
            return no("company_may_be_held", ";".join(sorted(holders)))
        org = new.get(A.name_key(r["company_name"])) or company(found[0]["company_name"])   # a second plant of a company that this batch brings in (SCHEMA 4.13, v1.24.11)
        if named or A.name_key(org["legal_name"]) != A.name_key(r["company_name"]):   # the readers looked at another name, or a second reading exists: that reading decides
            if not called:
                return no("filed_name_not_on_the_company_record", found[0]["company_name"])
            org = new.get(A.name_key(called[0])) or company(found[0]["company_name"], called)
        atlas.idx.tables["organizations"]["ORG-NEW"] = atlas.idx.orgs["ORG-NEW"] = org
        oid = "ORG-NEW"
    org = atlas.idx.orgs[oid]
    if oid not in atlas.idx.tables["organizations"] or org["status"] != "active":
        return no("company_record_not_active", oid)
    f, why = choose(found, atlas.idx.org_keys(oid))
    if why:
        return no(why, oid)
    if other := sorted(atlas.numbers.get(str(int(filer["establishment_id"] or 0)), set()) | {rid for rid, text in atlas.cited if ita_prints(text, f["record_id"], str(f["row"]), f["year"])}):
        return no("filing_cited_for_another_record", ";".join(other[:5]))
    if not f["as_listed"]:   # a tolerant match finds other firms at the address; it never proves the plant's own street
        return no("street_spelled_another_way", f["street_address"])
    if LABEL.search(f["establishment_name"]):
        return no("filed_as_an_office_or_warehouse", f["establishment_name"])
    if not street(f["street_address"])[0] or re.match(r"\s*\d+(?:st|nd|rd|th)\b", f["street_address"], re.I) or re.search(r"\bp\.?\s*o\.?\s*box\b", f["street_address"], re.I) or "(" in f["street_address"]:
        return no("street_not_plain")
    if other := [q["name"] for q in queued if q["org_id"] != oid and A.name_key(q["name"]) not in said]:
        return no("another_queue_names_another_company", "; ".join(other))
    if named and named["company_field"] != "SAME":   # a second reader's no stands, also where the first readers gave the company the filed name
        return no("filed_name_not_on_the_company_record", f["company_name"])
    city, address = readable(f["city"].upper() if re.search(r"\b[A-Z]{2,}[a-z]", f["city"]) else f["city"]), readable(f["street_address"])
    answer = geo.get(r["id"])
    where = place(answer, address, city, f["state"], f["zip_code"], counties) if answer and answer[1].startswith(address + ", ") else {}   # an answer to another street is no answer
    if f["state"] == "OH" and not where:
        return no("ohio_county_not_settled")
    if A.shard_of("site", f["state"], "US")[1] != "ok":
        return no("no_shard_for_the_state", f["state"])
    asked = dict(domain=r["website"], name=called[0] if called else r["company_name"], street=f["street_address"], city=f["city"], state=f["state"], zip_=f["zip_code"])
    searched[r["id"]] = steps = A.dedupe(atlas.tables, **asked)   # scripts/atlas.py dedupe-check, all five steps
    at = lambda *n: sorted({h["id"] for i in n for h in steps["steps"][i]["hits"]} - {oid})
    if at(2):
        return no("street_in_a_note", ";".join(at(2)))
    if other := at(0, 1, 3, 4) if oid == "ORG-NEW" else at(0, 1):   # website or name held by another record: flag it, never choose
        return no("company_may_be_held", ";".join(other))
    if answer and answer[2] == "Tie":   # the filed line fits two addresses, as when it leaves out "South"
        return no("address_not_confirmed", f["street_address"])
    census_zip = answer[4].rsplit(",", 1)[1].strip() if answer and len(answer) > 4 else ""
    if doubt := page_doubt(r, f, reread.get(r["id"]), where, census_zip, filer["other_in_town"]):
        return no(*doubt)
    held = atlas.idx.org_keys(oid)
    seen = [v for v in visits.get((street(f["street_address"])[0], f["zip_code"]), ()) if same_street(v["street"], f["street_address"]) and {A.name_key(n) for n in (v["name"], *v["name_variants"].split(";"))} & held]
    size = band(f, filer["hours"], [(v["nr_latest_valid_open_date"], int(float(v["nr_in_estab_latest_valid"]))) for v in seen if v["nr_latest_valid_open_date"] and float(v["nr_in_estab_latest_valid"] or 0) > 0])
    visited[r["id"]] = max(((v["latest_inspection"], v["street"]) for v in seen if v["latest_inspection"] > f"{f['year']}-12-31"), default=())
    names = [org["legal_name"]] if oid == "ORG-NEW" else [org["legal_name"], *re.split(r"\s*[;|]\s*", org["trade_names"])]
    label = next((n for n in names if A.name_key(n) == A.name_key(r["company_name"])), org["legal_name"])
    if oid == "ORG-NEW" and not org.get("naics_primary"):   # its first plant's filing gives the company's code
        source = f"OSHA ITA Form 300A CY{f['year']} record {f['record_id']} ({f['establishment_name']})"
        org.update(ring_primary=ring, naics_primary=f["naics_code"], naics_primary_source_name=source, sources=source, description_1line=f"{TITLE[f['naics_code']]} (NAICS {f['naics_code']}), as filed for its plant in {readable(f['city'])}, {f['state']}."[:180],
                   notes=f"Found {READ} in OSHA's yearly injury filings ({r['id']}). No held company matched by name, former name or website. The filing does not show the head office."
                   + (f" Its website calls it {org['legal_name']} and the filing calls it {readable(f['company_name'])}; a second reader found them to be one company." if org["legal_name"].casefold() != readable(f["company_name"]).casefold() else ""))
    site = dict(org_id=oid, site_name=f"{short(label)} - {city}", site_type="manufacturing_plant", street_address=address, city=city, state=f["state"], zip=f["zip_code"], country="US", ring_primary=ring,
                naics_primary=f["naics_code"], naics_primary_source_type="government_filing", naics_confidence="medium", employee_band_site=size, operating_status="active", verification_tier="C",
                last_verified=READ, created_by=BY, sources=f"OSHA ITA Form 300A CY{f['year']} record {f['record_id']} ({f['establishment_name']})",
                notes=f"Found {READ} in OSHA's yearly injury filings ({r['id']}). Searched first by street, by name and town, by former and parent names, and by website; no held plant matched. "
                      f"Readers from two model families confirmed on the company's website that it runs a factory here and makes mainly polymer products. Nothing from those pages is on this record.", **where)
    return site, f, ring, "", ""


def mint(a):
    atlas = Atlas(a.data, also := agreed())
    here = a.folder
    checked, found = table(here / "checked.csv"), defaultdict(list)
    for f in table(here / "filings.csv"):
        found[f["id"]].append(f)
    queued = defaultdict(list)
    for q in table(here / "queued.csv"):
        queued[q["id"]].append(q)
    filer = {r["id"]: r for r in table(here / "filers.csv")}
    geo = {r[0]: r for r in csv.reader((here / "geo_response.csv").open(newline="", encoding="utf-8"))}
    counties, new, searched, holds, ready, at, visited = county_names(), {}, {}, [], [], {}, {}
    names = {r["id"]: r for r in table(NAMED)} if NAMED.exists() else {}
    reread, visits = {r["id"]: r for r in table(here / "reread.csv")}, defaultdict(list)
    for v in table(VISITS):
        visits[street(v["street"])[0], zip5(v["zip"])].append(v)
    for r in checked:
        site, f, ring, why, detail = settle(r, found[r["id"]], queued[r["id"]], filer.get(r["id"]), atlas, geo, counties, new, searched, reread, visits, visited, names.get(r["id"]))
        org = atlas.idx.orgs.pop("ORG-NEW", None)
        if not why:
            org = org if site["org_id"] == "ORG-NEW" else None
            lead = org and A.name_key(org["legal_name"]) not in new
            why = gate_on(atlas, site, org, rows_for("SITE-NEW", f, site["employee_band_site"], "ORG-NEW" if lead else ""))
            detail, why = (why, "gate_refuses_the_row") if why else ("", "")
        if r["second_family"] != "VERIFIED" and (not why or why in RULINGS + PAGE):   # so every plant that waits for a ruling is one that both model families confirmed
            why, detail = "second_family_" + (r["second_family"].lower() or "not_read"), r["second_family_reason"]
        atlas.idx.tables["organizations"].pop("ORG-NEW", None)
        first = f or (found[r["id"]] or [{}])[0]
        if r["verdict"] == "VERIFIED" and first:
            at[r["id"]] = first["street_address"], first["zip_code"]
        if not why and (rival := next((x["id"] for x, *_ in ready if at[x["id"]][1] == at[r["id"]][1] and same_street(at[x["id"]][0], at[r["id"]][0])), "")):   # a held plant keeps the reason that held it
            why, detail = "twice_in_this_batch", rival
        if why:
            verdict, settled = (r["verdict"], r["fact"]) if r["verdict"] != "VERIFIED" else ("STILL_UNCERTAIN", SETTLES[why])
            holds.append(dict(id=r["id"], verdict=verdict, reason=why, settled_by=settled, detail=detail, establishment_name=first.get("establishment_name", ""), company_name=r["company_name"] or first.get("company_name", ""),
                              city=first.get("city", ""), state=first.get("state", ""), zip=first.get("zip_code", "")))
        else:
            if org:
                new.setdefault(A.name_key(org["legal_name"]), org)
            ready.append((r, site, org, f, ring))
    ready.sort(key=lambda x: bool(x[2]))   # plants of held companies first: they fill gaps in records people already use
    leads = {}
    for r, _, org, *_ in ready:
        leads.setdefault(id(org), r["id"])   # the plant whose filing also proves its new company
    leads.pop(id(None), None)
    size, used = lambda x: len(rows_for("", x[3], x[1]["employee_band_site"], "O" if leads.get(id(x[2])) == x[0]["id"] else "")), 0
    keep = [x for x in ready if (used := used + size(x)) <= a.rows]
    ready, later = keep, ready[len(keep):]
    holds += [dict(id=r["id"], verdict="VERIFIED", reason="next_batch", settled_by=SETTLES["next_batch"], detail="", establishment_name=f["establishment_name"], company_name=r["company_name"], city=s["city"], state=s["state"], zip=s["zip"]) for r, s, _, f, _ in later]
    packet, evidence, sites, orgs = [], [], [], []
    for n, (r, site, org, f, ring) in enumerate(ready):
        site["site_id"] = f"SITE-{a.first_site + n:06d}"
        lead = leads.get(id(org)) == r["id"]
        if lead:
            org["org_id"] = f"ORG-{a.first_org + len(orgs):06d}"
            orgs.append(org)
            if int(filer[r["id"]]["other_addresses"]) + 1 > sum(x[2] is org for x in ready):
                org["notes"] += " OSHA's files since 2023 also show it at other addresses. They are unchecked or not settled for the Atlas."
        if org:
            site["org_id"] = org["org_id"]
        for ev in rows_for(site["site_id"], f, site["employee_band_site"], org["org_id"] if lead else ""):
            evidence.append(ev | {"evidence_id": f"EVD-{a.first_evidence + len(evidence):06d}"})
        sites.append(site)
        packet.append(dict(site, also_queued_in=";".join(sorted({q["queue"] for q in queued[r["id"]]})), id=r["id"], verdict="VERIFIED", tier=site["verification_tier"], website_not_recorded=r["website"] if org else "", new_org="yes" if org else "", ring=ring, naics=f["naics_code"], band=site["employee_band_site"], filing_year=f["year"], read_as_making=r["what_it_makes"], processes_read=r["processes"], **{k: r[k] for k in PACKET[-6:]}))
    assert len(evidence) <= 1000, "more than 1,000 evidence rows"
    a.out.mkdir(parents=True, exist_ok=True)
    heads = {t: next(csv.reader(next(a.data.glob(f"{t}_OH.csv")).open(newline="", encoding="utf-8"))) for t in ("sites", "evidence_sites", "organizations")}
    write(a.out / "packet.csv", PACKET, packet)
    write(a.out / "holds.csv", HOLD, sorted(holds, key=lambda h: h["id"]))
    write(a.out / "dedupe.csv", DEDUPE, [dict(id=i, **{"query_" + k: v for k, v in d["query"].items()}, stop_at_step=d["stop_at_step"] or "none",
                                              hits="; ".join(f"step {x['step']}: {h['id']}" for x in d["steps"] for h in x["hits"][:20])) for i, d in sorted(searched.items())])
    borderline = [h for h in holds if h["reason"] == "ring_differs_from_the_filed_code"]
    write(a.out / "inclusion_rows.csv", LOG, [dict(date=READ, entity=f"{h['company_name']} ({h['city']}, {h['state']}; {h['id']})", decision="Held, not loaded: the ring is not settled", rule_cited="SCHEMA §1",
                                                   researcher=BY, notes=f"Filed code and ring as read: {h['detail']}.") for h in borderline])
    if a.waiting:   # web facts wait here until their pages can be archived (SCHEMA 4.22)
        a.waiting.parent.mkdir(parents=True, exist_ok=True)
        write(a.waiting, WAITING, [w for p in packet for w in (
            dict(url=p["url"], quote=p["quote"], record_id=p["org_id"], claim_type="scope", claim_detail=f"the company makes {p['read_as_making']}; not a claim about any one plant", page_sha256=p["page_sha256"]),
            dict(url=p["place_url"], quote=p["place_quote"], record_id=p["site_id"], claim_type="existence", claim_detail="the company's page places this plant here", page_sha256=p["place_page_sha256"])) if w["url"]])
    write(a.out / "site_rows.csv", heads["sites"], sites)
    write(a.out / "organization_rows.csv", heads["organizations"], orgs)
    write(a.out / "evidence_rows.csv", heads["evidence_sites"], evidence)
    write(a.out / "supplement_ita.csv", ("record_id", "match_tier", "street_as_printed", "witness_date_latest"),   # read by scripts/derive_last_activity.py, which writes the date
          [dict(record_id=s["site_id"], match_tier="A", street_as_printed=f["street_address"], witness_date_latest=f["year"]) for s, (_, _, _, f, _) in zip(sites, ready)])
    write(a.out / "supplement_inspection.csv", ("record_id", "match_tier", "street_as_printed", "witness_date_latest"),   # an inspection later than the filing's year
          [dict(record_id=s["site_id"], match_tier="A", street_as_printed=visited[r["id"]][1], witness_date_latest=visited[r["id"]][0]) for s, (r, *_) in zip(sites, ready) if visited[r["id"]]])
    if a.apply:
        gained = {(s["org_id"], f["company_name"]) for _, s, org, f, _ in ready if not org and f["company_name"] in also.get(s["org_id"], ())}   # only a plant that loads gives its company a name
        for path in sorted(a.data.glob("organizations_*.csv")):
            head, rows = C.table(path)
            mine = [r for r in rows if any(oid == r["org_id"] for oid, _ in gained)]
            for r in mine:
                r["trade_names"] = ";".join(filter(None, [r["trade_names"], *sorted(n for oid, n in gained if oid == r["org_id"])]))
            if mine:
                C.write(path, head, rows)
        for state in sorted({s["state"] for s in sites}):
            mine = [s for s in sites if s["state"] == state]
            for t in ("sites", "evidence_sites"):   # a state's first plant creates its files (SCHEMA Appendix C, lazy creation)
                if not (a.data / f"{t}_{state}.csv").exists():
                    write(a.data / f"{t}_{state}.csv", heads[t], [])
            append(a.data / f"sites_{state}.csv", mine)
            ids = {s["site_id"] for s in mine}
            append(a.data / f"evidence_sites_{state}.csv", [e for e in evidence if e["record_id"] in ids])
        if orgs:   # no head office is known, so the residual shard is the rule (SCHEMA Appendix C)
            append(a.data / "organizations_US.csv", orgs)
            append(a.data / "evidence_organizations_US.csv", [e for e in evidence if e["record_table"] == "organizations"])
        with open(a.data / "inclusion_log.csv", "a", newline="", encoding="utf-8") as f:
            f.write("".join((a.out / "inclusion_rows.csv").read_text(encoding="utf-8").splitlines(True)[1:]))
    print(len(sites), "plants,", len({s["org_id"] for s in sites}), "companies,", len(evidence), "evidence rows;", Counter(h["reason"] for h in holds).most_common())


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    sub = ap.add_subparsers(dest="step", required=True)
    c = sub.add_parser("collect")
    c.add_argument("--listed", type=Path, nargs="+", required=True)
    for name in ("lanes", "store", "bundle"):
        c.add_argument("--" + name, type=Path, required=True)
    c.add_argument("--queue", type=Path, nargs="+", required=True, help="other lists of plants that wait to load")
    c.add_argument("--closings", type=Path, help="JSON {plant id: a closing or layoff that another source notes}")
    c.add_argument("--readings", type=Path, help="JSON {plant id: [verdict, reason]} from the second model family")
    c.add_argument("--folder", type=Path, default=HERE, help="a scratch folder for a trial, so no trial row ever sits in the repository")
    c.add_argument("--geocode", action="store_true")
    c.set_defaults(go=collect)
    n = sub.add_parser("filers")
    n.add_argument("--store", type=Path, required=True)
    n.add_argument("--folder", type=Path, default=HERE)
    n.set_defaults(go=filers)
    t = sub.add_parser("trim")
    t.add_argument("--full", type=Path, required=True)
    t.set_defaults(go=trim)
    m = sub.add_parser("mint")
    m.add_argument("--data", type=Path, default=ROOT / "data")
    m.add_argument("--out", type=Path, default=HERE)
    m.add_argument("--folder", type=Path, default=HERE)
    m.add_argument("--first-site", type=int, required=True)
    m.add_argument("--first-org", type=int, required=True)
    m.add_argument("--first-evidence", type=int, required=True)
    m.add_argument("--waiting", type=Path, help="also write the web facts that wait for an archived page")
    m.add_argument("--rows", type=int, default=1000, help="the most evidence rows one pull request may add")
    m.add_argument("--apply", action="store_true")
    m.set_defaults(go=mint)
    a = ap.parse_args()
    a.go(a)


if __name__ == "__main__":
    main()
