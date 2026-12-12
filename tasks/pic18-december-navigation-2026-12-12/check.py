"""Verify a bounded set of navigation pointers against existing public corporate pages."""
if not __debug__:
    raise SystemExit("Run without -O")

import argparse
from collections import defaultdict
from datetime import date
from hashlib import sha256
import html
import io
from pathlib import Path
import re
import runpy
import shutil
import sys
from tempfile import TemporaryDirectory
from unittest.mock import patch
from zipfile import ZipFile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
BASE = "13a1acdf284323ded20bf0e7ac0dd9de74fc484e"
MANIFEST = "cd882f9693516e393f7d5d574fe5cc810c6bc891632978e0698da28a8e9766bd"
ARCHIVES = {"ORG-000037": "EVD-076117", "ORG-000055": "EVD-014476", "ORG-000056": "EVD-483296"}
PARENTS = {f"ORG-{i:06d}" for i in (23, 257, 406, 927, 1334, 1395, 1731, 1859)}
PILOT = "ORG-000026"


def sha(data):
    return sha256(data).hexdigest()


pins = (HERE / "INPUTS.sha256").read_bytes()
assert sha(pins) == "5200839e27aa1dd9794afb94bc68e95ee367dd34db2af92768a006c1c9026f40"
for line in pins.decode().splitlines():
    digest, path = line.split("  ")
    assert sha((ROOT / path).read_bytes()) == digest, path

prior = runpy.run_path(str(HERE.parent / "pic18-guest-navigation-2026-12-12/check.py"))
gate, rows, index, exact, reject, git, slug, exports = (
    prior[k] for k in "gate rows index exact reject git slug exports".split())
sys.path.insert(0, str(HERE.parent / "linkedin-navigation-2026-11-06"))
import discover
from build import identity
import site_corpus
from regions import PIC18


def key(text):
    return gate.name_key(text).replace(" ", "")


def web(value):
    if not value or value == "none_found":
        return ""
    url = value if "://" in value else "https://" + value
    host = discover.domain(url)
    return host if discover.own_url(url, host) and not gate.on_platform(host) else ""


def directory(bundle, idx):
    data = bundle.read_bytes()
    assert sha(data) == prior["BUNDLE"], "wrong or incomplete bundle"
    lookups, notes, windows = {}, {}, {}
    names, links, domains = (defaultdict(set) for _ in range(3))
    with ZipFile(io.BytesIO(data)) as z:
        files = z.namelist()
        assert len(files) == len(set(files))
        def only(suffix):
            path, = [p for p in files if p.endswith(suffix)]
            return z.read(path).decode("utf-8-sig")
        section = only("handoff-2026-12-11.md").split("### Quarantines")[1].split("## Open asks")[0]
        excluded = set(re.findall(r"(?m)^- (ORG-\d{6}) ", section))
        assert len(excluded) == 14 and not excluded & PARENTS
        audits = ""
        for path in files:
            if "/linkedin-" not in path or not path.endswith(".csv"):
                continue
            # Only the batch-level indexes and consolidated recovery tables bind identities.
            if path.count("/") != 2 and not ("/rerun74/" in path and path.count("/") == 3):
                continue
            records = list(rows(z.read(path)))
            for r in records:
                i = r.get("atlas_org_id") or r.get("org_id")
                if i:
                    for field in ("linkedin_url", "repo_linkedin_url", "url"):
                        links[slug(r.get(field, ""))].add(i)
                    for field in ("atlas_name", "legal_name", "page_name", "page_display_name", "raw_title_name"):
                        names[key(r.get(field, ""))].add(i)
            if "-duet-" not in path or not path.endswith("results.csv"):
                continue
            folder = path.rsplit("/", 1)[0] + "/"
            note, = [p for p in files if p.startswith(folder) and p.endswith("notes.md")]
            text = z.read(note).decode("utf-8-sig")
            dates = re.findall(r"2026-12-\d\d", text[:180])
            assert dates and dates == sorted(dates)
            parts = re.split(r"(?m)^##[ \t]+(ORG-\d{6})\b", text)
            batch = index(records, "atlas_org_id")
            assert not batch.keys() & lookups.keys()
            lookups.update(batch)
            for i, block in zip(parts[1::2], parts[2::2]):
                assert i in batch and i not in notes
                notes[i] = block
                windows[i] = dates[0], dates[-1]
            audits += z.read(folder + "audit.md").decode("utf-8-sig")
        assert all(i in audits for i in PARENTS)
        status = {x["atlas_org_id"]: x["status"] for x in rows(only("ohio-sos-pic18-run-2026-12-07/results.csv").encode())}
    for i, org in idx.orgs.items():
        for k in idx.org_keys(i):
            names[k.replace(" ", "")].add(i)
        links[slug(org.get("linkedin_url", ""))].add(i)
        domains[web(org.get("website"))].add(i)
    resolved = {i for i, r in lookups.items() if r["verdict"] == "RESOLVED"}
    direct = resolved - excluded - PARENTS
    assert len(lookups) == 518 and notes.keys() == resolved and len(resolved) == 395 and len(direct) == 373
    sites = [s for s in idx.sites.values() if s["state"] == "OH" and s["county"] in PIC18
             and s["operating_status"] == "active" and s["verification_tier"] in {"A", "B", "C"}]
    owners = {s["org_id"] for s in sites}
    region = owners & idx.tables["organizations"].keys()
    blank = {i for i in region if not idx.orgs[i]["linkedin_url"]}
    pool = blank & direct
    assert (len(sites), len(owners), len(region), len(blank), len(pool)) == (879, 792, 785, 614, 288)
    return pool, lookups, notes, windows, status, names, links, domains


