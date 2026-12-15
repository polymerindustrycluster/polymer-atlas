#!/usr/bin/env python3
"""Replay the Lab Finder pilot rows from six pinned source files, offline, against the committed tree.

    python3 -IB tasks/lab-finder-2026-12-14/check.py --saved DIR     DIR holds the six files named in INPUTS.sha256
    python3 -IB tasks/lab-finder-2026-12-14/check.py --store PATH    PATH holds raw/lab-finder/2026-12-14/<file>
    ... --base SHA the pre-pilot tree the pilot is compared with (default: the pinned commit below, never a moving ref)

Judges HEAD (`git show`), never the working folder. Pins the SHA-256 of packet.json and INPUTS.sha256 in this file and checks
them before parsing. Fails on a dirty tree under data/, the scripts it runs and this folder, on a
missing, changed or unpinned source file, on a locator that is not on its page, on any difference between the CSV
rows and the rows the packet implies, on any other data file changed since the base, and on a failed validator run.
With neither --saved nor --store it exits 2 with nothing inspected.
"""
import argparse
import copy
import csv
import hashlib
import io
import json
import re
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import lab_finder as L  # noqa: E402
from check_evidence_binding import capture_text  # noqa: E402

TASK, DAY, LABEL, RAW = "tasks/lab-finder-2026-12-14", "2026-12-14", "claude-code lab-finder-2026-12-14", "raw/lab-finder/2026-12-14/"
IDS = {"test_methods": "TST", "lab_test_offerings": "LTO", "lab_accreditations": "LAC", "accreditation_scope_methods": "LSM"}
DEPS = ("scripts/lab_finder.py", "scripts/check_evidence_binding.py", "scripts/validate.py")  # the code this check imports or runs
DESIGNATION = re.compile(r"\b(?:ASTM|ISO|DIN|EN|ANSI|UL|IEC)\s*[A-Z]?\s*\d")
EMAIL_PHONE = re.compile(r"@|\d{3}[-.) ]+\d{3}[-. ]\d{4}")
ROAD = {"w": "west", "e": "east", "n": "north", "s": "south", "st": "street", "rd": "road", "ave": "avenue", "dr": "drive"}
MONTHS = {m: i for i, m in enumerate("January February March April May June July August September October November December".split(), 1)}


BASE = "3f2fb472a45636d80ac26873127445f3021e4494"  # main before the pilot
PACKET_SHA256 = "9b8869ae8a26c7694117abb42daabd0e4ec8cffc1a16829ce657f5a7fc3badb0"
INPUTS_SHA256 = "fbbe78fee2f865170e423d2f8f9094bfd9e48a449a26a3b2b1d290c1c0ce1cf9"


def no_duplicates(pairs):
    keys = [k for k, _ in pairs]
    if len(set(keys)) != len(keys):
        fail("duplicate JSON key in packet.json: " + ", ".join(sorted({k for k in keys if keys.count(k) > 1})))
    return dict(pairs)


def fail(msg):
    raise SystemExit("FAIL: " + msg)


def git(*a, strict=True):
    p = subprocess.run(["git", "-C", str(ROOT), *a], capture_output=True)
    if strict and (p.returncode or p.stderr):
        fail(f"git {' '.join(a)}: {p.stderr.decode(errors='replace').strip() or p.returncode}")
    return p


def show(ref, path):
    return git("show", f"{ref}:{path}").stdout.decode("utf-8")


def read_csv(text):
    rdr = csv.DictReader(io.StringIO(text, newline=""))
    head = list(rdr.fieldnames or [])
    if len(set(head)) != len(head) or any(not h.strip() for h in head):
        fail("duplicate or blank column name in a CSV header")
    return head, list(rdr)


def norm_space(s):
    return " ".join(s.split())


