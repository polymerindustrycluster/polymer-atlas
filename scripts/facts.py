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
AS_FILLED = "facts-as-filled.json"  # in data/, never committed: what fill wrote from, so strip can tell a hand edit from a fact added since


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
        top = root / "data/facts"
        found = [p for p in (top, *sorted(top.rglob("*"))) if p.is_symlink() or p.is_file()]
        if bad := [p for p in found if p.is_symlink()]:
            raise FactError(f"{bad[0].relative_to(root)} is a link")
        out = {p.relative_to(root).as_posix(): p.read_bytes().decode("utf-8") for p in found if p.name != ".DS_Store"}
    else:
        git = lambda *a: subprocess.run(["git", "-C", str(root), *a], capture_output=True, check=True).stdout.decode("utf-8")
        listed = [e.split("\t", 1) for e in git("ls-tree", "-r", "-z", ref, "--", "data/facts").split("\0") if e]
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
    for f in sorted(facts, key=lambda f: not f["evidence_id"]):  # a new fact is held to the old ones too, which have ids of their own
        f["_id"] = fact_id(f)
        made = fact_id(f | dict(evidence_id=""))
        if f["_id"] and (twin := seen.setdefault(f["_id"], f)) is not f:
            raise FactError(f"{f['_at']}: the same fact stands at {twin['_at']} ({f['_id']})")
        if made:
            seen.setdefault(made, f)
    return facts


def table_of(record_id):
    return "sites" if record_id.startswith("SITE-") else "organizations"


def spell(form, f):
    table = table_of(f["record_id"])
    slots = dict(table=table, field=f["field"], label=LABELS[f["field"]], grain="site" if table == "sites" else "org", v=f["value"], q=f["quote"], n=f["note"])
    return tuple(part.format(**slots) for part in FORMS[form])


def as_evidence(files):
    """(evidence rows, archive rows) that the facts stand for, in the form the other scripts read."""
    listed = parse(FORMS_FILE, files[FORMS_FILE], FORM_COLS) if FORMS_FILE in files else []
    forms = {r["evidence_id"]: r for r in listed}
    if len(forms) != len(listed) or "" in forms:
        raise FactError(f"{FORMS_FILE} names an evidence_id twice, or a row without one")
    evidence, archive = [], []
    for f in load(files):
        if not f["_id"]:
            continue
        if f["field"] not in LABELS:
            raise FactError(f"{f['_at']}: {f['field']!r} is not a field of the facts")
        old = forms.get(f["evidence_id"])
        if f["evidence_id"] and not old:
            raise FactError(f"{f['_at']}: a new fact leaves evidence_id blank")
        if not old:
            old = dict(form="0", claim_type="activity" if f["field"] == "certifications" else "scope", address_role="", archived_by=f["batch"])
        claim, note = spell(int(old["form"]), f)
        form = " ".join(FORMS[int(old["form"])])
        if f["quote"] and "{q}" not in form or 'Quote: "{q}" |' in form and '" | ' in f["quote"] or not f["quote"] and re.match(r'Quote: ".+?" \| ', note):
            raise FactError(f"{f['_at']}: {f['evidence_id']} is written without its quote, or the quote runs into the note: give the quoted source as a new fact")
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


def move_problems(files, root, base):
    """What the one-time move into data/facts/ changed: the facts must stand for exactly the values, evidence rows and archive rows of the commit before it."""
    git = lambda *a: subprocess.run(["git", "-C", str(root), *a], capture_output=True, check=True).stdout.decode("utf-8")
    held, rows, pages = set(), {}, {}
    for name in git("ls-tree", "--name-only", f"{base}:data").splitlines():
        kind = next((t for t in (*TABLES, "evidence", "archive_links") if name.endswith(".csv") and name.startswith((t + "_", t + "."))), None)
        if kind:
            header, *lines = csv.reader(io.StringIO(git("show", f"{base}:data/{name}"), newline=""), strict=True)
            if kind in TABLES:
                held |= {(r[0], c, v.strip()) for r in lines for c, cell in zip(header, r) if c in LABELS for v in cell.split(";") if v.strip()}
            else:
                (rows if kind == "evidence" else pages).update((r[0], dict(zip(header, r))) for r in lines)
    want = Counter(tuple(f[c] for c in COLS) for f in made_from(held, rows, pages))
    got = Counter(tuple(f[c] for c in COLS) for f in load(files))
    bad = [f"{' '.join(r[:4])} {r[11]}: {why}" for diff, why in ((got - want, "stands in the facts, and the move does not make it"), (want - got, "is missing from the facts")) for r in sorted(diff)]
    evidence, archive = as_evidence(files)  # and written back they read as before: this also holds what only the forms file says
    archive = {a["evidence_id"]: a for a in archive}
    same = lambda a, b, cols: [a.get(c) for c in cols] == [b.get(c) for c in cols]
    return bad + [f"{e['_at']}: {i} is not the row that stood before the move" for e in evidence for i in [e["evidence_id"]]
                  if not same(e, rows.get(i, {}), EVIDENCE) or not same(archive.get(i, {}), pages.get(i, {}), ARCHIVE)]


