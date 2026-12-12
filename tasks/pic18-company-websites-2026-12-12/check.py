"""Replay two organization website fills against live, archived and supporting pages."""
if not __debug__:
    raise SystemExit("Run without -O")

import argparse
from copy import deepcopy
from datetime import date
import json
from pathlib import Path
import runpy
import subprocess

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
TASK = HERE.relative_to(ROOT).as_posix()
BASE = "8b22ade88ed18673dca65e74a5302688a19c13d4"
DAY = "2026-12-12"
LABEL = "codex " + HERE.name
SEAL = "4503fa468dab0d6b8a728c92ad385b79b138062cbaf257d4ec4c6bfa8d4078b3"
old = runpy.run_path(str(HERE.parent / "pic18-operator-pages-2026-12-11/check.py"))
git, parse, require, sha, unique, csv_bytes, gate, prior, reject = (
    old[k] for k in ("git", "parse", "require", "sha", "unique", "csv_bytes", "gate", "prior", "reject"))
from atlas import reserved_ids
from matching import same_street

ORGS, EVIDENCE, LINKS = "data/organizations_OH.csv", "data/evidence_organizations_OH.csv", "data/archive_links.csv"
XL, TEMP = "ORG-001982", "ORG-001441"
CASES = {
    XL: ("1982c", "EVD-483450", "https://www.xlpatternshop.com/", "XL Pattern Shop, Inc.",
         "SITE-001976", "242 N Kansas Rd", "Orrville", "44667"),
    TEMP: ("1441usa", "EVD-483451", "https://www.howmet.com/united-states/", "Tempcraft Corporation",
           "SITE-001490", "3960 South Marginal Road", "Cleveland", "44114"),
}
GROUP = (" Group website (Howmet Aerospace). The label Cleveland (Tempcraft) matches Tempcraft Corporation"
         " at 3960 South Marginal Road in EVD-483108 and Howmet’s AS9100 certificate, p. 3."
         " Both listings describe investment casting design/manufacture under different headings"
         " (Howmet Engine Systems in the archive, Engine Products on 2026-12-12)."
         " Navigation only. No current production or tooling claim.")


def checked_bytes(r, raw):
    require(raw and sha(raw) == r["sha256"], "missing or changed source " + r["key"])
    return raw


def fresh_howmet(text):
    # Two JavaScript variables changed between reads with identical main text.
    require(sha(text.encode()) == "db5b02c55c5acaa0e097ed633df32b69325e1ce3676fb2a5589ee548b546b9e8",
            "changed Howmet main text")


def inputs(saved):
    manifest = (HERE / "INPUTS.sha256").read_bytes()
    require(sha(manifest) == SEAL, "source list changed")
    catalog = prior["inputs"](manifest, ROOT)[TASK + "/CAPTURES.csv"]
    records = unique(parse(catalog), lambda r: r["key"], "capture")
    for key, r in records.items():
        require(r["observed_date"] == DAY, "wrong read date")
        if saved is None:
            raw = gate.fetch_url(r["url"])
        else:
            meta = json.loads((saved / (key + ".json")).read_bytes())
            raw = (saved / (key + ".bin")).read_bytes()
            require(meta["url"] == r["url"] and meta["when"][:10] == DAY and meta["sha256"] == r["sha256"]
                    and meta["size"] == len(raw), "wrong receipt " + key)
        if saved is None and key == "1441usa":
            require(raw and r["record_id"] == TEMP and r["url"] == CASES[TEMP][2], "wrong Howmet source")
            fresh_howmet(gate.capture_text(raw))
            r["body"] = raw
        else:
            r["body"] = checked_bytes(r, raw)
    return records


def identity(oid, org, site):
    _, _, _, legal, sid, street, city, code = CASES[oid]
    require(org["org_id"] == site["org_id"] == oid and org["legal_name"] == legal and not org["website"]
            and org["verification_tier"] == "B" and org["hq_city"] == site["city"] == city
            and org["hq_state"] == site["state"] == "OH" and site["site_id"] == sid and site["zip"] == code
            and same_street(site["street_address"], street) and site["operating_status"] == "active",
            "wrong organization or Ohio location")
    require(org["ultimate_parent_name"] == ("Howmet Aerospace" if oid == TEMP else ""), "parent mismatch")


