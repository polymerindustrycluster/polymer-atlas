"""Check the new-source plant packet.

Default run: the tables against each other, against README.md and AUDIT.md, and against the Atlas IDs. It does NOT open a source.
--replay FOLDER: also looks for every quote, reject quote and OSHA record in the saved pages. FOLDER holds the saved pages under any
name; each is found by the hash in sources.csv or rows.csv. The pages are not in this repository.
--self-test: plants errors and expects each to be refused.
"""
import collections
import copy
import csv
import glob
import hashlib
import html
import io
from pathlib import Path
import re
import subprocess
import sys
import zipfile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
FILES = ("plants", "already_listed", "status", "rows", "lists", "sources", "capture")
COUNTS = {"plants": 119, "already_listed": 9, "status": 58, "rows": 1628, "lists": 21, "capture": 195}
WORDS = ("VERIFIED", "REJECT", "STILL_UNCERTAIN")
STATUS = {"active", "idled", "unknown", ""}  # never "closed": no page here says an Atlas plant has closed
WITHHELD = "name withheld: source is leads only"
CONTACT = re.compile(r"[\w.+-]+@[\w-]+\.\w|(?<!\d)\(?[2-9]\d\d\)?[-. ]\d{3}[-. ]\d{4}(?!\d)")
# Lists and state releases are leads only, so no confirmed plant may cite one.
LISTS = re.compile(r"//[^/]*(fmcs\.gov|penndot|ohio\.gov|state\.oh\.us|txdot\.gov|wisconsindot|dot\.ny\.gov|sbir\.gov|usaspending|nhtsa|arcgis|"
                   r"environmentalintegrity|nc\.gov|in\.gov|workforce\.|warn)|//[^ ]*/warn", re.I)


# Terms that limit copying (owner ruling, December 25, 2026): never quoted or cited anywhere in the packet.
LIMITED = re.compile(r"fmcs\.gov|commerce\.nc\.gov|wisconsindot|environmentalintegrity|tnecd|madeinalabama|vedp|iedc\.in\.gov", re.I)

# Status rows whose dates were read in the notice, the state's list or the article, but are not in the quoted words.
UNQUOTED = {"s01-041", "s02-001", "s02-003", "s02-006", "s02-007", "s08-050"}
# Changes to unknown that rest on the public file of layoff notices alone. No news or company page says it, so landing needs one.
NOTICE_ONLY = {"s01-027", "s01-037", "s01-039", "s01-044"}
NOT_CHECKED = ("Not checked by this run: that a quote is on its page, that an OSHA record is real, that a reject quote is on its page, or that a "
               "ring is right for the work done. --replay checks the first three and needs the saved pages. Nothing here checks that a plant still runs.")
# What each list is called in README.md
LABEL = {"epa-recycling-infrastructure-map": "EPA recycling map", "fmcs-f7-notices": "Federal bargaining notices (FMCS)",
         "sbir-award-files": "Federal small business research awards (SBIR)", "nhtsa": "Federal tire plant codes (NHTSA)", "penndot-bulletin-15": "Pennsylvania road supply list",
         "txdot-material-producer-lists": "Texas road supply lists", "econ-dev-announcements": "State job announcements",
         "oregon-deq-responsible-end-markets": "Oregon recycling end markets", "ohio-dot-approved-lists": "Ohio road supply lists",
         "michigan-egle-scrap-tire": "Michigan scrap tire list", "georgia-epd-scrap-tire": "Georgia scrap tire list", "eip-plastics-plants-inventory": "Inventory of U.S. Plastics Plants"}
# A quoted notice row: state, company, short name, blank, town, workers, notice date, layoff date, kind.
NOTICE = re.compile(r'(?:[0-9a-f]{16},)?[A-Z]{2},(?:"[^"]*"|[^,"]*),(?:"[^"]*"|[^,"]*),(?:"[^"]*"|[^,"]*),(?:"[^"]*"|[^,"]*),\d*,([\d-]*),([\d-]*)(?:,.*)?')


