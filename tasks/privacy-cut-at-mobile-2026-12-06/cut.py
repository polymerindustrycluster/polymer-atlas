#!/usr/bin/env python3
"""cut.py -- owner ruling 2026-12-06 "Park it, gate change next (Recommended)" (DECISIONS.md).

In every data/evidence_*.csv, replace each address written "name [at] host" with "[email removed]" and each labelled
mobile number with "[phone removed]" (the label stays), and change no other byte. The forms are the binding gate's own
(cut_spans in scripts/check_evidence_binding.py), so the gate passes over exactly what this cuts. Plain addresses
belong to the 2026-12-05 cut (tasks/privacy-quote-emails-2026-12-05) and are left alone. Works on the raw file text,
line by line: neither form holds a comma, a quote or a line break. Run from the repo root. Prints counts only."""
import glob
import sys

sys.path.insert(0, "scripts")
from check_evidence_binding import EMAIL_CUT, cut_spans  # noqa: E402


def targets(line):
    """The gate's cut spans in this line, judged as a named row, less plain addresses (an "[at]" address holds no "@").
    Applied to every line; check.py then requires that only the 5 named rows changed."""
    return [(s, e, m) for s, e, m in cut_spans(line, named=True) if m != EMAIL_CUT or "@" not in line[s:e]]


def cut(text):
    out = []
    for line in text.split("\n"):
        for s, e, m in reversed(targets(line)):
            line = line[:s] + m + line[e:]
        out.append(line)
    return "\n".join(out)


if __name__ == "__main__":
    n = 0
    for path in sorted(glob.glob("data/evidence_*.csv")):
        old = open(path, newline="", encoding="utf-8").read()
        new = cut(old)
        if new != old:
            n += sum(len(targets(line)) for line in old.split("\n"))
            open(path, "w", newline="", encoding="utf-8").write(new)
    print(f"cut {n} stretches")
