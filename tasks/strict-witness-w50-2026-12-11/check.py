"""Replay the two W50 leads and verify that neither entered the evidence ledger."""
import argparse
import csv
from datetime import date
import hashlib
import io
from pathlib import Path
import subprocess
import sys
import tempfile
import zipfile

ROOT = Path(__file__).resolve().parents[2]
TASK = "tasks/strict-witness-w50-2026-12-11"
BASE = "ccd3fe733493dc7675a049893fa9ef6165348435"
RECHECK = "tasks/strict-repair-2026-12-01/RECHECK-2026-12-02.csv"
SEAL = "538bebb0a20a30192167ae8cb87bb08e1996fcbb4f853948adb6119b11a1fa9b"
SHARD = "data/evidence_sites_OH.csv"
FILES = {"README.md", "INPUTS.sha256", "HELD.csv", "CLAIMS_CHECKED.csv", "check.py"}


def require(ok, why):
    if not ok:
        raise SystemExit(why)


def git(*args, **options):
    p = subprocess.run(["git", *args], cwd=ROOT, stderr=subprocess.PIPE, **options)
    require(not p.returncode and not p.stderr, f"git {args[0]} failed or warned: {p.stderr.decode()}")
    return p.stdout


def read(*args):
    return git(*args, stdout=subprocess.PIPE)


def names(*args):
    return read(*args).decode().removesuffix("\0").split("\0")


def show(path, ref="HEAD"):
    return read("show", f"{ref}:{path}")


def scan(folder):
    require(not read("status", "--porcelain", "-z", "--untracked-files=all"), "dirty tree")
    mb = read("merge-base", BASE, "HEAD").decode().strip()
    require(mb == BASE, "wrong base")
    queue = "tasks/QUEUE.md"
    delta = set(names("diff", "--name-only", "--no-renames", "-z", f"{mb}..HEAD"))
    require(delta == {queue} | {f"{TASK}/{f}" for f in FILES}, "unexpected delta outside the hold packet")
    lines = show(queue).splitlines(keepends=True)
    claims = [line for line in lines if line.startswith(b"- [ ] `claimed:atlas-1211-w50 2026-12-11` ")]
    require(len(claims) == 1 and b"".join(l for l in lines if l not in claims) == show(queue, mb),
            "unexpected queue delta")
    tree = names("ls-tree", "-rz", "HEAD")
    paths, objects = [], []
    for item in tree:
        meta, path = item.split("\t", 1)
        mode, kind, oid = meta.split()
        require(mode in {"100644", "100755"} and kind == "blob", f"unsupported mode: {path}")
        paths.append(path)
        objects.append(oid)
    # Read every blob using length framing, including binary non-Python files.
    searched = set(names("grep", "-lIz", "-e", "", "HEAD", "--", "*.py"))
    nonempty = set()
    with tempfile.TemporaryFile() as stream:
        git("cat-file", "--batch", input="".join(o + "\n" for o in objects).encode(), stdout=stream)
        stream.seek(0)
        for path, oid in zip(paths, objects):
            actual, kind, size = stream.readline().decode().split()
            data = stream.read(int(size))
            require(actual == oid and kind == "blob" and len(data) == int(size) and stream.read(1) == b"\n",
                    f"incomplete blob: {path}")
            if path.endswith(".py"):
                require(b"\0" not in data, f"binary Python: {path}")
                if data:
                    nonempty.add("HEAD:" + path)
                compile(data.decode("utf-8-sig"), path, "exec")
            if path.startswith("scripts/") and path.endswith(".py"):
                dst = folder / path
                dst.parent.mkdir(parents=True, exist_ok=True)
                dst.write_bytes(data)
        require(not stream.read(1) and nonempty == searched, "partial Python search")
    print(len(paths), "HEAD blobs read,", len(nonempty), "nonempty Python files checked")


def checked_rows(reader, expected=None):
    header = next(reader, [])
    require(header and all(k.strip() for k in header) and len(header) == len(set(header)),
            "invalid CSV header: missing, blank or duplicate column")
    if expected is not None:
        require(header == list(expected), "unexpected packet columns")
    for row in reader:
        require(len(row) == len(header), f"wrong CSV width at line {reader.line_num}")
        yield dict(zip(header, row))


def rows(data, expected=None):
    reader = csv.reader(io.StringIO(data.decode(), newline=""), strict=True)
    return list(checked_rows(reader, expected))


def filings(store, manifest, locator):
    path, member_line = locator.split("!")
    member, line = member_line.rsplit(":", 1)
    source = store / path
    require(source.is_file(), f"missing or changed source: {path}")
    data = source.read_bytes()
    require(hashlib.sha256(data).hexdigest() == manifest[path], f"missing or changed source: {path}")
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        require(z.namelist() == [member], "unexpected ITA member")
        with io.TextIOWrapper(z.open(member), encoding="utf-8-sig", newline="") as raw:
            reader = csv.reader(raw, strict=True)
            found = [(i, r) for i, r in enumerate(checked_rows(reader), 1) if reader.line_num == int(line)]
    require(len(found) == 1, "missing or duplicated physical line")
    return found[0]


