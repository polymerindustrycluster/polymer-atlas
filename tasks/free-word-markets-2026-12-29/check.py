#!/usr/bin/env python3
"""Check the moved market words at HEAD.

  check.py --base REF

It builds data/ from the base byte for byte, and reads the finished tables against the words stated here."""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path[:0] = [str(HERE), str(ROOT / "scripts")]
import batch_check as C  # noqa: E402
import build as B  # noqa: E402
require = C.require
BASELINE = "scripts/validate_debt_baseline.json"
END = 'owner-approved)."'  # how the record of changes ended before
ADDED = ' 2026-12-29: V-49 shrunk by its last 6 (free market words moved to the notes, tasks/free-word-markets-2026-12-29/)."'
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
        require(columns <= {"markets_served", "notes"}, kid + ": another column changed")
        require((was["markets_served"], r["markets_served"]) == (before, after), kid + ": not the markets stated")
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
    """V-49 is emptied and one sentence is added to the record of changes. The rest is the base's text, letter for letter."""
    full = '"V-49": [\n' + ",\n".join(f'   "{kid}"' for kid in sorted(RIGHT)) + "\n  ]"
    require(was.count(full) == was.count('"V-49": ') == was.count(END) == 1, "V-49 did not hold these companies once")
    require(now == was.replace(full, '"V-49": []').replace(END, END[:-1] + ADDED), "the baseline is not the base's with V-49 emptied")


def pinned(was, now, data, folder, root=ROOT):
    """Everything read comes from one commit, even if HEAD moves: data/ is that commit's, and it changes no other script or list of terms."""
    require(C.files(C.tree(now, folder, root)) == C.files(data), "HEAD moved while this check ran")
    differs = C.git("diff", "--name-only", "--no-renames", was, now, "--", "scripts/", "docs/schema/", root=root).decode().split()
    require(differs == [BASELINE], f"HEAD moved to a commit that changes {differs}")


def same_data(now, root):
    """A commit like now, data/ and all, but for one line in a script. It is made in a copy of the repository."""
    C.git("clone", "--quiet", "--shared", "--no-checkout", str(ROOT), str(root))
    git = lambda *args, **kw: C.git("-c", "user.name=check", "-c", "user.email=check@example.com", *args, root=root, **kw).decode().strip()
    git("read-tree", now)
    blob = git("hash-object", "-w", "--stdin", input=C.git("show", now + ":scripts/validate.py") + b"# moved\n")
    git("update-index", "--cacheinfo", f"100644,{blob},scripts/validate.py")
    return git("commit-tree", git("write-tree"), "-p", now, "-m", "Another script changed")


def main():
    a = C.argparse.ArgumentParser(description=__doc__, formatter_class=C.argparse.RawDescriptionHelpFormatter)
    a.add_argument("--base", required=True, help="the commit on main before the batch")
    a = a.parse_args()
    listed = B.terms()
    was, now = (C.git("rev-parse", "--verify", ref + "^{commit}").decode().strip() for ref in (a.base, "HEAD"))
    with C.commits(was, frozen=("docs/schema/",), changes=(BASELINE,)) as (base, head, built, scratch):
        pinned(was, now, head, scratch / "head")
        facts(base, head, listed)
        old, new = (C.git("show", f"{ref}:{BASELINE}").decode() for ref in (was, now))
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
            spoil("another column changed", shard, C.put("org_id", kid, website="https://example.com"))
            spoil("does not hold the words", shard, C.put("org_id", kid, notes=held[kid][1]["notes"] + " | Markets."))
            spoil("not one row for each market", "value_basis.csv", lambda r: None if (r["record_id"], r["value"]) == (kid, B.OTHER) else r)
        spoil("a market is not on the list", "sites_OH.csv", C.put("site_id", "SITE-000102", markets_served="tires"))
        spoil("the batch does not touch", "sites_OH.csv", C.put("site_id", "SITE-000102", notes=""))
        spoil("added, lost or moved", held["ORG-000005"][0], C.drop("org_id", "ORG-000005"))
        spoil("a row of another value changed", "value_basis.csv", C.drop("record_id", "ORG-001484"))
        P.refuse("HEAD moved while", lambda: pinned(was, was, head, scratch / "moved"))
        clone = scratch / "clone"
        moved = same_data(now, clone)
        P.refuse("changes ['scripts/validate.py', 'scripts/validate_debt_baseline.json']", lambda: pinned(was, moved, head, scratch / "script", clone))
        for wrong in (old, new.replace('"V-50": []', '"V-50": ["ORG-000005"]'), new.replace('   "SITE-004528"', '   "SITE-004529"', 1),
                      new.replace('"V-49": []', '"V-49": ["ORG-001478"],\n  "V-49": []')):  # JSON keeps the last of two keys and says nothing
            P.refuse("not the base's with V-49 emptied", lambda: baseline(old, wrong))
    print(f"PASS 9 market words of {len(RIGHT)} companies moved to their notes; data/ rebuilt byte for byte; {P.done()} planted errors refused")


if __name__ == "__main__":
    main()
