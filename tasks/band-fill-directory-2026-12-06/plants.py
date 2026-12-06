#!/usr/bin/env python3
"""plants.py -- plant each defect check.py exists to catch, commit it in a throwaway clone of HEAD, assert the plant took, and require
that check.py adds the plant's own FAIL line (and exits 1) with no quoted value in its output. Needs a clean tree and the private store
(ATLAS_STORE): every plant runs against a throwaway copy of the store, never the store itself, and a store plant re-hashes its altered
copy in the copy's SHA256SUMS and the clone's INPUTS.sha256 so the planted defect is the only difference. Plants 1 and 2 also put
build.py's old (fc4d5593) matchers back in the clone: build.py would otherwise drop the planted pair from the plan, and only a
build.py that still accepts it can show that check.py's own rule stops it.
Usage: ATLAS_STORE=<private store> python3 -I -B tasks/band-fill-directory-2026-12-06/plants.py   Exit 1 if any plant is missed. Prints ids and codes only."""
import csv
import hashlib
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
TOP = subprocess.run(["git", "rev-parse", "--show-toplevel"], cwd=HERE, capture_output=True, text=True, check=True).stdout.strip()
REL = f"tasks/{HERE.name}"
SITES, EVIDENCE = "data/sites_OH.csv", "data/evidence_sites_OH.csv"
BASE = json.loads((HERE / "base.json").read_text())["base"]
SNAPSHOTS, SUFFIX = ("2026-12-04", "2026-12-05"), "-naics325-326-primary.csv"
USED = {"Company Name", "Legal Name", "Address", "City", "ZIP Code", "Location Employee Size Range"}  # the export columns build.py reads
OTHER = {"1-9": "10-49", "10-49": "50-99", "50-99": "100-249", "100-249": "250-499"}


def git(wt, *a):
    r = subprocess.run(["git", "-C", str(wt), *a], capture_output=True, text=True)
    if r.returncode or r.stderr.strip():
        raise SystemExit(f"plants.py: git {a[0]} failed (exit {r.returncode})")
    return r.stdout


def table(wt, rel):
    text = (Path(wt) / rel).read_text(encoding="utf-8")
    rows = list(csv.reader(io.StringIO(text, newline="")))
    return rows[0], rows[1:]


def put(wt, rel, fields, rows):
    buf = io.StringIO()
    csv.writer(buf, lineterminator="\n").writerows([fields, *rows])
    (Path(wt) / rel).write_text(buf.getvalue(), encoding="utf-8", newline="")


def edit(wt, rel, key, value, fn):
    """Apply fn(row, col) to the one row whose `key` column equals value; stop if no row matches."""
    fields, rows = table(wt, rel)
    col = {k: i for i, k in enumerate(fields)}
    hit = [r for r in rows if r[col[key]] == value]
    if len(hit) != 1:
        raise SystemExit(f"plants.py: {value} is not in {rel}; the plant would prove nothing")
    fn(hit[0], col)
    put(wt, rel, fields, rows)


def fills(wt):
    return list(csv.DictReader(open(Path(wt) / REL / "fills.csv", newline="")))


def plant_nonblank(wt, store=None):
    fields, rows = table(wt, SITES)
    col = {k: i for i, k in enumerate(fields)}
    done = {f["site_id"] for f in fills(wt)}
    s = next(r for r in rows if r[col["employee_band_site"]] in OTHER and r[col["site_id"]] not in done)
    edit(wt, SITES, "site_id", s[0], lambda r, c: r.__setitem__(c["employee_band_site"], OTHER[r[c["employee_band_site"]]]))
    return f"overwrite_nonblank_band: {s[0]}"


def plant_wrong_band(wt, store=None):
    f = fills(wt)[0]
    new = OTHER[f["band"]]
    def site(r, c):
        r[c["employee_band_site"]] = new
        r[c["notes"]] = r[c["notes"]].replace(f"employee_band_site={f['band']}", f"employee_band_site={new}")
    edit(wt, SITES, "site_id", f["site_id"], site)
    edit(wt, EVIDENCE, "evidence_id", f["evidence_id"], lambda r, c: r.__setitem__(c["claim_detail"], r[c["claim_detail"]].replace(f"employee_band_site={f['band']};", f"employee_band_site={new};")))
    return f"store_band: {f['site_id']}"


