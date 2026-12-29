#!/usr/bin/env python3
"""Derive sites.last_activity_date / last_activity_source (SCHEMA §4.5, v1.19).

The two columns are DERIVED fields: this script is their only writer.
It recomputes them from scratch on every run from dated government-filing
witness extracts, so a re-run after a fresh bulk pull refreshes the whole
population and a hand-edit never survives. Absence (both fields empty)
means "no dated witness in hand" — never "inactive" (§4.5).

Sources at v1.19 (the OSHA bulk pull of 2026-11-21):

- OSHA inspections (day-precise): the witness extract's
  `witness_date_latest` is the establishment's latest inspection date,
  used verbatim. Source label: `osha_inspection`.
- OSHA ITA Form 300A (year-precise): the extract's `witness_date_latest`
  is the establishment's latest filing YEAR. A year-precision witness
  contributes the filing year's period end — **Dec 31 of that year** —
  and the date means "activity witnessed during that calendar year",
  never "activity on that day" (the §4.5 convention, stated here so the
  number is never read at a precision the witness does not carry).
  Source label: `osha_ita`.

Only tier-A matches (name + street) feed the derivation: a derived
record field must not rest on a name/city-only match. The extract's own
`match_tier` is NOT trusted for the street leg (the 2026-11-21 harness
built tier A from name + city + state with no street test): an extract
row is applied to a site only when `same_street()` says the extract's
`street_as_printed` is the site's `street_address`: equal, non-empty
`atlas.street_key` values with a civic number (the repo's one street normaliser), and no
conflicting suite or unit. A site with a blank street_address gets no derived date. Tier-B rows and rows
that fail the street test are counted and reported, never applied.
Owner ruling 2026-11-22, "Fix script, re-derive".

When both sources cover a site, the later date wins; on an exact date
tie the day-precise source (`osha_inspection`) is named, because its
date is a witnessed day rather than a period end.

Defaults combine the original extracts, the December 12 supplement and the
December 25 supplement (the OSHA filings that already back a plant size).
An explicit path replaces the complete input for that family, including
its supplements. Pass both original paths for a historical replay.

Usage:
  python3 scripts/derive_last_activity.py [--data-dir data]
      [--inspection tasks/last-activity-street-leg-2026-11-22/inputs/witness_extract_sites_inspection.csv]
      [--ita tasks/last-activity-street-leg-2026-11-22/inputs/witness_extract_sites_ita.csv]
"""
import argparse
import csv
import hashlib
import io
import re
import sys
from collections import Counter
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from matching import has_civic_number, same_street, street_key  # noqa: E402,F401  (the repo's one street test; report.py reads all three)

