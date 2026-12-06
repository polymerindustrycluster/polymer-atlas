#!/usr/bin/env python3
"""plants.py [BASE] -- plant each defect check.py exists to catch, in a throwaway detached worktree of HEAD, and require
that it adds the expected FAIL line to check.py's output, run from the repository root and from this folder, with no
address or number in the output; and that an edit check.py must ignore changes nothing. Prints masked output only.
Usage: python3 tasks/privacy-cut-at-mobile-2026-12-06/plants.py [BASE]. Exit 1 if any plant is missed."""
import csv
import io
import os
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
ANY = re.compile(r"[A-Za-z0-9.!#$%&'*+/=?^_`{|}~-]+(?:@|\s*\[at\]\s*)[A-Za-z0-9.-]+\.[A-Za-z]{2,}", re.I)
PHONE = re.compile(r"\+?\d[\d ()./-]{5,}\d")
NJ, TX, PEOPLE, PROGRAMS = (f"data/evidence_{s}.csv" for s in ("sites_NJ", "sites_TX", "people", "programs"))


def mask(s):
    return PHONE.sub("[number]", ANY.sub("[address]", s))


def lines(wt, path):
    return open(Path(wt) / path, newline="", encoding="utf-8").read().split("\n")


def write(wt, path, ls):
    open(Path(wt) / path, "w", newline="", encoding="utf-8").write("\n".join(ls))


def row(ls, eid):
    return next(i for i, l in enumerate(ls) if l.startswith(eid + ","))


def edit_row(wt, path, eid, old, new):
    ls = lines(wt, path)
    i = row(ls, eid)
    if ls[i].count(old) < 1:
        raise SystemExit(f"plants.py: {eid} no longer holds the text this plant edits; the plant would prove nothing")
    ls[i] = ls[i].replace(old, new, 1)
    write(wt, path, ls)
    return i + 1


def plant_other_number(wt):
    """A number labelled Telefon, not mobile, cut too."""
    ls = lines(wt, NJ)
    i = row(ls, "EVD-423801")
    m = re.search(r"Telefon: ?(\+?\d[\d ()./-]{5,}\d)", ls[i])
    if not m:
        raise SystemExit("plants.py: EVD-423801 holds no Telefon number; the plant would prove nothing")
    ls[i] = ls[i][:m.start(1)] + "[phone removed]" + ls[i][m.end(1):]
    write(wt, NJ, ls)
    return f"{NJ}: differs from the cut of BASE at line(s) {i + 1}"


def plant_left_uncut(wt, base):
    i = row(lines(wt, PEOPLE), "EVD-399726")
    ls = lines(wt, PEOPLE)
    ls[i] = git(wt, "show", f"{base}:{PEOPLE}").split("\n")[i]
    write(wt, PEOPLE, ls)
    return f"{PEOPLE}:{i + 1}: a name [at] host address or a labelled mobile number is left"


def plant_label_cut(wt):
    n = edit_row(wt, TX, "EVD-423902", "Mob. [phone removed]", "[phone removed]")
    return f"{TX}: differs from the cut of BASE at line(s) {n}"


def plant_wrong_marker(wt):
    n = edit_row(wt, NJ, "EVD-423802", "[phone removed]", "[email removed]")
    return f"{NJ}: differs from the cut of BASE at line(s) {n}"


def plant_sixth_row(wt):
    ls = lines(wt, PEOPLE)
    i = next(k for k, l in enumerate(ls[1:], 1) if l and not l.startswith("EVD-399726,"))
    eid = ls[i].split(",", 1)[0]
    ls[i] = ls[i].replace(",", ", ", 1)
    write(wt, PEOPLE, ls)
    return f"rows changed are not the 5 the ruling names: extra ['{eid}']"


def plant_swap(wt):
    ls = lines(wt, NJ)
    a, b = row(ls, "EVD-423801"), row(ls, "EVD-423802")
    ls[a], ls[b] = ls[b], ls[a]
    write(wt, NJ, ls)
    return f"{NJ}: differs from the cut of BASE at line(s) {min(a, b) + 1}, {max(a, b) + 1}"


