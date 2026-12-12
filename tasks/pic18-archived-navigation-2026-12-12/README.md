# PIC-18 navigation from archived company pages · December 12, 2026

## Pass journal

Base 50f0c8469d6bbff478a4c78e3b97855b25c877f4. Save the original
organization shards and queue before application. Fill only four
blank `linkedin_url` cells on the Ohio organization shard under §4.4
and V-58. No new rows, verification dates, evidence, tiers, activity,
ownership or registry changes. Navigation carries no profile facts.

[The December comparison](../pic18-december-navigation-2026-12-12/README.md)
covered 61 of 288 direct leads. The [fixed subset](frame.csv) contains
17 other leads with a blank after the operator-link pass. For 12,
the earlier corporate screen had no usable HTML. For five, it lacked a
name match in the body. The subset records that earlier selection.
Replay checks membership and prior exclusions against the dated lookup
bundle and Atlas. It does not rerun the earlier corporate collection.

Eight had an exact archive route after the identity checks. The first
three yielded two matches against a minimum of one. The remaining five
yielded two more. The other 13 stay blank. Four lacked sufficient body
support, six lacked an eligible dated route, one had another target,
one had a parent concern and one failed the identity screen. No route
failure establishes anything about a company's status.

## Readings

Use [the packet](packet.csv) for the exact URLs, dates, organization and
evidence IDs, and hashes. Each lookup must agree with the dated note,
unique legal name key, slug, current operator and unique website domain.
A date range reflects the whole lookup batch. No assumption about login
state. Check that the operator's name appears in substantive body text
at the cited domain on the archive date. This check cannot establish
that a destination remains available.

- The B.B. Bradley Company appears on the About page. EVD-422307
  belongs to SITE-000255. Verify the site belongs to ORG-000239.
- Boardman Molded Products appears on the capabilities page linked to
  EVD-076089. Its own link matches the company target apart from the
  final slash. The title matches the operator's legal name directly.
- SurgTech appears on the page linked to EVD-421607. Its link matches
  the exact recorded destination, including the final hyphen in the slug.
  Preserve the original HTTP source scheme and path.
- Premier Aerosol Packaging appears on its HTTP home page linked to
  EVD-425207. The lookup spans December 10–11.

Only Boardman and SurgTech link the destination in the cited capture.
The other two use the corporate page for operator identity and the
matching dated lookup for the navigation URL.

The 879 active tier A–C sites in PIC-18 have 792 owners including
785 organization records. Four tier B organization records gain links.
Blanks fall from 564 to 560. The 94 earlier fills and 31 explicit
exclusions stay intact. For reversal, check for intervening edits,
clear just the four exact additions and require the original bytes.

## Replay

From the pass head with base history available, run

    python3 -BI tasks/pic18-archived-navigation-2026-12-12/check.py --bundle FILE --saved-dir DIR

Use the original ZIP pinned by the December reader and four saved pairs
named by evidence ID with .bin and .json extensions. Each pair contains
the original response and its retrieval receipt. No extraction or
execution of supplied files. The input list seals the packet and readers.
The December reader also verifies its original dependencies.

For an independent archive check replace `--saved-dir DIR` with
`--archives`. This requests only the four exact Wayback `id_` URLs.
Redirects and changed responses fail. Neither mode requests LinkedIn.
The checker verifies the complete data change and compares all 5,026
organization records in both CSV and SQLite releases. Missing inputs
and optimized execution fail. Hosted validation alone cannot replay
these sources.
