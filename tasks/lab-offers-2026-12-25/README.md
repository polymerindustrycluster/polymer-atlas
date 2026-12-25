# 98 tests that 17 labs will run for outside customers

Built by: Claude (Anthropic)

Claim `atlas-lab-offers-1225`. First user: a manufacturer who needs a named test run, or a PIC staff member sending them to a lab. Check
use on 2027-01-25.

## Result

- **98 offers**, LTO-000240 to LTO-000337, at 17 labs of 15 hosts, for 38 test methods. The Atlas held 239 offers from 16 hosts.
- All 98 are `fee_for_service`: the lab's page states a fee, a rate or a price by quote.
- **52 offers held** in [HELD.csv](HELD.csv), each with a verdict and the fact that would settle it.

They come from the 150 offers that the packet `testing-labs-2026-12-25` says to start with: the host and the method were already in the
Atlas, the page offers the test for a fee, and the second model family confirmed them.

## The rule each offer had to meet (SCHEMA section 4.25)

1. The page is on the host's own domain.
2. The page offers the test itself. Section 4.25 says an equipment list never creates an offer. So a price per sample, a staff-run or
   "service" rate, or a statement that staff test customers' samples counts. An hourly rate for people who run the instrument
   themselves does not.
3. The Atlas holds the method, and a printed standard number is the same number.

Rule 2 was not in the packet's reading. OpenAI's model read the 127 offers that pass rule 1 again with that question. It confirmed 100.

| Held | Offers | Why |
|---|---:|---|
| Instrument time only | 27 | The page does not say that staff run a customer's samples |
| Host has no website on record | 18 | Cincinnati, Toledo and Walsh: the page cannot be shown to be on the host's own domain |
| Page on another domain | 5 | The Nonwovens Institute at NC State has its own domain |
| Repeat or extra charge | 2 | Texas A&M: a second rheometer, and a detector charge on a GPC run |

## What the rows leave blank

- `site_id`, `program_id` and `equipment_id`. The hosts are mostly whole universities, so `restrictions` names the lab that runs the test.
- `request_url`. Each link needs its own check against the service page, and that has not been done.
- No row claims accreditation. None of the packet's 49 accreditation records is loaded here.

## Not in this change

The packet holds 2,243 offers the second family confirmed. 1,336 are at labs with no Atlas organization. 295 have both a host and a
method; 150 of those state a fee and are settled here. The other 145 state no fee and have not had the rule 2
reading. The borderline call is logged in `data/inclusion_log.csv`.

## Sources

`lab-equipment-pages` and `company-websites` in the source register. [sources.csv](sources.csv) lists the 23 saved pages with
the date read and checksum. The pages are in the delivery bundle for the shared store, at the paths in `INPUTS.sha256`. They are not in
the store yet, so the check's `--store` option needs the bundle until then.

## Limits

- The pages were read once, on December 24 and 25, 2026. Prices and services change.
- Claude wrote the instructions the OpenAI reader followed, and it read our saved copy of each page.

## Check

```sh
python3 -B tasks/lab-offers-2026-12-25/check.py --base <commit before this change> --store <folder that holds raw/>
```

It rebuilds the table from the base commit, compares every byte, finds each quote on its saved page and refuses 11 planted errors.
