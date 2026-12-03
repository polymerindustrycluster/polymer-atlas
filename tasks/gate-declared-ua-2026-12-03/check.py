#!/usr/bin/env python3
"""Check the gate-UA PR: the binding gate's fetch_url reads under site_corpus.UA and refuses LinkedIn pages site_corpus
refuses. Fails unless (1) the old agent string 'evidence-check/1' is in no file under scripts/, (2) fetch_url's source
names site_corpus.UA and site_corpus.linkedin_blocked, (3) the four named tests exist and each passes.

    python3 tasks/gate-declared-ua-2026-12-03/check.py            check this tree
    python3 tasks/gate-declared-ua-2026-12-03/check.py --plants   break a copy five ways; each must fail as listed
"""
import ast
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OLD_UA = "evidence-check/1"
OLD_SHA = "592bcc73"  # origin/main before this PR: fetch_url sent OLD_UA and had no LinkedIn rule
SOURCE = "scripts/check_evidence_binding.py"
CLASS = "test_check_evidence_binding.DeclaredUserAgent"
UA_T, LI_T, PRIV_T, REDIR_T = ("test_declared_user_agent_is_sent", "test_linkedin_non_company_pages_refused_before_any_call",
                               "test_private_address_still_refused", "test_redirect_still_not_followed")
TESTS = (UA_T, LI_T, PRIV_T, REDIR_T)


def run_tests(tree):
    """Run the four tests by name from tree/scripts; return {test: passed}. A test that did not run counts as failed."""
    out = subprocess.run([sys.executable, "-m", "unittest", "-v", *(f"{CLASS}.{t}" for t in TESTS)],
                         cwd=tree / "scripts", capture_output=True, text=True, timeout=600).stderr
    return {t: bool(re.search(rf"^{t} \(.*\) \.\.\. ok$", out, re.M)) for t in TESTS}


def problems(tree):
    bad = []
    for f in sorted((tree / "scripts").rglob("*")):
        if f.is_file() and "__pycache__" not in f.parts and OLD_UA.encode() in f.read_bytes():
            bad.append(f"(1) {OLD_UA!r} is in {f.relative_to(tree)}")
    src = (tree / SOURCE).read_text()
    node = next((n for n in ast.parse(src).body if isinstance(n, ast.FunctionDef) and n.name == "fetch_url"), None)
    body = ast.get_source_segment(src, node) if node else ""
    for name in ("site_corpus.UA", "site_corpus.linkedin_blocked"):
        if name not in body:
            bad.append(f"(2) fetch_url does not name {name}")
    bad += [f"(3) test not passing: {t}" for t, ok in run_tests(tree).items() if not ok]
    return bad


def plants():
    """Each plant edits a copy of the tree, then the check must fail, and the failing tests must be exactly those listed."""
    old = subprocess.run(["git", "show", f"{OLD_SHA}:{SOURCE}"], cwd=ROOT, capture_output=True, text=True, check=True).stdout
    head = (ROOT / SOURCE).read_text()
    cuts = {  # name -> (edit to the head file, tests that must fail)
        "old header string": (lambda s: s.replace('"User-Agent": site_corpus.UA', f'"User-Agent": "{OLD_UA}"'), {UA_T}),
        "no LinkedIn rule": (lambda s: s.replace('    if site_corpus.linkedin_blocked(url):\n        raise ValueError('
                                                 '"LinkedIn pages other than company pages are not read")\n', ""), {LI_T}),
        "no address vetting": (lambda s: s.replace("if not addresses or any(not ip.is_global or ip.is_multicast for ip in addresses):",
                                                   "if False:"), {PRIV_T}),
        "follows redirects": (lambda s: s.replace("if response.status != 200:", "if response.status >= 400:"), {REDIR_T}),
        f"fetch_url as of {OLD_SHA}": (lambda s: old, {UA_T, LI_T}),
    }
    failed = False
    for name, (edit, expect) in cuts.items():
        with tempfile.TemporaryDirectory() as tmp:
            tree = Path(tmp)
            shutil.copytree(ROOT / "scripts", tree / "scripts", ignore=shutil.ignore_patterns("__pycache__"))
            new = edit(head)
            assert new != head or name.startswith("fetch_url as of"), f"plant {name!r} changed nothing"
            (tree / SOURCE).write_text(new)
            got = {t for t, ok in run_tests(tree).items() if not ok}
            caught = bool(problems(tree))
            ok = caught and got == expect
            failed |= not ok
            print(f"{'PLANT OK  ' if ok else 'PLANT BAD '} {name}: check {'fails' if caught else 'PASSES'}; tests failing: {sorted(got)}")
    return failed


if __name__ == "__main__":
    if "--plants" in sys.argv:
        sys.exit(1 if plants() else 0)
    bad = problems(ROOT)
    print("\n".join(f"FAIL {b}" for b in bad) or f"OK: no {OLD_UA!r} under scripts/; fetch_url names site_corpus.UA and "
          f"linkedin_blocked; {len(TESTS)} tests pass")
    sys.exit(1 if bad else 0)
