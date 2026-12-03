#!/usr/bin/env python3
"""Check the scripts-cleanup PR. Usage: python3 tasks/scripts-cleanup-2026-12-03/check.py [base-ref]  (run at the repo root)

(i)   the retired files exist at base and not at head
(ii)  nothing in scripts/, .github/, AGENTS.md, README.md or an undated docs/*.md names a retired tool
(iii) each removed name had no reader at base (a match in its own file, or in a file that names its module, fails;
      the other matches are listed) and has no new match at head in scripts/ and tasks/**/*.py
(iv)  python3 -m compileall -q scripts passes
(v)   the diff touches only the named files, this folder and one added line in tasks/QUEUE.md
(vi)  validate.py at head is its base AST minus the `if evidence or True` wrapper and two names turned into `_`
Exit 1, naming each problem, if any check fails."""
import ast, collections, os, re, subprocess, sys

FOLDER = "tasks/scripts-cleanup-2026-12-03/"
RETIRED = ["scripts/build_changelog.py", "scripts/test_build_changelog.py", "scripts/apply_p1_crm_scrub.py"]
MODIFIED = ["atlas.py", "build_echo_spine.py", "build_graph.py", "build_indicators.py", "build_osha_ita.py", "build_site.py",
            "liveness_sweep.py", "test_build_site.py", "test_check_pr_rules.py", "validate.py"]
REMOVED = [  # (file in scripts/, name, line at base)
    ("atlas.py", "ids_", 198), ("build_echo_spine.py", "core_codes_sites", 738), ("build_graph.py", "REGION_LABEL", 45),
    ("build_indicators.py", "eia_spot_series", 478), ("build_osha_ita.py", "coreP", 1000), ("build_osha_ita.py", "both_nn_re", 1327),
    ("build_site.py", "REGION_LABEL", 59), ("build_site.py", "FAVICON", 622), ("liveness_sweep.py", "dd2", 381),
    ("test_build_site.py", "_li_depth", 1015), ("test_check_pr_rules.py", "OLD", 15),
    ("validate.py", "link_fields", 219), ("validate.py", "member_fields", 220)]
DECLARED = {("scripts/" + f, n, name) for f, name, n in REMOVED}   # lines this PR removes
RETIRED_NAME = re.compile(r"build_changelog|apply_p1_crm_scrub")
DATED = re.compile(r"\d{4}-\d{2}-\d{2}")

def sh(*a, check=True):
    return subprocess.run(a, capture_output=True, text=True, check=check).stdout

base = sys.argv[1] if len(sys.argv) > 1 else "origin/main"
if not base.strip() or subprocess.run(["git", "rev-parse", "--verify", "-q", f"{base}^{{commit}}"], capture_output=True).returncode:
    print(f"FAIL base ref empty or unresolvable: {base!r}"); sys.exit(1)
mb = sh("git", "merge-base", base, "HEAD").strip()   # the fork point, so a newer origin/main does not count as this PR's diff
bad = []

def text_files(roots, pred=lambda p: True):
    """Head files under roots (skipping assets, caches and this folder) as (path, lines)."""
    for root in roots:
        for d, dirs, names in os.walk(root):
            dirs[:] = [x for x in dirs if x not in ("__pycache__", ".git", "assets")]
            for n in names:
                p = os.path.join(d, n).replace(os.sep, "/")
                if p.startswith(FOLDER) or not pred(p):
                    continue
                try:
                    yield p, open(p, encoding="utf-8").read().split("\n")
                except (UnicodeDecodeError, OSError):
                    pass

# (i)
for f in RETIRED:
    if subprocess.run(["git", "cat-file", "-e", f"{mb}:{f}"], capture_output=True).returncode:
        bad.append(f"(i) {f} is not at base")
    if os.path.exists(f):
        bad.append(f"(i) {f} still exists at head")
print(f"(i) {len(RETIRED)} files checked at base {mb[:8]} and head")

# (ii)
scan = list(text_files(["scripts", ".github"])) + list(text_files(["docs"], lambda p: p.count("/") == 1 and p.endswith(".md") and not DATED.search(p)))
scan += [(p, open(p, encoding="utf-8").read().split("\n")) for p in ("AGENTS.md", "README.md") if os.path.exists(p)]
hits = [f"(ii) {p}:{i} names a retired tool: {l.strip()[:80]}" for p, ls in scan for i, l in enumerate(ls, 1) if RETIRED_NAME.search(l)]
bad += hits
print(f"(ii) {len(scan)} standing files scanned, {len(hits)} mention a retired tool")

# (iii)
head = [(p, ls) for p, ls in list(text_files(["scripts"])) + list(text_files(["tasks"], lambda p: p.endswith(".py")))]
for f, name, line in REMOVED:
    path, other, found, before = "scripts/" + f, collections.Counter(), False, len(bad)
    for m in sh("git", "grep", "-nwFI", "--no-color", "-e", name, mb, "--", "scripts", ":!scripts/assets", "tasks/*.py", check=False).split("\n"):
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
for l in sh("git", "diff", "--name-status", "--no-renames", mb).split("\n"):
    if l:
        s, p = l.split("\t"); changed[p] = s
for p in sh("git", "ls-files", "--others", "--exclude-standard").split("\n"):
    if p:
        changed[p] = "A"
want = {**{f: "D" for f in RETIRED}, **{"scripts/" + f: "M" for f in MODIFIED}, "tasks/QUEUE.md": "M"}
for p, s in changed.items():
    if not (p.startswith(FOLDER) or want.get(p) == s):
        bad.append(f"(v) {p} changed ({s}) outside the named files")
bad += [f"(v) {p} is named but not changed" for p in want if p not in changed]
if changed.get("tasks/QUEUE.md") == "M" and sh("git", "diff", "--numstat", mb, "--", "tasks/QUEUE.md").split()[:2] != ["1", "0"]:
    bad.append("(v) tasks/QUEUE.md changed by more than one added line")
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
