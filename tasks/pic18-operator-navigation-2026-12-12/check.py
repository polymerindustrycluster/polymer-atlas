"""Replay four operator-link decisions offline. No profile facts or network I/O."""
if not __debug__:
    raise SystemExit("Run without -O")

import argparse
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import re
import runpy
import shutil
from tempfile import TemporaryDirectory
from unittest.mock import patch
from zipfile import ZipFile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
BASE = "3034e2f1a4187ed1298babe516650221fd35f545"
WV, JACO, OVER, XL = CASES = "ORG-000148", "ORG-000391", "ORG-001643", "ORG-001982"
pins = (HERE / "INPUTS.sha256").read_bytes()
assert sha256(pins).hexdigest() == "401f345dd27d83eb5f583b29738da6ffcbeb0070dc708d511cdad156579062db"
for line in pins.decode().splitlines():
    digest, path = line.split("  ")
    assert sha256((ROOT / path).read_bytes()).hexdigest() == digest, path

# The December reader pins its own inputs, including the original guest reader.
dec = runpy.run_path(str(HERE.parent / "pic18-december-navigation-2026-12-12/check.py"))
gate, rows, index, git, web, slug, discover, guest, key, sha, exact, reject = (
    dec[k] for k in "gate rows index git web slug discover prior key sha exact reject".split())
WARN = re.compile(r"automatically created|auto[- ]?generated|not (?:currently )?(?:maintained|affiliated|managed)"
                  r"|unclaimed|unofficial|unmanaged|claim this page|private profile", re.I)


def atlas(ref):
    return gate.Index(*(gate.rows(ref, f) for f in ("sites_*.csv", "organizations_*.csv", "ecosystem.csv")))


def december(i, result, note, org):
    title, url = result["page_name"], result["linkedin_url"]
    assert result["verdict"] == "RESOLVED" and result["atlas_org_id"] == i
    assert result["atlas_name"] == org["legal_name"] and web(result["page_website"]) == web(org["website"])
    lines = note.splitlines()
    assert len(lines) > 6 and lines[5].strip() == title.strip()
    assert any(v.strip().lower().rstrip("/") == result["page_website"].lower().rstrip("/") for v in lines[6:])
    urls = re.findall(r"(?im)^\s*(?:URL:\s*)?(https://(?:www\.)?linkedin\.com/company/\S+)\s*$", note)
    assert len(urls) == 1 and urls[0].rstrip("/") == url.rstrip("/")
    text = note + " " + result["notes"]
    assert not WARN.search(text)
    candidates = set(re.findall(r"/company/([a-z0-9%_~.-]+)", text.lower()))
    assert slug(url) in candidates
    return title, url, candidates - {slug(url)}


def november(bundle, org):
    blob = bundle.read_bytes()
    assert sha(blob) == guest["BUNDLE"]
    with ZipFile(BytesIO(blob)) as z:
        root, = {p.split("/")[0] for p in z.namelist()}

        def raw(path):
            return z.read(root + "/" + path)

        def record(path, field="org_id"):
            return index(rows(raw(path)), field)[XL]

        folder, repeat = guest["R"], guest["T"]
        ref = record(guest["A"] + "ref_orgs.csv")
        assert ref["legal_name"] == org["legal_name"] and not ref["parent_org_id"] and not ref["repo_linkedin_url"]
        r = record(folder + "recovered.csv", "atlas_org_id")
        first, second = record(folder + "recovered_gate.csv"), record(repeat + "gate_rerun.csv")
        assert r["parent_rollup"] == "False" and not first["parent_check"] and not second["parent_check"]
        assert first["gate"] == second["verdict"] == "CLEARED"
        assert first["identity_verdict"] == second["identity"] == "MATCH"
        assert first["replay_verdict"] == second["replay"] == "PASS"
        m = record(folder + "capture_manifest.csv")
        assert m == record(repeat + "capture_manifest_rerun.csv")
        assert m["fetched_at"] == "2026-11-25T16:46:28Z"
        assert m["sha256"] == "e539180eaf80292c1012fc34125637615ff8cd388d4f1cb93d19ddb161f06295"
        for x in (r, first, second):
            assert x["atlas_name"] == org["legal_name"] and x["linkedin_url"] == m["url"]
        text = guest["capture"](raw(folder + "raw/" + XL + ".txt"), m)
        assert text == guest["capture"](raw(repeat + "raw_rerun/" + XL + ".txt"), m)
        assert web(r["website"]) == web(org["website"]) and web(org["website"]) in text.lower()
        assert not (WARN.search(text) or gate.LINKEDIN_SIGNED_IN.search(text)
                    or re.search(r"(?i)\b(?:login|log in|sign in|authwall|captcha)\b", text))
        title, suffix = text.splitlines()[0].split(" | ")
        assert suffix == "LinkedIn" and gate.squash(title) == gate.squash(org["legal_name"])
        assert m["url"] + "/" == discover.canonical(m["url"])
        return title, m["url"] + "/", m["fetched_at"][:10]


