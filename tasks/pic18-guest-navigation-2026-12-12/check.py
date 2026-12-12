"""Replay November company links and the complete navigation-only application."""
if not __debug__:
    raise SystemExit("Run without -O")

import argparse
from collections import Counter, defaultdict
from contextlib import closing, redirect_stdout
import csv
from datetime import datetime
from hashlib import sha256
import io
import json
from pathlib import Path
import re
import runpy
import shutil
import sqlite3
import subprocess
import sys
from tempfile import TemporaryDirectory
from unittest.mock import patch
from zipfile import ZipFile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
BASE = "602c40eece24d9b893ff53833f9c68c482f6de58"
BUNDLE = "f754628bbe450aded130c81b6118e4c0acde1d680527aa32d5de7d96ccfe5ebf"
DAY = "2026-11-25"
F, A, R, O = [f"linkedin-{tag}-{DAY}/" for tag in ("pic18-full", "pic18-audit", "pool1-recovery", "ohio-rest")]
T = R + "rerun74/"
sys.path.insert(0, str(ROOT / "scripts"))
import build_sqlite
import check_evidence_binding as gate
import export_release as release
from regions import PIC18

canonical = runpy.run_path(str(HERE.parent / "linkedin-navigation-2026-11-06/discover.py"))["canonical"]


def git(*args):
    return subprocess.check_output(["git", *args], cwd=ROOT)


def rows(blob):
    reader = csv.DictReader(io.StringIO(blob.decode("utf-8-sig"), newline=""), strict=True)
    assert len(set(reader.fieldnames)) == len(reader.fieldnames)
    for row in reader:
        assert None not in row and None not in row.values()
        yield row


def index(records, key="org_id"):
    out = {}
    for r in records:
        assert r[key] and r[key] not in out
        out[r[key]] = r
    return out


def domain(value):
    return gate.registrable(gate.host_path(value)[0]) if value and value != "none_found" else ""


def slug(value):
    m = re.search(r"/company/([^/?#]+)", value.lower())
    return m[1] if m else ""


def capture(raw, m):
    assert len(raw) == int(m["bytes"]) and sha256(raw).hexdigest() == m["sha256"]
    return raw.decode("utf-8")


def headline(text, url):
    if re.search(r"(?i)\b(?:login|log in|sign in|authwall|captcha)\b", text):
        return ""
    title = gate.LINKEDIN_TITLE.fullmatch(text.split("\n", 1)[0])
    if not title or gate.LINKEDIN_SIGNED_IN.search(text) or gate.linkedin_personal(title[1]):
        return ""
    if title[2] != url or gate.linkedin_url_kind(title[2]) != "company":
        return ""
    return title[1]


def guest_screen(idx, i, title, x, collisions, parent):
    org, url = idx.orgs[i], x["linkedin_url"]
    return (title and re.fullmatch(r"https://(?:www\.)?linkedin\.com/company/[-A-Za-z0-9_.]+/?", url)
            and not gate.linkedin_name_verdict(title, idx, i)[1] and not parent and not collisions
            and org["status"] == "active" and not org["successor_org_id"]
            and len({domain(org["website"]), domain(x["website"])} - {""}) <= 1)


def eligible(idx, i, title, x, ref, identity, names, domains):
    org = idx.orgs[i]
    if org["linkedin_url"] or ref["repo_linkedin_url"]:
        return "occupied"
    if not canonical(x["linkedin_url"]):
        return "URL shape"
    if org["parent_org_id"] or gate.name_keys([title]) & idx.parent_keys("organizations", i):
        return "parent"
    if gate.name_key(title) != gate.name_key(org["legal_name"]):
        return "trade name only"
    if gate.squash(x["atlas_name"]) != gate.squash(org["legal_name"]):
        return "changed name"
    if names[gate.name_key(title)] != {i}:
        return "shared name"
    web = domain(org["website"])
    if not web or domains[web] != {i}:
        return "shared or missing domain"
    sources = {domain(ref["website"]), ref["website_domain"], domain(x["website"]),
               identity.get("page_domain", ""), identity.get("repo_domain", "")}
    if sources - {"", web}:
        return "domain conflict"
    return "body domain" if i == "ORG-000012" else ""


