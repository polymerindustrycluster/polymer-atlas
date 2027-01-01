#!/usr/bin/env python3
"""check_pr_rules: the mechanical half of the working rules adopted 2026-11-22 (AGENTS.md section 2a).

Checks one pull request against rules 5 and 6: the size cap, the audit record for every created_by label on main, and
INPUTS.sha256. scripts/pr_paperwork.py adds four rules (owner ruling 2026-12-25): the task claim, the source register, the
row counts in the description, and rule 4's review records. Rules 1 and 7 have no check; rules 2 and 3 are
scripts/check_evidence_binding.py.

Facts come from a JSON file (--facts, testable offline) or are collected live (--pr N, needs git and the gh CLI).
Every rule prints what it inspected and what it could not inspect; anything it could not inspect FAILS the run, so a
silent skip cannot read as a pass. A failed read of a tracked git object is an inspection failure; only a path absent
from one side of the diff counts as absent. Shortcut limits are in tasks/working-rules-2026-11-22/README.md.

In CI the workflow runs the copy of this file on the base branch (pull_request_target), never the PR's own copy, and
--post publishes the result as the check run `pr-rules` on the PR head.

--publish-gate posts the binding-gate job of the same workflow as the check run `binding-gate`.

Usage: python3 scripts/check_pr_rules.py --pr 123 [--post]
       python3 scripts/check_pr_rules.py --publish-gate DIR --pr 123
       python3 scripts/check_pr_rules.py --facts facts.json
       python3 scripts/check_pr_rules.py --write-baseline        (regenerate the grandfathered-label list from main)
"""
import argparse
import csv
import io
import json
import os
import re
import subprocess
import sys
from pathlib import Path

import facts
import facts_move
import pr_paperwork as paper

REPO = Path(__file__).resolve().parent.parent
MAX_EVIDENCE_ROWS = 1000  # rule 5: evidence rows one PR may add without a size waiver
MAX_REGISTRY_LINKS = 1000  # rule 5: registry links one PR may add without a size waiver
BASELINE = "tasks/working-rules-2026-11-22/audit_baseline.txt"
REGISTRY_IDENTITY = ("org_id", "registry", "registry_id", "site_id")  # SCHEMA 4.8 grain; match_basis, as_of are metadata
SHA_LINE = re.compile(r"^([0-9a-f]{64})  (\S.*)$")
INPUTS_PATH = re.compile(r"^tasks/[^/]+/INPUTS\.sha256$")
AUDIT_PATH = re.compile(r"^tasks/[^/]+/AUDIT\.md$")


class InspectionError(Exception):
    """A tracked object could not be read, or a file is not what the check needs: the run must fail, not pass."""


def _field(text, name):
    return [m.group(1).strip() for m in re.finditer(
        r"^\s*(?:[-*]\s*)?(?:\*\*)?" + name + r":(?:\*\*)?[ \t]*(\S[^\n]*?)[ \t]*$", text, re.M | re.I)]


def parse_audit(text):
    """-> (labels, result, why_not). An AUDIT.md counts only with Label:, Result: PASS|FAIL, Sample: and Reviewers:."""
    labels = {x.strip() for v in _field(text, "Label") for x in v.split(";") if x.strip()}
    results = {v.upper() for v in _field(text, "Result")}
    if not labels:
        return set(), None, "no Label: line"
    if len(results) != 1 or not results <= {"PASS", "FAIL"}:
        return labels, None, f"Result: must be exactly PASS or FAIL (found {sorted(results) or 'none'})"
    if not _field(text, "Sample"):
        return labels, None, "no Sample: line"
    if not _field(text, "Reviewers"):
        return labels, None, "no Reviewers: line"
    return labels, results.pop(), None


