#!/usr/bin/env python3
"""Build waiting/8-*.csv to waiting/11-*.csv, the lists the owner added on 2026-12-25. No network.

  python3 tasks/archive-kit-2026-12-25/make_extra_lists.py --people FILE... --records FILE --plants FILE
          --questions FILE... --leads-only HOST... --pages DIR

--people, --records and --plants are lists of confirmed facts with the kit's header. --websites defaults to
list 11 and waiting/later/websites-need-owner-ruling.csv, which together hold the 224 candidates, so a second run gives the same lists. --pages is a folder of saved pages, each found by the hash in the list. A
quote too short or too bare to use is widened with the words printed beside it on that saved page; the confirmed words
always stay inside it. --leads-only names hosts that may only be used as leads: no fact on them is listed.
A left-out row is not a finding that the fact is false."""
import argparse, collections, csv, hashlib, re, sys
from pathlib import Path
from urllib.parse import urlsplit

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "scripts"))
sys.path.insert(0, str(HERE))
import check_evidence_binding as gate  # noqa: E402
from capture import COLS, url_problem  # noqa: E402

CONTACT = re.compile(r"[\w.+-]+\s*(@|\[at\]|\(at\))\s*[\w-]+|\+?1?[-. (]*\d{3}\)?[-. /]{1,3}\d{3}[-. ]{1,2}\d{4}|\b(e-?mail|phone|tel|fax)\b", re.I)
WIDEST = 320  # characters in a widened quote


def rd(p):
    with open(p, newline="", encoding="utf-8") as fh:
        return list(csv.DictReader(fh))


