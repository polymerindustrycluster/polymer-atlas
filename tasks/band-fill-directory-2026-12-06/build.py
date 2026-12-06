#!/usr/bin/env python3
"""Library directory band fill (SCHEMA §1 R13 source 5 and §4.13; owner rulings 2026-12-04, 2026-12-05, 2026-12-06 14:33).

Candidates are built as the controller's dry run built them (zero model tokens): each blank-band Ohio site is paired with a Data
Axle county export row whose city and ZIP5 equal the site's and whose Company Name (never Legal Name) is a name the operator holds, or whose street equals
the site's. Main's binding gate judges each candidate (judge, then directory_result, base = head = the pinned base, with every
candidate among the evidence rows); only PASS (directory_band_bound) is kept. Each kept pair becomes one `size_band` evidence row
in SCHEMA §4.13's exact form, a blank `employee_band_site` filled with the band, and a `BAND-SOURCE` site note.
The export stays in the private store (ATLAS_STORE); nothing from it but the two quoted fields the form allows enters the repo.
Usage: python3 tasks/band-fill-directory-2026-12-06/build.py [--apply]   (writes fills.csv, CLAIMS_CHECKED.csv, counts.json;
--apply also rewrites data/sites_OH.csv and data/evidence_sites_OH.csv from the pinned base)."""
import csv
import io
import json
import os
import re
import subprocess
import sys
from collections import Counter
from pathlib import Path

D = Path(__file__).resolve().parent
sys.path.insert(0, str(D.parents[1] / "scripts"))
import check_evidence_binding as g  # noqa: E402  (the gate and the schema bands)
from regions import PIC18  # noqa: E402

BASE = json.loads((D / "base.json").read_text())["base"]
STORE = Path(os.environ.get("ATLAS_STORE") or sys.exit("ATLAS_STORE is not set: point it at the private store"))
SNAPSHOTS = ("2026-12-04", "2026-12-05")
LABEL = "claude-code band-fill-directory-2026-12-06"
SITE_SHARD, EVIDENCE_SHARD = "data/sites_OH.csv", "data/evidence_sites_OH.csv"
FILL_FIELDS = ["site_id", "org_id", "band", "tier_effect", "evidence_id", "snapshot", "file", "row", "owner_band_ohio_at_base"]
EXPORT_GLOB = "-naics325-326-primary.csv"


def git_bytes(top, *a):
    r = subprocess.run(["git", "-C", str(top), *a], capture_output=True)
    if r.returncode or r.stderr:
        raise SystemExit(f"git {' '.join(a)}: exit {r.returncode} {r.stderr.decode()[:200]}")
    return r.stdout


def export_files():
    return [(snap, f) for snap in SNAPSHOTS for f in sorted(os.listdir(STORE / "raw/data-axle" / snap)) if f.endswith(EXPORT_GLOB)]


class HeadingError(Exception):
    pass


def read_export(snap, f):
    with open(STORE / "raw/data-axle" / snap / f, encoding="utf-8-sig", newline="") as fh:
        rd = csv.DictReader(fh)
        if len(set(rd.fieldnames or [])) != len(rd.fieldnames or []):
            raise HeadingError(f"{snap}/{f}: a column heading repeats")
        return list(rd)


RANGE = re.compile(r"([0-9]{1,3}(?:,[0-9]{3})*) to ([0-9]{1,3}(?:,[0-9]{3})*)")


def band_of_range(rng):
    """The one §4.4 band a vendor range 'A to B' lies inside, else None. The whole value must be 'A to B' with thousands grouping and
    A <= B; blank, malformed, reversed or across two bands maps to no band."""
    m = RANGE.fullmatch(rng or "")
    if not m:
        return None
    lo, hi = (int(x.replace(",", "")) for x in m.groups())
    hit = [n for n, a, b in g.ATLAS_BANDS if a <= lo <= hi <= b]
    return hit[0] if len(hit) == 1 else None


def claim_detail(band, name, street, city, zip5):
    return f"employee_band_site={band}; directory location employee size range, band only; quote: company_name: {name}; address: {street}, {city}, OH {zip5}"


def source_ref(snap, f, n):
    return f"{g.DIRECTORY_REF_PREFIX}{snap}; raw/data-axle/{snap}/{f} row {n})"


def band_note(band, snap):
    return f"BAND-SOURCE: employee_band_site={band} from Data Axle U.S. Businesses (library access), read {snap} (directory; band only, not a headcount)."


