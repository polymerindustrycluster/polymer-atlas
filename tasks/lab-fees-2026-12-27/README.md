# Lab tests that customers can buy, where the page shows no price

Built by: Claude (Anthropic)

First user: a manufacturer or PIC staff member who filters the Lab Finder for tests that can be bought. Check use on 2027-01-27.

On December 27 the owner ruled that a commercial lab whose own page offers testing to customers counts as fee for service, even where the page shows no price (DECISIONS.md, SCHEMA 4.19, v1.24.11). This applies the rule to the test offers
in `data/lab_test_offerings.csv`. **153 offers at eight labs change from `not_stated` to `fee_for_service`.** Nothing else in the rows changes.

| Lab | Offers |
|---|---:|
| Chemsultants International (ORG-000274) | 67 |
| Smithers (ORG-000047) | 46 |
| ALTTRAN (ORG-000226) | 18 |
| ACE Laboratories (ORG-001480) | 14 |
| Corporate Consulting & Service Instruments (ORG-000288) | 4 |
| Plastic Technologies, Inc. (ORG-001054) | 2 |
| Q-Lab (ORG-000531) | 1 |
| Auto Technology Company (ORG-001740) | 1 |

The question to the owner put the change at 105 rows at eight labs. That was an undercount: this one is made from the table and covers every `not_stated` offer whose page passes.

[pages.csv](pages.csv) gives, for each page that these offers cite, the lab's sentence that offers testing and the saved copies. For ALTTRAN, one sentence on its testing page serves all three of its sources; the other two were checked as saved copies too.

**Held: Tymex Plastics (ORG-000617), 3 offers.** It processes plastic. Its page lists a lab and does not say that it tests other companies' samples. They stay `not_stated`.

## Limits

- The pages were saved between December 14 and 23, 2026. On December 27 the sentence was still on the live page of six labs. Smithers and ACE refuse automated reads, so they were not read again.
- "Fee for service" does not say what a test costs or that a lab will take a given sample.
- 40 `not_stated` equipment rows at four of these labs (`data/equipment.csv`) cite their own pages and are not part of this change.

## Check

```sh
python3 -B tasks/lab-fees-2026-12-27/check.py --base <commit before this change> --store <the Atlas store>
```

It applies the rule to the base commit, compares every byte of the table, finds each sentence on its saved copy, checks each copy's checksum, company and web address against the store's own list, refuses a copy outside the store, and refuses 17 planted errors.