# ---------------------------------------------------------------- source bytes and text
def read_sources(packet, inputs, read):
    """{key: {page: text}}; page 0 is a whole HTML capture. `read(file)` returns the bytes or raises FileNotFoundError."""
    texts = {}
    for key, s in packet["sources"].items():
        try:
            raw = read(s["file"])
        except FileNotFoundError:
            fail(f"missing input {s['file']}")
        digest = hashlib.sha256(raw).hexdigest()
        if digest != s["sha256"]:
            fail(f"sha256 of {s['file']} is {digest}, the packet pins {s['sha256']}")
        if inputs.get(RAW + s["file"]) != digest:
            fail(f"{s['file']} is not pinned in INPUTS.sha256 at {RAW}{s['file']}")
        if s["file"].endswith(".html"):
            texts[key] = {0: capture_text(raw)}
        else:
            with tempfile.TemporaryDirectory() as tmp:
                f = Path(tmp) / "in.pdf"
                f.write_bytes(raw)
                p = subprocess.run(["pdftotext", "-layout", str(f), "-"], capture_output=True)
            if p.returncode or p.stderr:
                fail(f"pdftotext failed on {s['file']}: {p.stderr[:200]!r}")
            pages = p.stdout.decode("utf-8").split("\f")
            if pages and not pages[-1].strip():
                pages.pop()
            texts[key] = {i: norm_space(t) for i, t in enumerate(pages, 1)}
    return texts


def code_regex(code):
    """The code with free spacing, not followed by a letter, digit or a further -digit or .digit part (a suffix is another method)."""
    prefix, rest = code.split(" ", 1)
    body = r"\s*".join(re.escape(c) for c in rest.replace(" ", ""))
    return re.compile(r"(?<![A-Za-z0-9])" + body + r"(?![A-Za-z0-9]|[-.]\d)"), prefix


def code_in(code, fragment):
    rx, prefix = code_regex(code)
    return prefix in fragment and bool(rx.search(fragment))


# ---------------------------------------------------------------- locators
def street_key(s):
    return " ".join(ROAD.get(w, w) for w in re.sub(r"[^a-z0-9 ]", " ", s.lower()).split())


