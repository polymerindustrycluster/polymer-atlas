#!/usr/bin/env python3
"""Build waiting/2-*.csv to waiting/7-*.csv from the review packets of pull requests 710, 713 and 714. No network.

  python3 tasks/archive-kit-2026-12-25/make_lists.py --one DIR --two DIR --owners DIR [--pages FILE]

DIR is the packet's folder, in this tree once its pull request has merged or in another checkout before that. --pages is
an optional JSON map of URL to the hash of the page the readers saw. waiting/1-processes.csv is not rebuilt here: its 449
pages were fetched again on December 25 and its facts tested against the new copies.
A fact goes on a list only if it could land once its page has a capture: the OpenAI reader confirmed it, it is about the
company (not one plant or a parent group), the company is active, the Atlas field is empty, the page is on the website the
Atlas holds, the quote has the 20 characters the merge gate needs, and the tests in rule() pass. Two groups go to
waiting/later/ instead: companies with an open question in the packets' wrong_records.csv, and websites that fail
AGENTS section 4 (no Ohio headquarters or plant on record, or a quote without the name and an Ohio place). A missing row is not a finding that the fact is false."""
import argparse, collections, csv, json, re, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(HERE))
import check_evidence_binding as gate  # noqa: E402
from capture import COLS, url_problem  # noqa: E402

FILES = {"materials": "2-materials", "markets_served": "3-markets", "certifications": "4-certifications",
         "website": "5-websites", "owner": "6-owners", "year_founded": "7-founding-years"}
CLAIM = {"materials": "activity", "markets_served": "activity", "certifications": "activity", "website": "existence",
         "ownership_type": "parent", "ultimate_parent_name": "parent", "year_founded": "existence"}
LATER = {k: "later/" + k for k in ("company-record-in-question", "websites-need-owner-ruling",
                                      "websites-need-a-fuller-quote")}
EMPTY = {"", "none_found", "unknown"}


def rd(p):
    with open(p, newline="", encoding="utf-8") as fh:
        return list(csv.DictReader(fh))


EDITION = {"iso_9001": r"9001\s*[:\-–]\s*(19|20)\d\d", "iso_14001": r"14001\s*[:\-–]\s*(19|20)\d\d",
           "iso_13485": r"13485\s*[:\-–]\s*(19|20)\d\d", "iso_45001": r"45001\s*[:\-–]\s*(19|20)\d\d",
           "iso_17025": r"17025\s*[:\-–]\s*(19|20)\d\d", "iatf_16949": r"16949\s*[:\-–]\s*(19|20)\d\d",
           "as9100": r"9100\s*[:\-–,(]*\s*(rev(ision|\.)?\s*)?([A-D]\b|(19|20)\d\d)"}
PARENT = re.compile(r"subsidiary|parent|owned by|owns\b|owner|acqui|purchase|bought|division of|holding company|merge|"
                    r"divestiture to|sold to", re.I)
FOUNDING = re.compile(r"\b(found(ed|er|ers|ing|ation)|establish\w*|establecid\w*|incorporat\w+|start(ed|ing|s)|began|begin\w*|"
                      r"open(ed|s|ing)|form(ed|ation)|creat(ed|ion)|launch\w*|born|inception|organized|est\.?)(?=\W|\d|$)", re.I)
EARLIER = re.compile(r"\bas (?:the |an? )?((?:[A-Z][\w.&'’-]*\s*){1,6})|then known as|formerly|predecessor")


def rule(idx, org, field, value, quote, relation="", note=""):
    """Why a confirmed fact still cannot land, by field. Machine tests on the quote; the lane that lands it reads it again."""
    if field == "certifications":
        if value in ("ul_recognized", "nsf_certified_products") or value == "fda_registered" and re.search(r"510\s*\(?k", quote, re.I):
            return "product approval, not a company certificate"
        if value == "woman_minority_veteran_owned":
            return "ownership status, not a certificate"
        if value in EDITION and not re.search(EDITION[value], quote, re.I):
            return "standard named without its edition (SCHEMA R12)"
    if field == "ultimate_parent_name":
        if relation not in ("parent", "acquired_by", "division_of"):
            return "names no parent company"
        if "joint venture" in (value + quote).lower() or ";" in value:
            return "joint venture with two parents"
        if not PARENT.search(quote) or "ran through" in note or "ultimate parent" in quote.lower():
            return "quote does not show the immediate parent"
    if field == "year_founded":
        if value not in quote:
            return "quote does not state the year"
        if not FOUNDING.search(quote):
            return "year worded only as 'since' or without a founding word"
        m = EARLIER.search(quote)
        first = {k.split()[0] for k in idx.org_keys(org["org_id"])}
        if m and not (m[1] and gate.squash(m[1]).split()[:1] and gate.squash(m[1]).split()[0] in first):
            return "founding year of an earlier company or name"
        if re.search(r"predecessor", note, re.I):
            return "founding year of an earlier company or name"
    return ""


