# December company navigation in PIC-18 · 2026-12-12

## Pass journal

Base a9446b47b783715df325028f59943ba0da64a0f6. Before applying this pass,
the integrator backed up the queue and organization shards and checked
Enterprise Rubber first. Only blank `linkedin_url` cells qualify under
§4.4 and V-58. The link is for navigation. A lookup cannot establish
a profile fact, industry, activity, site, tier or corporate relationship.
We make no assertion about the account state of the lookups.

The 879 active tier A–C sites in PIC-18 have 792 owners including
785 organization records. Of their 614 blank links, 288 had a direct
December lead after removing known identity and parent exceptions.
The supplied November and December collections have separate candidates.
The preliminary sample of ten per strongest site tier found seven
corroborations in 30 against a minimum of five. The bounded review
covers 58 corporate page candidates and three exact archive readings.
The first-party check and comparison against the unmodified table
had to succeed and reject a missing application before any data write.

## Reading and limits

Each [admission](packet.csv) requires one exact company URL in the
dated result and corresponding note, the recorded operator as the
page title after legal-name normalization, a legal-name slug and a
unique matching corporate domain. The date fields use the note heading,
including the December 10–11 interval where a single day is unavailable.
The December 9 heading applies even where the batch was filed December 10.
No company-page request was made. No account material is included.

Public corroboration identifies that operator on its own domain. It
does not imply that every corporate page links to the destination.
The checker requires the legal core in main text outside headings
and checks the other successful held HTML on the domain for competing
company links. Each selected page has a separate capture date and digest.
The three archive locators derive from EVD-076117, EVD-014476 and
EVD-483296 and their archive links. The held captures refer to HKB
Enterprises, Ultratech Polymers and CF Extrusion Technologies.

The [review frame](frame.csv) leaves 14 blanks unchanged. Five have
competing destinations and three lack a sufficient name outside headings.
The other six have unresolved operator or alternate-page questions.
The initial address repetition for Enterprise Rubber does not supply
a second company URL. No hold changes a record's status or dates.
No earlier navigation exclusion is reversed.

## Recheck

Use this revision, the base Git object and the original supplied ZIP.
Read the store handling index first. CORPUS is the November 16 corporate
page directory containing the original manifest and HTML. DIR contains
the three exact archive response bodies named by organization ID with
the suffix `-held.bin`.

```sh
python3 -BI tasks/pic18-december-navigation-2026-12-12/check.py \
  --bundle FILE --corpus CORPUS --saved-dir DIR
```

For direct public archive replay only, replace `--saved-dir DIR` with
`--archives`. This reads the three exact archive addresses. Missing
or changed responses and redirects fail. The saved mode is offline.
The checker reads the ZIP in memory without extracting or running it.
It checks the complete bundle digest, the corporate manifest digest,
individual HTML digests, and the packet and readers in INPUTS.sha256.
Optimized execution must refuse. The raw inputs stay outside the repository.

## Effect and reversal

The Ohio organization shard gains 47 links across 26 tier A, 18 tier B,
two tier C and one tier U organization rows. The tier U organization
qualifies through a tier B site. Blank navigation cells fall to 567 of
785. No change to any other field or shard, evidence, registry, site,
membership or inclusion decision. The checker removes the URL insertions
in memory to recover the base bytes. It compares every organization
field in both CSV and SQLite releases before and after the pass.
