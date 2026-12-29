#!/usr/bin/env python3
"""Rebuild the batch from its folder on the base commit, compare every byte, read the claims a second way, and refuse planted errors.

--base REF   the commit the batch was built on. --write writes the batch and the data instead of comparing them (the integrator's step). After it, pin the
             two supplements in scripts/derive_last_activity.py, run that script and derive_tier1.py, and run this check without --write.
--store DIR  OSHA's files. --pages DIR ...: the saved company pages. Both are always needed: nothing passes unread."""
import argparse
import csv
import hashlib
import re
import shutil
import subprocess
import sys
import tempfile
from collections import Counter, defaultdict
from pathlib import Path

import build as B
import pages as P
from batch_enrich import PHONE_NUM_RE, check_quote_privacy

FILES = ("packet.csv", "holds.csv", "site_rows.csv", "organization_rows.csv", "evidence_rows.csv", "supplement_ita.csv", "supplement_inspection.csv", "dedupe.csv", "inclusion_rows.csv")
INPUTS = ("checked.csv", "filings.csv", "filers.csv", "queued.csv", "geo_request.csv", "geo_response.csv", "reread.csv", "sources.csv", "batch.json")   # with VISITS and FIPS, all that build.py reads here
GRAMMAR = {"VERIFIED", "REJECT", "STILL_UNCERTAIN", "DUPLICATE_OF"}


def require(ok, label):
    if not ok:
        raise SystemExit("FAIL " + label)


def git(*args):
    return subprocess.run(["git", *args], cwd=B.ROOT, check=True, capture_output=True).stdout


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def sealed(folder):
    """Every file of a page folder, the log of the requests too, is the one that SHA256SUMS lists."""
    listed = dict(reversed(ln.split("  ", 1)) for ln in (folder / "SHA256SUMS").read_text().splitlines())
    require({p.name for p in folder.iterdir()} - {"SHA256SUMS"} == set(listed), folder.name + ": the saved pages are not the listed ones")
    for name, h in listed.items():
        require(digest(folder / name) == h, f"{folder.name}/{name}: the saved file changed")


def inputs(store, folders):
    """The lines that INPUTS.sha256 must hold: OSHA's files, the lists of saved pages, and each input file in the repository."""
    for f in folders:
        sealed(f)
    return [f"{h}  {name}" for _, name, h in B.sealed(store).values()] + [f"{digest(f / 'SHA256SUMS')}  raw/company-websites/{f.name}/SHA256SUMS" for f in folders] + [
        f"{digest(p)}  {p.relative_to(B.ROOT)}" for p in (*(B.HERE / n for n in INPUTS), *[B.NAMED] * B.NAMED.exists(), *[B.READINGS] * B.READINGS.exists(), B.VISITS, B.FIPS)]


def same_files(a, b):
    """The names of the data files that differ, or that only one side has."""
    one, two = ({f.name: f for f in d.iterdir() if f.is_file()} for d in (a, b))
    return sorted(n for n in one.keys() | two.keys() if n not in one or n not in two or one[n].read_bytes() != two[n].read_bytes())


def pages_say(checked, reread, folders, filings):
    """The saved pages, read again now, give the rows of reread.csv."""
    require(P.read(folders, checked, filings) == reread, "the saved pages do not say what reread.csv says")


def readings(checked, reread=()):
    """Every row that could load was read twice, with a reason in words, never a placeholder. A page's words are published only where a check reads them."""
    again = {r["id"]: r for r in reread or B.table(B.HERE / "reread.csv")}
    require(len({r["id"] for r in checked}) == len(checked), "a plant is in the checked file twice")
    why = Counter(r["second_family_reason"] for r in checked if r["second_family"] == "VERIFIED")
    for r in checked:
        require(not any(B.CONTACT.search(v) or PHONE_NUM_RE.search(v) for k, v in r.items() if "url" not in k and "sha256" not in k), r["id"] + ": a phone number or email is in the file")
        require({r["owner"], r["note"], r["check_note"]} <= {"", B.REMOVED} and all(again.get(r["id"], {}).get(seen) == "found" or r[k] in ("", B.KEPT, f"{B.KEPT} {B.REMOVED}") for k, seen in B.SEEN), r["id"] + ": a page's words or a reader's notes are published")
        require(r["verdict"] in GRAMMAR, r["id"] + ": the verdict is outside the grammar")
        require(r["verdict"] == "VERIFIED" or r["fact"], r["id"] + ": a verdict without its fact")
        require(r["check"] in ("confirmed", "corrected"), r["id"] + ": no second reader")
        if r["verdict"] == "VERIFIED" and r["second_family"]:
            require(r["second_family"] in ("VERIFIED", "WRONG", "UNSUPPORTED", "CANNOT_TELL") and len(r["second_family_reason"]) >= 25 and why[r["second_family_reason"]] < 4, r["id"] + ": a placeholder reading")


