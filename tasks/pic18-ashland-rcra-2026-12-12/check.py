"""Replay the single Ashland code from pinned EPA records and check the complete data delta."""
if not __debug__:
    raise SystemExit("Run without -O")

import csv
from datetime import date
import hashlib
import io
import os
from pathlib import Path
import runpy
import zipfile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
BASE = "0246837dc9ebcbfe31c0d7fc0a08f18027f2d42d"
EARLIER = HERE.parent / "pic18-osha-fields-2026-12-11"
prior = runpy.run_path(str(EARLIER / "check.py"))
gate, git, parse, csv_bytes, require, SITES, EVIDENCE = (
    prior[k] for k in ("gate", "git", "parse", "csv_bytes", "require", "SITES", "EVIDENCE"))
from atlas import reserved_ids
from matching import designators_compare, same_street

SITE, ORG, EID = "SITE-000734", "ORG-000683", "EVD-483442"
HANDLER, FRS, TRI = "OHD071114375", "110000741886", "44805SHLND1745C"
CODE, OBSERVED = "325520", "2026-11-22"
NAME, LINE, CITY, ZIP = "BOSTIK INC", "1745 COTTAGE ST", "ASHLAND", "44805"
DISCLOSURE = "FRS also lists undated TRIS 325110 without a primary marker. Its history remains unresolved."
HOLD = {"SITE-" + sid: "naics_primary" for sid in ("000062", "003327", "003622", "004341", "004436")}
HOLD.update({"SITE-001433": "zip", "SITE-002124": "zip"})


def sources(store):
    pins = (HERE / "INPUTS.sha256").read_bytes()
    require(hashlib.sha256(pins).hexdigest() == "e6d0814101a92c4793adf7a4627bb58054552cc492dba7dfd6be3ebb9d1ce26c",
            "EPA inventory changed")
    index = list(parse((store / "INDEX.csv").read_bytes()))
    manifest = set((store / "raw/MANIFEST.sha256").read_text().splitlines())
    paths = []
    for line in pins.decode().splitlines():
        checksum, path = line.split("  raw/")
        source, snapshot, _ = path.split("/", 2)
        rules = [r["handling"] for r in index if r["source"] == source and r["snapshot"] == snapshot]
        rule = "names in contact fields; business columns only; never quote a name" if source == "epa-tri-basic" else "public"
        require(rules == [rule] and f"{checksum}  ./{path}" in manifest, "handling or manifest")
        file = store / "raw" / path
        with file.open("rb") as f:
            require(hashlib.file_digest(f, "sha256").hexdigest() == checksum, file.name)
        paths.append(file)
    return paths


def select(file, member, columns, key, count):
    """One-based logical data rows. Select the whole identifier history before judging it."""
    hits = []
    with zipfile.ZipFile(file) as archive:
        require(archive.namelist().count(member) == 1, member)
        encoding = "utf-8-sig" if file.name in ("BR_SITE_SUMMARY.zip", "state_single_oh.zip") else "latin1"
        with io.TextIOWrapper(archive.open(member), encoding=encoding, newline="") as f:
            reader = csv.reader(f)
            header = next(reader)
            require(all(header.count(c) == 1 for c in columns), member + " header")
            positions = [header.index(c) for c in columns]
            for n, row in enumerate(reader, 1):
                if row and row[positions[0]].strip() == key:
                    require(len(row) == len(header), member + " row width")
                    hits.append((n, *(row[i].strip() for i in positions)))
            require(reader.line_num and n == count, member + " yield")
    return hits


def tri_forms(file, year, total):
    forms = []
    with file.open(encoding="latin1", newline="") as f:
        rows = csv.reader(f)
        header = next(rows)
        require(header[:9] == ["1. YEAR", "2. TRIFD", "3. FRS ID", "4. FACILITY NAME", "5. STREET ADDRESS",
                               "6. CITY", "7. COUNTY", "8. ST", "9. ZIP"]
                and header[29:35] == ["30. PRIMARY NAICS"] + [f"{i + 29}. NAICS {i}" for i in range(2, 7)],
                "TRI columns")
        for n, r in enumerate(rows, 1):
            require(len(r) == len(header) and r[0] == year, "TRI width or year")
            if r[1] == TRI or r[2] == FRS:
                forms.append((n, *r[:9], *r[29:35]))
        require(n == total, "TRI yield")
    return forms


