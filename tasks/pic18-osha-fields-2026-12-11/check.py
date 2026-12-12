"""Read the sealed OSHA records, bind the reviewed filings and verify the blank-only delta."""
import argparse
from collections import Counter, defaultdict
import csv
from datetime import date, datetime
import hashlib
import io
from pathlib import Path
import re
import runpy
import zipfile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
BASE = "be5ec66ed84e46845e1f215d998f655df618e650"
DAY, CUTOFF = "2026-12-11", "2016-12-11"
prior = runpy.run_path(str(HERE.parent / "pic18-filing-bands-2026-12-11/check.py"))
gate, M, SITES, EVIDENCE, git, parse, require, csv_bytes, compare = (
    prior[k] for k in ("gate", "M", "SITES", "EVIDENCE", "git", "parse", "require", "csv_bytes", "compare")
)
from atlas import reserved_ids
from matching import buildings, route_street_key, same_street, street_key, units

# Site, field, original ID, as-of date, value. Inspection activities use their own ID namespace.
REVIEW = {
    "SITE-000448": ("zip", "2952201", "2025-12-31", "44266"),
    "SITE-001419": ("naics_primary", "2920026", "2025-12-31", "326199"),
    "SITE-001428": ("zip", "3238954", "2025-12-31", "44601"),
    "SITE-001437": ("naics_primary", "3019916", "2025-12-31", "334418"),
    "SITE-001703": ("zip", "348256025", "2025-05-20", "44321"),
    "SITE-001747": ("zip", "520658", "2018-12-31", "44270"),
    "SITE-001801": ("zip", "345250559", "2021-04-14", "44870"),
    "SITE-001847": ("naics_primary", "3062698", "2025-12-31", "332323"),
    "SITE-002897": ("naics_primary", "347953002", "2024-12-30", "325211"),
    "SITE-002904": ("naics_primary", "347031122", "2023-10-13", "326199"),
}


INSPECTIONS = {"SITE-001703", "SITE-001801", "SITE-002897", "SITE-002904"}


def frame(idx):
    pic = {k: s for k, s in idx.sites.items() if s["state"] == "OH" and s["county"] in M.PIC18
           and s["operating_status"] == "active" and s["verification_tier"] in {"A", "B", "C"}}
    gaps = [(k, f) for k in sorted(pic) for f in ("zip", "naics_primary") if not pic[k][f]]
    require(len(pic) == 879 and Counter(f for k, f in gaps) == {"zip": 78, "naics_primary": 30},
            "post-Census frame drift")
    return pic, gaps