def plant_quote(wt, store=None):
    f = fills(wt)[1]
    edit(wt, EVIDENCE, "evidence_id", f["evidence_id"], lambda r, c: r.__setitem__(c["claim_detail"], r[c["claim_detail"]].replace("address: ", "address: 9 ", 1)))
    return f"quote_vs_store: {f['evidence_id']}"


def plant_extra_field(wt, store=None):
    f = fills(wt)[2]
    edit(wt, EVIDENCE, "evidence_id", f["evidence_id"], lambda r, c: r.__setitem__(c["claim_detail"], r[c["claim_detail"]] + "; employees: 12"))
    return f"evidence_form: {f['evidence_id']}"


def plant_no_site_change(wt, store=None):
    f = fills(wt)[3]
    base_rows = list(csv.reader(io.StringIO(git(wt, "show", f"{BASE}:{SITES}"), newline="")))
    col = {k: i for i, k in enumerate(base_rows[0])}
    base_row = next(r for r in base_rows[1:] if r[col["site_id"]] == f["site_id"])
    edit(wt, SITES, "site_id", f["site_id"], lambda r, c: r.__setitem__(slice(None), base_row))
    return f"fill_without_site_change: {f['site_id']}"


def plant_other_row(wt, store=None):
    fields, rows = table(wt, SITES)
    col = {k: i for i, k in enumerate(fields)}
    done = {f["site_id"] for f in fills(wt)}
    s = next(r for r in rows[10:] if r[col["site_id"]] not in done)
    edit(wt, SITES, "site_id", s[0], lambda r, c: r.__setitem__(c["created_by"], r[c["created_by"]] + "x"))
    return f"unplanned_change: {s[0]}"


def plant_missing_store_row(wt, store=None):
    f = fills(wt)[4]
    edit(wt, EVIDENCE, "evidence_id", f["evidence_id"], lambda r, c: r.__setitem__(c["source_ref"], r[c["source_ref"]].replace(f" row {f['row']})", " row 99999)")))
    return f"store_row_missing: {f['evidence_id']}"


def plant_pair_left_out(wt, store=None):
    f = fills(wt)[5]
    base_rows = list(csv.reader(io.StringIO(git(wt, "show", f"{BASE}:{SITES}"), newline="")))
    col = {k: i for i, k in enumerate(base_rows[0])}
    base_row = next(r for r in base_rows[1:] if r[col["site_id"]] == f["site_id"])
    edit(wt, SITES, "site_id", f["site_id"], lambda r, c: r.__setitem__(slice(None), base_row))
    fields, rows = table(wt, EVIDENCE)
    put(wt, EVIDENCE, fields, [r for r in rows if r[0] != f["evidence_id"]])
    for name, key in (("fills.csv", "evidence_id"), ("CLAIMS_CHECKED.csv", "evidence_id")):
        fields, rows = table(wt, f"{REL}/{name}")
        put(wt, f"{REL}/{name}", fields, [r for r in rows if r[fields.index(key)] != f["evidence_id"]])
    return "fills_differ: fills.csv differs from the plan"


def plant_claims_row(wt, store=None):
    fields, rows = table(wt, f"{REL}/CLAIMS_CHECKED.csv")
    put(wt, f"{REL}/CLAIMS_CHECKED.csv", fields, rows[1:])
    return "claims_checked: CLAIMS_CHECKED.csv differs from the changed cells"


def plant_mode(wt, store=None):
    (Path(wt) / SITES).chmod(0o755)
    return f"mode_changed: {SITES}"


def plant_untracked(wt, store=None):
    (Path(wt) / "data" / "evidence_zz.csv").write_text("evidence_id\n")
    return "tree_not_clean"


def copy_store(src, dst):
    """The exports and each snapshot's SHA256SUMS, copied so a plant never touches the private store."""
    for snap in SNAPSHOTS:
        (dst / "raw/data-axle" / snap).mkdir(parents=True)
        for f in sorted(os.listdir(src / "raw/data-axle" / snap)):
            if f.endswith(SUFFIX) or f == "SHA256SUMS":
                shutil.copy(src / "raw/data-axle" / snap / f, dst / "raw/data-axle" / snap / f)


def store_digest(store):
    return hashlib.sha256(b"".join(p.name.encode() + p.read_bytes() for p in sorted(Path(store).rglob("*")) if p.is_file())).hexdigest()


