# Physical ZIPs from operator pages, 2026-12-11

Built by: Codex (OpenAI)

## Pass journal

At base `a81f67cff39f06d04f0a96458660ee6824228983` the fixed ten
sites all have a street and no ZIP. The first three in ID order were
CF Extrusion Technologies, Green Technologies of Ohio and QBM Products.
One passed the initial screen. Ten negative tests failed as intended
on each CF route. The remaining seven received the same address review.
The paired location reading subsequently resolved QBM. Comdess was
outside this pass.

| Site | Tier | ZIP | Site evidence | Indexed copy |
|---|---|---|---|---|
| SITE-000056 | A | 44221 | EVD-483296 retained | 2026-08-11 |
| SITE-000209 | C | 44012 | EVD-483435 | 2026-07-18 |
| SITE-001719 | B | 44010 | EVD-483436 | 2026-11-16 |
| SITE-001913 | C | 44446 | EVD-483437 | 2026-11-16 |

- [CF Extrusion Technologies](https://cfextrusion.com/site/contact/)
  prints the full street and Suite C under Shipping/Receiving. The
  separate PO box uses 44222. The existing November 26 site witness
  already quotes the full physical address including 44221. The replay
  uses that row, its original builder and reader, claim hash, proof and
  archive link. No duplicate. The archive and initial live read put
  the quote at 596. A later live form label grew by three characters.
  The live quote was at 599 on the pass. The check permits only letters
  and spaces in that form label, matches the complete text either side
  and shifts the live offset by the exact length difference. The
  archived address segment at 505–690 matches the live segment at
  508–693, with end offsets exclusive.
- [Quality Belt Maintenance](https://qbm.ca/contact-us/) labels the
  location QBM Ohio. The held trade name is QBM Products. EVD-340513
  gives Suite C at the same street in Avon Lake. The final 726
  characters match on both routes, despite earlier text differences.
  The street starts at 2064 live and 2066 archived. Other provinces,
  New York locations and filings for Unit D cannot supply this ZIP.
- [RTS Companies](https://www.rtscompaniesinc.com/) prints the
  Austinburg street under USA Office at offset 2814 on both routes.
  The prior site address EVD-152307 agrees. The office label makes
  no manufacturing claim. Two older filings with a misspelled city
  and a historical inspection at the street do not supply the value.
- [Faull and Son](https://faullandson.com/contact/) names the business
  immediately before the Niles street. The address begins at 246 on
  both routes. EVD-340531 agrees. No unit is printed or added.

The three new proofs quote only the contiguous street through ZIP.
Offsets exclude the preceding labels. The check reads each label in
context and requires the quote itself in body text after removing
headings. No household address, postal box, competing suite, alternate
operator, site capability or registry fragment supplies a ZIP. The
new witnesses leave address role unspecified. A label does not change
an address role, site type or activity.

## Holds and coverage

`HELD.csv` records six holds. In particular, the possible commercial
mailbox at SITE-001673 needs physical occupancy evidence. The Sun Art
address at SITE-001796 lacks reliable body replay. An unavailable
page supplies no evidence of absence. `CLAIMS_CHECKED.csv` covers all
ten sites and leaves the held evidence IDs empty.

Among 879 active tier A–C PIC-18 sites under 792 owners, the number
without ZIPs falls from 72 to 68. Among those with streets the count
falls from 17 to 13. Owners with no in-frame site ZIP fall from 61 to
57. These are site ZIPs only.

## Reproduction

Run from this pass commit with the base available and access to the
four HTTPS pages and four public Wayback captures.

```sh
python3 -I tasks/pic18-operator-zip-2026-12-11/check.py
```

The proof route follows SCHEMA §§4.13 and 4.22 and the December 3
declared user-agent ruling. The live pages are the sources. Wayback
reproduces each address. The independent Gemini reading and the new
observations date to December 11 in Ohio. UTC receipts cross into
December 12. `INPUTS.sha256` seals `CAPTURES.csv` and `READS.csv`.
The live digests identify the pass responses. Replay checks the
address context, main text and offsets plus the exact archived bytes.
A missing source fails. The indexed URLs omit the replay modifier.

The integrator backed up every edited file, required the unedited
base to fail comparison, then applied the four ZIPs, appended source
URLs and short notes by script. New IDs follow the retired EVD-483434.
Three new site evidence rows and three archive links are append-only.
The complete delta check rejects other changes under data. No street,
county, activity date, status, tier, owner, role or derived value changes.
