#!/usr/bin/env python3
"""Rebuild the Ravenna lab's rows from the stored A2LA certificate and SAM.gov extract, and compare them with the data at HEAD."""
import argparse
import csv
import hashlib
import io
import re
import subprocess
from datetime import datetime
from itertools import islice
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
STORE = Path("/Volumes/johnpswan/work/GAC/polymer-atlas/atlas-store")
LABEL = "claude-code smithers-ravenna-lab-2026-12-26"
READ = "2026-12-26"
PDF = "raw/lab-finder/2026-12-23-smithers/ravenna-scope-0363-03.pdf"
SAM = "raw/sam/2026-11-22-archive-snapshot/raw/SAM_PUBLIC_UTF-8_MONTHLY_V2_20261101_408dc50804f5434894ba3cc3ed4b914b.dat"
SAM_ROW = 172391
DOCUMENT = ("https://customer.a2la.org/index.cfm?event=directory.getDocument&accreditationPID=0D142F31-2E26-45BD-903A-33D29121CF0E"
            "&documentPID=DEB68BB9-98EB-4846-B50C-47C511AA5F84")
DIRECTORY = "https://customer.a2la.org/index.cfm?event=directory.detail&labPID=5204F2E7-2DFF-472E-B0D7-E4790A1D7E40"
FILES = {"sites": "data/sites_OH.csv", "evidence": "data/evidence_sites_OH.csv", "accreditations": "data/lab_accreditations.csv",
         "methods": "data/test_methods.csv", "scopes": "data/accreditation_scope_methods.csv", "basis": "data/value_basis.csv"}
LISTED = 81  # test and method pairs counted by eye on the certificate: 56 on page 1, 25 on page 2
PREFIX = re.compile(r"(ASTM|CMVSS|FMVSS|NOM|ECE Regulation|SAE|ABNT NBR|SFI|ISO|Ford CETP|GMW)[ -]*")


def require(ok, why):
    if not ok:
        raise SystemExit("REFUSED: " + why)


def git(*args):
    return subprocess.run(["git", "-C", str(ROOT), *args], capture_output=True, check=True).stdout.decode()  # line endings kept as they are


def rows(text):
    return list(csv.DictReader(io.StringIO(text)))


def standards(cell):
    """'ASTM F551; CMVSS -109, -119' -> [(code, restriction)]. A number without a name takes the name before it."""
    out = []
    for item in cell.split(";"):
        name = None
        for part in item.split(","):
            part = re.sub(r"\s+", " ", part).strip()
            if m := PREFIX.match(part):
                name, part = m[1], part[m.end():]
            require(name, f"no standard named: {part!r}")
            if name == "ECE Regulation":
                part = re.sub(r"^(-?)R(?=\d)", r"\1", part)  # R106 is Regulation 106
            m = re.fullmatch(r"-?([A-Z0-9][A-Za-z0-9.-]*)(?: (Annex \d+)| \((.+)\))?", part)
            require(m, f"standard not read: {part!r}")
            out.append((name + ("" if name == "GMW" else " ") + m[1], m[2] or m[3] or ""))
    return out


