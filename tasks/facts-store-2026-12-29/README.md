# Processes, materials, markets and certificates: one row for each value and source

Built by: Claude Code (Anthropic).

Owner rulings 2026-12-29 (`DECISIONS.md`), full form in SCHEMA §4.26. Card: ATLAS-87.

- `scripts/facts_move.py` moved the facts, once. It took the four columns out of the company and plant tables, and their
  evidence and archive rows out of theirs, and wrote `data/facts/`. `value_basis.csv` went too: `facts.py fill` makes it.
  The merge check made the same move again from the base and compared every file under `data/` byte for byte. The script left the
  repo after the move (#804); it stands in the history at `f3638158`.
- `check.py OLD NEW` compares the tables from before the move with the filled ones, cell by cell and row by row. The order
  of values in a cell means nothing; a value that stands twice does. It lists the cells that had stray spaces.
  It prints the labels of `value_basis.csv`, which must come out the same: 37 of them keep a value off the site. With
  `--plant` it makes a withheld value visible, loses a row and changes a quote in copies, and must see each.

To repeat it: check out the commit before the move into one folder, run `python3 scripts/facts.py fill` in this one, then
`python3 tasks/facts-store-2026-12-29/check.py <that folder>/data data`.

The move adds no fact and drops none. A value that no source names is marked `unproven`; it was so before.
