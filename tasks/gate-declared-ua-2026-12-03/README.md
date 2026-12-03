# Binding gate: declared user agent (2026-12-03)

Task claimed in `tasks/QUEUE.md` (`claimed:atlas-gate-ua 2026-12-03`). Owner ruling 2026-12-03, "Route through site_corpus"
(`DECISIONS.md`). Branch `agent/claude-code/gate-declared-ua-2026-12-03`. No `data/` file changed.

`fetch_url` in `scripts/check_evidence_binding.py` now sends `site_corpus.UA` and refuses a URL for which
`site_corpus.linkedin_blocked(url)` is true, after the URL-shape check and before any DNS or socket call. It raises
`ValueError`, as its other refusals do, so a proof that needs the page fails closed. Nothing else in the gate changed.
The gate reads each cited URL once per replay pass (`check_proofs` can run twice in one gate run), so it needs
no robots read (robots does not block a fetch; ruling 2026-11-24).

## Check

    python3 tasks/gate-declared-ua-2026-12-03/check.py            # head: must print OK, exit 0
    python3 tasks/gate-declared-ua-2026-12-03/check.py --plants   # sixteen broken copies: each must print PLANT OK, exit 0

It fails (exit 1) unless (1) every path under `scripts/` is read and none holds `evidence-check/1` (a directory that
cannot be listed, a dangling symlink, a symlink to a directory, a file that cannot be read or is not a regular file
each fail and name the path; a `__pycache__` directory is listed but its bytecode is not read, because a stale `.pyc`
can hold the old string, and it must not be a symlink), (2) the source of `fetch_url` names `site_corpus.UA` and `site_corpus.linkedin_blocked`,
and (3) the unittest run of the four tests below exits 0 and shows each one `ok`. Tests make no real network call: a
local HTTP server on 127.0.0.1 plays the web host, with the address check patched for that test only; the LinkedIn test
uses stubs that raise if called.

## Planted tests (`DeclaredUserAgent` in `scripts/test_check_evidence_binding.py`)

Each plant edits a copy of `scripts/` and runs the four tests by name. `--plants` repeats all of this; `fetch_url as of
592bcc73` is the file from `origin/main` before this PR.

| Test | Plant that must fail it | Fails with the plant | Passes at head |
|---|---|---|---|
| (a) `test_declared_user_agent_is_sent`: the server sees `site_corpus.UA`, and Host is the URL's hostname | header set back to `evidence-check/1`; also `fetch_url as of 592bcc73` | yes | yes |
| (b) `test_linkedin_non_company_pages_refused_before_any_call`: `/in/`, `/pub/`, `/company/` with no slug, `lnkd.in` and an `r.jina.ai` wrapper are refused with no DNS, socket or connection call; a `/company/<slug>/about` page is read | LinkedIn lines removed; also `fetch_url as of 592bcc73` | yes | yes |
| (c) `test_private_address_still_refused`: a host that resolves to loopback is refused and the server gets no request | address check replaced by `if False:` | yes | yes |
| (d) `test_redirect_still_not_followed`: a 301 raises `capture returned HTTP 301` and the server sees one request | status test loosened to `>= 400` | yes | yes |

(c) and (d) pass on `fetch_url as of 592bcc73` too: they guard behaviour this PR must not change (criterion 3), so
their plants are edits to the head file, not the old file.

## Plant results

`python3 tasks/gate-declared-ua-2026-12-03/check.py --plants` at the round 2 fix head, exit 0. Each line: the new
check's exit code on the broken copy; the exit code of the check at ac033cba, b215f32b and 614e7e73 on the same copy (loaded
with `git show <sha>:tasks/gate-declared-ua-2026-12-03/check.py`); the tests that failed; the unittest exit code.

