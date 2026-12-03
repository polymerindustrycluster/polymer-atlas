#!/usr/bin/env python3
"""Plant one defect at a time in a temp clone of HEAD; check.py must fail on exactly that check. Then it must pass on the clean clone.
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

PLANTS = [
    ("a leftover `import build_changelog` in scripts/atlas.py", "(ii)", lambda: append("scripts/atlas.py", "import build_changelog")),
    ("a second use of `coreP` in scripts/build_osha_ita.py", "(iii)", lambda: append("scripts/build_osha_ita.py", "print(coreP)")),
    ("an extra changed file, scripts/regions.py", "(v)", lambda: append("scripts/regions.py", "# plant")),
    ("a changed message inside the dedented validate.py block", "(vi)",
     lambda: edit("scripts/validate.py", 'header does not match the \\u00a74.13 field set (V-22)', 'header differs (V-22)')),
]
run = lambda: sh(sys.executable, "tasks/scripts-cleanup-2026-12-03/check.py", mb, cwd=clone)
ok = True
for i, (what, tag, plant) in enumerate(PLANTS):
    sh("git", "checkout", "-q", "--", ".", cwd=clone)
    plant()
    r = run()
    failed = set(re.findall(r"^FAIL (\(\w+\))", r.stdout, re.M))
    good = r.returncode == 1 and failed == {tag}
    ok &= good
    print(f"plant {'abcd'[i]}: {what}: exit {r.returncode}, fails {sorted(failed)} -> {'caught' if good else 'WRONG'}")
sh("git", "checkout", "-q", "--", ".", cwd=clone)
r = run(); ok &= r.returncode == 0
print(f"real change (clean clone): exit {r.returncode}, {r.stdout.strip().splitlines()[-1]}")
sys.exit(0 if ok else 1)