def plants(packet, sites, evidence, checked, held, orgs, reread, filers=()):
    """The rules a new plant must meet, read from the finished rows and not from the builder's choices."""
    read, by = {r["id"]: r for r in checked}, defaultdict(list)
    filers, company = filers or B.table(B.HERE / "filers.csv"), {o["org_id"]: o for o in orgs}
    others, towns = {r["id"]: int(r["other_addresses"]) for r in filers}, {r["id"]: r["other_in_town"] for r in filers}
    for e in evidence:
        by[e["record_id"]].append(e)
    again, counties = {r["id"]: r for r in reread}, set(B.county_names().values())
    at = defaultdict(list)
    for s in held:
        at[B.street(s["street_address"])[0], B.zip5(s["zip"])].append(s)
    seen = set()
    require(len(packet) == len(sites) == len({s["site_id"] for s in sites}) and len(evidence) <= 1000, "the counts do not agree")
    for p, s in zip(packet, sites):
        r, sid = read[p["id"]], s["site_id"]
        require(p["site_id"] == sid and r["verdict"] == "VERIFIED" and r["second_family"] == "VERIFIED" and not r["closing_note"], sid + ": loaded without two confirmed readings")
        own = B.A.domain_key(r["website"])
        require(own and all(("." + B.A.domain_key(r[k])).endswith("." + own) for k in ("url", "place_url")) and r["page_sha256"] and r["place_page_sha256"] and r["quote"] and r["place_quote"], sid + ": the reason to load is not the company's own page")
        page = again.get(p["id"], {})
        require(page.get("street") or not towns[p["id"]], sid + ": the page does not say which plant in town it is")
        require(page.get("makes") == page.get("place") == "found" and not page["other_street"] and (page["street"] or s["county"]), sid + ": the saved pages do not bear out the plant")
        require(not page["street"] or not page["zips"] or s["zip"] in page["zips"].split(";"), sid + ": the page gives another ZIP")
        require(all(p[k] == r[k] for k in ("url", "quote", "place_url", "place_quote")), sid + ": the packet's quotes are not the readers'")
        require(not s["county"] or (s["county"], s["state"]) in counties, sid + ": a county of another state")
        require(not B.LABEL.search(re.search(r"establishment_name: (.*?); address:", next(e["claim_detail"] for e in by[sid]))[1]), sid + ": filed as an office or warehouse")
        require(s["verification_tier"] == "C", sid + ": a new plant starts at tier C or U")
        require(bool(p["new_org"]) == (s["org_id"] in company), sid + ": a new company that the packet does not name")
        require(not any(s.get(k) for k in ("processes", "materials", "markets_served", "processes_other_note", "materials_other_note")), sid + ": a process, material or market without evidence")
        require(s["naics_primary"] and s["naics_primary_source_type"] == "government_filing" and s["naics_confidence"], sid + ": an industry code without its source")
        require(s["county"] or s["state"] != "OH", sid + ": an Ohio plant without a county")
        key = B.street(s["street_address"])[0], s["zip"]
        require(key not in seen, sid + ": two new plants at one address")
        seen.add(key)
        require(not any(B.same_street(h["street_address"], s["street_address"]) or h["org_id"] == s["org_id"] for h in at[key]), sid + ": the address is already held")
        rows = by.pop(sid)
        kinds = Counter(e["claim_type"] for e in rows)
        require(set(kinds) - {"size_band"} == {"existence", "address", "scope", "code", "liveness"} and max(kinds.values()) == 1, sid + ": a claim is missing or doubled")
        require(s["employee_band_site"] and (s["employee_band_site"] != "unknown") == ("size_band" in kinds), sid + ": the size and its evidence disagree")
        require(all(e["claim_detail"].startswith((f"naics_primary {s['naics_primary']};", f"NAICS {s['naics_primary']} as filed, no capability inference;")) for e in rows if e["claim_type"] in ("code", "scope")), sid + ": the record's industry code is not its evidence's")
        for e in rows:
            require(e["source_class"] == "government_filing" and "http" not in e["source_ref"] and e["tier_effect"] == ("supports_B" if e["claim_type"] == "size_band" else "supports_C"), sid + ": an evidence row from another source or above its tier")
    require(set(by) == set(company), "evidence for a record outside the batch")
    for oid, o in company.items():
        kinds = Counter(e["claim_type"] for e in by[oid])
        require(set(kinds) == {"existence", "scope", "code", "liveness"} and max(kinds.values()) == 1, oid + ": a claim is missing or doubled")
        require(o["verification_tier"] == "C" and not any(v for k, v in o.items() if k.startswith("hq_")) and not o["website"], oid + ": a head office or website that the filing does not show")
        mine = [(p["id"], s["site_id"]) for p, s in zip(packet, sites) if s["org_id"] == oid]   # SCHEMA 4.13, v1.24.11: one plant or several, each on its own filing
        cites = {sid: {e["source_ref"] for e in evidence if e["record_id"] == sid} for _, sid in mine}
        require(mine and all(len(c) == 1 for c in cites.values()) and len(set().union(*cites.values())) == len(mine), oid + ": two plants share a filing")
        require({e["source_ref"] for e in by[oid]} == cites[mine[0][1]], oid + ": the company does not rest on its first plant's filing")
        require(("unchecked or not settled for the Atlas" in o["notes"]) == (others[mine[0][0]] + 1 > len(mine)), oid + ": the note on other addresses is missing or wrong")


def names_say(names, checked, folders):
    """The saved pages, read again now, show the names that names.csv says."""
    require([r["on_page"] for r in names] == P.names_on(folders, checked, names), "the saved pages do not show the names that names.csv says")


def renamed(packet, evidence, orgs, names, reread, checked):
    """A new company that goes by another name than its filing's (owner ruling 2026-12-27; SCHEMA 4.13, v1.24.12): the filed name is on its record, a reader of another model family than the builder's
    called the two one company, and either the names differ only in form, town or plant or the company's page shows the filed street. A name that the company's pages do not show is not its own, and a reader's no always stands."""
    read, page, company, first, n = {r["id"]: r for r in names}, {r["id"]: r for r in reread}, {o["org_id"]: o for o in orgs}, {r["id"]: r["company_name"] for r in checked}, 0
    require(len(read) == len(names), "a plant is in names.csv twice")
    for p in packet:
        require(p["id"] not in read or read[p["id"]]["company_field"] == "SAME", p["site_id"] + ": a reader said that the filed name is not this company")
        if not (o := company.get(p["org_id"])):
            continue
        said = re.search(r"company_name: (.*?); establishment_name: (.*?); address: ", next(e["claim_detail"] for e in evidence if e["record_id"] == p["site_id"]))
        held = [n for n in (o["legal_name"], *o["trade_names"].split(";")) if n]
        require(B.A.name_key(said[1]) in map(B.A.name_key, held), p["site_id"] + ": the filed name is not on the company's record")
        if p["id"] not in read and {B.readable(said[1]), B.short(B.readable(said[1]))} >= set(held):   # the filed name and nothing else, and no second reading
            require(B.A.name_key(first[p["id"]]) == B.A.name_key(said[1]), p["site_id"] + ": the readers looked at another name")
            continue
        r, n = read.get(p["id"], {}), n + 1
        require(r and (r["company_name"], r["establishment_name"]) == said.groups() and r["company_field"] == "SAME" and re.match(r"(?:Google|OpenAI) ", r["reader"]) and len(r["why"]) >= 25, p["site_id"] + ": no second family says that the filed name is this company")
        require(B.readable(said[1]).casefold() in map(str.casefold, held) and f"the filing calls it {B.readable(said[1])};" in o["notes"], p["site_id"] + ": the record does not give the name as filed")
        own = [x for x in r["own_names"].split(";") if x]
        require(all(x in first[p["id"]] for x in own), p["site_id"] + ": an own name that the first readers did not give")
        require(own and set(own) <= set(r["on_page"].split(";")), p["site_id"] + ": the company's pages do not show an own name")
        require(o["legal_name"] in own and set(held) <= {*own, *map(B.short, own), B.readable(said[1])}, p["site_id"] + ": a name that nobody read")
        require(page[p["id"]]["street"] or B.apart(said[1], p) in {B.apart(x, p) for x in own} - {""}, p["site_id"] + ": another name, and the page does not show the filed street")
    return n


