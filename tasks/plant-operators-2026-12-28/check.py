#!/usr/bin/env python3
"""Check the two moved plants at HEAD.

  check.py --base REF --store DIR

Reads OSHA's files, AHF's page and the second reader's packet and answer again, builds the change from the base commit and compares every file in data/ byte for byte, reads the finished
tables without the builder, then plants errors and must refuse each one. DIR is the atlas store."""
import argparse, hashlib, re, subprocess, sys, tempfile
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(HERE))
import moves as B  # noqa: E402
J, gate = B.J, B.J.gate
RIGHT = {"SITE-002370": ("ORG-002390", "ORG-007212", "1600 Industry Rd.", "Hatfield", "19440"), "SITE-002423": ("ORG-002440", "ORG-004124", "1067 Dillerville Road", "Lancaster", "17603")}  # stated here again, not read from the builder
PAGES, OSHA = "provenance/plant-operators-2026-12-28/", "raw/osha/2026-11-22-archive-snapshot/raw/ita/"
INPUTS = [PAGES + "ahf-locations.html", PAGES + "reader-answer.txt", PAGES + "reader-packet.md", OSHA + "ITA_300A_Summary_Data_2023.zip", OSHA + "ITA_300A_Summary_Data_2024.zip", OSHA + "ITA_300A_Summary_Data_2025_partial.csv"]
FILED = {"ITA_300A_Summary_Data_2023.zip": 394234, "ITA_300A_Summary_Data_2024.zip": 398620, "ITA_300A_Summary_Data_2025_partial.csv": 400288}  # lines after the header, counted with wc


def require(ok, why):
    if not ok:
        sys.exit("FAIL " + why)


def git(*args, **kw):
    return subprocess.run(["git", *args], cwd=ROOT, check=True, capture_output=True, **kw).stdout


def tree(ref, folder):
    """data/ of a commit, each file read by its own object id, so no export rule can leave one out."""
    folder = Path(folder)
    listed = [e.split("\t") for e in git("ls-tree", "-r", "-z", ref, "data/").decode().split("\0") if e]
    raw, at = git("cat-file", "--batch", input="".join(meta.split()[2] + "\n" for meta, _ in listed).encode()), 0
    for meta, path in listed:
        end = raw.index(b"\n", at)
        oid, kind, size = raw[at:end].decode().split()
        body, at = raw[end + 1:end + 1 + int(size)], end + 2 + int(size)
        require((oid, kind) == (meta.split()[2], "blob"), path + ": not read whole")
        (folder / path).parent.mkdir(parents=True, exist_ok=True)
        (folder / path).write_bytes(body)
    require(at == len(raw) and len(files(folder / "data")) == len(listed) > 0, ref + ": data/ was not read whole")
    return folder / "data"


def files(data):
    return {str(p.relative_to(data)): p.read_bytes() for p in data.rglob("*") if p.is_file()}


def verified(text, store, into):
    """INPUTS.sha256 names exactly these six files, once each. Each is read once, held to its checksum and copied, and everything after this reads only the copies."""
    lines = [line.split("  ") for line in text.splitlines()]
    require([x[1:] for x in lines] == [[p] for p in INPUTS], "INPUTS.sha256 does not name the six files, once each")
    for (digest, path) in lines:
        raw = (store / path).read_bytes()
        require(hashlib.sha256(raw).hexdigest() == digest, path + ": not the file that was read")
        (into / path).parent.mkdir(parents=True, exist_ok=True)
        (into / path).write_bytes(raw)
    return into


def reading(page, asked, answer):
    """The packet is the one the builder writes for this page and these two claims, and the answer verifies each claim with a reason."""
    require(asked == B.ASKED.format(page=B.PAGE, text=gate.capture_text(page)), "the reader's packet is not for this page and these claims")
    require(all(f"\nClaim {n}, {claim}: " in asked for n, claim in ((1, "parent"), (2, "address"))) and "SITE-002423" in asked and "ORG-004124" in asked, "the reader's packet does not name the plant, the company and both claims")
    require(re.fullmatch(r"parent \| VERIFIED \| [^|\n]*\w[^|\n]*\naddress \| VERIFIED \| [^|\n]*\w[^|\n]*\n?", answer), "the second reader did not verify both claims with a reason")


def added(base, head, name):
    """The rows a table gained; every row it had must still be there, in the same order."""
    old, new = J.table(base / name), J.table(head / name)
    have = {tuple(r.values()) for r in old}
    require([r for r in new if tuple(r.values()) in have] == old, name + ": a row that was there changed or went")
    return [r for r in new if tuple(r.values()) not in have]