def check_size(f, out):
    """Rule 5, size cap and the audit-before-next-batch gate."""
    fails, blind = [], []
    for k in ("added_evidence_rows", "added_registry_links", "changed_files", "added_decisions_lines", "pr"):
        if f.get(k) is None:
            blind.append(f"facts missing {k!r}")
    if not blind and not f["changed_files"]:
        blind.append("the PR's changed-file list is empty: cannot tell what the PR touches")
    if blind:
        return fails, blind
    ev, rl, files = f["added_evidence_rows"], f["added_registry_links"], f["changed_files"]
    branch = f["pr"].get("branch", "")
    out.append(f"inspected: PR adds {ev} evidence rows (cap {MAX_EVIDENCE_ROWS}) and {rl} registry links (cap {MAX_REGISTRY_LINKS})")
    if ev > MAX_EVIDENCE_ROWS or rl > MAX_REGISTRY_LINKS:
        # the waiver line is "size waiver ... branch=<complete branch name>": the branch= token must EQUAL the PR's branch
        waiver = [ln for ln in f["added_decisions_lines"] if branch and re.search(r"size waiver", ln, re.I)
                  and branch in re.findall(r"\bbranch=(\S+)", ln)]
        out.append(f"  size waiver line added to DECISIONS.md with branch={branch}: {'found' if waiver else 'none'}")
        if not waiver:
            fails.append(f"rule 5: over the size cap ({ev} evidence rows, {rl} registry links) and the PR adds no DECISIONS.md "
                         f'line with the words "size waiver" and branch=<its complete branch name>')
    if not any(p.startswith("data/") for p in files):
        out.append("  audit gate: not applicable, the PR touches nothing under data/")
        return fails, blind
    for k in ("main_labels", "baseline_labels", "audit_texts", "pr_audit_texts"):
        if f.get(k) is None:
            blind.append(f"facts missing {k!r} (audit gate)")
    if blind:
        return fails, blind
    passed_main, passed_pr, failed = set(), set(), set()
    for texts, passed in ((f["audit_texts"], passed_main), (f["pr_audit_texts"], passed_pr)):
        for path, text in sorted(texts.items()):
            labels, result, why = parse_audit(text or "")
            if why:
                out.append(f"  ignored {path}: {why}")
            elif result == "PASS":
                passed.update(labels)
            else:
                failed |= labels
    main_labels, base = set(f["main_labels"]), set(f["baseline_labels"])
    audited_main = (main_labels & passed_main) - failed
    audited_pr = (main_labels & passed_pr) - audited_main - failed
    unaudited = sorted(main_labels - base - audited_main - audited_pr - failed)
    failing = sorted(main_labels & failed)
    out.append(f"  audit gate: {len(main_labels)} created_by labels on main, {len(base)} grandfathered in the baseline, "
               f"{len(f['audit_texts'])} AUDIT.md file(s) on main, {len(audited_main)} audited on main, "
               f"{len(audited_pr)} audited by this PR, {len(unaudited)} unaudited, {len(failing)} with a FAIL audit")
    if unaudited:
        fails.append("rule 5: created_by label(s) on main with no valid PASS tasks/<folder>/AUDIT.md on main or added by the PR "
                     "and not in the baseline: " + ", ".join(unaudited[:10]) + (" ..." if len(unaudited) > 10 else ""))
    if failing:
        fails.append("rule 5: created_by label(s) on main whose AUDIT.md says Result: FAIL: " + ", ".join(failing[:10]))
    return fails, blind


def valid_input_path(p):
    """A relative POSIX file path: no absolute form (either style), no '.' or '..' component, no trailing slash."""
    if not p or p != p.strip() or "\\" in p or p.startswith("/") or re.match(r"^[A-Za-z]:", p) or p.endswith("/"):
        return False
    return not any(c in ("", ".", "..") for c in p.split("/")) and not re.search(r"[\x00-\x1f]", p)


def inputs_entries(text):
    return [ln for ln in (text or "").splitlines() if ln.strip() and not ln.startswith("#")]


def in_store(path):
    """A file path below raw/ or provenance/: the bare word `raw` names the store itself, not a file."""
    parts = path.split("/")
    return parts[0] in ("raw", "provenance") and len(parts) > 1


