"""Match four navigation targets to dated lookups and pinned operator captures."""
if not __debug__:
    raise SystemExit("Run without -O")

import argparse
from hashlib import sha256
from html.parser import HTMLParser
import json
from pathlib import Path
import re
import runpy
import shutil
from tempfile import TemporaryDirectory
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
BASE = "7f47bbb6706871b8cb38cbbe2b6b8c8bd09698f2"
BRADLEY, BOARDMAN, SURGTECH, PREMIER = CASES = "ORG-000239", "ORG-000250", "ORG-001563", "ORG-001703"
pins = (HERE / "INPUTS.sha256").read_bytes()
assert sha256(pins).hexdigest() == "b7e40297930821a9a17bfcee8925ed5af4a1245b6ed8fbcc8b42da5ac904a421"
for line in pins.decode().splitlines():
    digest, path = line.split("  ")
    assert sha256((ROOT / path).read_bytes()).hexdigest() == digest, path

# This reader also verifies its own pins before loading the original guest reader.
dec = runpy.run_path(str(HERE.parent / "pic18-december-navigation-2026-12-12/check.py"))
gate, rows, index, git, web, slug, sha, exact, reject, exports = (
    dec[k] for k in "gate rows index git web slug sha exact reject exports".split())


def atlas(ref):
    return gate.Index(*(gate.rows(ref, pat) for pat in ("sites_*.csv", "organizations_*.csv", "ecosystem.csv")))


def frame(idx, pool):
    previous = index(rows((dec["HERE"] / "frame.csv").read_bytes()))
    current = index(rows((HERE / "frame.csv").read_bytes()))
    assert len(previous) == 61 and len(pool - previous.keys()) == 227
    assert len(current) == 17 and current.keys() <= pool - previous.keys()
    assert [i for i in current if current[i]["decision"] == "admit"] == list(CASES)
    sites = [s for s in idx.sites.values() if s["state"] == "OH" and s["county"] in dec["PIC18"]
             and s["operating_status"] == "active" and s["verification_tier"] in {"A", "B", "C"}]
    owners = {s["org_id"] for s in sites}
    region = owners & idx.tables["organizations"].keys()
    blank = {i for i in region if not idx.orgs[i]["linkedin_url"]}
    assert (len(sites), len(owners), len(region), len(blank)) == (879, 792, 785, 564)
    assert current.keys() <= blank
    guest = dec["prior"]["HERE"]
    operator = HERE.parent / "pic18-operator-navigation-2026-12-12"
    for folder, n in ((guest, 44), (dec["HERE"], 47), (operator, 3)):
        applied = index(rows((folder / "packet.csv").read_bytes()))
        assert len(applied) == n
        assert all(idx.orgs[i]["linkedin_url"] == r["linkedin_url"] for i, r in applied.items())
    held = {f"ORG-{n:06}" for n in (34, 204, 636, 1576, 135, 456, 745, 1480, 154, 1452, 697, 4022, 1470, 12, 201, 214)}
    held.update(i for i, r in previous.items() if r["decision"] != "admit")
    held.add("ORG-000391")  # JACO, alternate URL
    assert len(held) == 31 and held <= blank and not held & current.keys()
    withdrawn = HERE.parent / "linkedin-navigation-2026-11-06/withdrawn-navigation.csv"
    assert not set(CASES) & {r["org_id"] for r in rows(withdrawn.read_bytes())}


def lookup(i, idx, result, note, status, names, links, domains):
    host, url = dec["pointer"](i, idx, result, note, status, names, links, domains)
    org = idx.orgs[i]
    assert not org["ultimate_parent_name"] and status.get(i) in (None, "-", "Active")
    assert all(names[k.replace(" ", "")] == {i} for k in idx.org_keys(i))
    assert {s for s in links if s and i in links[s]} == {slug(url)}
    text = result["notes"] + " " + note
    assert set(re.findall(r"/company/([\w%~.-]+)", text.lower())) == {slug(url)}
    assert not re.search(r"unmanaged|unofficial|unclaimed|private profile|auto[- ]?generated|claim this page", text, re.I)
    return host, url


