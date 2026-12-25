# Company records their own websites contradict

Built by: Claude (Anthropic)

Claim `atlas-company-records-1225`. First user: a PIC staff member who opens a company record before a call and needs the right name, town, website and owner. Check use on 2027-01-25.

**This is a review packet. Nothing here is in `data/` yet.** OpenAI's model has now read each change and confirmed 130 of the 325.

While reading company websites on December 24, 2026, Claude found 288 Atlas companies whose record looked wrong. One Claude reader checked each against the web. A second then tried to prove each change wrong and refused 33.

| Result | Companies |
|---|---:|
| At least one change to make | 207 |
| Could not be settled | 46 |
| Record is right as it stands | 27 |
| Atlas website belongs to a different company | 8 |

## Files

- [changes.csv](changes.csv): 325 proposed changes to 210 companies, each with a page and a word-for-word quote.
- [companies.csv](companies.csv): the result for all 288, with notes. Read the note before making a change.

| Field | Changes | OpenAI confirmed | Not supported | Wrong | Page not read |
|---|---:|---:|---:|---:|---:|
| Website | 73 | 16 | 23 | 18 | 16 |
| Headquarters city | 72 | 42 | 19 | 5 | 6 |
| Owner | 67 | 21 | 33 | 6 | 7 |
| Headquarters state | 49 | 31 | 12 | 3 | 3 |
| Description | 30 | 8 | 16 | 1 | 5 |
| Trade names | 22 | 3 | 11 | 6 | 2 |
| Legal name | 11 | 8 | 3 | 0 | 0 |
| Status | 1 | 1 | 0 | 0 | 0 |

`openai_reader` is `confirmed`, `not supported`, `wrong`, `cannot tell`, `page not read` or `not sent`, and `openai_reason` says what was missing. "Not supported" means the cited page does not show the fact, not that the fact is
false. Claude wrote the instructions the OpenAI reader followed, and it read our text copy of each page it opened, so words in pictures were missed. A test before the run planted 54 claims meant to be
false. The reader refused 53, and the other turned out to be true.

## Before applying

- **The eight different-company records come first.** The website, and sometimes the description, belongs to someone else, so facts taken from that site may be wrong too.
- **Five pairs may be one company listed twice:** ORG-001604 and ORG-003105, ORG-001813 and ORG-000449, ORG-002405 and ORG-002404, ORG-003746 and ORG-003545, ORG-004621 and ORG-007026.
- **`proposed` is written for a person, not a script.** An owner may name a company and an Atlas ID together, or say that the link should be cleared.
- **Look at `timing`.** Some sales are announced and not yet done.
- 19 pages are not HTTPS, so the merge gate will want another source or an archive copy.
- Moving a headquarters does not close or move a plant.
