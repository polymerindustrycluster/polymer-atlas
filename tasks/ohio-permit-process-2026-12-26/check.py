"""Rebuild the batch from its base, replay every permit from the store, then plant errors and see each refused.

python3 -B check.py --store STORE [--base REF] [--write]"""
import argparse
import csv
import hashlib
import io
import re
import subprocess
import sys
from collections import Counter
from datetime import date
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import check_evidence_binding as gate  # noqa: E402
from matching import same_street  # noqa: E402

LABEL = f"claude-code {HERE.name}"
SITES, EVIDENCE, BASIS = "data/sites_OH.csv", "data/evidence_sites_OH.csv", "data/value_basis.csv"
FIRST_ID = 485801  # open branch new-plants-1-1225 uses ids up to EVD-485772
AS_OF = date(2026, 12, 26)


def require(ok, why):
    if not ok:
        raise SystemExit(f"FAIL: {why}")


def git(*args):
    return subprocess.run(["git", "-C", str(ROOT), *args], check=True, capture_output=True).stdout


def records(blob):
    return list(csv.DictReader(io.StringIO(blob.decode("utf-8-sig"))))


def local(name):
    return records((HERE / name).read_bytes())


def flat(text):
    return " ".join(text.split())


def iso(us_date):
    m, d, y = us_date.split("/")
    return f"{y}-{int(m):02}-{int(d):02}"


def evidence(values):
    out = []
    for n, v in enumerate(values, FIRST_ID):
        out.append(dict(
            evidence_id=f"EVD-{n}", record_table="sites", record_id=v["site_id"], claim_type="scope",
            claim_detail=f'processes {v["process"]} named in site permit; process excerpt: "{v["excerpt"]}"; quote: permittee: {v["holder"]}; address: {v["address"]}',
            source_class="government_filing",
            source_ref=f"Ohio EPA Air Services eDocument {v['docid']}, permit {v['permit']}, issued {v['issued']}, process PDF p. {v['page']}, premises PDF p. {v['premises_page']}",
            observed_date=v["issued"], tier_effect="supports_C", created_by=LABEL, notes=f"Retrieved {v['retrieved']}.", address_role=""))
    return out


def expected(evs, base):
    """Fill the blank process cells and append the evidence rows; every other byte comes from the base."""
    files = {p: git("show", f"{base}:{p}") for p in (SITES, EVIDENCE)}
    lines = files[SITES].splitlines(keepends=True)
    col = next(csv.reader([lines[0].decode("utf-8-sig")])).index("processes")
    for rid in dict.fromkeys(e["record_id"] for e in evs):
        at = [i for i, x in enumerate(lines) if x.startswith(rid.encode() + b",")]
        require(len(at) == 1, f"{rid} is not one line")
        cells = next(csv.reader([lines[at[0]].decode()]))
        require(cells[col] == "", f"{rid} already holds a process")
        cells[col] = ";".join(sorted(e["claim_detail"].split()[1] for e in evs if e["record_id"] == rid))
        out = io.StringIO()
        csv.writer(out, lineterminator="\n").writerow(cells)
        lines[at[0]] = out.getvalue().encode()
    files[SITES] = b"".join(lines)
    out = io.StringIO()
    csv.DictWriter(out, list(evs[0]), lineterminator="\n").writerows(evs)
    files[EVIDENCE] += out.getvalue().encode()
    return files


def data_problem(want, base, get):
    """Three data files change: two byte for byte as rebuilt, and value_basis.csv by this batch's rows alone."""
    changed = git("diff", "--name-only", base, "HEAD", "--", "data/").decode().split()
    if sorted(changed) != sorted([*want, BASIS]):
        return f"changed files: {changed}"
    if bad := [p for p in want if get(p) != want[p]]:
        return f"differs from the rebuild: {bad}"
    before, after = Counter(git("show", f"{base}:{BASIS}").decode().splitlines()), Counter(get(BASIS).decode().splitlines())
    mine = Counter(f"sites,{e['record_id']},processes,{e['claim_detail'].split()[1]},filing,{e['evidence_id']},{e['observed_date']}" for e in records_of(want))
    return "" if after - before == mine and not before - after else "value_basis.csv changed by other rows"


def records_of(want):
    return [r for r in records(want[EVIDENCE]) if r["created_by"] == LABEL]


