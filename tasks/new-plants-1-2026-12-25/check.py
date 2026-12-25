#!/usr/bin/env python3
"""Rebuild the batch from its folder on the base commit, compare every byte, read the claims a second way, and refuse planted errors.

--base REF   the commit the batch was built on. --write writes the batch and the data instead of comparing them (the integrator's step). After it, pin
             supplement_ita.csv in scripts/derive_last_activity.py, run that script and derive_tier1.py, and run this check without --write.
--store DIR  OSHA's files. Without it the cited rows are not read again, and the output says so."""
import argparse
import csv
import re
import subprocess
import sys
import tempfile
from collections import Counter, defaultdict
from pathlib import Path

import build as B

FILES = ("packet.csv", "holds.csv", "site_rows.csv", "organization_rows.csv", "evidence_rows.csv", "supplement_ita.csv", "dedupe.csv", "inclusion_rows.csv")
GRAMMAR = {"VERIFIED", "REJECT", "STILL_UNCERTAIN", "DUPLICATE_OF"}


def require(ok, label):
    if not ok:
        raise SystemExit("FAIL " + label)


def git(*args):
    return subprocess.run(["git", *args], cwd=B.ROOT, check=True, capture_output=True).stdout


def readings(checked):
    """Every row that could load was read twice, with a reason in words, never a placeholder."""
    require(len({r["id"] for r in checked}) == len(checked), "a plant is in the checked file twice")
    why = Counter(r["second_family_reason"] for r in checked if r["second_family"] == "VERIFIED")
    for r in checked:
        require(not any(B.CONTACT.search(v) for k, v in r.items() if "url" not in k and "sha256" not in k), r["id"] + ": a phone number or email is in the file")
        require(r["verdict"] in GRAMMAR, r["id"] + ": the verdict is outside the grammar")
        require(r["verdict"] == "VERIFIED" or r["fact"], r["id"] + ": a verdict without its fact")
        require(r["check"] in ("confirmed", "corrected"), r["id"] + ": no second reader")
        if r["verdict"] == "VERIFIED" and r["second_family"]:
            require(r["second_family"] in ("VERIFIED", "WRONG", "UNSUPPORTED", "CANNOT_TELL") and len(r["second_family_reason"]) >= 25 and why[r["second_family_reason"]] < 4, r["id"] + ": a placeholder reading")


def plants(packet, sites, evidence, checked, held):
    """The rules a new plant must meet, read from the finished rows and not from the builder's choices."""
    read, by = {r["id"]: r for r in checked}, defaultdict(list)
    for e in evidence:
        by[e["record_id"]].append(e)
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
        require(s["verification_tier"] == "C", sid + ": a new plant starts at tier C or U")
        require(not any(s.get(k) for k in ("processes", "materials", "markets_served", "processes_other_note", "materials_other_note")), sid + ": a process, material or market without evidence")
        require(s["naics_primary"] and s["naics_primary_source_type"] == "government_filing" and s["naics_confidence"], sid + ": an industry code without its source")
        require(s["county"] or s["state"] != "OH", sid + ": an Ohio plant without a county")
        key = B.street(s["street_address"])[0], s["zip"]
        require(key not in seen, sid + ": two new plants at one address")
        seen.add(key)
        require(not any(B.same_street(h["street_address"], s["street_address"]) or h["org_id"] == s["org_id"] for h in at[key]), sid + ": the address is already held")
        rows = by.pop(sid)
        kinds = Counter(e["claim_type"] for e in rows)
        require(set(kinds) - {"size_band"} == {"existence", "address", "scope", "code", "parent", "activity", "liveness"} and max(kinds.values()) == 1, sid + ": a claim is missing or doubled")
        require(bool(s["employee_band_site"]) == ("size_band" in kinds), sid + ": the size and its evidence disagree")
        require(all(f"naics_primary {s['naics_primary']}," in e["claim_detail"] for e in rows if e["claim_type"] == "code"), sid + ": the record's industry code is not its evidence's")
        for e in rows:
            require(e["source_class"] == "government_filing" and "http" not in e["source_ref"] and e["tier_effect"] == ("supports_B" if e["claim_type"] == "size_band" else "supports_C"), sid + ": an evidence row from another source or above its tier")
    require(set(by) <= {p["org_id"] for p in packet if p["new_org"]}, "evidence for a record outside the batch")


