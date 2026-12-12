# Plant processes, PVC and one site ZIP from operator pages, 2026-12-11

Built by: Codex (OpenAI)

## Pass journal

The base is `6fa13ed7351b7d1f7fc7101c7c7032dd9889fd79`. This review
covers four blank fields on two active PIC-18 manufacturing sites.
Each owner has exactly one site across all Atlas site shards, including
inactive records. Each street has one Atlas site. The operator pages
identify no competing manufacturer or production location for the work.

The [November 23 decision, round 20](../../DECISIONS.md) admits a
process at a plant when the page names the city or the operator has one
site. [SCHEMA §§4.5, 4.13 and 4.22](../../docs/SCHEMA.md) set the
physical site, proof and archive rules. These are December 11 live
statements. Wayback reproduces the same wording. Neither a capability
pointer nor a parent tag supplies a site value.

### SITE-000245 · Apollo Plastics, Mentor · A

The [operator page](https://apolloplastics.net/) names Apollo and
gives 7555 Tyler Blvd Unit 11, Mentor, OH 44060. That matches the
held site and EVD-340413. The older 2021 loan in EVD-376037 names
Suite 10. It cannot place the current work. The source explicitly
lists custom injection molding, materials used including PVC, ultrasonic
welding, mold making and assembly. The welding proof uses the contiguous
75-character list to meet the minimum quote length. Each token has its
own proof. No claim of solvent use follows from the welding term.

EVD-483426 through EVD-483430 support four processes and one material.
Hold the joined insert molding and medical product text. Hot stamping
stays out because the page does not specify the substrate for that
operation, even though both first readers accepted the proposed tag.

### SITE-001733 · Comdess Company, Seville · B

The [company page](https://www.comdess.com/) explains how inserts are
molded into a product and says the company assembles products. The
quotes exclude the section headings. Its
[contact page](https://comdess.com/index.php/content/contact) gives
the company name and the complete address in one passage. The exact
street of the sole plant is 8733 Wooster Pike, Seville, OH, also in
EVD-340233. The page repeats ZIP 44273. It does not label the address
role, so that evidence field stays empty. Only the ZIP changes in the
address. The site processes and ZIP have separate witnesses,
EVD-483431 through EVD-483433.

A graphics service for polyethylene and vinyl products does not
establish resin inputs. Equipment development and testing do not settle
current rotational molding. Foam walls do not establish structural foam
molding. Those values stay out.

### SITE-000436 · Canton · held

The operator’s fabrication statement and sole identified premises
satisfy the November 23 location test at the shared address. They
cannot distinguish Plant 1 from Plant 2. The public organization page
and expanded site entry identify Plant 1 by name and omit the limiting
note. A site tag would therefore assign the process to Plant 1.

This hold supersedes the preliminary premises-level admission. The
operator must identify the numbered plant before the current site
record can carry that claim. The company record, site record and prior
evidence remain unchanged. `REMOVALS.csv` retires draft EVD-483434 and
its archive link. Neither existed on the base. The replay plants the
unsupported process on SITE-000436 and requires the check to reject it.

## Holds and controls

The December 1 reading rules apply. A heading, invitation, joined text
or product inference cannot establish a process. For the separate
single-location pilot one of three process cases initially passed
and zero of three market cases qualified. The Canton hold leaves
zero process admissions from that pilot. No market expansion followed. The Smithville
leads at SITE-000623 remain held. Historical printing in Wooster cannot
supply a current plastic substrate in Smithville.

Following the December 1 held-claim ruling, `CLAIMS_CHECKED.csv`
records each site field by outcome, with the first witness for each
corrected field. A field can have both accepted and withheld proposals.
`HELD.csv` gives the individual exclusions and reasons. `CAPTURES.csv`
gives all eight admitted values and their source locators. Only six
processes have rows in `BASIS.csv`. The generator under §4.24 covers
processes and markets. It does not label materials or ZIPs.

## Reproduction

Run from the repository root at the pass commit with the base available.

```sh
python3 -I tasks/pic18-operator-pages-2026-12-11/check.py
python3 scripts/value_basis.py --check
```

`INPUTS.sha256` seals the capture and reading tables. Codex and Gemini
read the proposed statements on December 11, Ohio time. The proof for
each claim records the independent Gemini reading. The UTC timestamps
can fall on December 12. The archive dates come from the indexed
timestamps. The proof uses the exact Wayback `id_` bytes. The archive
link retains the original URL and timestamp without that modifier.

The check fetches three HTTPS pages and their three public captures once
each. It checks complete main-text digests and zero-based Unicode offsets,
then requires each quote in body text with headings removed. The live
HTML digests identify the responses read here. Both Comdess pages varied
in HTML between reads while their entire extracted text stayed identical.
A live HTML byte difference is reported. Missing sources, changed text,
shifted quotes or changed archive bytes fail the check.

After backups and a failing comparison on the unedited base, the
integrator applied the scripted site, evidence and archive changes
and ran `python3 scripts/value_basis.py`. The check compares the four
complete data files and rejects other data changes. Only four fills
and two source notes change on existing sites. There are no tier,
owner, status, activity, website, street or capability edits.

## Coverage

Among 879 active tier A–C PIC-18 sites under 792 owners, excluding
withheld values, sites missing a process fall from 504 to 502, sites
missing materials from 572 to 571 and sites missing a ZIP from 73 to
72. Owners without an in-frame site ZIP fall from 62 to 61. Counting
both owner and site tags, 328 owners still lack a process and 362
still lack materials. The affected owners already had tags for these
fields. No additional owner gains its first process or material.
