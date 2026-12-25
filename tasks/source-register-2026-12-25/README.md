# Source register for December 24 and 25, 2026

A source must be registered in the same pull request that first uses it (`docs/SOURCES.md`). Pull requests 703 to 716 did not do that. This one repairs it, and registers every source scouted on December 25, whatever the result. Documents only: nothing in `data/` changes.

| | Rows |
|---|---|
| Added to `docs/sources_registry.csv` | 48 |
| Updated | 20 |
| Register total | 190 |

## What the status words mean here

- **pulled**: the list or its pages were read and saved. It does not mean its companies are in the Atlas.
- **candidate**: looked at, sampled, refused or not opened. Nothing was taken.
- **tested_and_closed**: its terms or license bar this use. A page that would not open is never treated as closed.

## Files

- [sources.csv](sources.csv): one row per list address or file, with its terms, a short quote from them, the checksum and what it was used for. A blank quote means no reuse sentence was found or read. `reuse` says `yes` only when the source plainly allows it.
- [page_batches.csv](page_batches.csv): how many of the web pages behind each batch are in the bundle.
- [pages_missing.csv](pages_missing.csv): every page that is not there as an exact copy, and why.
- `check.py`: tests this folder against the register and `docs/SOURCES.md`. Add `--bundle <folder>` to test every checksum in the folders listed here. Folders that later batches add are checked by those batches.

## Where the raw files are

In a delivery bundle for the owner, **not yet in STORE/raw**. The store could not be reached from this session. The bundle has a `MANIFEST.sha256` in the store's format. When it is copied into the store, change `raw_location` in the register.

- Source lists are in `<source_id>/2026-12-25/`.
- Saved web pages are in `<source_id>/<batch>/pages/`, named by checksum, with an `index.csv` of addresses. This includes the trade show rosters that SCHEMA section 4.12 requires us to bank.
- For pull requests 710 to 715, only pages behind rows that OpenAI's reader confirmed are included, plus the lab accreditation scopes.

| Batch | Pages | Exact | Other copy | Not found | Left out |
|---|---|---|---|---|---|
| `trade-show-refresh-2026-12-24` | 100 | 100 | 0 | 0 | 0 |
| `equipment-national-2026-12-24` | 754 | 754 | 0 | 0 | 0 |
| `equipment-wave-3-2026-12-24` | 200 | 200 | 0 | 0 | 0 |
| `plant-status-2026-12-24` | 356 | 345 | 0 | 0 | 11 |
| `company-websites-2026-12-24` | 1,234 | 1,056 | 178 | 0 | 0 |
| `company-websites-round-two-2026-12-25` | 1,607 | 1,492 | 99 | 5 | 11 |
| `testing-labs-2026-12-25` | 401 | 401 | 0 | 0 | 0 |
| `testing-labs-2026-12-25` (accreditation scopes) | 48 | 43 | 0 | 5 | 0 |
| `company-records-2026-12-25` | 99 | 95 | 0 | 0 | 4 |
| `plants-and-owners-2026-12-25` | 1,794 | 1,792 | 0 | 0 | 2 |
| `university-people-2026-12-25` | 335 | 316 | 0 | 0 | 19 |

"Other copy" means the page changed and the copy with the recorded checksum was not kept, so the copy OpenAI's reader saw is included and labeled. For pull requests 711, 712, 714 and 715 the batch files record no checksum, so "exact" means the copy that reader saw. "Left out" pages are contact pages and staff directories with five or more email addresses.

Read these limits before using the bundle:

- The FMCS notices name employer and union representatives. The Virginia notices, the Louisiana list, EPA's plastic recycling layer and many web pages print contact details. Never copy any of them.
- EPA's chemical data file has D&B number columns. Never copy or cite them.
- Left out: Iowa's rows in the national WARN file, SBA borrowers listed as individuals, the full SBIR file (contact details), and everything from a source closed by its terms.

## Archive copies

Not archived yet: this machine cannot reach the Wayback Machine. `archive_ref` is blank on every row. The addresses are on a list for the owner to run elsewhere. That list leaves out addresses with a query string, sites closed by their terms and sites that refused us.

## Not settled

- **FMCS notices: leads only until the owner rules.** The terms, read again on December 25, say: "Users agree not to use the site for sale, trade or other commercial purposes." They do not mention copying or republishing, and they grant no right to do either. The Atlas license is noncommercial (CC BY-NC), which may fit, but the terms do not plainly allow reuse.
- **"All Rights Reserved" sites: leads only until the owner rules.** These are the Wisconsin highway lists, the Environmental Integrity Project workbook, and the Tennessee, Alabama and Virginia development newsrooms.
- NSF and IAPMO also reserve all rights. Ask both for permission before any use. The Flexible Packaging Association limits its site to "personal, informational, non-commercial use" and bars copying, so it is closed.
- Several state lists give no reuse terms. They are leads only.
- Page addresses for the company website, testing lab and university batches are in those batches' own task folders. Some were still in open pull requests when this was written.
- A source added by later work is registered by that work's own pull request.
