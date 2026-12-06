#!/usr/bin/env python3
"""controls.py [BASE] -- undo one of check.py's guards at a time in a throwaway detached worktree of HEAD, commit, and
require plants.py to run to its end and miss at least one plant there, printing no address or number, while check.py
still passes the unplanted commit (so a miss comes from the undone guard, not from a broken check). HEAD as committed
must pass every plant. An undo that breaks check.py before it reads any evidence (CRASHES) must not be credited. Usage: python3 tasks/privacy-cut-at-mobile-2026-12-06/controls.py [BASE].
Exit 1 if a control is not held. Prints only control names, plants.py's exit code and its last line."""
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
LEAK = re.compile(r"[A-Za-z0-9.!#$%&'*+/=?^_`{|}~-]+(?:@|\s*\[at\]\s*)[A-Za-z0-9.-]+\.[A-Za-z]{2,}|\+?\d[\d ()./-]{5,}\d", re.I)
SCORE = re.compile(r"(\d+) of (\d+) caught")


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
    "files read with newline translation": lambda wt: edit(  # file reads only; the gate's archive stays bytes
        wt, 'return git_bytes(*a).decode("utf-8")  # bytes decoded: no newline translation',
        'return subprocess.run(["git", "-C", TOP, *a], capture_output=True, check=True, text=True).stdout'),
    "the expected rows not compared": lambda wt: edit(wt, "    if set(changed) != EXPECTED:", "    if False:"),
    "the summary printed unmasked": lambda wt: edit(wt, 'print(mask(f"base {base[:10]}', 'print((f"base {base[:10]}'),
    "forms left scanned by physical line": lambda wt: edit(
        wt, 'left = [x for path in shards for x in forms_left(path, git("show", f"HEAD:{path}"), targets)]',
        'left = [f"{path}:{i}" for path in shards for i, line in enumerate(git("show", f"HEAD:{path}").split("\\n"), 1) '
        'if targets(line)]'),
    "mode changes ignored": lambda wt: edit(wt, 'bad.append(f"{path}: mode changed")', "pass"),
    "the untracked refusal prints a number": lambda wt: edit(
        wt, 'sys.exit("check.py: the tree has uncommitted', 'sys.exit("check.py: 330-555-0199 the tree has uncommitted'),
}


CRASHES = {  # Codex #608 round 2: check.py fails before reading evidence; plants.py misses plants, but no guard was tested
    "check.py crashes on the gate archive (the round-1 newline control)": lambda wt: edit(
        wt, 'return subprocess.run(["git", "-C", TOP, *a], capture_output=True, check=True).stdout',
        'return subprocess.run(["git", "-C", TOP, *a], capture_output=True, check=True, text=True).stdout.encode()'),
}
HEAD_PASSES = "caught  HEAD without plants (passes, masked)"


def plants(wt, base):
    r = subprocess.run([sys.executable, str(Path(wt) / REL / "plants.py"), base], cwd=wt, capture_output=True, text=True)
    out = (r.stdout + r.stderr).strip()
    lines = out.splitlines()
    score = SCORE.fullmatch(lines[-1]) if lines else None
    head_ok = any(line.startswith(HEAD_PASSES) for line in lines)
    return r.returncode, (int(score[1]), int(score[2])) if score else None, bool(LEAK.search(out)), head_ok, lines[-1] if lines else ""


def main():
    base = sys.argv[1] if len(sys.argv) > 1 else git(TOP, "merge-base", "HEAD", "origin/main").strip()
    tmp = tempfile.mkdtemp(prefix="cut5-controls-")
    wt = str(Path(tmp) / "wt")
    git(TOP, "worktree", "add", "--detach", wt, "HEAD")
    head = git(wt, "rev-parse", "HEAD").strip()
    rows = []
    try:
        code, score, leaked, head_ok, last = plants(wt, base)
        rows.append((code == 0 and score is not None and score[0] == score[1] and not leaked and head_ok,
                     "HEAD as committed (every plant caught)", code, "OUTPUT LEAKED" if leaked else last))
        for name, undo in (*CONTROLS.items(), *CRASHES.items()):
            git(wt, "reset", "-q", "--hard", head)
            undo(wt)
            git(wt, "add", "-A")
            git(wt, "-c", "user.name=control", "-c", "user.email=control@example.invalid", "commit", "-qm", f"control: {name}")
            code, score, leaked, head_ok, last = plants(wt, base)
            ran = score is not None and score[0] < score[1]  # plants.py reached its end and missed a plant
            credited = code == 1 and ran and not leaked and head_ok
            note = ("OUTPUT LEAKED" if leaked else f"plants.py did not reach its end: {last[:80]}" if not ran
                    else last if head_ok else f"{last}; check.py fails the unplanted commit")
            if name in CRASHES:  # held when not credited
                rows.append((not credited and not leaked, f"{name}, not credited", code, note))
            else:
                rows.append((credited, name, code, note))
    finally:
        subprocess.run(["git", "-C", TOP, "worktree", "remove", "--force", wt], capture_output=True)
        shutil.rmtree(tmp, ignore_errors=True)
    for ok, name, code, note in rows:
        print("held   " if ok else "MISSED ", f"{name}: plants.py exit {code}; {LEAK.sub('[masked]', note)}")
    missed = sum(1 for ok, *_ in rows if not ok)
    print(f"{len(rows) - missed} of {len(rows)} held")
    return 1 if missed else 0


if __name__ == "__main__":
    sys.exit(main())