def rehash(wt, store, f, data):
    """Write data as the store copy of the export fill f cites, and re-hash it in the copy's SHA256SUMS and the clone's INPUTS.sha256."""
    path = Path(store) / "raw/data-axle" / f["snapshot"] / f["file"]
    old, new = hashlib.sha256(path.read_bytes()).hexdigest(), hashlib.sha256(data).hexdigest()
    path.write_bytes(data)
    for p in (path.with_name("SHA256SUMS"), Path(wt) / REL / "INPUTS.sha256"):
        text = p.read_text()
        assert text.count(old) == 1, f"plants.py: {p.name} does not hold the export's digest once"
        p.write_text(text.replace(old, new))


def edit_export(wt, store, f, fn):
    """fn(header, rows) edits, in place, the copy of the export that fill f cites; nothing from it is printed."""
    with open(Path(store) / "raw/data-axle" / f["snapshot"] / f["file"], encoding="utf-8-sig", newline="") as fh:
        rows = list(csv.reader(fh))
    fn(rows[0], [r for r in rows[1:] if r])
    buf = io.StringIO()
    csv.writer(buf, lineterminator="\r\n").writerows(rows)
    rehash(wt, store, f, buf.getvalue().encode("utf-8-sig"))


LOOSE = (('(r["Company Name"],)', '(r["Company Name"], r["Legal Name"])'),  # (this head's matcher in build.py, fc4d5593's)
         ("a <= lo <= hi <= b", "a <= lo and hi <= b"),
         ('RANGE = re.compile(r"([0-9]{1,3}(?:,[0-9]{3})*) to ([0-9]{1,3}(?:,[0-9]{3})*)")', 'RANGE = re.compile(r"([0-9,]+) to ([0-9,]+)")'))


def loosen_build(wt):
    """Put fc4d5593's matchers back into the clone's build.py. At fc4d5593 itself none of the strict texts exist and build.py is left alone."""
    p = Path(wt) / REL / "build.py"
    text = p.read_text()
    found = [s in text for s, _ in LOOSE]
    if any(found) and not all(found):
        raise SystemExit("plants.py: build.py holds only some of the strict matchers; update LOOSE")
    for strict, loose in LOOSE:
        text = text.replace(strict, loose)
    p.write_text(text)


def set_range(wt, store, f, value):
    def fn(h, body):
        body[int(f["row"]) - 1][h.index("Location Employee Size Range")] = value
    edit_export(wt, store, f, fn)
    loosen_build(wt)


def plant_legal_name(wt, store):
    f = fills(wt)[6]
    def fn(h, body):  # Company Name becomes an invented name; Legal Name holds the quoted name
        row = body[int(f["row"]) - 1]
        row[h.index("Legal Name")], row[h.index("Company Name")] = row[h.index("Company Name")], "Zzyzx Invented Plant Co"
    edit_export(wt, store, f, fn)
    loosen_build(wt)
    return f"quote_vs_store: {f['evidence_id']}"


def plant_range_reversed(wt, store):
    f = fills(wt)[2]  # the full band span, high end first: fc4d5593 maps it to the fill's band (the brief's '50 to 10' maps to two bands there)
    lo, hi = f["band"].split("-")
    set_range(wt, store, f, f"{hi} to {lo}")
    return f"store_range_unbanded: {f['evidence_id']}"


def plant_range_grouping(wt, store):
    f = next(f for f in fills(wt) if f["band"] != "1-9")  # '1,0 to 49': fc4d5593 strips the comma and reads 10 (the brief's '1,0 to 9' maps to two bands there)
    lo, hi = f["band"].split("-")
    set_range(wt, store, f, f"{lo[0]},{lo[1:]} to {hi}")
    return f"store_range_unbanded: {f['evidence_id']}"


def plant_store_unset(wt, store):
    return "store_unset: ATLAS_STORE is not set"


def plant_extra_file(wt, store):
    (Path(wt) / REL / "plant_extra.txt").write_text("x\n")
    return f"file_scope: A {REL}/plant_extra.txt"


def plant_queue_line(wt, store):
    with open(Path(wt) / "tasks/QUEUE.md", "a") as fh:
        fh.write("- [ ] `claimed:plant 2026-12-06` an extra line\n")
    return "queue_edited: tasks/QUEUE.md is not the base plus the one pinned claim block"


def plant_audit_label(wt, store):
    p = Path(wt) / REL / "AUDIT.md"
    p.write_text("".join(ln for ln in p.read_text().splitlines(True) if not ln.startswith("Label:")))
    return "audit_form: AUDIT.md lacks"


def plant_claims_cell(wt, store):
    p = Path(wt) / REL / "CLAIMS_CHECKED.csv"
    p.write_text(p.read_text().rstrip("\n") + ",extra\n")
    return "claims_checked: CLAIMS_CHECKED.csv is not the 5-name header with exactly 5 cells in every row"