def check_inputs(f, out):
    """Rule 6: INPUTS.sha256 present and well-formed when evidence rows or registry links are added."""
    fails, blind = [], []
    for k in ("added_evidence_rows", "added_registry_links", "added_files", "inputs_files"):
        if f.get(k) is None:
            blind.append(f"facts missing {k!r}")
    if blind:
        return fails, blind
    n = f["added_evidence_rows"] + f["added_registry_links"]
    if n == 0:
        out.append("inspected: PR adds no evidence rows or registry links; INPUTS.sha256 not required")
        return fails, blind
    added = [p for p in f["added_files"] if INPUTS_PATH.match(p)]
    out.append(f"inspected: PR adds {n} evidence rows/registry links; INPUTS.sha256 files added: {added or 'none'}")
    if not added:
        fails.append("rule 6: no tasks/<folder>/INPUTS.sha256 added")
    for p in added:
        text = f["inputs_files"].get(p)
        if text is None:
            blind.append(f"could not read added file {p}")
            continue
        lines = inputs_entries(text)
        bad = []
        for ln in lines:
            m = SHA_LINE.match(ln)
            if not m or not valid_input_path(m.group(2)):
                bad.append(ln)
            elif not in_store(m.group(2)):
                ok = (f.get("inputs_repo_ok") or {}).get(m.group(2))
                if ok is None:
                    blind.append(f"{p}: whether repo path {m.group(2)!r} is an existing file was not collected")
                elif not ok:
                    bad.append(ln)
        out.append(f"  {p}: {len(lines)} entries, {len(bad)} malformed or not a file under raw/, provenance/ or in the repo")
        if not lines:
            fails.append(f"rule 6: {p} has no entries")
        if bad:
            fails.append(f'rule 6: {p} has bad lines (need "<sha256>  <relative file path under raw/, provenance/ or an '
                         f'existing repo file>"): {bad[0][:80]!r}')
    out.append("  format only: the hashes themselves are NOT checked here; a reviewer checks them against the shared store")
    return fails, blind


REPLAY_NOT_RUN = ("source replay not run in hosted CI: needs the shared store; it is run by the reviewers and recorded "
                  "in the Review record comment")


def replay_not_run(f):
    """True when the PR adds evidence rows or registry links: its packet's replay (tasks/<task>/check.py) cannot run here."""
    return (f.get("added_evidence_rows") or 0) + (f.get("added_registry_links") or 0) > 0


def check_replay(f, out):
    """Not a pass/fail rule: says out loud that the replay did not run, so a green result is not read as a replayed one."""
    fails, blind = [], []
    for k in ("added_evidence_rows", "added_registry_links", "replay_scripts"):
        if f.get(k) is None:
            blind.append(f"facts missing {k!r}")
    if blind:
        return fails, blind
    if not replay_not_run(f):
        out.append("inspected: PR adds no evidence rows or registry links; no packet replay applies")
        return fails, blind
    out.extend(f"NOT RUN: {p} (added or changed by this PR)" for p in f["replay_scripts"])
    if not f["replay_scripts"]:
        out.append("NOT RUN: the PR adds or changes no tasks/*/check.py")
    out.append("NOT RUN: " + REPLAY_NOT_RUN)
    return fails, blind


RULES = (("rule 5 (size cap, audit before the next batch)", check_size),
         ("rule 6 (raw inputs by checksum)", check_inputs),
         ("replay (packet check.py; reported, never run here)", check_replay),
         *paper.RULES)


def run(f, write=print):
    failed = False
    notice = list(f.get("uninspectable") or [])
    if notice:
        write("COULD NOT COLLECT: " + "; ".join(notice))
        failed = True
    for title, fn in RULES:
        out = []
        try:
            fails, blind = fn(f, out)
        except Exception as e:  # a rule that crashed judged nothing; without a verdict an earlier pass would stand
            fails, blind = [], [f"the rule crashed: {type(e).__name__}"]
        write(f"== {title}: " + ("FAIL" if fails or blind else "pass"))
        for ln in out:
            write("  " + ln)
        for b in blind:
            write("  NOT INSPECTED (fails the run): " + b)
        for x in fails:
            write("  FAIL: " + x)
        failed = failed or bool(fails or blind)
    write("RESULT: " + ("FAIL" if failed else "pass"))
    return 1 if failed else 0


# ---------------------------------------------------------------- collection (git + gh)
def _git(*args):
    return subprocess.run(["git", "-C", str(REPO), *args], capture_output=True, text=True, errors="replace")


def git(*args):
    r = _git(*args)
    if r.returncode:
        raise InspectionError(f"git {' '.join(args[:3])} failed: {r.stderr.strip()[:120]}")
    return r.stdout


def show(ref, path):
    """Text of `path` at `ref`. None only when the path is absent at ref; a failed read of a present path raises."""
    if not git("ls-tree", ref, "--", path).strip():
        return None
    return git("show", f"{ref}:{path}")


