#!/usr/bin/env python3
"""Fourteen own-site market values on seven PIC-18 organizations, from pinned Wayback bytes and the live pages.

A read-only library for check.py: plan() rebuilds every changed file from the pinned base and writes nothing. The data was
written once from this plan; this file has no writer, so a later checkout cannot be overwritten by rerunning it.
Every test is an explicit raise, so `python -O` checks the same things.
"""
import csv, hashlib, io, json, re, subprocess, sys
from datetime import datetime, timedelta
from functools import lru_cache
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import check_evidence_binding as gate  # noqa: E402
import value_basis  # noqa: E402
from atlas import reserved_ids  # noqa: E402

DAY, WINDOW = "2026-12-14", "2024-12-14"  # read day; archive must fall within two years of it
LABEL = f"claude-code {HERE.name}"
ARCHIVE_ONLY = "ORG-000142"
NORDSON_ERROR = "capture returned HTTP 403"
MANIFEST_SHA256 = "2527035f45cd33e294ed70aa3163da3b3338a398b8b964a301e43db9f4564be6"  # one hash over the 14 retrieval receipts of 2026-12-14
BASE = "a76dc3ea7150948b942014495392bee0e3e1ed13"  # the only base this packet rebuilds from
FAMILIES = {"openai", "anthropic"}
FIRST_ID = 483460  # EVD-483459 is assigned to another pending batch; allocate from here whatever the base maximum is
INPUTS = ("SPEC.csv", "READS.csv", "CANDIDATES.csv")
READ_COLS = ["owner", "value", "quote", "verdict", "reader_family", "reader_date", "reading"]
HEADERS = {"SPEC.csv": ["owner", "value"], "READS.csv": READ_COLS, "CANDIDATES.csv": None}
CAND_COLS = ["owner", "value", "url", "capture", "capture_date", "capture_sha256", "quote_offset", "quote", "live_offset", "live_text_sha256"]
CLAIM_COLS = ("table", "record_id", "field", "verdict", "evidence_id")
CONTACT = re.compile(r"[\w.%+-]+@[\w.-]+\.[A-Za-z]{2,}|(?:\+?1[ .-]?)?\(?\d{3}\)?[ .-]*\d{3}[ .-]*\d{4}\b|\b\d{1,6}\s+(?:(?:[\w.'-]+)\s+){1,6}(?:street|avenue|road|lane|drive|boulevard|court|place|terrace|way|st|ave|rd|ln|dr|blvd|ct)\b", re.I)


def require(ok, msg):
    if not ok:
        raise SystemExit(msg)


def git(*a):
    return subprocess.check_output(["git", "-C", str(ROOT), *a])


def base_ref():
    require(subprocess.run(["git", "-C", str(ROOT), "merge-base", "--is-ancestor", BASE, "HEAD"]).returncode == 0, "HEAD does not descend from the pinned base")
    return BASE


@lru_cache(None)
def base_blob(base, path):
    return git("show", f"{base}:{path}")


def sha(b):
    return hashlib.sha256(b).hexdigest()


def key(r):
    return r["owner"], r["value"]


def read_csv(p, cols):
    with open(p, newline="", encoding="utf-8") as f:
        rd = csv.DictReader(f)
        require(rd.fieldnames == cols, f"{Path(p).name}: header is not {cols}")
        rows = list(rd)
    require(all(None not in r and None not in r.values() for r in rows), f"{Path(p).name}: a row has a missing or extra cell")
    return rows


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
    old = base_blob(base, path)
    cols = parse(old)[0]
    s = io.StringIO(newline="")
    csv.DictWriter(s, cols, lineterminator="\r\n" if old.endswith(b"\r\n") else "\n").writerows(rows)
    return old + s.getvalue().encode()


@lru_cache(None)
def shards(base, pattern):
    return tuple(p for p in git("ls-tree", "--name-only", base, "data/").decode().split() if re.fullmatch(pattern, p))


def load_inputs():
    return {n[:-4]: read_csv(HERE / n, HEADERS[n] or CAND_COLS) for n in INPUTS}


def input_files():
    return "".join(f"{sha((HERE / n).read_bytes())}  {(HERE / n).relative_to(ROOT)}\n" for n in INPUTS)


