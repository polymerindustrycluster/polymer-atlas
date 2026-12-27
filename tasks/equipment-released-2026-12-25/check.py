#!/usr/bin/env python3
"""Replay the released equipment rows onto a base commit and compare data/equipment.csv. --write writes it; --store DIR re-reads every quote on its saved page."""
import argparse
import csv
import hashlib
import html
import io
import re
import subprocess
from collections import Counter
from pathlib import Path
from urllib.parse import urlsplit

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
OLD = ROOT / "tasks/equipment-national-2026-12-24/holds.csv"
BY, LIMIT = "claude-code equipment-released-2026-12-25", 40
CONTACT = re.compile(r"[\w.+-]+@\w|\(?\b\d{3}\)?[-. ]\d{3}[-. ]\d{4}\b")
OUTSIDE = re.compile(r"extern|non-UNC", re.I)


def rows(path):
    return list(csv.DictReader(Path(path).open(newline="", encoding="utf-8")))


def require(ok, label):
    if not ok:
        raise SystemExit("FAIL " + label)


def fold(s):
    return re.sub(r"\s+", "", html.unescape(s)).casefold()


def key(r):
    return r["host_org_id"], " ".join(r["name"].casefold().split())


def site(url):
    return ".".join(urlsplit(url).netloc.split(".")[-2:])


def listing(r):
    return r["host_org_id"], r["listed_as"], r["source_ref"].rstrip("/")


def replay(held, new, old, sources, waits):
    released = [(h["host_org_id"], *h["what"].rsplit(" | ", 1)) for h in old if h["kind"] == "robots_bar"]
    released = sorted((host, name, url.rstrip("/")) for host, name, url in released)
    require(sorted(map(listing, [*new, *waits])) == released, "the rows are not the released listings")  # each once, added or held
    require(all(w["reason"] and w["why"] and w["source_ref"] not in sources for w in waits), "a held listing has no reason, or its page was read")
    names = {key(r) for r in held if not r["withdrawn_date"]}
    top, out = max(int(r["equipment_id"][4:]) for r in held), []
    for r in new:
        i = r["equipment_id"]
        require(re.fullmatch(r"EQP-\d{6}", i) and int(i[4:]) > top, i + ": number already used or out of order")
        top = int(i[4:])
        require(key(r) not in names, i + ": instrument already held")
        require(r["name"] == r["listed_as"] or r["more_quote"], i + ": name differs from the listed one without its words")
        require(re.search(r"\w\w", r["quote"]) and r["source_ref"] in sources, i + ": no quote or source")
        require(fold(r["quote"]) in fold(r["listed_as"]), i + ": quote names something else")
        require(not r["access_url"] or site(r["access_url"]) == site(r["source_ref"]), i + ": access from another host")
        require(r["access_mode"] in ("not_stated", "fee_for_service", "collaboration"), i + ": unknown access mode")
        require((r["access_mode"] == "not_stated") == (not r["access_quote"]) == (not r["access_url"]), i + ": access and its words disagree")
        require(all(not r[c] or r[c] in sources for c in ("access_url", "outside_url", "more_url")) and bool(r["more_quote"]) == bool(r["more_url"]), i + ": no source for its words")
        if r["access_mode"] == "fee_for_service":
            require("$" in r["access_quote"] and OUTSIDE.search(r["outside_quote"]) and r["outside_url"] == r["access_url"], i + ": fee without a price for outside users")
        require(r["equipment_class"] != "other_specified_in_notes" or r["notes"], i + ": class other without a note")
        require(not CONTACT.search(r["name"] + " " + r["notes"]), i + ": contact detail")
        names.add(key(r))
        out.append(dict(equipment_id=i, host_org_id=r["host_org_id"], site_id="", program_id="", name=r["name"], equipment_class=r["equipment_class"], access_mode=r["access_mode"],
                        source_ref=r["source_ref"], observed_date=sources[r["source_ref"]], withdrawn_date="", created_by=BY, notes=r["notes"]))
    count = Counter(host for host, _ in names)
    require(all(count[r["host_org_id"]] <= LIMIT for r in new), "over the limit for one host")
    return held + out


