# Smithers lab services and a Standards Testing correction

Built by: Claude (Anthropic)

ATLAS-41. Claim `atlas-smithers-offers-1223`. Owner answer 2026-12-23: "Build it, keep it on this Mac". First user: PIC staff who look
up who runs a test. Check use on 2027-01-20.

## Acceptance, written before the data changed

1. An offer enters only if Smithers' own page lists the service and the Atlas already holds that exact method.
2. The site stays blank: no page says which lab runs which test. No request link, price or accreditation follows.
3. Standards Testing keeps its status, processes, tier and address. Only its description, source and notes change.
4. Every other data byte stays the same.

## Result

- **46 offers**, LTO-000194 to LTO-000239, hosted by Smithers (ORG-000047): 39 standards from its ASTM list and 7 named techniques.
- **44 listings held** in `HELD.csv`: 25 medical-device or management-system standards, 18 codes the Atlas has no method for, and one
  listing that pairs ISO 48, a hardness standard, with a tensile method.
- **Standards Testing Laboratories** (ORG-001749, SITE-001825). Its [home page](https://www.stllabs.com/) says: "October 2, 2023
  Smithers acquires (STL) Indoor Tire and Wheel Testing business." [Tyrepress](https://www.tyrepress.com/2023/10/smithers-acquires-stl-indoor-testing-capabilities/)
  says STL "will continue to own and operate its Fabricated Machine Division and Texas operations." The old description still called
  it the largest independent tire testing lab. Smithers tests at the same address, and one address is one site (SCHEMA §5.3), so
  there is no second Massillon site.

## Held for the owner: Smithers' Ravenna lab

The Atlas has no record of the Smithers lab at 1150 North Freedom Street, Ravenna, OH 44266. Two public sources name it: A2LA
certificate 0363.03 (tire and wheel tests, scope dated 2026-05-21, valid to 2028-03-31), and SAM.gov, where Smithers MSE Inc. gives
that street as its physical address (updated 2025-12-24). The duplicate search finds no site at that street.

It cannot enter under today's rules. A new site needs evidence rows, and the binding gate takes none of these: it has no SAM.gov
route, it cannot replay a web page for a record made in the same change, and the only OSHA filing there is from 2002. Adding a
SAM.gov route is an owner ruling. The certificate and its 13 tests wait for the site.

## Open

- **Standards Testing's scope.** The record says it sold its indoor testing business, yet it keeps `testing_lab`, ring 3, NAICS 541380
  and `hq_only`. Its About page still claims a testing facility. The owner should settle all four together.
- **Merge order.** The street batch (`tasks/rest-ohio-street-fill-2026-12-23`) goes first. Then rebase this one, and rerun `--apply` on
  the new base: both change `data/sites_OH.csv` and the end of `tasks/QUEUE.md`.
- The 18 standards without a method need a sourced name first.
- No second model family has read this batch.
- Six pages were saved from a browser and two over plain HTTPS. All eight are in the shared
  store at `raw/lab-finder/2026-12-23-smithers/`, with checksums. The browser pages hold one browser-extension message.

## Check

```sh
python3 -B tasks/smithers-offers-2026-12-23/check.py --base <commit before this change> --store "$ATLAS_STORE"
python3 -B scripts/validate.py
python3 -B scripts/check_row_loss.py --base origin/main
(cd scripts && python3 -B -m unittest test_lab_finder test_build_site)
```

`check.py` rebuilds the three data files from the saved pages and compares every byte. It refuses four altered pages.