def quotes(readings, orgs, folders):
    """Each reader's quote stands on a saved page of the company's own website, and no reading holds a phone number or email."""
    saved = {r["url"]: r for f in folders for r in P.rows_of(f) if r["path"]}
    for r in readings:
        require(not any(check_quote_privacy(v) for k, v in r.items() if k != "page"), r["filed_name"] + ": a phone number or email is in the reading")
        own, page = B.A.domain_key(orgs[r["org_id"]]["website"]), B.A.domain_key(r["page"])
        require(own and (page == own or page.endswith("." + own)), r["filed_name"] + ": the reading is not of the company's own website")
        require(len(r["quote"]) >= 20 and r["page"] in saved and r["quote"] in P.text_of(saved[r["page"]]), r["filed_name"] + ": the quote is not on the saved page")


def gained(readings, packet, evidence, before, after):
    """A held company gains only the names on the filings of its new plants, each read as its own by OpenAI and Google, and nothing else about it changes (owner ruling 2026-12-28; SCHEMA 4.13, v1.24.16).

    The two columns that derive_tier1.py sets may change where the company gains a plant: main() rebuilds their values and compares every byte."""
    said, want = defaultdict(list), defaultdict(set)
    for r in readings:
        said[r["org_id"], r["filed_name"]].append((B.family_of_text(r["reader_family"]), r["verdict"]))
    names = lambda o: [n for n in o["trade_names"].split(";") if n]
    for p in packet:
        if p["new_org"]:
            continue
        name = re.search(r"company_name: (.*?); establishment_name: ", next(e["claim_detail"] for e in evidence if e["record_id"] == p["site_id"]))[1]
        if B.A.name_key(name) not in {B.A.name_key(n) for n in (before[p["org_id"]]["legal_name"], *names(before[p["org_id"]]))}:
            require(sorted(said[p["org_id"], name]) == [("google", "SAME"), ("openai", "SAME")], p["site_id"] + ": two readers did not call the filed name this company's own")
            want[p["org_id"]].add(name)
    plants_of = {p["org_id"] for p in packet}
    for oid, o in before.items():
        now = after.get(oid, {})
        derived = {k: now.get(k) for k in ("tier1_qualifier", "tier1_qualifier_basis")} if oid in plants_of else {}
        named = {"trade_names": ";".join(names(o) + sorted(want[oid]))} if want.get(oid) else {}
        require(now == o | derived | named, oid + ": the company's record changed in another way")
    return sum(map(len, want.values()))


def filed(evidence, store):
    """Each cited row, read again from OSHA's file by its place in it."""
    files, want = {name: path for path, name, _ in B.sealed(store).values()}, defaultdict(dict)
    numbers, plant = {r["id"]: r for r in B.table(B.HERE / "filers.csv")}, {p["site_id"]: p["id"] for p in B.table(B.HERE / "packet.csv")}
    for e in evidence:
        rid, name, member, n = re.search(r"ITA record id (\d+); filing year \d{4}; (.+?)!(.*)@(\d+)$", e["source_ref"]).groups()
        want[name, member].setdefault(int(n), []).append((rid, e))
    for (name, member), rows in want.items():
        src = B.zipfile.ZipFile(files[name]).open(member) if member else files[name].open("rb")
        with B.io.TextIOWrapper(src, encoding="utf-8-sig", errors="replace", newline="") as f:
            reader = csv.reader(f)
            head = [h.strip().lower() for h in next(reader)]
            for n, cells in enumerate(reader, 1):
                for rid, e in rows.pop(n, ()):
                    r = dict(zip(head, map(str.strip, cells)))
                    quote = f"quote: company_name: {r['company_name']}; establishment_name: {r['establishment_name']}; address: {r['street_address']}, {r['city']}, {r['state'].upper()} {B.zip5(r['zip_code'])}"
                    require(r["id"].removesuffix(".00") == rid and e["claim_detail"].endswith("; " + quote), e["evidence_id"] + ": the quote is not OSHA's row")
                    want_year = re.search(r"Summary_Data_(\d{4})", name)[1]
                    require(e["observed_date"] == want_year + "-12-31" and f"filing year {want_year};" in e["source_ref"], e["evidence_id"] + ": the year is not the file's")
                    if e["claim_type"] == "address":   # filers.csv is what the hours test and the plant-number search read
                        f = numbers[plant[e["record_id"]]]
                        require((f["hours"], f["establishment_id"]) == (r["total_hours_worked"], r["establishment_id"]), e["evidence_id"] + ": filers.csv gives other hours or another plant number")
                    says = {"scope": f"NAICS {r['naics_code']} as filed", "code": f"naics_primary {r['naics_code']};", "size_band": f"employee_band_site={B.band(r | {'year': want_year}, r['total_hours_worked'])};"}.get(e["claim_type"], "")
                    require(says in e["claim_detail"], e["evidence_id"] + ": the industry code or size is not OSHA's")
        require(not rows, "a cited row is not in " + name)


