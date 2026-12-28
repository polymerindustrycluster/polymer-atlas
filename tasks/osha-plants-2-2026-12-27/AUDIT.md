# Audit record: new plants from OSHA's yearly injury filings, batch 2

Label: claude-code osha-plants-2-2026-12-27
Result: PASS
Sample: all 39 plants, each read against its filing and its company's own pages.
Reviewers: Claude (Anthropic), first and second readers of every listed plant, December 24 and 25, 2026; OpenAI (GPT), December 25, 2026.

OpenAI confirmed all 39. The second Claude reader had corrected 21 of the 39 readings in some way first.

On December 27 a script read the companies' pages again. A plant loads only when both quotes are still there, the page or an exact Census match bears out the filed address, and the page does not give another street, street type or direction instead.

What this does not show:

- Claude wrote OpenAI's instructions and saved the pages it read.
- The readers judged the company: it runs a factory here, and it makes mainly polymer products. No record says what a single factory makes beyond the code it filed.
- 24 of the 28 companies filed from other addresses that are unchecked or not settled. The company records say so.
- Some plants belong to a larger parent that the filing does not name. No parent is claimed.
- McDonald Plastic Molding's two filings name "NMC" as the plant. The company's About page says that Non-Metallic Components became McDonald Plastic Molding, so NMC is its own former name.
- Cadillac Products Packaging and Cadillac Products Automotive enter as two companies. They file under separate names and have separate websites. No link between them is claimed.

The first review of the pull request, by OpenAI and Google, refused a version with 44 plants. Five now wait: Bradenton (two filings for one year), Manawa (the page speaks of the plant and not of the whole company), and Batavia, Danville and Rouses Point (two addresses in one town).
