# Binding gate: declared user agent (2026-12-03)

Task claimed in `tasks/QUEUE.md` (`claimed:atlas-gate-ua 2026-12-03`). Owner ruling 2026-12-03, "Route through site_corpus"
(`DECISIONS.md`). Branch `agent/claude-code/gate-declared-ua-2026-12-03`. No `data/` file changed.

`fetch_url` in `scripts/check_evidence_binding.py` now sends `site_corpus.UA` and refuses a URL for which
`site_corpus.linkedin_blocked(url)` is true, after the URL-shape check and before any DNS or socket call. It raises
`ValueError`, as its other refusals do, so a proof that needs the page fails closed. Nothing else in the gate changed.
The gate reads each cited URL once, so it needs no robots read (robots does not block a fetch; ruling 2026-11-24).

## Check

    python3 tasks/gate-declared-ua-2026-12-03/check.py            # head: must print OK
    python3 tasks/gate-declared-ua-2026-12-03/check.py --plants   # five broken copies: each must print PLANT OK

It fails unless (1) `evidence-check/1` is in no file under `scripts/`, (2) the source of `fetch_url` names
`site_corpus.UA` and `site_corpus.linkedin_blocked`, and (3) the four tests below exist and pass, run by name.
Tests make no real network call: a local HTTP server on 127.0.0.1 plays the web host, with the address check patched
for that test only; the LinkedIn test uses stubs that raise if called.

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

Plant results, run at head:

    PLANT OK   old header string: check fails; tests failing: ['test_declared_user_agent_is_sent']
    PLANT OK   no LinkedIn rule: check fails; tests failing: ['test_linkedin_non_company_pages_refused_before_any_call']
    PLANT OK   no address vetting: check fails; tests failing: ['test_private_address_still_refused']
    PLANT OK   follows redirects: check fails; tests failing: ['test_redirect_still_not_followed']
    PLANT OK   fetch_url as of 592bcc73: check fails; tests failing: ['test_declared_user_agent_is_sent', 'test_linkedin_non_company_pages_refused_before_any_call']

Check plant (old header restored in a temp copy): the first line above; the check fails on criteria (1), (2) and test (a).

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