def complete(packet, filings, store):
    """Every filing since 2023 under a loaded company's name, at the plant's house number and ZIP, is in filings.csv, however its street is typed."""
    named, want = defaultdict(set), {}
    for f in filings:
        named[f["id"]].add((f["year"], f["row"]))
    for p in packet:
        f = next(f for f in filings if f["id"] == p["id"])
        want[re.match(r"\d+", f["street_address"])[0], f["zip_code"], B.A.name_key(f["company_name"])] = p["id"]
    for year, (path, _, _) in B.sealed(store).items():
        zipped = B.zipfile.ZipFile(path) if path.suffix == ".zip" else None
        src = zipped.open(next(n for n in zipped.namelist() if n.lower().endswith(".csv"))) if zipped else path.open("rb")
        with B.io.TextIOWrapper(src, encoding="utf-8-sig", errors="replace", newline="") as f:
            reader = csv.reader(f)
            head = [h.strip().lower() for h in next(reader)]
            name, st, code = (head.index(k) for k in ("company_name", "street_address", "zip_code"))
            for n, c in enumerate(reader, 1):
                if len(c) == len(head) and (num := re.match(r"\s*(\d+)", c[st])) and (i := want.get((num[1], B.zip5(c[code]), B.A.name_key(c[name])))):
                    require((year, str(n)) in named[i], f"{i}: filings.csv misses a filing at the plant's house number")


def planted(packet, sites, evidence, checked, held, orgs, reread):
    """Each planted error must be refused, and for its own reason."""
    p, s = packet[0], sites[0]
    swap = lambda rows, i, **new: [r | new if n == i else r for n, r in enumerate(rows)]
    mine = next(n for n, r in enumerate(checked) if r["id"] == p["id"])
    first = lambda kind: next(n for n, e in enumerate(evidence) if e["record_id"] == s["site_id"] and e["claim_type"] == kind)
    for label, args in (
            ("two confirmed readings", (packet, sites, evidence, swap(checked, mine, verdict="STILL_UNCERTAIN"), held)), ("two confirmed readings", (packet, sites, evidence, swap(checked, mine, second_family="WRONG"), held)), ("two confirmed readings", (packet, sites, evidence, swap(checked, mine, closing_note="closed in March"), held)),
            ("company's own page", (packet, sites, evidence, swap(checked, mine, place_quote=""), held)), ("company's own page", (packet, sites, evidence, swap(checked, mine, url="https://en.wikipedia.org/wiki/Plastic"), held)), ("tier C or U", (packet, swap(sites, 0, verification_tier="B"), evidence, checked, held)),
            ("without evidence", (packet, swap(sites, 0, processes="injection_molding"), evidence, checked, held)), ("without evidence", (packet, swap(sites, 0, materials="pvc"), evidence, checked, held)),
            ("without its source", (packet, swap(sites, 0, naics_confidence=""), evidence, checked, held)), ("not its evidence's", (packet, swap(sites, 0, naics_primary="326212"), evidence, checked, held)), ("without a county", (packet, swap(sites, 0, state="OH", county=""), evidence, checked, held)),
            ("already held", (packet, sites, evidence, checked, [*held, s | {"site_id": "SITE-X", "org_id": "ORG-X", "street_address": s["street_address"].upper() + " Suite 4"}])),
            ("missing or doubled", (packet, sites, evidence[:first("scope")] + evidence[first("scope") + 1:], checked, held)), ("size and its evidence", (packet, swap(sites, 0, employee_band_site="" if s["employee_band_site"] else "1-9"), evidence, checked, held)),
            ("another source or above", (packet, sites, swap(evidence, first("scope"), source_class="own_site"), checked, held)), ("another source or above", (packet, sites, swap(evidence, first("scope"), tier_effect="supports_A"), checked, held)),
            ("counts do not agree", (packet[1:], sites, evidence, checked, held))):
        refuse(label, plants, *args, orgs, reread)
    page = next(n for n, r in enumerate(reread) if r["id"] == p["id"])
    for label, new in (("do not bear out", dict(place="not_on_page")), ("do not bear out", dict(makes="page_not_read")), ("do not bear out", dict(other_street="yes")), ("another ZIP", dict(street="shown", zips="99999"))):
        refuse(label, plants, packet, sites, evidence, checked, held, orgs, swap(reread, page, **new))
    towns = lambda other: [r | {"other_in_town": other} if r["id"] == p["id"] else r for r in B.table(B.HERE / "filers.csv")]
    refuse("do not bear out", plants, packet, sites, evidence, checked, held, orgs, reread[:page] + reread[page + 1:], towns(""))
    refuse("which plant in town", plants, packet, sites, evidence, checked, held, orgs, swap(reread, page, street=""), towns("9 elm"))
    refuse("not the readers'", plants, swap(packet, 0, place_quote="Visit our plant"), sites, evidence, checked, held, orgs, reread)
    refuse("county of another state", plants, packet, swap(sites, 0, county="Maui" if s["state"] != "HI" else "Summit"), evidence, checked, held, orgs, reread)
    refuse("office or warehouse", plants, packet, sites, [e | {"claim_detail": re.sub(r"establishment_name: .*?; address:", "establishment_name: Acme Warehouse; address:", e["claim_detail"])} if e["record_id"] == s["site_id"] else e for e in evidence], checked, held, orgs, reread)
    if orgs:
        planted_companies(packet, sites, evidence, checked, held, orgs, reread)
    if len(sites) > 1:
        refuse("two new plants at one address", plants, packet, swap(sites, 1, street_address=s["street_address"], zip=s["zip"]), evidence, checked, held, orgs, [r | {"zips": ""} if r["id"] == packet[1]["id"] else r for r in reread])
    for label, new in (("no second reader", dict(check="dev")), ("no second reader", dict(check="")), ("phone number or email", dict(note="call 330-555-0100")), ("phone number or email", dict(note="call 3305550100")), ("phone number or email", dict(quote="write to sales@example.com")), ("placeholder reading", dict(second_family_reason="dev")), ("outside the grammar", dict(verdict="plant")), ("without its fact", dict(verdict="REJECT", fact="")), ("notes are published", dict(note="The plant manager said so."))):
        refuse(label, readings, swap(checked, mine, **new))
    refuse("placeholder reading", readings, [r | dict(second_family="VERIFIED", second_family_reason="The page says that it makes this here.") if r["verdict"] == "VERIFIED" else r for r in checked] + [
        checked[mine] | dict(id=f"X{n}", second_family_reason="The page says that it makes this here.") for n in range(4)], reread + [{"id": f"X{n}", "makes": "found", "place": "found"} for n in range(4)])
    refuse("notes are published", readings, checked, swap(reread, page, place="page_not_read"))
    refuse("notes are published", readings, checked, swap(reread, page, makes="not_on_page"))
    unread = [r for r in reread if r["id"] != p["id"]]   # as if no script had found its quotes on a page
    blank = {k: "" for k, _ in B.SEEN}
    readings(swap(checked, mine, **blank), unread)
    for verdict in sorted(GRAMMAR):
        for k in blank:
            refuse("notes are published", readings, swap(checked, mine, **blank | {"verdict": verdict, "fact": "x", k: "We make plastic parts here."}), unread)


