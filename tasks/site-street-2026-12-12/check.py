"""python3 -B tasks/site-street-2026-12-12/check.py build/pages

Compare a complete street map build with the public shards, including every target.
"""
import csv
import json
import sys
from collections import Counter, defaultdict
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urlsplit

sys.path.insert(0, "scripts")
from regions import PIC18


if not __debug__:
    raise SystemExit("Run without -O to enable the checks")


class Targets(HTMLParser):
    """Only real profile IDs and index hrefs count, in document order."""
    # These generated pages use a small vocabulary. HTMLParser also reports
    # tags inside detached template contents and some text-only elements.
    TAGS = frozenset("""html head title meta link body header button nav main footer script h1 h2
        div p span a strong abbr br img ul li dl dt dd details summary table caption thead tbody tr th td""".split())

    def __init__(self, text):
        super().__init__()
        self.ids = []
        self.links = []
        self.boundary = None
        self.text_only = None
        self.feed(text)
        self.close()
        assert self.text_only is None, self.text_only

    def handle_endtag(self, tag):
        if self.text_only:
            assert tag == self.text_only, tag
            self.text_only = None

    def handle_startendtag(self, tag, attrs):
        assert tag in ("meta", "link", "br", "img"), tag
        self.handle_starttag(tag, attrs)

    def handle_starttag(self, tag, attrs):
        fields = dict(attrs)
        assert tag in self.TAGS and not self.text_only and len(fields) == len(attrs), tag
        assert not {"inert", "popover", "aria-hidden", "style"}.intersection(fields), tag
        assert "hidden" not in fields or tag == "button", tag
        if tag in ("title", "button", "script"):
            self.text_only = tag
        sid = fields.get("id", "")
        if sid.startswith("SITE-"):
            assert tag == "details" and fields.get("class") == "site", sid
            self.ids.append(sid)
        if sid == "unmapped":
            assert tag == "h2" and self.boundary is None
            self.boundary = len(self.links)
        href = fields.get("href", "")
        if tag == "a" and href.startswith("orgs/"):
            url = urlsplit(href)
            assert href == url.path + "#" + url.fragment, href
            self.links.append((url.path, url.fragment))


def records(table):
    seen = set()
    for path in sorted(Path("data").glob(table + "_*.csv")):
        with path.open(encoding="utf-8-sig") as src:
            for row in csv.DictReader(src):
                key = row["site_id" if table == "sites" else "org_id"]
                assert key not in seen, key
                seen.add(key)
                yield row


def reconcile(root):
    data = json.loads((root / "sites.json").read_text())
    assert data["cols"] == "id lat lon name org city st ring inh tier status co street zip".split()
    owners = {r["org_id"]: r for r in records("organizations")}
    with open("data/ecosystem.csv", encoding="utf-8-sig") as src:
        owners.update({r["org_id"]: dict(r, ring_primary="5") for r in csv.DictReader(src)})
    sites = list(records("sites"))
    expected, missing, region = {}, set(), []
    for s in sites:
        sid, oid = s["site_id"], s["org_id"]
        active = s["operating_status"] == "active" and s["state"] == "OH" and s["county"] in PIC18
        if not s["latitude"] and not s["longitude"]:
            if active:
                missing.add(sid)
            continue
        ring = s["ring_primary"] or owners[oid]["ring_primary"]
        assert data["orgs"][oid] == owners[oid]["legal_name"]
        expected[sid] = [sid, round(float(s["latitude"]), 5), round(float(s["longitude"]), 5),
                         s["site_name"], oid, s["city"], s["state"], ring, int(not s["ring_primary"] and bool(ring)),
                         s["verification_tier"], s["operating_status"], s["county"], s["street_address"].strip(), s["zip"]]
        if active:
            region.append(expected[sid])
    assert expected and region and len(expected) == len(data["rows"])
    assert {r[0]: r for r in data["rows"]} == expected
    assert set(data["orgs"]) == {r[4] for r in expected.values()}
    targets = {s["org_id"] for s in sites if s["site_id"] in expected or s["site_id"] in missing}
    by_owner = defaultdict(list)
    for s in sorted(sites, key=lambda s: (s["state"], s["city"], s["site_id"])):
        by_owner[s["org_id"]].append(s["site_id"])
    for oid in sorted(targets):
        profile = Targets((root / "orgs" / (oid + ".html")).read_text())
        assert profile.ids == by_owner[oid], (oid, "missing, duplicate or misplaced site anchor")

    index = Targets((root / "map-sites.html").read_text())
    ordered = sorted(sites, key=lambda s: s["site_name"].casefold())
    mapped = sorted((s for s in ordered if s["site_id"] in expected), key=lambda s: s["state"] or "Unknown")
    extra = [s for s in ordered if s["site_id"] in missing]
    assert index.boundary == len(mapped), "wrong unmapped section"
    assert index.links == [("orgs/" + s["org_id"] + ".html", s["site_id"]) for s in mapped + extra], (
        "missing, duplicate, misdirected or reordered site link")
    positions = Counter(tuple(r[1:3]) for r in region)
    print(len(data["rows"]), "mapped of", len(sites), "sites. Active PIC-18 mapped", len(region),
          "owners", len({r[4] for r in region}), "tiers", Counter(r[9] for r in region),
          "positions", len(positions), Counter(positions.values()), "unmapped", len(missing),
          "of which A-C", sum(s["site_id"] in missing and s["verification_tier"] in ("A", "B", "C") for s in sites))


if __name__ == "__main__":
    assert not Targets('<details class="site" data-id="SITE-001643">').ids
    assert Targets('<a href="orgs/ORG-000299/html#SITE-000318">').links != [("orgs/ORG-000299.html", "SITE-000318")]
    for target in ('<details class="site" id="SITE-001643"></details>', '<a href="orgs/ORG-000299.html#SITE-000318">Site</a>'):
        try:
            Targets(f"<template>{target}</template>")
        except AssertionError as exc:
            assert str(exc) == "template"
        else:
            raise AssertionError("accepted a template destination")
    reconcile(Path(sys.argv[1]))
    print("All mapped IDs, data fields, profile anchors and static index links agree")