def plant_lone_cr(wt):
    ls = lines(wt, PROGRAMS)  # a shard the cut does not touch
    ls[4] = ls[4].replace(" ", "\r", 1)  # git's eol=lf keeps a lone CR (it rewrites only CRLF)
    write(wt, PROGRAMS, ls)
    return f"{PROGRAMS}: differs from the cut of BASE at line(s) 5"


def plant_lf_to_cr_in_a_cell(wt):
    for path in (PROGRAMS, *sorted(f"data/{p.name}" for p in (Path(wt) / "data").glob("evidence_*.csv"))):
        text = open(Path(wt) / path, newline="", encoding="utf-8").read()
        quoted = False
        for pos, ch in enumerate(text):
            if ch == '"':
                quoted = not quoted
            elif ch == "\n" and quoted:
                open(Path(wt) / path, "w", newline="", encoding="utf-8").write(text[:pos] + "\r" + text[pos + 1:])
                return f"{path}: differs from the cut of BASE at line(s) {text[:pos].count(chr(10)) + 1}"
    raise SystemExit("plants.py: no quoted cell holds a line break; the plant would prove nothing")


def plant_at_form_elsewhere(wt):
    ls = lines(wt, PROGRAMS)
    ls[5] = ls[5].replace(" ", " jane.roe [at] example.edu ", 1)
    write(wt, PROGRAMS, ls)
    return f"{PROGRAMS}:6: a name [at] host address or a labelled mobile number is left"


def plant_mobile_elsewhere(wt):
    ls = lines(wt, PROGRAMS)
    ls[6] = ls[6].replace(" ", " Mobile: 330-555-0199 ", 1)
    write(wt, PROGRAMS, ls)
    return f"{PROGRAMS}:7: a name [at] host address or a labelled mobile number is left"


def plant_ids_as_contact(wt):
    """Two evidence IDs replaced by a synthetic address and number: the check's summary must stay masked (Codex #608)."""
    ls = lines(wt, NJ)
    for eid, fake in (("EVD-423801", "jane.roe [at] example.edu"), ("EVD-423802", "330-555-0199")):
        i = row(ls, eid)
        ls[i] = fake + ls[i][len(eid):]
    write(wt, NJ, ls)
    return "rows changed are not the 5 the ruling names"


def plant_form_opening_a_cell(wt):
    """A labelled mobile number as a whole cell, right after the delimiter (Codex #608)."""
    ls = lines(wt, PROGRAMS)
    fields = next(csv.reader([ls[7]]))
    fields[4] = "Mobile: 330-555-0199"
    out = io.StringIO()
    csv.writer(out, lineterminator="").writerow(fields)
    ls[7] = out.getvalue()
    write(wt, PROGRAMS, ls)
    return f"{PROGRAMS}:8: a name [at] host address or a labelled mobile number is left"


def plant_mode(wt):
    os.chmod(Path(wt) / PROGRAMS, 0o755)
    return f"{PROGRAMS}: mode changed"


def plant_decisions(wt):
    p = Path(wt) / "DECISIONS.md"
    p.write_text(p.read_text(encoding="utf-8").replace("\n", "\nplant ", 1), encoding="utf-8")
    return "DECISIONS.md: changed other than by appending"


def plant_outside_file(wt):
    (Path(wt) / "docs" / "plant.md").write_text("plant\n")
    return "A docs/plant.md: only modified"


def check(wt, base, cwd=None):
    r = subprocess.run([sys.executable, str(Path(wt) / REL / "check.py"), base], cwd=cwd or wt, capture_output=True, text=True)
    return r.returncode, r.stdout + r.stderr


