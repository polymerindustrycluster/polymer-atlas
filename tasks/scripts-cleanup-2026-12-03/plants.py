#!/usr/bin/env python3
"""Plant one defect at a time in a temp clone of HEAD; check.py must exit 1 and fail at least on the checks the plant targets
(the printed set shows every check that failed). Then it must pass on the clean clone.
Usage: python3 tasks/scripts-cleanup-2026-12-03/plants.py [base-ref]   (repo root; commit the change first)"""
import glob, os, re, shutil, subprocess, sys, tempfile

base = sys.argv[1] if len(sys.argv) > 1 else "origin/main"
sh = lambda *a, **k: subprocess.run(a, capture_output=True, text=True, **k)
if sh("git", "status", "--porcelain").stdout.strip():
    sys.exit("commit the change first: the clone copies HEAD")
mb = sh("git", "merge-base", base, "HEAD", check=True).stdout.strip()
tmp = tempfile.mkdtemp()
clone = os.path.join(tmp, "p")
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
def locked_plants():
    os.chmod(os.path.join(clone, "tasks/scripts-cleanup-2026-12-03/plants.py"), 0)
def helper():
    open(os.path.join(clone, "tasks/scripts-cleanup-2026-12-03/zz_helper.py"), "w").write("from build_site import FAVICON\n")
def locked_docs_dir():
    d = os.path.join(clone, "docs", "zz_locked"); os.mkdir(d)
    open(os.path.join(d, "extra.md"), "w").write("plant\n"); os.chmod(d, 0)

saved = {}   # pack or loose-object path -> pristine copy outside the clone
def corrupt_base_blob():
    """Make mb:scripts/run_tests.py unreadable, so git grep at mb reports it on stderr and still exits 0 or 1. The file is
    copied before writing (a --local clone hardlinks objects, and the source repo must not change)."""
    sha = sh("git", "rev-parse", f"{mb}:scripts/run_tests.py", cwd=clone, check=True).stdout.strip()
    objs = os.path.join(clone, ".git", "objects")
    loose = os.path.join(objs, sha[:2], sha[2:])
    if os.path.exists(loose):
        path, start, end = loose, 2, os.path.getsize(loose)
    else:
        for idx in glob.glob(os.path.join(objs, "pack", "*.idx")):
            offs = {l.split()[1]: int(l.split()[0]) for l in sh("git", "show-index", stdin=open(idx, "rb")).stdout.splitlines()}
            if sha in offs:
                path = idx[:-4] + ".pack"
                start = offs[sha]
                end = min([o for o in offs.values() if o > start] or [os.path.getsize(path) - 20])
                break
    saved[path] = os.path.join(tmp, f"saved{len(saved)}")
    shutil.copy2(path, saved[path])
    work = path + ".tmp"; shutil.copy2(path, work); os.chmod(work, 0o644)
    with open(work, "r+b") as f:
        f.seek(start + (end - start) // 2); f.write(b"\xff" * min(8, max(1, (end - start) // 4)))
    os.replace(work, path)
    assert sh("git", "cat-file", "-p", sha, cwd=clone).returncode != 0, "plant did not take: the blob still reads"

def cleanup():
    for path, copy in list(saved.items()):
        shutil.copy2(copy, path + ".tmp"); os.replace(path + ".tmp", path); del saved[path]
    for d in ("scripts/zz_locked", "docs/zz_locked"):
        d = os.path.join(clone, d)
        if os.path.isdir(d):
            os.chmod(d, 0o755); shutil.rmtree(d)
    os.chmod(os.path.join(clone, "tasks/scripts-cleanup-2026-12-03/plants.py"), 0o644)
    for f in ("scripts/zz_dangling.py", "tasks/scripts-cleanup-2026-12-03/zz_helper.py"):
        if os.path.lexists(os.path.join(clone, f)):
            os.remove(os.path.join(clone, f))

PLANTS = [
    ("a byte added to the kept scripts/apply_p1_crm_scrub.py", {"(i)"}, lambda: append("scripts/apply_p1_crm_scrub.py", "# plant")),
    ("C-04 back to 'landed'", {"(ii)"}, lambda: edit("docs/IDEAS_AND_RESOURCES.md", "Parked 2026-12-03 (owner ruling)", "Landed")),
    ("a second use of `coreP` in scripts/build_osha_ita.py", {"(iii)"}, lambda: append("scripts/build_osha_ita.py", "print(coreP)")),
    ("an extra changed file, scripts/regions.py", {"(v)"}, lambda: append("scripts/regions.py", "# plant")),
    ("a changed message inside the dedented validate.py block", {"(vi)"},
     lambda: edit("scripts/validate.py", 'header does not match the \\u00a74.13 field set (V-22)', 'header differs (V-22)')),
    ("an unreadable directory scripts/zz_locked (chmod 000)", {"(scan)"}, locked_dir),
    ("a dangling link scripts/zz_dangling.py", {"(scan)"}, dangling),
    ("an unreadable base blob, mb:scripts/run_tests.py (git grep warns, exits 0 or 1)", {"(iii)"}, corrupt_base_blob),
    ("this folder's plants.py made unreadable (chmod 000)", {"(scan)"}, locked_plants),
    ("a new helper in this folder that imports FAVICON", {"(iii)"}, helper),
    ("an untracked file in an unreadable docs/zz_locked", {"(v)"}, locked_docs_dir),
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
    print(f"plant {'abcdefghijk'[i]}: {what}: exit {r.returncode}, fails {sorted(failed)} -> {'caught' if good else 'WRONG'}")
cleanup(); sh("git", "checkout", "-q", "--", ".", cwd=clone)
r = run(); ok &= r.returncode == 0
print(f"real change (clean clone): exit {r.returncode}, {r.stdout.strip().splitlines()[-1]}")
sys.exit(0 if ok else 1)