def plan(top, base):
    """-> dict(fills, evidence, counts): everything derived from the base tree and the private store; nothing written."""
    g.ROOT = g.TREE = Path(top)
    idx, evs = g.Index.load(base), g.rows(base, "evidence_*.csv")
    blank = {sid: s for sid, s in idx.sites.items() if s.get("state") == "OH" and not (s.get("employee_band_site") or "").strip()}
    by_zip = {}
    for sid, s in blank.items():
        by_zip.setdefault(g.record_zip5(s.get("zip")), []).append(sid)
    c, cands, where = Counter(), [], []
    for snap, f in export_files():
        for n, r in enumerate(read_export(snap, f), 1):
            c["export_rows"] += 1
            z = g.record_zip5(r["ZIP Code"])
            for sid in by_zip.get(z, []) if z else []:
                s = blank[sid]
                if g.fold(r["City"]) != g.fold(s.get("city")):
                    continue
                held = g.directory_names(idx, s.get("org_id"))
                names = [v for v in (r["Company Name"],) if g.fold(v) in held]
                if not names and g.fold(r["Address"]) != g.fold(s.get("street_address")):
                    continue  # neither the name nor the street ties this record to the site
                c["pairs_zip_city_and_name_or_street"] += 1
                b = band_of_range(r["Location Employee Size Range"])
                if b is None:
                    c["pair_range_blank_or_two_bands"] += 1
                    continue
                tier = (s.get("verification_tier") or "").strip()
                cands.append(dict(zip(g.EVIDENCE_HEADER, (
                    f"EVD-CAND{len(cands):05d}", "sites", sid, "size_band",
                    claim_detail(b, (names or [r["Company Name"]])[0], r["Address"], r["City"], z), "directory", source_ref(snap, f, n),
                    snap, "supports_U" if tier == "U" else "supports_C", LABEL, "", ""))))
                where.append((snap, f, n))
    all_evs = evs + cands
    kept = []
    for ev, loc in zip(cands, where):
        v, why, _ = g.judge(ev, idx)
        if why == "directory_needs_base":
            v, why = g.directory_result(ev, idx, idx, all_evs)
        c[f"gate:{v}:{why}"] += 1
        if v == "PASS":
            kept.append((ev, loc))
    top_id = max(int(m[1]) for e in evs if (m := re.fullmatch(r"EVD-([0-9]+)", e["evidence_id"])))
    fills, evidence = [], []
    for k, (ev, (snap, f, n)) in enumerate(kept):
        ev = dict(ev, evidence_id=f"EVD-{top_id + 1 + k:06d}")
        form = g.DIRECTORY_DETAIL.fullmatch(ev["claim_detail"])
        s = idx.sites[ev["record_id"]]
        owner = ((idx.orgs.get(s["org_id"]) or {}).get("employee_band_ohio") or "").strip()
        fills.append(dict(site_id=s["site_id"], org_id=s["org_id"], band=form["band"], tier_effect=ev["tier_effect"], evidence_id=ev["evidence_id"],
                          snapshot=snap, file=f, row=n, owner_band_ohio_at_base=owner))
        evidence.append(ev)
    # outcome unit: PIC-18 owners (organizations and ecosystem entities) of active tier A-C Ohio sites with no band on any such site
    gt = {}
    for s in idx.sites.values():
        if s.get("state") == "OH" and s.get("county") in PIC18 and s.get("operating_status") == "active" and (s.get("verification_tier") or "") in ("A", "B", "C"):
            gt.setdefault(s["org_id"], []).append(s)
    known = lambda v: {t.strip() for t in (v or "").split(";") if t.strip() and t.strip() != "unknown"}
    unknown = {o for o, ss in gt.items() if not set().union(*(known(s.get("employee_band_site")) for s in ss)) and not known((idx.orgs.get(o) or {}).get("employee_band_ohio"))}
    filled = {f["site_id"] for f in fills}
    moved = {o for o in unknown if any(s["site_id"] in filled for s in gt[o])}
    counts = dict(
        base=base, label=LABEL, unit="Ohio site records with employee_band_site blank at base; one directory size_band evidence row per band",
        export_rows=c["export_rows"], pairs_site_and_export_row=c["pairs_zip_city_and_name_or_street"], pairs_range_blank_or_across_two_bands=c["pair_range_blank_or_two_bands"],
        gate_verdicts={k[5:]: v for k, v in sorted(c.items()) if k.startswith("gate:")}, evidence_rows=len(evidence), sites_filled=len(filled),
        tiers=dict(sorted(Counter(f["tier_effect"] for f in fills).items())), bands=dict(sorted(Counter(f["band"] for f in fills).items())),
        sites_in_pic18_active_tier_ABC=sum(1 for f in fills if any(f["site_id"] == s["site_id"] for ss in gt.values() for s in ss)),
        owners_unit="PIC-18 owners (organizations and ecosystem entities) of active tier A-C Ohio sites, 792 in all",
        owners_size_unknown_at_base=len(unknown), owners_moved_out_of_size_unknown=len(moved), owners_size_unknown_after=len(unknown) - len(moved),
        fills_whose_owner_holds_a_different_ohio_band=sum(1 for f in fills if f["owner_band_ohio_at_base"] not in ("", "unknown", f["band"])),
        first_evidence_id=evidence[0]["evidence_id"] if evidence else "", last_evidence_id=evidence[-1]["evidence_id"] if evidence else "")
    return dict(fills=fills, evidence=evidence, counts=counts)