def made_from(held, rows, pages):
    """The facts that the move makes of the old tables: the {(record, field, value)} that records held, {evidence_id: row} and {evidence_id: archive row}."""
    blank, out, left = dict.fromkeys(COLS, ""), [], defaultdict(list)
    for eid, e in rows.items():
        if not (got := read_fact(e)):
            left[e["record_id"]].append(e)
            continue
        f, page = got[1], pages.get(eid, {})
        out.append(blank | f | dict(basis="quoted" if f["quote"] else "listed", source_class=e["source_class"], source_ref=e["source_ref"],
                                    archive_ref=page.get("archive_ref", ""), captured_on=page.get("captured_at", ""), observed_on=e["observed_date"],
                                    tier=e["tier_effect"].removeprefix("supports_"), evidence_id=eid, batch=e["created_by"],
                                    in_record="yes" if (f["record_id"], f["field"], f["value"]) in held else "no"))
    for rid, field, value in sorted(held - {(f["record_id"], f["field"], f["value"]) for f in out}):
        f = blank | dict(record_id=rid, field=field, value=value, in_record="yes", batch="before-facts")
        named = [e["evidence_id"] for e in left[rid] if mentions(e, f)]
        out += [f | dict(basis="mentioned" if i else "unproven", evidence_id=i) for i in named or [""]]
    return out


def patterns():
    """spell, read backwards: (form, table, field, [the claim, the note])."""
    slot = {"v": r"(?P<v>[a-z0-9_]+)", "q": r"(?P<q>.+?)", "n": r"(?P<n>.*)"}
    for form, parts in enumerate(FORMS):
        for table in TABLES:
            for field in LABELS:
                marks = dict(table=table, field=field, label=LABELS[field], grain="site" if table == "sites" else "org", v="\0v", q="\0q", n="\0n")
                yield form, table, field, [re.compile(re.sub(r"\\?\0([vqn])", lambda m: slot[m[1]], re.escape(p.format(**marks))), re.S) for p in parts]


PATTERNS = list(patterns())


def read_fact(e):
    """(form, the fact's own words) of an evidence row that states one value and that spell writes back letter for letter, else None."""
    for form, table, field, (claim, note) in PATTERNS:
        if table == e["record_table"] == table_of(e["record_id"]) and (c := claim.fullmatch(e["claim_detail"])) and (n := note.fullmatch(e["notes"])):
            got = {"q": "", **c.groupdict(), **n.groupdict()}
            f = dict(record_id=e["record_id"], field=field, value=got["v"], quote=got["q"], note=got["n"])
            if spell(form, f) == (e["claim_detail"], e["notes"]):
                return form, f
    return None


# ---------------------------------------------------------------- the working tree

def read_table(path):
    content = path.read_bytes()
    header, *rows = csv.reader(io.StringIO(content.decode("utf-8"), newline=""), strict=True)
    if bad := [i for i, r in enumerate(rows) if len(r) != len(header)]:
        raise FactError(f"{path.name}: row {bad[0] + 2} does not match its header")
    if table_bytes(header, rows) != content:
        raise FactError(f"{path.name}: write it with csv.writer(lineterminator='\\n'), or fill and strip would change its bytes")
    return header, rows


def table_bytes(header, rows):
    buf = io.StringIO()
    csv.writer(buf, lineterminator="\n").writerows([header, *rows])
    return buf.getvalue().encode()


def write_table(path, header, rows):
    content = table_bytes(header, rows)
    if path.exists() and path.read_bytes() == content:
        return
    replace(path, content)


def replace(path, content):
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_bytes(content)
    os.replace(tmp, path)


def shards(root):
    for table, key in TABLES.items():
        for path in sorted((Path(root) / "data").glob(f"{table}_*.csv")):
            if not path.name.endswith("_all.csv"):
                header, rows = read_table(path)
                if header[0] != key or len(set(header)) != len(header):
                    raise FactError(f"{path.name}: the first column must be {key}, and no column may stand twice")
                yield table, path, header, rows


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
    database(root)  # facts.sql refuses a bad row before anything is written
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
        columns = ARCHIVE if path.name == "archive_links.csv" else EVIDENCE
        header, rows = read_table(path) if path.exists() else (columns, [])
        if header != columns:
            raise FactError(f"{path.name}: the header must be {','.join(columns)}")
        tables.append((path, header, rows + new))
    (data / AS_FILLED).write_text(json.dumps(dict(facts=files, made=[p.name for p in more if not p.exists()], last={p.name: new[-1][0] for p, new in more.items() if new})))
    for table in tables:
        write_table(*table)
    import value_basis  # after the evidence: the table is made from it
    if code := value_basis.main(["--tree", str(root)]):
        raise FactError(f"value_basis.py stopped with {code}")
    return f"{len(evidence)} evidence rows and {len(archive)} archive rows written from the facts"


