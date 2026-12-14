#!/usr/bin/env python3
"""Replay the fourteen market values and compare the whole tree with the pinned base.

    python3 -I check.py                     fetch the six live pages and seven archived pages with the declared transport
    python3 -I check.py --saved DIR         offline: DIR holds ORG-NNNNNN-capture.bin/.json and -live.bin/.json
    python3 -I check.py ... --binding-gate  also run the binding gate on the committed tree
"""
import argparse, copy, json, shutil, tempfile
from collections import Counter
from datetime import date
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
import build  # noqa: E402
from build import ROOT, HERE, DAY, gate, value_basis, require, git, parse, key, base_blob  # noqa: E402

BASIS, QUEUE = "data/value_basis.csv", "tasks/QUEUE.md"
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
    def live(o, data):
        return dict(srcs, **{o: (srcs[o][0], data)})
    expect("bad quote", "once at its offset", lambda: edit(lambda i: cand(i, "ORG-000641", quote="This quote is absent from the pinned capture.")))
    expect("one reader", "needs both readers", lambda: edit(lambda i: i["READS"].remove(next(r for r in i["READS"] if "Claude" in r["reader_family"]))))
    expect("same-family readers", "needs both readers", lambda: edit(lambda i: [r.update(reader_family="Codex (OpenAI)") for r in i["READS"]]))
    expect("unknown tag", "outside MARKETS", lambda: run(rename(inp, ("ORG-000177", "food_processing_foodservice"), ("ORG-000177", "made_up_market"))))
    expect("value already held", "already held", lambda: run(rename(inp, ("ORG-000513", "agriculture"), ("ORG-000513", "aerospace_defense"))))
    expect("foreign domain", "outside the owner's domain", lambda: edit(lambda i: cand(i, "ORG-000641", url="https://unrelated.example/")))
    expect("citation differs within owner", "differ within the owner", lambda: edit(lambda i: cand(i, "ORG-000250", only="agriculture", capture_date="2026-05-18")))
    expect("short pair list", "fourteen unique pairs", lambda: edit(lambda i: i["SPEC"].pop()))
    expect("swapped sources", "differ from the pinned sha256", lambda: run(inp, dict(srcs, **{"ORG-000250": srcs["ORG-000641"], "ORG-000641": srcs["ORG-000250"]})))
    expect("missing source", "archive bytes missing", lambda: run(inp, dict(srcs, **{"ORG-000142": (None, None)})))
    expect("orphan reading", "orphan", lambda: edit(lambda i: i["READS"].append(dict(i["READS"][0], value="dental"))))
    expect("blank reading", "blank cell", lambda: edit(lambda i: i["READS"][0].update(reading="")))
    expect("archive-only owner added", "exactly Nordson", lambda: edit(lambda i: cand(i, "ORG-000177", live_offset="", live_text_sha256="")))
    def shape():
        with tempfile.TemporaryDirectory() as d:
            f = Path(d) / "SPEC.csv"
            f.write_text("owner,value\nORG-000142,agriculture,extra\n")
            build.read_csv(f, ["owner", "value"])
    expect("extra cell", "missing or extra cell", shape)
    text = gate.capture_text(srcs["ORG-000177"][0])
    twice = next(text[i:i + 30] for i in range(len(text) - 30) if text.count(text[i:i + 30]) > 1)
    expect("quote twice", "once at its offset", lambda: edit(lambda i: cand(i, "ORG-000177", quote=twice, quote_offset=str(text.index(twice)))))
    expect("live quote gone", "live quote is not once", lambda: run(inp, live("ORG-000177", b"<p>changed</p>")))
    expect("live hash wrong", "live text differs", lambda: edit(lambda i: cand(i, "ORG-000641", live_text_sha256="0" * 64)))
    expect("live offset wrong", "live text differs", lambda: edit(lambda i: cand(i, "ORG-000177", live_offset="1")))
    q0 = next(c for c in inp["CANDIDATES"] if c["owner"] == "ORG-000177")["quote"][:25].encode()
    raw = srcs["ORG-000177"][1]
    require(raw.count(q0) == 1, "context plant needs the quote start once in the live bytes")
    expect("changed live context", "live text differs", lambda: run(inp, live("ORG-000177", raw.replace(q0, b"Extra words here. " + q0))))
    def heading(raw, quote):  # the quote's paragraph becomes a heading; the extracted text stays the same
        marker = b"plays a vital role in the"
        require(raw.count(marker) == 1 and quote.encode().startswith(b"Paramont"), "heading plant needs the Paramont paragraph once")
        pos = raw.index(marker)
        a, end = raw.rfind(b"<p", 0, pos), raw.index(b"</p>", pos)
        out = raw[:a] + b"<h2>" + raw[raw.index(b">", a) + 1:end] + b"</h2>" + raw[end + 4:]
        require(a >= 0 and gate.capture_text(out) == gate.capture_text(raw), "heading plant must keep the extracted text")
        return out
    pq = next(c for c in inp["CANDIDATES"] if key(c) == ("ORG-001027", "food_processing_foodservice"))["quote"]
    h_arch = heading(srcs["ORG-001027"][0], pq)
    expect("heading-only archive", "only in a heading", lambda: build.plan(
        base, (lambda i: (cand(i, "ORG-001027", capture_sha256=build.sha(h_arch)), i)[1])(copy.deepcopy(inp)), dict(srcs, **{"ORG-001027": (h_arch, srcs["ORG-001027"][1])})))
    expect("heading-only live", "only in a heading", lambda: run(inp, live("ORG-001027", heading(srcs["ORG-001027"][1], pq))))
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
        expect("Nordson live receipt missing", "receipt missing", lambda: receipts(lambda t: (t / "ORG-000142-live.json").unlink()))
        expect("Nordson receipt not HTTP 403", "HTTP 403", lambda: receipts(jedit("ORG-000142-live.json", error="capture returned HTTP 500")))
        expect("Nordson receipt wrong url", "receipt url", lambda: receipts(jedit("ORG-000142-live.json", url="https://nordson.com/")))
        expect("live observed in the future", "not observed", lambda: receipts(jedit("ORG-000177-live.json", observed="2027-01-01T00:00:00+00:00")))
        expect("observed without a time zone", "not observed", lambda: receipts(jedit("ORG-000177-live.json", observed="2026-12-14T16:16:14")))
        expect("error and digest together", "receipt fields", lambda: receipts(jedit("ORG-000177-live.json", error="capture returned HTTP 403")))
        def prepend(name, pair):  # a repeated key with the genuine value last
            def run_(t):
                f = t / name
                f.write_text(f.read_text().replace("{", "{" + pair + ", ", 1))
            return run_
        expect("Nordson receipt repeats error", "repeated key", lambda: receipts(prepend("ORG-000142-live.json", '"error": "capture returned HTTP 200"')))
        expect("capture receipt repeats sha256", "repeated key", lambda: receipts(prepend("ORG-000177-capture.json", '"sha256": "' + "0" * 64 + '"')))
        expect("receipt edited within the day", "manifest pin", lambda: receipts(jedit("ORG-000177-live.json", observed="2026-12-14T16:16:15.000000+00:00")))
    print(f"Planted defects: {len(CAUGHT)}/{len(CAUGHT)} caught")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--saved", type=Path)
    ap.add_argument("--binding-gate", action="store_true")
    a = ap.parse_args()
    base, inp = build.base_ref(), build.load_inputs()
    srcs = build.saved_sources(a.saved, inp["CANDIDATES"]) if a.saved else build.fresh_sources(inp["CANDIDATES"])
    data, packet, evidence, proofs, links, basis = build.plan(base, inp, srcs)
    for p, b in {**data, **{str((HERE / n).relative_to(ROOT)): b for n, b in packet.items()}}.items():
        require((ROOT / p).read_bytes() == b, f"{p}: differs from the reconstruction")
    # whole tree against the pinned base: tracked changes must all be planned; only untracked skills/ is ignored
    prefix = str(HERE.relative_to(ROOT)) + "/"
    tracked = set(git("diff", "--name-only", base).decode().split())
    untracked = {p for p in git("ls-files", "--others", "--exclude-standard").decode().split() if not p.startswith("skills/")}
    allowed = set(data) | {BASIS, QUEUE}
    require((set(data) | {BASIS, QUEUE}) <= tracked | untracked | {QUEUE}, "a planned path is unchanged")
    stray = sorted(p for p in tracked | untracked if p not in allowed and not p.startswith(prefix))
    require(not stray, f"unexpected changed paths: {stray[:5]}")
    queue = git("diff", base, "--", QUEUE).decode()
    require("claimed:atlas-1214-markets" in (ROOT / QUEUE).read_text() and "claimed:atlas-1214-markets" in queue, "the QUEUE claim is missing")
    require(not [l for l in queue.splitlines() if l.startswith("-") and not l.startswith("---")], "QUEUE.md lost a line")
    for p in data:  # loss: only the seven organization rows leave, and seven return
        before, after = (Counter(tuple(r.values()) for r in parse(b)[1]) for b in (base_blob(base, p), (ROOT / p).read_bytes()))
        want = 7 if p == "data/organizations_OH.csv" else 0
        require(len(before - after) == want and len(after - before) == (want or len(after - before)), f"{p}: rows lost {len(before - after)}")
    old = {r["org_id"]: r for r in parse(base_blob(base, "data/organizations_OH.csv"))[1]}
    new = {r["org_id"]: r for r in parse((ROOT / "data/organizations_OH.csv").read_bytes())[1]}
    first = set()
    for o in {r["owner"] for r in inp["CANDIDATES"]}:
        require({k for k in old[o] if old[o][k] != new[o][k]} == {"markets_served"}, f"{o}: a column other than markets_served changed")
        was = set(old[o]["markets_served"].split(";")) - {""}
        require(was <= set(new[o]["markets_served"].split(";")), f"{o}: a held value left")
        if not was:
            first.add(o)
    rows = sorted(list(parse(base_blob(base, BASIS))[1]) + basis, key=value_basis.KEY)
    require((ROOT / BASIS).read_bytes() == value_basis.render(rows).encode(), "value_basis.csv is not base + fourteen stated rows")
    problems, _ = value_basis.check()
    require(not problems, f"basis generation differs: {problems[:3]}")
    idx, bidx = gate.Index.load(), gate.Index.load(base)
    builder = gate.builder_family((HERE / "README.md").read_bytes())
    require(builder == "anthropic", "README must name the builder's family")
    cap = {c["capture"]: srcs[c["owner"]][0] for c in inp["CANDIDATES"]}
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
    print(f"PASS: 14 pairs on 7 owners ({len(first)} first-coverage owners, {7 - len(first)} adding to held values), {len(evidence)} evidence rows and links, 14 stated basis rows, whole-tree delta, loss 0")


if __name__ == "__main__":
    main()
