#!/usr/bin/env python3
"""Check the scripts-cleanup PR. Usage: python3 tasks/scripts-cleanup-2026-12-03/check.py [base-ref]  (run at the repo root)

(i)   the two tools the owner kept (ruling 2026-12-03 12:10) are byte-identical to base at head
(ii)  docs/IDEAS_AND_RESOURCES.md row C-04 marks the change feed parked and names scripts/build_changelog.py
(iii) each removed name had no reader at base (a match in its own file, or in a file that names its module, fails;
      the other matches are listed) and has no new match at head in scripts/ and tasks/**/*.py
(iv)  python3 -m compileall -q scripts passes
(v)   the diff touches only the named files, this folder, one added line in tasks/QUEUE.md and one changed line
      in docs/IDEAS_AND_RESOURCES.md
(scan) any file or directory the head scan cannot read fails the check: an unlistable directory (__pycache__ included,
      whose bytecode is not read), a directory symlink, a dangling link, a non-regular or unreadable file. Binary files
      (a NUL in the first 8000 bytes, as git grep -I decides) are read but not searched
(git)  any git command that exits non-zero or writes to stderr fails the check (a partial result is not a result)
(vi)  validate.py at head is its base AST minus the `if evidence or True` wrapper and two names turned into `_`
Exit 1, naming each problem, if any check fails."""
import ast, collections, os, re, stat, subprocess, sys

FOLDER = "tasks/scripts-cleanup-2026-12-03/"
KEPT = ["scripts/build_changelog.py", "scripts/test_build_changelog.py", "scripts/apply_p1_crm_scrub.py"]
MODIFIED = ["atlas.py", "build_echo_spine.py", "build_graph.py", "build_indicators.py", "build_osha_ita.py", "build_site.py",
            "liveness_sweep.py", "test_build_site.py", "test_check_pr_rules.py", "validate.py"]
REMOVED = [  # (file in scripts/, name, line at base)
    ("atlas.py", "ids_", 198), ("build_echo_spine.py", "core_codes_sites", 738), ("build_graph.py", "REGION_LABEL", 45),
    ("build_indicators.py", "eia_spot_series", 478), ("build_osha_ita.py", "coreP", 1000), ("build_osha_ita.py", "both_nn_re", 1327),
    ("build_site.py", "REGION_LABEL", 59), ("build_site.py", "FAVICON", 622), ("liveness_sweep.py", "dd2", 381),
    ("test_build_site.py", "_li_depth", 1015), ("test_check_pr_rules.py", "OLD", 15),
    ("validate.py", "link_fields", 219), ("validate.py", "member_fields", 220)]
DECLARED = {("scripts/" + f, n, name) for f, name, n in REMOVED}   # lines this PR removes

bad = []
SELF = {FOLDER + "check.py", FOLDER + "plants.py"}   # they name the removed names on purpose: read, but not searched

def sh(*a, tag="(git)"):
    r = subprocess.run(a, capture_output=True, text=True)
    if r.returncode or r.stderr.strip():
        bad.append(f"{tag} {' '.join(a[:4])}: exit {r.returncode}: {r.stderr.strip()[:160]}")
    return r.stdout

base = sys.argv[1] if len(sys.argv) > 1 else "origin/main"
if not base.strip() or subprocess.run(["git", "rev-parse", "--verify", "-q", f"{base}^{{commit}}"], capture_output=True).returncode:
    print(f"FAIL base ref empty or unresolvable: {base!r}"); sys.exit(1)
mb = sh("git", "merge-base", base, "HEAD").strip()   # the fork point, so a newer origin/main does not count as this PR's diff

def text_files(roots, pred=lambda p: True):
    """Every head file under roots that pred accepts, as (path, lines); binary files yield no lines. Nothing is skipped
    silently: what cannot be listed or read is a problem."""
    for root in roots:
        if not os.path.isdir(root):
            bad.append(f"(scan) {root} is not a directory"); continue
        for d, dirs, names in os.walk(root, onerror=lambda e: bad.append(f"(scan) cannot list {e.filename}: {e.strerror}")):
            for x in dirs:
                full = os.path.join(d, x)
                if os.path.islink(full):
                    bad.append(f"(scan) directory symlink not scanned: {full}")
                elif x == "__pycache__":
                    try:
                        os.listdir(full)
                    except OSError as e:
                        bad.append(f"(scan) cannot list {full}: {e.strerror}")
            dirs[:] = sorted(x for x in dirs if x != "__pycache__" and not os.path.islink(os.path.join(d, x)))
            for n in sorted(names):
                p = os.path.join(d, n).replace(os.sep, "/")
                if not pred(p):
                    continue
                try:
                    if not stat.S_ISREG(os.stat(p).st_mode):
                        raise OSError("not a regular file")
                    data = open(p, "rb").read()
                except OSError as e:
                    bad.append(f"(scan) cannot read {p}: {e.strerror or e}"); continue
                yield p, [] if b"\0" in data[:8000] else data.decode("utf-8", "replace").split("\n")

# (i)
for f in KEPT:
    at_base = subprocess.run(["git", "show", f"{mb}:{f}"], capture_output=True)
    if at_base.returncode:
        bad.append(f"(i) {f} is not at base")
        continue
    try:
        if open(f, "rb").read() != at_base.stdout:
            bad.append(f"(i) {f} differs from base")
    except OSError as e:
        bad.append(f"(i) {f} cannot be read at head: {e}")
