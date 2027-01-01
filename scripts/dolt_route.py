#!/usr/bin/env python3
"""Add one batch of quoted facts from a local Dolt remote called proposal.

digest DB BRANCH
merge DB BRANCH CHECKOUT RECORDS KEY
release-check DB LAST_RELEASE PUBLIC_KEY

CHECKOUT is a trusted Git checkout after conversion. RECORDS holds builder, body and
reviews in posting order (digest, family, verdict). KEY names an SSH signing
key with its .pub alongside. Keep DB.receipts beside the database.
"""
import argparse, contextlib, fcntl, hashlib, io, json, os, re, secrets, shutil, stat, subprocess, sys, tarfile, tempfile
from datetime import date
from pathlib import Path

import check_evidence_binding as gate
import check_pr_rules as rules
import facts
import facts_dolt

NAME, EMAIL = "Polymer Atlas", "atlas@polymer-atlas.invalid"
FILES = ["batch", "path", "content"]
FILE_SQL = """CREATE TABLE batch_file (batch VARCHAR(255) NOT NULL, path VARCHAR(255) NOT NULL,
              content LONGTEXT NOT NULL, PRIMARY KEY (batch,path));"""
TABLES = ("record", "term", "fact", "batch_file")
ALLOWED = {"README.md", "AUDIT.md", "INPUTS.sha256", "BINDING_PROOF.csv", "ADMITTED.csv", "CLAIMS_CHECKED.csv", "HELD.csv",
           "PACKET_SPEC.json", "READS.csv", "SCORECARD.json"}  # what scripts/packet_integrator.py writes, without its check.py


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def run(root, *args, data=b""):
    return subprocess.run(args, input=data, cwd=root, capture_output=True, check=True).stdout


def sql(db, script):
    out = run(db, "dolt", "sql", "-r", "json", data=script.encode())
    return [json.loads(line).get("rows", []) for line in out.split(b"\n") if line.strip()]


def identity(db):
    config = json.loads((db / ".dolt/config.json").read_bytes())
    require((config.get("user.name"), config.get("user.email")) == (NAME, EMAIL), "wrong local Dolt identity")


def authors(log):
    for c in log:
        require(c["author"] == c["committer"] == NAME and c["author_email"] == c["email"] == EMAIL, "wrong Dolt author")


def main_head(db):
    require(re.fullmatch(r"[A-Za-z0-9_-]+", db.name), "invalid database name")
    [head], dirty = sql(db, "select active_branch() as b, dolt_hashof('main') as h; select * from dolt_status;")
    require(head["b"] == "main" and not dirty, "expected clean main")
    return head["h"]


def encode(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":")).encode()


def queries(ref):
    return f"""
        show tables as of '{ref}';
        select (select count(*) from fact as of '{ref}') as n,
               (select count(*) from batch_file as of '{ref}') as m;
        select * from fact as of '{ref}';
        select * from batch_file as of '{ref}';"""


def unpack(results):
    names, [counts], rows, files = results
    require({next(iter(r.values())) for r in names} == set(TABLES), "wrong tables")
    require(rows and len(rows) == counts["n"] and len(files) == counts["m"], "empty or short export")
    return rows, files


def snapshot(db, ref):
    return unpack(sql(db, queries(ref)))


def change(db, base, tip):
    [summary] = sql(db, f"select * from dolt_diff_summary('{base}','{tip}');")
    require(all(not r["schema_change"] and r["to_table_name"] in ("fact", "batch_file") for r in summary),
            "schema or reference table changed")
    results = sql(db, queries(base) + queries(tip))
    before, after = unpack(results[:4]), unpack(results[4:])
    delta = []
    for cols, old, new in zip((facts.COLS, FILES), before, after):
        left, right = ({tuple(r[k] for k in cols) for r in rows} for rows in (old, new))
        require(left <= right, "batch would remove or edit a held row")
        delta.append([dict(zip(cols, r)) for r in sorted(right - left)])
    rows, files = delta
    labels = {r["batch"] for r in rows + files}
    require(rows and files and len(labels) == 1, "expected one new batch with facts and proofs")
    label = labels.pop()
    folder = gate.label_folder(label)
    require(re.fullmatch("[a-z0-9][a-z0-9-]*", folder), "bad batch folder")
    require(all(gate.label_folder(r["batch"]) != folder for group in before for r in group), "batch already held")
    require(all(r["path"] in ALLOWED for r in files), "unsafe batch path or code")
    return hashlib.sha256(encode(delta)).hexdigest(), before, after, rows, folder


