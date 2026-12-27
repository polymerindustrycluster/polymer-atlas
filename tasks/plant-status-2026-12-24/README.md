# Plants that closed, moved, or were held twice

Built by: Claude (Anthropic)

Claim `atlas-plant-status-1224`. First user: PIC staff who look up a plant and should not be sent to one that is gone, or count one plant twice. Check use on 2027-01-24.

A reading of 2,139 plants against the web flagged 188 that looked closed, moved, sold, renamed or held twice.

| Result | Plants |
|---|---|
| Closed: active to closed | 2 |
| Moved away: old address set to closed | 3 |
| Looks gone, but no closing date: active to unknown | 3 |
| Held twice: extra row retired, plant kept once | 13 |
| Left as they were, with a reason | 167 |

No row was deleted and no evidence row was added. Readers from two model families, Claude and OpenAI, accept all 21 plant changes and all six company changes. Five company records changed, and the three companies kept in the merges gained a note:

- Three were one company recorded twice. Each now points to the record that is kept, as in earlier merges, and each adds one generated row to `relationships.csv`.
- Reichhold (ORG-002236) goes from active to unknown. Its only plant closed in 2005, and its description said the plant still ran.
- Continental Carbon (ORG-003539) no longer lists its closed Alabama plant in its description. With plants in two states, it also loses the derived `national_footprint` flag.

## Files

- [packet.csv](packet.csv): the 21 plants, each with its pages, word-for-word quotes, date and reason. `strength` marks the weak ones.
- [companies.csv](companies.csv): the company changes, with page, quote and reason.
- [corrections.csv](corrections.csv): every cell the packet changes, old and new. Written by `build.py`. Flags the repository derives afterwards, such as Continental Carbon's, are not in it.
- [holds.csv](holds.csv): the 167 left alone, and why. The last two columns count the pages cited and the pages opened again.
- [ready_for_second_reader.csv](ready_for_second_reader.csv): 129 new owners, operators, names, addresses and company merges, one line per page. SCHEMA asks for an evidence row for a new owner or operator, and the
  gate wants a second model family to read it. `openai_reader` gives that reading of each line and `openai_reason` says what was missing: 58 of 185 lines confirmed, 101 not supported, 9 wrong, 17 with a page
  that could not be read. Nothing from this file is applied. `caution` marks two weak ones.
- [leads.csv](leads.csv): Atlas facts that look wrong, and values held only on a retired duplicate. Not applied, and not all checked twice.
- [sources.csv](sources.csv): each page's address and the SHA-256 of the copy that was read. The copies are not in the repository.

## Choices to know about

- **No active company is left with only closed or retired plant rows.** Three stay active with no plant known to run, because every plant row they have left is `unknown`: ORG-002478 (North
  American Pipe), ORG-002605 (Gateway) and ORG-002704 (Cromaglass). Changing them needs a source about the company, so they are in `leads.csv`, and `check.py` prints their names.
- **Some duplicates wait for their company.** Seven more duplicates are real but wait until the company and the plant can change together. Five second
  companies were bought or renamed, one row to keep is too thin, and one (SITE-002559) needs a line taken out of the validator's debt baseline, which this batch does not touch.
- **A move is applied only if the company still has an open plant in the Atlas.** Kuraray and Meridian moved an office and keep several plants. Robin's new head office is already held. Spadone,
  Hultec and TemperPack moved a plant that the Atlas does not hold yet. Add the new plant, then close the old one.
- **A moved plant is marked `closed`, not `relocated_in_scope`.** The schema offers both. No site uses the second, the earlier case (SITE-004416) used `closed`, and the tools that count
  open plants leave out only `closed`. The note on each row says the business moved.
- **The better row is kept.** Three pairs were turned round for a higher tier or a fuller record: SITE-000781, SITE-004351 and SITE-002681 are kept. Where a retired row still holds something the
  kept row lacks, `leads.csv` lists it.
