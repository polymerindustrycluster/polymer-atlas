#!/usr/bin/env python3
"""Fill websites from the archived pages and the independent reading.

  python3 tasks/websites-1-2027-01-01/websites.py --store DIR [--data data]

Run on the stripped base. DIR contains provenance/websites-1-2027-01-01/.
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
LABEL = "codex websites-1-2027-01-01"
FOLDER = "provenance/websites-1-2027-01-01/"
require = C.require


def inputs(store):
    listed = (HERE / "INPUTS.sha256").read_text()
    names = [line[66:] for line in listed.splitlines()]
    require(all(re.fullmatch(FOLDER + r"(?:[0-9a-f]{64}\.html|frame\.csv|packet-[12]\.md|answers-[12]\.txt)", name)
                for name in names), "unexpected source path")
    return C.inputs(listed, names, store)


def packet(files, data):
    """Replay all pages and both readings, including the items we set aside."""
    held = C.records(data, "organizations")
    sites = C.records(data, "sites")
    frame = C.rows("frame.csv", files[FOLDER + "frame.csv"].decode())
    ids = [r["org_id"] for r in frame]
    require(len(ids) == 48 and ids == sorted(set(ids)), "expected 48 different companies in order")
    pages, candidates, left = {}, {}, {}
    for r in frame:
        k, quote = r["org_id"], r["quote"]
        base = held[k][1]
        require(base["status"] == "active" and not base["website"], k + " needs an active record with a blank website")
        name = FOLDER + r["capture_sha256"] + ".html"
        raw = files[name]
        require(hashlib.sha256(raw).hexdigest() == r["capture_sha256"], k + " wrong capture")
        text = gate.capture_text(raw)
        require(text.startswith(quote, int(r["quote_offset"])) and len(quote) >= 20, k + " quote does not replay")
        pages[r["page"]] = text
        if r["category"]:
            left[k] = (r["category"], r["reason"])
        else:
            candidates[k] = {c: v for c, v in r.items() if c not in ("category", "reason")}
    require(len(pages) == len([p for p in files if p.endswith(".html")]) == 48 and len(candidates) == 22,
            "wrong number of pages or candidates")

    read, seen, wrong = {}, set(), set()
    accepted = 0
    for n in (1, 2):
        asked = files[FOLDER + f"packet-{n}.md"].decode().split("\n\n", 1)[1].splitlines()
        answers = files[FOLDER + f"answers-{n}.txt"].decode().splitlines()
        require(len(asked) == len(answers) == 17, "incomplete reading")
        before = len(wrong)
        for line, answer in zip(asked, answers, strict=True):
            item, reply = json.loads(line), json.loads(answer)
            q, k, w = item["id"], item["org_id"], item["website"]
            verdict = reply["verdict"]
            require(q not in seen and reply["id"] == q and reply["reason"].strip() and
                    verdict in ("OWN_SITE", "OTHER_COMPANY", "GROUP_SITE", "NOT_SHOWN"), q + " invalid reading")
            seen.add(q)
            org = held[k][1]
            require(all(item[c] == org[c] for c in ("legal_name", "trade_names"))
                    and item["ultimate_parent"] == org["ultimate_parent_name"]
                    and item["owner"] == (held[org["parent_org_id"]][1]["legal_name"] if org["parent_org_id"] else "")
                    and item["hq"] == place(org, "hq_")
                    and item["sites"] == sorted({place(s) for _, s in sites.values() if s["org_id"] == k}),
                    q + " wrong record")
            quote = item["quote"]
            require(quote in pages[item["page"]] and len(quote) >= 20, q + " wrong page or quote")
            if k not in candidates or candidates[k]["quote"] != quote:
                require((k, w, quote) not in wrong, q + " repeated challenge")
                wrong.add((k, w, quote))
                accepted += verdict == "OWN_SITE"
                continue
            p = candidates[k]
            require(k not in read and (item["page"], w) == (p["page"], p["website"]), q + " wrong website")
            read[k] = dict(item=q, org_id=k, website=w, verdict=verdict, reader_family="google", read_on=DAY)
            if verdict != "OWN_SITE":
                left[k] = ("reading", verdict)
        require(len(wrong) - before == 6, "wrong number of challenges")
    require(read.keys() == candidates.keys() and len(wrong) == 12, "reading did not cover all items")
    require(accepted <= 1, "reader accepted too many wrong websites")
    rows = [p for k, p in candidates.items() if k not in left]
    omitted = [dict(org_id=k, category=c, reason=why) for k, (c, why) in sorted(left.items())]
    return rows, list(read.values()), omitted


def place(row, prefix=""):
    county = row[prefix + "county"]
    return ", ".join(filter(None, (row[prefix + "city"], county and county + " County", row[prefix + "state"])))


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
        k, website = r["org_id"], r["website"]
        shard, org = held[k]
        require(org["status"] == "active" and not org["website"] and k not in fills[shard], k + " unavailable")
        fills[shard][k] = website
        eid = f"EVD-{first + i:06d}"
        tier = org["verification_tier"]
        if k in witnessed and tier in ("A", "B"):
            tier = "C"
        e = dict(evidence_id=eid, record_table="organizations", record_id=k, claim_type="existence",
                 claim_detail=f"website={website}; Wayback {r['capture_date']}; quote: {r['quote']}", source_class="own_site", source_ref=r["page"],
                 observed_date=DAY, tier_effect="supports_" + tier,
                 created_by=LABEL, notes="", address_role="")
        evidence[shard].append(e)
        links.append(dict(evidence_id=eid, archive_ref=r["capture"].replace("id_/", "/", 1),
                          captured_at=r["capture_date"], created_by=LABEL))
        proofs.append(dict(evidence_id=eid, record_id=k, claim_sha256=gate.claim_sha256(e), capture=r["capture"],
                           capture_date=r["capture_date"], capture_sha256=r["capture_sha256"], quote_offset=r["quote_offset"],
                           verdict="VERIFIED", reader_family="google", reader_date=DAY))
    for shard, websites in fills.items():
        columns, body = C.table(data / shard)
        for org in body:
            if org["org_id"] in websites:
                org["website"] = websites[org["org_id"]]
        C.write(data / shard, columns, body)
        append_sorted(data / ("evidence_" + shard), evidence[shard], "evidence_id")
    append_sorted(data / "archive_links.csv", links, "evidence_id")
    return proofs


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--store", required=True, type=Path)
    parser.add_argument("--data", type=Path, default=ROOT / "data")
    args = parser.parse_args()
    rows, readings, left = packet(inputs(args.store), args.data)
    proofs = apply(args.data, rows)
    for name, table in (("packet", rows), ("readings", readings), ("left_out", left), ("BINDING_PROOF", proofs)):
        C.write(HERE / (name + ".csv"), list(table[0]), table)
    print(f"{len(rows)} websites, {len(left)} companies left out")