def pointer(i, idx, r, note, status, names, links, domains):
    org = idx.orgs[i]
    assert org["status"] == "active" and not org["successor_org_id"] and not org["linkedin_url"]
    assert status.get(i) not in {"Dead", "Cancelled", "Permanently Cancelled"}
    assert r["atlas_org_id"] == i and r["atlas_name"] == org["legal_name"] and r["verdict"] == "RESOLVED"
    url, title, host = r["linkedin_url"], r["page_name"], web(org["website"])
    assert url == discover.canonical(url) and "%" not in url and gate.linkedin_url_kind(url) == "company"
    assert identity(org, url) and not gate.linkedin_personal(title)
    k = key(org["legal_name"])
    assert len(k) >= 4 and key(title) == k == key(slug(url).replace("-", " "))
    assert host and host == web(r["page_website"])
    assert links[slug(url)] == domains[host] == names[k] == {i}
    assert not gate.linkedin_name_verdict(title, idx, i)[1] and not org["parent_org_id"]
    assert not gate.name_keys([title]) & idx.parent_keys("organizations", i)
    lines = note.splitlines()
    assert len(lines) > 5 and lines[5].strip() == title.strip()
    witnessed = re.findall(r"(?im)^\s*(?:URL:\s*)?(https://(?:www\.)?linkedin\.com/company/\S+)\s*$", note)
    assert len(witnessed) == 1 and witnessed[0].rstrip("/") == url.rstrip("/")
    assert any(v.strip().rstrip("/").lower() == r["page_website"].rstrip("/").lower() for v in lines[6:])
    assert not re.search(r"automatically created|auto[- ]?generated|not (?:currently )?(?:maintained|affiliated|managed)"
                         r"|unclaimed|unofficial|unmanaged|claim this page|private profile", note, re.I)
    return host, url


class Body(gate._Text):
    SKIP = gate._Text.SKIP | {f"h{n}" for n in range(1, 7)}
    SKIP_ROLES = gate._Text.SKIP_ROLES | {"heading"}


def company_links(raw):
    text = html.unescape(raw.decode("utf-8", "replace")).replace("\\/", "/")
    found = {a["linkedin_url"] for a in discover.Links(text).links} if "linkedin.com/company" in text.lower() else set()
    return found | {discover.canonical(url) for url in re.findall(
        r"(?:https?:)?//(?:[\w.-]+\.)?linkedin\.com/company/[a-z0-9%_.~-]+", text, re.I)} - {""}


def support(raw, url, org):
    assert discover.own_url(url, web(org["website"]))
    text = raw.decode("utf-8")
    if site_corpus.challenged(200, text) or site_corpus.private_page(url, text):
        return False
    parser = Body()
    parser.feed(text)
    parser.close()
    words = " ".join(parser.main or parser.parts)
    needle = " " + gate.name_key(org["legal_name"]) + " "
    return (len(needle.strip()) >= 4 and needle in " " + gate.squash(gate.capture_text(raw)) + " "
            and needle in " " + gate.squash(words) + " ")


