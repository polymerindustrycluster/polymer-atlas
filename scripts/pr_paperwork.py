"""pr_paperwork: the four paperwork rules a pull request must meet to merge (AGENTS.md section 2a, owner ruling 2026-12-25).

scripts/check_pr_rules.py collects the facts and runs these rules inside the required check `pr-rules`. The pull request
says three things in its description, each on its own line, and each reviewer posts one comment:

    Claim: `atlas-my-task`
    Sources: `osha-ita-300a`; `company-websites`
    Rows: evidence +153 ~0 -0; sites +0 ~153 -0

    **Review record**
    Model: GPT-6.2 Sol (OpenAI)
    Head: <the commit the model read>
    Verdict: APPROVE

Descriptions and comments are untrusted text: they are matched against fixed patterns and never reach a shell. Every
harness posts from one GitHub account, so a record is self-reported. The rules catch paperwork that was forgotten or has
gone stale. They cannot tell an honest record from an invented one.
"""
import csv
import io
import re
from collections import Counter

import facts
from check_evidence_binding import family_of_text
from check_row_loss import row_key

MEMBERS = {"OWNER", "MEMBER", "COLLABORATOR"}  # the repository is public: a stranger's comment is not a record
RECORD = re.compile(r"\s*\*\*Review record\*\*", re.I)
VERDICT = r"(APPROVE|(?i:REFUTE))"  # a refusal counts in any case; an approval is written as shown
USED = {"pulled", "lost_raw"}  # register statuses of a source that was really pulled
PAGE_CLASSES = {"own_site", "press"}  # one register row covers every site of the kind
LOG_TABLES = {"inclusion_log"}
FAMILY_NAMES = {"anthropic": "Anthropic", "openai": "OpenAI", "google": "Google", "xai": "xAI"}


def plain(line):
    """A Markdown line without its bullet, bold and code marks."""
    return re.sub(r"^\s*(?:[-*]\s+)?", "", re.sub(r"\*\*|`+", "", line)).strip()


def visible(text):
    """Text a reader sees: no HTML comments."""
    return re.sub(r"<!--.*?(?:-->|\Z)", "", (text or "").replace("\r", ""), flags=re.S)


def field(text, name):
    """Values of the `Name: value` lines of a text."""
    found = (re.match(rf"(?:{name})\s*:\s*(\S.*)", plain(ln), re.I) for ln in visible(text).split("\n"))
    return [m[1].strip() for m in found if m]


# ---------------------------------------------------------------- facts from git (no PR code runs)
def table_of(path):
    """data/sites_OH.csv -> sites; every evidence shard -> evidence. None for a file that is not a table."""
    if facts.FACT_FILE.fullmatch(path):
        return "facts"
    m = re.fullmatch(r"data/([^/]+)\.csv", path)
    if not m:
        return None
    return "evidence" if m[1].startswith("evidence") else re.sub(r"_(?:[A-Z]{2}|INTL|US)$", "", m[1])


def count_rows(pairs):
    """[(path, base rows, head rows)], each a list of (key, row) -> {table: [added, changed, removed]}. A row that moves
    between two shards of a table unchanged counts as nothing. Keys that repeat in a table are matched one for one."""
    left = {}
    for path, base, head in pairs:
        t = left.setdefault(table_of(path), (Counter(), Counter()))
        t[0].update(base)
        t[1].update(head)
    out = {}
    for table, (base, head) in left.items():
        gone, new = Counter(), Counter()
        for (k, _), n in (base - head).items():
            gone[k] += n
        for (k, _), n in (head - base).items():
            new[k] += n
        changed = sum((gone & new).values())
        out[table] = [sum(new.values()) - changed, changed, sum(gone.values()) - changed]
    return out


def keyed(path, header, rows):
    return [((row_key(table_of(path), header, list(r)) if r else ""), (tuple(header), tuple(r))) for r in rows]


def source_names(ref):
    """What a source_ref is known by: the hosts it links to, or the first two words of a named source."""
    hosts = [h.lower().rstrip(".").removeprefix("www.") for h in re.findall(r"https?://([^/:\s),;>\]\"]+)", ref)]
    return hosts or [" ".join(re.findall(r"[a-z&.-]+(?:[0-9]+[a-z&.-]+)*", ref.lower())[:2])]


