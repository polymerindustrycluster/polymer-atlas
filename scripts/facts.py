#!/usr/bin/env python3
"""Processes, materials, markets and certificates, one row for each value and source, in data/facts/*.csv.

fill    write the columns, evidence rows and archive rows that the other scripts read into data/, from the facts
strip   take them out again; refuses when a filled cell was edited by hand
check   the committed tree: every fact obeys facts.sql, and data/ holds no copy of a fact
show ID a record's values with their sources

A new fact leaves evidence_id blank. Its id is made from its record, field, value and source, so two branches never
take the same number, and the same fact twice is refused.
"""
import argparse, csv, hashlib, io, json, os, re, sqlite3, subprocess, sys
from collections import Counter, defaultdict
from contextlib import contextmanager
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LABELS = {"processes": "Processes", "materials": "Materials", "markets_served": "Markets served", "certifications": "Certifications"}
VOCAB = {"processes": ("PROCESSES", "RING3_PROCESSES"), "materials": ("MATERIALS",), "markets_served": ("MARKETS",), "certifications": ("CERTS",)}
NEXT_COLUMN = {"processes": ("processes_other_note",), "materials": ("materials_other_note",),  # where a filled column stands
               "markets_served": ("employee_band_ohio", "employee_band_site"), "certifications": ("pic_member",)}
TABLES = {"organizations": "org_id", "sites": "site_id"}
COLS = ("record_id field value basis source_class source_ref quote archive_ref captured_on observed_on tier evidence_id "
        "in_record batch note").split()
EVIDENCE = ("evidence_id record_table record_id claim_type claim_detail source_class source_ref observed_date tier_effect "
            "created_by notes address_role").split()
ARCHIVE = ["evidence_id", "archive_ref", "captured_at", "created_by"]
FORM_COLS = ["evidence_id", "form", "claim_type", "address_role", "archived_by"]
FORMS = [  # how an evidence row spells one fact: the claim, then the note. A new fact takes the first.
    ("{label}: {v} (Wayback capture); quote: {q}", "{n}"),
    ("{label}: {v}; quote: {q}", "{n}"),
    ("{table}.{field} includes {v} ({grain} scope, own-site disclosure)", 'Quote: "{q}" | {n}'),
    ("{table}.{field} includes {v} ({grain} scope, own-site disclosure)", "{n}"),
    ("{table}.{field} includes {v} ({grain} scope, own-site certificate or page)", 'Quote: "{q}" | {n}'),
    ("{table}.{field} includes {v} ({grain} scope, own-site certificate or page)", "{n}"),
    ("{field}={v}; quote: {q}", "{n}"),
    ("{field}={v}; site-grain (single-location company); quote: {q}", "{n}"),
    ('{field} term {v}: "{q}"', "{n}"),
    ('{field} {v}: "{q}"', "{n}"),
]
FACT_FILE = re.compile(r"data/facts/[a-z0-9][a-z0-9-]*\.csv")
FORMS_FILE = "data/facts/legacy/forms.csv"
AS_FILLED = "build/facts-as-filled.json"  # what fill wrote from, so strip can tell a hand edit from a fact added since


class FactError(ValueError):
    pass


def parse(path, text, cols):
    """Rows of a file, with nothing left out: a missing column, a short row or a spare cell stops the run."""
    reader = csv.reader(io.StringIO(text, newline=""), strict=True)
    try:
        if next(reader, None) != list(cols):
            raise FactError(f"{path}: the header must be {','.join(cols)}")
        out = []
        for row in reader:
            if len(row) != len(cols):
                raise FactError(f"{path}:{reader.line_num}: {len(row)} cells, the header has {len(cols)}")
            out.append(dict(zip(cols, row), _at=f"{path}:{reader.line_num}"))
        return out
    except csv.Error as e:
        raise FactError(f"{path}: {e}") from None


