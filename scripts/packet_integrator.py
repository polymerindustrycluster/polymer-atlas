#!/usr/bin/env python3
"""Reusable, audited packet-to-PR integrator and verifier for Polymer Atlas.

Replaces one-off per-batch build.py / check.py scripts with one deterministic,
tested tool that enforces every binding-gate and PR-rule guard before touching
any file under data/:

  - Dry-run by default (`plan`); `--apply` required to write data/ and tasks/<folder>/.
  - Size-cap enforcement (AGENTS.md §2a rule 5: <=1,000 evidence rows per PR; use
    --chunk-index / --chunk-size to split larger admitted packets cleanly).
  - Tree-wide EVD ID allocation above max(data/evidence_*.csv, tasks/**/REMOVALS.csv)
    so retired/quarantined IDs are never reused (AGENTS.md §3).
  - Strict witness verification per row:
      * Controlled vocabulary & ring check (docs/schema/vocab.json, V-55)
      * Own-domain & URL validation (check_evidence_binding)
      * Wayback id_ archive validation (2-year window, timestamp match, non-id_ archive_links)
        or explicit --allow-live HTTPS mode
      * Exact capture_sha256 byte check and capture_text()[offset:offset+len] == quote
      * >=20 char quote, privacy guard, and phone manual-review hold (AGENTS.md §6; DECISIONS.md 2026-12-26)
      * Cross-family builder != reader check (SCHEMA §4.13)
      * Zero duplicate keys within packet or already present on the target record
  - Atomic, V-36 ID-ascending, V-56 LF-terminated shard writes via scripts/shard_io.py.
  - Writes data/value_basis.csv afresh after `apply` (SCHEMA §4.24).
  - Emits BINDING_PROOF.csv, CLAIMS_CHECKED.csv, INPUTS.sha256, README.md, and a
    thin check.py delegating to `scripts/packet_integrator.py verify`.

Stdlib only.
"""
import argparse
import csv
import datetime as dt
import hashlib
import io
import json
import os
import re
import sys
from collections import defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import atlas as atlas_mod  # noqa: E402
import batch_enrich as be  # noqa: E402
import check_evidence_binding as ceb  # noqa: E402
import check_pr_rules as pr_rules  # noqa: E402
import shard_io  # noqa: E402
import value_basis  # noqa: E402

CLAIM_COLS = ("table", "record_id", "field", "verdict", "evidence_id")
EVIDENCE_COLS = (
    "evidence_id", "record_table", "record_id", "claim_type", "claim_detail",
    "source_class", "source_ref", "observed_date", "tier_effect", "created_by",
    "notes", "address_role",
)
ARCHIVE_COLS = ("evidence_id", "archive_ref", "captured_at", "created_by")

FIELD_PREFIX = {
    "processes": "Processes",
    "materials": "Materials",
    "markets_served": "Markets served",
    "certifications": "Certifications",
}


def max_evidence_id(repo_root: Path) -> int:
    """Return the highest EVD-###### integer across all data/evidence_*.csv shards and tasks/**/REMOVALS.csv."""
    data_dir = repo_root / "data"
    tasks_dir = repo_root / "tasks"
    greatest = 0
    for p in sorted(data_dir.glob("evidence_*.csv")):
        with p.open(newline="", encoding="utf-8") as fh:
            for r in csv.DictReader(fh):
                m = re.fullmatch(r"EVD-(\d+)", (r.get("evidence_id") or "").strip())
                if m:
                    greatest = max(greatest, int(m.group(1)))
    if tasks_dir.is_dir():
        reserved = atlas_mod.reserved_ids(str(tasks_dir)).get("EVD", set())
        for rid in reserved:
            m = re.fullmatch(r"EVD-(\d+)", rid)
            if m:
                greatest = max(greatest, int(m.group(1)))
    return greatest