def check_locators(packet, texts, ctx):
    for a in packet["accreditations"]:
        site = ctx["sites"].get(a["site_id"]) or fail(f"accreditation site {a['site_id']} unknown")
        lines = a["page1"]
        for ln in lines:
            if ln not in texts[a["key"]][1]:
                fail(f"accreditation line not on page 1 of {a['key']}: {ln[:60]}")
        addr = street_key(lines[1])
        if not (street_key(site["street_address"]) in addr and site["city"].lower() in addr and site["zip"] in addr):
            fail(f"certificate street does not match the street of {a['site_id']} (wrong site)")
        if lines[2].split("Certificate Number: ")[-1] != a["certificate_number"] or f"(A2LA Cert. No. {a['certificate_number']})" not in lines[3]:
            fail(f"certificate number differs from the printed one for {a['key']}")
        m, d, y = re.search(r"\)\s*(\d{1,2})/(\d{1,2})/(\d{4})$", lines[3]).groups()
        if f"{y}-{int(m):02d}-{int(d):02d}" != a["scope_date"]:
            fail(f"scope_date differs from the printed edition date for {a['key']}")
        mo, dd, yy = re.search(r"Valid To: (\w+) (\d+), (\d{4}) ", lines[2]).groups()
        if f"{yy}-{MONTHS[mo]:02d}-{int(dd):02d}" != a["valid_to"]:
            fail(f"valid_to differs from the printed date for {a['key']}")
    for m in packet["methods"]:
        code, o, s = m["standard_code"], m.get("offer"), m.get("scope")
        if o and o["source"] in {a["key"] for a in packet["accreditations"]}:
            fail(f"{m['key']} offer cites a certificate (an offer is never inferred from a scope)")
        for part, where in ((o, "offer"), (s, "scope")):
            if not part:
                continue
            for frag in part["fragments"]:
                page = 0 if where == "offer" else part["page"]
                if page not in texts[part["source"]]:
                    fail(f"{m['key']} {where} page {page} does not exist in {part['source']}")
                if EMAIL_PHONE.search(frag):
                    fail(f"{m['key']} {where} fragment holds contact data")
                if frag not in texts[part["source"]][page]:
                    fail(f"{m['key']} {where} locator not on page {page}: {frag[:60]}")
                if code and not code_in(code, frag):
                    fail(f"{m['key']} {where} fragment does not hold the standard code {code} exactly (suffix or part differs)")
                if not code and DESIGNATION.search(frag):
                    fail(f"{m['key']} {where} fragment names a standard but the method has no standard code")
        if not code and s:
            fail(f"{m['key']} has a scope row and no standard code")
        if s:
            frag = " ".join(s["fragments"])
            q = re.findall(r"\(Method ([A-Z])\)", frag)
            want = f"Method {q[0]} only" if q else None
            if want and s["restrictions"] != want or not q and re.search(r"\bMethod [A-Z]\b", s["restrictions"]):
                fail(f"{m['key']} scope qualifier {s['restrictions']!r} does not match the printed method letter")
            if not set(re.findall(r"\d+", s["restrictions"])) <= set(re.findall(r"\d+", frag)):
                fail(f"{m['key']} scope qualifier holds a number the scope line does not")
        if o:
            frags = o["fragments"]
            read = " ".join(frags).lower()
            if o["material"].lower() not in read:
                fail(f"{m['key']} offer material {o['material']!r} is not stated in its provider fragments")
            for ex in re.findall(r"\(except [^)]*\)", " ".join(frags)):
                if ex[1:-1].lower() not in o["restrictions"].lower():
                    fail(f"{m['key']} offer drops the printed exclusion {ex}")
            for word in ("modulus", "elongation"):
                if word in read and word not in o["restrictions"].lower():
                    fail(f"{m['key']} offer drops the printed measurement {word}")
            quote = "Request a Quote" in frags
            if (o["access_mode"] == "fee_for_service") != quote:
                fail(f"{m['key']} access_mode {o['access_mode']} does not match the page's Request a Quote")
            if o["equipment_id"]:
                eq = ctx["equipment"].get(o["equipment_id"]) or fail(f"{m['key']} equipment {o['equipment_id']} unknown")
                if len(frags) != 4 or frags[2].lower() != eq["name"].lower():
                    fail(f"{m['key']} equipment {o['equipment_id']} is named {eq['name']!r}, the page line is {frags[2:3]}")


# ---------------------------------------------------------------- rows implied by the packet
def expected(packet, floor=None):
    floor = floor or {t: 0 for t in IDS}
    nid = lambda t, n: f"{IDS[t]}-{floor[t] + n:06d}"  # noqa: E731
    url = lambda k: packet["sources"][k]["url"]  # noqa: E731
    out = {t: [] for t in IDS}
    acc_id = {}
    for n, a in enumerate(packet["accreditations"], 1):
        acc_id[a["key"]] = nid("lab_accreditations", n)
        out["lab_accreditations"].append(dict(
            accreditation_id=acc_id[a["key"]], site_id=a["site_id"], accreditor=a["accreditor"],
            certificate_number=a["certificate_number"], standard=a["standard"], scope_date=a["scope_date"],
            valid_to=a["valid_to"], source_ref=url(a["key"]), observed_date=packet["sources"][a["key"]]["observed_date"],
            withdrawn_date="", created_by=LABEL))
    for n, m in enumerate(packet["methods"], 1):
        mid, o, s = nid("test_methods", n), m.get("offer"), m.get("scope")
        m["_id"] = mid
        src = s["source"] if s else o["source"]
        out["test_methods"].append(dict(
            method_id=mid, standard_code=m["standard_code"], name=m["name"], family=m["family"], aliases=m["aliases"],
            source_ref=url(src), observed_date=packet["sources"][src]["observed_date"], created_by=LABEL))
    for m in packet["methods"]:
        if m.get("offer"):
            o = m["offer"]
            out["lab_test_offerings"].append(dict(
                offering_id=nid("lab_test_offerings", len(out["lab_test_offerings"]) + 1), method_id=m["_id"],
                host_org_id=o["host_org_id"], site_id=o["site_id"], program_id=o["program_id"], equipment_id=o["equipment_id"],
                material=o["material"], restrictions=o["restrictions"], access_mode=o["access_mode"], source_ref=url(o["source"]),
                observed_date=packet["sources"][o["source"]]["observed_date"], withdrawn_date="", created_by=LABEL))
        if m.get("scope"):
            s = m["scope"]
            out["accreditation_scope_methods"].append(dict(
                scope_method_id=nid("accreditation_scope_methods", len(out["accreditation_scope_methods"]) + 1),
                accreditation_id=acc_id[s["source"]], method_id=m["_id"], material=s["material"],
                restrictions=s["restrictions"], page=str(s["page"]), created_by=LABEL))
    return out


