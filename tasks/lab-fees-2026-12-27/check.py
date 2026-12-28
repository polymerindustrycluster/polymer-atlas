#!/usr/bin/env python3
"""Lab offers that become `fee_for_service` under the owner's ruling of December 27 (SCHEMA 4.19, v1.24.11).

    check.py --base COMMIT --store DIR           compare data/lab_test_offerings.csv with the rule applied to the base
    check.py --base COMMIT --store DIR --write   write it

pages.csv names each page cited by a `not_stated` offer and the sentence that offers testing to customers. A page
with no sentence is held: its rows stay `not_stated`. DIR is the Atlas store, which holds the saved pages."""
import argparse
import csv
import hashlib
import html
import io
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
TABLE = "data/lab_test_offerings.csv"
sys.path.insert(0, str(ROOT / "scripts"))
import lab_finder  # noqa: E402


def rows(text):
    return list(csv.DictReader(io.StringIO(text, newline="")))


def at(base, path):
    return subprocess.run(["git", "-C", str(ROOT), "show", f"{base}:{path}"], check=True, capture_output=True).stdout.decode()


def key(text):
    return re.sub(r"\W+", " ", html.unescape(text)).lower().strip()


def page_text(path, digest):
    raw = path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != digest:
        raise ValueError(f"{path.name}: checksum differs")
    if path.suffix == ".pdf":
        return key(subprocess.run(["pdftotext", "-", "-"], input=raw, check=True, capture_output=True).stdout.decode())
    text = re.sub(r"(?is)<(script|style|noscript|svg)\b.*?</\1>", " ", raw.decode("utf-8", "replace"))
    return key(re.sub(r"<[^>]+>", " ", text))


def apply(text, pages, sites, read):
    """The table with the rule applied. sites: {host: website}. read(page) gives the words on its saved copy."""
    ruled = {}
    for p in pages:
        where = p["host_org_id"], p["source_page"]
        if where in ruled:
            raise ValueError(f"{where}: listed twice")
        if p["sentence"]:
            if not lab_finder.own_page(p["offer_page"], sites[p["host_org_id"]]):
                raise ValueError(f"{where}: the offer is not on the lab's own site")
            if len(key(p["sentence"]).split()) < 6 or key(p["sentence"]) not in read(p):
                raise ValueError(f"{where}: the sentence is not on the saved page")
        elif not p["held_because"]:
            raise ValueError(f"{where}: neither a sentence nor a reason to hold")
        ruled[where] = bool(p["sentence"])
    table, used = rows(text), set()
    for r in table:
        if r["access_mode"] == "not_stated" and not r["withdrawn_date"]:
            where = r["host_org_id"], r["source_ref"].split("#")[0]
            if where not in ruled:
                raise ValueError(f"{r['offering_id']}: its page is not in pages.csv")
            used.add(where)
            if ruled[where]:
                r["access_mode"] = "fee_for_service"
    if used != set(ruled):
        raise ValueError(f"no offer cites {sorted(set(ruled) - used)}")
    out = io.StringIO()
    w = csv.DictWriter(out, fieldnames=list(table[0]), lineterminator="\n")
    w.writeheader()
    w.writerows(table)
    return out.getvalue()


def planted(text, pages, sites, read, now):
    """Each error must be refused, or must make the table differ."""
    first = next(i for i, p in enumerate(pages) if p["sentence"])
    alter = lambda **c: [p | c if i == first else p for i, p in enumerate(pages)]
    refused = {"a sentence that is not on the page": alter(sentence="We test tires for paying customers on Mars"),
               "a sentence too short to mean anything": alter(sentence="testing"),
               "another company's page": alter(offer_page="https://www.example.com/testing"),
               "a page left out": pages[:first] + pages[first + 1:],
               "a page listed twice": pages + [pages[first]],
               "a page that no offer cites": pages + [pages[first] | {"source_page": "https://www.example.com/"}],
               "a page with neither sentence nor reason": alter(sentence="", held_because=""),
               "a changed saved copy": alter(sha256="0" * 64)}
    for name, bad in refused.items():
        try:
            apply(text, bad, sites, read)
        except ValueError:
            continue
        sys.exit("planted error passed: " + name)
    lines = now.splitlines(keepends=True)
    changed = next(i for i, (a, b) in enumerate(zip(text.splitlines(keepends=True), lines)) if a != b)
    stays = next(i for i, x in enumerate(lines) if ",not_stated," in x)
    for name, bad in {"a row not changed": lines[:changed] + [lines[changed].replace("fee_for_service", "not_stated")] + lines[changed + 1:],
                      "a held row changed": lines[:stays] + [lines[stays].replace(",not_stated,", ",fee_for_service,")] + lines[stays + 1:],
                      "a row lost": lines[:-1]}.items():
        if "".join(bad) == apply(text, pages, sites, read):
            sys.exit("planted error passed: " + name)
    return len(refused) + 3


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--base", required=True)
    ap.add_argument("--store", type=Path, required=True)
    ap.add_argument("--write", action="store_true")
    a = ap.parse_args()
    before = at(a.base, TABLE)
    pages = rows((HERE / "pages.csv").read_text(encoding="utf-8"))
    names = subprocess.run(["git", "-C", str(ROOT), "ls-tree", "--name-only", a.base, "data/"], check=True, capture_output=True, text=True).stdout.split()
    sites = {r["org_id"]: r["website"] for n in names if n.startswith("data/organizations_") for r in rows(at(a.base, n))}
    seen = {}

    def read(p):
        k = p["saved_copy"], p["sha256"]
        if k not in seen:
            seen[k] = page_text(a.store / k[0], k[1])
        return seen[k]

    want = apply(before, pages, sites, read)
    if a.write:
        (ROOT / TABLE).write_text(want, encoding="utf-8", newline="")
    now = (ROOT / TABLE).read_bytes().decode()
    if now != want:
        sys.exit(f"FAIL: {TABLE} is not the base with the rule applied")
    old, new = rows(before), rows(now)
    changed = [n for o, n in zip(old, new) if o != n]
    print(f"PASS: {len(changed)} of {len(new)} offers at {len({r['host_org_id'] for r in changed})} labs now say fee_for_service; "
          f"{sum(r['access_mode'] == 'not_stated' for r in new)} stay not_stated; {planted(before, pages, sites, read, now)} planted errors refused")


if __name__ == "__main__":
    main()
