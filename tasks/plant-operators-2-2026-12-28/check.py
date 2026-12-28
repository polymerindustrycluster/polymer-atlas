#!/usr/bin/env python3
"""Check the three moved plants at HEAD.

  check.py --base REF --store DIR

Reads OSHA's files, INEOS's page and the second reader's packet and answer again, builds the change from the base commit and compares every file in data/ byte for byte, reads the finished tables without the builder, then plants errors and must
refuse each one. DIR is the atlas store."""
import argparse, hashlib, importlib.util, re, sys, tempfile
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(HERE))
import plants as P  # noqa: E402
spec = importlib.util.spec_from_file_location("first_check", ROOT / "tasks/plant-operators-2026-12-28/check.py")
F = importlib.util.module_from_spec(spec)
spec.loader.exec_module(F)  # the first batch's check: how it reads a commit's tables and finds added rows
J, B, require, git, files, tree = P.J, P.B, F.require, F.git, F.files, F.tree
RIGHT = {  # stated here again, not read from the builder: the company it leaves, the company that runs it, shard, OSHA's town, record ids for 2023, 2024, 2025
    "SITE-000962": ("ORG-000894", "ORG-004246", "OH", "Lima, OH 45804", "INEOS Nitriles USA LLC", ("2106269", "2505727", "2983742")),
    "SITE-002379": ("ORG-002399", "ORG-002669", "PA", "Hazleton, PA 18201", "Highwood USA LLC", ("2241627", "2607962", "3270844")),
    "SITE-006324": ("ORG-005029", "ORG-000853", "IA", "Dubuque, IA 52001", "FXI, Inc.", ("2281113", "2559414", "2944963")),
}
STREETS = {"SITE-000962": {"1900 Fort Amanda Road"}, "SITE-002379": {"64 N. Conahan Drive"}, "SITE-006324": {"2459 Kerper Blvd", "2459 Kerper Blvd."}}
OSHA = "raw/osha/2026-11-22-archive-snapshot/raw/ita/"
PAGES = "provenance/plant-operators-2-2026-12-28/"
INPUTS = [PAGES + n for n in ("ineos-lima.html", "reader-answer.txt", "reader-packet.md")] + [OSHA + n for n in F.FILED]
ON_PAGE = "INEOS Nitriles World's largest producer of acrylonitrile & acetonitrile General contact 1900 Fort Amanda Road Lima OH 45804 USA"
LINKS = {"ORG-000894|FRS|110000547052|SITE-000962", "ORG-000894|TRI_TRIFID|45802RCDNH1900F|SITE-000962", "ORG-005029|FRS|110000414579|SITE-006324"}


def verified(text, store, into):
    """INPUTS.sha256 names exactly these six files, once each. Each is read once, held to its checksum and copied; everything after this reads only the copies."""
    lines = [line.split("  ") for line in text.splitlines()]
    require([x[1:] for x in lines] == [[p] for p in INPUTS], "INPUTS.sha256 does not name the six files, once each")
    for digest, path in lines:
        raw = (store / path).read_bytes()
        require(hashlib.sha256(raw).hexdigest() == digest, path + ": not the file that was read")
        (into / path).parent.mkdir(parents=True, exist_ok=True)
        (into / path).write_bytes(raw)
    return into


def reading(page, asked, answer):
    """The second reader saw this page and both claims, verified the right company and refused the planted one, INEOS USA."""
    require(f"\n-----\n{J.gate.capture_text(page)}\n-----\n" in asked, "the reader's packet does not hold this page")
    require(all(asked.count(x) == 1 for x in ("Claim 1: SITE-000962 is a plant of INEOS Nitriles USA LLC (ORG-004246)", "Claim 2: SITE-000962 is a plant of INEOS USA (ORG-000894)")), "the reader's packet does not state both claims")
    require(re.fullmatch(r"1 \| VERIFIED \| [^|\n]*\w[^|\n]*\n2 \| NOT_VERIFIED \| [^|\n]*\w[^|\n]*\n?", answer), "the second reader did not verify the right company and refuse the other")