def compare(want, got):
    for t, rows in want.items():
        if len(rows) != len(got[t]):
            fail(f"{t}: {len(got[t])} rows in the tree, the packet implies {len(rows)}")
        for i, (w, g) in enumerate(zip(rows, got[t]), 1):
            for c in L.FIELDS[t]:
                if w[c] != g[c]:
                    fail(f"{t} row {i} ({g[L.FIELDS[t][0]]}) field {c}: tree {g[c]!r}, packet {w[c]!r}")


# ---------------------------------------------------------------- one pass over everything that needs no git
def verify(packet, texts, ctx, tree):
    check_locators(packet, texts, ctx)
    compare(expected(copy.deepcopy(packet)), tree)
    tables = {t: (L.FIELDS[t], tree[t]) for t in IDS}
    errs = L.check(tables, ctx["orgs"], ctx["site_org"], ctx["programs"], list(ctx["equipment"].values()))
    if errs:
        fail("; ".join(errs[:3]))


def context(ref):
    names = git("ls-tree", "--name-only", ref, "data/").stdout.decode().split()
    rd = lambda n: read_csv(show(ref, n))[1]  # noqa: E731
    sites = {r["site_id"]: r for n in names if re.fullmatch(r"data/sites_[A-Z]+\.csv", n) for r in rd(n)}
    orgs = {r["org_id"]: r["website"] for n in names if re.fullmatch(r"data/organizations_[A-Z]+\.csv", n) or n == "data/ecosystem.csv"
            for r in rd(n)}
    eq = {r["equipment_id"]: r for r in rd("data/equipment.csv")}
    return dict(sites=sites, site_org={k: v["org_id"] for k, v in sites.items()}, orgs=orgs, equipment=eq,
                programs={r["program_id"]: r["institution_org_id"] for r in rd("data/programs.csv")})


def tree_rows(ref):
    return {t: read_csv(show(ref, f"data/{t}.csv"))[1] for t in IDS}


