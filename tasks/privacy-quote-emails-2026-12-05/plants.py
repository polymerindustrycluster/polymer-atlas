#!/usr/bin/env python3
"""plants.py -- plant each defect check.py exists to catch, in a throwaway detached worktree of HEAD, and require that it
adds the expected FAIL line to check.py's output (a bare FAIL proves nothing: HEAD may already fail on a parked or open
row), that nothing check.py prints holds an "@", and that a change check.py must ignore changes nothing.
Usage: python3 tasks/privacy-quote-emails-2026-12-05/plants.py (from anywhere in the repo). Exit 1 if any plant is missed."""
import re, shutil, subprocess, sys, tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
TOP = subprocess.run(["git", "rev-parse", "--show-toplevel"], cwd=HERE, capture_output=True, text=True, check=True).stdout.strip()
REL = HERE.relative_to(TOP)
sys.path.insert(0, str(HERE))
from cut import CUT, EM, keep  # noqa: E402

git = lambda wt, *a: subprocess.run(["git", "-C", wt, *a], capture_output=True, text=True, check=True).stdout


def check(wt, cwd=None):
    r = subprocess.run([sys.executable, str(Path(wt) / REL / "check.py")], cwd=cwd or wt, capture_output=True, text=True)
    return r.returncode, r.stdout + r.stderr


def lines(wt, path):
    return open(Path(wt) / path, newline="", encoding="utf-8").read().split("\n")


def write(wt, path, ls):
    open(Path(wt) / path, "w", newline="", encoding="utf-8").write("\n".join(ls))


def cut_lines(wt, path):
    return [i for i, l in enumerate(lines(wt, path)) if CUT in l]


def plant_role_cut(wt):
    for p in sorted((Path(wt) / "data").glob("evidence_*.csv")):
        ls = lines(wt, f"data/{p.name}")
        for i, l in enumerate(ls):
            m = next((m for m in EM.finditer(l) if keep(m.group())), None)
            if m:
                ls[i] = l[:m.start()] + CUT + l[m.end():]
                write(wt, f"data/{p.name}", ls)
                return f"data/{p.name}: differs from the email cut of BASE at line(s) {i + 1}"


def plant_restore(wt, base):
    path = "data/evidence_people.csv"
    i = cut_lines(wt, path)[0]
    ls = lines(wt, path)
    ls[i] = git(wt, "show", f"{base}:{path}").split("\n")[i]
    write(wt, path, ls)
    return f"{path}:{i + 1}: an individual's address is left"


def plant_line_end(wt):
    path = "data/evidence_programs.csv"  # a shard the cut does not touch
    ls = lines(wt, path)
    ls[4] = ls[4].replace(" ", "\r", 1)  # a lone CR inside a cell: git's eol=lf keeps it (it rewrites only CRLF)
    write(wt, path, ls)
    return f"{path}: differs from the email cut of BASE at line(s) 5"


def plant_swap(wt):
    path = "data/evidence_people.csv"
    a, b = cut_lines(wt, path)[:2]
    ls = lines(wt, path)
    ls[a], ls[b] = ls[b], ls[a]
    write(wt, path, ls)
    return f"{path}: differs from the email cut of BASE at line(s) {a + 1}, {b + 1}"


def plant_quote(wt):
    path = "data/evidence_sites_WI.csv"
    i = cut_lines(wt, path)[0]
    ls = lines(wt, path)
    eid, rest = ls[i].split(",", 1)
    ls[i] = f'"{eid}",{rest}'
    write(wt, path, ls)
    return f"{path}: differs from the email cut of BASE at line(s) {i + 1}"


def plant_extra_space(wt):
    path = "data/evidence_sites_TX.csv"
    i = cut_lines(wt, path)[0]
    ls = lines(wt, path)
    ls[i] = ls[i].replace(CUT, CUT + " ", 1)
    write(wt, path, ls)
    return f"{path}: differs from the email cut of BASE at line(s) {i + 1}"


def plant_no_address_line(wt):
    path = "data/evidence_sites_MO.csv"
    ls = lines(wt, path)
    i = next(k for k, l in enumerate(ls[1:], 1) if l and "@" not in l and CUT not in l)
    ls[i] = ls[i].replace(",", ", ", 1)
    write(wt, path, ls)
    return f"{path}: differs from the email cut of BASE at line(s) {i + 1}"


