#!/usr/bin/env python3
"""Check the scripts-cleanup PR. Usage: python3 tasks/scripts-cleanup-2026-12-03/check.py [base-ref]  (run at the repo root)

(i)   the two tools the owner kept (ruling 2026-12-03 12:10) are byte-identical to base at head
(ii)  docs/IDEAS_AND_RESOURCES.md row C-04 marks the change feed parked and names scripts/build_changelog.py
(iii) each removed name had no reader at base (a match in its own file, or in a file that names its module, fails;
      the other matches are listed) and has no new match at head in scripts/ and tasks/**/*.py
(iv)  python3 -m compileall -q scripts passes
(v)   the diff touches only the named files, this folder, one added line in tasks/QUEUE.md and one changed line
      in docs/IDEAS_AND_RESOURCES.md
(tree) the check judges the commit HEAD, never the working folder (owner ruling 2026-12-03 15:23, "Check the commit"):
      the working tree must be clean (no uncommitted, untracked or unreadable file); HEAD must hold only regular files
      under scripts/ and tasks/ (no symlink or submodule); no .py there may be binary, since git grep -I skips binary
      files. Files git ignores are not part of the commit and are not checked
(git)  any git command that exits non-zero or writes to stderr fails the check (a partial result is not a result)
(vi)  validate.py at head is its base AST minus the `if evidence or True` wrapper and two names turned into `_`
Exit 1, naming each problem, if any check fails."""
import ast, collections, os, re, subprocess, sys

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
SELF = {FOLDER + "check.py", FOLDER + "plants.py"}   # they name the removed names on purpose; their matches are not counted

def sh(*a, tag="(git)"):
    r = subprocess.run(a, capture_output=True, text=True)
    if r.returncode or r.stderr.strip():
        bad.append(f"{tag} {' '.join(a[:4])}: exit {r.returncode}: {r.stderr.strip()[:160]}")
    return r.stdout

base = sys.argv[1] if len(sys.argv) > 1 else "origin/main"
if not base.strip() or subprocess.run(["git", "rev-parse", "--verify", "-q", f"{base}^{{commit}}"], capture_output=True).returncode:
    print(f"FAIL base ref empty or unresolvable: {base!r}"); sys.exit(1)
mb = sh("git", "merge-base", base, "HEAD").strip()   # the fork point, so a newer origin/main does not count as this PR's diff

def blob(rev, path, tag):
    r = subprocess.run(["git", "show", f"{rev}:{path}"], capture_output=True)
    if r.returncode or r.stderr.strip():
        bad.append(f"{tag} git show {rev[:8]}:{path}: exit {r.returncode}: {r.stderr.decode('utf-8', 'replace').strip()[:160]}")
        return None
    return r.stdout

def grep(rev, name, tag):
    """git grep -w at rev over scripts/ and tasks/**/*.py: (path, line, text) per match. An error or any warning fails."""
    g = subprocess.run(["git", "grep", "-nwFI", "--no-color", "-e", name, rev, "--", "scripts", "tasks/*.py"],
                       capture_output=True, text=True)
    if g.returncode not in (0, 1) or g.stderr.strip():   # 1 = no match; an error or any warning = a partial search
        bad.append(f"{tag} {name}: git grep at {rev[:8]} incomplete (exit {g.returncode}): {g.stderr.strip()[:120]}")
    out = []
    for m in g.stdout.split("\n"):
        if m:
            p, n, txt = m.split(":", 3)[1:]
            out.append((p, int(n), txt))
    return out

# (tree)
dirty = sh("git", "status", "--porcelain", "--untracked-files=all", tag="(tree)")
if dirty.strip():
    bad.append(f"(tree) uncommitted or untracked changes; the check judges the commit: {dirty.splitlines()[0]}")
for l in sh("git", "ls-tree", "-r", "HEAD", "--", "scripts", "tasks", tag="(tree)").split("\n"):
    if l and l.split()[0] not in ("100644", "100755"):
        bad.append(f"(tree) {l.split(chr(9))[-1]} has mode {l.split()[0]} (symlink or submodule): not searched")
def listed(flag):
    return set(sh("git", "grep", "-l", flag, "-e", "", "HEAD", "--", "scripts/*.py", "tasks/*.py", tag="(tree)").split())
bad += [f"(tree) {p.split(':', 1)[1]} is binary: git grep -I would skip it" for p in sorted(listed("-a") - listed("-I"))]
print("(tree) HEAD checked: clean tree, regular files only, no binary .py")

# (i)
for f in KEPT:
    old, new = blob(mb, f, "(i)"), blob("HEAD", f, "(i)")
    if old is not None and new is not None and old != new:
        bad.append(f"(i) {f} differs from base")