def passage(oid, r, text):
    quote, start = r["quote"], int(r["quote_offset"])
    require(r["record_id"] == oid and text.count(quote) == 1 and text.startswith(quote, start),
            "wrong identity, passage or offset")
    if oid == XL:
        require("Orrville, OH" in quote and "XL Pattern Shop" in quote
                and "242 N Kansas Rd, Orrville, OH 44667" in text, "Orrville address")
    else:
        segment = "Howmet Engine Systems" if r["key"].endswith("-archive") else "Email Engine Products"
        require(quote == "Cleveland (Tempcraft) 3960 South Marginal Road Cleveland, OH 44114 United States"
                and f"{quote} {segment} Products: Design/Manufacture of Investment Castings Cleveland" in text,
                "Tempcraft activity must be within its own listing")


def project(saved):
    records = inputs(saved)
    base = gate.Index.load(BASE)
    idx = deepcopy(base)
    original = git("show", f"{BASE}:{ORGS}")
    orgs = unique(parse(original), lambda r: r["org_id"], "Ohio organizations")
    held = unique(gate.rows(BASE, "evidence_*.csv"), lambda r: r["evidence_id"], "evidence")
    links = unique(gate.rows(BASE, "archive_links.csv"), lambda r: r["evidence_id"], "archive")
    used = held.keys() | links.keys() | reserved_ids(ROOT / "tasks")["EVD"]
    first = 1 + max(int(i[4:]) for i in used)
    builder = gate.builder_family((HERE / "README.md").read_bytes())
    require(builder == "openai", "builder")
    cert = records["1441cert"]
    page = subprocess.check_output(["pdftotext", "-raw", "-f", "3", "-l", "3", "-", "-"], input=cert["body"])
    epa = held["EVD-483108"]
    require(cert["record_id"] == TEMP and epa["record_id"] == TEMP and epa["source_class"] == "registry"
            and "TEMPCRAFT CORPORATION; 3960 S MARGINAL RD, CLEVELAND, OH 44114" in epa["claim_detail"]
            and "Howmet Aerospace Tempcraft Corporation 3960 South Marginal Road Cleveland Ohio 44114-5096 USA"
            in " ".join(page.decode().split()), "Tempcraft identity bridge")
    evidence, archives, proofs, claims = [], [], [], []
    for n, (oid, (key, eid, website, _, sid, *_)) in enumerate(CASES.items(), first):
        org, site = orgs[oid], base.sites[sid]
        require(eid == f"EVD-{n:06}", "allocation")
        identity(oid, org, site)
        reject("other company", identity, oid, orgs[TEMP if oid == XL else XL], site)
        reject("city", identity, oid, org, dict(site, city="Akron"))
        reject("overwriting", identity, oid, dict(org, website=website), site)
        reject("wrong parent", identity, oid, dict(org, ultimate_parent_name="Other"), site)
        live, arc = records[key], records[key + "-archive"]
        stamp, _, source = gate.ARCHIVE_RE.fullmatch(arc["url"]).groups()
        captured = date(int(stamp[:4]), int(stamp[4:6]), int(stamp[6:8])).isoformat()
        require(source == live["url"] and gate.website_domain_matches(source, website)
                and live["quote"] == arc["quote"], "page pair")
        for r in (live, arc):
            text = gate.capture_text(r["body"])
            passage(oid, r, text)
            reject("changed capture", checked_bytes, r, r["body"] + b" ")
            reject("missing quote", passage, oid, r, text.replace(r["quote"], ""))
            if oid == TEMP:
                reject("adjacent plant", passage, oid, r, text.replace("Products: Design", "Other Products: Design"))
            if r["key"] == "1441usa":
                reject("other main text", fresh_howmet, text + " changed")
        org["website"] = idx.orgs[oid]["website"] = website
        if oid == TEMP:
            org["notes"] += GROUP
        detail = f"Organization website verified on the live page, identical wording in Wayback capture {captured}"
        ev = dict(evidence_id=eid, record_table="organizations", record_id=oid, claim_type="existence",
                  claim_detail=detail + "; quote: " + live["quote"], source_class="own_site", source_ref=source,
                  observed_date=DAY, tier_effect="supports_B", created_by=LABEL, address_role="",
                  notes="Howmet Aerospace group site. Abbreviated label for Tempcraft Corporation."
                  if oid == TEMP else "Company site. No change to scope.")
        link = dict(evidence_id=eid, archive_ref=arc["url"].replace("id_/", "/", 1), captured_at=captured,
                    created_by=LABEL)
        proof = dict(evidence_id=eid, record_id=oid, claim_sha256=gate.claim_sha256(ev), capture=arc["url"],
                     capture_date=captured, capture_sha256=arc["sha256"], quote_offset=arc["quote_offset"],
                     verdict="VERIFIED", reader_family="Google Gemini", reader_date=DAY)
        require(gate.judge(ev, idx)[:2] == ("READ_REQUIRED", "mechanics_clear"), "web mechanics")
        fault = gate.proof_problem(proof, ev, idx, base, link, date.fromisoformat(DAY), builder,
                                   {arc["url"]: arc["body"]}.__getitem__, website_witness=True)
        require(not fault, str(fault))
        evidence.append(ev)
        archives.append(link)
        proofs.append(proof)
        claims.append(dict(table="organizations", record_id=oid, field="website", verdict="corrected", evidence_id=eid))
    fills = gate.changed_websites(base, idx)
    require(fills.keys() == CASES.keys() and gate.website_witnesses(fills, idx, evidence)[0]
            == {oid: {case[1]} for oid, case in CASES.items()}, "fresh witnesses required")

    def append(path, rows):
        data = git("show", f"{BASE}:{path}")
        require(data.endswith(b"\n"), "incomplete base")
        return data + csv_bytes(rows, parse(data).fieldnames, with_header=False)

    return {ORGS: csv_bytes(orgs.values(), parse(original).fieldnames), EVIDENCE: append(EVIDENCE, evidence),
            LINKS: append(LINKS, archives), TASK + "/BINDING_PROOF.csv": csv_bytes(proofs, gate.PROOF_COLS),
            TASK + "/CLAIMS_CHECKED.csv": csv_bytes(claims, list(claims[0]))}