def rows(text):
    """CSV text -> (list of row tuples, header). Short rows are an inspection failure, not a skipped row."""
    r = list(csv.reader(io.StringIO(text or "")))
    hdr = r[0] if r else []
    for x in r[1:]:
        if len(x) < len(hdr):
            raise InspectionError(f"row with {len(x)} fields under a {len(hdr)}-field header")
    return [tuple(x) for x in r[1:]], hdr


def keys_at(ref, path, cols):
    """Set of identity tuples of `path` at `ref`; empty when the file is absent at ref."""
    text = show(ref, path)
    if text is None:
        return set()
    rs, hdr = rows(text)
    missing = [c for c in cols if c not in hdr]
    if missing:
        raise InspectionError(f"{path} at {ref[:12]} lacks column(s) {missing}")
    idx = [hdr.index(c) for c in cols]
    return {tuple(r[i] for i in idx) for r in rs}


def added_rows(base, head, path, cols):
    """Identities in `path` at head absent at base. A metadata edit to a held identity is not an added row."""
    return len(keys_at(head, path, cols) - keys_at(base, path, cols))


def labels_at(ref):
    labs = {r["created_by"] for r in fact_evidence(ref)}
    for p in filter(None, git("ls-tree", "-r", "-z", "--name-only", ref, "--", "data/").split("\0")):
        if p.endswith(".csv"):
            rs, hdr = rows(show(ref, p))
            if "created_by" in hdr:
                i = hdr.index("created_by")
                labs.update(r[i] for r in rs if r[i])
    return sorted(labs)


GH_ERRORS = (subprocess.CalledProcessError, KeyError, ValueError, TypeError, FileNotFoundError)


def gh_json(path, *args):
    """JSON of a REST call; with --jq '.[]|...' the output is one JSON value a line, returned as a list."""
    out = subprocess.run(["gh", "api", "repos/{owner}/{repo}/" + path, *args], capture_output=True, text=True, check=True, cwd=REPO).stdout
    return [json.loads(ln) for ln in out.splitlines()] if "--jq" in args else json.loads(out)


QUEUE = "tasks/QUEUE.md"


def queue_lines(base_ref, commit):
    """The lines a PR changes in the queue as of `commit`, without their positions."""
    diff = git("diff", "-U0", git("merge-base", base_ref, commit).strip(), commit, "--", QUEUE)
    return [ln for ln in diff.splitlines() if ln[:1] in "+-"]


def covered(base_ref, head, shas):
    """The commits among `shas` that differ from the head only by main being merged in: git merges main into the commit
    again and must get the head's files. Every PR appends to the queue, so its merges conflict; there the PR's own lines
    must be the same."""
    out, main = [], git("merge-base", base_ref, head).strip()
    history = git("rev-list", head).split() if shas else []  # a failed read raises here; a failed ancestry test would look like "not an ancestor"
    for sha in shas:
        named = [c for c in history if c.startswith(sha)]
        if len(named) > 1:
            raise InspectionError(f"a review record names {sha}, the start of more than one commit: write the full commit")
        if not named:
            continue  # not in this PR's history
        r = _git("merge-tree", "--write-tree", "--no-messages", sha, main)
        if r.returncode not in (0, 1):
            raise InspectionError(f"could not repeat the merge of main into {sha[:12]}")
        differ = git("diff", "--name-only", "-z", "--no-renames", r.stdout.split()[0], head).split("\0")
        if set(differ) <= {"", QUEUE} and queue_lines(base_ref, sha) == queue_lines(base_ref, head):
            out.append(sha)
    return out


def evidence_refs(ref):
    """evidence_id -> (source_class, source_ref) over every evidence shard at ref."""
    out = {}
    for p in filter(None, git("ls-tree", "-z", "--name-only", ref, "--", "data/").split("\0")):
        if re.fullmatch(r"data/evidence_[^/]+\.csv", p):
            rs, hdr = rows(show(ref, p))
            if not {"evidence_id", "source_class", "source_ref"} <= set(hdr):
                raise InspectionError(f"{p} at {ref[:12]} lacks evidence_id, source_class or source_ref")
            i, c, s = (hdr.index(k) for k in ("evidence_id", "source_class", "source_ref"))
            out.update((r[i], (r[c], r[s])) for r in rs)
    out.update((r["evidence_id"], (r["source_class"], r["source_ref"])) for r in fact_evidence(ref))
    return out


def fact_evidence(ref):
    """The evidence rows that data/facts/ stands for at ref."""
    return facts.as_evidence(facts.texts(REPO, ref))[0]