def texts(root=ROOT, ref=None):
    """{path: text} of data/facts/, in a folder or at a git commit. Any other file there stops the run."""
    root = Path(root)
    if ref is None:
        found = [p for p in sorted((root / "data/facts").rglob("*")) if p.is_symlink() or not p.is_dir()]
        if bad := [p for p in found if p.is_symlink()]:
            raise FactError(f"{bad[0].relative_to(root)} is a link")
        out = {p.relative_to(root).as_posix(): p.read_bytes().decode("utf-8") for p in found if p.name != ".DS_Store"}
    else:
        git = lambda *a: subprocess.run(["git", "-C", str(root), *a], capture_output=True, check=True).stdout.decode("utf-8")
        listed = [e.split("\t", 1) for e in git("ls-tree", "-r", "-z", ref, "--", "data/facts/").split("\0") if e]
        if bad := [path for meta, path in listed if meta.split()[0] not in ("100644", "100755")]:
            raise FactError(f"{bad[0]} is not a plain file")
        out = {path: git("show", f"{ref}:{path}") for _, path in listed}
    if bad := [p for p in out if p != FORMS_FILE and not FACT_FILE.fullmatch(p)]:
        raise FactError(f"{bad[0]} is not a facts file")
    return out


def fact_id(f):
    """The id of the evidence row a fact stands for; blank when it has none of its own."""
    if f["basis"] not in ("quoted", "listed"):
        return ""
    key = json.dumps([f[c] for c in ("record_id", "field", "value", "source_ref")], ensure_ascii=False)
    return f["evidence_id"] or "FCT-" + hashlib.sha256(key.encode()).hexdigest()[:12].upper()


def load(files):
    """The facts, each with its id in `_id`. An id that stands twice stops the run."""
    facts = [f for path, text in sorted(files.items()) if path != FORMS_FILE for f in parse(path, text, COLS)]
    seen = {}
    for f in facts:
        f["_id"] = fact_id(f)
        if f["_id"] and seen.setdefault(f["_id"], f) is not f:
            raise FactError(f"{f['_at']}: the same fact stands at {seen[f['_id']]['_at']} ({f['_id']})")
    return facts


def table_of(record_id):
    return "sites" if record_id.startswith("SITE-") else "organizations"


def spell(form, f):
    table = table_of(f["record_id"])
    slots = dict(table=table, field=f["field"], label=LABELS[f["field"]], grain="site" if table == "sites" else "org", v=f["value"], q=f["quote"], n=f["note"])
    return tuple(part.format(**slots) for part in FORMS[form])


def as_evidence(files):
    """(evidence rows, archive rows) that the facts stand for, in the form the other scripts read."""
    forms = {r["evidence_id"]: r for r in parse(FORMS_FILE, files[FORMS_FILE], FORM_COLS)} if FORMS_FILE in files else {}
    evidence, archive = [], []
    for f in load(files):
        if not f["_id"]:
            continue
        if f["field"] not in LABELS:
            raise FactError(f"{f['_at']}: {f['field']!r} is not a field of the facts")
        old = forms.get(f["_id"])
        if f["evidence_id"] and not old:
            raise FactError(f"{f['_at']}: a new fact leaves evidence_id blank")
        if not old:
            old = dict(form="0", claim_type="activity" if f["field"] == "certifications" else "scope", address_role="", archived_by=f["batch"])
        claim, note = spell(int(old["form"]), f)
        evidence.append(dict(evidence_id=f["_id"], record_table=table_of(f["record_id"]), record_id=f["record_id"], claim_type=old["claim_type"],
                             claim_detail=claim, source_class=f["source_class"], source_ref=f["source_ref"], observed_date=f["observed_on"],
                             tier_effect=f"supports_{f['tier']}", created_by=f["batch"], notes=note, address_role=old["address_role"], _at=f["_at"]))
        if f["archive_ref"]:
            archive.append(dict(evidence_id=f["_id"], archive_ref=f["archive_ref"], captured_at=f["captured_on"], created_by=old["archived_by"], _at=f["_at"]))
    return evidence, archive


def values(files):
    """{(record, field, value): [facts]} of the values that records hold."""
    out = defaultdict(list)
    for f in load(files):
        if f["in_record"] == "yes":
            out[f["record_id"], f["field"], f["value"]].append(f)
    return out


# ---------------------------------------------------------------- the working tree

def read_table(path):
    with open(path, newline="", encoding="utf-8") as fh:
        reader = csv.reader(fh, strict=True)
        header = next(reader)
        rows = list(reader)
    if bad := [i for i, r in enumerate(rows) if len(r) != len(header)]:
        raise FactError(f"{path.name}: row {bad[0] + 2} does not match its header")
    return header, rows


def write_table(path, header, rows):
    buf = io.StringIO()
    csv.writer(buf, lineterminator="\n").writerows([header, *rows])
    if path.exists() and path.read_bytes() == buf.getvalue().encode():
        return
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_bytes(buf.getvalue().encode())
    os.replace(tmp, path)


