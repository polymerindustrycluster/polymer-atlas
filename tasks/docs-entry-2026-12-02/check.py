#!/usr/bin/env python3
"""Check the docs-entry PR: AGENTS.md lost only the Start-here sentence and the
revision notes, which now sit in docs/AGENTS_HISTORY.md. Usage: check.py [base-ref]"""
import difflib, subprocess, sys
base = sys.argv[1] if len(sys.argv) > 1 else "origin/main"
OLD = ["Read this file first, then `docs/SCHEMA.md`, then `tasks/QUEUE.md` —",
       "in that order, before touching anything. The merged `*_all.csv`"]
NEW = ["Read this file first, then `docs/AGENT_QUICKSTART.md`, then the `docs/SCHEMA.md`",
       "sections your task touches, then `tasks/QUEUE.md`, before touching anything. The merged `*_all.csv`"]
PTR = "Revision notes: docs/AGENTS_HISTORY.md."
URL = "https://polymerindustrycluster.github.io/polymer-atlas/"
bad = []
if not base.strip() or subprocess.run(["git", "rev-parse", "--verify", "-q", f"{base}^{{commit}}"],
                                      capture_output=True).returncode:
    print(f"FAIL base ref empty or unresolvable: {base!r}")
    sys.exit(1)
b = subprocess.run(["git", "show", f"{base}:AGENTS.md"], capture_output=True, text=True, check=True).stdout.split("\n")
w = open("AGENTS.md").read().split("\n")
hist = [l for l in open("docs/AGENTS_HISTORY.md").read().split("\n") if l.strip()]

def in_order(lines, label):
    """Each line must appear in hist, in order; name the first that does not."""
    pos = 0
    for l in lines:
        try:
            pos = hist.index(l, pos) + 1
        except ValueError:
            bad.append(f"{label}: not in AGENTS_HISTORY.md (or out of order): {l[:90]}")
            return

removed, added = [], []
for l in difflib.unified_diff(b, w, lineterm="", n=0):
    if l.startswith(("---", "+++", "@@")):
        continue
    (removed if l[0] == "-" else added).append(l[1:])
removed = [l for l in removed if l.strip()]
added = [l for l in added if l.strip()]
notes, i = [], 0
while i < len(b):
    if b[i].startswith("*Revision note"):
        while b[i].strip():
            notes.append(b[i]); i += 1
    i += 1
for l in removed:
    if l not in OLD and l not in notes:
        bad.append(f"(i) removed line is not a revision-note line: {l[:90]}")
in_order([l for l in removed if l not in OLD], "(i) removed line")
for l in OLD:
    if l in w:
        bad.append(f"(iii) old Start-here line still in AGENTS.md: {l[:90]}")
for j in range(len(w)):
    if w[j] == NEW[0]:
        if w[j + 1] != NEW[1]:
            bad.append("(iii) new Start-here text incomplete")
        break
else:
    bad.append("(iii) new Start-here text missing")
for l in added:
    if l not in NEW and l != PTR:
        bad.append(f"(iii) added line not allowed: {l[:90]}")
in_order(notes, "(ii) note line")
head = open("README.md").read().split("\n")[:10]
if not any(URL in l for l in head):
    bad.append("(iv) README.md: live-site URL not in the first 10 lines")
for m in bad:
    print("FAIL", m)
if bad:
    sys.exit(1)
print(f"OK: {len(notes)} note lines in history; {len(removed)} nonblank lines removed, {len(added)} nonblank added; README URL in first 10 lines")
