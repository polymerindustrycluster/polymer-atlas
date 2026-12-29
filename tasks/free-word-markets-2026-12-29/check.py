#!/usr/bin/env python3
"""Check the moved market words at HEAD.

  check.py --base REF

It builds data/ from the base byte for byte, and reads the finished tables against the words stated here."""
import json, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path[:0] = [str(HERE), str(ROOT / "scripts")]
import batch_check as C  # noqa: E402
import build as B  # noqa: E402
require = C.require
BASELINE = "scripts/validate_debt_baseline.json"
RIGHT = {  # stated here again, not read from the builder: company: (markets before, markets after, the words in the note)
    "ORG-001478": ("sports and commercial flooring", "other_specified_in_notes", "sports and commercial flooring"),
    "ORG-001481": ("infrastructure and roofing manufacturers", "other_specified_in_notes", "infrastructure and roofing manufacturers"),
    "ORG-001485": ("automotive/EV;electronics;medical_device", "medical_device;other_specified_in_notes", "automotive/EV; electronics"),
    "ORG-001486": ("automotive_unspecified;motorcycle", "automotive_unspecified;other_specified_in_notes", "motorcycle"),
    "ORG-001487": ("automotive (Honda, Toyota, Subaru)", "other_specified_in_notes", "automotive (Honda, Toyota, Subaru)"),
    "ORG-001489": ("plastics;coatings;inks;automotive_unspecified;cosmetics_personal_care", "automotive_unspecified;cosmetics_personal_care;other_specified_in_notes", "plastics; coatings; inks"),
}


def facts(base, head, listed):
    """What the batch may and may not change, read from the finished tables."""
    diff = C.changed(base, head, "organizations")
    require(diff.keys() == RIGHT.keys(), f"not the companies of this batch: {sorted(diff.keys() ^ RIGHT.keys())}")
    for kid, (was, r, columns) in diff.items():
        before, after, words = RIGHT[kid]
        require(columns == {"markets_served", "notes"} and (was["markets_served"], r["markets_served"]) == (before, after), kid + ": not the markets stated")
        require(r["notes"] == f"{was['notes']} | 2026-12-29: Markets served as written, not on the list of terms: {words}.", kid + ": the note does not hold the words")
    for stem in ("organizations", "sites"):
        for kid, (_, r) in C.records(head, stem).items():
            require(all(v.strip() in listed for v in r["markets_served"].split(";") if v.strip()), kid + ": a market is not on the list")
    C.untouched(base, head, {"organizations_OH.csv", "organizations_NJ.csv", "value_basis.csv"})
    rest = lambda data: [r for r in C.rows(data / "value_basis.csv") if not (r["record_id"] in RIGHT and r["field"] == "markets_served")]
    require(rest(base) == rest(head), "value_basis.csv: a row of another value changed")
    mine = sorted(tuple(r.values()) for r in C.rows(head / "value_basis.csv") if r["record_id"] in RIGHT and r["field"] == "markets_served")
    require(mine == sorted(("organizations", kid, "markets_served", v, "not_yet_checked", "", "") for kid, (_, after, _) in RIGHT.items() for v in after.split(";")), "value_basis.csv: not one row for each market")


def baseline(was, now):
    """Only the list of known faults of V-49 is emptied, and one sentence is added to the record of changes."""
    was, now = json.loads(was), json.loads(now)
    require(next(iter(d for d in was.values() if isinstance(d, dict)))["V-49"] == sorted(RIGHT), "V-49 did not hold these companies")
    for d in was.values():
        if isinstance(d, dict):
            d["V-49"] = []
    require(now.pop("amended").startswith(was.pop("amended") + " 2026-12-29: V-49 ") and was == now, "the baseline changed in another place")


def main():
    a = C.argparse.ArgumentParser(description=__doc__, formatter_class=C.argparse.RawDescriptionHelpFormatter)
    a.add_argument("--base", required=True, help="the commit on main before the batch")
    a = a.parse_args()
    listed = B.terms()
    with C.commits(a.base, frozen=("docs/schema/",), changes=(BASELINE,)) as (base, head, built, _):
        facts(base, head, listed)
        old, new = (C.git("show", f"{ref}:{BASELINE}").decode() for ref in (a.base, "HEAD"))
        baseline(old, new)
        C.rebuilt(head, built, lambda: B.apply(built, listed))

        P = C.Planted()
        spoil = lambda why, name, change: P.refuse(why, lambda: C.damaged(head, name, change, lambda: facts(base, head, listed)))
        held = C.records(base, "organizations")
        for kid, (before, after, _) in RIGHT.items():
            shard = held[kid][0]
            spoil("not the companies of this batch", shard, lambda r: held[kid][1] if r["org_id"] == kid else r)
            for wrong in (before, "", "automotive_oem", after + ";packaging_consumer"):
                spoil("not the markets stated", shard, C.put("org_id", kid, markets_served=wrong))
            spoil("not the markets stated", shard, C.put("org_id", kid, website="https://example.com"))
            spoil("does not hold the words", shard, C.put("org_id", kid, notes=held[kid][1]["notes"] + " | Markets."))
            spoil("not one row for each market", "value_basis.csv", lambda r: None if (r["record_id"], r["value"]) == (kid, B.OTHER) else r)
        spoil("a market is not on the list", "sites_OH.csv", C.put("site_id", "SITE-000102", markets_served="tires"))
        spoil("the batch does not touch", "sites_OH.csv", C.put("site_id", "SITE-000102", notes=""))
        spoil("added, lost or moved", held["ORG-000005"][0], C.drop("org_id", "ORG-000005"))
        spoil("a row of another value changed", "value_basis.csv", C.drop("record_id", "ORG-001484"))
        P.refuse("changed in another place", lambda: baseline(old, new.replace('"V-50": []', '"V-50": ["ORG-000005"]')))
        P.refuse("changed in another place", lambda: baseline(old, new.replace('   "SITE-004528"', '   "SITE-004529"', 1)))
    print(f"PASS 9 market words of {len(RIGHT)} companies moved to their notes; data/ rebuilt byte for byte; {P.done()} planted errors refused")


if __name__ == "__main__":
    main()