- **A retired duplicate keeps its size and other values,** as in earlier merges. Its date is the day it was retired, not a closing date.
- Where a source gives only a year or a month, the date is the last day of it, and the note says so.

## Retirement plan filings, checked after the merge

On December 25, 2026 Claude looked up 12 plants whose status changed (8 here, 3 in #705 and 1 in #702) in the Labor Department's Form 5500 files for plan years 2023 to 2025.
[form5500.csv](../rule-catch-up-2026-12-25/form5500.csv) lists the 96 filings found, by acknowledgement number.

A filing gives a mailing address, and sometimes also the place where the company works. Only the second can tie a filing to a plant (owner ruling of November 22, 2026, `DECISIONS.md`).
Six of the 96 state one. The other 90 show that the company filed, and nothing about the plant. Their streets are not published here.

| Plant | Status | What the filings show |
|---|---|---|
| SITE-002687 Ross Mould (#705) | `unknown` | One of 12 filings, for plan year 2023, states the plant's own address. Two later ones, for 2024 and 2025, state another street in the same city. |
| SITE-002746 Intertape | `unknown` | Three of 21 state a location: the head office in Sarasota FL. Nothing on the plant. |
| SITE-005804 Questech (#705) | `closed` | Four filings, none with a location. The company's active participants fell from 42 to 0, and its last return ends on May 29, 2026. |
| SITE-001836 Robin Industries, SITE-003358 Kuraray America, SITE-004380 Meridian Adhesives, SITE-006165 Viskase (#702), SITE-003972 Continental Carbon | `closed` | 9, 9, 6, 9 and 24 filings by the company, none with a location. |
| SITE-006335 Rubber Development (#705), SITE-002204, SITE-002594, SITE-002697 | first two `closed`, last two `unknown` | No filing found under the company's name. |

So no filing states the address of a plant that these batches marked `closed`, and none blocks a closure under AGENTS.md section 2 item 8. That is not proof that a plant closed: each change rests on
its own dated source. Two more filings, by Continental Carbon Group, have another employer number than the Atlas operator, Continental Carbon Company. They are in the list with no plant beside them.

The 13 retired duplicates were not looked up: none rests on a claim that a plant closed.

## Title of the merge

The merge commit of #709 says 28 plant rows. The right number is 21: seven duplicates were held before the merge.

## Limits

- One separate Claude reviewer read the batch twice. OpenAI's model then read the 28 plants of the second version on December 25, 2026 and could not confirm 18. A Claude reader opened those again. OpenAI then
  confirmed 11 of them, most with a better page or a narrower claim, and seven duplicates went to [holds.csv](holds.csv). See [AUDIT.md](AUDIT.md).
- Weakest rows: SITE-003382 and SITE-002769 (duplicates that no single page states outright), SITE-002204 (closed 2005, year only), SITE-003972 (the
  company first called it a suspension) and SITE-002746 (set to unknown from a 2017 report).
- Five held plants had no page opened again. SITE-002459 and SITE-002003 came with no page. The pages for SITE-001987, SITE-002173 and
  SITE-004340 sit behind a browser check. Ten more held plants had only some of their pages opened again.
- SITE-002178 (Berwick Offray) closed in 2025 but reopened in November 2025 under Berwick Industries, so it is held, not closed.
- **401 plants stay unsettled after two tries.** 485 plants with no answer the first time were searched again. 68 look open, 16 look changed and are among the 188 flagged, and 401 still have
  no clear answer. They are not listed here and nothing was changed on them.
- Layoff notices were treated as announcements. Several held plants may have closed since.

## Check

```sh
python3 -B tasks/plant-status-2026-12-24/check.py --base 1e02651d
```

It rebuilds the change from the base commit, compares `data/` byte for byte, and refuses 20 planted errors. One is an active company whose only plant is a retired duplicate. With
`--pages <folder>` it also looks for each quote on its saved page.
