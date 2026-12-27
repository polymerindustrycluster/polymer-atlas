#!/usr/bin/env python3
"""Replay the released show rows onto a base commit and compare data/events.csv and data/event_participation.csv. --write writes them; --store DIR re-reads every quote on its saved page."""
import argparse
import csv
import hashlib
import html
import io
import re
import subprocess
from datetime import date
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
OLD = ROOT / "tasks/trade-show-refresh-2026-12-24/holds.csv"
BY, NEW = "claude-code shows-released-2026-12-25", "EVT-000099"
CONTACT = re.compile(r"[\w.+-]+@\w|\(?\b\d{3}\)?[-. ]\d{3}[-. ]\d{4}\b")
COPIED = ("participation_id", "event_id", "org_id", "edition_year", "edition_name", "role", "role_detail", "edition_dates", "edition_city", "edition_state",
          "evidence_source_name", "evidence_source_url", "evidence_date", "notes")


def rows(path):
    return list(csv.DictReader(Path(path).open(newline="", encoding="utf-8")))


def require(ok, label):
    if not ok:
        raise SystemExit("FAIL " + label)


def fold(s):
    return re.sub(r"\s+", "", html.unescape(s)).replace("’", "'").casefold()


def plain(s):
    return re.sub(r"\s+", " ", html.unescape(s)).replace("’", "'").casefold().strip()


def key(r):
    return r["event_id"], r["org_id"], r["edition_year"], r["role"]


def released(old):
    """The 57 listings the December 24 batch held only for site terms."""
    return {key(h): h["listed_name"] for h in old if h["kind"] == "participation" and h["reason"] in ("terms_unread", "terms_bar")}


def participation(held, new, holds, old, sources, events, orgs):
    waiting = released(old)
    holds = [h for h in holds if h["kind"] == "participation"]
    require(not {key(r) for r in new} & {key(h) for h in holds}, "a listing is both added and held")
    require({key(r) for r in new if r["event_id"] != NEW} | {key(h) for h in holds} == set(waiting), "a released listing is neither added nor held")
    require(all(h["reason"] in ("trade_name", "short_name", "bare_group_name", "second_family_no_agreement") and h["why"] for h in holds), "a held listing has no reason")
    other = {(key(h), fold(h["listed_name"])) for h in old if h["kind"] == "participation" and key(h) not in waiting}
    seen, top, out = {key(r) for r in held}, max(int(r["participation_id"][4:]) for r in held), []
    for r in new:
        i = r["participation_id"]
        require(re.fullmatch(r"EVP-\d{6}", i) and int(i[4:]) > top, i + ": number already used or out of order")
        top = int(i[4:])
        require(key(r) not in seen, i + ": already held")
        require((key(r), fold(r["listed_name"])) not in other, i + ": held on December 24 for another reason")
        require(r["event_id"] in events and r["org_id"] in orgs, i + ": no such event or organization")
        require(r["event_id"] == NEW or waiting[key(r)] == r["listed_name"], i + ": listed name differs from the held one")
        require(re.search(r"\w\w", r["quote"]) and fold(r["listed_name"]) in fold(r["quote"] + r["second_quote"]) and r["evidence_source_url"] in sources, i + ": no quote or source")
        printed = re.findall(r'(?:Booth: |"boothNumber":")([\w,]+)', r["quote"] + " " + r["second_quote"])
        require(r["role_detail"].replace(", ", ",") == ("Booth " + printed[0] if printed else ""), i + ": booth is not the printed one")
        require(bool(r["second_url"]) == bool(r["second_quote"]) and (not r["second_url"] or r["second_url"] in sources), i + ": no quote or source")
        require(r["evidence_date"] == sources[r["evidence_source_url"]], i + ": date is not the day the page was read")
        require(not CONTACT.search(" ".join(v for c, v in r.items() if not c.endswith("_url"))), i + ": contact detail")
        seen.add(key(r))
        also = f"; {r['second_url']} (read {sources[r['second_url']]})" if r["second_url"] not in ("", r["evidence_source_url"]) else ""
        out.append({c: r[c] for c in COPIED} | dict(sources=f"{r['evidence_source_url']} (read {r['evidence_date']}; listed as \"{r['listed_name']}\"){also}",
                                                    verification_tier="A", last_verified=r["evidence_date"], created_by=BY))
    return [dict(r) for r in held] + out


