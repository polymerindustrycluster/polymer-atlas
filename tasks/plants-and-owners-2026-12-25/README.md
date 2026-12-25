# Plants the Atlas lacks, and who owns the companies

Built by: Claude (Anthropic)

First user: PIC staff who look for a company's plants or its owner. Check use on 2027-01-25.

**This is a review packet. Nothing here is in `data/` yet.** The facts come from the companies' own websites, read on December 24 and 25, 2026. A second Claude reader tried to prove each one wrong.

## Files

- [plants.csv](plants.csv): 890 plants at 368 companies that a company lists and the Atlas does not hold for it.
- [owners_and_years.csv](owners_and_years.csv): 2,274 facts: 1,447 founding years, 457 owners and 370 ownership types. The Atlas field is empty for 2,061 of them. The other 213 differ from what it holds.

A script found all 3,164 quotes in the saved copy of the cited page.

## OpenAI's reading, December 25, 2026

| | Confirmed | Not supported | Wrong | Cannot tell | Page not read |
|---|---:|---:|---:|---:|---:|
| Plants, polymer work stated | 175 | 68 | 16 | 0 | 16 |
| Plants, polymer work not stated | 344 | 177 | 27 | 1 | 66 |
| Founding years | 1,273 | 31 | 20 | 3 | 120 |
| Owners | 219 | 188 | 18 | 0 | 32 |
| Ownership types | 322 | 10 | 5 | 2 | 31 |

`openai_reader` is `confirmed`, `not supported`, `wrong`, `cannot tell`, `page not read` or `not sent`, and `openai_reason` says what was missing. "Not supported" means the cited page does not show the fact, not that the fact is
false. Claude wrote the instructions the OpenAI reader followed, and it read our copy of each page as text, so words in pictures were missed. A test before the run planted 54 false claims and the reader caught 53; the
54th turned out to be true.

## Read this before landing a plant

- **Start with 139 plants:** OpenAI confirmed the plant and that it does polymer work, the page gives a street, and no held plant looks like a repeat.
- `openai_polymer` is OpenAI's answer on whether the page shows this plant works with polymers: 202 of the 519 confirmed plants say yes, 299 no, and 18 have no answer. A "no" often means the page does not say.
- `polymer_work` is `not stated for this plant` on 615 rows. The page lists the plant but does not say what it makes. Those plants need that answer first, because the Atlas holds polymer sites only. For 89 of them OpenAI found it on the page.
- `why_near` marks 122 rows that may repeat a plant already held: the same street number (7), the same company in the same city (52), or the same street name (63). `nearest_atlas_site` names it.
- 119 rows have a city but no street.
- `confidence` is `not graded` for the 481 plants that came from the second website round.
- `also_listed_by` names a second company that lists the same address.

## Read this before landing an owner

- `ultimate_parent_name` holds the owner the page names. It can be the direct owner rather than the top one.
- `ownership_type` uses the words the page uses. "Family owned" was never inferred from a family name.
- A founding year can belong to a predecessor. The quote shows which.

## Limits

- A website can list a plant after it was sold or closed.
