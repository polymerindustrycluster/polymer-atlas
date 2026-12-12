"""Offline, read-only Census replay at the pass commit. Run from the repo root."""
if not __debug__:
    raise SystemExit("Run without -O")

import csv
import re
import runpy
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
BASE = "a9446b47b783715df325028f59943ba0da64a0f6"
DEC = HERE.parent / "pic18-census-zip-2026-12-11"
prior = runpy.run_path(str(DEC / "check.py"))
git, sha, require, parse, unique, csv_bytes, rows, checked_batch, OLD, OH, PIC18 = (
    prior[k] for k in "git sha require parse unique csv_bytes rows checked_batch OLD OH PIC18".split())
from matching import buildings, same_street, units

FIELDS = ("latitude", "longitude", "geocode_precision")
SEAL = "714ab2e98dd05ab25a234ca6d49971d10ef7f0e0e87e6f3732181702a7e33ffe"


def sealed(data, digest, name):
    require(sha(data) == digest, f"input drift {name}")


def verify_inputs():
    manifest = (HERE / "INPUTS.sha256").read_bytes()
    require(sha(manifest) == SEAL, "changed manifest")
    for line in manifest.decode().splitlines():
        digest, name = line.split("  ")
        sealed((ROOT / name).read_bytes(), digest, name)


def history(batches, count):
    pairs = {}
    for source, reply in batches:
        queries = unique(rows(source), lambda r: r[0], source)
        answers = unique(rows(reply), lambda r: r[0], reply)
        require(queries.keys() == answers.keys() and not pairs.keys() & queries.keys(), "prior coverage")
        for i, q in queries.items():
            r = answers[i]
            require(len(q) == 5 and r[1] == ", ".join(q[1:]) and (
                len(r) == 3 and r[2] in ("Tie", "No_Match") or
                len(r) == 12 and r[2] == "Match" and r[3] in ("Exact", "Non_Exact")), f"prior {i}")
            pairs[i] = q, r
    require(len(pairs) == count, "prior count")
    return pairs


def point(s, r, counties):
    if r[2:4] != ["Match", "Exact"]:
        return None
    street, city, state, zipcode = r[4].rsplit(", ", 3)
    lon, lat = r[5].split(",")
    held = s["street_address"]
    if (r[0] == s["site_id"] and state == s["state"] == "OH" and r[8] == "39"
            and counties.get(r[9]) == s["county"] and city.casefold() == s["city"].casefold()
            and re.fullmatch(r"4[345][0-9]{3}", zipcode) and zipcode == s["zip"]
            and re.match(r"^[0-9]+ ", held) and re.match(r"^[0-9]+ ", street)
            and held.split()[0] == street.split()[0] and not re.search("[,#]", held)
            and same_street(held, street) and units(held) == units(street)
            and buildings(held) == buildings(street)
            and re.fullmatch(r"-[0-9]+[.][0-9]+", lon) and re.fullmatch(r"[0-9]+[.][0-9]+", lat)
            and -84 < float(lon) < -80 and 39.8 < float(lat) < 42.4):
        return lat, lon, "address_interpolated"
    return None


def fill(site, triple):
    require(not any(site[k] for k in FIELDS), "populated coordinate")
    site.update(zip(FIELDS, triple, strict=True))


