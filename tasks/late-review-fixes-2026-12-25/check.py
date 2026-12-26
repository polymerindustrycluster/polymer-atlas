#!/usr/bin/env python3
"""Rebuild the late-review corrections from the base commit and compare. --write writes the tables."""
import argparse
import csv
import datetime
import hashlib
import io
import json
import re
import subprocess
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
WAVE = ROOT / "tasks/equipment-wave-3-2026-12-24"
LAB_FINDER = "tasks/lab-finder-2026-12-19/packet.json"
BY, READ = "claude-code equipment-wave-3-2026-12-24", "2026-12-24"
EQ, ORG, LOG = "data/equipment.csv", "data/organizations_OH.csv", "data/inclusion_log.csv"
FIELDS = {EQ: {"equipment_class", "access_mode", "observed_date", "notes"}, ORG: {"trade_names"}}
# A floor, not a proof: a reader judged each quote. "Rate of extrusion" is not a price.
WORDS = {"fee_for_service": r"\$|\bfees?\b|fee-|rates?\b(?! of)|pric|quot|invoiced|payment|reimburse|\d+ \d+ \d+",
         "collaboration": r"collaborat|partner|work with|cooperative", "member_access": r"member", "internal_only": r"\bonly\b"}
PINS = {"corrections.csv": "d351e987b5efce26539634713cf91815292e6f14a4497720d00bf582ffb61a96", "access_review.csv": "8232ed8fd846e6bcfc8c7f0cc47433dbfea5f0969c9eebc9c1b6fa7bc4d1e366", "holds.csv": "7ec949afadae5c9f3e42f354e2f76b0f7ba156770d74c41b70aaaba3b46ccca3",
        "inclusion_rows.csv": "0a593a843c459cfd797188c7c7635e6a20d9dce4bf38d93cecd1b3e28c025795", "readings.csv": "c3cd916812cfd4f117853a4581a7fc61e5b32bf84c6cf9465aba3c908e97edce", "waiting.csv": "90605f8509e780bd5bcf36568ba9f51ccbfd3e8d049e263927cddc9e056b9706"}


def require(ok, why):
    if not ok:
        raise SystemExit("FAIL " + why)


def table(raw):
    return list(csv.DictReader(io.StringIO(raw.decode("utf-8-sig"), newline="")))


def packet(name, raw=None):
    raw = (HERE / name).read_bytes() if raw is None else raw
    require(hashlib.sha256(raw).hexdigest() == PINS[name], name + ": not the file that was checked")
    return table(raw)


def dump(rows, raw):
    out = io.StringIO(newline="")
    w = csv.DictWriter(out, list(rows[0]), lineterminator="\r\n" if b"\r\n" in raw[:4000] else "\n")
    w.writeheader()
    w.writerows(rows)
    return out.getvalue().encode()


def same(path, held, rebuilt):
    require(held == rebuilt, path + " differs from the replay")


def iso(text):
    try:
        return datetime.date.fromisoformat(text).isoformat() == text
    except ValueError:
        return False


def held_wave():
    """The wave 3 packet: {record: its words}, the words held for each page, the reading dates, and the December 19 packet."""
    read = lambda name: table((WAVE / name).read_bytes())
    new, fixes = read("inputs.csv"), read("access_corrections.csv")
    pages = {}
    for r in [*new, *fixes]:
        for quote, url in ((r.get("quote"), r.get("source_ref")), (r["access_quote"], r["access_url"])):
            if quote:
                pages.setdefault(url, set()).add(quote)
    lab, words = json.loads((ROOT / LAB_FINDER).read_text(encoding="utf-8")), {}
    for part in ("records", "instruments"):
        for r in lab[part].values():
            if r.get("source") in lab["documents"]:
                words.setdefault(lab["documents"][r["source"]]["url"], set()).update([*r.get("anchors", []), r.get("passage", "")])
    return {"rows": {r["equipment_id"]: r for r in [*new, *fixes]}, "new": {r["equipment_id"] for r in new}, "fixes": {r["equipment_id"] for r in fixes},
            "pages": pages, "read": {r["url"]: r["read_date"] for r in read("sources.csv")}, "lab": words}