def scan(store, idx):
    manifest = prior["hashes"]()
    require((HERE / "INPUTS.sha256").read_text().splitlines() ==
            [f"{h}  {f}" for f, h in manifest.items()], "OSHA input seal differs")
    with (store / "INDEX.csv").open(newline="", encoding="utf-8-sig") as f:
        require([r["handling"] for r in csv.DictReader(f) if r["source"] == "osha" and
                 r["snapshot"] == "2026-11-22-archive-snapshot"] == ["public"], "handling")
    pic, gaps = frame(idx)
    streets, hits = defaultdict(set), defaultdict(list)
    for sid, _ in gaps:
        if pic[sid]["street_address"]:
            streets[route_street_key(street_key(pic[sid]["street_address"]))].add(sid)
    wanted = {v[1]: "inspection" if sid in INSPECTIONS else "ita" for sid, v in REVIEW.items()}
    ids, totals, ohio = Counter(), Counter(), Counter()
    for path, digest in manifest.items():
        p = store / path
        with p.open("rb") as f:
            require(hashlib.file_digest(f, "sha256").hexdigest() == digest, f"{p.name}: checksum")
        ita = "/ita/" in path
        kind = "ita" if ita else "inspection"
        with zipfile.ZipFile(p) if p.suffix == ".zip" else p.open("rb") as src:
            for member in sorted(src.namelist()) if p.suffix == ".zip" else [""]:
                with io.TextIOWrapper(src.open(member) if member else src, encoding="utf-8-sig",
                                      errors="replace", newline="") as stream:
                    reader = csv.reader(stream)
                    fields = [x.lower() for x in next(reader)]
                    key = fields.index("id" if ita else "activity_nr")
                    state = fields.index("state" if ita else "site_state")
                    line = fields.index("street_address" if ita else "site_address")
                    for number, values in enumerate(reader, 1):
                        if not values:
                            continue
                        totals[kind] += 1
                        rid = values[key].strip().removesuffix(".00")
                        if rid in wanted:
                            ids[kind, rid] += 1
                        if values[state].strip().upper() != "OH":
                            continue
                        ohio[kind] += 1
                        street = values[line].strip()
                        for sid in streets.get(route_street_key(street_key(street)), ()):
                            require(len(values) == len(fields), f"{sid}: malformed source record")
                            r = dict(zip(fields, map(str.strip, values)))
                            year = r.get("year_filing_for", "").removesuffix(".00")
                            hits[sid].append(dict(
                                kind=kind, record=values[key].strip(), locator=f"{path}!{member}@{number}",
                                establishment=r.get("establishment_id", ""), company=r.get("company_name", ""),
                                name=r["establishment_name" if ita else "estab_name"], street=street,
                                city=r["city" if ita else "site_city"], state=values[state].strip(),
                                zip=r["zip_code" if ita else "site_zip"], naics_primary=r["naics_code"],
                                edition=r.get("naics_year", ""), sic=r.get("sic_code", ""),
                                day=year + "-12-31" if ita else r["open_date"][:10],
                                submitted=r.get("date_submitted", r.get("created_timestamp", ""))[:10],
                                reason=r.get("why_no_insp", "")))
        print("Checked", p.name, totals[kind], ohio[kind], flush=True)
    print("Original IDs by source", ids, flush=True)
    require(ohio == {"ita": 144237, "inspection": 205924}, "Ohio source yield")
    require(totals == {"ita": 3206055, "inspection": 5212415}, "national source yield")
    require(all(ids[kind, rid] == 1 for rid, kind in wanted.items()), "missing or repeated ID within family")
    return hits


HOLDS = {
    "SITE-000062": "company differs, inspection stale with no usable code",
    "SITE-000453": "44632 vs 44630",
    "SITE-001433": "44102 vs historical 44111",
    "SITE-001485": "44513 vs Census 44512",
    "SITE-002103": "Progressive name not held",
    "SITE-004018": "inspection 334419 vs later filings 334513",
    "SITE-004341": "inspection 325211 vs later 325991 at 44821 instead of 44281",
    "SITE-004436": "HB name fails strict operator match",
}


def select(s, records, idx):
    sid = s["site_id"]
    field, rid, day, value = REVIEW[sid]
    ita = sid not in INSPECTIONS
    matches = [r for r in records if r["kind"] == ("ita" if ita else "inspection") and r["record"] == rid]
    require(len(matches) == 1, f"{sid}: filing identity")
    r = matches[0]
    require(not s[field] and r["day"] == day and CUTOFF <= day <= DAY, f"{sid}: scope or date")
    require(r[field] == value and re.fullmatch(r"[1-9][0-9]{5}" if field == "naics_primary" else
            r"4[345][0-9]{3}", value), f"{sid}: wrong field value")
    if ita:
        submitted = datetime.strptime(r["submitted"].strip(), "%m/%d/%Y").date().isoformat()
        require(day <= submitted <= DAY, f"{sid}: ITA timestamp")
        require(r["establishment"].isdigit() and gate.name_key(r["company"]) in idx.org_keys(s["org_id"]),
                f"{sid}: ITA establishment or company mismatch")
    else:
        require(r["reason"] == "I" and not r["edition"], f"{sid}: unexpected inspection record")
    require(gate.name_key(r["name"]) in idx.org_keys(s["org_id"]) and not M.personal(r["name"])
            and not gate.ADDRESS_RISK.search(r["name"] + " " + r["street"]), f"{sid}: operator")
    street = s["street_address"]
    require(same_street(street, r["street"]) and units(street) == units(r["street"]) and
            buildings(street) == buildings(r["street"]) and r["state"] == "OH" and
            s["city"].casefold() == r["city"].casefold() and r["zip"] == (s["zip"] or value),
            f"{sid}: place")
    # A weaker match can flag a conflict but can never supply the value.
    for other in records:
        require(other["day"] and other["zip"].removesuffix(".00") == r["zip"], f"{sid}: ZIP conflict")
        if field == "naics_primary" and other["day"] >= day:
            require(other[field] == value, f"{sid}: competing code")
    return r


