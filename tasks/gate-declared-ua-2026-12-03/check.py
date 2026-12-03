#!/usr/bin/env python3
"""Check the gate-UA PR: the binding gate's fetch_url reads under site_corpus.UA and refuses LinkedIn pages site_corpus
refuses. Fails unless (1) every path under scripts/ is read and none holds the old agent string 'evidence-check/1' (a
directory that cannot be listed, a dangling or directory symlink, a file that cannot be read all fail, naming the path;
a __pycache__ directory is listed but its bytecode is not read, and it must not be a symlink), (2) fetch_url's source
names site_corpus.UA and site_corpus.linkedin_blocked, (3) the unittest run of the four named tests exits 0 and shows
each one ok.

    python3 tasks/gate-declared-ua-2026-12-03/check.py            check this tree
    python3 tasks/gate-declared-ua-2026-12-03/check.py --plants   break a copy sixteen ways; each must fail as listed
        [--old-checks REF,REF]    which earlier versions of this file to run beside the new one (default OLD_CHECKS);
                                  a ref that git cannot load makes --plants exit 1 before any plant runs
"""
import ast
import os
import re
import shutil
import stat
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OLD_UA = "evidence-check/1"
OLD_SHA = "592bcc73"  # origin/main before this PR: fetch_url sent OLD_UA and had no LinkedIn rule
OLD_CHECKS = ("ac033cba", "b215f32b", "614e7e73")  # this file before review rounds 1, 2 and 3; the plants run each beside the new one
SOURCE = "scripts/check_evidence_binding.py"
CHECK = "tasks/gate-declared-ua-2026-12-03/check.py"
CLASS = "test_check_evidence_binding.DeclaredUserAgent"
UA_T, LI_T, PRIV_T, REDIR_T = ("test_declared_user_agent_is_sent", "test_linkedin_non_company_pages_refused_before_any_call",
                               "test_private_address_still_refused", "test_redirect_still_not_followed")
TESTS = (UA_T, LI_T, PRIV_T, REDIR_T)


def run_tests(tree):
    """Run the four tests by name from tree/scripts. Return (unittest exit code, {test: shown ok})."""
    run = subprocess.run([sys.executable, "-m", "unittest", "-v", *(f"{CLASS}.{t}" for t in TESTS)],
                         cwd=tree / "scripts", capture_output=True, text=True, timeout=600)
    return run.returncode, {t: bool(re.search(rf"^{t} \(.*\) \.\.\. ok$", run.stderr, re.M)) for t in TESTS}


def scan(tree):
    """Read every file under tree/scripts. A path that cannot be listed, stat'd or read, or that is a symlink to a
    directory (os.walk does not enter it), is a problem, not a skip. __pycache__ directories are walked like any other;
    a .pyc file in one must be readable, but its bytes are not searched: a stale .pyc can hold the old string."""
    bad, read, top = [], 0, tree / "scripts"
    cannot_list = lambda e: bad.append(f"(1) cannot list {e.filename}: {e.strerror}")
    for here, dirs, names in os.walk(top, onerror=cannot_list):
        dirs.sort()
        for d in list(dirs):
            path = os.path.join(here, d)
            if os.path.islink(path):
                bad.append(f"(1) directory symlink not scanned: {path}")
        cache = "__pycache__" in Path(here).relative_to(top).parts
        for name in sorted(names):
            path = os.path.join(here, name)
            try:
                if not stat.S_ISREG(os.stat(path).st_mode):  # a FIFO would block the read
                    raise OSError("not a regular file")
                with open(path, "rb") as f:
                    data = f.read()
            except OSError as e:
                bad.append(f"(1) cannot read {path}: {e.strerror or e}")
                continue
            read += 1
            if OLD_UA.encode() in data and not (cache and name.endswith(".pyc")):
                bad.append(f"(1) {OLD_UA!r} is in {path}")
    return bad or ([] if read else [f"(1) no file read under {top}"])


