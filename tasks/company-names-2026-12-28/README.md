# Give nine companies their own name

Built by: Claude (Anthropic)

First user: PIC staff and partners who look up a company by its name. Check use on 2027-01-28.

Nine company records carried the label of one plant, taken from a plant list. Each now has the company's name. The old label stays among its other names, so a search for it still works. No record is added, joined, moved or deleted.

| Record | Old label | Name now | Shown by |
|---|---|---|---|
| ORG-002330 | Dsm Biomedical Inc. - Sierra Drive | DSM Biomedical, Inc. | its certificate, EVD-424334 |
| ORG-002342 | Precise Plastics Inc-Uvlight | Precise Plastics, Inc. | its own page, EVD-425260, which leaves out "Inc." |
| ORG-002345 | Novares Us, LLC - Felton Plant | Novares US LLC | its state water permit, EVD-425362 |
| ORG-002607 | Marvel Marking Products Inc. Garage | Marvel Marking Products LLC | its own page, EVD-422145 |
| ORG-002619 | Ultra Poly Corp. - Portland | Ultra-Poly Corporation | its own contact page, EVD-008478 |
| ORG-002629 | Brentwood Industries Spg 621 | Brentwood Industries, Inc. | its OSHA filing for Martinsburg, WV |
| ORG-002709 | Finzer Roller Inc. Willow Street | Finzer Roller, Inc. | its OSHA filing for Palmyra, NY |
| ORG-006180 | American Sealants Inc.- Nevada Plant | American Sealants, Inc. | the OSHA filing for its plant; the company field names its owner, Meridian Adhesives Group |
| ORG-006218 | Spilltech Environmental Of Cumberland | SpillTech Environmental, Inc. | its OSHA filing for Cumberland, RI |

The four filings are for 2025. [packet.csv](packet.csv) gives the words of each proof. The Atlas already holds the five evidence rows, so this change adds none.

**Not checked.** No state business register was read, so a legal form can differ there. `names.py` stops if another active company in the same state holds the name.

## Left for later

- The names of the plants themselves still carry some of the old labels.
- Snap-tite in Union City, Technic's Technimask division and MI Profiles need a better source for the company's name.
- Spartech's Tufpak and Foster's West plant look like repeats of ORG-001119 and ORG-004990.
- Head offices: Finzer Roller, Novares and SpillTech still show the town of one plant.

## Replay

```
python3 -B tasks/company-names-2026-12-28/check.py --base <the commit on main before this change> --store <the atlas store>
```

It needs Python 3.12 or later.
