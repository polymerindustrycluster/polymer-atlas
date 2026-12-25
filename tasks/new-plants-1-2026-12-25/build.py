#!/usr/bin/env python3
"""Turn checked "plant missing from the Atlas" readings into new plant records. Reusable: copy the folder's two scripts for the next batch.

collect  reads the checked lanes, finds each plant's OSHA filings, asks the Census geocoder, and saves checked.csv, filings.csv, geo_request.csv,
         geo_response.csv, sources.csv and INPUTS.sha256 in this folder. It is the only step that reads files outside the repository.
mint     reads only this folder and a data directory, and writes packet.csv, holds.csv, evidence_rows.csv and site_rows.csv; --apply also adds the
         rows to the data directory. The evidence gate itself judges every row, and a plant with any row that does not pass is held whole."""
import argparse
import csv
import hashlib
import io
import json
import re
import shutil
import subprocess
import sys
import zipfile
from collections import Counter, defaultdict
from datetime import date
from difflib import SequenceMatcher
from functools import lru_cache
from pathlib import Path
from urllib.parse import urlsplit

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path[:0] = [str(ROOT / "scripts")]
import atlas as A  # noqa: E402
from check_evidence_binding import Index, STRICT_FILING_CLASSES, judge, strict_filing_verdict  # noqa: E402
from shard_io import append_sorted  # noqa: E402

csv.field_size_limit(10**9)
for slow in ("street_key", "name_key", "squash", "notes_candidate_key", "domain_key"):   # the same strings are keyed for every candidate
    setattr(A, slow, lru_cache(None)(getattr(A, slow)))
BY = "claude-code " + HERE.name
READ = "2026-12-25"
AS_OF = date.fromisoformat(READ)
STORE_DIR = "raw/osha/2026-11-22-archive-snapshot/raw/ita/"
SEAL = HERE.parent / "pic18-size-10yr-2026-11-23/INPUTS.sha256"
FIPS = HERE.parent / "census-geocode-2026-11-16/counties.txt"
YEARS = ("2025", "2024", "2023")
BANDS = ((9, "1-9"), (49, "10-49"), (99, "50-99"), (249, "100-249"), (499, "250-499"), (999, "500-999"), (4999, "1000-4999"), (10**9, "5000+"))
CLASS_MAX = {"1": 19, "21": 99, "2": 249, "22": 249}   # OSHA's size class is the year's peak headcount: an average cannot be above it
NAICS_RING = (("326", "1"), ("3252", "1"), ("3255", "2"))
# The Census Bureau's 2022 titles. OSHA's own phrase is the filer's pick from an index list, and often names a product the plant does not make ("Awnings" for a bottle plant).
TITLE = {
    "325211": "Plastics Material and Resin Manufacturing",
    "325212": "Synthetic Rubber Manufacturing",
    "325220": "Artificial and Synthetic Fibers and Filaments Manufacturing",
    "325510": "Paint and Coating Manufacturing",
    "325520": "Adhesive Manufacturing",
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
    "filing_names_the_plant_not_the_company": "an owner ruling: may an OSHA filing's company field prove that a new plant exists? SCHEMA 4.13 allows it for size alone",
    "new_company_and_the_filing_names_the_plant": "the same owner ruling, and one that lets a new company outside Ohio carry its evidence", "several_filings_at_the_street": "whether the filings are one plant or two",
    "page_is_not_the_companys_own": "saved pages on the company's own website, one that places a factory here and one that shows it makes mainly polymer products (one page may do both)",
    "another_queue_names_another_company": "which of the two companies runs the plant", "contact_detail_in_the_quote": "a quote without a contact detail", "company_record_not_found": "the right company record", "company_may_be_held": "whether the listed record is this company",
    "company_record_not_active": "the company record's present status", "new_company_with_several_plants": "the company record, once its first plant is on main", "street_not_plain": "a plain street address", "street_spelled_another_way": "whether the filing's street is the listed street",
    "street_held": "whether the listed record is this plant", "company_has_a_plant_in_town": "whether the company's held plant in town is this one", "name_held_in_town": "whether the listed plant is this one",
    "street_in_a_note": "whether the listed record is this plant", "twice_in_this_batch": "whether the two filings are one plant", "ring_differs_from_the_filed_code": "a ring ruling: the page and the filed industry code disagree",
    "ohio_county_not_settled": "the county, from a parcel record or an exact geocoder answer", "no_shard_for_the_state": "an owner ruling on where such a plant is filed",
    "gate_refuses_the_row": "an owner ruling: the evidence gate has no passing route for this row", "next_batch": "room under the cap of 1,000 evidence rows"}