def replay(bundle, idx):
    blob = bundle.read_bytes()
    assert sha256(blob).hexdigest() == BUNDLE, "wrong or incomplete bundle"
    with ZipFile(io.BytesIO(blob)) as z:
        members = z.namelist()
        assert len(members) == len(set(members))
        prefix, = {p.split("/")[0] for p in members}
        def raw(path):
            return z.read(prefix + "/" + path)
        def table(path, key="org_id"):
            return index(rows(raw(path)), key)
        ref = table(A + "ref_orgs.csv")
        # Continuity doubts can block a link but never set an operating status.
        registry = table("ohio-sos-pic18-run-2026-12-07/results.csv", "atlas_org_id")
        assert len(registry) == 700
        full = table(F + "orgs.csv", "atlas_org_id")
        recovered = table(R + "recovered.csv", "atlas_org_id")
        source = {i: x for i, x in full.items() if x["resolution_status"] == "RESOLVED"}
        assert full.keys() == ref.keys() and len(ref) == 984 and not source.keys() & recovered.keys()
        assert (len(source), len(recovered)) == (345, 56)
        source.update(recovered)
        decisions = table(A + "gate_lists.csv") | table(R + "recovered_gate.csv")
        assert decisions.keys() == source.keys() and sum(x["gate"] == "CLEARED" for x in decisions.values()) == 325
        identity = table(A + "identity_results.csv") | table(R + "recovered_identity.csv") | table(T + "recovered_identity_rerun.csv")
        checks = table(A + "replay_results.csv") | table(R + "recovered_replay.csv") | table(T + "recovered_replay_rerun.csv")
        reruns = table(T + "capture_manifest_rerun.csv")
        second = table(T + "gate_rerun.csv")
        assert identity.keys() == checks.keys() == source.keys() and second.keys() == reruns.keys()
        sites = [s for s in idx.sites.values() if s["state"] == "OH" and s["county"] in PIC18
                 and s["verification_tier"] in {"A", "B", "C"} and s["operating_status"] == "active"]
        owners = {s["org_id"] for s in sites}
        region = owners & idx.tables["organizations"].keys()
        blanks = {i for i in region if not idx.orgs[i]["linkedin_url"]}
        assert (len(sites), len(owners), len(region), len(blanks)) == (879, 792, 785, 658)
        pool = blanks & source.keys()
        frame = {i for i in pool if decisions[i]["gate"] == "CLEARED" and
                 re.fullmatch(r"https://(?:www|de)\.linkedin\.com/company/[A-Za-z0-9_.&-]+(?:/about)?/?", source[i]["linkedin_url"])
                 and gate.linkedin_url_kind(source[i]["linkedin_url"]) == "company"}
        assert (len(pool), len(frame)) == (209, 162)
        names, domains, links, hashes, pages = (defaultdict(set) for _ in range(5))
        for i, org in idx.orgs.items():
            for k in idx.org_keys(i):
                names[k].add(i)
            domains[domain(org.get("website"))].add(i)
            links[slug(org.get("linkedin_url", ""))].add(i)
        for i, org in ref.items():
            for k in gate.name_keys([org["legal_name"], *org["trade_names"].split(";")]):
                names[k].add(i)
            links[slug(org["repo_linkedin_url"])].add(i)
        for group in (full, recovered, table(O + "orgs.csv", "atlas_org_id")):
            for i, x in group.items():
                links[slug(x["linkedin_url"])].add(i)
        for i, m in table(O + "capture_manifest.csv").items():
            links[slug(m["url"])].add(i)
            hashes[m["sha256"]].add(i)
        latest = {}
        for manifest, folder in [(A + "capture_manifest.csv", A + "raw/"),
                                 (A + "capture_manifest2.csv", A + "raw2/"),
                                 (R + "capture_manifest.csv", R + "raw/")]:
            records = table(manifest)
            assert {prefix + "/" + folder + i + ".txt" for i, m in records.items() if m["sha256"]} == {
                p for p in members if p.startswith(prefix + "/" + folder) and p.endswith(".txt")}
            for i, m in records.items():
                links[slug(m["url"])].add(i)
                if not m["sha256"]:
                    continue
                text = capture(raw(folder + i + ".txt"), m)
                hashes[m["sha256"]].add(i)
                pages[i].add(m["sha256"])
                latest[i] = m, text, folder
                h = gate.LINKEDIN_TITLE.fullmatch(text.split("\n", 1)[0])
                if h:
                    links[slug(h[2])].add(i)
                    for k in gate.name_keys([h[1]]):
                        names[k].add(i)
        assert len(latest) == 399 and frame <= latest.keys()
        out, skipped = [], {}
        for i in sorted(frame):
            x, d, v = source[i], decisions[i], identity[i]
            m, text, folder = latest[i]
            url = x["linkedin_url"]
            title = headline(text, url)
            conflicts = links[slug(url)] - {i}
            for h in pages[i]:
                conflicts |= hashes[h] - {i}
            parent = x["parent_rollup"] != "False" or v.get("parent_final") or d.get("parent_check")
            if not guest_screen(idx, i, title, x, conflicts, parent):
                continue
            q = json.loads(raw((R if i in recovered else F) + "extracts/" + i + ".json"))
            assert q["org_id"] == i and q["status"] == "RESOLVED" and not q.get("parent_rollup")
            assert all((q[k] or "") == x[k] for k in ("linkedin_url", "website", "atlas_name"))
            assert m["url"] == url and gate.name_key(q["display_name"]) == gate.name_key(title)
            assert not ref[i]["parent_org_id"] or ref[i]["parent_org_id"] == idx.orgs[i]["parent_org_id"]
            assert x["atlas_name"] == ref[i]["legal_name"] and v["verdict"] in ("MATCH", "NAME_VARIANT_OK")
            assert not v["parent_check"] and not d.get("reasons")
            status = checks[i]
            if folder == A + "raw2/":
                assert status["overall"] == "NO_RAW" and m["status"] == "OK" and "round2 replay PASS" in d["history"]
            else:
                assert status["overall"] == status["display_name"] == "PASS"
            if i in recovered:
                assert d["identity_verdict"] == second[i]["identity"] == v["verdict"]
                assert d["replay_verdict"] == second[i]["replay"] == "PASS" and second[i]["verdict"] == "CLEARED"
                assert not second[i]["parent_check"] and d["linkedin_url"] == url == second[i]["linkedin_url"]
                assert reruns[i]["url"] == m["url"] and capture(raw(T + "raw_rerun/" + i + ".txt"), reruns[i]) == text
            else:
                assert v["final_verdict"] == v["verdict"] and v["parent_rollup"] == "False"
                assert gate.name_key(v["page_display_name"]) == gate.name_key(title)
                if folder == A + "raw/":
                    assert gate.name_key(v["raw_title_name"]) == gate.name_key(title)
            stamp = datetime.fromisoformat(m["fetched_at"].replace("Z", "+00:00"))
            assert stamp.utcoffset().total_seconds() == 0 and stamp.date().isoformat() == DAY
            reason = eligible(idx, i, title, x, ref[i], v, names, domains)
            if not reason and registry.get(i, {}).get("status", "") not in ("", "-", "Active"):
                reason = "continuity"
            if reason:
                skipped[i] = reason
                continue
            link = canonical(url)
            assert gate.linkedin_url_kind(link) == "company" and canonical(link) == link
            out.append(dict(org_id=i, linkedin_url=link, observed_date=DAY, capture_sha256=m["sha256"]))
            if i == "ORG-000004":
                controls(idx, i, x, m, text, title, ref[i], v, names, domains)
        assert len(out) + len(skipped) == 60 and any(r["org_id"] == "ORG-000004" for r in out)
        print("Regional sites 879, owners 792, organizations 785, blanks 658, resolved 209, frame 162, screen 60")
        print("Held", sorted(skipped.items()), "accepted", len(out))
        return out


