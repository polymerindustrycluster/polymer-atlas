# Founding years from company pages

Built by: OpenAI Codex

This batch fills a blank founding year for 161 active companies. Of these,
82 have headquarters in Ohio and 56 have headquarters in PIC-18. Counting
by active sites, 76 companies have an active site in Ohio and
54 have one in PIC-18.

Each company gains one existence claim and one archive link. The company
tiers stay the same. There are 61 at A, 62 at B and 38 at C.

The new evidence rows use supports_C for 110 companies. For the 51
companies at A or B without an earlier existence row, the company page
is the first witness to identity. Under schema section 4.13 and check
V-25, these rows support the existing tier, 33 at A and 18 at B.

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
then read 161 claims with up to 600 characters on either side of each
quote. It confirmed all 161 and rejected all 50 wrong claims mixed in.

## What we left out

[The 23 omissions](left_out.csv) include six companies without a page we
could replay. Four requests redirected, one returned HTTP 404 and the
last reached the stop limit. The other 17 pages had two conflicting
histories, five uncertain company matches, four possible facility dates
and six unclear statements.

We did not review the remaining 457 leads, check other pages, search live
websites or consult incorporation records. The year reflects the company's
own account of its start.

## Replay

Use a clean, stripped checkout. BASE is the commit on main before this
batch. STORE contains the paths in INPUTS.sha256.

```sh
python3 tasks/founding-years-1-2027-01-01/check.py --base "$BASE" --store "$STORE"
```

The check replays the pages and readings, checks the changed cells and
proofs, and rebuilds data/ from the base byte for byte.
