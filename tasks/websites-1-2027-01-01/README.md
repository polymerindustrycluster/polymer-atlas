# Company websites from archived pages

Built by: OpenAI Codex

This batch fills 22 blank websites for active companies. Of these, 0 have
headquarters in Ohio and 0 have headquarters in PIC-18. Company tiers
stay the same at 4 A, 9 B and 9 C.

Each company gains one existence claim and one archive link. Under
SCHEMA §4.13 and V-25, the first existence claim for ORG-002618 supports
its existing tier B. The other 21 claims use supports_C.

## Which websites count

We read 48 archived pages. Each website must belong to the company and
have a domain that no other record holds. One continuous quote must
show a name on the record and a place where the company has a headquarters
or site. We used the place rules in SCHEMA §4.4 and the binding gate.
We used the scheme of the archived page, including HTTP for two sites.

We excluded group domains. The December 22 ruling lets a parent speak
about a named company or plant. It does not change the own-domain rule
for the website field. For ORG-002737, the page names the company itself
and lists both sites on the record. It calls Buffalo its headquarters.
We used the Erie plant as the witness and left the headquarters field alone.

For ORG-002709, the company and plant notes, evidence and archived page
show no sale or change of operator. The page lists the Willow Street plant.
We did not check for a later sale.

Google read 22 proposed quotes with up to 600 characters on each side.
It marked all 22 OWN_SITE and accepted 0 of 12 wrong items.

## What we left out

[The 26 omissions](left_out.csv) include 11 group sites, 3 brand sites,
1 buyer site, 2 records with a sale and 3 uncertain company matches.
We counted each record once.

The place test ruled out 6 more records. It rejected the words
“Extension”, “Highway” without a route number and “Way” before a town,
a bare number before a town, “the Independence, OR community” and
“Montgomery AL” without a comma. For two other records we found a
different passage on the same page that passed, in Dewitt and Nashua.

We did not visit live sites, request new archive copies or check other
pages. A match shows what the archived page said. It does not show
that the home page still works.

## Replay

Use a clean, stripped checkout. BASE is the commit on main before this
batch. STORE contains the paths in INPUTS.sha256.

```sh
python3 tasks/websites-1-2027-01-01/check.py --base "$BASE" --store "$STORE"
```

The check reads the 48 pages and both readings, checks the changed
cells and proofs and rebuilds data/ from the base byte for byte.
It makes no network requests.
