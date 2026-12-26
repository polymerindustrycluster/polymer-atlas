# Corrections from the late second reading of six December 24 batches

Built by: Claude (Anthropic)

Claim `atlas-late-review-fixes-1225`. First user: a company checking whether an Ohio lab sells testing to outsiders. Check use on 2027-01-24.

PRs #699, #700, #701, #702, #704 and #705 merged on December 24 with no reviewer from another model family. OpenAI GPT-6.2 Sol read them on
December 25, against the pages and filings they cite. [readings.csv](readings.csv) lists every reading as it was made that day. A Gemini reviewer then refused the
first draft of this change, because it corrected some access values and left others that rest on the same kind of words. This version applies one rule to every row of #700.

## The rule

SCHEMA §4.19 records access "as the page states it; otherwise `not_stated`". As #707 already reads it for other states:

- "Fee for service" needs words that state a charge: a fee, a rate, a price, a quote or cost recovery. Selling tests, contract work or welcoming outside users is not enough.
- "Collaboration" needs a word for working together: collaborate, partner, cooperative agreement or "work with". Contract research alone is not one, and neither is an open invitation.
- The words must be held in this repository, for the page the row's access rests on. The same words on the same page always end the same way.

[access_review.csv](access_review.csv) has one decision for each of the 111 distinct access quotes, covering all 408 rows of #700 that stated an access. Each row that keeps
one shows the words and where they are held. Each row that loses one says why. The quotes were read one by one, not matched by keyword.

**What was opened.** No live page was fetched, and the 200 pages #700 saved could not be opened, because they are not in the shared store. The decisions rest on the words the repository holds. Twelve
older copies of lab pages in the store, saved December 14 to 20, were read to check the December 19 packet's words and to write the holds. "Not stated" here means that the held words do not state it.
It does not mean that the lab refuses outside work.

## What changes

**Access on 162 Ohio instruments.**

- 153 rows go from "fee for service" to "not stated". Three of them were changed by #700 and go back to what they were: EQP-000163 to EQP-000165.
- 6 rows at the Ohio State microscopy center go from "fee for service" to "collaboration". Their own words are "from contract research to collaborative projects".
- 2 rows go from "collaboration" to "not stated", and 1 from "internal only" to "not stated".
- No row becomes "fee for service".

After this, the 599 rows of #700 read: 368 not stated, 190 fee for service, 37 collaboration, 3 members, 1 internal only. Of its 24 access corrections, 21 stay "fee for service".

Four groups the first draft had wrong or uneven:

| Group | Rows | Now | Why |
|---|---:|---|---|
| Toledo Polymer Institute | 24 | not stated | "Contract research" states no charge and no joint project |
| National Polymer Innovation Center, Akron | 15 | not stated | Its words offer services and name no charge. Three rows share a sentence with five Olson Research Center rows, which also go to "not stated" |
| Akron Rubber Development Laboratory | 26 of 33 | not stated | Seven rows keep "fee for service": their page offers a quote |
| Flex-Pack Engineering | 12 | fee for service, kept | The same page says "Call today for a quote today!" The [December 19 lab finder packet](../lab-finder-2026-12-19/packet.json) holds those words |

21 rows at Bowling Green ("External and industry partners are welcome to inquire") and 6 at Ohio University ("would like to work with the Institute") keep "collaboration".
#707 accepts words of that kind.

**One class.** The ALTTRAN rubber process analyzer, EQP-000252, is not a moving die rheometer. #707 records the same instrument under `other_specified_in_notes`.

**Dates on the 24 access corrections.** They kept the date of an earlier reading. The #700 source list shows each row's page read on December 24, 2026, and they now carry that date.

**Notes on 27 rows** name the page that states the access, where it is not the row's source.

**One trade name.** "United Feed Screws Limited" is added to ORG-001911, so the name of the merged record ORG-002027 still finds the company. The other two merged names,
"Plastek Grp-Spectrum Molding &" and "Whirley Industries Harmar Street", are a cut-off label and a plant label, not names a company uses. They stay in the notes.

**16 lines in the inclusion log** for the 13 duplicates and 3 moves in #709, which logged none.

**One decision entry.** `DECISIONS.md` gains owner rulings 9 to 12 of December 25, with what is in force and what waits.

## What is not done

- [holds.csv](holds.csv): the rows most likely to win a value back, the words that point that way, and what would settle each. Six Miami University rows are there. The first draft made them "fee for
  service" on words that no held page shows, so they stay "not stated".
- [waiting.csv](waiting.csv): the 12 plants whose status changed in #702, #705 and #709 with no evidence row, and the Meridian Adhesives headquarters, which moved from Houston to Charlotte.
  No evidence row is added here: each needs an archived page, or a source the evidence check does not accept yet.
- The report text of `scripts/liveness_sweep.py` is not changed. The first draft added a closure rule that is not in AGENTS.md until #722 merges. That line belongs in #722 or after it.
- **Owner question:** does a commercial lab that sells testing, but names no price, count as "fee for service"? The rule as written says no. A yes would change 133 "not stated" instruments in the whole
  table, at ten hosts: EWI (27, a nonprofit), Akron Rubber Development Laboratory (26), Troy Polymers (22), Plastic Technologies (20), ALTTRAN (17), TD Polymers (12), PolyInsight (4), CCSi (2), NFM (2)
  and Q-Lab (1).
- The table of lab tests still says "fee for service" for 27 tests at Akron Rubber Development Laboratory, 13 at EWI and 6 at the National Polymer Innovation Center. Each rests on its own page with a
  quote link or price, not on the instrument pages judged here.
- 38 size rows from #697 do not name the filing year in the claim. Evidence rows are append-only (SCHEMA §4.13), so they stay.
- The OpenAI reader saw filings, not plants. It could not tell from them whether a plant has since closed or been sold. For 10 filings from 2019 the exact record was not in
  the copy at hand, and the filing for the same address and year was used.
- Activity dates on the newly sized plants went in separately, in #721.

## Who read it

The OpenAI reader read page text that Claude had saved, under instructions Claude wrote. It refused 226 of the 629 readings it made of #700, and 99 rows were marked "corrected" for the first draft. 93 of those
99 are corrected here and the six Miami rows are held. This version changes 69 more rows, and on them it departs from the
December 25 outcome: the OpenAI reader had accepted 24, and had refused 45 that Claude then kept. So the "corrected" rows in readings.csv no longer equal the rows changed here. Claude, the builder, made the 111 decisions in this version. No other model family had read them when this was written. There is no `AUDIT.md`
yet: no row in `data/` carries this batch's label, and the record belongs to the reviewers.

## Check

```sh
python3 -B tasks/late-review-fixes-2026-12-25/check.py --base <commit before this change>
```

It rebuilds the three tables from [corrections.csv](corrections.csv) and [inclusion_rows.csv](inclusion_rows.csv), ties every access to its decision and its words, and refuses 50 planted errors: wrong fields,
records, dates, fees, notes and log lines, edited tables and edited packet files. It tests that the words are held and that they name a charge or working together. It cannot test that a reader understood them.