def load():
    d = {n: list(csv.DictReader(open(HERE / f"{n}.csv", encoding="utf-8", newline=""))) for n in FILES}
    return d | {n: " ".join((HERE / n).read_text(encoding="utf-8").split()) for n in ("README.md", "AUDIT.md")}


def zips():
    """The states that the Atlas already has for each three-digit ZIP area."""
    out = collections.defaultdict(set)
    for path in glob.glob(str(ROOT / "data/sites_*.csv")):
        for r in csv.DictReader(open(path, encoding="utf-8", newline="")):
            if re.match(r"\d{5}", r["zip"]):
                out[r["zip"][:3]].add(r["state"])
    return out


def stated(d):
    """Every count that README.md and AUDIT.md state, worked out from the tables."""
    plants, rows, status = d["plants"], d["rows"], d["status"]
    sure = [p for p in plants if p["verdict"] == "VERIFIED"]
    v = collections.Counter(r["verdict"].split()[0] for r in rows)
    run = collections.Counter(p["running_check"].split(":")[0] for p in sure)
    said = collections.Counter(r["fact"].split(":")[0] for r in rows if r["verdict"] == "REJECT")
    shut = sum(s["verdict"] == "REJECT" and s["reading"] == "closed" for s in status)
    other = sum(s["verdict"] == "REJECT" for s in status) - shut
    yes, unsure = len(sure), len(plants) - len(sure)
    asked = collections.Counter(p["openai_reader"] for p in plants)["confirmed"]
    new = sum(r["fact"].startswith("NSP-") and r["verdict"] == "VERIFIED" for r in rows)
    readme = [f"We read {len(rows):,} rows from {len(d['lists'])} public lists", f"**{yes} plants are new to the Atlas and confirmed by two readers",
              f"| {len(plants)} | One row per new plant: {yes} VERIFIED, {unsure} STILL_UNCERTAIN", f"| [already_listed.csv](already_listed.csv) | {len(d['already_listed'])} |",
              f"| [status.csv](status.csv) | {len(status)} |", f"| [rows.csv](rows.csv) | {len(rows):,} |", f"| [lists.csv](lists.csv) | {len(d['lists'])} |",
              f"| [capture.csv](capture.csv) | {len(d['capture'])} | The {len({c['url'] for c in d['capture']})} pages",
              f"## The {len(rows):,} rows", f"| VERIFIED | {v['VERIFIED']} | {new} rows for the {yes} new plants, and {v['VERIFIED'] - new} status findings |",
              f"| DUPLICATE_OF | {v['DUPLICATE_OF']} |", f"| REJECT | {v['REJECT']} | The page shows no polymer plant ({said['the page says']}), a notice about another plant ({other}), or a closed plant ({shut}) |",
              f"| STILL_UNCERTAIN | {v['STILL_UNCERTAIN']:,} | Not settled. {sum('settled with the OSHA list' in r['fact'] for r in rows)} of these are on the OSHA list",
              f"adds up to more than {yes}.", f"`public list only` on {sum(p['street_from'] == 'public list only' for p in sure)} confirmed plants",
              f"{sum(not p['street'] for p in sure)} confirmed plants have no street", f"OpenAI confirmed {asked} of the {len(plants)}",
              f"{sum(bool(s['proposed_status']) for s in status)} changes are proposed", f"The other {said['the page says']} rejects",
              f"{sum('does not decide it' in r['fact'] for r in rows)} rows that a reader ruled out"]
    readme += [f"| {k} | {run[k]} |" for k in ("2025 filing", "Dated page", "Sale found", "Nothing found")]
    readme += [f"| {LABEL[r['source_id']]} | {r['new_plants_confirmed']} |" for r in d["lists"] if r["new_plants_confirmed"] != "0"]
    readme += [f"| {s['atlas_site_id']} " for s in status if s["proposed_status"]]
    audit = [f"all {len(plants)} plants", f"{asked} of the {len(plants)} plants", f"{yes} are VERIFIED"]
    return {"README.md": readme, "AUDIT.md": audit}


