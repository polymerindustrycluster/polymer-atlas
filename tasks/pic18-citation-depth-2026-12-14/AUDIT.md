# Integrator census of the seventeen PIC-18 company values

Label: claude-code pic18-citation-depth-2026-12-14
Result: PASS
Sample: Census of all 17 evidence rows (EVD-483497 to EVD-483514 except the dropped EVD-483499), no sampling. Each quote was replayed against its pinned archive bytes and its live copy, once, in body text outside headings, at its pinned offset; the live extracted-text hash was checked; the scope cues (list heading, combined wording, company lead) ran on every row they cover. The binding gate's own proof checks ran on every row.
Reviewers: Claude Sonnet 5.5 (Anthropic) as integrator for the census. The controller thread supplied an OpenAI-family reading of every pair in READS.csv; that reading is an input, not a review. No Codex or Gemini review of this PR exists yet.

Round 1: the census read GBSA "Food & Beverage" as food_processing_foodservice. That was wrong: the words do not tell food processing or foodservice from food packaging. The pair is dropped and the checker refuses it.

This file records the census only. It is not a PR approval; reviews at the PR head are recorded on the PR.