def unregistered(added, known, entries):
    """Hosts and named sources that the added evidence rows cite, that no evidence row on main cites and no register entry
    in `entries` mentions."""
    names = {n for cls, ref in added if cls not in PAGE_CLASSES for n in source_names(ref)}

    def mentioned(name):  # one entry holds every word of the name
        return name and any(all(re.search(rf"(?<![\w.-]){re.escape(w)}(?![\w-])", e) for w in name.split()) for e in entries)
    return sorted(n for n in names - known if not mentioned(n))


def register_ids(csv_text, md_text):
    """source_id -> (status, the page lists it). docs/SOURCES.md names a source in the first cell of a table row."""
    names = {re.split(r"(?<!\\)\|", ln)[1].replace("\\|", "|").strip() for ln in md_text.splitlines() if ln.startswith("|")}
    return {r["source_id"]: (r["status"], r["source_name"].strip() in names) for r in csv.DictReader(io.StringIO(csv_text))}


def in_use(csv_text, md_text):
    """The text of each register entry that a PR may rely on: pulled, and listed on docs/SOURCES.md."""
    good = {i for i, (status, listed) in register_ids(csv_text, md_text).items() if status in USED and listed}
    return [" ".join(map(str, r.values())).lower() for r in csv.DictReader(io.StringIO(csv_text)) if r["source_id"] in good]


# ---------------------------------------------------------------- review records
def record(body):
    """(family, [(sha, verdict)], why not) of one comment, or None when it is no review record.

    Two forms count: the lines Model:, Head: and Verdict:, or a verdict beside its commit, as "APPROVE at <40-character
    commit>" or "Verdict at <commit>: APPROVE"."""
    text = re.sub(r"(?ms)^\s*(```|~~~).*?(?:^\s*\1[^\n]*$|\Z)", "", visible(body))  # a fenced example is not a verdict
    if not RECORD.match(text):
        return None
    who = field(text, "Model|Reviewer|Verifier")[:1] or [re.split(VERDICT, text)[0]]
    family = family_of_text(re.split(r"\bBuilder\b", who[0], flags=re.I)[0])
    heads, verdicts = field(text, "Head"), field(text, "Verdict")
    read = []
    if heads:
        shas = {m[1] for h in heads if (m := re.fullmatch(r"([0-9a-f]{7,40})\W*", h))}
        words = {m[1].upper() for v in verdicts if (m := re.match(VERDICT + r"\b(?:\W*(?:at\b\W*)?([0-9a-fA-F]{7,40})\b)?", v))
                 and (not m[2] or any(h.startswith(m[2].lower()) or m[2].lower().startswith(h) for h in shas))}  # "APPROVE at <another commit>" is not about this head
        if len(heads) == len(shas) == 1 and len(verdicts) == len(words) == 1:
            read = [(shas.pop(), words.pop())]
    else:
        flat = re.sub(r"\*\*|`+", "", text)
        read = [(m[2] or m[3], (m[1] or m[4]).upper()) for m in
                re.finditer(rf"(?m)(?:^|[·•:.,] )\W*{VERDICT} (?:at )?([0-9a-f]{{40}})\b|^\W*Verdict at ([0-9a-f]{{40}}): {VERDICT}\b", flat)]
        if len(dict(read)) < len(set(read)):
            read = []  # both verdicts for one commit
    if not family:
        return "", [], "names no model family, or more than one"
    if not read:
        return family, [], 'has no readable "Head: <commit>" and "Verdict: APPROVE" or "Verdict: REFUTE" lines'
    return family, read, None


def cited(comments):
    """Every commit a member's review record names, for the collector to compare with the head."""
    return sorted({sha for c in comments if c["association"] in MEMBERS for sha, _ in (record(c["body"]) or ("", [], ""))[1]})


# ---------------------------------------------------------------- the rules
def lacks(f, *keys):
    return [f"facts missing {k!r}" for k in keys if f.get(k) is None]


def touches_data(f):
    return any(p.startswith("data/") for p in f["changed_files"])


