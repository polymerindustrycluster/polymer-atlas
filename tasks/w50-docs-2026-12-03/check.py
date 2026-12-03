#!/usr/bin/env python3
"""Check the W50 docs PR. It judges the commit HEAD, never the working folder, and fails (exit 1, naming each problem)
unless:
(tree) `git status` reports nothing and writes no warning (a PASS must not cover local edits; files git ignores are
       not part of the commit);
(git)  every git call exits 0 with nothing on stderr;
(1) HEAD:DECISIONS.md is the fork point's bytes plus appended UTF-8 text holding each new heading as a whole line;
(2) mb..HEAD changes exactly the named files, plus this folder;
(3) HEAD:docs/ACQUISITION.md gains one line and loses none; parsed by the acquisition checker's own parser as
    committed at HEAD, its experiments log is the base log plus one 7-cell row whose Where cell names
    `muse-capture-pilot-2026-12-02`;
(4) the acquisition checker as committed at HEAD finds no problem in HEAD:docs/ACQUISITION.md, with every path it
    names looked up in the HEAD tree (never the working folder).

    python3 tasks/w50-docs-2026-12-03/check.py [base-ref]     default origin/main; compares with the fork point
    python3 tasks/w50-docs-2026-12-03/check.py --plants       ten defects in a temp clone; each must fail
"""
import os, re, shutil, subprocess, sys, tempfile, types

FOLDER = "tasks/w50-docs-2026-12-03/"
PACKET = "`muse-capture-pilot-2026-12-02`"
MODIFIED = {"DECISIONS.md", "docs/ACQUISITION.md", "docs/ci/README.md", "tasks/QUEUE.md",
            "tasks/acquisition-record-2026-11-24/check.py", "tasks/docs-entry-2026-12-02/README.md"}
HEADINGS = ["## 2026-12-02 · 18:41 Muse capture pilot: a one-pilot exception to the declared user agent",
            "## 2026-12-02 · 23:15 Actions policy for `pr-rules`",
            "## 2026-12-03 · Owner rulings: the scripts audit and cleanup",
            "## 2026-12-03 · Correction to the 2026-12-02 14:19 entry"]


CHECKER = "tasks/acquisition-record-2026-11-24/check.py"


class TreePath:
    """A path in the HEAD tree; exists() asks git, never the working folder."""
    def __init__(self, p, bad):
        self.p, self.bad = p, bad

    def __truediv__(self, p):
        return TreePath(f"{self.p}/{p}".lstrip("/"), self.bad)

    def exists(self):
        r = subprocess.run(["git", "cat-file", "-t", f"HEAD:{self.p}"], capture_output=True, text=True)
        if r.returncode == 0 and not r.stderr.strip():
            return True
        if "does not exist" not in r.stderr and "exists on disk, but not in" not in r.stderr:
            self.bad.append(f"(4) git cat-file HEAD:{self.p}: exit {r.returncode}: {r.stderr.strip()[:120]}")
        return False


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
    # (3) and (4) use the acquisition checker as committed at HEAD
    stat = git("diff", "--numstat", mb, "HEAD", "--", "docs/ACQUISITION.md").split()
    if stat[:2] != ["1", "0"]:
        bad.append(f"(3) docs/ACQUISITION.md: want 1 line added, 0 removed; got {stat[:2]}")
    src = blob("show", f"HEAD:{CHECKER}")
    mod = types.ModuleType("acquisition_check_at_head")
    mod.__file__ = os.path.abspath(CHECKER)
    try:
        exec(compile(src.decode("utf-8"), f"HEAD:{CHECKER}", "exec"), mod.__dict__)
        base_text, head_text = text_at(mb, "docs/ACQUISITION.md", "(3)"), text_at("HEAD", "docs/ACQUISITION.md", "(3)")
        base_rows, head_rows = mod.log_rows(base_text), mod.log_rows(head_text)
        extra = [r for r in head_rows if r not in base_rows]
        if [r for r in head_rows if r in base_rows] != base_rows or len(head_rows) != len(base_rows) + 1 or len(extra) != 1:
            bad.append(f"(3) experiments log: want the {len(base_rows)} base rows in order plus one; HEAD has {len(head_rows)}")
        elif len(extra[0]) != 7 or PACKET.strip("`") not in re.findall(r"`([^`]+)`", extra[0][6]):
            bad.append(f"(3) the new experiments-log row ({len(extra[0])} cells) has no Where cell naming {PACKET}")
        found = mod.problems(head_text, root=TreePath("", bad))
        bad += [f"(4) acquisition checker at HEAD: {x}" for x in found]
    except (Exception, SystemExit) as e:   # a broken checker, an exit at import or a missing section must fail, never pass
        bad.append(f"(4) acquisition checker at HEAD could not run: {type(e).__name__}: {str(e)[:160]}")
    return bad