def vocabulary():
    s = (ROOT / "docs/SCHEMA.md").read_text()
    return set(re.findall(r"`([a-z0-9_]+)`", s.split("### 3.3 Markets")[1].split("### 3.4 Certifications")[0]))


def no_repeats(pairs):
    require(len({k for k, _ in pairs}) == len(pairs), "receipt has a repeated key")
    return dict(pairs)


def observed_today(text):
    try:
        t = datetime.fromisoformat(text)
    except (TypeError, ValueError):
        return False
    return t.tzinfo is not None and t.utcoffset() == timedelta(0) and t.date().isoformat() == DAY


def receipt_digest(records):
    """One hash over every receipt in a stable order: the pin for the 2026-12-14 retrieval record."""
    return sha(json.dumps(sorted(records), sort_keys=True, separators=(",", ":")).encode())


def saved_sources(d, cands):
    out, records = {}, []
    for o in sorted({c["owner"] for c in cands}):
        c = next(c for c in cands if c["owner"] == o)
        pair = []
        for kind, url in (("capture", c["capture"]), ("live", c["url"])):
            j = Path(d) / f"{o}-{kind}.json"
            require(j.is_file(), f"{o}: {kind} receipt missing")
            rec = json.loads(j.read_text(), object_pairs_hook=no_repeats)
            require(isinstance(rec, dict), f"{o}: {kind} receipt is not an object")
            records.append([j.name, rec])
            ok = {"url", "observed", "error"} if "error" in rec else {"url", "observed", "sha256"}
            require(set(rec) == ok and ("error" not in rec or (kind, o) == ("live", ARCHIVE_ONLY)),
                    f"{o}: {kind} receipt fields are inconsistent")
            require(rec["url"] == url, f"{o}: {kind} receipt url differs")
            require(observed_today(rec["observed"]), f"{o}: {kind} receipt was not observed on {DAY} UTC")
            f = Path(d) / f"{o}-{kind}.bin"
            if (kind, o) == ("live", ARCHIVE_ONLY):
                require(rec.get("error") == NORDSON_ERROR and not f.exists(), f"{o}: archive-only owner needs the {NORDSON_ERROR} live receipt and no live bytes")
                pair.append(None)
                continue
            require(f.is_file() and rec["sha256"] == sha(f.read_bytes()), f"{o}: {kind} bytes differ from their receipt")
            pair.append(f.read_bytes())
        out[o] = tuple(pair)
    require(len(records) == 14 and receipt_digest(records) == MANIFEST_SHA256, "receipt manifest pin differs")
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


class Body(gate._Text):
    # a heading alone cannot supply a market quote
    SKIP = gate._Text.SKIP | {"h1", "h2", "h3", "h4", "h5", "h6"}
    SKIP_ROLES = gate._Text.SKIP_ROLES | {"heading"}


def in_body(raw, quote):
    body = Body()
    body.feed(raw.decode("utf-8", "replace"))
    body.close()
    return quote in gate.norm_space(" ".join(body.main or body.parts))


def verify_candidate(c, website, arch, live):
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
    require(in_body(arch, q), f"{o}: archive quote is only in a heading")
    if c["live_offset"]:
        require(live is not None, f"{o}: live page missing")
        lt = gate.capture_text(live)
        require(lt.count(q) == 1, f"{o}: live quote is not once")
        require(lt.find(q) == int(c["live_offset"]) and sha(lt.encode()) == c["live_text_sha256"], f"{o}: live text differs from the 2026-12-14 reading")
        require(in_body(live, q), f"{o}: live quote is only in a heading")
    else:
        require(live is None and not c["live_text_sha256"], f"{o}: live bytes given for an archive-only owner")


@lru_cache(None)
def hold_files(base):
    return tuple((p, tuple(base_blob(base, p).decode("utf-8", "replace").splitlines()))
                 for p in git("ls-tree", "-r", "--name-only", base, "tasks/").decode().split("\n")
                 if re.search(r"(HELD|REMOVALS|NEGATIVES|WITHDRAW)[^/]*\.csv$", p, re.I))