def serialize(fields, rows):
    buf = io.StringIO()
    csv.writer(buf, lineterminator="\n").writerows([fields, *rows] if fields else rows)
    return buf.getvalue()


def patched(top, base, fills):
    """-> (sites shard text, evidence shard text) at the base with the plan applied: only the band and notes cells of the filled sites
    change, and the new rows go at the end of the evidence shard. Stops if the base text does not survive a parse and rewrite."""
    text = git_bytes(top, "show", f"{base}:{SITE_SHARD}").decode("utf-8")
    rows = list(csv.reader(io.StringIO(text, newline="")))
    fields, rows = rows[0], rows[1:]
    if serialize(fields, rows) != text:
        raise SystemExit(f"{SITE_SHARD}: the base text does not survive a parse and rewrite; patch the lines instead")
    sid, band, notes = (fields.index(k) for k in ("site_id", "employee_band_site", "notes"))
    todo = {f["site_id"]: f for f in fills}
    for r in rows:
        if (f := todo.pop(r[sid], None)):
            assert r[band].strip() == "", "refuse to overwrite a band"
            r[band] = f["band"]
            r[notes] = " ".join(p for p in (r[notes].rstrip(), band_note(f["band"], f["snapshot"])) if p)
    assert not todo, f"sites not in {SITE_SHARD}: {sorted(todo)}"
    ev_text = git_bytes(top, "show", f"{base}:{EVIDENCE_SHARD}").decode("utf-8")
    assert ev_text.endswith("\n") and next(csv.reader(io.StringIO(ev_text)))== list(g.EVIDENCE_HEADER), "evidence shard header or ending"
    return serialize(fields, rows), ev_text, fields


def write_plan(p):
    fills, evidence = p["fills"], p["evidence"]
    for name, fields, rows in (("fills.csv", FILL_FIELDS, [[f[k] for k in FILL_FIELDS] for f in fills]),
                               ("CLAIMS_CHECKED.csv", ["table", "record_id", "field", "verdict", "evidence_id"],
                                [["sites", f["site_id"], "employee_band_site", "corrected", f["evidence_id"]] for f in sorted(fills, key=lambda f: f["evidence_id"])])):
        (D / name).write_text(serialize(fields, rows), encoding="utf-8")
    (D / "counts.json").write_text(json.dumps(p["counts"], indent=2) + "\n", encoding="utf-8")


def main():
    top = subprocess.run(["git", "-C", str(D), "rev-parse", "--show-toplevel"], capture_output=True, text=True, check=True).stdout.strip()
    p = plan(top, BASE)
    write_plan(p)
    if "--apply" in sys.argv:
        sites_text, ev_text, _ = patched(top, BASE, p["fills"])
        for rel in (SITE_SHARD, EVIDENCE_SHARD):
            assert Path(top, rel).read_bytes() == git_bytes(top, "show", f"{BASE}:{rel}"), f"{rel} differs from the base before the fill"
        Path(top, SITE_SHARD).write_bytes(sites_text.encode("utf-8"))
        Path(top, EVIDENCE_SHARD).write_bytes((ev_text + serialize(None, [[e[k] for k in g.EVIDENCE_HEADER] for e in p["evidence"]])).encode("utf-8"))
    print(json.dumps(p["counts"], indent=1))


if __name__ == "__main__":
    main()