def why_not(idx, org, field, url, quote):
    if not org:
        return "company not in the Atlas"
    if org["status"] != "active":
        return "company not active"
    if (org[field] or "").strip().lower() not in EMPTY:
        return "field already filled"
    if field != "website":
        held = gate.record_websites(idx, "organizations", org, preserve_path=True)
        if not held:
            return "company record holds no website"
        if not any(gate.own_domain(gate.host_path(url, preserve_path=True), w) for w in held):
            return "page not on the website the Atlas holds"
    if len(gate.norm_space(quote)) < 20:
        return "quote under 20 characters"
    if url_problem(url):
        return "page address not submitted: " + url_problem(url)
    if re.search(r"[\w.+-]+@[\w-]+\.\w|\(?\d{3}\)?[-. ]\d{3}[-. ]\d{4}", quote):
        return "quote holds an email or a phone number"
    return ""


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    for name in ("--one", "--two", "--owners"):
        ap.add_argument(name, required=True, type=Path)
    ap.add_argument("--pages", type=Path)
    a = ap.parse_args()
    hashes = json.loads(a.pages.read_text()) if a.pages else {}
    idx = gate.Index.load()
    orgs = idx.tables["organizations"]
    wrong = {r["org_id"] for d in (a.one, a.two) for r in rd(d / "wrong_records.csv")}
    out, left = collections.defaultdict(list), collections.defaultdict(collections.Counter)

    def add(name, field, oid, value, url, quote, sha="", relation="", note=""):
        url = url.split("#")[0]
        why = why_not(idx, orgs.get(oid), field, url, quote) or rule(idx, orgs[oid], field, value, quote, relation, note)
        later = ""
        if field == "website" and not why:
            ev = dict(evidence_id="x", record_table="organizations", source_class="own_site", record_id=oid, source_ref=url,
                      claim_detail="quote: " + quote)
            found, reason = gate.website_witnesses({oid: {**orgs[oid], "website": value}}, idx, [ev])
            if not found.get(oid):
                why = reason[oid]
                later = "websites-need-owner-ruling" if why.startswith("no held Ohio") else "websites-need-a-fuller-quote"
        if not later and not why and oid in wrong:
            later, why = "company-record-in-question", "open question about the company record"
        if why:
            left[name][why] += 1
        if why and not later:
            return
        out[later or name].append(dict(url=url, quote=gate.norm_space(quote), record_id=oid, claim_type=CLAIM[field],
                              claim_detail=f"{field}={value}; quote: {gate.norm_space(quote)}",
                              page_sha256=sha or hashes.get(url, "")))

    for r in rd(a.one / "claims.csv") + rd(a.two / "claims.csv"):
        if r["openai_reader"] != "confirmed" or r["field"] not in ("materials", "markets_served", "certifications"):
            continue
        if r["scope"] != "company" or r["plant_city"]:
            left[r["field"]]["about one plant or a parent group"] += 1
            continue
        add(r["field"], r["field"], r["org_id"], r["term"], r["url"], r["quote"], r["page_sha256"])
    for r in rd(a.two / "websites.csv"):
        if r["openai_reader"] == "confirmed":
            add("website", "website", r["org_id"], r["website"], r["match_url"], r["match_quote"])
    for r in rd(a.owners / "owners_and_years.csv"):
        if r["openai_reader"] != "confirmed":
            continue
        add("year_founded" if r["field"] == "year_founded" else "owner", r["field"], r["org_id"], r["value"], r["url"], r["quote"],
            relation=r["relation"], note=r["note"] + " " + r["second_reader"])

    for name, stem in (FILES | LATER).items():
        rows = sorted({tuple(r[c] for c in COLS): r for r in out[name]}.values(), key=lambda r: (r["record_id"], r["claim_detail"]))
        with open(HERE / "waiting" / f"{stem}.csv", "w", newline="", encoding="utf-8") as fh:
            w = csv.DictWriter(fh, COLS, lineterminator="\n")
            w.writeheader()
            w.writerows(rows)
        print(f"{stem}: {len(rows)} facts, {len({r['record_id'] for r in rows})} companies, {len({r['url'] for r in rows})} pages; "
              + (f"left out {sum(left[name].values())}: " + "; ".join(f"{n} {k}" for k, n in left[name].most_common())
                 if name in FILES else "not for capture yet"))


if __name__ == "__main__":
    main()