def series(held, new, changes, sources):
    held = [dict(r) for r in held]
    by_id = {r["event_id"]: r for r in held}
    require(len(by_id) == len({c["event_id"] for c in changes} | set(by_id)), "no such series")
    require([r["event_id"] for r in new] == [NEW] and NEW not in by_id, "the new series number is already used")
    require(new[0]["cadence"] in " ".join(said(new[0])), "the new series cadence is not in the organizer's words")
    require(all(url in new[0]["sources"] for url in sources if "amiplastics" in url) and new[0]["status"] == "active", "the new series has no source")
    require({c["event_id"] for c in changes if c["status_new"] == "merged"} == set(re.findall(r"EVT-\d{6}", new[0]["notes"])), "the merged rows are not the ones the new series names")
    for c in changes:
        r, i = by_id[c["event_id"]], c["event_id"]
        read = [(c["source_url"], c["quote"])] + [(c["second_url"], c["second_quote"])] * bool(c["second_url"])
        require(all(quote and url in sources for url, quote in read) and sources[c["source_url"]] == c["read_date"], i + ": no quote or source")
        require(r["status"] == "active" and c["status_new"] in ("", "merged", "closed"), i + ": status cannot change")
        require(c["status_new"] != "merged" or (NEW in c["note_added"] and r["name"] in new[0]["trade_names"].split("; ") and i in new[0]["notes"]), i + ": merged without naming its successor")
        if c["status_new"]:
            r["status"], r["status_date"], r["status_source"] = c["status_new"], c["read_date"], c["source_url"]
        r["notes"] += " " * bool(c["note_added"] and r["notes"]) + c["note_added"]
        r["sources"] += "".join(f"; {url} (read {c['read_date']})" for url in dict.fromkeys(url for url, _ in read))
        r["last_verified"] = c["read_date"]
    return held + [dict(r) for r in new]


def said(r):
    """The organizer's words that a new series row quotes."""
    return re.findall(r'"([^"]+)"', r["subject_note"]) + re.findall(r'"([^"]+)"', r["notes"])


def editions(nexts, sources, ids, ended=()):
    for n in nexts:
        require(n["event_id"] not in ended, "next edition " + n["event_id"] + ": the series has ended")
        i, first, last = "next edition " + n["event_id"], date.fromisoformat(n["start_date"]), date.fromisoformat(n["end_date"])
        require(n["event_id"] in ids and n["quote"] and n["url"] in sources and n["use"] == "ready", i + ": no quote or source")
        require(0 <= (last - first).days <= 10 and str(first.year) == n["edition_year"] and n["edition_year"] in n["quote"], i + ": dates out of order")
        days = [int(d) for d in re.findall(r"(?<!\d)\d{1,2}(?!\d)", n["dates_as_printed"])]
        months = re.findall(r"[A-Z][a-z]{2,}", n["dates_as_printed"])
        require(days == [first.day, last.day] and months and months[0].startswith(first.strftime("%b")) and months[-1].startswith(last.strftime("%b")), i + ": dates differ from the printed ones")
        require(fold(n["dates_as_printed"]) in fold(n["quote"]), i + ": dates differ from the printed ones")


