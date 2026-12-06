#!/usr/bin/env python3
"""plants.py -- plant each defect check.py exists to catch, commit it in a throwaway clone of HEAD, assert the plant took, and require
that check.py adds the plant's own FAIL line (and exits 1) with no quoted value in its output. Needs a clean tree and the private store.
Usage: python3 -I -B tasks/band-fill-directory-2026-12-06/plants.py   Exit 1 if any plant is missed. Prints ids and codes only."""
import csv
import io
import json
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


def plant_nonblank(wt):
    fields, rows = table(wt, SITES)
    col = {k: i for i, k in enumerate(fields)}
    done = {f["site_id"] for f in fills(wt)}
    s = next(r for r in rows if r[col["employee_band_site"]] in OTHER and r[col["site_id"]] not in done)
    edit(wt, SITES, "site_id", s[0], lambda r, c: r.__setitem__(c["employee_band_site"], OTHER[r[c["employee_band_site"]]]))
    return f"overwrite_nonblank_band: {s[0]}"


def plant_wrong_band(wt):
    f = fills(wt)[0]
    new = OTHER[f["band"]]
    def site(r, c):
        r[c["employee_band_site"]] = new
        r[c["notes"]] = r[c["notes"]].replace(f"employee_band_site={f['band']}", f"employee_band_site={new}")
    edit(wt, SITES, "site_id", f["site_id"], site)
    edit(wt, EVIDENCE, "evidence_id", f["evidence_id"], lambda r, c: r.__setitem__(c["claim_detail"], r[c["claim_detail"]].replace(f"employee_band_site={f['band']};", f"employee_band_site={new};")))
    return f"store_band: {f['site_id']}"


def plant_quote(wt):
    f = fills(wt)[1]
    edit(wt, EVIDENCE, "evidence_id", f["evidence_id"], lambda r, c: r.__setitem__(c["claim_detail"], r[c["claim_detail"]].replace("address: ", "address: 9 ", 1)))
    return f"quote_vs_store: {f['evidence_id']}"


def plant_extra_field(wt):
    f = fills(wt)[2]
    edit(wt, EVIDENCE, "evidence_id", f["evidence_id"], lambda r, c: r.__setitem__(c["claim_detail"], r[c["claim_detail"]] + "; employees: 12"))
    return f"evidence_form: {f['evidence_id']}"


def plant_no_site_change(wt):
    f = fills(wt)[3]
    b_fields = None
    base_rows = list(csv.reader(io.StringIO(git(wt, "show", f"{BASE}:{SITES}"), newline="")))
    col = {k: i for i, k in enumerate(base_rows[0])}
    base_row = next(r for r in base_rows[1:] if r[col["site_id"]] == f["site_id"])
    edit(wt, SITES, "site_id", f["site_id"], lambda r, c: r.__setitem__(slice(None), base_row))
    return f"fill_without_site_change: {f['site_id']}"


def plant_other_row(wt):
    fields, rows = table(wt, SITES)
    col = {k: i for i, k in enumerate(fields)}
    done = {f["site_id"] for f in fills(wt)}
    s = next(r for r in rows[10:] if r[col["site_id"]] not in done)
    edit(wt, SITES, "site_id", s[0], lambda r, c: r.__setitem__(c["created_by"], r[c["created_by"]] + "x"))
    return f"unplanned_change: {s[0]}"


def plant_missing_store_row(wt):
    f = fills(wt)[4]
    edit(wt, EVIDENCE, "evidence_id", f["evidence_id"], lambda r, c: r.__setitem__(c["source_ref"], r[c["source_ref"]].replace(f" row {f['row']})", " row 99999)")))
    return f"store_row_missing: {f['evidence_id']}"


def plant_pair_left_out(wt):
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


def plant_claims_row(wt):
    fields, rows = table(wt, f"{REL}/CLAIMS_CHECKED.csv")
    put(wt, f"{REL}/CLAIMS_CHECKED.csv", fields, rows[1:])
    return "claims_checked: CLAIMS_CHECKED.csv differs from the changed cells"


def plant_mode(wt):
    (Path(wt) / SITES).chmod(0o755)
    return f"mode_changed: {SITES}"


def plant_untracked(wt):
    (Path(wt) / "data" / "evidence_zz.csv").write_text("evidence_id\n")
    return "tree_not_clean"


PLANTS = {"a band written on a site that held one": plant_nonblank, "a wrong band, site and evidence row agreeing": plant_wrong_band,
          "a quote that differs from its store row": plant_quote, "an extra field in the quote": plant_extra_field,
          "an evidence row whose site does not change": plant_no_site_change, "a changed byte in another site row": plant_other_row,
          "a cited store row that is missing": plant_missing_store_row, "a PASS pair left out of the fill": plant_pair_left_out,
          "a changed cell missing from CLAIMS_CHECKED": plant_claims_row, "a data file's mode changed": plant_mode, "an untracked file": plant_untracked}


def main():
    if git(TOP, "status", "--porcelain", "--untracked-files=all").strip():
        raise SystemExit("plants.py: the tree is not clean")
    head = git(TOP, "rev-parse", "HEAD").strip()
    tmp = tempfile.mkdtemp(prefix="bandfill-plants-")
    wt = str(Path(tmp) / "clone")
    results = []
    try:
        subprocess.run(["git", "clone", "-q", "--no-hardlinks", "--no-checkout", TOP, wt], check=True, capture_output=True)
        git(wt, "checkout", "-q", "--detach", head)
        leak = set()
        for f in csv.DictReader(io.StringIO(git(TOP, "show", f"HEAD:{EVIDENCE}"), newline="")):
            if f["created_by"].endswith("band-fill-directory-2026-12-06"):
                form = f["claim_detail"].split("quote: company_name: ", 1)[1].split("; address: ")
                leak |= {form[0], form[1].split(", ")[0]}
        def run():
            r = subprocess.run([sys.executable, "-I", "-B", str(Path(wt) / REL / "check.py")], cwd=wt, capture_output=True, text=True)
            return r.returncode, r.stdout + r.stderr
        code0, out0 = run()
        results.append((code0 == 0 and out0.rstrip().endswith("PASS"), "HEAD without plants (passes)", f"exit {code0}"))
        before = {ln for ln in out0.splitlines() if ln.startswith("FAIL")}
        for name, plant in PLANTS.items():
            git(wt, "reset", "-q", "--hard", head)
            git(wt, "clean", "-qfd")
            want = plant(wt)
            if not git(wt, "status", "--porcelain", "--untracked-files=all").strip():
                raise SystemExit(f"plants.py: plant '{name}' changed nothing; it would prove nothing")
            if name != "an untracked file":
                git(wt, "add", "-A")
                git(wt, "-c", "user.name=plant", "-c", "user.email=plant@example.invalid", "commit", "-qm", f"plant: {name}")
                if git(wt, "rev-parse", "HEAD").strip() == head:
                    raise SystemExit(f"plants.py: plant '{name}' did not commit")
            code, out = run()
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
