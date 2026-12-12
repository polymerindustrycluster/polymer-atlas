"""Replay the single Berea correction. See README for the required raw inputs."""
from contextlib import closing, redirect_stdout
import csv
import hashlib
import io
import os
from pathlib import Path
import shutil
import sqlite3
import subprocess
import sys
from tempfile import TemporaryDirectory
from time import sleep
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import build_sqlite
import check_evidence_binding as gate
import export_release as release
import match_program_capabilities as pm
import site_corpus
import value_basis as vb

BASE = "a462c4eb33811d0792e2b02f4854a42cf3af79e2"
CAPS = "data/site_capabilities.csv"
CID, SID, ORG = "CAP-000348", "SITE-000279", "ORG-000262"
TERM, DAY = "polyurethane_pu", "2026-12-12"
ARTICLE = "https://carlisletyrfil.com/tyrfil-flatproofing-a-made-in-america-legacy/"
CONTACT = "https://carlisletyrfil.com/contact/"
ARCHIVE = "https://web.archive.org/web/"
TRI = "44017THCLC140SH"
NOTE = ("Carlisle TyrFil’s May 7, 2024 article identifies foam fill manufacturing at the Berea plant "
        "and describes TyrFil flatproofing material as polyurethane. Address corroborated by the July 21, "
        "2026 contact page capture. This dated disclosure does not establish current production. "
        "Supersedes pass 16 government_filing attribution to EPA TRI facility record 44017THCLC140SH "
        "(RY2023), observed 2023-12-31. TRI Basic lists 325211 only in 2023 and 2024. The prior 326150 "
        "citation was incorrect. The filing does not establish the material.")
SEAL = "ab81e3c01d13bab1a5fc27ca5e31df0712d2574383564643e0a30c31de2056ad"


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def reject(fn, *args):
    try:
        fn(*args)
    except ValueError:
        return
    raise AssertionError(f"missed planted defect in {fn.__name__}")


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def git(*args):
    return subprocess.check_output(["git", *args], cwd=ROOT)


def filing(year, raw, count, positions):
    rows = csv.reader(io.TextIOWrapper(io.BytesIO(raw), encoding="latin1", newline=""), strict=True)
    h = next(rows)
    require(len(h) == 122 and h[1] == "2. TRIFD" and h[29] == "30. PRIMARY NAICS", "layout")
    found = []
    total = 0
    for total, r in enumerate(rows, 1):
        require(len(r) == len(h) and r[0] == str(year), "malformed record or wrong year")
        if r[1] == TRI:
            business(r[:9] + r[29:35], year)
            found.append(total)
    require(total == count and found == positions, "incomplete or substituted facility records")
    print(year, total, "rows, exact facility at", found, "325211 only")


def business(fields, year):
    require(fields == [str(year), TRI, "110000825723", "CARLISLE POLYURETHANE SYSTEMS",
                       "140 SHELDON RD", "BEREA", "CUYAHOGA", "OH", "44017", "325211"] + [""] * 5,
            "wrong year, facility, premises or NAICS")


def passages(article, address):
    for offset, fragment in [(58, "May 7, 2024"), (1337, "TyrFil Flatproofing technology"),
                             (1563, "Berea, OH plant location"), (1619, "foam fill product research, development, manufacturing"),
                             (2044, "TyrFil™ polyurethane flatproofing material")]:
        require(article.startswith(fragment, offset), "lost disclosure")
    require("foam fill" in article[1337:1460], "missing product identity")
    place = "Carlisle TyrFil 140 Sheldon Rd, Berea, OH 44017"
    require(address.count(place) == 1 and address.startswith(place, 585), "address proof")