def scan(store):
    br, oh, rcra, frs, *files = sources(store)
    return dict(
        facility=select(rcra, "RCRA_FACILITIES.csv",
                        "ID_NUMBER FACILITY_NAME STREET_ADDRESS CITY_NAME STATE_CODE ZIP_CODE ACTIVITY_LOCATION".split(),
                        HANDLER, 1636947),
        code=select(rcra, "RCRA_NAICS.csv", "ID_NUMBER ACTIVITY_LOCATION NAICS_CODE".split(), HANDLER, 436160),
        location=select(oh, "STATE_SINGLE_OH.CSV", "REGISTRY_ID PRIMARY_NAME LOCATION_ADDRESS SUPPLEMENTAL_LOCATION "
                        "CITY_NAME STATE_CODE POSTAL_CODE COUNTY_NAME".split(), FRS, 104966),
        crosswalk=select(frs, "FRS_NAICS_CODES.csv", "REGISTRY_ID PGM_SYS_ACNRM PGM_SYS_ID NAICS_CODE".split(),
                         FRS, 2222153),
        reports=select(br, "BR_SITE_SUMMARY_0.csv", "HANDLER ID|HANDLER NAME|LOCATION STREET NO|LOCATION STREET1|"
                       "LOCATION STREET2|LOCATION CITY|LOCATION STATE|LOCATION ZIP|REPORT CYCLE|PRIMARY NAICS".split("|"),
                       HANDLER, 259577),
        forms=[tri_forms(f, y, n) for f, y, n in zip(files, ("2024", "2023", "2022"), (77295, 78647, 80040),
                                                    strict=True)])


def verify(raw):
    require(raw["facility"] == [(987169, HANDLER, NAME, LINE, CITY, "OH", ZIP, "OH")]
            and raw["code"] == [(71251, HANDLER, "OH", CODE)], "RCRA facility or code")
    require(raw["location"] == [(3435, FRS, NAME, LINE, "", CITY, "OH", ZIP, CITY)], "Ohio FRS address")
    require(len(raw["crosswalk"]) == 5 and [r for r in raw["crosswalk"] if r[2] in ("TRIS", "RCRAINFO")] == [
        (39571, FRS, "TRIS", TRI, CODE), (65302, FRS, "TRIS", TRI, "325110"),
        (1213102, FRS, "RCRAINFO", HANDLER, CODE)], "FRS programs or unresolved code")
    recent = [r for r in raw["reports"] if r[-2] >= "2023"]
    older = [r for r in raw["reports"] if r[-2] < "2023"]
    require(len(older) == 11 and all(r[-1] == "32552" and gate.name_key(r[2]) != gate.name_key(NAME) for r in older)
            and recent == [
        (n, HANDLER, NAME, "", LINE, "", CITY, "OH", ZIP, cycle, CODE)
        for n, cycle in ((186265, "2025"), (186266, "2023"))], "BR primary or cycle")
    for forms, year, count in zip(raw["forms"], ("2024", "2023", "2022"), (8, 7, 7), strict=True):
        require(len({r[0] for r in forms}) == len(forms) == count, "TRI form count")
        for n, period, tri, reg, name, *fields in forms:
            require((period, tri, reg, gate.name_key(name)) == (year, TRI, FRS, gate.name_key(NAME))
                    and fields == [LINE, CITY, CITY, "OH", ZIP, CODE, "", "", "", "", ""], "TRI place or primary")


def reject(fn, *args):
    try:
        fn(*args)
    except SystemExit:
        return
    raise SystemExit("accepted planted defect")