def facts(base, head):
    """What the moves may and may not change, read from the finished tables."""
    states = sorted({m[2] for m in RIGHT.values()})
    touched = {f"{kind}_{s}.csv" for kind in ("sites", "organizations", "evidence_sites") for s in states} | {"registry_links.csv", "archive_links.csv"}
    was, now = files(base), files(head)
    other = {n for n in was.keys() | now.keys() if was.get(n) != now.get(n)} - touched
    require(not other, f"a table changed that the moves do not touch: {sorted(other)}")
    left = {m[0]: (sid, m[1]) for sid, m in RIGHT.items()}
    for s in states:
        old, new = J.table(base / f"organizations_{s}.csv"), J.table(head / f"organizations_{s}.csv")
        require([r["org_id"] for r in old] == [r["org_id"] for r in new], f"organizations_{s}.csv: a record was added, lost or moved")
        for a, b in zip(old, new):
            changed, oid = {k for k in b if a[k] != b[k]}, b["org_id"]
            want = set() if oid not in left else {"notes", "description_1line"} if oid == "ORG-000894" else {"notes"}
            require(changed == want, f"{oid}: changed {sorted(changed)}")
            if oid in left:
                tail = b["notes"][len(a["notes"].rstrip()):]
                require(b["notes"].startswith(a["notes"].rstrip()) and all(x in tail for x in left[oid]), oid + ": its note does not say where the plant went")
        old, new = J.table(base / f"sites_{s}.csv"), J.table(head / f"sites_{s}.csv")
        require([r["site_id"] for r in old] == [r["site_id"] for r in new], f"sites_{s}.csv: a record was added, lost or moved")
        for a, b in zip(old, new):
            changed, sid = {k for k in b if a[k] != b[k]}, b["site_id"]
            require(changed == ({"org_id", "site_name", "sources", "last_verified", "notes"} if sid in RIGHT else set()), f"{sid}: changed {sorted(changed)}")
            if sid in RIGHT:
                require((a["org_id"], b["org_id"]) == RIGHT[sid][:2], sid + ": not at the company stated")
                require(b["notes"].startswith(a["notes"].rstrip()) and RIGHT[sid][0] in b["notes"][len(a["notes"].rstrip()):] and b["sources"].startswith(a["sources"]), sid + ": its note does not name the company it left")
    old = J.table(base / "registry_links.csv")
    require([r | ({"org_id": RIGHT[r["site_id"]][1]} if r["site_id"] in RIGHT else {}) for r in old] == J.table(head / "registry_links.csv"), "registry_links.csv: something else changed")
    require({"|".join((r["org_id"], r["registry"], r["registry_id"], r["site_id"])) for r in old if r["site_id"] in RIGHT} == LINKS, "not the three registry links that were read")
    rows = [r for s in states for r in F.added(base, head, f"evidence_sites_{s}.csv")]
    page, filed = [r for r in rows if r["record_id"] == "SITE-000962"], [r for r in rows if r["record_id"] != "SITE-000962"]
    require(sorted((r["record_id"], r["observed_date"], r["source_ref"].split("; ")[1]) for r in filed) == [(sid, f"{y}-12-31", f"ITA record id {i}") for sid, m in sorted(RIGHT.items()) if sid != "SITE-000962" for y, i in zip((2023, 2024, 2025), m[5])],
            "not the six OSHA rows, one a filing")
    require([(r["source_class"], r["source_ref"], r["observed_date"]) for r in page] == [("own_site", "https://www.ineos.com/sites/lima/", "2026-12-28")], "not one row from INEOS's page")
    require({(r["claim_type"], r["tier_effect"], r["created_by"]) for r in rows} == {("parent", "supports_C", P.LABEL)} and {r["source_class"] for r in filed} == {"government_filing"}, "an evidence row makes another claim")
    require(page[0]["claim_detail"].startswith("org_id ORG-004246; quote: ") and page[0]["claim_detail"].endswith(ON_PAGE), "an evidence row does not quote the plant's company and address")
    for r in filed:
        _, to, _, town, name, _ = RIGHT[r["record_id"]]
        require(r["claim_detail"].startswith(f"org_id {to}; ") and f"; quote: company_name: {name}; " in r["claim_detail"] and any(r["claim_detail"].endswith(f"; address: {st}, {town}") for st in STREETS[r["record_id"]]),
                "an evidence row does not quote the plant's company and address")
    require([(r["evidence_id"], r["archive_ref"]) for r in F.added(base, head, "archive_links.csv")] == [(page[0]["evidence_id"], "https://web.archive.org/web/20260607075308/https://www.ineos.com/sites/lima/")], "not one archived copy, for the row of the page")
    return sorted(rows, key=lambda r: r["evidence_id"])


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--base", required=True)
    ap.add_argument("--store", type=Path, required=True)
    a = ap.parse_args()
    require(not git("status", "--porcelain"), "the working tree is not clean, and this check reads HEAD")
    changed = git("diff", "--name-only", a.base + "...HEAD").decode().split()
    require(not [p for p in changed if p.startswith(("scripts/", "tasks/join-repeats-", "tasks/plant-operators-2026-"))], "scripts/ or an earlier batch differs from the base")

    with tempfile.TemporaryDirectory() as t:
        t = Path(t)
        listed = (HERE / "INPUTS.sha256").read_text()
        store = verified(listed, a.store, t / "store")
        page, asked, answer = ((store / PAGES / n).read_bytes() for n in ("ineos-lima.html", "reader-packet.md", "reader-answer.txt"))
        asked, answer = asked.decode(), answer.decode()
        reading(page, asked, answer)
        base, head, built = tree(a.base, t / "base"), tree("HEAD", t / "head"), tree(a.base, t / "built")

        def same_file(name, header, rows):
            J.write(t / name, header, rows)
            require((t / name).read_bytes() == (HERE / name).read_bytes(), name + ": not what the builder writes")

        every = list(B.filings(store / OSHA))
        counted = lambda want: require(Counter(n for n, _ in every) == want, "not the filings that were counted by line")
        counted(F.FILED)
        rows = P.packet(store, base)
        same_file("packet.csv", P.PACKET, rows)
        seen = facts(base, head)
        built_rows, moved = P.apply(built, rows)
        require(built_rows == seen, "the evidence rows are not the ones the builder writes")
        same_file("REMOVALS.csv", ["table", "key", "reason"], moved)
        same_file("BINDING_PROOF.csv", list(J.gate.PROOF_COLS), P.proofs(seen, page))
        want = files(built)
        require(want == files(head), "data/ differs from the rebuild")
        require(P.apply(built, rows) == ([], []) and files(built) == want, "a second run changes something")

        planted = 0

        def refuse(why, act):
            nonlocal planted
            try:
                act()
            except SystemExit as e:
                require(why in str(e), f"planted error {why!r} was refused for another reason: {e}")
                planted += 1
            else:
                sys.exit(f"FAIL planted error passed: {why}")

        def damaged(name, change):
            """The finished tables with one table changed."""
            keep, body = (head / name).read_bytes(), J.table(head / name)
            J.write(head / name, list(body[0]), [r for r in (change(dict(r)) for r in body) if r])
            try:
                facts(base, head)
            finally:
                (head / name).write_bytes(keep)

        near = [(n, f) for n, f in every if f["zip_code"][:5] in ("45804", "18201", "52001")]  # the planted runs read only these

        def filed(record, extra=None, drop=False, **cells):
            """OSHA's files with one filing changed or dropped, or one more filing."""
            keep = B.filings
            more = [(n, f | extra) for n, f in near if extra and f["id"] == record]
            require(any(f["id"] == record for _, f in near), "no such filing to damage")
            B.filings = lambda folder: [(n, f | (cells if f["id"] == record else {})) for n, f in near if not (drop and f["id"] == record)] + more
            try:
                P.packet(store, base)
            finally:
                B.filings = keep

        # the inputs
        lines = listed.splitlines()
        refuse("not the file that was read", lambda: verified(listed.replace(lines[0][:8], "0" * 8, 1), store, t / "x"))
        for bad in (lines + lines[:1], lines[1:]):
            refuse("the six files, once each", lambda: verified("\n".join(bad), store, t / "x"))
        # the page and the second reading
        refuse("the quote 0 times", lambda: P.proofs(seen, page.replace(b"1900 Fort Amanda", b"1901 Fort Amanda")))
        refuse("does not hold this page", lambda: reading(page.replace(b"INEOS Nitriles", b"INEOS Styrenics"), asked, answer))
        refuse("does not state both claims", lambda: reading(page, asked.replace("(ORG-000894)", "(ORG-000895)"), answer))
        for wrong in ("", answer.splitlines()[0], answer.replace("1 | VERIFIED", "1 | NOT_VERIFIED"), answer.replace("NOT_VERIFIED", "VERIFIED"), answer + "Also see the other plants."):
            refuse("did not verify the right company", lambda: reading(page, asked, wrong))
        refuse("not the filings that were counted", lambda: counted({**F.FILED, "ITA_300A_Summary_Data_2024.zip": 398619}))
        # the filings: every plant and every year must hold, and the old company may not appear in either field
        old_names = {"SITE-000962": "INEOS USA", "SITE-002379": "Simona America Incorporated", "SITE-006324": "Innocor Foam Technologies"}
        for sid, (_, to, _, _, _, ids) in RIGHT.items():
            for year, i in zip((2023, 2024, 2025), ids):
                missing = f"{sid}: not one filing for {year}, by {to}"
                refuse(missing, lambda: filed(i, drop=True))
                refuse(missing, lambda: filed(i, company_name="Another Tenant Inc"))
                refuse(missing, lambda: filed(i, street_address="1 Elsewhere Avenue"))
                refuse(missing, lambda: filed(i, extra={"id": "1"}))
                for name in (old_names[sid], "Dept 4 - " + old_names[sid]):
                    refuse(f"{sid}: filing", lambda: filed(i, establishment_name=name))
                    refuse(f"{sid}: filing", lambda: filed(i, extra={"company_name": name}))
                    for street in ("1900 Ft. Amanda Rd.", "2459 Kerper Boulevard", "PO Box 9", ""):  # however the street is spelled, and where it is left out
                        refuse(f"{sid}: filing", lambda: filed(i, extra={"company_name": name, "street_address": street}))
        # the tables
        on = lambda key, i, **new: lambda r: r | new if r[key] == i else r
        for sid, (gone, to, state, *_) in RIGHT.items():
            again = tree(a.base, t / f"again-{sid}")
            J.write(again / f"sites_{state}.csv", list(J.table(again / f"sites_{state}.csv")[0]), [on("site_id", sid, org_id="ORG-000003")(r) for r in J.table(again / f"sites_{state}.csv")])
            refuse("not as they were read", lambda: P.apply(again, rows))
            site = lambda **new: lambda: damaged(f"sites_{state}.csv", on("site_id", sid, **new))
            org = lambda i, **new: lambda: damaged(f"organizations_{state}.csv", on("org_id", i, **new))
            mine = lambda change: lambda: damaged(f"evidence_sites_{state}.csv", lambda r: change(r) if r["created_by"] == P.LABEL else r)
            refuse(sid + ": changed", site(org_id=gone))
            refuse(sid + ": not at the company", site(org_id="ORG-000003"))
            refuse(sid + ": changed", site(operating_status="closed"))
            refuse(sid + ": its note", site(notes="Moved."))
            refuse(gone + ": changed", org(gone, status="acquired"))
            refuse(gone + ": its note", org(gone, notes="Moved."))
            refuse("not one row from INEOS's page" if sid == "SITE-000962" else "not the six OSHA rows", mine(lambda r: None))
            refuse("does not quote", mine(lambda r: r | {"claim_detail": r["claim_detail"].replace(to, gone)}))
            refuse("does not quote", mine(lambda r: r | {"claim_detail": r["claim_detail"].replace("0", "9")}))
            refuse("makes another claim", mine(lambda r: r | {"tier_effect": "supports_B"}))
        first = J.table(head / "sites_PA.csv")[0]["site_id"]
        refuse(first + ": changed", lambda: damaged("sites_PA.csv", on("site_id", first, notes="x")))
        refuse("added, lost or moved", lambda: damaged("sites_PA.csv", lambda r: None if r["site_id"] == first else r))
        refuse("something else changed", lambda: damaged("registry_links.csv", on("site_id", "SITE-000962", org_id="ORG-000894")))
        refuse("not one archived copy", lambda: damaged("archive_links.csv", lambda r: None if r["created_by"] == P.LABEL else r))
        refuse("do not touch", lambda: damaged("site_capabilities.csv", lambda r: r | {"notes": "x"}))
        require(files(head) == want, "a planted error stayed in the tables")
    print(f"PASS {len(RIGHT)} plants moved, on INEOS's page and {len(seen) - 1} OSHA filings read again, {len(rows)} with the plants' house numbers in all; data/ rebuilt byte for byte; {planted} planted errors refused")


if __name__ == "__main__":
    main()