def controls(idx, i, x, m, text, title, ref, v, names, domains):
    for bad in ("", text + "\nLogin", text + "\nYou are signed in", text.replace(title, "Unrelated Works"),
                text.replace(m["url"], "https://www.linkedin.com/company/diamond-america")):
        assert not guest_screen(idx, i, headline(bad, x["linkedin_url"]), x, set(), False)
    assert not guest_screen(idx, i, title, x, {"ORG-000015"}, False)
    assert not headline(text, "https://www.linkedin.com/company/diamond-america")
    assert not headline(text.replace("/company/", "/in/"), m["url"].replace("/company/", "/in/"))
    assert not guest_screen(idx, i, title, x, set(), True)
    assert not guest_screen(idx, i, title, dict(x, website="https://other.example"), set(), False)
    with patch.dict(idx.orgs[i], successor_org_id="ORG-000015"):
        assert not guest_screen(idx, i, title, x, set(), False)
    with patch.dict(idx.orgs[i], linkedin_url="occupied"):
        assert eligible(idx, i, title, x, ref, v, names, domains) == "occupied"
    assert not guest_screen(idx, "ORG-000015", title, x, set(), False)
    assert eligible(idx, i, title, x, ref, dict(v, page_domain="other.example"), names, domains)
    assert eligible(idx, i, title, x, ref, v, {gate.name_key(title): {i, "ORG-000015"}}, domains)
    assert eligible(idx, i, title, x, dict(ref, repo_linkedin_url="occupied"), v, names, domains)
    reject(capture, b"", m)