def filed(evidence, store):
    """Each cited row, read again from OSHA's file by its place in it."""
    files, want = {name: path for path, name, _ in B.sealed(store).values()}, defaultdict(dict)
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
                    quote = f"quote: {r['establishment_name']}, {r['street_address']}, {r['city']}, {r['state'].upper()} {B.zip5(r['zip_code'])}"
                    require(r["id"].removesuffix(".00") == rid and e["claim_detail"].endswith("; " + quote), e["evidence_id"] + ": the quote is not OSHA's row")
                    want_year = re.search(r"Summary_Data_(\d{4})", name)[1]
                    require(e["observed_date"] == want_year + "-12-31" and f"filing year {want_year};" in e["source_ref"], e["evidence_id"] + ": the year is not the file's")
                    says = {"scope": f"NAICS {r['naics_code']}:", "code": f"naics_primary {r['naics_code']},", "size_band": f"employee_band_site={B.band(r)};"}.get(e["claim_type"], "")
                    require(says in e["claim_detail"], e["evidence_id"] + ": the industry code or size is not OSHA's")
        require(not rows, "a cited row is not in " + name)


def planted(packet, sites, evidence, checked, held):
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
        refuse(label, plants, *args)
    if len(sites) > 1:
        refuse("two new plants at one address", plants, packet, swap(sites, 1, street_address=s["street_address"], zip=s["zip"]), evidence, checked, held)
    for label, new in (("no second reader", dict(check="dev")), ("no second reader", dict(check="")), ("phone number or email", dict(note="call 330-555-0100")), ("phone number or email", dict(quote="write to sales@example.com")), ("placeholder reading", dict(second_family_reason="dev")), ("outside the grammar", dict(verdict="plant")), ("without its fact", dict(verdict="REJECT", fact=""))):
        refuse(label, readings, swap(checked, mine, **new))
    refuse("placeholder reading", readings, [r | dict(second_family="VERIFIED", second_family_reason="The page says that it makes this here.") if r["verdict"] == "VERIFIED" else r for r in checked] + [
        checked[mine] | dict(id=f"X{n}", second_family_reason="The page says that it makes this here.") for n in range(4)])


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
                       ("100 Main St", "102 Main St", False), ("12 Industrial Pkwy Suite 4", "12 Industrial Parkway", True), ("100A Main St", "100 Main St", True), ("Main St", "Main St", False)):
        require(B.same_street(a, b) is same, f"{a} and {b} were misread")
    require(B.readable("1234 NE MAIN ST") == "1234 NE Main St" and B.readable("Mc Kee Rd") == "Mc Kee Rd" and B.readable("12TH AVE") == "12th Ave", "a street was recased wrongly")
    require(B.short("Acme Plastics Co., Inc.") == "Acme Plastics" and B.short("Acme Company") == "Acme", "a company suffix was misread")
    for name, town, same in (("Port Huron", "Port Huron", False), ("Las Vegas", "LAS VEGAS", False), ("Ohio", "Akron", False), ("Plastics", "Akron", False), ("Plastics Plant 2", "Akron", False),
                             ("Prism Plastics", "Port Huron", True), ("US Farathane", "Port Huron", True), ("Akron Plastics", "Akron", True)):
        require(B.telling(B.A.name_key(name), town) is same, name + ": a place or trade word was misread as a company")
    for note, found in (("may have closed or moved", True), ("131 layoffs from February", True), ("a WARN notice", True), ("a bottle closure plant", True), ("near the lake, enclosed yard", False)):
        require(bool(B.CLOSING.search(note)) is found, "a closing note was misread: " + note)
    size = lambda n, c="2": B.band(dict(annual_average_employees=n, size=c))
    require([size("49"), size("50"), size("0"), size(""), size("300"), size("300", "3")] == ["10-49", "50-99", "", "", "", "250-499"], "a size band was misread")
    row = lambda name="Acme Plastics Inc", company="Acme Plastics Inc", year="2025": dict(establishment_name=name, company_name=company, year=year)
    held = {B.A.name_key("Acme Plastics")}
    for want, rows in (("", [row()]), ("", [row(), row("Bolt Co", "Bolt Co", "2024")]), ("newest_filing_before_2024", [row(year="2023")]), ("another_company_files_there", [row(), row("Bolt Co", "Bolt Co")]), ("filed_name_not_on_the_company_record", [row("Bolt Co", "Bolt Co")]),
                       ("filing_names_the_plant_not_the_company", [row("Clearwater")]), ("several_filings_at_the_street", [row(), row("Clearwater")])):
        require(B.choose(rows, held)[1] == want, "a filing was chosen wrongly: " + (want or "none"))
    names = {"39153": "Summit"}
    answer = lambda kind="Exact", city="AKRON", z="44311": ["x", "", "Match", kind, f"1 MAIN ST, {city}, OH, {z}", "-81.5,41.0", "1", "L", "39", "153", "1", "1"]
    where = lambda a: B.place(a, "Akron", "OH", "44311", names).get("county", "")
    require([where(answer()), where(answer("Non_Exact")), where(answer(city="KENT")), where(answer(z="44240")), where(None)] == ["Summit", "", "", "", ""], "a county was taken from a doubtful answer")


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--base", required=True)
    ap.add_argument("--store", type=Path)
    ap.add_argument("--waiting", type=Path)
    ap.add_argument("--take", type=int, default=125)
    ap.add_argument("--write", action="store_true")
    a = ap.parse_args()
    rules()
    with tempfile.TemporaryDirectory() as tmp:
        subprocess.run(["tar", "-x", "-C", tmp], input=git("archive", a.base, "data"), check=True)
        data = Path(tmp, "data")
        held = [r for f in sorted(data.glob("sites_*.csv")) for r in B.table(f)]
        own = {n: B.table(B.HERE / n) if (B.HERE / n).exists() else [] for n in FILES}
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
        subprocess.run([sys.executable, "-B", B.HERE / "build.py", "mint", "--data", target, "--out", out, "--first-site", str(first["SITE"]), "--first-org", str(first["ORG"]), "--first-evidence", str(first["EVD"]),
                        "--take", str(a.take), "--apply", *(["--waiting", a.waiting] if a.waiting else [])], check=True)
        for name in FILES:
            require((out / name).read_bytes() == (B.HERE / name).read_bytes(), name + " differs from a full rebuild")
        if a.write:
            return print("WRITTEN. Now pin supplement_ita.csv, run the two derive scripts, and check again without --write")
        for script in (("derive_last_activity.py",), ("derive_tier1.py", "--write", "--i-am-the-integrator")):
            subprocess.run([sys.executable, "-B", B.ROOT / "scripts" / script[0], "--data-dir", data, *script[1:]], check=True, capture_output=True)
        changed = [f.name for f in data.glob("*.csv") if f.read_bytes() != (B.ROOT / "data" / f.name).read_bytes()]
        require(not changed, "the data folder differs from the rebuild: " + ", ".join(sorted(changed)))
    batch = [B.table(B.HERE / n) for n in ("packet.csv", "site_rows.csv", "evidence_rows.csv", "checked.csv")] + [held]
    readings(batch[3])
    listed = {r["sha256"] for r in B.table(B.HERE / "sources.csv")}
    require(all({p["page_sha256"], p["place_page_sha256"]} <= listed for p in batch[0]), "a page of a loaded plant is not in sources.csv")
    plants(*batch)
    planted(*batch)
    text = (B.HERE / "README.md").read_text(encoding="utf-8")
    require(f"**{len(batch[0])} plants**" in text and f"{len({p['org_id'] for p in batch[0]})} companies" in text and f"{len(batch[2])} evidence rows" in text, "README.md gives other counts")
    if a.store:
        filed(batch[2], a.store)
        n = next(n for n, e in enumerate(batch[2]) if e["claim_type"] == "code")
        refuse("industry code or size", filed, [batch[2][n] | {"claim_detail": re.sub(r"naics_primary \d+", "naics_primary 326999", batch[2][n]["claim_detail"])}], a.store)
        refuse("quote is not OSHA's", filed, [batch[2][n] | {"claim_detail": batch[2][n]["claim_detail"] + "9"}], a.store)
    print("PASS", len(batch[0]), "plants,", len({p["org_id"] for p in batch[0]}), "companies,", len(batch[2]), "evidence rows;", "OSHA's rows read again" if a.store else "NOT READ AGAIN: OSHA's rows (give --store)")


if __name__ == "__main__":
    main()
