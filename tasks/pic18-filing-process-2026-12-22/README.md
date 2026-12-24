# Process values from two filings · December 23, 2026

Built by: Claude Code (Anthropic)

ATLAS-33. Claim `atlas-filing-process-1222`. First user: John at PIC, looking up which plant does what. Check use on December 30.

This adds 3 process values on 2 PIC-18 plants, and one name that lets a permit match its company.

| Record | Added | Proof |
|---|---|---|
| Little Tikes, Hudson: plant SITE-000450 | blow molding | OSHA injury log for 2024, establishment 1226736: job title "Blow mold tech Sr" |
| Johns Manville, Milan: plant SITE-000981 | rubber calendering, rubber extrusion | Ohio EPA permit P0139406, page 20: "EPDM Rubber Roofing Line: calendering/extrusion line (2 calenders and 2 extruders)" |
| Johns Manville: company ORG-000911 | the name "Johns Manville-Milan Plant (EPA filing name)" | the same permit, page 5 |

`scripts/build_site.py` lists the two permit rows, so the Milan page labels them as a process and links the permit. Without that the page
showed a dash for their source.

Nothing else changes: no address, tier, status, date or material. A permit shows what the plant may run. It does not show output.

## Why 2 plants and not 7

The owner approved "Yes, about 7 plants" on December 22. [SPEC.md](SPEC.md) set the rules before any reading. Five plants fell out:

- **Two before the reading.** I searched each company's website for a second plant. Mercury Plastics says it has three plants in
  Middlefield, and its OSHA log covers more than one. Sure-Foot says it has two facilities, and I could not place the second.
- **Three in the reading.** Codex refused Charter Next Generation, Dura-Line and Smithers-Oasis. Gemini accepted them. A value
  needs both. Codex also refused a second value, injection molding, at Little Tikes.

[HELD.csv](HELD.csv) gives each reason. Both readers refused all 10 wrong items mixed into the set ([READS.csv](READS.csv)).

Two plants is under the SPEC's line of three, so I asked. The owner chose "Add the 2 plants, then stop" on December 23.

## Limits

- The November 22 permit pass held both rubber processes at Milan "only on the holder name". This batch settles that name with both
  readers, so SPEC rule 6 does not bar them.
- LT Molding Solutions, a division of Little Tikes, shares the Hudson address and has its own Atlas record (SITE-000454). The OSHA
  log gives "little tikes" as the company, and the merge check does not tie it to LT Molding.
- The website search read 150 of Johns Manville's pages and left most of its site unread. The permit names the Milan street itself.
- The permit search covers the documents in the store. A newer permit could exist at Ohio EPA.
- The provenance folder keeps one OSHA row with 12 of its 49 columns. It leaves out the injury text and dates.

## Check

```sh
python3 -B tasks/pic18-filing-process-2026-12-22/check.py --store "$ATLAS_STORE" --osha-zip ITA_Case_Detail_Data_2024_through_12-31-2025.zip
```

It rebuilds the five data files, replays both filings, puts every row to the merge check and plants errors. `--osha-zip` also finds
the row in OSHA's own file; RECEIPT.csv has its address and checksum.