def pages(parent):
    result = {i: [] for i in CASES[:-1]}
    for folder, size, seal in (
        ("pic18-corpus-2026-11-16", 3604, dec["MANIFEST"]),
        ("ohio-corpus-2026-11-23", 1483, "bc196efa411924b124c8a4578147356ca06da7cb1682a19782abb15e27912113"),
    ):
        root = parent / folder
        blob = (root / "manifest.csv").read_bytes()
        assert sha(blob) == seal
        manifest = list(rows(blob))
        assert len(manifest) == size
        for r in manifest:
            i = r["org_id"]
            if i not in result:
                continue
            f = Path(r["raw_file"])
            assert f.parts[0] == i and ".." not in f.parts and f.suffix == ".html"
            assert r["status"] == "ok" and r["http_status"] == "200"
            body = (root / f).read_bytes()
            assert len(body) == int(r["bytes"]) and sha(body) == r["sha256"]
            result[i].append((r["url"], r["final_url"], r["fetched_at"], body))
    return result


def xl_pages(saved):
    eid = "EVD-483450"
    ev, = [r for r in gate.rows(BASE, "evidence_organizations_OH.csv") if r["evidence_id"] == eid]
    arc, = [r for r in rows(git("show", BASE + ":data/archive_links.csv")) if r["evidence_id"] == eid]
    assert ev["record_id"] == XL and ev["source_class"] == "own_site"
    page = ev["source_ref"]
    captures = HERE.parent / "pic18-company-websites-2026-12-12/CAPTURES.csv"
    source = index((r for r in rows(captures.read_bytes()) if r["record_id"] == XL), "key")
    result = []
    for name, url in (("1982c", page), ("1982c-archive", arc["archive_ref"].replace("182425/", "182425id_/"))):
        receipt = json.loads((saved / (name + ".json")).read_bytes())
        body = (saved / (name + ".bin")).read_bytes()
        assert source[name]["url"] == receipt["url"] == url
        assert source[name]["observed_date"] == receipt["when"][:10] == ev["observed_date"]
        assert len(body) == receipt["size"] and sha(body) == receipt["sha256"] == source[name]["sha256"]
        result.append((page, page, receipt["when"], body))
    assert result[0][-1] == result[1][-1]
    return result


def operator(org, title, url):
    assert org["status"] == "active" and not any(org[f] for f in (
        "linkedin_url", "parent_org_id", "ultimate_parent_name", "successor_org_id"))
    assert gate.name_key(title) == gate.name_key(org["legal_name"]) and len(key(title)) >= 4
    assert not gate.linkedin_personal(title) and web(org["website"])
    assert discover.canonical(url) == url and gate.linkedin_url_kind(url) == "company"
    assert re.fullmatch(r"[a-z0-9_-]+(?:\.[a-z0-9_-]+)*", slug(url))


def proof(org, url, inputs, counts):
    accepted = []
    for start, end, stamp, raw in inputs:
        assert all(discover.own_url(u, web(org["website"])) for u in (start, end))
        assert dec["company_links"](raw) == {url}
        anchors = discover.Links(raw.decode("utf-8")).links
        assert anchors
        for a in anchors:
            href, sep, query = a["href"].partition("?")
            assert href in (url, url[:-1]) and a["linkedin_url"] == url
            assert not sep or (org["org_id"] == WV and re.fullmatch(r"trk=[^&#?]+", query))
        if dec["support"](raw, end, org):
            accepted.append((end, stamp, sha(raw)))
    assert (len(inputs), len(accepted)) == counts
    return accepted[0]


