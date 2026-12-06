#!/usr/bin/env python3
"""controls.py -- the reviewers' regression controls (Codex #605 rounds 1 and 2): undo one fix at a time in a throwaway
detached worktree of HEAD, commit, and require plants.py to fail there; an edit hidden by assume-unchanged must change
nothing. Usage: python3 tasks/privacy-quote-emails-2026-12-05/controls.py. Exit 1 if plants.py misses an undone fix.
Prints only control names, plants.py's exit code and its last line (plants.py masks what it prints)."""
import re, shutil, subprocess, sys, tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
TOP = subprocess.run(["git", "rev-parse", "--show-toplevel"], cwd=HERE, capture_output=True, text=True, check=True).stdout.strip()
REL = HERE.relative_to(TOP)
git = lambda wt, *a: subprocess.run(["git", "-C", wt, *a], capture_output=True, text=True, check=True).stdout


def edit(wt, name, old, new):
    p = Path(wt) / REL / name
    s = p.read_text()
    if s.count(old) != 1:
        raise SystemExit(f"controls.py: {name} no longer holds the text this control undoes; the control would prove nothing")
    p.write_text(s.replace(old, new))


CONTROLS = {
    "check.py reads with newline translation": lambda wt: edit(
        wt, "check.py", 'capture_output=True, check=True).stdout.decode("utf-8")',
        'capture_output=True, check=True, text=True).stdout'),
    "check.py prints unmasked": lambda wt: edit(wt, "check.py", 'return AT.sub("[address]", ANY.sub("[address]", s))', "return s"),
    "the round-1 classifier (no SHARED, no welcome) and its cuts": lambda wt: (
        edit(wt, "cut.py", 'SHARED = {"spraycoreinfo", "talent-acquisition", "runi-us", "info.na"}', "SHARED = set()"),
        edit(wt, "cut.py", ',\n        "welcome"}', "}"),
        subprocess.run([sys.executable, str(Path(wt) / REL / "cut.py")], cwd=wt, capture_output=True, check=True)),
}


def plants(wt):
    r = subprocess.run([sys.executable, str(Path(wt) / REL / "plants.py")], cwd=wt, capture_output=True, text=True)
    out = (r.stdout + r.stderr).strip().splitlines()
    return r.returncode, out[-1] if out else ""


def main():
    tmp = tempfile.mkdtemp(prefix="privacy-controls-")
    wt = str(Path(tmp) / "wt")
    git(TOP, "worktree", "add", "--detach", wt, "HEAD")
    head = git(wt, "rev-parse", "HEAD").strip()
    rows = []
    try:
        for name, undo in CONTROLS.items():
            git(wt, "reset", "-q", "--hard", head)
            undo(wt)
            git(wt, "add", "-A")
            git(wt, "-c", "user.name=control", "-c", "user.email=control@example.invalid", "commit", "-qm", f"control: {name}")
            code, last = plants(wt)
            rows.append((code != 0, name, code, last))
        git(wt, "reset", "-q", "--hard", head)
        git(wt, "update-index", "--assume-unchanged", f"{REL}/cut.py")
        p = Path(wt) / REL / "cut.py"
        p.write_text(p.read_text().replace('"info", ', "", 1).replace('"runi-us", ', "", 1))
        code, last = plants(wt)
        rows.append((code == 0, "cut.py edited on disk behind assume-unchanged (must change nothing)", code, last))
    finally:
        subprocess.run(["git", "-C", TOP, "worktree", "remove", "--force", wt], capture_output=True)
        shutil.rmtree(tmp, ignore_errors=True)
    for ok, name, code, last in rows:
        print("held   " if ok else "MISSED ", f"{name}: plants.py exit {code}; {last}")
    missed = sum(1 for ok, *_ in rows if not ok)
    print(f"{len(rows) - missed} of {len(rows)} controls held")
    return 1 if missed else 0


if __name__ == "__main__":
    sys.exit(main())
