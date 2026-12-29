# Market words that are not on the list go to the notes

Six company records hold nine market words that are not on the list of terms (SCHEMA §3.3), such as `sports and commercial flooring`. The words come from the first import. The check V-49 has let them pass since 2026-11-01 as known faults.

**Rule** (owner ruling 2026-12-29: "Words that are not on the list go in the notes"): the words go to the end of the record's note exactly as written, and the market becomes `other_specified_in_notes`. Markets that are on the list stay. V-49 then has no known fault left, so any new free word is refused.

| Company | Words moved | Markets now |
|---|---|---|
| ORG-001478 Ohio Rubber and Floors | sports and commercial flooring | other |
| ORG-001481 ACE Innovations | infrastructure and roofing manufacturers | other |
| ORG-001485 ThreeBond International | automotive/EV; electronics | medical devices, other |
| ORG-001486 Sunstar Engineering Americas | motorcycle | automotive, other |
| ORG-001487 UGN | automotive (Honda, Toyota, Subaru) | other |
| ORG-001489 Sun Chemical | plastics; coatings; inks | automotive, cosmetics, other |

No word was matched to a term. "Electronics" at ThreeBond or "automotive" at UGN may well fit one, but that takes a reading of the company's own page, and a source.

The script makes no judgment and adds no evidence. The public pages show "other" for these markets, because notes are not published.

First user: any agent that moves the facts to one row for each value (ATLAS-87), which needs every value to be a term. Check use on 2027-01-31.

```bash
python3 tasks/free-word-markets-2026-12-29/check.py --base origin/main
python3 scripts/validate.py
```