def permit_problem(pages, v, receipt, as_of=AS_OF):
    """The premises page names holder, address, permit and dates; the excerpt stands on the cited page; the receipt dates the download."""
    if not all(v[k].isdecimal() and 1 <= int(v[k]) <= len(pages) for k in ("premises_page", "page")):
        return "no such page"
    front = pages[int(v["premises_page"]) - 1]
    street, city, last = v["address"].rsplit(", ", 2)
    if f"{v['holder']} {street} {city}, {last}" not in front:
        return "the holder and address are not on the premises page"
    if f"Permit Number: {v['permit']}" not in front:
        return "the premises page names another permit"
    dates = {k: re.search(k + r" Date: (\d+/\d+/\d{4})", front) for k in ("Issue", "Expiration")}
    if not all(dates.values()) or iso(dates["Issue"][1]) != v["issued"]:
        return "the issue date differs"
    if iso(dates["Expiration"][1]) <= as_of.isoformat():
        return "the permit has expired"
    if not re.search(r"Final (Title V Permit|Permit-to-Install and Operate)", front):
        return "the permit is not final"
    if not v["excerpt"].strip() or v["excerpt"] not in pages[int(v["page"]) - 1]:
        return "the excerpt is not on its page"
    if receipt["fetched_utc"][:10] != v["retrieved"]:
        return "the retrieval date differs from the receipt"
    return ""


def reading_problem(reads, values):
    """Both readers accepted every value that goes in, on these exact words, at every reading; neither accepted two or more known wrong items."""
    wrong = [r for r in reads if r["kind"] == "known wrong"]
    if len(wrong) != 11:
        return "known wrong items missing"
    if any(sum(r[who] == "YES" for r in wrong) >= 2 for who in ("openai", "google")):
        return "a reader accepted too many known wrong items"
    for v in values:
        hit = [r for r in reads if r["kind"] == "value" and (r["site_id"], r["docid"], r["process"]) == (v["site_id"], v["docid"], v["process"])]
        if not hit or any((r["openai"], r["google"], r["excerpt"]) != ("YES", "YES", v["excerpt"]) for r in hit):
            return f"{v['site_id']} {v['process']} was not accepted by both readers"
    return ""


def one_plant_problem(sites, values):
    by_id = {s["site_id"]: s for s in sites}
    for v in values:
        here = by_id[v["site_id"]]
        if here["operating_status"] != "active":
            return f"{v['site_id']} is not active"
        if other := [s["site_id"] for s in sites if s["site_id"] != v["site_id"] and s["city"] == here["city"] and same_street(s["street_address"], here["street_address"])]:
            return f"{v['site_id']} shares its street with {other}"
    return ""


