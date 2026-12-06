#!/usr/bin/env python3
"""check.py [BASE] -- the named check for the library directory band fill (SCHEMA §1 R13 source 5, §4.13; owner rulings 2026-12-04,
2026-12-05, 2026-12-06 14:33). Run: python3 -I -B tasks/band-fill-directory-2026-12-06/check.py

Judges the COMMIT: every file is read with `git show` from the repository top, as bytes; the binding gate and build.py are loaded from
`git archive HEAD`, never the working copy. Fails (exit 1) on an uncommitted or untracked file, any git stderr, a mode other than
100644 or 100755 anywhere in HEAD's tree or changed against BASE, and when:
  1. a file other than data/sites_OH.csv, data/evidence_sites_OH.csv, tasks/QUEUE.md (appended to only) or this folder changed;
  2. a changed site row differs from BASE in any cell but employee_band_site (blank to a band) and notes (BASE notes plus the
     BAND-SOURCE note), or a site with a band at BASE changed, or a planned fill left its row unchanged;
  3. an added evidence row is not SCHEMA §4.13's one form for its site, or an existing evidence row changed;
  4. the store row an added row cites cannot be read, or its company name, street, city or ZIP5 differ from the quote's, or its size
     range is not inside exactly one §4.4 band equal to the row's and the site's;
  5. main's binding gate (loaded from HEAD) does not pass each added row (judge, then directory_result, base and head);
  6. either shard is not byte for byte the BASE text plus the plan build.py re-derives (so a PASS pair left out, or a byte changed
     anywhere, fails); fills.csv, counts.json or CLAIMS_CHECKED.csv differ from that plan or from the changed cells;
  7. INPUTS.sha256 differs from the 18 exports in the store or from each snapshot's SHA256SUMS.
Prints counts, record ids and evidence ids only; never a quoted value. BASE defaults to base.json's `base`.
Limits: it cannot see a Data Axle row the store does not hold, files git ignores, or the owner's reading of a band."""
import atexit
import csv
import hashlib
import importlib.util
import io
import json
import re
import shutil
import subprocess
import sys
import tarfile
import tempfile
import traceback
from collections import Counter
from pathlib import Path

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
TOP = subprocess.run(["git", "rev-parse", "--show-toplevel"], cwd=HERE, capture_output=True, text=True, check=True).stdout.strip()
FOLDER = f"tasks/{HERE.name}/"
SITES, EVIDENCE = "data/sites_OH.csv", "data/evidence_sites_OH.csv"
LABEL = "claude-code band-fill-directory-2026-12-06"
BAD = []


def fail(code, msg):
    BAD.append(f"FAIL {code}: {msg}")


def git_bytes(*a):
    r = subprocess.run(["git", "-C", TOP, *a], capture_output=True)
    if r.returncode or r.stderr:
        raise RuntimeError(f"git {a[0]} exit {r.returncode} stderr {len(r.stderr)} bytes")
    return r.stdout


def git(*a):
    return git_bytes(*a).decode("utf-8")  # strict, no newline translation


def parse(text):
    return list(csv.DictReader(io.StringIO(text, newline="")))


def load_from_head():
    """(gate, build) as committed at HEAD, with their git root pointed at this repository."""
    tmp = tempfile.mkdtemp(prefix="bandfill-head-")
    atexit.register(shutil.rmtree, tmp, True)
    tarfile.open(fileobj=io.BytesIO(git_bytes("archive", "HEAD", "scripts/", FOLDER))).extractall(tmp, filter="data")
    sys.path.insert(0, f"{tmp}/scripts")
    import check_evidence_binding as gate
    spec = importlib.util.spec_from_file_location("band_fill_build", f"{tmp}/{FOLDER}build.py")
    build = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(build)
    for m in (gate, build):
        if not str(Path(m.__file__).resolve()).startswith(str(Path(tmp).resolve())):
            raise RuntimeError("the gate or build.py did not load from HEAD's archive")
    gate.ROOT = gate.TREE = Path(TOP)
    return gate, build


def band_table(gate):
    """[(band, lo, hi)] read from the band names alone (SCHEMA §4.4: 'a-b' and 'n+'), not from the gate's numbers."""
    out = []
    for name, *_ in gate.ATLAS_BANDS:
        lo, _, hi = name.partition("-") if not name.endswith("+") else (name[:-1], "", "")
        out.append((name, int(lo), int(hi) if hi else float("inf")))
    return out