def facts(base, head):
    """What the move may and may not change, read from the finished tables."""
    touched = {"sites_PA.csv", "organizations_PA.csv", "evidence_sites_PA.csv", "archive_links.csv", "registry_links.csv"}
    was, now = files(base), files(head)
    other = {n for n in was.keys() | now.keys() if was.get(n) != now.get(n)} - touched
    require(all(n.startswith("organizations_") for n in other), f"a table changed that the move does not touch: {sorted(other)}")
    left, tier1 = {old for old, *_ in RIGHT.values()}, {"tier1_qualifier", "tier1_qualifier_basis"}
    for name in sorted(n for n in now if n.startswith("organizations_")):
        old, new = J.table(base / name), J.table(head / name)
        require([r["org_id"] for r in old] == [r["org_id"] for r in new], name + ": a record was added, lost or moved")
        for a, b in zip(old, new):
            changed = {k for k in b if a[k] != b[k]}
            require(changed - tier1 == {"notes", "description_1line"} if b["org_id"] in left else changed <= tier1, f"{b['org_id']}: changed {sorted(changed)}")
            for sid, (gone, to, *_) in RIGHT.items():
                require(b["org_id"] != gone or b["notes"].startswith(a["notes"].rstrip()) and sid in b["notes"][len(a["notes"]):] and to in b["notes"][len(a["notes"]):], b["org_id"] + ": its note does not say where the plant went")
    old, new = J.table(base / "sites_PA.csv"), J.table(head / "sites_PA.csv")
    require([r["site_id"] for r in old] == [r["site_id"] for r in new], "sites_PA.csv: a record was added, lost or moved")
    for a, b in zip(old, new):
        changed = {k for k in b if a[k] != b[k]}
        if b["site_id"] not in RIGHT:
            require(not changed, f"{b['site_id']}: changed {sorted(changed)}")
            continue
        gone, to, street, city, zip5 = RIGHT[b["site_id"]]
        place = {"street_address", "zip"} if b["site_id"] == "SITE-002423" else set()
        require(changed == {"org_id", "site_name", "sources", "last_verified", "notes"} | place, f"{b['site_id']}: changed {sorted(changed)}")
        require((a["org_id"], b["org_id"], b["street_address"], b["city"], b["state"], b["zip"]) == (gone, to, street, city, "PA", zip5), b["site_id"] + ": not at the company and street stated")
        require(b["notes"].startswith(a["notes"].rstrip()) and gone in b["notes"][len(a["notes"]):] and b["sources"].startswith(a["sources"]), b["site_id"] + ": its note does not name the company it left")
    links = [r | ({"org_id": RIGHT[r["site_id"]][1]} if r["site_id"] in RIGHT else {}) for r in J.table(base / "registry_links.csv")]
    require(links == J.table(head / "registry_links.csv"), "registry_links.csv: something else changed")
    rows, copies = added(base, head, "evidence_sites_PA.csv"), added(base, head, "archive_links.csv")
    require([(r["record_id"], r["claim_type"], r["source_class"], r["observed_date"], r["tier_effect"]) for r in rows]
            == [("SITE-002370", "parent", "government_filing", f"{y}-12-31", "supports_B") for y in (2023, 2024, 2025)] + [("SITE-002423", c, "own_site", "2026-12-28", "supports_B") for c in ("parent", "address")], "not the five evidence rows, on the plants")
    require(all(r["claim_detail"].startswith(f"org_id {RIGHT[r['record_id']][1]}; ") for r in rows if r["claim_type"] == "parent"), "a parent row does not name the plant's company")
    require(all("; address: 1600 Industry Rd., Hatfield, PA 19440" in r["claim_detail"] and "company_name: Altamira Material Solutions, LP; " in r["claim_detail"] for r in rows[:3])
            and all(r["claim_detail"].endswith("1067 Dillerville Road Lancaster, PA 17603") for r in rows[3:]), "an evidence row does not quote the plant's address")
    require([r["evidence_id"] for r in copies] == [r["evidence_id"] for r in rows[3:]], "not one archived copy for each row of the page")
    return rows


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--base", required=True)
    ap.add_argument("--store", type=Path, required=True)
    a = ap.parse_args()
    require(not git("status", "--porcelain"), "the working tree is not clean, and this check reads HEAD")
    changed = git("diff", "--name-only", a.base + "...HEAD").decode().split()
    require(not [p for p in changed if p.startswith("scripts/") and p != "scripts/validate_debt_baseline.json" or p.startswith("tasks/join-repeats-")], "scripts/ or an earlier batch differs from the base")

    with tempfile.TemporaryDirectory() as t:
        t = Path(t)
        listed = (HERE / "INPUTS.sha256").read_text()
        store = verified(listed, a.store, t / "store")
        page, asked, answer = ((store / PAGES / n).read_bytes() for n in ("ahf-locations.html", "reader-packet.md", "reader-answer.txt"))
        asked, answer = asked.decode("utf-8"), answer.decode("utf-8")
        reading(page, asked, answer)
        base, head, built = tree(a.base, t / "base"), tree("HEAD", t / "head"), tree(a.base, t / "built")

        def same_file(name, header, rows):
            J.write(t / name, header, rows)
            require((t / name).read_bytes() == (HERE / name).read_bytes(), name + ": not what the builder writes")

        rows = B.packet(store, base)
        same_file("packet.csv", B.PACKET, rows)
        seen = facts(base, head)
        built_rows, moved = B.apply(built, rows)
        require(built_rows == seen, "the evidence rows are not the ones the builder writes")
        same_file("REMOVALS.csv", ["table", "key", "reason"], moved)
        same_file("BINDING_PROOF.csv", list(gate.PROOF_COLS), B.proofs(seen, page))
        subprocess.run([sys.executable, "-B", str(ROOT / "scripts/derive_tier1.py"), "--data-dir", str(built), "--write", "--refresh-basis"], check=True, capture_output=True)
        want = files(built)
        require(want == files(head), "data/ differs from the rebuild")
        require(B.apply(built, rows) == ([], []) and files(built) == want, "a second run changes something")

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

        every = list(B.filings(store / OSHA))

        def counted(want):
            require(Counter(n for n, _ in every) == want, "not the filings that were counted by line: " + str(Counter(n for n, _ in every)))

        counted(FILED)
        near = [(n, f) for n, f in every if f["state"] == "PA" and f["zip_code"][:5] in ("19440", "17603")]  # the planted runs read only these

        def filed(record="2909204", extra=None, drop=False, **cells):
            """OSHA's files with one filing changed or dropped, or one more filing."""
            keep = B.filings
            more = [(n, f | extra) for n, f in near if extra and f["id"] == record]
            B.filings = lambda folder: [(n, f | (cells if f["id"] == record else {})) for n, f in near if not (drop and f["id"] == record)] + more
            try:
                B.packet(store, base)
            finally:
                B.filings = keep

        def page_with(old, new):
            B.proofs(seen, page.replace(old, new))

        on = lambda key, i, **new: lambda r: r | new if r[key] == i else r
        site = lambda i, **new: lambda: damaged("sites_PA.csv", on("site_id", i, **new))
        org = lambda i, **new: lambda: damaged("organizations_PA.csv", on("org_id", i, **new))
        mine = lambda kind, change: lambda: damaged("evidence_sites_PA.csv", lambda r: change(r) if (r["created_by"], r["claim_type"]) == (B.LABEL, kind) else r)
        swapped = listed.splitlines()
        # the inputs
        refuse("not the file that was read", lambda: verified(listed.replace(swapped[0][:8], "0" * 8, 1), store, t / "x"))
        refuse("the six files, once each", lambda: verified("\n".join(swapped + swapped[:1]), store, t / "x"))
        refuse("the six files, once each", lambda: verified("\n".join(swapped[1:]), store, t / "x"))
        refuse("the six files, once each", lambda: verified(listed.replace(PAGES, "elsewhere/", 1), store, t / "x"))
        # the second reading
        refuse("not for this page and these claims", lambda: reading(page, asked.replace("SITE-002423", "SITE-002370"), answer))
        refuse("not for this page and these claims", lambda: reading(page, asked.replace("1067 Dillerville", "1068 Dillerville"), answer))
        for wrong in (answer.replace("address | VERIFIED", "address | NOT_VERIFIED"), answer.splitlines()[0], "", "parent | VERIFIED | \naddress | VERIFIED | yes", answer + "Also see the other plants."):
            refuse("did not verify both claims", lambda: reading(page, asked, wrong))
        # the page and the filings
        refuse("the quote 0 times", lambda: page_with(b"1067 Dillerville", b"1068 Dillerville"))
        refuse("not one filing for 2025, by ORG-007212", lambda: filed(company_name="Another Tenant Inc"))
        refuse("not one filing for 2025, by ORG-007212", lambda: filed(street_address="1330 Industry Rd"))
        refuse("not one filing for 2025, by ORG-007212", lambda: filed(drop=True))
        refuse("not one filing for 2024, by ORG-007212", lambda: filed("2525571", drop=True))
        refuse("not one filing for 2025, by ORG-007212", lambda: filed(extra={"company_name": "Another Tenant Inc", "establishment_name": "Another Tenant"}))
        for name in ("Technetics Group", "Technetics Group - Hatfield", "Hatfield - Technetics Group", "Enpro Technetics Group LLC", "Hatfield - Technetics Group #2"):
            refuse("names the company it would leave", lambda: filed(company_name=name))
            refuse("names the company it would leave", lambda: filed(establishment_name=name))
            refuse("names the company it would leave", lambda: filed(extra={"company_name": name}))
        refuse("names the company it would leave", lambda: filed("2911678", extra={"company_name": "Armstrong World Industries, Inc."}))
        refuse("names the company it would leave", lambda: filed("2911678", establishment_name="Lancaster - Armstrong World Industries, Inc."))
        for place in ({"state": "pa"}, {"state": ""}, {"state": "pa", "zip_code": ""}, {"city": "Hatfield Township"}):
            refuse("names the company it would leave", lambda: filed(extra={"company_name": "Technetics Group"} | place))
        line = b'1,"Technetics Group",Hatfield\n'
        require(B.rows_of("x", b"id,company_name,city\n" + line) == [{"id": "1", "company_name": "Technetics Group", "city": "Hatfield"}], "a sound file is not read")
        for bad in (b'2,"Another Tenant,Hatfield\n' + line, line + b'2,"Another Tenant,Hatfield\n', b'2,"Another\nTenant",Hatfield\n' + line, b"2,Another Tenant,Hatfield,\n" + line, b"2,Another Tenant\n" + line, b"2,Another \xff Tenant,Hatfield\n" + line,
                    b'2,"Another,Hatfield\r' + line.replace(b"\n", b"\r") + b'3,Tenant",Hatfield\n', b"2,Another Tenant,Hatfield\r" + line, b"\n" + line):
            refuse("not read whole", lambda: B.rows_of("x", b"id,company_name,city\n" + bad))
        refuse("not read whole", lambda: B.rows_of("x", b"id,company_name,Company_Name\n" + line))
        refuse("not the filings that were counted", lambda: counted({**FILED, "ITA_300A_Summary_Data_2024.zip": 398619}))
        # the tables
        again = tree(a.base, t / "again")
        J.write(again / "sites_PA.csv", list(J.table(again / "sites_PA.csv")[0]), [on("site_id", "SITE-002370", org_id="ORG-000003")(r) for r in J.table(again / "sites_PA.csv")])
        refuse("not as they were read", lambda: B.apply(again, rows))
        refuse("not at the company and street", site("SITE-002370", org_id="ORG-004124"))
        refuse("not at the company and street", site("SITE-002423", street_address="1067 Dillerville Rd"))
        refuse("not at the company and street", site("SITE-002423", zip="17601"))
        refuse("SITE-002370: changed", site("SITE-002370", zip="19441"))
        refuse("SITE-002423: changed", site("SITE-002423", operating_status="closed"))
        refuse("does not name the company it left", site("SITE-002370", notes="Moved."))
        refuse("SITE-002424: changed", site("SITE-002424", notes="x"))
        refuse("added, lost or moved", lambda: damaged("sites_PA.csv", lambda r: None if r["site_id"] == "SITE-002424" else r))
        refuse("ORG-002390: changed", org("ORG-002390", status="acquired"))
        refuse("ORG-004124: changed", org("ORG-004124", website=""))
        refuse("does not say where the plant went", org("ORG-002440", notes="Moved."))
        refuse("something else changed", lambda: damaged("registry_links.csv", on("site_id", "SITE-002370", org_id="ORG-002390")))
        refuse("does not touch", lambda: damaged("site_capabilities.csv", lambda r: r | {"notes": "x"}))
        refuse("not the five evidence rows", mine("address", lambda r: None))
        refuse("not the five evidence rows", mine("parent", lambda r: r | {"record_id": "SITE-002423"}))
        refuse("does not name the plant's company", mine("parent", lambda r: r | {"claim_detail": r["claim_detail"].replace("ORG-007212", "ORG-002390")}))
        refuse("does not quote the plant's address", mine("address", lambda r: r | {"claim_detail": "physical site street; quote: 1067 Dillerville Road"}))
        refuse("not one archived copy", lambda: damaged("archive_links.csv", lambda r: None if r["created_by"] == B.LABEL else r))
        require(files(head) == want, "a planted error stayed in the tables")
    print(f"PASS {len(RIGHT)} plants moved, on {len(rows)} OSHA filings and AHF's own page, all read again; data/ rebuilt byte for byte; {planted} planted errors refused")


if __name__ == "__main__":
    main()
