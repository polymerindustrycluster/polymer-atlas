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

aside = os.path.join(tmp, "aside")   # the clone's own object store while plant h runs
def drop_base_blob():
    """Repack the clone without the blob mb:scripts/run_tests.py, so git grep at mb warns 'unable to read' and still
    exits 0 (it finds coreP elsewhere). The clone's object files are moved aside, never written (a --local clone
    hardlinks them to the source repo)."""
    sha = sh("git", "rev-parse", f"{mb}:scripts/run_tests.py", cwd=clone, check=True).stdout.strip()
    objs = os.path.join(clone, ".git", "objects")
    keep = [l.split()[0] for l in sh("git", "rev-list", "--objects", "--all", cwd=clone, check=True).stdout.splitlines()]
    os.makedirs(os.path.join(tmp, "newpack"))
    sh("git", "pack-objects", "-q", os.path.join(tmp, "newpack", "pack"), input="\n".join(o for o in keep if o != sha) + "\n",
       cwd=clone, check=True)
    os.makedirs(aside)
    for e in os.listdir(objs):
        if e == "pack" or re.fullmatch(r"[0-9a-f]{2}", e):
            os.rename(os.path.join(objs, e), os.path.join(aside, e))
    os.rename(os.path.join(tmp, "newpack"), os.path.join(objs, "pack"))
    g = sh("git", "grep", "-nwFI", "-e", "coreP", mb, "--", "scripts", cwd=clone)
    assert g.returncode == 0 and "unable to read" in g.stderr, f"plant h did not take: git grep exit {g.returncode}: {g.stderr[:200]}"

def cache_helper(locked):
    d = os.path.join(clone, "tasks/scripts-cleanup-2026-12-03/__pycache__"); os.makedirs(d, exist_ok=True)
    f = os.path.join(d, "review_helper.py"); open(f, "w").write("from build_site import FAVICON\n")
    if locked:
        os.chmod(f, 0)
def link_to_gone():
    target = os.path.join(tmp, "gone"); os.makedirs(target); open(os.path.join(target, "h.py"), "w").write("from build_site import FAVICON\n")
    os.symlink(target, os.path.join(clone, "tasks/scripts-cleanup-2026-12-03/review_helpers")); shutil.rmtree(target)
def link_to_locked():
    target = os.path.join(tmp, "outside", "inner"); os.makedirs(target); open(os.path.join(target, "h.py"), "w").write("from build_site import FAVICON\n")
    os.symlink(target, os.path.join(clone, "tasks/scripts-cleanup-2026-12-03/review_helpers")); os.chmod(os.path.join(tmp, "outside"), 0)

def cleanup():
    objs = os.path.join(clone, ".git", "objects")
    if os.path.isdir(aside):
        shutil.rmtree(os.path.join(objs, "pack"))
        for e in os.listdir(aside):
            os.rename(os.path.join(aside, e), os.path.join(objs, e))
        os.rmdir(aside)
    if os.path.isdir(os.path.join(tmp, "outside")):
        os.chmod(os.path.join(tmp, "outside"), 0o755); shutil.rmtree(os.path.join(tmp, "outside"))
    for d in ("scripts/zz_locked", "docs/zz_locked", "tasks/scripts-cleanup-2026-12-03/__pycache__"):
        d = os.path.join(clone, d)
        if os.path.isdir(d):
            subprocess.run(["chmod", "-R", "u+rwx", d]); shutil.rmtree(d)
    os.chmod(os.path.join(clone, "tasks/scripts-cleanup-2026-12-03/plants.py"), 0o644)
    for f in ("scripts/zz_dangling.py", "tasks/scripts-cleanup-2026-12-03/zz_helper.py", "tasks/scripts-cleanup-2026-12-03/review_helpers"):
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
    ("base blob mb:scripts/run_tests.py missing (git grep warns 'unable to read' and exits 0)", {"(iii)"}, drop_base_blob),
    ("this folder's plants.py made unreadable (chmod 000)", {"(scan)"}, locked_plants),
    ("a new helper in this folder that imports FAVICON", {"(iii)"}, helper),
    ("an untracked file in an unreadable docs/zz_locked", {"(v)"}, locked_docs_dir),
    ("a .py in this folder's __pycache__ that imports FAVICON", {"(iii)"}, lambda: cache_helper(False)),
    ("the same file made unreadable (chmod 000)", {"(scan)"}, lambda: cache_helper(True)),
    ("a directory symlink review_helpers whose target was removed", {"(scan)"}, link_to_gone),
    ("a directory symlink review_helpers whose target's parent is chmod 000", {"(scan)"}, link_to_locked),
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
    print(f"plant {'abcdefghijklmno'[i]}: {what}: exit {r.returncode}, fails {sorted(failed)} -> {'caught' if good else 'WRONG'}")
cleanup(); sh("git", "checkout", "-q", "--", ".", cwd=clone)
r = run(); ok &= r.returncode == 0
print(f"real change (clean clone): exit {r.returncode}, {r.stdout.strip().splitlines()[-1]}")
shutil.rmtree(tmp)
sys.exit(0 if ok else 1)
