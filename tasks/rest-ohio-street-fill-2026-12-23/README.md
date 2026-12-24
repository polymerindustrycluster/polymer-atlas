# Streets from dated filings, Ohio

Built by: Claude (Anthropic)

ATLAS-26. Owner answers 2026-12-23: "Yes, all 114" for Ohio outside PIC-18, and "Build it, keep it on this Mac" for the Northeast
Ohio blanks. Claim `atlas-rest-ohio-streets-1223`. First user: PIC staff who look up a plant's address. Check use on 2027-01-20.

This runs the [November street builder](../pic18-street-fill-2026-11-22/README.md) on every active Ohio site without a street.
`build.py` loads that builder and swaps its site list; `check.py` does the same with its raw-row replay. The rules are November's,
plus the strict filing gate of 2026-12-01 and four holds.

## Acceptance, written before the data changed

1. A site gets a street only from a dated physical filing (five years to 2026-11-22), under a name the record holds, in its city.
2. All such filings must agree, no newer filing may show another street, and no other site may claim the street.
3. The binding gate passes every evidence row, and each row replays from the raw file.
4. No other column changes, except a blank size band where the same rules give one, and the activity date that
   `scripts/derive_last_activity.py` writes once a site has a street. (Amended the same day, after the first run: the activity
   dates were not in the first version, and the test suite requires them.)

## Result

Unit: active tier A to C sites in Ohio with no street. There were 634: 483 outside the 18 counties and 151 inside.

| Decision | Outside PIC-18 | PIC-18 |
|---|---:|---:|
| Street filled | 102 | 1 |
| No dated filing at a held name and city | 191 | 101 |
| No quote the binding gate can pass | 92 | 18 |
| Dated filings disagree | 67 | 21 |
| Newer filing in another city | 13 | 2 |
| Another site holds or claims the street | 8 | 4 |
| EPA registry address on a tier A or B site | 6 | 3 |
| Record's notes do not carry the filed house number | 3 | 1 |
| Filing names a headquarters, not the plant | 1 | 0 |

The 103 are 22 tier A, 30 tier B and 51 tier C. 39 also gain a size band and 85 an activity date. 142 evidence rows, all
`government_filing` or `registry`. Fifteen sites leave the validator's debt list.

## What was added to November's rules

- **Strict gate.** A filing must name the operator, match the site's city and ZIP, and carry its number and period. The builder now
  tries the next filing when one fails. The first run of this batch missed this rule; 54 of its 155 evidence rows failed.
- **Notes.** Reading the first 114 found three named plants whose filing is for a sister building: Allied Moulded Plant 3
  (SITE-000709), MTM Factory 01 (SITE-001047) and Sunstar Automotive (SITE-001550). A street now needs its house number in the
  record's notes. The notes only block a street; they are never its evidence (owner ruling 2026-11-26).
- **Shared street.** A street stays out if another listed site's filings name it too.
- **Size.** A band already held stays.
- **Headquarters.** Hexion (SITE-000948) is a plant record, but its filings name the Columbus headquarters. Codex found it. Of the 417
  filings behind the 104 streets, no other site's name a headquarters, and `check.py` now refuses one that does.

## How right is it?

- **Repeat.** On the 110 November sites still blank, November's own builder gives November's decision every time.
- **Hidden streets.** 419 Ohio sites take their street from the company's own page. With it hidden, November's builder filled 98 and
  gave the same house number at 96. Nearly all 98 are in PIC-18. Neither test ran on today's builder. Compared with the first run,
  the rules above dropped eight streets outside PIC-18 and changed none.
- A company with an unrecorded second plant in the same city can still be wrong.

## Leads, not acted on

- Possible duplicate records at one street: SITE-000720 and SITE-003870; SITE-000766 and SITE-001346; SITE-000902 and SITE-000903;
  SITE-001180; SITE-001038; SITE-000480; SITE-001416, SITE-001417 and SITE-001418.
- 245 Commerce Way, Upper Sandusky, appears in filings by Bridgestone APM (to 2021) and Archem America (2022). SITE-001494 and
  SITE-001677 may be one plant.
- Filed size differs from the held band: SITE-000805, SITE-000858 and SITE-001550.
- ZIP or city differs between the record and the filing: SITE-000112, SITE-000914, SITE-000980 and SITE-001217.

- SAM.gov is the only agreeing source at 55 sites. The gate accepts SAM.gov since #694, and 30 of them (2 in PIC-18) would pass. They
  are a later batch.
- From the review: earlier filings give Suite 350 at SITE-001444 and Suite B at SITE-002014. SITE-001068 carries the filing's
  misspelling of "Avenue". The activity filings at SITE-000589 and SITE-000723 carry another ZIP.
- SITE-000948 needs a plant address or a site type of headquarters.

## Not done

- No live source was read. The filings are the store snapshot of 2026-11-22.
- Gemini has not read this batch, and Codex has not re-read the Hexion fix. The owner said to merge on December 23.

## Check

```sh
python3 -B tasks/rest-ohio-street-fill-2026-12-23/check.py --base <commit before this change>
python3 -B scripts/check_evidence_binding.py --new-since origin/main
python3 -B scripts/validate.py
python3 -B scripts/check_row_loss.py --base origin/main
python3 -B scripts/run_tests.py
```

`check.py` needs the store and takes about four minutes to hash it. It refuses another company's quote, a wrong street, a missing
evidence row, a wrong band, a sister plant's street, a street two sites claim and a headquarters filing on a plant.
