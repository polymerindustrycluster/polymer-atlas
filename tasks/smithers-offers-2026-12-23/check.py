#!/usr/bin/env python3
"""Rebuild the Smithers offers and the Standards Testing correction from the saved pages and compare every data byte. --apply writes."""
import argparse
import csv
import hashlib
import html
import io
import re
import subprocess
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
RAW = "raw/lab-finder/2026-12-23-smithers/"
READ, BY = "2026-12-23", "claude-code " + HERE.name
SMITHERS = "https://www.smithers.com/"
URLS = {
    "2": "industries/materials/polymer/polymer-chemical-characterization",
    "5": "industries/materials/polymer/physical-testing/material-properties-testing",
    "6": "industries/materials/polymer/physical-testing/thermal-analysis",
    "7": "services/testing/standard/astm",
    "8": "services/testing/standard/iso",
    "9": "industries/materials/rubber",
}
NAMED_NOTE = "Smithers names rubber labs in Akron and in Shawbury UK. The page does not say which lab runs this test."
LIST_NOTE = "Listed on a company-wide standards page that also covers packaging. The page does not say which lab runs this test."
NAMED = {
    "2": {"GPC Testing - Polymer Molecular Weight Characterization": "Gel permeation chromatography",
          "Extractables and Leachables": "Extractables testing"},
    "5": {"Hardness Properties": "Hardness", "Polymer Density Testing": "Density"},
    "6": {"Differential Scanning Calorimetry (DSC) Analysis": "Differential scanning calorimetry",
          "Thermogravimetric Analysis (TGA)": "Thermal gravimetric analysis",
          "DMA Testing - Dynamic Mechanical Analysis": "Dynamic mechanical analysis"},
}
# The page pairs the ISO 48 hardness standard with a tensile method here. The D1415 listing supplies ISO 48.
MISLABELLED = ("ASTM D412 / ISO 48", "ISO 48")
SALE = "October 2, 2023 Smithers acquires (STL) Indoor Tire and Wheel Testing business."
KEPT = "STL will continue to own and operate its Fabricated Machine Division and Texas operations."
ADDRESS = "Tire & Wheel Testing Smithers 1845 Harsh Avenue S.E. Massillon, OH 44646"
PRESS = "https://www.tyrepress.com/2023/10/smithers-acquires-stl-indoor-testing-capabilities/"
ORG_NOTE = (f". Checked {READ}: the company's home page says it sold its indoor tire and wheel testing business to Smithers (ORG-000047) on "
            "2023-10-02. Tyrepress (2023-10-04) says it kept its machine division and Texas operations. The company stays active.")
SITE_NOTE = (f" Checked {READ}: the company's home page lists Smithers (ORG-000047) tire and wheel testing at this address beside its own "
             "machinery business. Owner ruling the same day: this site is the machine builder, not a testing lab.")
OFFERS, ORGS, SITES = "data/lab_test_offerings.csv", "data/organizations_OH.csv", "data/sites_OH.csv"


def require(ok, label):
    if not ok:
        raise ValueError(label)


def words(fragment):
    return " ".join(html.unescape(re.sub(r"<[^>]*>", " ", fragment)).split())


def links(page):
    return {words(a) for a in re.findall(r"<a\b[^>]*>(.*?)</a>", page, re.S)}


def code_key(code):
    return re.sub(r"\W", "", code).upper()


def show(ref, path):
    return subprocess.check_output(["git", "show", f"{ref}:{path}"], cwd=ROOT).decode()


def table(text):
    return list(csv.DictReader(io.StringIO(text, newline="")))


def render(text, rows, header=True):
    out = io.StringIO(newline="")
    writer = csv.DictWriter(out, list(rows[0]), lineterminator="\r\n" if "\r\n" in text else "\n")
    if header:
        writer.writeheader()
    writer.writerows(rows)
    return out.getvalue()


def services(pages, methods):
    """(page, listing, method, note) for each service whose method the Atlas holds, and the listings left out."""
    by_code = {code_key(m["standard_code"]): m for m in methods if m["standard_code"]}
    by_name = {m["name"]: m for m in methods if not m["standard_code"]}
    found, held = [], []
    for listing in sorted(x for x in links(pages["7"]) if re.match(r"ASTM [A-Z]\d", x)):
        for code in map(str.strip, listing.split("/")):
            method = by_code.get(code_key(code))
            if (listing, code) == MISLABELLED:
                held.append((code, listing, "The page pairs ISO 48 with a tensile method"))
            elif method:
                found.append(("7", listing, method, LIST_NOTE))
            else:
                held.append((code, listing, "No held method. It needs a sourced name first"))
    for page, wanted in NAMED.items():
        for listing, name in wanted.items():
            require(listing in links(pages[page]), "missing service: " + listing)
            found.append((page, listing, by_name[name], NAMED_NOTE))
    held += [(x, x, "No held method. It needs a sourced name first" if x == "ISO 21396"  # tire and road wear particles in soil
              else "Medical device or management system standard, not a polymer test")
             for x in sorted(links(pages["8"])) if re.match(r"ISO \d", x)]
    return found, held


