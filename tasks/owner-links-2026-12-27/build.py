#!/usr/bin/env python3
"""Link eight companies to the public owner whose yearly SEC subsidiary list names them.

  build.py --lists DIR [--data DIR]

DIR holds the four saved lists named in INPUTS.sha256. LINKS below is the whole choice; every quote, offset and checksum comes from the lists."""
import argparse, csv, hashlib, re, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import check_evidence_binding as gate  # noqa: E402
from shard_io import append_sorted  # noqa: E402

DAY, LABEL = "2026-12-27", "claude-code owner-links-2026-12-27"
SEC = "https://www.sec.gov/Archives/edgar/data/"
LISTS = {  # owner: (its exhibit, the day its report's year ended, the Internet Archive's copy)
    "ORG-000006": (SEC + "110621/000119312526312142/rpm-ex21_1.htm", "2026-05-31", "20261228033320"),
    "ORG-000009": (SEC + "69488/000119312526092521/mye-ex21.htm", "2025-12-31", "20260305123251"),
    "ORG-000651": (SEC + "1604028/000160402826000019/wms-20260331xex211.htm", "2026-03-31", "20261228033445"),
    "ORG-002918": (SEC + "97745/000009774526000018/q4202510-kex21sublist.htm", "2025-12-31", "20261115210919"),
}
LINKS = {  # company: (its owner, its name as the list prints it)
    "ORG-000714": ("ORG-000009", "Buckhorn Inc."),
    "ORG-000919": ("ORG-000006", "Key Resin Company"),
    "ORG-001732": ("ORG-002918", "Thermo Fisher Scientific (Asheville) LLC"),
    "ORG-001807": ("ORG-000006", "The Euclid Chemical Company"),
    "ORG-001908": ("ORG-000006", "Tremco CPG Inc."),
    "ORG-003173": ("ORG-000009", "Elkhart Plastics LLC"),
    "ORG-003655": ("ORG-000006", "Legend Brands, Inc."),
    "ORG-005065": ("ORG-000651", "Infiltrator Water Technologies, LLC"),
}
CIKS = {  # two owners that held no SEC number: (number, the SEC's own name for it, its ticker). Their own links can follow only when the base holds these
    "ORG-002440": ("0000007431", "ARMSTRONG WORLD INDUSTRIES INC", "AWI"),
    "ORG-002556": ("0001037868", "AMETEK INC/", "AME"),
}
DOUBT = re.compile(r"divest|operator conflict|parentage review|re-parent", re.I)  # a site note that questions who owns the company


def table(path):
    with Path(path).open(newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def write(path, header, rows):
    with Path(path).open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, header, lineterminator="\n")
        w.writeheader()
        w.writerows(rows)


def orgs(data):
    return {r["org_id"]: (f, r) for f in sorted(Path(data).glob("organizations_*.csv")) for r in table(f)}


def packet(lists):
    """One row for each link, read out of the saved lists."""
    out = []
    for kid, (owner, name) in sorted(LINKS.items()):
        raw = (Path(lists) / f"{owner}.html").read_bytes()
        lines = [r for r in gate.table_rows(raw) if r and r[0] == name]
        if len(lines) != 1:
            sys.exit(f"FAIL {kid}: {len(lines)} lines of the list name {name}")
        quote = " ".join(lines[0])
        out.append({"org_id": kid, "owner_id": owner, "list_url": LISTS[owner][0], "year_ended": LISTS[owner][1], "quote": quote,
                    "quote_offset": str(gate.capture_text(raw).index(quote)), "list_sha256": hashlib.sha256(raw).hexdigest()})
    return out


def next_id(paths, col):
    return 1 + max(int(r[col].split("-")[1]) for p in paths for r in table(p))