RULINGS = ("gate_refuses_the_row", "filing_names_the_plant_not_the_company", "new_company_and_the_filing_names_the_plant", "filed_name_not_on_the_company_record")
CONTACT = re.compile(r"[\w.+-]+@[\w-]+\.\w+|\(?\b\d{3}\)?[ .-]\d{3}[ .-]\d{4}\b")
REMOVED = "[contact removed]"   # the repository is public: no phone number or email from a page is kept
CLOSING = re.compile(r"\b(?:clos(?:ed|ing|ure|es)|shut(?:s|ting)?[ -]?down|shutter(?:ed|ing)|lay-?offs?|laid off|WARN|ceas\w+|winding down|bankrupt\w*|chapter 11|liquidat\w+|idled?|vacat\w+)\b[^.;]{0,90}")
SUFFIX = re.compile(r"[,\s]+(?:inc|incorporated|llc|l\.l\.c|corp|corporation|co|company|ltd|limited|lp|l\.p|llp|plc)\.?$", re.I)
WORDS = dict(st="street", str="street", rd="road", ave="avenue", av="avenue", dr="drive", blvd="boulevard", ln="lane", pkwy="parkway", hwy="highway", ct="court", cir="circle", pl="place", n="north",
             s="south", e="east", w="west", ste="suite", rte="route", rt="route", ne="northeast", nw="northwest", se="southeast", sw="southwest", tr="trail", trl="trail", ter="terrace", indl="industrial")
PLAIN = {"street", "road", "avenue", "drive", "boulevard", "lane", "parkway", "highway", "court", "circle", "place", "north", "south", "east", "west", "northeast", "northwest", "southeast", "southwest",
         "way", "trail", "terrace", "us", "state", "county", "route", "suite", "unit", "building", "bldg"}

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


def zip5(z):
    return re.sub(r"\D", "", z or "")[:5].zfill(5) if (z or "").strip() else ""


def street(text):
    """(house number, the street's own words): tolerant of abbreviations, directions, street types and units."""
    words = re.sub(r"[^a-z0-9 ]", " ", (text or "").lower().replace("-", " ")).split()
    if not words or not words[0][0].isdigit():
        return "", ()
    rest = [WORDS.get(w, w) for w in words[1:]]
    for i, w in enumerate(rest):
        if i and w in ("suite", "unit", "building", "bldg", "door", "dock"):
            rest = rest[:i]
            break
    return re.sub(r"[a-z]+$", "", words[0]), tuple(w for w in rest if w not in PLAIN) or tuple(rest)


def same_street(a, b):
    (n, x), (m, y) = street(a), street(b)
    return bool(n and n == m and (set(x) & set(y) or SequenceMatcher(None, "".join(x), "".join(y)).ratio() >= .75))


def telling(key, city):
    """False for a name that is only a place or only trade words: "Port Huron" or "Plastics Plant" is never a company match."""
    words = set(key.split())
    return len(key) > 3 and not words <= set(A.name_key(city).split()) | PLACES and not words <= TRADE


def readable(text):
    """OSHA filers often type in capitals. Only all-capital or all-small text is recased."""
    text = " ".join(text.split()).strip(" ,")
    if text != text.upper() and text != text.lower():
        return text
    keep = {"N", "S", "E", "W", "NE", "NW", "SE", "SW", "US", "SR", "CR", "FM", "II", "III", "IV", "USA"}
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


def band(row):
    """The headcount band, or '' where the filing gives none or its own size class contradicts it."""
    try:
        n = int(float(row["annual_average_employees"] or 0))
    except ValueError:
        return ""
    if n < 1 or n > CLASS_MAX.get(row["size"].removesuffix(".0"), 10**9):
        return ""
    return next(b for top, b in BANDS if n <= top)


# ---------------------------------------------------------------- collect