def gate_verdicts(evs, base):
    for e in evs:
        e["_at"] = EVIDENCE
    out = {v["evidence_id"]: v for v in gate.judge_all(evs, gate.Index.load(), strict_as_of=AS_OF)}
    extra = gate.check_address_routes(list(out.values()), {e["evidence_id"]: e for e in evs}, gate.Index.load(), gate.Index.load(base), [], None, evs)
    return [out[e["evidence_id"]]["verdict"] for e in evs], extra


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--store", type=Path, required=True)
    p.add_argument("--base", help="commit the batch builds on (default: where it left origin/main)")
    p.add_argument("--write", action="store_true", help="write the two data files, then run scripts/value_basis.py")
    a = p.parse_args()
    base = a.base or git("merge-base", "origin/main", "HEAD").decode().strip()
    values, reads = local("values.csv"), local("READS.csv")
    evs = evidence(values)
    want = expected(evs, base)
    if a.write:
        for f, blob in want.items():
            (ROOT / f).write_bytes(blob)
        return

    head = lambda f: git("show", f"HEAD:{f}")  # noqa: E731
    listed = dict(reversed(x.split("  ")) for x in (HERE / "INPUTS.sha256").read_text().splitlines())
    pdf = {Path(f).stem.split("_")[1]: f for f in listed if f.endswith(".pdf")}
    require(set(pdf) == {v["docid"] for v in values}, "INPUTS.sha256 does not list exactly the cited permits")
    stored = {f: (a.store / f).read_bytes() for f in listed}
    for f, raw in stored.items():
        require(hashlib.sha256(raw).hexdigest() == listed[f], f"{f} changed in the store")
    log = [f for f in listed if f.endswith("/RECEIPT.csv")]
    require(len(log) == 1 and len(listed) == len(pdf) + 1, "INPUTS.sha256 must list the permits and one RECEIPT.csv")
    receipts = {r["file"]: r for r in records(stored[log[0]])}
    pages, got = {}, {}
    for doc, f in pdf.items():
        got[doc] = receipts[Path(f).name]
        require(got[doc]["sha256"] == listed[f] and got[doc]["url"].endswith(f"?docid={doc}"), f"the receipt for {f} differs")
        text = subprocess.run(["pdftotext", "-layout", "-", "-"], input=stored[f], check=True, capture_output=True).stdout.decode()
        pages[doc] = [flat(x) for x in text.removesuffix("\f").split("\f")]
    sites = records(head(SITES))
    for problem in (data_problem(want, base, head), *(permit_problem(pages[v["docid"]], v, got[v["docid"]]) for v in values), reading_problem(reads, values), one_plant_problem(sites, values)):
        require(not problem, problem)
    verdicts, extra = gate_verdicts(evs, base)
    require(verdicts == ["PASS"] * len(evs) and not extra, f"merge check: {list(zip([e['evidence_id'] for e in evs], verdicts))} {extra}")

    # Planted errors: each one must be refused, for the reason named.
    v, first = values[0], pages[values[0]["docid"]]
    planted = lambda **change: permit_problem(first, v | change, got[v["docid"]])  # noqa: E731
    reread = lambda **change: reading_problem([r | change if r["process"] == v["process"] else r for r in reads], values)  # noqa: E731
    lost = {SITES: b"".join(head(SITES).splitlines(keepends=True)[:-1])}
    basis = {BASIS: head(BASIS) + b"sites,SITE-000001,processes,calendering,filing,EVD-1,2026-01-01\n"}
    twice = {BASIS: head(BASIS) + next(x for x in head(BASIS).splitlines(keepends=True) if evs[0]["evidence_id"].encode() in x)}
    tests = {
        "a neighbour row lost": "rebuild" in data_problem(want, base, lambda f: lost.get(f) or head(f)),
        "an extra basis row": "other rows" in data_problem(want, base, lambda f: basis.get(f) or head(f)),
        "a basis row twice": "other rows" in data_problem(want, base, lambda f: twice.get(f) or head(f)),
        "another holder": "holder" in planted(holder="Acme Plastics"),
        "another street": "holder" in planted(address="1" + v["address"]),
        "another permit number": "another permit" in planted(permit="P0000001"),
        "another issue date": "issue date" in planted(issued="2001-01-01"),
        "an expired permit": "expired" in permit_problem(first, v, got[v["docid"]], date(2040, 1, 1)),
        "a draft": "not final" in permit_problem([x.replace("Final", "Draft") for x in first], v, got[v["docid"]]),
        "an excerpt on another page": "excerpt" in planted(page="1"),
        "a page past the end": "no such page" in planted(page="999"),
        "a negative page": "no such page" in planted(page="-5"),
        "a blank excerpt": "excerpt" in planted(excerpt=""),
        "another retrieval date": "retrieval" in planted(retrieved="2026-12-26"),
        "invented words": "excerpt" in planted(excerpt="rotational molding oven"),
        "one reader refused": "both readers" in reread(google="NO"),
        "a blank excerpt in the reading": "both readers" in reread(excerpt=""),
        "words the readers did not see": "both readers" in reading_problem(reads, [v | dict(excerpt=v["excerpt"] + " No. 2")]),
        "a value refused once, then accepted": "both readers" in reading_problem([next(r for r in reads if r["process"] == v["process"]) | dict(openai="NO"), *reads], values),
        "a value nobody read": "both readers" in reading_problem(reads, [v | dict(process="calendering")]),
        "a careless reader": "too many" in reading_problem([r | dict(google="YES") if r["kind"] == "known wrong" else r for r in reads], values),
        "a second plant at the street": "shares" in one_plant_problem([*sites, next(s for s in sites if s["site_id"] == v["site_id"]) | dict(site_id="SITE-X")], values),
        "a closed plant": "not active" in one_plant_problem([s | dict(operating_status="closed") for s in sites], values),
        "the merge check, another street": "PASS" not in gate_verdicts([e | dict(claim_detail=e["claim_detail"].replace("address: ", "address: 9")) for e in evs], base)[0],
        "the merge check, another company": "PASS" not in gate_verdicts([e | dict(claim_detail=re.sub("permittee: [^;]+", "permittee: Acme Plastics", e["claim_detail"])) for e in evs], base)[0],
    }
    missed = [n for n, ok in tests.items() if not ok]
    require(not missed, f"planted errors passed: {missed}")
    print(f"PASS: {len(evs)} process values on {len({e['record_id'] for e in evs})} active Ohio plants, {len(pdf)} permits replayed, {len(tests)} planted errors refused")


if __name__ == "__main__":
    main()