def apply(data, rows):
    """Fill the owner on eight records, with one evidence row and one generated edge each, and two SEC numbers. Returns the evidence rows."""
    data = Path(data)
    held = orgs(data)
    ev, rel = next_id(data.glob("evidence_*.csv"), "evidence_id"), next_id([data / "relationships.csv"], "relationship_id")
    doubted = {r["org_id"]: r["site_id"] for f in sorted(data.glob("sites_*.csv")) for r in table(f) if DOUBT.search(r["notes"])}
    evidence, fills = [], {}
    for n, p in enumerate(rows):
        f, r = held[p["org_id"]]
        owner = held[p["owner_id"]][1]
        if r["parent_org_id"] or r["status"] != "active" or owner["status"] != "active":
            sys.exit(f"FAIL {p['org_id']}: it has an owner already, or one of the two is not active")
        if p["org_id"] in doubted or DOUBT.search(r["notes"]):
            sys.exit(f"FAIL {p['org_id']}: a note questions its owner ({doubted.get(p['org_id'], 'on the company')})")
        fills.setdefault(f, {})[p["org_id"]] = {"parent_org_id": p["owner_id"], "ultimate_parent_name": r["ultimate_parent_name"] or owner["ultimate_parent_name"] or owner["legal_name"]}
        row = {"evidence_id": f"EVD-{ev + n:06d}", "record_table": "organizations", "record_id": p["org_id"], "claim_type": "parent",
               "claim_detail": f"parent_org_id {p['owner_id']}; quote: {p['quote']}", "source_class": "government_filing", "source_ref": p["list_url"], "observed_date": DAY,
               "tier_effect": "supports_" + (r["verification_tier"] if r["verification_tier"] in ("C", "U") else "C"), "created_by": LABEL,
               "notes": f"Exhibit 21 of the owner's Form 10-K for the year ended {p['year_ended']}.", "address_role": ""}
        evidence.append(row)
        append_sorted(data / f"evidence_{f.name}", [row], "evidence_id")
        copy = LISTS[p["owner_id"]][2]
        append_sorted(data / "archive_links.csv", [{"evidence_id": row["evidence_id"], "archive_ref": f"https://web.archive.org/web/{copy}/{p['list_url']}",
                      "captured_at": f"{copy[:4]}-{copy[4:6]}-{copy[6:8]}", "created_by": LABEL}], "evidence_id")
        append_sorted(data / "relationships.csv", [{"relationship_id": f"REL-{rel + n:06d}", "from_org_id": p["owner_id"], "relationship_type": "parent_of", "to_org_id": p["org_id"], "effective_from": "", "effective_to": "",
                      "basis": f"Generated from {p['org_id']}.parent_org_id.", "source_ref": f"organizations.csv: {p['org_id']}.parent_org_id", "created_by": LABEL, "notes": f"Evidence {row['evidence_id']}. The list gives no date of purchase."}], "relationship_id")
    for f, new in fills.items():
        body = table(f)
        write(f, list(body[0]), [r | new.get(r["org_id"], {}) for r in body])
    links = data / "registry_links.csv"
    with links.open("a", newline="", encoding="utf-8") as f:
        for owner, (cik, name, ticker) in sorted(CIKS.items()):
            csv.writer(f, lineterminator="\n").writerow([owner, "SEC_CIK", cik, f"sec_ticker_name_match:{ticker}; sec_submissions_name:{name}; source:https://data.sec.gov/submissions/CIK{cik}.json", DAY, ""])
    return evidence


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--lists", type=Path, required=True)
    ap.add_argument("--data", type=Path, default=ROOT / "data")
    a = ap.parse_args()
    rows = packet(a.lists)
    evidence = apply(a.data, rows)
    write(HERE / "packet.csv", list(rows[0]), rows)
    readings = {r["org_id"]: r for r in table(HERE / "readings.csv")}
    write(HERE / "BINDING_PROOF.csv", ["evidence_id", "record_id", "claim_sha256", "capture", "capture_date", "capture_sha256", "quote_offset", "verdict", "reader_family", "reader_date"],
          [{"evidence_id": e["evidence_id"], "record_id": e["record_id"], "claim_sha256": gate.claim_sha256(e), "capture": p["list_url"], "capture_date": DAY, "capture_sha256": p["list_sha256"], "quote_offset": p["quote_offset"],
            "verdict": "VERIFIED" if readings[p["org_id"]]["verdict"] == "OWNED" else "NOT_VERIFIED", "reader_family": "google", "reader_date": DAY} for e, p in zip(evidence, rows)])
    print(f"{len(rows)} companies linked to {len({p['owner_id'] for p in rows})} owners; {len(evidence)} evidence rows; {len(CIKS)} SEC numbers")


if __name__ == "__main__":
    main()