def fetch(db, branch):
    require(re.fullmatch("[a-zA-Z0-9][a-zA-Z0-9/_-]*", branch), "invalid branch")
    remote = json.loads((db / ".dolt/repo_state.json").read_bytes())["remotes"]["proposal"]
    require(remote["url"].startswith("file:///"), "expected local proposal remote")
    [fetched], [pin], log = sql(db, f"""call dolt_fetch('proposal','{branch}');
        select dolt_hashof('proposal/{branch}') as tip,
        dolt_merge_base('main','proposal/{branch}') as base;
        select * from dolt_log('proposal/{branch}','^main');""")
    require(fetched["status"] == 0 and log, "proposal fetch failed or empty")
    authors(log)
    return pin["tip"], change(db, pin["base"], pin["tip"])[0]


def read_records(path):
    return json.loads(path.read_bytes())


def approvals(records, digest):
    require(isinstance(records["builder"], str), "invalid builder")
    builder = gate.family_of_text(records["builder"])
    require(builder, "unknown builder family")
    require(builder not in ("openai", "google"), "OpenAI or Google built the batch and cannot approve it")
    body = records["body"]
    require(isinstance(body, str) and isinstance(records["reviews"], list), "invalid description or review list")
    require(all(gate.family_of_text(v) == builder for v in rules.paper.field(body, "Built by")), "description builder mismatch")
    latest = {}
    for r in records["reviews"]:
        if r["digest"] == digest:
            latest[r["family"]] = r["verdict"]
    require(latest == {"OpenAI": "APPROVE", "Google": "APPROVE"}, "need both approvals for this digest")
    return latest, builder, body


def export(tree, state):
    rows, files = state
    facts_dolt.write_files(rows, tree)
    held = facts.load(facts.texts(tree))
    require(rows and sorted([r[c] for c in facts.COLS] for r in rows) == sorted([r[c] for c in facts.COLS] for r in held),
            "empty or incomplete fact export")
    for r in files:
        folder = gate.label_folder(r["batch"])
        require(folder and r["path"] in ALLOWED, "unsafe batch path or code")
        path = tree / "tasks" / folder / r["path"]
        path.parent.mkdir(exist_ok=True)
        require(not path.is_symlink() and path.resolve() == path and
                (not path.exists() or path.read_bytes() == r["content"].encode()), "batch file collision")
        path.write_bytes(r["content"].encode())


def binding(tree, rows, folder, builder):
    gate.ROOT = gate.TREE = tree
    again, errors = gate.changed_facts("HEAD^", "HEAD")
    require(not again and not errors, str(errors[:1]))
    evs, links = facts.as_evidence(facts.texts(tree))
    ids = {facts.fact_id(f) for f in rows}
    evs = [e for e in evs if e["evidence_id"] in ids]
    archive, errors = gate.archive_index(links)
    packet = tree / "tasks" / folder
    proofs, bad = gate.load_proof_file(folder, (packet / "BINDING_PROOF.csv").read_bytes())
    require(not errors and not bad and len(evs) == len(rows) and ids == proofs.keys(), "missing or invalid proof line")
    require(builder == gate.builder_family((packet / "README.md").read_bytes()), "README builder mismatch")
    idx = gate.Index.load()
    verdicts = {r["evidence_id"]: r for r in gate.judge_all(evs, idx, strict_as_of=date.today())}
    for e in evs:
        eid = e["evidence_id"]
        v, link = verdicts[eid], archive.get(eid)
        require(e["source_class"] == "own_site" and v["verdict"] == "READ_REQUIRED" and v["reason"] == "mechanics_clear"
                and gate.page_waits(eid, link) and gate.ARCHIVE_RE.fullmatch(proofs[eid][1]["capture"]), f"{eid} needs an archived own-site proof")
        observed = gate.proof_date(e["observed_date"])
        require(abs((date.today() - observed).days) <= 30, "observation outside merge window")
        why = gate.proof_problem(proofs[eid][1], e, idx, idx, link, observed, builder, None, later=True)
        require(not why, why)