def held():
    ids = set()
    for kind, key in (("sites", "site_id"), ("organizations", "org_id")):
        for path in glob.glob(str(ROOT / f"data/{kind}_*.csv")):
            ids |= {r[key] for r in csv.DictReader(open(path, encoding="utf-8", newline=""))}
    return ids


def problems(d, ids, areas):
    out = []

    def need(ok, text):
        if not ok:
            out.append(text)
    counts = {n: len(d[n]) for n in COUNTS}
    need(counts == COUNTS, f"row counts {counts}")
    tally = collections.Counter(r["verdict"].split()[0] for r in d["rows"])
    need(tally == {"VERIFIED": 109, "DUPLICATE_OF": 231, "REJECT": 104, "STILL_UNCERTAIN": 1184}, f"verdict counts {dict(tally)}")
    need(collections.Counter(p["verdict"] for p in d["plants"]) == {"VERIFIED": 89, "STILL_UNCERTAIN": 30}, "plant verdict counts")
    for name, lines in stated(d).items():
        for line in lines:
            need(line in d[name], f"{name} does not say, as the tables do: {line}")
    by_list = collections.Counter((r["source_id"], r["verdict"].split()[0]) for r in d["rows"])
    need({r["source_id"] for r in d["lists"]} == {k[0] for k in by_list}, "lists.csv names other lists than rows.csv")
    for r in d["lists"]:
        parts = {v: int(r[v]) for v in WORDS + ("DUPLICATE_OF",)}
        need(all(by_list[r["source_id"], v] == n for v, n in parts.items()) and sum(parts.values()) == int(r["rows"]), f"lists: {r['source_id']} counts")
        n = sum(p["verdict"] == "VERIFIED" and r["source_id"] in p["found_in"].split(";") for p in d["plants"])
        need(n == int(r["new_plants_confirmed"]), f"lists: {r['source_id']} new plants")
    for name, key in (("rows", "row_id"), ("plants", "packet_id"), ("status", "status_id")):
        need(len({r[key] for r in d[name]}) == len(d[name]), f"{name}: repeated {key}")
    verdict, fact, sources = ({r["row_id"]: r[k] for r in d["rows"]} for k in ("verdict", "fact", "source_id"))
    for r in d["rows"] + d["status"]:
        v, key = r["verdict"], r.get("row_id") or r.get("status_id")
        if v.startswith("DUPLICATE_OF "):
            need(v.split()[1] in ids, f"{key}: {v} is not a held record")
        else:
            need(v in WORDS, f"{key}: verdict {v!r}")
    named = {row for x in d["plants"] + d["already_listed"] for row in x["lane_rows"].split(";")} | {s["status_id"] for s in d["status"]}
    for r in d["rows"]:
        need(r["fact"] or r["verdict"].startswith("DUPLICATE_OF"), f"{r['row_id']}: {r['verdict']} without a fact")
        if r["verdict"] == "REJECT" and r["fact"] != "see status.csv":
            need(r["fact"].startswith("the page says: ") and r["fact_url"] and re.fullmatch(r"[0-9a-f]{64}", r["fact_sha256"]), f"{r['row_id']}: REJECT without a page")
        if r["source_id"] in ("fmcs-f7-notices", "wisdot-approved-products", "eip-plastics-plants-inventory") and r["verdict"] == "STILL_UNCERTAIN" and r["row_id"] not in named:
            need(r["company"] == WITHHELD, f"{r['row_id']}: names a lead from a limited source")
    hashed, seen = {s["url"] for s in d["sources"]}, set()
    captured = {(c["record_id"], c["url"], c["quote"]) for c in d["capture"]}
    for p in d["plants"]:
        i = p["packet_id"]
        for row in p["lane_rows"].split(";"):
            need((verdict.get(row), fact.get(row)) == (p["verdict"], i), f"{i}: row {row} disagrees")
        place = (re.sub(r"\W", "", p["street"].lower()) or p["company"], p["city"].lower(), p["state"])
        need(place not in seen, f"{i}: same place twice")
        seen.add(place)
        need(not p["org_id"] or p["org_id"].startswith("ORG-") and p["org_id"] in ids, f"{i}: {p['org_id']} is not a held organization")
        need(not p["zip"] or p["state"] in areas.get(p["zip"][:3], {p["state"]}), f"{i}: ZIP {p['zip']} is not in {p['state']}")
        printed = re.findall(rf"\b{p['state']}[ ,.]*(\d{{5}})\b", p["place_quote"] + " " + p["making_quote"])
        need(not (p["zip"] and printed) or p["zip"] in printed, f"{i}: ZIP {p['zip']} is not the one its quote prints")
        need(p["ring"] in ("1", "2", "3", "4") or p["verdict"] != "VERIFIED", f"{i}: ring {p['ring']!r}")
        work = p["what_it_makes"].lower()
        need(not re.search(r"retread", work) or p["ring"] == "1", f"{i}: a retreader outside Ring 1")
        ground = re.search(r"grind|shred", work) and not re.search(r"pellet|wash|compound|tile|resin|strapping|extru", work)
        need(not ground or p["ring"] == "3" or "Ring" in p["operator_note"], f"{i}: grinding alone is Ring 3")
        if p["verdict"] == "VERIFIED":
            need(re.match(r"2025 filing: OSHA record \d{7}, |Dated page: .*20(25|26)|Sale found: |Nothing found: ", p["running_check"]), f"{i}: no check that it still runs")
            need(p["claude_reader"] == p["openai_reader"] == "confirmed", f"{i}: VERIFIED without both readers")
            need(all(p[k] for k in ("making_quote", "place_quote", "city", "state")), f"{i}: VERIFIED without making and place")
            cited = [(p["making_url"], p["making_quote"]), (p["place_url"], p["place_quote"])]
            if p["support_url"]:
                cited += zip(p["support_url"].split(" | "), p["support_quote"].split(" | "), strict=True)
            for url, quote in cited:
                need(url in hashed, f"{i}: {url} is not in sources.csv")
                need(not LISTS.search(url), f"{i}: rests on a list that is leads only")
                need("osha.gov" in url or (i, url, quote) in captured, f"{i}: a quote from {url} is not in capture.csv")
            words = " ".join(q for _, q in cited).lower()
            need(any(w in words for w in re.findall(r"\w{4,}", p["city"].lower())), f"{i}: no quote names the town")
            need(p["street_from"] != "page read" or p["street"].split()[0].lower() in words, f"{i}: no quote gives the street number")
        else:
            need(p["settling_fact"], f"{i}: STILL_UNCERTAIN without a settling fact")
    confirmed = {p["packet_id"] for p in d["plants"] if p["verdict"] == "VERIFIED"}
    changed = {s["atlas_site_id"] for s in d["status"] if s["proposed_status"]}
    closed = {s["status_id"] for s in d["status"] if s["reading"] == "closed" and s["verdict"] == "REJECT"}
    digest = {s["url"]: s["page_sha256"] for s in d["sources"]}
    need(all(re.fullmatch(r"[0-9a-f]{64}", h) for h in digest.values()), "sources.csv: a page has no hash")
    for c in d["capture"]:
        need(c["page_sha256"] == digest.get(c["url"]), f"capture: {c['record_id']} has another hash than sources.csv")
        need(c["record_id"] in confirmed | changed | closed, f"capture: {c['record_id']} is not confirmed")
        need(len(c["quote"]) >= 20, f"capture: {c['record_id']} quote under 20 characters")
    for s in d["status"]:
        i = s["status_id"]
        need(verdict.get(i) == s["verdict"], f"{i}: rows.csv disagrees")
        need(s["verdict"] != "STILL_UNCERTAIN" or s["settling_fact"], f"{i}: STILL_UNCERTAIN without a settling fact")
        need(s["proposed_status"] in STATUS, f"{i}: proposed {s['proposed_status']!r}")
        if s["proposed_status"]:
            need(s["verdict"] == "VERIFIED" or s["proposed_status"] == "unknown", f"{i}: a change without a verified finding")
            pages = [c for c in d["capture"] if c["record_id"] == s["atlas_site_id"]]
            need(i in NOTICE_ONLY and s["proposed_status"] == "unknown" and s["evidence_urls"] or any(c["url"] in s["evidence_urls"] and c["quote"] in s["evidence_quotes"] for c in pages), f"{i}: a change without a page to capture")
        need(not s["atlas_site_id"] or s["atlas_site_id"].startswith("SITE-") and s["atlas_site_id"] in ids, f"{i}: not a held site")
        need(s["reading"] != "closed" or s["openai_reader"] == "confirmed", f"{i}: closed without both readers")
        need(not (s["verdict"] == "VERIFIED" or i in closed) or (s["evidence_urls"] and s["evidence_quotes"]), f"{i}: a finding without evidence")
        for day in filter(None, (s["notice_date"], s["layoffs_or_closing_from"])):
            y, m, n = day.split("-")
            need(i in UNQUOTED or any(x in s["evidence_quotes"] for x in (day, f"{m}/{n}/{y}", f"{int(m)}/{int(n)}/{y}")), f"{i}: {day} is not in a quote")
        for q in s["evidence_quotes"].split(" | "):
            row = NOTICE.fullmatch(q)
            need(not row or (s["notice_date"], s["layoffs_or_closing_from"]) == row.groups(), f"{i}: dates differ from the quoted notice")
        need(sources[i] != "fmcs-f7-notices" or i == "s02-024" or not s["notice_date"], f"{i}: copies a date from a limited source")
    for name in FILES:
        for r in d[name]:
            for k, v in r.items():
                if name != "lists" and LIMITED.search(v):
                    out.append(f"{name}: cites a source whose terms limit copying: {v[:60]}")
                if "url" not in k and CONTACT.search(v):
                    out.append(f"{name}: contact detail in {k}: {v[:60]}")
    return out