def archival(i, idx, saved):
    eid = ARCHIVES[i]
    ev, = [e for e in gate.rows(BASE, "evidence_*.csv") if e["evidence_id"] == eid]
    arc, = [r for r in rows(git("show", BASE + ":data/archive_links.csv")) if r["evidence_id"] == eid]
    assert ev["source_class"] == "own_site"
    assert (ev["record_table"] == "organizations" and ev["record_id"] == i or
            ev["record_table"] == "sites" and idx.sites[ev["record_id"]]["org_id"] == i)
    url = ev["source_ref"]
    stamp, = re.findall(r"^https://web\.archive\.org/web/(\d{14})/", arc["archive_ref"])
    assert arc["archive_ref"] == f"https://web.archive.org/web/{stamp}/{url}"
    assert arc["captured_at"].replace("-", "") == stamp[:8]
    link = f"https://web.archive.org/web/{stamp}id_/{url}"
    data = (saved / (i + "-held.bin")).read_bytes() if saved else gate.fetch_url(link)
    return data, url, link, arc["captured_at"]


def unique_link(seen, dest):
    assert not {v.lower() for v in seen} - {dest.lower()}, "competing company link"


def corporate(i, idx, host, dest, manifest, corpus, saved):
    candidates, seen = [], set()
    org = idx.orgs[i]
    for r in sorted(manifest, key=lambda r: r["page_kind"] != "home"):
        if r["org_id"] != i or r["status"] != "ok" or not r["raw_file"].endswith(".html"):
            continue
        url = r["final_url"]
        assert discover.own_url(r["url"], host) and discover.own_url(url, host)
        path = Path(r["raw_file"])
        assert not path.is_absolute() and path.parts[0] == i and ".." not in path.parts
        data = (corpus / path).read_bytes()
        assert sha(data) == r["sha256"] and len(data) == int(r["bytes"])
        urls = company_links(data)
        seen.update(urls)
        try:
            usable = support(data, url, org)
        except UnicodeDecodeError:
            continue
        if usable:
            candidates.append((dest not in urls, url, r["fetched_at"][:10], sha(data)))
    if i in ARCHIVES:
        data, original, link, day = archival(i, idx, saved)
        assert support(data, original, org)
        seen.update(company_links(data))
        candidates = [(False, link, day, sha(data))]
    unique_link(seen, dest)
    if not candidates:
        return None
    _, url, day, digest = min(candidates, key=lambda x: x[0])
    return dict(corporate_url=url, captured_at=date.fromisoformat(day).isoformat(), sha256=digest)


def replay(bundle, corpus, saved, idx):
    pool, lookups, notes, windows, status, names, links, domains = directory(bundle, idx)
    raw = (corpus / "manifest.csv").read_bytes()
    assert sha(raw) == MANIFEST
    manifest = list(rows(raw))
    frame = index(rows((HERE / "frame.csv").read_bytes()))
    assert len(frame) == 61 and frame.keys() <= pool and ARCHIVES.keys() <= frame.keys()
    assert PILOT in frame and frame[PILOT]["decision"] == "admit"
    assert not frame.keys() & {x["org_id"] for x in rows((HERE.parent / "linkedin-navigation-2026-11-06/withdrawn-navigation.csv").read_bytes())}
    out = []
    for i, entry in frame.items():
        r, note = lookups[i], notes[i]
        args = status, names, links, domains
        host, url = pointer(i, idx, r, note, *args)
        proof = corporate(i, idx, host, url, manifest, corpus, saved)
        if i == PILOT:
            controls(i, idx, r, note, *args)
        candidates = set(re.findall(r"/company/([a-z0-9%_~.-]+)", (note + " " + r["notes"]).lower()))
        if candidates != {slug(url)}:
            assert entry["decision"] == "hold_alternate", i
        elif not proof:
            assert entry["decision"] == "hold_body", i
        elif entry["decision"] == "admit":
            start, end = windows[i]
            out.append(dict(org_id=i, linkedin_url=url, lookup_from=start, lookup_through=end, **proof))
        else:
            assert entry["decision"] == "hold_identity", i
    return out


