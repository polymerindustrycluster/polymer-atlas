# Which US labs test polymers for outside customers

Built by: Claude (Anthropic)

Claim `atlas-testing-labs-1225`. First user: a manufacturer who needs a named test run, or a PIC staff member sending them to a lab. Check use on 2027-01-25.

**This is a review packet. Nothing here is in `data/` yet.** Each offer needs a reading by a second model family first.

On December 25, 2026, Claude read the websites of 111 labs that have no test offering in the Atlas. A second Claude reader then tried to prove each entry wrong. A script found 3,224 of the 3,268 quotes in the saved pages. Of the other 44, 27 come from images of price lists, and 17 pages were not kept, so read those first.

| | Count |
|---|---:|
| Labs read | 111 |
| Labs with at least one test offer | 102 (58 already have an Atlas organization) |
| Test offers | 3,125 |
| Offers that name a price, quote, order or sample form | 1,979 |
| Offers matched to an Atlas test method | 1,086 |
| Atlas test methods those labs cover | 189 |

The Atlas holds 239 offers from 16 hosts today.

**Start with 271 offers at 38 labs.** The lab and the method are both already in the Atlas, and the lab's page offers the test to customers. They need no new organization or method.

## Files

- [labs.csv](labs.csv): one row a lab, with its Atlas `org_id` when it has one. 46 labs have none.
- [offers.csv](offers.csv): one row a method and lab. `kind` is `offer` or `accreditation_scope`.
- [accreditations.csv](accreditations.csv): 49 records at 39 labs; 46 have a certificate number.

## Before loading

- **The 143 `accreditation_scope` rows are not offers.** SCHEMA section 4.25 says a scope never creates one.
- **Three accreditations have expired:** Aspen Research (February 2026), VTEC (April 2023) and the Auburn center (May 2024). Two more end on December 31, 2026 (Element, one of Exponent's) and one on January 1, 2027 (QAI).
- **Some certificates do not cover plastics tests:** EWI 3209.01 and both Tensile Testing certificates cover metals, GeoTesting Express 2965.01 covers soil and rock, and Jordi L26-491 covers extractables.
- **About 720 test codes are not in the Atlas.** Some are specifications or material classes, not tests, such as ASTM D6400 and D4101.
- **A network-wide page does not name a site.** The `where` column says so. Leave `site_id` blank on those.
- **Nine labs have no offer.** For some the site was blocked or down, which says nothing about the lab. Infinita sends work to partner labs.

## Weakest evidence

Eden Research (pages from 2013), PolyInsight (2014), Associated Polymer Labs (undated pages), GTI Energy (a 2019 flyer), Aspen Research (a 2017 list), AM Testing (its address conflicts with the Atlas), Calspan and TÜV Rheinland (few details), Endurica (names partners as the testers), and Standards Testing Laboratories (sold its indoor tire testing to Smithers).
