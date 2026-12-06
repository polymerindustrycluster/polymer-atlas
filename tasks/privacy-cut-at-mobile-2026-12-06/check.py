#!/usr/bin/env python3
"""check.py [BASE] -- the deterministic check for the 5-row cut (owner ruling 2026-12-06, "Park it, gate change next").

Judges the commit: every file is read with `git show` from the repository root, as bytes, wherever the caller stands,
and the binding gate is loaded from `git archive HEAD scripts/`, never the working copy. Fails (exit 1) on any
uncommitted or untracked file, and when:
  1. a file other than a modified data/evidence_*.csv, tasks/QUEUE.md, DECISIONS.md (appended to only) or this folder
     changed;
  2. a changed evidence shard is not byte for byte its BASE text with each "name [at] host" address and labelled mobile
     number (the gate's cut_spans, plain addresses excepted) replaced by its marker;
  3. the evidence rows changed are not exactly EXPECTED, the 5 the ruling names, or the gate at HEAD would re-gate one;
  4. any evidence shard at HEAD still holds a "name [at] host" address or a labelled mobile number in any decoded cell;
  5. a file's mode changed;
  6. it read no evidence shard.
BASE defaults to the merge-base of HEAD and origin/main. Prints counts, evidence IDs and path:line only, masked."""
import atexit
import csv
import io
import re
import shutil
import subprocess
import sys
import tarfile
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
TOP = subprocess.run(["git", "rev-parse", "--show-toplevel"], cwd=HERE, capture_output=True, text=True, check=True).stdout.strip()
FOLDER = f"tasks/{HERE.name}/"
EXPECTED = {"EVD-399726", "EVD-423801", "EVD-423802", "EVD-423902", "EVD-423903"}  # DECISIONS.md, 2026-12-06 ruling
EVIDENCE = re.compile(r"data/evidence_[A-Za-z0-9_]+\.csv")
ANY = re.compile(r"[A-Za-z0-9.!#$%&'*+/=?^_`{|}~-]+(?:@|\s*\[at\]\s*)[A-Za-z0-9.-]+\.[A-Za-z]{2,}", re.I)
PHONE = re.compile(r"\+?\d[\d ()./-]{5,}\d")


def git_bytes(*a):
    return subprocess.run(["git", "-C", TOP, *a], capture_output=True, check=True).stdout


def git(*a):
    return git_bytes(*a).decode("utf-8")  # bytes decoded: no newline translation


def mask(s):
    return PHONE.sub("[number]", ANY.sub("[address]", s))


def gate_at_head():
    """The binding gate as committed at HEAD: an edit to the working copy, hidden or not, cannot move this check."""
    tmp = tempfile.mkdtemp(prefix="cut5-gate-")
    atexit.register(shutil.rmtree, tmp, True)
    tarfile.open(fileobj=io.BytesIO(git_bytes("archive", "HEAD", "scripts/"))).extractall(tmp, filter="data")
    sys.path.insert(0, str(Path(tmp) / "scripts"))
    import check_evidence_binding as gate
    if not str(Path(gate.__file__).resolve()).startswith(str(Path(tmp).resolve())):
        sys.exit("check.py: the gate did not load from HEAD's archive")
    return gate


def forms_left(path, text, targets):
    """path:line of each record with a form left in any decoded cell (a form can open a cell, after the delimiter)."""
    reader = csv.reader(io.StringIO(text, newline=""))
    return [f"{path}:{reader.line_num}" for row in reader if any(targets(cell) for cell in row)]


def main():
    if git("status", "--porcelain", "--untracked-files=all").strip():
        sys.exit("check.py: the tree has uncommitted or untracked files; commit or remove them (this check judges the commit)")
    gate = gate_at_head()
    targets = lambda line: [(s, e, m) for s, e, m in gate.cut_spans(line, named=True) if m != gate.EMAIL_CUT or "@" not in line[s:e]]

    def cut(text):
        out = []
        for line in text.split("\n"):
            for s, e, m in reversed(targets(line)):
                line = line[:s] + m + line[e:]
            out.append(line)
        return "\n".join(out)

    base = sys.argv[1] if len(sys.argv) > 1 else git("merge-base", "HEAD", "origin/main").strip()
    bad, files, changed = [], [], {}
    for line in git("diff", "--raw", "--no-renames", base, "HEAD").splitlines():
        meta, path = line.split("\t", 1)
        old_mode, new_mode = meta.split()[0].lstrip(":"), meta.split()[1]
        if old_mode != new_mode and "000000" not in (old_mode, new_mode):
            bad.append(f"{path}: mode changed")
    for line in git("diff", "--name-status", "--no-renames", base, "HEAD").splitlines():
        st, path = line.split("\t", 1)
        if path.startswith(FOLDER) or (st, path) == ("M", "tasks/QUEUE.md"):
            continue
        if st == "M" and EVIDENCE.fullmatch(path):
            files.append(path)
        elif (st, path) == ("M", "DECISIONS.md"):  # a ruling's entry: appended, never an edit
            if not git("show", f"HEAD:{path}").startswith(git("show", f"{base}:{path}")):
                bad.append(f"{path}: changed other than by appending")
        else:
            bad.append(f"{st} {path}: only modified data/evidence_*.csv files, tasks/QUEUE.md, DECISIONS.md and this folder may change")
    cuts = 0
    for path in files:
        old, new = git("show", f"{base}:{path}"), git("show", f"HEAD:{path}")
        if new != cut(old):
            o, w = new.split("\n"), cut(old).split("\n")
            diff = [i for i in range(1, max(len(o), len(w)) + 1) if (o[i - 1:i] or [None]) != (w[i - 1:i] or [None])]
            bad.append(f"{path}: differs from the cut of BASE at line(s) {', '.join(map(str, diff[:5]))}")
        cuts += sum(len(targets(line)) for line in old.split("\n"))
        before, after = ({r["evidence_id"]: r for r in csv.DictReader(io.StringIO(t, newline=""))} for t in (old, new))
        for eid in sorted(set(before) | set(after)):
            if before.get(eid) != after.get(eid):
                changed[eid] = (path, eid in before and eid in after and gate.email_cut_only(before[eid], after[eid]))
    if set(changed) != EXPECTED:
        extra, missing = sorted(set(changed) - EXPECTED), sorted(EXPECTED - set(changed))
        bad.append(f"rows changed are not the 5 the ruling names: extra {extra}, missing {missing}")
    bad += [f"{eid} ({path}): the gate at HEAD would re-gate this row" for eid, (path, ok) in sorted(changed.items()) if not ok]
    shards = [p for p in git("ls-tree", "-r", "--name-only", "HEAD", "--", "data/").split() if EVIDENCE.fullmatch(p)]
    left = [x for path in shards for x in forms_left(path, git("show", f"HEAD:{path}"), targets)]
    bad += [f"{x}: a name [at] host address or a labelled mobile number is left" for x in left]
    if not shards:
        bad.append("no evidence shard read at HEAD")
    print(mask(f"base {base[:10]}: {len(shards)} evidence shards read; {len(files)} changed; {cuts} stretches cut in "
               f"{len(changed)} rows ({', '.join(sorted(changed))}); {len(left)} records with a form left"))
    for b in bad:
        print("FAIL", mask(b))
    print("PASS" if not bad else "FAIL")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