def plain(text):
    text = re.sub(r"[^a-z0-9]+", " ", html.unescape(html.unescape(text or "")).lower()).strip()
    return re.sub(r"\b(\w+)( \1\b)+", r"\1", text)  # a PDF can print one word twice


def words(path):
    body = path.read_bytes()
    if body[:4] == b"%PDF":
        return plain(subprocess.run(["pdftotext", "-layout", str(path), "-"], capture_output=True, text=True, check=True).stdout)
    text = body.decode("utf-8", "replace")
    if re.search(r"(?i)<html|<body|<div", text):
        text = re.sub(r"<[^>]+>", " ", re.sub(r"(?is)<(script|style)\b.*?</\1>", " ", text))
    return plain(text)


def osha_rows(path):
    if zipfile.is_zipfile(path):
        box = zipfile.ZipFile(path)
        handles = [io.TextIOWrapper(box.open(n), encoding="latin-1", newline="") for n in box.namelist() if n.endswith(".csv")]
    else:
        handles = [open(path, encoding="latin-1", newline="")]
    for handle in handles:
        table = csv.reader(handle)
        head = [re.sub(r"\W", "", h).lower() for h in next(table)]
        at = [next((k for k, h in enumerate(head) if h.endswith("id") and h not in ("establishment_id",)), 0)]
        at += [head.index(k) for k in ("establishment_name", "street_address")]
        for r in table:
            if len(r) > max(at):
                yield tuple(r[k] for k in at)


