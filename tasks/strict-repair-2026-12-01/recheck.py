"""Search held OSHA filings, Ohio air permits and ledger quotes for the nine strict holds."""
import csv
import io
import json
import re
import subprocess
import sys
import zipfile
from collections import defaultdict
from contextlib import contextmanager
from datetime import date, datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from check import HERE, ROOT, STORE, ITA_ROOT, W, gate, file_part

AS_OF = date(2026, 12, 2)
COLUMNS = ("evidence_id", "record_id", "field", "value", "sources searched",
           "second witness path", "binds", "reason")
OSHA = Path(ITA_ROOT).parent / "OSHA_inspection.zip"
AIR = "raw/permits-oh-air"


@contextmanager
def filing_rows(path):
    if path.suffix == ".zip":
        with zipfile.ZipFile(path) as archive:
            yield ((member, archive.open(member)) for member in archive.namelist()
                   if member.lower().endswith(".csv"))
    else:
        yield [(path.name, path.open("rb"))]


def binds(names, place, owner, site, idx):
    if gate.strict_operator_reason(names, owner, idx, "sites", site["site_id"]):
        return False
    city, state, zipcode, _ = gate.quoted_place(gate.with_street_slot(place))
    if state != site["state"]:
        return False
    street_matches = not gate.street_reason(site["street_address"], place)
    city_zip_match = (gate.squash(city) == gate.squash(site["city"])
                      and bool(gate.filing_zip5(site["zip"]))
                      and gate.filing_zip5(zipcode) == gate.filing_zip5(site["zip"]))
    return street_matches or city_zip_match


def current(period):
    try:
        day = date.fromisoformat(period)
    except ValueError:
        return False
    return AS_OF.replace(year=AS_OF.year-10) <= day <= AS_OF


def filing_hits(targets, idx):
    paths = sorted((STORE / ITA_ROOT).glob("ITA*"))
    paths = [p for p in paths if p.suffix in {".zip", ".csv"}] + [STORE / OSHA]
    assert len(paths) == 11
    relevant = defaultdict(list)
    for hold, site in targets:
        relevant[site["state"], gate.filing_zip5(site["zip"])].append((hold, site))
    found = defaultdict(list)
    for path in paths:
        kind = "insp" if path == STORE / OSHA else "ita"
        prefix = path.relative_to(STORE).as_posix()
        with filing_rows(path) as members:
            for member, raw in members:
                with io.TextIOWrapper(raw, encoding="utf-8-sig", errors="replace", newline="") as handle:
                    reader = csv.DictReader(handle)
                    for ordinal, record in enumerate(reader, 1):
                        row = {key.lower(): value for key, value in record.items() if key is not None}
                        zp = row["site_zip" if kind == "insp" else "zip_code"]
                        state = row["site_state" if kind == "insp" else "state"]
                        for hold, site in relevant.get((state, gate.filing_zip5(zp)), ()):
                            locator = f"{prefix}!{member}" if path.suffix == ".zip" else prefix
                            if f"{locator}@{ordinal}" in hold["held_source_path"].split(" | "):
                                continue
                            for w in W.B.unify([row], kind):
                                place = f'{w["st"]}, {w["city"]}, {state} {w["zip"]}'
                                if not binds(w["names"], place, site["org_id"], site, idx):
                                    continue
                                try:
                                    period = W.B.source_date(w)
                                except (ValueError, IndexError):
                                    continue
                                if not current(period):
                                    continue
                                location = f"{locator}:{reader.line_num}"
                                found[hold["evidence_id"]].append((site, place, W.B.band_of(W.B.count_of(w)),
                                                                  period, location))
    return paths, found


def supports_address(site, place, field):
    city, state, zipcode, _ = gate.quoted_place(gate.with_street_slot(place))
    if field == "street_address":
        return not gate.street_reason(site["street_address"], place)
    if field == "city":
        return gate.squash(city) == gate.squash(site["city"])
    if field == "zip":
        return gate.filing_zip5(zipcode) == gate.filing_zip5(site["zip"])
    return field == "state" and state == site["state"]


def permit_hit(old, hold, site, idx):
    excerpt = re.search(r'process excerpt: "(.*)"; quote:', old["claim_detail"])[1]
    names = gate.record_names(idx.orgs[site["org_id"]])
    address = (re.escape(site["street_address"]) + r",? " + re.escape(site["city"])
               + r",? (?:OH|Ohio) " + re.escape(gate.filing_zip5(site["zip"])) + r"\b")
    paths = sorted((STORE / AIR).rglob("*.pdf"))
    assert paths, "no held air permits found"
    original = file_part(hold["held_source_path"])
    candidates = []
    for path in paths:
        locator = path.relative_to(STORE).as_posix()
        if locator == original or path.stem == Path(original).stem:
            continue
        raw = subprocess.check_output(["pdftotext", "-layout", str(path), "-"], stderr=subprocess.DEVNULL)
        pages = [" ".join(p.split()) for p in raw.decode("utf-8").split("\f")]
        if not any(excerpt.casefold() in p.casefold() for p in pages):
            continue
        if not any(re.search(address, p, re.I) and any(re.search(
                r"(?<!\w)" + re.escape(n) + r"(?!\w)", p, re.I) for n in names if n) for p in pages):
            continue
        dates = set(re.findall(rb"(?im)^\s*Effective:?\s+(\d{1,2}/\d{1,2}/\d{4})\s*$", raw))
        if len(dates) == 1:
            period = datetime.strptime(next(iter(dates)).decode(), "%m/%d/%Y").date().isoformat()
            if current(period):
                candidates.append((locator, period))
    return next(iter(candidates), (None, None))


