#!/usr/bin/env python3
"""Replay the nine market values and compare the whole tree with the pinned base.

    python3 -I check.py                     fetch the five archived pages and four live pages with the declared transport
    python3 -I check.py --saved DIR         offline: DIR holds ORG-NNNNNN-capture.bin/.json and -live.bin/.json
    python3 -I check.py ... --binding-gate  also run the binding gate on the committed tree
"""
import argparse, copy
from collections import Counter
from datetime import date
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
import build  # noqa: E402
from build import ROOT, HERE, DAY, gate, value_basis, require, git, parse, key  # noqa: E402

BASIS = "data/value_basis.csv"
QUEUE = "tasks/QUEUE.md"


def expect(name, needle, fn):
    try:
        fn()
    except SystemExit as e:
        require(needle in str(e), f"plant '{name}' failed for another reason: {e}")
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


def plants(base, inp, srcs, strict):
    run = lambda i=inp, s=srcs: build.plan(base, i, s, strict)  # noqa: E731
    def edit(fn):
        i = copy.deepcopy(inp)
        fn(i)
        return run(i)
    def cand(i, o, **kw):
        [r.update(kw) for r in i["CANDIDATES"] if r["owner"] == o]
    expect("bad quote", "once at its offset", lambda: edit(lambda i: cand(i, "ORG-000641", quote="This quote is absent from the pinned capture.")))
    expect("one reader", "needs both readers", lambda: edit(lambda i: i["READS"].remove(next(r for r in i["READS"] if "Claude" in r["reader_family"]))))
    expect("same-family readers", "needs both readers", lambda: edit(lambda i: [r.update(reader_family="Codex (OpenAI)") for r in i["READS"]]))
    expect("unknown tag", "outside MARKETS", lambda: run(rename(inp, ("ORG-000177", "food_processing_foodservice"), ("ORG-000177", "made_up_market"))))
    expect("value already held", "already held", lambda: run(rename(inp, ("ORG-000513", "agriculture"), ("ORG-000513", "aerospace_defense"))))
    expect("foreign domain", "outside the owner's domain", lambda: edit(lambda i: cand(i, "ORG-000641", url="https://unrelated.example/")))
    expect("held owner as a pair", "holds must be exactly", lambda: edit(lambda i: i["HELD"].pop()))
    swapped = dict(srcs, **{"ORG-000250": srcs["ORG-000641"], "ORG-000641": srcs["ORG-000250"]})
    expect("swapped sources", "differ from the pinned sha256", lambda: run(inp, swapped))
    expect("missing source", "archive bytes missing", lambda: run(inp, dict(srcs, **{"ORG-000142": (None, None)})))
    text = gate.capture_text(srcs["ORG-000177"][0])
    twice = next(text[i:i + 30] for i in range(len(text) - 30) if text.count(text[i:i + 30]) > 1)
    expect("quote twice", "once at its offset", lambda: edit(lambda i: cand(i, "ORG-000177", quote=twice, quote_offset=str(text.index(twice)))))
    expect("live quote gone", "live quote is not once", lambda: run(inp, dict(srcs, **{"ORG-000177": (srcs["ORG-000177"][0], b"<p>changed</p>")})))
    print("Planted defects: 11/11 caught")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--saved", type=Path)
    ap.add_argument("--binding-gate", action="store_true")
    a = ap.parse_args()
    base, inp = build.base_ref(), build.load_inputs()
    srcs = build.saved_sources(a.saved, inp["CANDIDATES"]) if a.saved else build.fresh_sources(inp["CANDIDATES"])
    data, packet, evidence, proofs, links, basis = build.plan(base, inp, srcs, bool(a.saved))
    # the whole tree: every planned file equals the working tree, and nothing else changed
    for p, b in {**data, **{str((HERE / n).relative_to(ROOT)): b for n, b in packet.items()}}.items():
        require((ROOT / p).read_bytes() == b, f"{p}: differs from the reconstruction")
    prefix = str(HERE.relative_to(ROOT)) + "/"
    changed = set(git("diff", "--name-only", base).decode().split()) | set(git("ls-files", "--others", "--exclude-standard").decode().split())
    changed = {p for p in changed if not p.startswith("skills/")}
    allowed = set(data) | {BASIS, QUEUE}
    require(set(data) | {BASIS, QUEUE} <= changed | {QUEUE} and all(p in allowed or p.startswith(prefix) for p in changed), f"unexpected changed paths: {sorted(changed - allowed)[:5]}")
    stat = git("diff", "--numstat", base, "--", QUEUE).decode().split()
    require(not stat or stat[1] == "0", "QUEUE.md lost a line")
    for p in data:  # loss: nothing in the base disappears except the five organization rows
        before, after = (Counter(tuple(r.values()) for r in parse(b)[1]) for b in (git("show", f"{base}:{p}"), (ROOT / p).read_bytes()))
        lost = before - after
        require(len(lost) == (5 if p == "data/organizations_OH.csv" else 0), f"{p}: rows lost: {len(lost)}")
    old = {r["org_id"]: r for r in parse(git("show", f"{base}:data/organizations_OH.csv"))[1]}
    new = {r["org_id"]: r for r in parse((ROOT / "data/organizations_OH.csv").read_bytes())[1]}
    for o in build.HELD_OWNERS:
        require(old[o] == new[o], f"{o}: held owner changed")
    for o in {r["owner"] for r in inp["CANDIDATES"]}:
        diff = {k for k in old[o] if old[o][k] != new[o][k]}
        require(diff == {"markets_served"}, f"{o}: changed columns {diff}")
    # generated basis: base rows plus nine stated rows, nothing else
    rows = sorted(list(parse(git("show", f"{base}:{BASIS}"))[1]) + basis, key=value_basis.KEY)
    require((ROOT / BASIS).read_bytes() == value_basis.render(rows).encode(), "value_basis.csv is not base + nine stated rows")
    problems, _ = value_basis.check()
    require(not problems, f"basis generation differs: {problems[:3]}")
    # the binding gate's own judgement of every row, with the pinned archive bytes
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
    plants(base, inp, srcs, bool(a.saved))
    if a.binding_gate:
        require(not git("status", "--porcelain", "--", "data/", prefix.rstrip("/")), "commit the checked data and packet first")
        head = git("rev-parse", "HEAD").decode().strip()
        merge = git("commit-tree", f"{head}^{{tree}}", "-p", base, "-p", head, "-m", "Local binding gate replay").decode().strip()
        gate.fetch_url = fetch
        rc = gate.main(["--new-since", base, "--head", merge, "--pr-head", head])
        if rc:
            raise SystemExit(rc)
    print(f"PASS: 9 pairs on 5 owners, {len(evidence)} evidence rows and links, 9 stated basis rows, whole-tree delta, loss 0")


if __name__ == "__main__":
    main()