ROOT = Path(__file__).resolve().parents[1]
INPUTS = ROOT / "tasks/last-activity-street-leg-2026-11-22/inputs"
INSPECTION = INPUTS / "witness_extract_sites_inspection.csv"
ITA = INPUTS / "witness_extract_sites_ita.csv"
SUPPLEMENT = ROOT / "tasks/pic18-activity-supplement-2026-12-12"
SIZED = ROOT / "tasks/sized-plant-activity-2026-12-25"
NEW_PLANTS = ROOT / "tasks/osha-plants-1-2026-12-27"
NEW_PLANTS_2 = ROOT / "tasks/osha-plants-2-2026-12-27"
NEW_PLANTS_3 = ROOT / "tasks/osha-plants-3-2026-12-27"
NEW_PLANTS_4 = ROOT / "tasks/osha-plants-4-2026-12-28"
DEFAULTS = {
    "inspection": (
        (INSPECTION, "b0539e3ffe75d70c63b7050f86de01e61ac4bcede4ef8236ec528b170ca4acbf"),
        (SUPPLEMENT / "supplement_inspection.csv", "11791a922df3c663ae8fc7c0dc92c7aebdbf33a452c226fefa75b7842b8fef44"),
        (SIZED / "supplement_inspection.csv", "8d84edcb1b3fbdc9ce648314e2b9402f2acba70cf6f7ff7428491ad4d5a41ff5"),
        (NEW_PLANTS / "supplement_inspection.csv", "c9ecb094141f315af443064751d99a75609444651e00c1e325a64d8b8a4302f1"),
        (NEW_PLANTS_2 / "supplement_inspection.csv", "5540bb82e9b1d96703e35997db2c12ff83e2823ff65db7e71b4521dee3ff0bc6"),
        (NEW_PLANTS_3 / "supplement_inspection.csv", "171ebfefc5ca8e92698c13ae90625c73d9c891bf43dae1e05836c21569fb8ba0"),
    ),
    "ita": (
        (ITA, "12329ea6f4c6b963f328c1d6db2aa2328ba1e9ee9aaaa7f5c51fffbf6c1e7ecc"),
        (SUPPLEMENT / "supplement_ita.csv", "32c20316071f3fa1e3efe0ec317dfb9212fa5349eec640374f4f21fbe34a98bb"),
        (SIZED / "supplement_ita.csv", "2639b7eef94961bf7367181bc675324c893f5839090168bcb232984f0bd29b9d"),
        (NEW_PLANTS / "supplement_ita.csv", "b441829a206c2a96e9edab7f1e14d18fb0cf42386fd8acc8069f4e43812be603"),
        (NEW_PLANTS_2 / "supplement_ita.csv", "7e6058ce3f6dd884c0214f4f267b22db1961d08682c6717231ed0c697b9863d2"),
        (NEW_PLANTS_3 / "supplement_ita.csv", "9ac693c7b03c9bdd767f60a2944a3fa6d55339fef3a119bc3c0cf725d73f1dc8"),
        (NEW_PLANTS_4 / "supplement_ita.csv", "da6c348b1cc50beed4cc42f799b60adef7aec4de477a032dd70f8669bffdb603"),
    ),
}
DATE_RE = re.compile(r"\d{4}-\d{2}-\d{2}")
YEAR_RE = re.compile(r"\d{4}")

# ---- street test: scripts/matching.py (shared with the evidence binding gate) ----------------------------


# ---- derivation ----------------------------------------------------------------------------------------
def load_streets(files):
    """site_id -> street_address over every sites shard."""
    out = {}
    for fp in files:
        with open(fp, newline="", encoding="utf-8") as f:
            for r in csv.DictReader(f):
                out[r["site_id"]] = r["street_address"]
    return out


def candidates(path: Path, kind: str, streets: dict, *, digest=None, replacement=False):
    """-> (applied [(site_id, date, source_label, day_precise)], rejected [(site_id, kind, printed)], tier_b).
    A tier-A row is applied only when same_street() holds."""
    applied, rejected, tier_b = [], [], 0
    raw = Path(path).read_bytes()
    actual = hashlib.sha256(raw).hexdigest()
    if replacement and any(actual == pair[1][1] for pair in DEFAULTS.values()):
        raise SystemExit(f"{path}: a supplement cannot replace a complete extract")
    if digest and actual != digest:
        raise SystemExit(f"{path}: activity input checksum mismatch")
    with io.StringIO(raw.decode("utf-8"), newline="") as f:
        rows = csv.DictReader(f, strict=True)
        fields = rows.fieldnames or []
        required = {"match_tier", "record_id", "street_as_printed", "witness_date_latest"}
        if not required.issubset(fields) or len(fields) != len(set(fields)) or "" in fields:
            raise SystemExit(f"{path}: invalid activity header")
        for r in rows:
            if (None in r or None in r.values() or not r["record_id"].strip()
                    or r["match_tier"].strip() not in ("A", "B")):
                raise SystemExit(f"{path}: malformed activity row")
            if r["match_tier"].strip() != "A":
                tier_b += 1
                continue
            sid = (r.get("record_id") or "").strip()
            w = (r.get("witness_date_latest") or "").strip()
            if kind == "inspection":
                if not DATE_RE.fullmatch(w):
                    raise SystemExit(f"{path}: inspection witness_date_latest {w!r} is not a date")
                d, label, precise = date.fromisoformat(w), "osha_inspection", True
            else:  # ita — year precision, period-end convention
                if not YEAR_RE.fullmatch(w):
                    raise SystemExit(f"{path}: ITA witness_date_latest {w!r} is not a year")
                d, label, precise = date(int(w), 12, 31), "osha_ita", False
            if sid not in streets:
                raise SystemExit(f"{path}: extract names site_id {sid} not in the Atlas")
            if same_street(streets[sid], r.get("street_as_printed") or ""):
                applied.append((sid, d, label, precise))
            else:
                rejected.append((sid, kind, r.get("street_as_printed") or ""))
    if not (applied or rejected or tier_b):
        raise SystemExit(f"{path}: empty activity extract")
    return applied, rejected, tier_b


