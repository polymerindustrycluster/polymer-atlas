#!/usr/bin/env python3
"""Replay the twelve market values and compare the whole tree with the pinned base.

    python3 -IB check.py                    fetch the five archived pages with the declared transport
    python3 -IB check.py --saved DIR        offline: DIR holds the five pinned ORG-NNNNNN-capture .bin/.json receipts and nothing else named ORG-*
    python3 -IB check.py ... --binding-gate   in binding mode `git commit-tree` writes one temporary, unreferenced Git object; no ref or file changes  also run the binding gate on the committed tree
"""
import argparse, ast, copy, json, shutil, tempfile
from collections import Counter
from datetime import date
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
import build  # noqa: E402
from build import ROOT, HERE, DAY, gate, value_basis, require, git, parse, key, base_blob  # noqa: E402

BASIS, QUEUE = "data/value_basis.csv", "tasks/QUEUE.md"


class Legacy(gate._Text):  # the heading test of the first commit: a literal role match
    SKIP = build.Body.SKIP
    SKIP_ROLES = build.Body.SKIP_ROLES
CAUGHT = []


def expect(name, needle, fn):
    try:
        fn()
    except SystemExit as e:
        require(needle in str(e), f"plant '{name}' failed for another reason: {e}")
        CAUGHT.append(name)
        print("Plant caught:", name)
        return
    raise SystemExit("missed plant: " + name)


def rename(inp, old, new):
    inp = copy.deepcopy(inp)
    for n in ("SPEC", "CANDIDATES", "READS"):
        for r in inp[n]:
            if key(r) == old:
                r["value"] = new[1]
    return inp