def replay(gate, store):
    blob = show(TASK + "/INPUTS.sha256")
    require(hashlib.sha256(blob).hexdigest() == SEAL, "input manifest changed")
    manifest = {path: digest for digest, path in (l.split("  ", 1) for l in blob.decode().splitlines())}
    leads = [r for r in rows(show(RECHECK, BASE)) if r["binds"] == "Y"]
    require(len(leads) == 6 and {r["second witness path"].split("!")[0] for r in leads} == manifest.keys(),
            "incomplete recheck")
    def records(pattern):
        return [r for p in names("ls-tree", "-rz", "--name-only", "HEAD", "data")
                if Path(p).match(pattern) and not p.endswith("_all.csv") for r in rows(show(p))]
    idx = gate.Index(records("sites_*.csv"), records("organizations_*.csv"), rows(show("data/ecosystem.csv")))
    prior = show(SHARD, BASE)
    require(show(SHARD) == prior, "changed original evidence")
    checked, holds = [], []
    today = date.today()
    for eid, sid, tier in (("EVD-483006", "SITE-000042", "C"), ("EVD-483115", "SITE-000610", "U")):
        original, = [r for r in rows(prior) if r["evidence_id"] == eid]
        site = idx.sites[sid]
        require(original["record_id"] == sid and original["claim_type"] == "address"
                and site["verification_tier"] == tier, "changed record or claim")
        group = [r for r in leads if r["evidence_id"] == eid and r["record_id"] == sid]
        locator, = {r["second witness path"] for r in group}
        ordinal, raw = filings(store, manifest, locator)
        year, name = raw["year_filing_for"], raw["company_name"]
        street, city, state, zipcode = [raw[k] for k in ("street_address", "city", "state", "zip_code")]
        fields = ["state", "street_address", "zip"] if tier == "C" else ["city", "state", "zip"]
        require([r["field"] for r in group] == fields and not gate.strict_operator_reason(
            [name], site["org_id"], idx, "sites", sid), "wrong grain or operator")
        for r in group:
            key = r["field"]
            require(site[key] == r["value"] == raw["zip_code" if key == "zip" else key], f"{sid}: {key}")
            checked.append(dict(table="sites", record_id=sid, field=key, verdict="held", evidence_id=""))
        # Supply the full printed location to test the address gate. No Avon street enters the ledger.
        src = f'OSHA ITA Form 300A CY{year} ITA record id {raw["id"]}; establishment id {raw["establishment_id"]}'
        scope = "street, state and ZIP only" if tier == "C" else "place only"
        trial = dict(original, source_ref=src, source_class="government_filing", observed_date=today.isoformat(),
                     claim_detail=f"{scope}; quote: {name}, {street}, {city}, {state} {zipcode}",
                     notes=f"Second witness for {eid}", _at=locator)
        require(gate.strict_filing_date(trial, "osha_ita")[0] == year + "-12-31"
                and not gate.strict_citation_reason(trial, "osha_ita"), "wrong filing or year")
        verdict, = gate.judge_all([trial], idx, strict_as_of=today)
        reason = verdict["reason"].split(";")[0]
        if tier == "C":
            require((site["city"], city) == ("Akron", "Copley") and reason == "strict:b:city_differs",
                    "unexpected locality verdict")
        else:
            require(not site["street_address"] and reason == "record_no_street", "unexpected street verdict")
            require(not gate.strict_age_reason(trial, "osha_ita", date(2026, 12, 31))
                    and gate.strict_age_reason(trial, "osha_ita", date(2027, 1, 1)) == "older_than_10y",
                    "CY2016 boundary")
        require(verdict["verdict"] == "FAIL", "review eligibility again")
        print(sid, year, "CSV record", ordinal, "FAIL", reason, "age on", today,
              gate.strict_age_reason(trial, "osha_ita", today) or "within window")
        holds.append(dict(original_id=eid, site_id=sid, fields=";".join(fields), year=year, operator=name,
                          filing_id=raw["id"], establishment_id=raw["establishment_id"], locator=locator, reason=reason))
    require(rows(show(TASK + "/HELD.csv"), holds[0]) == holds, "held witness mismatch")
    require(rows(show(TASK + "/CLAIMS_CHECKED.csv"), checked[0]) == checked, "claim set mismatch")
    print("PASS: both filing replays, six held fields, 0 admissions, unchanged data")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--store", type=Path, required=True)
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as tmp:
        scan(Path(tmp))
        sys.path.insert(0, str(Path(tmp) / "scripts"))
        import check_evidence_binding
        replay(check_evidence_binding, args.store)
