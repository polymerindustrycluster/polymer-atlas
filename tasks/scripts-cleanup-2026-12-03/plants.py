#!/usr/bin/env python3
"""Plant one defect at a time in a temp clone of HEAD; check.py must exit 1 and fail at least on the checks the plant targets
(the printed set shows every check that failed). Then it must pass on the clean clone.
Usage: python3 tasks/scripts-cleanup-2026-12-03/plants.py [base-ref]   (repo root; commit the change first)"""
import os, re, subprocess, sys, tempfile

base = sys.argv[1] if len(sys.argv) > 1 else "origin/main"
sh = lambda *a, **k: subprocess.run(a, capture_output=True, text=True, **k)
if sh("git", "status", "--porcelain").stdout.strip():
    sys.exit("commit the change first: the clone copies HEAD")
mb = sh("git", "merge-base", base, "HEAD", check=True).stdout.strip()
clone = os.path.join(tempfile.mkdtemp(), "p")
sh("git", "clone", "-q", "--local", ".", clone, check=True)

def edit(path, old, new):
    t = open(os.path.join(clone, path)).read(); assert old in t, (path, old)
    open(os.path.join(clone, path), "w").write(t.replace(old, new, 1))
def append(path, line):
    open(os.path.join(clone, path), "a").write("\n" + line + "\n")

def locked_dir():
    d = os.path.join(clone, "scripts", "zz_locked"); os.mkdir(d); os.chmod(d, 0)
def dangling():
    os.symlink(os.path.join(clone, "no-such-file"), os.path.join(clone, "scripts", "zz_dangling.py"))
def cleanup():
    d = os.path.join(clone, "scripts", "zz_locked")
    if os.path.isdir(d):
        os.chmod(d, 0o755); os.rmdir(d)
    if os.path.islink(os.path.join(clone, "scripts", "zz_dangling.py")):
        os.remove(os.path.join(clone, "scripts", "zz_dangling.py"))

PLANTS = [
    ("a byte added to the kept scripts/apply_p1_crm_scrub.py", {"(i)"}, lambda: append("scripts/apply_p1_crm_scrub.py", "# plant")),
    ("C-04 back to 'landed'", {"(ii)"}, lambda: edit("docs/IDEAS_AND_RESOURCES.md", "Parked 2026-12-03 (owner ruling)", "Landed")),
    ("a second use of `coreP` in scripts/build_osha_ita.py", {"(iii)"}, lambda: append("scripts/build_osha_ita.py", "print(coreP)")),
    ("an extra changed file, scripts/regions.py", {"(v)"}, lambda: append("scripts/regions.py", "# plant")),
    ("a changed message inside the dedented validate.py block", {"(vi)"},
     lambda: edit("scripts/validate.py", 'header does not match the \\u00a74.13 field set (V-22)', 'header differs (V-22)')),
    ("an unreadable directory scripts/zz_locked (chmod 000)", {"(scan)"}, locked_dir),
    ("a dangling link scripts/zz_dangling.py", {"(scan)"}, dangling),
]
run = lambda: sh(sys.executable, "tasks/scripts-cleanup-2026-12-03/check.py", mb, cwd=clone)
ok = True
for i, (what, tags, plant) in enumerate(PLANTS):
    cleanup(); sh("git", "checkout", "-q", "--", ".", cwd=clone)
    plant()
    r = run()
    failed = set(re.findall(r"^FAIL (\(\w+\))", r.stdout, re.M))
    good = r.returncode == 1 and tags <= failed
    ok &= good
    print(f"plant {'abcdefg'[i]}: {what}: exit {r.returncode}, fails {sorted(failed)} -> {'caught' if good else 'WRONG'}")
cleanup(); sh("git", "checkout", "-q", "--", ".", cwd=clone)
r = run(); ok &= r.returncode == 0
print(f"real change (clean clone): exit {r.returncode}, {r.stdout.strip().splitlines()[-1]}")
sys.exit(0 if ok else 1)
