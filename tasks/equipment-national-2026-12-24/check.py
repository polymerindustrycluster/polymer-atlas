#!/usr/bin/env python3
"""Replay the national equipment batch onto a base commit and compare data/equipment.csv. --write writes it; --pages DIR re-reads every quote in saved pages."""
import argparse
import csv
import hashlib
import io
import re
import subprocess
import unicodedata
from pathlib import Path
from urllib.parse import urlsplit

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
BY, SEEN = "claude-code equipment-national-2026-12-24", "2026-12-24"
PLAIN = {0x2018: "'", 0x2019: "'", 0x201C: '"', 0x201D: '"', 0x2010: "-", 0x2011: "-", 0x2013: "-", 0x2014: "-", 0x2212: "-", 0x2032: "'", 0x2033: '"',
         0x200B: None, 0x200C: None, 0x200D: None, 0xFEFF: None, 0xAD: None}
OUTSIDE = re.compile(r"extern|industr|corporat|commercial|compan|outside|non-\s?(?:au|penn|purdue|university|uc|ucsb|profit)|client|customer|profit|off-?campus|public|not affiliated|third-party|interested parties|people from|contract|partner", re.I)
CHARGE = re.compile(r"\bfees?\b|\bfee-|\brates?\b|pric(?:e|es|ed|ing)\b|\bcosts?\b|cost.recovery|cost center|\bquotes?\b|\$|charge|payment|\bpay\b|billed|billing|dollars", re.I)
CONTACT = re.compile(r"[\w.+-]+@\w|\(?\b\d{3}\)?[-. ]\d{3}[-. ]\d{4}\b")


def rows(name):
    return list(csv.DictReader((HERE / name).open(newline="", encoding="utf-8")))


def require(ok, label):
    if not ok:
        raise SystemExit("FAIL " + label)


def key(r):
    return r["host_org_id"], " ".join(r["name"].casefold().split())


def row_hash(r):
    return hashlib.sha256("\x1f".join(r[c] for c in ("host_org_id", "program_id", "name", "equipment_class", "access_mode", "source_ref", "access_url", "notes", "quote", "access_quote", "outside_quote", "outside_url")).encode()).hexdigest()