def claims(queue):
    """Claim ids that stand in tasks/QUEUE.md: the id after `claimed:`, or one in code marks on the same line."""
    lines = [ln for ln in queue.split("\n") if "`claimed:" in ln]
    return {t for ln in lines for t in re.findall(r"`(?:claimed:)?([A-Za-z0-9][\w.-]*-[\w.-]+)(?=[` ])", ln)} - {"claude-code"}


def check_claim(f, out):
    """tasks/QUEUE.md holds the claim: the PR adds it, or the description names one that is already there."""
    if blind := lacks(f, "body", "queue", "queue_added"):
        return [], blind
    held, mine = claims(f["queue"]), bool(re.search(r"(?m)^- \[ \] `claimed:[\w.-]+ \d{4}-\d\d-\d\d`", f["queue_added"]))
    named = {t.rstrip(".") for ln in visible(f["body"]).split("\n") if re.match(r"(?:task )?claim(?:ed)?\b", plain(ln), re.I)
             for t in re.findall(r"[A-Za-z0-9][\w.-]*-[\w.-]+", ln)}
    out.append(f"inspected: {len(held)} claims in tasks/QUEUE.md; the PR adds {'one' if mine else 'none'}; the description "
               f"names {sorted(named & held) or 'none of them'}")
    if mine or named & held:
        return [], []
    return ["no claim: the PR adds no `claimed:<id> <date>` line to tasks/QUEUE.md, and the description has no line "
            "`Claim: <id>` that names one already there"], []


def check_sources(f, out):
    """A data PR names its sources by register id, and cites nothing the register does not know."""
    if blind := lacks(f, "changed_files"):
        return [], blind
    if not touches_data(f):
        out.append("not applicable: the PR touches nothing under data/")
        return [], []
    if blind := lacks(f, "body", "register", "unregistered", "table_rows"):
        return [], blind
    fails, ids = [], [i for v in field(f["body"], "Sources") for i in re.split(r"[;,\s]+", v.rstrip(".")) if i]
    adds = sorted(t for t, (a, _, _) in f["table_rows"].items() if a and t not in LOG_TABLES)
    out.append(f"inspected: Sources line {ids or 'missing'}; {len(f['register'])} sources in docs/sources_registry.csv")
    if [i.lower() for i in ids] == ["none"]:
        if adds:
            fails.append(f"`Sources: none`, but the PR adds rows to {', '.join(adds)}")
    elif not ids:
        fails.append("the description has no line `Sources: <source_id>; <source_id>` (ids from docs/sources_registry.csv; "
                     "`none` only when no row is added)")
    for i in ids if fails == [] and [i.lower() for i in ids] != ["none"] else []:
        status, listed = f["register"].get(i, (None, False))
        if status is None:
            fails.append(f"source {i!r} is not a source_id in docs/sources_registry.csv")
        elif not listed:
            fails.append(f"source {i!r} is in docs/sources_registry.csv and has no row in docs/SOURCES.md")
        elif status not in USED:
            fails.append(f"source {i!r} is registered as {status!r}: a source in use is `pulled`")
    if f["unregistered"]:
        fails.append("evidence rows cite sources that no evidence on main cites, and that no entry of docs/sources_registry.csv marked pulled and listed on docs/SOURCES.md mentions: "
                     + ", ".join(f["unregistered"][:10]))
    return fails, []


def rows_line(rows):
    return "Rows: " + "; ".join(f"{t} +{a} ~{c} -{r}" for t, (a, c, r) in sorted(rows.items()))


def check_rows(f, out):
    """The description's row counts, table by table, equal the diff."""
    if blind := lacks(f, "changed_files"):
        return [], blind
    if not touches_data(f):
        out.append("not applicable: the PR touches nothing under data/")
        return [], []
    if blind := lacks(f, "body", "table_rows"):
        return [], blind
    other = sorted(p for p in f["changed_files"] if p.startswith("data/") and table_of(p) is None)
    if other:
        out.append(f"not counted, not a table: {', '.join(other[:5])}")
    real = {t: list(n) for t, n in f["table_rows"].items() if any(n)}
    if not real:
        out.append("inspected: no table row is added, changed or removed")
        return [], []
    said, bad = {}, []
    for part in (p.strip() for v in field(f["body"], "Rows") for p in v.split(";")):
        m = re.fullmatch(r"(\w+) \+(\d[\d,]*) ~(\d[\d,]*) -(\d[\d,]*)\.?", part)
        if m and m[1] not in said:
            said[m[1]] = [int(n.replace(",", "")) for n in m.groups()[1:]]
        elif part:
            bad.append(part[:60])
    out.append("inspected: the diff says  " + rows_line(real))
    if said == real and not bad:
        return [], []
    wrong = sorted(t for t in real.keys() | said.keys() if real.get(t) != said.get(t))
    return [("the description has no `Rows:` line" if not said and not bad else
             f"the description's row counts do not match the diff ({', '.join(wrong + bad)})")
            + ". The line to put there: " + rows_line(real)], []


