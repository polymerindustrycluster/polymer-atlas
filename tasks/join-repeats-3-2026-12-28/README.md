# Join three repeated companies, each with its plant

Built by: Claude (Anthropic)

First user: PIC staff who look up a company and should find it once, with all its plants. Check use on 2027-01-28.

The Atlas held three plants twice: once under the company that runs them now, and once under an older or a longer name. **No record is deleted.** Each older record stays, marked, and points to its company. Its plant stays too, as a retired repeat of the row that counts.

| Record | Company | Status | Proof |
|---|---|---|---|
| Optinova Plymouth Meeting Facility (ORG-002571) | Optinova Valley Forge (ORG-002616) | merged | [Pennsylvania's fact sheet](https://files.dep.state.pa.us/water/wastewater%20management/edmrportalfiles/permits/PA0050016_FACT_SHEET_20250429_DRAFT_V2.pdf) for water permit PA0050016 names both, at one address |
| Classic Industries Corporation (ORG-002457) | Technimark, LLC (ORG-002462) | acquired, 2015-12-08 | [Technimark's news page](https://www.technimark.com/technimark-acquires-ci-medical-technologies/), dated that day; [the announcement](https://www.biospace.com/b-technimark-b-acquires-leading-medical-component-manufacturer-b-ci-medical-technologies-b) on Ci Medical's first name; Technimark's OSHA filing for 2025 for "Classic Industries" (record 3025390) |
| KLW Plastics (ORG-002063) | BWAY (ORG-006250), now part of Mauser Packaging Solutions (ORG-000717) | acquired, 2016-09-12 | [BWAY's announcement](https://www.prnewswire.com/news-releases/bway-acquires-klw-plastics-300326364.html); Mauser's OSHA filing for 2025 for "BWAY Corporation-Monroe" (record 3116144) |

The streets, side by side:

| Plant | On the older record | On the company's record | In the proof |
|---|---|---|---|
| Optinova | 416 School Lane, Norristown | 435 School Ln., Plymouth Meeting | 435 School Lane, Plymouth Meeting |
| Technimark | 149 Devereaux Dr., Latrobe | 149 Devereux Dr., Latrobe | 149 Devereux Drive, Latrobe |
| Mauser | 980 Deneen Ave, Monroe | 980 Deneen Ave., Monroe | 980 Deneen Ave., Monroe |

- **Optinova.** The two streets differ. EPA holds water permit PA0050016, the one in the fact sheet, under 416 School Lane (EVD-410569), so both streets are one plant.
- **KLW.** A note of October 29 held that Mauser had no plant in Monroe. OSHA's filing shows one, at KLW's street. BWAY bought KLW in 2016 and became part of Mauser in 2018. So KLW's record points to BWAY's, which already points to Mauser's, and the plant is held under Mauser.
- **Dates.** Each announcement gives its own date, not the day the sale closed. The record carries it and says so; the date on the relationship stays empty.

## What changes

| Table | Rows |
|---|---:|
| `organizations`: the three older records. Classic Industries also gains its later name, Ci Medical Technologies | 3 |
| `organizations`: a note on each company that stays | 3 |
| `sites`: the three repeats, retired | 3 |
| `sites`: a note and a source on each plant that stays | 3 |
| `registry_links`: two EPA numbers go to the plant that stays ([REMOVALS.csv](REMOVALS.csv)) | 2 |
| `relationships`: one generated edge for each record | 3 |

- **No plant closed.** A retired repeat is marked `closed` because the Atlas has no other word for it, and each note says that the plant runs.
- No evidence row is added or moved. Codes and descriptions on an older record stay there.
- One line leaves `scripts/validate_debt_baseline.json`, the list of old exceptions: ORG-002571 no longer breaks a rule.

## Left for later

- Spectra Group Ltd., Inc. (ORG-001440) and Formlabs Ohio (ORG-001552) are both held at 27800 Lemoyne Rd., Millbury. Formlabs says that it bought Spectra Group Photopolymers LLC. No source found says that this LLC is the company on our record, so the join waits for one.
- BWAY's record still holds an active plant in Cedar City, Utah (SITE-008319).
- Technimark's plant in Latrobe has industry code 236210; its OSHA filing says 326199.

## Replay

```
python3 -B tasks/join-repeats-3-2026-12-28/check.py --base <the commit on main before this change> --store <the atlas store>
```

It needs Python 3.12 or later, and pdftotext.
