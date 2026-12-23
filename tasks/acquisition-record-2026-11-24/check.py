#!/usr/bin/env python3
"""Check docs/ACQUISITION.md: every experiments-log row names an existing repo path or a known controller packet,
and the page carries no thread id, local path or spend figure. Run: python3 tasks/acquisition-record-2026-11-24/check.py"""
import re
from datetime import date
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DOC = ROOT / "docs" / "ACQUISITION.md"
PACKETS = {"overture-pic18-2026-11-24", "google-places-pic18-2026-11-24", "requote-pilot-2026-11-24",
           "requote-all-2026-11-24", "matcher-eval-2026-11-22", "hq-reads-2026-11-24", "p1-contradictions-2-2026-11-24",
           "p1-hq-class-2026-11-24", "p1-read-contradictions-2-2026-11-24", "p3-refetch-pilot-2026-11-24",
           "p3-refetch-scale-1-2026-11-24", "p4-coverage-pilot-2026-11-24", "read-class-candidates-2026-11-24",
           "read-class-pilot-2026-11-24", "rule-repairs-2026-11-24", "stated-census-2026-11-24", "size-ceiling-census-2026-11-26",
           "held-measures-2026-11-26",
           "pilot-links-websites-2026-11-24", "heldpage-process-pilot-2026-11-29", "atlas-p2-chrome-transport-2026-12-01",
           "atlas-p2-fmcsa-streets-2026-12-01", "atlas-p2-held-data-census-2026-12-01",
           "process-ceiling-census-2026-11-25", "process-source-pilots-2026-11-25", "pic18-robots-off-2026-11-25-headed-unreviewed",
           "pic18-linkedin-2026-11-25-headed-unreviewed", "pic18-robots-off-main-2026-11-25", "pic18-linkedin-main-2026-11-25",
           "linkedin-reading-pilot-2026-11-26", "heldpage-reread-2026-12-01", "materials-pilot-2026-12-01",
           "value-chain-context-2026-12-01", "certs-listings-2026-12-01",
           "scorecard-2026-12-01", "linecards-2026-12-01", "linecards-scale-2026-12-01",
           "livesite-reads-2026-12-01", "wayback-reads-2026-12-01", "materials-ceiling-2026-12-02",
           "muse-capture-pilot-2026-12-02", "library-leads-pilot-2026-12-04", "data-axle-pilots-2026-12-04",
           "trade-press-pilot-2026-12-04", "data-axle-leads-2026-12-05", "band-fill-dryrun-2026-12-05",
           "dalookup-pilot-2026-12-06", "daaddress-pilot-2026-12-06", "tradepress-count-2026-12-06",
           "tca-bind-2026-12-06", "band-concordance-2026-12-06",
           "newsbank-h2h-2026-12-06", "mergent-wards-probe-2026-12-06", "enrich-mvp-2026-12-22"}  # controller packets outside the repo
ROOTS = "Users|Volumes|private|Applications|Library|System|cores|bin|boot|dev|etc|home|lib|media|mnt|opt|proc|root|run|sbin|srv|sys|tmp|usr|var"
LEAKS = re.compile(r"thr_[a-z0-9]{6,}|/Users/|\.bb/|~/workspace|\btokens?\b|\$\d|per 1,000"
                   rf"|(?<![\w.~:/-])/(?:{ROOTS})/|\b[A-Z]:\\", re.I)  # a local absolute path: any Unix or macOS top-level folder
CELL_SEP = re.compile(r"\s*:?-+:?\s*")
LINK = re.compile(r"\]\(|\]\[|<a\b|://")


def log_table(text):
    """GitHub table rules: the table starts at the header line, needs a separator line, and runs to the first blank line;
    a row's outer pipes are optional. Returns (rows, problems)."""
    lines = text.split("## 3. Experiments log", 1)[1].split("\n## ", 1)[0].splitlines()
    head = [k for k, l in enumerate(lines) if l.strip().strip("|").split("|")[0].strip() == "Date"]
    if len(head) != 1:
        return [], [f"expected one experiments-log table header, found {len(head)}"]
    k = head[0]
    cells = lambda l: [c.strip() for c in l.strip().removeprefix("|").removesuffix("|").split("|")]
    sep = cells(lines[k + 1]) if k + 1 < len(lines) else []
    if len(sep) != 7 or not all(CELL_SEP.fullmatch(c) for c in sep):
        return [], ["the experiments-log table has no 7-cell separator line under its header"]
    end = k + 2
    while end < len(lines) and lines[end].strip():
        end += 1
    out = [f"a table line outside the experiments-log table: {l[:40]}" for n, l in enumerate(lines)
           if "|" in l and not k <= n < end]
    out += ["an escaped pipe in the experiments-log table" for l in lines[k:end] if "\\|" in l][:1]
    return [cells(l) for l in lines[k + 2:end]], out


