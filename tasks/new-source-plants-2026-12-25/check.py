"""Check the new-source plant packet: counts, verdict words, hashes, Atlas IDs, independent evidence and no contact details."""
import collections
import copy
import csv
import glob
import hashlib
from pathlib import Path
import re
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
FILES = ("plants", "already_listed", "status", "rows", "lists", "sources", "capture")
COUNTS = {"plants": 119, "already_listed": 9, "status": 58, "rows": 1628, "lists": 21, "capture": 200}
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
# A quoted notice row: state, company, short name, blank, town, workers, notice date, layoff date, kind.
NOTICE = re.compile(r'(?:[0-9a-f]{16},)?[A-Z]{2},(?:"[^"]*"|[^,"]*),(?:"[^"]*"|[^,"]*),(?:"[^"]*"|[^,"]*),(?:"[^"]*"|[^,"]*),\d*,([\d-]*),([\d-]*)(?:,.*)?')


def load():
    return {n: list(csv.DictReader(open(HERE / f"{n}.csv", encoding="utf-8", newline=""))) for n in FILES}


def held():
    ids = set()
    for kind, key in (("sites", "site_id"), ("organizations", "org_id")):
        for path in glob.glob(str(ROOT / f"data/{kind}_*.csv")):
            ids |= {r[key] for r in csv.DictReader(open(path, encoding="utf-8", newline=""))}
    return ids


def problems(d, ids):
    out = []

    def need(ok, text):
        if not ok:
            out.append(text)
    counts = {n: len(d[n]) for n in COUNTS}
    need(counts == COUNTS, f"row counts {counts}")
    tally = collections.Counter(r["verdict"].split()[0] for r in d["rows"])
    need(tally == {"VERIFIED": 113, "DUPLICATE_OF": 231, "REJECT": 110, "STILL_UNCERTAIN": 1174}, f"verdict counts {dict(tally)}")
    need(collections.Counter(p["verdict"] for p in d["plants"]) == {"VERIFIED": 93, "STILL_UNCERTAIN": 26}, "plant verdict counts")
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
        if p["verdict"] == "VERIFIED":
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
            need(any(c["url"] in s["evidence_urls"] and c["quote"] in s["evidence_quotes"] for c in pages), f"{i}: a change without a page to capture")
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


def hashes():
    lines = (HERE / "INPUTS.sha256").read_text().splitlines()
    return [f"hash differs: {path}" for want, path in (x.split("  ", 1) for x in lines)
            if hashlib.sha256((ROOT / path).read_bytes()).hexdigest() != want]


def self_test(d, ids):
    def first(name, test):
        return next(i for i, r in enumerate(d[name]) if test(r))
    good, unsure = (first("plants", lambda p, v=v: p["verdict"] == v) for v in ("VERIFIED", "STILL_UNCERTAIN"))
    lead, dup = first("rows", lambda r: r["company"] == WITHHELD), first("rows", lambda r: r["verdict"].startswith("DUPLICATE_OF"))
    change = first("status", lambda s: s["proposed_status"])
    dated, org = first("status", lambda s: s["notice_date"] and s["atlas_site_id"]), first("plants", lambda p: p["org_id"])
    sure = first("status", lambda s: s["verdict"] == "VERIFIED" and not s["proposed_status"])
    state, fmcs = (first("status", lambda s, i=i: s["status_id"] == i) for i in ("s01-022", "s02-020"))
    shut = first("status", lambda s: s["reading"] == "closed")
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
             [("capture", 0, "quote", "short")], [("capture", 0, "quote", "a different line of the same page")], [("capture", 0, "record_id", d["plants"][unsure]["packet_id"])]]
    missed = []
    for edit in edits:
        bad = copy.deepcopy(d)
        for name, i, key, value in edit:
            bad[name][i][key] = value
        if not problems(bad, ids):
            missed.append(str(edit))
    bad = copy.deepcopy(d)  # a plant that cites the list itself, with the page in both source files
    bad["plants"][good]["making_url"] = listed
    bad["sources"][0]["url"] = bad["capture"][0]["url"] = listed
    if not any("leads only" in p for p in problems(bad, ids)):
        missed.append("a plant that rests on the list")
    bad["plants"][good]["making_url"] = bad["sources"][0]["url"] = bad["capture"][0]["url"] = "https://WWW.TXDOT.GOV/list.pdf"
    if not any("leads only" in p for p in problems(bad, ids)):
        missed.append("a plant that rests on the list, in capitals")
    return missed, len(edits) + 2


if __name__ == "__main__":
    data, known = load(), held()
    found = problems(data, known) + hashes()
    if "--self-test" in sys.argv:
        missed, n = self_test(data, known)
        found += [f"planted error not refused: {m}" for m in missed]
        print(f"planted errors refused: {n - len(missed)} of {n}")
    print("\n".join(found) or "OK: 93 new plants confirmed, 26 unsettled, 58 status rows, 1,628 rows accounted for")
    sys.exit(bool(found))
