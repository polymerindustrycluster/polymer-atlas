#!/usr/bin/env python3
"""Read-only MCP server (stdio) over the generated Polymer Atlas SQLite database.

The CSVs under data/ are canonical; build/polymer-atlas.db is a generated
artifact (scripts/build_sqlite.py).  This server only ever READS that database:
the connection is opened with ``mode=ro`` + ``PRAGMA query_only=ON``, and the
free-form ``run_select`` tool additionally runs under a SQLite authorizer that
permits nothing but SELECT/READ/FUNCTION.  Changes to the Atlas go through the
AGENTS.md PR / packet workflow, never through this server.

Usage:
    python3 scripts/atlas_mcp_server.py [--db build/polymer-atlas.db]

Register with Claude Code:
    claude mcp add atlas -- python3 scripts/atlas_mcp_server.py

Requires the ``mcp`` package (v2.x: ``mcp.server.mcpserver.MCPServer``) only to
*serve*; the tool functions themselves are plain stdlib and are unit-tested
without it (scripts/test_atlas_mcp_server.py).  stdout carries the MCP
protocol: nothing in this file prints to stdout.
"""
from __future__ import annotations

import argparse
import contextlib
import csv
import datetime as _dt
import re
import sqlite3
import sys
import time
from pathlib import Path
from typing import Any

if __package__:
    from . import atlas, build_sqlite, export_release as release, facts, value_basis
else:
    import atlas
    import build_sqlite
    import facts
    import export_release as release
    import value_basis

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_DB = ROOT / "build" / "polymer-atlas.db"

MAX_RUN_SELECT_ROWS = 1000
RUN_SELECT_TIMEOUT_S = 15.0
MAX_LIMIT = 500

COUNTING_REMINDER = (
    "AGENTS.md §7 (counting honesty): any count you state must name its unit "
    "and filter, e.g. 'Ohio establishments (sites) with operating_status=active', "
    "'Parents with an Ohio footprint', 'Ring 1-2 establishments in PIC-18'. "
    "A bare '900 companies' is a protocol violation. Organizations, sites, "
    "ecosystem entities, programs and people are different units."
)
READ_ONLY_REMINDER = (
    "This server is strictly read-only (SQLite mode=ro, query_only=ON, authorizer "
    "on run_select). Changes to the Atlas go through AGENTS.md's PR/packet "
    "workflow: lanes produce verdict/evidence packets, one integrator writes data/. "
    "Cite the record id, its `sources`, and `as_of` for anything you report."
)
DOC_POINTERS = {
    "schema": "docs/SCHEMA.md (rings, vocabularies, field rules, tiers)",
    "protocol": "AGENTS.md (binding contributor protocol)",
    "queue": "tasks/QUEUE.md",
    "rebuild_db": "python3 scripts/build_sqlite.py  (regenerates build/polymer-atlas.db from data/*.csv)",
}

# Tables an id prefix can resolve to (whitelist -> never interpolate user text).
_ORG_TABLES = ("organizations", "ecosystem")

# People are public professional facts only; return exactly these columns.
PEOPLE_PUBLIC_COLUMNS = (
    "person_id", "full_name", "institution_org_id", "program_org_id", "role",
    "role_as_published", "research_specialties", "public_profile_url",
    "sources", "verification_tier", "last_verified",
)

_DB_PATH: Path = DEFAULT_DB


try:  # mcp 2.x: a ToolError reaches the client verbatim as an isError result
    from mcp.server.mcpserver.exceptions import ToolError as _ToolErrorBase
except ImportError:  # mcp absent/older: the tool functions still work standalone
    _ToolErrorBase = Exception


class AtlasError(ValueError, _ToolErrorBase):
    """User-facing error (bad argument, missing db, rejected SQL).

    Subclasses mcp's ToolError when available so its message is shown to the
    agent (an arbitrary exception's text is withheld by the SDK as a "crash")."""


# --------------------------------------------------------------------------
# Connection / provenance helpers
# --------------------------------------------------------------------------

def configure(db_path: str | Path) -> None:
    """Point the tool functions at a database file (used by main() and tests)."""
    global _DB_PATH
    _DB_PATH = Path(db_path)


def _has_token(col: Any, token: Any) -> int:
    """SQL helper: does the ';'-separated multi-value `col` contain `token`?

    Exact token match (case-insensitive, whitespace-trimmed) -- never substring.
    `token` may itself be ';'-separated, in which case ALL tokens must be present.
    """
    if col is None or token is None:
        return 0
    have = {t.strip().lower() for t in str(col).split(";") if t.strip()}
    want = [t.strip().lower() for t in str(token).split(";") if t.strip()]
    return int(bool(want) and all(t in have for t in want))


def _norm_code(val: Any) -> str:
    """Normalize a standard code (matching lab_finder.norm): lowercase alphanumerics only."""
    return re.sub(r"[^a-z0-9]+", "", str(val or "").lower())


def _connect() -> sqlite3.Connection:
    if not _DB_PATH.exists():
        raise AtlasError(
            f"Atlas database not found at {_DB_PATH}. Run "
            "`python3 scripts/build_sqlite.py` first (it builds build/polymer-atlas.db "
            "from data/*.csv), or pass --db."
        )
    uri = _DB_PATH.resolve().as_uri() + "?mode=ro"
    con = sqlite3.connect(uri, uri=True, check_same_thread=False)
    con.execute("PRAGMA query_only=ON")
    con.row_factory = sqlite3.Row
    con.create_function("has_token", 2, _has_token, deterministic=True)
    con.create_function("norm_code", 1, _norm_code, deterministic=True)
    return con


@contextlib.contextmanager
def _session():
    with contextlib.closing(_connect()) as con:
        con.execute("BEGIN")  # Stamp the same SQLite snapshot as the result, even during a rebuild.
        yield con, _build_stamp(con)


def as_of() -> dict[str, Any]:
    with _session() as (_, stamp):
        return stamp


