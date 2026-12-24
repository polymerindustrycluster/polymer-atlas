#!/usr/bin/env python3
"""Fill blank county, ZIP and coordinates from saved Census geocoder answers. Compares the data by default; --write writes it."""
import argparse
import csv
import io
import subprocess
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
FIPS = HERE.parent / "census-geocode-2026-11-16/counties.txt"


def require(ok, label):
    if not ok:
        raise SystemExit("FAIL " + label)


def git(*args):
    return subprocess.run(["git", *args], cwd=ROOT, check=True, capture_output=True).stdout


def answers(rows):
    """{site: answer} for the unique, exact matches only."""
    require(len({r[0] for r in rows}) == len(rows), "a site has two answers")
    return {r[0]: r for r in rows if r[2:4] == ["Match", "Exact"]}


def county_names():
    """FIPS -> the Atlas's usual spelling: 'Walton', 'Calcasieu Parish', 'Hopewell (City)'."""
    out = {}
    for line in FIPS.read_text(encoding="utf-8").splitlines()[1:]:
        _, state, county, _, name, *_ = line.split("|")
        out[state + county] = name.removesuffix(" County") if name.endswith(" County") else name[:-5] + " (City)" if name.endswith(" city") else name
    return out


def fill(site, asked, answer, names):
    """The blank fields one exact answer settles. The request must still be the site's address, and the answer must sit in its state, city and ZIP."""
    require(asked == [site["site_id"], site["street_address"], site["city"], site["state"], site["zip"]], site["site_id"] + ": the address changed")
    city, state, zip5 = (x.strip() for x in answer[4].rsplit(",", 3)[1:])
    if state != site["state"] or city.casefold() != site["city"].casefold() or (site["zip"] and zip5 != site["zip"][:5]):
        return {}
    got = {}
    name = names.get(answer[8] + answer[9])
    if not site["county"] and name:
        got.update(county=name, county_source="physical_address")
    if not site["zip"]:
        got["zip"] = zip5
    if not site["latitude"] and not site["longitude"]:
        lon, lat = answer[5].split(",")
        got.update(latitude=lat, longitude=lon, geocode_precision="address_interpolated")
    return got


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--base", required=True)
    ap.add_argument("--write", action="store_true")
    a = ap.parse_args()
    asked = {r[0]: r for r in csv.reader((HERE / "request.csv").open(newline="", encoding="utf-8"))}
    rows = list(csv.reader((HERE / "response.csv").open(newline="", encoding="utf-8")))
    require({r[0] for r in rows} == set(asked), "a request has no answer")
    exact, names, count, files, used = answers(rows), county_names(), Counter(), {}, set()
    for path in git("ls-tree", "--name-only", a.base, "data/").decode().split():
        if not path.startswith("data/sites_"):
            continue
        old = git("show", f"{a.base}:{path}")
        table = list(csv.DictReader(io.StringIO(old.decode(), newline="")))
        for r in table:
            if r["site_id"] in exact and not (r["county"] and r["zip"] and r["latitude"]):
                got = fill(r, asked[r["site_id"]], exact[r["site_id"]], names)
                used |= {r["site_id"]} if got else set()
                count.update(k for k in got if k in ("county", "zip", "latitude"))
                r.update(got)
        out = io.StringIO(newline="")
        w = csv.DictWriter(out, list(table[0]), lineterminator="\r\n" if b"\r\n" in old[:4000] else "\n")
        w.writeheader()
        w.writerows(table)
        if out.getvalue().encode() != old:
            files[path] = out.getvalue().encode()
    # planted errors: a moved plant, an inexact match, another city, a value already held
    site = dict(site_id="S", street_address="1 A St", city="Akron", state="OH", zip="44311", county="", latitude="1", longitude="1")
    ans = ["S", "", "Match", "Exact", "1 A ST, AKRON, OH, 44311", "-81.5,41.0", "", "", "39", "153", "", ""]
    req = ["S", "1 A St", "Akron", "OH", "44311"]
    require(fill(site, req, ans, names) == {"county": "Summit", "county_source": "physical_address"}, "a good answer was refused")
    require(not answers([ans[:3] + ["Non_Exact"] + ans[4:]]) and not fill(site, req, ans[:4] + ["1 A ST, KENT, OH, 44311"] + ans[5:], names)
            and not fill(dict(site, county="Stark"), req, ans, names), "a planted error passed")
    try:
        fill(dict(site, street_address="2 B St"), req, ans, names)
    except SystemExit:
        pass
    else:
        raise SystemExit("FAIL a moved plant passed")
    if a.write:
        for path, new in files.items():
            (ROOT / path).write_bytes(new)
    require(set(git("diff", "--name-only", a.base, "--", "data/").decode().split()) == set(files), "other data files changed")
    require(all((ROOT / p).read_bytes() == b for p, b in files.items()), "data differs from the replay")
    print(f"PASS {len(used)} plants: {dict(count)}; {len(asked)} addresses asked, {len(exact)} exact answers, {len(files)} files, 4 planted errors refused")


if __name__ == "__main__":
    main()
