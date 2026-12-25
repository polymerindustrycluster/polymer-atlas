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
| #700 | 599 instruments, 24 access corrections, 6 industry statements, all | 226 | 100 values on 99 rows |
| #701 | 65 of 229 plants; a script compared all 229 with the Census answers | 0 | 0 |
| #705 | 4 of its 5 plants | 4 | 0 |

The other refusals were kept after reading: most were a different company name on the filing for the same owner and address, or access words
that sat on a second page. Two Miami University rows, EQP-000757 and EQP-000758, keep "fee for service": the facility tells users from outside to ask for its
rates. OpenAI refused them, and so did Claude at first. Three of the four in #705 passed when the full passage was shown. [readings.csv](readings.csv) lists every reading.

## What changes

**Access on 99 Ohio instruments.** #700 wrote "fee for service" for labs whose pages describe contract work but print no fee. SCHEMA §4.19 records access only
as the page states it, and #707 already used the stricter reading for other states.

- 63 rows go to "not stated". Three of them were changed by #700 and go back to what they were: EQP-000163 to EQP-000165.
- 30 rows go to "collaboration": the Toledo Polymer Institute and the Ohio State microscopy center describe contract research with industry.
- 6 rows go to "fee for service": Miami University's imaging center states a usage fee for all its equipment. It does not say whether outsiders can book.
- One class is fixed: the ALTTRAN rubber process analyzer is not a moving die rheometer.

After this, the 599 rows read: 269 not stated, 262 fee for service, 63 collaboration, 3 members, 2 internal only.

**Dates and pages on the 24 access corrections.** They kept the date of an earlier reading. All now carry December 24, 2026. For 17 rows whose access is stated on a page other
than the row's source, the note names that page.

**One trade name.** "United Feed Screws Limited" is added to ORG-001911, so the name of the merged record still finds the company. The other two merged names,
"Plastek Grp-Spectrum Molding &" and "Whirley Industries Harmar Street", are a cut-off label and a plant label, not names a company uses. They stay in the notes.

**16 lines in the inclusion log** for the 13 duplicates and 3 moves in #709, which logged none.

**Two lines outside the data.** `DECISIONS.md` gains owner rulings 9 to 12 of December 25. The report text of `scripts/liveness_sweep.py` states the closure rule that #722 writes into AGENTS.md.

## What is not done

- [waiting.csv](waiting.csv): the 12 plants whose status changed in #702, #705 and #709 with no evidence row, and the Meridian Adhesives headquarters, which moved from Houston to Charlotte.
  No evidence row is added here: each needs an archived page, or a source the evidence check does not accept yet.
- **Owner question:** does a commercial lab that sells testing, but names no price, count as "fee for service"? The rule as written says no. A yes would change 105 rows in the whole table, at
  eight hosts: EWI (27, a nonprofit), Troy Polymers (22), Plastic Technologies (20), ALTTRAN (17), TD Polymers (12), PolyInsight (4), NFM (2) and Q-Lab (1).
- Five University of Akron rows (EQP-000282, 283, 287, 294 and 298) go to "not stated" as equipment at the Olson Research Center. The university's polymer innovation center lists similar machines
  on [another page](https://www.uakron.edu/npic/pilot-processing/) and offers quotes. Neither page says they are the same machines.
- 38 size rows from #697 do not name the filing year in the claim. Evidence rows are append-only (SCHEMA §4.13), so they stay.
- The OpenAI reader saw filings, not plants. It could not tell from them whether a plant has since closed or been sold. For 10 filings from 2019 the exact record was not in
  the copy at hand, and the filing for the same address and year was used.
- It read page text that Claude had saved, under instructions Claude wrote.
- Activity dates on the newly sized plants went in separately, in #721.

## Check

```sh
python3 -B tasks/late-review-fixes-2026-12-25/check.py --base <commit before this change>
```

It rebuilds the tables from [corrections.csv](corrections.csv) and [inclusion_rows.csv](inclusion_rows.csv) and refuses 10 planted errors. It tests that access has quoted words,
not what they mean: that was the readers' work.