# ---------------------------------------------------------------- planted defects: each must fail for its own reason
def plants(packet, texts, ctx, tree, inputs, reader):
    caught = []

    def expect(name, needle, fn):
        try:
            fn()
        except SystemExit as e:
            if needle not in str(e):
                fail(f"plant {name} failed for another reason: {e}")
            caught.append(name)
            return
        fail(f"missed plant: {name}")

    def packet_plant(name, needle, edit):
        p = copy.deepcopy(packet)
        edit(p)
        rows = expected(copy.deepcopy(p))  # the tree follows the packet, so only the targeted rule can fire
        expect(name, needle, lambda: verify(p, texts, ctx, rows))

    def tree_plant(name, needle, edit):
        t = copy.deepcopy(tree)
        edit(t)
        expect(name, needle, lambda: verify(packet, texts, ctx, t))

    def method(p, key):
        return next(m for m in p["methods"] if m["key"] == key)

    packet_plant("wrong site", "wrong site", lambda p: p["accreditations"][0].update(site_id="SITE-000047"))
    for key, bad in (("rubber", "ASTM D41"), ("plastic", "ASTM D63"), ("iso-plastic", "ISO 527")):
        packet_plant(f"ambiguous standard {bad}", "exactly", lambda p, key=key, bad=bad: method(p, key).update(standard_code=bad))
    packet_plant("method B", "method letter", lambda p: method(p, "rubber")["scope"].update(restrictions="Method B only"))
    packet_plant("dropped qualifier", "method letter", lambda p: method(p, "rubber")["scope"].update(restrictions=""))
    packet_plant("invented section", "number the scope line", lambda p: method(p, "D297")["scope"].update(restrictions="Sections 19 and 36 only"))
    def expired():  # the validator rule alone: a scope past its printed end is history and may not enter live
        t = copy.deepcopy(tree)
        t["lab_accreditations"][0]["valid_to"] = "2026-01-31"
        errs = L.check({n: (L.FIELDS[n], r) for n, r in t.items()}, ctx["orgs"], ctx["site_org"], ctx["programs"], list(ctx["equipment"].values()))
        fail("; ".join(errs[:3]))
    expect("expired scope", "valid_to precedes observed_date", expired)
    packet_plant("wrong printed expiry", "valid_to differs", lambda p: p["accreditations"][1].update(valid_to="2028-03-30"))
    packet_plant("lost leading zero", "certificate number differs", lambda p: p["accreditations"][0].update(certificate_number="255.01"))
    packet_plant("wrong page", "not on page", lambda p: method(p, "rubber")["scope"].update(page=9))
    packet_plant("page outside document", "does not exist", lambda p: method(p, "rubber")["scope"].update(page=99))
    packet_plant("wrong host", "own domain", lambda p: method(p, "plastic")["offer"].update(host_org_id="ORG-001480"))
    packet_plant("equipment of another line", "equipment EQP", lambda p: method(p, "Differential scanning calorimetry")["offer"].update(equipment_id="EQP-000003"))
    packet_plant("equipment of another host", "equipment belongs to another host",
                 lambda p: method(p, "Differential scanning calorimetry")["offer"].update(host_org_id="ORG-000029"))
    packet_plant("code on the generic ACE offer", "does not hold the standard code", lambda p: method(p, "rubber-generic").update(standard_code="ASTM D638"))
    packet_plant("scope for a method with no code", "no standard code", lambda p: method(p, "rubber-generic").update(
        scope=dict(source="ar", page=10, material="", restrictions="", fragments=["ASTM D638 Tensile Properties of Plastics"])))
    packet_plant("quote fragment with access not stated", "Request a Quote", lambda p: method(p, "Air permeability")["offer"].update(access_mode="not_stated"))
    packet_plant("fee for service with no quote fragment", "Request a Quote", lambda p: method(p, "Air permeability")["offer"]["fragments"].pop())
    expect("quote invitation removed from the page text", "locator not on page 0: Request a Quote",
           lambda: verify(packet, {**texts, "np": {0: texts["np"][0].replace("Request a Quote", "")}}, ctx, tree))
    scope_only = dict(host_org_id="ORG-000029", site_id="", material="Rubber", restrictions="", program_id="", equipment_id="",
                      access_mode="not_stated", fragments=["ASTM D624 Tear Strength of Conventional Vulcanized Rubber and Thermoplastic Elastomers"])

    def service_from_scope(p, source):  # one real offer is replaced, so the row count stays 15
        method(p, "Electrical conductivity").pop("offer")
        method(p, "D624")["offer"] = dict(scope_only, source=source)
    packet_plant("service inferred from a scope-only method", "never inferred from a scope", lambda p: service_from_scope(p, "ar"))
    packet_plant("scope wording passed off as a host page", "locator not on page 0", lambda p: service_from_scope(p, "pl"))
    packet_plant("material broader than the page", "is not stated in its provider fragments", lambda p: method(p, "rubber")["offer"].update(material="Rubber and plastics"))
    packet_plant("host-wide material clause dropped", "is not stated in its provider fragments", lambda p: method(p, "Differential scanning calorimetry")["offer"]["fragments"].__setitem__(
        0, "National Polymer Innovation Center (NPIC) offers a full suite of advanced characterization and testing services"))
    packet_plant("printed exclusion weakened", "drops the printed exclusion", lambda p: method(p, "plastic")["offer"].update(restrictions="Some listings exclude elongation at yield."))
    packet_plant("printed modulus dropped", "drops the printed measurement modulus", lambda p: method(p, "iso-plastic")["offer"].update(restrictions="Hot or cold."))
    packet_plant("printed elongation dropped", "drops the printed measurement elongation", lambda p: method(p, "rubber")["offer"].update(restrictions="Tensile and modulus."))
    packet_plant("contact in a locator", "contact data", lambda p: method(p, "film")["offer"]["fragments"].append("write to a@b.org"))
    tree_plant("scope method swapped", "field method_id", lambda t: t["accreditation_scope_methods"][0].update(method_id="TST-000002"))
    tree_plant("scope qualifier changed", "field restrictions", lambda t: t["accreditation_scope_methods"][1].update(restrictions="Method B only"))
    tree_plant("collapsed suffix", "field standard_code", lambda t: t["test_methods"][1].update(standard_code="ASTM D412-16"))
    tree_plant("offer moved to a site", "field site_id", lambda t: t["lab_test_offerings"][0].update(site_id="SITE-000028"))
    tree_plant("link to another program", "field program_id", lambda t: t["lab_test_offerings"][8].update(program_id="PROG-000001"))
    tree_plant("leading zero lost in the tree", "field certificate_number", lambda t: t["lab_accreditations"][0].update(certificate_number="255.01"))
    tree_plant("extra offering row", "lab_test_offerings: 16 rows", lambda t: t["lab_test_offerings"].append(dict(t["lab_test_offerings"][0], offering_id="LTO-000016")))
    tree_plant("scope row dropped", "accreditation_scope_methods: 17 rows", lambda t: t["accreditation_scope_methods"].pop())
    tree_plant("source link changed", "field source_ref", lambda t: t["lab_test_offerings"][0].update(source_ref="https://ardl.com/other/"))

    def changed_hash():
        read_sources(packet, inputs, lambda f: reader(f) + b"\n")
    expect("changed hash", "sha256 of", changed_hash)

    def missing_input():
        def gone(f):
            raise FileNotFoundError(f)
        read_sources(packet, inputs, gone)
    expect("missing input", "missing input", missing_input)
    expect("unpinned input", "not pinned", lambda: read_sources(packet, {}, reader))
    raw_in, raw_pk = (git("show", f"HEAD:{TASK}/{n}").stdout for n in ("INPUTS.sha256", "packet.json"))
    expect("changed packet bytes", "packet.json differs", lambda: load_pinned(raw_in, raw_pk.replace(b'"ASTM D638"', b'"ASTM D639"', 1)))
    expect("changed inputs bytes", "INPUTS.sha256 differs", lambda: load_pinned(raw_in + b"\n", raw_pk))
    expect("duplicate JSON key", "duplicate JSON key", lambda: json.loads(b'{"a": 1, "a": 2}', object_pairs_hook=no_duplicates))
    expect("duplicate CSV header", "duplicate or blank column", lambda: read_csv("a,a\n1,2\n"))
    expect("blank CSV column", "duplicate or blank column", lambda: read_csv("a,\n1,2\n"))
    def extra_column():
        errs = L.check({**{t: (L.FIELDS[t], []) for t in IDS}, "test_methods": (L.FIELDS["test_methods"] + ["x"], [])}, {}, {}, {}, [])
        errs and fail(errs[0])
    expect("extra CSV column", "header does not match", extra_column)
    return caught


