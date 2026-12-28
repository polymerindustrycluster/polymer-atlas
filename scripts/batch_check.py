#!/usr/bin/env python3
"""The parts that every data batch's check.py needs, so that a batch writes only what is its own.

    sys.path.insert(0, str(ROOT / "scripts"))
    import batch_check as C

    a = C.arguments(__doc__)                                  # --base REF --store DIR
    with C.commits(a.base, frozen=("tasks/an-earlier-batch/",)) as (base, head, built, scratch):
        listed = (HERE / "INPUTS.sha256").read_bytes().decode()  # as the file has it, so another line ending is seen
        proofs = C.inputs(listed, NAMES, a.store)             # {path: bytes}: the builder and the check use these bytes and open nothing again
        rows = builder.packet(proofs, base)
        facts(base, head)                                     # the batch's own: the right answer stated again, read from the finished tables
        C.rebuilt(head, built, lambda: builder.apply(built, rows))
        P = C.Planted()
        P.inputs(listed, NAMES, a.store)
        P.refuse("not the name stated", lambda: C.damaged(head, "organizations_OH.csv", change, lambda: facts(base, head)))
    print(f"PASS ...; {P.done()} planted errors refused")

It reads data/ of both commits. The proofs and the side files in the batch's own folder (packet.csv) are for the batch to check.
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
    done = subprocess.run(["git", "--no-replace-objects", *args], cwd=root, check=True, capture_output=True, **kw)
    require(not done.stderr, "git did not read everything: " + done.stderr.decode(errors="replace").strip())  # it warns about a folder it cannot open, and succeeds
    return done.stdout


def tree(ref, folder, root=ROOT):
    """data/ of a commit, each file read by its own object id, so no export rule can leave one out. Only plain files."""
    folder = Path(folder)
    listed = [e.split("\t") for e in git("ls-tree", "-r", "-z", ref, "data/", root=root).decode().split("\0") if e]
    raw, at = git("cat-file", "--batch", input="".join(meta.split()[2] + "\n" for meta, _ in listed).encode(), root=root), 0
    for meta, path in listed:
        require(meta.split()[0] in ("100644", "100755"), path + ": not a plain file")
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
    """data/ at the base, at HEAD, and at the base again to build on, and an empty folder. scripts/ and the frozen paths must be the base's, but for the exact files in changes. Each name is resolved once, so a branch that moves meanwhile changes nothing."""
    base, head = (git("rev-parse", "--verify", ref + "^{commit}", root=root).decode().strip() for ref in (base, "HEAD"))
    require(not git("status", "--porcelain", "--untracked-files=all", root=root), "the working tree is not clean, and this check reads HEAD")
    require(all(e.startswith("H ") for e in git("ls-files", "-v", "-z", root=root).decode().split("\0") if e), "git was told to overlook a file, so the working tree may differ from HEAD")
    differs = [p for p in git("diff", "--name-only", "--no-renames", "-z", base, head, root=root).decode().split("\0") if p.startswith(("scripts/", *frozen))]
    require(sorted(differs) == sorted(changes), f"scripts/ or an earlier batch differs from the base: {differs}")
    with tempfile.TemporaryDirectory() as t:
        t = Path(t)
        (t / "scratch").mkdir()
        yield tree(base, t / "base", root), tree(head, t / "head", root), tree(base, t / "built", root), t / "scratch"


def files(data):
    """{path: bytes}. A link, or a folder that cannot be opened, stops the run."""
    found, folders = {}, [Path(data)]
    while folders:
        for p in folders.pop().iterdir():
            if p.is_dir() and not p.is_symlink():
                folders.append(p)
                continue
            require(p.is_file() and not p.is_symlink(), f"{p.name}: not a plain file")
            found[str(p.relative_to(data))] = p.read_bytes()
    return found


def inputs(text, names, store):
    """{path: bytes} for the files in INPUTS.sha256, which must name exactly these paths, once each and in this order. Each is read once and held to its checksum."""
    names = list(names)
    want = "".join(f"([0-9a-f]{{64}})  {re.escape(n)}\n" for n in names)
    found = re.fullmatch(want, text) if names and len(set(names)) == len(names) else None
    require(found, "INPUTS.sha256 does not name each file once")
    held = {n: (Path(store) / n).read_bytes() for n in names}
    for name, digest in zip(names, found.groups(), strict=True):
        require(hashlib.sha256(held[name]).hexdigest() == digest, name + ": not the file that was read")
    return held


