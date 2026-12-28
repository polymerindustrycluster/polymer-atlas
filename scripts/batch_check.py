#!/usr/bin/env python3
"""The parts that every data batch's check.py needs, so that a batch writes only what is its own.

    sys.path.insert(0, str(ROOT / "scripts"))
    import batch_check as C

    a = C.arguments(__doc__)                                  # --base REF --store DIR
    with C.commits(a.base, frozen=("tasks/an-earlier-batch/",)) as (base, head, built, scratch):
        listed = (HERE / "INPUTS.sha256").read_text()
        proofs = C.inputs(listed, NAMES, a.store)             # {path: bytes}: the builder and the check use these bytes and open nothing again
        rows = builder.packet(proofs, base)
        facts(base, head)                                     # the batch's own: the right answer stated again, read from the finished tables
        C.rebuilt(head, built, lambda: builder.apply(built, rows))
        P = C.Planted()
        P.inputs(listed, NAMES, a.store)
        P.refuse("not the name stated", lambda: C.damaged(head, "organizations_OH.csv", change, lambda: facts(base, head)))
    print(f"PASS ...; {P.done()} planted errors refused")

Every function stops the run on what it could not read whole. scripts/test_batch_check.py plants the faults that reviewers found in the batches of December 2026.
"""
import argparse, csv, hashlib, io, re, subprocess, sys, tempfile
from contextlib import contextmanager
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def require(ok, why):
    if not ok:
        sys.exit("FAIL " + why)


