# Lab equipment released by the owner, December 25, 2026

Built by: Claude (Anthropic)

Claim `atlas-equipment-released-1225`. First user: a company looking for a lab that can test its material when no Ohio lab can. Check use on
2027-01-25.

## The owner ruling, 2026-12-25

**"Add the rows."** The [December 24 batch](../equipment-national-2026-12-24/README.md) held 42 instruments only because the lab's robots.txt tells automated
readers to stay out. The owner released them. Every other rule of that batch still applies.

## Result

**42 instruments**, EQP-003353 to EQP-003394, at three universities. The table goes from 3,209 to 3,251. None of the 42 stays held, so [HELD.csv](HELD.csv) is empty.

| Host | Added | Fee for service | Collaboration | Not stated |
|---|---:|---:|---:|---:|
| University of North Carolina at Chapel Hill | 26 | 10 | 3 | 13 |
| University of Massachusetts Amherst | 9 | 0 | 0 | 9 |
| Purdue University | 7 | 7 | 0 | 0 |

North Carolina had no instruments in the table before. Massachusetts now has 40, the limit for one host, and Purdue has 39.

## Changed from the held version

- "Fee for service" now rests on the lab's own price list for outside users. The Purdue rates took effect July 1, 2024. The North Carolina page has no date.
- One analyzer is TGA5500 here. The lab's instruments page prints TGA5000, and two other pages print TGA5500.
- The nanoindenter is filed as a hardness tester, as the table files the others.
- Several notes were cut back to what the pages say.

## Weakest evidence

- Purdue prints two outside rates at 500 MHz and does not say which one covers which of its three 500 MHz instruments. The notes say so.
- The Massachusetts pages are a booking system that lists names only. They do not say who may book.
- The North Carolina CHANL laboratory has a user fees page and the mass spectrometry laboratory has a rates page. Both answered with a bot check on December 24,
  so neither was read. The CHANL rows say "not stated". The mass spectrometry rows say "collaboration", from the lab's own words, and a fee may also apply.
- No page proves a machine is running today.

## Sources and captures

`lab-equipment-pages` in the source register, which now carries the ruling. [sources.csv](sources.csv) lists the 10 pages with checksums. All were saved on December 24, 2026;
nothing was fetched for this change. The pages are in the delivery bundle, not yet in the shared store.

No public archive copy is needed. SCHEMA 4.22 covers the evidence tables; an equipment row carries its own `source_ref` (SCHEMA 4.19).

## Check

```sh
python3 -B tasks/equipment-released-2026-12-25/check.py --base <commit before this change> --store <folder that holds raw/>
```

It replays the table, accounts for every released listing, finds each quote on its saved page and refuses planted errors.
