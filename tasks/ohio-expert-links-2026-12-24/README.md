# Ohio expert links and industry statements

Built by: Claude (Anthropic)

Claim `atlas-equipment-wave-3-1224` (rides with the equipment wave). First user: a company looking for an Ohio faculty member who works with industry.

## Applied: 6 industry statements

`data/people_engagement.csv` gets its first rows, for five people. Each one is stated on the person's own page or their institution's page about them (SCHEMA
section 4.20), and the note holds the page's words. Four state research with industry, one consulting and one testing services. One reader found them and a second
tried to refute them. Five other statements were refused because they were old, only a hope, or not about the person.

## Not applied: 58 link and title changes

[waiting.csv](waiting.csv) has 33 lab websites, 21 better profile links and 4 title changes, each with the page's words and checked by two readers. They
cannot be applied yet, for two reasons:

1. A change to a person needs an evidence row, and the binding gate (`scripts/check_evidence_binding.py`) has no route for people rows. It fails every one
   as `other_table`.
2. Each evidence row that cites a web page needs a web-archive copy (V-66), and web.archive.org could not be reached from the machine that did this work.

The owner decides whether the gate should gain a route for people rows.

## Held

[holds.csv](holds.csv) lists 40 findings that were refused. 31 are links with a personal account name in the address, which SCHEMA V-62 bars. Most Akron and
Cincinnati faculty pages have one.