def sealed(store):
    """{year: (file on disk, its name in the shared raw store)}, matched by hash, so a renamed or changed file cannot pass."""
    names = {h: p for h, p in (ln.split("  ", 1) for ln in SEAL.read_text().splitlines()) if p.startswith(STORE_DIR)}
    out = {}
    for p in sorted(store.iterdir()):
        year = next((y for y in YEARS if f"Summary_Data_{y}" in p.name), None)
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
    done = {r["id"] for f in HERE.parent.glob("new-plants-*/packet.csv") if f.parent not in (here, HERE) for r in table(f)}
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


def newest(found):
    """{plant: its newest filing at the street}, for the geocoder's question."""
    out = {}
    for r in found:
        out.setdefault(r["id"], r)
    return out


# ---------------------------------------------------------------- mint

def county_names():
    """FIPS code -> the Atlas's usual spelling."""
    out = {}
    for line in FIPS.read_text(encoding="utf-8").splitlines()[1:]:
        _, state, county, _, name, *_ = line.split("|")
        out[state + county] = name.removesuffix(" County") if name.endswith(" County") else name[:-5] + " (City)" if name.endswith(" city") else name
    return out


def place(answer, city, state, zip_code, names):
    """County and point from one exact Census answer in the plant's own city, state and ZIP; else nothing."""
    if not answer or answer[2:4] != ["Match", "Exact"]:
        return {}
    c, s, z = (x.strip() for x in answer[4].rsplit(",", 3)[1:])
    if s != state or c.casefold() != city.casefold() or z != zip_code or answer[8] + answer[9] not in names:
        return {}
    lon, lat = answer[5].split(",")
    return dict(county=names[answer[8] + answer[9]], county_source="physical_address", latitude=lat, longitude=lon, geocode_precision="address_interpolated")


def choose(rows, held):
    """(filing, '') or (None, reason). rows: the filings at the plant's house number and ZIP. held: name keys of the company."""
    top = max(r["year"] for r in rows)
    if top < "2024":
        return None, "newest_filing_before_2024"
    now = [r for r in rows if r["year"] == top]
    ours = [r for r in now if A.name_key(r["establishment_name"]) in held]
    others = [r for r in now if not {A.name_key(r["establishment_name"]), A.name_key(r["company_name"])} & held]
    if others:
        return None, "another_company_files_there" if len(others) < len(now) else "filed_name_not_on_the_company_record"
    if not ours:
        return None, "filing_names_the_plant_not_the_company"
    if len(ours) > 1 or len(now) > 1:
        return None, "several_filings_at_the_street"
    return ours[0], ""


class Atlas:
    """The held records, indexed the ways a repeat can hide."""

    def __init__(self, data):
        self.tables = A.load_tables(data)
        self.sites = {r["site_id"]: r for r in self.tables["sites"].rows}
        self.orgs = {r["org_id"]: r for _, r in A.org_rows(self.tables)}
        self.idx = Index(list(self.sites.values()), [r for r in self.tables["organizations"].rows], self.tables["ecosystem"].rows, self.tables["programs"].rows, self.tables["registry_links"].rows)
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
    return next((ring for head, ring in NAICS_RING if naics.startswith(head) and naics in TITLE), "")


def rows_for(sid, f, ring, size, oid=""):
    """The filing's evidence rows for one new plant, and for its company when that is new too."""
    quote = f"quote: {f['establishment_name']}, {f['street_address']}, {f['city']}, {f['state']} {f['zip_code']}"
    ref = f"OSHA ITA Form 300A CY{f['year']}; ITA record id {f['record_id']}; filing year {f['year']}; {f['file']}!{f['member']}@{f['row']}"
    says = [("existence", "supports_C", "plant at this street", ""), ("address", "supports_C", "physical site street", "physical"),
            ("scope", "supports_C", f"Federal manufacturing classification NAICS {f['naics_code']}: {TITLE[f['naics_code']]}; no capability inference", ""),
            ("code", "supports_C", f"naics_primary {f['naics_code']}, the code on the company's own filing", ""),
            ("parent", "supports_C", "the plant's filing is in the name of the held company", ""),
            ("activity", "supports_C", f"people worked at this plant in {f['year']}", ""),
            ("liveness", "supports_C", f"in operation during {f['year']}: the company filed its yearly injury summary for this plant", "")]
    if size:
        says.append(("size_band", "supports_B", f"employee_band_site={size}; OSHA ITA Form 300A, filing year {f['year']}", ""))
    row = lambda table_, rid, kind, effect, text, role: dict(
        evidence_id="", record_table=table_, record_id=rid, claim_type=kind, claim_detail=f"{text}; {quote}", source_class="government_filing", source_ref=ref, observed_date=f"{f['year']}-12-31",
        tier_effect=effect, created_by=BY, notes=f"Read {READ}.", address_role=role)
    return [row("sites", sid, *x) for x in says] + [row("organizations", oid, *x) for x in says if oid and x[0] in ("existence", "scope", "code", "activity", "liveness")]