def load_pinned(inputs_raw, packet_raw):
    for name, raw, pin in (("INPUTS.sha256", inputs_raw, INPUTS_SHA256), ("packet.json", packet_raw, PACKET_SHA256)):
        if hashlib.sha256(raw).hexdigest() != pin:  # pinned before parsing: a coupled CSV and packet edit cannot pass
            fail(f"{name} differs from the reviewed bytes pinned in check.py")
    return ({ln.split("  ", 1)[1]: ln.split("  ", 1)[0] for ln in inputs_raw.decode().splitlines() if ln},
            json.loads(packet_raw, object_pairs_hook=no_duplicates))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--saved", type=Path)
    ap.add_argument("--store", type=Path)
    ap.add_argument("--base", default=BASE)
    a = ap.parse_args()
    if not re.fullmatch(r"[0-9a-f]{40}", a.base):
        fail("--base must be a full 40-character commit SHA")
    if bool(a.saved) == bool(a.store):
        print("NOT INSPECTED: give exactly one of --saved DIR or --store PATH (no network, no default)", file=sys.stderr)
        raise SystemExit(2)
    folder = a.saved if a.saved else a.store / "raw" / "lab-finder" / "2026-12-14"

    def reader(f):
        return (folder / f).read_bytes()
    dirty = git("status", "--porcelain", "--untracked-files=all", "--", "data", TASK, *DEPS).stdout
    if dirty:
        fail("dirty tree under data/, the task folder or the scripts it runs:\n" + dirty.decode())
    bad = [ln for ln in git("ls-tree", "-r", "HEAD", "--", "data", TASK, *DEPS).stdout.decode().splitlines()
           if ln.split()[0] not in ("100644", "100755")]
    if bad:
        fail("non-regular file mode: " + bad[0])
    inputs, packet = load_pinned(*(git("show", f"HEAD:{TASK}/{n}").stdout for n in ("INPUTS.sha256", "packet.json")))
    ctx = context("HEAD")
    texts = read_sources(packet, inputs, reader)
    print(f"sources: {len(texts)} files, sha256 equals the packet pin and INPUTS.sha256 for each")
    tree = tree_rows("HEAD")
    verify(packet, texts, ctx, tree)
    n = {t: len(r) for t, r in tree.items()}
    print(f"locators and full fields: {n} rows replay from the packet; validator rules pass")
    base_names = set(git("ls-tree", "--name-only", a.base, "data/").stdout.decode().split())
    for t in IDS:
        if f"data/{t}.csv" in base_names and read_csv(show(a.base, f"data/{t}.csv"))[1]:
            fail(f"{t} already holds rows at {a.base}: this check assumes IDs start at 000001")
    changed = git("diff", "--name-only", a.base, "HEAD", "--", "data").stdout.decode().split()
    if sorted(changed) != sorted(f"data/{t}.csv" for t in IDS):
        fail(f"data files changed since {a.base}: {changed}")
    base_all = git("diff", "--numstat", a.base, "HEAD", "--", "data").stdout.decode().split("\n")
    if any(ln and ln.split("\t")[1] != "0" for ln in base_all):
        fail("a data row was removed or changed since the base: " + str(base_all))
    print(f"loss against {a.base}: only the four new tables changed, no line removed")
    got = plants(packet, texts, ctx, tree, inputs, reader)
    print(f"plants caught: {len(got)} ({', '.join(got)})")
    v = subprocess.run([sys.executable, "-B", str(ROOT / "scripts" / "validate.py")], capture_output=True, text=True, cwd=ROOT)
    if v.returncode or "OK — validation passed." not in v.stdout:
        fail("scripts/validate.py: " + v.stdout[-400:])
    print("scripts/validate.py: OK")
    print("OK: lab finder pilot replays")


if __name__ == "__main__":
    main()