def replay(held, new, sources, barred, readings):
    """Held rows untouched, then the new rows. Refuses a repeat, a barred site, or a row the second reader did not confirm. Dropped rows leave gaps in the numbers."""
    names = {key(r) for r in held if not r["withdrawn_date"]}
    top, out = max(int(r["equipment_id"][4:]) for r in held), []
    for r in new:
        i = r["equipment_id"]
        require(re.fullmatch(r"EQP-\d{6}", i) and int(i[4:]) > top, i + ": number already used or out of order")
        top = int(i[4:])
        require(readings.get(i) == row_hash(r), i + ": the second reader has not read this version of the row")
        require(key(r) not in names, i + ": instrument already held")
        require(re.search(r"\w\w", r["quote"]) and r["source_ref"] in sources, i + ": no quote or source")
        require(r["access_mode"] == "not_stated" or (r["access_quote"] and r["access_url"] in sources), i + ": access stated without its words")
        require((r["access_mode"] == "not_stated") == (not r["access_url"]), i + ": access page and access mode disagree")
        if r["access_mode"] == "fee_for_service":
            require(OUTSIDE.search(" ".join((r["access_quote"], r["access_url"], r["outside_quote"], r["outside_url"], r["notes"]))), i + ": fee without outside users")
            require(CHARGE.search(r["access_quote"] + " " + r["notes"]), i + ": fee without a charge")
            require("proposal" not in r["access_quote"].lower(), i + ": access by proposal marked as a fee")
        require(bool(r["outside_quote"]) == bool(r["outside_url"]) and (not r["outside_url"] or r["outside_url"] in sources), i + ": no source for the words on outside users")
        require(not {urlsplit(r[c]).netloc for c in ("source_ref", "access_url", "outside_url")} & barred, i + ": barred site")
        require(r["equipment_class"] != "other_specified_in_notes" or r["notes"], i + ": class other without a note")
        require(not CONTACT.search(r["name"] + " " + r["notes"]), i + ": contact detail")
        names.add(key(r))
        out.append(dict(equipment_id=i, host_org_id=r["host_org_id"], site_id="", program_id=r["program_id"], name=r["name"], equipment_class=r["equipment_class"],
                        access_mode=r["access_mode"], source_ref=r["source_ref"], observed_date=SEEN, withdrawn_date="", created_by=BY, notes=r["notes"]))
    return held + out


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--base", required=True)
    ap.add_argument("--write", action="store_true")
    ap.add_argument("--pages", type=Path, help="folder of saved page text named by sha256(url)[:16].txt")
    a = ap.parse_args()
    old = subprocess.run(["git", "show", a.base + ":data/equipment.csv"], cwd=ROOT, check=True, capture_output=True).stdout
    held = list(csv.DictReader(io.StringIO(old.decode(), newline="")))
    new, sources = rows("inputs.csv"), {r["url"] for r in rows("sources.csv")}
    barred = {urlsplit(r["what"].split(" | ")[1]).netloc for r in rows("holds.csv") if r["kind"] == "robots_bar"}
    readings = {r["equipment_id"]: r["row_sha256"] for r in rows("readings.csv") if r["verdict"] == "VERIFIED" and r["reader_family"] == "OpenAI"}
    out = io.StringIO(newline="")
    w = csv.DictWriter(out, list(held[0]), lineterminator="\r\n" if b"\r\n" in old[:2000] else "\n")
    w.writeheader()
    w.writerows(replay(held, new, sources, barred, readings))
    fee = next(i for i, r in enumerate(new) if r["access_mode"] == "fee_for_service")
    paid = next(i for i, r in enumerate(new) if r["access_mode"] != "not_stated")
    change = lambda i, **k: [*new[:i], new[i] | k, *new[i + 1:]]
    other = next(i for i, r in enumerate(new) if r["equipment_class"] == "other_specified_in_notes")
    for label, rows_ in (("already held", change(0, host_org_id=held[0]["host_org_id"], name=held[0]["name"].upper())),
                         ("already held", change(1, host_org_id=new[0]["host_org_id"], name=new[0]["name"].lower())),
                         ("out of order", change(0, equipment_id="EQP-000001")),
                         ("has not read", change(0, notes=new[0]["notes"] + " Available to outside companies.")),
                         ("no quote or source", change(0, quote=" ")),
                         ("no source for the words", change(fee, outside_quote="Open to outside companies", outside_url="")),
                         ("without its words", change(paid, access_quote="")),
                         ("disagree", change(paid, access_mode="not_stated")),
                         ("fee without outside", change(fee, access_quote="Available on a fee basis", access_url=min(sources), outside_quote="", outside_url="", notes="Rheometer.")),
                         ("fee without a charge", change(fee, access_quote="Open to industry and other outside users", notes="Rheometer.")),
                         ("by proposal", change(fee, access_quote="External users pay a fee and apply by proposal")),
                         ("barred site", change(0, source_ref=f"https://{min(barred)}/x")),
                         ("without a note", change(other, notes="")),
                         ("contact detail", change(0, notes="Call 330-555-0100"))):
        try:
            replay(held, rows_, sources | {f"https://{min(barred)}/x"}, barred, readings if label == "has not read" else {r["equipment_id"]: row_hash(r) for r in rows_})
        except SystemExit as stop:
            require(label in str(stop), f"planted error refused for another reason: {stop}")
        else:
            raise SystemExit("FAIL a planted error passed: " + label)
    read = 0
    if a.pages:
        fold, text = (lambda s: "".join(unicodedata.normalize("NFKC", s).translate(PLAIN).split()).casefold()), {}
        for r in new:
            for quote, url in ((r["quote"], r["source_ref"]), (r["access_quote"], r["access_url"]), (r["outside_quote"], r["outside_url"])):
                if quote:
                    if url not in text:
                        text[url] = fold((a.pages / (hashlib.sha256(url.encode()).hexdigest()[:16] + ".txt")).read_text(encoding="utf-8"))
                    require(fold(quote) in text[url], f"{r['equipment_id']}: words not on the page")
                    read += 1
    path = ROOT / "data/equipment.csv"
    if a.write:
        path.write_bytes(out.getvalue().encode())
    require(path.read_bytes() == out.getvalue().encode(), "data/equipment.csv differs from the replay")
    print(f"PASS {len(new)} instruments added, {len(sources)} source pages, 14 planted errors refused" + (f", {read} quotes found on saved pages" if read else ""))


if __name__ == "__main__":
    main()
