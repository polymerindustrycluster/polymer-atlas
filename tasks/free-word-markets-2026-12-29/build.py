#!/usr/bin/env python3
"""Move market words that are not on the list (SCHEMA §3.3) from the company tables into the note, as written.

  build.py [ROOT]      default: this repository. A second run finds nothing."""
import json, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
import batch_check as C  # noqa: E402
OTHER = "other_specified_in_notes"
NOTE = " | 2026-12-29: Markets served as written, not on the list of terms: "


def apply(data, listed):
    """{company: the words moved}. value_basis.csv follows; validate.py (V-69) compares it with a fresh one."""
    moved = {}
    for path in sorted(Path(data).glob("organizations_*.csv")):
        header, rows = C.table(path)
        before = len(moved)
        for r in rows:
            words = r["markets_served"].split(";") if r["markets_served"] else []
            loose = [w for w in words if w.strip() not in listed]
            if loose:
                moved[r["org_id"]] = loose
                r["markets_served"] = ";".join([w for w in words if w not in loose and w != OTHER] + [OTHER])
                r["notes"] += NOTE + "; ".join(loose) + "."
        if len(moved) > before:
            C.write(path, header, rows)
    basis = Path(data) / "value_basis.csv"
    header, rows = C.table(basis)
    key = ("record_table", "record_id", "field", "value")
    kept = [r for r in rows if not (r["record_table"] == "organizations" and r["field"] == "markets_served" and r["value"] in moved.get(r["record_id"], ()))]
    blank = dict.fromkeys(header, "") | {"basis": "not_yet_checked"}
    kept += [blank | dict(zip(key, ("organizations", kid, "markets_served", OTHER))) for kid in moved]
    C.write(basis, header, sorted(kept, key=lambda r: [r[k] for k in key]))
    return moved


def terms(root=ROOT):
    return set(json.loads((Path(root) / "docs/schema/vocab.json").read_text())["vocabularies"]["MARKETS"]["values"])


if __name__ == "__main__":
    root = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT
    for kid, words in apply(root / "data", terms(root)).items():
        print(kid, words)
