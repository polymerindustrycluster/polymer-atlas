#!/usr/bin/env python3
"""check.py [BASE] -- the deterministic check for the email cut (owner ruling 2026-12-05, "Cut the address in place").

Judges the commit: every file is read with `git show` from the repository root, as bytes, wherever the caller stands;
ROLE and SHARED come from cut.py as committed. Fails (exit 1) on any uncommitted or untracked file, and when:
  1. a file other than a modified data/evidence_*.csv, tasks/QUEUE.md, DECISIONS.md (appended to only) or this folder
     changed;
  2. a changed evidence shard at HEAD is not byte for byte its BASE text with each individual's address (not a ROLE or
     SHARED local part) replaced by "[email removed]": a role address cut, a partial cut, a moved row, a changed line
     ending or quote all fail;
  3. any evidence shard at HEAD holds an address-shaped string whose local part is not ROLE or SHARED, or an address
     written with a bracketed "at" ("name [at] host.edu"), unless PARKED by owner ruling;
  4. it read no evidence shard.
BASE defaults to the merge-base of HEAD and origin/main. Prints counts and path:line only; any address-shaped text in
what it prints is masked."""
import ast, re, subprocess, sys
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
TOP = subprocess.run(["git", "rev-parse", "--show-toplevel"], cwd=HERE, capture_output=True, text=True, check=True).stdout.strip()
FOLDER = f"tasks/{HERE.name}/"
EM = re.compile(r"(?<![A-Za-z0-9.!#$%&'*+/=?^_`{|}~-])[A-Za-z0-9.!#$%&'*+=?^_`{|}~-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}(?![A-Za-z0-9-])")  # the binding gate's EMAIL_TEXT
ANY = re.compile(r"[A-Za-z0-9.!#$%&'*+/=?^_`{|}~-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")  # the left-over scan: any address-shaped text
AT = re.compile(r"[A-Za-z0-9._%+-]+\s*[\[({<]\s*at\s*[\])}>]\s*[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)+", re.I)  # "name [at] host.edu"
PARKED = {"EVD-399726": "owner ruling 2026-12-06 07:16, 'Park it, gate change next' (DECISIONS.md)"}  # bracketed-at rows only
CUT = "[email removed]"
EVIDENCE = re.compile(r"data/evidence_[A-Za-z0-9_]+\.csv")


def git(*a):
    return subprocess.run(["git", "-C", TOP, *a], capture_output=True, check=True).stdout.decode("utf-8")  # bytes decoded: no newline translation


def mask(s):
    return AT.sub("[address]", ANY.sub("[address]", s))


def committed_set(name):
    tree = ast.parse(git("show", f"HEAD:{FOLDER}cut.py"))
    return next(ast.literal_eval(n.value) for n in tree.body if isinstance(n, ast.Assign) and getattr(n.targets[0], "id", "") == name)


def main():
    if git("status", "--porcelain", "--untracked-files=all").strip():
        sys.exit("check.py: the tree has uncommitted or untracked files; commit or remove them (this check judges the commit)")
    keep = {w.lower() for w in committed_set("ROLE") | committed_set("SHARED")}
    is_kept = lambda a: a.split("@")[0].lower() in keep
    base = sys.argv[1] if len(sys.argv) > 1 else git("merge-base", "HEAD", "origin/main").strip()
    bad, files = [], []
    for line in git("diff", "--name-status", "--no-renames", base, "HEAD").splitlines():
        st, path = line.split("\t", 1)
        if path.startswith(FOLDER) or (st, path) == ("M", "tasks/QUEUE.md"):
            continue
        if st == "M" and EVIDENCE.fullmatch(path):
            files.append(path)
        elif (st, path) == ("M", "DECISIONS.md"):  # the ruling's entry: appended, never an edit
            if not git("show", f"HEAD:{path}").startswith(git("show", f"{base}:{path}")):
                bad.append(f"{path}: changed other than by appending")
        else:
            bad.append(f"{st} {path}: only modified data/evidence_*.csv files, tasks/QUEUE.md, DECISIONS.md and this folder may change")
    per_file = Counter()
    for path in files:
        old = git("show", f"{base}:{path}")
        new = git("show", f"HEAD:{path}")
        want = EM.sub(lambda m: m.group() if is_kept(m.group()) else CUT, old)
        if new != want:
            o, w = new.split("\n"), want.split("\n")
            diff = [i for i in range(1, max(len(o), len(w)) + 1) if (o[i - 1:i] or [None]) != (w[i - 1:i] or [None])]
            bad.append(f"{path}: differs from the email cut of BASE at line(s) {', '.join(map(str, diff[:5]))}")
        per_file[path] = sum(1 for m in EM.finditer(old) if not is_kept(m.group()))
    shards = [p for p in git("ls-tree", "-r", "--name-only", "HEAD", "--", "data/").split() if EVIDENCE.fullmatch(p)]
    left = Counter()
    for path in shards:
        for i, line in enumerate(git("show", f"HEAD:{path}").split("\n"), 1):
            if any(not is_kept(a) for a in ANY.findall(line)) or AT.search(line) and line.split(",", 1)[0] not in PARKED:
                left[f"{path}:{i}"] += 1
    bad += [f"{x}: an individual's address is left" for x in left]
    if not shards:
        bad.append("no evidence shard read at HEAD")
    print(f"base {base[:10]}: {len(shards)} evidence shards read; {len(files)} changed; "
          f"{sum(per_file.values())} addresses cut; {len(left)} lines with an individual's address left; {len(PARKED)} parked")
    for p, n in sorted(per_file.items()):
        print(f"  {p}: {n}")
    for b in bad:
        print("FAIL", mask(b))
    print("PASS" if not bad else "FAIL")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
