# Four more companies linked to their owner

Built by: Claude (Anthropic)

First user: PIC staff who ask what a large company owns. Check use on 2027-01-28.

| Company | Owner | Proof |
|---|---|---|
| 3form (ORG-004817) | Armstrong World Industries (ORG-002440) | the owner's SEC list, year ended 2025-12-31 |
| Technetics Group (ORG-002390) | Enpro (ORG-002882) | its own page, archived 2026-12-22: "As a division of Enpro Industries" (Enpro's name until 2023) |
| Dimex LLC (ORG-000793) | Westlake (ORG-003067) | its own page, archived 2026-07-14: "Dimex was acquired by Westlake Corporation" |
| Snyder Industries (ORG-004866) | Tank Holding (ORG-003687) | its own page, archived 2026-07-18: "Became part of Tank Holding Corp." |

- **What changes.** Each record gets its owner, one evidence row, one archived copy and one generated edge.
- **Two old doubts are settled.** The second batch left out 3form and Technetics because the notes on two owners told of plants in Lancaster and Hatfield, PA, that others run. Both plants moved to their operators on December 28, 2026 (`tasks/plant-operators-2026-12-28/`). `owners.py` names the two sentences. They stand on the two owners' records, and one also on AHF's own plant in Lancaster; `check.py` holds that. The filter knows a fixed set of phrases, so it can miss a doubt written another way; the reader and the reviewers look too.
- **Second reader.** Google (Gemini Helium) read nine items blind, four of them wrong or unproven. It accepted these four and Rohm and Haas Chemicals, and refused the four (`readings.csv`). This is its second run: in the first, Technetics' proof was Enpro's list. It accepted the same five and refused the same four both times.
- **Technetics and the SEC list.** Enpro's list gives Technetics Group LLC 100 percent, but it gives other subsidiaries less, and SCHEMA §4.13 rules out a page that does. So the link rests on Technetics' own page.
- **A later sale.** Web searches on December 28, 2026 found none for any of the four.

## Left for later

- Rohm and Haas Chemicals LLC (ORG-002730) is on Dow's list. Our record names Rohm and Haas Company as its ultimate owner, and the binding gate holds a link that disagrees with the record.
- Technetics still shows Hatfield as its head office, and industry codes from that plant.
- Trans Western Polymers is on Reynolds' list, but our record calls it "Transwestern Polymer". The name needs its own source first.

## Replay

```
python3 -B tasks/owner-links-3-2026-12-28/check.py --base <the commit on main before this change> --pages <the store>/provenance/owner-links-3-2026-12-28
```

It needs Python 3.12 or later.
