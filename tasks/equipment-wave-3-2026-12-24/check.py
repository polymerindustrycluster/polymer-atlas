#!/usr/bin/env python3
"""Replay the Ohio equipment wave onto a base commit and compare data/equipment.csv. --write writes it; --pages DIR re-reads every quote in saved pages."""
import argparse
import csv
import hashlib
import io
import re
import subprocess
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
BY, SEEN = "claude-code equipment-wave-3-2026-12-24", "2026-12-24"
CONTACT = re.compile(r"[\w.+-]+@\w|\(?\b\d{3}\)?[-. ]\d{3}[-. ]\d{4}\b")


def rows(name):
    return list(csv.DictReader((HERE / name).open(newline="", encoding="utf-8")))


def require(ok, label):
    if not ok:
        raise SystemExit("FAIL " + label)


def key(r):
    return r["host_org_id"], " ".join(r["name"].casefold().split())


def replay(held, new, fixes, sources):
    """Held rows with 24 access corrections, then the new rows. Refuses anything that would change or repeat a held instrument."""
    held, by_id = [dict(r) for r in held], {}
    names = {key(r) for r in held if not r["withdrawn_date"]}
    by_id = {r["equipment_id"]: r for r in held}
    for f in fixes:
        r = by_id.get(f["equipment_id"])
        require(r and r["access_mode"] == "not_stated" and f["access_quote"] and f["access_url"] in sources, f["equipment_id"] + ": access correction not supported")
        r.update(access_mode=f["access_mode"], notes=f["notes"])
    top, out = max(int(i[4:]) for i in by_id), []
    for n, r in enumerate(new, top + 1):
        i = r["equipment_id"]
        require(i == f"EQP-{n:06d}", i + ": number not next")
        require(key(r) not in names, i + ": instrument already held")
        require(r["quote"] and r["source_ref"] in sources, i + ": no quote or source")
        require(r["access_mode"] == "not_stated" or (r["access_quote"] and r["access_url"] in sources), i + ": access stated without its words")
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
    new, fixes, sources = rows("inputs.csv"), rows("access_corrections.csv"), {r["url"] for r in rows("sources.csv")}
    out = io.StringIO(newline="")
    w = csv.DictWriter(out, list(held[0]), lineterminator="\r\n" if b"\r\n" in old[:2000] else "\n")
    w.writeheader()
    w.writerows(replay(held, new, fixes, sources))
    path = ROOT / "data/equipment.csv"
    if a.write:
        path.write_bytes(out.getvalue().encode())
    require(path.read_bytes() == out.getvalue().encode(), "data/equipment.csv differs from the replay")
    paid = next(i for i, r in enumerate(new) if r["access_mode"] != "not_stated")
    change = lambda i, **k: [*new[:i], new[i] | k, *new[i + 1:]]
    for label, args in (("already held", (held, change(0, host_org_id=held[0]["host_org_id"], name=held[0]["name"].upper()), fixes, sources)),
                        ("not next", (held, change(0, equipment_id="EQP-009999"), fixes, sources)),
                        ("no quote or source", (held, change(0, quote=""), fixes, sources)),
                        ("without its words", (held, change(paid, access_quote=""), fixes, sources)),
                        ("contact detail", (held, change(0, notes="Call 330-555-0100"), fixes, sources)),
                        ("not supported", (held, new, [fixes[0] | {"access_quote": ""}, *fixes[1:]], sources))):
        try:
            replay(*args)
        except SystemExit as stop:
            require(label in str(stop), f"planted error refused for another reason: {stop}")
        else:
            raise SystemExit("FAIL a planted error passed: " + label)
    read = 0
    if a.pages:
        fold, text = (lambda s: " ".join(s.split())), {}
        for r in new + fixes:
            for quote, url in ((r.get("quote"), r.get("source_ref")), (r["access_quote"], r["access_url"])):
                if quote:
                    if url not in text:
                        text[url] = fold((a.pages / (hashlib.sha256(url.encode()).hexdigest()[:16] + ".txt")).read_text(encoding="utf-8"))
                    require(fold(quote) in text[url], f"{r['equipment_id']}: words not on the page")
                    read += 1
    print(f"PASS {len(new)} instruments added, {len(fixes)} access corrections, {len(sources)} source pages, 6 planted errors refused" + (f", {read} quotes found on saved pages" if read else ""))


if __name__ == "__main__":
    main()