def application(s, r, eid, idx):
    sid = s["site_id"]
    field, _, day, value = REVIEW[sid]
    code = field == "naics_primary"
    ita = r["kind"] == "ita"
    if ita:
        source = f"OSHA ITA Form 300A CY{day[:4]}; ITA record id {r['record']}; filing year {day[:4]}"
    else:
        source = f"OSHA inspection {r['record']} opened {day}"
    quote = f"{r['name']}, {r['street']}, {r['city']}, OH {r['zip']}"
    stated = f"{field} {value}"
    changes = {field: value}
    if code:
        require(not s["naics_primary_source_type"] and not s["naics_confidence"], f"{sid}: existing provenance")
        require(r["edition"] == ("2012" if ita else ""), f"{sid}: code edition")
        changes.update(naics_primary_source_type="government_filing", naics_confidence="medium")
        stated += " (government_filing, medium confidence, " + ("2012 NAICS)" if ita else "edition unstated)")
    changes["notes"] = (s["notes"] + " " if s["notes"] else "") + f"{stated} from {source} ({eid})."
    ev = dict(evidence_id=eid, record_table="sites", record_id=sid, claim_type="code" if code else "address",
              claim_detail=f"{stated}; quote: {quote}", source_class="government_filing",
              source_ref=f"{source}; {r['locator']}", observed_date=day, tier_effect="supports_B",
              created_by="codex " + HERE.name, notes=f"Read {DAY}. " +
              (f"Filing naics_code {value}." if code else "Physical site ZIP only."),
              address_role="" if code else "physical")
    verdict, = gate.judge_all([dict(ev, _at=EVIDENCE)], idx, strict_as_of=date.fromisoformat(DAY))
    require(verdict["verdict"] == "PASS", f"{sid}: {verdict['reason']}")
    packet = dict(evidence_id=eid, site_id=sid, org_id=s["org_id"], field=field, value=value,
                  source=r["kind"], source_id=r["record"], establishment_id=r["establishment"],
                  as_of=day, read_date=DAY, naics_edition=r["edition"] if code else "", locator=r["locator"])
    return changes, ev, packet


def replay(hits, idx):
    pic, gaps = frame(idx)
    require(len(hits) == 36 and Counter(r["kind"] for rows in hits.values() for r in rows)
            == {"ita": 226, "inspection": 138}, "street screen yield")
    used = {e["evidence_id"] for mask in ("evidence_*.csv", "archive_links.csv") for e in gate.rows(BASE, mask)}
    used.update(reserved_ids(ROOT / "tasks")["EVD"])
    first = max(int(e.split("-")[1]) for e in used) + 1
    require(first == 483407, "evidence high-water mark")
    changes, evidence, packets, holds, claims = {}, [], [], [], []
    for sid, field in gaps:
        site = pic[sid]
        records = hits.get(sid, [])
        eid = ""
        if sid in REVIEW and REVIEW[sid][0] == field:
            r = select(site, records, idx)
            eid = f"EVD-{first + len(evidence):06d}"
            require(eid not in used and sid not in changes, f"{sid}: ID overlap")
            changes[sid], ev, packet = application(site, r, eid, idx)
            evidence.append(ev)
            packets.append(packet)
        else:
            if sid in HOLDS:
                reason = HOLDS[sid]
            elif not site["street_address"]:
                reason = "no held street"
            elif not records:
                reason = "no Ohio street key match"
            else:
                require(not any(gate.name_key(r["name"]) in idx.org_keys(site["org_id"]) for r in records),
                        f"{sid}: unreviewed operator match")
                reason = "no held operator name at street"
            holds.append(dict(site_id=sid, field=field, street_hits=len(records), reason=reason))
        claims.append(dict(table="sites", record_id=sid, field=field, verdict="corrected" if eid else "held",
                           evidence_id=eid))
    require(len(changes) == 10 and len(holds) == 98 and changes.keys() == REVIEW.keys(), "scope drift")
    original = git("show", f"{BASE}:{SITES}")
    old_ev = git("show", f"{BASE}:{EVIDENCE}")
    rows = list(parse(original))
    require(csv_bytes(rows, list(rows[0])) == original, "site shard round trip")
    updated = [dict(s, **changes.get(s["site_id"], {})) for s in rows]
    print("Fills", Counter((p["field"], pic[p["site_id"]]["verification_tier"]) for p in packets))
    print("Holds", Counter(h["reason"] for h in holds))
    return {SITES: csv_bytes(updated, list(rows[0])),
            EVIDENCE: old_ev + csv_bytes(evidence, parse(old_ev).fieldnames, with_header=False),
            "packet.csv": csv_bytes(packets, list(packets[0])),
            "holds.csv": csv_bytes(holds, list(holds[0])),
            "CLAIMS_CHECKED.csv": csv_bytes(claims, list(claims[0]))}


