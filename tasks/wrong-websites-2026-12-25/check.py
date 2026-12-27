#!/usr/bin/env python3
"""Rebuild the changed files from the base commit and compare. With --store, find each quote on its saved page. Refuses planted errors."""
import argparse
import copy
import hashlib
import html
import re
import subprocess
import sys
from pathlib import Path

import build


DESCRIBED = {"ORG-002170", "ORG-002208", "ORG-002526"}
COUNTS = (5, 3)  # websites cleared and held in this batch


def key(text):
    return re.sub(r"\W+", "", html.unescape(text)).lower()


def host(url):
    return re.sub(r"^(https?://)?(www\.)?", "", url.lower()).split("/")[0]


def problems(base, changes, held, sources, current, pages=None):
    try:
        files = build.after(base, changes)
    except ValueError as e:
        return [str(e)]
    bad = [p + " differs from the rebuild" for p, text in files.items() if current(p) != text]
    for c in changes:
        pages_read = [s for s in sources if s["org_id"] == c["org_id"]]
        if not pages_read:
            bad.append(c["org_id"] + ": no page")
        if any(host(s["url"]) != host(c["website_removed"]) or s["read_on"] != c["read_on"] for s in pages_read):
            bad.append(c["org_id"] + ": the page is from another address or date")
        if len(key(c["site_owner"])) < 10 or c["site_owner"] not in c["website_of"] or not any(key(c["site_owner"]) in key(s["quote"]) for s in pages_read):
            bad.append(c["org_id"] + ": no quote names whose site it is")
        if c["second_reader"] != "confirmed" or c["openai_reader"] != "confirmed":
            bad.append(c["org_id"] + ": not confirmed by both readers")
    if {c["org_id"] for c in changes if c["description_after"]} != DESCRIBED:
        bad.append("the descriptions that change are not the three in the notes")
    if any(len(c["description_after"]) > 180 for c in changes):  # SCHEMA 4.4
        bad.append("a description is over 180 characters")
    if any(c["description_after"] and c["description_after"] == c["description_before"] for c in changes):
        bad.append("a description is listed as corrected but is unchanged")
    for h in held:
        if not any(host(s["url"]) == host(h["website"]) for s in sources if s["org_id"] == h["org_id"]):
            bad.append(h["org_id"] + ": no saved page from the held website")
    if {c["org_id"] for c in changes} & {h["org_id"] for h in held}:
        bad.append("a held company is also changed")
    for s in sources:
        if len(key(s["quote"])) < 10:
            bad.append(s["org_id"] + ": no quote")
        elif pages is not None and key(s["quote"]) not in pages[s["path"]]:
            bad.append(s["org_id"] + ": quote not on its saved page")
    return bad


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--base", required=True, help="commit before this change")
    ap.add_argument("--store", type=Path, help="folder that holds raw/")
    a = ap.parse_args()
    changes, held, sources = (build.read(build.HERE / n) for n in ("changes.csv", "HELD.csv", "sources.csv"))
    if (build.HERE / "INPUTS.sha256").read_text() != "".join(f"{s['sha256']}  {s['path']}\n" for s in sources):
        sys.exit("INPUTS.sha256 differs from sources.csv")
    pages = None
    if a.store:
        pages = {}
        for s in sources:
            raw = (a.store / s["path"]).read_bytes()
            if hashlib.sha256(raw).hexdigest() != s["sha256"]:
                sys.exit("checksum differs: " + s["path"])
            text = re.sub(r"(?is)<(script|style)\b.*?</\1>", " ", raw.decode("utf-8", "replace"))
            pages[s["path"]] = key(re.sub(r"<[^>]+>", " ", text))

    def current(path):
        return (build.ROOT / path).read_bytes().decode()

    if (len(changes), len(held)) != COUNTS or {s["org_id"] for s in sources} != {r["org_id"] for r in changes + held}:
        sys.exit("a company in sources.csv has no decision, or the counts changed")
    if bad := problems(a.base, changes, held, sources, current, pages):
        sys.exit("\n".join(bad))
    touched = set(build.after(a.base, changes))
    diff = subprocess.check_output(["git", "diff", "--name-only", a.base, "--", "data/", ":!data/inclusion_log.csv"], cwd=build.ROOT, text=True)
    if set(diff.split()) != touched:
        sys.exit("other data files changed: " + diff)

    def alter(rows, at=0, **values):
        rows = copy.deepcopy(rows)
        rows[at].update(values)
        return rows

    def rebuilt(rows):
        """The data files as they would be if the altered packet had also been written, so only its own rule can refuse it."""
        files = build.after(a.base, rows)
        return lambda path: files[path]

    tech = next(i for i, c in enumerate(changes) if c["org_id"] == "ORG-002170")
    second = [i for i, s in enumerate(sources) if s["org_id"] == "ORG-001660"][1]
    owner = alter(changes, website_of="Unrelated Example LLC")
    fourth = alter(changes, description_before="Plastic molding and machine shop.", description_after="Molds plastic toys.")
    emptied = alter(changes, tech, description_after="")
    unchanged = alter(changes, tech, description_after=changes[tech]["description_before"])
    long = alter(changes, tech, description_after=changes[tech]["description_after"] + " More words." * 8)
    unread = alter(changes, openai_reader="wrong")
    # label: (changes, held, sources, data files, the words of the rule that must refuse it)
    cases = {
        "a website the record does not hold": (alter(changes, website_removed="https://example.com"), held, sources, current, "website on the base"),
        "an unknown company": (alter(changes, org_id="ORG-999999"), held, sources, current, "not in the Atlas"),
        "an unconfirmed reading": (unread, held, sources, rebuilt(unread), "not confirmed by both"),
        "the wrong owner of a site": (owner, held, sources, rebuilt(owner), "names whose site"),
        "a fourth description": (fourth, held, sources, rebuilt(fourth), "not the three"),
        "an emptied description": (emptied, held, sources, rebuilt(emptied), "not the three"),
        "an uncorrected description": (unchanged, held, sources, rebuilt(unchanged), "but is unchanged"),
        "a long description": (long, held, sources, rebuilt(long), "over 180"),
        "a held company": (changes, alter(held, org_id=changes[0]["org_id"], website=changes[0]["website_removed"]), sources, current, "also changed"),
        "another held website": (changes, alter(held, website="https://example.com/"), sources, current, "from the held website"),
        "a company listed twice": (changes + changes[-1:], held, sources, current, "listed twice"),
        "a quote with no words": (changes, held, alter(sources, second, quote="..."), current, "no quote"),
        "a page from another address": (changes, held, alter(sources, url="https://example.com/"), current, "another address"),
        "one more edited cell": (changes, held, sources, lambda p: current(p).replace("active", "closed", 1), "differs from the rebuild"),
        "a missing tier note": (changes, held, sources, lambda p: current(p).replace("confirm no plant or street", ""), "differs from the rebuild"),
    }
    if pages is not None:
        off_page = alter(sources, second, quote="We mold plastics in Lewisburg")
        cases["a quote that is not on the page"] = (changes, held, off_page, current, "not on its saved page")
    for label, (c, h, s, read, rule) in cases.items():
        found = problems(a.base, c, h, s, read, pages)
        if len(found) != 1 and label not in ("one more edited cell", "a missing tier note", "an uncorrected description") or not any(rule in f for f in found):
            sys.exit(f"planted error not refused by its own rule: {label}: {found}")
    print(f"PASS {len(changes)} websites cleared, {len(held)} held, {len(sources)} pages "
          f"{'hashed and quoted' if a.store else 'listed (no --store, so quotes were not replayed)'}, {len(cases)} planted errors refused")


if __name__ == "__main__":
    main()
