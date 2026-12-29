#!/usr/bin/env python3
"""Read the company pages behind each plant a second time, from saved copies.

fetch  asks each cited page once with a generic client name, one site at a time, and saves it with PROVENANCE.tsv. A site that does not answer is not asked again.
read   needs no network: looks up both quotes, the filed street and the ZIP beside it in the saved copies, and writes reread.csv. check.py runs it again."""
import argparse
import csv
import hashlib
import html
import re
import subprocess
import time
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.parse import urlsplit

import build as B
from check_evidence_binding import website_domain_matches

COLUMNS = ("id", "makes", "place", "street", "zips", "other_street", "makes_sha256", "place_sha256")
PROVENANCE = ("file", "url", "final_url", "read_on", "http_status", "bytes", "sha256")
AGENT = "Mozilla/5.0 (compatible; research-fetcher/1.0)"
TYPES = {k for k, v in B.WORDS.items() if v in B.PLAIN and len(k) > 1} | {"street", "road", "avenue", "drive", "boulevard", "lane", "parkway", "highway", "court", "circle", "place", "trail", "terrace", "way"} - {"north", "south"}


def fetch(a):
    ids = set(a.ids.read_text().split())
    urls = sorted({r[k] for r in B.table(a.checked) if r["id"] in ids for k in ("url", "place_url")} - {r["url"] for p in a.saved for r in rows_of(p)})
    a.out.mkdir(parents=True)
    hosts = defaultdict(list)
    for n, u in enumerate(urls, 1):
        hosts[urlsplit(u).netloc].append((n, u))

    def host(todo):
        got = []
        for i, (n, u) in enumerate(todo):
            if i:
                time.sleep(3)
            f = a.out / f"{n:03d}.part"
            said = subprocess.run(["curl", "-sSL", "--compressed", "--max-time", "40", "--proto", "=http,https", "-A", AGENT, "-o", f, "-w", "%{http_code} %{url_effective}", "--", u], capture_output=True, text=True).stdout.split(" ", 1)
            raw = f.read_bytes() if f.exists() else b""
            name = ""
            if said[0] == "200" and raw:
                name = f"{n:03d}" + (".pdf" if raw[:5] == b"%PDF-" else ".html")
                f.rename(a.out / name)
            elif f.exists():
                f.unlink()
            got.append((name, u, said[1] if len(said) > 1 else "", a.day, said[0], len(raw) if name else 0, hashlib.sha256(raw).hexdigest() if name else ""))
        return got
    with ThreadPoolExecutor(24) as pool:
        log = sorted((r for g in pool.map(host, hosts.values()) for r in g), key=lambda r: r[1])
    with (a.out / "PROVENANCE.tsv").open("w", newline="") as f:
        csv.writer(f, delimiter="\t", lineterminator="\n").writerows([PROVENANCE, *log])
    print(len(log), "pages asked,", sum(not r[0] for r in log), "did not answer:", sorted({urlsplit(r[1]).netloc for r in log if not r[0]}))


def stayed(row):
    """Whether the answer came from the website that was asked, by the merge check's rule: a page that another website sent proves nothing about this one."""
    try:
        return website_domain_matches(row["final_url"], row["url"])
    except ValueError:   # no address, or not a plain one
        return False


def rows_of(folder):
    with (folder / "PROVENANCE.tsv").open(newline="") as f:
        return [r | {"path": folder / r["file"] if r["file"] and stayed(r) else None} for r in csv.DictReader(f, delimiter="\t")]


squeeze = lambda s: re.sub(r"\W+", "", html.unescape(html.unescape(s))).lower()


def text_of(row):
    """The page's words, then its source: some pages keep their addresses in a script."""
    raw = row["path"].read_bytes()
    if hashlib.sha256(raw).hexdigest() != row["sha256"]:
        raise SystemExit(f"FAIL {row['path']}: the saved page changed")
    if row["file"].endswith(".pdf"):
        said = subprocess.run(["pdftotext", row["path"], "-"], capture_output=True, text=True, check=True).stdout
        return " ".join(said.split())
    said = re.sub(r"(?s)<!--.*?-->", " ", raw.decode("utf-8", "replace"))   # words inside a comment are not shown to anybody
    words = html.unescape(re.sub(r"<[^>]+>", " ", re.sub(r"(?is)<(script|style)\b.*?</\1>", " ", said)))
    return " ".join(words.split()) + " | " + " ".join(html.unescape(said).split())


def streets_in(text):
    """House number and first street word of each street line that the text states: a number, then a street type within five words."""
    out = set()
    for m in re.finditer(r"(?<![\w-])\d[\w-]*(?=\s)", text):
        words = re.findall(r"[a-z0-9]+", text[m.end():m.end() + 60].lower())[:6]
        if stop := next((i for i, w in enumerate(words) if i and w in TYPES), None):
            out.add(door(m[0] + " " + " ".join(words[:stop + 1])))
    return out


