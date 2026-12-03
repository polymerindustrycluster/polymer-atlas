#!/usr/bin/env python3
"""Check the W50 docs PR. It judges the commit HEAD, never the working folder, and fails (exit 1, naming each problem)
unless:
(tree) the working tree is clean: no uncommitted, untracked or unreadable file (a PASS must not cover local edits);
(git)  every git call exits 0 with nothing on stderr;
(1) HEAD:DECISIONS.md is the fork point's bytes plus appended UTF-8 text holding each new heading as a whole line;
(2) mb..HEAD changes exactly the named files, plus this folder;
(3) HEAD:docs/ACQUISITION.md gains one line and loses none, and its experiments-log table is the base table plus one
    row whose last cell names `muse-capture-pilot-2026-12-02`;
(4) tasks/acquisition-record-2026-11-24/check.py exits 0 and reports exactly as many rows as the HEAD table holds.

    python3 tasks/w50-docs-2026-12-03/check.py [base-ref]     default origin/main; compares with the fork point
    python3 tasks/w50-docs-2026-12-03/check.py --plants       six committed defects in a temp clone; each must fail
"""
import os, re, shutil, subprocess, sys, tempfile

FOLDER = "tasks/w50-docs-2026-12-03/"
PACKET = "`muse-capture-pilot-2026-12-02`"
MODIFIED = {"DECISIONS.md", "docs/ACQUISITION.md", "docs/ci/README.md", "tasks/QUEUE.md",
            "tasks/acquisition-record-2026-11-24/check.py", "tasks/docs-entry-2026-12-02/README.md"}
HEADINGS = ["## 2026-12-02 · 18:41 Muse capture pilot: a one-pilot exception to the declared user agent",
            "## 2026-12-02 · 23:15 Actions policy for `pr-rules`",
            "## 2026-12-03 · Owner rulings: the scripts audit and cleanup",
            "## 2026-12-03 · Correction to the 2026-12-02 14:19 entry"]


def log_rows(text):
    """Data rows of the section 3 experiments-log table."""
    start = text.index("\n## 3. Experiments log\n")
    end = text.index("\n## ", start + 1)
    return [l for l in text[start:end].split("\n")
            if l.startswith("| ") and not l.startswith("| Date |") and not l.startswith("|---")]


def problems(base):
    bad = []

    def blob(*a) -> bytes:
        r = subprocess.run(["git", *a], capture_output=True)
        if r.returncode or r.stderr.strip():
            bad.append(f"(git) git {' '.join(a[:3])}: exit {r.returncode}: {r.stderr.decode('utf-8', 'replace').strip()[:160]}")
        return r.stdout

    def git(*a) -> str:
        return blob(*a).decode("utf-8", "replace")

    dirty = git("status", "--porcelain", "--untracked-files=all")
    if dirty.strip():
        bad.append(f"(tree) uncommitted or untracked changes; the check judges the commit: {dirty.split(chr(10))[0]}")
    mb = git("merge-base", base, "HEAD").strip()
    if bad:
        return bad

    def text_at(rev, path, tag):
        try:
            return blob("show", f"{rev}:{path}").decode("utf-8")
        except UnicodeDecodeError as e:
            bad.append(f"{tag} {rev[:8]}:{path} is not valid UTF-8: {e}")
            return ""

    # (1)
    old, new = blob("show", f"{mb}:DECISIONS.md"), blob("show", "HEAD:DECISIONS.md")
    if not old or not new.startswith(old):
        bad.append("(1) HEAD:DECISIONS.md is not base plus appended text: an earlier entry changed")
    else:
        try:
            lines = new[len(old):].decode("utf-8").split("\n")
        except UnicodeDecodeError as e:
            lines = []
            bad.append(f"(1) appended text is not valid UTF-8: {e}")
        bad += [f"(1) appended text lacks the heading line {h!r}" for h in HEADINGS if lines.count(h) != 1]
    # (2)
    changed = {}
    for line in git("diff", "--name-status", "--no-renames", mb, "HEAD").splitlines():
        status, path = line.split("\t", 1)
        changed[path] = status
    want = {p: "M" for p in MODIFIED}
    bad += [f"(2) unexpected change: {s} {p}" for p, s in sorted(changed.items())
            if not p.startswith(FOLDER) and want.get(p) != s]
    bad += [f"(2) named file not changed: {p}" for p in sorted(set(want) - set(changed))]
    # (3)
    stat = git("diff", "--numstat", mb, "HEAD", "--", "docs/ACQUISITION.md").split()
    if stat[:2] != ["1", "0"]:
        bad.append(f"(3) docs/ACQUISITION.md: want 1 line added, 0 removed; got {stat[:2]}")
    head_rows = []
    try:
        base_rows = log_rows(text_at(mb, "docs/ACQUISITION.md", "(3)"))
        head_rows = log_rows(text_at("HEAD", "docs/ACQUISITION.md", "(3)"))
        extra = [r for r in head_rows if r not in base_rows]
        if [r for r in head_rows if r in base_rows] != base_rows or len(head_rows) != len(base_rows) + 1:
            bad.append(f"(3) experiments log: want the {len(base_rows)} base rows in order plus one; HEAD has {len(head_rows)}")
        elif len(extra) != 1 or PACKET not in extra[0].rstrip(" |").rsplit("|", 1)[-1]:
            bad.append(f"(3) the new experiments-log row's last cell does not name {PACKET}")
    except ValueError as e:
        bad.append(f"(3) experiments-log section not found: {e}")
    # (4) the working tree equals HEAD here, or (tree) has already failed
    r = subprocess.run([sys.executable, "tasks/acquisition-record-2026-11-24/check.py"], capture_output=True, text=True)
    m = re.search(r"^(\d+) experiments-log rows; 0 problems$", r.stdout, re.M)
    if r.returncode or r.stderr.strip() or not m or int(m.group(1)) != len(head_rows):
        bad.append(f"(4) acquisition-record check: exit {r.returncode}, want '{len(head_rows)} experiments-log rows; "
                   f"0 problems', got {(r.stdout + r.stderr).strip()[-160:]!r}")
    return bad


