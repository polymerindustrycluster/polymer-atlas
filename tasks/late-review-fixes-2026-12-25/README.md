# Corrections from the late second reading of six December 24 batches

Built by: Claude (Anthropic)

Claim `atlas-late-review-fixes-1225`. First user: a company checking whether an Ohio lab sells testing to outsiders. Check use on 2027-01-24.

PRs #699, #700, #701, #702, #704 and #705 merged on December 24 with no reviewer from another model family. OpenAI GPT-6.2 Sol read them on
December 25, against the pages and filings they cite. Every refusal was then read again by Claude.

## Result

| PR | What was read | Refused at first | Wrong on main |
|---|---|---:|---:|
| #699 | 480 sizes, all | 7 | 0 |
| #702 | 146 sizes, all, and the Viskase closing | 1 | 0 |
| #704 | 153 sizes, all | 4 | 0 |
| #700 | 599 instruments, 24 access corrections, 6 industry statements, all | 226 | 102 values on 101 rows |
| #701 | 65 of 229 plants; a script compared all 229 with the Census answers | 0 | 0 |
| #705 | 4 of its 5 plants | 4 | 0 |

The other refusals were kept after reading: most were a different company name on the filing for the same owner and address, or access words
that sat on a second page. Three of the four in #705 passed when the full passage was shown. [readings.csv](readings.csv) lists every reading.

## What changes

**Access on 101 Ohio instruments.** #700 wrote "fee for service" for labs whose pages describe contract work but print no fee. SCHEMA §4.19 records access only
as the page states it, and #707 already used the stricter reading for other states.

- 65 rows go to "not stated". Three of them were changed by #700 and go back to what they were: EQP-000163 to EQP-000165.
- 30 rows go to "collaboration": the Toledo Polymer Institute and the Ohio State microscopy center describe contract research with industry.
- 6 rows go to "fee for service": Miami University's imaging center states a usage fee for all its equipment. It does not say whether outsiders can book.
- One class is fixed: the ALTTRAN rubber process analyzer is not a moving die rheometer.

After this, the 599 rows read: 271 not stated, 260 fee for service, 63 collaboration, 3 members, 2 internal only.

**Dates and pages on the 24 access corrections.** They kept the date of an earlier reading. All now carry December 24, 2026. For 17 rows whose access is stated on a page other
than the row's source, the note names that page.

**One evidence row.** EVD-485566 answers EVD-024947, which still read the closed Viskase plant in Osceola as active. The source is EPA's air permit record.

**One trade name.** "United Feed Screws Limited" is added to ORG-001911, so the name of the merged record still finds the company. The other two merged names,
"Plastek Grp-Spectrum Molding &" and "Whirley Industries Harmar Street", are a cut-off label and a plant label, not names a company uses. They stay in the notes.

**16 lines in the inclusion log** for the 13 duplicates and 3 moves in #709, which logged none.

## What is not done

- [waiting.csv](waiting.csv): 11 plants whose status changed with no evidence row to answer the old one, and the Meridian Adhesives headquarters, which moved from Houston to Charlotte.
  Each needs an archived page, or a source the evidence check does not accept yet.
- 38 size rows from #697 do not name the filing year in the claim. Evidence rows are append-only (SCHEMA §4.13), so they stay.
- The OpenAI reader saw filings, not plants. It could not tell from them whether a plant has since closed or been sold. For 10 filings from 2019 the exact record was not in
  the copy at hand, and the filing for the same address and year was used.
- It read page text that Claude had saved, under instructions Claude wrote.
- Activity dates on the newly sized plants are a separate change.

## Check

```sh
python3 -B tasks/late-review-fixes-2026-12-25/check.py --base <commit before this change>
```

It rebuilds the tables from [corrections.csv](corrections.csv), [evidence_rows.csv](evidence_rows.csv) and [inclusion_rows.csv](inclusion_rows.csv) and refuses 13 planted errors.
[epa_permits.csv](epa_permits.csv) holds the fields used from EPA's answer, with the checksum of the full answer.
