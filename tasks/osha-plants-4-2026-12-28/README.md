# New plants from OSHA's yearly injury filings, batch 4

Built by: Claude (Anthropic)

First user: PIC staff and partners who look up a company and should see all of its plants. Check use on 2027-01-28.

This batch adds **15 plants** of 14 companies that the Atlas already holds, with 89 evidence rows. The plants are in 11 states; one is in Ohio (Mantaline in Hiram). All start at tier C.

They waited because the name on the OSHA filing was not on the company's record. On December 28 the owner ruled "Yes, two AIs must agree" (SCHEMA 4.13, v1.24.16): such a plant may load when two AIs from other makers say, from the company's own website, that the filed name is this company. The company then gets the filed name as another name.

## The names

OpenAI and Google each read 37 pairs of a company and a filed name, with words from the company's own website. 11 of the 37 were wrong on purpose: 5 owners and 6 strangers. Neither called one of the 11 the same company.

The other 26 pairs are 25 names; Clayens has two plants. [FILED_NAMES.csv](FILED_NAMES.csv) holds both answers for each name. Both readers called 22 of the 25 the company's own.

- **11 companies gain one name each.** A name goes on a record only with a plant that loads.
- **Names stand as filed**, typing errors included: "Homeland Viny Products, Inc." and "Orafol America's". The evidence quotes them.
- **4 plants need no new name:** SpillTech in Mobile, Finzer Roller in Itasca and Searcy, and Brentwood in Hope. Their filed names already match.

## Why 30 still wait

[holds.csv](holds.csv) gives one line for each.

- **No reading (15).** The company has no website on its record, or the saved page is on another website: Atlas Roofing (2), Carpenter (2), Pexco (2), Airlite, Alwin, Carolina Poly, Century Plastics, Franklin, McNeely, Novares, Revolution and Techniplas.
- **The readers did not both say yes (3).** EasyPak: OpenAI read it as a separate company under a shared brand. Vantage Plastics: OpenAI could not tie "PRA Company" to it. Liquibox: Google could not settle "Liquibox-Sealed Air".
- **Another company name was filed at the street since 2024 (3).** Infra Pipes in Pryor and Jacksonville, and Amcor in Dalton.
- **The plant's name on the filing may be another company (2).** Fabexco in Bolivar and Redline Plastics in Hartwell.
- **OpenAI's review took them out (7).** Its web search found that Peabody closed its Corona plant in April 2026, and that ADDMAN bought Forecast 3D in Carlsbad after the filing. The two Clayens plants filed in 2023 under Parkway Products' employer number, so the company behind them is open. Greif's three plants make polymer products, but its 2025 annual report gives them about 30% of its sales, and the rule asks that the company makes mainly polymer products.

## What each record rests on

- **Evidence:** only the plant's own OSHA Form 300A filing for 2024 (4 plants) or 2025 (11). It proves that the plant exists, its address, its industry code, that people worked there that year, and its size.
- **What it makes:** the industry code as filed. No process, material or market is claimed.
- **Why it was chosen:** two Claude readers and OpenAI agreed on December 25, from the company's own website, that it runs a factory there and makes mainly polymer products. A script found both of their quotes on the saved pages of all 15, and the filed street for 13. For the other 2 an exact Census answer gives the address.
- **County:** from an exact Census geocoder answer only. 5 of the 15 have none.
- **Size:** 14 of the 15 carry a headcount band.
- **Last activity:** the filing's year. OSHA lists no inspection at these streets that is later than the filing's year, so `supplement_inspection.csv` is empty and `scripts/derive_last_activity.py` reads only `supplement_ita.csv`.
- **National footprint:** `scripts/derive_tier1.py` sets the `national_footprint` flag on two companies that now show active plants in three or more states: Brentwood Industries and Finzer Roller.

The searches for repeats are those of batches 1 to 3, run again on today's records. Any doubt is a hold.

## What changed in the shared scripts

- `scripts/osha_plants/build.py` reads `FILED_NAMES.csv`, where a batch has one, and adds a name to a company when its plant loads.
- `scripts/osha_plants/check.py` finds each reader's quote on the saved page again, and tests that a company gains only the names on its new plants' filings and that nothing else on any company changes, apart from the two columns that `scripts/derive_tier1.py` sets, which the rebuild compares byte for byte. It refuses a name that one reader doubts, that has one reading, three, or one by the builder's own family, an extra name, a missing one, a quote or page that is not the company's, and a phone number or email in a reading, by the rule that the add-records tool uses for quotes.
- `scripts/osha_plants/pages.py` no longer reads a saved page that another website sent, by the merge check's own rule for one website. No page that a loaded plant rests on was one.

## Replay

```
S=<the atlas store>
W=$S/raw/company-websites/2026-12-27-osha-plants
python3 -B tasks/osha-plants-4-2026-12-28/check.py --base <commit before this batch> --store $S/raw/osha/2026-11-22-archive-snapshot/raw/ita --pages $W-1 $W-1b $W-2 $W-3
```

The packet, the planted pairs and the full answers are in the store, in `provenance/osha-plants-4-2026-12-28/`.