def replay():
    pins = (HERE / "INPUTS.sha256").read_bytes()
    require(sha(pins) == SEAL, "input list changed")
    store = Path(os.environ["ATLAS_STORE"])
    manifest = set((store / "raw/MANIFEST.sha256").read_text().splitlines())
    for line in pins.decode().splitlines():
        digest, path = line.split("  ")
        if path.startswith("raw/"):
            require(digest + "  ./" + path[4:] in manifest, "unregistered input")
            raw = (store / path).read_bytes()
            require(sha(raw) == digest, "TRI digest")
            if "2023_US" in path:
                filing(2023, raw, 78647, [27066, 30114])
            else:
                filing(2024, raw, 77295, [21879, 51974, 62310])
        else:
            require(sha((ROOT / path).read_bytes()) == digest, "capture pins")
    pins = pm.read_rows(HERE / "CAPTURES.csv")
    urls = [ARTICLE, ARCHIVE + "20260611070951id_/" + ARTICLE, ARCHIVE + "20260721064713id_/" + CONTACT]
    require([p["url"] for p in pins] == urls, "missing or substituted capture")
    texts = []
    for p in pins:
        url = p["url"]
        raw = gate.fetch_url(url)  # Only HTTP 200, no redirects.
        html = raw.decode()
        require(not site_corpus.private_page(url, html) and not site_corpus.challenged(200, html), "unusable page")
        text = gate.capture_text(raw)
        require(sha(text.encode()) == p["main_sha256"] and
                (url == ARTICLE or sha(raw) == p["sha256"]), "changed text or archive bytes")
        texts.append(text)
        print(url, "text verified, identical HTML:", sha(raw) == p["sha256"])
        sleep(1)
    article, june, july = texts
    require(article == june, "article versions differ")
    passages(article, july)
    for word in ("Berea", "polyurethane", "manufacturing", "2024"):
        reject(passages, article.replace(word, "X"), july)
    reject(passages, article, july.replace("140", "141"))
    reject(passages, article, june)


def replacement(original):
    rows = list(csv.DictReader(io.StringIO(original.decode())))
    require(len(rows) == len(pm.index_unique(rows, "capability_id")) == 600, "CAP census")
    c, = [r for r in rows if r["capability_id"] == CID]
    require([c[k] for k in ("site_id", "org_id", "capability_type", "term", "provenance", "source_ref",
                             "observed_date", "withdrawn_date", "review_status")] ==
            [SID, ORG, "material", TERM, "government_filing", f"EPA TRI facility record {TRI} (RY2023)",
             "2023-12-31", "", ""] and "325211/326150" in c["notes"], "wrong predecessor")
    revised = dict(c, provenance="company_disclosed", source_ref=ARTICLE, observed_date=DAY, notes=NOTE)
    stream = io.StringIO()
    csv.DictWriter(stream, fieldnames=c, lineterminator="\n").writerow(revised)
    prior, = [line for line in original.splitlines(keepends=True) if line.startswith((CID + ",").encode())]
    return original.replace(prior, stream.getvalue().encode())


def delta(original, actual):
    require(actual == replacement(original), "unexpected correction or sibling edit")


def controls(original):
    expected = replacement(original)
    delta(original, expected)
    reject(delta, original, original)
    for old, bad in [(ARTICLE, CONTACT), (ARTICLE, "EPA TRI " + TRI), (SID, "SITE-000278"), (ORG, "ORG-000261"),
                     (TERM, "polypropylene_pp"), ("company_disclosed", "government_filing"), (DAY, "2024-05-07")]:
        line = next(r for r in expected.splitlines() if r.startswith(CID.encode()))
        reject(delta, original, expected.replace(line, line.replace(old.encode(), bad.encode())))
    reject(delta, original, expected[:-4])
    fields = ["2023", TRI, "110000825723", "CARLISLE POLYURETHANE SYSTEMS", "140 SHELDON RD",
              "BEREA", "CUYAHOGA", "OH", "44017", "325211"] + [""] * 5
    business(fields, 2023)
    for i in (0, 1, 3, 4, 5, 9, 10):
        reject(business, fields[:i] + ["326150"] + fields[i+1:], 2023)
    print("Rejected unchanged attribution, wrong site, operator, date, term, URL, sibling loss and false TRI codes")


def index(rows):
    return pm.index_unique(rows, "capability_id")


