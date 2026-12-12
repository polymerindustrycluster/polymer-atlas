# Historical PPP bands in PIC-18, 2026-12-12

Six blank fields on four Ohio operators now have a dated band under
[§1 R13 source 4 and §4.13](../../docs/SCHEMA.md). Four are Ohio
organization bands (one A, three B), two are site bands (one B, one C).
Six new government filing witnesses support B. Every tier stays as held.

The date is the **loan approval date**. The employment reference period
is unspecified. These ranges cannot establish current staffing, activity
or hiring. Each changed record has a dated BAND-SOURCE note pointing to
its witness. The filed value appears only in the required evidence format.

## Source and procedure

[SBA PPP FOIA](https://data.sba.gov/dataset/ppp-foia), U.S. Government
Works, release 2024-09-30. Read 2026-12-12. The
[original manifest](../ppp-size-bands-2026-11-16/source_manifest.json)
pins the two complete Ohio-bearing files by URL, length and SHA-256.
The November extracts in [INPUTS.sha256](INPUTS.sha256) serve only to
check which loans the earlier screen retained. None of these four
selected loans occurs among those 1,953 LoanNumbers.

| SBA part | Loan rows | Ohio | Outside privacy rule in Ohio | In previous extracts |
|---|---:|---:|---:|---:|
| public_150k_plus_240930.csv | 968,524 | 32,645 | 2,674 | 951 |
| public_up_to_150k_9_240930.csv | 900,000 | 319,339 | 168,497 | 1,002 |

The check streams both originals, reconciles all retained columns
against the earlier extracts and applies the final Atlas name key directly.
It finds 18 matching loans outside those extracts across 13 owners.
The review covers the eight owners with 12 blank fields. An exact
screen match alone does not settle identity. We require a named
corporate borrower in the five permitted business categories, one
active site in PIC-18, only Ohio sites, one owner match, a public
business premise and matching street, units, city, state and ZIP5.
Use the latest qualifying approval within ten years (2016-12-12 or later).
Never sum loans, transfer a parent count or overwrite a band.

[Packet](packet.csv) gives one-based logical data rows excluding the
header, the address witness and the added evidence for each field.
[Claims](CLAIMS_CHECKED.csv) records the exact edits.

## Attribution and precedence

- ORG-002156 and SITE-002113, 2020-04-15. EVD-410503 names Creative
  Mold & Machine Inc at the Newbury tool shop, resolving the suffix.
  EVD-421881 corroborates the company in Newbury. The withdrawn
  retirement-plan route stays excluded under R13.
- ORG-000389 and SITE-000417, 2020-06-22. J.J. White Products, Inc.
  matches through punctuation normalization. EVD-340331 places the
  business at the Cleveland address and EVD-345108 supports the
  site's work. The older inspection name variants in the November 22
  size sprint remain unbound.
- ORG-000060, 2021-02-10. The later of two matching Esterle loans
  agrees with SITE-000060's 2022-01-24 inspection band (EVD-481004).
  EVD-152023 and EVD-377000 establish the business location and scope.
- ORG-001972, 2021-01-23. The latest loan names the legal company
  before the recorded Penco Tool DBA. The earlier loan expands Co.
  to Company. EVD-399398 ties the Ashtabula business address and
  EVD-482103 corroborates the operator. SITE-001966 retains its
  agreeing 2021 OSHA ITA band dated 2021-12-31 (EVD-483063 and
  EVD-483331). The November 22 different-name concern gives no
  competing admissible band in the [ten-year review](../pic18-size-10yr-2026-11-23/packet.csv).

Six fields stay **STILL_UNCERTAIN**. No loan witness added for them.

| Owner | Blank fields held | What would settle it |
|---|---|---|
| ORG-000601 | Ohio | Establish continuity between the borrower with an additional legal suffix and the held operator. |
| ORG-000790 | Ohio | Resolve borrower identity and the different, more recent directory band at SITE-000854 (EVD-483385). Preserve that band. |
| ORG-001922 | Ohio and SITE-001913 | Reconcile the LLC borrower with Inc. on the company's page (EVD-170009 and EVD-170010). Matching the Niles street cannot resolve the difference. |
| ORG-002163 | Ohio and SITE-002120 | Resolve the second street on an earlier same-name loan before attributing an Ohio total to one establishment. |

## Replay and reversal

Run from the repository root against the original store. Allow about
859 MB of incoming data. The checker streams the two direct HTTPS
responses without saving them. A failed download, redirect, source
change or missing prior extract stops the check.

    python3 -B tasks/pic18-ppp-bands-2026-12-12/check.py --store "$ATLAS_STORE"

Base 46ecdc245382bcc7da2be6ccca12adf51e899245. The check rebuilds
the four affected Ohio shards from base bytes and compares both packet
tables and the whole data delta. To reverse on this exact tree, restore
the four Ohio organization, site and corresponding evidence shards from
the base. On a later tree remove only these six fills, matching notes
and witnesses after checking for subsequent use. Keep issued IDs retired.