def shards(root):
    for table, key in TABLES.items():
        for path in sorted((Path(root) / "data").glob(f"{table}_*.csv")):
            if not path.name.endswith("_all.csv"):
                yield table, path, *read_table(path)


def fields_of(table):
    return [f for f in LABELS if table == "organizations" or f != "certifications"]


def is_filled(root=ROOT):
    states = {field in header for table, _, header, _ in shards(root) for field in fields_of(table)}
    if len(states) != 1:
        raise FactError("some tables in data/ are filled and some are not: check out data/ again")
    return states.pop()


def fill(root=ROOT):
    files = texts(root)
    if not files:
        return "no facts files: data/ is as it was"
    strip(root)  # an earlier fill: the facts may have changed since
    data, held, tables = Path(root) / "data", defaultdict(set), []
    evidence, archive = as_evidence(files)
    for record_id, field, value in values(files):
        held[record_id, field].add(value)
    place = {}
    for table, path, header, rows in shards(root):
        for field in fields_of(table):
            at = next(header.index(c) for c in NEXT_COLUMN[field] if c in header)
            header.insert(at, field)
            for r in rows:
                r.insert(at, ";".join(sorted(held.pop((r[0], field), ()))))
        place |= {r[0]: data / f"evidence_{path.name}" for r in rows}
        tables.append((path, header, rows))
    if held:
        raise FactError(f"facts name {len({k[0] for k in held})} records or fields that data/ does not have, such as {min(held)}")
    more = defaultdict(list)
    for e in evidence:
        if e["record_id"] not in place:
            raise FactError(f"{e['_at']}: data/ has no {e['record_id']}")
        more[place[e["record_id"]]].append([e[c] for c in EVIDENCE])
    more[data / "archive_links.csv"] = [[a[c] for c in ARCHIVE] for a in archive]
    for path, new in more.items():
        header, rows = read_table(path) if path.exists() else (EVIDENCE, [])
        tables.append((path, header, rows + new))
    saved = Path(root) / AS_FILLED
    saved.parent.mkdir(exist_ok=True)
    saved.write_text(json.dumps(files))
    for table in tables:
        write_table(*table)
    import value_basis  # after the evidence: the table is made from it
    if code := value_basis.main(["--tree", str(root)]):
        raise FactError(f"value_basis.py stopped with {code}")
    return f"{len(evidence)} evidence rows and {len(archive)} archive rows written from the facts"


def strip(root=ROOT):
    files, saved = texts(root), Path(root) / AS_FILLED
    if not files or not is_filled(root):
        return "data/ holds no copy of a fact"
    if saved.exists():
        files = json.loads(saved.read_text())
    held, data = defaultdict(set), Path(root) / "data"
    for record_id, field, value in values(files):
        held[record_id, field].add(value)
    evidence, archive = as_evidence(files)
    made = {e["evidence_id"]: [e[c] for c in EVIDENCE] for e in evidence}
    pages = {a["evidence_id"]: [a[c] for c in ARCHIVE] for a in archive}
    tables, bad, found = [], [], []
    for table, path, header, rows in shards(root):
        for field in fields_of(table):
            at = header.index(field)
            header.pop(at)
            for r in rows:
                if (cell := {v for v in r.pop(at).split(";") if v}) != held[r[0], field]:
                    bad.append(f"{r[0]} {field}: {', '.join(sorted(cell ^ held[r[0], field]))}")
        tables.append((path, header, rows))
    for path in [*sorted(data.glob("evidence_*.csv")), data / "archive_links.csv"]:
        header, rows = read_table(path)
        copies = [r for r in rows if r[0] in made]
        found += [r[0] for r in copies]
        bad += [f"{path.name} {r[0]}" for r in copies if r != (pages if path.name == "archive_links.csv" else made).get(r[0])]
        tables.append((path, header, [r for r in rows if r[0] not in made]))
    found, want = Counter(found), Counter([*made, *pages])
    bad += [f"{i} is gone or doubled" for i in (found - want) | (want - found)]
    if bad:
        raise FactError(f"{len(bad)} copies in data/ differ from the facts. Change data/facts/, not the copy. " + " | ".join(bad[:10]))
    for path, header, rows in tables:
        if path.name.startswith("evidence_") and not rows:
            path.unlink()  # the shard held nothing but facts
        else:
            write_table(path, header, rows)
    for path in (data / "value_basis.csv", saved):
        path.unlink(missing_ok=True)
    return f"{len(made)} evidence rows are in the facts only"