def compare(actual, expected):
    require(actual == expected, "website pass delta")


def controls(files):
    for path, old, new in (
        (ORGS, GROUP.encode(), b""), (ORGS, CASES[TEMP][2].encode(), CASES[XL][2].encode()),
        (LINKS, b"20260608142259", b"20260608142258"), (EVIDENCE, b"EVD-483451", b"EVD-483449"),
        (TASK + "/BINDING_PROOF.csv", b"2026-12-12", b"2026-12-11"),
        (TASK + "/CLAIMS_CHECKED.csv", XL.encode(), TEMP.encode())):
        reject(path, compare, files[path].replace(old, new, 1), files[path])
    reject("lost row", compare, files[ORGS].split(b"\n", 2)[-1], files[ORGS])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--saved", type=Path, help="Use sealed .bin and .json responses without network access")
    args = parser.parse_args()
    require(not git("status", "--porcelain", "-z", "--untracked-files=all"), "dirty checkout")
    require(git("merge-base", BASE, "HEAD").decode().strip() == BASE, "wrong base")
    files = project(args.saved)
    controls(files)
    queue = "tasks/QUEUE.md"
    paths = set(files) | {queue} | {TASK + "/" + name for name in (
        "check.py", "README.md", "AUDIT.md", "CAPTURES.csv", "INPUTS.sha256")}
    require(set(git("diff", "--name-only", "--no-renames", "-z", BASE, "HEAD").decode().split("\0")) == paths | {""},
            "unexpected paths")
    for path in paths:
        current = git("show", "HEAD:" + path)
        require(git("ls-tree", "-z", "HEAD", "--", path).startswith(b"100644 blob ")
                and current == (ROOT / path).read_bytes(), "changed or missing blob")
        if path in files:
            compare(files[path], current)
        if path == queue:
            line, = [s for s in current.splitlines(True) if b"claimed:atlas-1211-webpair " in s]
            compare(git("show", f"{BASE}:{queue}"), current.replace(line, b""))
    print("PASS two website fills, live and archive pairs, certificate, evidence, links and full delta")


if __name__ == "__main__":
    main()