def search():
    idx = gate.Index.load()
    holds = [r for r in csv.DictReader((HERE / "REPAIR_PLAN.csv").open()) if r["curable"] == "N"]
    assert len({r["evidence_id"] for r in holds}) == len(holds) == 9
    records = {r["record_id"] for r in holds}
    ledger = defaultdict(list)
    for path in sorted((ROOT / "data").glob("evidence_*.csv")):
        with path.open(newline="") as handle:
            reader = csv.DictReader(handle)
            for row in reader:
                if row["record_id"] in records:
                    ledger[row["record_id"]].append((row, f"data/{path.name}:{reader.line_num}"))
    targets = [(r, site) for r in holds for site in idx.sites.values()
               if site["site_id"] == r["record_id"] or
               (site["org_id"] == r["record_id"] and site["operating_status"] == "active")]
    paths, found = filing_hits(targets, idx)
    scope = "repo data/evidence_*.csv; " + "; ".join(p.relative_to(STORE).as_posix() for p in paths)
    for hold in holds:
        eid, rid = hold["evidence_id"], hold["record_id"]
        entries = ledger[rid]
        [old] = [row for row, _ in entries if row["evidence_id"] == eid]
        fields = json.loads(hold["sole_support_values"] or "{}") or {"record existence": "supported"}
        for field, value in sorted(fields.items()):
            hit = None
            reason = "No independent dated quote or filing substantiates the field at the held site."
            sources = scope
            if rid not in idx.sites:
                _, why = gate.delegated_site(idx, rid)
                assert why == "not_one_active_site", eid
                sources += "; original held input: " + hold["held_source_path"]
                reason = ("Multiple active sites bar an organization-grain structured match. "
                          "The other ledger existence quote lacks a binding site and period.")
            else:
                site = idx.sites[rid]
                if field == "processes":
                    sources += f"; {AIR}/**/*.pdf (held operator, street and exact process excerpt)"
                    hit, period = permit_hit(old, hold, site, idx)
                    if hit:
                        reason = f"Separate permit states the same process excerpt at the held site. Effective {period}."
                for candidate_site, place, band, period, path in found[eid]:
                    if field == "employee_band_site":
                        matches = band == value
                    else:
                        matches = field in {"street_address", "city", "state", "zip"} and supports_address(candidate_site, place, field)
                    if matches:
                        hit, reason = path, f"Held operator and site match. Filing period ends {period}."
                        break
                for row, path in entries:
                    if hit or row["source_ref"] == old["source_ref"] or row["claim_type"] != "address":
                        continue
                    if field not in {"street_address", "city", "state", "zip"}:
                        continue
                    names, place = gate.strict_quote_parts(row)
                    if (current(row["observed_date"]) and binds(names, place, site["org_id"], site, idx)
                            and supports_address(site, place, field)):
                        hit = path
                        reason = f"Dated ledger quote matches the held operator and site ({row['observed_date']})."
            yield (eid, rid, field, value, sources, hit or "none", "Y" if hit else "N", reason)


def plants():
    site = dict(site_id="SITE-FIXTURE", org_id="ORG-FIXTURE", state="OH",
                city="Akron", zip="44301", street_address="1 Example Rd")
    idx = gate.Index([site], [dict(org_id=site["org_id"], legal_name="Example Operator")])
    place = "1 Example Rd, Akron, OH 44301"
    assert binds(["Example Operator"], place, site["org_id"], site, idx)
    assert not binds(["Other Operator"], place, site["org_id"], site, idx), "wrong operator accepted"
    assert not binds(["Example Operator"], "98 Other Rd, Kent, OH 44240",
                     site["org_id"], site, idx), "wrong place accepted"
    assert current("2024-12-31")
    assert not current("2015-12-31"), "stale period accepted"


def main():
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true")
    args = parser.parse_args()
    plants()
    out = io.StringIO()
    writer = csv.writer(out, lineterminator="\n")
    writer.writerow(COLUMNS)
    rows = list(search())
    assert len({(r[0], r[2]) for r in rows}) == len(rows)
    writer.writerows(rows)
    path = HERE / "RECHECK-2026-12-02.csv"
    if args.write:
        path.write_text(out.getvalue())
    assert path.read_text() == out.getvalue(), "weekly recheck differs from the held search"
    print(f"{len({r[0] for r in rows if r[6] == 'Y'})}/9 strict holds have a second witness for at least one field.")


if __name__ == "__main__":
    main()
