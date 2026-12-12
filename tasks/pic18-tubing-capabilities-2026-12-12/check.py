"""Replay four PIC-18 tubing disclosures and compare the complete capability delta."""
if not __debug__:
    raise SystemExit("Run without -O")

import argparse
from datetime import datetime
from hashlib import sha256
from pathlib import Path
import re
import runpy
import shutil
from tempfile import TemporaryDirectory
from time import sleep
from unittest.mock import patch
from zoneinfo import ZoneInfo

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
BASE = "398c55d57a96a0776b6d0283c88ae24b6e62dca8"
DAY = "2026-12-12"
pins = (HERE / "INPUTS.sha256").read_bytes()
assert sha256(pins).hexdigest() == "d695d8d6ccc8f0375b84033765755d7f8c3df0d71a082f23d0f4aebca4c2ed0e"
for line in pins.decode().splitlines():
    digest, name = line.split("  ")
    assert sha256((ROOT / name).read_bytes()).hexdigest() == digest, name

prior = runpy.run_path(str(HERE.parent / "pic18-rubber-mixing-2026-12-12/check.py"))
git, sha, parse, csv_bytes, gate, Body, reject, snapshot, key = (
    prior[k] for k in "git sha parse csv_bytes gate Body reject snapshot key".split())
from matching import same_street
from regions import PIC18
import atlas
import atlas_mcp_server as agent
import export_release as release
import match_program_capabilities as pm
import site_corpus
import value_basis as vb

DATA, CAPS = ROOT / "data", "data/site_capabilities.csv"
M, G = "SITE-001396", "SITE-000117"
KEYS = [(M, "process", "extrusion"), (M, "product_form", "tubing"),
        (M, "material", "thermoplastic_elastomers_tpe_tpu"), (G, "product_form", "medical_tubing")]
# Zero-based half-open spans of normalized main text. Require the same words in non-heading body text.
SPANS = {
    "kent-m": [(0, 83, "ac1847a5317bdf2658c0d73d6f6f2ecf9716efb1a47363d28ce9d63270db701a")],
    "kent-tpe": [(3472, 3575, "ce6563ee80e685cde808f37007c98ebb3416240b29ca39d76bd0c861d77ada4a")],
    "gsh-tube": [(601, 1305, "928af0fd3a45d86133014b051e4c2240f84f75a1207375bb2f6c76eed6c26320"),
                 (1451, 1532, "1f3e50164b27fde7b9e51e151ed6ed8c9a5e7ebd0729d3b472afdc64bd7adcaf")],
}


class Location(gate._Text):
    # The location panel uses Divi header classes. Only read its address, never a capability.
    CHROME = re.compile(r"(?:^|[-_\s])(?:navbar|navigation|footer|sidebar)(?:$|[-_\s])", re.I)
    address = None

    def handle_starttag(self, tag, attrs):
        super().handle_starttag(tag, attrs)
        if not self.skip and tag == "a" and dict(attrs).get("class") == "address":
            assert self.address is None
            self.address = (len(self.parts), dict(attrs)["href"])

    def handle_endtag(self, tag):
        if not self.skip and tag == "a" and self.address and not hasattr(self, "printed"):
            self.printed = gate.norm_space(" ".join(self.parts[self.address[0]:]))
        super().handle_endtag(tag)


def location(html, site):
    assert re.findall(r"<title>(.*?)</title>", html) == ["Mogadore Facility - Kent Elastomer Products"]
    panel = Location()
    panel.feed(html)
    panel.close()
    assert getattr(panel, "printed", "") == f"{site['street_address']} {site['city']}, Ohio {site['zip']}"
    # Preserve the discrepancy for review. Never visit or geocode the map link.
    assert "3890+Mogadore+Industrial+Pkwy,+Tallmadge,+OH+44278/" in panel.address[1]


def passages(page, text, body):
    for start, end, digest in SPANS[page]:
        fragment = text[start:end]
        assert sha(fragment.encode()) == digest and body.count(fragment) == 1, (page, start)


def replay(pages, site, saved):
    assert pages.keys() == SPANS.keys()
    for page, c in pages.items():
        assert c["read_utc"].endswith("+00:00")
        assert datetime.fromisoformat(c["read_utc"]).astimezone(ZoneInfo("America/New_York")).date().isoformat() == DAY
        raw = (saved / page).read_bytes() if saved else gate.fetch_url(c["url"])
        html = raw.decode()
        assert not site_corpus.challenged(200, html) and not site_corpus.private_page(c["url"], html)
        if page == "kent-m":
            location(html, site)
            for bad in ("Mogadore Facility", "3890 Mogadore", "Tallmadge,+OH+44278"):
                reject(location, html.replace(bad, ""), site)
        text = gate.capture_text(raw)
        parser = Body()
        parser.feed(html)
        parser.close()
        body = gate.norm_space(" ".join(parser.main or parser.parts))
        passages(page, text, body)
        for i, j, _ in SPANS[page]:
            reject(passages, page, text, body.replace(text[i:j], ""))
        if page == "gsh-tube":
            reject(passages, page, text, body.replace("we fabricate tubing", "we can serve medical markets"))
            reject(passages, page, text, body.replace("Strongsville", "Cleveland"))
        assert sha(text.encode()) == c["main_sha256"] and len(text) == int(c["characters"]), page
        identical = sha(raw) == c["sha256"]
        assert not saved or identical, page
        print(page, "saved" if saved else "fresh", "main and body verified, original bytes match:", identical, flush=True)
        if not saved:
            sleep(1)


