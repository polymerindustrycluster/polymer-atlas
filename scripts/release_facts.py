#!/usr/bin/env python3
"""Read the saved page of each new fact before the daily release, and take out of data/facts/ what the site may not show yet (owner ruling 2026-12-29).

binding-gate checks a new fact's proof but leaves the page itself to this script. A page that does not answer waits for the
next day. A fact whose page lacks its quote stays out until it is repaired. When more than 1 in 20 of the pages that answered
lack a quote, and at least three do, the release stops and the site of the day before stays up.

release.json on the site lists the facts whose pages were read; they are not read again. Run it on a clean checkout that
builds the site and is then thrown away: it rewrites data/facts/.
"""
import argparse, hashlib, json, re, subprocess, sys, time, urllib.error, urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import check_evidence_binding as gate  # noqa: E402
import facts  # noqa: E402

SITE = "https://polymerindustrycluster.github.io/polymer-atlas/"


def read_before(site):
    """Map each earlier reading to its reason for exclusion, or the empty string for a pass."""
    try:
        with urllib.request.urlopen(site + "release.json", timeout=60) as answer:
            state = json.load(answer)
    except urllib.error.HTTPError as e:
        if e.code == 404:
            e.close()
            return {}
        raise
    if (not isinstance(state, dict) or state.get("site") != site
            or not re.fullmatch("[0-9a-f]{40}", str(state.get("commit")))
            or not all(isinstance(state.get(k), list) for k in ("read", "rejected"))
            or not all(isinstance(state.get(k), dict) for k in ("waiting", "left_out"))):
        raise ValueError("not an Atlas release.json")
    before, seen = {}, set(state["waiting"])
    for group in ("read", "rejected"):
        for key in state[group]:
            if not isinstance(key, str) or not re.fullmatch(r"FCT-[0-9A-F]{12} [0-9a-f]{16}", key):
                raise ValueError("invalid reading in release.json")
            eid = key.split()[0]
            why = state["left_out"].get(eid, "")
            if eid in seen or not isinstance(why, str) or bool(why) != (group == "rejected"):
                raise ValueError("conflicting reading in release.json")
            before[key] = why
            seen.add(eid)
    return before


def judge(root, before, fetch):
    """Keep earlier readings, but count only pages that answered today for the stop rule."""
    evidence, links = facts.as_evidence(facts.texts(root))
    archive = {a["evidence_id"]: a for a in links}
    gate.TREE = root
    idx, folders, pages = gate.Index.load(None), {}, {}
    read, rejected, waiting, lacking, answered, bad = set(), set(), {}, {}, set(), set()

    def once(url):
        nonlocal inspected
        if url not in pages:
            try:
                pages[url] = fetch(url)
            except Exception as e:
                pages[url] = e
        if isinstance(pages[url], Exception):
            raise pages[url]
        inspected = True
        answered.add(url)
        return pages[url]
    for e in evidence:
        eid, folder = e["evidence_id"], gate.label_folder(e["created_by"])
        if not gate.page_waits(eid, archive.get(eid)):
            continue  # read before its merge
        if folder not in folders:
            proofs, problems = gate.load_proof_file(folder, gate.tasks_file(None, f"tasks/{folder}/BINDING_PROOF.csv") or b"")
            folders[folder] = ({} if problems else proofs), gate.builder_family(gate.tasks_file(None, f"tasks/{folder}/README.md"))
        proofs, builder = folders[folder]
        if eid not in proofs:
            lacking[eid] = "no proof line"
            continue
        proof = proofs[eid][1]
        if not gate.ARCHIVE_RE.fullmatch(proof["capture"]):
            lacking[eid] = "proof must name the saved copy"
            continue
        key = f"{eid} " + hashlib.sha256(json.dumps([gate.claim_sha256(e), *proof.values()]).encode()).hexdigest()[:16]
        inspected = False
        why = gate.proof_problem(proof, e, idx, idx, archive[eid], gate.proof_date(e["observed_date"]), builder, once, later=key in before)
        if why and not inspected:
            if why.startswith("could not inspect capture"):
                waiting[eid] = why
            else:
                lacking[eid] = why
            continue
        if not inspected:
            why = before[key]  # No pass without bytes or an earlier reading.
        if why:
            lacking[eid] = why
            rejected.add(key)
            if inspected:
                bad.add(proof["capture"])
        else:
            read.add(key)
    return read, rejected, waiting, lacking, len(answered), len(bad)


def leave_out(root, ids):
    for path, text in facts.texts(root).items():
        if path != facts.FORMS_FILE:
            facts.write_table(root / path, facts.COLS, [[f[c] for c in facts.COLS] for f in facts.parse(path, text, facts.COLS) if facts.fact_id(f) not in ids])


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--tree", type=Path, default=facts.ROOT)
    ap.add_argument("--out", type=Path, required=True, help="where to write release.json")
    ap.add_argument("--minutes", type=int, default=240, help="stop asking for pages after this long; the rest waits")
    a = ap.parse_args(argv)
    end = time.monotonic() + 60 * a.minutes

    def wait(seconds):
        if time.monotonic() + seconds >= end:
            raise TimeoutError("no time left today")
        time.sleep(seconds)

    fetch = gate.paced(gate.fetch_url, wait)

    def in_time(url):
        if time.monotonic() >= end:
            raise TimeoutError("no time left today")
        return fetch(url)
    read, rejected, waiting, lacking, answered, bad = judge(a.tree.resolve(), read_before(SITE), in_time)
    print(f"{len(read)} new facts have a page that was read and holds their quote; {len(waiting)} wait for a page; {len(lacking)} are left out")
    for name, held in (("waits", waiting), ("left out", lacking)):
        for eid, why in sorted(held.items()):
            print(f"- {name}: {eid}: {why}")
    if bad >= 3 and bad * 20 > answered:
        print(f"STOP: {bad} of the {answered} pages that answered lack a quote. The site of the day before stays up.")
        return 1
    leave_out(a.tree, waiting.keys() | lacking.keys())
    commit = subprocess.run(["git", "-C", str(a.tree), "rev-parse", "HEAD"], capture_output=True, text=True, check=True).stdout.strip()
    a.out.parent.mkdir(parents=True, exist_ok=True)
    a.out.write_text(json.dumps(dict(site=SITE, commit=commit, read=sorted(read), rejected=sorted(rejected), waiting=waiting, left_out=lacking), indent=0))
    return 0


if __name__ == "__main__":
    sys.exit(main())
