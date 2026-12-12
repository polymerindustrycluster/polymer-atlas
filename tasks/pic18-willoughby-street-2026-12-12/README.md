# Willoughby establishment address, 2026-12-12

Built by: Codex (OpenAI)

## Pass journal

At base `0a82dc66fd1ae1eea99974ec49870d38420a5702`, correct the street
of SITE-000281 from 4300 to **4366 Hamann Parkway**, Willoughby, OH
44094. The scope is the address reported for Cast Nylons 4366 in
CY2024. Keep the site at B and append the source, a dated explanation
and one physical address observation, EVD-483449. Recompute the two
dependent activity fields by the official procedure in SCHEMA §4.5.
The integrator backed up both data files and the queue before the pass.

### Why the earlier assignment fails

Before the November street fill (commit `d03caf2d`, #418)
the site name was already Cast Nylons 4366, with a discovery note for
4366 and a blank street. SITE-000463 already had 4300. The fill changed
only the street among the three sites of ORG-000264. EVD-399442 recorded
a product document's 4300 address on November 14. Its recorded wording
does not identify the 4366 establishment. This corrects the attribution
to SITE-000281 and preserves that observation in place.

The [earlier hold](../oh-street-address-2026-11-12-b05/holds.csv)
records a failed fetch. The [November 16 review](../pic18-street-leads-2026-11-16/README.md)
still needed an establishment-specific witness. The filing now supplies
one. Neither the note nor a product document settles the street.

### One reporting period, four distinct establishments

The [OSHA Form 300A summary](https://www.osha.gov/sites/default/files/ITA_300A_Summary_Data_2024_through_12-31-2025.zip)
lists four Cast Nylons Limited establishments submitted January 31,
2025. The [ITA dictionary](https://www.osha.gov/sites/default/files/summary_data_dictionary.pdf)
defines street_address as the establishment street and created_timestamp
as the submission time. The establishment name must be unique to that
establishment. This supports a physical address under §4.13. The title
Cast Nylons 4366 matches the site and an exact held operator trade name.
Each number in the reported titles matches its own street. The other
three filings are comparison records only.

| CY2024 title | Hamann street number | ITA record | Establishment ID | Data record |
|---|---:|---:|---:|---:|
| Cast Nylon 4300 | 4300 | 2597439 | 1284587 | 100604 |
| Cast Nylons 4429 | 4429 | 2597406 | 1284600 | 100617 |
| Cast Nylons 4366 | 4366 | 2597479 | 1284632 | 100644 |
| Cast Nylons 4413 | 4413 | 2597568 | 1284654 | 100664 |

Data records exclude the header. INPUTS.sha256 pins the November 22
snapshot, the download mapping, dictionary, historical screens and
the four default activity inputs. The check reads the mapping as data.

### What remains unresolved

- At 4300 the CY2023 filing by Cast Nylons LLC (2187984, establishment
  854047, record 84292, submitted January 31, 2024) supports the
  historical comparison with SITE-000463 and EVD-482115/116.
  The partial CY2025 file contains **two employers at 4300**. Cast Nylon
  4300 under Cast Nylons Limited (3088527, establishment 1284587, record
  211296) and MCAM Willoughby under Mitsubishi Chemical Advanced
  Materials, Inc. (3088690, establishment 1432932, record 271810) both
  filed February 18, 2026. Neither filing establishes succession,
  exclusivity, a sale, closure or today's operator. The partial file's
  lack of a 4366 filing establishes no absence.
- The pass 12 correction documented in SCHEMA §4.13 supersedes the
  earlier Mitsubishi attribution based on an unverified registry ID.
  The new comparison does not reinstate that ID or settle the campus
  question. SITE-000463 stays at 4300. SITE-000282, the tier U record
  named for 4429, keeps its blank street. No creation, merge or grouping.
- [Earlier size holds](../pic18-filing-bands-2026-12-11/holds.csv)
  concern the former street. Inspection 314808379 at 4300 is from 2010.
  Inspection 309199156 at 4366 in 2005 has a different name. The
  historical inspection extract for SITE-000281 gives 4300 HAMMON PKWY,
  including activity 347039398. It cannot attest 4366. No size, code,
  status, role, process, tier, verification date or operator changes.

### Activity and display

The existing tier A ITA match for SITE-000281 names establishment
1284632. Its street now agrees. The writer sets 2024-12-31 and
`osha_ita` for this previously blank pair. December 31 represents the
reporting year. It says nothing about work on that day or occupancy
today. The same extract's 4366 suggestion for SITE-000463 still fails
that site's street test. All other 7,195 pairs stay unchanged, including
the withdrawals at SITE-001416 and SITE-001725.

Separately, the saved Census display comparisons for 4366, 4300 and
4429 match the three held points. No geocoding request, coordinate
change or use of positions as evidence.

## Replay

Run from a clean checkout of the pass commit with its history and the
read-only store.

```sh
python3 -IB tasks/pic18-willoughby-street-2026-12-12/check.py --store "$ATLAS_STORE"
```

The check verifies the public handling rule and hashes, reads all ten
ITA releases and the inspection archive, counts national and Ohio rows,
and tests the numbered titles, companies, dates, IDs, unit and street.
It checks 7,196 derived pairs from the default inputs and the entire
change against base. Defect tests cover omitted filings, altered proofs,
a site swap, lost history and changes to other records. Reversing the
pass restores the former street and blank activity pair together.