def _build_stamp(con: sqlite3.Connection) -> dict[str, Any]:
    """Cite the build we actually queried. The checkout is only a freshness check."""
    head = build_sqlite.git_revision(ROOT)
    stamp = {"git_head": head[:8], "note": "git_head identifies the checkout. Cite the database build."}
    rebuild = "Rebuild with `python3 scripts/build_sqlite.py`."
    if not _table_exists(con, "atlas_build"):
        # Keep the existing date key for older clients, explicitly marked as a file date.
        built = _dt.datetime.fromtimestamp(_DB_PATH.stat().st_mtime, _dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        return {**stamp, "status": "legacy", "db_built_utc": built, "cite": "atlas@unknown db@unknown",
                "warning": "No build metadata. db_built_utc is file mtime only. " + rebuild}

    rows = con.execute("SELECT source_sha256, git_revision, builder_sha256, built_utc FROM atlas_build LIMIT 2").fetchall()
    if len(rows) != 1:
        raise AtlasError("Expected one database build stamp. " + rebuild)
    digest, revision, code, built = rows[0]
    changed = []
    try:
        if build_sqlite.source_digest(ROOT / "data") != digest:
            changed.append("data")
        if not facts.is_current(ROOT / "data"):
            changed.append("facts")
        if build_sqlite.builder_digest() != code:
            changed.append("builder")
        verified = True
    except OSError:
        verified = False
    if "unknown" in (revision, head):
        verified = False
    elif head != revision:
        changed.append("git revision")
    stamp.update(build_revision=revision, source_sha256=digest, builder_sha256=code, db_built_utc=built,
                 cite=f"atlas@{revision} db@{built} sha256:{digest}", status="current")
    if changed:
        stamp.update(status="stale", warning="Build differs from checkout (" + ", ".join(changed) + "). " + rebuild)
    elif not verified:
        stamp.update(status="unverified", warning="Cannot verify all build inputs or git revisions. " + rebuild)
    return stamp


def _wrap(stamp: dict[str, Any], result: dict[str, Any]) -> dict[str, Any]:
    result["as_of"] = stamp
    return result


def _rows(con: sqlite3.Connection, sql: str, params: tuple | list = ()) -> list[dict[str, Any]]:
    return [dict(r) for r in con.execute(sql, params).fetchall()]


def _one(con: sqlite3.Connection, sql: str, params: tuple | list = ()) -> dict[str, Any] | None:
    r = con.execute(sql, params).fetchone()
    return dict(r) if r else None


def _like_escape(s: str) -> str:
    return s.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


def _limit(n: Any, default: int, cap: int = MAX_LIMIT) -> int:
    try:
        n = int(n)
    except (TypeError, ValueError):
        n = default
    return max(1, min(n, cap))


def _s(v: Any) -> str | None:
    """Normalize an optional string filter: strip; empty -> None."""
    if v is None:
        return None
    v = str(v).strip()
    return v or None


def _table_exists(con: sqlite3.Connection, name: str) -> bool:
    return con.execute(
        "SELECT 1 FROM sqlite_master WHERE name=? AND type IN ('table','view')", (name,)
    ).fetchone() is not None


# --------------------------------------------------------------------------
# Tools
# --------------------------------------------------------------------------

def search_organizations(
    query: str,
    state: str | None = None,
    ring: str | int | None = None,
    limit: int = 25,
    include_ecosystem: bool = False,
) -> dict[str, Any]:
    """Search parent organizations by legal_name / trade_names (case-insensitive
    substring); a query that looks like a domain (contains '.', no spaces) also
    matches `website`. `state` filters HQ state (2-letter); `ring` filters
    ring_primary ('1'-'5'). Set include_ecosystem=True to also search Ring 5
    ecosystem entities (schools, associations, EDOs). Returns one row per
    ORGANIZATION (parent), not per site."""
    q = _s(query)
    if not q:
        raise AtlasError("query is required")
    state, ring_s = _s(state), _s(ring)
    limit = _limit(limit, 25)
    pat = f"%{_like_escape(q.lower())}%"
    domainish = "." in q and " " not in q

    def build(table: str) -> tuple[str, list[Any]]:
        has_trade = table == "organizations"
        cols = (
            "org_id, legal_name, " + ("trade_names" if has_trade else "NULL AS trade_names")
            + ", city AS hq_city, state AS hq_state, '5' AS ring_primary, "
              "verification_tier, status, website, NULL AS parent_org_id"
        ) if table == "ecosystem" else (
            "org_id, legal_name, trade_names, hq_city, hq_state, ring_primary, "
            "verification_tier, status, website, parent_org_id"
        )
        conds = ["(lower(legal_name) LIKE ? ESCAPE '\\'"]
        params: list[Any] = [pat]
        if has_trade:
            conds[0] += " OR lower(trade_names) LIKE ? ESCAPE '\\'"
            params.append(pat)
        if domainish:
            conds[0] += " OR lower(website) LIKE ? ESCAPE '\\'"
            params.append(pat)
        conds[0] += ")"
        if state:
            conds.append(("hq_state" if has_trade else "state") + " = ?")
            params.append(state.upper())
        if ring_s and has_trade:
            conds.append("ring_primary = ?")
            params.append(ring_s)
        elif ring_s and ring_s != "5":
            conds.append("0")  # ecosystem entities are Ring 5 only
        sql = f"SELECT '{table}' AS record_table, {cols} FROM {table} WHERE " + " AND ".join(conds)
        return sql, params

    with _session() as (con, stamp):
        sql, params = build("organizations")
        if include_ecosystem and _table_exists(con, "ecosystem"):
            sql2, params2 = build("ecosystem")
            sql, params = f"{sql} UNION ALL {sql2}", params + params2
        qlow = q.lower()
        full = (
            f"SELECT * FROM ({sql}) ORDER BY (lower(legal_name) = ?) DESC, "
            "(lower(legal_name) LIKE ? ESCAPE '\\') DESC, legal_name, org_id"
        )
        total = con.execute(f"SELECT count(*) FROM ({sql})", params).fetchone()[0]
        rows = _rows(con, full + " LIMIT ?", params + [qlow, f"{_like_escape(qlow)}%", limit])
    return _wrap(stamp, {
        "unit": "organizations (parent records; not sites)" + (" + ecosystem entities" if include_ecosystem else ""),
        "filters": {"query": q, "state": state, "ring_primary": ring_s, "include_ecosystem": include_ecosystem},
        "total_matching": total,
        "returned": len(rows),
        "rows": rows,
    })


# id prefix -> (table, id column)
_ID_TABLES = {
    "SITE-": ("sites", "site_id"),
    "PROG-": ("programs", "program_id"),
    "PERSON-": ("people", "person_id"),
    "EVD-": ("evidence", "evidence_id"),
    "FCT-": ("evidence", "evidence_id"),
    "EVT-": ("events", "event_id"),
    "REL-": ("relationships", "relationship_id"),
    "CAP-": ("site_capabilities", "capability_id"),
    "EQP-": ("equipment", "equipment_id"),
    "TST-": ("test_methods", "method_id"),
    "LTO-": ("lab_test_offerings", "offering_id"),
    "LAC-": ("lab_accreditations", "accreditation_id"),
}
_ORG_SUMMARY_COLS = "org_id, legal_name, hq_city, hq_state, ring_primary, verification_tier, status, website"
_EVIDENCE_CAP = 100
_CHILD_CAP = 200


def _org_summary(con: sqlite3.Connection, org_id: str | None) -> dict[str, Any] | None:
    if not org_id:
        return None
    r = _one(con, f"SELECT 'organizations' AS record_table, {_ORG_SUMMARY_COLS} FROM organizations WHERE org_id=?", (org_id,))
    if r:
        return r
    return _one(
        con,
        "SELECT 'ecosystem' AS record_table, org_id, legal_name, city AS hq_city, state AS hq_state, "
        "'5' AS ring_primary, verification_tier, status, website FROM ecosystem WHERE org_id=?",
        (org_id,),
    )


def _review_holds(con):
    """A legacy DB can predate a correction. Never let either source lift the other's hold."""
    held = set()
    if not _table_exists(con, "site_capabilities"):
        return held
    try:
        fields, rows = release.read_csv(ROOT / "data/site_capabilities.csv")
        atlas.check_capability_columns(fields)
        if not rows:
            raise ValueError("empty capability register")
        if "review_status" in {r[1] for r in con.execute("PRAGMA table_info(site_capabilities)")}:
            # Only the builder maps an empty CSV status to SQL NULL.
            for record in con.execute("SELECT * FROM site_capabilities"):
                row = dict(record)
                if row["review_status"] is None:
                    row["review_status"] = ""
                rows.append(row)
        for row in rows:
            if atlas.capability_held(row):
                held.add(row["capability_id"])
                held.add((row["site_id"], row["capability_type"], row["term"]))
    except (OSError, ValueError, csv.Error, sqlite3.Error) as exc:
        raise AtlasError("Cannot verify capability review holds. Check the canonical data and rebuild.") from exc
    return held


def _display_rules(con, stamp, *, capabilities=False):
    """Apply §4.24 before SQL counts and limits. Raw research SQL stays separate."""
    has_basis = _table_exists(con, "value_basis")
    keys = set()
    if has_basis:
        keys = value_basis.withheld_keys(con.execute("SELECT * FROM value_basis WHERE basis=?", (value_basis.WITHHELD,)))
    if not has_basis or stamp["status"] != "current":
        # An older snapshot may predate a hold. Honor both sets when a checkout is available.
        local = ROOT / "data/value_basis.csv"
        if local.is_file():
            keys.update(value_basis.withheld_keys(value_basis.read_csv(local)))
        elif not has_basis:
            raise AtlasError("Cannot check withheld values. Rebuild with scripts/build_sqlite.py.")

    def visible_tag(site_id, field, cell):
        row = {"site_id": site_id, field: cell}
        value_basis.strip_withheld([row], "sites", "site_id", keys)
        return row[field] or None

    con.create_function("visible_tag", 3, visible_tag, deterministic=True)
    if not capabilities:
        return keys
    holds = _review_holds(con)

    def excluded(cid, sid, kind, term):
        return cid in holds or (sid, kind, term) in holds or release.capability_withheld(sid, kind, term, keys)

    con.create_function("capability_withheld", 4, excluded, deterministic=True)
    return keys


def _display_record(con, result, keys):
    table, row = result["record_table"], result["record"]
    if table in ("organizations", "sites"):
        id_col = "org_id" if table == "organizations" else "site_id"
        value_basis.strip_withheld([row], table, id_col, keys)
        for field in (*value_basis.FIELDS, "materials"):
            if row.get(field) == "":
                row[field] = None  # Match the release database when every token is held.
    evidence = [row] if table == "evidence" else result.get("evidence", {}).get("rows", [])
    value_basis.strip_withheld(evidence, "evidence", "evidence_id")
    if not keys:
        return
    owners = dict(con.execute("SELECT site_id, org_id FROM sites")) if table in ("organizations", "evidence") else {}
    if table in ("organizations", "sites", "site_capabilities"):
        subject = "organizations" if table == "organizations" else "sites"
        rid = row["org_id" if subject == "organizations" else "site_id"]
        for col in ("notes", "processes_other_note", "description_1line"):
            if row.get(col) and release.evidence_names_withheld(subject, rid, row[col], keys, owners):
                row[col] = None
    for item in evidence:
        for col in ("claim_detail", "notes"):
            if release.evidence_names_withheld(item["record_table"], item["record_id"], item.get(col), keys, owners):
                item[col] = release.WITHHELD


def _evidence_for(con: sqlite3.Connection, table: str, record_id: str) -> dict[str, Any]:
    if not _table_exists(con, "evidence"):
        return {"total": 0, "rows": []}
    where = "record_table=? AND record_id=?"
    total = con.execute(f"SELECT count(*) FROM evidence WHERE {where}", (table, record_id)).fetchone()[0]
    rows = _rows(con, f"SELECT * FROM evidence WHERE {where} ORDER BY evidence_id LIMIT ?", (table, record_id, _EVIDENCE_CAP))
    return {"total": total, "returned": len(rows), "rows": rows}


def _people_rows(con: sqlite3.Connection, where: str, params: list[Any], limit: int) -> list[dict[str, Any]]:
    cols = ", ".join(f"p.{c}" for c in PEOPLE_PUBLIC_COLUMNS)
    return _rows(
        con,
        f"SELECT {cols} FROM people p WHERE {where} ORDER BY p.person_id LIMIT ?",
        params + [limit],
    )


def get_record(record_id: str) -> dict[str, Any]:
    """Fetch one record by id -- ORG-######, SITE-######, PROG-######,
    PERSON-######, EVD-######, EVT-######, REL-######, CAP-######, EQP-######,
    TST-######, LTO-######, or LAC-###### -- with its linked context.
    Excludes held processes, materials and markets (SCHEMA §4.24).
    Related lists are capped and report totals."""
    rid = _s(record_id)
    if not rid:
        raise AtlasError("record_id is required")
    rid = rid.upper()
    with _session() as (con, stamp):
        keys = _display_rules(con, stamp, capabilities=rid.startswith(("ORG-", "SITE-", "CAP-")))
        if rid.startswith("ORG-"):
            out = _get_org(con, rid)
        else:
            prefix = next((p for p in _ID_TABLES if rid.startswith(p)), None)
            if prefix is None:
                raise AtlasError(
                    "Unrecognized id. Expected ORG-, SITE-, PROG-, PERSON-, EVD-, EVT-, REL-, CAP-, EQP-, TST-, LTO- or LAC- prefix."
                )
            table, idcol = _ID_TABLES[prefix]
            if not _table_exists(con, table):
                raise AtlasError(f"table {table!r} is not present in this database")
            out = _get_other(con, table, idcol, rid)
        _display_record(con, out, keys)
    return _wrap(stamp, out)


def _get_org(con: sqlite3.Connection, rid: str) -> dict[str, Any]:
    for table in _ORG_TABLES:
        if not _table_exists(con, table):
            continue
        row = _one(con, f"SELECT * FROM {table} WHERE org_id=?", (rid,))
        if row:
            break
    else:
        raise AtlasError(f"{rid} not found in organizations or ecosystem")
    out: dict[str, Any] = {"record_table": table, "record": row}
    if table == "organizations":
        out["parent"] = _org_summary(con, row.get("parent_org_id"))
        out["successor"] = _org_summary(con, row.get("successor_org_id"))
        kids = _rows(con, f"SELECT {_ORG_SUMMARY_COLS} FROM organizations WHERE parent_org_id=? ORDER BY org_id LIMIT ?", (rid, _CHILD_CAP))
        out["children"] = kids
        n_sites = con.execute("SELECT count(*) FROM sites WHERE org_id=?", (rid,)).fetchone()[0]
        out["sites_total"] = n_sites
        out["sites"] = _rows(
            con,
            "SELECT site_id, site_name, site_type, street_address, city, state, county, zip, "
            "ring_primary, naics_primary, operating_status, verification_tier "
            "FROM sites WHERE org_id=? ORDER BY site_id LIMIT ?", (rid, _CHILD_CAP))
        if _table_exists(con, "org_capability_rollup"):
            out["capability_rollup"] = _rows(
                con, "SELECT capability_type, term, count(DISTINCT site_id) AS site_count, "
                     "max(observed_date) AS latest_observed_date FROM site_capabilities "
                     "WHERE org_id=? AND coalesce(withdrawn_date, '')='' "
                     "AND NOT capability_withheld(capability_id, site_id, capability_type, term) "
                     "GROUP BY capability_type, term ORDER BY capability_type, term", (rid,))
    else:  # ecosystem
        out["parent_institution"] = _org_summary(con, row.get("parent_institution_org_id"))
        if _table_exists(con, "programs"):
            out["programs"] = _rows(
                con, "SELECT program_id, program_name, program_type, level, status, verification_tier "
                     "FROM programs WHERE institution_org_id=? ORDER BY program_id LIMIT ?", (rid, _CHILD_CAP))
        if _table_exists(con, "people"):
            out["people_total"] = con.execute(
                "SELECT count(*) FROM people WHERE institution_org_id=?", (rid,)).fetchone()[0]
            out["people"] = _people_rows(con, "p.institution_org_id=?", [rid], _CHILD_CAP)
    out["evidence"] = _evidence_for(con, table, rid)
    if _table_exists(con, "relationships"):
        out["relationships"] = _rows(
            con,
            "SELECT relationship_id, from_org_id, relationship_type, to_org_id, effective_from, "
            "effective_to, basis, source_ref FROM relationships "
            "WHERE from_org_id=? OR to_org_id=? ORDER BY relationship_id LIMIT ?",
            (rid, rid, _CHILD_CAP))
    if _table_exists(con, "registry_links"):
        out["registry_links"] = _rows(
            con, "SELECT registry, registry_id, match_basis, as_of FROM registry_links "
                 "WHERE org_id=? ORDER BY registry, registry_id", (rid,))
    if _table_exists(con, "event_participation"):
        out["event_participation"] = _rows(
            con, "SELECT participation_id, event_id, edition_year, role, verification_tier "
                 "FROM event_participation WHERE org_id=? ORDER BY edition_year DESC, participation_id LIMIT ?",
            (rid, _CHILD_CAP))
    return out


def _get_other(con: sqlite3.Connection, table: str, idcol: str, rid: str) -> dict[str, Any]:
    if table == "people":  # public professional facts only: explicit column list
        row = _one(con, f"SELECT {', '.join(PEOPLE_PUBLIC_COLUMNS)} FROM people WHERE person_id=?", (rid,))
    elif table == "site_capabilities":
        row = _one(con, "SELECT * FROM site_capabilities WHERE capability_id=? "
                        "AND NOT capability_withheld(capability_id, site_id, capability_type, term)", (rid,))
    else:
        row = _one(con, f"SELECT * FROM {table} WHERE {idcol}=?", (rid,))
    if not row:
        raise AtlasError(f"{rid} not found in {table}")
    out: dict[str, Any] = {"record_table": table, "record": row}
    if table == "sites":
        out["organization"] = _org_summary(con, row.get("org_id"))
        if _table_exists(con, "site_capabilities"):
            out["capabilities"] = _rows(
                con, "SELECT capability_id, capability_type, term, provenance, source_ref, observed_date, withdrawn_date "
                     "FROM site_capabilities WHERE site_id=? AND NOT capability_withheld(capability_id, site_id, capability_type, term) "
                     "ORDER BY capability_type, term", (rid,))
    elif table == "programs":
        out["institution"] = _org_summary(con, row.get("institution_org_id"))
        if _table_exists(con, "people"):
            out["people"] = _people_rows(con, "p.program_org_id=?", [rid], _CHILD_CAP)
    elif table == "people":
        out["institution"] = _org_summary(con, row.get("institution_org_id"))
        if row.get("program_org_id") and _table_exists(con, "programs"):
            out["program"] = _one(con, "SELECT program_id, program_name, program_type, level, status FROM programs WHERE program_id=?",
                                  (row["program_org_id"],))
    elif table == "evidence":
        rt, rr = row.get("record_table"), row.get("record_id")
        if rt in _ORG_TABLES:
            out["subject"] = _org_summary(con, rr)
        elif rt == "sites":
            out["subject"] = _one(con, "SELECT site_id, org_id, site_name, city, state, operating_status FROM sites WHERE site_id=?", (rr,))
        elif rt == "programs":
            out["subject"] = _one(con, "SELECT program_id, institution_org_id, program_name FROM programs WHERE program_id=?", (rr,))
    elif table == "events":
        if _table_exists(con, "event_participation"):
            out["participation_total"] = con.execute(
                "SELECT count(*) FROM event_participation WHERE event_id=?", (rid,)).fetchone()[0]
        out["organizer"] = _org_summary(con, row.get("organizer_org_id"))
    elif table == "relationships":
        out["from_org"] = _org_summary(con, row.get("from_org_id"))
        out["to_org"] = _org_summary(con, row.get("to_org_id"))
    elif table == "site_capabilities":
        out["site"] = _one(con, "SELECT site_id, org_id, site_name, city, state, operating_status FROM sites WHERE site_id=?", (row.get("site_id"),))
        out["organization"] = _org_summary(con, row.get("org_id"))
    elif table == "equipment":
        out["host"] = _org_summary(con, row.get("host_org_id"))
        if row.get("site_id") and _table_exists(con, "sites"):
            out["site"] = _one(con, "SELECT site_id, org_id, site_name, city, state, operating_status FROM sites WHERE site_id=?", (row["site_id"],))
        if row.get("program_id") and _table_exists(con, "programs"):
            out["program"] = _one(con, "SELECT program_id, institution_org_id, program_name FROM programs WHERE program_id=?", (row["program_id"],))
    elif table == "test_methods":
        if _table_exists(con, "lab_test_offerings"):
            out["live_offerings_total"] = con.execute(
                "SELECT count(*) FROM lab_test_offerings WHERE method_id=? AND coalesce(withdrawn_date, '')=''", (rid,)
            ).fetchone()[0]
        if _table_exists(con, "accreditation_scope_methods") and _table_exists(con, "lab_accreditations"):
            out["live_accredited_scopes_total"] = con.execute(
                "SELECT count(*) FROM accreditation_scope_methods sm "
                "JOIN lab_accreditations a ON a.accreditation_id = sm.accreditation_id "
                "WHERE sm.method_id=? AND coalesce(a.withdrawn_date, '')=''", (rid,)
            ).fetchone()[0]
    elif table == "lab_test_offerings":
        out["host"] = _org_summary(con, row.get("host_org_id"))
        if row.get("method_id") and _table_exists(con, "test_methods"):
            out["method"] = _one(con, "SELECT method_id, standard_code, name, family, aliases FROM test_methods WHERE method_id=?", (row["method_id"],))
        if row.get("site_id") and _table_exists(con, "sites"):
            out["site"] = _one(con, "SELECT site_id, org_id, site_name, city, state, operating_status FROM sites WHERE site_id=?", (row["site_id"],))
        if row.get("equipment_id") and _table_exists(con, "equipment"):
            out["equipment"] = _one(con, "SELECT equipment_id, name, equipment_class, access_mode FROM equipment WHERE equipment_id=?", (row["equipment_id"],))
    elif table == "lab_accreditations":
        if row.get("site_id") and _table_exists(con, "sites"):
            s = _one(con, "SELECT site_id, org_id, site_name, city, state, operating_status FROM sites WHERE site_id=?", (row["site_id"],))
            out["site"] = s
            if s:
                out["organization"] = _org_summary(con, s.get("org_id"))
        if _table_exists(con, "accreditation_scope_methods") and _table_exists(con, "test_methods"):
            out["scope_methods_total"] = con.execute(
                "SELECT count(*) FROM accreditation_scope_methods WHERE accreditation_id=?", (rid,)
            ).fetchone()[0]
            out["scope_methods"] = _rows(
                con,
                "SELECT sm.scope_method_id, sm.method_id, tm.standard_code, tm.name AS method_name, "
                "sm.material, sm.restrictions, sm.page FROM accreditation_scope_methods sm "
                "LEFT JOIN test_methods tm ON tm.method_id = sm.method_id "
                "WHERE sm.accreditation_id=? ORDER BY sm.scope_method_id LIMIT ?",
                (rid, _CHILD_CAP),
            )
    if table in ("sites", "programs", "people"):
        out["evidence"] = _evidence_for(con, table, rid)
    return out


def find_sites(
    state: str | None = None,
    county: str | None = None,
    naics_prefix: str | None = None,
    process: str | None = None,
    material: str | None = None,
    ring: str | int | None = None,
    operating_status: str | None = "active",
    limit: int = 50,
) -> dict[str, Any]:
    """Find establishments (SITES -- the unit PIC maps and counts). `state`
    2-letter; `county` name (case-insensitive, 'County' suffix optional);
    `naics_prefix` digits (site naics_primary starts with it); `process` /
    `material` match the ';'-separated multi-value columns by exact TOKEN
    (case-insensitive), never substring -- pass 'a;b' to require ALL tokens;
    `ring` matches the site's ring_primary, falling back to the operating org's
    when the site's is blank; `operating_status` defaults to 'active' (pass
    'any' or null for all statuses). Only tags present at site level match;
    a site with no process/material tags is never returned for those filters.
    Held processes and materials are excluded before filtering and counting. Returns
    total_matching (unit = sites) plus up to `limit` rows."""
    state, county = _s(state), _s(county)
    naics, process, material = _s(naics_prefix), _s(process), _s(material)
    ring_s, status = _s(ring), _s(operating_status)
    limit = _limit(limit, 50)
    conds, params = [], []
    if state:
        conds.append("s.state = ?"); params.append(state.upper())
    if county:
        c = re.sub(r"\s+county$", "", county, flags=re.I).lower()
        conds.append("lower(s.county) = ?"); params.append(c)
    if naics:
        if not naics.isdigit():
            raise AtlasError("naics_prefix must be digits only")
        conds.append("s.naics_primary LIKE ?"); params.append(naics + "%")
    if process:
        conds.append("has_token(visible_tag(s.site_id, 'processes', s.processes), ?)"); params.append(process)
    if material:
        conds.append("has_token(visible_tag(s.site_id, 'materials', s.materials), ?)"); params.append(material)
    if ring_s:
        conds.append("COALESCE(s.ring_primary, o.ring_primary) = ?"); params.append(ring_s)
    if status and status.lower() != "any":
        conds.append("s.operating_status = ?"); params.append(status)
    where = (" WHERE " + " AND ".join(conds)) if conds else ""
    frm = "FROM sites s LEFT JOIN organizations o ON o.org_id = s.org_id"
    with _session() as (con, stamp):
        _display_rules(con, stamp)
        total = con.execute(f"SELECT count(*) {frm}{where}", params).fetchone()[0]
        rows = _rows(
            con,
            "SELECT s.site_id, s.org_id, o.legal_name AS org_name, s.site_name, s.site_type, "
            "s.street_address, s.city, s.state, s.county, s.naics_primary, "
            "COALESCE(s.ring_primary, o.ring_primary) AS ring_primary, "
            "visible_tag(s.site_id, 'processes', s.processes) AS processes, "
            "visible_tag(s.site_id, 'materials', s.materials) AS materials, "
            "s.operating_status, s.verification_tier "
            f"{frm}{where} ORDER BY s.state, s.county, s.site_id LIMIT ?",
            params + [limit])
    return _wrap(stamp, {
        "unit": "sites (establishments; not companies)",
        "filters": {"state": state, "county": county, "naics_prefix": naics, "process": process,
                    "material": material, "ring": ring_s, "operating_status": status},
        "total_matching": total,
        "returned": len(rows),
        "rows": rows,
    })


def find_capabilities(
    term: str,
    state: str | None = None,
    limit: int = 50,
    include_withdrawn: bool = False,
) -> dict[str, Any]:
    """Search site-level capability records (site_capabilities: process /
    material / product_form tags with provenance) by term (case-insensitive
    substring of the controlled `term`), joined to the site and operating
    organization. `state` filters the site's state. Withdrawn capabilities are
    excluded unless include_withdrawn=True. Withheld terms and review holds stay hidden.
    Unit = capability records (site x term). distinct_sites_matching counts sites."""
    t = _s(term)
    if not t:
        raise AtlasError("term is required")
    state = _s(state)
    limit = _limit(limit, 50)
    conds = ["lower(c.term) LIKE ? ESCAPE '\\'"]
    params: list[Any] = [f"%{_like_escape(t.lower())}%"]
    if state:
        conds.append("s.state = ?"); params.append(state.upper())
    conds.append("NOT capability_withheld(c.capability_id, c.site_id, c.capability_type, c.term)")
    if not include_withdrawn:
        conds.append("c.withdrawn_date IS NULL")
    where = " WHERE " + " AND ".join(conds)
    frm = ("FROM site_capabilities c LEFT JOIN sites s ON s.site_id = c.site_id "
           "LEFT JOIN organizations o ON o.org_id = COALESCE(c.org_id, s.org_id)")
    with _session() as (con, stamp):
        _display_rules(con, stamp, capabilities=True)
        total = con.execute(f"SELECT count(*) {frm}{where}", params).fetchone()[0]
        distinct_sites = con.execute(f"SELECT count(DISTINCT c.site_id) {frm}{where}", params).fetchone()[0]
        rows = _rows(
            con,
            "SELECT c.capability_id, c.capability_type, c.term, c.provenance, c.source_ref, c.observed_date, "
            "c.withdrawn_date, c.site_id, s.site_name, s.city, s.state, s.county, s.operating_status, "
            "COALESCE(c.org_id, s.org_id) AS org_id, o.legal_name AS org_name "
            f"{frm}{where} ORDER BY s.state, c.term, c.capability_id LIMIT ?",
            params + [limit])
    return _wrap(stamp, {
        "unit": "capability records (site x term); distinct_sites counts sites",
        "filters": {"term": t, "state": state, "include_withdrawn": include_withdrawn},
        "total_matching": total,
        "distinct_sites_matching": distinct_sites,
        "returned": len(rows),
        "rows": rows,
    })


def find_programs(query: str | None = None, state: str | None = None, limit: int = 25) -> dict[str, Any]:
    """Find academic / training programs (programs table, joined to the
    institution's name). `query` is a case-insensitive substring over program
    name, department, description, research areas, specialty processes /
    materials and institution name. `state` filters the program's state."""
    q, state = _s(query), _s(state)
    limit = _limit(limit, 25)
    conds, params = [], []
    if q:
        pat = f"%{_like_escape(q.lower())}%"
        fields = ["program_name", "unit_department", "description_1line", "research_areas",
                  "specialty_processes", "specialty_materials", "institution_name"]
        conds.append("(" + " OR ".join(f"lower(coalesce({f}, '')) LIKE ? ESCAPE '\\'" for f in fields) + ")")
        params += [pat] * len(fields)
    if state:
        conds.append("state = ?"); params.append(state.upper())
    where = (" WHERE " + " AND ".join(conds)) if conds else ""
    with _session() as (con, stamp):
        total = con.execute(f"SELECT count(*) FROM institution_programs{where}", params).fetchone()[0]
        rows = _rows(
            con,
            "SELECT program_id, institution_org_id, institution_name, program_name, program_type, level, "
            "credential_types, unit_department, city, state, county, specialty_processes, specialty_materials, "
            "research_areas, admissions_status, status, url, sources, verification_tier, last_verified "
            f"FROM institution_programs{where} ORDER BY state, institution_name, program_name LIMIT ?",
            params + [limit])
    return _wrap(stamp, {
        "unit": "programs (not institutions, not people)",
        "filters": {"query": q, "state": state},
        "total_matching": total, "returned": len(rows), "rows": rows,
    })


def find_people(specialty: str | None = None, institution: str | None = None, limit: int = 25) -> dict[str, Any]:
    """Find professors / federal-lab research staff. Public professional facts
    only (name, institution, role, specialties, public profile URL, sources) --
    exactly the people.csv columns, nothing else. `specialty` matches the
    ';'-separated research_specialties by exact token ('a;b' = all required);
    `institution` is an ORG id (exact) or a case-insensitive substring of the
    institution name. Unit = people records."""
    spec, inst = _s(specialty), _s(institution)
    limit = _limit(limit, 25)
    conds, params = [], []
    if spec:
        conds.append("has_token(p.research_specialties, ?)"); params.append(spec)
    if inst:
        if inst.upper().startswith("ORG-"):
            conds.append("p.institution_org_id = ?"); params.append(inst.upper())
        else:
            conds.append("lower(coalesce(i.legal_name, '')) LIKE ? ESCAPE '\\'")
            params.append(f"%{_like_escape(inst.lower())}%")
    where = (" WHERE " + " AND ".join(conds)) if conds else ""
    frm = ("FROM people p LEFT JOIN (SELECT org_id, legal_name FROM organizations "
           "UNION ALL SELECT org_id, legal_name FROM ecosystem) i ON i.org_id = p.institution_org_id")
    cols = ", ".join(f"p.{c}" for c in PEOPLE_PUBLIC_COLUMNS)
    with _session() as (con, stamp):
        total = con.execute(f"SELECT count(*) {frm}{where}", params).fetchone()[0]
        rows = _rows(con, f"SELECT {cols}, i.legal_name AS institution_name {frm}{where} "
                          "ORDER BY p.institution_org_id, p.full_name LIMIT ?", params + [limit])
    return _wrap(stamp, {
        "unit": "people records (public professional facts only)",
        "filters": {"specialty": spec, "institution": inst},
        "total_matching": total, "returned": len(rows), "rows": rows,
    })


_HOSTS_SQL = (
    "(SELECT org_id, legal_name, hq_city AS host_city, hq_state AS host_state, website FROM organizations "
    "UNION ALL SELECT org_id, legal_name, city AS host_city, state AS host_state, website FROM ecosystem)"
)


def find_lab_offerings(
    query: str | None = None,
    method: str | None = None,
    family: str | None = None,
    state: str | None = None,
    access_mode: str | None = None,
    accredited_only: bool = False,
    include_withdrawn: bool = False,
    limit: int = 50,
) -> dict[str, Any]:
    """Search Lab Finder test offerings (`lab_test_offerings` joined to `test_methods`,
    host organization/ecosystem, optional site/program, and non-withdrawn exact-site
    accreditation scope counts; SCHEMA §4.25). Offerings are never inferred from
    accreditation scopes alone. A scope match requires an explicit non-empty matching
    `site_id` (owned by `host_org_id`) and exact `method_id`; blank, unknown, or
    mismatched `site_id` yields `live_accreditation_count=0` and is excluded by
    `accredited_only=True`. Scope restrictions and dates (`scope_date`, `valid_to`,
    `observed_date`) stay separate on `lab_accreditations` / `accreditation_scope_methods`
    (use `find_lab_accreditations` or `get_record("LAC-...")`); a match does not confirm
    current accreditation status.
    `method` matches exact `TST-######` or normalized standard code substring (e.g.
    'ASTM D638' or 'D 638'); `query` searches method code, name, aliases, material,
    restrictions and host name; `family` matches method family; `state` filters
    2-letter site/program/host state; `access_mode` filters exact mode (e.g.
    'fee_for_service'). Withdrawn offerings are excluded unless include_withdrawn=True.
    Unit = lab test offerings (host x method rows); distinct_hosts_matching counts hosts."""
    q, meth, fam = _s(query), _s(method), _s(family)
    st, mode = _s(state), _s(access_mode)
    limit = _limit(limit, 50)
    with _session() as (con, stamp):
        for req in ("lab_test_offerings", "test_methods"):
            if not _table_exists(con, req):
                raise AtlasError(f"table {req!r} is not present in this database. Rebuild with `python3 scripts/build_sqlite.py`.")
        has_acc = _table_exists(con, "lab_accreditations") and _table_exists(con, "accreditation_scope_methods")
        if accredited_only and not has_acc:
            raise AtlasError("lab_accreditations tables are not present in this database.")

        # Require explicit non-empty exact site_id (owned by host_org_id) and method_id;
        # never infer site accreditation from another site of the same host (SCHEMA §4.25).
        acc_expr = (
            "(SELECT count(DISTINCT a.accreditation_id) FROM lab_accreditations a "
            "JOIN accreditation_scope_methods sm ON sm.accreditation_id = a.accreditation_id "
            "JOIN sites asite ON asite.site_id = a.site_id "
            "WHERE coalesce(trim(l.method_id), '') != '' "
            "AND sm.method_id = l.method_id "
            "AND coalesce(trim(a.withdrawn_date), '') = '' "
            "AND coalesce(trim(l.site_id), '') != '' "
            "AND a.site_id = l.site_id "
            "AND asite.org_id = l.host_org_id)"
        ) if has_acc else "0"

        conds, params = [], []
        if not include_withdrawn:
            conds.append("coalesce(l.withdrawn_date, '') = ''")
        if meth:
            if meth.upper().startswith("TST-"):
                conds.append("l.method_id = ?"); params.append(meth.upper())
            else:
                nc = _norm_code(meth)
                if not nc:
                    raise AtlasError("method filter contains no alphanumeric characters")
                conds.append("norm_code(tm.standard_code) LIKE ? ESCAPE '\\'")
                params.append(f"%{_like_escape(nc)}%")
        if q:
            pat = f"%{_like_escape(q.lower())}%"
            fields = ["tm.standard_code", "tm.name", "tm.aliases", "l.material", "l.restrictions", "h.legal_name"]
            conds.append("(" + " OR ".join(f"lower(coalesce({f}, '')) LIKE ? ESCAPE '\\'" for f in fields) + ")")
            params += [pat] * len(fields)
        if fam:
            conds.append("lower(coalesce(tm.family, '')) LIKE ? ESCAPE '\\'")
            params.append(f"%{_like_escape(fam.lower())}%")
        if st:
            conds.append("upper(coalesce(s.state, pr.state, h.host_state, '')) = ?")
            params.append(st.upper())
        if mode:
            conds.append("lower(coalesce(l.access_mode, '')) = ?")
            params.append(mode.lower())
        if accredited_only:
            conds.append(f"{acc_expr} > 0")

        where = (" WHERE " + " AND ".join(conds)) if conds else ""
        frm = (
            "FROM lab_test_offerings l "
            "JOIN test_methods tm ON tm.method_id = l.method_id "
            f"LEFT JOIN {_HOSTS_SQL} h ON h.org_id = l.host_org_id "
            "LEFT JOIN sites s ON s.site_id = l.site_id "
            "LEFT JOIN programs pr ON pr.program_id = l.program_id"
        )
        total = con.execute(f"SELECT count(*) {frm}{where}", params).fetchone()[0]
        distinct_hosts = con.execute(f"SELECT count(DISTINCT l.host_org_id) {frm}{where}", params).fetchone()[0]
        rows = _rows(
            con,
            "SELECT l.offering_id, l.method_id, tm.standard_code, tm.name AS method_name, "
            "tm.family AS method_family, l.host_org_id, h.legal_name AS host_name, "
            "coalesce(s.city, pr.city, h.host_city) AS host_city, "
            "coalesce(s.state, pr.state, h.host_state) AS host_state, "
            "l.site_id, l.program_id, l.equipment_id, l.material, l.restrictions, "
            "l.access_mode, l.request_url, l.source_ref, l.observed_date, l.withdrawn_date, "
            f"{acc_expr} AS live_accreditation_count "
            f"{frm}{where} ORDER BY tm.standard_code, h.legal_name, l.offering_id LIMIT ?",
            params + [limit],
        )
    return _wrap(stamp, {
        "unit": "lab test offerings (host x method rows; distinct_hosts_matching counts hosts)",
        "accreditation_note": (
            "live_accreditation_count counts non-withdrawn certificate rows matched by "
            "exact site_id (owned by host_org_id) and method_id only. Scope restrictions "
            "and dates stay separate in find_lab_accreditations / get_record('LAC-...'), "
            "and a match does not confirm current accreditation status (SCHEMA §4.25)."
        ),
        "filters": {
            "query": q, "method": meth, "family": fam, "state": st,
            "access_mode": mode, "accredited_only": accredited_only,
            "include_withdrawn": include_withdrawn,
        },
        "total_matching": total,
        "distinct_hosts_matching": distinct_hosts,
        "returned": len(rows),
        "rows": rows,
    })


def find_equipment(
    query: str | None = None,
    equipment_class: str | None = None,
    state: str | None = None,
    access_mode: str | None = None,
    host_org_id: str | None = None,
    include_withdrawn: bool = False,
    limit: int = 50,
) -> dict[str, Any]:
    """Search host-published testing instruments and pilot lines (`equipment` table,
    SCHEMA §4.19). `query` is a case-insensitive substring over instrument name,
    equipment_class, notes and host name; `equipment_class` matches the §3.7
    controlled vocabulary token (exact, case-insensitive, e.g. 'dsc', 'sem', 'ftir');
    `state` filters 2-letter site/program/host state; `access_mode` filters exact
    access mode; `host_org_id` filters exact ORG-######. Withdrawn rows are excluded
    unless include_withdrawn=True. Unit = equipment rows (instruments/pilot lines)."""
    q, ecls, st = _s(query), _s(equipment_class), _s(state)
    mode, host = _s(access_mode), _s(host_org_id)
    limit = _limit(limit, 50)
    with _session() as (con, stamp):
        if not _table_exists(con, "equipment"):
            raise AtlasError("table 'equipment' is not present in this database. Rebuild with `python3 scripts/build_sqlite.py`.")
        conds, params = [], []
        if not include_withdrawn:
            conds.append("coalesce(e.withdrawn_date, '') = ''")
        if q:
            pat = f"%{_like_escape(q.lower())}%"
            fields = ["e.name", "e.equipment_class", "e.notes", "h.legal_name"]
            conds.append("(" + " OR ".join(f"lower(coalesce({f}, '')) LIKE ? ESCAPE '\\'" for f in fields) + ")")
            params += [pat] * len(fields)
        if ecls:
            conds.append("lower(coalesce(e.equipment_class, '')) = ?")
            params.append(ecls.lower())
        if st:
            conds.append("upper(coalesce(s.state, pr.state, h.host_state, '')) = ?")
            params.append(st.upper())
        if mode:
            conds.append("lower(coalesce(e.access_mode, '')) = ?")
            params.append(mode.lower())
        if host:
            conds.append("e.host_org_id = ?")
            params.append(host.upper())

        where = (" WHERE " + " AND ".join(conds)) if conds else ""
        frm = (
            "FROM equipment e "
            f"LEFT JOIN {_HOSTS_SQL} h ON h.org_id = e.host_org_id "
            "LEFT JOIN sites s ON s.site_id = e.site_id "
            "LEFT JOIN programs pr ON pr.program_id = e.program_id"
        )
        total = con.execute(f"SELECT count(*) {frm}{where}", params).fetchone()[0]
        distinct_hosts = con.execute(f"SELECT count(DISTINCT e.host_org_id) {frm}{where}", params).fetchone()[0]
        rows = _rows(
            con,
            "SELECT e.equipment_id, e.host_org_id, h.legal_name AS host_name, "
            "coalesce(s.city, pr.city, h.host_city) AS host_city, "
            "coalesce(s.state, pr.state, h.host_state) AS host_state, "
            "e.site_id, e.program_id, e.name, e.equipment_class, e.access_mode, "
            "e.source_ref, e.observed_date, e.withdrawn_date, e.notes "
            f"{frm}{where} ORDER BY host_state, h.legal_name, e.equipment_id LIMIT ?",
            params + [limit],
        )
    return _wrap(stamp, {
        "unit": "equipment records (host instruments/pilot lines; distinct_hosts_matching counts hosts)",
        "filters": {
            "query": q, "equipment_class": ecls, "state": st,
            "access_mode": mode, "host_org_id": host,
            "include_withdrawn": include_withdrawn,
        },
        "total_matching": total,
        "distinct_hosts_matching": distinct_hosts,
        "returned": len(rows),
        "rows": rows,
    })


def find_lab_accreditations(
    method: str | None = None,
    accreditor: str | None = None,
    state: str | None = None,
    commercial_code: str | None = None,
    include_withdrawn: bool = False,
    limit: int = 50,
) -> dict[str, Any]:
    """Search lab accreditation certificates (`lab_accreditations` joined to sites,
    operating orgs, and `accreditation_scope_methods`; SCHEMA §4.25). Accreditation
    scopes are independent from `lab_test_offerings`: a method on an accredited scope
    is NOT automatically a stated outside-customer offering, and certificate dates
    (`scope_date`, `valid_to`, `observed_date`) do not confirm current accreditation
    status. `method` filters by TST-###### or normalized standard code substring
    (e.g. 'ASTM D638'); `accreditor` matches e.g. 'A2LA'; `state` filters site state;
    `commercial_code` filters A2LA commercial code ('C1', 'C2', 'C3'). Unit = lab
    accreditation certificates."""
    meth, accr, st, ccode = _s(method), _s(accreditor), _s(state), _s(commercial_code)
    limit = _limit(limit, 50)
    with _session() as (con, stamp):
        for req in ("lab_accreditations", "accreditation_scope_methods", "test_methods"):
            if not _table_exists(con, req):
                raise AtlasError(f"table {req!r} is not present in this database. Rebuild with `python3 scripts/build_sqlite.py`.")
        conds, params = [], []
        if not include_withdrawn:
            conds.append("coalesce(a.withdrawn_date, '') = ''")
        if accr:
            conds.append("lower(coalesce(a.accreditor, '')) LIKE ? ESCAPE '\\'")
            params.append(f"%{_like_escape(accr.lower())}%")
        if st:
            conds.append("upper(coalesce(s.state, '')) = ?")
            params.append(st.upper())
        if ccode:
            conds.append("upper(coalesce(a.commercial_code, '')) = ?")
            params.append(ccode.upper())
        if meth:
            if meth.upper().startswith("TST-"):
                conds.append(
                    "EXISTS (SELECT 1 FROM accreditation_scope_methods sm "
                    "WHERE sm.accreditation_id = a.accreditation_id AND sm.method_id = ?)"
                )
                params.append(meth.upper())
            else:
                nc = _norm_code(meth)
                if not nc:
                    raise AtlasError("method filter contains no alphanumeric characters")
                conds.append(
                    "EXISTS (SELECT 1 FROM accreditation_scope_methods sm "
                    "JOIN test_methods tm ON tm.method_id = sm.method_id "
                    "WHERE sm.accreditation_id = a.accreditation_id "
                    "AND norm_code(tm.standard_code) LIKE ? ESCAPE '\\')"
                )
                params.append(f"%{_like_escape(nc)}%")

        where = (" WHERE " + " AND ".join(conds)) if conds else ""
        frm = (
            "FROM lab_accreditations a "
            "LEFT JOIN sites s ON s.site_id = a.site_id "
            f"LEFT JOIN {_HOSTS_SQL} h ON h.org_id = s.org_id"
        )
        total = con.execute(f"SELECT count(*) {frm}{where}", params).fetchone()[0]
        rows = _rows(
            con,
            "SELECT a.accreditation_id, a.site_id, s.site_name, s.city, s.state, "
            "s.org_id, h.legal_name AS org_name, a.accreditor, a.certificate_number, "
            "a.standard, a.scope_date, a.valid_to, a.commercial_code, "
            "(SELECT count(*) FROM accreditation_scope_methods sm WHERE sm.accreditation_id = a.accreditation_id) AS scope_method_count, "
            "a.source_ref, a.observed_date, a.withdrawn_date "
            f"{frm}{where} ORDER BY s.state, a.accreditation_id LIMIT ?",
            params + [limit],
        )
    return _wrap(stamp, {
        "unit": "lab accreditation certificates (site x certificate; independent from lab_test_offerings)",
        "filters": {
            "method": meth, "accreditor": accr, "state": st,
            "commercial_code": ccode, "include_withdrawn": include_withdrawn,
        },
        "total_matching": total,
        "returned": len(rows),
        "rows": rows,
    })


# ---- run_select -----------------------------------------------------------

def _strip_sql(sql: str) -> tuple[str, bool]:
    """Remove comments; return (sql_without_comments, has_extra_statement).

    Walks the text honouring '...', "...", `...` and [...] quoting, so a ';'
    inside a literal is not a statement separator.  A trailing ';' (plus
    whitespace/comments) is allowed; any other ';' means multiple statements.
    """
    out: list[str] = []
    i, n = 0, len(sql)
    seen_semicolon = False
    extra = False
    while i < n:
        ch = sql[i]
        if sql.startswith("--", i):
            j = sql.find("\n", i)
            i = n if j < 0 else j + 1
            out.append(" ")
            continue
        if sql.startswith("/*", i):
            j = sql.find("*/", i + 2)
            i = n if j < 0 else j + 2
            out.append(" ")
            continue
        if ch in ("'", '"', "`", "["):
            close = "]" if ch == "[" else ch
            j = i + 1
            while j < n:
                if sql[j] == close:
                    if close != "]" and sql.startswith(close * 2, j):  # doubled quote escape
                        j += 2
                        continue
                    break
                j += 1
            if seen_semicolon:
                extra = True
            out.append(sql[i:j + 1])
            i = j + 1
            continue
        if ch == ";":
            seen_semicolon = True
            out.append(" ")
            i += 1
            continue
        if seen_semicolon and not ch.isspace():
            extra = True
        out.append(ch)
        i += 1
    return "".join(out).strip(), extra


_ALLOWED_AUTH = {
    sqlite3.SQLITE_SELECT, sqlite3.SQLITE_READ, sqlite3.SQLITE_FUNCTION, sqlite3.SQLITE_RECURSIVE,
}


def _authorizer(action: int, a1: Any, a2: Any, db: Any, trigger: Any) -> int:
    return sqlite3.SQLITE_OK if action in _ALLOWED_AUTH else sqlite3.SQLITE_DENY


def run_select(sql: str, limit: int = 200) -> dict[str, Any]:
    """Raw research SQL includes withheld values and capability review holds. Never use it for display counts.
    Run ONE read-only SELECT (or WITH ... SELECT) statement against the
    Atlas db and return up to `limit` rows (hard cap 1000). Anything else --
    INSERT/UPDATE/DELETE/DDL/ATTACH/PRAGMA, multiple statements -- is rejected
    (and the connection itself is read-only with a deny-by-default authorizer).
    Tables/views: see schema_info(). Helper: has_token(col, 'tok') = exact token
    match in a ';'-separated column. Remember AGENTS.md §7: name unit + filter
    for any count you report."""
    if not isinstance(sql, str) or not sql.strip():
        raise AtlasError("sql is required")
    cleaned, extra = _strip_sql(sql)
    if extra:
        raise AtlasError("Only a single SQL statement is allowed.")
    if not cleaned:
        raise AtlasError("Empty statement.")
    first = re.match(r"[A-Za-z]+", cleaned)
    if not first or first.group(0).upper() not in ("SELECT", "WITH"):
        raise AtlasError("Only SELECT / WITH ... SELECT statements are allowed.")
    limit = _limit(limit, 200, MAX_RUN_SELECT_ROWS)
    deadline = time.monotonic() + RUN_SELECT_TIMEOUT_S
    with _session() as (con, stamp):
        con.set_authorizer(_authorizer)
        con.set_progress_handler(lambda: 1 if time.monotonic() > deadline else 0, 10000)
        try:
            cur = con.execute(cleaned)
            if cur.description is None:
                raise AtlasError("Statement returned no result set; only SELECT is allowed.")
            cols = [d[0] for d in cur.description]
            fetched = cur.fetchmany(limit + 1)
        except sqlite3.Error as e:
            raise AtlasError(f"SQL rejected or failed: {e}") from e
    truncated = len(fetched) > limit
    rows = [dict(zip(cols, tuple(r))) for r in fetched[:limit]]
    return _wrap(stamp, {
        "columns": cols,
        "returned": len(rows),
        "truncated": truncated,
        "row_cap": limit,
        "warning": "Raw research SQL includes withheld values and capability review holds. Use the lookup tools for display and counts (SCHEMA §4.24).",
        "unit_reminder": "Name the unit and filter of any count you state (AGENTS.md §7).",
        "rows": rows,
    })


def schema_info() -> dict[str, Any]:
    """List every table and view with columns and row counts, plus pointers to
    docs/SCHEMA.md and AGENTS.md, the counting-honesty reminder (AGENTS.md §7)
    and the read-only / PR-workflow notice."""
    with _session() as (con, stamp):
        objs = _rows(con, "SELECT name, type FROM sqlite_master WHERE type IN ('table','view') "
                          "AND name NOT LIKE 'sqlite_%' ORDER BY type DESC, name")
        tables = []
        for o in objs:
            name = o["name"]
            qn = '"' + name.replace('"', '""') + '"'
            cols = [r[1] for r in con.execute(f"PRAGMA table_info({qn})")]
            n = con.execute(f"SELECT count(*) FROM {qn}").fetchone()[0]
            tables.append({"name": name, "type": o["type"], "rows": n, "columns": cols})
    return _wrap(stamp, {
        "db_path": _DB_PATH.name,
        "tables": tables,
        "warning": "Stored row counts include historical records and may include capability review holds.",
        "docs": DOC_POINTERS,
        "counting_honesty": COUNTING_REMINDER,
        "read_only": READ_ONLY_REMINDER,
        "sql_helpers": ["has_token(col, 'tok') -- exact token match in a ';'-separated multi-value column"],
    })


# --------------------------------------------------------------------------
# MCP wiring
# --------------------------------------------------------------------------

TOOLS = (search_organizations, get_record, find_sites, find_capabilities,
         find_programs, find_people, find_lab_offerings, find_equipment,
         find_lab_accreditations, run_select, schema_info)

INSTRUCTIONS = (
    "Read-only query interface to the Polymer Industry Atlas (CSV-canonical; this is the generated "
    "SQLite). Lookups omit withheld values. Raw run_select may include them. "
    "Start with schema_info() if unsure. " + COUNTING_REMINDER + " " + READ_ONLY_REMINDER
)


def build_server():
    """Create the MCPServer and register the tools (imports mcp lazily)."""
    from mcp.server.mcpserver import MCPServer
    from mcp_types import ToolAnnotations

    server = MCPServer("polymer-atlas", instructions=INSTRUCTIONS)
    ann = ToolAnnotations(readOnlyHint=True, destructiveHint=False, idempotentHint=True, openWorldHint=False)
    for fn in TOOLS:
        server.add_tool(fn, annotations=ann)
    return server


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Read-only MCP server for the Polymer Atlas (stdio).")
    ap.add_argument("--db", default=str(DEFAULT_DB), help="path to polymer-atlas.db (default: build/polymer-atlas.db)")
    args = ap.parse_args(argv)
    db = Path(args.db)
    if not db.exists():
        print(f"atlas-mcp: database not found at {db}.\n"
              "Run `python3 scripts/build_sqlite.py` to build build/polymer-atlas.db from data/*.csv, "
              "then start this server again (or pass --db).", file=sys.stderr)
        return 2
    configure(db)
    build_server().run("stdio")
    return 0


if __name__ == "__main__":
    sys.exit(main())