def plant_dup_heading(wt, store):
    f = fills(wt)[0]
    def fn(h, body):  # one unused heading takes another unused heading's name
        free = [x for x in h if x not in USED]
        assert len(free) >= 2, "plants.py: the export has fewer than two unused columns"
        h[h.index(free[1])] = free[0]
    edit_export(wt, store, f, fn)
    return "export_header: "


def plant_inputs_repeat(wt, store):  # the wrong digest comes first: a dict keeps the later, true line and hides it
    p = Path(wt) / REL / "INPUTS.sha256"
    text = p.read_text()
    p.write_text(f"{'0' * 64}  {text.splitlines()[0].split('  ', 1)[1]}\n" + text)
    return "inputs: INPUTS.sha256 differs from the 18 pinned exports (19 lines, 18 distinct paths)"


def plant_inputs_line_removed(wt, store):  # store unchanged: fc4d5593 also fails this one, by comparing INPUTS.sha256 with the store listing
    p = Path(wt) / REL / "INPUTS.sha256"
    p.write_text("".join(p.read_text().splitlines(True)[:-1]))
    return "inputs: INPUTS.sha256 "


def plant_inputs_county_gone(wt, store):
    """A county the fills do not cite is missing from the store copy and from INPUTS.sha256, and build.py regenerates counts.json for the
    smaller store, so fc4d5593 (which takes the expected set from the store listing) passes and the pinned set fails."""
    cited = {f["file"] for f in fills(wt)}
    p = Path(wt) / REL / "INPUTS.sha256"
    lines = p.read_text().splitlines(True)
    gone = next(ln for ln in lines if ln.split("  ", 1)[1].strip().rsplit("/", 1)[1] not in cited)
    snap, name = gone.split("  ", 1)[1].strip().split("/")[2:]
    p.write_text("".join(ln for ln in lines if ln != gone))
    (Path(store) / "raw/data-axle" / snap / name).unlink()
    r = subprocess.run([sys.executable, "-I", "-B", str(Path(wt) / REL / "build.py")], cwd=wt, capture_output=True, text=True,
                       env={**os.environ, "ATLAS_STORE": str(store)})
    if r.returncode or git(wt, "status", "--porcelain", "--", f"{REL}/fills.csv", f"{REL}/CLAIMS_CHECKED.csv").strip():
        raise SystemExit("plants.py: build.py failed on the smaller store, or its plan moved; the plant would prove nothing")
    return "inputs: the store holds 17 exports that build.py reads, not the 18 pinned"  # the store-set check now fires first


def plant_unpinned_export(wt, store):
    """A header-only export the pins do not name, in the store copy only: build.py reads it (0 rows, so the plan and counts do not
    move), and only a check of the store's export set against the pinned 18 can see it."""
    f = fills(wt)[0]
    src = Path(store) / "raw/data-axle" / f["snapshot"] / f["file"]
    (src.parent / f"zzinvented{SUFFIX}").write_bytes(src.read_bytes().splitlines(True)[0])
    return "inputs: the store holds 19 exports that build.py reads, not the 18 pinned"


def plant_claims_repeated_heading(wt, store):
    """A sixth column named verdict again: DictReader keeps the last cell, so the last row's conflicting verdict in the earlier cell hides."""
    p = Path(wt) / REL / "CLAIMS_CHECKED.csv"
    lines = p.read_text().splitlines()
    last = lines[-1].split(",")
    last[3] = "contradicted"
    lines = [lines[0] + ",verdict"] + [ln + ",corrected" for ln in lines[1:-1]] + [",".join(last) + ",corrected"]
    p.write_text("\n".join(lines) + "\n")
    return "claims_checked: CLAIMS_CHECKED.csv is not the 5-name header with exactly 5 cells in every row"


