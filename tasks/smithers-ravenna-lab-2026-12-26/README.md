# The Smithers tire and wheel test lab in Ravenna

Built by: Claude (Anthropic)

ATLAS-26. Claim `atlas-smithers-ravenna-lab-1226`. Smithers runs a lab at 1150 North Freedom Street, Ravenna, that the Atlas did not hold. This adds it (SITE-020006),
with the tests its accreditation covers. First user: a PIC staff member asked who in Ohio can test a tire. Check use on 2027-01-26.

| Table | Rows |
|---|---|
| `sites` | 1: test lab, Ring 3, tier C, Portage County |
| `evidence` | 3: existence and address from SAM.gov, scope from the A2LA certificate |
| `lab_accreditations` | 1: certificate 0363.03, scope dated 2026-05-21, valid to 2028-03-31, commercially available (C1) |
| `test_methods` and `accreditation_scope_methods` | 81 each: 13 tests, one row for each standard the certificate lists beside a test |

## Sources

- **A2LA certificate 0363.03.** The [certificate](https://customer.a2la.org/index.cfm?event=directory.getDocument&accreditationPID=0D142F31-2E26-45BD-903A-33D29121CF0E&documentPID=DEB68BB9-98EB-4846-B50C-47C511AA5F84)
  fetched on 2026-12-26 equals the copy stored on 2026-12-23, byte for byte. The [directory page](https://customer.a2la.org/index.cfm?event=directory.detail&labPID=5204F2E7-2DFF-472E-B0D7-E4790A1D7E40),
  read the same day, gives the code C1 and the same street. The owner ruled on 2026-12-26 that such a certificate may prove what a new lab does (SCHEMA §4.13, v1.24.9).
- **SAM.gov.** Smithers MSE Inc., a trade name ORG-000047 already holds, gives this street as its physical address (updated 2025-12-24).
- **County.** The [Census geocoder](https://geocoding.geo.census.gov/geocoder/) matched the street exactly and placed it in Portage County.

## Duplicate search (AGENTS.md §3)

Website `smithers.com` and the name lead to ORG-000047, which owned one site, in Akron. No site holds this street; the nearest, Parker Hannifin's SITE-001688, is at number 1300.
Smithers-Oasis and Smithers Medical Products are other companies. Site name search: no other "Smithers" site in Ravenna.

## Choices

- **Tier C.** A new site starts at U or C. Its sources could support more after a second look.
- **Standards.** The certificate prints numbers in groups ("CMVSS -109, -119"). Each gets its own row with its series name: `CMVSS 109`, `ECE Regulation 106`. "Annex 6" and "Temperature
  Resistance" are kept as restrictions. A standard listed under two tests is two methods.
- **`processes` is blank.** The certificate states tests, not a manufacturing process.
- **NAICS 541380** is our inference, as it is for the Akron lab.

## Replay

`python3 -B check.py --base REF` reads the stored PDF and the SAM.gov row by checksum, rebuilds every row, compares all five files byte for byte at HEAD, and refuses 19 planted errors.
`REF` is the revision before this batch.

## Not checked

Smithers' own website, which refuses automated reads. The certificate and the directory page name people; no name, email or phone from them enters the repo.
