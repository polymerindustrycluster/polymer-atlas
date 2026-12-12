# Rubber mixing at two PIC-18 plants · 2026-12-12

## Pass journal

Compare 0246837dc9ebcbfe31c0d7fc0a08f18027f2d42d. Before application the integrator
saved the queue and capability files, read the seven existing site labels and
checked each proposed addition against the original operator page and the
business records below. The frame covers active tier A–C PIC-18 sites with a
stated `rubber_mixing_compounding` process. One already has the key. Of the
six gaps, only two have direct plant support under §§3.6 and 4.15. A tag
alone cannot support a capability.

The 600 existing keys include 41 review holds. The allocator reported
CAP-002012 as the maximum, no higher retired ID or dangling reference, and
CAP-002013 next. The earlier CAP-001000–001999 block remains reserved.
The two higher numbers CAP-009999 and CAP-999999 in historical checks are
deliberately invalid examples. Append CAP-002013 and CAP-002014 only.
The read date applies to the operator disclosures. No site, ownership,
tier, evidence, registry or activity change follows. No inference about
sales, capacity for outside work or service availability follows.

## Plant readings

- **SITE-000539 · Polychem Dispersions.** The [operator](https://www.dispersions.com/about-us.aspx)
  describes custom rubber dispersion compounding at character 204. Under
  its facility section it locates the facility in Middlefield (959), then
  describes its equipment (1176) including rubber-mixing mills (1296).
  The previously quoted equipment list begins at 1203. The link is the
  named facility and its specific mills together with the operator's
  description of the work. ICIS-Air facility OH0000000228000190 identifies
  the same operator at 16066 Industrial Parkway, Middlefield, Ohio 44062.
- **SITE-000672 · Wooster Elastomers.** The [operator](https://woosterelastomers.com/)
  describes its Wayne County Rubber history (146). The present-tense
  statement at 190 places the custom rubber mixer in the original Rubbermaid
  building in Wooster (263). A production statement follows at 325.
  ICIS-Air OH0000000285030378 identifies Wooster Elastomers at 1205 E Bowman
  Street, Wooster, Ohio 44691. The Atlas site still bears the earlier name.
  The air row points to FRS 110009619207, listed under Wayne County Rubber.
  FRS 110071334141 lists the present name at the same address. Two 2023
  ITA rows name the operator there with establishment IDs 1068556 and
  1238073. The 2024 row repeats 1068556. Preserve that discrepancy. This
  pass neither equates the IDs nor counts a second plant.

Both claims are `company_disclosed`. The air records corroborate operator
and street. No filing supplies a process. Character offsets are zero-based
in normalized text. Each live page and direct archive in `CAPTURES.csv`
must reproduce the held text and the body passages outside headings.
The UTC timestamps and HTML hashes record the first reading. Archive bytes
must match. A live HTML change is reported and requires identical normalized
text. No raw web pages accompany this packet.

## Other decisions

Jet Rubber describes mixing in bonding, but Rootstown appears only in
contact details. Identifying its premises separately cannot locate that
step there. Enduro's company statement lacks an independent Ravenna tie
and the archive target uses HTTP. Qualiform describes formulation and a
parent partnership without identifying who mixes at Wadsworth. Mac Divitt's
blending language and missing street leave both the exact process and
premises unresolved. These four decisions leave existing tags and evidence
intact. Preserve ALTTRAN's CAP-000488. No new review status applies.

## Replay

Read the store handling index first. Set `ATLAS_STORE` to the indexed
store and `ATLAS_PAGES` to the parent of `pic18-corpus-2026-11-16`
used by the value basis comparison. From this revision with the base
Git object, run `python3 -BI tasks/pic18-rubber-mixing-2026-12-12/check.py`.
The check requires all the original files and four direct public URLs.
A missing source, redirect or changed passage fails the check. A route
failure says nothing about the operator. Optimized execution is refused.

`INPUTS.sha256` pins the extracts, prior verdict and page metadata, body
reader and packet. Each evidence ID in `packet.csv` identifies a prior
scope record. The matching verdict carries the held path, quote, offset
and byte digest. The checker verifies both positive pages against their
operator manifests. Source positions in `SOURCES` count logical data
records starting at one, excluding headers. The selected rows are two
of 280,600 ICIS-Air facilities, two of 104,966 Ohio FRS records, two of
394,234 ITA 2023 filings and one of 398,620 ITA 2024 filings.

## Effects and reversal

The Ohio site–Ohio program comparison gains four pairs, 428 to 432, across
89 sites instead of 87. The nationwide comparison gains six pairs including
those four, 2,617 to 2,623 across 236 sites instead of 234. The two sites
each gain PROG-000008 and PROG-000009 in Ohio and PROG-000051 nationally.
All previous pairs and their evidence stay intact. These are topical matches.

The two public release formats retain all 559 previous available capabilities
and add two. Organization, type and term groups rise from 308 to 310.
The comparison removes the two appended lines in memory to recover the
exact prior bytes. Withholding or withdrawing both in a simulation restores
the prior program results. Keep every historical ID in the canonical table.