```
PLANT OK   old header string: new check exit 1; earlier checks: ac033cba exit 1, b215f32b exit 1, 614e7e73 exit 1; tests failing: ['test_declared_user_agent_is_sent']; unittest exit 1
PLANT OK   no LinkedIn rule: new check exit 1; earlier checks: ac033cba exit 1, b215f32b exit 1, 614e7e73 exit 1; tests failing: ['test_linkedin_non_company_pages_refused_before_any_call']; unittest exit 1
PLANT OK   no address vetting: new check exit 1; earlier checks: ac033cba exit 1, b215f32b exit 1, 614e7e73 exit 1; tests failing: ['test_private_address_still_refused']; unittest exit 1
PLANT OK   follows redirects: new check exit 1; earlier checks: ac033cba exit 1, b215f32b exit 1, 614e7e73 exit 1; tests failing: ['test_redirect_still_not_followed']; unittest exit 1
PLANT OK   fetch_url as of 592bcc73: new check exit 1; earlier checks: ac033cba exit 1, b215f32b exit 1, 614e7e73 exit 1; tests failing: ['test_declared_user_agent_is_sent', 'test_linkedin_non_company_pages_refused_before_any_call']; unittest exit 1
PLANT OK   directory chmod 000 holding the old string: new check exit 1; earlier checks: ac033cba exit 0, b215f32b exit 1, 614e7e73 exit 1; tests failing: []; unittest exit 0
PLANT OK   directory chmod 100 (no listing) holding the old string: new check exit 1; earlier checks: ac033cba exit 0, b215f32b exit 1, 614e7e73 exit 1; tests failing: []; unittest exit 0
PLANT OK   dangling symlink: new check exit 1; earlier checks: ac033cba exit 0, b215f32b exit 1, 614e7e73 exit 1; tests failing: []; unittest exit 0
PLANT OK   file chmod 000 holding the old string: new check exit 1; earlier checks: ac033cba exit 1, b215f32b exit 1, 614e7e73 exit 1; tests failing: []; unittest exit 0
PLANT OK   directory symlink to an existing directory: new check exit 1; earlier checks: ac033cba exit 0, b215f32b exit 1, 614e7e73 exit 1; tests failing: []; unittest exit 0
PLANT OK   unlistable __pycache__ (chmod 000) holding the old string: new check exit 1; earlier checks: ac033cba exit 0, b215f32b exit 0, 614e7e73 exit 1; tests failing: []; unittest exit 0
PLANT OK   __pycache__ symlink to an existing directory: new check exit 1; earlier checks: ac033cba exit 0, b215f32b exit 0, 614e7e73 exit 1; tests failing: []; unittest exit 0
PLANT OK   unlistable __pycache__ inside a __pycache__: new check exit 1; earlier checks: ac033cba exit 0, b215f32b exit 0, 614e7e73 exit 0; tests failing: []; unittest exit 0
PLANT OK   __pycache__ symlink inside a __pycache__: new check exit 1; earlier checks: ac033cba exit 0, b215f32b exit 0, 614e7e73 exit 0; tests failing: []; unittest exit 0
PLANT OK   unreadable marker.txt inside a __pycache__: new check exit 1; earlier checks: ac033cba exit 0, b215f32b exit 0, 614e7e73 exit 0; tests failing: []; unittest exit 0
PLANT OK   teardown raises after four ok lines: new check exit 1; earlier checks: ac033cba exit 0, b215f32b exit 1, 614e7e73 exit 1; tests failing: []; unittest exit 1
```

Check plant (the old header string restored in a copy): the first line above; the check fails on criteria (1), (2) and test (a).

`--plants` needs both earlier checks and `592bcc73` in the clone. If git cannot load one, `--plants` exits 1 before any
plant runs, naming the file, the commit and git's exit code. A shallow clone, or a clone made after the branch is gone
(fetch `refs/pull/598/head`), hits this. Plant, run at the round 2 head (`--old-checks` replaces the default list):

    $ python3 tasks/gate-declared-ua-2026-12-03/check.py --plants --old-checks ac033cba,deadbeef; echo "exit $?"
    FAIL cannot load tasks/gate-declared-ua-2026-12-03/check.py at deadbeef: git exit 128: fatal: invalid object name 'deadbeef'.
    exit 1

