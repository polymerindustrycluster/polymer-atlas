# Founding years from company pages

Built by: OpenAI Codex

This batch fills a blank founding year for 147 active companies. Of these,
77 have headquarters in Ohio and 53 have headquarters in PIC-18.
In Ohio, 71 of the companies have 82 active sites. In PIC-18, 51 of the
companies have 58 active sites.

Each company gains one existence claim and one archive link. The company
tiers stay the same. There are 57 at A, 57 at B and 33 at C.

The new evidence rows use supports_C for 100 companies. For the 47
companies at A or B without an earlier existence row, the company page
is the first witness to identity. Under schema section 4.13 and check
V-25, these rows support the existing tier, 30 at A and 17 at B.
The new evidence clears five companies from the V-65 baseline.

## Which years count

The company's own page must say when this company started, opened or
incorporated. A change of name alone is fine. A second start date or a
later merger or spin-off that formed the company leaves the year open.
Dates for a parent, another company, a person, a building or a product do
not count.

We checked 184 of 641 active companies with a blank year and an archived
quote. Archive requests stopped at company 61 after three refusals.
We retrieved 54 pages. Five local collections held 127 matching pages,
including three of those 54 and one that had returned HTTP 404.
All 178 distinct pages matched their saved checksums and the quotes
at their recorded positions in the main text.

We scanned the full text for other dates and changes in company identity.
We read the matches against the company names, owners and notes. Google
then read 161 sentences with up to 600 characters on either side of each
quote. It marked all 161 STATED and rejected all 50 wrong claims mixed in.
We used 147. A further review found conflicting dates for PolyMet Recovery
and Kobelco Stewart Bolling. The archive stopped serving 12 other copies.

## What we left out

[The 37 omissions](left_out.csv) include six companies without a page at
the first check. Four requests redirected, one returned HTTP 404 and the
last reached the stop limit. We set aside 19 pages for four conflicting
histories, five uncertain company matches, four possible facility dates
and six unclear statements. On January 1, 2027, the archive redirected
ten more requests to other copies and returned HTTP 404 for two more.

We did not review the remaining 457 leads, check other pages, search live
websites or consult incorporation records. The year reflects the company's
own account of its start.

## Replay

Use a clean, stripped checkout. BASE is the commit on main before this
batch. STORE contains the paths in INPUTS.sha256.
The store keeps the list from before we set aside 12 claims in `frame.csv`
and the revised list for this batch in `frame-2.csv`.

```sh
python3 tasks/founding-years-1-2027-01-01/check.py --base "$BASE" --store "$STORE"
```

The check replays the pages and readings, checks the changed cells and
proofs, and rebuilds data/ from the base byte for byte.