def door(line):
    """House number and first telling word, with "112th" read as "112"."""
    n, words = B.street(line)
    return n, re.sub(r"(?<=\d)(?:st|nd|rd|th)$", "", words[0]) if words else ""


def shown(filing, texts):
    """(whether a page shows the filed street, whether it shows only another street type or direction, the ZIPs printed right after it)."""
    n, word = door(filing["street_address"])
    zips, hit, other = set(), False, False
    if not n or not word:
        return False, False, zips
    for text in texts:
        for m in re.finditer(rf"(?<![\w-]){re.escape(n)}(?![\w])", text):
            after = re.sub(r"<[^>]*(?:>|$)", " ", text[m.end():m.end() + 400])   # a tag inside the line is no word of it
            near = re.findall(r"[a-z0-9]+", after[:60].lower())
            at = next((i for i, w in enumerate(near[:4]) if re.sub(r"(?<=\d)(?:st|nd|rd|th)$", "", w) == word), None)
            if at is None:
                continue
            end = next((i for i in range(at + 1, min(at + 5, len(near))) if B.WORDS.get(near[i], near[i]) in B.KINDS), at)   # the line ends at its street type, or at a direction after it
            end += B.WORDS.get(near[end + 1], near[end + 1]) in B.DIRECTIONS if end + 1 < len(near) else 0
            if B.clash(filing["street_address"], " ".join([n, *near[:end + 1]])):
                other = True
                continue
            hit = True
            if z := re.search(r"[A-Za-z]{2,}\.?,? (\d{5})(?!\d)", after[:160]):
                zips.add(z[1])
    return hit, other and not hit, zips


def read(folders, checked, filings):
    """One row for each plant with a filing whose two pages were asked for."""
    saved = {r["url"]: r for f in folders for r in rows_of(f)}
    texts, out = {u: text_of(r) if r["path"] else "" for u, r in saved.items()}, []
    keys = {u: squeeze(t) for u, t in texts.items()}
    for r in checked:
        if r["verdict"] != "VERIFIED" or not {r["url"], r["place_url"]} <= saved.keys() or r["id"] not in filings:
            continue
        say = lambda u, q: "page_not_read" if not texts[u] else "found" if squeeze(q) and squeeze(q) in keys[u] else "not_on_page"
        hit, other, zips = shown(filings[r["id"]], (texts[r["url"]], texts[r["place_url"]]))
        named = streets_in(r["place_quote"])
        out.append(dict(id=r["id"], makes=say(r["url"], r["quote"]), place=say(r["place_url"], r["place_quote"]), street="shown" if hit else "", zips=";".join(sorted(zips)),
                        other_street="yes" if other or named and door(filings[r["id"]]["street_address"]) not in named else "", makes_sha256=saved[r["url"]]["sha256"], place_sha256=saved[r["place_url"]]["sha256"]))
    return out


def names_on(folders, checked, names):
    """The names that the company's two saved pages show, out of its own names and the filed one in each row of names.csv."""
    saved, said = {r["url"]: r for f in folders for r in rows_of(f)}, {r["id"]: r for r in checked}
    out = []
    for r in names:
        text = f" {B.A.name_key(' '.join(text_of(saved[u]) for u in {said[r['id']]['url'], said[r['id']]['place_url']} if u in saved and saved[u]['path']))} "
        out.append(";".join(n for n in dict.fromkeys([*r["own_names"].split(";"), r["company_name"]]) if n and f" {B.A.name_key(n)} " in text))
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    sub = ap.add_subparsers(dest="step", required=True)
    f = sub.add_parser("fetch")
    f.add_argument("--ids", type=Path, required=True)
    f.add_argument("--checked", type=Path, default=B.HERE / "checked.csv")
    f.add_argument("--saved", type=Path, nargs="*", default=[], help="folders whose pages need no second request")
    f.add_argument("--day", required=True)
    f.add_argument("--out", type=Path, required=True)
    r = sub.add_parser("read")
    r.add_argument("--pages", type=Path, nargs="+", required=True)
    a = ap.parse_args()
    if a.step == "fetch":
        return fetch(a)
    rows = read(a.pages, B.table(B.HERE / "checked.csv"), B.newest(B.table(B.HERE / "filings.csv")))
    B.write(B.HERE / "reread.csv", COLUMNS, rows)
    print(len(rows), "plants read again")
    if B.NAMED.exists():
        names = B.table(B.NAMED)
        shown_on = names_on(a.pages, B.table(B.HERE / "checked.csv"), names)
        B.write(B.NAMED, tuple(dict.fromkeys([*names[0], "on_page"])), [r | {"on_page": s} for r, s in zip(names, shown_on)])


if __name__ == "__main__":
    main()
