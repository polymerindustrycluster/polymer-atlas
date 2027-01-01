#!/usr/bin/env python3
"""Fill founding years from the archived pages and the independent reading.

  python3 tasks/founding-years-1-2027-01-01/years.py --store DIR [--data data]

Run on the stripped base. DIR contains provenance/founding-years-1-2027-01-01/.
"""
import argparse
from collections import defaultdict
import hashlib
import json
from pathlib import Path
import re
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import batch_check as C
import check_evidence_binding as gate
from shard_io import append_sorted

DAY = "2027-01-01"
LABEL = "codex founding-years-1-2027-01-01"
FOLDER = "provenance/founding-years-1-2027-01-01/"
require = C.require


def inputs(store):
    listed = (HERE / "INPUTS.sha256").read_text()
    names = [line[66:] for line in listed.splitlines()]
    require(all(re.fullmatch(FOLDER + r"(?:[0-9a-f]{64}\.html|frame-2\.csv|packet-[1-4]\.md|answers-[1-4]\.txt)", name)
                for name in names), "unexpected source path")
    return C.inputs(listed, names, store)


def packet(files, held):
    """Replay every available capture, even those set aside before the reading."""
    frame = C.rows("frame-2.csv", files[FOLDER + "frame-2.csv"].decode())
    ids = [r["org_id"] for r in frame]
    require(len(ids) == 184 and ids == sorted(set(ids)), "expected 184 different companies in order")
    pages, candidates, left = set(), {}, {}
    for r in frame:
        k, y, quote = r["org_id"], r["year_founded"], r["quote"]
        base = held[k][1]
        require(base["status"] == "active" and not base["year_founded"], k + " needs an active record with a blank year")
        if r["category"]:
            left[k] = (r["category"], r["reason"])
        if r["category"] in ("archive", "limit"):
            continue
        name = FOLDER + r["capture_sha256"] + ".html"
        pages.add(name)
        raw = files[name]
        require(hashlib.sha256(raw).hexdigest() == r["capture_sha256"], k + " wrong capture")
        require(gate.capture_text(raw).startswith(quote, int(r["quote_offset"])) and len(quote) >= 20
                and re.search(r"\b" + re.escape(y) + r"\b", quote), k + " year or quote does not replay")
        # Keep the original reading even for exclusions made after it.
        if k not in left or k in ("ORG-000412", "ORG-001868") or r["category"] == "archive_lost":
            candidates[k] = {c: v for c, v in r.items() if c not in ("category", "reason")}
    require(len(pages) == 178 and pages == {p for p in files if p.endswith(".html")} and len(candidates) == 161,
            "wrong number of pages or candidates")

    read, seen, wrong = {}, set(), set()
    accepted = 0
    for n, count in enumerate((39, 39, 67, 66), 1):
        asked = files[FOLDER + f"packet-{n}.md"].decode().split("\n\n", 1)[1].splitlines()
        answers = files[FOLDER + f"answers-{n}.txt"].decode().splitlines()
        require(len(asked) == len(answers) == count, "incomplete reading")
        before = len(wrong)
        for line, answer in zip(asked, answers, strict=True):
            item, reply = json.loads(line), json.loads(answer)
            q, k, y = item["id"], item["org_id"], item["claimed_year"]
            verdict = reply["verdict"]
            require(q not in seen and reply["id"] == q and reply["reason"].strip() and
                    verdict in ("STATED", "NOT_STATED", "OTHER_COMPANY", "CONFLICT"), q + " invalid reading")
            seen.add(q)
            org = held[k][1]
            require(all(item[c] == org[c] for c in ("legal_name", "trade_names")), q + " wrong record")
            if k not in candidates or candidates[k]["year_founded"] != y:
                require((k, y) not in wrong and y != org["year_founded"], q + " repeated or held challenge")
                wrong.add((k, y))
                accepted += verdict == "STATED"
                continue
            p = candidates[k]
            require(k not in read and (item["page"], item["quote"]) == (p["page"], p["quote"]), q + " wrong page or quote")
            read[k] = dict(item=q, org_id=k, year_founded=y, verdict=verdict, reader_family="google", read_on=DAY)
            if verdict != "STATED":
                left[k] = ("reading", verdict)
        require(len(wrong) - before == (15 if n <= 2 else 10), "wrong number of challenges")
    require(read.keys() == candidates.keys() and len(wrong) == 50, "reading did not cover all items")
    require(accepted <= 1, "reader accepted too many wrong years")
    rows = [p for k, p in candidates.items() if k not in left]
    omitted = [dict(org_id=k, category=c, reason=why) for k, (c, why) in sorted(left.items())]
    return rows, list(read.values()), omitted


def apply(data, rows):
    held = C.records(data, "organizations")
    # Stripping hides legacy evidence rows but their IDs remain in use.
    sources = [*data.glob("evidence_*.csv"), data / "facts/legacy/forms.csv"]
    first = 1 + max(int(e["evidence_id"][4:]) for f in sources for e in C.rows(f))
    # V-25 tests the first existence witness against the company's existing tier.
    witnessed = {e["record_id"] for f in data.glob("evidence_organizations_*.csv") for e in C.rows(f)
                 if e["claim_type"] == "existence"}
    fills, evidence, links, proofs = defaultdict(dict), defaultdict(list), [], []
    for i, r in enumerate(rows):
        k, y = r["org_id"], r["year_founded"]
        shard, org = held[k]
        require(org["status"] == "active" and not org["year_founded"] and k not in fills[shard], k + " unavailable")
        fills[shard][k] = y
        eid = f"EVD-{first + i:06d}"
        tier = org["verification_tier"]
        if k in witnessed and tier in ("A", "B"):
            tier = "C"
        e = dict(evidence_id=eid, record_table="organizations", record_id=k, claim_type="existence",
                 claim_detail=f"year_founded={y}; quote: {r['quote']}", source_class="own_site", source_ref=r["page"],
                 observed_date=DAY, tier_effect="supports_" + tier,
                 created_by=LABEL, notes=f"Company page archived on {r['capture_date']}.", address_role="")
        evidence[shard].append(e)
        links.append(dict(evidence_id=eid, archive_ref=r["capture"].replace("id_/", "/", 1),
                          captured_at=r["capture_date"], created_by=LABEL))
        proofs.append(dict(evidence_id=eid, record_id=k, claim_sha256=gate.claim_sha256(e), capture=r["capture"],
                           capture_date=r["capture_date"], capture_sha256=r["capture_sha256"], quote_offset=r["quote_offset"],
                           verdict="VERIFIED", reader_family="google", reader_date=DAY))
    for shard, years in fills.items():
        columns, body = C.table(data / shard)
        for org in body:
            if org["org_id"] in years:
                org["year_founded"] = years[org["org_id"]]
        C.write(data / shard, columns, body)
        append_sorted(data / ("evidence_" + shard), evidence[shard], "evidence_id")
    append_sorted(data / "archive_links.csv", links, "evidence_id")
    return proofs


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--store", required=True, type=Path)
    parser.add_argument("--data", type=Path, default=ROOT / "data")
    args = parser.parse_args()
    rows, readings, left = packet(inputs(args.store), C.records(args.data, "organizations"))
    proofs = apply(args.data, rows)
    for name, table in (("packet", rows), ("readings", readings), ("left_out", left), ("BINDING_PROOF", proofs)):
        C.write(HERE / (name + ".csv"), list(table[0]), table)
    print(f"{len(rows)} founding years, {len(left)} companies left out")
