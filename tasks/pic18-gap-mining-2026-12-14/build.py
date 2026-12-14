#!/usr/bin/env python3
"""Twenty-one own-site company values (3 markets, 17 materials, 1 process) on eleven PIC-18 organizations, from pinned Wayback bytes and same-day live pages.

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
RECEIPT_PINS = {  # one exact sha256 per retrieval receipt file (22: a capture and a live receipt for each of 11 pages), each pinned on its own
    "ORG-000030-9fb1d09319c9-capture.json": "3d8816f03d84f96421ecd2cbbab610ccbc4ea78137d651c34556e692962082fc",
    "ORG-000030-9fb1d09319c9-live.json": "af9a3dcb5d42be3c6786b954e7f52abc9e2939effd8d824bb0e300455d679818",
    "ORG-000041-e0affef95024-capture.json": "695093cae758795e4e027e84f2e0eec26e7b991d145889946d19b4de0c7c6cf4",
    "ORG-000041-e0affef95024-live.json": "a39d84e0a96d0617be84160772bcb11f0d0232a1b9728bcae6873b87cc8dff95",
    "ORG-000059-4da5bb6fceb2-capture.json": "edaba28426fc87ed024426a58c297489bece75ed2fefa948eac5823eb45dfdfe",
    "ORG-000059-4da5bb6fceb2-live.json": "f15442f707b4f3a4a95839a9dd6ebdebb98cea49d53c3de37aea3a89b1a66612",
    "ORG-000148-cc17275a786a-capture.json": "961fbfadcbd8349fc72afefb617c4d57a8bcd5ef5c3b51724aaa52146a176a48",
    "ORG-000148-cc17275a786a-live.json": "d45b9ce1a0bb9911f2e0e2fa0f5468a055d1f209341116bd93a8613521533b44",
    "ORG-000189-d7ff9e560542-capture.json": "9a9baad5859c65e2974d0bd4934cce3400e67a3fa8c811e6104c17237583cc2c",
    "ORG-000189-d7ff9e560542-live.json": "5f3f397613f6442c3281523619f84d5eb706c76fb06d65ec58c98d5761163047",
    "ORG-000468-6cbff78f2cc3-capture.json": "c9712252e4afc68ef9dba364ce682aeb95d4f6e9b782e49a723a3841a71ad797",
    "ORG-000468-6cbff78f2cc3-live.json": "1547c07f4f999cf99bf14af52c6f5ca5fd0e8e4afd6d5dc53a8f9c929b85b117",
    "ORG-000480-758c09335372-capture.json": "f231e2fcd572f2745a6f57a546d3afae47e7a9ab0837a4f9ea42ae03511ffb72",
    "ORG-000480-758c09335372-live.json": "27335f87a9b614128137c48a54fabf98ad36dd4c64f7acde64fa4bb0e813a0e3",
    "ORG-000600-dce584111b9e-capture.json": "e8e63e617162acb9e00eb133dd9da2000821ad6333a63434c2705a8171a349b4",
    "ORG-000600-dce584111b9e-live.json": "86d1b2f377cf24603381f151fa341408721b38dc9d3fbd5e2e1a176390b9f606",
    "ORG-001383-ee8162a366cd-capture.json": "50b17af90277c17753d8ad5d4fdd02e287c4e419781dd73034e61f88b5c290fb",
    "ORG-001383-ee8162a366cd-live.json": "3cf1ab5ea639b6d2de54c8e6a910518a30daa0715a7071f8d3830546354c5a99",
    "ORG-001630-5d5dee71101b-capture.json": "24c3c0f3dd3f884fa10579ac7443662b5e551b0ac2fbd0eafb18c1eb30e3ea8c",
    "ORG-001630-5d5dee71101b-live.json": "12bca7a0ae92a8b3046620d4290d9729143eaa9dd5f8f41056235996c1b87dc0",
    "ORG-001817-a60832fb6953-capture.json": "a5dd14cd98650ed37645d5f20598144a7d2ceb76c85d38d87e71b33d35f20d48",
    "ORG-001817-a60832fb6953-live.json": "04ca54a351d7c11efb8b9697ee8e93e74191f0588ccd6d64b48f87d6a7a123eb",
}
BASE = "2618bfdf155ada2cf43e5ea3bc7d3d93e8f4e178"  # the only base this packet rebuilds from (#682)
BASELINE = "scripts/validate_debt_baseline.json"
BASELINE_IDS = ("ORG-000468",)  # North American Seal (tier A): its first supports_A evidence ends its V-65 debt (SCHEMA §4.13); the validator reports the entry stale until the line goes
PACKET_FILES = {"README.md", "AUDIT.md", "SPEC.csv", "READS.csv", "CANDIDATES.csv", "BINDING_PROOF.csv", "CLAIMS_CHECKED.csv", "INPUTS.sha256", "build.py", "check.py"}
FAMILIES = {"openai", "anthropic"}
FIRST_ID = 483515  # the base maximum is EVD-483514; EVD-483494, EVD-483499 and EVD-483515 are retired and never reused
RETIRED = {"EVD-483494", "EVD-483499", "EVD-483515"}
ISSUED = [f"EVD-{n}" for n in range(483516, 483537)]
INPUTS = ("SPEC.csv", "READS.csv", "CANDIDATES.csv")
READ_COLS = ["owner", "field", "value", "quote", "verdict", "reader_family", "reader_date", "reading"]
CAND_COLS = ["owner", "field", "value", "stem", "url", "capture", "capture_date", "capture_sha256", "quote_offset", "quote", "live_url", "live_offset", "live_text_sha256"]
HEADERS = {"SPEC.csv": ["owner", "field", "value"], "READS.csv": READ_COLS, "CANDIDATES.csv": CAND_COLS}
CLAIM_COLS = ("table", "record_id", "field", "verdict", "evidence_id")
LABELS = {"markets_served": "Markets served", "materials": "Materials", "processes": "Processes"}
SECTIONS = {"processes": ("### 3.1 Processes", "### 3.2 Materials"), "materials": ("### 3.2 Materials", "### 3.3 Markets"), "markets_served": ("### 3.3 Markets", "### 3.4 Certifications")}
BASIS_FIELDS = ("markets_served", "processes")  # SCHEMA §4.24 generates basis for these two; materials adds no basis row
# A quote must match one of these patterns for its value; a value with no entry cannot be added, so no tag can be swapped in.
NEEDS_WORD = {"polycarbonate_pc": (r"(?i)polycarbonate",), "nylon_pa": (r"(?i)nylon",), "abs": (r"\bABS\b",), "acetal_pom": (r"(?i)acetal",),
              "thermoplastic_elastomers_tpe_tpu": (r"\bTPE\b", r"\bTPU\b"), "coatings": (r"(?i)coating",), "elastomers_rubber": (r"(?i)rubber",),
              "mold_tool_making": (r"(?i)toolmaker", r"(?i)builds and repairs molds"), "polyethylene_pe": (r"\bHDPE\b", r"\bLDPE\b", r"(?i)polyethylene"),
              "pvc": (r"\bPVC\b",), "peek_high_performance": (r"\bPEEK\b",), "fluoropolymers": (r"\bPTFE\b", r"(?i)fluoropolymer"), "polyurethane_pu": (r"(?i)polyurethane",),
              "polypropylene_pp": (r"(?i)polypropylene",), "adhesives_sealants": (r"(?i)adhesive",), "plastics_rubber_processors": (r"(?i)plastics molders",),
              "rv_powersports_trailers": (r"\bRV\b",), "aerospace_defense": (r"(?i)aircraft", r"(?i)aerospace")}
# Per-claim scope cues, read on the page text around the quote: before = the text just before ends with it; near = it appears in the 400 characters before; starts, has, ends = on the quote.
CUES = {("ORG-000148", v): [("before", "Products"), ("starts", "Nylon, polycarbonate")] for v in ("polycarbonate_pc", "nylon_pa", "abs", "acetal_pom", "thermoplastic_elastomers_tpe_tpu")}
CUES.update({("ORG-000480", "coatings"): [("starts", "Palmer Holland delivers specialty polymers")],
             ("ORG-000468", "elastomers_rubber"): [("starts", "North American Seal and Supply is a distributor/fabricator of rubber")],
             ("ORG-001383", "mold_tool_making"): [("starts", "Delco builds and repairs molds")],
              ("ORG-001817", "adhesives_sealants"): [("near", "Die Cutting:")],
             ("ORG-000041", "plastics_rubber_processors"): [("starts", "Next Generation Plastics serves"), ("has", "Plastics molders")],
             ("ORG-000189", "rv_powersports_trailers"): [("before", "Industries we serve"), ("has", "· RV ·")],
             ("ORG-000600", "aerospace_defense"): [("has", "aircraft manufacturing")],
             ("ORG-000030", "polypropylene_pp"): [("starts", "Piedmont Plastics supplies")]})
CUES.update({("ORG-000059", v): [("starts", "Laird Plastics stocks")] for v in ("polyethylene_pe", "pvc", "abs", "peek_high_performance", "fluoropolymers")})
CUES.update({("ORG-001630", v): [("before", "In-stock belting types include:"), ("has", w)] for v, w in (("pvc", "PVC Belting"), ("polyurethane_pu", "Polyurethane Belting"), ("elastomers_rubber", "Rubber Belting"))})
# Field-only holds (a line that names the owner and field in its own cells but not the value) that this packet's claim settles; any other one stops the build.
FIELD_HOLDS = {("ORG-000041", "markets_served"): ("tasks/pic18-markets-certs-2026-11-16/holds.csv",)}  # settling fact: an exact-entity own-product narrative naming a market; /our-story/ names plastics molders among those it serves
# Two literal-scan collisions with unrelated line cards in tasks/pic18-linecards-2026-12-01/HELD.csv, qualified by exact line (a Clariant principal URL containing "coatings"; "page-absent" containing "abs"). Any other line, or an edit of these, still stops the build.
COLLISIONS = {("tasks/pic18-linecards-2026-12-01/HELD.csv", "ORG-000480,Clariant,,https://www.palmerholland.com/principals/clariant-plastics-coatings-usa-llc,no named polymer line in readable detail"),
              ("tasks/pic18-linecards-2026-12-01/HELD.csv", "ORG-000148,Hoffman,,https://wvintl.com/products/,no verified page-absent sister-line control")}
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


def field_only_holds(base, o, f, v):
    """Hold files with a line whose own cells name the owner and the field but not the value: a literal scan cannot read what they hold."""
    return sorted({p for p, lines in hold_files(base) for line in lines
                   if o in line and o in (cells := next(csv.reader([line]), [])) and f in cells and v not in line})


def prior_withdrawal(base, o, v):
    for p, lines in hold_files(base):
        if any(o in line and v in line and (p, line) not in COLLISIONS for line in lines):
            raise SystemExit(f"{o}: {v} has a prior hold or withdrawal in {p}")


def cue(c, text, off):
    """text is the page text the quote sits in (archive or live) and off its offset in that text."""
    o, f, v = key(c)
    q = c["quote"]
    require(v in NEEDS_WORD and any(re.search(w, q) for w in NEEDS_WORD[v]), f"{o}: {v} needs one of {NEEDS_WORD.get(v)} in the quote")
    require((o, v) in CUES, f"{o}: {v} has no scope cue")
    for kind, arg in CUES[(o, v)]:
        ok = {"before": text[:off].rstrip().endswith(arg), "near": arg in text[max(0, off - 400):off], "ends": q.rstrip().endswith(arg),
              "starts": q.startswith(arg), "has": arg in q}[kind]
        require(ok, f"{o}: {v} quote fails its scope cue ({kind} {arg!r})")


LIVE_RAW = {  # live url -> sha256 of each complete raw response collected on 2026-12-14 (11 first, 8 second; no others)
    "https://www.piedmontplastics.com/products": ("37987d5f58eea0cde8d4ecd85b04fbc82a97d578d0fe63039d2d8c3d35f13c3b", "7bdceaf0d4056a11d00c0d5c500216ae9c97491062727ab53c52de9e2b6f7938"),
    "https://nextgenplastics.com/our-story/": ("03a5be11069faef04cc7eb16e5dd4b3400ccc421f022485854023d459f3e2779", "4e7df2b44886deae9d6e8f1b739011be9d59972460902012cc8ce511e84a1f1a"),
    "https://lairdplastics.com/": ("f8ac1a79848bd0dba980e6a6f8132a8d54687d2300f75a43a856d60d67d7fee9", "5acb6284c63ee5544b4504140dd44951938241b3be590a2c8d4e7260ab362fc2"),
    "https://wvintl.com/": ("99faa1999ed59b8720fa86cf9b919cb89be33045475adc669adb2b00009ec386", "f833a9a0054f8a25ebb9909ebfac2203a719f288b1d20dd40ca7e27993968c81"),
    "https://www.gbsa.com/": ("d7ff9e5605428a8ff1b3f18836656a99020b58747490d5f520dc7fd2dae7275e",),
    "https://northamericanseal.com/": ("f37ad684b45c38e165aca31f65a786461b204bfcbf6ef1871a47bb77eb366b3a", "3d51cec8d47bb155a91f9a2055a4c73eed4cb4da45cb4acacefa6899864a9d72"),
    "https://www.palmerholland.com/markets-landing/consumer-life-sciences/food-and-nutrition/processing-and-packaging": ("758c09335372efa74f0218cb252865b6840cd7e3791ea7e798a22f928b411082",),
    "https://www.technoform.com/en/about-us": ("2c25816e8a8cec6d48cb20536746ee6b244f4f3b7b2fd14905f43a582a7aef31", "0c16f93871f7249fab95ff8f2f69101826f6ab50032ea3ad288ef4222d63589a"),
    "https://delcollc.com/": ("e2d8f4933c42b464afdc3fb5aead1ab1415d31fa22e32eaeeb89c319cab20058", "b1ddac5f7baf6a193b07401b29b63e449973fb06a7b0d55f2eb86ba803be91c2"),
    "https://www.akronbelting.com/products": ("43dea8cd1b5e0e08145e681f8c095505c565e080daa2b1658179b5117e7d960d", "eb36f2c32f95a8e90736e6de718ffd4ed19a05f747fb11556daa757b798279ff"),
    "https://www.g2materials.com/services": ("e7a24cd854691a31f1d87e97a985a5acfbe5eb30e6402f201e46d5d0fb72ab0c",),
}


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
    require(same_reading(arch, text, q, int(c["quote_offset"])), f"{o}: archive quote differs when deleted text is dropped and aria-hidden text is kept")
    cue(c, text, int(c["quote_offset"]))
    require(live is not None, f"{o}: live page missing")
    lt = gate.capture_text(live)
    require(lt.count(q) == 1, f"{o}: live quote is not once")
    require(lt.find(q) == int(c["live_offset"]) and sha(lt.encode()) == c["live_text_sha256"], f"{o}: live text differs from the 2026-12-14 reading")
    require(in_body(live, q), f"{o}: live quote is only in a heading")
    require(same_reading(live, lt, q, int(c["live_offset"])), f"{o}: live quote differs when deleted text is dropped and aria-hidden text is kept")
    cue(c, lt, int(c["live_offset"]))
    # last: any edit to a live page, even one the readings above cannot see, fails closed. A legitimate change of the live markup needs a new dated, reviewed response set.
    require(sha(live) in LIVE_RAW.get(c["live_url"], ()), f"{o}: live bytes are not one of the complete raw responses observed on {DAY} for {c['live_url']}")


class Review(gate._Text):
    """A second reading: deleted or struck text is dropped and aria-hidden text is kept, so a quote that is only positive in the first reading shows."""
    SKIP = gate._Text.SKIP | {"del", "s", "strike"}

    def handle_starttag(self, tag, attrs):
        super().handle_starttag(tag, [(k, v) for k, v in attrs if k != "aria-hidden"])


def same_reading(raw, text, quote, off, n=8):
    """The quote sits once in the second reading, with the same eight words on each side as in the first (text, at off); icon glyphs are not words."""
    p = Review()
    p.feed(raw.decode("utf-8", "replace"))
    p.close()
    t2 = gate.norm_space(" ".join(p.main or p.parts))
    i = t2.find(quote)
    words = lambda s: re.findall(r"\w+", s)  # noqa: E731
    return (t2.count(quote) == 1 and words(text[:off])[-n:] == words(t2[:i])[-n:]
            and words(text[off + len(quote):])[:n] == words(t2[i + len(quote):])[:n])


def plan(base, inp, srcs):
    spec, cands, reads = inp["SPEC"], inp["CANDIDATES"], inp["READS"]
    ks = [key(c) for c in cands]
    require(len(ks) == 21 == len(set(ks)) == len(spec) and {key(r) for r in spec} == set(ks), "SPEC must match the twenty-one unique pairs")
    owners = {c["owner"] for c in cands}
    require(len(owners) == 11 and len({c["stem"] for c in cands}) == 11, "the pairs must cover eleven owners and eleven pages")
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
    new, evidence, proofs, links, claims, basis, path_of = {}, [], [], [], [], [], {}
    ids, k = [], first
    while len(ids) < len(cands):  # skip retired ids; every other row keeps its number
        if f"EVD-{k:06d}" not in RETIRED:
            ids.append(f"EVD-{k:06d}")
        k += 1
    require(ids == ISSUED and not set(ids) & RETIRED and first > 483514, "evidence ids differ from the issued list (a retired id was reused or a row renumbered)")
    for n, c in enumerate(sorted(cands, key=key)):
        o, f, v = key(c)
        path, org = orgs[o]
        path_of[o] = path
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
    by_path = {}
    for ev in evidence:
        by_path.setdefault(path_of[ev["record_id"]].replace("organizations_", "evidence_organizations_"), []).append(ev)
    require(set(by_path) <= set(ev_paths) and {p.split("_")[-1] for p in new} == {"OH.csv", "NC.csv", "TX.csv"}, "an owner's evidence shard must match its organization shard (OH, plus ORG-000030 NC and ORG-000059 TX)")
    for p, evs in sorted(by_path.items()):  # evidence goes to the shard of the record's own state
        data[p] = append_csv(base, p, evs)
    data["data/archive_links.csv"] = append_csv(base, "data/archive_links.csv", links)
    packet = {"BINDING_PROOF.csv": encode(proofs, gate.PROOF_COLS), "CLAIMS_CHECKED.csv": encode(claims, CLAIM_COLS), "INPUTS.sha256": input_files().encode()}
    return data, packet, evidence, proofs, links, basis
