# PIC-18 operator links · December 12, 2026

## Pass journal

Base e34eacfc014d21541534f26e64271bf6a6418529. Save the Ohio organization
shard and queue before application. Check only four blank `linkedin_url`
cells against the company link in the operator's own header or footer.
Keep every earlier link and exclusion. Under §4.4 and V-58 these links
serve navigation only. Never use them as evidence of an activity, account
state or company attribute. No change to websites, dates, tiers, status,
ownership, evidence or registry numbers.

The December comparison left 227 of 288 direct leads outside its 61
reviewed cases. The initial operator-link trial found two matches among
20 cases, both in the ten where the URL slug differed from the company
name. Stop the name comparison. Of the 25 slug cases, check only the
three selected candidates here. A separate trial without corroborating
lookups yielded zero of 20 and stopped. The fourth candidate has a
November capture and a newly verified website.

## Reading the four cases

Require the same unique operator in the Atlas, dated lookup, held website
domain and page body. Check both corporate collections for each December
case. Look at every saved HTML page for those IDs, including those without
a usable body match. All structural company links must point to the same
destination, with no other company URL in the pages or lookup notes.
Allow a missing final slash and strip the WV tracking parameter. Use the actual href even when the
slug differs from the name. No URL follows from spelling alone.

- ORG-000148, WV International. All five pages carry the footer link.
  The About page names the full operator in the body. The short slug
  alone would be insufficient. No charter selection follows.
- ORG-000391, JACO Manufacturing Co. Leave blank. All six pages have
  the same header target and five have body support. A different company
  URL also occurs in the December result notes. Count that alternative
  even though the lookup rejected it, as in the December exclusions.
- ORG-001643, Overmold Express. All four pages have the same footer
  destination. Two also name the operator in body text. Keep the dot
  inside the slug.
- ORG-001982, XL Pattern Shop. The November 25 title omits the URL.
  The original recovery manifest binds the target to that exact capture
  by organization, time, length and digest. Match the legal title, domain,
  raw bytes and repeated reading. The company contact page linked to
  EVD-483450 supplies the same header destination in both saved copies.
  The two copies have identical bytes. This does not change the earlier
  guest-page screen or qualify the capture for an evidence row.

## Scope and reversal

The 879 active tier A–C PIC-18 sites have 792 owners, including 785
organization records. Three fills take that group's link count from
218 to 221 and blanks from 567 to 564. Organization tiers A, B and C
each gain one link. Remove only these three exact values for reversal,
after checking for later edits. Require the original bytes back.

## Offline replay

From this pass head with the base and its ancestors available, run

    python3 -BI tasks/pic18-operator-navigation-2026-12-12/check.py --bundle FILE --corpora DIR --saved-dir DIR

Provide the sealed lookup ZIP used by the December navigation pass,
the parent of the November 16 PIC-18 and November 23 Ohio corporate
collections, and the two saved contact responses with their JSON
receipts. The [website capture index](../pic18-company-websites-2026-12-12/CAPTURES.csv)
gives the two XL keys and addresses. Pair each key with its .bin and
.json files. For the [archive](https://web.archive.org/web/20261121182425id_/https://www.xlpatternshop.com/contact),
use the original response at the exact timestamp. No requests, extraction
or execution of supplied files. The [packet](packet.csv) cites one
qualifying company page per admission. Dates and hashes identify those
specific saved pages. Company pages establish the intended destination,
without a claim that the link still resolves.

The checker pins the prior readers and their inputs. It reconstructs the
December screen on its original base before rechecking the current records.
The two manifests cover 3,604 and 1,483 rows. All 15 relevant corporate
HTML files come from the first. The checker binds the November recovery
and repeated reading to their respective manifests. It verifies every
data change, rejects altered sources and compares all organization rows
in the CSV and SQLite releases before and after. Missing files or optimized
Python stop the check. Hosted validation alone cannot replay the sources.