def main():
    base = sys.argv[1] if len(sys.argv) > 1 else git(TOP, "merge-base", "HEAD", "origin/main").strip()
    tmp = tempfile.mkdtemp(prefix="cut5-plants-")
    wt = str(Path(tmp) / "wt")
    git(TOP, "worktree", "add", "--detach", wt, "HEAD")
    head = git(wt, "rev-parse", "HEAD").strip()
    results = []
    try:
        code0, out0 = check(wt, base)
        before = {l for l in out0.splitlines() if l.startswith("FAIL ")}
        plants = {"a number labelled Telefon cut": plant_other_number, "one of the 5 left uncut": lambda w: plant_left_uncut(w, base),
                  "the label cut with the number": plant_label_cut, "the wrong marker": plant_wrong_marker,
                  "a sixth row changed": plant_sixth_row, "two cut rows swapped": plant_swap,
                  "a lone CR in a shard the cut leaves alone": plant_lone_cr, "an LF inside a quoted cell made a CR": plant_lf_to_cr_in_a_cell,
                  "a name [at] host address in another row": plant_at_form_elsewhere,
                  "a labelled mobile number in another row": plant_mobile_elsewhere,
                  "an existing DECISIONS.md line edited": plant_decisions, "a file outside the scope": plant_outside_file,
                  "two evidence IDs replaced by an address and a number": plant_ids_as_contact,
                  "a labelled mobile number opening a cell": plant_form_opening_a_cell,
                  "a data file's mode changed": plant_mode}
        for name, plant in plants.items():
            git(wt, "reset", "-q", "--hard", head)
            git(wt, "clean", "-qfd")
            want = plant(wt)
            git(wt, "add", "-A")
            git(wt, "-c", "user.name=plant", "-c", "user.email=plant@example.invalid", "commit", "-qm", f"plant: {name}")
            for where in (wt, str(Path(wt) / REL)):
                code, out = check(wt, base, where)
                new = [l for l in out.splitlines() if l.startswith("FAIL ") and l not in before]
                ok = code == 1 and any(re.search(re.escape(want) + r"(?![0-9])", l) for l in new) and mask(out) == out
                results.append((ok, name + ("" if where == wt else ", run from the task folder"), want if ok else f"{want} | got: {new}"))
        git(wt, "reset", "-q", "--hard", head)
        git(wt, "clean", "-qfd")
        (Path(wt) / "data" / "evidence_zz.csv").write_text("evidence_id\n")
        code, out = check(wt, base)
        results.append((code == 1 and "untracked" in out and mask(out) == out, "an untracked evidence shard",
                        "refused: uncommitted or untracked, masked"))
        (Path(wt) / "data" / "evidence_zz.csv").unlink()
        git(wt, "update-index", "--assume-unchanged", "scripts/check_evidence_binding.py")
        p = Path(wt) / "scripts" / "check_evidence_binding.py"
        s = p.read_text()
        if s.count("(?:Mobile|Mobil|Mob|Cell)") != 1:
            raise SystemExit("plants.py: the gate's mobile labels moved; the hidden-edit plant would prove nothing")
        p.write_text(s.replace("(?:Mobile|Mobil|Mob|Cell)", "(?:Mobile|Mobil|Mob|Cell|Telefon)"))
        code, out = check(wt, base)
        results.append((code == code0 and out == out0, "the gate edited on disk behind assume-unchanged", "same result as HEAD"))
        results.insert(0, (code0 == 0 and mask(out0) == out0, "HEAD without plants (passes, masked)", f"exit {code0}"))
    finally:
        subprocess.run(["git", "-C", TOP, "worktree", "remove", "--force", wt], capture_output=True)
        shutil.rmtree(tmp, ignore_errors=True)
    report = [f"HEAD without plants: exit {code0}, {len(before)} FAIL line(s)"]
    report += [("caught  " if ok else "MISSED  ") + f"{name}: {want}" for ok, name, want in results]
    missed = sum(1 for ok, *_ in results if not ok)
    report.append(f"{len(results) - missed} of {len(results)} caught")
    print("\n".join(mask(line) for line in report))
    return 1 if missed or code0 else 0


if __name__ == "__main__":
    sys.exit(main())