def replay(args, idx):
    # Recreate the historical screen on its own snapshot, then recheck current conflicts.
    pool, lookups, notes, windows, status, names, links, domains = dec["directory"](args.bundle, atlas(dec["BASE"]))
    previous = index(rows((dec["HERE"] / "frame.csv").read_bytes()))
    assert len(previous) == 61 and len(pool - previous.keys()) == 227
    november_holds = {f"ORG-{n:06}" for n in (34, 204, 636, 1576, 135, 456, 745, 1480, 154, 1452, 697, 4022, 1470, 12, 201, 214)}
    withdrawn = HERE.parent / "linkedin-navigation-2026-11-06/withdrawn-navigation.csv"
    assert not set(CASES) & (previous.keys() | november_holds | {r["org_id"] for r in rows(withdrawn.read_bytes())})
    for i, org in idx.orgs.items():
        for name in idx.org_keys(i):
            names[name.replace(" ", "")].add(i)
        links[slug(org.get("linkedin_url", ""))].add(i)
        domains[web(org.get("website"))].add(i)
    sites = [s for s in idx.sites.values() if s["state"] == "OH" and s["county"] in dec["PIC18"]
             and s["operating_status"] == "active" and s["verification_tier"] in {"A", "B", "C"}]
    owners = {s["org_id"] for s in sites}
    region = owners & idx.tables["organizations"].keys()
    blanks = {i for i in region if not idx.orgs[i]["linkedin_url"]}
    assert (len(sites), len(owners), len(region), len(blanks)) == (879, 792, 785, 567)
    assert set(CASES) <= blanks and set(CASES[:-1]) <= pool and XL not in lookups
    inputs = pages(args.corpora)
    inputs[XL] = xl_pages(args.saved_dir)
    packet = []
    for i, counts in zip(CASES, [(5, 1), (6, 5), (4, 2), (2, 2)]):
        org = idx.orgs[i]
        assert status.get(i) in (None, "-", "Active")
        if i == XL:
            title, url, day = november(args.bundle, org)
            other = set()
        else:
            r, note = lookups[i], notes[i]
            title, url, other = december(i, r, note, org)
            day, end = windows[i]
            assert day == end
        operator(org, title, url)
        assert not gate.linkedin_name_verdict(title, idx, i)[1]
        assert names[key(title)] == domains[web(org["website"])] == links[slug(url)] == {i}
        assert {s for s in links if s and i in links[s]} == {slug(url)}
        page, stamp, digest = proof(org, url, inputs[i], counts)
        if i == WV:
            controls(i, org, title, url, r, note, inputs[i], counts)
        if other:
            assert i == JACO and len(other) == 1
            continue
        assert i != JACO
        packet.append(dict(org_id=i, linkedin_url=url, lookup_date=day, corporate_url=page,
                           captured_at=stamp, sha256=digest))
    return packet


def controls(i, org, title, url, r, note, inputs, counts):
    foreign = "https://www.linkedin.com/company/other-operator/"
    for field, bad in (("status", "inactive"), ("parent_org_id", XL), ("successor_org_id", XL), ("linkedin_url", foreign)):
        reject(operator, dict(org, **{field: bad}), title, url)
    reject(operator, org, "Other operator", url)
    reject(operator, org, title, "https://www.linkedin.com/in/person/")
    for field, bad in (("linkedin_url", foreign), ("atlas_org_id", XL), ("page_website", "https://example.org/")):
        reject(december, i, dict(r, **{field: bad}), note, org)
    assert december(i, dict(r, notes=foreign), note, org)[2] == {"other-operator"}
    reject(december, i, r, note + "\nunmanaged", org)
    reject(proof, org, foreign, inputs, counts)
    reject(proof, org, url, inputs[:-1], counts)
    start, end, stamp, raw = inputs[0]
    for body in (raw + b'<a href="https://www.linkedin.com/company/other/">x</a>', raw.replace(b"<a ", b"<span ")):
        reject(proof, org, url, [(start, end, stamp, body)] + inputs[1:], counts)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for arg in ("bundle", "corpora", "saved-dir"):
        parser.add_argument("--" + arg, type=Path, required=True)
    args = parser.parse_args()
    idx = atlas(BASE)
    packet = replay(args, idx)
    exact(packet, list(rows((HERE / "packet.csv").read_bytes())))
    exact(list(rows((HERE / "CLAIMS_CHECKED.csv").read_bytes())), [
        dict(table="organizations", record_id=r["org_id"], field="linkedin_url", verdict="verified", evidence_id="")
        for r in packet])
    print("4 operators, 15 corpus pages, 2 XL copies, 3 supported, JACO withheld for alternate target")
    changes = dec["changes"]
    with patch.dict(changes.__globals__, BASE=BASE):
        original, expected = changes(idx, packet)
    paths = git("diff", "--no-renames", "--name-only", BASE, "--", "data").decode().splitlines()
    assert not git("ls-files", "--others", "--exclude-standard", "--", "data")
    exact({p: (ROOT / p).read_bytes() for p in paths}, expected)
    path, = expected
    link = packet[0]["linkedin_url"].encode()
    for bad in (original[path], expected[path][:-1], expected[path].replace(link, b""),
                expected[path].replace(link, packet[-1]["linkedin_url"].encode())):
        reject(exact, {path: bad}, expected)
    reject(exact, {**expected, "data/sites_OH.csv": b""}, expected)
    with TemporaryDirectory() as tmp:
        root = Path(tmp)
        shutil.copytree(ROOT / "data", root / "data")
        for old, new in zip(guest["exports"](root, original), guest["exports"](root, expected)):
            for row in packet:
                org = old[row["org_id"]]
                assert not org["linkedin_url"]
                org["linkedin_url"] = row["linkedin_url"]
            exact(new, old)
    print("PASS 567 -> 564 blank links among 785 PIC-18 organizations, controls, rollback and CSV/SQLite parity")


if __name__ == "__main__":
    main()