def judge(base, review, wave):
    """{record: access after this change}. Every wave row that states an access needs one decision, and the same words on the same page end the same way."""
    held = {r["equipment_id"]: r for r in base[EQ]}
    require({i for i, r in held.items() if r["created_by"] == BY} == wave["new"], "the wave rows in the table are not the packet's")
    final, by_words = {}, {}
    for d in review:
        ids, at = d["records"].split(";"), f'{d["access_url"]} {d["access_quote"][:40]}'
        require(d["reason"].strip() and int(d["rows"]) == len(ids), at + ": no reason, or the count is wrong")
        require(by_words.setdefault((d["access_url"], d["access_quote"]), d["final"]) == d["final"], at + ": the same words end two ways")
        for i in ids:
            r, mine = held.get(i), wave["rows"].get(i)
            require(r and mine and i not in final, i + ": unknown, or judged twice")
            require((mine["access_url"], mine["access_quote"], r["access_mode"], r["host_org_id"]) == (d["access_url"], d["access_quote"], d["on_main"], d["host_org_id"]), i + ": not the words or access held")
            final[i] = d["final"]
            if d["final"] == "not_stated":
                require(not d["proof"] and not d["proof_at"], i + ": not stated, yet words are given")
                continue
            require(d["final"] in WORDS, i + ": unknown access")
            require(d["proof"].strip() and re.search(WORDS[d["final"]], d["proof"], re.I), i + ": the words do not state this access")
            places = {"access quote": {d["access_quote"]}, "same page": wave["pages"].get(d["access_url"], ()), "page address": {d["access_url"]},
                      "row note": {mine["notes"]}, LAB_FINDER: wave["lab"].get(d["access_url"], ())}
            require(any(d["proof"] in t for t in places.get(d["proof_at"], ())), i + ": the words are not where the decision says")
            require(d["final"] == d["on_main"] or (d["final"] != "fee_for_service" and d["proof_at"] == "access quote"), i + ": a new access needs the row's own words, and none may become a fee")
    stated = {i for i in wave["rows"] if held[i]["access_mode"] != "not_stated"}
    require(set(final) == stated, f"{len(stated ^ set(final))} rows that state an access have no decision, or the reverse")
    return final


