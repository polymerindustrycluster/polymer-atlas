#!/usr/bin/env python3
"""controls.py [BASE] -- undo one of check.py's guards at a time in a throwaway detached worktree of HEAD, commit, and
require plants.py to fail there. Usage: python3 tasks/privacy-cut-at-mobile-2026-12-06/controls.py [BASE].
Exit 1 if plants.py misses an undone guard. Prints only control names, plants.py's exit code and its last line."""
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
TOP = subprocess.run(["git", "rev-parse", "--show-toplevel"], cwd=HERE, capture_output=True, text=True, check=True).stdout.strip()
REL = HERE.relative_to(TOP)
git = lambda wt, *a: subprocess.run(["git", "-C", wt, *a], capture_output=True, text=True, check=True).stdout


def edit(wt, old, new):
    p = Path(wt) / REL / "check.py"
    s = p.read_text()
    if s.count(old) != 1:
        raise SystemExit("controls.py: check.py no longer holds the text this control undoes; the control would prove nothing")
    p.write_text(s.replace(old, new))


CONTROLS = {
    "the gate loaded from the working copy": lambda wt: edit(
        wt, 'sys.path.insert(0, str(Path(tmp) / "scripts"))\n    import check_evidence_binding as gate\n'
            '    if not str(Path(gate.__file__).resolve()).startswith(str(Path(tmp).resolve())):',
        'sys.path.insert(0, str(Path(TOP) / "scripts"))\n    import check_evidence_binding as gate\n    if False:'),
    "files read with newline translation": lambda wt: edit(
        wt, 'return subprocess.run(["git", "-C", TOP, *a], capture_output=True, check=True).stdout',
        'return subprocess.run(["git", "-C", TOP, *a], capture_output=True, check=True, text=True).stdout.encode()'),
    "the expected rows not compared": lambda wt: edit(wt, "    if set(changed) != EXPECTED:", "    if False:"),
}


def main():
    base = sys.argv[1] if len(sys.argv) > 1 else git(TOP, "merge-base", "HEAD", "origin/main").strip()
    tmp = tempfile.mkdtemp(prefix="cut5-controls-")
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
            r = subprocess.run([sys.executable, str(Path(wt) / REL / "plants.py"), base], cwd=wt, capture_output=True, text=True)
            out = (r.stdout + r.stderr).strip().splitlines()
            rows.append((r.returncode != 0, name, r.returncode, out[-1] if out else ""))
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