def controls(hits, idx, expected):
    def reject(label, fn, *args):
        try:
            fn(*args)
        except SystemExit:
            print("Rejected", label)
            return
        raise SystemExit(f"accepted planted {label}")

    for sid in ("SITE-001419", "SITE-002897"):
        site, records = idx.sites[sid], hits[sid]
        real = select(site, records, idx)
        for label, patch in (("ID/activity", dict(record="99999999")), ("date stale", dict(day="2016-12-10")),
                             ("future", dict(day="2026-12-12")), ("SIC", dict(sic="2821", naics_primary="2821")),
                             ("operator", dict(name="Other Inc.")), ("city", dict(city="Elsewhere")),
                             ("unit", dict(street=real["street"] + " Unit 7")), ("ZIP", dict(zip="44199"))):
            reject(label, select, site, [dict(r, **patch) if r is real else r for r in records], idx)
        reject("later contradiction", select, site,
               records + [dict(real, record="11111111", day="2026-01-01", naics_primary="325991")], idx)
        reject("missing source", select, site, [r for r in records if r is not real], idx)
    reject("wrong filing family", select, idx.sites["SITE-001437"],
           [dict(r, kind="inspection") for r in hits["SITE-001437"]], idx)
    site = idx.sites["SITE-001428"]
    records = hits[site["site_id"]]
    reject("conflicting ZIP", select, site, records + [dict(records[0], zip="44602")], idx)
    reject("overwrite", select, dict(site, zip="44601"), records, idx)
    reject("future ITA submission", select, site, [dict(r, submitted="1/1/2027") for r in records], idx)
    for path in expected:
        reject("dropped row " + path, compare, expected, path, b"".join(expected[path].splitlines(keepends=True)[:-1]))
    for label, path, prefix, old, new in (
        ("code", SITES, b"SITE-001419,", b"326199", b"333243"),
        ("ZIP", SITES, b"SITE-001428,", b"44601", b"44602"),
        ("activity", EVIDENCE, b"EVD-483415,", b"347953002", b"347953003"),
        ("unrelated cell", SITES, b"SITE-001419,", b"Wooster", b"Akron"),
    ):
        line = next(r for r in expected[path].splitlines(keepends=True) if r.startswith(prefix))
        reject(label, compare, expected, path, expected[path].replace(line, line.replace(old, new, 1), 1))


def check(expected):
    for path in expected:
        compare(expected, path, ((ROOT if path.startswith("data/") else HERE) / path).read_bytes())
    require(git("diff", "--name-only", BASE, "--", "data").decode().splitlines() == [EVIDENCE, SITES] and
            not git("ls-files", "--others", "--exclude-standard", "--", "data"), "other data change")
    print("PASS: 108 gaps, 10 fills and witnesses, 98 holds. Complete data delta matches.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--store", type=Path, required=True, help="read-only Atlas store root")
    index = gate.Index.load(BASE)
    records = scan(parser.parse_args().store, index)
    expected = replay(records, index)
    controls(records, index, expected)
    check(expected)