def snapshot(root, content):
    data, build = root / "data", root / "build"
    (root / CAPS).write_bytes(content)
    caps = index(pm.read_rows(root / CAPS))
    held = {k for k, c in caps.items() if c["review_status"] == "review_hold"}
    require(held == {f"CAP-{i:06d}" for i in range(64, 106) if i != 88}, "41 holds")
    live = {k: c for k, c in caps.items() if k not in held and not c["withdrawn_date"]}
    require(len(live) == 559, "live keys")
    db, out = build / "polymer-atlas.db", build / "release"
    with patch.object(build_sqlite, "ROOT", root), redirect_stdout(io.StringIO()):
        build_sqlite.build(db)
    with patch.multiple(release, DATA=data, BUILD=build, DB=db, RELEASE=out), \
            patch.object(sys, "argv", ["export_release", "--no-build"]), redirect_stdout(io.StringIO()):
        release.main()
    require(index(pm.read_rows(out / CAPS)) == live, "CSV public keys or sources")
    groups = []
    for path, expected in [(db, caps), (out / db.name, live)]:
        with closing(sqlite3.connect(path)) as con:
            groups.append(set(con.execute("SELECT * FROM org_capability_rollup")))
            con.row_factory = sqlite3.Row
            rows = [{k: v or "" for k, v in dict(r).items()} for r in con.execute("SELECT * FROM site_capabilities")]
            require(index(rows) == expected, "SQL capability mismatch")
            if path != db:
                for _, sid, field, term in vb.SITE_TAG_HOLDS:
                    row, = con.execute("SELECT * FROM sites WHERE site_id=?", (sid,))
                    require(term not in (row[field] or "").split(";"), "held tag in release")
    require(groups[0] == groups[1] and groups[0], "rollup mismatch")
    return groups[0]


def consumers(original, current):
    sites = vb.table_rows(ROOT / "data", "sites")
    owners = vb.table_rows(ROOT / "data", "organizations") + pm.read_rows(ROOT / "data/ecosystem.csv")
    s = pm.index_unique(sites, "site_id")[SID]
    org = pm.index_unique(owners, "org_id")[ORG]
    require((s["org_id"], s["street_address"], s["city"], s["state"], s["zip"], s["county"],
             s["site_name"], s["operating_status"]) ==
            (ORG, "140 Sheldon Rd", "Berea", "OH", "44017", "Cuyahoga", "Carlisle TyrFil — Berea", "active"),
            "wrong plant")
    require(org["legal_name"] == "Carlisle Polyurethane Systems" and "Carlisle TyrFil" in pm.tokens(org["trade_names"])
            and org["status"] == "active" and ARTICLE.startswith(org["website"]) and org["website"] == "https://carlisletyrfil.com/",
            "operator")
    ev = pm.index_unique(pm.read_rows(ROOT / "data/evidence_sites_OH.csv"), "evidence_id")["EVD-483146"]
    require(ev["record_id"] == SID and ev["source_ref"] == CONTACT and "Carlisle TyrFil 140 Sheldon Rd" in ev["claim_detail"],
            "name on door")
    require(set(vb.SITE_TAG_HOLDS) == {("sites", f"SITE-{n:06d}", field, term) for n in range(2874, 2881)
            for field, term in (("processes", "color_masterbatch"), ("materials", "inks_colorants_masterbatch"))}, "14 holds")
    programs = pm.read_rows(ROOT / "data/programs.csv")
    vocab = pm.vocabulary(ROOT / "scripts/validate.py")
    require(TERM in vocab["material"], "vocabulary")
    for state, count in [("OH", 428), ("", 2617)]:
        def matches(raw):
            rows = list(csv.DictReader(io.StringIO(raw.decode())))
            return pm.match(sites, programs, owners, rows, vocab, state, state)["matches"]
        before = matches(original)
        require(len(before) == count and before == matches(current), "program delta")
        print(state or "All", count, "unchanged program pairs")
    with TemporaryDirectory() as tmp:
        root = Path(tmp)
        shutil.copytree(ROOT / "data", root / "data")
        old = snapshot(root, original)
        new = snapshot(root, current)
        rollback = current.replace(next(r for r in current.splitlines() if r.startswith(CID.encode())),
                                   next(r for r in original.splitlines() if r.startswith(CID.encode())))
        require(rollback == original, "rollback")
    group = (ORG, org["legal_name"], "material", TERM, 1)
    require(old - new == {group + ("2023-12-31",)} and new - old == {group + (DAY,)}, "rollup delta")
    print(len(old), "groups, only Berea observation date moved. Both releases agree, rollback byte-exact.")


def main():
    original = git("show", f"{BASE}:{CAPS}")
    actual = (ROOT / CAPS).read_bytes()
    controls(original)
    delta(original, actual)
    require(git("diff", "--name-only", BASE, "--", "data").decode().splitlines() == [CAPS]
            and not git("ls-files", "--others", "--", "data"), "other data changes")
    consumers(original, actual)
    replay()
    print("PASS one source correction, 599 other keys intact")


if __name__ == "__main__":
    main()
