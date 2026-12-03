#!/usr/bin/env python3
"""Plant one defect at a time in a temp clone of HEAD; check.py must exit 1 and fail at least the check the plant
targets (the printed set shows every check that failed). Then the clean clone must pass. The check judges the commit,
so most plants are committed; the (tree) plants leave the working folder dirty or unreadable instead.
Usage: python3 tasks/scripts-cleanup-2026-12-03/plants.py [base-ref]   (repo root; commit the change first)"""
import os, re, shutil, subprocess, sys, tempfile

base = sys.argv[1] if len(sys.argv) > 1 else "origin/main"
sh = lambda *a, **k: subprocess.run(a, capture_output=True, text=True, **k)
pre = sh("git", "status", "--porcelain", "--untracked-files=all")
if pre.returncode or pre.stderr.strip() or pre.stdout.strip():
    sys.exit(f"git status must succeed on a clean tree before cloning: exit {pre.returncode}: {(pre.stderr or pre.stdout)[:160]}")
mb = sh("git", "merge-base", base, "HEAD", check=True).stdout.strip()
tmp = tempfile.mkdtemp()
clone = os.path.join(tmp, "p")
F = "tasks/scripts-cleanup-2026-12-03/"
aside = os.path.join(tmp, "aside")   # the clone's own object files while plant h runs


def g(*a):
    return sh("git", "-c", "user.name=plant", "-c", "user.email=plant@invalid", *a, cwd=clone, check=True)
def path(p):
    return os.path.join(clone, p)
def write(p, data):
    os.makedirs(os.path.dirname(path(p)), exist_ok=True)
    open(path(p), "wb").write(data if isinstance(data, bytes) else data.encode())
def edit(p, old, new):
    t = open(path(p)).read(); assert t.count(old) == 1, f"plant did not take: {old!r} in {p}"
    open(path(p), "w").write(t.replace(old, new))
def commit(*force):
    g("add", "-A", *force); g("commit", "-qm", "plant")
def append(p, line):
    open(path(p), "a").write("\n" + line + "\n")


def drop_base_blob():
    """Repack the clone without the blob mb:scripts/run_tests.py, so git grep at mb warns 'unable to read' and still
    exits 0 (it finds coreP elsewhere). The clone's object files are moved aside, never written (a --local clone
    hardlinks them to the source repo)."""
    sha = g("rev-parse", f"{mb}:scripts/run_tests.py").stdout.strip()
    objs = path(".git/objects")
    keep = [l.split()[0] for l in g("rev-list", "--objects", "--all").stdout.splitlines()]
    os.makedirs(os.path.join(tmp, "newpack"))
    sh("git", "pack-objects", "-q", os.path.join(tmp, "newpack", "pack"), input="\n".join(o for o in keep if o != sha) + "\n",
       cwd=clone, check=True)
    os.makedirs(aside)
    for e in os.listdir(objs):
        if e == "pack" or re.fullmatch(r"[0-9a-f]{2}", e):
            os.rename(os.path.join(objs, e), os.path.join(aside, e))
    os.rename(os.path.join(tmp, "newpack"), os.path.join(objs, "pack"))
    r = sh("git", "grep", "-nwFI", "-e", "coreP", mb, "--", "scripts", cwd=clone)
    assert r.returncode == 0 and "unable to read" in r.stderr, f"plant h did not take: git grep exit {r.returncode}: {r.stderr[:200]}"

def locked_dir(p):
    os.makedirs(path(p)); write(p + "/extra.md", "plant\n"); os.chmod(path(p), 0)

def head_only():   # committed, then undone in the working folder only
    append("scripts/build_osha_ita.py", "print(coreP)"); commit()
    g("checkout", "HEAD~1", "--", "scripts/build_osha_ita.py")


def cleanup():
    objs = path(".git/objects")
    if os.path.isdir(aside):
        shutil.rmtree(os.path.join(objs, "pack"))
        for e in os.listdir(aside):
            os.rename(os.path.join(aside, e), os.path.join(objs, e))
        os.rmdir(aside)
    subprocess.run(["chmod", "-R", "u+rwX", clone])
    g("reset", "-q", "--hard", start)
    g("clean", "-qfdx")


PLANTS = [
    ("a byte added to the kept scripts/apply_p1_crm_scrub.py", "(i)", lambda: (append("scripts/apply_p1_crm_scrub.py", "# plant"), commit())),
    ("C-04 back to 'landed'", "(ii)", lambda: (edit("docs/IDEAS_AND_RESOURCES.md", "Parked 2026-12-03 (owner ruling)", "Landed"), commit())),
    ("a second use of `coreP` in scripts/build_osha_ita.py", "(iii)", lambda: (append("scripts/build_osha_ita.py", "print(coreP)"), commit())),
    ("an extra changed file, scripts/regions.py", "(v)", lambda: (append("scripts/regions.py", "# plant"), commit())),
    ("a changed message inside the dedented validate.py block", "(vi)",
     lambda: (edit("scripts/validate.py", 'header does not match the \\u00a74.13 field set (V-22)', 'header differs (V-22)'), commit())),
    ("an unreadable untracked directory scripts/zz_locked", "(tree)", lambda: locked_dir("scripts/zz_locked")),
    ("an untracked dangling link scripts/zz_dangling.py", "(tree)", lambda: os.symlink("no-such-file", path("scripts/zz_dangling.py"))),
    ("base blob mb:scripts/run_tests.py missing (git grep warns 'unable to read' and exits 0)", "(iii)", drop_base_blob),
    ("this folder's plants.py made unreadable (chmod 000)", "(tree)", lambda: os.chmod(path(F + "plants.py"), 0)),
    ("a committed helper in this folder that imports FAVICON", "(iii)", lambda: (write(F + "zz_helper.py", "from build_site import FAVICON\n"), commit())),
    ("an untracked file in an unreadable docs/zz_locked", "(tree)", lambda: locked_dir("docs/zz_locked")),
    ("a .py in this folder's __pycache__ importing FAVICON, force-added and committed", "(iii)",
     lambda: (write(F + "__pycache__/review_helper.py", "from build_site import FAVICON\n"), commit("-f"))),
    ("a committed directory symlink review_helpers", "(tree)", lambda: (os.symlink("../../scripts", path(F + "review_helpers")), commit())),
    ("a committed .py holding a NUL byte and FAVICON (git grep -I skips it)", "(tree)",
     lambda: (write(F + "zz_binary.py", b"from build_site import FAVICON\x00\n"), commit())),
    ("a coreP use committed, then undone in the working folder only", "(tree)", head_only),
]
run = lambda: sh(sys.executable, F + "check.py", mb, cwd=clone)
ok = True
try:
    sh("git", "clone", "-q", "--local", ".", clone, check=True)
    start = g("rev-parse", "HEAD").stdout.strip()
    for i, (what, tag, plant) in enumerate(PLANTS):
        cleanup()
        plant()
        r = run()
        failed = set(re.findall(r"^FAIL (\(\w+\))", r.stdout, re.M))
        good = r.returncode == 1 and tag in failed
        ok &= good
        print(f"plant {'abcdefghijklmno'[i]}: {what}: exit {r.returncode}, fails {sorted(failed)} -> {'caught' if good else 'WRONG'}")
    cleanup()
    r = run(); ok &= r.returncode == 0
    print(f"real change (clean clone): exit {r.returncode}, {r.stdout.strip().splitlines()[-1]}")
finally:
    if os.path.isdir(tmp):
        subprocess.run(["chmod", "-R", "u+rwX", tmp])
        shutil.rmtree(tmp)
sys.exit(0 if ok else 1)
