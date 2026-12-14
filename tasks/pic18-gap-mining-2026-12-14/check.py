#!/usr/bin/env python3
"""Replay the twenty-one company values and compare the whole tree with the pinned base.

    python3 -IB check.py                    fetch the eleven archived pages and their live pages with the declared transport
    python3 -IB check.py --saved DIR        offline: DIR holds the 22 pinned ORG-NNNNNN-HASH-capture/-live .bin/.json receipts and nothing else named ORG-*
    python3 -IB check.py ... --binding-gate also run the binding gate on the committed tree (`git commit-tree` writes one temporary, unreferenced Git object; no ref or file changes)
"""
import argparse, ast, copy, json, re, shutil, tempfile
from collections import Counter
from datetime import date
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
import build  # noqa: E402
from build import ROOT, HERE, DAY, gate, value_basis, require, git, parse, base_blob  # noqa: E402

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


def rows_of(inp, o, v=None):
    return [r for r in inp["CANDIDATES"] if r["owner"] == o and (v is None or r["value"] == v)]


def plants(base, inp, srcs, saved):
    run = lambda i=inp, s=srcs: build.plan(base, i, s)  # noqa: E731
    def edit(fn):
        i = copy.deepcopy(inp)
        fn(i)
        return run(i)
    def cand(i, o, v=None, **kw):
        [r.update(kw) for r in rows_of(i, o, v)]
    def retag(o, old, new):
        i = copy.deepcopy(inp)
        for n in ("SPEC", "CANDIDATES", "READS"):
            [r.update(value=new) for r in i[n] if r["owner"] == o and r["value"] == old]
        return run(i)
    def stem(o, v=None):
        return rows_of(inp, o, v)[0]["stem"]
    def src(o, v, **kw):  # one page's bytes replaced (archive and/or live), pins left as they were
        s = dict(srcs)
        a, l = srcs[stem(o, v)]
        s[stem(o, v)] = (kw.get("arch", a), kw.get("live", l))
        return s
    expect("bad quote", "once at its offset", lambda: edit(lambda i: cand(i, "ORG-000189", quote="This quote is absent from the pinned capture.")))
    expect("one reader", "needs both readers", lambda: edit(lambda i: i["READS"].remove(next(r for r in i["READS"] if "Claude" in r["reader_family"]))))
    expect("same-family readers", "needs both readers", lambda: edit(lambda i: [r.update(reader_family="Codex (OpenAI)") for r in i["READS"]]))
    expect("unknown tag", "vocabulary", lambda: retag("ORG-000600", "aerospace_defense", "made_up_market"))
    expect("tag substituted for another (abs to pvc)", "needs one of", lambda: retag("ORG-000148", "abs", "pvc"))
    expect("tag with no scope word (toys_sporting_goods)", "needs one of", lambda: retag("ORG-000600", "aerospace_defense", "toys_sporting_goods"))
    expect("value already held on the company", "already held on the company", lambda: retag("ORG-000600", "aerospace_defense", "marine"))
    expect("value already held on a site", "already held on a site", lambda: retag("ORG-000189", "rv_powersports_trailers", "marine"))
    expect("foreign domain", "outside the owner's domain", lambda: edit(lambda i: cand(i, "ORG-000189", url="https://unrelated.example/")))
    expect("live page not the cited page", "must be the cited page", lambda: edit(lambda i: cand(i, "ORG-000189", live_url="https://unrelated.example/")))
    expect("citation differs within a page", "differ within a page", lambda: edit(lambda i: cand(i, "ORG-000148", "abs", capture_date="2026-05-18")))
    expect("short pair list", "twenty-one unique pairs", lambda: edit(lambda i: i["SPEC"].pop()))
    expect("held-back pair added (Akron Belting nylon)", "twenty-one unique pairs", lambda: edit(lambda i: i["SPEC"].append(dict(owner="ORG-001630", field="materials", value="nylon_pa"))))
    expect("swapped sources", "differ from the pinned sha256", lambda: run(inp, dict(srcs, **{stem("ORG-000600"): srcs[stem("ORG-000189")], stem("ORG-000189"): srcs[stem("ORG-000600")]})))
    expect("missing archive", "archive bytes missing", lambda: run(inp, src("ORG-000600", None, arch=None)))
    expect("missing live", "live page missing", lambda: run(inp, src("ORG-000600", None, live=None)))
    expect("orphan reading", "orphan", lambda: edit(lambda i: i["READS"].append(dict(i["READS"][0], value="dental"))))
    expect("blank reading", "blank cell", lambda: edit(lambda i: i["READS"][0].update(reading="")))
    def shape():
        with tempfile.TemporaryDirectory() as d:
            f = Path(d) / "SPEC.csv"
            f.write_text("owner,field,value\nORG-000037,markets_served,agriculture,extra\n")
            build.read_csv(f, ["owner", "field", "value"])
    expect("extra cell", "missing or extra cell", shape)
    # live page: the live offset and the pinned live text; the live raw bytes must be one of the observed responses (build.LIVE_RAW), and the extracted text and quote are pinned too
    q = rows_of(inp, "ORG-000600")[0]
    live = srcs[q["stem"]][1]
    expect("live quote gone", "live quote is not once", lambda: run(inp, src("ORG-000600", None, live=b"<p>changed</p>")))
    expect("live hash wrong", "live text differs", lambda: edit(lambda i: cand(i, "ORG-000600", live_text_sha256="0" * 64)))
    expect("live offset wrong", "live text differs", lambda: edit(lambda i: cand(i, "ORG-000600", live_offset="1")))
    cut = q["quote"][:25].encode()
    require(live.count(cut) == 1, "context plant needs the quote start once in the live bytes")
    expect("changed live context", "live text differs", lambda: run(inp, src("ORG-000600", None, live=live.replace(cut, b"Extra words here. " + cut))))
    expect("live bytes with a new comment (same text)", "complete raw responses", lambda: run(inp, src("ORG-000600", None, live=live + b"<!-- a fresh live page may differ in raw bytes -->")))
    require(len(build.LIVE_RAW) == 11 and sum(len(v) for v in build.LIVE_RAW.values()) == 19 and {c["live_url"] for c in inp["CANDIDATES"]} == set(build.LIVE_RAW), "LIVE_RAW must hold 11 urls and 19 observed responses")
    for o, old, bad in (("ORG-000189", b"RV", b'<span style="text-decoration:line-through">RV</span>'),
                        ("ORG-000480", b"delivers", b'<span aria-hidden="true" class="notice-header">no longer </span>delivers'),
                        ("ORG-001817", b"<em>Die Cutting: </em>", b'<em>Die Cutting: </em><span aria-hidden="true">We no longer offer the adhesive option described below. </span>')):
        lv = srcs[stem(o)][1]
        require(lv.count(old) == 1 and gate.capture_text(lv.replace(old, bad)) == gate.capture_text(lv), f"{o}: the live plant must keep the extracted text")
        expect(f"{o}: live page edited where the readings cannot see it", "complete raw responses", lambda: run(inp, src(o, None, live=lv.replace(old, bad))))
    def wrapped(raw, qb, head, tail):
        out = raw.replace(qb, head + qb + tail)
        require(out != raw and gate.capture_text(out) == gate.capture_text(raw), "the plant must keep the extracted text")
        return out
    def with_arch(o, v, raw):
        i = copy.deepcopy(inp)
        cand(i, o, capture_sha256=build.sha(raw))
        return build.plan(base, i, src(o, v, arch=raw))
    done = 0
    for c in inp["CANDIDATES"]:
        qb, (arch, lv) = c["quote"].encode(), srcs[c["stem"]]
        if arch.count(qb) != 1 or lv.count(qb) != 1 or done:
            continue
        done = 1
        o, v = c["owner"], c["value"]
        expect(f"heading-only archive ({o})", "only in a heading", lambda: with_arch(o, v, wrapped(arch, qb, b"<h2>", b"</h2>")))
        expect(f"heading-only live ({o})", "only in a heading", lambda: run(inp, src(o, v, live=wrapped(lv, qb, b"<h2>", b"</h2>"))))
        for name, attr in (("trailing space", b'role="heading " aria-level="2"'), ("tab", b'role="heading\t" aria-level="2"'), ("second token", b'role="presentation  heading" aria-level="2"'), ("capitals", b'role="HEADING"')):
            w = wrapped(lv, qb, b"<span " + attr + b">", b"</span>")
            require(build.in_body(w, c["quote"], Legacy), f"{name}: the plant must pass the first commit's heading test")
            expect(f"role heading, {name} (live)", "only in a heading", lambda: run(inp, src(o, v, live=w)))
    require(done, "no heading plant ran")
    # scope cues: each plant breaks the one thing its cue reads
    def cue(o, v, quote=None, text=None, off=None):
        c = dict(rows_of(inp, o, v)[0])
        c["quote"] = quote or c["quote"]
        build.cue(c, text if text is not None else gate.capture_text(srcs[c["stem"]][0]), int(c["quote_offset"]) if off is None else off)
    def page(o, v=None):
        return gate.capture_text(srcs[stem(o, v)][0])
    def qt(o, v):
        return rows_of(inp, o, v)[0]["quote"]
    expect("Akron Belting: no 'In-stock belting types include:' before the list", "scope cue", lambda: cue("ORG-001630", "pvc", text=page("ORG-001630").replace("In-stock belting types include:", "Belting we carry:")))
    expect("Akron Belting: quote without PVC Belting", "scope cue", lambda: cue("ORG-001630", "pvc", quote=qt("ORG-001630", "pvc").replace("PVC Belting", "PVC Tape")))
    expect("Akron Belting: nylon core read as a material", "no scope cue", lambda: retag("ORG-001630", "pvc", "nylon_pa"))
    expect("WV: no Products heading before the resin list", "scope cue", lambda: cue("ORG-000148", "abs", text=page("ORG-000148").replace("Products Nylon,", "Services Nylon,")))
    expect("WV: resins named only in a menu, not under Products", "scope cue", lambda: cue("ORG-000148", "nylon_pa", quote="Pre-colored, glass-filled, nylon and custom-compounded."))
    expect("ARDL calendering is not in the packet", "unique pairs", lambda: edit(lambda i: i["SPEC"].append(dict(owner="ORG-000029", field="processes", value="calendering"))))
    expect("GBSA: no Industries we serve heading before the list", "scope cue", lambda: cue("ORG-000189", "rv_powersports_trailers", text=page("ORG-000189").replace("Industries we serve", "Our partners")))
    expect("GBSA: RV inferred from another segment", "needs one of", lambda: cue("ORG-000189", "rv_powersports_trailers", quote=qt("ORG-000189", "rv_powersports_trailers").replace("RV", "Marine")))
    expect("G2: adhesive outside the Die Cutting paragraph", "scope cue", lambda: cue("ORG-001817", "adhesives_sealants", text=page("ORG-001817").replace("Die Cutting:", "Other work:")))
    expect("Next Generation: quote not about those it serves", "scope cue", lambda: cue("ORG-000041", "plastics_rubber_processors", quote=qt("ORG-000041", "plastics_rubber_processors").replace("serves", "sells to")))
    expect("Technoform: aircraft dropped", "needs one of", lambda: cue("ORG-000600", "aerospace_defense", quote=qt("ORG-000600", "aerospace_defense").replace("aircraft", "automobile")))
    expect("Laird: quote not led by the stock sentence", "scope cue", lambda: cue("ORG-000059", "pvc", quote="Maybe " + qt("ORG-000059", "pvc")))
    # a second reading (deleted text dropped, aria-hidden text kept) must still hold the quote: two fresh-page false greens found in review round 1
    for o, old, bad in (("ORG-000189", b"RV", b"<del>RV</del>"), ("ORG-000189", b"RV", b"<s>RV</s>"), ("ORG-000480", b"delivers", b'<span aria-hidden="true">no longer </span>delivers')):
        arch, lv = srcs[stem(o)]
        for raw in (arch, lv):
            require(raw.count(old) == 1, f"{o}: the plant needs {old!r} once in the page bytes")
            require(gate.capture_text(raw.replace(old, bad)) == gate.capture_text(raw), f"{o}: the plant must keep the extracted text")
        expect(f"{o}: live page with {bad[:22]!r}", "deleted text is dropped", lambda: run(inp, src(o, None, live=lv.replace(old, bad))))
        expect(f"{o}: archive with {bad[:22]!r}", "deleted text is dropped", lambda: with_arch(o, None, arch.replace(old, bad)))
    # holds: holds.csv counts, field-only holds are named, and the two unrelated line-card collisions are excepted by exact line only
    old_pattern = r"(HELD|REMOVALS|NEGATIVES|WITHDRAW)[^/]*\.csv$"
    require(not re.search(old_pattern, "tasks/x/holds.csv", re.I) and build.is_hold_file("tasks/x/holds.csv") and build.is_hold_file("tasks/x/HOLDS.csv") and not build.is_hold_file("tasks/x/inputs.csv"), "holds.csv must be scanned, which the old pattern missed")
    def with_holds(path, line):
        keep = build.hold_files
        build.hold_files = lambda b: ((path, (line,)),)
        try:
            return run()
        finally:
            build.hold_files = keep
    for path, line in sorted(build.COLLISIONS):
        o = line.split(",")[0]
        v = next(r["value"] for r in inp["SPEC"] if r["owner"] == o and r["value"] in line)
        with_holds(path, line)  # must pass: the exact unrelated line is excepted
        expect(f"edited collision line ({o} {v})", "prior hold or withdrawal", lambda: with_holds(path, line + " edited"))
    expect("literal hold in a holds.csv", "prior hold or withdrawal", lambda: with_holds("tasks/x/holds.csv", "ORG-000600,markets_served,STILL_UNCERTAIN,aerospace_defense"))
    expect("literal hold with the value in another file name", "prior hold or withdrawal", lambda: with_holds("tasks/x/HOLDS.csv", "ORG-000189,rv_powersports_trailers,held"))
    expect("field-only hold on a claimed owner and field", "unacknowledged field-only hold", lambda: with_holds("tasks/x/holds.csv", "ORG-000600,markets_served,STILL_UNCERTAIN,held"))
    expect("Next Generation field-only hold in an unlisted file", "unacknowledged field-only hold", lambda: with_holds("tasks/x/holds.csv", "ORG-000041,markets_served,STILL_UNCERTAIN,held"))
    with_holds(next(iter(build.FIELD_HOLDS[("ORG-000041", "markets_served")])), "ORG-000041,markets_served,STILL_UNCERTAIN,held")  # must pass: the /our-story/ narrative is the settling fact
    with_holds("tasks/x/holds.csv", "ORG-001817,markets_served,STILL_UNCERTAIN,held,https://g2materials.com/")  # must pass: G2's hold is on markets, and "g2materials" in a URL is not a materials cell
    require(set(build.field_only_holds(base, "ORG-000041", "markets_served", "plastics_rubber_processors")) == set(build.FIELD_HOLDS[("ORG-000041", "markets_served")]), "the real field-only holds on Next Generation differ from the acknowledged list")
    require(not build.field_only_holds(base, "ORG-001817", "materials", "adhesives_sealants"), "G2 has a real field-only materials hold")
    # ids: the retired ones are never reused
    def reissue():
        keep = build.ISSUED
        build.ISSUED = ["EVD-483515"] + keep[1:]  # a retired id handed out again
        try:
            run()
        finally:
            build.ISSUED = keep
    expect("a retired id reissued", "evidence ids differ", reissue)
    # baseline and folder
    want = build.expected_baseline(base)
    expect("baseline entry kept", "baseline differs", lambda: build.check_baseline(base, base_blob(base, build.BASELINE)))
    expect("baseline: another entry also removed", "baseline differs", lambda: build.check_baseline(base, want.replace(b'   "ORG-001643",\n', b"", 1)))
    expect("baseline: unrelated byte change", "baseline differs", lambda: build.check_baseline(base, want.replace(b"Grandfathered", b"grandfathered", 1)))
    expect("stray file in the packet folder", "packet folder differs", lambda: build.check_packet(build.packet_names() + ["UNPLANNED.md"]))
    expect("file nested in the packet folder", "packet folder differs", lambda: build.check_packet(build.packet_names() + ["sub/READS.csv"]))
    expect("packet file missing", "packet folder differs", lambda: build.check_packet(build.packet_names()[1:]))
    if saved:
        s0, s1 = stem("ORG-000600"), stem("ORG-000189")
        def receipts(mut):
            with tempfile.TemporaryDirectory() as t:
                for f in Path(saved).glob("ORG-*-*.*"):
                    shutil.copy(f, t)
                mut(Path(t))
                build.saved_sources(t, inp["CANDIDATES"])
        def jedit(name, **kw):
            return lambda t: (t / name).write_text(json.dumps(dict(json.loads((t / name).read_text()), **kw)))
        def prepend(name, pair):  # a repeated key with the genuine value last
            return lambda t: (t / name).write_text((t / name).read_text().replace("{", "{" + pair + ", ", 1))
        def swap(t):  # two whole receipt pairs swapped by name: each file is genuine, each name is wrong
            for k in ("-capture.json", "-capture.bin"):
                a, b = t / (s0 + k), t / (s1 + k)
                x = a.read_bytes()
                a.write_bytes(b.read_bytes())
                b.write_bytes(x)
        expect("capture receipt missing", "receipt files differ", lambda: receipts(lambda t: (t / f"{s0}-capture.json").unlink()))
        expect("live bytes missing", "receipt files differ", lambda: receipts(lambda t: (t / f"{s0}-live.bin").unlink()))
        expect("unexpected extra file named for an owner", "receipt files differ", lambda: receipts(lambda t: (t / "ORG-009999-x-capture.bin").write_bytes(b"x")))
        expect("capture receipt wrong url", "receipt url", lambda: receipts(jedit(f"{s0}-capture.json", url="https://web.archive.org/web/20261123165157id_/https://wvintl.com/x")))
        expect("live receipt wrong url", "receipt url", lambda: receipts(jedit(f"{s0}-live.json", url="https://wvintl.com/x")))
        expect("live observed in the future", "not observed", lambda: receipts(jedit(f"{s0}-live.json", observed="2027-01-01T00:00:00+00:00")))
        expect("observed without a time zone", "not observed", lambda: receipts(jedit(f"{s0}-live.json", observed="2026-12-14T16:16:14")))
        expect("observed on another day", "not observed", lambda: receipts(jedit(f"{s1}-capture.json", observed="2026-12-13T23:59:59+00:00")))
        expect("receipt gains a field", "receipt fields", lambda: receipts(jedit(f"{s1}-capture.json", error="HTTP 403")))
        expect("receipt loses a field", "receipt fields", lambda: receipts(lambda t: (t / f"{s1}-live.json").write_text(json.dumps({k: v for k, v in json.loads((t / f"{s1}-live.json").read_text()).items() if k != "observed"}))))
        expect("capture receipt repeats sha256", "repeated key", lambda: receipts(prepend(f"{s0}-capture.json", '"sha256": "' + "0" * 64 + '"')))
        expect("capture bytes changed", "differ from their receipt", lambda: receipts(lambda t: (t / f"{s0}-capture.bin").write_bytes((t / f"{s0}-capture.bin").read_bytes() + b" ")))
        expect("live bytes changed", "differ from their receipt", lambda: receipts(lambda t: (t / f"{s0}-live.bin").write_bytes((t / f"{s0}-live.bin").read_bytes() + b" ")))
        expect("receipt reformatted but same content", "pinned sha256", lambda: receipts(lambda t: (t / f"{s0}-capture.json").write_text(json.dumps(json.loads((t / f"{s0}-capture.json").read_text()), indent=1))))
        expect("receipt pairs swapped by name", "receipt url", lambda: receipts(swap))
    print(f"Planted defects: {len(CAUGHT)}/{len(CAUGHT)} caught")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--saved", type=Path)
    ap.add_argument("--binding-gate", action="store_true")
    a = ap.parse_args()
    for n in ("build.py", "check.py"):  # tests are explicit raises, so -O changes nothing; prove there is no assert statement
        require(not any(isinstance(x, ast.Assert) for x in ast.walk(ast.parse((HERE / n).read_text()))), f"{n} contains an assert statement")
    base, inp = build.base_ref(), build.load_inputs()
    srcs = build.saved_sources(a.saved, inp["CANDIDATES"]) if a.saved else build.fresh_sources(inp["CANDIDATES"])
    data, packet, evidence, proofs, links, basis = build.plan(base, inp, srcs)
    for p, b in {**data, **{str((HERE / n).relative_to(ROOT)): b for n, b in packet.items()}}.items():
        require((ROOT / p).read_bytes() == b, f"{p}: differs from the reconstruction")
    ids = [e["evidence_id"] for e in evidence]
    require(ids == build.ISSUED and len(ids) == 21 and not set(ids) & {"EVD-483494", "EVD-483499", "EVD-483515"}, "evidence ids must run EVD-483516 to EVD-483536, above the retired EVD-483494, EVD-483499 and EVD-483515")
    # whole tree against the pinned base: tracked changes must all be planned; only untracked skills/ is ignored
    prefix = str(HERE.relative_to(ROOT)) + "/"
    tracked = set(git("diff", "--name-only", base).decode().split())
    untracked = {p for p in git("ls-files", "--others", "--exclude-standard").decode().split() if not p.startswith("skills/")}
    allowed = set(data) | {BASIS, QUEUE, build.BASELINE}
    require((set(data) | {BASIS, QUEUE}) <= tracked | untracked | {QUEUE}, "a planned path is unchanged")
    require(build.BASELINE in tracked, "the baseline line is not removed")
    build.check_baseline(base, (ROOT / build.BASELINE).read_bytes())
    build.check_packet(build.packet_names())
    stray = sorted(p for p in tracked | untracked if p not in allowed and not p.startswith(prefix))
    require(not stray, f"unexpected changed paths: {stray[:5]}")
    queue = git("diff", base, "--", QUEUE).decode()
    require("claimed:atlas-1214-gap" in (ROOT / QUEUE).read_text() and "claimed:atlas-1214-gap" in queue, "the QUEUE claim is missing")
    require(not [l for l in queue.splitlines() if l.startswith("-") and not l.startswith("---")], "QUEUE.md lost a line")
    for p in data:  # loss: only the changed organization rows leave (9 Ohio, 1 NC, 1 TX), and the same number return
        before, after = (Counter(tuple(r.values()) for r in parse(b)[1]) for b in (base_blob(base, p), (ROOT / p).read_bytes()))
        want = {"data/organizations_OH.csv": 9, "data/organizations_NC.csv": 1, "data/organizations_TX.csv": 1}.get(p, 0)
        require(len(before - after) == want and len(after - before) == (want or len(after - before)), f"{p}: rows lost {len(before - after)}")
    old = {r["org_id"]: r for p in data if "/organizations_" in p for r in parse(base_blob(base, p))[1]}
    new = {r["org_id"]: r for p in data if "/organizations_" in p for r in parse((ROOT / p).read_bytes())[1]}
    blank = 0
    for o in sorted({r["owner"] for r in inp["CANDIDATES"]}):
        mine = [r for r in inp["CANDIDATES"] if r["owner"] == o]
        fields = {r["field"] for r in mine}
        require({k for k in old[o] if old[o][k] != new[o][k]} == fields, f"{o}: a column other than the claimed fields changed")
        for f in fields:
            was, now = [t for t in old[o][f].split(";") if t], [t for t in new[o][f].split(";") if t]
            require(set(was) <= set(now) and set(now) - set(was) == {r["value"] for r in mine if r["field"] == f}, f"{o}: {f} differs from held values plus the claimed values")
            blank += not was
    rows = sorted(list(parse(base_blob(base, BASIS))[1]) + basis, key=value_basis.KEY)
    require(len(basis) == 4 and (ROOT / BASIS).read_bytes() == value_basis.render(rows).encode(), "value_basis.csv is not base + four stated rows")
    problems, _ = value_basis.check()
    require(not problems, f"basis generation differs: {problems[:3]}")
    idx, bidx = gate.Index.load(), gate.Index.load(base)
    builder = gate.builder_family((HERE / "README.md").read_bytes())
    require(builder == "anthropic", "README must name the builder's family")
    cap = {c["capture"]: srcs[c["stem"]][0] for c in inp["CANDIDATES"]}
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
    counts = Counter(r["field"] for r in inp["CANDIDATES"])
    print(f"PASS: {len(evidence)} values on {len({r['owner'] for r in inp['CANDIDATES']})} owners and {len({r['stem'] for r in inp['CANDIDATES']})} pages ({counts['markets_served']} markets, {counts['materials']} materials, {counts['processes']} process), {blank} fill a blank company field, {len(links)} evidence rows and links, {len(basis)} stated basis rows, one baseline line, ten-file packet folder, whole-tree delta, loss 0")


if __name__ == "__main__":
    main()
