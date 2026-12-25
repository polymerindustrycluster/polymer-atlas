# Instruments moved out of "other", December 25, 2026

Claim: `atlas-equipment-classes-1225`. The owner chose "Add five types (Recommended)" on December 25, 2026. The types are in `docs/SCHEMA.md` §3.7, v1.24.7.

230 instruments at 79 hosts get a type. Only `equipment_class` changes. EQP-000252, which pull request 725 put under "other", was not read.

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

## Held: 43 rows

`held.csv` gives both answers for each. 38 are rows where the two differ, and 5 where both agreed and OpenAI was not sure. Common cases are small extruders whose page never states the screw type, and plain "tensile testers".

## Read this before using the notes

Some notes on moved rows still say that no type fits, for example "Dynamic light scattering; no class in section 3.7". That was true on the day they were written. This change was limited to
the type, so the notes stay. The site does not publish them.

## Replay

    python3 tasks/equipment-classes-2026-12-25/check.py --base <commit before the move>
