"""Replay this fixed six-site supplement from the original OSHA snapshot and pre-pass Git tree."""
import argparse
import csv
import hashlib
import io
import runpy
import zipfile
from collections import Counter, defaultdict
from datetime import date, datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
BASE = "dbb47432ef0f144726827062b16e1a1091d1f909"
SEAL = "27a50bde385c40f782788e994808c612cb4a3954bf38ae7944442d7171c7ad32"
DAY, CUTOFF, SNAPSHOT = date(2026, 12, 12), "2016-12-12", "2026-11-22"
ITA, INSP = "osha_ita", "osha_inspection"
prior = runpy.run_path(str(HERE.parent / "pic18-filing-bands-2026-12-11/check.py"))
gate, M, git, parse, require = (prior[k] for k in ("gate", "M", "git", "parse", "require"))
import derive_last_activity as dl
import matching as m


def inputs(store):
    pins = (HERE / "INPUTS.sha256").read_bytes()
    require(hashlib.sha256(pins).hexdigest() == SEAL, "input inventory changed")
    raw = prior["hashes"]()
    with (store / "INDEX.csv").open(encoding="utf-8-sig", newline="") as f:
        require([r["handling"] for r in csv.DictReader(f) if r["source"] == "osha" and
                 r["snapshot"] == "2026-11-22-archive-snapshot"] == ["public"], "handling")
    listed = set((store / "raw/MANIFEST.sha256").read_text().splitlines())
    for line in pins.decode().splitlines():
        h, path = line.split("  ")
        if path.startswith("raw/"):
            require(raw.get(path) == h and f"{h}  ./{path[4:]}" in listed, "OSHA seal")
        else:
            require(hashlib.sha256((ROOT / path).read_bytes()).hexdigest() == h, path)
    return raw


def number(token):
    return token.strip().removesuffix(".00")


def street(text):
    return m.route_street_key(m.street_key(text))


def project(row, kind, member, ordinal):
    ita = kind == ITA
    return dict(family=kind, member=member, ordinal=str(ordinal),
                source_id=row["id" if ita else "activity_nr"],
                establishment_id=number(row.get("establishment_id", "")),
                period=number(row["year_filing_for"]) if ita else row["open_date"][:10],
                company=row.get("company_name", ""), name=row["establishment_name" if ita else "estab_name"],
                street=row["street_address" if ita else "site_address"], city=row["city" if ita else "site_city"],
                state=row["state" if ita else "site_state"], zip=number(row["zip_code" if ita else "site_zip"]),
                visit=row.get("why_no_insp", ""), submitted=row.get("date_submitted", row.get("created_timestamp", "")))


def scan(store, claims, sites):
    wanted = {(r["family"], number(r["source_id"])): s for s, r in claims.items()}
    watch = {street(sites[s]["street_address"]): s for s, r in claims.items() if r["result"] == "VERIFIED"}
    require(len(wanted) == 80 and len(watch) == 6 and "" not in watch, "screen or premises")
    found, near = {}, defaultdict(list)
    counts, ohio, streams = Counter(), Counter(), 0
    for path, digest in inputs(store).items():
        file = store / path
        kind = ITA if "/ita/" in path else INSP
        with file.open("rb") as f:
            require(hashlib.file_digest(f, "sha256").hexdigest() == digest, path)
        zipped = file.suffix == ".zip"
        with zipfile.ZipFile(file) if zipped else file.open("rb") as archive:
            for member in sorted(archive.namelist()) if zipped else [""]:
                streams += 1
                with io.TextIOWrapper(archive.open(member) if zipped else archive,
                                      encoding="utf-8-sig", errors="replace", newline="") as f:
                    rows = csv.reader(f)
                    cols = [k.lower() for k in next(rows)]
                    require(len(set(cols)) == len(cols) and "" not in cols, "source header")
                    key = cols.index("id" if kind == ITA else "activity_nr")
                    state = cols.index("state" if kind == ITA else "site_state")
                    addr = cols.index("street_address" if kind == ITA else "site_address")
                    for n, row in enumerate(rows, 1):
                        if not row:
                            continue
                        counts[kind] += 1
                        sid = wanted.get((kind, number(row[key])))
                        local = row[state].strip().upper() == "OH"
                        ohio[kind] += local
                        other = watch.get(street(row[addr])) if local else None
                        if sid or other:
                            r = project(dict(zip(cols, map(str.strip, row), strict=True)), kind, member, n)
                            require(not any("\ufffd" in x for x in r.values()), "undecodable projection")
                            if sid:
                                require(sid not in found and (kind != ITA or r["period"] in file.name), "ID or year")
                                found[sid] = r
                            if other:
                                near[other].append(r)
    require(streams == 16 and counts == {ITA: 3206055, INSP: 5212415}
            and ohio == {ITA: 144237, INSP: 205924} and found.keys() == claims.keys(), "incomplete scan")
    print("Sources verified", streams, dict(counts), dict(ohio), len(found), "locators")
    return found, near


