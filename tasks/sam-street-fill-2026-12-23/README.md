# Streets from SAM.gov, Ohio · December 23, 2026

Built by: Claude Code (Anthropic)

ATLAS-26. Claim `atlas-sam-streets-1223`. First user: PIC staff who look up a plant's address. Check use on 2027-01-20. Owner answers of
December 23: "Yes, all 114" for Ohio streets, yes to the SAM.gov route (#694), and "go with your recommendations" for this batch.

`build.py` runs the [merged Ohio street builder](../rest-ohio-street-fill-2026-12-23/README.md) again and lets it quote the SAM.gov extract.
All its rules stay: one agreed street under a held name in the site's city, no newer filing elsewhere, no other site at the street, the
house number in the record's notes, and the binding gate.

## Two rules added

A registration is the entity's own statement. It can name an office or a home, and the gate cannot tell.

1. **A second sign of a workplace.** An OSHA or EPA record of any age under a held name at that street, or a held quote from the company's own
   website that prints it. `frame.csv` names the sign for each street.
2. **No suite on a plant record.** A plant registered at a suite is most likely an office.

## Result

Unit: active tier A to C sites in Ohio with no street, 531 on `90e280b8`. SAM.gov could fill 31 of them under the merged rules.

| Decision | Sites |
|---|---:|
| Street filled | 14 |
| Only SAM.gov places the company there | 12 |
| Suite on a plant record | 4 |
| Street is in another county than the record says | 1 |

All 14 are outside PIC-18: 2 tier A, 4 tier B and 8 tier C. SITE-001026 also gains the activity date that `scripts/derive_last_activity.py`
writes once a site has a street. No tier, size band or name changes. The note for #694 counted 30 before these two rules.

## Leads, not acted on

- SITE-001739 (Delaware Paint): the record says Franklin County, and the Census geocoder puts 8455 Rausch Dr in Union County. Repair the county first.
- SITE-000772 (Buckhorn) and SITE-001117 (PMC Smart Solutions) are typed as plants, but the registered suites look like head offices.
- SITE-000969 and SITE-001745 are registered at a suite that may be a real workshop. A company page would settle each.
- The 12 with one sign need a company page or an OSHA or EPA record that prints the street. ISO Technologies (SITE-000976) has a page, but it
  says "Milliken Drive SE" and the registration says "Milliken Dr".
- SITE-001547 (Power to Hydrogen): the quote cites the LLC's registration. Row 731769 of the same extract names the recorded Inc. at the
  same street and is the better row to cite.
- SITE-001239 (Techniform): the record says Inc., SAM.gov says LLC, and the company's page calls it a division of Sandusky Technologies LLC.
- SITE-000856 (Diamant): the notes of SITE-001832 claim the same street. Check whether the two companies share it.
- SITE-001810 (Eagle Composites): the company's page prints ZIP 45069; SAM.gov, the record and the Census say 45014.
- SITE-001967 (PESCO): SAM.gov gives Suite 1, the company's page omits it, and the county lists the parcel as offices. Recheck the site type.
- The Smithers lab in Ravenna is not here. SAM.gov proves where it is, not what it tests, and a new record needs both.

## Check

```sh
python3 -B tasks/sam-street-fill-2026-12-23/check.py --base origin/main --cache <OSHA and EPA discovery cache>
```

It rebuilds the packet, reads each cited row back from the stored files, hashes them, and compares the data byte for byte. The second sign must
name the company, its street and its place, read from the stored row. It refuses 11 planted errors, among them the next registration's row
number, a changed street, a suite on a plant, a swapped second sign and another business at the same street.
