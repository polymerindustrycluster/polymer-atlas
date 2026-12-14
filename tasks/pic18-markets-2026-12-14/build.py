#!/usr/bin/env python3
"""Nine own-site market values on five PIC-18 organizations, from pinned Wayback bytes and the live pages.

    python3 -I build.py --apply --saved DIR    write data/ and the packet proofs (DIR: ORG-NNNNNN-capture.bin/.json, -live.bin/.json)
    python3 -I build.py --apply                fetch the pages with the declared transport, then write

Every test is an explicit raise, so `python -O` checks the same things.
"""
import argparse, csv, hashlib, io, json, re, subprocess, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import check_evidence_binding as gate  # noqa: E402
import value_basis  # noqa: E402
from atlas import reserved_ids  # noqa: E402

DAY, WINDOW = "2026-12-14", "2024-12-14"  # read day; archive must fall within two years of it
LABEL = f"claude-code {HERE.name}"
HELD_OWNERS = {"ORG-001027", "ORG-001781"}
FAMILIES = {"openai", "anthropic"}
FIRST_ID = 483460  # EVD-483459 is assigned to another pending batch; allocate from here whatever the base maximum is
INPUTS = ("SPEC.csv", "READS.csv", "CANDIDATES.csv", "HELD.csv")
CAND_COLS = ["owner", "value", "url", "capture", "capture_date", "capture_sha256", "quote_offset", "quote", "live_offset", "live_text_sha256"]
CLAIM_COLS = ("table", "record_id", "field", "verdict", "evidence_id")
CONTACT = re.compile(r"[\w.%+-]+@[\w.-]+\.[A-Za-z]{2,}|(?:\+?1[ .-]?)?\(?\d{3}\)?[ .-]*\d{3}[ .-]*\d{4}\b|\b\d{1,6}\s+(?:(?:[\w.'-]+)\s+){1,6}(?:street|avenue|road|lane|drive|boulevard|court|place|terrace|way|st|ave|rd|ln|dr|blvd|ct)\b", re.I)


def require(ok, msg):
    if not ok:
        raise SystemExit(msg)


def git(*a):
    return subprocess.check_output(["git", "-C", str(ROOT), *a])


def base_ref():
    return git("merge-base", "HEAD", "origin/main").decode().strip()


def sha(b):
    return hashlib.sha256(b).hexdigest()


def key(r):
    return r["owner"], r["value"]


