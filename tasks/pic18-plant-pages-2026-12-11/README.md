# Middlefield processes and Mentor market, 2026-12-11

Built by: Codex (OpenAI)

## Pass journal

At base `78a80c3c5cec08a986e56de648e2e035411a5e20`, both target fields
are empty. The scope is three values on two active Ohio sites. Add a
short source note to each site. Append three site witnesses and their
archive links, then regenerate the three stated basis rows. The ID
check includes archived and retired IDs. Private pre-pass backups
cover all four original data files and the queue.

- SITE-000661, Universal Plastics in Middlefield, tier C. The
  [operator's locations page](https://www.universalplastics.com/locations/)
  lists injection molding and structural foam under Middlefield.
  The name and address at 15285 South State Ave, Middlefield, OH
  44062 match the record and its EVD-395020 address evidence. The
  46-character list at offset 879 supplies EVD-483404 and EVD-483405,
  one per process. The address and process list replay separately.
  The intervening contact details stay out. The next block assigns
  blow molding to Latrobe in Pennsylvania. An earlier block assigns
  aerospace work to Holyoke. Neither transfers to Ohio. No gas-assist
  value was proposed for the read.
- SITE-003465, Henkel in Mentor, tier A. The
  [operator's plant profile](https://www.henkel-northamerica.com/spotlight/2025-31-01-a-view-from-henkel-north-america-mentor-2025046)
  identifies Henkel's Mentor, Ohio facility. Only one active site of
  this operator in the Atlas matches that city and state. The sentence
  at offset 4113 ties its products to construction and design materials.
  EVD-483406 supports the construction market only. The article does
  not establish adhesive, sealant or coating formulation. The street
  stays as recorded. This page supplies no street claim.

These are the two operators' live statements read on December 11.
The proof replays the identical wording on the August 13 and November
16 Wayback copies respectively. The original Middlefield archive URL
uses HTTP inside the HTTPS Wayback URL. The cited live page uses HTTPS.
SCHEMA §§4.13 and 4.22 govern the proofs and archive links. The reader
decision applies to each value at its own plant. No website, status,
tier, parent, address or activity date changes.

## Evidence and checks

`READS.csv` records two verified readings per value. The blind reading
also rejected the two other locations' claims, two extrusion claims
based on an invitation and two formulation inferences. `CAPTURES.csv`
pins the original live and archive response digests, UTC reading
times, main-text digest and zero-based Unicode offsets. `INPUTS.sha256`
pins these two tables. No page body travels in this packet.

`BINDING_PROOF.csv` uses the Google reader and the exact Wayback
`id_` responses. Each proof has its own record and claim digest.
`CLAIMS_CHECKED.csv` names the first witness per corrected field.
`BASIS.csv` tracks the individual witnesses. Both plant statements
were in the page body outside headings. Contact details are neither
part of the quotes nor a way to join passages.

Run at this pass from the repository root.

```sh
python3 -I tasks/pic18-plant-pages-2026-12-11/check.py
```

The checker fetches the two exact archive URLs through the binding
gate, replays each proof and compares all four data files against
the expected changes. Add `--live` to compare today's main text and
plant context with the originals too. On December 11, repeated live
requests returned different HTML bytes on both domains. The entire
extracted main text matched on each route and the archived response
bytes matched exactly. The original live digests identify the first
responses. The replay depends on the public archives remaining
accessible. Missing, blocked or altered captures fail the check.

## Coverage

Count 879 active tier A–C sites in PIC-18 and their 792 distinct
operators. An operator has coverage if its own row or any in-frame
site supplies the value type. Both operators already had the relevant
values. The gain is specific to the two plant records.

| Missing field | Sites before | Sites after | Owners before and after |
| --- | ---: | ---: | ---: |
| Processes as stored | 502 | 501 | 324 |
| Processes excluding withheld values | 505 | 504 | 328 |
| Markets as stored | 698 | 697 | 295 |
| Markets excluding withheld values | 699 | 698 | 296 |