def offers(found, first, columns):
    rows = []
    for n, (page, _, method, note) in enumerate(found, first):
        rows.append(dict.fromkeys(columns, "") | dict(
            offering_id=f"LTO-{n:06d}", method_id=method["method_id"], host_org_id="ORG-000047", restrictions=note,
            access_mode="not_stated", source_ref=SMITHERS + URLS[page], observed_date=READ, created_by=BY))
    require(len({r["method_id"] for r in rows}) == len(rows), "one method offered twice")
    return rows


def corrected(rows, key, record, **changes):
    """Edit one record in place. Each change is (expected start, replacement), or ("", text to append)."""
    target, = (r for r in rows if r[key] == record)
    for column, (old, new) in changes.items():
        require(target[column].startswith(old) if old else target[column], f"{record} {column} changed on the base")
        target[column] = new if old else target[column] + new


def expected(pages, base):
    """The three data files after the change."""
    home, press = words(pages["stl-home"]), words(pages["tyrepress"])
    require(SALE in home and ADDRESS in home, "Standards Testing home page")
    require(KEPT in press and "4th October 2023" in press, "Tyrepress report")
    require(all(place in words(pages["9"]) for place in ("Akron", "Shawbury")), "Smithers rubber labs")
    text = {p: show(base, p) for p in (OFFERS, ORGS, SITES)}
    rows = {p: table(t) for p, t in text.items()}
    require(all(render(text[p], rows[p]) == text[p] for p in text), "a base table does not round-trip")
    found, held = services(pages, table(show(base, "data/test_methods.csv")))
    first = max(int(r["offering_id"][4:]) for r in rows[OFFERS]) + 1
    added = offers(found, first, list(rows[OFFERS][0]))
    corrected(rows[ORGS], "org_id", "ORG-001749",
              description_1line=("Own website (opened): founded 1971", "Builds tire and wheel test machines in Massillon, Ohio. "
                                 "Sold its indoor tire and wheel testing business to Smithers in 2023"),
              sources=("", "; " + PRESS), notes=("", ORG_NOTE))
    corrected(rows[SITES], "site_id", "SITE-001825", notes=("", SITE_NOTE),
              site_type=("hq_only", "hq_and_plant"), naics_primary=("541380", "334519"))
    after = {OFFERS: text[OFFERS] + render(text[OFFERS], added, header=False),
             ORGS: render(text[ORGS], rows[ORGS]), SITES: render(text[SITES], rows[SITES])}
    return after, added, held


def read_pages(store):
    pages, manifest = {}, ""
    for name in (*URLS, "stl-home", "tyrepress"):
        raw = (store / RAW / f"{name}.html").read_bytes()
        manifest += f"{hashlib.sha256(raw).hexdigest()}  {RAW}{name}.html\n"
        pages[name] = raw.decode("utf-8", "replace")
    return pages, manifest


def held_csv(held):
    out = io.StringIO(newline="")
    csv.writer(out, lineterminator="\n").writerows([("code", "listed_as", "reason"), *held])
    return out.getvalue()


def plants(pages, base, after, added):
    """Altered pages must change or stop the rebuild."""
    cases = (
        ("a service removed from its page", "5", "Hardness Properties", "Other Properties"),
        ("the sale notice removed", "stl-home", "Indoor Tire", "Outdoor Tire"),
        ("the retained business removed", "tyrepress", "Fabricated Machine Division", "nothing"),
        ("a standard removed from the list", "7", "ASTM D1415", "ASTM D9999"),
    )
    for label, page, old, new in cases:
        altered = pages[page].replace(old, new)
        require(altered != pages[page], "plant did not take: " + label)
        try:
            rebuilt = expected(pages | {page: altered}, base)[0]
        except ValueError:
            continue
        require(rebuilt != after, label + " passed")
    require(not any(r["site_id"] or r["request_url"] for r in added), "a site or request link the pages do not state")
    return len(cases)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--base", required=True, help="commit before this change")
    ap.add_argument("--store", required=True, type=Path)
    ap.add_argument("--apply", action="store_true")
    a = ap.parse_args()
    pages, manifest = read_pages(a.store)
    after, added, held = expected(pages, a.base)
    caught = plants(pages, a.base, after, added)
    files = {ROOT / p: t for p, t in after.items()} | {HERE / "INPUTS.sha256": manifest, HERE / "HELD.csv": held_csv(held)}
    if a.apply:
        for path in after:
            require((ROOT / path).read_bytes() == show(a.base, path).encode(), path + " is not at the base")
        for path, text in files.items():
            path.write_bytes(text.encode())
    for path, text in files.items():
        require(path.read_bytes() == text.encode(), f"{path.name} differs from the rebuild")
    print(f"PASS {len(added)} offers, {len(held)} listings held, 2 records corrected, {len(pages)} pages hashed, {caught} altered pages refused")


if __name__ == "__main__":
    main()
