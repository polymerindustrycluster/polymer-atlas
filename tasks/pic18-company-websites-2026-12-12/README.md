# Two PIC-18 organization websites

Built by: Codex (OpenAI)

## Pass journal · December 12, 2026

Base `54be4731c27eca6274dbc36a404c444f70aede75`. Two active tier B
organizations receive a website, one also gets a group-site note. Both
links serve navigation. Each has a new organization existence witness
and an indexed archive link. No tier, ownership, scope, activity,
verification date, LinkedIn link or site changes.

### XL Pattern Shop, Inc. · ORG-001982

The [company page](https://www.xlpatternshop.com/contact) names XL
Pattern Shop in the paragraph beneath the Orrville, Ohio heading.
The same page lists 242 N Kansas Rd in Orrville, matching SITE-001976.
The November 21 Wayback copy and December 12 read are byte-identical.
EVD-483450 supports the [root URL](https://www.xlpatternshop.com/).
EVD-421814 lacks an Ohio locality in its quote. The earlier question
about tooling for plastic molding remains open.

### Tempcraft Corporation · ORG-001441

[Howmet Aerospace’s US locations](https://www.howmet.com/united-states/)
is a group page. The base already names Howmet Aerospace as ultimate
parent. The abbreviated label Cleveland (Tempcraft) accompanies
3960 South Marginal Road, Cleveland, OH 44114, matching SITE-001490.
Both the EPA registry witness EVD-483108 and page 3 of
[Howmet’s AS9100 certificate](https://www.howmet.com/wp-content/uploads/sites/3/2025/02/howmet-corp-AS9100.pdf)
name Tempcraft Corporation at that address. The certificate groups that
entry under Howmet Aerospace. It serves only to identify the entity.

On both pages the activity immediately following that address describes
investment casting design and manufacture before the next Cleveland entry.
The June 8 archive says Howmet Engine Systems where the December 12 read
says Engine Products. EVD-483451 quotes only the identical name and address.
The activity establishes the page context required by
[B-PARENT and B-PARENT-WEB](../OWNER_BATTERY_2026-11-04.md).
The organization note flags group use and the abbreviated name.
This does not establish current production or a tooling capability.
EVD-425045 can match a name and city, but its older quotation does not
supply this replay. Both new witnesses must qualify on their own under
§§4.4 and 4.13.

### Holds and replay

The TROESTER contact listing lacks the required plant activity. Job titles
cannot supply it. Endura and every other lead remain outside this two-record
pass. The integrator backed up the three data files and queue first.
Reversing the complete change restores those bytes and the prior tree.

Run `python3 -IB tasks/pic18-company-websites-2026-12-12/check.py`
at the clean pass commit with Poppler’s pdftotext. By default it reads the
five public URLs in [CAPTURES.csv](CAPTURES.csv). For the original reads
use `--saved DIRECTORY` with each key’s response as KEY.bin and KEY.json
containing url, when (ISO read time), sha256 and size in bytes. The
read date is December 12. The archive dates come from their timestamps.
The check requires the sealed bytes, exact quote offsets, both activity
contexts, certificate page and the complete change against the base.
Missing sources or later page changes stop the replay.