def bind(item, site, owner, ev, pages):
    sid = item["site_id"]
    assert sid == site["site_id"] == ev["record_id"] and ev["record_table"] == "sites"
    assert item["org_id"] == site["org_id"] == owner["org_id"] and ev["claim_type"] == "address"
    assert owner["status"] == "active" and not owner["successor_org_id"]
    assert site["state"] == "OH" and site["county"] in PIC18 and site["operating_status"] == "active"
    assert site["site_type"] == "manufacturing_plant" and site["verification_tier"] in pm.TIERS
    address = f"{site['street_address']}, {site['city']}, OH {site['zip']}"
    assert address.upper() in ev["claim_detail"].upper() and item["address_evidence_id"] == ev["evidence_id"]
    if sid == M:
        assert owner["legal_name"] == "Kent Elastomer Products" and site["city"] == "Mogadore"
        assert ev["source_ref"] == pages["kent-m"]["url"] and ev["source_class"] == "own_site"
        assert item["page"] == ("kent-tpe" if item["capability_type"] == "material" else "kent-m")
    else:
        assert sid == G and owner["legal_name"] == "GSH Industries" and site["city"] == "Strongsville"
        assert ev["source_class"] == "registry" and item["page"] == "gsh-tube"
        registrant = ev["claim_detail"].split(";")[0].removeprefix("EPA ECHO registrant ")
        assert gate.name_key(registrant) == gate.name_key(owner["legal_name"])
    url = pages[item["page"]]["url"]
    assert url.startswith("https://") and gate.website_domain_matches(url, owner["website"])


def plan(old, sites, owners, pages):
    evidence = pm.index_unique(pm.read_rows(DATA / "evidence_sites_OH.csv"), "evidence_id")
    packet = pm.read_rows(HERE / "packet.csv")
    assert [key(r) for r in packet] == KEYS
    occupied = {key(c) for c in old}
    ids = set(pm.index_unique(old, "capability_id")) | atlas.reserved_ids(ROOT / "tasks")["CAP"]
    assert "CAP-001000–001999" in git("show", f"{BASE}:tasks/QUEUE.md").decode()
    first = 1 + max(1999, max(int(i[4:]) for i in ids))
    assert first == 2015 and len(occupied) == len(old) == 602 and occupied.isdisjoint(KEYS)
    hidden = vb.withheld_keys(pm.read_rows(DATA / "value_basis.csv"))
    additions = []
    for n, r in enumerate(packet, first):
        sid = r["site_id"]
        site, owner, ev = sites[sid], owners[r["org_id"]], evidence[r["address_evidence_id"]]
        assert r["capability_id"] == f"CAP-{n:06d}" and not release.capability_withheld(*key(r), hidden)
        local = [s for s in sites.values() if s["state"] == "OH" and s["city"].casefold() == site["city"].casefold()]
        assert sum(s["org_id"] == site["org_id"] for s in local) == 1
        assert sum(bool(s["street_address"]) and same_street(site["street_address"], s["street_address"]) for s in local) == 1
        bind(r, site, owner, ev, pages)
        reject(bind, r, sites["SITE-000183"], owner, ev, pages)
        reject(bind, r, site, dict(owner, legal_name="Other"), ev, pages)
        reject(bind, r, site, owner, dict(ev, claim_detail=""), pages)
        reject(bind, dict(r, page="kent-m" if r["page"] != "kent-m" else "kent-tpe"), site, owner, ev, pages)
        additions.append(dict(capability_id=r["capability_id"], site_id=sid, org_id=r["org_id"],
                              capability_type=r["capability_type"], term=r["term"], provenance="company_disclosed",
                              source_ref=pages[r["page"]]["url"], observed_date=DAY, withdrawn_date="",
                              created_by="codex " + HERE.name, notes=r["scope"], review_status=""))
    assert pm.read_rows(HERE / "CLAIMS_CHECKED.csv") == [
        dict(table="site_capabilities", record_id=c["capability_id"], field="term", verdict="verified", evidence_id="")
        for c in additions]
    return additions


def delta(original, additions, actual):
    assert actual == original + csv_bytes(additions, next(parse(original)), with_header=False), "expected four exact additions"
    assert actual.rsplit(b"\n", 5)[0] + b"\n" == original, "rollback loss"


