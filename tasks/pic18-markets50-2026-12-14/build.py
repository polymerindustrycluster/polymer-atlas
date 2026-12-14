#!/usr/bin/env python3
"""Ten own-site market values on five PIC-18 organizations, from pinned Wayback bytes and one live page (Polycase).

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
LIVE_OWNERS = {"ORG-000322"}  # Polycase: the only owner with a live replay; the packet relies on dated archives alone for the other four and includes no live receipts for them
# One exact sha256 per retrieval receipt file (six of them), each pinned on its own: a change to any one fails by name
RECEIPT_PINS = {
    "ORG-000037-capture.json": "2637636977921c76c6694d93d0fc3ea6c7b0ab7d4d4e71c8d3d4c5fe210da7fb",
    "ORG-000322-capture.json": "3551ffc8a134cf3a4a6f2219458edf25f8f0bdeddba44536c65cb466112c9c34",
    "ORG-000322-live.json": "828dee3fb27282516835d073c26b7f0c4ac16e5e3100c67b70debb9e57be967c",
    "ORG-001563-capture.json": "59b76d1c63552ce6c991f2421b81ec6f0cbbdf9951115c74cd431dcb74304e75",
    "ORG-001640-capture.json": "d9110cdbd6738958e0cfcfd5fb00d94f606ffa6c12ef81788cb61a78e1592a0d",
    "ORG-002131-capture.json": "0d7eed81b1beb8cbbf2b0df17ff82754d5e8fc5354d503605f1deea95ba3ef12",
}
BASE = "5489f1831041f80e779328c322abeddd095c0156"  # the only base this packet rebuilds from
BASELINE = "scripts/validate_debt_baseline.json"
BASELINE_ID = "ORG-001640"  # M-Line: its first supports_A evidence ends its V-65 debt (SCHEMA §4.13), so the one baseline line goes
PACKET_FILES = {"README.md", "AUDIT.md", "SPEC.csv", "READS.csv", "CANDIDATES.csv", "BINDING_PROOF.csv", "CLAIMS_CHECKED.csv", "INPUTS.sha256", "build.py", "check.py"}
FAMILIES = {"openai", "anthropic"}
FIRST_ID = 483474  # the base maximum is EVD-483473; allocate from here, or above the base maximum if that is higher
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


def saved_sources(d, cands):
    d = Path(d)
    want = {n for p in RECEIPT_PINS for n in (p, p[:-5] + ".bin")}
    have = {p.name for p in d.glob("ORG-*")}
    require(have == want, f"receipt files differ: missing {sorted(want - have)}, unexpected {sorted(have - want)}")
    out = {}
    for o in sorted({c["owner"] for c in cands}):
        c = next(c for c in cands if c["owner"] == o)
        pair = []
        for kind, url in (("capture", c["capture"]), ("live", c["url"])):
            if kind == "live" and o not in LIVE_OWNERS:
                pair.append(None)
                continue
            raw = (d / f"{o}-{kind}.json").read_bytes()
            rec = json.loads(raw, object_pairs_hook=no_repeats)
            require(isinstance(rec, dict), f"{o}: {kind} receipt is not an object")
            require(set(rec) == {"url", "observed", "sha256"} | ({"main"} if kind == "live" else set()), f"{o}: {kind} receipt fields are inconsistent")
            require(rec["url"] == url, f"{o}: {kind} receipt url differs")
            require(observed_today(rec["observed"]), f"{o}: {kind} receipt was not observed on {DAY} UTC")
            f = d / f"{o}-{kind}.bin"
            require(rec["sha256"] == sha(f.read_bytes()), f"{o}: {kind} bytes differ from their receipt")
            require(kind == "capture" or rec["main"] == sha(gate.capture_text(f.read_bytes()).encode()), f"{o}: live main-text hash differs from its receipt")
            require(sha(raw) == RECEIPT_PINS[f"{o}-{kind}.json"], f"{o}: {kind} receipt differs from its pinned sha256")
            pair.append(f.read_bytes())
        out[o] = tuple(pair)
    return out


def fresh_sources(cands):
    out = {}
    for o in sorted({c["owner"] for c in cands}):
        c = next(c for c in cands if c["owner"] == o)
        try:
            arch = gate.fetch_url(c["capture"])
            live = gate.fetch_url(c["url"]) if o in LIVE_OWNERS else None
        except Exception as e:
            raise SystemExit(f"{o}: fetch failed: {str(e)[:80]}")
        out[o] = (arch, live)
    return out


def expected_baseline(base):
    """The pinned base baseline minus the one V-65 line for BASELINE_ID, and nothing else."""
    old = base_blob(base, BASELINE)
    lines = old.split(b"\n")
    gone = [i for i, l in enumerate(lines) if l.strip().rstrip(b",") == f'"{BASELINE_ID}"'.encode()]
    require(len(gone) == 1 and BASELINE_ID in json.loads(old)["rules"]["V-65"], f"the base baseline must list {BASELINE_ID} once, under V-65")
    return b"\n".join(lines[:gone[0]] + lines[gone[0] + 1:])


def check_baseline(base, blob):
    require(blob == expected_baseline(base), f"baseline differs from the pinned base minus the {BASELINE_ID} V-65 line")
    require(BASELINE_ID not in json.loads(blob)["rules"]["V-65"], f"{BASELINE_ID} is still in the V-65 baseline")


def packet_names():
    """Files in this folder that git tracks or would add (ignored files such as __pycache__ do not count)."""
    rel = str(HERE.relative_to(ROOT))
    return sorted(p[len(rel) + 1:] for p in git("ls-files", "-co", "--exclude-standard", "--", rel).decode().split("\n") if p)


def check_packet(names):
    require(sorted(names) == sorted(PACKET_FILES), f"packet folder differs from its ten files: {sorted(set(names) ^ PACKET_FILES)}")


class Body(gate._Text):
    # a heading alone cannot supply a market quote
    SKIP = gate._Text.SKIP | {"h1", "h2", "h3", "h4", "h5", "h6"}
    SKIP_ROLES = gate._Text.SKIP_ROLES | {"heading"}

    def handle_starttag(self, tag, attrs):
        # role is a case-blind token list: "heading ", "heading\t" and "presentation heading" all name a heading
        def role(v):
            tokens = (v or "").lower().split()
            return next((t for t in tokens if t in self.SKIP_ROLES), " ".join(tokens))
        super().handle_starttag(tag, [(k, role(v) if k == "role" else v) for k, v in attrs])


def in_body(raw, quote, cls=None):
    body = (cls or Body)()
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
        require(live is None and not c["live_text_sha256"], f"{o}: live bytes or a live hash given for an archive-only owner")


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
    require(len(ks) == 10 == len(set(ks)) == len(spec) and {key(r) for r in spec} == set(ks), "SPEC must match the ten unique pairs")
    owners = {o for o, _ in ks}
    require(len(owners) == 5, "the pairs must cover five owners")
    optional = {"live_offset", "live_text_sha256"}
    require(all(v.strip() for r in cands for k, v in r.items() if k not in optional) and all(v.strip() for r in reads for v in r.values()),
            "a candidate or reading has a blank cell")
    require({c["owner"] for c in cands if c["live_offset"]} == LIVE_OWNERS == owners & LIVE_OWNERS and all(bool(c["live_offset"]) == bool(c["live_text_sha256"]) for c in cands)
            and all(bool(c["live_offset"]) == (c["owner"] in LIVE_OWNERS) for c in cands), "exactly Polycase (ORG-000322) has a live replay")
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
        require(not existing, f"{o}: holds markets already; this packet is first coverage only")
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
    require(evp in ev_paths and set(new) == {"data/organizations_OH.csv"}, "all five owners must be Ohio rows")
    data[evp] = append_csv(base, evp, evidence)
    data["data/archive_links.csv"] = append_csv(base, "data/archive_links.csv", links)
    packet = {"BINDING_PROOF.csv": encode(proofs, gate.PROOF_COLS), "CLAIMS_CHECKED.csv": encode(claims, CLAIM_COLS), "INPUTS.sha256": input_files().encode()}
    return data, packet, evidence, proofs, links, basis