def plant_shard_left_uncut(wt, base):
    path = "data/evidence_sites_NJ.csv"
    i = cut_lines(wt, path)[0]
    open(Path(wt) / path, "w", newline="", encoding="utf-8").write(git(wt, "show", f"{base}:{path}"))
    return f"{path}:{i + 1}: an individual's address is left"


def plant_decisions(wt):
    p = Path(wt) / "DECISIONS.md"
    p.write_text(p.read_text(encoding="utf-8").replace("\n", "\nplant ", 1), encoding="utf-8")  # an edit, not an append
    return "DECISIONS.md: changed other than by appending"


def plant_at_form(wt):
    path = "data/evidence_programs.csv"  # not EVD-399726, the parked row
    ls = lines(wt, path)
    ls[5] = ls[5].replace(" ", " jane.roe [at] example.edu ", 1)
    write(wt, path, ls)
    return f"{path}:6: an individual's address is left"


def plant_address_in_a_file_name(wt):
    (Path(wt) / "docs" / "first.last@example.edu.md").write_text("plant\n")
    return "A [address]: only modified"  # the mask takes the whole path: "/" and "." are address characters


def main():
    base = git(TOP, "merge-base", "HEAD", "origin/main").strip()
    tmp = tempfile.mkdtemp(prefix="privacy-plants-")
    wt = str(Path(tmp) / "wt")
    git(TOP, "worktree", "add", "--detach", wt, "HEAD")
    head = git(wt, "rev-parse", "HEAD").strip()
    results = []
    try:
        code0, out0 = check(wt)
        before = {l for l in out0.splitlines() if l.startswith("FAIL ")}
        committed = {"role address cut": plant_role_cut, "one individual's address restored": lambda w: plant_restore(w, base),
                     "lone CR in a shard the cut leaves alone": plant_line_end, "two cut rows swapped": plant_swap,
                     "quotes added around a field of a cut row": plant_quote, "extra space in a cut line": plant_extra_space,
                     "edit to a line with no address": plant_no_address_line,
                     "a shard left uncut": lambda w: plant_shard_left_uncut(w, base), "an existing DECISIONS.md line edited": plant_decisions,
                     "a bracketed-at address in a row not parked": plant_at_form,
                     "an address in a file name": plant_address_in_a_file_name}
        for name, plant in committed.items():
            git(wt, "reset", "-q", "--hard", head)
            git(wt, "clean", "-qfd")
            want = plant(wt)
            git(wt, "add", "-A")
            git(wt, "-c", "user.name=plant", "-c", "user.email=plant@example.invalid", "commit", "-qm", f"plant: {name}")
            for where in (wt, str(Path(wt) / REL)):  # from the root and from the task folder
                code, out = check(wt, where)
                new = [l for l in out.splitlines() if l.startswith("FAIL ") and l not in before]
                ok = code == 1 and any(want in l for l in new) and "@" not in out
                results.append((ok, name + ("" if where == wt else ", run from the task folder"), want if ok else f"{want} | got: {new}"))
        git(wt, "reset", "-q", "--hard", head)
        git(wt, "clean", "-qfd")
        (Path(wt) / "data" / "evidence_zz.csv").write_text("evidence_id\n")
        code, out = check(wt)
        results.append((code == 1 and "untracked" in out, "an untracked evidence shard", "refused: uncommitted or untracked"))
        (Path(wt) / "data" / "evidence_zz.csv").unlink()
        git(wt, "update-index", "--assume-unchanged", f"{REL}/cut.py")
        p = Path(wt) / REL / "cut.py"
        p.write_text(re.sub(r'"info", ', "", p.read_text(), count=1))
        code, out = check(wt)
        results.append((code == code0 and out == out0, "ROLE edited on disk behind assume-unchanged", "same result as HEAD"))
    finally:
        subprocess.run(["git", "-C", TOP, "worktree", "remove", "--force", wt], capture_output=True)
        shutil.rmtree(tmp, ignore_errors=True)
    print(f"HEAD without plants: exit {code0}, {len(before)} FAIL line(s)")
    for ok, name, want in results:
        print("caught " if ok else "MISSED ", f"{name}: {want}")
    missed = sum(1 for ok, *_ in results if not ok)
    print(f"{len(results) - missed} of {len(results)} caught")
    return 1 if missed else 0


if __name__ == "__main__":
    sys.exit(main())