def controls(i, idx, r, note, status, names, links, domains):
    args = status, names, links, domains
    for field, value in [("atlas_org_id", "ORG-000025"), ("linkedin_url", "https://www.linkedin.com/company/other/"),
                         ("linkedin_url", "https://www.linkedin.com/in/person/"), ("page_name", "Other"),
                         ("page_website", "https://other.example")]:
        reject(pointer, i, idx, dict(r, **{field: value}), note, *args)
    for bad in ("", note + note, note + " Automatically created by LinkedIn", note.replace(r["page_name"], "Other"),
                note.replace(r["page_website"], "https://other.example")):
        reject(pointer, i, idx, r, bad, *args)
    for table, token in [(names, key(r["page_name"])), (links, slug(r["linkedin_url"])), (domains, web(r["page_website"]))]:
        with patch.dict(table, {token: {i, "ORG-000025"}}):
            reject(pointer, i, idx, r, note, *args)
    org = idx.orgs[i]
    for changes in (dict(linkedin_url="occupied"), dict(parent_org_id="ORG-000025"), dict(successor_org_id="ORG-000025")):
        with patch.dict(org, **changes):
            reject(pointer, i, idx, r, note, *args)
    data = b"<main>Enterprise Rubber</main>"
    assert support(data, org["website"], org)
    reject(support, data, "https://other.example/", org)
    assert not support(b"<script>Enterprise Rubber</script>", org["website"], org)
    assert not support(b"<main>Unrelated Operator</main>", org["website"], org)
    reject(unique_link, company_links(b'<a href="https://www.linkedin.com/company/another/">Company</a>'), r["linkedin_url"])
    assert not support(b"<main><h1>Enterprise Rubber</h1></main>", org["website"], org)


def changes(idx, packet):
    # The earlier pass uses the same trailing column. Read this pass's own baseline.
    plan = prior["plan"]
    with patch.dict(plan.__globals__, BASE=BASE):
        original, expected = plan(idx, packet)
    path = "data/organizations_OH.csv"
    assert set(expected) == {path}
    new, old = index(rows(expected[path])), index(rows(original[path]))
    for r in packet:
        org = old[r["org_id"]]
        assert org["linkedin_url"] == ""
        org["linkedin_url"] = r["linkedin_url"]
    exact(new, old)
    return original, expected


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bundle", type=Path, required=True)
    parser.add_argument("--corpus", type=Path, required=True, help="directory containing manifest.csv and company HTML")
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--saved-dir", type=Path, help="directory with the three saved archive responses")
    mode.add_argument("--archives", action="store_true", help="read the three exact public archive captures")
    args = parser.parse_args()
    idx = gate.Index(gate.rows(BASE, "sites_*.csv"), gate.rows(BASE, "organizations_*.csv"), gate.rows(BASE, "ecosystem.csv"))
    packet = replay(args.bundle, args.corpus, args.saved_dir, idx)
    assert len(packet) == len({r["linkedin_url"] for r in packet}) == 47
    exact(packet, list(rows((HERE / "packet.csv").read_bytes())))
    exact(list(rows((HERE / "CLAIMS_CHECKED.csv").read_bytes())), [
        dict(table="organizations", record_id=r["org_id"], field="linkedin_url", verdict="verified", evidence_id="")
        for r in packet])
    print("879 active A–C regional sites, 792 owners, 785 organizations, 614 blanks, 288 direct leads, 61 checked, 47 supported")
    original, expected = changes(idx, packet)
    paths = git("diff", "--name-only", BASE, "--", "data").decode().splitlines()
    exact({p: (ROOT / p).read_bytes() for p in paths}, expected)
    assert not git("ls-files", "--others", "--", "data")
    path, = expected
    link = index(packet)[PILOT]["linkedin_url"].encode()
    for bad in [original[path], expected[path][:-1], expected[path].replace(link, packet[-1]["linkedin_url"].encode()),
                expected[path].replace(PILOT.encode(), b"ORG-999999"), expected[path].replace(link, link + b"?bad")]:
        reject(exact, {path: bad}, expected)
    reject(exact, {**expected, "data/sites_OH.csv": b""}, expected)
    with TemporaryDirectory() as tmp:
        root = Path(tmp)
        shutil.copytree(ROOT / "data", root / "data")
        before, after = exports(root, original), exports(root, expected)
        for old, new in zip(before, after):
            for r in packet:
                org = old[r["org_id"]]
                assert not org["linkedin_url"]
                org["linkedin_url"] = r["linkedin_url"]
            exact(new, old)
    print("PASS 47 blank links, 14 held out, exact rollback, negative controls and full CSV/SQLite organization comparisons")


if __name__ == "__main__":
    main()