class Saved:
    """The saved pages, found by hash."""

    def __init__(self, d, folder):
        self.files = {hashlib.sha256(p.read_bytes()).hexdigest(): p for p in Path(folder).iterdir() if p.is_file()}
        self.pages, self.text, self.osha = collections.defaultdict(set), {}, {}
        for s in d["sources"]:
            self.pages[s["url"]].add(s["page_sha256"])
            if "osha.gov" in s["url"] and s["page_sha256"] in self.files:
                year = re.search(r"Data_(20\d\d)", s["url"])[1]
                self.osha[year] = {k: (plain(a), plain(b)) for k, a, b in osha_rows(self.files[s["page_sha256"]])}

    def has(self, digests, quote):
        for h in digests:
            if h in self.files:
                if h not in self.text:
                    self.text[h] = words(self.files[h])
                if plain(quote) in self.text[h]:
                    return True
        return False


def replay(d, saved):
    """Look for every quote and OSHA record in the saved pages."""
    out, n = [], collections.Counter()

    def web(who, url, quote):
        n["quotes"] += 1
        if not saved.has(saved.pages.get(url, ()), quote):
            out.append(f"{who}: quote not in the saved copy of {url}: {quote[:60]}")

    def record(who, year, number, name, street):
        n["OSHA records"] += 1
        a, b = saved.osha.get(year, {}).get(number, ("", ""))
        if not a or plain(name) != a or plain(street) not in b:
            out.append(f"{who}: OSHA record {number} for {year} does not match")

    def cited(who, url, quote):
        if "osha.gov" not in url:
            return web(who, url, quote)
        year = re.search(r"Data_(20\d\d)", url)[1]
        m = re.search(r"record (\d+); establishment_name: (.*?); company_name: .*?; address: (.*?),", quote)
        row = next(csv.reader([quote]))
        record(who, year, *(m.groups() if m else (row[0], row[1], row[5]) if len(row) > 5 else ("?", "?", "?")))
    for p in d["plants"]:
        pairs = [(p["making_url"], p["making_quote"]), (p["place_url"], p["place_quote"])]
        pairs += zip(p["support_url"].split(" | "), p["support_quote"].split(" | ")) if p["support_url"] else []
        for url, quote in pairs:
            if quote:
                cited(p["packet_id"], url, quote)
        if m := re.match(r"2025 filing: OSHA record (\d+)", p["running_check"]):
            n["OSHA records"] += 1
            street = saved.osha.get("2025", {}).get(m[1], ("", ""))[1]
            if not street or p["street"] and street.split()[0] != p["street"].split()[0].lower():
                out.append(f"{p['packet_id']}: running_check record {m[1]} is not at this street in the 2025 file")
    for c in d["capture"]:
        web(c["record_id"], c["url"], c["quote"])
    for s in d["status"]:
        urls = [u for u in s["evidence_urls"].split(" | ") if u]
        for quote in filter(None, s["evidence_quotes"].split(" | ")):
            if m := re.match(r"OSHA Form 300A filing for (20\d\d).*?: record (\d+); establishment_name: (.*?); company_name: .*?; address: (.*?),", quote):
                record(s["status_id"], *m.groups())
            elif re.match(r"\d{7},|20\d\d,", quote):  # a row copied from the OSHA file
                row = next(csv.reader([quote]))
                n["OSHA records"] += 1
                year = "2025" if len(row[0]) == 7 else row[0]
                want = (plain(row[1]), plain(row[5] if len(row[0]) == 7 else row[3]))
                table = saved.osha.get(year, {})
                if not (table.get(row[0]) == want if len(row[0]) == 7 else want in table.values()):
                    out.append(f"{s['status_id']}: OSHA row not in the {year} file: {quote[:60]}")
            else:
                n["quotes"] += 1
                if not any(saved.has(saved.pages[u], quote) for u in urls if "osha.gov" not in u):
                    out.append(f"{s['status_id']}: quote not in a saved page: {quote[:60]}")
    for r in d["rows"]:
        if r["fact_sha256"]:
            n["reject quotes"] += 1
            if not saved.has([r["fact_sha256"]], r["fact"].removeprefix("the page says: ")):
                out.append(f"{r['row_id']}: reject quote not in the saved page")
    return out, n


