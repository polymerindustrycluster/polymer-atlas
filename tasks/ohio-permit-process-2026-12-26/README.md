# Processes at Ohio plants from current Ohio EPA air permits

Seven active Ohio plants outside PIC-18 had no process on the plant or its owner. Their current air permits prove 11.

| Plant | Processes added | Permit | Expires |
|---|---|---|---|
| Dimex, Marietta (SITE-000857) | `extrusion_unspecified` | P0126331 | 2029-08-08 |
| FXI, Spencerville (SITE-000921) | `foam_production_unspecified`, `foam_fabrication` | P0133356 | 2028-01-17 |
| Plas-Tanks, Hamilton (SITE-001103) | `composites_filament_winding`, `composites_hand_layup` | P0131364 | 2027-10-06 |
| Roppe, Fostoria (SITE-001177) | `coating_applying` | P0138309 | 2035-09-18 |
| Shelter Works, Bucyrus (SITE-001200) | `composites_rtm_infusion` | P0138169 | 2028-05-31 |
| Style Crest, Fremont (SITE-001223) | `pulverizing_grinding_resin`, `coating_applying` | P0140044 | 2031-07-13 |
| SumiRiko, Bluffton (SITE-001224) | `rubber_mixing_compounding`, `coating_applying` | P0136078 | 2030-01-20 |

First user: a PIC staff member searching Ohio plants by process. Check use on 2027-01-26.

## How the plants were chosen

The frame is every active tier A to C Ohio site outside PIC-18 in rings 1, 2 or 4 with no process at the site or its owner, whose
name or FRS link and street match an air permit record in EPA's ICIS-Air file that is not permanently closed. That gives 26 plants. I read the newest permits
of all 26. The rules, written on 2026-12-24 before I read any permit, are those of `tasks/pic18-filing-process-2026-12-22/SPEC.md` for permits.

## The readings

Codex (OpenAI) and Gemini Helium (Google) each read every claim without seeing the other's answers. `READS.csv` holds both.

- Round 1, 30 items, 6 of them known to be wrong. Each reader refused all 6.
- Round 2, 8 items, 5 of them new known wrong ones. Each reader refused all 5.

Both readers accepted 17 values at 9 plants. Eleven at 7 plants go in, each accepted at every reading. `HELD.csv` lists the 13 that stay out. Six of those had a yes from both readers:

- **Roppe, rubber mixing, calendering and extrusion.** Codex refused them in round 1, because the packet showed the machine and not the material. I showed both
  readers more of the same permit in round 2, and both accepted. The rule this batch follows says a value refused at the read may not be restored, so they stay out.
- **Plas-Tanks, spray-up.** The permit says "spray, filament winding, and hand layup". It does not show that the spray lays down glass.
- **Lear, Hebron (SITE-001001), foam.** The permit names "Lear Corporation Hebron Plant", which the record does not hold, and the merge check refused the row.
- **OPC Polymers (SITE-001082), pigment dispersion.** The permit names Yenkin-Majestic Paint Corp.

I also read the four letters that Ohio EPA filed after these permits, for Plas-Tanks and Shelter Works. All four are renewal reminders that
name the same permits as current.

## The permit links

Ohio EPA moved its public document portal. `scripts/build_site.py` now links every permit on a plant page to the new address, with the same document
number. Rows in `data/` that print the old address are unchanged.

## Replay

`python3 -B check.py --store STORE` rebuilds the data files from the base, reads the 7 permits from the store by checksum, runs the merge check on all 11 rows, and
plants 25 errors that must each be refused. `values.csv` is the input.

## Not checked

The permits say what a plant may run, not that every unit ran this year. I did not read permits for plants whose street does not match EPA's file.
