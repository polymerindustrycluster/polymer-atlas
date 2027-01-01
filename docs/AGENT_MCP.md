# Atlas MCP server — read-only query access for agent harnesses

`scripts/atlas_mcp_server.py` is a stdio [MCP](https://modelcontextprotocol.io)
server over the generated SQLite database (`build/polymer-atlas.db`). It lets
any MCP-capable harness (Claude Code, Codex, Grok, Muse, Antigravity, …) query
the Atlas with tools instead of grepping 100+ CSV shards.

The CSVs under `data/` stay canonical (AGENTS.md §1). This server reads a
*generated* copy; it can never change the Atlas.

## Setup

1. Build the database after a checkout or a change to the CSVs or builder:

   ```bash
   python3 scripts/facts.py fill
   python3 scripts/build_sqlite.py
   ```

2. Install the `mcp` Python package (v2.x; the server uses
   `mcp.server.mcpserver.MCPServer`). The tool functions themselves are stdlib
   only, so the lookup tests run without it.

3. Register the server.

   **Claude Code** (run from the repo root):

   ```bash
   claude mcp add atlas -- python3 scripts/atlas_mcp_server.py
   ```

   Use absolute paths if you register it at user scope or launch from another
   directory:

   ```bash
   claude mcp add atlas -- python3 /abs/path/polymer-atlas/scripts/atlas_mcp_server.py --db /abs/path/polymer-atlas/build/polymer-atlas.db
   ```

   **Any other stdio MCP harness** — generic config JSON:

   ```json
   {
     "mcpServers": {
       "atlas": {
         "command": "python3",
         "args": [
           "/abs/path/polymer-atlas/scripts/atlas_mcp_server.py",
           "--db", "/abs/path/polymer-atlas/build/polymer-atlas.db"
         ]
       }
     }
   }
   ```

   `--db` is optional (default: `build/polymer-atlas.db` next to `scripts/`).
   If the file is missing the server exits with a message telling you to run
   `scripts/build_sqlite.py`.

## Tools

Cite `as_of.cite` with each result. It identifies the build read by the tool.
`git_head` identifies the current checkout. Check `as_of.status` before
reporting current figures.

| Status | Meaning |
|---|---|
| `current` | The CSV digest, builder digest and Git revision match the checkout. |
| `stale` | At least one differs. `as_of.warning` names the mismatch. |
| `unverified` | A local input or Git revision could not be checked. |
| `legacy` | The database has no build stamp. This includes release copies. `db_built_utc` is only a file date here. |

Rebuild for current results if you see a warning in `as_of`. The local
`atlas_build` table stores one row with the build time in UTC, full Git
revision (or `unknown`), SHA-256 of the builder and `source_sha256`. This last
digest is SHA-256 of the UTF-8 encoding of Python's `json.dumps(hashes, sort_keys=True)`,
where `hashes` maps each input CSV's basename to the SHA-256 hex digest of
the bytes parsed. Only the digest goes into the database. Each tool checks
the inputs again, regardless of file dates. The release exporter rebuilds
unstamped inputs or rejects them under `--no-build`. It removes the stamp
from the edited release copy.

### Withheld values

Lookup tools follow [SCHEMA §4.24](SCHEMA.md#424-per-value-basis-v1200-datavalue_basiscsv).
They exclude `not_found_pending_refetch` processes and markets by record
and exact token before matching, counting and limiting rows. An
`injection_molding` hold leaves `injection_molding_lsr_silicone` searchable.
A hidden capability also leaves the site's list and the organization's
rollup. Looking up its ID gives the same error as a missing record.
Evidence text that repeats a held value uses the release marker.

For older or mismatched builds the tools also honor holds in the checkout's
`data/value_basis.csv` when available. If neither source supplies a basis
table, these lookups require a rebuild.

Capability lookups also apply [§4.15](SCHEMA.md) review holds by
capability ID and exact site, type and term. A hold in either the
database or the checkout excludes the row, even with
`include_withdrawn=True`. A legacy database needs the checkout's
current `data/site_capabilities.csv` for these lookups. A hold does
not change separately sourced site or organization tags.

The separate site tag holds in §4.24 also apply to lookups of older
databases. They exclude the listed process and material tokens before
search and counts. Other sites and company tags stay independent.

**Raw research SQL can include withheld values and review holds.** `run_select` and the
table counts in `schema_info` describe the database as stored. Use the
lookup tools for display counts. Search results give a `unit`,
`total_matching` and `returned` (capped by `limit`).

| Tool | Purpose |
|---|---|
| `search_organizations(query, state=None, ring=None, limit=25, include_ecosystem=False)` | Case-insensitive substring over `legal_name` / `trade_names` (and `website` when the query looks like a domain). `state` = HQ state; `ring` = `ring_primary`. `include_ecosystem=True` adds Ring 5 ecosystem entities. Unit: parent organizations. |
| `get_record(record_id)` | Any `ORG-` / `SITE-` / `PROG-` / `PERSON-` / `EVD-` / `FCT-` / `EVT-` / `REL-` / `CAP-` / `EQP-` / `TST-` / `LTO-` / `LAC-` id. Returns the row plus linked context (sites, parent/children, evidence, relationships, registry links, capabilities, programs, public people, equipment host/site, test method counts, or accreditation scope methods). Related lists are capped and report totals. |
| `find_sites(state, county, naics_prefix, process, material, ring, operating_status='active', limit=50)` | Establishment search. `process` / `material` match the `;`-separated multi-value columns by exact **token** (case-insensitive), never substring; `"a;b"` requires all tokens. `ring` uses the site's ring, falling back to its organization's. Pass `operating_status='any'` for all statuses. Unit: sites (establishments). |
| `find_capabilities(term, state=None, limit=50, include_withdrawn=False)` | Search `site_capabilities` (process / material / product_form tags with provenance) joined to site and organization. Unit: capability records (site × term); `distinct_sites_matching` gives sites. |
| `find_programs(query=None, state=None, limit=25)` | Academic / training programs joined to the institution name. |
| `find_people(specialty=None, institution=None, limit=25)` | Professors and federal-lab research staff — public professional facts only (AGENTS.md §6). Returns exactly the `people.csv` columns (name, institution, role, specialties, public profile URL, sources, tier, date) and nothing else; `specialty` is token-matched; `institution` is an `ORG-` id or a name substring. |
| `find_lab_offerings(query=None, method=None, family=None, state=None, access_mode=None, accredited_only=False, include_withdrawn=False, limit=50)` | Lab Finder test offerings (`lab_test_offerings` joined to `test_methods`, host, site/program, and non-withdrawn exact-site accreditation counts; SCHEMA §4.25). `method` accepts `TST-######` or normalized standard code substring (e.g. `ASTM D 638`). `accredited_only=True` and `live_accreditation_count` require an explicit non-empty matching `site_id` (owned by `host_org_id`) and exact `method_id`; blank, unknown, or mismatched `site_id` returns `0`. Scope restrictions and dates stay separate on `lab_accreditations` / `accreditation_scope_methods`, and a match does not confirm current accreditation status. Offerings are never inferred from accreditation scopes alone. Unit: lab test offerings (`distinct_hosts_matching` counts hosts). |
| `find_equipment(query=None, equipment_class=None, state=None, access_mode=None, host_org_id=None, include_withdrawn=False, limit=50)` | Host-published testing instruments and pilot lines (`equipment`, SCHEMA §4.19) joined to host and optional site/program. `equipment_class` matches the §3.7 vocabulary (`dsc`, `sem`, `ftir`, …). Unit: equipment rows (`distinct_hosts_matching` counts hosts). |
| `find_lab_accreditations(method=None, accreditor=None, state=None, commercial_code=None, include_withdrawn=False, limit=50)` | Lab accreditation certificates (`lab_accreditations` + `accreditation_scope_methods`, SCHEMA §4.25) joined to site and org. Independent from `lab_test_offerings`; certificate dates (`scope_date`, `valid_to`, `observed_date`) do not confirm current accreditation status. Unit: lab accreditation certificates. |
| `run_select(sql, limit=200)` | Raw research access, including withheld values. One `SELECT` / `WITH … SELECT` statement, rows capped at `limit` (hard max 1000), 15 s time limit. `has_token(col, 'tok')` and `norm_code(col)` are available as SQL helpers. |
| `schema_info()` | All tables and views with columns and row counts, pointers to `docs/SCHEMA.md` and `AGENTS.md`, the counting-honesty reminder and the read-only notice. Start here if unsure. |

## Read-only guarantee

Three independent layers:

1. The SQLite file is opened with `file:…?mode=ro` (the OS-level handle is
   read-only) and `PRAGMA query_only=ON`.
2. `run_select` accepts only a single `SELECT` / `WITH` statement — comments
   are stripped, quotes are honoured, and a second statement, `INSERT` /
   `UPDATE` / `DELETE` / DDL / `ATTACH` / `PRAGMA` / `VACUUM` / transaction
   control are rejected before reaching SQLite.
3. `run_select` also runs under a deny-by-default SQLite authorizer that
   permits only SELECT / READ / FUNCTION / RECURSIVE actions, so even a
   CTE-wrapped write cannot execute.

All tools are annotated `readOnlyHint=true`. The server has no tool that
writes data, files, or git state. It reads a generated database and checks
the input CSVs for changes.

**Changes to the Atlas do not go through this server.** Follow AGENTS.md: claim
a task in `tasks/QUEUE.md`, work on an `agent/<harness>/<task-slug>` branch,
produce verdict / evidence packets (lanes never edit `data/`; one integrator of
record writes), run `python3 scripts/validate.py`, and open a PR. Derived
fields (`tier1_qualifier`, coordinates) remain hands-off; coordinates are
reference data, never evidence.

## Answers must still cite sources and name units

The server makes reading fast; it does not relax the rules:

- **Name the unit and the filter** for every count (AGENTS.md §7): "Ohio
  establishments (sites) with `operating_status=active`: 1,884", not "1,884
  companies". Organizations, sites, ecosystem entities, programs and people are
  different units — `find_*` results say which unit a `total_matching` counts.
- **Cite** the record id(s), the record's own `sources`, and the `as_of.cite`
  string. A directory-assigned NAICS code is still `directory_assigned`;
  platform or roster categories are discovery leads, not scope evidence
  (AGENTS.md §4).
- **Tiers matter.** Report `verification_tier` alongside a fact; tier `U` /
  `C` rows are unverified or candidate.
- **Don't treat a null as a negative.** A site without `processes` tags is
  simply untagged; it is excluded from process/material filters, not shown to
  lack the capability.
- **People and membership:** only public facts in the CSVs are returned; never
  supplement them from private systems (AGENTS.md §5.1, §6).

## Tests

```bash
python3 -m unittest scripts/test_atlas_mcp_server.py scripts/test_export_release.py scripts/test_site_release.py
```

The tests build temporary fixtures and an isolated database from the real
CSVs. They check active tier A–C PIC-18 site holds, an exact-token hold
with a visible sibling, backdated source changes, release cleanup and
read-only SQL. Only the tool registration test needs the MCP package.