def write(stem, rows):
    rows = sorted({tuple(r[c] for c in COLS): r for r in rows}.values(), key=lambda r: (r["record_id"], r["claim_type"], r["claim_detail"], r["url"]))
    with open(HERE / "waiting" / f"{stem}.csv", "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, COLS, lineterminator="\n", extrasaction="ignore")
        w.writeheader()
        w.writerows(rows)
    print(f"{stem}: {len(rows)} facts, {len({r['record_id'] for r in rows})} records, {len({r['url'] for r in rows})} pages")


def saved_texts(folder, wanted):
    """{hash: page text} for the saved pages a list names."""
    out = {}
    for p in sorted(folder.rglob("*")):
        if p.is_file() and p.stat().st_size <= gate.MAX_CAPTURE_BYTES:
            data = p.read_bytes()
            sha = hashlib.sha256(data).hexdigest()
            if sha in wanted and sha not in out:
                try:
                    out[sha] = gate.capture_text(data)
                except Exception:
                    continue
    return out


def widen(text, quote, good, limit=WIDEST):
    """The shortest run of whole words on the page that holds the quote and passes good(), or ''."""
    best = ""
    for m in re.finditer(re.escape(quote), text):
        if (m.start() and text[m.start() - 1].isalnum()) or text[m.end():m.end() + 1].isalnum():
            continue
        left = [m.start()] + [w.start() for w in reversed(list(re.finditer(r"\S+", text[max(0, m.start() - limit):m.start()])))]
        left = [left[0]] + [max(0, m.start() - limit) + n for n in left[1:]]
        right = [m.end()] + [m.end() + w.end() for w in re.finditer(r"\S+", text[m.end():m.end() + limit])]
        for a in left:
            for b in right:
                if b - a > (len(best) - 1 if best else limit):
                    break
                part = text[a:b]
                if good(part):
                    best = part
                    break
    return best


def place_shown(quote, names, places):
    """The quote prints a held town (or county) with its own state, outside the company's name."""
    for name in sorted(names, key=len, reverse=True):
        quote = re.sub(r"\b" + r"[\W_]+".join(map(re.escape, name.split())) + r"\b", " ", quote, flags=re.I)
    for place, st in places:
        full = "|".join(k for k, v in gate.STATE_NAMES.items() if v == st)
        if re.search(rf"\b(?i:{re.escape(place)})\b[\s,]+(?:{st}\b|(?i:{full})\b)", quote):
            return True
    return False


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--people", nargs="+", type=Path, required=True)
    ap.add_argument("--hold-people", nargs="*", default=[], help="record_ids a reader held")
    ap.add_argument("--records", type=Path, required=True)
    ap.add_argument("--plants", type=Path, required=True)
    ap.add_argument("--websites", nargs="+", type=Path, default=[HERE / "waiting/11-websites-every-state.csv", HERE / "waiting/later/websites-need-owner-ruling.csv"])
    ap.add_argument("--questions", nargs="+", type=Path, required=True, help="wrong_records.csv files: companies with an open question")
    ap.add_argument("--leads-only", nargs="*", default=[])
    ap.add_argument("--pages", type=Path, required=True)
    a = ap.parse_args()
    people, records = [r for p in a.people for r in rd(p)], rd(a.records)
    plants, sites = rd(a.plants), [r for p in a.websites for r in rd(p)]
    texts = saved_texts(a.pages, {r["page_sha256"] for r in people + records + plants + sites} - {""})
    idx = gate.Index.load()
    left = collections.defaultdict(collections.Counter)

    def usable(stem, r):
        """The row with a quote the gate can use, or None, with the reason counted."""
        r = dict(r, quote=gate.norm_space(r["quote"]))
        why = url_problem(r["url"])
        host = (urlsplit(r["url"]).hostname or "").lower()
        if not why and any(host == h or host.endswith("." + h) for h in a.leads_only):
            why = "a source we may only use as a lead"
        if not why and not r["quote"]:
            why = "no quote"
        if not why and len(r["quote"]) < 20:
            who = r["record_id"].rsplit(":", 1)[-1] if r["record_id"].startswith("NEW:") else ""
            r["quote"] = widen(texts.get(r["page_sha256"], ""), r["quote"], lambda q: len(q) >= 20 and who in q and not CONTACT.search(q))
            why = "" if r["quote"] else "quote under 20 characters"
        if not why and CONTACT.search(r["quote"] + " " + r["claim_detail"]):
            why = "quote holds contact details"
        if why:
            left[stem][why] += 1
            return None
        return r

    kept, lost = [], set()
    for r in people:
        got = None if r["record_id"] in a.hold_people else usable("8-researchers", r)
        if got:
            kept.append(got)
        else:
            lost.add(r["record_id"])
    write("8-researchers", [r for r in kept if r["record_id"] not in lost])
    print("  people left out, because a fact they need cannot be archived:", len(lost), sorted(lost))
    write("9-company-fixes", filter(None, (usable("9-company-fixes", r) for r in records)))
    write("10-new-source-plants", filter(None, (usable("10-new-source-plants", r) for r in plants)))

    ready, waiting, open_question = [], [], {r["org_id"] for p in a.questions for r in rd(p)}
    for r in sites:
        oid, org = r["record_id"], idx.orgs[r["record_id"]]
        names = idx.held_keys("organizations", oid) | idx.own_texts(oid)
        held = [(org.get("hq_city"), org.get("hq_state")), (org.get("hq_county"), org.get("hq_state"))]
        for s in idx.sites.values():
            if s["org_id"] == oid:
                held += [(s.get("city"), s.get("state")), (s.get("county"), s.get("state"))]
        places = {(p + " County" * (n % 2), gate.state_code(st)) for n, (p, st) in enumerate(held) if p and gate.state_code(st)}

        def good(q):
            key = f" {gate.squash(q)} "
            return len(q) >= 20 and any(f" {n} " in key for n in names) and place_shown(q, names, places) and not CONTACT.search(q)
        got = None if oid in open_question else usable("11-websites-every-state", r)
        left["11-websites-every-state"]["open question about the company record"] += oid in open_question
        quote = got and (got["quote"] if good(got["quote"]) else widen(texts.get(r["page_sha256"], ""), got["quote"], good))
        if quote:
            ready.append(dict(got, quote=quote, claim_detail=got["claim_detail"].partition("; quote:")[0] + "; quote: " + quote))
        else:
            if got:
                left["11-websites-every-state"]["page text near the quote does not show a held name with a held town and state"] += 1
            waiting.append(r)
    write("11-websites-every-state", ready)
    write("later/websites-need-owner-ruling", waiting)
    for stem, why in left.items():
        print(f"  {stem} left out: " + "; ".join(f"{n} {k}" for k, n in why.most_common()))


if __name__ == "__main__":
    main()
