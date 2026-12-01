#!/usr/bin/env python3
"""Measure, apply and replay the 40 strict filing repair-list rows from held bytes."""
import argparse
from collections import Counter, defaultdict
import csv
from datetime import date, datetime
import hashlib
import io
import json
from pathlib import Path
import re
import runpy
import subprocess
import sys
from tempfile import mkdtemp
import zipfile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
BASE = "920ccec41eed87e820b427208e4562c49a99083d"
AS_OF = date(2026, 12, 1)
STORE = Path("/Volumes/johnpswan/work/GAC/polymer-atlas/atlas-store")
LABEL = "codex " + HERE.name
REPAIR = HERE.parent / "strict-gate-defaults-2026-12-01/repair.csv"
QUEUE = HERE.parent / "pic18-evidence-queue-2026-11-22/packet.csv"
AIR_INPUTS = HERE.parent / "p2-air-permits-2026-11-23/INPUTS.sha256"
ITA_ROOT = "raw/osha/2026-11-22-archive-snapshot/raw/ita/"
ECHO = "raw/echo/2026-11-22-archive-snapshot/raw/rcra_downloads.zip"
FRS = "raw/epa-frs/2026-11-20-state-single/state_single_oh.zip"
# Original packet's same-establishment re-citation and registry source choices.
ITA_BY_ID = {
    "98012": ("ITA_300A_Summary_Data_2025_partial.csv",),
    "118521": ("ITA_300A_Summary_Data_2024.zip",),
    "1418310": ("ITA_300A_Summary_Data_2024.zip",),
    "356540": ("ITA-data-cy2021.zip", "ITA_Data_CY2017.zip"),
    "67077": ("ITA_Data_CY2017.zip",),
}
PLAN = ("evidence_id", "record_id", "defects", "curable", "held_source_path", "reason",
        "sole_support_values", "support_lost_if_all_unresolved")

sys.path.insert(0, str(ROOT / "scripts"))
import check_evidence_binding as gate
import value_basis

template = runpy.run_path(str(HERE.parent / "linkedin-market-ownsite-2026-11-26/build.py"))
git, read_csv, write_csv = (template[k] for k in ("git", "read_csv", "write_csv"))
earlier_folder = HERE.parent / "pic18-street-fill-2026-11-22"
sys.path.insert(0, str(earlier_folder))
earlier = runpy.run_path(str(earlier_folder / "check.py"))
W = earlier["W"]
raw_rows = earlier["raw_rows"]
air = runpy.run_path(str(HERE.parent / "p2-air-permits-2026-11-23/check.py"))
ID = re.compile(r"\b(?:ITA record id|establishment id|(?:inspection|activity)) (\d+)\b")
LOCATOR = re.compile(r"(raw/[^\n]*?@\d+)")
PRIVACY = re.compile(r"@|\b(?:apartment|apt|residence|home address)\b|\b\d{3}[-. ]\d{3}[-. ]\d{4}\b", re.I)
CLAIM_TO_FIELD = {"activity": "processes", "size_band": "employee_band_site"}


def unique(rows, key):
    out = {key(r): r for r in rows}
    assert len(out) == len(rows), "duplicate replay key"
    return out


def file_part(locator):
    return re.split(r"!|@", locator, 1)[0]


def numeric(value):
    return re.sub(r"\.0+$", "", str(value).strip())


def id_locators(paths, store):
    found = defaultdict(list)
    for path, targets in paths.items():
        with zipfile.ZipFile(store / path) if path.endswith(".zip") else open(store / path, "rb") as stream:
            if path.endswith(".zip"):
                members = [m for m in stream.namelist() if m.lower().endswith(".csv")]
                if path == ECHO:
                    members = ["RCRA_FACILITIES.csv"]
                assert len(members) == 1
                member = members[0]
                raw = stream.open(member)
            else:
                member, raw = "", stream
            with io.TextIOWrapper(raw, encoding="utf-8-sig", newline="") as fh:
                for index, row in enumerate(csv.DictReader(fh), 1):
                    r = {k.lower(): v for k, v in row.items() if k is not None}
                    key = numeric(r.get("establishment_id") or r.get("id_number") or "")
                    if key in targets:
                        prefix = f"{path}!{member}" if member else path
                        found[path, key].append((f"{prefix}@{index}", r))
    return found


