# Audit record: new plants from OSHA's yearly injury filings, batch 3

Label: claude-code osha-plants-3-2026-12-27
Result: PASS
Sample: all 16 plants, each read against its filing and its company's own pages.
Reviewers: Claude (Anthropic), first and second readers of every listed plant, December 24 and 25, 2026; OpenAI (GPT), December 25, 2026; Google (Gemini Helium), the filed names, December 27, 2026.

OpenAI confirmed all 16 plants. The second Claude reader had corrected 7 of the 16 readings in some way first. Google read the filed company name of all 16 as the company's own, and none of 19 planted wrong names. The reviews found that Google's answer proves nothing where a first reader had copied a filed name into the company's name, and that one page kept its sentence about making plastic in a hidden comment. A script now looks for each name on the company's own pages and skips hidden comments. Five plants left the batch.

What this does not show:

- Claude wrote the readers' instructions and chose the page words that Google saw.
- A filed name can belong to a sister company that the page does not mention. The reader was told to answer "not settled" in that case.
- The readers judged the company: it runs a factory here, and it makes mainly polymer products. No record says what a single factory makes beyond the code it filed.
- 3 of the 16 companies filed from other addresses that are unchecked or not settled. The company records say so.
- Some plants belong to a larger parent that the filing does not name. No parent is claimed.