PLANTS = {"a band written on a site that held one": plant_nonblank, "a wrong band, site and evidence row agreeing": plant_wrong_band,
          "a quote that differs from its store row": plant_quote, "an extra field in the quote": plant_extra_field,
          "an evidence row whose site does not change": plant_no_site_change, "a changed byte in another site row": plant_other_row,
          "a cited store row that is missing": plant_missing_store_row, "a PASS pair left out of the fill": plant_pair_left_out,
          "a changed cell missing from CLAIMS_CHECKED": plant_claims_row, "a data file's mode changed": plant_mode, "an untracked file": plant_untracked,
          "a quote that is the vendor's Legal Name, not its Company Name": plant_legal_name, "a reversed size range": plant_range_reversed,
          "a size range with a malformed thousands grouping": plant_range_grouping, "ATLAS_STORE unset": plant_store_unset,
          "an extra file in the task folder": plant_extra_file, "a line appended to tasks/QUEUE.md": plant_queue_line,
          "AUDIT.md without its Label line": plant_audit_label, "a sixth cell on the last CLAIMS_CHECKED row": plant_claims_cell,
          "an export with a repeated column heading": plant_dup_heading, "a repeated INPUTS line with a wrong digest": plant_inputs_repeat,
          "a county line removed from INPUTS.sha256, store unchanged": plant_inputs_line_removed,
          "a county missing from the store and INPUTS.sha256": plant_inputs_county_gone,
          "an unpinned export in the store": plant_unpinned_export,
          "a repeated verdict heading on CLAIMS_CHECKED hiding a sixth cell": plant_claims_repeated_heading}
ENV_PLANTS = {"ATLAS_STORE unset"}  # the plant is the run's environment, not a file


def main():
    real = os.environ.get("ATLAS_STORE")
    if not real:
        raise SystemExit("plants.py: ATLAS_STORE is not set")
    if git(TOP, "status", "--porcelain", "--untracked-files=all").strip():
        raise SystemExit("plants.py: the tree is not clean")
    head = git(TOP, "rev-parse", "HEAD").strip()
    tmp = tempfile.mkdtemp(prefix="bandfill-plants-")
    wt, store0, store = (Path(tmp) / n for n in ("clone", "store0", "store"))
    results = []
    try:
        subprocess.run(["git", "clone", "-q", "--no-hardlinks", "--no-checkout", TOP, str(wt)], check=True, capture_output=True)
        git(wt, "checkout", "-q", "--detach", head)
        copy_store(Path(real), store0)
        leak = set()
        for f in csv.DictReader(io.StringIO(git(TOP, "show", f"HEAD:{EVIDENCE}"), newline="")):
            if f["created_by"].endswith("band-fill-directory-2026-12-06"):
                form = f["claim_detail"].split("quote: company_name: ", 1)[1].split("; address: ")
                leak |= {form[0], form[1].split(", ")[0]}
        def run(with_store=True):
            env = {k: v for k, v in os.environ.items() if k != "ATLAS_STORE"}
            if with_store:
                env["ATLAS_STORE"] = str(store)
            r = subprocess.run([sys.executable, "-I", "-B", str(wt / REL / "check.py")], cwd=wt, capture_output=True, text=True, env=env)
            return r.returncode, r.stdout + r.stderr
        shutil.copytree(store0, store)
        code0, out0 = run()
        results.append((code0 == 0 and out0.rstrip().endswith("PASS"), "HEAD without plants, on the store copy (passes)", f"exit {code0}"))
        before = {ln for ln in out0.splitlines() if ln.startswith("FAIL")}
        for name, plant in PLANTS.items():
            git(wt, "reset", "-q", "--hard", head)
            git(wt, "clean", "-qfd")
            shutil.rmtree(store)
            shutil.copytree(store0, store)
            digest = store_digest(store)
            want = plant(wt, store)
            dirty = bool(git(wt, "status", "--porcelain", "--untracked-files=all").strip())
            if not (dirty or store_digest(store) != digest or name in ENV_PLANTS):
                raise SystemExit(f"plants.py: plant '{name}' changed nothing; it would prove nothing")
            if dirty and name != "an untracked file":
                git(wt, "add", "-A")
                git(wt, "-c", "user.name=plant", "-c", "user.email=plant", "commit", "-qm", f"plant: {name}")
                if git(wt, "rev-parse", "HEAD").strip() == head:
                    raise SystemExit(f"plants.py: plant '{name}' did not commit")
            code, out = run(name not in ENV_PLANTS)
            new = [ln for ln in out.splitlines() if ln.startswith("FAIL") and ln not in before]
            ok = code == 1 and any(want in ln for ln in new) and not any(v and v in out for v in leak)
            results.append((ok, name, want if ok else f"{want} | got {new[:3]}"))
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    for ok, name, want in results:
        print(("caught  " if ok else "MISSED  ") + f"{name}: {want}")
    missed = sum(1 for ok, *_ in results if not ok)
    print(f"{len(results) - missed} of {len(results)} caught")
    return 1 if missed else 0


if __name__ == "__main__":
    sys.exit(main())