def range_band(bands, rng):
    p = (rng or "").replace(",", "").split(" to ")
    if len(p) != 2 or not all(x.strip().isdigit() for x in p):
        return None
    lo, hi = int(p[0]), int(p[1])
    hit = [n for n, a, b in bands if a <= lo and hi <= b]
    return hit[0] if len(hit) == 1 else None


REF = re.compile(r"Data Axle U\.S\. Businesses \(library access, read ([0-9]{4}-[0-9]{2}-[0-9]{2}); raw/data-axle/([A-Za-z0-9_.-]+)/([A-Za-z0-9_.-]+) row ([1-9][0-9]*)\)")
DETAIL = re.compile(r"employee_band_site=([^;]+); directory location employee size range, band only; quote: company_name: ([^;]+); "
                    r"address: ([^;,]+?), ([^,;]+), OH ([0-9]{5})")


def main():
    if git("status", "--porcelain", "--untracked-files=all").strip():
        fail("tree_not_clean", "uncommitted or untracked files; this check judges the commit")
        return finish("")
    gate, build = load_from_head()
    base = sys.argv[1] if len(sys.argv) > 1 else json.loads(git("show", f"HEAD:{FOLDER}base.json"))["base"]
    if subprocess.run(["git", "-C", TOP, "merge-base", "--is-ancestor", base, "HEAD"], capture_output=True).returncode:
        fail("base", f"{base[:10]} is not an ancestor of HEAD")
        return finish(base)
    store_root = build.STORE / "raw/data-axle"
    bands = band_table(gate)

    # -- files and modes
    for line in git("ls-tree", "-r", "HEAD").splitlines():
        if line.split(" ", 1)[0] not in ("100644", "100755"):
            fail("mode", f"a tree entry is mode {line.split(' ', 1)[0]}")
    for line in git("diff", "--raw", "--no-renames", base, "HEAD").splitlines():
        meta, path = line.split("\t", 1)
        o, n = meta.split()[0].lstrip(":"), meta.split()[1]
        if o != n and "000000" not in (o, n):
            fail("mode_changed", path)
    for line in git("diff", "--name-status", "--no-renames", base, "HEAD").splitlines():
        st, path = line.split("\t", 1)
        if path.startswith(FOLDER) and st == "A" or (st, path) in (("M", SITES), ("M", EVIDENCE)):
            continue
        if (st, path) == ("M", "tasks/QUEUE.md"):
            if not git("show", f"HEAD:{path}").startswith(git("show", f"{base}:{path}")):
                fail("queue_edited", "tasks/QUEUE.md changed other than by appending")
            continue
        fail("file_scope", f"{st} {path}")

    # -- the plan, re-derived from the base tree and the store
    top = Path(TOP)
    plan = build.plan(top, base)
    fills = [{k: str(v) for k, v in f.items()} for f in plan["fills"]]
    counts = plan["counts"]
    if parse(git("show", f"HEAD:{FOLDER}fills.csv")) != fills:
        fail("fills_differ", "fills.csv differs from the plan re-derived from the base and the store")
    if json.loads(git("show", f"HEAD:{FOLDER}counts.json")) != counts:
        fail("counts_differ", "counts.json differs from the plan's counts")
    sites_text, ev_base, _ = build.patched(top, base, plan["fills"])
    ev_text = ev_base + build.serialize(None, [[e[k] for k in gate.EVIDENCE_HEADER] for e in plan["evidence"]])
    if git("show", f"HEAD:{SITES}") != sites_text:
        fail("sites_bytes", f"{SITES} is not the base plus the plan, byte for byte")
    if git("show", f"HEAD:{EVIDENCE}") != ev_text:
        fail("evidence_bytes", f"{EVIDENCE} is not the base plus the plan, byte for byte")

    # -- what changed, read from the two commits
    b_sites, h_sites = parse(git("show", f"{base}:{SITES}")), parse(git("show", f"HEAD:{SITES}"))
    b_ev, h_ev = parse(git("show", f"{base}:{EVIDENCE}")), parse(git("show", f"HEAD:{EVIDENCE}"))
    bag = lambda rows: Counter(tuple(r.items()) for r in rows)
    added_sites, removed_sites = bag(h_sites) - bag(b_sites), bag(b_sites) - bag(h_sites)
    old = {dict(t)["site_id"]: dict(t) for t in removed_sites.elements()}
    new = {dict(t)["site_id"]: dict(t) for t in added_sites.elements()}
    if sum(removed_sites.values()) != len(old) or sum(added_sites.values()) != len(new) or set(old) != set(new):
        fail("row_deleted_or_added", f"{SITES}: changed ids differ between base and head")
    if bag(b_ev) - bag(h_ev):
        fail("evidence_row_removed_or_edited", f"{EVIDENCE}: an existing row was deleted or edited")
    new_ev = {dict(t)["evidence_id"]: dict(t) for t in (bag(h_ev) - bag(b_ev)).elements()}
    planned = {f["site_id"]: f for f in fills}
    for sid in sorted(set(new) - set(planned)):
        fail("unplanned_change", sid)
        if old.get(sid, {}).get("employee_band_site", "").strip():
            fail("overwrite_nonblank_band", sid)
    for sid in sorted(set(planned) - set(new)):
        fail("fill_without_site_change", sid)

    # -- each fill against the store, the base row and the schema's form
    cache, reread, claims_want = {}, 0, set()
    for f in fills:
        sid, eid = f["site_id"], f["evidence_id"]
        e, s_old, s_new = new_ev.get(eid), old.get(sid), new.get(sid)
        if not e or e["record_id"] != sid:
            fail("no_evidence", f"{sid}: no added evidence row {eid}")
            continue
        claims_want.add(("sites", sid, "employee_band_site", "corrected", eid))
        ref, d = REF.fullmatch(e["source_ref"]), DETAIL.fullmatch(e["claim_detail"])
        if not ref or not d:
            fail("evidence_form", f"{eid}: source_ref or claim_detail is not SCHEMA §4.13's form")
            continue
        snap, fname, n = ref[2], ref[3], int(ref[4])
        want = dict(evidence_id=eid, record_table="sites", record_id=sid, claim_type="size_band", source_class="directory", observed_date=ref[1],
                    tier_effect="supports_U" if (s_old or {}).get("verification_tier", "").strip() == "U" else "supports_C",
                    created_by=LABEL, notes="", address_role="")
        if (ref[1] != snap or snap not in build.SNAPSHOTS or any(e[k] != v for k, v in want.items()) or list(e) != list(gate.EVIDENCE_HEADER)
                or e["source_ref"] != f"{gate.DIRECTORY_REF_PREFIX}{snap}; raw/data-axle/{snap}/{fname} row {n})"):
            fail("evidence_form", f"{eid}: a cell other than claim_detail is not SCHEMA §4.13's form for site {sid}")
        if (snap, fname) != (f["snapshot"], f["file"]) or n != int(f["row"]):
            fail("fills_differ", f"{eid}: the cited locator is not fills.csv's")
        try:
            if (snap, fname) not in cache:
                with open(store_root / snap / fname, encoding="utf-8-sig", newline="") as fh:
                    cache[snap, fname] = list(csv.DictReader(fh))
            row = cache[snap, fname][n - 1] if n <= len(cache[snap, fname]) else None
        except OSError:
            fail("store_unreadable", f"{eid}: the store file for {snap} cannot be read")
            continue
        if row is None:
            fail("store_row_missing", f"{eid}: the cited row is past the end of its store file")
            continue
        reread += 1
        if (d[2] not in (row["Company Name"], row["Legal Name"]) or d[3] != row["Address"] or d[4] != row["City"]
                or d[5] != gate.record_zip5(row["ZIP Code"])):
            fail("quote_vs_store", f"{eid}: the quoted name, street, city or ZIP5 differs from the store row")
        sb = range_band(bands, row["Location Employee Size Range"])
        if sb is None:
            fail("store_range_unbanded", f"{eid}: the store row's size range is blank or not inside one band")
        elif not (sb == d[1] == (s_new or {}).get("employee_band_site")):
            fail("store_band", f"{sid}: the store row's band, the evidence row's and the site's are not one band")
        if s_old and s_new:
            extra = {k for k in s_old if s_old[k] != s_new[k]} - {"employee_band_site", "notes"}
            if extra:
                fail("row_edited", f"{sid}: a cell other than the band and notes changed ({sorted(extra)})")
            if s_old["employee_band_site"].strip():
                fail("overwrite_nonblank_band", sid)
            note = f"BAND-SOURCE: employee_band_site={d[1]} from Data Axle U.S. Businesses (library access), read {snap} (directory; band only, not a headcount)."
            if s_new["notes"] != " ".join(p for p in (s_old["notes"].rstrip(), note) if p):
                fail("site_note", f"{sid}: notes are not the base notes plus the BAND-SOURCE note")
    if set(new_ev) != {f["evidence_id"] for f in fills}:
        for eid in sorted(set(new_ev) - {f["evidence_id"] for f in fills}):
            fail("extra_evidence", eid)
    ids = [r["evidence_id"] for r in gate.rows("HEAD", "evidence_*.csv")]
    if len(ids) != len(set(ids)):
        fail("evidence_id_collision", "a tree-wide evidence id repeats")

    # -- claims, inputs
    c_rows = parse(git("show", f"HEAD:{FOLDER}CLAIMS_CHECKED.csv"))
    got = {(r["table"], r["record_id"], r["field"], r["verdict"], r["evidence_id"]) for r in c_rows}
    changed = {("sites", sid, "employee_band_site", "corrected", next((i for i, e in new_ev.items() if e["record_id"] == sid), "")) for sid in new
               if new[sid].get("employee_band_site") != old.get(sid, {}).get("employee_band_site")}
    if got != changed or len(c_rows) != len(changed) or list(c_rows[0]) != ["table", "record_id", "field", "verdict", "evidence_id"]:
        fail("claims_checked", "CLAIMS_CHECKED.csv differs from the changed cells")
    if got != claims_want:
        fail("claims_checked", "CLAIMS_CHECKED.csv differs from the planned fills")
    listed = {}
    for line in git("show", f"HEAD:{FOLDER}INPUTS.sha256").splitlines():
        digest, path = line.split("  ", 1)
        listed[path] = digest
    exports = {f"raw/data-axle/{s}/{f}" for s, f in build.export_files()}
    if set(listed) != exports:
        fail("inputs", f"INPUTS.sha256 lists {len(listed)} files; the store holds {len(exports)} exports")
    for path, digest in sorted(listed.items()):
        snap = path.split("/")[2]
        try:
            actual = hashlib.sha256((build.STORE / path).read_bytes()).hexdigest()
            sums = {ln.split("  ", 1)[1]: ln.split("  ", 1)[0] for ln in (store_root / snap / "SHA256SUMS").read_text().splitlines() if "  " in ln}
        except OSError:
            fail("store_unreadable", f"{path} or its SHA256SUMS cannot be read")
            continue
        if actual != digest or sums.get(path.rsplit("/", 1)[1]) != digest:
            fail("inputs", f"{path}: the store file, INPUTS.sha256 and the snapshot's SHA256SUMS are not one digest")

    # -- main's gate, on the head and the base
    base_idx, head_idx = gate.Index.load(base), gate.Index.load("HEAD")
    base_evs, head_evs = gate.rows(base, "evidence_*.csv"), gate.rows("HEAD", "evidence_*.csv")
    seen = {e["evidence_id"] for e in base_evs}
    verdicts = Counter()
    for ev in (e for e in head_evs if e["evidence_id"] not in seen):
        v, why, _ = gate.judge(ev, head_idx)
        if why == "directory_needs_base":
            v, why = gate.directory_result(ev, base_idx, head_idx, [*base_evs, *head_evs])
        verdicts[v] += 1
        if (v, why) != ("PASS", "directory_band_bound"):
            fail("gate_not_pass", f"{ev['evidence_id']}: {v} {why}")
    return finish(base, plan=counts, reread=reread, gate=verdicts, added=len(new_ev))


def finish(base, plan=None, reread=0, gate=None, added=0):
    if plan:
        print(f"base {base[:10]}: {plan['sites_filled']} bands on {plan['sites_filled']} sites in {SITES}; {added} evidence rows added to {EVIDENCE} "
              f"({plan['first_evidence_id']} to {plan['last_evidence_id']}); plan re-derived from the store: {plan['evidence_rows']} rows; "
              f"{reread} store rows re-read; gate {dict(gate or {})}; PIC-18 owners (organizations and ecosystem entities of active tier A-C Ohio sites) "
              f"size unknown {plan['owners_size_unknown_at_base']} to {plan['owners_size_unknown_after']} (moved {plan['owners_moved_out_of_size_unknown']})")
    for b in BAD:
        print(b)
    print("PASS" if not BAD else "FAIL")
    return 1 if BAD else 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception as exc:  # never print a traceback line: it can hold a quoted value
        last = traceback.extract_tb(exc.__traceback__)[-1]
        print(f"FAIL unexpected_error: {type(exc).__name__} at {Path(last.filename).name}:{last.lineno}")
        sys.exit(1)
