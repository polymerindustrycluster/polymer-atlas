# Ohio charter links · December 12, 2026

## Pass journal

Starting at `a9446b47b783715df325028f59943ba0da64a0f6`, preserve a
byte copy of the link table and all previous links. Apply the
[December 12 decision](../../DECISIONS.md#2026-12-12--ohio-charter-numbers-for-76-screened-pic-18-organizations)
only to blank organization links in the 76 previously screened records.
The pilot matched three exact registrations and rejected switched
numbers, a duplicate, an existing link and a disputed title.

The source frame had 984 owners, 700 results, 596 marked FOUND and
73 set aside for review. Of the 54 existing Ohio charter links, 35
were in that frame. The screen required an active Atlas organization
with an active tier A–C site in PIC-18, an unchanged input label,
an exact legal title, compatible form and a unique active registration.
It excluded prior names, competing owners or numbers, earlier
same-name collisions and parent or successor links. Loose comparisons
only rule out candidates. They never establish a match.

Read the histories of all 76 before selecting 69. Seven stay blank
because of competing titles, unclear selections or merger history.
Of the 69, the Atlas records 43 corporations, 12 LLCs and 14 unknown
forms. For the 14, both source readings agree on the form and the
full title is compatible. No Atlas form changes. A business name
or registration alone says nothing about activity at a site.

Append the 69 rows in organization ID order to the 7,992 rows in
`data/registry_links.csv`. Each gets one verbatim Ohio number and
an empty site key. This takes Ohio links from 54 to 123 overall and
from 33 to 102 among the 792 owners of active tier A–C PIC-18 sites.
No other data changes. The organizations receiving links have 71
such sites. Their strongest qualifying site tiers are A for 20
owners, B for 18 and C for 31. No tier changes.

## Source and replay

Every row in [links.csv](links.csv) cites the
[Ohio Secretary of State Business Search](https://businesssearch.ohiosos.gov/)
via the original December 7–11 session record. Use the entity number
as the portal key. The dated transcriptions are the readings available
for replay. The structured results summarize those same sessions.
There was no fresh portal lookup. Filing status only screens the
registration. A filing date never supplies the lookup date.

In the private ZIP, under `ohio-sos-pic18-run-2026-12-07`, follow
`session_line` to the file and line, `results_line` to the corresponding
row of `results.csv` and `report_line` to the session heading in
`record.md` that dates `as_of`. Count from one, including CSV headers.
Use the session heading even where the original frame grouped two
sessions together. The first [checksum](INPUTS.sha256) identifies the
supplied ZIP. The remaining paths under the logical root `raw/`
identify its members, including the source manifest. Read in place
without extracting files or running anything from the ZIP.

From a clean checkout of the pass head with its base available, run

    python3 -B tasks/pic18-ohio-charters-2026-12-12/check.py --bundle /path/to/private.zip

The checker verifies the input hashes, replays the 16 sessions and
recomputes the screened set. It pins the reviewed subset by ID and
reconstructs the proof and exact append from the two readings. Reviewers
must still read the selections and histories. Hosted checks alone cannot
do this. The checker also tests planted defects and undoes the append
on a copy, requiring byte equality with the base. For an actual reversal
remove only the matched new rows after checking for later edits.