def programs(sites, owners, old, additions):
    courses = pm.read_rows(DATA / "programs.csv")
    vocab = pm.vocabulary(ROOT / "scripts/validate.py")
    for state, count in [("OH", 432), ("", 2623)]:
        def pairs(rows):
            matches = pm.match(sites.values(), courses, owners.values(), rows, vocab, state, state)["matches"]
            index = {(m["site_id"], m["program_id"]): m for m in matches}
            assert len(index) == len(matches)
            return index
        before, after = pairs(old), pairs(old + additions)
        assert len(before) == count and all(after.get(k) == m for k, m in before.items())
        assert after.keys() - before.keys() == (set() if state else {(M, "PROG-000300")})
        if not state:
            proof = {k: additions[2][k] for k in ("capability_id", "capability_type", "term", "provenance", "source_ref", "observed_date")}
            assert after[M, "PROG-000300"]["capability_evidence"] == [proof]
        for change in [dict(withdrawn_date=DAY), dict(review_status="review_hold")]:
            assert pairs(old + [dict(c, **change) for c in additions]) == before
        print(state or "National", "program pairs", len(before), "->", len(after))


def public(rows, expected):
    assert pm.index_unique(rows, "capability_id") == expected


def inspect(root, content, count):
    groups = snapshot(root, content)
    live = {r["capability_id"]: r for r in parse(content) if not r["review_status"] and not r["withdrawn_date"]}
    assert len(live) == count and key(live["CAP-000478"]) == (G, "product_form", "tubing")
    rows = pm.read_rows(root / "build/release" / CAPS)
    public(rows, live)
    reject(public, rows + [next(r for r in parse(content) if r["review_status"])], live)
    with patch.multiple(agent, ROOT=root, _DB_PATH=root / "build/polymer-atlas.db"):
        for term in [k[2] for k in KEYS] + ["color_masterbatch"]:
            result = agent.find_capabilities(term, limit=500)
            expected = {cid for cid, c in live.items() if term in c["term"]}
            assert {r["capability_id"] for r in result["rows"]} == expected
            assert result["total_matching"] == len(expected)
            print("Exact", term, sum(live[i]["term"] == term for i in expected))
    return groups


def consumers(original, actual, additions, owners):
    assert set(vb.SITE_TAG_HOLDS) == {("sites", f"SITE-{n:06d}", f, t) for n in range(2874, 2881)
                                     for f, t in (("processes", "color_masterbatch"), ("materials", "inks_colorants_masterbatch"))}
    with TemporaryDirectory() as tmp:
        root = Path(tmp)
        shutil.copytree(DATA, root / "data")
        before, after = inspect(root, original, 561), inspect(root, actual, 565)
        assert len(before) == 310 and len(after) == 314
        assert after == before | {(c["org_id"], owners[c["org_id"]]["legal_name"], *key(c)[1:], 1, DAY) for c in additions}
    tables = atlas.load_tables(DATA)
    shown = [atlas.clean(c) for c in atlas.visible_rows(tables["site_capabilities"])]
    assert shown == [c for c in parse(actual) if not c["review_status"]]
    for c in additions:
        row, = atlas.show(tables, c["capability_id"])["records"]
        assert row["fields"] == c and c in atlas.show(tables, c["site_id"])["capabilities"]
    assert not atlas.show(tables, "CAP-000064")["records"]
    for _, sid, field, term in vb.SITE_TAG_HOLDS:
        (_, _, site), = atlas.find_records(tables, sid)
        assert term not in pm.tokens(site[field])
    print("Raw and public rollups 310 -> 314, public capabilities 561 -> 565, CLI and 41/14 holds verified")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--saved-dir", type=Path, help="read the original response bytes named by page instead of live URLs")
    args = parser.parse_args()
    original, actual = git("show", f"{BASE}:{CAPS}"), (ROOT / CAPS).read_bytes()
    old = list(parse(original))
    sites = pm.index_unique(vb.table_rows(DATA, "sites"), "site_id")
    owners = pm.index_unique(vb.table_rows(DATA, "organizations") + pm.read_rows(DATA / "ecosystem.csv"), "org_id")
    pages = pm.index_unique(pm.read_rows(HERE / "CAPTURES.csv"), "page")
    additions = plan(old, sites, owners, pages)
    replay(pages, sites[M], args.saved_dir)
    delta(original, additions, actual)
    for bad in [original, actual[:-2], actual.replace(b"CAP-000064", b"CAP-002015"), actual.replace(b"CAP-000478", b"CAP-002018"), actual + actual.splitlines(True)[-1],
                actual.replace(b"CAP-002018,SITE-000117", b"CAP-002018,SITE-001396"), actual.replace(b"medical_tubing", b"tubing")]:
        reject(delta, original, additions, bad)
    assert git("diff", "--name-only", BASE, "--", "data").decode().splitlines() == [CAPS]
    assert not git("ls-files", "--others", "--", "data")
    programs(sites, owners, old, additions)
    consumers(original, actual, additions, owners)
    print("PASS four site capabilities, retained history, negative controls and exact rollback")


if __name__ == "__main__":
    main()