def added_without_source(base, head):
    """How many facts without a source of their own the change adds. binding-gate refuses them; here they count toward the size cap and the inputs."""
    old, new = facts.texts(REPO, base), facts.texts(REPO, head)
    if new and not old:
        if bad := facts_move.problems(REPO, base, REPO, head):
            raise InspectionError(f"the move into data/facts/ differs from the base in {len(bad)} places, the first: {bad[0]}")
        return 0
    bare = lambda files: {tuple(f[c] for c in facts.COLS[:4]) + (f["evidence_id"],) for f in facts.load(files) if not f["_id"]}
    return len(bare(new) - bare(old))


def collect_paperwork(f, base_ref, base, head):
    """Facts for scripts/pr_paperwork.py that live in git. Everything is read from commits; nothing of the PR runs."""
    f["queue"] = "\n".join(show(ref, "tasks/QUEUE.md") or "" for ref in (base_ref, head))
    f["queue_added"] = "\n".join(ln[1:] for ln in git("diff", "-U0", f"{base}..{head}", "--", "tasks/QUEUE.md").splitlines()
                                 if ln.startswith("+") and not ln.startswith("+++"))
    tables = [p for p in f["changed_files"] if paper.table_of(p)]
    pairs = []
    for p in tables:
        sides = []
        for ref in (base, head):
            rs, hdr = rows(show(ref, p))
            sides.append(paper.keyed(p, hdr, rs))
        pairs.append((p, *sides))
    f["table_rows"] = paper.count_rows(pairs)
    if any(p.startswith("data/") for p in f["changed_files"]):
        reg, page = show(head, "docs/sources_registry.csv"), show(head, "docs/SOURCES.md")
        if reg is None or page is None:
            raise InspectionError("docs/sources_registry.csv or docs/SOURCES.md is absent at the PR head")
        f["register"] = paper.register_ids(reg, page)
        f["unregistered"] = []
        if {"evidence", "facts"} & set(map(paper.table_of, tables)):
            old, new = evidence_refs(base), evidence_refs(head)
            known = {n for _, ref in old.values() for n in paper.source_names(ref)}
            f["unregistered"] = paper.unregistered([v for k, v in new.items() if old.get(k) != v], known, paper.in_use(reg, page))


def read_text(f):
    """The description, the comments, and which commits the review records may stand for."""
    n, head = int(f["pr"]["number"]), f["pr"]["head_sha"]
    twins = [p["number"] for p in gh_json(f"commits/{head}/pulls?per_page=100")
             if p["state"] == "open" and p["head"]["sha"] == head and p["number"] != n]
    if twins:  # a check run belongs to a commit, so one PR's pass would count for the other
        raise InspectionError(f"open pull request {twins[0]} has the same head commit; push a commit to one of the two")
    f["body"] = gh_json(f"pulls/{n}")["body"] or ""
    f["comments"] = gh_json(f"issues/{n}/comments?per_page=100", "--paginate", "--jq",
                            '.[] | {created_at, association: .author_association, body: (.body // "")}')
    f["covered"] = covered(f["base_ref"], head, paper.cited(f["comments"]))


def text_changed(f):
    """Read the text again; True when the verdict may no longer hold. Two runs on one head can overlap, and the slower one
    may have posted a verdict on older text."""
    failed = "reading the description or the comments again failed"
    state = lambda: (f.get("body"), f.get("comments"), f.get("covered"), list(f["uninspectable"]))
    old = state()
    f["uninspectable"] = [x for x in f["uninspectable"] if x != failed]
    try:
        read_text(f)
    except Exception:
        f["uninspectable"].append(failed)
    return state() != old


