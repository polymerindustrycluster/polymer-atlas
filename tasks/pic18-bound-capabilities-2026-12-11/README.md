# Site capabilities from final permits and a plant page

## Pass journal, 2026-12-11

Application base `be5ec66ed84e46845e1f215d998f655df618e650`.
Replay base after the independent Ohio field corrections
`be5ab3d5b93efd8a4c015ffd48c93400b4fa6650`. Those corrections touch none of the
six reviewed sites. The
[packet](packet.csv) fixes nine decisions before application. Check
the seven [Ohio EPA witnesses](../pic18-air-permits-2026-12-11/README.md)
and the two Middlefield processes on the
[operator page](../pic18-plant-pages-2026-12-11/README.md).
Apply SCHEMA §§3.6 and 4.15 separately to each plant and term.

Append only the five named rows to `data/site_capabilities.csv`.
Keep every prior row, parent, tier and site field. The original
capability table and queue have pre-pass backups. The task directory
is new. The allocator found 587 records, a maximum of `CAP-001613`
and no higher retired key. The November 12 claim in the base queue
still reserves `CAP-001000–001999`. Skip the rest of that range.
Use `CAP-002000` through `CAP-002004` in packet order. No gap or
withdrawn ID is available for reuse.

## What each source establishes

| Site and tier | Primary record | Capability decision |
| --- | --- | --- |
| SITE-000630 C | [P0130064](https://edocpub.epa.ohio.gov/publicportal/ViewDocument.aspx?docid=1583652), PDF pp. 7 and 19 | P001 and its pellet records expressly name polystyrene. |
| SITE-000997 C | [P0135320](https://edocpub.epa.ohio.gov/publicportal/ViewDocument.aspx?docid=3056606), pp. 5 and 15 | The two metal parts coating lines and R001/R002 epoxy dip stations support coatings and epoxy as materials. Kurz-Kasch is a recorded trade name. No coating formulation claim. |
| SITE-001937 B | [P0137909](https://edocpub.epa.ohio.gov/publicportal/ViewDocument.aspx?docid=3792297), pp. 5 and 16 | P005 names polystyrene foam insulation boards. Only the resin has an exact term. |
| SITE-000661 C | [Universal Plastics locations](https://www.universalplastics.com/locations/), [August 13 capture](https://web.archive.org/web/20260813174624id_/http://www.universalplastics.com/locations/) | The Middlefield list at offset 879 follows the plant address and precedes Latrobe. Only injection molding qualifies. |

The four government records retain the issue and effective date of
the linked filing witness. Notes give the December 11 read date and
printed expiration. Each final permit establishes authorization only.
The archived indexes cover the November 22 and 23 snapshots. Neither
the filing nor a match establishes current production. The operator
record carries the December 11 page reading date from the earlier
pass. This replay checks the archived wording and its plant boundary.

Kent already has compounding under P0140443 in `CAP-001611`.
The other exclusions are `foams_polymeric`, `composites_frp` and
`foam_molding_structural`. These tags lack an exact §3.6 term.
All four decisions leave the existing site records intact. The
Mentor market is outside the process and material set.

## Replay at this pass

Run from the checkout with full Git history, Python 3, pdftotext,
read access to the public permit snapshots and network access to
the pinned Wayback captures. Set `ATLAS_STORE` to the store root.

```sh
python3 -I tasks/pic18-bound-capabilities-2026-12-11/check.py --store "$ATLAS_STORE"
```

The checker verifies the input pins and calls the two original
source replays. It compares the reconstructed files with each
application commit, then checks each selected witness against this
pass. The page replay also needs the earlier Mentor capture. Missing
sources, failed readings or mismatched bytes stop the check.
[CLAIMS_CHECKED.csv](CLAIMS_CHECKED.csv) maps each new term to one
existing witness. The checker reconstructs all five rows and compares
the entire data change with the base, including the old table bytes.

## Measured effect

The default Ohio matcher finds 392 unique site and program pairs,
up from 384, among 1,459 eligible sites and 34 eligible programs.
It preserves each previous result. Middlefield gains five injection
molding pairs with PROG-000002, PROG-000008, PROG-000022, PROG-000024
and PROG-000025. Newcomerstown gains three coatings pairs with
PROG-000008, PROG-000022 and PROG-000027. Neither polystyrene row
nor epoxy adds a match. Each candidate indicates topical overlap
only. It establishes no service, partnership, sale or funding.

Fresh temporary SQLite builds give 298 then 303 distinct organization,
capability type and term groups across all sites. Each new group has
one contributing site. Withdrawing the five rows in a temporary input
restores the entire prior view. The matcher also checks withdrawal of
each addition separately. No tag, tier or relationship changes.