def replay(base, corrections, log, review, wave):
    """base: {path: rows}. Returns the same tables with every correction made; refuses a correction that does not fit what is held."""
    final = judge(base, review, wave)
    new = {p: [dict(r) for r in rows] for p, rows in base.items()}
    index = {p: {next(iter(r.values())): r for r in rows} for p, rows in new.items()}
    seen = set()
    for c in corrections:
        i, field, at = c["record"], c["field"], f'{c["record"]} {c["field"]}'
        row = index.get(c["file"], {}).get(i)
        require(row is not None, at + ": no such row")
        require(field in FIELDS.get(c["file"], ()), at + ": not a field this packet may change")
        require(at not in seen, at + ": corrected twice")
        require(row[field] == c["old"] and c["old"] != c["new"], at + ": the old value is not the one held")
        require(c["why"].strip() and c["url"].strip(), at + ": no reason or page")
        if c["file"] == EQ:
            require(i in wave["rows"], at + ": not a wave 3 instrument")
        if field == "access_mode":
            require(c["new"] == final.get(i), at + ": not the access that was decided")
            require(c["url"] == wave["rows"][i]["access_url"], at + ": not the page that was judged")
            require(c["quote"] == ("" if c["new"] == "not_stated" else wave["rows"][i]["access_quote"]), at + ": access needs the words that state it, and only then")
        elif field == "observed_date":
            require(i in wave["fixes"] and iso(c["new"]) and c["new"] == READ == wave["read"].get(row["source_ref"]) and c["url"] == row["source_ref"], at + ": no reading of this page on that date")
        elif field == "notes":
            says = f' Access is stated at {wave["rows"][i]["access_url"]}'
            require(c["new"] in (c["old"] + says + ".", c["old"] + says + ", read December 24, 2026."), at + ": may only name the page that states the access")
            require(final.get(i, "not_stated") != "not_stated", at + ": names a page for an access that is not stated")
        elif field == "equipment_class":
            require((i, c["new"]) == ("EQP-000252", "other_specified_in_notes"), at + ": not the class that was checked")
        elif field == "trade_names":
            merged = index[ORG].get(c["url"].removeprefix(ORG + " "))
            require(merged and merged["successor_org_id"] == i and c["new"] == f'{c["old"]}; {merged["legal_name"]}', at + ": not the name of a record merged into this one")
        seen.add(at)
        row[field] = c["new"]
    for i, access in final.items():
        require(index[EQ][i]["access_mode"] == access, i + ": decided but not corrected")
    held = {r["entity"] for r in base[LOG]}
    known = {r["site_id"] for r in wave["plants"]} | {r["org_id"] for r in base[ORG]}
    for x in log:
        require(list(x) == list(base[LOG][0]) and all(v.strip() for v in x.values()), x["entity"] + ": a blank or unknown column in the log")
        require(iso(x["date"]), x["entity"] + ": not a date")
        require(x["entity"].split()[0] in known, x["entity"] + ": not in the plant status packet")
        require(x["entity"] not in held, x["entity"] + ": already logged")
        held.add(x["entity"])
        new[LOG].append(dict(x))
    return new


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--base", required=True)
    ap.add_argument("--write", action="store_true")
    a = ap.parse_args()
    corrections, log, review, holds, readings, _ = (packet(n) for n in ("corrections.csv", "inclusion_rows.csv", "access_review.csv", "holds.csv", "readings.csv", "waiting.csv"))
    wave = held_wave() | {"plants": table((ROOT / "tasks/plant-status-2026-12-24/packet.csv").read_bytes())}
    paths = [EQ, LOG, ORG]
    raw = {p: subprocess.run(["git", "show", f"{a.base}:{p}"], cwd=ROOT, check=True, capture_output=True).stdout for p in paths}
    base = {p: table(b) for p, b in raw.items()}
    for p in paths:
        same(p + " as read", raw[p], dump(base[p], raw[p]))
    new = replay(base, corrections, log, review, wave)
    out = {p: dump(new[p], raw[p]) for p in paths}
    for p in paths:
        if a.write:
            (ROOT / p).write_bytes(out[p])
        same(p, (ROOT / p).read_bytes(), out[p])
    after = {r["equipment_id"]: r for r in new[EQ]}
    before = {r["equipment_id"]: r for r in base[EQ]}
    for h in holds:
        if h["value_here"] == "not_stated":
            require(all(after[i]["access_mode"] == "not_stated" for i in h["records"].split(";")), h["hold"] + ": held, yet the table states an access")
    cami = set(next(h["records"] for h in holds if h["hold"].startswith("CAMI")).split(";"))
    moved = {i for i in after if any(after[i][k] != before[i][k] for k in ("access_mode", "equipment_class"))}
    require({r["record"] for r in readings if (r["pull_request"], r["outcome"]) == ("700", "corrected")} - moved == cami, "a row the readings call corrected is neither changed nor held")

    pick = lambda rows, **k: next(i for i, r in enumerate(rows) if all(r[f] == v for f, v in k.items()))
    swap = lambda items, i, /, **k: [*items[:i], items[i] | k, *items[i + 1:]]
    none, note = pick(corrections, field="access_mode", new="not_stated"), pick(corrections, field="notes")
    joint, date = pick(corrections, field="access_mode", new="collaboration"), pick(corrections, field="observed_date")
    kind, name = pick(corrections, field="equipment_class"), pick(corrections, field="trade_names")
    paid, rate = pick(review, final="fee_for_service", proof_at="access quote"), next(i for i, r in enumerate(review) if "rate of extrusion" in r["access_quote"])
    toledo = next(i for i, r in enumerate(review) if "hand-in-hand" in r["access_quote"])
    npic, flex = next(i for i, r in enumerate(review) if "contract services facility" in r["access_quote"]), next(i for i, r in enumerate(review) if "Flexible Packaging" in r["access_quote"])
    c = lambda i, **k: (base, swap(corrections, i, **k), log, review, wave)
    d = lambda i, **k: (base, corrections, log, swap(review, i, **k), wave)
    x = lambda **k: (base, corrections, swap(log, 0, **k), review, wave)
    fee = lambda words, at="access quote": {"final": "fee_for_service", "proof": words, "proof_at": at}
    ids = review[flex]["records"].split(";")
    halves = [*swap(review, flex, records=";".join(ids[1:]), rows=len(ids) - 1), review[flex] | {"records": ids[0], "rows": 1, "final": "not_stated", "proof": "", "proof_at": ""}]
    was = set(review[paid]["records"].split(";"))
    promoted = base | {EQ: [r | {"access_mode": "collaboration"} if r["equipment_id"] in was else r for r in base[EQ]]}
    planted = [
        ("not a field", c(note, field="source_ref")), ("no such row", c(note, record="EQP-999999")), ("not a wave 3 instrument", c(kind, record="EQP-000800", old=before["EQP-000800"]["equipment_class"])),
        ("corrected twice", (base, [*corrections, corrections[note]], log, review, wave)), ("not the one held", c(none, old="member_access")), ("no reason or page", c(none, why=" ")), ("no reason or page", c(none, url=" ")),
        ("not the access that was decided", c(none, new="collaboration")), ("not the access that was decided", c(none, new="paid")), ("words that state it", c(none, quote="contract laboratory")), ("words that state it", c(joint, quote=" ")),
        ("not the page that was judged", c(none, url="https://example.org/")), ("decided but not corrected", (base, corrections[:none] + corrections[none + 1:], log, review, wave)),
        ("no reading of this page", c(date, new="not-a-date")), ("no reading of this page", c(date, new="2026")), ("no reading of this page", c(date, new="2026-12-25")),
        ("may only name the page", c(note, new="Rewritten.")), ("may only name the page", c(note, new=corrections[note]["old"] + " ")),
        ("not the class", c(kind, new="invented_class")), ("not the name of a record", c(name, new=corrections[name]["new"].replace("; ", " "))), ("not the name of a record", c(name, new=corrections[name]["old"] + "; Another Company")),
        ("do not state this access", d(rate, **fee("rate of extrusion"))), ("do not state this access", d(toledo, final="collaboration", proof="contract research", proof_at="access quote")),
        ("do not state this access", d(npic, **fee("contract services facility"))), ("not where the decision says", d(npic, **fee("Request a Quote", LAB_FINDER))), ("not where the decision says", d(flex, proof_at="access quote")),
        ("none may become a fee", (promoted, corrections, log, swap(review, paid, on_main="collaboration"), wave)), ("unknown access", d(paid, final="paid")),
        ("not the words or access held", d(paid, access_quote="$1 an hour")), ("same words end two ways", (base, corrections, log, halves, wave)), ("have no decision", (base, corrections, log, review[:paid] + review[paid + 1:], wave)),
        ("judged twice", (base, corrections, log, [*review, review[paid]], wave)), ("already logged", x(entity=log[1]["entity"])),
        ("not a date", x(date="yesterday")), ("blank or unknown column", x(decision="")), ("blank or unknown column", x(rule_cited=" ")), ("not in the plant status packet", x(entity="SITE-999999 Nowhere")),
    ]
    tests = [(label, lambda args=args: replay(*args)) for label, args in planted]
    for i, field, value in (("EQP-000656", "access_mode", "collaboration"), ("EQP-000322", "access_mode", "fee_for_service"), ("EQP-000012", "observed_date", "2026-12-26"),
                            ("EQP-000012", "notes", ""), ("EQP-000012", "source_ref", "https://example.org/"), ("EQP-000012", "equipment_id", "EQP-000011")):
        bad = dump([r | {field: value} if r["equipment_id"] == i else r for r in new[EQ]], raw[EQ])
        tests.append(("differs from the replay", lambda bad=bad: same(EQ, bad, out[EQ])))
    tests.append(("differs from the replay", lambda: same(LOG, dump(new[LOG][:-1], raw[LOG]), out[LOG])))
    tests += [("not the file that was checked", lambda n=n: packet(n, (HERE / n).read_bytes() + b" ")) for n in PINS]
    for label, run in tests:
        try:
            run()
        except SystemExit as stop:
            require(label in str(stop), f"planted error refused for another reason: {stop}, not {label}")
        else:
            raise SystemExit("FAIL a planted error passed: " + label)
    print(f"PASS {len(corrections)} cells on {len({c['record'] for c in corrections})} records, {len(review)} access quotes on {sum(int(r['rows']) for r in review)} rows, {len(log)} log lines, {len(tests)} planted errors refused")


if __name__ == "__main__":
    main()