def arguments(doc):
    ap = argparse.ArgumentParser(description=doc, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--base", required=True, help="the commit on main before the batch")
    ap.add_argument("--store", type=Path, required=True, help="the atlas store, which holds the files in INPUTS.sha256")
    return ap.parse_args()


def git(*args, root=ROOT, **kw):
    return subprocess.run(["git", *args], cwd=root, check=True, capture_output=True, **kw).stdout


def tree(ref, folder, root=ROOT):
    """data/ of a commit, each file read by its own object id, so no export rule can leave one out."""
    folder = Path(folder)
    listed = [e.split("\t") for e in git("ls-tree", "-r", "-z", ref, "data/", root=root).decode().split("\0") if e]
    raw, at = git("cat-file", "--batch", input="".join(meta.split()[2] + "\n" for meta, _ in listed).encode(), root=root), 0
    for meta, path in listed:
        end = raw.index(b"\n", at)
        oid, kind, size = raw[at:end].decode().split()
        body, at = raw[end + 1:end + 1 + int(size)], end + 2 + int(size)
        require((oid, kind) == (meta.split()[2], "blob"), path + ": not read whole")
        (folder / path).parent.mkdir(parents=True, exist_ok=True)
        (folder / path).write_bytes(body)
    require(at == len(raw) and len(files(folder / "data")) == len(listed) > 0, ref + ": data/ was not read whole")
    return folder / "data"


@contextmanager
def commits(base, frozen=(), changes=(), root=ROOT):
    """data/ at the base, at HEAD, and at the base again to build on, and an empty folder. scripts/ and the frozen paths must be the base's, but for the exact files in changes."""
    require(not git("status", "--porcelain", root=root), "the working tree is not clean, and this check reads HEAD")
    differs = [p for p in git("diff", "--name-only", "--no-renames", "-z", base + "...HEAD", root=root).decode().split("\0") if p.startswith(("scripts/", *frozen))]
    require(sorted(differs) == sorted(changes), f"scripts/ or an earlier batch differs from the base: {differs}")
    with tempfile.TemporaryDirectory() as t:
        t = Path(t)
        (t / "scratch").mkdir()
        yield tree(base, t / "base", root), tree("HEAD", t / "head", root), tree(base, t / "built", root), t / "scratch"


def files(data):
    return {str(p.relative_to(data)): p.read_bytes() for p in data.rglob("*") if p.is_file()}


def inputs(text, names, store):
    """{path: bytes} for the files in INPUTS.sha256, which must name exactly these paths, once each and in this order. Each is read once and held to its checksum."""
    want = "".join(f"([0-9a-f]{{64}})  {re.escape(n)}\n" for n in names)
    found = re.fullmatch(want, text) if names else None
    require(found, "INPUTS.sha256 does not name each file once")
    held = {n: (Path(store) / n).read_bytes() for n in names}
    for digest, (name, raw) in zip(found.groups(), held.items()):
        require(hashlib.sha256(raw).hexdigest() == digest, name + ": not the file that was read")
    return held


def rows(path, text=None):
    """A table's rows. A doubled column, a spare cell or a short row stops the run."""
    text = Path(path).read_bytes().decode("utf-8") if text is None else text
    try:
        header, *body = csv.reader(io.StringIO(text, newline=""), strict=True)
    except (ValueError, csv.Error) as e:
        sys.exit(f"FAIL {Path(path).name}: not read whole: {e}")
    require(len(set(header)) == len(header) and all(len(r) == len(header) for r in body), f"{Path(path).name}: a column is named twice, or a row has too many or too few cells")
    return [dict(zip(header, r)) for r in body]


def write(path, header, body):
    with open(path, "w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, header, lineterminator="\n")
        w.writeheader()
        w.writerows(body)


def records(data, stem):
    """{id: (shard's name, row)} for organizations or sites, in file order."""
    key = {"organizations": "org_id", "sites": "site_id"}[stem]
    listed = [(r[key], (p.name, r)) for p in sorted(data.glob(stem + "_*.csv")) for r in rows(p)]
    require(listed and len(dict(listed)) == len(listed), stem + ": no record, or an id stands twice")
    return dict(listed)


def untouched(base, head, touched):
    """Every file in data/ but the touched ones is the base's."""
    was, now = files(base), files(head)
    other = sorted(n for n in was.keys() | now.keys() if was.get(n) != now.get(n) and n not in touched)
    require(not other, f"a table changed that the batch does not touch: {other}")


def changed(base, head, stem):
    """{id: (row before, row after, the columns that differ)}. No record may be added, lost, moved to another shard or put in another place."""
    was, now = records(base, stem), records(head, stem)
    require([(i, p) for i, (p, _) in was.items()] == [(i, p) for i, (p, _) in now.items()], stem + ": a record was added, lost or moved")
    return {i: (was[i][1], r, {k for k in r.keys() | was[i][1].keys() if r.get(k) != was[i][1].get(k)}) for i, (_, r) in now.items() if r != was[i][1]}


def added(base, head, name):
    """The rows a table gained. Every row it had must still be there, in the same order."""
    old, new = rows(base / name), rows(head / name)
    left = iter(old)
    want, extra = next(left, None), []
    for r in new:
        if r == want:
            want = next(left, None)
        else:
            extra.append(r)
    require(want is None, name + ": a row that was there changed or went")
    return extra


def rebuilt(head, built, apply):
    """apply() turns the base's tables into HEAD's, byte for byte, and a second run changes nothing. A builder may stop a second run instead."""
    want = files(head)
    for n, why in enumerate(("data/ differs from the rebuild", "a second run changes something")):
        try:
            apply()
        except SystemExit as e:
            require(e.code not in (None, 0), "the builder stopped without a reason")
            if n == 0:
                raise
        got = files(built)
        require(got == want, f"{why}: {sorted(p for p in want.keys() | got.keys() if want.get(p) != got.get(p))}")


def damaged(data, name, change, judge):
    """Judge the finished tables with one table changed, then put it back. change(row) gives the new row, or None to drop it, and it must change something."""
    path = data / name
    keep, body = path.read_bytes(), rows(path)
    after = [r for r in (change(dict(r)) for r in body) if r]
    if after == body:
        raise AssertionError(f"{name}: the planted error changed nothing")
    write(path, list(body[0]), after)
    try:
        judge()
    finally:
        path.write_bytes(keep)


def put(key, value, **new):
    """A change for damaged(): new cells on the one row where key is value."""
    return lambda r: r | new if r[key] == value else r


def drop(key, value):
    """A change for damaged(): the row where key is value goes."""
    return lambda r: None if r[key] == value else r


class Planted:
    """Counts the planted errors that were refused for the reason given. One that passes, or is refused for another reason, stops the run."""

    def __init__(self):
        self.count = 0

    def refuse(self, why, act):
        try:
            act()
        except SystemExit as e:
            require(why in str(e), f"planted error {why!r} was refused for another reason: {e}")
            self.count += 1
        else:
            sys.exit(f"FAIL planted error passed: {why}")

    def inputs(self, text, names, store):
        """A list with a line twice, a line short, a second path on a line, or a wrong checksum."""
        first = text.split("\n", 1)[0] + "\n"
        for bad in (text + first, text.replace(first, "", 1), "", text.replace("  ", "  elsewhere/", 1), text.replace("  ", " elsewhere  ", 1), text.replace("\n", " elsewhere\n", 1), text.rstrip("\n")):
            self.refuse("does not name each file once", lambda: inputs(bad, names, store))
        for n, line in enumerate(text.splitlines(keepends=True)):
            self.refuse(names[n] + ": not the file that was read", lambda: inputs(text.replace(line, "0" * 64 + line[64:], 1), names, store))

    def done(self):
        require(self.count, "no error was planted")
        return self.count