def hashes():
    lines = (HERE / "INPUTS.sha256").read_text().splitlines()
    return [f"hash differs: {path}" for want, path in (x.split("  ", 1) for x in lines)
            if hashlib.sha256((ROOT / path).read_bytes()).hexdigest() != want]


def self_test(d, ids, areas):
    def first(name, test):
        return next(i for i, r in enumerate(d[name]) if test(r))
    good, unsure = (first("plants", lambda p, v=v: p["verdict"] == v) for v in ("VERIFIED", "STILL_UNCERTAIN"))
    lead, dup = first("rows", lambda r: r["company"] == WITHHELD), first("rows", lambda r: r["verdict"].startswith("DUPLICATE_OF"))
    change = first("status", lambda s: s["proposed_status"])
    dated, org = first("status", lambda s: s["notice_date"] and s["atlas_site_id"]), first("plants", lambda p: p["org_id"])
    sure = first("status", lambda s: s["verdict"] == "VERIFIED" and not s["proposed_status"])
    state, fmcs = (first("status", lambda s, i=i: s["status_id"] == i) for i in ("s01-022", "s02-020"))
    shut = first("status", lambda s: s["reading"] == "closed")
    ground = first("plants", lambda p: p["ring"] == "3" and "toll grinding of plastics" in p["what_it_makes"])
    late = first("status", lambda s: s["status_id"] in NOTICE_ONLY)
    rej, listed = first("rows", lambda r: r["verdict"] == "REJECT"), "https://www.fmcs.gov/x"
    edits = [[("plants", good, "openai_reader", "not supported")], [("plants", good, "place_quote", "")], [("plants", good, "city", "Elsewhere")],
             [("plants", good, "making_url", d["plants"][good]["making_url"] + "x")],
             [("plants", good, "place_quote", "call 330-555-0100")], [("plants", good, "making_quote", "write to sales@example.com")],
             [("plants", unsure, "settling_fact", "")], [("plants", unsure, "verdict", "VERIFIED")], [("rows", lead, "company", "A Company")],
             [("rows", lead, "company", "A Company"), ("rows", lead, "fact", "NSP-999")], [("status", change, "evidence_quotes", "")],
             [("rows", dup, "verdict", "DUPLICATE_OF SITE-999999")], [("rows", rej, "fact", "")], [("rows", rej, "verdict", "REJECTED")],
             [("status", 0, "proposed_status", "closed")], [("status", 0, "proposed_status", "idled")],
             [("status", 0, "proposed_status", "unknown")], [("capture", 0, "page_sha256", "0" * 64)], [("status", 0, "settling_fact", "")], [("lists", 0, "rows", "1")], [("lists", 0, "VERIFIED", "1"), ("lists", 0, "STILL_UNCERTAIN", "9")],
             [("status", 0, "evidence_urls", "https://www.commerce.nc.gov/news/x")], [("plants", unsure, "making_url", "https://wisconsindot.gov/x")],
             [("status", dated, "notice_date", "")], [("status", state, "notice_date", "2026-11-03")], [("status", fmcs, "notice_date", "2025-07-21")],
             [("plants", good, "lane_rows", d["plants"][unsure - 1 if unsure - 1 != good else unsure + 1]["lane_rows"])], [("status", shut, "openai_reader", "not supported")], [("status", shut, "evidence_quotes", "")], [("status", sure, "evidence_urls", ""), ("status", sure, "evidence_quotes", "")],
             [("status", dated, "atlas_site_id", d["plants"][org]["org_id"])], [("plants", org, "org_id", d["status"][dated]["atlas_site_id"])],
             [("capture", 0, "quote", "short")], [("capture", 0, "quote", "a different line of the same page")], [("capture", 0, "record_id", d["plants"][unsure]["packet_id"])],
             [("plants", good, "zip", "10001")], [("plants", good, "ring", "")], [("plants", ground, "ring", "1")], [("plants", good, "running_check", "")],
             [("plants", good, "running_check", "Conflict: closed")], [("rows", rej, "fact_url", "")], [("rows", rej, "fact", "what it does: timber")],
             [("status", late, "evidence_urls", "")]]
    missed = []
    for edit in edits:
        bad = copy.deepcopy(d)
        for name, i, key, value in edit:
            bad[name][i][key] = value
        if not problems(bad, ids, areas):
            missed.append(str(edit))
    bad = copy.deepcopy(d)  # a plant that cites the list itself, with the page in both source files
    bad["plants"][good]["making_url"] = listed
    bad["sources"][0]["url"] = bad["capture"][0]["url"] = listed
    if not any("leads only" in p for p in problems(bad, ids, areas)):
        missed.append("a plant that rests on the list")
    bad["plants"][good]["making_url"] = bad["sources"][0]["url"] = bad["capture"][0]["url"] = "https://WWW.TXDOT.GOV/list.pdf"
    if not any("leads only" in p for p in problems(bad, ids, areas)):
        missed.append("a plant that rests on the list, in capitals")
    lines = [(name, line) for name, some in stated(d).items() for line in some]
    for name, line in lines:  # each stated count, changed
        bad = copy.deepcopy(d)
        bad[name] = bad[name].replace(line, re.sub(r"\d(?=\D*$)", lambda m: str((int(m[0]) + 1) % 10), line))
        if not problems(bad, ids, areas):
            missed.append(f"{name}: {line}")
    return missed, len(edits) + 2 + len(lines)


