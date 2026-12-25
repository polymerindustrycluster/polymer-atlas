# Audit record: new plants from OSHA's yearly injury filings, batch 1

Label: claude-code new-plants-1-2026-12-25
Result: PASS
Sample: all 26 plants, each read against its filings and its saved pages.
Reviewers: Claude (Anthropic), first and second readers of every listed plant, December 24 and 25, 2026; OpenAI (GPT), December 25, 2026.

OpenAI read 1,172 plants: 566 confirmed, 571 not supported, 35 wrong, 0 could not tell. Only confirmed plants load. The reading cost $7.17, or $0.61 per 100 plants.

OpenAI stopped two plants that TekniPlex had agreed to buy but did not yet show as its own. The author's reading of the loadable plants led to one change for all of them: the scope row now gives the industry code's official title, because OSHA's product phrase was wrong for several.

What this does not show: Claude wrote OpenAI's instructions and saved the pages it read. The first question asked whether the page says what this one factory makes. Seven of the first ten failed, because companies list their factories and their products on separate pages. The question was
changed to what the record rests on: the company runs a factory here, and makes mainly polymer products. No record says what a single factory makes.

OpenAI also reviewed the code and notes, twice. It found that the new plants had no activity date, that waiting web facts put a company's products on one plant, that the checker did not compare the industry code and size
with OSHA's rows, and several smaller faults. All are fixed, except that two plants with one house number and ZIP on different streets still count as one address: that holds a plant, and never loads a wrong one.
