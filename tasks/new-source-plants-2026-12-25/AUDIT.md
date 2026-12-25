# Audit record: new plants from lists the Atlas had not used

Label: claude-code new-source-plants-2026-12-25
Result: PASS
Sample: all 119 plants and 57 of the 58 status rows, read twice: once by a Claude reader with the cited pages, and once by the OpenAI reader against the page text. Claude also tested 10 plants chosen at random.
Reviewers: OpenAI (GPT), December 25, 2026; Claude (Anthropic), December 24 and 25, 2026.

OpenAI confirmed 96 of the 119 plants: 59 the first time, 33 after a narrower claim or a better page, and 4 after a third question. After the owner ruled on December 25 that sources whose terms limit copying are leads only, it read three plants again without the state releases. It confirmed Reliance and Airbus and no longer confirmed PRET, which leaves 95. Claude held two of those, K&R and Reliance, so 93 are VERIFIED.

OpenAI confirmed 52 of the 57 status rows. The other five are STILL_UNCERTAIN, except a duplicate the Atlas had already retired. The 58th, Owens Corning in Toledo, was not sent because its only evidence is a list that is leads only.

What this does not show: Claude wrote the OpenAI reader's instructions, chose the pages, and asked again when a first answer was no. Rows outside `plants.csv` and `status.csv` were read by Claude only, and for some unknowns the second reading checked the record, not the web.
