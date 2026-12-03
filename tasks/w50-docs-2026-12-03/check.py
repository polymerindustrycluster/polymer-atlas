#!/usr/bin/env python3
"""Check the W50 docs PR. Fails (exit 1, naming each problem) unless:
(1) DECISIONS.md at head is base's bytes plus appended text holding the four new headings (append-only);
(2) the PR changes exactly the named files, plus this folder;
(3) docs/ACQUISITION.md gains one line and loses none, and that line names `muse-capture-pilot-2026-12-02`;
(4) tasks/acquisition-record-2026-11-24/check.py exits 0 (every experiments-log row resolves);
(git) every git call exits 0 with nothing on stderr.

    python3 tasks/w50-docs-2026-12-03/check.py [base-ref]     default origin/main; compares with the fork point
    python3 tasks/w50-docs-2026-12-03/check.py --plants       three defects in a temp clone of HEAD; each must fail
"""
import os, shutil, subprocess, sys, tempfile

FOLDER = "tasks/w50-docs-2026-12-03/"
MODIFIED = {"DECISIONS.md", "docs/ACQUISITION.md", "docs/ci/README.md", "tasks/QUEUE.md",
            "tasks/acquisition-record-2026-11-24/check.py", "tasks/docs-entry-2026-12-02/README.md"}
HEADINGS = ["## 2026-12-02 · 18:41 Muse capture pilot", "## 2026-12-02 · 23:15 Actions policy for `pr-rules`",
            "## 2026-12-03 · Owner rulings: the scripts audit and cleanup",
            "## 2026-12-03 · Correction to the 2026-12-02 14:19 entry"]


def problems(base):
    bad = []

    def git(*a, text=True):
        r = subprocess.run(["git", *a], capture_output=True, text=text)
        if r.returncode or r.stderr.strip():
            bad.append(f"(git) git {' '.join(a[:3])}: exit {r.returncode}: {str(r.stderr).strip()[:160]}")
        return r.stdout

    mb = git("merge-base", base, "HEAD").strip()
    if bad:
        return bad
    # (1)
    old = git("show", f"{mb}:DECISIONS.md", text=False)
    try:
        new = open("DECISIONS.md", "rb").read()
    except OSError as e:
        return bad + [f"(1) DECISIONS.md cannot be read: {e}"]
    if not old or not new.startswith(old):
        bad.append("(1) DECISIONS.md is not base plus appended text: an earlier entry changed")
    else:
        tail = new[len(old):].decode("utf-8", "replace")
        bad += [f"(1) appended text lacks heading {h!r}" for h in HEADINGS if tail.count(h) != 1]
    # (2)
    changed = {}
    for line in git("diff", "--name-status", "--no-renames", mb).splitlines():
        status, path = line.split("\t", 1)
        changed[path] = status
    for path in git("ls-files", "--others", "--exclude-standard").splitlines():
        changed[path] = "?"
    want = {p: "M" for p in MODIFIED}
    for path, status in sorted(changed.items()):
        if path.startswith(FOLDER):
            continue
        if want.get(path) != status:
            bad.append(f"(2) unexpected change: {status} {path}")
    bad += [f"(2) named file not changed: {p}" for p in sorted(set(want) - set(changed))]
    # (3)
    stat = git("diff", "--numstat", mb, "--", "docs/ACQUISITION.md").split()
    if stat[:2] != ["1", "0"]:
        bad.append(f"(3) docs/ACQUISITION.md: want 1 line added, 0 removed; got {stat[:2]}")
    added = [l for l in git("diff", "-U0", mb, "--", "docs/ACQUISITION.md").splitlines()
             if l.startswith("+") and not l.startswith("+++")]
    if len(added) != 1 or "`muse-capture-pilot-2026-12-02`" not in added[0]:
        bad.append("(3) the added ACQUISITION line does not name `muse-capture-pilot-2026-12-02`")
    # (4)
    r = subprocess.run([sys.executable, "tasks/acquisition-record-2026-11-24/check.py"], capture_output=True, text=True)
    if r.returncode:
        bad.append(f"(4) acquisition-record check exit {r.returncode}: {(r.stdout + r.stderr).strip()[-200:]}")
    return bad


def plants(base):
    if subprocess.run(["git", "status", "--porcelain"], capture_output=True, text=True).stdout.strip():
        sys.exit("FAIL commit the change first: the clone copies HEAD")
    mb = subprocess.run(["git", "merge-base", base, "HEAD"], capture_output=True, text=True, check=True).stdout.strip()
    tmp = tempfile.mkdtemp()
    clone = os.path.join(tmp, "p")
    subprocess.run(["git", "clone", "-q", "--no-hardlinks", ".", clone], check=True)

    def edit(path, old, new):
        p = os.path.join(clone, path)
        t = open(p, encoding="utf-8").read()
        assert t.count(old) == 1, f"plant did not take: {old!r} in {path}"
        open(p, "w", encoding="utf-8").write(t.replace(old, new))

    cases = [
        ("an earlier DECISIONS entry edited", "(1)",
         lambda: edit("DECISIONS.md", "Append-only record of why", "Append-only record of how")),
        ("an extra changed file, README.md", "(2)", lambda: open(os.path.join(clone, "README.md"), "a").write("\nplant\n")),
        ("the new packet dropped from PACKETS", "(4)",
         lambda: edit("tasks/acquisition-record-2026-11-24/check.py", ',\n           "muse-capture-pilot-2026-12-02"}', "}")),
    ]
    ok = True
    for what, tag, plant in cases:
        subprocess.run(["git", "checkout", "-q", "--", "."], cwd=clone, check=True)
        plant()
        r = subprocess.run([sys.executable, FOLDER + "check.py", mb], cwd=clone, capture_output=True, text=True)
        good = r.returncode == 1 and f"FAIL {tag}" in r.stdout
        ok &= good
        print(f"plant: {what}: exit {r.returncode} -> {'caught ' + tag if good else 'WRONG: ' + r.stdout.strip()[-200:]}")
    subprocess.run(["git", "checkout", "-q", "--", "."], cwd=clone, check=True)
    r = subprocess.run([sys.executable, FOLDER + "check.py", mb], cwd=clone, capture_output=True, text=True)
    ok &= r.returncode == 0
    print(f"clean clone: exit {r.returncode}, {r.stdout.strip().splitlines()[-1] if r.stdout.strip() else r.stderr.strip()[-200:]}")
    shutil.rmtree(tmp)
    return ok


if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if a != "--plants"]
    base = args[0] if args else "origin/main"
    if "--plants" in sys.argv:
        sys.exit(0 if plants(base) else 1)
    found = problems(base)
    print("\n".join(f"FAIL {b}" for b in found) or "PASS w50-docs check: DECISIONS append-only, named files only, "
          "one ACQUISITION row, acquisition-record check OK")
    sys.exit(1 if found else 0)