def problems(tree):
    bad = scan(tree)
    src = (tree / SOURCE).read_text()
    node = next((n for n in ast.parse(src).body if isinstance(n, ast.FunctionDef) and n.name == "fetch_url"), None)
    body = ast.get_source_segment(src, node) if node else ""
    for name in ("site_corpus.UA", "site_corpus.linkedin_blocked"):
        if name not in body:
            bad.append(f"(2) fetch_url does not name {name}")
    code, shown = run_tests(tree)
    bad += [f"(3) test not passing: {t}" for t, ok in shown.items() if not ok]
    return bad + ([f"(3) unittest exited {code}"] if code else [])


def load(ref, path):
    """The text of path at ref, or exit 1 naming why not (a shallow clone has no old commits)."""
    run = subprocess.run(["git", "show", f"{ref}:{path}"], cwd=ROOT, capture_output=True, text=True)
    if run.returncode:
        sys.exit(f"FAIL cannot load {path} at {ref}: git exit {run.returncode}: {run.stderr.strip()}")
    return run.stdout


def plants(old_refs):
    """Each plant edits a copy of the tree. The new check must fail it, with the failing tests exactly those listed.
    Each line also shows the exit code of each earlier check in old_refs, run on the same copy. Every earlier check
    and the old gate file must load before any plant runs."""
    old_gate = load(OLD_SHA, SOURCE)
    old_checks = {ref: load(ref, CHECK) for ref in old_refs}
    head = (ROOT / SOURCE).read_text()

    def gate(edit):  # an edit to the head copy of the gate file
        return lambda tree: (tree / SOURCE).write_text(edit(head))

    def lock(tree, name="locked", mode=0o000):  # a directory the check cannot list, holding the old string
        (tree / "scripts" / name).mkdir()
        (tree / "scripts" / name / "hidden.py").write_text(f"UA = '{OLD_UA}'\n")
        (tree / "scripts" / name).chmod(mode)

    def unreadable_file(tree):
        (tree / "scripts/hidden.py").write_text(f"UA = '{OLD_UA}'\n")
        (tree / "scripts/hidden.py").chmod(0o000)

    def elsewhere(tree):  # a directory outside scripts/ that holds the old string, for a symlink to point at
        (tree / "elsewhere").mkdir()
        (tree / "elsewhere/stale.py").write_text(f"UA = '{OLD_UA}'\n")

    def pycache_unlistable(tree):  # bytecode is not read, but the directory must be listable
        (tree / "scripts/fixture/__pycache__").mkdir(parents=True)
        (tree / "scripts/fixture/__pycache__/stale.pyc").write_text(f"UA = '{OLD_UA}'\n")
        (tree / "scripts/fixture/__pycache__").chmod(0o000)

    def nested_pycache(tree, how):  # the walk must go below a __pycache__ too
        outer = tree / "scripts/fixture/__pycache__"
        outer.mkdir(parents=True)
        if how == "unlistable":
            (outer / "__pycache__").mkdir()
            (outer / "__pycache__/stale.pyc").write_text(f"UA = '{OLD_UA}'\n")
            (outer / "__pycache__").chmod(0o000)
        elif how == "symlink":
            elsewhere(tree)
            os.symlink("../../../elsewhere", outer / "__pycache__")
        else:  # an unreadable file that is not bytecode
            (outer / "marker.txt").write_text(f"UA = '{OLD_UA}'\n")
            (outer / "marker.txt").chmod(0o000)

    def pycache_symlink(tree):
        elsewhere(tree)
        (tree / "scripts/fixture").mkdir()
        os.symlink("../../elsewhere", tree / "scripts/fixture/__pycache__")

    def directory_symlink(tree):
        elsewhere(tree)
        os.symlink("../elsewhere", tree / "scripts/linked")

    def teardown_raises(tree):  # four ok lines, then the run exits 1
        with open(tree / "scripts/test_check_evidence_binding.py", "a") as f:
            f.write('\n\ndef tearDownModule():\n    raise RuntimeError("planted teardown error")\n')

    cuts = {  # name -> (edit to the copy, tests that must fail)
        "old header string": (gate(lambda s: s.replace('"User-Agent": site_corpus.UA', f'"User-Agent": "{OLD_UA}"')), {UA_T}),
        "no LinkedIn rule": (gate(lambda s: s.replace('    if site_corpus.linkedin_blocked(url):\n        raise ValueError('
                                                      '"LinkedIn pages other than company pages are not read")\n', "")), {LI_T}),
        "no address vetting": (gate(lambda s: s.replace(
            "if not addresses or any(not ip.is_global or ip.is_multicast for ip in addresses):", "if False:")), {PRIV_T}),
        "follows redirects": (gate(lambda s: s.replace("if response.status != 200:", "if response.status >= 400:")), {REDIR_T}),
        f"fetch_url as of {OLD_SHA}": (gate(lambda s: old_gate), {UA_T, LI_T}),
        "directory chmod 000 holding the old string": (lock, set()),
        "directory chmod 100 (no listing) holding the old string": (lambda tree: lock(tree, "noread", 0o100), set()),
        "dangling symlink": (lambda tree: os.symlink("nowhere.py", tree / "scripts/dangling.py"), set()),
        "file chmod 000 holding the old string": (unreadable_file, set()),
        "directory symlink to an existing directory": (directory_symlink, set()),
        "unlistable __pycache__ (chmod 000) holding the old string": (pycache_unlistable, set()),
        "__pycache__ symlink to an existing directory": (pycache_symlink, set()),
        "unlistable __pycache__ inside a __pycache__": (lambda tree: nested_pycache(tree, "unlistable"), set()),
        "__pycache__ symlink inside a __pycache__": (lambda tree: nested_pycache(tree, "symlink"), set()),
        "unreadable marker.txt inside a __pycache__": (lambda tree: nested_pycache(tree, "file"), set()),
        "teardown raises after four ok lines": (teardown_raises, set()),
    }
    failed = False
    for name, (edit, expect) in cuts.items():
        tmp = Path(tempfile.mkdtemp())
        try:
            shutil.copytree(ROOT / "scripts", tmp / "scripts", ignore=shutil.ignore_patterns("__pycache__"))
            edit(tmp)
            code, shown = run_tests(tmp)
            got = {t for t, ok in shown.items() if not ok}
            caught = bool(problems(tmp))
            (tmp / CHECK).parent.mkdir(parents=True)
            old = []
            for ref, text in old_checks.items():
                (tmp / CHECK).write_text(text)
                old.append(f"{ref} exit {subprocess.run([sys.executable, str(tmp / CHECK)], capture_output=True, text=True).returncode}")
            ok = caught and got == expect
            failed |= not ok
            print(f"{'PLANT OK  ' if ok else 'PLANT BAD '} {name}: new check {'exit 1' if caught else 'PASSES'}; "
                  f"earlier checks: {', '.join(old)}; tests failing: {sorted(got)}; unittest exit {code}")
        finally:
            subprocess.run(["chmod", "-R", "u+rwx", str(tmp)])  # a locked plant directory would block the cleanup
            shutil.rmtree(tmp)
    return failed


if __name__ == "__main__":
    if "--plants" in sys.argv:
        refs = sys.argv[sys.argv.index("--old-checks") + 1].split(",") if "--old-checks" in sys.argv else OLD_CHECKS
        sys.exit(1 if plants(refs) else 0)
    bad = problems(ROOT)
    print("\n".join(f"FAIL {b}" for b in bad) or f"OK: no {OLD_UA!r} under scripts/; fetch_url names site_corpus.UA and "
          f"linkedin_blocked; {len(TESTS)} tests pass")
    sys.exit(1 if bad else 0)