def quotes(new, text):
    n = 0
    for r in new:
        for quote, url in ((r["quote"], r["source_ref"]), (r["access_quote"], r["access_url"]), (r["outside_quote"], r["outside_url"]), (r["more_quote"], r["more_url"])):
            if quote:
                require(fold(quote) in text[url], r["equipment_id"] + ": words not on the page")
                n += 1
    return n


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--base", required=True, help="commit before this change")
    ap.add_argument("--write", action="store_true")
    ap.add_argument("--store", type=Path, help="folder that holds raw/")
    a = ap.parse_args()
    before = subprocess.run(["git", "show", a.base + ":data/equipment.csv"], cwd=ROOT, check=True, capture_output=True).stdout
    held = list(csv.DictReader(io.StringIO(before.decode(), newline="")))
    new, old, pages, waits = rows(HERE / "inputs.csv"), rows(OLD), rows(HERE / "sources.csv"), rows(HERE / "HELD.csv")
    sources = {p["url"]: p["read_date"] for p in pages}
    require((HERE / "INPUTS.sha256").read_text() == "".join(f"{p['sha256']}  {p['path']}\n" for p in pages), "INPUTS.sha256 differs from sources.csv")
    out = io.StringIO(newline="")
    w = csv.DictWriter(out, list(held[0]), lineterminator="\r\n" if b"\r\n" in before[:2000] else "\n")
    w.writeheader()
    w.writerows(replay(held, new, old, sources, waits))
    text = {}
    if a.store:
        for p in pages:
            raw = (a.store / p["path"]).read_bytes()
            require(hashlib.sha256(raw).hexdigest() == p["sha256"], "checksum differs: " + p["path"])
            text[p["url"]] = fold(re.sub(r"<[^>]+>", " ", re.sub(r"(?is)<(script|style)\b.*?</\1>", " ", raw.decode("utf-8", "replace"))))

    read = quotes(new, text) if text else 0
    path = ROOT / "data/equipment.csv"
    if a.write:
        path.write_bytes(out.getvalue().encode())
    require(path.read_bytes() == out.getvalue().encode(), "data/equipment.csv differs from the replay")

    fee = next(i for i, r in enumerate(new) if r["access_mode"] == "fee_for_service")
    other = next(i for i, r in enumerate(new) if r["equipment_class"] == "other_specified_in_notes")
    change = lambda i, **k: [*new[:i], new[i] | k, *new[i + 1:]]
    twin = held[0] | {"host_org_id": new[0]["host_org_id"], "name": new[0]["name"].upper(), "withdrawn_date": ""}
    crowd = [held[0] | {"host_org_id": new[0]["host_org_id"], "name": f"Instrument {n}", "withdrawn_date": ""} for n in range(LIMIT)]
    again = {"host_org_id": new[0]["host_org_id"], "listed_as": new[0]["listed_as"], "source_ref": new[0]["source_ref"], "reason": "x", "why": "x"}
    cases = [("not the released listings", lambda: replay(held, new[1:], old, sources, waits)),
             ("not the released listings", lambda: replay(held, new, old, sources, waits[1:])),
             ("not the released listings", lambda: replay(held, new, old, sources, [*waits, again])),
             ("its page was read", lambda: replay(held, new, old, sources, [waits[0] | {"why": ""}, *waits[1:]])),
             ("its page was read", lambda: replay(held, new, old, sources | {waits[0]["source_ref"]: "2026-12-27"}, waits)),
             ("not the released listings", lambda: replay(held, change(0, listed_as="Rheometer"), old, sources, waits)),
             ("name differs", lambda: replay(held, change(0, name="Rheometer"), old, sources, waits)),
             ("not the released listings", lambda: replay(held, change(0, host_org_id=new[-1]["host_org_id"]), old, sources, waits)),
             ("instrument already held", lambda: replay([*held, twin], new, old, sources, waits)),
             ("already used or out of order", lambda: replay(held, change(0, equipment_id="EQP-000001"), old, sources, waits)),
             ("no quote or source", lambda: replay(held, change(0, quote=" "), old, sources, waits)),
             ("access and its words disagree", lambda: replay(held, change(0, access_mode="fee_for_service"), old, sources, waits)),
             ("access and its words disagree", lambda: replay(held, change(fee, access_quote="", access_url=""), old, sources, waits)),
             ("without a price", lambda: replay(held, change(fee, access_quote="Rates on request"), old, sources, waits)),
             ("without a price", lambda: replay(held, change(fee, outside_quote="Internal User Fees Per Hour"), old, sources, waits)),
             ("quote names something else", lambda: replay(held, change(0, quote=new[1]["quote"]), old, sources, waits)),
             ("access from another host", lambda: replay(held, change(0, **{c: new[fee][c] for c in ("access_mode", "access_quote", "access_url", "outside_quote", "outside_url")}), old, sources, waits)),
             ("without a note", lambda: replay(held, change(other, notes=""), old, sources, waits)),
             ("contact detail", lambda: replay(held, change(0, notes="Call 330-555-0100"), old, sources, waits)),
             ("over the limit", lambda: replay([*held, *crowd], new, old, sources, waits))]
    if text:
        cases.append(("words not on the page", lambda: quotes(change(0, quote="Tire press"), text)))
    for label, call in cases:
        try:
            call()
        except SystemExit as stop:
            require(label in str(stop), f"planted error refused for another reason: {stop}")
        else:
            raise SystemExit("FAIL a planted error passed: " + label)
    print(f"PASS {len(new)} instruments added, {len(waits)} held, {len(pages)} pages, {len(cases)} planted errors refused, "
          + (f"{read} quotes found on the saved pages" if text else "quotes not replayed (no --store)"))


if __name__ == "__main__":
    main()