def plants(base, inp, srcs, saved):
    run = lambda i=inp, s=srcs: build.plan(base, i, s)  # noqa: E731
    def edit(fn):
        i = copy.deepcopy(inp)
        fn(i)
        return run(i)
    def cand(i, o, only=None, **kw):
        [r.update(kw) for r in i["CANDIDATES"] if r["owner"] == o and (only is None or r["value"] == only)]
    def with_src(o, raw, **kw):  # a changed page for one owner, its pin updated to match
        i = copy.deepcopy(inp)
        cand(i, o, capture_sha256=build.sha(raw), **kw)
        return build.plan(base, i, dict(srcs, **{o: raw}))
    def owner(i, old, new):
        for n in ("SPEC", "CANDIDATES", "READS"):
            [r.update(owner=new) for r in i[n] if r["owner"] == old]
    def retag(o, old, new):
        i = copy.deepcopy(inp)
        for n in ("SPEC", "CANDIDATES", "READS"):
            [r.update(value=new) for r in i[n] if key(r) == (o, old)]
        return run(i)
    expect("bad quote", "once at its offset", lambda: edit(lambda i: cand(i, "ORG-001591", quote="This quote is absent from the pinned capture.")))
    expect("one reader", "needs both readers", lambda: edit(lambda i: i["READS"].remove(next(r for r in i["READS"] if "Claude" in r["reader_family"]))))
    expect("same-family readers", "needs both readers", lambda: edit(lambda i: [r.update(reader_family="Codex (OpenAI)") for r in i["READS"]]))
    expect("unknown tag", "outside MARKETS", lambda: retag("ORG-000391", "water_wastewater", "made_up_market"))
    class Anything(set):  # equals any site-market set, so the plant reaches the organization-cell test
        __eq__ = lambda self, other: True  # noqa: E731
    def holder():
        build.SITE_HELD = {**{k: v for k, v in held.items() if k != "ORG-001591"}, "ORG-000513": Anything()}
        try:
            edit(lambda i: owner(i, "ORG-001591", "ORG-000513"))
        finally:
            build.SITE_HELD = held
    held = build.SITE_HELD
    expect("owner already holds markets", "holds markets already", holder)
    expect("foreign domain", "outside the owner's domain", lambda: edit(lambda i: cand(i, "ORG-001591", url="https://unrelated.example/")))
    expect("citation differs within owner", "differ within the owner", lambda: edit(lambda i: cand(i, "ORG-000358", only="dental", capture_date="2026-05-18")))
    expect("short pair list", "twelve unique pairs", lambda: edit(lambda i: i["SPEC"].pop()))
    expect("extra pair (food tag on Poly Source)", "twelve unique pairs", lambda: edit(lambda i: i["SPEC"].append(dict(owner="ORG-000505", value="food_processing_foodservice"))))
    expect("swapped sources", "differ from the pinned sha256", lambda: run(inp, dict(srcs, **{"ORG-000391": srcs["ORG-000515"], "ORG-000515": srcs["ORG-000391"]})))
    expect("missing source", "archive bytes missing", lambda: run(inp, dict(srcs, **{"ORG-000358": None})))
    expect("orphan reading", "orphan", lambda: edit(lambda i: i["READS"].append(dict(i["READS"][0], value="water_wastewater"))))
    expect("blank reading", "blank cell", lambda: edit(lambda i: i["READS"][0].update(reading="")))
    def shape():
        with tempfile.TemporaryDirectory() as d:
            f = Path(d) / "SPEC.csv"
            f.write_text("owner,value\nORG-000358,agriculture,extra\n")
            build.read_csv(f, ["owner", "value"])
    expect("extra cell", "missing or extra cell", shape)
    # EVD-483494, ORG-000515 furniture_office: "Furniture/Furnishings" does not say office
    def furniture():  # the unsupported pair in place of another tag on the same quote
        i = copy.deepcopy(inp)
        for n in ("SPEC", "CANDIDATES", "READS"):
            [r.update(value="furniture_office") for r in i[n] if key(r) == ("ORG-000515", "medical_healthcare_general")]
        return i
    rule = build.NEEDS_WORD
    build.NEEDS_WORD = {}
    try:
        build.plan(base, furniture(), srcs)  # the old false pass: without the rule the unsupported pair builds
    finally:
        build.NEEDS_WORD = rule
    expect("furniture_office in place of another tag", "needs the word 'office'", lambda: build.plan(base, furniture(), srcs))
    expect("furniture_office reintroduced as a thirteenth pair", "twelve unique pairs", lambda: edit(lambda i: i["SPEC"].append(dict(owner="ORG-000515", value="furniture_office"))))
    def reissue():
        keep = build.RETIRED
        build.RETIRED = set()
        try:
            run()
        finally:
            build.RETIRED = keep
    expect("retired id reissued to the next row", "evidence ids differ", reissue)
    # first coverage at every level: the planned site markets are exact
    held = build.SITE_HELD
    def site(o, want):
        build.SITE_HELD = dict(held, **{o: want})
        try:
            run()
        finally:
            build.SITE_HELD = held
    expect("Grafix site gains a market", "first-coverage plan", lambda: site("ORG-000358", {"dental"}))
    expect("JACO site claim repeats a new tag", "first-coverage plan", lambda: site("ORG-000391", {"aerospace_defense"}))
    expect("Precision Foam site claim lost", "first-coverage plan", lambda: site("ORG-000515", set()))
    # one-quote pages: wrap the quote in a heading or a heading role
    def wrapped(o, value, head, tail):
        q = next(c for c in inp["CANDIDATES"] if key(c) == (o, value))["quote"].encode()
        raw = srcs[o]
        require(raw.count(q) == 1, f"{o}: wrapping plant needs the quote once in the bytes")
        out = raw.replace(q, head + q + tail)
        require(gate.capture_text(out) == gate.capture_text(raw), f"{o}: the plant must keep the extracted text")
        return out, q
    for o, v in (("ORG-000358", "dental"), ("ORG-000391", "water_wastewater"), ("ORG-000505", "plastics_rubber_processors"), ("ORG-001591", "plastics_rubber_processors")):
        try:
            h, _ = wrapped(o, v, b"<h2>", b"</h2>")
        except SystemExit:
            continue
        expect(f"heading-only {o}", "only in a heading", lambda: with_src(o, h))
    for o, v in (("ORG-000358", "dental"), ("ORG-000505", "plastics_rubber_processors"), ("ORG-001591", "plastics_rubber_processors")):
        q = next(c for c in inp["CANDIDATES"] if key(c) == (o, v))["quote"].encode()
        if srcs[o].count(q) != 1:
            continue
        for name, attr in (("trailing space", b'role="heading " aria-level="2"'), ("tab", b'role="heading\t" aria-level="2"'),
                           ("second token", b'role="presentation  heading" aria-level="2"'), ("capitals", b'role="HEADING"')):
            w = srcs[o].replace(q, b"<span " + attr + b">" + q + b"</span>")
            require(gate.capture_text(w) == gate.capture_text(srcs[o]), f"{name}: the plant must keep the extracted text")
            require(build.in_body(w, q.decode(), Legacy), f"{name}: the plant must pass the first commit's heading test")
            expect(f"role heading, {name} ({o})", "only in a heading", lambda: with_src(o, w))
        break
    require(any(n.startswith("role heading") for n in CAUGHT), "no role-heading plant ran")
    # scope controls
    pf = srcs["ORG-000515"]
    apps = "Automotive Interiors Automotive Pieces Parts Furniture Foams Case Inserts Foam Cushioning Energy Absorbing Foam Die Cut Foam Parts Foam End Caps"
    require(build.column_under(pf, "Industries") == next(c for c in inp["CANDIDATES"] if c["owner"] == "ORG-000515")["quote"], "the industries column is not the quote")
    require(build.column_under(pf, "Applications") == apps, "the applications column is not what the table shows")
    def pf_apps():
        i = copy.deepcopy(inp)
        t = gate.capture_text(pf)
        cand(i, "ORG-000515", only="medical_healthcare_general", quote=apps, quote_offset=str(t.find(apps)))
        return run(i)
    expect("Precision Foam: applications column in place of industries", "industries column", pf_apps)
    ps = gate.capture_text(srcs["ORG-000505"])
    fq = "A major food processor was having difficulties finding a company that could recycle millions of lbs. of flexible packaging film waste from 30 processing sites across the United States."
    def ps_food():
        i = copy.deepcopy(inp)
        cand(i, "ORG-000505", quote=fq, quote_offset=str(ps.find(fq)))
        return run(i)
    expect("Poly Source: the food processor's supplier case", "not a customer case", ps_food)
    t = gate.capture_text(srcs["ORG-001591"])
    wq = next(c for c in inp["CANDIDATES"] if c["owner"] == "ORG-001591")
    expect("Winsell: quote without the customers' wording", "customers' wording", lambda: build.cue("ORG-001591", t.replace("Our Customers Say", "Our Clients Say"), int(wq["quote_offset"]), wq["quote"], srcs["ORG-001591"]))
    # baseline and folder
    want = build.expected_baseline(base)
    expect("baseline entries kept", "baseline differs", lambda: build.check_baseline(base, base_blob(base, build.BASELINE)))
    expect("baseline: only one entry removed", "baseline differs", lambda: build.check_baseline(base, base_blob(base, build.BASELINE).replace(b'   "ORG-000505",\n', b"", 1)))
    expect("baseline: another entry also removed", "baseline differs", lambda: build.check_baseline(base, want.replace(b'   "ORG-001643",\n', b"", 1)))
    expect("baseline: unrelated byte change", "baseline differs", lambda: build.check_baseline(base, want.replace(b"Grandfathered", b"grandfathered", 1)))
    expect("stray file in the packet folder", "packet folder differs", lambda: build.check_packet(build.packet_names() + ["UNPLANNED.md"]))
    expect("file nested in the packet folder", "packet folder differs", lambda: build.check_packet(build.packet_names() + ["sub/READS.csv"]))
    expect("packet file missing", "packet folder differs", lambda: build.check_packet(build.packet_names()[1:]))
    if saved:
        def receipts(mut):
            with tempfile.TemporaryDirectory() as t:
                for f in Path(saved).glob("ORG-*-*.*"):
                    shutil.copy(f, t)
                mut(Path(t))
                build.saved_sources(t, inp["CANDIDATES"])
        def jedit(name, **kw):
            def run_(t):
                f = t / name
                f.write_text(json.dumps(dict(json.loads(f.read_text()), **kw)))
            return run_
        expect("capture receipt missing", "receipt files differ", lambda: receipts(lambda t: (t / "ORG-000505-capture.json").unlink()))
        expect("capture bytes missing", "receipt files differ", lambda: receipts(lambda t: (t / "ORG-000515-capture.bin").unlink()))
        expect("unexpected live receipt", "receipt files differ", lambda: receipts(lambda t: shutil.copy(t / "ORG-001591-capture.json", t / "ORG-001591-live.json")))
        expect("unexpected extra file named for an owner", "receipt files differ", lambda: receipts(lambda t: (t / "ORG-009999-capture.bin").write_bytes(b"x")))
        expect("capture receipt wrong url", "receipt url", lambda: receipts(jedit("ORG-000358-capture.json", url="https://web.archive.org/web/20261022234407id_/https://www.grafixplastics.com/x")))
        expect("observed in the future", "not observed", lambda: receipts(jedit("ORG-000391-capture.json", observed="2027-01-01T00:00:00+00:00")))
        expect("observed without a time zone", "not observed", lambda: receipts(jedit("ORG-000391-capture.json", observed="2026-12-14T16:16:14")))
        expect("observed on another day", "not observed", lambda: receipts(jedit("ORG-000505-capture.json", observed="2026-12-13T23:59:59+00:00")))
        expect("receipt gains a field", "receipt fields", lambda: receipts(jedit("ORG-001591-capture.json", error="capture returned HTTP 403")))
        expect("receipt loses a field", "receipt fields", lambda: receipts(lambda t: (t / "ORG-000515-capture.json").write_text(json.dumps({k: v for k, v in json.loads((t / "ORG-000515-capture.json").read_text()).items() if k != "observed"}))))
        def prepend(name, pair):  # a repeated key with the genuine value last
            def run_(t):
                f = t / name
                f.write_text(f.read_text().replace("{", "{" + pair + ", ", 1))
            return run_
        expect("capture receipt repeats sha256", "repeated key", lambda: receipts(prepend("ORG-000358-capture.json", '"sha256": "' + "0" * 64 + '"')))
        expect("capture bytes changed", "differ from their receipt", lambda: receipts(lambda t: (t / "ORG-000505-capture.bin").write_bytes((t / "ORG-000505-capture.bin").read_bytes() + b" ")))
        expect("receipt reformatted but same content", "pinned sha256", lambda: receipts(lambda t: (t / "ORG-001591-capture.json").write_text(json.dumps(json.loads((t / "ORG-001591-capture.json").read_text()), indent=1))))
        def swap(t):  # two whole receipt pairs swapped: each file is genuine, each name is wrong
            for k in (".json", ".bin"):
                a, b = t / ("ORG-000358-capture" + k), t / ("ORG-000391-capture" + k)
                x = a.read_bytes()
                a.write_bytes(b.read_bytes())
                b.write_bytes(x)
        expect("receipt pairs swapped by name", "capture receipt url", lambda: receipts(swap))
    print(f"Planted defects: {len(CAUGHT)}/{len(CAUGHT)} caught")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--saved", type=Path)
    ap.add_argument("--binding-gate", action="store_true")
    a = ap.parse_args()
    for n in ("build.py", "check.py"):  # tests are explicit raises, so -O changes nothing; prove there is no assert statement
        require(not any(isinstance(x, ast.Assert) for x in ast.walk(ast.parse((HERE / n).read_text()))), f"{n} contains an assert statement")
    readme = (HERE / "README.md").read_text()
    require("EVD-483494" in readme and "retired" in readme and "EVD-483494" in build.RETIRED, "README must retire EVD-483494")
    base, inp = build.base_ref(), build.load_inputs()
    srcs = build.saved_sources(a.saved, inp["CANDIDATES"]) if a.saved else build.fresh_sources(inp["CANDIDATES"])
    data, packet, evidence, proofs, links, basis = build.plan(base, inp, srcs)
    for p, b in {**data, **{str((HERE / n).relative_to(ROOT)): b for n, b in packet.items()}}.items():
        require((ROOT / p).read_bytes() == b, f"{p}: differs from the reconstruction")
    # whole tree against the pinned base: tracked changes must all be planned; only untracked skills/ is ignored
    prefix = str(HERE.relative_to(ROOT)) + "/"
    tracked = set(git("diff", "--name-only", base).decode().split())
    untracked = {p for p in git("ls-files", "--others", "--exclude-standard").decode().split() if not p.startswith("skills/")}
    allowed = set(data) | {BASIS, QUEUE, build.BASELINE}
    require((set(data) | {BASIS, QUEUE}) <= tracked | untracked | {QUEUE}, "a planned path is unchanged")
    require(build.BASELINE in tracked, "the baseline lines are not removed")
    build.check_baseline(base, (ROOT / build.BASELINE).read_bytes())
    build.check_packet(build.packet_names())
    stray = sorted(p for p in tracked | untracked if p not in allowed and not p.startswith(prefix))
    require(not stray, f"unexpected changed paths: {stray[:5]}")
    queue = git("diff", base, "--", QUEUE).decode()
    require("claimed:atlas-1214-market13" in (ROOT / QUEUE).read_text() and "claimed:atlas-1214-market13" in queue, "the QUEUE claim is missing")
    require(not [l for l in queue.splitlines() if l.startswith("-") and not l.startswith("---")], "QUEUE.md lost a line")
    for p in data:  # loss: only the five organization rows leave, and five return
        before, after = (Counter(tuple(r.values()) for r in parse(b)[1]) for b in (base_blob(base, p), (ROOT / p).read_bytes()))
        want = 5 if p == "data/organizations_OH.csv" else 0
        require(len(before - after) == want and len(after - before) == (want or len(after - before)), f"{p}: rows lost {len(before - after)}")
    old = {r["org_id"]: r for r in parse(base_blob(base, "data/organizations_OH.csv"))[1]}
    new = {r["org_id"]: r for r in parse((ROOT / "data/organizations_OH.csv").read_bytes())[1]}
    first = set()
    for o in {r["owner"] for r in inp["CANDIDATES"]}:
        require({k for k in old[o] if old[o][k] != new[o][k]} == {"markets_served"}, f"{o}: a column other than markets_served changed")
        was = set(old[o]["markets_served"].split(";")) - {""}
        require(was <= set(new[o]["markets_served"].split(";")), f"{o}: a held value left")
        require(not was, f"{o}: held markets before this packet")
        first.add(o)
    rows = sorted(list(parse(base_blob(base, BASIS))[1]) + basis, key=value_basis.KEY)
    require((ROOT / BASIS).read_bytes() == value_basis.render(rows).encode(), "value_basis.csv is not base + twelve stated rows")
    problems, _ = value_basis.check()
    require(not problems, f"basis generation differs: {problems[:3]}")
    idx, bidx = gate.Index.load(), gate.Index.load(base)
    builder = gate.builder_family((HERE / "README.md").read_bytes())
    require(builder == "anthropic", "README must name the builder's family")
    cap = {c["capture"]: srcs[c["owner"]] for c in inp["CANDIDATES"]}
    fetch = cap.__getitem__
    for ev, pr, ln in zip(evidence, proofs, links):
        require(gate.judge(ev, idx)[:2] == ("READ_REQUIRED", "mechanics_clear"), f"{ev['evidence_id']}: gate mechanics")
        problem = gate.proof_problem(pr, ev, idx, bidx, ln, date.fromisoformat(DAY), builder, fetch)
        require(not problem, f"{ev['evidence_id']}: {problem}")
    for bad in (dict(record_id="ORG-000641"), dict(quote_offset="1"), dict(reader_family="Claude Sonnet 5.5 (Anthropic)"), dict(capture_sha256="0" * 64), dict(verdict="REJECT")):
        require(gate.proof_problem(dict(proofs[0], **bad), evidence[0], idx, bidx, links[0], date.fromisoformat(DAY), builder, fetch), f"accepted altered {list(bad)}")
        print("Gate rejected altered", next(iter(bad)))
    plants(base, inp, srcs, a.saved)
    if a.binding_gate:
        require(not git("status", "--porcelain", "--", "data/", prefix.rstrip("/")), "commit the checked data and packet first")
        head = git("rev-parse", "HEAD").decode().strip()
        merge = git("commit-tree", f"{head}^{{tree}}", "-p", base, "-p", head, "-m", "Local binding gate replay").decode().strip()
        gate.fetch_url = fetch
        rc = gate.main(["--new-since", base, "--head", merge, "--pr-head", head])
        if rc:
            raise SystemExit(rc)
    print(f"PASS: 12 pairs on 5 owners ({len(first)} blank company fields, {len([o for o in first if not build.SITE_HELD[o]])} owners first at company and site level), {len(evidence)} evidence rows and links, 12 stated basis rows, two baseline lines, ten-file packet folder, whole-tree delta, loss 0")


if __name__ == "__main__":
    main()
