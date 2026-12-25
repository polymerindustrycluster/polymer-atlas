# What companies say they do, from their own websites

Built by: Claude (Anthropic)

Claim `atlas-company-websites-1224`. First user: a buyer or PIC staff member who searches the Atlas by process or material. Check use on 2027-01-24.

**This is a review packet. Nothing here is in `data/` yet.** OpenAI's model was sent the 2,993 facts that were ready, as SCHEMA section 4.13 asks. It confirmed 2,519; the page could not be read for 166.

Claude read the websites of 2,316 active companies on December 24, 2026. A second Claude reader then tried to prove each claim wrong. It dropped 427 and added 668. Every quote was matched by script to a saved
copy of the page.

| | Facts | Companies |
|---|---:|---:|
| All facts in `claims.csv` | 9,511 | 1,664 |
| Not in the Atlas for that company or its plants | 6,455 | 1,499 |
| Of those, ready to be read and landed | 2,993 | 781 |

The 2,993 are 979 processes, 828 materials, 870 markets and 316 certifications.

## OpenAI's reading, December 25, 2026

| | Confirmed | Not supported | Wrong | Cannot tell | Page not read |
|---|---:|---:|---:|---:|---:|
| Processes | 774 | 135 | 29 | 0 | 41 |
| Materials | 723 | 32 | 7 | 0 | 66 |
| Markets | 779 | 36 | 17 | 2 | 36 |
| Certifications | 243 | 41 | 9 | 0 | 23 |
| All | 2,519 | 244 | 62 | 2 | 166 |

`openai_reader` is `confirmed`, `not supported`, `wrong`, `cannot tell`, `page not read` or `not sent`, and `openai_reason` says what was missing. "Not supported" means the cited page does not show the fact, not that the fact is
false. Claude wrote the instructions the OpenAI reader followed, and it read our text copy of each page it opened, so words in pictures were missed. A test before the run planted 54 claims meant to be
false. The reader refused 53, and the other turned out to be true.

**Land only the confirmed rows.**

## Files

- [claims.csv](claims.csv): one fact per row, with the page and a word-for-word quote. `second_reader` says whether the second reader confirmed, corrected or added it. `scope` is `group` when the page
  speaks for a parent or a group of companies, and `plant_city` is filled only when the page ties the fact to a city.
- [wrong_records.csv](wrong_records.csv): 235 notes on 233 companies whose Atlas record looks wrong, such as a sale, a move, or another company's website. These are leads, not corrections.
- [site_problems.csv](site_problems.csv): 527 companies whose listed website could not be used, and why. Many refused automated readers, which says nothing about the company.

## The `replay` column

The merge gate fetches a cited page again and wants the same bytes. Each page was fetched twice, a few minutes apart, with the gate's own fetch and text code.

| `replay` | Facts | Meaning |
|---|---:|---|
| `ready` | 4,552 | Same bytes both times, and the gate's text reader finds the quote. The hash and offset are filled in. |
| `changes` | 3,452 | The page returns different bytes on each visit. Needs a web archive copy. |
| `quote_not_found` | 835 | Same bytes, but the gate's text reader does not find the quote. It may be in a menu, a PDF or an image. |
| `unread` | 541 | The page did not load for the gate's code. |
| `not_eligible` | 131 | The quote is under 20 characters or the page is not HTTPS. |

Same bytes a few minutes apart does not promise the same bytes next week. Fetch the page again when the rows are landed, and write a fresh hash and offset.

## How to review

1. Filter to `openai_reader` = `confirmed`. Start with `processes`.
2. Read the page, not only the quote. First ask whether it is the right company. Then ask whether the company does this work itself, or only sells, uses or describes it.
3. Do not put a `group` fact on a single company without a reason.
4. Record each verdict in a `BINDING_PROOF.csv`, and split the landing into pull requests of no more than 1,000 evidence rows.

## Limits

- OpenAI was sent only the 2,993 facts that were ready. Only Claude has read the other 6,518.
- Each company was capped at about 12 facts, so a missing fact does not mean the company lacks it.
- The weakest facts are markets, where a page's list of example uses can look like a market served.
- Phone numbers and email addresses are replaced in six quotes and in the notes, so those six quotes will not match the page.