def derive(data: Path, inspection=None, ita=None):
    """-> (best {site_id: (date, label, precise)}, stats, rejected rows, shard files, streets)."""
    files = sorted(data.glob("sites_*.csv"))
    if not files:
        raise SystemExit(f"no sites shards under {data}")
    streets = load_streets(files)
    best, stats, rejected = {}, {}, []
    for kind, replacement in (("inspection", inspection), ("ita", ita)):
        sources = DEFAULTS[kind]
        if replacement is not None:
            path = Path(replacement)
            if path.resolve() in [p for p, _ in sources[1:]]:
                raise SystemExit(f"{path}: a supplement cannot replace a complete extract")
            sources = [(path, sources[0][1] if path.resolve() == sources[0][0] else None)]
        count = excluded = failed = 0
        for path, digest in sources:
            applied, rej, tier_b = candidates(path, kind, streets, digest=digest, replacement=replacement is not None)
            count += len(applied)
            excluded += tier_b
            failed += len(rej)
            rejected.extend(rej)
            for sid, d, label, precise in applied:
                cur = best.get(sid)
                if cur is None or (d, precise) > (cur[0], cur[2]):
                    best[sid] = (d, label, precise)
        stats[kind] = (count, excluded, failed)
    return best, stats, rejected, files, streets


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--data-dir", default=str(ROOT / "data"))
    ap.add_argument("--inspection", type=Path, help="replace all inspection inputs")
    ap.add_argument("--ita", type=Path, help="replace all ITA inputs")
    a = ap.parse_args()

    best, stats, rejected, files, streets = derive(Path(a.data_dir), a.inspection, a.ita)
    written = 0
    for fp in files:
        raw = fp.read_bytes()
        assert raw.endswith(b"\n") and b"\r" not in raw, f"{fp}: unexpected line endings"
        lines = raw.decode("utf-8").split("\n")[:-1]
        assert lines[0].endswith(",last_activity_date,last_activity_source"), f"{fp}: v1.19 header missing"
        for i in range(1, len(lines)):
            head, _old_date, _old_src = lines[i].rsplit(",", 2)
            sid = lines[i].split(",", 1)[0]
            if sid in best:
                d, label, _precise = best[sid]
                lines[i] = f"{head},{d.isoformat()},{label}"
                written += 1
            else:
                lines[i] = f"{head},,"
        updated = ("\n".join(lines) + "\n").encode("utf-8")
        if updated != raw:
            fp.write_bytes(updated)

    by_source = Counter(label for _d, label, _p in best.values())
    for kind in ("inspection", "ita"):
        n, tier_b, rej = stats[kind]
        print(f"{kind + ' extract:':<19} {n} tier-A rows applied, {rej} tier-A rows failed the street test, {tier_b} tier-B rows excluded")
    print(f"sites populated:    {written} (of {len(streets)} sites) — by source: "
          + ", ".join(f"{k} {v}" for k, v in sorted(by_source.items())))
    return 0


if __name__ == "__main__":
    sys.exit(main())