def planted_companies(packet, sites, evidence, checked, held, orgs, reread):
    """The new companies' own rules."""
    swap = lambda rows, i, **new: [r | new if n == i else r for n, r in enumerate(rows)]
    n = next(n for n, p in enumerate(packet) if p["new_org"])
    lone = {"org_id": packet[n]["org_id"]}
    first_org = next(i for i, o in enumerate(orgs) if o["org_id"] == lone["org_id"])
    refuse("packet does not name", plants, swap(packet, n, new_org=""), sites, evidence, checked, held, orgs, reread)
    refuse("note on other addresses", plants, packet, sites, evidence, checked, held, [o | {"notes": ""} for o in orgs], reread)
    twice = next((o for o, k in Counter(s["org_id"] for s in sites).items() if k > 1), "")   # a company with several plants, where the batch has one
    a, b = [s["site_id"] for s in sites if s["org_id"] == twice][:2] if twice else (sites[n]["site_id"], next(s["site_id"] for i, s in enumerate(sites) if i != n))
    cited = {x: next(e["source_ref"] for e in evidence if e["record_id"] == x) for x in (a, b)}
    if twice:
        refuse("two plants share a filing", plants, packet, sites, [e | {"source_ref": cited[a]} if e["record_id"] == b else e for e in evidence], checked, held, orgs, reread)
    refuse("its first plant's filing", plants, packet, sites, [e | {"source_ref": cited[b]} if e["record_id"] == (twice or lone["org_id"]) and e["claim_type"] == "liveness" else e for e in evidence], checked, held, orgs, reread)
    refuse("head office or website", plants, packet, sites, evidence, checked, held, swap(orgs, first_org, hq_state="OH"), reread)
    refuse("outside the batch", plants, packet, sites, [e for e in evidence if e["record_id"] != lone["org_id"]], checked, held, orgs, reread)
    refuse("missing or doubled", plants, packet, sites, [e for e in evidence if (e["record_id"], e["claim_type"]) != (lone["org_id"], "scope")], checked, held, orgs, reread)


def refuse(label, test, *args):
    try:
        test(*args)
    except SystemExit as stop:
        require(label in str(stop), f"a planted error was refused for another reason: {stop}")
    else:
        raise SystemExit("FAIL a planted error passed: " + label)


