# Four plant sizes withdrawn, two plants marked closed

Built by: Claude (Anthropic)

Claim `atlas-live-size-corrections-1224`. First user: PIC staff who look up one of these plants and should not see a size for a factory that is gone. Check use on 2027-01-24.

The December 24 size batches ([filings](../national-size-bands-2026-12-24/README.md), [inspections](../national-inspection-sizes-2026-12-24/README.md)) put 626 sizes on the
site. Reviews of a later batch showed that sizes resting on filings from before 2024 were often out of date. So 160 of the 626 were read again: all 138 that rest on a
record from before 2024, and 22 newer ones where another firm or a newer record turned up at the address.

## Changes

| Site | Change | Why |
|---|---|---|
| SITE-005804 Questech, Rutland VT | active to closed, size withdrawn | A tile distributor's list cites "the Questech factory closure" (August 2025). The production lines were auctioned in March 2026. |
| SITE-006335 Rubber Development, Waverly IA | active to closed, size withdrawn | The equipment was auctioned in November 2023, "Owner Retiring". The whole building was later for lease. |
| SITE-002687 Ross Mould, Washington PA | active to unknown, size withdrawn | EPA flags the plant closed and the local paper calls it "the former Ross Mould site". No source gives a date. |
| SITE-003797 S. Bravo Systems, Commerce CA | size withdrawn | The company's site now gives a Montebello address. The move is likely but not stated anywhere. |
| SITE-012007 T-N-T Plastics, Perryville MO | note only | The 50-99 may be too high. No later headcount settles it. |

The cells are in [corrections.csv](corrections.csv). The size evidence rows stay: they are true for their year, and evidence is never deleted. **No evidence row goes with
the status changes**, because the gate needs a reading by a second model family and a web archive copy, and neither was available.

The organization records still say active. For the two closed plants that needs a source about the company, not the plant.

## How it was checked

One Claude reader looked at each of the 160 against OSHA's ten filing years and the web, and doubted eight sizes. A second tried to refute those eight, and confirmed four.
The author then opened the main sources for the first four rows. A few of the 2025 rows got no web search. Nobody from another model family has read this.

## Leads, not applied

- SITE-002389 (Biocoat, Horsham PA): Surmodics runs it since December 2025. The size stays.
- SITE-003661 (Gajeske, Houston TX): owned by Core & Main since October 2026. The size stays.
- SITE-006070 (Independent Furniture Supply, Tupelo MS): its parent was bought by SouthWorth Capital Management in January 2026. A 2022 inspection counted 290 people, so the size stays.
- New parents to check: SITE-006037 (Berry Global, now Amcor), SITE-006164 (Pactiv Malvern, now Novolex), SITE-006141 (Lexmark, now Xerox), SITE-010307 (Heritage Plastics, now Prysmian),
  SITE-004123 (FRIMO), SITE-011904 (Busada), SITE-002136 (Lesko), SITE-002557 (Lite Tech).

## Check

```sh
python3 -B tasks/live-size-corrections-2026-12-24/apply.py
```

It fails unless `data/` holds every correction.