def plants(base):
    pre = subprocess.run(["git", "status", "--porcelain", "--untracked-files=all"], capture_output=True, text=True)
    if pre.returncode or pre.stderr.strip() or pre.stdout.strip():
        sys.exit(f"FAIL git status must succeed on a clean tree before cloning: exit {pre.returncode}: "
                 f"{(pre.stderr or pre.stdout).strip()[:160]}")
    mb = subprocess.run(["git", "merge-base", base, "HEAD"], capture_output=True, text=True, check=True).stdout.strip()
    tmp = tempfile.mkdtemp()
    clone = os.path.join(tmp, "p")
    aside = os.path.join(tmp, "aside")
    try:
        subprocess.run(["git", "clone", "-q", "--no-local", ".", clone], check=True)   # own object store, no alternates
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

        def masked_checker():   # committed checker rejects the packet; the working copy hides it from git status
            edit(CHECKER, ',\n           "muse-capture-pilot-2026-12-02"}', "}"); commit()
            edit(CHECKER, '"materials-ceiling-2026-12-02"}', '"materials-ceiling-2026-12-02",\n           "muse-capture-pilot-2026-12-02"}')
            g("update-index", "--assume-unchanged", CHECKER)
            assert not g("status", "--porcelain").stdout.strip(), "plant did not take: status not clean"

        def cr_split_row():   # the packet name pushed past a bare carriage return
            edit("docs/ACQUISITION.md", "| Rejected. Under both stop lines (4 of 15; 4 of 5). | controller packet",
                 "| Rejected. Under both stop lines (4 of 15; 4 of 5). | controller packet\r")
            commit()

        def checker_blob_missing():   # git cannot read HEAD's acquisition checker; the working copy is intact
            sha = g("rev-parse", f"HEAD:{CHECKER}").stdout.strip()
            objs = os.path.join(clone, ".git", "objects")
            keep = [l.split()[0] for l in g("rev-list", "--objects", "--all").stdout.splitlines()]
            os.makedirs(os.path.join(tmp, "newpack"))
            subprocess.run(["git", "pack-objects", "-q", os.path.join(tmp, "newpack", "pack")], cwd=clone, check=True,
                           input="\n".join(o for o in keep if o != sha) + "\n", text=True, capture_output=True)
            os.makedirs(aside)
            for e in os.listdir(objs):
                if e == "pack" or re.fullmatch(r"[0-9a-f]{2}", e):
                    os.rename(os.path.join(objs, e), os.path.join(aside, e))
            os.rename(os.path.join(tmp, "newpack"), os.path.join(objs, "pack"))
            r = subprocess.run(["git", "show", f"HEAD:{CHECKER}"], cwd=clone, capture_output=True)
            assert r.returncode != 0, "plant did not take: the checker blob still reads"

        def restore_objects():
            objs = os.path.join(clone, ".git", "objects")
            if os.path.isdir(aside):
                shutil.rmtree(os.path.join(objs, "pack"))
                for e in os.listdir(aside):
                    os.rename(os.path.join(aside, e), os.path.join(objs, e))
                os.rmdir(aside)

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
            ("committed checker rejects the packet, masked by assume-unchanged", "(4)", masked_checker),
            ("the Muse row split by a bare carriage return before its Where cell", "(3)", cr_split_row),
            ("HEAD's acquisition checker blob unreadable, working copy intact", "(4)", checker_blob_missing),
            ("the committed acquisition checker exits 0 at import", "(4)",
             lambda: (open(os.path.join(clone, CHECKER), "a").write("\nsys.exit(0)\n"), commit())),
        ]
        ok = True
        for what, tag, plant in cases:
            restore_objects()
            g("update-index", "--no-assume-unchanged", CHECKER)
            g("reset", "-q", "--hard", start)
            plant()
            r = subprocess.run([sys.executable, FOLDER + "check.py", mb], cwd=clone, capture_output=True, text=True)
            good = r.returncode == 1 and f"FAIL {tag}" in r.stdout
            ok &= good
            print(f"plant: {what}: exit {r.returncode} -> {'caught ' + tag if good else 'WRONG: ' + r.stdout.strip()[-200:]}")
        restore_objects()
        g("update-index", "--no-assume-unchanged", CHECKER)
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
