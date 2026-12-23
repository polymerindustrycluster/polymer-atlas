# Audit record: process values from company websites (#690), with the one-value repair (#692)

Label: claude-code pic18-plant-process-2026-12-22
Result: PASS
Sample: All 18 original values, four planted wrong claims, all 17 retained values and all three remaining plants.
Reviewers: Codex GPT-6 (OpenAI), reviewing Claude Code (Anthropic), December 22, 2026.

The first blind audit failed one real value and refused all four planted wrong claims. ValenSil’s website describes a second production plant in Avon Lake, so its coating formulation statement could not be assigned uniquely to SITE-001570 in Avon. The separate mechanical replay passed against both saved and public sources.

Repair 84ce463d4394b39a94fbef66b83b2e0a47165f41 removes that plant value and its three supporting rows. The company value remains. Independent comparison of all 230 data files confirmed exactly those changes.

The repaired batch retains five values on three plants and twelve on nine companies. All seventeen quotes matched live pages. Searches of the remaining companies’ websites found no second operating plant for the claimed work. Addipel explicitly described its relocation from Avon Lake to Elyria.

The repair checker refused seven built-in errors and an independently altered evidence citation. Row-loss and validation checks passed.

Physical exclusivity was not established. ABC’s unavailable News page had no successful recent archive. One unrelated Barentz demo was unavailable. The earlier store replay was not repeated. Validator exclusions covered 825 historical quotes and 986 URL checks outside this batch.

This PASS applies to #690 with the repair applied.