def reconstruct_osh(old, row, locator, expected_id, idx):
    table, rid = old["record_table"], old["record_id"]
    site, delegation = gate.delegated_site(idx, rid) if table == "organizations" else (idx.sites[rid], "")
    if delegation:
        return None, delegation
    is_ita = gate.strict_family(old["source_ref"]) == "osha_ita"
    kind = "ita" if is_ita else "insp"
    witnesses = W.B.unify([row], kind)
    if not witnesses:
        return None, "held filing has no physical street"
    [witness] = witnesses
    old_ref = old["source_ref"]
    if is_ita:
        # The packet's ITA record ID and the historical locator suffix identify
        # a filing. The establishment ID identifies the facility across years.
        filing_id = bool(re.search(r"ITA record id |\bid=", old_ref))
        id_column = "id" if filing_id else "establishment_id"
        kind_label = "ITA record id" if filing_id else "establishment id"
    else:
        id_column = "activity_nr"
    actual_id = numeric(row.get(id_column) or "")
    if not actual_id.isdigit() or (expected_id and expected_id != actual_id):
        return None, f"cited identifier differs from the held {id_column} column"
    period = W.B.source_date(witness)
    assert date.fromisoformat(period) <= AS_OF, "filing date in the future"
    state = (row["state"] if is_ita else row["site_state"]).strip().upper()
    street, city, zipcode = [witness[k].strip() for k in ("st", "city", "zip")]
    addr = f"{street}, {city}, {state} {zipcode}"
    if why := gate.strict_place_reason(site, addr):
        return None, why
    if why := gate.street_reason(site.get("street_address"), addr):
        return None, why
    oid = site["org_id"]
    names = [n.strip() for n in witness["names"] if not gate.strict_operator_reason([n], oid, idx, table, rid)]
    names = [n for n in names if not W.unsafe(n, street) and not PRIVACY.search(n + " " + addr)]
    if not names:
        return None, "held filing supplies no publishable operator name the record holds"
    # Keep the old claim assertion and its tier effect. Check the value before re-citing it.
    head = old["claim_detail"].partition("quote:")[0]
    if old["claim_type"] == "size_band":
        band = site["employee_band_site"]
        if W.B.band_of(W.B.count_of(witness)) != band or band not in head:
            return None, "held headcount does not reproduce the cited band"
    ref = (f"OSHA ITA Form 300A CY{period[:4]} {kind_label} {actual_id}" if is_ita else
           f"OSHA inspection {actual_id} opened {period}")
    row = dict(old, source_ref=f"{ref}; {locator}", source_class="government_filing",
               claim_detail=f"{head}quote: {names[0]}, {addr}", observed_date=AS_OF.isoformat())
    return finish(row, idx)


def reconstruct_permit(old, path, idx, store):
    detail, source = old["claim_detail"], old["source_ref"]
    docid, process_page, binding_page = re.search(
        r"eDocument (\d+), permit [A-Z0-9]+, process PDF p\. (\d+), premises PDF p\. (\d+)", source
    ).groups()
    process = re.search(r'process excerpt: "(.*)"; quote:', detail)[1]
    site = idx.sites[old["record_id"]]
    names, addr = gate.strict_quote_parts(old)
    assert len(names) == 1
    if gate.strict_operator_reason(names, site["org_id"], idx, "sites", old["record_id"]):
        return None, "permit names no operator name the record holds"
    assert not PRIVACY.search(detail) and not W.unsafe(names[0], gate.street_part(addr)), "permit quote privacy screen"
    pages, _, _, zipcode = air["permit"](store / path, docid, names[0], gate.street_part(addr), site["city"])
    permit_number = re.search(r"permit ([A-Z0-9]+)", source)[1]
    assert path.endswith(f"_{docid}.pdf") and int(binding_page) == air["BINDING_PAGES"][docid]
    assert permit_number in pages[2] and Path(path).stem.split("_")[0] in pages[int(binding_page) - 1]
    if process not in pages[int(process_page) - 1]:
        return None, "process excerpt does not replay on the cited PDF page"
    held_zip = gate.filing_zip5(site["zip"])
    if held_zip and gate.filing_zip5(zipcode) != held_zip:
        return None, "permit ZIP differs from the held site"
    cover = subprocess.check_output(["pdftotext", "-layout", "-f", "3", "-l", "3", str(store / path), "-"]).decode()
    issued = re.findall(r"(?mi)^\s*Issued:?\s+(\d{1,2}/\d{1,2}/\d{4})\s*$", cover)
    assert len(issued) == 1, f"{docid}: expected one printed issue date"
    iso = datetime.strptime(issued[0], "%m/%d/%Y").date().isoformat()
    return finish(dict(old, source_ref=f"{source}, issued {iso}", observed_date=AS_OF.isoformat()), idx)


