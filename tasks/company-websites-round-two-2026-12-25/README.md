# What 1,524 more companies say they do, and 327 websites the Atlas lacked

Built by: Claude (Anthropic)

First user: a buyer or PIC staff member who searches the Atlas by process or material. Check use on 2027-01-25.

**This is a review packet. Nothing here is in `data/` yet.** It is round two of `company-websites-2026-12-24` and uses the same columns, tests and evidence rule (SCHEMA section 4.13).

Claude read the websites of 1,782 more companies, and searched for a website for 800 companies that had none. A second Claude reader then tried to prove each entry wrong.

| | Facts | Companies |
|---|---:|---:|
| Not in the Atlas for that company or its plants | 7,450 | 1,520 |
| Of those, ready to be read and landed | 3,479 | 806 |

The 3,479 are 1,048 processes, 821 materials, 1,294 markets and 316 certifications. They would fill 1,097 fields that are empty now.

## OpenAI's reading, December 25, 2026

| | Confirmed | Not supported | Wrong | Page not read |
|---|---:|---:|---:|---:|
| Processes | 862 | 106 | 24 | 56 |
| Materials | 738 | 21 | 25 | 37 |
| Markets | 1,179 | 44 | 19 | 52 |
| Certifications | 228 | 40 | 30 | 18 |
| All facts | 3,007 | 211 | 98 | 163 |
| Websites found | 248 | 30 | 17 | 32 |

`openai_reader` is `confirmed`, `not supported`, `wrong`, `cannot tell`, `page not read` or `not sent`, and `openai_reason` says what was missing. "Not supported" means the cited page does not show the fact, not that the fact is
false. Claude wrote the instructions the OpenAI reader followed, and it read our text copy of each page it opened, so words in pictures were missed. A test before the run planted 54 claims meant to be
false. The reader refused 53, and the other turned out to be true.

**Land only the confirmed rows.**

## Files

- [claims.csv](claims.csv): 7,503 facts, one per row, with the page and a word-for-word quote. `scope` is `group` when the page speaks for a parent or a group of companies.
- [websites.csv](websites.csv): the 800 companies with no website on record. 327 found, 320 not found, 153 `ambiguous`. 60 rows carry an `outcome`, such as a sale, a new name or a closing.
- [wrong_records.csv](wrong_records.csv): 314 companies whose Atlas record looks wrong. These are leads, not corrections.
- [site_problems.csv](site_problems.csv): 385 companies whose website could not be used, and why.

## The `replay` column

The merge gate fetches a cited page again and wants the same bytes. Each page was fetched twice, a few minutes apart, with the gate's own code.

| `replay` | Facts | Meaning |
|---|---:|---|
| `ready` | 3,503 | Same bytes both times, and the gate's text reader finds the quote. |
| `changes` | 2,746 | The page returns different bytes on each visit. Needs a web archive copy. |
| `quote_not_found` | 722 | Same bytes, but the gate's text reader does not find the quote. |
| `unread` | 444 | The page did not load for the gate's code. |
| `not_eligible` | 88 | The quote is under 20 characters or the page is not HTTPS. |

Fetch the page again when the rows are landed, and write a fresh hash and offset.

## Limits

- OpenAI has read only the 3,479 facts that were ready and the 327 websites found. Only Claude has read the rest.
- Each company was capped at about 12 facts, so a missing fact does not mean the company lacks it.
- Markets are the weakest facts: a page's list of example uses can look like a market served.
- `ambiguous` websites were left blank on purpose. A namesake is worse than a gap.
- A site that refused automated readers was left alone. That says nothing about the company.