def paperwork(tree, rows, folder, body):
    rules.REPO = tree
    packet = f"tasks/{folder}/"
    audit, inputs = packet + "AUDIT.md", packet + "INPUTS.sha256"
    text = (tree / inputs).read_text()
    report = (tree / audit).read_text()
    labels, result, why = rules.parse_audit(report)
    require(labels == {rows[0]["batch"]} and result == "PASS", why or "missing PASS for this batch")
    paths = {}
    for entry in rules.git("ls-tree", "-rz", "HEAD").split("\0"):
        if entry:
            meta, path = entry.split("\t", 1)
            paths[path] = meta.startswith(("100644 blob ", "100755 blob "))
    baseline = (tree / rules.BASELINE).read_text().splitlines()
    changed = rules.git("diff", "--name-only", "-z", "HEAD^", "HEAD").rstrip("\0").split("\0")
    f = dict(pr={}, added_decisions_lines=[], added_evidence_rows=len(rows), added_registry_links=0,
             changed_files=changed, body=body, replay_scripts=[p for p in changed if re.fullmatch(r"tasks/[^/]+/check\.py", p)],
             added_files=[inputs], inputs_files={inputs: text}, inputs_repo_ok=paths,
             main_labels=rules.labels_at("HEAD^"), baseline_labels=[s for s in baseline if s.strip() and not s.startswith("#")],
             audit_texts={p: (tree / p).read_text() for p in paths if rules.AUDIT_PATH.fullmatch(p) and p != audit},
             pr_audit_texts={audit: report})
    rules.collect_paperwork(f, "HEAD^", "HEAD^", "HEAD")
    for check in (rules.check_size, rules.check_inputs, rules.paper.check_claim, rules.paper.check_sources,
                  rules.paper.check_rows, rules.check_replay):
        out = []
        failed, blind = check(f, out)
        if check is rules.check_replay:
            print(*out, sep="\n", file=sys.stderr)
        require(not failed and not blind, str(failed + blind))


def check(tree, checkout, before, after, rows, folder, builder, body):
    archive = run(checkout, "git", "archive", "HEAD", "data", "tasks", "docs/schema/vocab.json", "docs/sources_registry.csv", "docs/SOURCES.md")
    with tarfile.open(fileobj=io.BytesIO(archive)) as tar:
        tar.extractall(tree, filter="data")
    scripts = tree / "scripts"
    scripts.mkdir()
    for name in ("facts.py", "facts.sql", "check_row_loss.py"):
        shutil.copyfile(Path(__file__).with_name(name), scripts / name)
    git = ("git", "-c", "user.name=" + NAME, "-c", "user.email=" + EMAIL, "-c", "core.autocrlf=false")
    run(tree, *git, "init", "-q", "-b", "main")
    for title, state in (("base", before), ("proposal", after)):
        if title == "proposal":
            require(not (tree / "tasks" / folder).exists() and not (tree / f"data/facts/{folder}.csv").exists(), "folder already held")
        export(tree, state)
        run(tree, *git, "add", "-f", ".")
        run(tree, *git, "commit", "-qm", title)
    require(facts.texts(tree, "HEAD") == facts.texts(tree), "Git changed exported bytes")
    require(facts.check(tree).startswith(f"{len(after[0])} facts,"), "fact check did not cover the export")
    result = run(tree, sys.executable, "scripts/check_row_loss.py", "--base", "HEAD^", "--head", "HEAD")
    require(result.startswith(b"row-loss guard: OK"), "row-loss check did not report success")
    saved = gate.ROOT, gate.TREE, rules.REPO
    try:
        binding(tree, rows, folder, builder)
        paperwork(tree, rows, folder, body)
    finally:
        gate.ROOT, gate.TREE, rules.REPO = saved
    # validate.py locates its task proofs and debt baseline relative to its own file.
    shutil.copytree(facts.ROOT / "scripts", scripts, dirs_exist_ok=True, ignore=shutil.ignore_patterns("__pycache__", "test_*"))
    with contextlib.redirect_stdout(sys.stderr):
        facts.fill(tree)
    result = subprocess.run([sys.executable, "scripts/validate.py"], cwd=tree, capture_output=True,
                            env=dict(os.environ, ATLAS_DATA_DIR=str(tree / "data")))
    require(result.returncode == 0 and result.stdout.rstrip().endswith(b"validation passed."), "validate.py refused the exported data")
    facts.strip(tree)


def signing_key(key):
    info = key.lstat()
    require(stat.S_ISREG(info.st_mode) and info.st_uid == os.getuid() and not info.st_mode & 0o077 and info.st_nlink == 1,
            "expected a private owner-only signing key")
    markers = (".git", ".dolt/repo_state.json", "manifest", "objects/pack")
    require(not any((p / name).exists() for p in key.resolve().parents for name in markers), "key inside repository")
    return Path(str(key) + ".pub")


def verify(receipt, public):
    body = receipt["body"]
    with tempfile.TemporaryDirectory() as tmp:
        signers, sig = Path(tmp) / "signers", Path(tmp) / "signature"
        signers.write_bytes(b"atlas " + public.read_bytes())
        sig.write_text(receipt["signature"])
        run(tmp, "ssh-keygen", "-Y", "verify", "-f", signers, "-I", "atlas", "-n", "atlas-facts", "-s", sig, data=encode(body))
    require(body["approvals"] == {"OpenAI": "APPROVE", "Google": "APPROVE"}, "missing signed approvals")
    return body