def finish(row, idx):
    verdict, reason, _ = gate.judge(row, idx)
    if verdict == "PASS":
        if strict := gate.strict_filing_verdict(row, idx, AS_OF):
            verdict, reason = strict
    return (row, "") if verdict == "PASS" else (None, f"binding {verdict} {reason}")


def claims(ev, idx):
    table, rid, kind = ev["record_table"], ev["record_id"], ev["claim_type"]
    record = idx.record(table, rid)
    if kind == "existence":
        return {("record existence", "supported")}
    if kind in CLAIM_TO_FIELD:
        field = CLAIM_TO_FIELD[kind]
        vals = value_basis.toks(record.get(field))
        head, _ = value_basis.head_and_quote(ev["claim_detail"])
        return {(field, v) for v in vals if value_basis.names(head, v)}
    if kind != "address" or table != "sites":
        return set()
    _, addr = gate.strict_quote_parts(ev)
    city, state, zipcode, _ = gate.quoted_place(gate.with_street_slot(addr))
    values = set()
    for field, stated, norm in (("city", city, gate.squash), ("state", state, gate.squash),
                                ("zip", zipcode, gate.filing_zip5)):
        value = record.get(field, "")
        if value and stated and norm(value) == norm(stated):
            values.add((field, value))
    street = record.get("street_address", "")
    if street and not PRIVACY.search(street) and addr and not gate.street_reason(street, addr):
        values.add(("street_address", street))
    return values


