#!/usr/bin/env python3
"""controls.py [--selftest] -- the reviewers' regression controls (Codex #605 rounds 1 to 3): undo one fix at a time in
a throwaway detached worktree of HEAD, commit, and require plants.py to fail there without printing any address-shaped
text; an edit to cut.py hidden by assume-unchanged must leave plants.py's whole output unchanged.
--selftest plants the two defects round 3 found in plants.py (its report unmasked; the role plant reading cut.py from
the working copy), each in its own commit, and requires this script to fail on each.
The hidden edit drops, from ROLE and SHARED in the working copy, the word that keeps the role plant's address (the first
address the committed classifier keeps), so a plant that read the working copy would move (Codex #605 round 4).
Usage: python3 tasks/privacy-quote-emails-2026-12-05/controls.py [--selftest]. Exit 1 if a control is missed.
Prints only control names, plants.py's exit code and its last line (plants.py masks what it prints)."""
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
TOP = subprocess.run(["git", "rev-parse", "--show-toplevel"], cwd=HERE, capture_output=True, text=True, check=True).stdout.strip()
REL = HERE.relative_to(TOP)
git = lambda wt, *a: subprocess.run(["git", "-C", wt, *a], capture_output=True, text=True, check=True).stdout
LEAK = re.compile(r"[A-Za-z0-9.!#$%&'*+/=?^_`{|}~-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}"  # check.py's two patterns
                  r"|[A-Za-z0-9._%+-]+\s*[\[({<]\s*at\s*[\])}>]\s*[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)+", re.I)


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
SELFTEST = {  # Codex #605 round 3: each must make this script fail
    "plants.py prints its report unmasked": ("plants.py", 'print("\\n".join(mask(line) for line in report))',
                                             'print("\\n".join(report))'),
    "the role plant reads cut.py from the working copy": (
        "plants.py", "def plant_role_cut(wt):\n",
        'def plant_role_cut(wt):\n    ns = {"__name__": "working copy"}\n    exec((HERE / "cut.py").read_text(), ns)\n'
        '    keep = ns["keep"]\n'),
}


def plants(wt):
    r = subprocess.run([sys.executable, str(Path(wt) / REL / "plants.py")], cwd=wt, capture_output=True, text=True)
    return r.returncode, r.stdout + r.stderr


def last(out):
    lines = out.strip().splitlines()
    return lines[-1] if lines else ""


def commit(wt, message):
    git(wt, "add", "-A")
    git(wt, "-c", "user.name=control", "-c", "user.email=control@example.invalid", "commit", "-qm", message)


def hide_role_word(wt):
    """Drop from ROLE and SHARED, in the working copy only, the word that keeps the role plant's address."""
    p = Path(wt) / REL / "cut.py"
    text = p.read_text()
    committed = {"__name__": "committed"}
    exec(text, committed)
    address = next((m.group() for f in sorted((Path(wt) / "data").glob("evidence_*.csv"))
                    for line in f.read_text(encoding="utf-8").split("\n") for m in committed["EM"].finditer(line)
                    if committed["keep"](m.group())), None)
    if address is None:
        raise SystemExit("controls.py: no kept address in the evidence shards; the hidden-edit control would prove nothing")
    word = address.split("@")[0].lower()
    edited = text.replace('CUT = "[email removed]"\n',
                          f'CUT = "[email removed]"\nROLE, SHARED = ROLE - {{{word!r}}}, SHARED - {{{word!r}}}\n', 1)
    hidden = {"__name__": "hidden"}
    exec(edited, hidden)
    if edited == text or hidden["keep"](address):
        raise SystemExit("controls.py: the hidden edit leaves the role plant's address kept; the control would prove nothing")
    p.write_text(edited)


def controls(wt):
    """(held, name, plants.py exit, note) for HEAD as committed, each control, and the hidden cut.py edit."""
    head = git(wt, "rev-parse", "HEAD").strip()
    code0, out0 = plants(wt)
    rows = [(code0 == 0 and not LEAK.search(out0), "HEAD as committed (plants pass, nothing unmasked)", code0, last(out0))]
    for name, undo in CONTROLS.items():
        git(wt, "reset", "-q", "--hard", head)
        undo(wt)
        commit(wt, f"control: {name}")
        code, out = plants(wt)
        leaked = bool(LEAK.search(out))
        rows.append((code != 0 and not leaked, name, code, "ADDRESS-SHAPED TEXT PRINTED" if leaked else last(out)))
    git(wt, "reset", "-q", "--hard", head)
    git(wt, "update-index", "--assume-unchanged", f"{REL}/cut.py")
    hide_role_word(wt)
    code, out = plants(wt)
    rows.append((code == code0 and out == out0, "cut.py edited on disk behind assume-unchanged (whole output unchanged)",
                 code, "same output as HEAD" if out == out0 else "OUTPUT CHANGED"))
    git(wt, "update-index", "--no-assume-unchanged", f"{REL}/cut.py")
    git(wt, "reset", "-q", "--hard", head)
    return rows


def in_worktree(fn):
    tmp = tempfile.mkdtemp(prefix="privacy-controls-")
    wt = str(Path(tmp) / "wt")
    git(TOP, "worktree", "add", "--detach", wt, "HEAD")
    try:
        return fn(wt)
    finally:
        subprocess.run(["git", "-C", TOP, "worktree", "remove", "--force", wt], capture_output=True)
        shutil.rmtree(tmp, ignore_errors=True)


def selftest(wt):
    rows = []
    head = git(wt, "rev-parse", "HEAD").strip()
    for name, (file, old, new) in SELFTEST.items():
        git(wt, "reset", "-q", "--hard", head)
        edit(wt, file, old, new)
        commit(wt, f"selftest: {name}")
        r = subprocess.run([sys.executable, str(Path(wt) / REL / "controls.py")], cwd=wt, capture_output=True, text=True)
        missed = [l.split(":")[0].strip() for l in r.stdout.splitlines() if l.startswith("MISSED")]
        rows.append((r.returncode != 0 and not LEAK.search(r.stdout + r.stderr), f"selftest, {name}", r.returncode,
                     f"controls.py missed: {'; '.join(missed)}" if missed else last(r.stdout + r.stderr)))
    return rows


def main():
    rows = in_worktree(selftest if "--selftest" in sys.argv[1:] else controls)
    for ok, name, code, note in rows:
        print("held   " if ok else "MISSED ", f"{name}: exit {code}; {note}")
    missed = sum(1 for ok, *_ in rows if not ok)
    print(f"{len(rows) - missed} of {len(rows)} held")
    return 1 if missed else 0


if __name__ == "__main__":
    sys.exit(main())