def stripped(root):
    """{path: bytes} of the filled tables in data/ without what fill wrote, None for a file that fill made. Empty when fill wrote nothing."""
    files, saved, made_files = texts(root), Path(root) / "data" / AS_FILLED, []
    if not files or not is_filled(root):
        return {}
    if saved.exists():
        was = json.loads(saved.read_text())
        files, made_files = was["facts"], was["made"]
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
                if (cell := r.pop(at)) != (wrote := ";".join(sorted(held[r[0], field]))):
                    bad.append(f"{r[0]} {field}: {cell!r}, from the facts {wrote!r}")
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
    return {path: table_bytes(header, rows) if rows or path.name not in made_files else None for path, header, rows in tables}


def changes(root=ROOT):
    """The files under data/ that differ from the last commit. What fill wrote is no change. Nothing is written, so others can read data/ meanwhile."""
    git = lambda *a: subprocess.run(["git", "-C", str(root), *a], capture_output=True, check=True).stdout
    plain = {f"data/{path.name}": content for path, content in stripped(root).items()}
    listed = [e[3:] for e in git("status", "--porcelain", "--no-renames", "--untracked-files=all", "-z", "--", "data").decode().split("\0") if e]
    held = set(git("ls-tree", "-r", "--name-only", "-z", "HEAD", "--", "data").decode().split("\0"))
    return [p for p in listed if p not in plain or plain[p] != (git("show", f"HEAD:{p}") if p in held else None)]


def strip(root=ROOT):
    plain = stripped(root)
    if not plain:
        return "data/ holds no copy of a fact"
    for path, content in plain.items():
        if content is None:
            path.unlink()
        elif path.read_bytes() != content:
            replace(path, content)
    for name in ("value_basis.csv", AS_FILLED):
        (Path(root) / "data" / name).unlink(missing_ok=True)
    return "the facts are in data/facts/ only"


def is_current(data):
    """Whether this data/ holds what its facts say now. True where there are no facts."""
    data = Path(data)
    if not (data / "facts").is_dir():
        return True
    now, saved = {f"data/{p.relative_to(data).as_posix()}": p.read_bytes().decode() for p in (data / "facts").rglob("*.csv")}, data / AS_FILLED
    heads = [(table, next(csv.reader([p.read_bytes().split(b"\n", 1)[0].decode()]))) for table in TABLES for p in data.glob(f"{table}_*.csv")]
    if not saved.exists() or any(not {*fields_of(table)} <= {*head} for table, head in heads):
        return False
    was = json.loads(saved.read_text())
    return was["facts"] == now and all((data / name).exists() and f"\n{last},".encode() in (data / name).read_bytes() for name, last in was["last"].items())


def require_filled(data):
    """For a script that reads the four columns or the evidence: stop when this data/ is without the facts, or holds older ones. Read as they are, they would pass for unknown."""
    if not is_current(data):
        sys.exit(f"{data} is without the facts, or they changed since. Run this first: python3 scripts/facts.py fill")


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
    kept = {}
    for path in sorted((Path(root) / "data").glob("evidence_*.csv")):
        for r in parse(path.name, path.read_bytes().decode("utf-8"), EVIDENCE):
            if r["claim_detail"].startswith(new_forms) or r["evidence_id"].startswith("FCT-"):
                raise FactError(f"{r['_at']}: {r['evidence_id']} states a fact: it belongs in data/facts/")
            kept[r["evidence_id"]] = r
    if twice := kept.keys() & {e["evidence_id"] for e in evidence}:
        raise FactError(f"{min(twice)} stands in data/ and in the facts")
    for f in load(files):
        if f["basis"] == "mentioned" and not mentions(kept.get(f["evidence_id"], dict(record_id="", claim_detail="")), f):
            raise FactError(f"{f['_at']}: no evidence row {f['evidence_id']} names {f['value']} for {f['record_id']}")
    return f"{count} facts, {len(evidence)} of them with a source of their own"


def mentions(e, f):
    """Whether evidence row e is about the fact's record and names its value."""
    return e["record_id"] == f["record_id"] and bool(re.search(rf"(?<![a-z0-9_]){re.escape(f['value'])}(?![a-z0-9_])", e["claim_detail"]))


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
