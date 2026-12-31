#!/usr/bin/env python3
"""The one move of processes, materials, markets and certificates out of the old tables into data/facts/: python3 scripts/facts_move.py, in a clean checkout.

An evidence row that states one value, and that facts.spell writes back letter for letter, becomes a fact. Every other evidence row stays.
A value that such a row names is `mentioned`; a value that nothing names is `unproven`. The merge check makes the move again from the base and
compares every file under data/ byte for byte. Delete this file, and the two calls of problems(), when the move is on main.
"""
import re, subprocess, sys
from collections import Counter, defaultdict
from pathlib import Path

import facts
from facts import ARCHIVE, COLS, EVIDENCE, FORM_COLS, FORMS, LABELS, FactError


def moved(old):
    """{name: bytes} of data/ after the move, from the same before it."""
    new, held, rows, others, out, forms = dict(old), set(), {}, defaultdict(list), [], []
    if any(name.startswith("facts/") for name in old):
        raise FactError("data/facts/ exists already")
    header, lines = facts.rows_of("archive_links.csv", old["archive_links.csv"])
    pages = {r[0]: dict(zip(header, r)) for r in lines}
    if header != ARCHIVE or len(pages) != len(lines):
        raise FactError("archive_links.csv holds an evidence_id twice, or another header")
    for name, content in old.items():
        table = name.split("_")[0]
        if not name.endswith(".csv") or table not in (*facts.TABLES, "evidence"):
            continue
        header, lines = facts.rows_of(name, content)
        if table in facts.TABLES:
            columns = {header.index(field): field for field in facts.fields_of(table)}
            held |= {(r[0], field, v.strip()) for r in lines for at, field in columns.items() for v in r[at].split(";") if v.strip()}
            cut = [[c for at, c in enumerate(r) if at not in columns] for r in (header, *lines)]
            new[name] = facts.table_bytes(cut[0], cut[1:])
            continue
        if header != EVIDENCE:
            raise FactError(f"{name}: another header")
        kept = []
        for r in lines:
            e = dict(zip(EVIDENCE, r))
            if e["evidence_id"] in rows:
                raise FactError(f"{name}: {e['evidence_id']} stands twice")
            rows[e["evidence_id"]] = e
            if not (got := read_fact(e)):
                kept.append(r)
                others[e["record_id"]].append(e)
                continue
            form, f = got
            page = pages.get(e["evidence_id"], dict.fromkeys(ARCHIVE, ""))
            forms.append([e["evidence_id"], str(form), e["claim_type"], e["address_role"], page["created_by"]])
            out.append(f | dict(basis="quoted" if f["quote"] else "listed", source_class=e["source_class"], source_ref=e["source_ref"], archive_ref=page["archive_ref"],
                                captured_on=page["captured_at"], observed_on=e["observed_date"], tier=e["tier_effect"].removeprefix("supports_"),
                                evidence_id=e["evidence_id"], batch=e["created_by"]))
        new[name] = facts.table_bytes(header, kept)
    for f in out:
        f["in_record"] = "yes" if (f["record_id"], f["field"], f["value"]) in held else "no"
    for rid, field, value in sorted(held - {(f["record_id"], f["field"], f["value"]) for f in out}):
        f = dict.fromkeys(COLS, "") | dict(record_id=rid, field=field, value=value, in_record="yes", batch="before-facts")
        named = [e["evidence_id"] for e in others[rid] if facts.mentions(e, f)]
        out += [f | dict(basis="mentioned" if i else "unproven", evidence_id=i) for i in named or [""]]
    files = defaultdict(list)
    for f in sorted(out, key=lambda f: (f["record_id"], f["field"], f["value"], f["evidence_id"])):  # a file for each batch of late December, and one for all before
        batch = re.search(r" (company-(?:materials|processes|markets|certifications)-.*)", f["batch"])
        files[batch[1] if batch else "before-2026-12-29"].append([f[c] for c in COLS])
    gone = {r[0] for r in forms}
    made = {f"facts/{name}.csv": facts.table_bytes(COLS, fs) for name, fs in files.items()} | {facts.FORMS_FILE.removeprefix("data/"): facts.table_bytes(FORM_COLS, sorted(forms))}
    evidence, archive = facts.as_evidence({f"data/{name}": content.decode() for name, content in made.items()})
    if {e["evidence_id"]: {c: e[c] for c in EVIDENCE} for e in evidence} != {i: rows[i] for i in gone} or \
            {a["evidence_id"]: {c: a[c] for c in ARCHIVE} for a in archive} != {i: pages[i] for i in gone & pages.keys()}:
        raise FactError("the facts do not write back the rows they were made from")
    new["archive_links.csv"] = facts.table_bytes(ARCHIVE, [[p[c] for c in ARCHIVE] for i, p in pages.items() if i not in gone])
    new.pop("value_basis.csv", None)  # fill makes it
    return new | made


