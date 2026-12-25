#!/usr/bin/env python3
"""Replay the trade show refresh onto a base commit and compare data/events.csv and data/event_participation.csv. --write writes them; --pages DIR re-reads every quote in saved page text."""
import argparse
import csv
import hashlib
import io
import re
import subprocess
from datetime import date
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
BY, SEEN = "claude-code trade-show-refresh-2026-12-24", "2026-12-24"
CONTACT = re.compile(r"[\w.+-]+@\w|\(?\b\d{3}\)?[-. ]\d{3}[-. ]\d{4}\b")
COPIED = ("participation_id", "event_id", "org_id", "edition_year", "edition_name", "role", "role_detail", "edition_dates", "edition_city", "edition_state",
          "evidence_source_name", "evidence_source_url", "evidence_date", "notes")


def rows(name):
    return list(csv.DictReader((HERE / name).open(newline="", encoding="utf-8")))


def require(ok, label):
    if not ok:
        raise SystemExit("FAIL " + label)


def fold(s):
    """Compare without spaces, dot leaders or quote style: a PDF breaks its lines anywhere."""
    return re.sub(r"[\s.\u00a0]+", "", s.replace("’", "'").replace("“", '"').replace("”", '"')).casefold()


def key(r):
    return r["event_id"], r["org_id"], r["edition_year"], r["role"]


def participation(held, new, fixes, holds, sources, events, orgs):
    """Corrected held rows, then the new rows. Refuses a repeat, a held match, or a row without its words."""
    held = [dict(r) for r in held]
    by_id = {r["participation_id"]: r for r in held}
    for f in fixes:
        r, i = by_id.get(f["participation_id"]), f["participation_id"]
        require(r and f["field"] == "org_id" and r["org_id"] == f["old"] and f["new"] in orgs and f["quote"] and f["source_url"] == r["evidence_source_url"], i + ": correction not supported")
        r[f["field"]], r["last_verified"] = f["new"], SEEN
        r["sources"] += f"; {f['source_url']} (read {SEEN})"
        r["notes"] += " " + f["note_added"]
    seen, top, out = {key(r) for r in held}, max(int(i[4:]) for i in by_id), []
    refused = {(h["event_id"], h["org_id"], h["edition_year"], h["role"], fold(h["listed_name"])) for h in holds if h["kind"] == "participation"}
    for r in new:
        i = r["participation_id"]
        require(re.fullmatch(r"EVP-\d{6}", i) and int(i[4:]) > top, i + ": number already used or out of order")
        top = int(i[4:])
        require(key(r) not in seen, i + ": already held")
        require((*key(r), fold(r["listed_name"])) not in refused, i + ": in holds.csv")
        require(r["event_id"] in events and r["org_id"] in orgs, i + ": no such event or organization")
        require(re.search(r"\w\w", r["quote"]) and r["evidence_source_url"] in sources, i + ": no quote or source")
        require(bool(r["second_url"]) == bool(r["second_quote"]) and (not r["second_url"] or r["second_url"] in sources), i + ": no quote or source")
        require(not CONTACT.search(" ".join(v for c, v in r.items() if not c.endswith("_url"))), i + ": contact detail")
        seen.add(key(r))
        also = f"; {r['second_url']} (read 2026-12-25)" if r["second_url"] else ""
        out.append({c: r[c] for c in COPIED} | dict(sources=f"{r['evidence_source_url']} (read {SEEN}; listed as \"{r['listed_name']}\"){also}", verification_tier="A",
                                                     last_verified=SEEN, created_by=BY))
    return held + out


def series(held, updates, sources, held_back):
    held = [dict(r) for r in held]
    by_id = {r["event_id"]: r for r in held}
    for u in updates:
        r, i = by_id.get(u["event_id"]), u["event_id"]
        require(i not in held_back, i + ": in holds.csv")
        read = [(u["source_url"], u["quote"])] + [(u["second_url"], u["second_quote"])] * bool(u["second_url"])
        require(r and bool(u["second_url"]) == bool(u["second_quote"]) and all(quote and url in sources for url, quote in read), i + ": no quote or source")
        if u["geography_note_new"]:
            require(r["geography_note"] == u["geography_note_old"], i + ": geography note is not the one that was read")
            r["geography_note"] = u["geography_note_new"]
        r["notes"] += " " * bool(u["note_added"] and r["notes"]) + u["note_added"]
        r["sources"] += "".join(f"; {url} (read {SEEN})" for url, _ in read)
        r["last_verified"] = SEEN
    return held