def plants(base):
    pre = subprocess.run(["git", "status", "--porcelain", "--untracked-files=all"], capture_output=True, text=True)
    if pre.returncode or pre.stderr.strip() or pre.stdout.strip():
        sys.exit(f"FAIL git status must succeed on a clean tree before cloning: exit {pre.returncode}: "
                 f"{(pre.stderr or pre.stdout).strip()[:160]}")
    mb = subprocess.run(["git", "merge-base", base, "HEAD"], capture_output=True, text=True, check=True).stdout.strip()
    tmp = tempfile.mkdtemp()
    clone = os.path.join(tmp, "p")
    try:
        subprocess.run(["git", "clone", "-q", "--no-hardlinks", ".", clone], check=True)
        g = lambda *a: subprocess.run(["git", "-c", "user.name=plant", "-c", "user.email=plant@invalid", *a],
                                      cwd=clone, capture_output=True, text=True, check=True)
        start = g("rev-parse", "HEAD").stdout.strip()

        def edit(path, old, new, data=None):
            p = os.path.join(clone, path)
            t = open(p, "rb").read()
            old, new = old.encode(), new.encode() if data is None else data
            assert t.count(old) == 1, f"plant did not take: {old[:40]!r} in {path}"
            open(p, "wb").write(t.replace(old, new))

        def commit():
            g("commit", "-qam", "plant")

        def moved_row():
            p = os.path.join(clone, "docs/ACQUISITION.md")
            lines = open(p, encoding="utf-8").read().split("\n")
            row = [l for l in lines if PACKET in l]
            assert len(row) == 1, "plant did not take: Muse row not found once"
            lines.remove(row[0])
            lines.insert(lines.index("## 4. What we evaluated and do not use") + 1, row[0])
            open(p, "w", encoding="utf-8").write("\n".join(lines))
            commit()

        def restored_locally():
            edit("DECISIONS.md", "Append-only record of why", "Append-only record of how"); commit()
            edit("DECISIONS.md", "Append-only record of how", "Append-only record of why")   # left uncommitted

        cases = [
            ("an earlier DECISIONS entry edited", "(1)",
             lambda: (edit("DECISIONS.md", "Append-only record of why", "Append-only record of how"), commit())),
            ("an extra changed file, README.md", "(2)",
             lambda: (open(os.path.join(clone, "README.md"), "a").write("\nplant\n"), commit())),
            ("the new packet dropped from PACKETS", "(4)",
             lambda: (edit("tasks/acquisition-record-2026-11-24/check.py", ',\n           "muse-capture-pilot-2026-12-02"}', "}"), commit())),
            ("the Muse row moved below the experiments log", "(3)", moved_row),
            ("an earlier entry edited in the commit, restored only in the working folder", "(tree)", restored_locally),
            ("an invalid UTF-8 byte in the appended Muse entry", "(1)",
             lambda: (edit("DECISIONS.md", "Muse reads nothing", "", data=b"Muse reads \xff nothing"), commit())),
        ]
        ok = True
        for what, tag, plant in cases:
            g("reset", "-q", "--hard", start)
            plant()
            r = subprocess.run([sys.executable, FOLDER + "check.py", mb], cwd=clone, capture_output=True, text=True)
            good = r.returncode == 1 and f"FAIL {tag}" in r.stdout
            ok &= good
            print(f"plant: {what}: exit {r.returncode} -> {'caught ' + tag if good else 'WRONG: ' + r.stdout.strip()[-200:]}")
        g("reset", "-q", "--hard", start)
        r = subprocess.run([sys.executable, FOLDER + "check.py", mb], cwd=clone, capture_output=True, text=True)
        ok &= r.returncode == 0
        print(f"clean clone: exit {r.returncode}, {(r.stdout.strip() or r.stderr.strip()).splitlines()[-1]}")
        return ok
    finally:
        shutil.rmtree(tmp)


if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if a != "--plants"]
    base = args[0] if args else "origin/main"
    if "--plants" in sys.argv:
        sys.exit(0 if plants(base) else 1)
    found = problems(base)
    print("\n".join(f"FAIL {b}" for b in found) or "PASS w50-docs check at HEAD: DECISIONS append-only, named files "
          "only, one new experiments-log row naming the packet, acquisition-record check counts it")
    sys.exit(1 if found else 0)
