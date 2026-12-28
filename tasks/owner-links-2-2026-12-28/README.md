# Five more companies linked to their owner

Built by: Claude (Anthropic)

| Company | Owner | Proof |
|---|---|---|
| Life Sciences - Vandalia, LLC (ORG-001575) | Ametek | the owner's SEC list, 100%, year ended 2025-12-31 |
| Micro-Poise Measurement Systems, LLC (ORG-003576) | Ametek | the same list, 100% |
| Dyna-Tech Adhesives, Inc. (ORG-003516) | Rex-Hide Industries | its own page, archived 2026-04-21: "A subsidiary of Rex-Hide Industries" |
| Chem-Tainer Industries Inc. (ORG-003635) | Tank Holding | its own page, archived 2026-03-14: "acquired in late 2019 by Tank Holding Corp." |
| Poly-West, Inc. (ORG-004840) | Poly-America | its own page, archived 2025-07-12: "A subsidiary of Poly-America" |

First user: PIC staff who ask what a large company owns. Check use on 2027-01-28.

## The proof

The two SEC lines follow the rule of the first batch (SCHEMA §4.13, v1.24.13). Ametek's list gives every company its own share. These two say 100%; 36 other lines say less. The gate judges the line and the page's prose, not the shares of other
companies. SCHEMA's words can be read more strictly, and ATLAS-85 holds the task to clear them up. The other three rest on the company's own website, a proof the evidence gate already takes. Each record already named this owner, without a link.

Google (Gemini Helium) read ten items blind on 2026-12-28, with each company's plants beside them; `readings.csv` holds its answers word for word. Four were put in as wrong or unproven. It refused two: Orenco, whose page only announces a deal, and
Permatex, where the owner's record is another ITW unit. It accepted Technetics, whose plant was sold in 2021, and Eclectic Products, whose parent was sold in 2026. It also accepted 3form, which the review then took out (below).

So Google's word does not rule out a sale. Claude searched the web for a later sale of each company on 2026-12-27 and found none, and kept no log of the searches. OpenAI's review looked again, in the owners' filings and pages, and found none. The builder
also refuses a link when a note on the company, the owner or a plant of either uses one of five phrases. That catches known doubts, not every sale.

Micro-Poise's record carries an old note that calls the held Ametek a former plant's record. That was put right on 2026-11-05: the head office is Berwyn, and the sold plant moved to its buyer.

## Left out

- 3form (ORG-004817): Armstrong World Industries' list names it, but the Atlas record of that owner (ORG-002440) holds one plant, in Lancaster, which AHF Products runs. That record needs repair first (ATLAS-84).
- Eclectic Products (ORG-003909): its page names Willamette Valley Company, which Arclin bought in February 2026. Whether Eclectic came along is not settled.
- Resinall (ORG-003168): its page names Ergon Chemicals, LLC, as the buyer. The Atlas holds only that company's parent, Ergon, Inc., and `parent_org_id` names the direct owner.
- Orenco (ORG-003339): its page announces a signed agreement, not a closed one.
- Permatex (ORG-000138): the Atlas holds no record for Illinois Tool Works itself.

## Replay

With Python 3.12 or later, `python3 -B tasks/owner-links-2-2026-12-28/check.py --base <the commit on main that this change starts from> --pages DIR` reads the four saved pages and the reader's packet and answers by checksum and rebuilds `data/`. DIR is `provenance/owner-links-2-2026-12-28/` in the store.

## Not checked

A page says who the owner was when someone wrote it, which can be well before the day it was archived: Ametek's list is for December 31, 2025, and Chem-Tainer's page tells of a purchase in 2019. Dyna-Tech's live page refused the reader. No state business registry was read. An SEC list does not say which subsidiary holds which, so that link goes to the owner that filed it.