def hashes(db, commit):
    fields = ", ".join(f"dolt_hashof_table('{t}') as {t}" for t in TABLES)
    [[result]] = sql(db, f"use `{db.name}/{commit}`; select {fields};")
    require(all(result[t] for t in TABLES), "missing table hash")
    return result


def receipts(db):
    return db.with_name(db.name + ".receipts")


def inspect(db, path, public, commit, parent):
    body = verify(json.loads(path.read_bytes()), public)
    require(body["commit"] == commit and body["parent"] == parent and body["tables"] == hashes(db, commit),
            "receipt does not match commit")
    return body


def release_check(db, last, public):
    head = main_head(db)
    [log] = sql(db, "select * from dolt_log('main','--parents');")
    commits = {c["commit_hash"]: c for c in log}
    current = head
    while current != last:
        require(current in commits, "last release not on main")
        c = commits[current]
        authors([c])
        require(re.fullmatch("[0-9a-v]{32}", c["parents"]), "expected one parent")
        inspect(db, receipts(db) / current, public, current, c["parents"])
        current = c["parents"]
    require(main_head(db) == head, "main moved during release check")
    return head


def publish(pending, final):
    pending.replace(final)


def merge(db, branch, checkout, records, key):
    public = signing_key(key)
    identity(db)
    folder = receipts(db)
    folder.mkdir(exist_ok=True)
    with (folder / "lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        parent = main_head(db)
        pending = folder / (parent + ".pending")
        if pending.exists():
            [[c]] = sql(db, f"select * from dolt_log('{parent}','--parents') limit 1;")
            body = inspect(db, pending, public, parent, c["parents"])
            publish(pending, folder / parent)
            if body["branch"] == branch:
                return parent
        tip, digest = fetch(db, branch)
        approved, builder, description = approvals(read_records(records), digest)
        while True:
            trial = "check" + secrets.token_hex(8)
            run(db, "dolt", "branch", trial, parent)
            try:
                [merged], [candidate], log = sql(db, f"""
                    use `{db.name}/{trial}`;
                    call dolt_merge('--squash','{tip}');
                    call dolt_commit('-Am','Atlas batch {digest}');
                    select * from dolt_log('--parents') limit 1;""")
                authors(log)
                commit = candidate["hash"]
                require(not merged["conflicts"] and log[0]["parents"] == parent and log[0]["commit_hash"] == commit, "merge conflict")
                actual, before, after, rows, name = change(db, parent, commit)
                require(actual == digest, "batch overlaps main")
                with tempfile.TemporaryDirectory(dir=db.parent) as tmp:
                    check(Path(tmp).resolve(), checkout, before, after, rows, name, builder, description)
                identity(db)
                now = main_head(db)
                if now != parent:
                    parent = now
                    continue
                require(approvals(read_records(records), digest) == (approved, builder, description), "approvals changed")
                body = dict(commit=commit, parent=parent, digest=digest, branch=branch, builder=builder, approvals=approved, tables=hashes(db, commit))
                sig = run(db, "ssh-keygen", "-Y", "sign", "-f", key, "-n", "atlas-facts", data=encode(body))
                pending = folder / (commit + ".pending")
                pending.write_bytes(encode(dict(body=body, signature=sig.decode())))
                inspect(db, pending, public, commit, parent)
                run(db, "dolt", "merge", "--ff-only", commit)
                require(main_head(db) == commit, "main moved during fast-forward")
                publish(pending, folder / commit)
                return commit
            finally:
                run(db, "dolt", "branch", "-D", trial)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = ap.add_subparsers(dest="command", required=True)
    for cmd, names in (("digest", "db branch"), ("merge", "db branch checkout records key"), ("release-check", "db last public")):
        parser = commands.add_parser(cmd)
        for name in names.split():
            parser.add_argument(name, type=str if name in ("branch", "last") else Path)
    args = vars(ap.parse_args())
    cmd = args.pop("command")
    args["db"] = args["db"].resolve()
    try:
        if cmd == "digest":
            print(fetch(**args)[1])
        else:
            print((merge if cmd == "merge" else release_check)(**args))
    except subprocess.CalledProcessError as exc:
        sys.exit(f"refused: {exc.cmd[0]} exited {exc.returncode}")
    except (ValueError, TypeError, OSError, KeyError, rules.InspectionError) as exc:
        sys.exit(f"refused: {exc}")


if __name__ == "__main__":
    main()