def replay():
    verify_inputs()
    original = git("show", f"{BASE}:{OH}")
    sites = unique(parse(original), lambda s: s["site_id"], OH)
    frame = {i: s for i, s in sorted(sites.items()) if s["state"] == "OH" and s["county"] in PIC18
             and s["operating_status"] == "active" and s["verification_tier"] in {"A", "B", "C"}}
    require(all(len({bool(s[k]) for k in FIELDS}) == 1 for s in frame.values()), "partial triple")
    addresses = {i: [i, s["street_address"], s["city"], "OH", s["zip"]]
                 for i, s in frame.items() if s["street_address"].strip()}
    missing = [i for i in addresses if not sites[i]["latitude"]]
    require((len(sites), len(frame), len(addresses), len(missing), sum(not s["latitude"]
             for s in frame.values())) == (2010, 879, 728, 76, 116), "base frame")
    require(not prior["CONFLICTS"].keys() & set(missing), "prior conflict")
    # Address cross-checks only. Neither filing supplies coordinates.
    proofs = {"EVD-483018": "SITE-002110", "EVD-399563": "SITE-001522"}
    evidence = unique((r for r in parse((ROOT / "data/evidence_sites_OH.csv").read_bytes())
                       if r["evidence_id"] in proofs), lambda r: r["evidence_id"], "address")
    for key, i in proofs.items():
        r, s = evidence[key], sites[i]
        address = f"{s['street_address']}, {s['city']}, OH {s['zip']}"
        require(r["record_id"] == i and r["record_table"] == "sites" and r["claim_type"] == "address"
                and r["claim_detail"].endswith(address), f"address cross-check {i}")
    counties = {r["COUNTYFP"]: r["COUNTYNAME"].removesuffix(" County")
                for r in csv.DictReader((OLD / "counties.txt").read_text().splitlines(), delimiter="|")
                if r["STATE"] == "OH" and r["STATEFP"] == "39"}
    require(len(counties) == 88, "county lookup")
    nov = history([(OLD / f"input_{j}.csv", OLD / f"response_{j}.csv") for j in range(6)], 5631)
    dec = history([(DEC / f"{b}-input.csv", DEC / f"{b}-raw.csv") for b in ("pilot", "others")], 24)
    results, new = {}, []
    for i in missing:
        q = addresses[i]
        hits = [(name, book[i]) for name, book in (("Nov16", nov), ("Dec11", dec)) if i in book
                and book[i][0][:4] == q[:4] and book[i][0][4] in ("", q[4])]
        require(len(hits) <= 1, f"ambiguous history {i}")
        if hits:
            batch, (query, reply) = hits[0]
            if query == q or reply[2:4] == ["Match", "Exact"]:
                results[i] = batch, reply
                continue
        new.append(i)
    require(len(new) == 44 and all(addresses[i][4] for i in new), "new frame")
    known = [i for i, q in addresses.items() if i in nov and i not in dec and nov[i][0] == q
             and sites[i]["latitude"] and point(sites[i], nov[i][1], counties)
             == tuple(sites[i][k] for k in FIELDS)]
    controls = known[:3]
    require(controls == ["SITE-000028", "SITE-000031", "SITE-000034"], "control frame")
    for batch, ids in (("pilot", controls + new[:3]), ("rest", new[3:])):
        require(rows(HERE / f"{batch}-input.csv") == [addresses[i] for i in ids], f"{batch} input")
        replies = checked_batch(ids, addresses, rows(HERE / f"{batch}-raw.csv"))
        if batch == "pilot":
            require(all(replies[i][4:10] == nov[i][1][4:10] for i in controls), "known answers")
            require([i for i in ids if point(sites[i], replies[i], counties)]
                    == controls + ["SITE-000059"], "pilot stop")
        results.update({i: (batch, replies[i]) for i in ids if i not in controls})
    require(results.keys() == set(missing), "response coverage")
    claims, gains, refused = [], [], []
    for i in missing:
        batch, r = results[i]
        triple = point(sites[i], r, counties)
        if triple:
            fill(sites[i], triple)
            gains.append(i)
        elif r[2:4] == ["Match", "Exact"]:
            refused.append(i)
        claims.append(dict(table="sites", record_id=i, field=",".join(FIELDS),
                           verdict="corrected" if triple else "held", evidence_id="", batch=batch,
                           result="/".join(r[2:4]), tier=sites[i]["verification_tier"],
                           fips="".join(r[8:10]) if triple else "", latitude=sites[i]["latitude"],
                           longitude=sites[i]["longitude"]))
    require(refused == ["SITE-000037", "SITE-000093", "SITE-000603", "SITE-001109"], "street holds")
    require([i for i in gains if i not in new] == ["SITE-002110"] and not dec["SITE-002110"][0][4],
            "ZIP-blind reuse")
    require(Counter(sites[i]["verification_tier"] for i in gains) == dict(A=5, B=5, C=12), "tier yield")
    print("Eligible", len(gains), "of", len(missing), "by route", Counter(results[i][0] for i in gains))
    return csv_bytes(sites.values(), list(next(iter(sites.values())))), csv_bytes(claims, list(claims[0])), (
        addresses, sites, results, counties)


