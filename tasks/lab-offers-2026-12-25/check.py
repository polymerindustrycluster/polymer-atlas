#!/usr/bin/env python3
"""Check the lab offers against the base commit and, with --store, against the saved pages. Planted errors must be refused."""
import argparse
import copy
import csv
import hashlib
import html
import io
import re
import sys
from pathlib import Path

import build

sys.path.insert(0, str(build.ROOT / "scripts"))
import lab_finder  # noqa: E402

HERE = build.HERE
COUNTS = (98, 52)  # offers and held offers in this batch
VERDICTS = {"STILL_UNCERTAIN", "REJECT", "DUPLICATE_OF"}
PRIVATE = re.compile(r"[\w.+-]+@[\w-]+\.\w+|\(?\b\d{3}\)?[-. ]\d{3}[-. ]\d{4}\b")


def key(text):
    return re.sub(r"\W+", "", html.unescape(text)).lower()


def page_text(raw):
    text = raw.decode("utf-8", "replace")
    return key(re.sub(r"<[^>]+>", " ", re.sub(r"(?is)<(script|style)\b.*?</\1>", " ", text)))


def problems(offers, held, sources, hosts, methods, before, texts=None):
    """before: (host, method) pairs with a live offer at the base. texts: {saved file name: page text} when the store is given."""
    bad, seen = [], set()
    addresses = {s["url"] for s in sources}
    read = {(s["url"], s["path"].rsplit("/", 1)[1], s["read_on"]) for s in sources}
    for o in offers:
        name = f"{o['host_org_id']} {o['method_id']} {o['method_as_listed'][:30]}"
        row = (o["host_org_id"], o["method_id"], o["material"], o["restrictions"])
        if o["host_org_id"] not in hosts:
            bad.append(name + ": host not in the Atlas")
        elif not lab_finder.own_page(o["source_ref"], hosts[o["host_org_id"]]):
            bad.append(name + ": page is not on the host's own domain")
        if o["host_org_id"] in hosts and o["fee_url"] and not lab_finder.own_page(o["fee_url"], hosts[o["host_org_id"]]):
            bad.append(name + ": fee page is not on the host's own domain")
        if (o["source_ref"], o["page"], o["read_on"]) not in read:
            bad.append(name + ": page or date differs from sources.csv")
        if o["method_id"] not in methods:
            bad.append(name + ": method not in the Atlas")
        else:
            code = methods[o["method_id"]]
            if code and any(not re.search(rf"\b{re.escape(code)}\b", o[c]) for c in ("method_as_listed", "quote")):
                bad.append(name + ": the quote does not print the standard " + code)
        if row in seen:
            bad.append(name + ": offered twice")
        if row[:2] in before:
            bad.append(name + ": the Atlas already holds this offer")
        seen.add(row)
        if o["openai_reader"] != "confirmed" or o["openai_service_check"] != "confirmed":
            bad.append(name + ": not confirmed by the second model family")
        if len(key(o["quote"])) < 5 or len(key(o["fee_quote"])) < 5:
            bad.append(name + ": no quote")
        if any(";" in o[c] for c in ("material", "restrictions")):
            bad.append(name + ": semicolon in a plain text field")
        if any(PRIVATE.search(v) for c, v in o.items() if c not in ("source_ref", "fee_url", "page")):
            bad.append(name + ": contact details")
        if o["fee_url"] and o["fee_url"] not in addresses:
            bad.append(name + ": fee page missing from sources.csv")
        elif texts is not None:
            own = texts.get(o["page"], "")
            fee = [texts[s["path"].rsplit("/", 1)[1]] for s in sources if s["url"] == o["fee_url"]] or [own]
            if key(o["quote"]) not in own or not any(key(o["fee_quote"]) in t for t in fee):
                bad.append(name + ": quote not on its saved page")
    for h in held:
        if h["verdict"] not in VERDICTS or not h["reason"] or h["verdict"] == "STILL_UNCERTAIN" and not h["settling_fact"]:
            bad.append(f"{h['host_org_id']} {h['method_id']}: held without a verdict, a reason or the fact that would settle it")
    return bad