def patterns():
    """facts.spell, read backwards: (form, table, field, [the claim, the note])."""
    slot = {"v": r"(?P<v>[a-z0-9_]+)", "q": r"(?P<q>.+?)", "n": r"(?P<n>.*)"}
    for form, parts in enumerate(FORMS):
        for table in facts.TABLES:
            for field in LABELS:
                marks = dict(table=table, field=field, label=LABELS[field], grain="site" if table == "sites" else "org", v="\0v", q="\0q", n="\0n")
                yield form, table, field, [re.compile(re.sub(r"\\?\0([vqn])", lambda m: slot[m[1]], re.escape(p.format(**marks))), re.S) for p in parts]


PATTERNS = list(patterns())


def read_fact(e):
    """(form, the fact's own words) of an evidence row, or None when no form writes it back exactly."""
    for form, table, field, (claim, note) in PATTERNS:
        if table == e["record_table"] == facts.table_of(e["record_id"]) and (c := claim.fullmatch(e["claim_detail"])) and (n := note.fullmatch(e["notes"])):
            got = {"q": "", **c.groupdict(), **n.groupdict()}
            f = dict(record_id=e["record_id"], field=field, value=got["v"], quote=got["q"], note=got["n"])
            if facts.spell(form, f) == (e["claim_detail"], e["notes"]):
                return form, f
    return None


def tree(root, ref=None):
    """{name: bytes} of every file under data/, in a folder or at a git commit."""
    if ref is None:
        top = Path(root) / "data"
        paths = [p for p in sorted(top.rglob("*")) if (p.is_symlink() or not p.is_dir()) and p.name != ".DS_Store"]
        if bad := [p for p in paths if p.is_symlink()]:
            raise FactError(f"{bad[0]} is a link")
        return {p.relative_to(top).as_posix(): p.read_bytes() for p in paths}
    git = lambda *a, **k: subprocess.run(["git", "-C", str(root), *a], capture_output=True, check=True, **k).stdout
    listed = [e.split("\t", 1) for e in git("ls-tree", "-r", "-z", ref, "--", "data").decode().split("\0") if e]
    if bad := [path for meta, path in listed if meta.split()[0] != "100644"]:
        raise FactError(f"{bad[0]} is not a plain file")
    blobs, at, out = git("cat-file", "--batch", input="".join(meta.split()[2] + "\n" for meta, _ in listed).encode()), 0, {}
    for _, path in listed:
        end = blobs.index(b"\n", at)
        size = int(blobs[at:end].split()[2])
        out[path.removeprefix("data/")] = blobs[end + 1:end + 1 + size]
        at = end + size + 2
    return out


def problems(root, base, head_root, head):
    """Each line under data/ in which the change differs from the move made again from the base. The move travels alone: nothing else in data/ may change with it."""
    want, got, out = moved(tree(root, base)), tree(head_root, head), []
    for name in sorted(want.keys() | got.keys()):
        if name not in want or name not in got:
            out.append(f"data/{name}: " + ("the move does not make this file" if name in got else "is missing"))
        if (a := want.get(name, b"")) != (b := got.get(name, b"")):
            a, b = Counter(a.split(b"\n")), Counter(b.split(b"\n"))
            lines = [(why, line) for diff, why in ((b - a, "the move does not make"), (a - b, "is missing")) for line in diff.elements() if line]
            out += [f"data/{name}: {why}: {line.decode('utf-8', 'replace')[:120]}" for why, line in lines] or [f"data/{name}: the order of the lines or their ends differ"]
    return out


if __name__ == "__main__":
    if subprocess.run(["git", "-C", str(facts.ROOT), "status", "--porcelain", "--", "data"], capture_output=True, check=True).stdout:
        sys.exit("data/ is not as committed")
    before = tree(facts.ROOT)
    after = moved(before)
    for path in before.keys() - after.keys():
        (facts.ROOT / "data" / path).unlink()
    for path, content in after.items():
        if before.get(path) != content:
            (facts.ROOT / "data" / path).parent.mkdir(parents=True, exist_ok=True)
            (facts.ROOT / "data" / path).write_bytes(content)
    print(facts.check())