def read_csv(p):
    with open(p, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def encode(rows, header, ending="\n"):
    s = io.StringIO(newline="")
    w = csv.DictWriter(s, header, lineterminator=ending)
    w.writeheader()
    w.writerows(rows)
    return s.getvalue().encode()


def parse(blob):
    ending = "\r\n" if b"\r\n" in blob else "\n"
    rd = csv.DictReader(io.StringIO(blob.decode(), newline=""))
    rows = list(rd)
    require(encode(rows, rd.fieldnames, ending) == blob, "base CSV does not round-trip")
    return rd.fieldnames, rows, ending


def append_csv(base, path, rows):
    old = git("show", f"{base}:{path}")
    cols = parse(old)[0]
    s = io.StringIO(newline="")
    csv.DictWriter(s, cols, lineterminator="\r\n" if old.endswith(b"\r\n") else "\n").writerows(rows)
    return old + s.getvalue().encode()


def shards(base, pattern):
    return [p for p in git("ls-tree", "--name-only", base, "data/").decode().split() if re.fullmatch(pattern, p)]


def load_inputs():
    return {n[:-4]: read_csv(HERE / n) for n in INPUTS}


def input_files():
    return "".join(f"{sha((HERE / n).read_bytes())}  {(HERE / n).relative_to(ROOT)}\n" for n in INPUTS)


def vocabulary():
    s = (ROOT / "docs/SCHEMA.md").read_text()
    return set(re.findall(r"`([a-z0-9_]+)`", s.split("### 3.3 Markets")[1].split("### 3.4 Certifications")[0]))


def saved_sources(d, cands):
    out = {}
    for o in sorted({c["owner"] for c in cands}):
        c = next(c for c in cands if c["owner"] == o)
        pair = []
        for kind, url in (("capture", c["capture"]), ("live", c["url"])):
            f = Path(d) / f"{o}-{kind}.bin"
            if not f.is_file():
                pair.append(None)
                continue
            rec = json.loads(f.with_suffix(".json").read_text())
            require(rec.get("url") == url and rec.get("sha256") == sha(f.read_bytes()), f"{o}: {kind} receipt differs from its bytes")
            pair.append(f.read_bytes())
        out[o] = tuple(pair)
    return out


def fresh_sources(cands):
    out = {}
    for o in sorted({c["owner"] for c in cands}):
        c = next(c for c in cands if c["owner"] == o)
        try:
            arch = gate.fetch_url(c["capture"])
            live = gate.fetch_url(c["url"]) if c["live_offset"] else None
        except Exception as e:
            raise SystemExit(f"{o}: fetch failed: {str(e)[:80]}")
        out[o] = (arch, live)
    return out


def verify_candidate(c, website, arch, live, strict_live):
    o, v = key(c)
    require(v in vocabulary(), f"{o}: {v} is outside MARKETS")
    require(website and gate.own_domain(gate.host_path(c["url"], preserve_path=True), gate.host_path(website, preserve_path=True)),
            f"{o}: page is outside the owner's domain")
    m = gate.ARCHIVE_RE.fullmatch(c["capture"])
    require(m and m[2] and gate.same_page(m[3], c["url"]), f"{o}: archive must be a pinned id_ capture of the cited page")
    day = f"{m[1][:4]}-{m[1][4:6]}-{m[1][6:8]}"
    require(day == c["capture_date"] and WINDOW <= day <= DAY, f"{o}: capture date is outside the two-year window")
    require(arch is not None and sha(arch) == c["capture_sha256"], f"{o}: archive bytes missing or differ from the pinned sha256")
    q, text = c["quote"], gate.capture_text(arch)
    require(len(q) >= 20 and not CONTACT.search(q) and "█" not in q, f"{o}: quote is short or carries contact data")
    require(text.count(q) == 1 and text.startswith(q, int(c["quote_offset"])), f"{o}: archive quote is not once at its offset")
    if c["live_offset"]:
        require(live is not None, f"{o}: live page missing")
        lt = gate.capture_text(live)
        require(lt.count(q) == 1, f"{o}: live quote is not once")
        if strict_live:
            require(lt.find(q) == int(c["live_offset"]) and sha(lt.encode()) == c["live_text_sha256"], f"{o}: live text differs from the 2026-12-14 reading")
    else:
        require(live is None, f"{o}: live bytes given for an archive-only owner")


def prior_withdrawal(base, o, v):
    for p in git("ls-tree", "-r", "--name-only", base, "tasks/").decode().split("\n"):
        if re.search(r"(HELD|REMOVALS|NEGATIVES|WITHDRAW)[^/]*\.csv$", p, re.I):
            for line in git("show", f"{base}:{p}").decode("utf-8", "replace").splitlines():
                if o in line and v in line:
                    raise SystemExit(f"{o}: {v} has a prior hold or withdrawal in {p}")


def plan(base, inp, srcs, strict_live):
    spec, cands, reads, held = inp["SPEC"], inp["CANDIDATES"], inp["READS"], inp["HELD"]
    ks = [key(c) for c in cands]
    require(len(ks) == 9 == len(set(ks)) == len(spec) and {key(r) for r in spec} == set(ks), "SPEC must match the nine unique pairs")
    owners = {o for o, _ in ks}
    require(len(owners) == 5 and {r["owner"] for r in held} == HELD_OWNERS and not owners & HELD_OWNERS, "holds must be exactly Astro and Paramont, outside the pairs")
    orgs = {}
    for p in shards(base, r"data/organizations_[A-Z]+\.csv"):
        for r in parse(git("show", f"{base}:{p}"))[1]:
            if r["org_id"] in owners:
                orgs[r["org_id"]] = (p, r)
    require(set(orgs) == owners, "owner missing from the organization shards")
    site_markets = {}
    for p in shards(base, r"data/sites_[A-Z]+\.csv"):
        for r in parse(git("show", f"{base}:{p}"))[1]:
            if r["org_id"] in owners:
                site_markets.setdefault(r["org_id"], set()).update(t for t in r["markets_served"].split(";") if t)
    by = {}
    for r in reads:
        by.setdefault(key(r), []).append(r)
    ev_paths = shards(base, r"data/evidence_[A-Za-z_]+\.csv")
    used = {r["evidence_id"] for p in ev_paths for r in parse(git("show", f"{base}:{p}"))[1]}
    used |= {r["evidence_id"] for r in parse(git("show", f"{base}:data/archive_links.csv"))[1]} | reserved_ids(ROOT / "tasks")["EVD"]
    first = max(max(int(i.split("-")[1]) for i in used) + 1, FIRST_ID)
    new, evidence, proofs, links, claims, basis = {}, [], [], [], [], []
    for n, c in enumerate(sorted(cands, key=key)):
        o, v = key(c)
        path, org = orgs[o]
        existing = [t for t in org["markets_served"].split(";") if t]
        require(existing == sorted(existing) and v not in existing, f"{o}: {v} is already held or the cell is unsorted")
        require(v not in site_markets.get(o, set()), f"{o}: {v} is already held on a site")
        prior_withdrawal(base, o, v)
        verify_candidate(c, org["website"], srcs[o][0], srcs[o][1], strict_live)
        rs = by.get((o, v), [])
        require(len(rs) == 2 and {gate.family_of_text(r["reader_family"]) for r in rs} == FAMILIES, f"{o}: {v} needs both readers (openai and anthropic)")
        for r in rs:
            require((r["verdict"], r["reader_date"], r["quote"]) == ("VERIFIED", DAY, c["quote"]), f"{o}: {v} reading is not VERIFIED on the candidate quote")
        reader = next(r for r in rs if gate.family_of_text(r["reader_family"]) == "openai")
        eid = f"EVD-{first + n:06d}"
        ev = dict(evidence_id=eid, record_table="organizations", record_id=o, claim_type="scope",
                  claim_detail=f"Markets served: {v} (Wayback capture); quote: {c['quote']}", source_class="own_site", source_ref=c["url"],
                  observed_date=DAY, tier_effect=f"supports_{org['verification_tier']}", created_by=LABEL, notes="", address_role="")
        evidence.append(ev)
        links.append(dict(evidence_id=eid, archive_ref=re.sub(r"(\d{14})id_/", r"\1/", c["capture"]), captured_at=c["capture_date"], created_by=LABEL))
        proofs.append(dict(evidence_id=eid, record_id=o, claim_sha256=gate.claim_sha256(ev), capture=c["capture"], capture_date=c["capture_date"],
                           capture_sha256=c["capture_sha256"], quote_offset=c["quote_offset"], verdict="VERIFIED",
                           reader_family=reader["reader_family"], reader_date=reader["reader_date"]))
        claims.append(dict(zip(CLAIM_COLS, ("organizations", o, "markets_served", "corrected", eid))))
        basis.append(dict(zip(value_basis.COLS, ("organizations", o, "markets_served", v, "stated", eid, DAY))))
        new.setdefault(path, {}).setdefault(o, []).append(v)
    data = {}
    for path, adds in new.items():
        header, rows, ending = parse(git("show", f"{base}:{path}"))
        for r in rows:
            if r["org_id"] in adds:
                r["markets_served"] = ";".join(sorted({t for t in r["markets_served"].split(";") if t} | set(adds[r["org_id"]])))
        data[path] = encode(rows, header, ending)
    evp = "data/evidence_organizations_OH.csv"
    require(evp in ev_paths and set(new) == {"data/organizations_OH.csv"}, "all five owners must be Ohio rows")
    data[evp] = append_csv(base, evp, evidence)
    data["data/archive_links.csv"] = append_csv(base, "data/archive_links.csv", links)
    packet = {"BINDING_PROOF.csv": encode(proofs, gate.PROOF_COLS), "CLAIMS_CHECKED.csv": encode(claims, CLAIM_COLS), "INPUTS.sha256": input_files().encode()}
    return data, packet, evidence, proofs, links, basis


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true", required=True)
    ap.add_argument("--saved", type=Path)
    a = ap.parse_args()
    inp, base = load_inputs(), base_ref()
    srcs = saved_sources(a.saved, inp["CANDIDATES"]) if a.saved else fresh_sources(inp["CANDIDATES"])
    data, packet, *_ = plan(base, inp, srcs, bool(a.saved))
    for p, b in data.items():
        (ROOT / p).write_bytes(b)
    for n, b in packet.items():
        (HERE / n).write_bytes(b)
    subprocess.check_call([sys.executable, str(ROOT / "scripts/value_basis.py")], cwd=ROOT)
    print(f"Applied 9 pairs on 5 owners; new evidence {packet['BINDING_PROOF.csv'].count(b'EVD-')} rows")


if __name__ == "__main__":
    main()
