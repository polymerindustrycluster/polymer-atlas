# Lab equipment released by the owner, December 25, 2026

Built by: Claude (Anthropic)

Claim `atlas-equipment-released-1225`. First user: a company looking for a lab that can test its material when no Ohio lab can. Check use on
2027-01-25.

## The owner ruling, 2026-12-25

**"Add the rows."** The [December 24 batch](../equipment-national-2026-12-24/README.md) held 42 instruments only because the lab's robots.txt tells automated
readers to stay out. The owner released them. Every other rule of that batch still applies.

## Result

**28 instruments**, EQP-003353 to EQP-003380, at three universities. The table goes from 3,209 to 3,237. **14 stay held** ([HELD.csv](HELD.csv)).

| Host | Added | Fee for service | Not stated | Held |
|---|---:|---:|---:|---:|
| University of North Carolina at Chapel Hill | 12 | 0 | 12 | 14 |
| University of Massachusetts Amherst | 9 | 0 | 9 | 0 |
| Purdue University | 7 | 4 | 3 | 0 |

North Carolina had no instruments in the table before. Massachusetts now has 40, the limit for one host, and Purdue has 39.

The 14 are at two other North Carolina laboratories, the Soft Matter Characterization Core (11) and the Mass Spectrometry Core (3). Their pages refused the reader on December 27 (HTTP 403).
It did not ask again. The copies read on December 24 are in the delivery bundle; once they reach the shared store, these rows can follow.

## Changed from the held version

- "Fee for service" now rests on the lab's own price list for outside users. The Purdue rates took effect July 1, 2024.
- The XPS system carries the class `xps`, which SCHEMA 3.7 added on December 25.
- Several notes were cut back to what the pages say.

## Weakest evidence

- Purdue prints two outside rates at 500 MHz, automated and cryoprobe, and does not say whether they cover its three 500 MHz instruments. Those three are "not stated", and the notes say why.
- The Massachusetts pages are a booking system that lists names only. They do not say who may book.
- The North Carolina CHANL laboratory has a user fees page. It answered with a bot check on December 24, so it was not read, and the rows say "not stated".
- No page proves a machine is running today.

## Sources and captures

`lab-equipment-pages` in the source register, which now carries the ruling. [sources.csv](sources.csv) lists the 6 pages with checksums. All were read on December 27, 2026, once
each, and are in the shared store. The first copies, read December 24, never reached the store.

No public archive copy is needed. SCHEMA 4.22 covers the evidence tables; an equipment row carries its own `source_ref` (SCHEMA 4.19).

## Check

```sh
python3 -B tasks/equipment-released-2026-12-25/check.py --base <commit before this change> --store <folder that holds raw/>
```

It replays the table, accounts for every released listing, finds each quote on its saved page and refuses planted errors.