def reject(fn, *args):
    try:
        fn(*args)
    except (AssertionError, ValueError):
        return
    raise AssertionError(f"missed defect in {fn.__name__}")


def plan(idx, packet):
    expected, original = {}, {}
    edits = defaultdict(dict)
    for i, item in index(packet).items():
        org = idx.tables["organizations"][i]
        path, line = org["_at"].split(":")
        assert not org["linkedin_url"] and item["linkedin_url"] == canonical(item["linkedin_url"])
        edits[path][int(line) - 1] = i, item["linkedin_url"]
    for path, changes in edits.items():
        original[path] = git("show", f"{BASE}:{path}")
        lines = original[path].splitlines(keepends=True)
        assert lines[0].endswith(b",linkedin_url\n")
        for n, (i, url) in changes.items():
            assert lines[n].startswith(i.encode() + b",") and lines[n].endswith(b",\n")
            lines[n] = lines[n][:-1] + url.encode() + b"\n"
        expected[path] = b"".join(lines)
        for n in changes:
            lines[n] = lines[n].rsplit(b",", 1)[0] + b",\n"
        assert b"".join(lines) == original[path]
    return original, expected


def exact(actual, expected):
    assert actual == expected, "unexpected data change or missing link"


def exports(root, files):
    for path, blob in files.items():
        (root / path).write_bytes(blob)
    build = root / "build"
    db, out = build / "polymer-atlas.db", build / "release"
    with patch.object(build_sqlite, "ROOT", root), redirect_stdout(io.StringIO()):
        build_sqlite.build(db)
    with patch.multiple(release, DATA=root / "data", BUILD=build, DB=db, RELEASE=out), \
            patch.object(sys, "argv", ["export_release", "--no-build"]), redirect_stdout(io.StringIO()):
        release.main()
    result = index(rows((out / "data/organizations_all.csv").read_bytes()))
    with closing(sqlite3.connect(out / db.name)) as con:
        con.row_factory = sqlite3.Row
        sql = index(dict(row) for row in con.execute("SELECT * FROM organizations"))
    assert len(result) == len(sql) == 5026
    assert {i: x["linkedin_url"] for i, x in result.items()} == {i: x["linkedin_url"] or "" for i, x in sql.items()}
    return result, sql


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bundle", type=Path, required=True)
    args = parser.parse_args()
    pins = (HERE / "INPUTS.sha256").read_bytes()
    assert sha256(pins).hexdigest() == "a0225154ce84cc6618b06752cb04d90bd70de512b1de2387881de21bfd1fcc1c"
    for line in pins.decode().splitlines():
        digest, name = line.split("  ")
        assert sha256((ROOT / name).read_bytes()).hexdigest() == digest, name
    idx = gate.Index(gate.rows(BASE, "sites_*.csv"), gate.rows(BASE, "organizations_*.csv"), gate.rows(BASE, "ecosystem.csv"))
    packet = replay(args.bundle, idx)
    assert len(packet) == 44 and packet == list(rows((HERE / "packet.csv").read_bytes()))
    assert list(rows((HERE / "CLAIMS_CHECKED.csv").read_bytes())) == [
        dict(table="organizations", record_id=r["org_id"], field="linkedin_url", verdict="verified", evidence_id="") for r in packet]
    original, expected = plan(idx, packet)
    assert len(expected) == 4 and len({r["capture_sha256"] for r in packet}) == len({r["linkedin_url"] for r in packet}) == 44
    changed = git("diff", "--name-only", BASE, "--", "data").decode().splitlines()
    exact({p: (ROOT / p).read_bytes() for p in changed}, expected)
    assert not git("ls-files", "--others", "--", "data")
    path = idx.orgs["ORG-000004"]["_at"].split(":")[0]
    link = index(packet)["ORG-000004"]["linkedin_url"].encode()
    for bad in (original[path], expected[path][:-2], expected[path].replace(link, packet[0]["linkedin_url"].encode()),
                expected[path].replace(link, link + b"?x=1"), expected[path].replace(b"ORG-000004,", b"ORG-111111,")):
        reject(exact, {**expected, path: bad}, expected)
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
    print("PASS 44 blank links, four shards, full byte reversal, adverse controls and both organization exports")


if __name__ == "__main__":
    main()