print(f"(i) {len(KEPT)} kept files compared with base {mb[:8]}")

# (ii)
try:
    rows = [l for l in open("docs/IDEAS_AND_RESOURCES.md", encoding="utf-8") if l.startswith("| C-04 |")]
except OSError as e:
    rows = []; bad.append(f"(ii) docs/IDEAS_AND_RESOURCES.md cannot be read: {e}")
if len(rows) != 1 or "Parked 2026-12-03" not in rows[0] or "scripts/build_changelog.py" not in rows[0]:
    bad.append(f"(ii) C-04 row: want exactly one row saying 'Parked 2026-12-03' and naming scripts/build_changelog.py; found {len(rows)}")
print("(ii) C-04 row checked")

# (iii)
head = [(p, ls) for p, ls in list(text_files(["scripts"])) + list(text_files(["tasks"], lambda p: p.endswith(".py"))) if p not in SELF]
for f, name, line in REMOVED:
    path, other, found, before = "scripts/" + f, collections.Counter(), False, len(bad)
    g = subprocess.run(["git", "grep", "-nwFI", "--no-color", "-e", name, mb, "--", "scripts", "tasks/*.py"],
                       capture_output=True, text=True)
    if g.returncode not in (0, 1) or g.stderr.strip():   # 1 = no match; an error or any warning = a partial search
        bad.append(f"(iii) {name}: git grep incomplete (exit {g.returncode}): {g.stderr.strip()[:120]}")
    for m in g.stdout.split("\n"):
        if not m:
            continue
        p, n, txt = m.split(":", 3)[1:]
        if (p, int(n)) == (path, line):
            found = True
        elif (p, int(n), name) in DECLARED:
            pass   # the same name removed from a sibling file by this PR
        else:
            other[(p, txt.strip())] += 1
            module = os.path.splitext(os.path.basename(path))[0]
            if p == path or re.search(rf"\b{module}\b", sh("git", "show", f"{mb}:{p}")):
                bad.append(f"(iii) {name}: another match in {p}:{n}, which can read {path}")
    if not found:
        bad.append(f"(iii) {name}: not found at {path}:{line} at base")
    now = collections.Counter((p, l.strip()) for p, ls in head for l in ls if re.search(rf"\b{name}\b", l))
    if now != other:
        bad.append(f"(iii) {name}: head matches differ from base: {sorted(((now - other) + (other - now)).items())[:3]}")
    print(f"(iii) {name} ({f}:{line}): {sum(other.values())} other word matches at base, " + ("none a reader" if len(bad) == before else "FAIL"))

# (iv)
if subprocess.run([sys.executable, "-m", "compileall", "-q", "scripts"], capture_output=True).returncode:
    bad.append("(iv) python3 -m compileall -q scripts fails")
print("(iv) compileall ran")

# (v)
changed = {}
for l in sh("git", "diff", "--name-status", "--no-renames", mb, tag="(v)").split("\n"):
    if l:
        s, p = l.split("\t"); changed[p] = s
for p in sh("git", "ls-files", "--others", "--exclude-standard", tag="(v)").split("\n"):
    if p:
        changed[p] = "A"
want = {**{"scripts/" + f: "M" for f in MODIFIED}, "tasks/QUEUE.md": "M", "docs/IDEAS_AND_RESOURCES.md": "M"}
for p, s in changed.items():
    if not (p.startswith(FOLDER) or want.get(p) == s):
        bad.append(f"(v) {p} changed ({s}) outside the named files")
bad += [f"(v) {p} is named but not changed" for p in want if p not in changed]
if changed.get("tasks/QUEUE.md") == "M" and sh("git", "diff", "--numstat", mb, "--", "tasks/QUEUE.md").split()[:2] != ["1", "0"]:
    bad.append("(v) tasks/QUEUE.md changed by more than one added line")
if changed.get("docs/IDEAS_AND_RESOURCES.md") == "M" and sh("git", "diff", "--numstat", mb, "--", "docs/IDEAS_AND_RESOURCES.md").split()[:2] != ["1", "1"]:
    bad.append("(v) docs/IDEAS_AND_RESOURCES.md changed by more than one line")
print(f"(v) {len(changed)} changed paths, {len(want)} named")

# (vi)
try:
    old = ast.parse(sh("git", "show", f"{mb}:scripts/validate.py"))
    old.body = [x for n in old.body for x in (n.body if isinstance(n, ast.If) and ast.unparse(n.test) == "evidence or True" else [n])]
    dump = ast.dump(old).replace("Name(id='link_fields', ctx=Store())", "Name(id='_', ctx=Store())").replace("Name(id='member_fields', ctx=Store())", "Name(id='_', ctx=Store())")
    if dump != ast.dump(ast.parse(open("scripts/validate.py").read())):
        bad.append("(vi) validate.py differs from base by more than the wrapper and two renames")
except (OSError, SyntaxError) as e:
    bad.append(f"(vi) validate.py cannot be compared: {e}")
print("(vi) validate.py AST compared")

for b in bad:
    print("FAIL " + b)
print("FAIL" if bad else "PASS", f"scripts-cleanup check at base {mb[:8]}: {len(bad)} problem(s)")
sys.exit(1 if bad else 0)