def certificate(text):
    """The header and every (page, test, standard, restriction) the certificate prints. Contact lines are never read."""
    head = re.search(r"SCOPE OF ACCREDITATION TO (ISO/IEC 17025:2017)\s+(\S.*)\n\s*(\S.*)\n\s*(\d.*)\n\s*(\S.*), ([A-Z]{2}) (\d{5})\n", text)
    require(head, "certificate header not read")
    dates = re.search(r"\n\s*([A-Z]+)\s*\n\s*Valid To: (\w+ \d+, \d{4})\s+Certificate Number: (\d{4}\.\d{2})", text)
    foot = set(re.findall(r"\(A2LA Cert\. No\. (\S+)\) (\d\d/\d\d/\d{4})", text))
    covers = re.search(r"\n\s*this laboratory to perform the following tests on (\S.*):\n", text)
    require(dates and len(foot) == 1 and covers, "certificate dates or limit not read")
    (number, scope), = foot
    require(number == dates[3], "two certificate numbers")
    tests = []
    for page, body in enumerate(text.split("\f")[:2], 1):
        body = re.search(r"\nTest:\s+Test Method\(s\):\n(.*?)\(A2LA Cert\. No\.", "\n" + body, re.S)
        require(body, f"page {page}: no list of tests")
        for block in re.split(r"\n\s*\n", body[1]):
            left, right = [], []
            for line in block.splitlines():
                name, cell = re.fullmatch(r"(\S.*?)?(?:\s{2,}(\S.*))?\s*", line).groups()
                if name and not cell and not right:
                    continue  # a section heading
                left += [name] if name else []
                right += [cell] if cell else []
            require(bool(left) == bool(right), f"page {page}: a test without a method")
            tests += [(str(page), " ".join(left), *s) for s in standards(" ".join(right))] if left else []
    iso = lambda s, f: datetime.strptime(s, f).date().isoformat()
    return dict(standard=head[1], operator=head[2].strip(), laboratory=head[3].strip(), street=head[4].strip(), city=head[5], state=head[6],
                zip=head[7], field=dates[1], valid=iso(dates[2], "%B %d, %Y"), number=number, scope=iso(scope, "%m/%d/%Y"),
                covers=covers[1][0].upper() + covers[1][1:], tests=tests)