def replay_test(d, saved):
    good = next(p for p in d["plants"] if p["verdict"] == "VERIFIED" and "osha.gov" not in p["making_url"])
    filed = next(k for k, p in enumerate(d["plants"]) if "record " in p["support_quote"] and "osha.gov" in p["support_url"])
    ran = next(k for k, p in enumerate(d["plants"]) if p["running_check"].startswith("2025 filing"))
    rej = next(k for k, r in enumerate(d["rows"]) if r["fact_sha256"])
    missed = []
    for what in ("a quote in both tables", "an OSHA record", "a filing in running_check", "a reject quote"):
        bad = copy.deepcopy(d)
        if what == "a quote in both tables":
            for r in bad["plants"] + bad["capture"]:
                for k in ("making_quote", "quote"):
                    if r.get(k) == good["making_quote"]:
                        r[k] = "we invented this sentence for the test"
        elif what == "an OSHA record":
            bad["plants"][filed]["support_quote"] = re.sub(r"record \d+", "record 9999999", bad["plants"][filed]["support_quote"])
        elif what == "a filing in running_check":
            bad["plants"][ran]["running_check"] = "2025 filing: OSHA record 9999999, filed as A Company."
        else:
            bad["rows"][rej]["fact"] = "the page says: we invented this sentence for the test"
        if len(replay(bad, saved)[0]) <= len(replay(d, saved)[0]):
            missed.append(what)
    return missed


