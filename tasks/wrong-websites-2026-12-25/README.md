# Five company websites that belong to someone else

Built by: Claude (Anthropic)

Claim `atlas-wrong-websites-1225`. First user: a PIC staff member who opens a company record before a call. Check use on 2027-01-25.

## Result

Five website cells are cleared. The old address, who it belongs to and the date read go in the record's notes.

| Company | Address removed | Whose site it is |
|---|---|---|
| ORG-001660 D M Tool & Plastics, Lewisburg, OH | forwardthinkingent.com | Forward Thinking ENT, a streaming and merchandise business |
| ORG-002170 Tech Mold & Tool, Tipp City, OH | hitechmoldtool.com | Hi-Tech Mold & Tool, Inc., Pittsfield, MA |
| ORG-002208 Green Garden Products, Bedford, PA | greengardeninc.com | Legacy Mobile Auto Spa, a car detailer in New Jersey |
| ORG-002526 Concretevoids, Mohnton, PA | concretevoids.com | SuperVoid Systems, LLC, Prattville, AL |
| ORG-003229 Forge PolyFab, Justin, TX | polyfab.com | PolyFab, a trade name of Boston Plastics Manufacturing, Inc. |

Three descriptions rested on these sites, so they change too. Words that were wrong are taken out, and no new claim is added.

- ORG-002170: its description was of the Massachusetts company. It now says that what the Tipp City company makes is not confirmed. Its
  NAICS code was a researcher's inference, so its confidence drops from medium to low.
- ORG-002208: greengardeninc.com was this company's own site on October 29, 2026, when the Atlas read it. On December 27 it
  led to another business, Legacy Mobile Auto Spa. The description now gives both dates.
- ORG-002526: it said that concretevoids.com was the company's own site. That clause is gone.

**Two tiers drop.** ORG-002170 goes from tier A to C, and its plant, SITE-002127, from A to U. SCHEMA section 4.1 sets a tier by the weakest required field, and with
the website gone nothing first-hand says what the company makes. The plant's NAICS confidence drops to low as well. What remains is the
company's own benefits plan filings (Form 5500-SF, plan years 2024 and 2025), under the general code for plastics
products. Both notes withdraw the
older text that described the Massachusetts company, and cite those filings by ACK_ID. Two older evidence rows, EVD-022274 and
EVD-020676, already cite the 2024 filing for size only. No row is added for the 2025 filing, because the binding gate does not read Form 5500
filings yet and refuses it. Both records leave the list of old violations of the evidence rule V-65 (1,297 to 1,295), which covers tiers A and B.

The filings give only a mailing address, and the owner ruled on 2026-11-22 that a mailing address "proves EXISTENCE AND CITY ONLY". So they support the company, not the plant. No OSHA
size filing for 2016 to 2025 and no OSHA inspection in the store names it, and SCHEMA section 4.1 gives tier U to an unconfirmed address.

The other four companies keep their tier. ORG-001660 and ORG-003229 are already C, ORG-002526 is B on a trade journal, and
ORG-002208 is A on the October 29 reading of its own page. No status, address or last-verified date changes, and none of this says that a
company has closed.

Rows: 5 companies and 1 plant changed. None added.

## The rule

- SCHEMA section 4.4: a website is the company's own domain only. The page and evidence test applies to a new or changed address, and
  "blanked cells and `none_found` are outside the fill check".
- Owner ruling, 2026-11-23 17:34: blank the website field and record the old domain in notes, with the date and what was seen. That
  ruling is about dead domains. This change follows its form for a domain that is another business's.
- The cells are blank, not `none_found`, because nobody has searched fully for these companies' real sites.

## Held

[HELD.csv](HELD.csv) lists three more, with the fact that would settle each. Claude's two readers thought the sites were another company's. OpenAI's
model did not agree: two share the company's name and one is at the company's own address.

## Follow-ups, not done here

- ORG-002170 needs a source for what it makes. The filings' code is self-reported and general.
- SITE-002127 keeps the street it had. Nothing held confirms it, which its tier U now says.
- `sources` still lists the old addresses, because that is where the records came from. Evidence row EVD-004109 names polyfab.com in its
  wording, and its source is a trademark page.

## Sources

`company-websites` in the source register. [sources.csv](sources.csv) lists the saved pages for all eight companies, read December 27, 2026, with checksums. The
pages are in the shared store, at the paths in `INPUTS.sha256`. The first copies, read December 24, never reached the store, so each page was read again;
every quote was still there. The readers named in `changes.csv` read the December 24 copies.

The filings are cited by their ACK_IDs in the Labor Department's public Form 5500-SF data (`dol-form-5500` in the source register), plan years 2024 and
2025, read December 25, 2026.

## Check

```sh
python3 -B tasks/wrong-websites-2026-12-25/check.py --base <commit before this change> --store <folder that holds raw/>
```

It rebuilds the four data files from the base commit, compares every byte, finds each quote on its saved page and refuses
planted errors.
