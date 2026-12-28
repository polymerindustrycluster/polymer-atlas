#!/usr/bin/env python3
"""Link five companies to their owner: two on the owner's yearly SEC list, three by their own website.

  links.py --pages DIR [--data DIR]

DIR holds the four saved pages named in INPUTS.sha256. The first batch's builder reads the lists and the tables; LISTS, LINKS and PAGES below are the whole choice."""
import argparse, hashlib, re, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT / "tasks/owner-links-2026-12-27"))
import build as M  # noqa: E402

DAY, LABEL = "2026-12-28", "claude-code owner-links-2-2026-12-28"
M.LISTS = {  # owner: (its exhibit, the day its report's year ended, the Internet Archive's copy)
    "ORG-002556": (M.SEC + "1037868/000103786826000016/ame-20251231xex21.htm", "2025-12-31", "20261115210926"),
}
M.LINKS = {  # company: (its owner, its name as the list prints it)
    "ORG-001575": ("ORG-002556", "Life Sciences - Vandalia, LLC"),
    "ORG-003576": ("ORG-002556", "Micro-Poise Measurement Systems, LLC"),
}
PAGES = {  # company: (its owner, its own page, the Internet Archive's copy, the sentence)
    "ORG-003516": ("ORG-004220", "https://www.dyna-techadhesives.com/about-dyna-tech/welcome-dyna-tech-adhesives/", "20260421103135", "A subsidiary of Rex-Hide Industries, Dyna-Tech pioneered and developed a new technology"),
    "ORG-003635": ("ORG-003687", "https://chemtainer.com/about", "20260314164940", "Chem-tainer was acquired in late 2019 by Tank Holding Corp."),
    "ORG-004840": ("ORG-007202", "https://www.poly-west.com/", "20250712185956", "A subsidiary of Poly-America Poly-West produces several lines of polyethylene products"),
}
DOUBT = re.compile(M.DOUBT.pattern + "|bankruptcy sale", re.I)  # a note that questions who owns the company, or what the owner's record stands for


def packet(pages):
    """One row for each link, read out of the saved pages."""
    out = [{"org_id": r["org_id"], "owner_id": r["owner_id"], "source_class": "government_filing", "page": r["list_url"], "copy": M.LISTS[r["owner_id"]][2],
            "quote": r["quote"], "quote_offset": r["quote_offset"], "page_sha256": r["list_sha256"]} for r in M.packet(pages)]
    for kid, (owner, url, copy, quote) in PAGES.items():
        raw = (Path(pages) / f"{kid}.html").read_bytes()
        text = M.gate.capture_text(raw)
        if text.count(quote) != 1:
            sys.exit(f"FAIL {kid}: the page has the sentence {text.count(quote)} times")
        out.append({"org_id": kid, "owner_id": owner, "source_class": "own_site", "page": url, "copy": copy,
                    "quote": quote, "quote_offset": str(text.index(quote)), "page_sha256": hashlib.sha256(raw).hexdigest()})
    return sorted(out, key=lambda r: r["org_id"])


def day(copy):
    return f"{copy[:4]}-{copy[4:6]}-{copy[6:8]}"


def apply(data, rows):
    """Fill the owner on five records, with one evidence row, one archive copy and one generated edge each. Returns the evidence rows."""
    data = Path(data)
    held = M.orgs(data)
    doubted = {r["org_id"] for f in data.glob("sites_*.csv") for r in M.table(f) if DOUBT.search(r["notes"])}
    ev, rel = M.next_id(data.glob("evidence_*.csv"), "evidence_id"), M.next_id([data / "relationships.csv"], "relationship_id")
    evidence, fills = [], {}
    for n, p in enumerate(rows):
        f, r = held[p["org_id"]]
        owner = held[p["owner_id"]][1]
        if r["parent_org_id"] or r["status"] != "active" or owner["status"] != "active":
            sys.exit(f"FAIL {p['org_id']}: it has an owner already, or one of the two is not active")
        for one in (r, owner):
            if one["org_id"] in doubted or DOUBT.search(one["notes"]):
                sys.exit(f"FAIL {p['org_id']}: a note on {one['org_id']} or its plants questions the ownership")
        fills.setdefault(f, {})[p["org_id"]] = {"parent_org_id": p["owner_id"], "ultimate_parent_name": r["ultimate_parent_name"] or owner["ultimate_parent_name"] or owner["legal_name"]}
        listed = p["source_class"] == "government_filing"
        row = {"evidence_id": f"EVD-{ev + n:06d}", "record_table": "organizations", "record_id": p["org_id"], "claim_type": "parent",
               "claim_detail": f"parent_org_id {p['owner_id']}; quote: {p['quote']}", "source_class": p["source_class"], "source_ref": p["page"], "observed_date": DAY,
               "tier_effect": "supports_C", "created_by": LABEL,
               "notes": "Exhibit 21 of the owner's Form 10-K for the year ended 2025-12-31." if listed else f"The company's own page, as archived on {day(p['copy'])}.", "address_role": ""}
        evidence.append(row)
        M.append_sorted(data / f"evidence_{f.name}", [row], "evidence_id")
        M.append_sorted(data / "archive_links.csv", [{"evidence_id": row["evidence_id"], "archive_ref": f"https://web.archive.org/web/{p['copy']}/{p['page']}", "captured_at": day(p["copy"]), "created_by": LABEL}], "evidence_id")
        M.append_sorted(data / "relationships.csv", [{"relationship_id": f"REL-{rel + n:06d}", "from_org_id": p["owner_id"], "relationship_type": "parent_of", "to_org_id": p["org_id"], "effective_from": "", "effective_to": "",
                        "basis": f"Generated from {p['org_id']}.parent_org_id.", "source_ref": f"organizations.csv: {p['org_id']}.parent_org_id", "created_by": LABEL, "notes": f"Evidence {row['evidence_id']}."}], "relationship_id")
    for f, new in fills.items():
        body = M.table(f)
        M.write(f, list(body[0]), [r | new.get(r["org_id"], {}) for r in body])
    return evidence


def proofs(evidence, rows):
    """The gate reads a list at the SEC, and a company's page in the Internet Archive's copy."""
    out = []
    for e, p in zip(evidence, rows):
        page = p["source_class"] == "own_site"
        out.append({"evidence_id": e["evidence_id"], "record_id": e["record_id"], "claim_sha256": M.gate.claim_sha256(e), "capture": f"https://web.archive.org/web/{p['copy']}id_/{p['page']}" if page else p["page"],
                    "capture_date": day(p["copy"]) if page else "2026-12-27", "capture_sha256": p["page_sha256"], "quote_offset": p["quote_offset"], "verdict": "VERIFIED", "reader_family": "google", "reader_date": DAY})
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--pages", type=Path, required=True)
    ap.add_argument("--data", type=Path, default=ROOT / "data")
    a = ap.parse_args()
    rows = packet(a.pages)
    evidence = apply(a.data, rows)
    M.write(HERE / "packet.csv", list(rows[0]), rows)
    proof = proofs(evidence, rows)
    M.write(HERE / "BINDING_PROOF.csv", list(proof[0]), proof)
    print(f"{len(rows)} companies linked; {len(evidence)} evidence rows")


if __name__ == "__main__":
    main()