def controls(raw):
    for table, column, wrong in (
        ("facility", 1, FRS), ("facility", 2, "OTHER INC"), ("facility", 3, LINE + " UNIT 2"),
        ("facility", 6, "44804"), ("code", 0, 71252), ("code", 1, "OHD076751320"),
        ("code", 3, "325110"), ("reports", -2, "2013"), ("reports", -1, ""),
        ("crosswalk", 2, "RCRAINFO"),
    ):
        rows = raw[table].copy()
        i = next(i for i, r in enumerate(rows) if r[0] == 186265) if table == "reports" else 0
        changed = list(rows[i])
        changed[column] = wrong
        rows[i] = tuple(changed)
        reject(verify, raw | {table: rows})
    reject(verify, raw | {"reports": []})
    first, *rest = raw["forms"]
    for i, wrong in ((1, "2023"), (2, HANDLER), (10, "325110"), (11, "325110")):
        form = list(first[0])
        form[i] = wrong
        reject(verify, raw | {"forms": [[tuple(form), *first[1:]], *rest]})
    reject(verify, raw | {"forms": [first[1:], *rest]})


def project(raw):
    verify(raw)
    controls(raw)
    idx = gate.Index.load(BASE)
    s = idx.sites[SITE]
    fields = {"naics_primary": CODE, "naics_primary_source_type": "government_filing", "naics_confidence": "medium"}
    require(not any(s[k] for k in fields) and s["org_id"] == ORG and s["verification_tier"] == "C"
            and s["operating_status"] == idx.orgs[ORG]["status"] == "active"
            and gate.name_key(NAME) in idx.org_keys(ORG) and s["state"] == "OH"
            and s["zip"] == ZIP and s["city"].upper() == s["county"].upper() == CITY
            and designators_compare(s["street_address"], LINE) == "equal", "base identity or existing value")
    require([k for k, r in idx.sites.items() if r["state"] == "OH" and r["zip"] == ZIP
             and same_street(r["street_address"], LINE)] == [SITE], "shared or wrong address")
    links = gate.rows(BASE, "registry_links.csv")
    for registry, identifier in (("RCRA_EPA_ID", HANDLER), ("FRS", FRS)):
        require([(r["site_id"], r["org_id"]) for r in links if r["registry"] == registry
                 and r["registry_id"] == identifier] == [(SITE, ORG)], "registry identity")
    used = {r["evidence_id"] for mask in ("evidence_*.csv", "archive_links.csv") for r in gate.rows(BASE, mask)}
    used.update(reserved_ids(ROOT / "tasks")["EVD"])
    require(max(int(x[4:]) for x in used) + 1 == int(EID[4:]), "ID allocation")

    stated = f"naics_primary {CODE} (government_filing, medium confidence)"
    quote = f"{NAME}; {LINE}, {CITY}, OH {ZIP}; RCRAInfo handler {HANDLER}; NAICS {CODE}"
    ref = (f"EPA ECHO RCRAInfo bulk, handler {HANDLER}, facilities row 987169 and NAICS row 71251, "
           f"snapshot {OBSERVED}; EPA RCRAInfo BR_SITE_SUMMARY report cycle 2025, row 186265")
    ev = dict(evidence_id=EID, record_table="sites", record_id=SITE, claim_type="code",
              claim_detail=f"{stated}; quote: {quote}", source_class="government_filing", source_ref=ref,
              observed_date=OBSERVED, tier_effect="supports_B", created_by="codex " + HERE.name,
              notes=f"RCRAInfo 2025 and 2023 reports state primary NAICS {CODE}. Edition unstated. "
                    f"{DISCLOSURE} All 22 TRI forms for 2022–24 give primary {CODE}.", address_role="")
    verdict, = gate.judge_all([dict(ev, _at=EVIDENCE)], idx, strict_as_of=date(2026, 12, 12))
    require(gate.strict_family(ref) == "epa_echo" and verdict["verdict"] == "PASS", verdict["reason"])
    fields["notes"] = (s["notes"] + f" {stated} from EPA ECHO RCRAInfo {HANDLER} ({EID}). "
                       f"2025 and 2023 reports mark it primary. Edition unstated. {DISCLOSURE}")

    original, history = (git("show", f"{BASE}:{p}") for p in (SITES, EVIDENCE))
    rows = list(parse(original))
    require(csv_bytes(rows, list(rows[0])) == original, "Ohio round trip")
    target, = [r for r in rows if r["site_id"] == SITE]
    target.update(fields)
    packet = dict(evidence_id=EID, site_id=SITE, org_id=ORG, field="naics_primary", value=CODE,
                  source=ref, observed_date=OBSERVED, read_date="2026-12-12", naics_edition="",
                  frs=FRS, trifid=TRI, biennial_rows="186265|186266", limitation=DISCLOSURE)
    old = {(r["record_id"], r["field"]) for r in parse((EARLIER / "CLAIMS_CHECKED.csv").read_bytes())
           if r["verdict"] == "held"}
    claims = []
    for sid, field in {SITE: "naics_primary", **HOLD}.items():
        require((sid, field) in old and not idx.sites[sid][field], "prior gap changed")
        claims.append(dict(table="sites", record_id=sid, field=field, verdict="corrected" if sid == SITE else "held",
                           evidence_id=EID if sid == SITE else ""))
    return {SITES: csv_bytes(rows, list(rows[0])),
            EVIDENCE: history + csv_bytes([ev], parse(history).fieldnames, with_header=False),
            "packet.csv": csv_bytes([packet], list(packet)), "CLAIMS_CHECKED.csv": csv_bytes(claims, list(claims[0]))}


