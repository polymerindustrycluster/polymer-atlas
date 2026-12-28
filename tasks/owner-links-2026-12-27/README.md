# Eight companies linked to their public owner

Built by: Claude (Anthropic)

| Company | Owner | Its line on the owner's list | Year ended |
|---|---|---|---|
| Buckhorn, Inc. (ORG-000714) | Myers Industries | Buckhorn Inc., Ohio | 2025-12-31 |
| Elkhart Plastics LLC (ORG-003173) | Myers Industries | Elkhart Plastics LLC, Indiana | 2025-12-31 |
| Key Resin Company (ORG-000919) | RPM International | Key Resin Company, Ohio | 2026-05-31 |
| The Euclid Chemical Company (ORG-001807) | RPM International | The Euclid Chemical Company, Ohio | 2026-05-31 |
| Tremco CPG Inc. (ORG-001908) | RPM International | Tremco CPG Inc., Delaware | 2026-05-31 |
| Legend Brands Inc. (ORG-003655) | RPM International | Legend Brands, Inc., Delaware | 2026-05-31 |
| Thermo Fisher Scientific (Asheville) LLC (ORG-001732) | Thermo Fisher Scientific | the same name, Delaware | 2025-12-31 |
| Infiltrator Water Technologies, LLC (ORG-005065) | Advanced Drainage Systems | the same name, Delaware | 2026-03-31 |

First user: PIC staff who ask what a large company owns in Ohio. Check use on 2027-01-27.

## The proof

Each owner's Form 10-K carries a list of its subsidiaries, Exhibit 21. The company stands on one line of it, with no mark and no share (SCHEMA §4.13, v1.24.13). The evidence gate reads the list and the filing's
index page again at the SEC. `packet.csv` holds the quotes and checksums.

Google (Gemini Helium) read the nine lines blind on 2026-12-27, among seven others. It called all nine owned (`readings.csv` holds the eight that went in). Four of the others were chosen as traps. It refused three: Blue Polymers and Mylar Specialty Films, which are
shared, and Oxy Vinyls, which was sold. It called the fourth, Orenco Systems, owned by Advanced Drainage Systems. That is true, but the Atlas names Infiltrator as its owner, so the rule leaves it alone. Claude searched the web the same day
for a sale of each of the nine and found none. Both missed one, below.

## Left out: Technetics Group (ORG-002390)

Enpro lists Technetics Group LLC at 100 percent, but the Atlas record stands for the plant in Hatfield, PA. Enpro sold that business in 2021, and it is now Altamira Material Solutions. The note on SITE-002370 already said to settle the operator first. OpenAI's review found it. The builder now refuses a company when its own note or a site note questions the owner.

## Also added

The SEC numbers of Ametek (ORG-002556) and Armstrong World Industries (ORG-002440), read at data.sec.gov. An owner's number must be on record before its links count, so Life Sciences - Vandalia, Micro-Poise and 3form follow in the next batch.

## Replay

With Python 3.12 or later, `python3 -B check.py --base <the commit before this one> --lists DIR` reads the four lists by checksum and rebuilds `data/`. DIR is `provenance/owner-links-2026-12-27/` in the store.

## Not checked

The gate takes a list up to 550 days after the year it covers, so a later sale may not show. A list does not always mark a joint venture. It does not say which subsidiary holds which, so the link goes to the owner that
filed it. No state business
registry was read.
