#!/usr/bin/env python3
"""Check docs/ACQUISITION.md: every experiments-log row names an existing repo path or a known controller packet,
and the page carries no thread id, local path or spend figure. Run: python3 tasks/acquisition-record-2026-11-24/check.py"""
import re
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
           "dalookup-pilot-2026-12-06", "daaddress-pilot-2026-12-06", "tradepress-count-2026-12-06"}  # controller packets outside the repo
LEAKS = re.compile(r"thr_[a-z0-9]{6,}|/Users/|\.bb/|~/workspace|\btokens?\b|\$\d|per 1,000"
                   r"|(?<![\w.~])/(?:tmp|private|Volumes|home|var|opt)/|\b[A-Z]:\\", re.I)  # local absolute paths too


def log_rows(text):
    sec = text.split("## 3. Experiments log", 1)[1].split("\n## ", 1)[0]
    table = [l for l in sec.splitlines() if l.lstrip().startswith("|")]
    if len(table) < 2 or not table[0].startswith("| Date |") or set(table[1]) - set("|-: "):
        sys.exit("the experiments-log table has no Date header and separator line")
    table = table[2:]  # every table line after the header and separator is a row
    return [[c.strip() for c in l.strip().strip("|").split("|")] for l in table]


def problems(text, root=ROOT):
    out = []
    rows = log_rows(text)
    if not rows:
        return ["no experiments-log rows found"]
    for r in rows:
        if not re.fullmatch(r"\d{4}-\d{2}-\d{2}( to \d{4}-\d{2}-\d{2})?", r[0]):
            out.append(f"{r[0][:40]}: a table row without an ISO date or date range in its first cell")
        if len(r) != 7:
            out.append(f"{r[0]}: expected 7 columns, got {len(r)}")
            continue
        where = r[6]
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


if __name__ == "__main__":
    text = DOC.read_text()
    bad = problems(text)
    # defect injection: a missing folder and a leaked thread id must both be caught
    fake = text.replace("`tasks/websites-2026-11-04`", "`tasks/no-such-folder-2026-01-01`", 1) + " thr_abc123xyz9"
    assert len(problems(fake)) >= 2, "injected defects were not caught"
    fake_packet = text.replace("`materials-ceiling-2026-12-02`", "`materials-ceiling-plant`", 1)
    assert any("unknown controller packet" in issue for issue in problems(fake_packet)), "unknown packet accepted"
    nopad = text.replace("| 2026-12-06 | Can a Data Axle search by company name", "|2026-12-06 | Can a Data Axle search by company name", 1)
    nopad = nopad.replace("`dalookup-pilot-2026-12-06`", "`no-such-packet`", 1)
    assert "\n|2026-12-06 | Can a" in nopad and "`no-such-packet`" in nopad, "the no-space plant did not take"
    assert any("unknown controller packet" in i for i in problems(nopad)), "a row with no space after its opening pipe was skipped"
    assert any("leak pattern" in i for i in problems(text + " /tmp/checkout")), "a local absolute path was accepted"
    escape = text.replace("`tasks/websites-2026-11-04`", "`..`", 1)
    assert "`..`" in escape, "the outside-path plant did not take"
    assert any("does not exist in the repo" in i for i in problems(escape)), "a path outside the repo was accepted"
    packets = sum("controller packet" in r[6] for r in log_rows(text) if len(r) == 7)
    print(f"{len(log_rows(text))} experiments-log rows; {len(bad)} problems; {packets} rows cite a known controller packet "
          "name (the packet itself and which row it belongs to: NOT_INSPECTED, it lives outside the repo)")
    for b in bad:
        print("  ", b)
    sys.exit(1 if bad else 0)
