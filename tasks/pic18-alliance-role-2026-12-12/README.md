# Alliance Recycling Center site role

Built by: Codex (OpenAI)

## Pass journal

At base `adc6c8f0aa72fea5d80bb72a5507edb862d05126`, correct only the
physical role of SITE-001855 from `hq_only` to `recycling_facility`.
Keep the tier B record, append the operator URL and dated explanation,
and add EVD-483448 with its archive link. The integrator backed up the
three data files and queue before editing. Restoring those files and
removing this packet returns the pass to its base.

### Why Alliance

[The operator’s locations page](https://www.slesnick.com/about-us/locations)
names Alliance Recycling Center under processing and drop-off and
describes what the center processes. Both uses belong in the account
of this facility. Recycling describes the physical work, and the note
also records drop-off (SCHEMA §1 R1 and B14, §4.5). The held name of
SITE-001855 includes the exact trade name of S. Slesnick Company,
ORG-001776. Only this establishment bears the center name and only
one of the operator’s two recorded sites is in Alliance.

The page separately calls Canton headquarters. EVD-483447 covers the
organization’s headquarters address. SITE-002050 in Canton stays as
recorded. These labels establish neither exclusive use nor operating
status. The passage supports no change to ring, code, processing tags,
materials, activity dates, verification dates or any other site field
beyond type, sources and notes. The incidental quantity in the verbatim
passage has no separate claim.

### Earlier evidence and limits

EVD-422738 and EVD-422739 recorded existence and address on November 20.
Both preserve the same contiguous span after the November 21 quote
repair. The new observation concerns only the activity at the named
center. The December 12 live page and [November 21 archive](https://web.archive.org/web/20261121155831/http://www.slesnick.com/about-us/locations)
have identical wording for the entire 422-character locations block
including its breadcrumb. In normalized main text the 162-character
quote starts at 378 on the saved live page and 360 on the archive.
Testimonials before this block can move the live offset.

The [two-street hold](../pic18-street-notes-2026-11-17/verdicts.csv)
still covers 700 3rd St SE and 15969 River St. The [inspection extract](../last-activity-street-leg-2026-11-22/inputs/witness_extract_sites_inspection.csv)
for activity 346534290, first dated 2021-03-29, points to Canton.
The [filing comparison](../pic18-street-gaps-2026-11-24/BASIS.csv)
failed the held-name test twice for ALLIANCE RECYCLING CENTER INC.
The street remains blank. The org_id hold in CLAIMS_CHECKED preserves
the existing operator link and leaves the separate filing identity
unresolved. Neither the address nor the filing establishes the role.
No parcel, ZIP, coordinates, prior notes or inferred code enter the
role decision.

### Replay

At the clean pass commit with the base available, run

```sh
python3 -IB tasks/pic18-alliance-role-2026-12-12/check.py
```

This requests the two public pages once each. It requires the exact
archive bytes, indexed quotation and identical location context on
both pages. It reports the live digest and offset. For offline replay
add `--saved DIR` with the original ORG-001776-url and
ORG-001776-capture responses and their matching .json receipts
(url, sha256, time). This mode requires both original hashes and
observation dates. Neither mode falls back to the earlier quotes.

INPUTS.sha256 pins the receipt table and the three historical inputs.
CAPTURES.csv records the body and text hashes. BINDING_PROOF.csv binds
the claim to the indexed capture under §§4.13 and 4.22. The replay checks
the complete change against the base and rejects substitutions of the
operator, city, site, role, quotation, observation date, source or link,
omissions and removal of the hold language.
