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

No company's status, tier, address, description or last-verified date changes. None of this says that a company has closed.

## The rule

- SCHEMA section 4.4: a website is the company's own domain only. The page and evidence test applies to a new or changed address, and
  "blanked cells and `none_found` are outside the fill check".
- Owner ruling, 2026-11-23 17:34: blank the website field and record the old domain in notes, with the date and what was seen. That
  ruling is about dead domains. This change follows its form for a domain that is another business's.
- The cells are blank, not `none_found`, because nobody has searched fully for these companies' real sites.

## Held

[HELD.csv](HELD.csv) lists three more. Claude's two readers thought those sites were another company's. OpenAI's model did not agree: two
share the company's name and one is at the company's own address. The websites stay until a filing or page settles them.

## Follow-ups, not done here

- The descriptions of ORG-002170 and ORG-002526 were partly written from these sites, and ORG-002170 is tier A on that basis. Changing either
  needs evidence rows, and a web page can only be cited with an archive capture (SCHEMA section 4.22).
- `sources` still lists the old addresses, because that is where the record came from.

## Sources

`company-websites` in the source register. [sources.csv](sources.csv) lists the seven saved pages, read December 24, 2026, with checksums. The
pages are in the delivery bundle for the shared store, at the paths in `INPUTS.sha256`. They are not in the store yet.

## Check

```sh
python3 -B tasks/wrong-websites-2026-12-25/check.py --base <commit before this change> --store <folder that holds raw/>
```

It rebuilds the three organization files from the base commit, compares every byte, finds each quote on its saved page and refuses seven
planted errors.
