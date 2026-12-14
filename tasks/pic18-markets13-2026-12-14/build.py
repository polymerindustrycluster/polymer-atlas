#!/usr/bin/env python3
"""Twelve own-site market values on five PIC-18 organizations, from pinned Wayback bytes (no live pages).

A read-only library for check.py: plan() rebuilds every changed file from the pinned base and writes nothing. The data was
written once from this plan; this file has no writer, so a later checkout cannot be overwritten by rerunning it.
Every test is an explicit raise (check.py proves there is no assert statement), so `python -O` checks the same things.
"""
import csv, hashlib, io, json, re, subprocess, sys
from html.parser import HTMLParser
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
# One exact sha256 per retrieval receipt file (five of them), each pinned on its own: a change to any one fails by name
RECEIPT_PINS = {
    "ORG-000358-capture.json": "773dc5212ef833207a83771a4d1edb2eb33deecd08e1909e04e898a7d2daac50",
    "ORG-000391-capture.json": "0d2e0cc5f6518837384a78bda0b34f422731d1c3d0bc2b4dd5a424678ca24aeb",
    "ORG-000505-capture.json": "5a2b0fba873364a43bdb36a2aacd589db7b8d8366f44583861802bffc37b84e0",
    "ORG-000515-capture.json": "aa9099ffd966bd78d668f234907af5fa33a67243b7e4f7327ae62efb49a77bf8",
    "ORG-001591-capture.json": "b280ede1469a5d350104475e31248cd6d17e91b1178753f518a6dc879dbf9c8f",
}
# Markets each owner's sites held at the base, exactly. Grafix, Poly Source and Winsell are first coverage at every level;
# JACO and Precision Foam hold site claims only, and none of the packet's values is among them.
SITE_HELD = {"ORG-000358": set(), "ORG-000391": {"appliances", "automotive_unspecified", "electronics_electrical"},
             "ORG-000505": set(), "ORG-000515": {"automotive_unspecified"}, "ORG-001591": set()}
BASE = "f42cb88ccf2956b90978df55ff65e925fde2dd63"  # the only base this packet rebuilds from
BASELINE = "scripts/validate_debt_baseline.json"
BASELINE_IDS = ("ORG-000505", "ORG-000515")  # Poly Source (tier A) and Precision Foam (tier B): the first supports_A / supports_B evidence ends each V-65 debt (SCHEMA §4.13), so exactly these two baseline lines go
PACKET_FILES = {"README.md", "AUDIT.md", "SPEC.csv", "READS.csv", "CANDIDATES.csv", "BINDING_PROOF.csv", "CLAIMS_CHECKED.csv", "INPUTS.sha256", "build.py", "check.py"}
FAMILIES = {"openai", "anthropic"}
# EVD-483494 (ORG-000515 furniture_office) was built, then retired after review: "Furniture/Furnishings" does not say office. Never reused; the other twelve keep their ids.
RETIRED = {"EVD-483494"}
ISSUED = [f"EVD-{n}" for n in (483484, 483485, 483486, 483487, 483488, 483489, 483490, 483491, 483492, 483493, 483495, 483496)]
NEEDS_WORD = {"furniture_office": "office"}  # a bare "furniture" or "furnishings" never supports furniture (office) (tasks/pic18-market-scale-1-2026-11-18/README.md, -2)
FIRST_ID = 483484  # the base maximum is EVD-483483; allocate from here, or above the base maximum if that is higher
INPUTS = ("SPEC.csv", "READS.csv", "CANDIDATES.csv")
READ_COLS = ["owner", "value", "quote", "verdict", "reader_family", "reader_date", "reading"]
HEADERS = {"SPEC.csv": ["owner", "value"], "READS.csv": READ_COLS, "CANDIDATES.csv": None}
CAND_COLS = ["owner", "value", "url", "capture", "capture_date", "capture_sha256", "quote_offset", "quote"]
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
        raw = (d / f"{o}-capture.json").read_bytes()
        rec = json.loads(raw, object_pairs_hook=no_repeats)
        require(isinstance(rec, dict), f"{o}: capture receipt is not an object")
        require(set(rec) == {"url", "observed", "sha256"}, f"{o}: capture receipt fields are inconsistent")
        require(rec["url"] == c["capture"], f"{o}: capture receipt url differs")
        require(observed_today(rec["observed"]), f"{o}: capture receipt was not observed on {DAY} UTC")
        body = (d / f"{o}-capture.bin").read_bytes()
        require(rec["sha256"] == sha(body), f"{o}: capture bytes differ from their receipt")
        require(sha(raw) == RECEIPT_PINS[f"{o}-capture.json"], f"{o}: capture receipt differs from its pinned sha256")
        out[o] = body
    return out


def fresh_sources(cands):
    out = {}
    for o in sorted({c["owner"] for c in cands}):
        c = next(c for c in cands if c["owner"] == o)
        try:
            out[o] = gate.fetch_url(c["capture"])
        except Exception as e:
            raise SystemExit(f"{o}: fetch failed: {str(e)[:80]}")
    return out


def expected_baseline(base):
    """The pinned base baseline minus the V-65 lines for BASELINE_IDS, and nothing else."""
    old = base_blob(base, BASELINE)
    lines = old.split(b"\n")
    gone = [i for i, l in enumerate(lines) if l.strip().rstrip(b",") in {f'"{b}"'.encode() for b in BASELINE_IDS}]
    v65 = json.loads(old)["rules"]["V-65"]
    require(len(gone) == len(BASELINE_IDS) and all(v65.count(b) == 1 for b in BASELINE_IDS), f"the base baseline must list {BASELINE_IDS} once each, under V-65")
    return b"\n".join(l for i, l in enumerate(lines) if i not in gone)


