# Additional lab services · 2026-12-21

## Pass journal

Claim `atlas-lab-services-1221`. Start at 91e50cde750bc118d3ebe5c169b793e623d0e59c.
The integrator backed up the tables, scripts and queue privately before editing them.
Acceptance requires explicit service listings from each host, exact method identities,
preserved qualifications, byte-identical earlier data, searchable additions and agreement
between both CSV files and SQLite. The first users are PIC staff and buyers searching
for a specific method. Check use on December 28.

Read the [Chemsultants physical tests](https://www.chemsultants.com/adhesive-testing)
and [ACE analytical services](https://ace-laboratories.com/laboratory-testing-services/analytical-testing/)
on December 21 using the December 19 captures from the preceding Lab Finder release.
The original URL, capture date and digest are in that release's packet. INPUTS.sha256
pins the same originals. These are company offers under §4.25. Leave site, program,
equipment, material, request link and price unspecified. The three earlier Chemsultants
request exceptions do not extend here. No site or accreditation assignments change.

- Chemsultants lists 67 physical codes. Keep the 15 existing offers and add 51 in source
  order as LTO-000137 through LTO-000187. Hold ASTM D3463 because the static shear
  label conflicts with the [standard listing](https://standards.globalspec.com/std/1728763/astm-d3463).
  Do not substitute D3654. Treat the space in D 3811 as typography. Preserve all six
  ISO editions, including part 2 of ISO 8510. FTM is the prefix in the FINAT section.
  Lab Finder now recognizes it in the same way as PSTC.
- Reuse the exact codes D3652 for thickness, D1002 for shear, D3759 for tensile and
  elongation and E96 for water vapor transmission. Preserve the provider's descriptions
  or limits on the offer. Similar names under different codes remain distinct.
- ACE lists 14 service cards. Add LTO-000188 through LTO-000193 from cards 1, 2, 5, 7,
  12 and 14. Record chromatography as one group and only the solvent swell component
  of the cure card. Titration carries D6869. Keep the separate moisture heading out
  pending clarification of overlap. Expand ICP-OES and XRF for search. The regulatory
  references describe testing context and confer no approval.
- Allocate above the maxima of 438 methods and 136 offers. The 53 new definitions
  span TST-000439 through TST-000491. The catalogue now has 491 methods and 193
  service offers across all hosts. Earlier rows retain their original bytes.

## Replay

Run from this revision with the two original captures available.

```sh
python3 -B scripts/build_sqlite.py
python3 -IB tasks/lab-services-2026-12-21/check.py --store "$ATLAS_STORE"
(cd scripts && python3 -B -m unittest test_lab_finder test_build_site)
python3 -B scripts/validate.py
python3 -B scripts/check_row_loss.py --literal --base 91e50cde750bc118d3ebe5c169b793e623d0e59c
```

The replay verifies both original hashes, both reviewed table hashes, earlier bytes,
provider sections, ordered code coverage, ACE cards and SQLite parity. It plants a
missing service, site assignment, request link and duplicate offer. The search test
distinguishes FTM 1, FTM11 and ISO 1. Reviewers must compare method meanings to
the original text. Hashes alone cannot do that.

To withdraw a service, use its withdrawal date in a reviewed correction. Keep its ID,
method definition and all unrelated work.
