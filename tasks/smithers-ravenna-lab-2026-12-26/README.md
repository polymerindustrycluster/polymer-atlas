# The Smithers tire and wheel test lab in Ravenna

Built by: Claude (Anthropic)

ATLAS-26. Claim `atlas-smithers-ravenna-lab-1226`. Smithers holds an accreditation for a lab at 1150 North Freedom Street, Ravenna, that the Atlas did not list. This adds it (SITE-020006),
with the tests its accreditation covers. First user: a PIC staff member asked who in Ohio can test a tire. Check use on 2027-01-26.

| Table | Rows |
|---|---|
| `sites` | 1: test lab, Ring 3, tier C, Portage County, process `testing_lab` |
| `evidence` | 3: existence and address from SAM.gov, scope from the A2LA certificate |
| `lab_accreditations` | 1: certificate 0363.03, scope dated 2026-05-21, valid to 2028-03-31, commercially available (C1) |
| `test_methods` and `accreditation_scope_methods` | 81 each: 13 tests, one row for each standard the certificate lists beside a test |
| `value_basis` | 1, generated |

The Lab Finder's search also learns the codes these rows bring in: CMVSS, ECE, NOM, SFI, ABNT NBR, Ford CETP and dotted numbers such as FMVSS 575.104. Before, 41 of the 81 entries could
not be found by the code they show. "NBR" alone still means nitrile rubber.

## Sources

- **A2LA certificate 0363.03.** The [certificate](https://customer.a2la.org/index.cfm?event=directory.getDocument&accreditationPID=0D142F31-2E26-45BD-903A-33D29121CF0E&documentPID=DEB68BB9-98EB-4846-B50C-47C511AA5F84)
  fetched on 2026-12-26 equals the copy stored on 2026-12-23, byte for byte. The [directory page](https://customer.a2la.org/index.cfm?event=directory.detail&labPID=5204F2E7-2DFF-472E-B0D7-E4790A1D7E40),
  read the same day, gives the code C1 and the same street. The owner ruled on 2026-12-26 that such a certificate may prove what a new lab does (SCHEMA §4.13, v1.24.9).
- **SAM.gov.** The registrant's legal name is Smithers MSE Inc. ORG-000047 already holds the trade name Smithers MSE. The row gives this street as the physical address. It was last updated
  on 2025-12-24 and marked active in the November 2026 extract; the registration was due to expire on 2026-12-22, and we have not seen whether Smithers renewed it.
- **County.** The [Census geocoder](https://geocoding.geo.census.gov/geocoder/) matched the street exactly and placed it in Portage County.

## Duplicate search (AGENTS.md §3)

Website `smithers.com` and the name lead to ORG-000047, which owned one site, in Akron. No site holds this street; the nearest, Parker Hannifin's SITE-001688, is at number 1300.
Smithers-Oasis and Smithers Medical Products are other companies. Site name search: no other "Smithers" site in Ravenna.

## Choices

- **Tier C.** A new site starts at U or C. Its sources could support more after a second look.
- **Standards.** The certificate prints numbers in groups ("CMVSS -109, -119"). Each gets its own row with its series name: `CMVSS 109`, `ECE Regulation 106`, printed as R106.
  "Annex 6" and "Temperature Resistance" are kept as restrictions. A standard listed under two tests is two methods.
- **Operating status is `unknown`.** An active status needs a dated witness that the lab is running. An accreditation in force and a SAM.gov row do not give one, and Smithers' website refuses
  automated reads. The Lab Finder still lists the lab; county totals of active sites do not count it.
- **No `parent` or `code` evidence row.** SCHEMA §4.13 asks for both on a new site. The binding gate has no route that passes either from these sources. The link to ORG-000047 rests on the
  registrant's name in the existence row, and the NAICS code is marked as our inference.
- **`material`** carries the limit the certificate puts on every test: "Vehicles and automotive components and systems".
- **NAICS 541380** is our inference, as it is for the Akron lab.

## Replay

`python3 -B check.py --base REF` reads the stored PDF and the SAM.gov row by checksum, rebuilds every row, compares all six files byte for byte at HEAD, and refuses 31 planted errors.
The county, the coordinates and the C1 code are constants in the script; we confirmed them on the pages above.
`REF` is the revision before this batch.

## Not checked

Smithers' own website, which refuses automated reads. The certificate and the directory page name people; no name, email or phone from them enters the repo.
