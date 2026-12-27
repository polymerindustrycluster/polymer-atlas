# Records the December 24 and 25 batches left out

Built by: Claude (Anthropic)

Claim `atlas-rule-catch-up-1225`. First user: the next agent reading the rules. Check use on 2027-01-25. No `data/` change.

An audit of PRs #690 to #715 found rules that Claude had not followed. This change adds the missing records:

- `DECISIONS.md`: the owner's answers of December 24 and 25 that existed only in chat, two calls Claude made before the owner answered (one still waits), a sentence that #704 deleted, and eight owner rulings of December 25
- `AGENTS.md`, `docs/AGENTS_HISTORY.md` and `docs/AGENT_QUICKSTART.md`: the new closure rule (ruling 6). The report text of `scripts/liveness_sweep.py` changes to match in #725.
- `tasks/QUEUE.md`: 30 claims closed because their pull requests have merged, and claims for the ones that had none.
- `docs/ACQUISITION.md`: experiment rows for #697 and #701. `docs/IDEAS_AND_RESOURCES.md`: the status of idea A-01.
- The notes of #706, #707 and #709: the counts that their merge titles get wrong. #709 also gains the retirement plan check; [form5500.csv](form5500.csv) lists the 96 filings, without the mailing addresses that the owner's ruling of November 22, 2026 keeps out.

Wrong values found by the same audit are fixed in [late-review-fixes-2026-12-25](https://github.com/polymerindustrycluster/polymer-atlas/tree/agent/claude-code/late-review-fixes-1225/tasks/late-review-fixes-2026-12-25).

## Answered: new equipment classes

The owner chose option (a), five new classes, at about 04:40 UTC on December 25, 2026. #725 records the ruling. The change is on branch `agent/claude-code/equipment-classes-1225`.

SCHEMA §3.7 has 38 instrument and process classes. When none fits, a row is `other_specified_in_notes`, and the rule asks for that to be flagged for a revision. 909 of the
3,209 equipment rows use it, 900 of them from #700 and #707. A person who filters the Lab Finder by class cannot find these instruments.

Largest groups, counted by a word search of names and notes, so they are close but not exact:

| Group | Rows | Hosts |
|---|---:|---:|
| Particle size, light scattering or zeta potential | 71 | 47 |
| X-ray photoelectron spectroscopy (XPS) | 52 | 44 |
| Contact angle or surface energy | 43 | 35 |
| UV-visible spectrometer | 43 | 34 |
| Coater or spin coater | 36 | 19 |
| Surface area, porosity or gas sorption | 34 | 22 |
| Mixer, mill or grinder | 29 | 21 |
| Oven, furnace or autoclave | 28 | 20 |
| CT or X-ray imaging | 25 | 22 |

About 430 rows fall in none of the groups searched. A few rows look like they belong in a class that exists already, and would be moved in the same pass.

- **(a) Recommended:** add five classes: `xps`, `contact_angle`, `particle_size_analyzer`, `uv_vis` and `surface_area_porosity`. Together they cover about 240 rows. Each is one kind of
  instrument that polymer companies ask for by name.
- (b) Add those five, and also `coater`, `ellipsometer`, `profilometer` and `x_ray_ct`, for about 90 more rows.
- (c) Leave the list as it is.

The choice needs a dated SCHEMA revision, then a data change that reads each row again.

## Review

OpenAI GPT-6.2 Sol and OpenAI Codex read this change in four rounds and refused each time. Changed since the last: the mailing addresses of 90 filings are gone, the plant table rests only on the six filings
that state a location, two filings by another company are set apart, the self-merge note is out of `AGENTS.md`, and the owner's rulings of December 26 are in. The owner asked for this work to be finished on
December 26, 2026; a fresh approval is needed before it merges.
