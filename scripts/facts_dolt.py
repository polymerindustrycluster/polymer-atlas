#!/usr/bin/env python3
"""The facts in Dolt, a database with branches and merges. The files in data/facts/ stay the master copy (DECISIONS.md, 2026-12-29).

load DB    make a new Dolt database in the folder DB from the files
save DB    write the files from the database; a fact keeps its file, a new batch gets its own
prove      load and save in a temporary folder, and compare every file byte for byte

It uses an installed dolt, or else Docker with dolthub/dolt:latest and no network.
"""
import argparse, csv, io, re, shutil, subprocess, sys, tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import facts  # noqa: E402

LENGTHS = {"record_id": 16, "field": 32, "value": 64, "source_ref": 500, "evidence_id": 16}  # a key needs a length in Dolt


def schema():
    text = re.sub(r"--.*", "", (facts.ROOT / "scripts/facts.sql").read_text())
    for column, size in LENGTHS.items():
        text = re.sub(rf"\b{column}(\s+)TEXT\b", rf"{column}\1VARCHAR({size})", text)
    return text


def dolt(db, script, text=""):
    script = 'export HOME=$(mktemp -d); dolt config --global --add user.name atlas >/dev/null; dolt config --global --add user.email atlas@example.invalid >/dev/null; ' + script
    command, where = ["sh", "-c", script], db
    if not shutil.which("dolt"):
        command, where = ["docker", "run", "--rm", "-i", "--network", "none", "-v", f"{Path(db).resolve()}:/db", "-w", "/db", "--entrypoint", "sh", "dolthub/dolt:latest", "-c", script], None
    run = subprocess.run(command, cwd=where, input=text.encode(), capture_output=True)
    if run.returncode:
        raise facts.FactError(f"dolt: {(run.stdout + run.stderr).decode(errors='replace')[-600:]}")
    return run.stdout.decode("utf-8")


def load(db, root=facts.ROOT):
    db = Path(db)
    if db.exists():
        raise facts.FactError(f"{db} exists: load into a new folder")
    con = facts.database(root)  # facts.sql judges every row first
    db.mkdir(parents=True)
    quoted = lambda v: "'" + v.replace("\\", "\\\\").replace("'", "''") + "'"
    sql = [schema()]
    for table in ("record", "term", "fact"):
        rows = con.execute(f"SELECT * FROM {table}").fetchall()
        for i in range(0, len(rows), 1000):
            sql.append(f"INSERT INTO {table} VALUES " + ",\n".join("(" + ",".join(map(quoted, r)) + ")" for r in rows[i:i + 1000]) + ";")
    dolt(db, 'dolt init -b main >/dev/null && dolt sql >/dev/null && dolt add . && dolt commit -m "Load the facts files" >/dev/null', "\n".join(sql))
    return f"{len(rows)} facts in {db}"


def save(db, root=facts.ROOT):
    rows = facts.parse(str(db), dolt(db, f'dolt sql -r csv -q "SELECT {", ".join(facts.COLS)} FROM fact"'), facts.COLS)
    held = int(dolt(db, 'dolt sql -r csv -q "SELECT count(*) FROM fact"').split()[-1])
    if not rows or len(rows) != held:
        raise facts.FactError(f"{len(rows)} facts read from Dolt, which holds {held}")
    return write_files(rows, root)


def write_files(rows, root):
    place = {}
    old = facts.texts(root)
    forms = old.pop(facts.FORMS_FILE, None)
    legacy = set()
    for path, text in old.items():
        for f in facts.parse(path, text, facts.COLS):
            if f["evidence_id"] and facts.fact_id(f):
                legacy.add(f["evidence_id"])
            if place.setdefault(f["batch"], path) != path:
                raise facts.FactError(f"batch {f['batch']!r} stands in two files: {place[f['batch']]} and {path}")
    files = {path: [] for path in old}
    for f in rows:
        path = place.get(f["batch"], f"data/facts/{f['batch'].split()[-1]}.csv")
        if not facts.FACT_FILE.fullmatch(path):
            raise facts.FactError(f"batch {f['batch']!r} does not end in the name of its task folder")
        files.setdefault(path, []).append(f)
    for path, group in files.items():
        group.sort(key=lambda f: [f[c] for c in ("record_id", "field", "value", "evidence_id", "source_ref")])
        if group:
            facts.write_table(Path(root) / path, facts.COLS, [[f[c] for c in facts.COLS] for f in group])
        else:
            (Path(root) / path).unlink()  # every fact of the batch was taken out
    removed = legacy.difference(r["evidence_id"] for r in rows)
    if removed and forms is not None:
        kept = facts.parse(facts.FORMS_FILE, forms, facts.FORM_COLS)
        facts.write_table(Path(root) / facts.FORMS_FILE, facts.FORM_COLS,
                          [[f[c] for c in facts.FORM_COLS] for f in kept if f["evidence_id"] not in removed])
    return f"{len(rows)} facts in {sum(map(bool, files.values()))} files"


def prove(root=facts.ROOT):
    before = facts.texts(root)
    facts.as_evidence(before)
    (Path(root) / "build").mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=Path(root) / "build") as tmp:
        print(load(Path(tmp) / "db", root))
        shutil.copytree(Path(root) / "data/facts", Path(tmp) / "data/facts")
        for path, text in before.items():  # same names and batches, other order: a save that wrote nothing would show
            if path != facts.FORMS_FILE:
                header, *rows = csv.reader(io.StringIO(text, newline=""))
                facts.write_table(Path(tmp) / path, header, [r[:-1] + ["not saved"] for r in rows])
        print(save(Path(tmp) / "db", tmp))
        if bad := [p for p, text in facts.texts(tmp).items() if before.get(p) != text] or before.keys() ^ facts.texts(tmp).keys():
            raise facts.FactError(f"not the same after Dolt: {', '.join(sorted(bad))}")
    return f"{len(before)} files, the same byte for byte"


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("command", choices=("load", "save", "prove"))
    ap.add_argument("db", nargs="?", type=Path)
    ap.add_argument("--tree", type=Path, default=facts.ROOT)
    a = ap.parse_args(argv)
    if (a.command == "prove") == bool(a.db):
        ap.error("load and save take the database's folder, prove takes none")
    try:
        print(prove(a.tree) if a.command == "prove" else {"load": load, "save": save}[a.command](a.db, a.tree))
    except facts.FactError as e:
        print(f"facts_dolt: {e}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