def check_baseline(base, blob):
    require(blob == expected_baseline(base), f"baseline differs from the pinned base minus the {BASELINE_IDS} V-65 lines")
    require(not set(BASELINE_IDS) & set(json.loads(blob)["rules"]["V-65"]), "a retired id is still in the V-65 baseline")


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


class Cells(HTMLParser):
    """Table rows as lists of cell texts; a row opens at each <tr>, a cell at each <td>/<th>."""
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.rows, self.on = [], False

    def handle_starttag(self, tag, attrs):
        if tag == "tr":
            self.rows.append([])
        elif tag in ("td", "th") and self.rows:
            self.rows[-1].append("")
            self.on = True

    def handle_endtag(self, tag):
        self.on = self.on and tag not in ("td", "th")

    def handle_data(self, data):
        if self.on and self.rows[-1]:
            self.rows[-1][-1] += " " + data


def column_under(raw, header):
    """Normalized text of the cell under the table header that starts with `header`, or None when the table has none."""
    t = Cells()
    t.feed(raw.decode("utf-8", "replace"))
    t.close()
    for n, row in enumerate(t.rows[:-1]):
        for k, cell in enumerate(row):
            if gate.norm_space(cell).startswith(header) and k < len(t.rows[n + 1]):
                return gate.norm_space(t.rows[n + 1][k])
    return None


def cue(o, text, off, q, arch):
    """Scope controls that read the page around a quote, so a neighbouring column or case cannot stand in for it."""
    if o == "ORG-000515":  # the industries column only, not the applications column beside it
        require(column_under(arch, "Industries") == q, f"{o}: quote is not the industries column of the table")
    if o == "ORG-000505":  # the film maker is the case's customer; the food processor in the next case is a supplier
        case = text[off + len(q):].split("Problem:")[0]
        require("The customer was" in case and "supplier" not in case, f"{o}: quote is not a customer case")
    if o == "ORG-001591":  # a customer's own words on the homepage
        require("Our Customers Say" in text[max(0, off - 80):off], f"{o}: quote is not under the customers' wording")


def verify_candidate(c, website, arch):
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
    require(NEEDS_WORD.get(v, "") in q.lower(), f"{o}: {v} needs the word '{NEEDS_WORD.get(v)}' in the quote")
    cue(o, text, int(c["quote_offset"]), q, arch)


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
    require(len(ks) == 12 == len(set(ks)) == len(spec) and {key(r) for r in spec} == set(ks), "SPEC must match the twelve unique pairs")
    owners = {o for o, _ in ks}
    require(owners == set(SITE_HELD), "the pairs must cover the five planned owners")
    require(all(v.strip() for r in cands for v in r.values()) and all(v.strip() for r in reads for v in r.values()),
            "a candidate or reading has a blank cell")
    require({key(r) for r in reads} == set(ks), "a reading has no pair, or a pair has no reading (orphan)")
    cite = {}
    for c in cands:
        tup = tuple(c[k] for k in ("url", "capture", "capture_date", "capture_sha256"))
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
    require(all(site_markets.get(o, set()) == SITE_HELD[o] for o in owners), "an owner's site markets differ from the first-coverage plan")
    by = {}
    for r in reads:
        by.setdefault(key(r), []).append(r)
    ev_paths = shards(base, r"data/evidence_[A-Za-z_]+\.csv")
    used = {r["evidence_id"] for p in ev_paths for r in parse(base_blob(base, p))[1]}
    used |= {r["evidence_id"] for r in parse(base_blob(base, "data/archive_links.csv"))[1]} | reserved_ids(ROOT / "tasks")["EVD"]
    first = max(max(int(i.split("-")[1]) for i in used) + 1, FIRST_ID)
    new, evidence, proofs, links, claims, basis = {}, [], [], [], [], []
    ids, k = [], first
    while len(ids) < len(cands):  # skip retired ids; every other row keeps its number
        if f"EVD-{k:06d}" not in RETIRED:
            ids.append(f"EVD-{k:06d}")
        k += 1
    require(ids == ISSUED, "evidence ids differ from the issued list (a retired id was reused or a row renumbered)")
    for n, c in enumerate(sorted(cands, key=key)):
        o, v = key(c)
        path, org = orgs[o]
        existing = [t for t in org["markets_served"].split(";") if t]
        require(not existing, f"{o}: holds markets already; this packet is first coverage only")
        require(v not in site_markets.get(o, set()), f"{o}: {v} is already held on a site")
        prior_withdrawal(base, o, v)
        verify_candidate(c, org["website"], srcs[o])
        rs = by.get((o, v), [])
        require(len(rs) == 2 and {gate.family_of_text(r["reader_family"]) for r in rs} == FAMILIES, f"{o}: {v} needs both readers (openai and anthropic)")
        for r in rs:
            require((r["verdict"], r["reader_date"], r["quote"]) == ("VERIFIED", DAY, c["quote"]), f"{o}: {v} reading is not VERIFIED on the candidate quote")
        reader = next(r for r in rs if gate.family_of_text(r["reader_family"]) == "openai")
        eid = ids[n]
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