def measure(store):
    repair = read_csv(REPAIR)
    assert len(repair) == len({r["evidence_id"] for r in repair}) == 40
    idx = gate.Index.load(BASE)
    assert len(idx.sites) == len(gate.rows(BASE, "sites_*.csv"))
    original = unique(gate.rows(BASE, "evidence_*.csv"), lambda r: r["evidence_id"])
    old = [original[r["evidence_id"]] for r in repair]
    replay = gate.judge_all(old, idx, strict_as_of=AS_OF)
    assert [(r["record_id"], r["verdict"], r["reason"]) for r in replay] == [
        (r["record_id"], r["verdict"], r["reason"]) for r in repair
    ]
    queue = unique(read_csv(QUEUE), lambda r: (r["record_table"], r["record_id"], r["claim_type"]))
    docs = {p.rsplit("_", 1)[1][:-4]: p for line in AIR_INPUTS.read_text().splitlines()
            if (p := line.split("  ")[1]).endswith(".pdf")}
    direct, search = {}, defaultdict(set)
    for e in old:
        eid, ref = e["evidence_id"], e["source_ref"]
        if loc := LOCATOR.search(ref):
            direct[eid] = loc[1]
        elif e["created_by"] == "claude-code pic18-evidence-queue-2026-11-22":
            r = queue[e["record_table"], e["record_id"], e["claim_type"]]
            assert r["source_ref"] == ref
            direct[eid] = f"raw/{r['src_path_under_raw']}@{r['src_row']}"
        elif key := ID.search(ref):
            for f in ITA_BY_ID[key[1]]:
                search[ITA_ROOT + f].add(key[1])
        else:
            assert ref.startswith(("Ohio EPA Air Services", "EPA ECHO RCRA facility")), eid
            if ref.startswith("EPA ECHO"):
                search[ECHO].add(ref.rsplit(" ", 1)[1])
    raw = raw_rows(store, set(direct.values()))
    searched = id_locators(search, store)
    plan, candidates = [], {}
    for repair_row, e in zip(repair, old, strict=True):
        eid, ref = e["evidence_id"], e["source_ref"]
        paths = set()
        row = None
        reason = ""
        if loc := direct.get(eid):
            paths.add(loc)
            expected_id = re.search(r"\bid=([0-9]+)", ref) or ID.search(ref)
            row, reason = reconstruct_osh(e, raw[loc], loc, expected_id[1] if expected_id else "", idx)
        elif ref.startswith("Ohio EPA"):
            path = docs[re.search(r"eDocument (\d+)", ref)[1]]
            paths.add(path)
            row, reason = reconstruct_permit(e, path, idx, store)
        elif ref.startswith("EPA ECHO"):
            entries = searched[ECHO, ref.rsplit(" ", 1)[1]]
            assert len(entries) == 1
            paths.add(entries[0][0])
            _, reason = gate.delegated_site(idx, e["record_id"])
            assert reason
        else:
            key = ID.search(ref)[1]
            if eid == "EVD-483115":
                assert (store / FRS).is_file()
                paths.add(FRS)
            for name in ITA_BY_ID[key]:
                path = ITA_ROOT + name
                entries = searched[path, key]
                assert len(entries) == 1
                loc, fields = entries[0]
                paths.add(loc)
                row, reason = reconstruct_osh(e, fields, loc, key, idx)
                if row:
                    break
            if not row and eid == "EVD-483115":
                assert gate.family_of("EPA FRS registry ID 110039084558") is None
                reason += "; the cited FRS extract has no standalone binding route"
        if row:
            if len(paths) > 1:
                paths = {loc for loc in paths if loc in row["source_ref"]}
            assert len(paths) == 1
            candidates[eid] = row
        assert paths and (bool(row) != bool(reason)), eid
        plan.append(dict(evidence_id=eid, record_id=e["record_id"], defects=repair_row["reason"],
                         curable="Y" if row else "N", held_source_path=" | ".join(sorted(paths)),
                         reason=reason or ("held filing reproduced the claim and passed strict binding"
                             + (" using raw filing id" if "ITA record id " in row["source_ref"]
                                else " using raw establishment_id" if "establishment id " in row["source_ref"] else "")),
                         sole_support_values="", support_lost_if_all_unresolved=""))

    unresolved = {r["evidence_id"] for r in plan if r["curable"] == "N"}
    unresolved_keys = {(original[e]["record_table"], original[e]["record_id"], original[e]["claim_type"]) for e in unresolved}
    support = defaultdict(set)
    for e in original.values():
        key = e["record_table"], e["record_id"], e["claim_type"]
        if key in unresolved_keys and e["tier_effect"].startswith("supports_"):
            for atom in claims(e, idx):
                support[key, atom].add(e["evidence_id"])
    for r in plan:
        eid = r["evidence_id"]
        if eid not in unresolved:
            continue
        e = original[eid]
        key = e["record_table"], e["record_id"], e["claim_type"]
        atoms = sorted(claims(e, idx))
        r["sole_support_values"] = json.dumps(dict(a for a in atoms if support[key, a] == {eid}), sort_keys=True)
        r["support_lost_if_all_unresolved"] = json.dumps(
            dict(a for a in atoms if eid in support[key, a] and support[key, a] <= unresolved), sort_keys=True)
    return plan, candidates, idx, original


def append(path, rows):
    base = git("show", f"{BASE}:{path}")
    assert base.endswith(b"\n")
    header = next(csv.reader(io.StringIO(base.decode())))
    buf = io.StringIO(newline="")
    csv.DictWriter(buf, header, lineterminator="\r\n" if base.endswith(b"\r\n") else "\n").writerows(rows)
    return base + buf.getvalue().encode()


def expected(original, candidates):
    # PRs #581 and #583 use the preceding IDs on the same base.
    first = 1 + max(483311, max(int(eid[4:]) for eid in original))
    by_shard = defaultdict(list)
    new = {}
    for n, (eid, row) in enumerate(sorted(candidates.items()), first):
        path = original[eid]["_at"].rsplit(":", 1)[0]
        result = {k: v for k, v in row.items() if k != "_at"}
        result.update(evidence_id=f"EVD-{n:06d}", created_by=LABEL,
                      notes=f"Answers {eid} with strict citation and binding from the cited held filing.")
        new[eid] = result
        by_shard[path].append(result)
    return {path: append(path, rows) for path, rows in by_shard.items()}, new


