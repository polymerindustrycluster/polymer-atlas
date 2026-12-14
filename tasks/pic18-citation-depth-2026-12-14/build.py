#!/usr/bin/env python3
"""Seventeen own-site company values (8 markets, 8 materials, 1 process) on fifteen PIC-18 organizations, from pinned Wayback bytes and same-day live pages.

A read-only library for check.py: plan() rebuilds every changed file from the pinned base and writes nothing. The data was
written once from this plan; this file has no writer, so a later checkout cannot be overwritten by rerunning it.
Every test is an explicit raise (check.py proves there is no assert statement), so `python -O` checks the same things.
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
RECEIPT_PINS = {  # one exact sha256 per retrieval receipt file (32: a capture and a live receipt for each of 16 pages), each pinned on its own
    "ORG-000074-b7e5189bbdf8-capture.json": "18828d2a67ba7e5bba2402fcf525ce24a6c199bf5f2d358d2e8c2b991f6ed865",
    "ORG-000074-b7e5189bbdf8-live.json": "08822d1e5c20ae602b7bd666e248e8515a314dcc83b1d8e879a0a7c41d59cb45",
    "ORG-000156-209e3edf44d8-capture.json": "32abd67cab9faa61ef7e65a4b830eab5699508c9b74850c4b10a7d81bc7cdb06",
    "ORG-000156-209e3edf44d8-live.json": "c71089fee011a182732ca0d36170a86646347339b54ef201e2b517614c88a951",
    "ORG-000189-d7ff9e560542-capture.json": "9a9baad5859c65e2974d0bd4934cce3400e67a3fa8c811e6104c17237583cc2c",
    "ORG-000189-d7ff9e560542-live.json": "5f3f397613f6442c3281523619f84d5eb706c76fb06d65ec58c98d5761163047",
    "ORG-000240-52fc644567a8-capture.json": "9c214d42a798034ef64008d6c66bd6786a3161897965c388bae9fb6804c1e271",
    "ORG-000240-52fc644567a8-live.json": "1eb5fa5d9b3bdad18098e8ba0f6739fd770aa0bc7386f2d65612e8c383536d9b",
    "ORG-000274-46183e6ab0b3-capture.json": "c2c5f802e872f2d7dea1ab308ea195f588bcd74fcb04e697c9a8a0d6f6656f8b",
    "ORG-000274-46183e6ab0b3-live.json": "0115c32919bacbba6ece387f82dccac3e49c7bff1be446f2d2a722cebab9de40",
    "ORG-000274-9f055c89a704-capture.json": "4002c7f5288aac6bb6841c3a65c87e59f66f38dbdd3dbe7abed7be9fb40fa8dc",
    "ORG-000274-9f055c89a704-live.json": "f4eb532d7c0d9a410fe7fd16bc4954c51bf3395f6c159e96b8985cf81417f5d4",
    "ORG-000289-fbdbc0a9f02e-capture.json": "a9111721a18ad0d284845ce8fccdd4c2471937c5f058a24c93ac56eccd5a070f",
    "ORG-000289-fbdbc0a9f02e-live.json": "4fd82d3ce68ce159bb3587d964f3af39cffd201c7edb948bd98874a89e7fa4c0",
    "ORG-000312-0584ab6a61c3-capture.json": "049b9d32668ebc54da8a180b7c455b177e18e292144c93866b50b37c9481d394",
    "ORG-000312-0584ab6a61c3-live.json": "8995b91094fb915c4be9f7c83ec7a4a4a409d059014216f9cfd27bd089bb7ce9",
    "ORG-000458-2b7d1129584c-capture.json": "1be1b8a3d1a331e9db71108ce829c37078428608d073381bae90191a162119a0",
    "ORG-000458-2b7d1129584c-live.json": "e6bf929b45e9b7351940db89ed8fe255bd13ae3365e4818cb9f2c4ee5c882de8",
    "ORG-000525-f62c25f8b839-capture.json": "323239ae4683ff9b07b466af2528e03a115a7b4b669a4c27c0e11a2062bebb60",
    "ORG-000525-f62c25f8b839-live.json": "56256026d04a3fae3717f864954275b6ce7dc036066e5ce8988396c2bce1485c",
    "ORG-000586-be8c7ad50889-capture.json": "9ff4f964f5bc0178ac4245f50ebab198d841f97719a9b4716a380b07f18c993c",
    "ORG-000586-be8c7ad50889-live.json": "035c15c6e3848439582ff3b142dc4128c79d7884188f1909ead61dda78cc2ed9",
    "ORG-000751-85a4f4d8aee4-capture.json": "66fafc035d9d839cf9d6281d579b9bfbd7f034d1192c3916589cc2616013bea4",
    "ORG-000751-85a4f4d8aee4-live.json": "3b203907a27dd53e13ce9b9560b61b952ec92940db9ff7df1e0a84acc3b75101",
    "ORG-000909-8aeec3048ecf-capture.json": "b6aa97ca6b036bee79b306621939acc4ddd3d1300fcf5f3240d89e610f5f1ec4",
    "ORG-000909-8aeec3048ecf-live.json": "264352519be60d3ca5a9e41214e250f1bb58475c65936d05800a9686ebc74fdf",
    "ORG-001667-0fe986fe99c6-capture.json": "77c1388d57de1ba457da079a0effb6083797c87d20c0a4e8a886e2bf73efc583",
    "ORG-001667-0fe986fe99c6-live.json": "feddebaea5f5deaeff0bc27f442fc9002f457db08dad5323c3afccb481d43ec7",
    "ORG-002014-7b56c4edaaa2-capture.json": "b9afaebfdcbed81c1bf311702c3d380890046e073bf2b815828db275226ba99d",
    "ORG-002014-7b56c4edaaa2-live.json": "e97fa9baf5982dc5c6d7441880250f51a6551838b7f645718cca53b305d69904",
    "ORG-002174-11bf895d2084-capture.json": "1a1282b649b45ba4e812e832e480ce1be0eb353741a552cbaff8d6dab6b0e22b",
    "ORG-002174-11bf895d2084-live.json": "e2783cf82125c0a29b2d422f457d7c50dfe386cb4cb9ab375891ff6e7bf931ee",
}
BASE = "cfb8de66ac4c56e5191ae4e13bb27bfbbba43fe4"  # the only base this packet rebuilds from (#681)
BASELINE = "scripts/validate_debt_baseline.json"
BASELINE_IDS = ("ORG-000240",)  # Baker Plastics (tier A): its first supports_A evidence ends its V-65 debt (SCHEMA §4.13); the validator reports the entry stale until the line goes
PACKET_FILES = {"README.md", "AUDIT.md", "SPEC.csv", "READS.csv", "CANDIDATES.csv", "BINDING_PROOF.csv", "CLAIMS_CHECKED.csv", "INPUTS.sha256", "build.py", "check.py"}
FAMILIES = {"openai", "anthropic"}
FIRST_ID = 483497  # the base maximum is EVD-483496 (EVD-483494 is retired and never reused); allocate above the base maximum and every reserved id
INPUTS = ("SPEC.csv", "READS.csv", "CANDIDATES.csv")
READ_COLS = ["owner", "field", "value", "quote", "verdict", "reader_family", "reader_date", "reading"]
CAND_COLS = ["owner", "field", "value", "stem", "url", "capture", "capture_date", "capture_sha256", "quote_offset", "quote", "live_url", "live_offset", "live_text_sha256"]
HEADERS = {"SPEC.csv": ["owner", "field", "value"], "READS.csv": READ_COLS, "CANDIDATES.csv": CAND_COLS}
CLAIM_COLS = ("table", "record_id", "field", "verdict", "evidence_id")
LABELS = {"markets_served": "Markets served", "materials": "Materials", "processes": "Processes"}
SECTIONS = {"processes": ("### 3.1 Processes", "### 3.2 Materials"), "materials": ("### 3.2 Materials", "### 3.3 Markets"), "markets_served": ("### 3.3 Markets", "### 3.4 Certifications")}
BASIS_FIELDS = ("markets_served", "processes")  # SCHEMA §4.24 generates basis for these two; materials adds no basis row
# A quote must carry one of these words for its value; a value with no entry cannot be added, so no tag can be swapped in.
NEEDS_WORD = {"acrylic_pmma": ("acrylic",), "coatings": ("coating",), "thermosets": ("thermoset",), "composites_frp": ("frp",), "pvc": ("pvc",),
              "thermoplastics": ("thermoplastic",), "extrusion_profile": ("profile",), "agriculture": ("agricultur",), "food_processing_foodservice": ("food processing", "food service", "foodservice", "institutional food"),
              "medical_healthcare_general": ("healthcare", "medical"), "appliances": ("appliances",), "cosmetics_personal_care": ("personal care",),
              "automotive_unspecified": ("automotive",), "energy_oil_gas": ("oil and gas",)}
# Per-claim scope cues on the page text: the heading line just before the list, the list's last item, or the company or product named first.
CUES = {("ORG-000751", "food_processing_foodservice"): [("before", "Industries Served"), ("has", "Institutional Food Industry")],
        ("ORG-000189", "medical_healthcare_general"): [("before", "Industries we serve")],
        ("ORG-000909", "appliances"): [("ends", "Appliances")], ("ORG-000156", "energy_oil_gas"): [("starts", "Swagelok Company")],
        ("ORG-000289", "composites_frp"): [("has", "PVC/FRP")], ("ORG-000289", "pvc"): [("has", "PVC/FRP")],
        ("ORG-000525", "extrusion_profile"): [("starts", "Profile Plastics, Inc. manufactures extruded")],
        ("ORG-000312", "agriculture"): [("has", "utility sliders for the agricultural")], ("ORG-001667", "medical_healthcare_general"): [("starts", "Markets we serve include:")]}
# Field-only holds (the line names the owner and field but not the value) that this packet's own claim settles; any other one stops the build.
FIELD_HOLDS = {("ORG-000312", "markets_served"): ("tasks/pic18-markets-3-2026-11-16/holds.csv", "tasks/pic18-markets-certs-2026-11-16/holds.csv")}  # settling fact: an exact-entity own-product narrative naming the market (utility sliders for the agricultural market)
# EVD-483499 (ORG-000189 food_processing_foodservice) was built, then dropped after review: "Food & Beverage" alone may include packaging (SCHEMA §3.3, §4.4; tasks/markets-certs-tier1-round7-2026-11-06/holds.csv lines 102 and 104). Never reused; every other id and proof is unchanged.
RETIRED = {"EVD-483499"}
ISSUED = [f"EVD-{n}" for n in range(483497, 483515) if f"EVD-{n}" not in RETIRED]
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


def no_repeats(pairs):
    require(len({k for k, _ in pairs}) == len(pairs), "receipt has a repeated key")
    return dict(pairs)


def observed_today(text):
    try:
        t = datetime.fromisoformat(text)
    except (TypeError, ValueError):
        return False
    return t.tzinfo is not None and t.utcoffset() == timedelta(0) and t.date().isoformat() == DAY


def key(r):
    return r["owner"], r["field"], r["value"]


def load_inputs():
    return {n[:-4]: read_csv(HERE / n, HEADERS[n]) for n in INPUTS}


def input_files():
    return "".join(f"{sha((HERE / n).read_bytes())}  {(HERE / n).relative_to(ROOT)}\n" for n in INPUTS)


def vocabulary(field):
    a, b = SECTIONS[field]
    return set(re.findall(r"`([a-z0-9_]+)`", (ROOT / "docs/SCHEMA.md").read_text().split(a)[1].split(b)[0]))


def saved_sources(d, cands):
    """stem -> (capture bytes, live bytes), each checked against its own receipt and its pinned receipt sha256."""
    d = Path(d)
    want = {n for p in RECEIPT_PINS for n in (p, p[:-5] + ".bin")}
    have = {p.name for p in d.glob("ORG-*")}
    require(have == want, f"receipt files differ: missing {sorted(want - have)}, unexpected {sorted(have - want)}")
    out = {}
    for c in cands:
        if c["stem"] in out:
            continue
        pair = []
        for kind, url in (("capture", c["capture"]), ("live", c["live_url"])):
            raw = (d / f"{c['stem']}-{kind}.json").read_bytes()
            rec = json.loads(raw, object_pairs_hook=no_repeats)
            require(isinstance(rec, dict) and set(rec) == {"url", "observed", "sha256"}, f"{c['stem']}: {kind} receipt fields are inconsistent")
            require(rec["url"] == url, f"{c['stem']}: {kind} receipt url differs")
            require(observed_today(rec["observed"]), f"{c['stem']}: {kind} receipt was not observed on {DAY} UTC")
            body = (d / f"{c['stem']}-{kind}.bin").read_bytes()
            require(rec["sha256"] == sha(body), f"{c['stem']}: {kind} bytes differ from their receipt")
            require(sha(raw) == RECEIPT_PINS[f"{c['stem']}-{kind}.json"], f"{c['stem']}: {kind} receipt differs from its pinned sha256")
            pair.append(body)
        out[c["stem"]] = tuple(pair)
    return out


def fresh_sources(cands):
    """The archive bytes are pinned; a fresh live page may differ in raw bytes, and only its extracted text and quote are held to the pins."""
    out = {}
    for c in cands:
        if c["stem"] not in out:
            try:
                out[c["stem"]] = (gate.fetch_url(c["capture"]), gate.fetch_url(c["live_url"]))
            except Exception as e:
                raise SystemExit(f"{c['stem']}: fetch failed: {str(e)[:80]}")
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


@lru_cache(None)
def is_hold_file(path):
    return re.search(r"(HELD|HOLDS?|REMOVALS|NEGATIVES|WITHDRAW)[^/]*\.csv$", path, re.I) is not None


@lru_cache(None)
def hold_files(base):
    return tuple((p, tuple(base_blob(base, p).decode("utf-8", "replace").splitlines()))
                 for p in git("ls-tree", "-r", "--name-only", base, "tasks/").decode().split("\n")
                 if is_hold_file(p))


@lru_cache(None)
def field_only_holds(base, o, f, v):
    """Hold lines that name the owner and the field but not the value: a literal-key scan cannot read what they hold."""
    return sorted(p for p, lines in hold_files(base) for line in lines if o in line and f in line and v not in line)


@lru_cache(None)
def prior_withdrawal(base, o, v):
    for p, lines in hold_files(base):
        if any(o in line and v in line for line in lines):
            raise SystemExit(f"{o}: {v} has a prior hold or withdrawal in {p}")


def cue(c, text, off):
    """text is the page text the quote sits in (archive or live) and off its offset in that text."""
    o, f, v = key(c)
    q = c["quote"]
    require(v in NEEDS_WORD and any(w in q.lower() for w in NEEDS_WORD[v]), f"{o}: {v} needs one of {NEEDS_WORD.get(v)} in the quote")
    for kind, arg in CUES.get((o, v), []):
        ok = {"before": text[:off].rstrip().endswith(arg), "ends": q.rstrip().endswith(arg), "starts": q.startswith(arg), "has": arg in q}[kind]
        require(ok, f"{o}: {v} quote fails its scope cue ({kind} {arg!r})")


def verify_candidate(c, website, arch, live):
    o, f, v = key(c)
    require(v in vocabulary(f), f"{o}: {v} is outside the {f} vocabulary")
    require(c["stem"].startswith(o + "-"), f"{o}: page stem belongs to another owner")
    require(website and gate.own_domain(gate.host_path(c["url"], preserve_path=True), gate.host_path(website, preserve_path=True)),
            f"{o}: page is outside the owner's domain")
    m = gate.ARCHIVE_RE.fullmatch(c["capture"])
    require(m and m[2] and gate.same_page(m[3], c["url"]) and gate.same_page(c["live_url"], c["url"]), f"{o}: archive and live page must be the cited page")
    day = f"{m[1][:4]}-{m[1][4:6]}-{m[1][6:8]}"
    require(day == c["capture_date"] and WINDOW <= day <= DAY, f"{o}: capture date is outside the two-year window")
    require(arch is not None and sha(arch) == c["capture_sha256"], f"{o}: archive bytes missing or differ from the pinned sha256")
    q, text = c["quote"], gate.capture_text(arch)
    require(len(q) >= 20 and not CONTACT.search(q) and "█" not in q, f"{o}: quote is short or carries contact data")
    require(text.count(q) == 1 and text.startswith(q, int(c["quote_offset"])), f"{o}: archive quote is not once at its offset")
    require(in_body(arch, q), f"{o}: archive quote is only in a heading")
    cue(c, text, int(c["quote_offset"]))
    require(live is not None, f"{o}: live page missing")
    lt = gate.capture_text(live)
    require(lt.count(q) == 1, f"{o}: live quote is not once")
    require(lt.find(q) == int(c["live_offset"]) and sha(lt.encode()) == c["live_text_sha256"], f"{o}: live text differs from the 2026-12-14 reading")
    require(in_body(live, q), f"{o}: live quote is only in a heading")
    cue(c, lt, int(c["live_offset"]))


def plan(base, inp, srcs):
    spec, cands, reads = inp["SPEC"], inp["CANDIDATES"], inp["READS"]
    ks = [key(c) for c in cands]
    require(len(ks) == 17 == len(set(ks)) == len(spec) and {key(r) for r in spec} == set(ks), "SPEC must match the seventeen unique pairs")
    owners = {c["owner"] for c in cands}
    require(len(owners) == 15 and len({c["stem"] for c in cands}) == 16, "the pairs must cover fifteen owners and sixteen pages")
    require(all(v.strip() for r in cands for v in r.values()) and all(v.strip() for r in reads for v in r.values()), "a candidate or reading has a blank cell")
    require({key(r) for r in reads} == set(ks), "a reading has no pair, or a pair has no reading (orphan)")
    cite = {}
    for c in cands:
        tup = tuple(c[k] for k in ("owner", "url", "capture", "capture_date", "capture_sha256", "live_url", "live_text_sha256"))
        require(cite.setdefault(c["stem"], tup) == tup, f"{c['owner']}: citations differ within a page")
    orgs, held_sites = {}, {}
    for p in shards(base, r"data/organizations_[A-Z]+\.csv"):
        for r in parse(base_blob(base, p))[1]:
            if r["org_id"] in owners:
                orgs[r["org_id"]] = (p, r)
    require(set(orgs) == owners, "owner missing from the organization shards")
    for p in shards(base, r"data/sites_[A-Z]+\.csv"):
        for r in parse(base_blob(base, p))[1]:
            if r["org_id"] in owners:
                for f in LABELS:
                    held_sites.setdefault((r["org_id"], f), set()).update(t for t in r[f].split(";") if t)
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
        o, f, v = key(c)
        path, org = orgs[o]
        held = [t for t in org[f].split(";") if t]
        require(held == sorted(held), f"{o}: held {f} values are not sorted")
        require(v not in held, f"{o}: {v} is already held on the company")
        require(v not in held_sites.get((o, f), set()), f"{o}: {v} is already held on a site")
        prior_withdrawal(base, o, v)
        require(set(field_only_holds(base, o, f, v)) <= set(FIELD_HOLDS.get((o, f), ())) and (not FIELD_HOLDS.get((o, f)) or (o, v) in CUES),
                f"{o}: {v} has an unacknowledged field-only hold: {field_only_holds(base, o, f, v)[:2]}")
        verify_candidate(c, org["website"], *srcs[c["stem"]])
        rs = by.get((o, f, v), [])
        require(len(rs) == 2 and {gate.family_of_text(r["reader_family"]) for r in rs} == FAMILIES, f"{o}: {v} needs both readers (openai and anthropic)")
        for r in rs:
            require((r["verdict"], r["reader_date"], r["quote"]) == ("VERIFIED", DAY, c["quote"]), f"{o}: {v} reading is not VERIFIED on the candidate quote")
        reader = next(r for r in rs if gate.family_of_text(r["reader_family"]) == "openai")
        eid = ids[n]
        ev = dict(evidence_id=eid, record_table="organizations", record_id=o, claim_type="scope",
                  claim_detail=f"{LABELS[f]}: {v} (Wayback capture); quote: {c['quote']}", source_class="own_site", source_ref=c["url"],
                  observed_date=DAY, tier_effect=f"supports_{org['verification_tier']}", created_by=LABEL, notes="", address_role="")
        evidence.append(ev)
        links.append(dict(evidence_id=eid, archive_ref=re.sub(r"(\d{14})id_/", r"\1/", c["capture"]), captured_at=c["capture_date"], created_by=LABEL))
        proofs.append(dict(evidence_id=eid, record_id=o, claim_sha256=gate.claim_sha256(ev), capture=c["capture"], capture_date=c["capture_date"],
                           capture_sha256=c["capture_sha256"], quote_offset=c["quote_offset"], verdict="VERIFIED",
                           reader_family=reader["reader_family"], reader_date=reader["reader_date"]))
        claims.append(dict(zip(CLAIM_COLS, ("organizations", o, f, "corrected", eid))))
        if f in BASIS_FIELDS:
            basis.append(dict(zip(value_basis.COLS, ("organizations", o, f, v, "stated", eid, DAY))))
        new.setdefault(path, {}).setdefault(o, {}).setdefault(f, []).append(v)
    data = {}
    for path, adds in new.items():
        header, rows, ending = parse(base_blob(base, path))
        for r in rows:
            for f, vs in adds.get(r["org_id"], {}).items():
                r[f] = ";".join(sorted({t for t in r[f].split(";") if t} | set(vs)))
        data[path] = encode(rows, header, ending)
    evp = "data/evidence_organizations_OH.csv"
    require(evp in ev_paths and set(new) == {"data/organizations_OH.csv"}, "all fifteen owners must be Ohio rows")
    data[evp] = append_csv(base, evp, evidence)
    data["data/archive_links.csv"] = append_csv(base, "data/archive_links.csv", links)
    packet = {"BINDING_PROOF.csv": encode(proofs, gate.PROOF_COLS), "CLAIMS_CHECKED.csv": encode(claims, CLAIM_COLS), "INPUTS.sha256": input_files().encode()}
    return data, packet, evidence, proofs, links, basis