def table(path, text=None):
    """A table's column names and rows. A column without a name or named twice, a spare cell or a short row stops the run."""
    text = Path(path).read_bytes().decode("utf-8") if text is None else text
    try:
        header, *body = csv.reader(io.StringIO(text, newline=""), strict=True)
    except (ValueError, csv.Error) as e:
        sys.exit(f"FAIL {Path(path).name}: not read whole: {e}")
    name = Path(path).name
    require(header and all(header), name + ": a column has no name")
    require(len(set(header)) == len(header), name + ": a column is named twice")
    require(all(len(r) == len(header) for r in body), name + ": a row has too many or too few cells")
    return header, [dict(zip(header, r)) for r in body]


def rows(path, text=None):
    return table(path, text)[1]


def within(data, name):
    """The path of a table, named from data/."""
    require(not Path(name).is_absolute() and ".." not in Path(name).parts, f"{name}: not a name within data/")
    return data / name


def encoded(header, body):
    out = io.StringIO(newline="")
    w = csv.DictWriter(out, header, lineterminator="\n")
    w.writeheader()
    w.writerows(body)
    return out.getvalue().encode("utf-8")


def write(path, header, body):
    Path(path).write_bytes(encoded(header, body))


def records(data, stem):
    """{id: (shard's name, row)} for organizations or sites, in file order."""
    key = {"organizations": "org_id", "sites": "site_id"}[stem]
    listed = []
    for p in sorted(data.glob(stem + "_*.csv")):
        header, body = table(p)
        require(key in header, f"{p.name}: no column {key}")
        require(body, p.name + ": no rows")
        listed += [(r[key], (p.name, r)) for r in body]
    require(listed, stem + ": no record")
    require(all(i for i, _ in listed), stem + ": a record without an id")
    require(len(dict(listed)) == len(listed), stem + ": an id stands twice")
    return dict(listed)


def untouched(base, head, touched):
    """Every file in data/ but the touched ones is the base's. touched is a set of whole names, such as sites_OH.csv."""
    require(not isinstance(touched, str), "touched is one text, not a set of names")
    was, now = files(base), files(head)
    other = sorted(n for n in was.keys() | now.keys() if was.get(n) != now.get(n) and n not in touched)
    require(not other, f"a table changed that the batch does not touch: {other}")


def changed(base, head, stem):
    """{id: (row before, row after, the columns that differ)}. No record may be added, lost, moved to another shard or put in another place, and no column either."""
    was, now = records(base, stem), records(head, stem)
    require([(i, p, list(r)) for i, (p, r) in was.items()] == [(i, p, list(r)) for i, (p, r) in now.items()], stem + ": a record or a column was added, lost or moved")
    return {i: (was[i][1], r, {k for k in r if r[k] != was[i][1][k]}) for i, (_, r) in now.items() if r != was[i][1]}


def added(base, head, name):
    """The rows a table gained. Every row it had must still be there, in the same order."""
    (columns, old), (now, new) = table(within(base, name)), table(within(head, name))
    require(columns == now, name + ": a column was added, lost or moved")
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
    """Judge the finished tables with one table changed, then put it back. change(row) gives the new row, or None to drop it. What goes wrong before the judge looks is a fault of the check, not a refusal. The table is written back in plain quoting, so the judge should read its rows and not its bytes."""
    try:
        path = within(data, name)
        keep, (header, body) = path.read_bytes(), table(path)
        after = encoded(header, [r for r in (change(dict(r)) for r in body) if r])
    except SystemExit as e:
        raise AssertionError(f"{name}: no error could be planted: {e}") from e
    if after == encoded(header, body):
        raise AssertionError(f"{name}: the planted error changed nothing")
    try:
        path.write_bytes(after)
        judge()
    finally:
        path.write_bytes(keep)


def put(key, value, **new):
    """A change for damaged(): new cells on every row where key is value."""
    return lambda r: r | new if r[key] == value else r


def drop(key, value):
    """A change for damaged(): every row where key is value goes."""
    return lambda r: None if r[key] == value else r


class Planted:
    """Counts the planted errors that were refused for the reason given. One that passes, or is refused for another reason, stops the run."""

    def __init__(self):
        self.count = 0

    def refuse(self, why, act):
        try:
            act()
        except SystemExit as e:
            require(why and isinstance(e.code, str) and re.search(rf"(?<!\w){re.escape(why)}(?!\w)", e.code), f"planted error {why!r} was refused for another reason: {e}")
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