print(f"(i) {len(KEPT)} kept files compared with base {mb[:8]}")

# (ii)
try:
    rows = [l for l in (blob("HEAD", "docs/IDEAS_AND_RESOURCES.md", "(ii)") or b"").decode("utf-8").split("\n") if l.startswith("| C-04 |")]
except UnicodeDecodeError as e:
    rows = []; bad.append(f"(ii) docs/IDEAS_AND_RESOURCES.md is not valid UTF-8: {e}")
if len(rows) != 1 or "Parked 2026-12-03" not in rows[0] or "scripts/build_changelog.py" not in rows[0]:
    bad.append(f"(ii) C-04 row: want exactly one row saying 'Parked 2026-12-03' and naming scripts/build_changelog.py; found {len(rows)}")
print("(ii) C-04 row checked")

# (iii)
for f, name, line in REMOVED:
    path, other, found, before = "scripts/" + f, collections.Counter(), False, len(bad)
    for p, n, txt in grep(mb, name, "(iii)"):
        if (p, n) == (path, line):
            found = True
        elif (p, n, name) in DECLARED:
            pass   # the same name removed from a sibling file by this PR
        else:
            other[(p, txt.strip())] += 1
            module = os.path.splitext(os.path.basename(path))[0]
            if p == path or re.search(rf"\b{module}\b", sh("git", "show", f"{mb}:{p}")):
                bad.append(f"(iii) {name}: another match in {p}:{n}, which can read {path}")
    if not found:
        bad.append(f"(iii) {name}: not found at {path}:{line} at base")
    now = collections.Counter((p, txt.strip()) for p, n, txt in grep("HEAD", name, "(iii)") if p not in SELF)
    if now != other:
        bad.append(f"(iii) {name}: head matches differ from base: {sorted(((now - other) + (other - now)).items())[:3]}")
    print(f"(iii) {name} ({f}:{line}): {sum(other.values())} other word matches at base, " + ("none a reader" if len(bad) == before else "FAIL"))

# (iv)
if subprocess.run([sys.executable, "-m", "compileall", "-q", "scripts"], capture_output=True).returncode:
    bad.append("(iv) python3 -m compileall -q scripts fails")
print("(iv) compileall ran")

# (v)
changed = {}
for l in sh("git", "diff", "--name-status", "--no-renames", mb, "HEAD", tag="(v)").split("\n"):
    if l:
        s, p = l.split("\t"); changed[p] = s
want = {**{"scripts/" + f: "M" for f in MODIFIED}, "tasks/QUEUE.md": "M", "docs/IDEAS_AND_RESOURCES.md": "M"}
for p, s in changed.items():
    if not (p.startswith(FOLDER) or want.get(p) == s):
        bad.append(f"(v) {p} changed ({s}) outside the named files")
bad += [f"(v) {p} is named but not changed" for p in want if p not in changed]
if changed.get("tasks/QUEUE.md") == "M" and sh("git", "diff", "--numstat", mb, "HEAD", "--", "tasks/QUEUE.md").split()[:2] != ["1", "0"]:
    bad.append("(v) tasks/QUEUE.md changed by more than one added line")
if changed.get("docs/IDEAS_AND_RESOURCES.md") == "M" and sh("git", "diff", "--numstat", mb, "HEAD", "--", "docs/IDEAS_AND_RESOURCES.md").split()[:2] != ["1", "1"]:
    bad.append("(v) docs/IDEAS_AND_RESOURCES.md changed by more than one line")
print(f"(v) {len(changed)} changed paths, {len(want)} named")

# (vi)
try:
    old = ast.parse(blob(mb, "scripts/validate.py", "(vi)") or b"")
    old.body = [x for n in old.body for x in (n.body if isinstance(n, ast.If) and ast.unparse(n.test) == "evidence or True" else [n])]
    dump = ast.dump(old).replace("Name(id='link_fields', ctx=Store())", "Name(id='_', ctx=Store())").replace("Name(id='member_fields', ctx=Store())", "Name(id='_', ctx=Store())")
    if dump != ast.dump(ast.parse(blob("HEAD", "scripts/validate.py", "(vi)") or b"")):
        bad.append("(vi) validate.py differs from base by more than the wrapper and two renames")
except (SyntaxError, ValueError) as e:
    bad.append(f"(vi) validate.py cannot be compared: {e}")
print("(vi) validate.py AST compared")

for b in bad:
    print("FAIL " + b)
print("FAIL" if bad else "PASS", f"scripts-cleanup check at base {mb[:8]}: {len(bad)} problem(s)")
sys.exit(1 if bad else 0)
