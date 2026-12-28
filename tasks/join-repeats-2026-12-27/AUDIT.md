# Audit record: 18 joined company records

Label: claude-code join-repeats-2026-12-27
Result: PASS
Sample: all 18 pairs, each read against the plant's own OSHA filing.
Reviewers: Claude (Anthropic), builder, December 27, 2026; Google (Gemini Helium), all 18 pairs mixed with eight others, December 27, 2026; OpenAI (GPT), all 18 pairs and their OSHA rows, December 27, 2026.

Google called all 18 pairs one company. It accepted none of the six pairs that were wrong on purpose, and it took out one pair, Dart Container Corp. of Pennsylvania. It also accepted one pair that was wrong: VRC Engineered Solutions in Coeur d'Alene, which OpenAI took out because the plant's certificate names another legal company under the same trade name.

What this does not show:

- No state business registry was read. As at VRC, a filing can give a trade name that several legal companies share. A division could also exist as a legal company under the same name.
- Google saw the filing's company name and plant label for the pairs, and no plant label for the wrong pairs, so the wrong pairs were easier to tell.
- A company that stays may still have other repeats.
