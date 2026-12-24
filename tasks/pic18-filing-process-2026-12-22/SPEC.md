# Rules for the filing batch, written before any reader saw an item

Written by Claude Code (Anthropic), 2026-12-22. Owner approval the same evening: "Yes, about 7 plants", five from OSHA rows and
two from Ohio EPA permits, using only rules already approved.

## Which rule covers which source

- **OSHA Case Detail** (owner, 2026-12-22, item 2): a job title or machine name in a filing at the plant's address proves a
  process if it names the type. A general name (mixer, blender, paint booth) or a work area fills nothing. A machine name counts
  wherever the filer typed it, the location field included. No value ending in `_unspecified` comes from an OSHA row.
- **Ohio EPA permit** (owner, G1 of 2026-11-22; round 24 item 3 of 2026-11-23 for tier A and B plants): a unit description may
  fill the process of the permitted site when it names a process in the vocabulary. The November 23 permit pass filled
  `foam_production_unspecified` under this rule, so a foaming line may fill that term here.

## A value goes in only if all six hold

1. **Replay.** The held file has the row or the permit page, word for word.
2. **Type.** The words name the process the term stands for. The term adds nothing the words do not say.
3. **Plant.** The filing's operator and street pass the merge check at this plant and at no other Atlas plant. OSHA rows are
   chosen by establishment id and exact street.
4. **One plant.** The filing covers the plant at that street. I search every Atlas site at the street and the company's whole
   website for a second plant the same filing could cover. If the words could belong to that other plant, the value is dropped.
   Where the Atlas plant is itself a campus, the value speaks for the campus.
5. **Current.** The permit is final, unexpired and not replaced by a later one held in the store. The OSHA row is from 2023 or
   later, and the company's own pages do not say the plant has closed or moved.
6. **No earlier hold** in `tasks/` names the plant and the value.

A permit holder's name that the Atlas does not hold joins `trade_names` only under the filing name-variant rule (SCHEMA §4.13),
after a second family reads it.

## The read

Two readers, each blind to the other: OpenAI (Codex) and Google (Gemini Helium). Each item shows the filing's words, the filed
name and street, the Atlas plant and the term with its meaning. Ten wrong items are mixed in and not marked.

## Stop lines

- A value or a name needs ACCEPT from both readers.
- A reader that accepts 2 or more of the 10 wrong items counts for nothing, and the batch waits for the owner.
- After the read I may remove values. I may not add or restore one.
- The size of the batch is not a goal. Three sound plants are enough to open the pull request.