At b215f32b that run printed `old check exit n/a` and `PLANT OK` for a commit it could not load.

Round 1 (Codex REFUTE at ac033cba, two BLOCKING findings, both fixed in b215f32b):

1. The scan of `scripts/` ignored what it could not read. At ac033cba a directory it could not list, a dangling symlink
   and a symlink to a directory passed silently (exit 0); an unreadable file crashed with a traceback (exit 1,
   `PermissionError`, not a designed failure). Now each fails and names the path, for example
   `FAIL (1) cannot list .../scripts/locked: Permission denied` and
   `FAIL (1) cannot read .../scripts/dangling.py: No such file or directory`.
2. The unittest exit code was not read. A module whose `tearDownModule` raises printed four `ok` lines and exited 1;
   the ac033cba check passed it (exit 0). Now `FAIL (3) unittest exited 1`.

Round 2 (Codex REFUTE at b215f32b, two BLOCKING findings and one FOLLOW-UP, all fixed):

1. The scan skipped every `__pycache__` directory without listing it, so an unlistable one, or a symlink named
   `__pycache__`, passed (b215f32b exit 0 on both plants). Bytecode is still not read. Now each `__pycache__` must be
   listable and must not be a symlink: `FAIL (1) cannot list .../scripts/fixture/__pycache__: Permission denied` and
   `FAIL (1) directory symlink not scanned: .../scripts/fixture/__pycache__`. A listable `__pycache__` that holds a stale
   `.pyc` with the old string still passes (checked by hand, as the control).
2. `--plants` printed `old check exit n/a` and `PLANT OK` when the earlier checker could not load. Now it exits 1 before
   any plant runs (plant above).
3. FOLLOW-UP: the directory-symlink plant pointed at a path that does not exist, so it repeated the dangling-link plant.
   It now points at an existing directory (outside `scripts/`, holding the old string) and fails with
   `directory symlink not scanned`.

Round 3 (Codex REFUTE at 614e7e73, one BLOCKING finding; owner ruling needed for round 4):

1. The scan listed each `__pycache__` but did not walk into it, so a `chmod 000` or symlinked `__pycache__` inside a
   `__pycache__`, or an unreadable non-bytecode file in one, passed (614e7e73 exit 0 on all three plants). Now
   `__pycache__` directories are walked like any other; a `.pyc` in one must be readable, but its bytes are not
   searched. A readable `__pycache__/*.pyc` holding the old string still passes (checked by hand, as the control).

## FOLLOW-UP (not blocking, gate unchanged)

- Tests (c) and (d) also pass on `fetch_url` as of 592bcc73: they guard behaviour this PR keeps, so their plants edit
  the head file, not the old file.
- The new tests use real loopback sockets. A sandbox that forbids them fails the tests.
- The test dialer sends every connection to the local server, so the tests show the Host header keeps the URL hostname
  but not that the connection goes to the vetted address.

## Acceptance criteria and evidence

1. UA: `fetch_url` sends `site_corpus.UA` (imported as `import site_corpus`, no copied string); check (1) finds no
   `evidence-check/1` under `scripts/`. Test (a).
2. LinkedIn: refused before DNS or network; test (b).
3. Unchanged: address vetting (c), pinned connection with Host kept (a), status 200 only and no redirects (d); timeout
   15, gzip and the byte cap are untouched lines, covered by the existing tests in `WebProofs`.
4. Nothing else changes: the whole suite passes (`python3 scripts/run_tests.py`).

## Not in this PR

`scripts/liveness_sweep.py` keeps its own agent; nothing runs it. Making it follow the ruling is a follow-up.
Note: `pr-rules` runs the gate from `main`, so this PR's own binding-gate run uses the old `fetch_url`.