class Targets(HTMLParser):
    """A literal href is required, including links outside header and footer."""
    def __init__(self, raw):
        super().__init__()
        self.hrefs = []
        self.feed(raw.decode("utf-8"))
        self.close()

    def handle_starttag(self, tag, attrs):
        if tag == "a":
            self.hrefs.extend(v for k, v in attrs if k == "href" and v and "/company/" in v.lower())


def body(i, org, page, dest, data):
    assert dec["support"](data, page, org)
    parser = dec["Body"]()
    parser.feed(data.decode("utf-8"))
    parser.close()
    text = gate.squash(" ".join(parser.main or parser.parts))
    name = " " + gate.name_key(org["legal_name"]) + " "
    assert len(text.split()) >= 100 and (" " + text + " ").count(name) >= 2
    seen = dec["company_links"](data)
    dec["unique_link"](seen, dest)
    if i in (BOARDMAN, SURGTECH):
        assert seen == {dest} and Targets(data).hrefs == [dest[:-1] if i == BOARDMAN else dest]
    else:
        assert not seen


def bind(i, idx, ev, arc, row, host):
    eid, owner, page = row["evidence_id"], row["record_id"], row["corporate_url"]
    assert ev["evidence_id"] == arc["evidence_id"] == eid and ev["source_class"] == "own_site"
    assert ev["record_id"] == owner and ev["source_ref"] == page and dec["discover"].own_url(page, host)
    assert (ev["record_table"] == "organizations" and owner == i or
            ev["record_table"] == "sites" and idx.sites[owner]["org_id"] == i)
    stamp, = re.findall(r"^https://web\.archive\.org/web/(\d{14})/", arc["archive_ref"])
    assert arc["archive_ref"] == f"https://web.archive.org/web/{stamp}/{page}"
    assert row["captured_at"] == arc["captured_at"] and stamp[:8] == row["captured_at"].replace("-", "")
    assert row["archive_url"] == f"https://web.archive.org/web/{stamp}id_/{page}"


def capture(row, saved):
    if saved is None:
        data = gate.fetch_url(row["archive_url"])  # Only after exact packet and EVD checks. Refuses redirects.
    else:
        path = saved / row["evidence_id"]
        receipt = path.with_suffix(".json").read_bytes()
        assert sha(receipt) == row["receipt_sha256"]
        meta = json.loads(receipt)
        data = path.with_suffix(".bin").read_bytes()
        assert meta["url"] == row["archive_url"] and meta["size"] == len(data) and meta["sha256"] == row["sha256"]
    assert sha(data) == row["sha256"]
    return data


def controls(i, idx, r, note, args, row, ev, arc, data):
    host, dest = web(idx.orgs[i]["website"]), row["linkedin_url"]
    for field, value in (("atlas_org_id", PREMIER), ("page_name", "Other Company"),
                         ("page_website", "https://other.example"), ("linkedin_url", "/company/relative/"),
                         ("linkedin_url", "none_found"), ("linkedin_url", "https://www.linkedin.com/company/other/")):
        reject(lookup, i, idx, dict(r, **{field: value}), note, *args)
    for bad in ("", note + note, note + " Automatically created by LinkedIn", note + " /company/other/"):
        reject(lookup, i, idx, r, bad, *args)
    for table, token in zip(args[1:], [dec["key"](r["page_name"]), slug(dest), host]):
        with patch.dict(table, {token: {i, PREMIER}}):
            reject(lookup, i, idx, r, note, *args)
    org = idx.orgs[i]
    for change in (dict(linkedin_url="occupied"), dict(ultimate_parent_name="Other"), dict(successor_org_id=PREMIER)):
        with patch.dict(org, **change):
            reject(lookup, i, idx, r, note, *args)
    reject(bind, PREMIER, idx, ev, arc, row, host)
    reject(bind, i, idx, ev, arc, dict(row, corporate_url=row["corporate_url"].replace("https:", "http:")), host)
    for bad in (b"<main>The B.B. Bradley Company</main>", b"<h1>The B.B. Bradley Company</h1>",
                data + b'<a href="https://www.linkedin.com/company/other/">other</a>'):
        reject(body, i, org, row["corporate_url"], dest, bad)