@contextmanager
def state(root, filled):
    """data/ filled from the facts, or stripped, for as long as the block runs, and then as it was."""
    was = is_filled(root)
    held = {p: (p.read_bytes(), p.stat().st_mtime_ns) for p in (Path(root) / "data").glob("*.csv")}
    (fill if filled else strip)(root)
    try:
        yield
    finally:
        if was != filled:
            (fill if was else strip)(root)
        for p, (content, at) in held.items():  # a build tells a new table by its time
            if p.exists() and p.read_bytes() == content:
                os.utime(p, ns=(at, at))


def require_filled(data):
    """For a script that reads the four columns: stop when a table in this data/ is without them. Read as blank, they would pass for unknown."""
    if (Path(data) / "facts").is_dir():
        for table in TABLES:
            for path in Path(data).glob(f"{table}_*.csv"):
                with open(path, newline="", encoding="utf-8") as fh:
                    if "materials" not in next(csv.reader(fh)):
                        sys.exit(f"{path.name} is without the facts. Run this first: python3 scripts/facts.py fill")


def database(root=ROOT):
    """The facts in SQLite under facts.sql, which refuses a bad row."""
    con = sqlite3.connect(":memory:")
    con.execute("PRAGMA foreign_keys = ON")
    con.executescript((Path(__file__).parent / "facts.sql").read_text())
    con.executemany("INSERT INTO record VALUES (?)", [(r[0],) for _, _, _, rows in shards(root) for r in rows])
    con.executemany("INSERT INTO term VALUES (?, ?)", terms(root))
    for f in load(texts(root)):
        try:
            con.execute(f"INSERT INTO fact ({','.join(COLS)}) VALUES ({','.join('?' * len(COLS))})", [f[c] for c in COLS])
        except sqlite3.IntegrityError as e:
            raise FactError(f"{f['_at']}: {f['record_id']} {f['field']} {f['value']}: {e}") from None
    con.commit()
    return con


def terms(root=ROOT):
    vocab = json.loads((Path(root) / "docs/schema/vocab.json").read_text())["vocabularies"]
    return {(f, v) for f, lists in VOCAB.items() for name in lists for v in vocab[name]["values"]}


def check(root=ROOT):
    files = texts(root)
    if not files:
        return "no facts files yet"
    if is_filled(root):
        raise FactError("data/ is filled: run `python3 scripts/facts.py strip` before you commit")
    evidence, _ = as_evidence(files)
    count = database(root).execute("SELECT count(*) FROM fact").fetchone()[0]
    new_forms = tuple(f"{label}: " for label in LABELS.values())
    kept = set()
    for path in sorted((Path(root) / "data").glob("evidence_*.csv")):
        for r in parse(path.name, path.read_bytes().decode("utf-8"), EVIDENCE):
            if r["claim_detail"].startswith(new_forms):
                raise FactError(f"{r['_at']}: {r['evidence_id']} states a fact: it belongs in data/facts/")
            kept.add(r["evidence_id"])
    if twice := kept & {e["evidence_id"] for e in evidence}:
        raise FactError(f"{min(twice)} stands in data/ and in the facts")
    if lost := [f for f in load(files) if f["basis"] == "mentioned" and f["evidence_id"] not in kept]:
        raise FactError(f"{lost[0]['_at']}: evidence row {lost[0]['evidence_id']} is gone")
    return f"{count} facts, {len(evidence)} of them with a source of their own"


def show(record_id, root=ROOT):
    lines = [f"{f['field']}: {f['value']} | {f['basis']} | in record: {f['in_record']} | {f['source_ref']} | {f['quote']}"
             for f in load(texts(root)) if f["record_id"] == record_id]
    return "\n".join(sorted(lines)) or f"no facts for {record_id}"


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("command", choices=("fill", "strip", "check", "show"))
    ap.add_argument("record_id", nargs="?")
    ap.add_argument("--tree", type=Path, default=ROOT, help="the folder that holds data/")
    a = ap.parse_args(argv)
    if (a.command == "show") != bool(a.record_id):
        ap.error("show takes one record id, and no other command does")
    commands = {"fill": fill, "strip": strip, "check": check}
    try:
        print(show(a.record_id, a.tree) if a.command == "show" else commands[a.command](a.tree))
    except (FactError, UnicodeDecodeError, subprocess.CalledProcessError) as e:
        print(f"facts: {e}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