def compare(actual, expected):
    require(actual == expected, "coordinate or disposition delta")


def defects(oh, claims, context):
    addresses, sites, results, counties = context
    i = "SITE-000059"
    r = results[i][1]
    replies = rows(HERE / "pilot-raw.csv")
    ids = [q[0] for q in rows(HERE / "pilot-input.csv")]

    def reject(fn, *args):
        try:
            fn(*args)
        except SystemExit:
            return
        raise SystemExit(f"missed defect in {fn.__name__}")

    for bad in (replies[1:], replies + replies[:1], [[r[0], "wrong echo", *r[2:]]] +
                [a for a in replies if a[0] != i]):
        reject(checked_batch, ids, addresses, bad)
    reject(history, [(HERE / "pilot-input.csv", HERE / "pilot-raw.csv")], len(ids) + 1)
    extract = (HERE / "rest-raw.csv").read_bytes()
    reject(sealed, extract[:-1], sha(extract), "edited reply")
    reject(fill, sites[ids[0]].copy(), point(sites[i], r, counties))
    for n, bad in [(0, ids[0]), (3, "Non_Exact"), (8, "42"), (9, "035"),
                   (4, "4701 HUDSON DR, STOW, OH, 44224"), (4, "4700 HUDSON DR, AKRON, OH, 44224"),
                   (4, "4700 W HUDSON DR, STOW, OH, 44224"), (5, "41.1,-81.4"),
                   (5, "-81.4,NaN"), (5, "-81.4,41x"), (5, "-79.0,41.1")]:
        require(not point(sites[i], r[:n] + [bad] + r[n+1:], counties), f"accepted {bad}")
    require(not point(dict(sites[i], street_address="4700 Hudson Dr Ste 3"), r, counties), "suite drop")
    j = "SITE-002110"
    require(not point(dict(sites[j], zip="44708"), results[j][1], counties), "ZIP-blind mismatch")
    for old, new in [(r[5].split(",")[1], "41.2"), (r[5].split(",")[0] + ",address_interpolated", r[5].split(",")[0] + ",parcel"),
                     ("4366 Hamann Parkway", "4300 Hamann Parkway")]:
        reject(compare, oh.replace(old.encode(), new.encode(), 1), oh)
    reject(compare, claims.replace(b"held", b"corrected", 1), claims)
    print("Rejected input, match, axis, overwrite, point, label, sibling and disposition defects")


def main():
    require(not git("status", "--porcelain", "-z"), "dirty checkout")
    require(git("merge-base", BASE, "HEAD").decode().strip() == BASE, "wrong ancestry")
    packet = {"README.md", "check.py", "INPUTS.sha256", "CLAIMS_CHECKED.csv", "AUDIT.md",
              "pilot-input.csv", "pilot-raw.csv", "rest-input.csv", "rest-raw.csv"}
    queue = "tasks/QUEUE.md"
    expected = {OH, queue} | {str(HERE.relative_to(ROOT) / name) for name in packet}
    changed = git("diff", "--no-renames", "--name-only", "-z", BASE, "HEAD").decode().split("\0")[:-1]
    require(set(changed) == expected, "changed file set")
    for path in changed:
        require(git("ls-tree", "HEAD", "--", path).startswith(b"100644 blob ") and
                git("show", f"HEAD:{path}") == (ROOT / path).read_bytes(), f"blob mismatch {path}")
    lines = git("show", f"HEAD:{queue}").splitlines(keepends=True)
    own = [line for line in lines if b"claimed:atlas-1211-geo2 " in line]
    require(len(own) == 1 and b"".join(r for r in lines if r not in own) == git("show", f"{BASE}:{queue}"),
            "other queue edits")
    oh, claims, context = replay()
    compare((ROOT / OH).read_bytes(), oh)
    compare((HERE / "CLAIMS_CHECKED.csv").read_bytes(), claims)
    defects(oh, claims, context)
    print("PASS 76 candidate sites, 3 known answers, 22 blank triples filled, 54 held")


if __name__ == "__main__":
    main()
