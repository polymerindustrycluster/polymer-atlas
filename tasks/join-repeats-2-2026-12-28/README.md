# Join three repeated companies, and settle Innocor

Built by: Claude (Anthropic)

First user: PIC staff and partners who look up a company and should find it once, with all its plants. Check use on 2027-01-28.

Three records are a second record of a company that the Atlas already holds. A fourth, Innocor, merged into FXI in 2020. **No record is deleted.** Each stays, marked, and points to its company. Three plants move with them.

| Record | Company | Status | Proof |
|---|---|---|---|
| New Pig Burns Ave (ORG-002191) | New Pig Corp. (ORG-002673) | merged | [New Pig Corporation's certificate](https://newpig.scene7.com/is/content/NewPig/pdfs/ISO%5F9001%5F25.pdf) lists 649 Burns Ave, Altoona, as its site |
| New Pig Corporation - Duncansville Site (ORG-002283) | New Pig Corp. (ORG-002673) | merged | the same certificate lists 102 Pig Service Lane, Duncansville |
| Crayola LLC - Kresslersville Rd Plant (ORG-002288) | Crayola LLC (ORG-002221) | merged | Crayola LLC's OSHA filing for 2025 at 4800 Kesslersville Road, Easton |
| Innocor Foam Technologies (ORG-005029) | FXI, Inc. (ORG-000853) | acquired, 2020-02-25 | [FXI's own announcement](https://www.fxi.com/news_1), dated that day |

- [packet.csv](packet.csv) gives the words of each proof.
- **Innocor.** The announcement speaks of a merger under the FXI name. The Atlas has two words for this: `merged` is for two records of one company, so this one is `acquired`. It says that the merger is complete, not on which day it closed. So the record carries the announcement's date and says so, and the date on the relationship stays empty.

## What changes

| Table | Rows |
|---|---:|
| `organizations`: the four records | 4 |
| `organizations`: a note on each of the three companies that stay | 3 |
| `sites`: plants moved | 3 |
| `registry_links`: two EPA numbers follow their plants ([REMOVALS.csv](REMOVALS.csv)) | 2 |
| `relationships`: one generated edge for each record | 4 |

No evidence row is added. Codes and descriptions on a repeat stay on its row and are not copied.

## Left for later

- Crayola's plant and its street keep the spelling "Kresslersville". Crayola's OSHA filing spells it "Kesslersville". The filing gives ZIP code 18044; our record and EPA give 18042.
- SIMONA (ORG-002193 and ORG-002399). Hazleton closed in 2014 and its work moved to Archbald. But SIMONA's [2019 statements](https://www.simona.de/fileadmin/user_upload/Medien/Mediacenter/Investor_Relations/Finanzberichte/Financial_Statement_SIMONA_Group_2019.pdf#page=85) list two companies: SIMONA AMERICA Group Inc., which was SIMONA AMERICA Inc., and SIMONA AMERICA Industries LLC, which runs Archbald. ORG-002193 has the name of the first and the plant of the second. Its name must be settled before anything joins it.
- Kingfa (ORG-003799 and ORG-003873) is one company with one plant, held twice. The Atlas has no status for a plant that is a repeat, so that needs a ruling first.
- PPC Flex (ORG-001029 and ORG-004209) is one company. The Ohio record holds processes, materials and markets that the other lacks, so they must move with it.
- G & T Industries (ORG-002475 and ORG-002631): its own site lists Reading at 1025 Epler Way, and neither plant that we hold in Pennsylvania.
- Spartech's Tufpak (ORG-006160) and Foster's West plant (ORG-006179): each may be a legal company of its own.

## Replay

```
python3 -B tasks/join-repeats-2-2026-12-28/check.py --base <the commit on main before this change> --store <the atlas store>
```

It needs Python 3.12 or later, and pdftotext.
