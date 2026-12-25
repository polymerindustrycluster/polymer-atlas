# Plants whose announced closing date has passed, December 25, 2026

Claim: `atlas-passed-closings-1225`. The owner chose "Change to unknown (Recommended)" on December 25, 2026. The rule is in AGENTS.md section 3 and `docs/SCHEMA.md` §4.5, v1.24.8.

**No plant changes yet.** All eight are `active` today. Each status change needs a web page, and the merge check wants an archived copy of that page. Nine pages are on the archive list,
[12-passed-closings.csv](../archive-kit-2026-12-25/waiting/12-passed-closings.csv). This note replaces the eight "active to unknown" proposals in pull request 723.

| Plant | Change to | Why |
|---|---|---|
| SITE-006155 Carestream, Windsor, CO | `closed`, 2024 | BizWest, October 3, 2025: "Carestream closed its Windsor operation in 2024". KUNC says the same on August 18 and December 23, 2025. The last OSHA filing is for 2024. We found no Form 5500 from this address |
| SITE-002766 Styropek (BVPV), Monaca, PA | `closed`, 2026 | A report for the Pennsylvania utility commission, September 2026: "Styropek ceased operations in 2026". The last Form 5500 from the plant covers 2025, so the closing comes after that plan year. No exact day found |
| SITE-006389 Letica (Berry), Lanett, AL | `unknown` | Closing announced for July 1, 2025 (WTVM, May 9, 2025). No page we read shows on its own that it closed |
| SITE-016511 Spartech, Muncie, IN | `unknown` | The company said it would "fully close by February 13", 2026 (Indiana Public Radio, December 16, 2025). Its OSHA filing for 2025 covers the time before that |
| SITE-004718 FXI, Cornelius, NC | `unknown` | Closing announced for June 20, 2023 (WSOC, May 2, 2023). OSHA filings for 2024 and 2025 show one worker, with 40 hours and 1 hour. The Atlas also holds an EPA toxics filing for 2024, so what went on there in 2024 is unsettled |
| SITE-004801 Elite Comfort Solutions, Newnan, GA | hold | A layoff notice names this plant and two others in Newnan. The state page and the news page both refused us, so no page we read can be cited |
| SITE-004150 TemperPack, Reno, NV | hold | We know of a layoff notice only from a copied list. The state's own list refused us, and we found no news |
| SITE-006215 Associated Materials, Fife, WA | hold | News reports announce the closing of a Fife plant but give no address. The Atlas has 2801 78th Ave E; the company's OSHA filing for 2024 is for 3120 Freeman Road E |

## When the copies are back

1. Read each archived page again. For a closing, also run the Form 5500 check (AGENTS.md section 2, item 8).
2. Change `operating_status` on the site, add a dated note, and add an evidence row and an archive row for each page. The state report is a PDF, which the merge check cannot read. Monaca may need a second source.
3. Look for a page for the three held plants. An OSHA filing that shows a normal year of work after the announced date keeps a plant `active`.

One Claude session read these pages. No second reader has checked them, so the next step needs one before any row lands.