def planted(args, texts):
    """Each altered copy must raise at least one problem."""
    offers, held, sources, hosts, methods, before = args
    o = offers[0]

    def alter(**changes):
        rows = copy.deepcopy(offers)
        rows[0].update(changes)
        return rows

    coded = next(i for i, r in enumerate(offers) if methods[r["method_id"]])
    wrong_code = copy.deepcopy(offers)
    wrong_code[coded]["method_id"] = next(m for m, c in methods.items() if c and c != methods[offers[coded]["method_id"]])
    other_quote = copy.deepcopy(offers)
    other_quote[coded]["quote"] = next(r["quote"] for r in offers if methods[offers[coded]["method_id"]] not in r["quote"])
    longer = copy.deepcopy(offers)
    longer[coded]["method_as_listed"] = methods[offers[coded]["method_id"]] + "0"
    cases = {
        "another host's page": alter(source_ref="https://www.example.com/lab"),
        "an unknown host": alter(host_org_id="ORG-999999"),
        "an unknown method": alter(method_id="TST-999999"),
        "the wrong standard": wrong_code,
        "a repeated offer": offers + [o],
        "a date that no page has": alter(read_on="2026-02-30"),
        "another host's fee page": alter(fee_url=next(r["source_ref"] for r in offers if r["host_org_id"] != o["host_org_id"])),
        "another test's quote": other_quote,
        "an unconfirmed reading": alter(openai_service_check="not supported"),
        "an email address": alter(restrictions="Write to lab@example.com"),
        "a semicolon": alter(material="film; sheet"),
        "a quote with no words": alter(fee_quote="."),
        "a longer standard number": longer,
    }
    if texts is not None:
        cases["a quote that is not on the page"] = alter(quote="We test tires on Mars")
    for label, rows in cases.items():
        if not problems(rows, held, sources, hosts, methods, before, texts):
            sys.exit("planted error passed: " + label)
    if not problems(offers, held, sources, hosts, methods, before | {(o["host_org_id"], o["method_id"])}, texts):
        sys.exit("planted error passed: an offer the Atlas already holds")
    return len(cases) + 1


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--base", required=True, help="commit before this change")
    ap.add_argument("--store", type=Path, help="folder that holds raw/")
    a = ap.parse_args()
    offers, held, sources = (build.read(HERE / n) for n in ("offers.csv", "HELD.csv", "sources.csv"))
    manifest = "".join(f"{s['sha256']}  {s['path']}\n" for s in sources)
    if (HERE / "INPUTS.sha256").read_text() != manifest:
        sys.exit("INPUTS.sha256 differs from sources.csv")
    texts = None
    if a.store:
        texts = {}
        for s in sources:
            raw = (a.store / s["path"]).read_bytes()
            if hashlib.sha256(raw).hexdigest() != s["sha256"]:
                sys.exit("checksum differs: " + s["path"])
            texts[s["path"].rsplit("/", 1)[1]] = page_text(raw)
    data = build.ROOT / "data"
    hosts = {r["org_id"]: r["website"] for p in [*data.glob("organizations_*.csv"), data / "ecosystem.csv"] for r in build.read(p)}
    methods = {r["method_id"]: r["standard_code"] for r in build.read(data / "test_methods.csv")}
    base_rows = csv.DictReader(io.StringIO(build.base_text(a.base), newline=""))
    before = {(r["host_org_id"], r["method_id"]) for r in base_rows if not r["withdrawn_date"]}
    args = (offers, held, sources, hosts, methods, before)
    if (len(offers), len(held)) != COUNTS:
        sys.exit(f"expected {COUNTS} offers and held offers")
    if bad := problems(*args, texts):
        sys.exit("\n".join(bad))
    if (build.ROOT / build.TABLE).read_bytes() != build.after(a.base, offers).encode():
        sys.exit(build.TABLE + " differs from the rebuild")
    caught = planted(args, texts)
    print(f"PASS {len(offers)} offers, {len(held)} held, {len(sources)} pages "
          f"{'hashed and quoted' if a.store else 'listed (no --store, so quotes were not replayed)'}, {caught} planted errors refused")


if __name__ == "__main__":
    main()