def build(base, cert, sam):
    """{table: rows to append}, from the certificate, the SAM.gov row and the base revision."""
    old = {k: rows(v) for k, v in base.items()}
    top = lambda table, key: max(int(r[key][-6:]) for r in old[table])
    require((sam[11], sam[15], sam[16], sam[17], sam[18], sam[19]) == ("SMITHERS MSE INC.", "1150 N FREEDOM ST", "", "RAVENNA", "OH", "44266"),
            "the SAM.gov row is not this lab")
    require((sam[5].strip(), sam[121].strip()) == ("A", "E&Y"), "the SAM.gov row is not active or not E&Y sourced")
    require((cert["street"], cert["city"], cert["state"], cert["zip"]) == ("1150 North Freedom Street", "Ravenna", "OH", "44266"),
            "the certificate names another street")
    updated = f"{sam[9][:4]}-{sam[9][4:6]}-{sam[9][6:]}"  # field 8 is the expiry date, 9 the last update
    require(not any(re.match(r"1150 n(orth|\.)? freedom", r["street_address"].lower()) for r in old["sites"]), "a site already holds this street")
    site = f"SITE-{top('all_sites', 'site_id') + 1:06d}"
    ev = top("all_evidence", "evidence_id")
    lac = f"LAC-{top('accreditations', 'accreditation_id') + 1:06d}"
    held = {(r["standard_code"], r["name"]): r["method_id"] for r in old["methods"]}
    tst, lsm = top("methods", "method_id"), top("scopes", "scope_method_id")
    sam_ref = f"SAM.gov public extract 2026-11-01, UEI {sam[0]}, last updated {updated} ({SAM}@{SAM_ROW})"
    sam_quote = (f"SAM.gov physical address; quote: legal_name: {sam[11]}; physical_address: {sam[15]}, {sam[17]}, {sam[18]} {sam[19]}; "
                 "sam_extract_code: A; evs_source: E&Y")
    a2la_ref = f"A2LA certificate {cert['number']}, scope dated {cert['scope']}, valid to {cert['valid']} ({PDF})"
    a2la_quote = (f"accredited tests; quote: operator: {cert['operator']}; address: {cert['street']}, "
                  f"{cert['city']}, {cert['state']} {cert['zip']}; field: {cert['field']}; test: {cert['tests'][0][1]}")
    new = {k: [] for k in FILES}
    new["sites"] = [dict(
        site_id=site, org_id="ORG-000047", site_name="Smithers — Ravenna", site_type="lab_testing", city="Ravenna", state="OH", zip="44266",
        county="Portage", ring_primary="3", processes="testing_lab", naics_primary="541380", naics_primary_source_type="researcher_inferred", naics_confidence="medium",
        operating_status="unknown", verification_tier="C", last_verified=READ, created_by=LABEL,
        sources=f"A2LA certificate {cert['number']} ({DOCUMENT}); SAM.gov public extract 2026-11-01, UEI {sam[0]}",
        notes=f"Tire and wheel test lab. A2LA certificate {cert['number']}, scope dated {cert['scope']}, valid to {cert['valid']}, lists its tests. "
              f"County from the Census geocoder, exact match on the street, {READ}.",
        street_address=cert["street"], latitude="41.176761612381", longitude="-81.231070859617", geocode_precision="address_interpolated",
        county_source="physical_address", country="US")]
    for i, (claim, cls, ref, quote, day, effect, role) in enumerate((
            ("existence", "government_filing", sam_ref, sam_quote, updated, "supports_A", ""),
            ("address", "government_filing", sam_ref, sam_quote, updated, "supports_A", "physical"),
            ("scope", "registry", a2la_ref, a2la_quote, READ, "supports_B", "")), ev + 1):
        new["evidence"].append(dict(evidence_id=f"EVD-{i:06d}", record_table="sites", record_id=site, claim_type=claim, claim_detail=quote,
                                    source_class=cls, source_ref=ref, observed_date=day, tier_effect=effect, created_by=LABEL, address_role=role))
    new["accreditations"] = [dict(
        accreditation_id=lac, site_id=site, accreditor="A2LA", certificate_number=cert["number"], standard=cert["standard"], scope_date=cert["scope"],
        valid_to=cert["valid"], source_ref=DOCUMENT, observed_date=READ, created_by=LABEL, commercial_code="C1", commercial_source=DIRECTORY,
        commercial_observed_date=READ)]
    for page, name, code, restriction in cert["tests"]:
        if (code, name) not in held:
            tst += 1
            held[code, name] = f"TST-{tst:06d}"
            new["methods"].append(dict(method_id=held[code, name], standard_code=code, name=name, family="Tire and wheel", source_ref=DOCUMENT,
                                       observed_date=READ, created_by=LABEL))
        lsm += 1
        new["scopes"].append(dict(scope_method_id=f"LSM-{lsm:06d}", accreditation_id=lac, method_id=held[code, name], material=cert["covers"],
                                  restrictions=restriction, page=page, created_by=LABEL))
    new["basis"] = [dict(record_table="sites", record_id=site, field="processes", value="testing_lab", basis="not_yet_checked")]
    require(len(cert["tests"]) == len(new["scopes"]) == LISTED, f"{len(cert['tests'])} test and method pairs read, not {LISTED}")
    return new


def appended(text, new):
    out = io.StringIO()
    w = csv.DictWriter(out, text.partition("\n")[0].strip().split(","), restval="", lineterminator="\n")
    w.writerows(new)
    return text + out.getvalue()


def compare(base, head, new):
    for table in FILES:
        require(head[table] == appended(base[table], new[table]), f"{FILES[table]} differs from a rebuild")


def manifest(text):
    out = [line.partition("  ")[::2] for line in text.splitlines()]
    require([path for _, path in out] == [PDF, SAM], "INPUTS.sha256 must list the certificate and the SAM.gov extract, once each")
    return out


def stored(store):
    for want, path in manifest((HERE / "INPUTS.sha256").read_text()):
        with (store / path).open("rb") as f:
            require(hashlib.file_digest(f, "sha256").hexdigest() == want, path + " does not match its checksum")
    text = subprocess.run(["pdftotext", "-layout", str(store / PDF), "-"], capture_output=True, text=True, check=True).stdout
    with (store / SAM).open("rb") as f:
        sam = next(islice(f, SAM_ROW, None)).decode().split("|")
    return text, sam