def replay(args, idx):
    pool, lookups, notes, dates, status, names, links, domains = dec["directory"](args.bundle, atlas(dec["BASE"]))
    frame(idx, pool)
    for i, org in idx.orgs.items():
        for name in idx.org_keys(i):
            names[name.replace(" ", "")].add(i)
        links[slug(org.get("linkedin_url", ""))].add(i)
        domains[web(org.get("website"))].add(i)
    packet = list(rows((HERE / "packet.csv").read_bytes()))
    verify_packet(packet)
    eids = {x["evidence_id"] for x in packet}
    evs = index((r for r in gate.rows(BASE, "evidence_*.csv") if r["evidence_id"] in eids), "evidence_id")
    archives = index((r for r in rows(git("show", BASE + ":data/archive_links.csv")) if r["evidence_id"] in eids), "evidence_id")
    assert evs.keys() == archives.keys() == eids and len(eids) == 4
    checks = status, names, links, domains
    for row in packet:
        i, eid = row["org_id"], row["evidence_id"]
        host, url = lookup(i, idx, lookups[i], notes[i], *checks)
        assert row["linkedin_url"] == url and (row["lookup_from"], row["lookup_through"]) == dates[i]
        bind(i, idx, evs[eid], archives[eid], row, host)
        data = capture(row, args.saved_dir)
        page = row["corporate_url"]
        body(i, idx.orgs[i], page, url, data)
        if i == BRADLEY:
            controls(i, idx, lookups[i], notes[i], checks, row, evs[eid], archives[eid], data)
        if i in (BOARDMAN, SURGTECH):
            reject(body, i, idx.orgs[i], page, url, data.replace(url.rstrip("/").encode(), b"/company/relative"))
    return packet


def verify_packet(packet):
    assert tuple(index(packet)) == CASES
    assert len({r["linkedin_url"] for r in packet}) == len(CASES)
    exact(list(rows((HERE / "CLAIMS_CHECKED.csv").read_bytes())), [
        dict(table="organizations", record_id=i, field="linkedin_url", verdict="verified", evidence_id="") for i in CASES])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bundle", type=Path, required=True)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--saved-dir", type=Path)
    mode.add_argument("--archives", action="store_true", help="request the four pinned original archive responses")
    args = parser.parse_args()
    idx = atlas(BASE)
    packet = replay(args, idx)
    reject(verify_packet, packet[:-1])
    reject(verify_packet, [packet[1], *packet[1:]])
    print("17 screened, 4 supported, 13 held, 94 preceding links and 31 exclusions preserved")
    changes = dec["changes"]
    with patch.dict(changes.__globals__, BASE=BASE):
        original, expected = changes(idx, packet)
    paths = git("diff", "--name-only", "--no-renames", BASE, "--", "data").decode().splitlines()
    assert not git("ls-files", "--others", "--exclude-standard", "--", "data")
    exact({p: (ROOT / p).read_bytes() for p in paths}, expected)
    path, = expected
    link = packet[0]["linkedin_url"].encode()
    for bad in (original[path], expected[path][:-1], expected[path].replace(link, b""),
                expected[path].replace(b"ORG-000148,", b"ORG-999999,"),
                expected[path].replace(link, packet[-1]["linkedin_url"].encode())):
        reject(exact, {path: bad}, expected)
    reject(exact, {**expected, "data/sites_OH.csv": b""}, expected)
    with TemporaryDirectory() as tmp:
        root = Path(tmp)
        shutil.copytree(ROOT / "data", root / "data")
        for old, new in zip(exports(root, original), exports(root, expected)):
            for row in packet:
                org = old[row["org_id"]]
                assert not org["linkedin_url"]
                org["linkedin_url"] = row["linkedin_url"]
            exact(new, old)
    print("PASS 564 -> 560 blanks among 785 PIC-18 organizations, controls, reversal and CSV/SQLite parity")


if __name__ == "__main__":
    main()
