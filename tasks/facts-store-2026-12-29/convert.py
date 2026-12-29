#!/usr/bin/env python3
"""Run once: move processes, materials, markets and certificates out of data/ into data/facts/.

python3 tasks/facts-store-2026-12-29/convert.py TREE    TREE is a clean checkout; its data/ is rewritten in place

An evidence row that states one value, and that facts.spell writes back letter for letter, becomes a fact. Every other
evidence row stays in data/. A value such a row names is `mentioned`; a value that nothing names is `unproven`.
"""
import re, sys
from collections import Counter, defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))
import facts  # noqa: E402

OTHER = "other_specified_in_notes"
SLOT = {"v": r"(?P<v>[a-z0-9_]+)", "q": r"(?P<q>.+?)", "n": r"(?P<n>.*)"}


def patterns():
    for form, parts in enumerate(facts.FORMS):
        for table in facts.TABLES:
            for field in facts.LABELS:
                marks = dict(table=table, field=field, label=facts.LABELS[field], grain="site" if table == "sites" else "org", v="\0v", q="\0q", n="\0n")
                yield form, table, [re.compile(re.sub(r"\\?\0([vqn])", lambda m: SLOT[m[1]], re.escape(p.format(**marks))), re.S) for p in parts], field


PATTERNS = list(patterns())


def read_fact(e):
    """(form, the fact's own words) when the row can be written back exactly, else None."""
    for form, table, (claim, note), field in PATTERNS:
        if table == e["record_table"] and (c := claim.fullmatch(e["claim_detail"])) and (n := note.fullmatch(e["notes"])):
            got = {"q": "", **c.groupdict(), **n.groupdict()}
            f = dict(record_id=e["record_id"], field=field, value=got["v"], quote=got["q"], note=got["n"])
            if facts.table_of(e["record_id"]) == table and facts.spell(form, f) == (e["claim_detail"], e["notes"]):
                return form, f
    return None


def main(root):
    root = Path(root).resolve()
    data = root / "data"
    if facts.texts(root):
        sys.exit("data/facts/ exists already")
    listed, cells, tables = set(facts.terms(root)), {}, []
    for table, path, header, rows in facts.shards(root):
        columns = {field: header.index(field) for field in facts.fields_of(table)}
        for r in rows:
            for field, at in columns.items():
                values = [v.strip() for v in r[at].split(";") if v.strip()]
                if loose := [v for v in values if (field, v) not in listed]:  # SCHEMA 3: words that are not a term stay as written, in the note
                    values = [v for v in values if v not in loose] + [OTHER]
                    notes = header.index("notes")
                    r[notes] = f"{r[notes]} {facts.LABELS[field]} as written: {'; '.join(loose)}.".strip()
                    print(f"{r[0]}: not terms, kept in the note: {loose}")
                cells[r[0], field] = values
        for at in sorted(columns.values(), reverse=True):
            for r in (header, *rows):
                r.pop(at)
        tables.append((path, header, rows))
    archive = {a["evidence_id"]: a for a in facts.parse("archive_links.csv", (data / "archive_links.csv").read_bytes().decode(), facts.ARCHIVE)}
    out, forms, others = [], [], defaultdict(list)
    for path in sorted(data.glob("evidence_*.csv")):
        kept = []
        for e in facts.parse(path.name, path.read_bytes().decode(), facts.EVIDENCE):
            got = read_fact(e)
            if not got:
                kept.append([e[c] for c in facts.EVIDENCE])
                others[e["record_id"]].append(e)
                continue
            form, f = got
            a = archive.pop(e["evidence_id"], dict.fromkeys(facts.ARCHIVE, ""))
            out.append(f | dict(basis="quoted" if f["quote"] else "listed", source_class=e["source_class"], source_ref=e["source_ref"],
                                archive_ref=a["archive_ref"], captured_on=a["captured_at"], observed_on=e["observed_date"],
                                tier=e["tier_effect"].removeprefix("supports_"), evidence_id=e["evidence_id"], batch=e["created_by"],
                                in_record="yes" if f["value"] in cells.get((f["record_id"], f["field"]), ()) else "no"))
            forms.append([e["evidence_id"], str(form), e["claim_type"], e["address_role"], a["created_by"]])
        tables.append((path, list(facts.EVIDENCE), kept))
    proven = {(f["record_id"], f["field"], f["value"]) for f in out}
    for (rid, field), values in cells.items():
        for v in sorted(set(values)):
            if (rid, field, v) in proven:
                continue
            names = [e["evidence_id"] for e in others[rid] if re.search(rf"(?<![a-z0-9_]){re.escape(v)}(?![a-z0-9_])", e["claim_detail"])]
            for eid in names or [""]:
                out.append(dict.fromkeys(facts.COLS, "") | dict(record_id=rid, field=field, value=v, basis="mentioned" if eid else "unproven",
                                                                evidence_id=eid, in_record="yes", batch="before-facts"))
    tables.append((data / "archive_links.csv", facts.ARCHIVE, [[a[c] for c in facts.ARCHIVE] for a in archive.values()]))
    files = defaultdict(list)
    for f in out:  # one file for each of the late December batches, one for everything older
        new = re.search(r" (company-(?:materials|processes|markets|certifications)-.*)", f["batch"])
        files[new[1] if new else "before-2026-12-29"].append(f)
    for name, fs in files.items():
        fs.sort(key=lambda f: (f["record_id"], f["field"], f["value"], f["evidence_id"]))
        tables.append((data / "facts" / f"{name}.csv", facts.COLS, [[f[c] for c in facts.COLS] for f in fs]))
    tables.append((root / facts.FORMS_FILE, facts.FORM_COLS, sorted(forms)))
    (data / "facts/legacy").mkdir(parents=True)
    for table in tables:
        facts.write_table(*table)
    (data / "value_basis.csv").unlink()  # fill makes it
    print(f"{len(out)} facts in {len(files)} files: {dict(Counter(f['basis'] for f in out))}")


if __name__ == "__main__":
    main(*sys.argv[1:])
