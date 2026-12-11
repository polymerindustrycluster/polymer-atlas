# EPA ECHO evidence restoration, 2026-12-11

## Pass journal

ATLAS-6 / ATLAS-34. Integrator `atlas-1211-echo`. Base
`eeff10ea70baa751e5feeb246cdc03a600e8334d`. John for PIC is the first
user. Check use December 14 and January 10.

The [November 22 ruling](../../DECISIONS.md#2026-11-22-owner-ruling-batches-5-and-6-reverted)
reserves each removed ID for its own row after source replay and binding.
The [G8 gate](../../DECISIONS.md#2026-11-23--one-evidence-binding-gate-pr-for-atlas-38-g8)
landed in #520. The [strict filing checks](../../DECISIONS.md#2026-12-01--strict-filing-gate-defaults)
landed in #579. Both are on the base. This pass answers a PIC-18 site
evidence question under the exception in AGENTS.md §2a rule 5.

The pilot, EVD-437151, passed binding but failed the source read.
Five of seven enforcement records explicitly say `WRITTEN INFORMAL`,
including the latest. The old description treats every action as formal.
Both EVD-437151 and EVD-437152 stay out in full. This finding concerns
the wording of the evidence, not the status of SITE-002125.

After checking four original rows on two tier-B sites, the integrator
backed up the Ohio evidence shard and the validator debt baseline outside
the repo. The pass appended just these two original lines from
`1783491852856c25828da494f4c1fb6f08d52f47:data/evidence_sites_OH.csv`
without changing a byte. The original `created_by` names this folder.
[Quarantine](../revert-batches-5-6-2026-11-22/quarantine/evidence_leads.csv)
and [reservations](../revert-batches-5-6-2026-11-22/REMOVALS.csv) stay intact.

| Original ID | Original line | Site | Claim | Strength |
|---|---:|---|---|---|
| EVD-438409 | 9624 | SITE-003327 | existence | supports_B |
| EVD-438410 | 9625 | SITE-003327 | physical address | supports_B |

Ohio site evidence rose from 6,148 to 6,150 rows. Only SITE-003327
leaves the [§4.13](../../docs/SCHEMA.md) V-65 exception list. No tier,
status, site, operator, registry link or other evidence changed.

## Source replay

The [EPA ECHO RCRAInfo extract](https://echo.epa.gov/files/echodownloads/rcra_downloads.zip)
records handler `OHR000223412` for Budenheim USA, Inc. at the Mansfield
street. The [ECHO program link](https://echo.epa.gov/files/echodownloads/frs_downloads.zip)
and Ohio FRS file both link that handler to registry `110071531869`.
All three agree on the name and address. Locators count the header as row one.

| Member | Row | Key |
|---|---:|---|
| RCRA_FACILITIES.csv | 1400682 | ID_NUMBER |
| FRS_PROGRAM_LINKS.csv | 631095 | PGM_SYS_ID |
| STATE_SINGLE_OH.CSV | 52551 | REGISTRY_ID |

`RCRA_NAICS.csv` has no row for this handler. Both `FRS_NAICS_CODES.csv`
and the Ohio FRS file list a code. Neither restored claim asserts a NAICS
code. The RCRA evaluation, enforcement and violation files also have no
rows for this handler. The November 21, 2026 observation date
comes from the download log, as §4.13 permits for undated ECHO records.
The original generator, transporter, active-site and TSDF codes describe
the filing. Neither claim establishes operating status or activity.

Run at this pass with the base and original commits available, using
Python 3.11 or later. Set `ATLAS_STORE` to the read-only shared store root.

```sh
python3 tasks/spaghetti-batch6-2026-11-22/check.py --store "$ATLAS_STORE"
```

The checker verifies public handling and [four hashes](INPUTS.sha256),
rebuilds both claims, checks the original reservations and current strict
binding, and compares the full shard and debt change to the base. It must
catch a changed ZIP, wrong operator, wrong generator and an invented action
clause. On the unmodified base the plants were caught and the checker
failed on the missing pair. After the pass the same replay passed.
