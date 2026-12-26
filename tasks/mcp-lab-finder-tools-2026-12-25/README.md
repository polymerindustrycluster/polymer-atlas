# Read-Only Lab Finder & Equipment MCP Tools

Built by: Antigravity (Google)
Branch: `agent/antigravity/mcp-lab-finder-tools-2026-12-25`
First user: any MCP-connected AI harness querying Polymer Atlas Lab Finder offerings, equipment, or ISO/IEC 17025 lab accreditations without writing raw SQL. Check use on 2027-01-25.

## What Changed

1. **`scripts/atlas_mcp_server.py`**:
   - Adds 3 strictly read-only MCP tools (annotated `readOnlyHint=True`, using `mode=ro` + `PRAGMA query_only=ON`, honest `unit`/`filters` payloads per `AGENTS.md` §7, and `norm_code()` matching `scripts/lab_finder.py`):
     * `find_lab_offerings(query, method, family, state, access_mode, accredited_only, include_withdrawn, limit)` — searches `lab_test_offerings` joined to `test_methods`, hosts, sites/programs, and live accreditation counts without ever inferring offerings from accreditation scopes (`SCHEMA.md` §4.25).
     * `find_equipment(query, equipment_class, state, access_mode, host_org_id, include_withdrawn, limit)` — searches host-published instruments and pilot lines (`equipment`, `SCHEMA.md` §4.19).
     * `find_lab_accreditations(method, accreditor, state, commercial_code, include_withdrawn, limit)` — searches `lab_accreditations` + `accreditation_scope_methods` (`SCHEMA.md` §4.25).
   - Extends `get_record(record_id)` to resolve `EQP-`, `TST-`, `LTO-`, and `LAC-` prefixes with linked host/site/program/method/scope context.
2. **`scripts/test_atlas_mcp_server.py`**: updates expected tool count (`8` → `11`) and adds `LabFinderToolsTests` testing method normalization, accreditation-vs-offering independence, withdrawn exclusion, `get_record` prefixes, and fail-closed errors on legacy databases lacking Lab Finder tables.
3. **`docs/AGENT_MCP.md`**: documents the 3 new tools, `norm_code(col)` SQL helper, and new `get_record` ID prefixes.

## Zero `data/` changes

Read-only MCP server tools, docs, and unit tests only.