def check_reviews(f, out):
    """Rule 4: a data PR needs APPROVE from two model families at the current head; any other PR, from one that did not build it.
    Nothing releases a PR from this, the review cap included (owner ruling 2026-12-26)."""
    if blind := lacks(f, "body", "pr", "changed_files", "comments", "covered", "added_evidence_rows",
                      "added_registry_links", "replay_scripts"):
        return [], blind
    branch = f["pr"].get("branch", "")
    m = re.match(r"(?:agent/)?([^/]+)/", branch)
    builder = (family_of_text(m[1]) if m else "") or next(filter(None, map(family_of_text, field(f["body"], "Built by"))), "")
    if not builder:
        return ["cannot tell which model family built this: the branch does not say, and the description has no line "
                "`Built by: <model> (<company>)`"], []
    latest = {}
    for n, c in enumerate(sorted(f["comments"], key=lambda c: c["created_at"]), 1):
        got = record(c["body"])
        if got is None:
            continue
        family, read, why = got
        if c["association"] not in MEMBERS:
            why = "is not from a member of the repository"
        if why:
            out.append(f"  record {n} of {len(f['comments'])} comments ({family or 'no family'}) not counted: it {why}")
            if c["association"] in MEMBERS and family and re.search("refute", c["body"], re.I):
                latest[family] = ("commit unclear", "REFUTE")  # never read past what may be a refusal
            continue
        here = [(sha, word) for sha, word in read if sha in f["covered"]]
        if not here:
            out.append(f"  record {n} ({family}) not counted: it read {read[-1][0][:8]}, and this PR's own changes differ from that commit's")
        for sha, word in here:
            latest[family] = (sha, word)
    yes = sorted(k for k, (_, word) in latest.items() if word == "APPROVE")
    out.append(f"inspected: built by {builder}; at the current head: "
               + (", ".join(f"{k} {word} ({sha[:8]})" for k, (sha, word) in sorted(latest.items())) or "no record"))
    refused = sorted(k for k, (_, word) in latest.items() if word == "REFUTE")
    if refused:
        return [f"{', '.join(refused)} refused the current head; its next record must approve, with readable Head: and Verdict: lines"], []
    if touches_data(f) and any(re.fullmatch(r"mechanical\W*", v, re.I) for v in field(f["body"], "Review")):
        if f["added_evidence_rows"] or f["added_registry_links"] or not f["replay_scripts"]:
            return ["`Review: mechanical` needs a PR that adds no evidence row and no registry link and carries a tasks/<folder>/check.py"], []
        if builder == "openai":
            return ["`Review: mechanical` rests on OpenAI's review alone, and OpenAI built this PR: take the line out and get two families"], []
        return ([] if "openai" in yes else ["a mechanical data PR needs one APPROVE from OpenAI at the current head"]), []
    if touches_data(f):
        return ([] if len(yes) >= 2 else [f"a PR that changes data/ needs APPROVE from two model families at the current head, "
                                         f"and has {len(yes)}"]), []
    others = [k for k in yes if k != builder]
    return ([] if others else [f"needs APPROVE at the current head from a model family other than the builder's "
                               f"({FAMILY_NAMES[builder]})"]), []


RULES = (("task claim (tasks/QUEUE.md)", check_claim),
         ("source register (docs/sources_registry.csv, docs/SOURCES.md)", check_sources),
         ("row counts in the description", check_rows),
         ("rule 4 (review records at the current head)", check_reviews))
