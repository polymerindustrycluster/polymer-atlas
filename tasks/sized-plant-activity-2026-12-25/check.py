#!/usr/bin/env python3
"""Rebuild the two supplements from the size evidence rows on main, and compare the dates. --write writes the supplements and effects.csv."""
import argparse
import csv
import io
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import check_evidence_binding as gate  # noqa: E402
import derive_last_activity as dl  # noqa: E402

LABELS = {"claude-code national-size-bands-2026-12-24", "claude-code company-name-sizes-2026-12-24",
          "claude-code national-inspection-sizes-2026-12-24", "claude-code rest-ohio-street-fill-2026-12-23"}
COLS = ["record_id", "match_tier", "street_as_printed", "witness_date_latest"]
FIELDS = ("last_activity_date", "last_activity_source")


def require(ok, why):
    if not ok:
        raise SystemExit("FAIL " + why)


def witness(e):
    """(family, supplement row) for one size row, from the filing's own words and date."""
    quote = e["claim_detail"].split("quote:", 1)[1].strip()
    ita = e["source_ref"].startswith("OSHA ITA Form 300A")
    require(ita or e["source_ref"].startswith("OSHA inspection "), e["evidence_id"] + ": not an OSHA filing")
    if quote.startswith("company_name:"):
        addr = quote.rsplit("; address: ", 1)[1]
    else:
        addr = gate.parse_quote(quote, gate.family_of(e["source_ref"])).get("addr", "")
    street, day = gate.street_part(addr), e["observed_date"]
    require(street, e["evidence_id"] + ": no street in the quote")
    if ita:
        require(day.endswith("-12-31") and re.search(rf"filing year {day[:4]}\b", e["source_ref"]), e["evidence_id"] + ": the date is not the filing year's end")
    else:
        require(f"opened {day}" in e["source_ref"], e["evidence_id"] + ": the date is not the opening day")
    return "ita" if ita else "inspection", dict(zip(COLS, (e["record_id"], "A", street, day[:4] if ita else day)))


def text(rows, cols):
    out = io.StringIO(newline="")
    w = csv.DictWriter(out, cols, lineterminator="\n")
    w.writeheader()
    w.writerows(rows)
    return out.getvalue().encode()


def sites(read):
    return {r["site_id"]: r for raw in read for r in csv.DictReader(io.StringIO(raw.decode(), newline=""))}


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--base", required=True)
    ap.add_argument("--write", action="store_true")
    a = ap.parse_args()
    git = lambda *x: subprocess.run(["git", *x], cwd=ROOT, check=True, capture_output=True).stdout
    names = git("ls-tree", "--name-only", a.base, "data/").decode().split()
    rows = [r for n in names if n.startswith("data/evidence_sites_") for r in csv.DictReader(io.StringIO(git("show", f"{a.base}:{n}").decode(), newline=""))
            if r["claim_type"] == "size_band" and r["created_by"] in LABELS]
    made = {"inspection": [], "ita": []}
    for e in sorted(rows, key=lambda r: r["record_id"]):
        family, row = witness(e)
        made[family].append(row)
    old = sites(git("show", f"{a.base}:{n}") for n in names if n.startswith("data/sites_"))
    now = sites(p.read_bytes() for p in sorted((ROOT / "data").glob("sites_*.csv")))
    require(old.keys() == now.keys(), "a site was added or removed")
    require(all({k: v for k, v in old[s].items() if k not in FIELDS} == {k: v for k, v in now[s].items() if k not in FIELDS} for s in old), "another column changed")
    effects = [dict(site_id=s, tier=now[s]["verification_tier"], before_date=old[s][FIELDS[0]], before_source=old[s][FIELDS[1]], after_date=now[s][FIELDS[0]],
                    after_source=now[s][FIELDS[1]]) for s in sorted(now) if any(old[s][f] != now[s][f] for f in FIELDS)]
    named = {r["record_id"] for v in made.values() for r in v}
    files = {f"supplement_{k}.csv": text(v, COLS) for k, v in made.items()}
    if effects:
        files["effects.csv"] = text(effects, list(effects[0]))
    for name, raw in files.items():
        if a.write:
            (HERE / name).write_bytes(raw)
        require((HERE / name).read_bytes() == raw, name + " differs from the rebuild")
    require(all(e["site_id"] in named and e["after_date"] > e["before_date"] for e in effects), "a date went back, or a plant outside the size rows changed")
    good = rows[0]
    for label, bad in (("not an OSHA filing", good | {"source_ref": "EPA ECHO facility filing"}), ("filing year's end", next(r for r in rows if " ITA " in r["source_ref"]) | {"observed_date": "2025-06-30"}),
                       ("opening day", next(r for r in rows if r["source_ref"].startswith("OSHA inspection")) | {"observed_date": "2026-12-01"})):
        try:
            witness(bad)
        except SystemExit as stop:
            require(label in str(stop), f"planted error refused for another reason: {stop}")
        else:
            raise SystemExit("FAIL a planted error passed: " + label)
    blank = sum(not e["before_date"] for e in effects)
    print(f"PASS {len(rows)} size rows; {len(effects)} plants change: {blank} had no date, {len(effects) - blank} had an older one; 3 planted errors refused")


if __name__ == "__main__":
    main()