def editions(nexts, sources, held_back):
    """The hand-off list: each ready row has real dates in order, in its edition's year, and is not held."""
    for n in nexts:
        i = "next edition " + n["event_id"]
        require(re.search(r"\w\w", n["quote"]) and n["url"] in sources, i + ": no quote or source")
        require((n["event_id"] in held_back) == (n["use"] == "not confirmed by the second reader"), i + ": use does not match holds.csv")
        require(n["use"] in ("ready", "city only; no dates announced yet", "not confirmed by the second reader"), i + ": unknown use")
        if n["use"] == "ready":
            first, last = date.fromisoformat(n["start_date"]), date.fromisoformat(n["end_date"])
            require(0 <= (last - first).days <= 10 and str(first.year) == n["edition_year"], i + ": dates out of order")
            require(all(re.search(rf"(?<!\d)0?{d.day}(?!\d)", n["dates_as_printed"]) for d in (first, last)), i + ": dates differ from the printed ones")
            require(any(m in n["dates_as_printed"].upper() for m in (first.strftime("%b").upper(), f"{first.month}月", f"{first.month:02d}", f"{first.month}/", f".{first.month}.")), i + ": month differs from the printed one")


def base(ref, name):
    raw = subprocess.run(["git", "show", f"{ref}:data/{name}"], cwd=ROOT, check=True, capture_output=True).stdout.decode()
    return list(csv.DictReader(io.StringIO(raw, newline="")))


def same(name, want, write):
    out, path = io.StringIO(newline=""), ROOT / "data" / name
    w = csv.DictWriter(out, list(want[0]), lineterminator="\n")
    w.writeheader()
    w.writerows(want)
    if write:
        path.write_bytes(out.getvalue().encode())
    require(path.read_bytes() == out.getvalue().encode(), f"data/{name} differs from the replay")


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--base", required=True)
    ap.add_argument("--write", action="store_true")
    ap.add_argument("--pages", type=Path, help="folder of saved page text named by sha256(url)[:16].txt")
    a = ap.parse_args()
    new, fixes, holds, updates, sources = rows("inputs.csv"), rows("corrections.csv"), rows("holds.csv"), rows("series_updates.csv"), {r["url"] for r in rows("sources.csv")}
    held, events = base(a.base, "event_participation.csv"), base(a.base, "events.csv")
    orgs = {r["org_id"] for p in [*(ROOT / "data").glob("organizations_*.csv"), ROOT / "data/ecosystem.csv"] for r in csv.DictReader(p.open(newline="", encoding="utf-8"))}
    ids = {r["event_id"] for r in events}
    held_back = {h["event_id"] for h in holds if h["kind"] == "series"}
    args = lambda n=new, f=fixes: (held, n, f, holds, sources, ids, orgs)
    same("event_participation.csv", participation(*args()), a.write)
    same("events.csv", series(events, updates, sources, held_back), a.write)

    nexts = rows("next_editions.csv")
    editions(nexts, sources, held_back)
    change = lambda **k: [new[0] | k, *new[1:]]
    h = next(h for h in holds if h["reason"] == "terms_unread")
    row = held[0]
    for label, call in (("already held", lambda: participation(*args(change(**{c: row[c] for c in ("event_id", "org_id", "edition_year", "role")})))),
                        ("in holds.csv", lambda: participation(*args(change(**{c: h[c] for c in ("event_id", "org_id", "edition_year", "role", "listed_name")})))),
                        ("out of order", lambda: participation(*args(change(participation_id="EVP-000001")))),
                        ("no quote or source", lambda: participation(*args(change(quote="")))),
                        ("contact detail", lambda: participation(*args(change(role_detail="Call 330-555-0100")))),
                        ("in holds.csv", lambda: participation(*args(change(**{c: h[c] for c in ("event_id", "org_id", "edition_year", "role")}, listed_name=h["listed_name"].upper())))),
                        ("dates out of order", lambda: editions([nexts[0] | {"end_date": "2027-01-01"}], sources, held_back)),
                        ("not supported", lambda: participation(*args(f=[fixes[0] | {"field": "event_id"}]))),
                        ("no such event", lambda: participation(*args(change(org_id="ORG-999999")))),
                        ("not supported", lambda: participation(*args(f=[fixes[0] | {"old": "ORG-000001"}]))),
                        ("not the one that was read", lambda: series(events, [u | {"geography_note_old": "x"} for u in updates if u["geography_note_new"]], sources, held_back))):
        try:
            call()
        except SystemExit as stop:
            require(label in str(stop), f"planted error refused for another reason: {stop}")
        else:
            raise SystemExit("FAIL a planted error passed: " + label)
    read = 0
    if a.pages:
        text = {}
        second = [dict(event_id=u["event_id"], url=u["second_url"], quote=u["second_quote"]) for u in updates + new if u["second_url"]]
        for r in new + fixes + updates + second + rows("next_editions.csv"):
            url = r.get("evidence_source_url") or r.get("source_url") or r["url"]
            if url not in text:
                text[url] = fold((a.pages / (hashlib.sha256(url.encode()).hexdigest()[:16] + ".txt")).read_text(encoding="utf-8"))
            require(fold(r["quote"]) in text[url], f"{r.get('participation_id') or r['event_id']}: words not on the page")
            read += 1
    print(f"PASS {len(new)} participation rows added, {len(fixes)} corrected, {len(updates)} series rows refreshed, {len(holds)} holds, {len(sources)} source pages, "
          "11 planted errors refused" + (f", {read} quotes found on saved pages" if read else ""))


if __name__ == "__main__":
    main()