if __name__ == "__main__":
    data, known, areas = load(), held(), zips()
    found = problems(data, known, areas) + hashes()
    if "--self-test" in sys.argv:
        missed, n = self_test(data, known, areas)
        found += [f"planted error not refused: {m}" for m in missed]
        print(f"planted errors refused: {n - len(missed)} of {n}")
    if "--replay" in sys.argv:
        pages = Saved(data, sys.argv[sys.argv.index("--replay") + 1])
        wrong, seen = replay(data, pages)
        found += wrong
        print(f"replayed against {len(pages.files)} saved files: " + ", ".join(f"{v} {k}" for k, v in seen.items()) + f"; {len(wrong)} not found")
        if "--self-test" in sys.argv:
            missed = replay_test(data, pages)
            found += [f"planted error not refused by the replay: {m}" for m in missed]
            print(f"planted errors refused by the replay: {4 - len(missed)} of 4")
    else:
        print(NOT_CHECKED)
    tally = collections.Counter(p["verdict"] for p in data["plants"])
    print("\n".join(found) or f"OK: {tally['VERIFIED']} new plants confirmed, {tally['STILL_UNCERTAIN']} unsettled, {len(data['status'])} status rows, {len(data['rows']):,} rows accounted for")
    sys.exit(bool(found))