def collect(pr_number, base_ref=None):
    f: dict = {"uninspectable": []}
    try:
        meta = gh_json(f"pulls/{int(pr_number)}")
        f["pr"] = {"number": pr_number, "head_sha": meta["head"]["sha"], "branch": meta["head"]["ref"]}
        head, base_ref = meta["head"]["sha"], base_ref or f"origin/{meta['base']['ref']}"
    except GH_ERRORS as e:
        f["uninspectable"].append(f"reading the pull request failed: {type(e).__name__}")
        return f
    try:
        if _git("cat-file", "-e", head + "^{commit}").returncode:  # data only: fetching never runs PR code
            git("fetch", "--no-tags", "-q", "origin", f"+refs/pull/{pr_number}/head:refs/remotes/pr/{pr_number}")
        git("cat-file", "-e", head + "^{commit}")
        base = git("merge-base", base_ref, head).strip()
        toks = git("diff", "--name-status", "-z", "--no-renames", f"{base}...{head}").split("\0")
        pairs = list(zip(toks[0::2], toks[1::2]))
        f["changed_files"] = [p for _, p in pairs]
        f["added_files"] = [p for st, p in pairs if st == "A"]
        f["replay_scripts"] = [p for st, p in pairs if st in ("A", "M", "T") and re.fullmatch(r"tasks/[^/]+/check\.py", p)]
        ev = [p for p in f["changed_files"] if re.fullmatch(r"data/evidence_[^/]+\.csv", p)]
        if any(p == "data" or p.startswith("data/facts/") for p in f["changed_files"]):  # data itself changes when it becomes a link
            f["added_evidence_rows"] = len(evidence_refs(head).keys() - evidence_refs(base).keys()) + added_without_source(base, head)
        else:
            f["added_evidence_rows"] = sum(added_rows(base, head, p, ("evidence_id",)) for p in ev)
        f["added_registry_links"] = added_rows(base, head, "data/registry_links.csv", REGISTRY_IDENTITY) \
            if "data/registry_links.csv" in f["changed_files"] else 0
        dec = git("diff", "-U0", f"{base}...{head}", "--", "DECISIONS.md")
        f["added_decisions_lines"] = [ln[1:] for ln in dec.splitlines() if ln.startswith("+") and not ln.startswith("+++")]
        f["inputs_files"] = {p: show(head, p) for p in f["added_files"] if INPUTS_PATH.match(p)}
        f["inputs_repo_ok"] = {}
        for text in f["inputs_files"].values():
            for ln in inputs_entries(text):
                m = SHA_LINE.match(ln)
                if m and valid_input_path(m.group(2)) and not in_store(m.group(2)):
                    name = m.group(2)  # literal lookup: a pathspec like ":README.md" must not match README.md
                    lines = git("--literal-pathspecs", "ls-tree", head, "--", name).splitlines()
                    f["inputs_repo_ok"][name] = len(lines) == 1 and lines[0].split("\t", 1)[1:] == [name] \
                        and lines[0].split()[1] == "blob" and lines[0].split()[0] in ("100644", "100755")
        if any(p.startswith("data/") for p in f["changed_files"]):
            f["main_labels"] = labels_at(base_ref)
            b = show(base_ref, BASELINE)
            if b is None:
                f["uninspectable"].append(f"{BASELINE} is not on {base_ref}")
            else:
                f["baseline_labels"] = [ln for ln in b.splitlines() if ln.strip() and not ln.startswith("#")]
            f["audit_texts"] = {p: show(base_ref, p) for p in
                                filter(AUDIT_PATH.match, git("ls-tree", "-r", "-z", "--name-only", base_ref, "--", "tasks/").split("\0"))}
            f["pr_audit_texts"] = {p: git("show", f"{head}:{p}") for p in f["added_files"] if AUDIT_PATH.fullmatch(p)}
        collect_paperwork(f, base_ref, base, head)
        f["base_ref"] = base_ref
        read_text(f)  # last, so an edit or a new record during the slow part above still counts
    except InspectionError as e:
        f["uninspectable"].append(str(e))
    except Exception as e:  # GitHub refused, or a file the PR controls could not be read: judged as a failure, never left out
        f["uninspectable"].append(f"reading the pull request's files, description or comments failed: {type(e).__name__}")
    return f