def quotes(new, added, changes, nexts, text):
    """Every claim has a page and at least three letters or digits of its words; given the saved pages, the words are there as whole words."""
    reads = [(r["event_id"], [url for url in re.findall(r"https?://\S+", r["sources"])], quote) for r in added for quote in [*said(r), r["name"]]]
    require(all(re.search(r"\w", r["subject_note"]) and len(said(r)) >= 2 for r in added), "the new series quotes nobody")
    for r in [*new, *changes, *nexts]:
        i = r.get("participation_id") or r["event_id"]
        reads.append((i, [r.get("evidence_source_url") or r.get("source_url") or r.get("url")], r["quote"]))
        second = (r.get("second_url") or "").strip(), (r.get("second_quote") or "").strip()
        require(bool(second[0]) == bool(second[1]), f"{i}: a second page without its words, or the reverse")
        if second[0]:
            reads.append((i, [second[0]], second[1]))
    for i, urls, quote in reads:
        quote = plain(quote)
        require(all(urls) and len(re.findall(r"\w", quote)) >= 3, f"{i}: no words quoted")
        if text:
            whole = re.compile(r"(?<!\w)" * bool(re.match(r"\w", quote)) + re.escape(quote) + r"(?!\w)" * bool(re.search(r"\w$", quote)))
            require(any(whole.search(t) for url in urls for t in text[url]), f"{i}: words not on the page")
    return len(reads)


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
    ap.add_argument("--base", required=True, help="commit before this change")
    ap.add_argument("--write", action="store_true")
    ap.add_argument("--store", type=Path, help="folder that holds raw/")
    a = ap.parse_args()
    new, holds, added, changes, nexts, pages = (rows(HERE / n) for n in ("inputs.csv", "HELD.csv", "new_series.csv", "series_changes.csv", "next_editions.csv", "sources.csv"))
    old, sources = rows(OLD), {p["url"]: p["read_date"] for p in pages}
    require((HERE / "INPUTS.sha256").read_text() == "".join(f"{p['sha256']}  {p['path']}\n" for p in pages), "INPUTS.sha256 differs from sources.csv")
    held, events = base(a.base, "event_participation.csv"), base(a.base, "events.csv")
    orgs = {r["org_id"] for p in [*(ROOT / "data").glob("organizations_*.csv"), ROOT / "data/ecosystem.csv"] for r in rows(p)}
    require(not {h["event_id"] for h in holds if h["kind"] == "series"} & {c["event_id"] for c in changes}, "a held series is changed")
    require({h["event_id"] for h in old if h["kind"] == "series" and h["reason"] in ("robots_barred", "terms_bar")} <= {r["event_id"] for r in [*holds, *changes]}, "a released series is neither changed nor held")
    after = series(events, added, changes, sources)
    ids = {r["event_id"] for r in after}
    args = lambda n=new, h=holds: (held, n, h, old, sources, ids, orgs)
    joined = participation(*args())
    require(len({(r["event_id"], r["edition_year"], r["edition_dates"]) for r in new}) == len({(r["event_id"], r["edition_year"]) for r in new}), "one edition has two sets of dates")
    ended = {c["event_id"] for c in changes if c["status_new"]}
    editions(nexts, sources, ids, ended)

    text = {}
    if a.store:
        for p in pages:
            raw = (a.store / p["path"]).read_bytes()
            require(hashlib.sha256(raw).hexdigest() == p["sha256"], "checksum differs: " + p["path"])
            t = raw.decode("utf-8", "replace")
            text[p["url"]] = plain(t), plain(re.sub(r"<[^>]+>", " ", re.sub(r"(?is)<(script|style)\b.*?</\1>", " ", t)))

    read = quotes(new, added, changes, nexts, text)
    same("event_participation.csv", joined, a.write)
    same("events.csv", after, a.write)

    change = lambda **k: [new[0] | k, *new[1:]]
    alter = lambda event, **k: [c | k if c["event_id"] == event else c for c in changes]
    first, other = held[0], next(h for h in old if h["reason"] == "combined_list")
    merged = next(c["event_id"] for c in changes if c["status_new"] == "merged")
    closed = next(c["event_id"] for c in changes if c["status_new"] == "closed")
    tire = next(n for n in nexts if n["event_id"] == "EVT-000095")
    cases = [("neither added nor held", lambda: participation(*args(new[1:]))),
             ("both added and held", lambda: participation(*args(h=[*holds, {**holds[0], **{c: new[0][c] for c in ("event_id", "org_id", "edition_year", "role")}}]))),
             ("neither added nor held", lambda: participation(*args([*new, new[0] | {c: other[c] for c in ("event_id", "org_id", "edition_year", "role")}]))),
             ("already used or out of order", lambda: participation(*args(change(participation_id=first["participation_id"])))),
             ("already held", lambda: participation(*args([*new, new[-1] | {"participation_id": "EVP-999999"}]))),
             ("differs from the held one", lambda: participation(*args(change(listed_name="Somebody Else")))),
             ("no quote or source", lambda: participation(*args(change(quote="Booth 1", second_quote="x y")))),
             ("no such event", lambda: participation(*args([*new[:-1], new[-1] | {"org_id": "ORG-999999"}]))),
             ("day the page was read", lambda: participation(*args(change(evidence_date="2026-12-01")))),
             ("contact detail", lambda: participation(*args(change(edition_name="Call 330-555-0100")))),
             ("booth is not the printed one", lambda: participation(*args(change(role_detail="Booth 9Z99")))),
             ("not the ones the new series names", lambda: series(events, added, [c for c in changes if c["event_id"] != merged], sources)),
             ("the series has ended", lambda: editions([nexts[0] | {"event_id": closed}], sources, ids, ended)),
             ("differ from the printed", lambda: editions([nexts[0] | {"end_date": nexts[0]["start_date"]}], sources, ids)),
             ("without naming its successor", lambda: series(events, added, alter(merged, note_added="Merged."), sources)),
             ("without naming its successor", lambda: series(events, [added[0] | {"trade_names": ""}], changes, sources)),
             ("status cannot change", lambda: series(events, added, alter(closed, status_new="discontinued"), sources)),
             ("already used", lambda: series([*events, added[0]], added, changes, sources)),
             ("no quote or source", lambda: series(events, added, alter(merged, quote=""), sources)),
             ("differ from the printed", lambda: editions([nexts[0] | {"end_date": "2027-06-04"}], sources, ids)),
             ("differ from the printed", lambda: editions([tire | {"start_date": "2028-06-30", "end_date": "2028-07-01"}], sources, ids)),
             ("no words quoted", lambda: quotes(change(quote=" "), added, changes, nexts, text)),
             ("no words quoted", lambda: quotes(new, added, alter(closed, quote=" "), nexts, text)),
             ("no words quoted", lambda: quotes(new, added, changes, [nexts[0] | {"quote": "\u00a0"}], text)),
             ("without its words", lambda: quotes(change(second_quote=" "), added, changes, nexts, text)),
             ("without its words", lambda: quotes(new, added, alter(closed, second_url=""), nexts, text)),
             ("quotes nobody", lambda: quotes(new, [added[0] | {"subject_note": "Films.", "notes": ""}], changes, nexts, text)),
             ("not in the organizer's words", lambda: series(events, [added[0] | {"cadence": "biennial"}], changes, sources))]
    if text:
        biennial = added[0] | {"cadence": "biennial", "notes": added[0]["notes"].replace("new annual", "new biennial")}
        cases += [("words not on the page", lambda: quotes(change(quote=new[1]["quote"], evidence_source_url=new[-1]["evidence_source_url"]), added, [], [], text)),
                  ("words not on the page", lambda: quotes(change(quote=new[0]["quote"][:-1]), added, [], [], text)),
                  ("words not on the page", lambda: quotes(new, [biennial], changes, nexts, text))]
    for label, call in cases:
        try:
            call()
        except SystemExit as stop:
            require(label in str(stop), f"planted error refused for another reason: {stop}")
        else:
            raise SystemExit("FAIL a planted error passed: " + label)
    print(f"PASS {len(new)} participation rows and {len(added)} series added, {len(changes)} series changed, {sum(h["kind"] == "participation" for h in holds)} listings and {sum(h["kind"] == "series" for h in holds)} series still held, {len(pages)} pages, "
          f"{len(cases)} planted errors refused, " + (f"{read} quotes found on the saved pages" if text else "quotes not replayed (no --store)"))


if __name__ == "__main__":
    main()