def log_rows(text):
    return log_table(text)[0]


def iso(day):
    try:
        return date.fromisoformat(day).isoformat() == day
    except ValueError:
        return False


def problems(text, root=ROOT):
    rows, out = log_table(text)
    if not rows:
        return out + ["no experiments-log rows found"]
    for r in rows:
        if not all(iso(d) for d in r[0].split(" to ")) or r[0].count(" to ") > 1:
            out.append(f"{r[0][:40]}: a table row without an ISO date or date range in its first cell")
        if len(r) != 7:
            out.append(f"{r[0][:40]}: expected 7 columns, got {len(r)}")
            continue
        where = r[6]
        if LINK.search(where):
            out.append(f"{r[0]}: where holds a link; name folders, files and packets in backticks only")
        if "controller packet" in where:
            names = set(re.findall(r"`([^`]+)`", where))
            if not names or not names <= PACKETS:
                out.append(f"{r[0]} {where}: unknown controller packet")
            continue
        paths = re.findall(r"`([^`]+)`", where)
        if not paths:
            out.append(f"{r[0]}: where names no folder or file")
        out += [f"{r[0]}: {p} does not exist in the repo" for p in paths
                if not (root / p).exists() or not (root / p).resolve().is_relative_to(root.resolve())]
    out += [f"leak pattern: {m.group(0)}" for m in LEAKS.finditer(text)]
    return out


def plant(text, old, new):
    assert text.count(old) >= 1, f"plant did not take: {old[:50]}"
    return text.replace(old, new, 1)


if __name__ == "__main__":
    text = DOC.read_text()
    bad = problems(text)
    # defect injection: each planted defect must be caught, and each plant must change the page
    row_a = "| 2026-12-06 | Can a Data Axle search by company name"
    plants = {
        "missing folder and thread id": plant(text, "`tasks/websites-2026-11-04`", "`tasks/no-such-folder-2026-01-01`") + " thr_abc123xyz9",
        "unknown packet": plant(text, "`materials-ceiling-2026-12-02`", "`materials-ceiling-plant`"),
        "no space after the opening pipe": plant(plant(text, row_a, "|2026-12-06 | Can a Data Axle search by company name"),
                                                 "`dalookup-pilot-2026-12-06`", "`no-such-packet`"),
        "no opening pipe": plant(plant(text, row_a, "2026-12-06 | Can a Data Axle search by company name"),
                                 "`dalookup-pilot-2026-12-06`", "`no-such-packet`"),
        "separator of pipes only": plant(text, "\n|---|---|---|---|---|---|---|\n", "\n|||||||\n"),
        "local absolute path /tmp/": text + " /tmp/checkout",
        "local absolute path /mnt/": text + " /mnt/checkout",
        "cited path outside the repo": plant(text, "`tasks/websites-2026-11-04`", "`..`"),
        "link in where": plant(text, "`tasks/websites-2026-11-04`", "[`tasks/websites-2026-11-04`](../..)"),
        "impossible date": plant(text, row_a, "| 2026-02-30 | Can a Data Axle search by company name"),
    }
    missed = [name for name, page in plants.items() if len(problems(page)) <= len(bad)]
    assert not missed, f"planted defects not caught: {missed}"
    rows = log_rows(text)
    known = sum("controller packet" in r[6] and set(re.findall(r"`([^`]+)`", r[6])) <= PACKETS for r in rows if len(r) == 7)
    print(f"{len(rows)} experiments-log rows; {len(bad)} problems; plants caught {len(plants)} of {len(plants)}; {known} rows cite a "
          "known controller packet name (the packet itself and which row it belongs to: NOT_INSPECTED, it lives outside the repo)")
    for b in bad:
        print("  ", b)
    sys.exit(1 if bad else 0)