def plants(base, head, text, sam):
    """Each planted error must be refused."""
    good = build(base, certificate(text), sam)
    def altered(table, column, value):
        rows_ = [dict(r) for r in good[table]]
        rows_[-1][column] = value
        return lambda: compare(base, base | {k: appended(base[k], rows_ if k == table else good[k]) for k in FILES}, good)
    def source(old, new):
        require(old in text, f"the planted error changes nothing: {old!r}")
        return lambda: compare(base, head, build(base, certificate(text.replace(old, new)), sam))
    sums = (HERE / "INPUTS.sha256").read_text().splitlines(keepends=True)
    cases = [
        lambda: manifest(""), lambda: manifest(sums[0]), lambda: manifest(sums[1]), lambda: manifest("".join(sums + sums[:1])),
        altered("sites", "operating_status", "active"), altered("sites", "processes", ""), altered("basis", "basis", "stated"),
        altered("scopes", "material", ""), source("vehicles and automotive components and systems", "vehicles"),
        source("ASTM F551", "ASTM RF551"), source("GMW14996", "GMWR14996"),
        lambda: compare(base, head | {"scopes": head["scopes"].replace("\n", "\r\n")}, good),
        altered("sites", "county", "Summit"), altered("sites", "street_address", "1300 North Freedom Street"), altered("evidence", "claim_detail", "x"),
        altered("accreditations", "valid_to", "2029-03-31"), altered("methods", "standard_code", "GMW15000"), altered("scopes", "page", "1"),
        source("1150 North Freedom", "1300 North Freedom"), source("March 31, 2028", "March 31, 2027"), source("05/21/2026", "05/21/2025"),
        source("Number: 0363.03", "Number: 0363.01"), source("GMW14999", ""), source("SAE J1561", "SAE J1562"), source("SFI 35.3", ""),
        source("(Impact)", "(Radial)"), source("ISO 18164, 28580", "ISO 18164"),
        lambda: build(base, certificate(text), sam[:15] + ["1300 N FREEDOM ST"] + sam[16:]), lambda: build(base, certificate(text), sam[:5] + ["E"] + sam[6:]),
        lambda: build(head | {"all_sites": head["sites"], "all_evidence": head["evidence"]}, certificate(text), sam),
        lambda: compare(base, head | {"scopes": head["scopes"].rpartition("LSM-")[0]}, good)]
    for i, case in enumerate(cases, 1):
        try:
            case()
        except SystemExit:
            continue
        raise SystemExit(f"planted error {i} passed")
    return len(cases)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--base", required=True, help="the revision before this batch")
    ap.add_argument("--store", type=Path, default=STORE)
    ap.add_argument("--apply", action="store_true", help="write the rows to the working tree")
    a = ap.parse_args()
    show = lambda ref, path: git("show", f"{ref}:{path}")
    base = {k: show(a.base, p) for k, p in FILES.items()}
    for table, pattern in (("all_sites", "sites"), ("all_evidence", "evidence")):  # ids come from the highest in every shard
        key = {"sites": "site_id", "evidence": "evidence_id"}[pattern]
        ids = re.findall(rf"^data/{pattern}_[^:]*:((?:SITE|EVD)-\d{{6}}),", "\n".join(
            line.partition(":")[2] for line in git("grep", "-E", "^(SITE|EVD)-[0-9]{6},", a.base, "--", f"data/{pattern}_*.csv").splitlines()), re.M)
        base[table] = key + "\n" + "\n".join(ids) + "\n"
    text, sam = stored(a.store)
    new = build(base, certificate(text), sam)
    if a.apply:
        for table, path in FILES.items():
            (ROOT / path).write_bytes(appended(base[table], new[table]).encode())
        return print({k: len(v) for k, v in new.items()})
    head = {k: show("HEAD", p) for k, p in FILES.items()}
    compare(base, head, new)
    print(f"PASS: {', '.join(f'{len(v)} {k}' for k, v in new.items())} rebuilt from 2 stored files; {plants(base, head, text, sam)} planted errors refused")


if __name__ == "__main__":
    main()