@lru_cache(None)
def prior_withdrawal(base, o, v):
    for p, lines in hold_files(base):
        if any(o in line and v in line for line in lines):
            raise SystemExit(f"{o}: {v} has a prior hold or withdrawal in {p}")


def plan(base, inp, srcs):
    spec, cands, reads = inp["SPEC"], inp["CANDIDATES"], inp["READS"]
    ks = [key(c) for c in cands]
    require(len(ks) == 14 == len(set(ks)) == len(spec) and {key(r) for r in spec} == set(ks), "SPEC must match the fourteen unique pairs")
    owners = {o for o, _ in ks}
    require(len(owners) == 7, "the pairs must cover seven owners")
    optional = {"live_offset", "live_text_sha256"}
    require(all(v.strip() for r in cands for k, v in r.items() if k not in optional) and all(v.strip() for r in reads for v in r.values()),
            "a candidate or reading has a blank cell")
    require({c["owner"] for c in cands if not c["live_offset"]} == {"ORG-000142"} and all(bool(c["live_offset"]) == bool(c["live_text_sha256"]) for c in cands),
            "exactly Nordson (ORG-000142) is archive-only")
    require({key(r) for r in reads} == set(ks), "a reading has no pair, or a pair has no reading (orphan)")
    cite = {}
    for c in cands:
        tup = tuple(c[k] for k in ("url", "capture", "capture_date", "capture_sha256", "live_text_sha256"))
        require(cite.setdefault(c["owner"], tup) == tup, f"{c['owner']}: citations differ within the owner")
    orgs = {}
    for p in shards(base, r"data/organizations_[A-Z]+\.csv"):
        for r in parse(base_blob(base, p))[1]:
            if r["org_id"] in owners:
                orgs[r["org_id"]] = (p, r)
    require(set(orgs) == owners, "owner missing from the organization shards")
    site_markets = {}
    for p in shards(base, r"data/sites_[A-Z]+\.csv"):
        for r in parse(base_blob(base, p))[1]:
            if r["org_id"] in owners:
                site_markets.setdefault(r["org_id"], set()).update(t for t in r["markets_served"].split(";") if t)
    by = {}
    for r in reads:
        by.setdefault(key(r), []).append(r)
    ev_paths = shards(base, r"data/evidence_[A-Za-z_]+\.csv")
    used = {r["evidence_id"] for p in ev_paths for r in parse(base_blob(base, p))[1]}
    used |= {r["evidence_id"] for r in parse(base_blob(base, "data/archive_links.csv"))[1]} | reserved_ids(ROOT / "tasks")["EVD"]
    first = max(max(int(i.split("-")[1]) for i in used) + 1, FIRST_ID)
    new, evidence, proofs, links, claims, basis = {}, [], [], [], [], []
    for n, c in enumerate(sorted(cands, key=key)):
        o, v = key(c)
        path, org = orgs[o]
        existing = [t for t in org["markets_served"].split(";") if t]
        require(existing == sorted(existing) and v not in existing, f"{o}: {v} is already held or the cell is unsorted")
        require(v not in site_markets.get(o, set()), f"{o}: {v} is already held on a site")
        prior_withdrawal(base, o, v)
        verify_candidate(c, org["website"], srcs[o][0], srcs[o][1])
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
        header, rows, ending = parse(base_blob(base, path))
        for r in rows:
            if r["org_id"] in adds:
                r["markets_served"] = ";".join(sorted({t for t in r["markets_served"].split(";") if t} | set(adds[r["org_id"]])))
        data[path] = encode(rows, header, ending)
    evp = "data/evidence_organizations_OH.csv"
    require(evp in ev_paths and set(new) == {"data/organizations_OH.csv"}, "all seven owners must be Ohio rows")
    data[evp] = append_csv(base, evp, evidence)
    data["data/archive_links.csv"] = append_csv(base, "data/archive_links.csv", links)
    packet = {"BINDING_PROOF.csv": encode(proofs, gate.PROOF_COLS), "CLAIMS_CHECKED.csv": encode(claims, CLAIM_COLS), "INPUTS.sha256": input_files().encode()}
    return data, packet, evidence, proofs, links, basis
