# Instruments moved out of "other", December 25, 2026

Claim: `atlas-equipment-classes-1225`. The owner chose "Add five types (Recommended)" on December 25, 2026. The types are in `docs/SCHEMA.md` §3.7, v1.24.7.

230 instruments at 79 hosts get a type. `equipment_class` changes on all 230 and `notes` on 62 of them. EQP-000252, which pull request 725 put under "other", was not read.

| Type | Instruments | Hosts |
|---|---:|---:|
| `particle_size_analyzer` | 60 | 41 |
| `xps` | 52 | 44 |
| `uv_vis` | 40 | 33 |
| `contact_angle` | 39 | 34 |
| `surface_area_porosity` | 29 | 22 |
| Types that already existed | 10 | |

The ten: four to `universal_tester`, two each to `twin_screw_compounder` and `rheometer_rotational`, one each to `ftir` and `additive_manufacturing_polymer`. 680 instruments stay under "other".

## How each row was read

1. Claude read the name and notes of all 909 "other" rows and wrote down a type for 245 of them.
2. OpenAI's GPT-6.2 Sol then read all 909 with the §3.7 rules. It was not told Claude's answers, or that there were any.
3. A row moves when both chose the same type. For a type that already existed, OpenAI also had to say it was sure.

For the five new types the two readings agree on 220 rows. They differ on one, EQP-000392, a HunterLab color instrument that OpenAI put under `uv_vis` without being sure; §3.7 leaves color meters out. `readings.csv` holds all 909 pairs.

- **No second Claude reading.** One Claude session did the first reading and built this. OpenAI's is the only independent one.
- **Names and notes only.** No host page was opened again.
- **The text each model was given is not in this folder.** The check ties the readings to the names and notes on `main` at `dfc834ff`; it cannot show that the models saw exactly that text.

## Held: 43 rows

`held.csv` gives both answers for each. 38 are rows where the two differ, and 5 where both agreed and OpenAI was not sure. Common cases are small extruders whose page never states the screw type, and plain "tensile testers".

## Notes: 62 cut, 9 held

62 of the moved rows had a note saying that no type fits, for example "Dynamic light scattering; no class in section 3.7." SCHEMA v1.24.7 made that false. Those words are cut and every
other fact in the note stays. `notes.csv` holds each note before and after. All 62 rows moved to one of the five new types.

`notes_held.csv` lists nine notes that stay as they are:

- **Four** (EQP-002314, EQP-003314, EQP-003321, EQP-003327) say the host's page states no type that fits a class. That is a statement about the page, and their types are older than v1.24.7.
- **Five** at one host (EQP-002076, EQP-002086 to EQP-002089) open with "Other:". That is probably the old type, but it could be a heading on the page.

## Replay

    python3 tasks/equipment-classes-2026-12-25/check.py --base <commit before the move>

The base must hold pull request 725, which put EQP-000252 under "other". On a base without it the check stops. `--write` writes `data/equipment.csv`, and refuses if that file is not the base table.

The check also reads the table at `dfc834ff`, on `main` before pull request 725. Each of the 909 rows must still have the name and host it had there, and its note may only have been added to. A
note that is cut must match exactly, and only the phrase edits listed in `check.py` are allowed. Each reading needs a valid type from both readers and a yes or no. Each held row must show the name and host in
the base table. The run lists any read row whose note has had text added.