def compare(expected, observed):
    require(expected == observed, "incomplete or unrelated change")


def check(expected):
    queue = "tasks/QUEUE.md"
    task = HERE.relative_to(ROOT).as_posix() + "/"
    paths = {SITES, EVIDENCE, queue} | {task + p for p in (
        "check.py", "README.md", "AUDIT.md", "INPUTS.sha256", "packet.csv", "CLAIMS_CHECKED.csv")}
    require(not git("status", "--porcelain", "-z", "--untracked-files=all"), "dirty checkout")
    require(git("merge-base", BASE, "HEAD").decode().strip() == BASE, "wrong base")
    require(set(git("diff", "--name-only", "--no-renames", "-z", BASE, "HEAD").decode().split("\0")) == paths | {""},
            "unexpected paths")
    for path in paths:
        require(git("ls-tree", "-z", "HEAD", "--", path).startswith(b"100644 blob ")
                and git("show", "HEAD:" + path) == (ROOT / path).read_bytes(), "changed or missing blob")
    claim, = [line for line in git("show", "HEAD:" + queue).splitlines(keepends=True)
              if b"claimed:atlas-1211-epa " in line]
    compare(git("show", f"{BASE}:{queue}"), git("show", "HEAD:" + queue).replace(claim, b""))
    for path, data in expected.items():
        compare(data, git("show", "HEAD:" + (path if path.startswith("data/") else task + path)))
    for path in (SITES, EVIDENCE):
        data = expected[path]
        reject(compare, data, data.replace(DISCLOSURE.encode(), b""))
        reject(compare, data, data.replace(b"Edition unstated.", b"2022 edition."))
    history = git("show", f"{BASE}:{EVIDENCE}")
    proof = expected[EVIDENCE][len(history):]
    for good, bad in ((OBSERVED, "2010-11-22"), (SITE, "SITE-003327"), ("EPA ECHO", "OSHA ITA")):
        reject(compare, proof, proof.replace(good.encode(), bad.encode()))
    reject(compare, expected[EVIDENCE], history)
    rows = list(parse(expected[SITES]))
    held, = [r for r in rows if r["site_id"] == "SITE-003327"]
    for field, value in (("naics_primary", CODE), ("notes", held["notes"] + " extra")):
        old, held[field] = held[field], value
        reject(compare, expected[SITES], csv_bytes(rows, list(rows[0])))
        held[field] = old
    print("PASS one Ashland primary code, 22 TRI forms, 7 holds, strict binding and exact delta")


if __name__ == "__main__":
    check(project(scan(Path(os.environ["ATLAS_STORE"]))))
