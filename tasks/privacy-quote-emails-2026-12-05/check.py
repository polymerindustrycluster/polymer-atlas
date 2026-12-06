#!/usr/bin/env python3
"""check.py [BASE] -- the deterministic check for the email cut (owner ruling 2026-12-05, "Cut the address in place").

Reads the committed tree (git show HEAD:...), never the working directory, and fails on a dirty tree. BASE defaults to
the merge-base of HEAD and origin/main. Fails (exit 1) when:
  1. any data/evidence_*.csv at HEAD holds an email address whose local part is not a role word (cut.py's ROLE);
  2. any line of a data file differs from BASE other than by email addresses replaced with "[email removed]";
  3. a data file was added, removed, or changed its line count, or a file outside data/evidence_*.csv and this folder
     changed.
Prints counts and path:line only, never values."""
import ast, re, subprocess, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
EM = re.compile(r"(?<![A-Za-z0-9.!#$%&'*+/=?^_`{|}~-])[A-Za-z0-9.!#$%&'*+=?^_`{|}~-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}(?![A-Za-z0-9-])")  # a whole address, as the binding gate's EMAIL_TEXT
ANY = re.compile(r"[A-Za-z0-9.!#$%&'*+/=?^_`{|}~-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")  # the left-over scan: any address-shaped text
# cut.py runs on import, so read its ROLE set as text
ROLE = ast.literal_eval(re.search(r"^ROLE = (\{.*?\})", (HERE / "cut.py").read_text(), re.S | re.M)[1])
CUT = "[email removed]"
git = lambda *a: subprocess.run(["git", *a], capture_output=True, text=True, check=True).stdout
if git("status", "--porcelain", "--untracked-files=no").strip():
    sys.exit("check.py: the tree has uncommitted changes; commit first (this check judges the commit)")
base = sys.argv[1] if len(sys.argv) > 1 else git("merge-base", "HEAD", "origin/main").strip()
folder = "tasks/" + HERE.name + "/"
bad = []
changed = git("diff", "--name-status", base, "HEAD").splitlines()
files = []
for line in changed:
    st, path = line.split("\t", 1)
    if path.startswith(folder) or (path, st) == ("tasks/QUEUE.md", "M"):  # the claim line
        continue
    if not re.fullmatch(r"data/evidence_[A-Za-z0-9_]+\.csv", path) or st != "M":
        bad.append(f"{st} {path}: only modified data/evidence_*.csv files, tasks/QUEUE.md and this folder may change")
    else:
        files.append(path)
cut_lines = 0
for path in files:
    old = git("show", f"{base}:{path}").splitlines(True)
    new = git("show", f"HEAD:{path}").splitlines(True)
    if len(old) != len(new):
        bad.append(f"{path}: line count {len(old)} -> {len(new)}")
        continue
    for i, (o, n) in enumerate(zip(old, new), 1):
        if o == n:
            continue
        parts, found = EM.split(o), EM.findall(o)
        pattern = re.escape(parts[0]) + "".join(f"(?:{re.escape(m)}|{re.escape(CUT)}){re.escape(p)}" for m, p in zip(found, parts[1:]))
        if not found or not re.fullmatch(pattern, n):
            bad.append(f"{path}:{i}: changed other than by the email cut")
        else:
            cut_lines += 1
left = []
for path in git("ls-tree", "--name-only", "HEAD", "data/").split():
    if re.fullmatch(r"data/evidence_[A-Za-z0-9_]+\.csv", path):
        for i, line in enumerate(git("show", f"HEAD:{path}").splitlines(), 1):
            if any(m.split("@")[0].lower() not in ROLE for m in ANY.findall(line)):
                left.append(f"{path}:{i}")
bad += [f"{x}: an email address that is not a role address" for x in left]
print(f"base {base[:10]}: {len(files)} evidence files changed, {cut_lines} lines changed only by the email cut, "
      f"{len(left)} non-role addresses left")
for b in bad:
    print("FAIL", b)
print("PASS" if not bad else "FAIL")
sys.exit(1 if bad else 0)
