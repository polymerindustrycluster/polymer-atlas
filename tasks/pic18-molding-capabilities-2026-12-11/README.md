# Injection molding at eight PIC-18 plants

## Pass journal, 2026-12-11

Builder and sole integrator of record is Codex. The pass starts at
`a81f67cff39f06d04f0a96458660ee6824228983`. Both existing files
matched their pre-pass backups. The scope before application is the nine
sites in [packet.csv](packet.csv), one exact §3.6 process, eight
`company_disclosed` additions and one hold. Preserve every existing
capability, site, evidence row and basis label. The term describes the
operator's disclosure as read on December 11 in Ohio. It makes no claim
about current production, outside work, capacity or program participation.

After the independent operator ZIP updates merged, the full delta and
source replay use base `0eff5bd55b270d6eceec2550758aa16148415379`.
All eight additions, page receipts and source pins are unchanged.

The first test at Berea produced five additional exact program matches.
Withdrawing that claim restored all 392 prior Ohio pairs. Ten negative
tests failed as expected before the other sites were assessed.

`python3 scripts/atlas.py next-id CAP --audit --json` found 592 rows,
no duplicate or higher reservation, and next ID `CAP-002005`. Across
reachable history 607 distinct IDs appeared, including 15 absent from
the table. The highest absent ID was `CAP-001503`. The earlier queue
reservation ends at `CAP-001999`. The last issued ID is `CAP-002004`.
Append `CAP-002005` through `CAP-002012` in packet order.

## Which sites qualify

The selection started with 62 active tier A–C Ohio sites in PIC-18
carrying the exact process token at `3dc40571`. A manual screen found
14 production leads. Five already had live rows at that time and still
do (sites 72, 105, 117, 119 and 1487). The other nine are the entire
packet. The current 64-site frame adds Apollo and Universal, already
covered by CAP-000491 and CAP-002004. No other process enters this pass.
Those counts describe selection only. The site tag supplies no proof.

The following readings apply §4.15 at the named plant. Each address
evidence ID in the packet establishes location only. The claim itself
comes from the operator page. The claims file therefore leaves the
evidence ID empty. See [exact passages](quotes.csv) and
[page receipts](CAPTURES.csv).

| Site | Grounds for the decision |
| --- | --- |
| 000039 | Landmark places manufacture in Akron. The same operator's address page identifies Kelly Avenue. Its product line alone says nothing about contract work. |
| 000361 | The equipment entry follows the Valplast Street address within Flambeau's Middlefield block. Ignore the earlier navigation hit and the Wadsworth link. |
| 000418 | J&O describes itself as a custom injection molding facility. Its mission puts these services at its centrally located Ohio facility. The Rittman manufacturing section describes production and warehousing there. Its address page matches Sheets Road. The company history alone would fail. |
| 000420 | JACO Manufacturing explicitly assigns molded parts to Berea. The address record resolves Geiger Street. Jaco Products in Middlefield is a different operator. |
| 000631 | Sun State describes its facility and injection molding machines in the same sentence. The page identifies Kevin Street in North Canton. Ignore service headings. |
| 000655 | **STILL_UNCERTAIN**. The certificate alone lacks an operator statement binding production to this plant. |
| 000971 | Premere places molding and mold building together. Its second page names injection molding and links in-house production to Bolivar Industrial Park. The street record resolves Fort Laurens Road. |
| 001390 | Elyria Plastic Products describes its own production of molded parts. Its second page names Taylor Street as its current facility. The equipment totals disagree, so no count enters the claim. |
| 001770 | The Novatex body names its Ashland facility and describes injection presses in house. The page also gives the Faultless Drive address. The heading alone would fail. |

## Replay

At this application tree with both Git ancestors available, run
`python3 -BI tasks/pic18-molding-capabilities-2026-12-11/check.py`.
Allow network access to the listed pages and temporary space for three
successive SQLite builds. The check verifies all eight archived pages,
the eight live pages and four supporting location pages. Missing
responses or changed normalized text fail. Archived HTML must also
match byte for byte. Live HTML may vary around unchanged main text.

The timestamps are UTC. The read date in the table uses Ohio local
time. Archive dates precede the read and fall within this screen's
two-year window. The archive and live receipts for J&O and JACO have
different main text hashes. Each version supports the same quoted
claim. Offsets count Unicode characters from zero in
`check_evidence_binding.capture_text`. The separate body check excludes
headings. Context locates a plant and never supplies a process on its
own. The pins cover the reviewed excerpts and receipts. No page body
is distributed.

The named check compares every capability byte against the base plus
the append and rejects any other data change. It compares exact terms,
source rows and operator IDs across all Ohio site and Ohio program
pairs, reverses each addition separately and withdraws all eight in
a scratch database. A shared term indicates a possible topical fit only.

### Novatex capture correction

On December 12 UTC (December 11 in Ohio), the June 16 archive URL
returned HTTP 302. The fetcher stopped before reading the body. A
separate direct read of the April 22 snapshot verified a different
HTML digest and identical normalized text. The Ashland facility,
operator name, in-house presses and Faultless Drive address replay
at offsets 419, 1342, 1766 and 2037. The address supplies location
context. The first three passages occur in the body. Only the April
snapshot supports the archived reading here. No site or capability
value changes. The redirect regression is
`scripts.test_check_evidence_binding.WebProofs.test_fetch_rejects_redirects_before_reading_body`.