def rules():
    """Known answers for the parts of the builder that decide what is a repeat, a name or a size."""
    for a, b, same in (("1241 Camphausen Ave.", "1241 CAMPHAUSEN AVENUE", True), ("5250 Sherman Street", "5250 N Sherman St", True), ("209 Glaser Drive", "209 Glasser Dr", True), ("100 Main St", "100 Oak St", False),
                       ("100 Main St", "102 Main St", False), ("12 Industrial Pkwy Suite 4", "12 Industrial Parkway", True), ("100A Main St", "100 Main St", True), ("Main St", "Main St", False), ("2111 58 avenue east", "2111 58th Ave E", True), ("12 First St", "12 1st Street", True), ("12 5th St", "12 15th St", False)):
        require(B.same_street(a, b) is same, f"{a} and {b} were misread")
    require(B.readable("1234 NE MAIN ST") == "1234 NE Main St" and B.readable("Mc Kee Rd") == "Mc Kee Rd" and B.readable("12TH AVE") == "12th Ave", "a street was recased wrongly")
    require(B.short("Acme Plastics Co., Inc.") == "Acme Plastics" and B.short("Acme Company") == "Acme", "a company suffix was misread")
    for name, town, same in (("Port Huron", "Port Huron", False), ("Las Vegas", "LAS VEGAS", False), ("Ohio", "Akron", False), ("Plastics", "Akron", False), ("Plastics Plant 2", "Akron", False),
                             ("Prism Plastics", "Port Huron", True), ("US Farathane", "Port Huron", True), ("Akron Plastics", "Akron", True)):
        require(B.telling(B.A.name_key(name), town) is same, name + ": a place or trade word was misread as a company")
    for note, found in (("may have closed or moved", True), ("131 layoffs from February", True), ("a WARN notice", True), ("a bottle closure plant", True), ("near the lake, enclosed yard", False)):
        require(bool(B.CLOSING.search(note)) is found, "a closing note was misread: " + note)
    with tempfile.TemporaryDirectory() as tmp:
        page = Path(tmp, "1.html")
        page.write_text("<p>We ship pallets.</p><!-- <p>We mold plastic parts here.</p> -->")
        said = P.text_of({"path": page, "file": page.name, "sha256": digest(page)})
        require("We ship pallets." in said and "mold" not in said, "words that a page hides in a comment were read")
    size = lambda n, c="2": B.band(dict(annual_average_employees=n, size=c, year="2025"))
    require([size("49"), size("50"), size("0"), size(""), size("300"), size("300", "3")] == ["10-49", "50-99", "unknown", "unknown", "unknown", "250-499"], "a size band was misread")
    row = lambda name="Acme Plastics Inc", company="Acme Plastics Inc", year="2025": dict(establishment_name=name, company_name=company, year=year)
    held = {B.A.name_key("Acme Plastics")}
    for want, rows in (("", [row()]), ("", [row(), row("Bolt Co", "Bolt Co", "2023")]), ("another_company_files_there", [row(), row("Bolt Co", "Bolt Co", "2024")]), ("newest_filing_before_2024", [row(year="2023")]), ("another_company_files_there", [row(), row("Bolt Co", "Bolt Co")]), ("filed_name_not_on_the_company_record", [row("Bolt Co", "Bolt Co")]),
                       ("", [row("Clearwater")]), ("filed_name_not_on_the_company_record", [row("Acme Plastics Inc", "")]), ("several_filings_at_the_street", [row(), row("Clearwater")])):
        require(B.choose(rows, held)[1] == want, "a filing was chosen wrongly: " + (want or "none"))
    require([size("20") if not h else B.band(dict(annual_average_employees="20", size="2", year="2025"), h, seen) for h, seen in (("", ()), ("40000", ()), ("4000", ()), ("400000", ()), ("40000", [("2026-03-01", 60)]), ("40000", [("2024-03-01", 25)]), ("40000", [("2025-03-01", 60)]), ("40000", [("2020-03-01", 60)]))]
            == ["10-49", "10-49", "unknown", "unknown", "unknown", "10-49", "unknown", "10-49"], "a headcount that its hours or an inspection contradict was kept")
    require([B.ring_of(n) for n in ("326199", "325211", "325220", "325212", "325991", "325510", "562920", "332710", "32")] == ["1", "1", "2", "2", "2", "2", "3", "", ""], "a filed code was given the wrong ring")
    filing = dict(zip_code="44311", street_address="1 Main St")
    row = dict(id="X", place_quote="1 Main St, Akron")
    good = dict(makes="found", place="found", street="shown", zips="44311", other_street="")
    for want, new, where, census in (("", {}, {}, ""), ("page_not_read_again", dict(place="not_on_page"), {}, ""), ("page_gives_another_address", dict(other_street="yes"), {}, ""), ("page_gives_another_address", dict(zips="44240"), {}, "44311"),
                                     ("address_not_confirmed", dict(street="", zips=""), {}, ""), ("", dict(street="", zips=""), {"county": "Summit"}, ""), ("address_not_confirmed", dict(zips=""), {}, ""), ("", dict(zips=""), {}, "44311")):
        require((B.page_doubt(row, filing, good | new, where, census) or ("",))[0] == want, "a page was weighed wrongly: " + (want or "none"))
    require([(B.page_doubt(row, filing, good | dict(street=shown), {"county": "Summit"}, "", "9 elm") or ("",))[0] for shown in ("", "shown")] == ["page_does_not_say_which_plant", ""], "a page that names only the town was weighed wrongly")
    require(B.page_doubt(row, filing, None, {}, "")[0] == "page_not_read_again", "a page that nobody read again passed")
    require([bool(B.LABEL.search(n)) for n in ("Acme Garland Warehouse", "Acme Corporate Office", "Acme Plastics")] == [True, True, False], "a warehouse or office label was missed")
    hit = lambda street, text: P.shown(dict(street_address=street), [text])
    require([hit("555 22nd St S", "555 22nd Street South, Benson, MN 56215"), hit("12 Oak Rd", "112 Oak Rd, Kent, OH 44240"), hit("12 Oak Rd", "12 Elm Rd, Kent, OH 44240")] == [(True, False, {"56215"}), (False, False, set()), (False, False, set())], "a street was looked up wrongly on a page")
    require([hit("6400 Corporate Dr", t)[:2] for t in ("6400 Corporate Ave Portage, MI 49002", "6400 Corporate Drive, Portage", "6400 Corporate, Portage", "6400 Corporate Ave or 6400 Corporate Dr.")] == [(False, True), (True, False), (True, False), (True, False)], "a street type was misread on a page")
    require([hit("6300 Sterling Drive North", t)[:2] for t in ("6300 Sterling Drive South, Kentwood", "6300 Sterling Drive <span>South</span>, Kentwood", "6300 Sterling Dr. N, Kentwood", "6300 Sterling Drive, Kentwood")] == [(False, True), (False, True), (True, False), (True, False)], "a direction after the street type was misread on a page")
    for a_, b_, want in (("6400 Corporate Dr", "6400 Corporate Ave", True), ("12 N Oak St", "12 S Oak Street", True), ("12 Oak St", "12 South Oak Street", False), ("700 Hwy. 202 W", "700 West Highway 202", False), ("1 Main", "1 Main St", False), ("5 St. Paul Ave", "5 Saint Paul Avenue", False)):
        require(B.clash(a_, b_) is want, f"{a_} and {b_} were compared wrongly")
    names = {"39153": ("Summit", "OH")}
    answer = lambda kind="Exact", city="AKRON", z="44311", line="1 MAIN ST": ["x", "", "Match", kind, f"{line}, {city}, OH, {z}", "-81.5,41.0", "1", "L", "39", "153", "1", "1"]
    where = lambda a, state="OH": B.place(a, "1 Main Street", "Akron", state, "44311", names).get("county", "")
    require([where(answer()), where(answer("Non_Exact")), where(answer(city="KENT")), where(answer(z="44240")), where(None), where(answer(line="9 ELM ST")), where(answer(line="1 MAIN AVE")), where(answer(line="1 MAIN GROVE ST")), where(answer(line="1 STATE MAIN ST")), where(answer(), "KY")] == ["Summit"] + [""] * 9, "a county was taken from a doubtful answer")
    require(B.place(answer(line="10 US HWY 212"), "10 U.S. Highway 212", "Akron", "OH", "44311", names).get("county") == "Summit", "a U.S. highway was misread")
    require(B.whole("7474 State Fair Blvd") != B.whole("7474 COUNTY FAIR BLVD") and B.whole("10 US Hwy 212") != B.whole("10 STATE HWY 212"), "two different streets were read as one")


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--base", required=True)
    ap.add_argument("--store", type=Path, required=True)
    ap.add_argument("--pages", type=Path, nargs="+", required=True)
    ap.add_argument("--waiting", type=Path)
    ap.add_argument("--write", action="store_true")
    a = ap.parse_args()
    rules()
    want = "".join(ln + "\n" for ln in inputs(a.store, a.pages))
    if a.write:
        (B.HERE / "INPUTS.sha256").write_text(want)
    require((B.HERE / "INPUTS.sha256").read_text() == want, "an input is not the one in INPUTS.sha256")
    checked, reread, filings = (B.table(B.HERE / n) for n in ("checked.csv", "reread.csv", "filings.csv"))
    pages_say(checked, reread, a.pages, B.newest(filings))
    with tempfile.TemporaryDirectory() as tmp:
        subprocess.run(["tar", "-x", "-C", tmp], input=git("archive", a.base, "data"), check=True)
        data = Path(tmp, "data")
        held = [r for f in sorted(data.glob("sites_*.csv")) for r in B.table(f)]
        companies = lambda folder: {r["org_id"]: r for f in sorted(folder.glob("organizations_*.csv")) for r in B.table(f)}
        before = companies(data)
        own = {n: B.table(B.HERE / n) if (B.HERE / n).exists() else [] for n in FILES}
        shutil.copyfile(B.HERE / "filings.csv", Path(tmp, "filings.csv"))
        B.filers(argparse.Namespace(store=a.store, folder=Path(tmp)))
        require(Path(tmp, "filers.csv").read_bytes() == (B.HERE / "filers.csv").read_bytes(), "filers.csv is not what OSHA's files give")
        Path(tmp, "saved").mkdir()
        Path(tmp, "saved", "PROVENANCE.tsv").write_text("200\n")
        Path(tmp, "saved", "SHA256SUMS").write_text(digest(Path(tmp, "saved", "PROVENANCE.tsv")) + "  PROVENANCE.tsv\n")
        sealed(Path(tmp, "saved"))
        Path(tmp, "saved", "PROVENANCE.tsv").write_text("403\n")
        refuse("the saved file changed", sealed, Path(tmp, "saved"))
        mine = {"SITE": {r["site_id"] for r in own["site_rows.csv"]}, "ORG": {r["org_id"] for r in own["organization_rows.csv"]}, "EVD": {r["evidence_id"] for r in own["evidence_rows.csv"]}}
        first = {}   # above every number on the base, in a record or in a mention of one, and above every retired number
        reserved = B.A.reserved_ids(str(B.ROOT / "tasks"))
        for kind in mine:
            tree = {int(m) for f in data.glob("*.csv") for m in re.findall(rf"\b{kind}-(\d{{6}})\b", f.read_text(encoding="utf-8"))}
            tree |= {int(i.split("-")[1]) for i in set(reserved.get(kind, ())) - mine[kind]}
            first[kind] = 1 + max(tree)
            if mine[kind] and not a.write:   # a replay keeps the batch's own numbers, which must be unused on the base
                first[kind] = min(int(i.split("-")[1]) for i in mine[kind])
                require(not tree & {int(i.split("-")[1]) for i in mine[kind]}, "a number of this batch was already used on the base")
        out = B.HERE if a.write else Path(tmp, "out")
        target = B.ROOT / "data" if a.write else data
        if a.write:
            require(not git("diff", "--stat", a.base, "--", "data").strip() and not git("status", "--porcelain", "data").strip(), "the data folder is not the base's: restore it first")
        subprocess.run([sys.executable, "-B", Path(B.__file__), "mint", "--data", target, "--out", out, "--first-site", str(first["SITE"]), "--first-org", str(first["ORG"]), "--first-evidence", str(first["EVD"]),
                        "--apply", *(["--waiting", a.waiting] if a.waiting else [])], check=True)
        for name in FILES:
            require((out / name).read_bytes() == (B.HERE / name).read_bytes(), name + " differs from a full rebuild")
        if a.write:
            return print("WRITTEN. Now pin the two supplements, run the two derive scripts, and check again without --write")
        for script in (("derive_last_activity.py",), ("derive_tier1.py", "--write", "--i-am-the-integrator")):
            subprocess.run([sys.executable, "-B", B.ROOT / "scripts" / script[0], "--data-dir", data, *script[1:]], check=True, capture_output=True)
        changed = same_files(data, B.ROOT / "data")
        require(not changed, "the data folder differs from the rebuild: " + ", ".join(changed))
        (data / "sites_ZZ.csv").write_text("site_id\n")
        require(same_files(data, B.ROOT / "data") == ["sites_ZZ.csv"], "a planted error passed: an extra data file")
    batch = [B.table(B.HERE / n) for n in ("packet.csv", "site_rows.csv", "evidence_rows.csv", "checked.csv")] + [held, B.table(B.HERE / "organization_rows.csv"), reread]
    readings(batch[3], reread)
    n = next(n for n, r in enumerate(checked) if r["id"] == batch[0][0]["id"])
    refuse("do not say", pages_say, [r | {"place_quote": "1 Nowhere Road"} if i == n else r for i, r in enumerate(checked)], reread, a.pages, B.newest(filings))
    listed = {(r["sha256"], r["url"]) for r in B.table(B.HERE / "sources.csv")}
    require(all({(p["page_sha256"], p["url"]), (p["place_page_sha256"], p["place_url"])} <= listed for p in batch[0]), "a page of a loaded plant is not in sources.csv")
    plants(*batch)
    planted(*batch)
    names = B.table(B.NAMED) if B.NAMED.exists() else []
    names_say(names, checked, a.pages)
    named = renamed(batch[0], batch[2], batch[5], names, reread, checked)
    if named:
        by = {r["id"]: r for r in names}
        far = next(p for p in batch[0] if p["new_org"] and p["id"] in by and B.apart(by[p["id"]]["company_name"], p) not in {B.apart(x, p) for x in by[p["id"]]["own_names"].split(";")})   # only the street ties it
        swap = lambda rows, **new: [r | new if r["id"] == far["id"] else r for r in rows]
        for label, args in (("is not this company", (swap(names, company_field="OWNER"), reread)), ("no second family", (swap(names, company_name="Another Firm, Inc."), reread)), ("no second family", (swap(names, reader="Claude"), reread)),
                            ("no second family", ([r for r in names if r["id"] != far["id"]], reread)), ("does not show the filed street", (names, swap(reread, street="")))):
            refuse(label, renamed, batch[0], batch[2], batch[5], *args, checked)
        echo = by[far["id"]]["company_name"]
        read_as = [r | {"company_name": f"{r['company_name']} ({echo})"} if r["id"] == far["id"] else r for r in checked]   # a first reader took the filed name for the company's own
        refuse("do not show an own name", renamed, batch[0], batch[2], batch[5], swap(names, own_names=f"{by[far['id']]['own_names']};{echo}", on_page=by[far["id"]]["own_names"]), swap(reread, street=""), read_as)
        refuse("did not give", renamed, batch[0], batch[2], batch[5], swap(names, own_names=f"{by[far['id']]['own_names']};{echo}"), reread, checked)
        refuse("in names.csv twice", renamed, batch[0], batch[2], batch[5], [*names, by[far["id"]]], reread, checked)
        filed_as = B.readable(echo)
        change = lambda **new: [o | {k: v(o) if callable(v) else v for k, v in new.items()} if o["org_id"] == far["org_id"] else o for o in batch[5]]
        alone = change(legal_name=filed_as, trade_names="")
        refuse("looked at another name", renamed, batch[0], batch[2], alone, [r for r in names if r["id"] != far["id"]], reread, checked)
        refuse("did not give", renamed, batch[0], batch[2], alone, names, reread, swap(checked, company_name=filed_as))   # the first reader gave only the filed name: the second reading still decides
        refuse("do not show an own name", renamed, batch[0], batch[2], alone, swap(names, own_names=f"{by[far['id']]['own_names']};{echo}", on_page=by[far["id"]]["own_names"]), reread, read_as)
        refuse("is not this company", renamed, batch[0], batch[2], change(legal_name=filed_as, trade_names=""), swap(names, company_field="OWNER"), reread, swap(checked, company_name=filed_as))   # a first reader took the owner for the company
        refuse("a name that nobody read", renamed, batch[0], batch[2], change(legal_name="Big Parent Corp"), names, reread, checked)
        refuse("the name as filed", renamed, batch[0], batch[2], change(trade_names=lambda o: o["trade_names"].replace(filed_as, filed_as + " Inc")), names, reread, checked)
        refuse("the name as filed", renamed, batch[0], batch[2], change(notes=""), names, reread, checked)
        refuse("the names that names.csv says", names_say, [by[far["id"]] | {"on_page": "Big Parent Corp"}], checked, a.pages)
        refuse("not on the company's record", renamed, batch[0], batch[2], [o | {"trade_names": ""} if o["org_id"] == far["org_id"] else o for o in batch[5]], names, reread, checked)
        refuse("a name that nobody read", renamed, batch[0], batch[2], [o | {"trade_names": o["trade_names"] + ";Big Parent Corp"} if o["org_id"] == far["org_id"] else o for o in batch[5]], names, reread, checked)
    said, after = B.table(B.READINGS) if B.READINGS.exists() else [], companies(B.ROOT / "data")
    quotes(said, before, a.pages)
    more = gained(said, batch[0], batch[2], before, after)
    if more:
        oid = next(p["org_id"] for p in batch[0] if before.get(p["org_id"], after[p["org_id"]])["trade_names"] != after[p["org_id"]]["trade_names"])
        n = next(n for n, r in enumerate(said) if r["org_id"] == oid and r["filed_name"] in after[oid]["trade_names"].split(";"))
        other = next(o for o in before if o not in {p["org_id"] for p in batch[0]} and before[o]["tier1_qualifier"] != "national_footprint")   # a company with no new plant
        swap = lambda **new: [r | new if i == n else r for i, r in enumerate(said)]
        change = lambda **new: after | {oid: after[oid] | new}
        for label, rows, now in (("two readers did not", swap(verdict="UNSURE"), after), ("two readers did not", said[:n] + said[n + 1:], after), ("two readers did not", swap(reader_family="Claude (Anthropic)"), after), ("two readers did not", [*said, said[n]], after),
                                 ("changed in another way", said, change(trade_names=after[oid]["trade_names"] + ";Big Parent Corp")), ("changed in another way", said, change(trade_names=before[oid]["trade_names"])), ("changed in another way", said, change(website="https://example.com")),
                                 ("changed in another way", said, after | {other: after[other] | {"tier1_qualifier": "national_footprint"}})):
            refuse(label, gained, rows, batch[0], batch[2], before, now)
        refuse("not on the saved page", quotes, swap(quote=said[n]["quote"] + " and more"), before, a.pages)
        refuse("company's own website", quotes, swap(page="https://example.com/about"), before, a.pages)
        for column, contact in (("reason", "someone@example.com"), ("quote", "someone@example.com"), ("reason", "330-555-0100"), ("reason", "3305550100"), ("reason", "(330)555-0100"), ("filed_name", "(330)5550100")):
            refuse("a phone number or email", quotes, swap(**{column: f"{said[n][column]} Call {contact}"}), before, a.pages)
        ask = lambda url, sent: P.stayed({"url": url, "final_url": sent})
        require(ask("http://acme.com/a", "https://www.acme.com/b") and ask("https://www.acme.com/", "https://acme.com/") and not any(ask(*pair) for pair in (
            ("https://acme.wordpress.com/", "https://wordpress.com/"), ("https://acme.wordpress.com/", "https://other.wordpress.com/"), ("https://acme.com/", "https://acme.com.example.com/"), ("https://acme.com/", ""))), "a planted redirect passed")
        with tempfile.TemporaryDirectory() as tmp:   # the same page, once as sent by the company's website and once by another
            page = next(r for f in a.pages for r in P.rows_of(f) if r["path"] and r["url"] == said[n]["page"])
            shutil.copyfile(page["path"], Path(tmp, page["file"]))
            for sent in (page["final_url"], "https://example.com/"):
                with Path(tmp, "PROVENANCE.tsv").open("w", newline="") as f:
                    csv.writer(f, delimiter="\t", lineterminator="\n").writerows([P.PROVENANCE, [{**page, "final_url": sent}[k] for k in P.PROVENANCE]])
                if sent == page["final_url"]:
                    quotes([said[n]], before, [Path(tmp)])
                else:
                    refuse("not on the saved page", quotes, [said[n]], before, [Path(tmp)])
    text = (B.HERE / "README.md").read_text(encoding="utf-8")
    require(f"**{len(batch[0])} plants**" in text and f"{len({p['org_id'] for p in batch[0]})} companies" in text and f"{len(batch[2])} evidence rows" in text, "README.md gives other counts")
    n = next(n for n, e in enumerate(batch[2]) if e["claim_type"] == "code")
    filed(batch[2], a.store)
    complete(batch[0], filings, a.store)
    refuse("misses a filing", complete, batch[0][:1], [r | {"row": "0"} if r["id"] == batch[0][0]["id"] else r for r in filings], a.store)
    for label, old, new in (("industry code or size", "naics_primary \\d+", "naics_primary 326999"), ("quote is not OSHA's", "$", "9")):
        refuse(label, filed, [batch[2][n] | {"claim_detail": re.sub(old, new, batch[2][n]["claim_detail"])}], a.store)
    print("PASS", len(batch[0]), "plants,", len({p["org_id"] for p in batch[0]}), "companies,", len(batch[2]), "evidence rows; OSHA's rows and", len(reread), "plants' pages read again;", named, "new companies filed under another name;", more, "names added to held companies")


if __name__ == "__main__":
    main()
