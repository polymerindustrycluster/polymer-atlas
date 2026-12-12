# Company navigation in PIC-18 · 2026-12-12

## Pass journal

Base 0a82dc66fd1ae1eea99974ec49870d38420a5702. Save the original
organization shards and claim ledger before application. Fill only blank
`linkedin_url` cells under §4.4 and V-58. The field takes readers to the
company page. No profile facts, activity, evidence, monitoring, new ID,
status, ownership, membership, verification date or tier change.

The frame covers the 879 active tier A–C sites in PIC-18. Their 792
owners include 785 organization records, of which 658 lack a link.
The November 25 full and recovery results resolve 401 page candidates.
Of those, 209 concern these blank organization records. Exclude 40
quarantined results and seven missing or unsuitable links. Of the 162
remaining, 60 cleared the initial title, link, domain and ownership
screen. A preliminary draw of ten per strongest site tier yielded 14
screen matches in 30 against a minimum of ten.

The final comparison targets 44 distinct company links. It must reject
an omitted application before any write. Reversing the URL insertions
must restore every original byte. All unrelated data remain unchanged.

## Decision and omissions

Require a signed-out company capture, exact title URL and UTC date,
the operator's own normalized legal name, a unique held domain and
agreement of every available directory domain. Match each page to its
producer record and reject parent or conflicting identities. A page can
omit the website field. An available domain must agree. No inference
from an employer listing or an unresolved charter number. Preserve the
slug exactly. The only URL normalization adds the final slash as needed.

Of the 60 screened records, 16 stay blank. The following are first
reasons to defer, with organization ID suffixes.

- 000034, 000204, 000636 and 001576 have a trailing dot in the slug.
  Do not silently change the target.
- 000135 and 000456 have colliding names. 000745 and 001480 share
  domains with other records.
- 000154 overlaps a parent name. 001452 has a parent and acquisition
  ambiguity. 000697 and 004022 match trade names only. 001470 has a
  different name in the original reference.
- 000012 has a competing domain in the page body. 000201 and 000214
  require a continuity check. These are reasons to withhold navigation,
  without a finding about current operations.

The November 6 own-site navigation exercise dropped several proposals
when the original anchors could not be confirmed. For 000009, 000059,
000156 and 001007 this pass independently verifies the destination on
the November 25 guest page. It makes no assertion about the old anchor.
For 001584 and 001730 the successful second capture supersedes a missing
first capture. For 002054 and 002140 the recovery and repeat captures
must agree.

## Replay and reversal

From this revision with the base Git object available, run
`python3 -BI tasks/pic18-guest-navigation-2026-12-12/check.py --bundle FILE`
with the supplied original ZIP. This reads members in memory without
extraction, execution or network access. The bundle SHA-256 in the checker
pins the original manifests, identity and replay tables, directories,
extracts and captures. The checker verifies each original text file
against its manifest. The packet maps each admitted organization to
its canonical URL, capture date and text digest. INPUTS.sha256 pins
the packet, claim list and shared readers. Optimized execution must fail.

The checker reconstructs the frame, verifies the complete data delta
and removes the inserted URLs in memory to recover the original bytes.
It compares every organization row in temporary CSV and SQLite releases
before and after. Negative controls exercise missing and altered source,
login and personal routes, another valid company URL, parent, duplicate,
successor, cross-owner and domain conflicts, overwrite and unrelated
changes. The source bundle is required and stays outside the repository.