def exact_replay(actual, reconstructed):
    keys = ("record_id", "source_ref", "claim_detail", "source_class", "observed_date", "tier_effect")
    return next((k for k in keys if actual[k] != reconstructed[k]), "")


def plants(new, idx):
    osha = [r for r in new.values() if r["source_ref"].startswith("OSHA ITA Form 300A CY")]
    original = osha[0]
    key = ID.search(original["source_ref"])[1]
    other = next(ID.search(r["source_ref"])[1] for r in osha if ID.search(r["source_ref"])[1] != key)
    year = re.search(r"\bCY(\d{4})", original["source_ref"])[1]
    wrong_year = re.sub(r"\bCY" + year, f"CY{int(year)-1}", original["source_ref"], count=1)
    wrong_key = ID.sub(lambda m: m[0][:-len(key)] + other, original["source_ref"], count=1)
    name, addr = gate.strict_quote_parts(original)
    assert len(name) == 1 and addr
    head = original["claim_detail"].partition("quote:")[0]
    cases = (
        ("wrong filing year", dict(original, source_ref=wrong_year), "source_ref"),
        ("another filing's identifier", dict(original, source_ref=wrong_key), "source_ref"),
        ("unheld operator", dict(original, claim_detail=f"{head}quote: Unrelated Example Polymers LLC, {addr}"), "claim_detail"),
    )
    for label, row, field in cases:
        assert exact_replay(row, original) == field, f"exact source replay missed {label}"
        if label == "unheld operator":
            assert gate.judge(row, idx)[0] == "FAIL"
            assert gate.strict_filing_verdict(row, idx, AS_OF)[0] == "FAIL"
        print(f"Plant caught by held-source replay: {label}")


def manifest(plan, store):
    paths = {file_part(r["held_source_path"]) for r in plan if r["curable"] == "Y"}
    lines = []
    for path in sorted(paths):
        with (store / path).open("rb", buffering=4 * 1024 * 1024) as source:
            sha = hashlib.file_digest(source, "sha256").hexdigest()
        lines.append(f"{sha}  {path}\n")
    return "".join(lines)


def main():
    ap = argparse.ArgumentParser()
    mode = ap.add_mutually_exclusive_group()
    mode.add_argument("--measure", action="store_true")
    mode.add_argument("--apply", action="store_true")
    ap.add_argument("--store", type=Path, default=STORE)
    args = ap.parse_args()
    plan, candidates, idx, original = measure(args.store)
    counts = Counter(r["curable"] for r in plan)
    print(f"Repair-list evidence rows: {len(plan)}. Curable: {counts['Y']}. Owner questions: {counts['N']}.")
    if args.measure:
        write_csv(HERE / "REPAIR_PLAN.csv", plan, PLAN)
        return
    assert read_csv(HERE / "REPAIR_PLAN.csv") == plan, "replay differs from the recorded pre-build plan"
    data, new = expected(original, candidates)
    inputs = manifest(plan, args.store)
    if args.apply:
        # The scratch backup contains the exact base bytes for each edited shard.
        backup = Path(mkdtemp(prefix="atlas-strict-prepass-"))
        for path in data:
            (backup / Path(path).name).write_bytes(git("show", f"{BASE}:{path}"))
        for path, body in data.items():
            (ROOT / path).write_bytes(body)
        (HERE / "INPUTS.sha256").write_text(inputs)
        print(f"Pre-pass shard copies: {backup}")
    assert (HERE / "INPUTS.sha256").read_text() == inputs
    assert set(git("diff", "--name-only", BASE, "--", "data/").decode().splitlines()) == set(data)
    actual = unique(gate.rows(None, "evidence_*.csv"), lambda r: r["evidence_id"])
    assert set(actual) - set(original) == {r["evidence_id"] for r in new.values()}, "added evidence IDs differ"
    for r in new.values():
        assert not exact_replay(actual[r["evidence_id"]], r), f'{r["evidence_id"]}: held-source mismatch'
    assert all((ROOT / path).read_bytes() == body for path, body in data.items()), "data differs from append-only reconstruction"
    plants(new, idx)
    assert gate.main(["--new-since", BASE]) == 0


if __name__ == "__main__":
    main()