def day(r):
    return r["period"] + ("-12-31" if r["family"] == ITA else "")


def submitted(token):
    for pattern in ("%m/%d/%Y", "%Y-%m-%d", "%m/%d/%y", "%d%b%y"):
        try:
            return datetime.strptime(token.split()[0].split(":")[0], pattern).date().isoformat()
        except (IndexError, ValueError):
            pass
    return ""


def qualifies(site, r, idx):
    oid = site["org_id"]
    held = idx.org_keys(oid)
    addr, line = site["street_address"], r["street"]
    d, period, rid = day(r), r["period"], r["source_id"]
    if not (site["country"] == "US" and idx.orgs[oid]["status"] == "active" and not idx.orgs[oid]["successor_org_id"]
            and CUTOFF <= d <= SNAPSHOT and d > site["last_activity_date"] and gate.name_key(r["name"]) in held
            and not M.personal(r["name"]) and not gate.ADDRESS_RISK.search(" ".join((r["name"], r["company"], line)))
            and m.same_street(addr, line) and m.designators_compare(addr, line) == "equal"
            and m.units(addr) == m.units(line) and m.buildings(addr) == m.buildings(line)
            and r["state"] == "OH" and r["city"] and r["city"].casefold() == site["city"].casefold()
            and r["zip"] == site["zip"] and len(r["zip"]) == 5 and r["zip"].isdigit()):
        return False
    if r["family"] == ITA:
        if not (r["establishment_id"].isdigit() and gate.name_key(r["company"]) in held
                and d <= submitted(r["submitted"]) <= SNAPSHOT):
            return False
        ref = f"OSHA ITA Form 300A CY{period}; ITA record id {rid}; filing year {period}"
    elif r["family"] == INSP and r["visit"] == "I":
        ref = f"OSHA inspection {rid} opened {period}"
    else:
        return False
    # A transient gate probe only. No evidence is created.
    detail = f"activity {period}; quote: {r['name']}, {line}, {r['city']}, OH {r['zip']}"
    ev = dict(record_table="sites", record_id=site["site_id"], claim_type="activity", claim_detail=detail,
              source_class="government_filing", source_ref=ref, observed_date=d, _at="scratch", created_by="replay",
              evidence_id="probe", tier_effect="supports_B", notes="", address_role="")
    verdict, = gate.judge_all([ev], idx, strict_as_of=DAY)
    return verdict["verdict"] == "PASS" and gate.strict_filing_date(ev, gate.strict_family(ref))[0] == d


def unambiguous(sid, r, near, idx):
    # Only Damar has later filings at this address. Same company and establishment,
    # but the six longer titles do not qualify and must never advance the period.
    later = [e for e in near if day(e) >= day(r)]
    if later.count(r) != 1:
        return False
    later.remove(r)
    if sid != "SITE-000608":
        return not later
    return sorted(x["period"] for x in later) == [str(y) for y in range(2020, 2026)] and all(
        all(e[k] == r[k] for k in ("family", "establishment_id", "zip", "state"))
        and e["city"].casefold() == r["city"].casefold()
        and gate.name_key(e["company"]) == gate.name_key(r["company"])
        and gate.name_key(e["name"]).startswith(gate.name_key(r["company"]) + " ")
        and not qualifies(idx.sites[sid], e, idx) for e in later)


def located(c, r):
    return all(c[k] == r[k] for k in ("family", "source_id", "establishment_id", "period", "member", "ordinal"))