def post_check(head_sha, rc, text, name="pr-rules", conclusion=None, title=None):
    """Publish the result as a check run on the PR head (GitHub Actions app, via GITHUB_REPOSITORY)."""
    repo = os.environ["GITHUB_REPOSITORY"]
    conclusion = conclusion or ("success" if rc == 0 else "failure")
    payload = {"name": name, "head_sha": head_sha, "status": "completed", "conclusion": conclusion,
               "output": {"title": title or f"{name}: {conclusion}", "summary": "```\n" + text[-60000:] + "\n```"}}
    if name == "pr-rules":
        # A comment or an edited description judges the same head again. The result replaces the one already there, so the
        # head keeps exactly one pr-rules check run, in the check suite it was first posted to.
        old = subprocess.run(["gh", "api", f"repos/{repo}/commits/{head_sha}/check-runs?check_name=pr-rules", "--jq",
                              '[.check_runs[] | select(.app.slug == "github-actions") | .id] | max // empty'],
                             capture_output=True, text=True)
        if old.returncode:
            print("could not look for an earlier pr-rules check run: " + old.stderr.strip()[:200])
            return False
        if re.fullmatch(r"\d+", old.stdout.strip()):
            again = {k: v for k, v in payload.items() if k != "head_sha"}
            r = subprocess.run(["gh", "api", "-X", "PATCH", f"repos/{repo}/check-runs/{old.stdout.strip()}", "--input", "-"],
                               input=json.dumps(again), capture_output=True, text=True)
            if r.returncode == 0:
                return True
            print("could not replace the earlier pr-rules check run, posting a new one: " + r.stderr.strip()[:200])
    r = subprocess.run(["gh", "api", "-X", "POST", f"repos/{repo}/check-runs", "--input", "-"], input=json.dumps(payload), capture_output=True, text=True)
    if r.returncode:
        print("could not post the pr-rules check run: " + r.stderr.strip()[:200])
    return r.returncode == 0


GATE_STATES = {"passed": "success", "failed": "failure", "cannot_inspect": "failure"}


def publish_gate(dirpath, pr_number):
    """Post the binding-gate result for the pinned PR head."""
    d = Path(dirpath)
    head, state = (d / "head").read_text().strip(), (d / "state").read_text().strip()
    log = (d / "log").read_text(errors="replace") if (d / "log").exists() else ""
    if state not in GATE_STATES or not re.fullmatch(r"[0-9a-f]{40}", head):
        print(f"gate result unusable: state {state!r}, head {head!r}")
        return 1
    live = gh_json(f"pulls/{int(pr_number)}")["head"]["sha"]
    if live != head:
        print(f"PR head moved ({head[:8]} -> {live[:8]}): not posting a result for a stale head")
        return 0
    return 0 if post_check(head, 0, f"binding gate: {state}\n{log}", "binding-gate", GATE_STATES[state]) else 1


def write_baseline(ref):
    labs = labels_at(ref)
    sha = git("rev-parse", ref).strip()
    (REPO / BASELINE).write_text(
        f"# created_by labels present on {ref} at {sha}: grandfathered, no AUDIT.md needed (rule 5).\n"
        "# Generated by: python3 scripts/check_pr_rules.py --write-baseline. Never hand-edit; the check reads it from main.\n"
        + "\n".join(labs) + "\n")
    print(f"wrote {len(labs)} labels to {BASELINE}")


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--facts")
    ap.add_argument("--pr", type=int)
    ap.add_argument("--base", help="base ref (default origin/<the PR's base branch>)")
    ap.add_argument("--post", action="store_true", help="publish the result as the check run pr-rules on the PR head")
    ap.add_argument("--write-baseline", action="store_true")
    ap.add_argument("--publish-gate", metavar="DIR")
    a = ap.parse_args(argv)
    if a.publish_gate:
        if not a.pr:
            ap.error("--publish-gate needs --pr")
        return publish_gate(a.publish_gate, a.pr)
    if a.write_baseline:
        write_baseline(a.base or "origin/main")
        return 0
    if a.facts:
        return run(json.loads(Path(a.facts).read_text()))
    if not a.pr:
        ap.error("give --facts, --pr or --write-baseline")
    f = collect(a.pr, a.base)
    for attempt in range(3):
        lines = []
        rc = run(f, lambda s: (lines.append(s), print(s)))
        if not a.post:
            return rc
        # The verdict is the posted check run. The job that posts it goes red only when it could not post: a record added
        # later can turn pr-rules green, and nothing could turn a red job of the earlier run green again.
        sha = (f.get("pr") or {}).get("head_sha")
        title = "pr-rules: " + ("pass" if rc == 0 else "FAIL") + "; source replay NOT RUN in hosted CI" if replay_not_run(f) else None
        if not sha or not post_check(sha, rc, "\n".join(lines), title=title):
            return 1
        if "base_ref" not in f or not text_changed(f):
            return 0
        print("the description or the comments changed meanwhile: judging again")
    post_check(sha, 1, "The description or the comments kept changing while they were judged. Edit either one to judge again.")
    return 1


if __name__ == "__main__":
    sys.exit(main())