def gate(rows, idx):
    """'' when the repository's own evidence gate passes every row, else its first reason."""
    for ev in rows:
        verdict, reason, _ = judge(ev, idx)
        if verdict == "PASS" and ev["source_class"] in STRICT_FILING_CLASSES and (strict := strict_filing_verdict(ev, idx, AS_OF)):
            verdict, reason = strict
        if verdict != "PASS":
            return f"{ev['claim_type']}: {verdict} {reason}"
    return ""


def company(r):
    """A new company record. Its head office stays blank: a plant's address never stands in for it."""
    name = readable(r["company_name"])
    kind = "llc" if re.search(r"\bL\.?L\.?C\.?$", name, re.I) else "partnership" if re.search(r"\bL\.?L?\.?P\.?$", name) else "corporation" if re.search(r"\b(inc|incorporated|corp|corporation)\.?$", name, re.I) else "unknown"
    return dict(org_id="ORG-NEW", legal_name=name, trade_names="" if short(name) == name else short(name), entity_type=kind, hq_country="US", hq_in_scope="national_us",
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
        return gate(rows, idx)
    finally:
        del idx.sites["SITE-NEW"]
        for oid in held:
            idx.orgs.pop(oid), idx.tables["organizations"].pop(oid)
        for cached in ("_by_street", "_by_key"):
            idx.__dict__.pop(cached, None)


def settle(r, found, queued, atlas, geo, counties, new, searched):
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
    said = {A.name_key(x) for x in (r["company_name"], *(v for f in found for v in (f["establishment_name"], f["company_name"]))) if telling(A.name_key(x), found[0]["city"])}
    oid = r["org_id"]
    if oid and oid not in atlas.orgs:
        return no("company_record_not_found", oid)
    if why := atlas.repeat(found[0], said, oid):   # repeats and ring conflicts first, so a plant that waits for a ruling has passed everything else
        return no(*why)
    ring = ring_of(found[0]["naics_code"])
    if not ring or ring != r["ring"]:
        return no("ring_differs_from_the_filed_code", f"{found[0]['naics_code']} and ring {r['ring'] or 'not read'}")
    if not oid:
        holders = set().union(*(atlas.idx.key_holders(k) for k in said))
        domain = A.domain_key(r["website"])
        holders |= atlas.domains.get(domain, set()) if domain else set()
        if holders:
            return no("company_may_be_held", ";".join(sorted(holders)))
        if not said & {A.name_key(f["establishment_name"]) for f in found} & {A.name_key(r["company_name"])}:
            return no("new_company_and_the_filing_names_the_plant")
        if A.name_key(r["company_name"]) in new:
            return no("new_company_with_several_plants", new[A.name_key(r["company_name"])])
        org = company(r)
        atlas.idx.tables["organizations"]["ORG-NEW"] = atlas.idx.orgs["ORG-NEW"] = org
        oid = "ORG-NEW"
    org = atlas.idx.orgs[oid]
    if oid not in atlas.idx.tables["organizations"] or org["status"] != "active":
        return no("company_record_not_active", oid)
    f, why = choose(found, atlas.idx.org_keys(oid))
    if why:
        return no(why, oid)
    if not f["as_listed"]:   # a tolerant match finds other firms at the address; it never proves the plant's own street
        return no("street_spelled_another_way", f["street_address"])
    if not street(f["street_address"])[0] or re.search(r"\bp\.?\s*o\.?\s*box\b", f["street_address"], re.I) or "(" in f["street_address"]:
        return no("street_not_plain")
    if other := [q["name"] for q in queued if q["org_id"] != oid and A.name_key(q["name"]) not in said]:
        return no("another_queue_names_another_company", "; ".join(other))
    city, address = readable(f["city"].upper() if re.search(r"\b[A-Z]{2,}[a-z]", f["city"]) else f["city"]), readable(f["street_address"])
    answer = geo.get(r["id"])
    where = place(answer, city, f["state"], f["zip_code"], counties) if answer and answer[1].startswith(address + ", ") else {}   # an answer to another street is no answer
    if f["state"] == "OH" and not where:
        return no("ohio_county_not_settled")
    if A.shard_of("site", f["state"], "US")[1] != "ok":
        return no("no_shard_for_the_state", f["state"])
    asked = dict(domain=r["website"], name=r["company_name"], street=f["street_address"], city=f["city"], state=f["state"], zip_=f["zip_code"])
    searched[r["id"]] = steps = A.dedupe(atlas.tables, **asked)   # scripts/atlas.py dedupe-check, all five steps
    at = lambda *n: sorted({h["id"] for i in n for h in steps["steps"][i]["hits"]} - {oid})
    if at(2):
        return no("street_in_a_note", ";".join(at(2)))
    if other := at(0, 1, 3, 4) if oid == "ORG-NEW" else at(0, 1):   # website or name held by another record: flag it, never choose
        return no("company_may_be_held", ";".join(other))
    names = [org["legal_name"], *re.split(r"\s*[;|]\s*", org["trade_names"])]
    label = next((n for n in names if A.name_key(n) == A.name_key(r["company_name"])), org["legal_name"])
    if oid == "ORG-NEW":
        source = f"OSHA ITA Form 300A CY{f['year']} record {f['record_id']} ({f['establishment_name']})"
        org.update(ring_primary=ring, naics_primary=f["naics_code"], naics_primary_source_name=source, sources=source, description_1line=f"{TITLE[f['naics_code']]} (NAICS {f['naics_code']}), as filed for its plant in {readable(f['city'])}, {f['state']}."[:180],
                   notes=f"Found {READ} in OSHA's yearly injury filings ({r['id']}). No held company matched by name, former name, parent or website. The head office is not known yet.")
    site = dict(org_id=oid, site_name=f"{short(label)} - {city}", site_type="manufacturing_plant", street_address=address, city=city, state=f["state"], zip=f["zip_code"], country="US", ring_primary=ring,
                naics_primary=f["naics_code"], naics_primary_source_type="government_filing", naics_confidence="medium", employee_band_site=band(f), operating_status="active", verification_tier="C",
                last_verified=READ, created_by=BY, sources=f"OSHA ITA Form 300A CY{f['year']} record {f['record_id']} ({f['establishment_name']})",
                notes=f"Found {READ} in OSHA's yearly injury filings ({r['id']}). Searched first by street, by name and town, by former and parent names, and by website; no held plant matched. "
                      f"Readers from two model families confirmed on the company's website that it runs a factory here and makes mainly polymer products. Those pages are not yet archived, so nothing from them is on this record.", **where)
    return site, f, ring, "", ""


def mint(a):
    atlas = Atlas(a.data)
    here = a.folder
    checked, found = table(here / "checked.csv"), defaultdict(list)
    for f in table(here / "filings.csv"):
        found[f["id"]].append(f)
    queued = defaultdict(list)
    for q in table(here / "queued.csv"):
        queued[q["id"]].append(q)
    geo = {r[0]: r for r in csv.reader((here / "geo_response.csv").open(newline="", encoding="utf-8"))}
    counties, new, searched, holds, ready, at = county_names(), {}, {}, [], [], {}
    for r in checked:
        site, f, ring, why, detail = settle(r, found[r["id"]], queued[r["id"]], atlas, geo, counties, new, searched)
        org = atlas.idx.orgs.pop("ORG-NEW", None)
        if not why:
            org = org if site["org_id"] == "ORG-NEW" else None
            why = gate_on(atlas, site, org, rows_for("SITE-NEW", f, ring, site["employee_band_site"], "ORG-NEW" if org else ""))
            detail, why = (why, "gate_refuses_the_row") if why else ("", "")
        if r["second_family"] != "VERIFIED" and (not why or why in RULINGS):   # so every plant that waits for a ruling is one that both model families confirmed
            why, detail = "second_family_" + (r["second_family"].lower() or "not_read"), r["second_family_reason"]
        atlas.idx.tables["organizations"].pop("ORG-NEW", None)
        first = f or (found[r["id"]] or [{}])[0]
        if r["verdict"] == "VERIFIED" and first:
            at[r["id"]] = street(first["street_address"])[0], first["zip_code"]
        if not why and (rival := next((x["id"] for x, *_ in ready if at[x["id"]] == at[r["id"]]), "")):
            why, detail = "twice_in_this_batch", rival
        if why:
            verdict, settled = (r["verdict"], r["fact"]) if r["verdict"] != "VERIFIED" else ("STILL_UNCERTAIN", SETTLES[why])
            holds.append(dict(id=r["id"], verdict=verdict, reason=why, settled_by=settled, detail=detail, establishment_name=first.get("establishment_name", ""), company_name=r["company_name"] or first.get("company_name", ""),
                              city=first.get("city", ""), state=first.get("state", ""), zip=first.get("zip_code", "")))
        else:
            if org:
                new[A.name_key(org["legal_name"])] = r["id"]
            ready.append((r, site, org, f, ring))
    owner = {at[r["id"]]: r["id"] for r, *_ in ready}   # one address, one plant: the loaded filing keeps it, else the first that only waits for a ruling, else the first
    for h in sorted(holds, key=lambda h: (h["reason"] not in RULINGS, h["reason"] != "second_family_not_read")):
        if h["id"] in at and owner.setdefault(at[h["id"]], h["id"]) != h["id"]:
            h.update(reason="twice_in_this_batch", settled_by=SETTLES["twice_in_this_batch"], detail=owner[at[h["id"]]])
    ready, later = ready[:a.take], ready[a.take:]
    holds += [dict(id=r["id"], verdict="VERIFIED", reason="next_batch", settled_by=SETTLES["next_batch"], detail="", establishment_name=f["establishment_name"], company_name=r["company_name"], city=s["city"], state=s["state"], zip=s["zip"]) for r, s, _, f, _ in later]
    packet, evidence, sites, orgs = [], [], [], []
    for n, (r, site, org, f, ring) in enumerate(ready):
        site["site_id"] = f"SITE-{a.first_site + n:06d}"
        if org:
            site["org_id"] = org["org_id"] = f"ORG-{a.first_org + len(orgs):06d}"
            orgs.append(org)
        for ev in rows_for(site["site_id"], f, ring, site["employee_band_site"], org and org["org_id"]):
            evidence.append(ev | {"evidence_id": f"EVD-{a.first_evidence + len(evidence):06d}"})
        sites.append(site)
        packet.append(dict(site, also_queued_in=";".join(sorted({q["queue"] for q in queued[r["id"]]})), id=r["id"], verdict="VERIFIED", tier=site["verification_tier"], website_not_recorded=r["website"] if org else "", new_org="yes" if org else "", ring=ring, naics=f["naics_code"], band=site["employee_band_site"], filing_year=f["year"], read_as_making=r["what_it_makes"], processes_read=r["processes"], **{k: r[k] for k in PACKET[-6:]}))
    assert len(evidence) <= 1000, "more than 1,000 evidence rows: lower --take"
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
    if a.apply:
        for state in sorted({s["state"] for s in sites}):
            mine = [s for s in sites if s["state"] == state]
            append_sorted(a.data / f"sites_{state}.csv", [{h: s.get(h, "") for h in heads["sites"]} for s in mine], "site_id")
            ids = {s["site_id"] for s in mine}
            append_sorted(a.data / f"evidence_sites_{state}.csv", [e for e in evidence if e["record_id"] in ids], "evidence_id")
        if orgs:   # no head office is known, so the residual shard is the rule (SCHEMA Appendix C)
            append_sorted(a.data / "organizations_US.csv", [{h: o.get(h, "") for h in heads["organizations"]} for o in orgs], "org_id")
            append_sorted(a.data / "evidence_organizations_US.csv", [e for e in evidence if e["record_table"] == "organizations"], "evidence_id")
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
    m = sub.add_parser("mint")
    m.add_argument("--data", type=Path, default=ROOT / "data")
    m.add_argument("--out", type=Path, default=HERE)
    m.add_argument("--folder", type=Path, default=HERE)
    m.add_argument("--first-site", type=int, required=True)
    m.add_argument("--first-org", type=int, required=True)
    m.add_argument("--first-evidence", type=int, required=True)
    m.add_argument("--waiting", type=Path, help="also write the web facts that wait for an archived page")
    m.add_argument("--take", type=int, default=125)
    m.add_argument("--apply", action="store_true")
    m.set_defaults(go=mint)
    a = ap.parse_args()
    a.go(a)


if __name__ == "__main__":
    main()