def replay(store, idx):
    claims = {r["site_id"]: r for r in parse((HERE / "CLAIMS_CHECKED.csv").read_bytes())}
    found, nearby = scan(store, claims, idx.sites)
    effects = {r["site_id"]: r for r in parse((HERE / "effects.csv").read_bytes())}
    frame = {k for k, s in idx.sites.items() if s["state"] == "OH" and s["county"] in M.PIC18
             and s["operating_status"] == "active" and s["verification_tier"] in ("A", "B", "C")}
    require(len(frame) == 879 and claims.keys() <= frame and len(effects) == 6, "frame changed")
    tally, edits, projections = Counter(), {}, defaultdict(list)
    for sid, c in claims.items():
        r, site = found[sid], idx.sites[sid]
        before = site["last_activity_date"], site["last_activity_source"]
        require(located(c, r) and day(r) > before[0], f"locator or period changed at {sid}")
        tally["blank"] += not before[0]
        eligible = qualifies(site, r, idx)
        if c["result"] == "HOLD":
            category = "age" if day(r) < CUTOFF else "review" if eligible else "binding"
            require((category == "age") == (c["reason"] == "age"), f"age at {sid}")
            tally[category] += 1
            continue
        require(eligible and unambiguous(sid, r, nearby[sid], idx), f"ambiguous or unqualified {sid}")
        require(not any(o["site_id"] != sid and o["state"] == "OH" and
                        (o["zip"] == site["zip"] or o["city"].casefold() == site["city"].casefold())
                        and street(o["street_address"]) == street(site["street_address"])
                        for o in idx.sites.values()), f"co-located site at {sid}")
        edits[sid] = (day(r), r["family"])
        precision = "year" if r["family"] == ITA else "day"
        require(list(effects[sid].values()) == [sid, site["org_id"], site["verification_tier"], *before,
                                               *edits[sid], precision], f"wrong effect at {sid}")
        projections[r["family"]].append([sid, "A", r["street"], r["period"]])
        # Challenge both the binding predicates and the exact raw locator.
        bad = dict(name="Other operator", street="1 Wrong St", city="Other", zip="00000", state="PA",
                   period="2000" if r["family"] == ITA else "2000-01-01")
        if r["family"] == ITA:
            bad["company"] = "Other company"
        else:
            bad["visit"] = "N"
        for k, v in bad.items():
            require(not qualifies(site, r | {k: v}, idx), f"accepted wrong {k}")
        for suffix in (" Unit 99", " Road"):
            require(not qualifies(site, r | {"street": r["street"] + suffix}, idx), "accepted street change")
        swapped = next(other for other in found.values() if other["family"] == r["family"]
                       and other["period"] != r["period"])
        require(not located(c, swapped), "accepted another source record")
        for k in ("period", "member", "source_id", "ordinal", "establishment_id", "family"):
            wrong = {**r, k: swapped[k] if swapped[k] != r[k] else "other"}
            require(not located(c, wrong), f"accepted swapped {k}")
        require(not unambiguous(sid, r, nearby[sid] + [r | {"source_id": "1"}], idx), "accepted tie")
    require(tally == {"blank": 76, "age": 47, "binding": 15, "review": 12} and edits.keys() == effects.keys(),
            "disposition changed")
    for kind in (ITA, INSP):
        file = HERE / f"supplement_{kind[5:]}.csv"
        with file.open(encoding="utf-8", newline="") as f:
            header, *rows = csv.reader(f)
        require(header == ["record_id", "match_tier", "street_as_printed", "witness_date_latest"]
                and rows == projections[kind], f"wrong {kind} supplement")
    print("Replay", dict(tally), "six exact projections and negative controls passed")
    return edits


def check(edits, idx):
    data, ohio = ROOT / "data", "data/sites_OH.csv"
    original = git("show", BASE + ":" + ohio)
    lines = original.splitlines(keepends=True)
    expected = []
    for line in lines:
        sid = line.split(b",", 1)[0].decode()
        if sid in edits:
            line = line.rsplit(b",", 2)[0] + ("," + ",".join(edits[sid]) + "\n").encode()
        expected.append(line)
    expected = b"".join(expected)
    require(git("diff", "--name-only", "-z", BASE, "--", "data") == ohio.encode() + b"\0"
            and not git("ls-files", "--others", "--exclude-standard", "--", "data"), "unrelated data change")
    actual = (ROOT / ohio).read_bytes()
    def compare(content):
        require(content == expected, "unexpected Ohio delta")

    compare(actual)
    # Each proposed change must be observable independently of the other five.
    for sid in edits:
        key = (sid + ",").encode()
        old = next(line for line in lines if line.startswith(key))
        new = next(line for line in actual.splitlines(keepends=True) if line.startswith(key))
        try:
            compare(actual.replace(new, old, 1))
        except SystemExit:
            continue
        raise SystemExit(f"missed omission of {sid}")
    require(len(original.splitlines()) == len(actual.splitlines()) and
            sum(a != b for a, b in zip(original.splitlines(), actual.splitlines())) == len(edits),
            "lost or unchanged pair")
    before = {k: (s["last_activity_date"], s["last_activity_source"]) for k, s in idx.sites.items()}
    require(len(before) == 7196 and all(before[s] == ("", "") for s in ("SITE-001416", "SITE-001725")),
            "site count or previous withdrawals")
    for args, target in (((dl.INSPECTION, dl.ITA), before), ((), before | edits)):
        best, _, _, files, streets = dl.derive(data, *args)
        pairs = {s: (best[s][0].isoformat(), best[s][1]) if s in best else ("", "") for s in streets}
        require(len(files) == 50 and pairs == target, "historical or current derivation drift")
    print("PASS 7,196 pairs, six updates, 7,190 unchanged, zero removals or unrelated data changes")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--store", type=Path, required=True)
    args = ap.parse_args()
    index = gate.Index.load(BASE)
    check(replay(args.store, index), index)
