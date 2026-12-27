# Audit record: new plants from OSHA's yearly injury filings, batch 1

Label: claude-code osha-plants-1-2026-12-27
Result: PASS
Sample: all 128 plants, each read against its filing and its company's own pages.
Reviewers: Claude (Anthropic), first and second readers of every listed plant, December 24 and 25, 2026; OpenAI (GPT), December 25, 2026.

OpenAI read 1,172 plants: 566 confirmed, 571 not supported, 35 wrong. Only confirmed plants load.

On December 27 a script read the companies' pages again. A plant loads only when both quotes are still there and the page or an exact Census match bears out the filed address, and the page does not give another street, street type or direction instead.

A first version of this batch had 139 plants. OpenAI and Google both refused it: some filed ZIPs and streets did not match the company's page, some headcounts did not fit the hours, and three filings belonged to plants already held or to another company. Those checks are now rules, and they apply to every plant on the list. OpenAI refused the second version for one more address ("Dr" filed, "Ave" on the page) and for gaps in the check; both are fixed the same way.

What this does not show:

- Claude wrote OpenAI's instructions and saved the pages it read.
- The readers judged the company: it runs a factory here, and it makes mainly polymer products. No record says what a single factory makes beyond the code it filed.
- Some plants belong to a larger parent that the filing does not name. No parent is claimed.
- Habasit America in Fresno is the thinnest case: its page calls it a service center and lists "Fabric & Plastic Modular Belts" as its production capability.