def write_csv_atomic(path: Path, rows: list[dict], fieldnames: tuple[str, ...] | list[str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    buf = io.StringIO()
    w = csv.DictWriter(buf, fieldnames=fieldnames, lineterminator="\n", extrasaction="ignore")
    w.writeheader()
    w.writerows(rows)
    tmp = path.with_name(path.name + ".tmp")
    try:
        with tmp.open("wb") as fh:
            fh.write(buf.getvalue().encode("utf-8"))
            fh.flush()
            os.fsync(fh.fileno())
        os.replace(tmp, path)
    finally:
        if tmp.exists():
            tmp.unlink()


def update_shard_cells_atomic(shard_path: Path, id_col: str, updates: dict[str, dict[str, list[str]]]) -> None:
    """Add new semicolon-delimited tokens after those a target row already lists, which stay as they are. LF-terminated."""
    raw = shard_path.read_bytes().decode("utf-8").replace("\r\n", "\n")
    rdr = csv.DictReader(io.StringIO(raw, newline=""))
    fieldnames = list(rdr.fieldnames or [])
    rows = list(rdr)
    absent = sorted({f for fields in updates.values() for f in fields} - set(fieldnames))
    if absent:
        raise ValueError(f"{shard_path.name}: no column for {absent}")
    found = set()
    for row in rows:
        rid = row[id_col]
        if rid not in updates:
            continue
        found.add(rid)
        for field, add_vals in updates[rid].items():
            existing = be.existing_field_tokens(row, field)
            row[field] = ";".join([row[field].rstrip("; ")] * bool(existing) + sorted(set(add_vals) - existing))
    missing = sorted(set(updates) - found)
    if missing:
        raise ValueError(f"{shard_path.name}: target id(s) not found: {missing[:5]}")
    write_csv_atomic(shard_path, rows, fieldnames)


def read_problem(cand: dict, read: dict) -> str:
    """Why this read is not a read of this claim, or ""."""
    for col in ("record_table", "record_id", "field", "value", "url", "capture", "capture_date", "capture_sha256", "quote_offset", "quote"):
        if (cand.get(col) or "").strip() != (read.get(col) or "").strip():
            return f"candidate and read disagree on {col!r}"
    # The batch and claim digests stop an approval from being carried to another batch.
    if not (read.get("batch_id") or "").strip() or not (read.get("claim_digest") or "").strip():
        return "READS.csv missing required batch_id or claim_digest binding"
    expected = be.claim_digest(*(cand[c].strip() for c in ("record_table", "record_id", "field", "value", "capture_sha256", "quote")))
    return "" if read["claim_digest"].strip() == expected else "claim_digest mismatch between candidate and read"


def validate_candidate_and_read(cand: dict, read: dict, orgs: dict[str, dict], sites: dict[str, dict],
                                vocab: dict[str, set[str]], captures_dir: Path, observed_date: str,
                                builder_family: str, allow_live: bool = False) -> tuple[dict, dict, str]:
    """Validate one (candidate, read) pair against all binding, privacy, vocab, and archive rules.

    Returns (target_record, parent_org, capture_kind) where capture_kind is 'wayback' or 'live'.
    Raises ValueError on any violation.
    """
    cid = cand.get("candidate_id") or "<missing>"
    table = (cand.get("record_table") or "").strip()
    rid = (cand.get("record_id") or "").strip()
    field = (cand.get("field") or "").strip()
    value = (cand.get("value") or "").strip()
    if table not in ("organizations", "sites"):
        raise ValueError(f"{cid}: unsupported record_table {table!r}")
    rec = orgs.get(rid) if table == "organizations" else sites.get(rid)
    if not rec:
        raise ValueError(f"{cid}: record {table}:{rid} not found in data/")
    org = rec if table == "organizations" else orgs.get(rec.get("org_id", ""))
    if not org:
        raise ValueError(f"{cid}: parent org missing for {rid}")

    ring = (rec.get("ring_primary") or org.get("ring_primary") or "").strip()
    if field not in be.SUPPORTED_FIELDS:
        raise ValueError(f"{cid}: unsupported field {field!r}")
    if field not in be.table_fields(rec):
        raise ValueError(f"{cid}: {table} records have no {field!r} column")
    if value not in be.allowed_values(field, ring, vocab):
        raise ValueError(f"{cid}: value {value!r} outside vocabulary for {field} (ring {ring!r})")
    if value in be.existing_field_tokens(rec, field):
        raise ValueError(f"{cid}: {table}:{rid} already holds {field}={value}")

    # Cross-family verification (AGENTS.md §2a rule 3 / SCHEMA §4.13)
    bf = ceb.family_of_text(builder_family)
    rf = ceb.family_of_text(read.get("reader_family") or "")
    if not bf or not rf or bf == rf:
        raise ValueError(f"{cid}: builder ({builder_family!r}->{bf}) and reader ({read.get('reader_family')!r}->{rf}) must be distinct known families")
    if ceb.family_of_text(cand.get("builder_family") or "") != bf:
        raise ValueError(f"{cid}: the packet says {cand.get('builder_family')!r} built this row, --builder-family says {builder_family!r}")
    if (read.get("verdict") or "").strip() != "VERIFIED":
        raise ValueError(f"{cid}: reader verdict must be VERIFIED (got {read.get('verdict')!r})")

    if problem := read_problem(cand, read):
        raise ValueError(f"{cid}: {problem}")

    url = cand["url"].strip()
    cap = cand["capture"].strip()
    cap_date_s = cand["capture_date"].strip()
    reader_date_s = read["reader_date"].strip()
    obs_d = ceb.proof_date(observed_date)
    cap_d = ceb.proof_date(cap_date_s)
    rdr_d = ceb.proof_date(reader_date_s)
    if rdr_d < cap_d:
        raise ValueError(f"{cid}: reader_date ({reader_date_s}) predates capture_date ({cap_date_s})")

    ceb.capture_url(url)
    ceb.capture_url(cap)
    org_web = (org.get("website") or "").strip()
    if not org_web or org_web == "none_found":
        raise ValueError(f"{cid}: organization {org['org_id']} has no held website")
    if not ceb.own_domain(ceb.host_path(url, preserve_path=True), ceb.host_path(org_web, preserve_path=True)):
        raise ValueError(f"{cid}: url {url!r} is outside organization domain {org_web!r}")

    m = ceb.ARCHIVE_RE.fullmatch(cap)
    if m:
        if not m[2]:
            raise ValueError(f"{cid}: Wayback capture must use id_ form ({cap})")
        if not ceb.same_page(m[3], url):
            raise ValueError(f"{cid}: Wayback capture URL {m[3]!r} differs from cited url {url!r}")
        ts_date = dt.datetime.strptime(m[1], "%Y%m%d%H%M%S").date()
        if ts_date != cap_d:
            raise ValueError(f"{cid}: Wayback timestamp date {ts_date} differs from capture_date {cap_d}")
        oldest = obs_d.replace(year=obs_d.year - 2, day=28 if obs_d.month == 2 and obs_d.day == 29 else obs_d.day)
        if not oldest <= cap_d <= obs_d:
            raise ValueError(f"{cid}: Wayback capture date {cap_d} outside 2-year window ending {obs_d}")
        capture_kind = "wayback"
    else:
        if not allow_live:
            raise ValueError(f"{cid}: non-Wayback capture rejected (SCHEMA §4.22 / V-66 requires Wayback id_ unless --allow-live)")
        if ceb.capture_url(cap).scheme != "https":
            raise ValueError(f"{cid}: live capture must use HTTPS ({cap})")
        if cap != url:
            raise ValueError(f"{cid}: live capture must equal cited url")
        capture_kind = "live"

    cap_sha = cand["capture_sha256"].strip()
    offset_s = cand["quote_offset"].strip()
    if not re.fullmatch(r"[0-9]{1,8}", offset_s):
        raise ValueError(f"{cid}: invalid quote_offset {offset_s!r}")
    offset = int(offset_s)
    quote = cand["quote"].strip()
    if len(quote) < 20:
        raise ValueError(f"{cid}: quote shorter than 20 characters ({len(quote)})")
    pii = be.check_quote_privacy(quote)
    if pii:
        if pii.startswith("manual_review_"):
            raise ValueError(f"{cid} ({table}:{rid} {field}={value}): held for manual review ({pii})")
        raise ValueError(f"{cid}: privacy violation in quote ({pii})")
    if field == "certifications":
        cert_err = be.check_certification_edition(value, quote)
        if cert_err:
            raise ValueError(f"{cid}: SCHEMA R12/R3c certification edition violation ({cert_err})")

    raw = be.find_capture_bytes(captures_dir, cap_sha)
    text = ceb.capture_text(raw)
    if text[offset:offset + len(quote)] != quote:
        raise ValueError(f"{cid}: quote does not match capture_text() at offset {offset}")

    return rec, org, capture_kind


def chunk_of(admitted: list[dict], chunk_index: int, chunk_size: int) -> list[dict]:
    """One pull request's rows, in an order that does not depend on the file."""
    rows = sorted(admitted, key=lambda r: (r["record_table"], r["record_id"], r["field"], r["value"], r["candidate_id"]))
    return rows[chunk_index * chunk_size:(chunk_index + 1) * chunk_size]


PACKET_COLS = {"ADMITTED.csv": be.CANDIDATE_COLS, "READS.csv": be.READ_COLS, "HELD.csv": be.HELD_COLS}
DATE_FORM = r"\d{4}-\d{2}-\d{2}"
DIGEST_FORM = r"[0-9a-f]{12}"
# The form of each cell a script fills. No email address or ten-digit number has one of them; every other cell is read as text.
FORMS = {
    "candidate_id": r"CND-\d{6}", "batch_id": DIGEST_FORM, "claim_digest": DIGEST_FORM, "item_id": be.VERIFY_ITEM_ID_RE.pattern,
    "record_table": "organizations|sites", "record_id": r"(?:ORG|SITE)-\d{6}", "org_id": r"ORG-\d{6}",
    "field": "|".join(be.SUPPORTED_FIELDS), "scope": "|".join(be.SCOPES), "capture_date": DATE_FORM, "reader_date": DATE_FORM,
    "capture_sha256": r"[0-9a-f]{64}", "quote_offset": r"\d{1,8}", "verdict": "[A-Z_]+", "raw_verdict": "[A-Z_]+",
}


def cell_problem(col: str, cell: str) -> str:
    """Why a cell may not enter the repository, or "". The answer never quotes the cell."""
    if col in FORMS:
        return "" if re.fullmatch(FORMS[col], cell, re.ASCII) else f"{col} does not have the form the tool writes"
    if col == "quote":
        pii = be.check_quote_privacy(cell)
        return f"held for manual review ({pii})" if pii.startswith("manual_review_") else f"privacy violation in quote ({pii})" if pii else ""
    contact = be.contact_in_url(cell) if col in ("url", "capture") else be.mask_pii(cell) != cell
    return f"{col} may hold a personal contact" if contact else ""


def json_cells(key: str, node):
    """Every key and value of parsed JSON as (key, text). Objects are lists of pairs, so a repeated key hides nothing."""
    if isinstance(node, tuple):
        for k, v in node:
            yield "a name", k
            yield from json_cells(k, v)
    elif isinstance(node, list):
        for v in node:
            yield from json_cells(key, v)
    else:
        yield key, str(node)


def packet_text_errors(folder: Path) -> list[str]:
    """Every cell of the packet files goes into the repository, also the rows of other chunks, so every cell is read here. The
    message names the cell and never quotes it."""
    errors = []
    for name, cols in PACKET_COLS.items():
        if not (folder / name).is_file():
            continue
        with (folder / name).open(newline="", encoding="utf-8") as fh:
            reader = csv.DictReader(fh)
            if tuple(reader.fieldnames or ()) != tuple(cols):
                errors.append(f"{name}: the columns are not the ones the tool writes")
                continue
            seen = set()
            for n, row in enumerate(reader, 1):
                if None in row or None in row.values():
                    errors.append(f"{name} row {n}: wrong number of cells")
                    continue
                if row["candidate_id"] in seen:
                    errors.append(f"{name} row {n}: candidate_id stands twice")
                seen.add(row["candidate_id"])
                where = f" ({row['record_id']})" if not cell_problem("record_id", row["record_id"]) else ""
                errors += [f"{name} row {n}{where}: {why}" for col, cell in row.items() if (why := cell_problem(col, cell))]
    if (folder / "SCORECARD.json").is_file():
        try:
            card = json.loads((folder / "SCORECARD.json").read_text(encoding="utf-8"), object_pairs_hook=tuple)
        except ValueError:
            errors.append("SCORECARD.json is not readable JSON")
        else:
            if any(cell_problem(key, text) for key, text in json_cells("", card)):
                errors.append("SCORECARD.json may hold a personal contact")
    return errors


def batch_errors(folder: Path, admitted: list[dict], reads: list[dict]) -> list[str]:
    """The reads are those of the admitted rows, all of one batch, and the batch passed."""
    errors = []
    if {r["candidate_id"] for r in reads} != {c["candidate_id"] for c in admitted}:
        errors.append("READS.csv does not hold exactly the rows of ADMITTED.csv")
    by_id = {r["candidate_id"]: r for r in reads}
    for n, c in enumerate(admitted, 1):  # the rows of other chunks too
        read = by_id.get(c["candidate_id"], {})
        if why := read_problem(c, read) or ("the verdict is not VERIFIED" if read["verdict"] != "VERIFIED" else ""):
            errors.append(f"READS.csv holds no read of the claim in ADMITTED.csv row {n}: {why}")
    batches = {r["batch_id"].strip() for r in reads}
    if len(batches) != 1 or batches == {""}:
        errors.append(f"READS.csv must carry one consistent batch_id (found {len(batches)})")
    if (folder / "SCORECARD.json").is_file():
        card = json.loads((folder / "SCORECARD.json").read_text(encoding="utf-8"))
        if card.get("gate_status") != "PASS":
            errors.append("SCORECARD.json gate_status must be PASS")
        if card.get("batch_id") not in batches:
            errors.append("SCORECARD.json batch_id disagrees with READS.csv")
    return errors


def coverage_errors(task_dir: Path, spec: dict, listed: set[str], proofs: dict, claims: list[dict], evidence: list[dict]) -> list[str]:
    """The proof, the claims and the applied evidence are exactly the rows the packet declares. Without this, a proof file cut to
    its header passes, because every later check walks the proof rows."""
    errors = [f"INPUTS.sha256 does not list {name}" for name in ("ADMITTED.csv", "READS.csv", "PACKET_SPEC.json") if name not in listed]
    if errors or not (task_dir / "ADMITTED.csv").is_file():
        return errors or ["missing ADMITTED.csv"]
    with (task_dir / "ADMITTED.csv").open(newline="", encoding="utf-8") as fh:
        admitted = list(csv.DictReader(fh))
    chosen = chunk_of(admitted, spec["chunk_index"], spec["chunk_size"])
    if not chosen or len(chosen) != spec["evidence_rows_added"]:
        errors.append(f"the packet declares {len(chosen)} rows, PACKET_SPEC.json {spec['evidence_rows_added']}")
    with (task_dir / "READS.csv").open(newline="", encoding="utf-8") as fh:
        reads = {r["candidate_id"]: r for r in csv.DictReader(fh)}
    errors += batch_errors(task_dir, admitted, list(reads.values()))
    if any(ceb.family_of_text(c["builder_family"]) != ceb.family_of_text(spec["builder_family"]) for c in chosen):
        errors.append("ADMITTED.csv and PACKET_SPEC.json name different builders")
    want = {}
    for c in chosen:
        read = reads.get(c["candidate_id"], {})
        want[c["record_table"], c["record_id"], c["field"], c["value"]] = (
            c["url"], c["capture"], c["capture_date"], c["capture_sha256"], c["quote_offset"], c["quote"], read.get("reader_family"), read.get("reader_date"))
    applied = {r["evidence_id"]: r for r in evidence if r["created_by"] == spec["created_by"]}
    claimed = {c["evidence_id"]: c for c in claims}
    if len(applied) != len(chosen):
        errors.append(f"the packet declares {len(chosen)} rows, data/ holds {len(applied)} by {spec['created_by']!r}")
    for what, ids in (("BINDING_PROOF.csv", set(proofs)), ("CLAIMS_CHECKED.csv", set(claimed))):
        if ids != set(applied):
            errors.append(f"{what} covers {len(ids & set(applied))} of the {len(applied)} rows that {spec['created_by']!r} added to data/")
    got = {}
    for eid in set(proofs) & set(applied) & set(claimed):
        pr, ev, cl = proofs[eid][1], applied[eid], claimed[eid]
        value = re.match(r"[^:]+:\s*([^\s(]+)", ev["claim_detail"])
        if (cl["table"], cl["record_id"], cl["verdict"]) != (ev["record_table"], ev["record_id"], "corrected"):
            errors.append(f"CLAIMS_CHECKED.csv: {eid} is not the row in data/")
        got[ev["record_table"], ev["record_id"], cl["field"], value[1] if value else ""] = (
            ev["source_ref"], pr["capture"], pr["capture_date"], pr["capture_sha256"], pr["quote_offset"], ceb.norm_space(ev["claim_detail"].partition("quote:")[2]),
            pr["reader_family"], pr["reader_date"])
    if got != want:
        errors.append(f"{sum(got.get(k) != v for k, v in want.items())} of {len(want)} packet rows are not applied as declared, "
                      f"{len(got.keys() - want.keys())} applied rows are not in the packet")
    return errors


def build_plan(packet_dir: Path, captures_dir: Path, task_folder: str, label: str, observed_date: str,
               builder_family: str, repo_root: Path = ROOT, vocab_path: Path = be.VOCAB_PATH,
               allow_live: bool = False, chunk_size: int = pr_rules.MAX_EVIDENCE_ROWS,
               chunk_index: int = 0) -> dict:
    """Validate an admitted packet and construct the exact deterministic integration plan."""
    if chunk_size <= 0 or chunk_size > pr_rules.MAX_EVIDENCE_ROWS:
        raise ValueError(f"chunk_size must be in 1..{pr_rules.MAX_EVIDENCE_ROWS} (got {chunk_size})")
    if not re.fullmatch(r"[a-z0-9][a-z0-9._-]*", task_folder):
        raise ValueError(f"invalid task folder name: {task_folder!r}")
    if task_folder not in label:
        raise ValueError(f"created_by label {label!r} must include the task folder name {task_folder!r}")
    if be.mask_pii(label) != label:
        raise ValueError("created_by label may hold a personal contact")

    if problems := packet_text_errors(packet_dir):
        raise ValueError("; ".join(problems[:5]))
    vocab = be.load_vocab(vocab_path)
    orgs, sites = be.load_atlas_records(repo_root / "data")

    with (packet_dir / "ADMITTED.csv").open(newline="", encoding="utf-8") as fh:
        all_admitted = list(csv.DictReader(fh))
    with (packet_dir / "READS.csv").open(newline="", encoding="utf-8") as fh:
        reads_by_cid = {r["candidate_id"]: r for r in csv.DictReader(fh)}

    if not all_admitted:
        raise ValueError("ADMITTED.csv contains no rows")

    if problems := batch_errors(packet_dir, all_admitted, list(reads_by_cid.values())):
        raise ValueError("; ".join(problems))

    # Sort deterministically before chunking so multi-PR splits are reproducible
    selected = chunk_of(all_admitted, chunk_index, chunk_size)
    if not selected:
        raise ValueError(f"chunk_index={chunk_index} with chunk_size={chunk_size} is empty (total {len(all_admitted)})")
    if len(selected) > pr_rules.MAX_EVIDENCE_ROWS:
        raise ValueError(f"chunk exceeds {pr_rules.MAX_EVIDENCE_ROWS}-row PR size cap ({len(selected)})")

    seen_keys = set()
    next_evd = max_evidence_id(repo_root) + 1

    shard_cell_updates: dict[str, dict[str, dict[str, list[str]]]] = defaultdict(lambda: defaultdict(lambda: defaultdict(list)))
    evidence_by_shard: dict[str, list[dict]] = defaultdict(list)
    archive_rows: list[dict] = []
    proof_rows: list[dict] = []
    claim_rows: list[dict] = []
    unique_records = set()

    for idx, cand in enumerate(selected):
        cid = cand["candidate_id"]
        read = reads_by_cid.get(cid)
        if not read:
            raise ValueError(f"{cid}: missing matching row in READS.csv")

        rec, org, cap_kind = validate_candidate_and_read(
            cand, read, orgs, sites, vocab, captures_dir, observed_date, builder_family, allow_live=allow_live,
        )
        key = (cand["record_table"], cand["record_id"], cand["field"], cand["value"])
        if key in seen_keys:
            raise ValueError(f"{cid}: duplicate claim key {key} within packet")
        seen_keys.add(key)

        eid = f"EVD-{next_evd + idx:06d}"
        table, rid, field, value = key
        unique_records.add((table, rid))
        tier = (rec.get("verification_tier") or "C").strip()
        if tier not in ("A", "B", "C", "U"):
            tier = "C"

        mode_note = "Wayback capture" if cap_kind == "wayback" else "live HTTPS capture"
        claim_detail = f"{FIELD_PREFIX[field]}: {value} ({mode_note}); quote: {cand['quote'].strip()}"
        ev_row = {
            "evidence_id": eid,
            "record_table": table,
            "record_id": rid,
            "claim_type": be.FIELD_TO_CLAIM_TYPE[field],
            "claim_detail": claim_detail,
            "source_class": "own_site",
            "source_ref": cand["url"].strip(),
            "observed_date": observed_date,
            "tier_effect": f"supports_{tier}",
            "created_by": label,
            "notes": "",
            "address_role": "",
        }

        target_shard = rec["_shard"]
        shard_cell_updates[target_shard][rid][field].append(value)

        ev_shard = f"evidence_{target_shard}"
        evidence_by_shard[ev_shard].append(ev_row)

        if cap_kind == "wayback":
            archive_ref = re.sub(r"(\d{14})id_/", r"\1/", cand["capture"].strip(), count=1)
            archive_rows.append({
                "evidence_id": eid,
                "archive_ref": archive_ref,
                "captured_at": cand["capture_date"].strip(),
                "created_by": label,
            })

        proof_rows.append({
            "evidence_id": eid,
            "record_id": rid,
            "claim_sha256": ceb.claim_sha256(ev_row),
            "capture": cand["capture"].strip(),
            "capture_date": cand["capture_date"].strip(),
            "capture_sha256": cand["capture_sha256"].strip(),
            "quote_offset": cand["quote_offset"].strip(),
            "verdict": "VERIFIED",
            "reader_family": read["reader_family"].strip(),
            "reader_date": read["reader_date"].strip(),
        })
        claim_rows.append({
            "table": table,
            "record_id": rid,
            "field": field,
            "verdict": "corrected",
            "evidence_id": eid,
        })

    return {
        "task_folder": task_folder,
        "label": label,
        "observed_date": observed_date,
        "builder_family": ceb.family_of_text(builder_family),
        "allow_live": allow_live,
        "total_admitted": len(all_admitted),
        "chunk_index": chunk_index,
        "chunk_size": chunk_size,
        "selected_count": len(selected),
        "unique_records_count": len(unique_records),
        "shard_cell_updates": {k: {rid: dict(fmap) for rid, fmap in v.items()} for k, v in shard_cell_updates.items()},
        "evidence_by_shard": dict(evidence_by_shard),
        "archive_rows": archive_rows,
        "proof_rows": proof_rows,
        "claim_rows": claim_rows,
    }


def thin_check_py(task_folder: str) -> str:
    return (
        "#!/usr/bin/env python3\n"
        f'"""Replay verifier for tasks/{task_folder}/ (delegates to scripts/packet_integrator.py)."""\n'
        "import subprocess\n"
        "import sys\n"
        "from pathlib import Path\n\n"
        "HERE = Path(__file__).resolve().parent\n"
        "ROOT = HERE.parents[1]\n\n"
        "if __name__ == '__main__':\n"
        "    cmd = [sys.executable, str(ROOT / 'scripts' / 'packet_integrator.py'), 'verify',\n"
        "           '--task-dir', str(HERE), *sys.argv[1:]]\n"
        "    raise SystemExit(subprocess.call(cmd))\n"
    )


def apply_plan(plan: dict, packet_dir: Path, repo_root: Path = ROOT) -> Path:
    data_dir = repo_root / "data"
    task_dir = repo_root / "tasks" / plan["task_folder"]
    if task_dir.exists() and any(task_dir.iterdir()):
        raise FileExistsError(f"refusing to overwrite non-empty task directory: {task_dir}")
    task_dir.mkdir(parents=True, exist_ok=True)

    # 1. Update organization / site target shards atomically
    for shard_name, updates in sorted(plan["shard_cell_updates"].items()):
        id_col = "org_id" if shard_name.startswith("organizations_") else "site_id"
        update_shard_cells_atomic(data_dir / shard_name, id_col, updates)

    # 2. Append evidence rows (sorted by evidence_id, V-36 & V-56 compliant)
    for ev_shard, rows in sorted(plan["evidence_by_shard"].items()):
        ev_path = data_dir / ev_shard
        if not ev_path.exists():
            write_csv_atomic(ev_path, sorted(rows, key=lambda r: r["evidence_id"]), EVIDENCE_COLS)
        else:
            shard_io.append_sorted(ev_path, rows, "evidence_id")

    # 3. Append archive links (sorted by evidence_id)
    if plan["archive_rows"]:
        arch_path = data_dir / "archive_links.csv"
        if not arch_path.exists():
            write_csv_atomic(arch_path, sorted(plan["archive_rows"], key=lambda r: r["evidence_id"]), ARCHIVE_COLS)
        else:
            shard_io.append_sorted(arch_path, plan["archive_rows"], "evidence_id")

    # 4. Copy immutable packet inputs into tasks/<folder>/ for auditability
    input_names = []
    for name in ("ADMITTED.csv", "READS.csv", "HELD.csv", "SCORECARD.json"):
        src = packet_dir / name
        if src.is_file():
            dst = task_dir / name
            if src.resolve() != dst.resolve():
                dst.write_bytes(src.read_bytes())
            input_names.append(name)

    # 5. Write BINDING_PROOF.csv, CLAIMS_CHECKED.csv, PACKET_SPEC.json, check.py, INPUTS.sha256, README.md
    write_csv_atomic(task_dir / "BINDING_PROOF.csv", plan["proof_rows"], ceb.PROOF_COLS)
    write_csv_atomic(task_dir / "CLAIMS_CHECKED.csv", plan["claim_rows"], CLAIM_COLS)
    spec = {
        "task_folder": plan["task_folder"],
        "created_by": plan["label"],
        "observed_date": plan["observed_date"],
        "builder_family": plan["builder_family"],
        "allow_live": plan["allow_live"],
        "chunk_index": plan["chunk_index"],
        "chunk_size": plan["chunk_size"],
        "evidence_rows_added": plan["selected_count"],
        "archive_rows_added": len(plan["archive_rows"]),
        "unique_records_updated": plan["unique_records_count"],
        "inputs": input_names,
    }
    (task_dir / "PACKET_SPEC.json").write_text(json.dumps(spec, indent=2) + "\n", encoding="utf-8")
    (task_dir / "check.py").write_text(thin_check_py(plan["task_folder"]), encoding="utf-8")

    # INPUTS.sha256 (pr-rules rule 6: exact "<64-hex>  <relative POSIX path>")
    sha_lines = []
    for name in sorted(input_names + ["PACKET_SPEC.json"]):
        rel = (task_dir / name).relative_to(repo_root).as_posix()
        digest = hashlib.sha256((task_dir / name).read_bytes()).hexdigest()
        sha_lines.append(f"{digest}  {rel}\n")
    (task_dir / "INPUTS.sha256").write_text("".join(sha_lines), encoding="utf-8")

    readme = (
        f"# Batch enrichment packet: {plan['task_folder']}\n\n"
        f"Built by: {plan['builder_family']} (`{plan['label']}`)\n\n"
        f"- **Observed date:** {plan['observed_date']}\n"
        f"- **Rows applied:** {plan['selected_count']} evidence rows across "
        f"{plan['unique_records_count']} unique records (chunk {plan['chunk_index']}, "
        f"cap {plan['chunk_size']}; {len(plan['archive_rows'])} Wayback archive links).\n"
        f"- **Replay check:** `python3 tasks/{plan['task_folder']}/check.py --captures <outside-cache-dir>`\n"
    )
    (task_dir / "README.md").write_text(readme, encoding="utf-8")
    return task_dir


def verify_task_dir(task_dir: Path, captures_dir: Path | None, repo_root: Path = ROOT,
                    vocab_path: Path = be.VOCAB_PATH) -> list[str]:
    """Independently verify an integrated task directory against data/, rules, and optional captures.

    Returns a list of error strings (empty list == PASS).
    """
    errors: list[str] = []
    spec_path = task_dir / "PACKET_SPEC.json"
    if not spec_path.is_file():
        return [f"missing {spec_path}"]
    spec = json.loads(spec_path.read_text(encoding="utf-8"))

    # 1. INPUTS.sha256 format and digest verification
    inputs_path = task_dir / "INPUTS.sha256"
    listed: set[str] = set()  # files of this folder whose digest is right
    if not inputs_path.is_file():
        errors.append("missing INPUTS.sha256")
    else:
        lines = pr_rules.inputs_entries(inputs_path.read_text(encoding="utf-8"))
        if not lines:
            errors.append("INPUTS.sha256 has no entries")
        for ln in lines:
            m = pr_rules.SHA_LINE.match(ln)
            if not m or not pr_rules.valid_input_path(m.group(2)):
                errors.append(f"malformed INPUTS.sha256 line: {ln!r}")
                continue
            want_sha, rel = m.group(1), m.group(2)
            if not pr_rules.in_store(rel):
                target = repo_root / rel
                if not target.is_file():
                    errors.append(f"INPUTS.sha256 path does not exist: {rel}")
                else:
                    actual = hashlib.sha256(target.read_bytes()).hexdigest()
                    if actual != want_sha:
                        errors.append(f"INPUTS.sha256 digest mismatch for {rel}")
                    elif target.resolve().parent == task_dir.resolve():
                        listed.add(target.name)

    # 2. Load BINDING_PROOF.csv & CLAIMS_CHECKED.csv
    proof_path = task_dir / "BINDING_PROOF.csv"
    claims_path = task_dir / "CLAIMS_CHECKED.csv"
    if not proof_path.is_file() or not claims_path.is_file():
        errors.append("missing BINDING_PROOF.csv or CLAIMS_CHECKED.csv")
        return errors

    proofs_by_id, shape_errs = ceb.load_proof_file(str(proof_path), proof_path.read_bytes())
    errors.extend(shape_errs)
    with claims_path.open(newline="", encoding="utf-8") as fh:
        claims = list(csv.DictReader(fh))

    if len(proofs_by_id) > pr_rules.MAX_EVIDENCE_ROWS:
        errors.append(f"size cap exceeded: {len(proofs_by_id)} > {pr_rules.MAX_EVIDENCE_ROWS}")
    if len(claims) != len(proofs_by_id):
        errors.append(f"CLAIMS_CHECKED count ({len(claims)}) != BINDING_PROOF count ({len(proofs_by_id)})")

    # 3. Load canonical data tables & verify every proof row against live data/
    vocab = be.load_vocab(vocab_path)
    orgs, sites = be.load_atlas_records(repo_root / "data")

    ev_by_id = {}
    for p in sorted((repo_root / "data").glob("evidence_*.csv")):
        with p.open(newline="", encoding="utf-8") as fh:
            for r in csv.DictReader(fh):
                if r["evidence_id"] in proofs_by_id or r["created_by"] == spec.get("created_by"):
                    if r["evidence_id"] in ev_by_id:
                        errors.append(f"{r['evidence_id']} stands twice in data/evidence_*.csv: only one of the rows can be replayed")
                    ev_by_id[r["evidence_id"]] = r
    errors.extend(packet_text_errors(task_dir))
    errors.extend(coverage_errors(task_dir, spec, listed, proofs_by_id, claims, list(ev_by_id.values())))

    arch_by_id = {}
    arch_path = repo_root / "data" / "archive_links.csv"
    if arch_path.is_file():
        with arch_path.open(newline="", encoding="utf-8") as fh:
            for r in csv.DictReader(fh):
                if r["evidence_id"] in proofs_by_id:
                    if r["evidence_id"] in arch_by_id:
                        errors.append(f"{r['evidence_id']} stands twice in data/archive_links.csv")
                    arch_by_id[r["evidence_id"]] = r

    builder_family = ceb.family_of_text(spec.get("builder_family") or "")
    claim_by_eid = {c["evidence_id"]: c for c in claims}

    for eid, (at, pr) in sorted(proofs_by_id.items()):
        ev = ev_by_id.get(eid)
        if not ev:
            errors.append(f"{at}: {eid} absent from data/evidence_*.csv")
            continue
        if pr["record_id"] != ev["record_id"]:
            errors.append(f"{at}: proof record_id {pr['record_id']} != evidence {ev['record_id']}")
        if pr["claim_sha256"] != ceb.claim_sha256(ev):
            errors.append(f"{at}: claim_sha256 mismatch for {eid}")
        if pr["verdict"] != "VERIFIED":
            errors.append(f"{at}: verdict must be VERIFIED, got {pr['verdict']!r}")
        rf = ceb.family_of_text(pr["reader_family"])
        if not builder_family or not rf or builder_family == rf:
            errors.append(f"{at}: builder ({builder_family}) and reader ({rf}) must be distinct known families")

        # Check target record actually carries the claimed vocab value
        table, rid = ev["record_table"], ev["record_id"]
        rec = orgs.get(rid) if table == "organizations" else sites.get(rid)
        if not rec:
            errors.append(f"{at}: target record {table}:{rid} missing")
            continue
        org = rec if table == "organizations" else orgs.get(rec.get("org_id", ""))
        cl = claim_by_eid.get(eid)
        if not cl:
            errors.append(f"{at}: missing CLAIMS_CHECKED row for {eid}")
        else:
            field = cl["field"]
            m_val = re.match(r"[^:]+:\s*([^\s(]+)", ev["claim_detail"])
            if not m_val:
                errors.append(f"{at}: could not parse value from claim_detail")
            else:
                val = m_val.group(1)
                ring = (rec.get("ring_primary") or (org or {}).get("ring_primary") or "").strip()
                if val not in be.allowed_values(field, ring, vocab):
                    errors.append(f"{at}: {field}={val} invalid for ring {ring!r}")
                if val not in be.existing_field_tokens(rec, field):
                    errors.append(f"{at}: target {table}:{rid} missing {field}={val}")

        # Quote length, privacy, and SCHEMA R12/R3c certification edition
        quote = ceb.norm_space(ev["claim_detail"].partition("quote:")[2])
        if len(quote) < 20:
            errors.append(f"{at}: quote under 20 chars")
        pii = be.check_quote_privacy(quote)
        if pii:
            if pii.startswith("manual_review_"):
                errors.append(f"{at}: {eid} ({ev['record_id']}): held for manual review ({pii})")
            else:
                errors.append(f"{at}: privacy violation in quote ({pii})")
        if cl:
            m_val = re.match(r"[^:]+:\s*([^\s(]+)", ev["claim_detail"])
            if cl["field"] == "certifications" and m_val:
                cert_err = be.check_certification_edition(m_val.group(1), quote)
                if cert_err:
                    errors.append(f"{at}: certification edition violation ({cert_err})")

        # Archive link parity for Wayback captures
        cap = pr["capture"]
        m_arch = ceb.ARCHIVE_RE.fullmatch(cap)
        if m_arch:
            arch = arch_by_id.get(eid)
            expected_ref = re.sub(r"(\d{14})id_/", r"\1/", cap, count=1)
            if not arch or arch["archive_ref"] != expected_ref or arch["captured_at"] != pr["capture_date"]:
                errors.append(f"{at}: archive_links.csv row missing or mismatched for {eid}")
        elif not spec.get("allow_live"):
            errors.append(f"{at}: non-Wayback capture without allow_live=true")

        # Optional local capture replay (exact SHA-256 + capture_text offset)
        if captures_dir is not None:
            try:
                raw = be.find_capture_bytes(captures_dir, pr["capture_sha256"])
                start = int(pr["quote_offset"])
                actual = ceb.capture_text(raw)[start:start + len(quote)]
                if actual != quote:
                    errors.append(f"{at}: quote mismatch at offset {start} in capture {pr['capture_sha256'][:12]}")
            except Exception as exc:
                errors.append(f"{at}: capture replay failed: {exc}")

    return errors


def cmd_plan_or_apply(args) -> int:
    repo_root = Path(args.repo_root).resolve()
    captures_dir = be.ensure_outside_repo(Path(args.captures), repo_root)
    packet_dir = Path(args.packet_dir).resolve()
    observed = args.observed_date or dt.date.today().isoformat()
    plan = build_plan(
        packet_dir=packet_dir,
        captures_dir=captures_dir,
        task_folder=args.task_folder,
        label=args.label,
        observed_date=observed,
        builder_family=args.builder_family,
        repo_root=repo_root,
        vocab_path=Path(args.vocab),
        allow_live=args.allow_live,
        chunk_size=args.chunk_size,
        chunk_index=args.chunk_index,
    )
    if args.cmd == "plan":
        print(f"DRY-RUN PLAN OK: {plan['selected_count']} evidence rows across {plan['unique_records_count']} unique records")
        print(f"  Target shards: {sorted(plan['shard_cell_updates'].keys())}")
        print(f"  Evidence shards: {sorted(plan['evidence_by_shard'].keys())}")
        print(f"  Archive links: {len(plan['archive_rows'])} | Task folder: tasks/{plan['task_folder']}/")
        return 0
    task_dir = apply_plan(plan, packet_dir, repo_root=repo_root)
    print(f"APPLIED: {plan['selected_count']} evidence rows across {plan['unique_records_count']} records -> {task_dir}")
    return value_basis.main(["--tree", str(repo_root)])   # data/value_basis.csv is derived: validator V-69 refuses the rows without it


def cmd_verify(args) -> int:
    repo_root = Path(args.repo_root).resolve()
    captures_dir = be.ensure_outside_repo(Path(args.captures), repo_root) if args.captures else None
    errors = verify_task_dir(Path(args.task_dir).resolve(), captures_dir, repo_root=repo_root, vocab_path=Path(args.vocab))
    if errors:
        print(f"VERIFY FAILED ({len(errors)} error(s)):")
        for e in errors[:25]:
            print("  -", e)
        return 1
    mode = "with capture byte/offset replay" if captures_dir else "metadata & data parity only (pass --captures for byte replay)"
    print(f"VERIFY OK ({mode}): {args.task_dir}")
    return 0


def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(description="Reusable Polymer Atlas packet-to-PR integrator and verifier.")
    ap.add_argument("--repo-root", default=str(ROOT))
    ap.add_argument("--vocab", default=str(be.VOCAB_PATH))
    sub = ap.add_subparsers(dest="cmd", required=True)

    for name, help_text in (("plan", "Validate packet and dry-run integration plan (no writes)."),
                            ("apply", "Validate packet and apply changes atomically to data/ and tasks/<folder>/.")):
        p = sub.add_parser(name, help=help_text)
        p.add_argument("--packet-dir", required=True, help="Directory with ADMITTED.csv and READS.csv.")
        p.add_argument("--captures", required=True, help="Capture cache dir (MUST be outside repo).")
        p.add_argument("--task-folder", required=True, help="Target tasks/<folder> name.")
        p.add_argument("--label", required=True, help="created_by label (must include task-folder name).")
        p.add_argument("--builder-family", required=True, help="Model family that built the packet (e.g. google, anthropic, openai).")
        p.add_argument("--observed-date", default="", help="YYYY-MM-DD (default: today).")
        p.add_argument("--chunk-size", type=int, default=pr_rules.MAX_EVIDENCE_ROWS)
        p.add_argument("--chunk-index", type=int, default=0)
        p.add_argument("--allow-live", action="store_true", help="Allow live HTTPS captures (default requires Wayback id_).")
        p.set_defaults(func=cmd_plan_or_apply)

    p_v = sub.add_parser("verify", help="Verify an integrated tasks/<folder>/ packet against data/ and optional captures.")
    p_v.add_argument("--task-dir", required=True)
    p_v.add_argument("--captures", default="", help="Optional capture cache dir (outside repo) for full byte/offset replay.")
    p_v.set_defaults(func=cmd_verify)

    return ap


def main(argv=None) -> int:
    ap = build_parser()
    args = ap.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
