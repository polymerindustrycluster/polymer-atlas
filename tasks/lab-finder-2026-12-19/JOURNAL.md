# Lab Finder, 19 December 2026

## Acceptance criteria before integration

Use §4.25 and preserve all prior records and identifiers. Compare the preview and supplier shortlist with dated originals. A test offer needs an explicit host listing. A scope needs the printed site, edition, expiry, certificate number, method, page and limits. Do not transfer a location, public access or certificate to a different claim. Hold unresolved claims. Keep equipment separate. Use only public organizational links.

Replay the pinned files, original page text and full table deltas. Reject substitutions and omissions. Compare CSV and SQLite output, then build Lab Finder from the new database. Show that withdrawing one record in a temporary copy removes the corresponding result. Leave the public site alone during this check.

## Local integration

Compared with 12cb960f, the four tables gained 95 method definitions, 38 offered services, three dated site certificates and 137 entries on those scopes. The 175 service and scope entries include 11 services identified by comparing the shortlist with the preview. Nine other proposed scope matches remain unresolved in `packet.json`. A printed scope identifies a site and its limits. It cannot establish sample acceptance or renew a certificate.

The source check reads 24 new originals and two earlier PDFs from the private store. The four CSVs now hold 121 methods, 53 offers, five certificates and 155 scope entries. No prior row changed. No equipment row changed.

Run from the repository root with the private source store mounted and pdftotext available.

```sh
python3 -B scripts/validate.py
python3 -B scripts/build_sqlite.py
python3 -IB tasks/lab-finder-2026-12-19/check.py --store "$ATLAS_STORE"
python3 -B scripts/check_row_loss.py --base 12cb960f --literal
(cd scripts && python3 -B -m unittest test_lab_finder test_build_site test_validate.ValidatorMutationTests.test_v71_lab_finder_rows_accepted test_export_release test_site_release)
```

Local results on December 19 passed all 213 focused tests, validation with existing warnings, source replay and row preservation. The checker rejected a changed ATS PDF and a missing ACE PDF in separate copies of the store. The four release CSVs agreed with SQLite. A temporary database withdrawal removed the B117 offer from the generated finder and private views. A changed G85 restriction reached the same views. Chrome and WebKit found the same Chemsultants PSTC-101 listing through search, shortlist and Navigator. The private comparison used offline map tiles. No publication.

## Follow-up criteria for service access

Count a service as fee for service only if its own service page explicitly invites a quote for the work or supplies the price. Check the exact link and words on the archived service page. A generic contact button, a scope and an instrument alone do not qualify. Preserve method, provider, source, date, limits and every prior ID. A service pin needs the host's own lab statement and an exact premises match. Leave site classifications unchanged. Check the paid service filter and the map independently of certificate counts. Rebuild and compare the database, releases and private views. Keep any changes local.

## Optional request page criteria

The owner approved one optional request_url per offer in the local build. Append the field, preserving all 53 offers and every previous cell. Only include a public, generic request link from that service's own source, on the provider's domain. Apply the privacy checks before exporting or rendering. Reject an unrelated host, an individual address and a substituted form. Keep the citation separate. Check saved and blank values in SQLite and exports, and verify that withdrawn offers lose their links. No external form submissions.

## Service access and request pages, December 19

The [schema](../../docs/SCHEMA.md) now includes `lab_test_offerings.request_url` (v1.24.1). Across 53 listed services the 16 additional quote invitations raised fee-for-service coverage from 11 to 27. The change includes eight previous ARDL offers. The earlier lab pilot replays on its original tree. Service pages directly link to four distinct request destinations covering 22 offers, comprising 11 at ARDL, six at Akron NPIC, three at NSL and two at Auto Technology. Aropha's five priced listings have no verified request link here. The other 26 offers have no recorded access mode beyond `not_stated`.

Auto Technology's B117 and G85 pages identify the Strongsville lab and show the same full address as SITE-001816. Both now link to that site. Its prior site note also describes the lab. The existing `hq_only` classification conflicts with this finding and needs separate review. No role, shipment instruction or accreditation change. The regional map has one added service location and the same five dated scope locations.

The commands above now replay 29 originals including the earlier NPIC and two ARDL service pages. The 215 focused tests, four-table export comparison, validator with existing warnings and row preservation passed. Comparing all 53 rows immediately before and after appending the URL showed zero differences in the other columns. The request-page test rejected eight bad URLs including a foreign host, credentials and encoded contact information. The source check rejected a substituted ARDL link. Withdrawing B117 in the temporary database left 21 request links. Chrome and WebKit displayed the matching request link in the finder, shortlist and Navigator. The saved B117 record reopened the Strongsville site. No form was submitted.

## Acceptance criteria for Chemsultants

The December 19 ruling covers LTO-000049 through LTO-000051 only. Verify the three named services, their page's link, the destination's request heading and the Lab Services option in the form. Reject an unrelated form, a missing option or a link assigned to a fourth service. Compare the complete offering table before and after. Keep access, site, source, observation dates and every prior field unchanged. Compare the database, CSV, filtered site and private report. No submitted forms or public changes.

## Chemsultants results

The provider's adhesive testing page has two Contact Us buttons to the same form. Its destination offers Request Quote with a Lab Services option. The original and URL receipt are under raw/lab-finder/2026-12-20-chemsultants (UTC, December 19 Eastern). The three linked services are ASTM E1252, PSTC-101 and ASTM D882. The full pre-pass comparison showed only three new request URLs. No price, access, location or accreditation change.

The commands above passed on 30 originals, 25 linked services across five providers, 27 paid services and 215 focused tests. The four CSV exports matched SQLite. Altered destinations, missing form text, a missing Lab Services option, a different form and a fourth URL failed the checks. Chrome and WebKit followed each new quote link to an intercepted destination and counted two clicks per offer in an isolated report. No form submissions. No public changes.

## Case Western acceptance criteria before integration

Read the Soft Matter Characterization Laboratory rate table itself. Require a named technique, a Full service row and a positive price in the External Industry column. Reject self-use, training and equipment alone. Group the eight qualifying configurations by technique, keep instrument details, and link only to the host and program. Do not assign a site, accreditation, material, standard or quote form. Preserve all prior rows. Check the database, exports and preview, including a missing industry rate and a relabelled column.

## Case Western results

The [university rate table](https://case.edu/research/resources-facilities/core-research-facilities/soft-matter-characterization-laboratory) lists eight full-service configurations for external industry. The earlier page extraction returned just the breadcrumb. The replay now reads the original table and checks all 32 rows against its column labels. It rejects missing rates, relabelled industry columns and altered service types. Two DSC instruments and two DMA configurations each represent one technique.

LTO-000054 through LTO-000059 add six paid services at PROG-000011. TST-000122 through TST-000124 add three uncoded techniques. The other three offers reuse existing uncoded methods. Prior rows remain byte-identical. No site assignment, accreditation, specific material, current price or request URL follows from the rate table.

The commands above passed locally. The source replay checked 31 originals, including the archived university table, in normal and optimized Python. All 215 focused tests passed. CSV and SQLite releases agree on 124 methods, 59 service offers, five certificates and 155 scope entries. Of the offers, 33 have fee-for-service evidence and 25 link to a request page. The validator did not inspect the wider historical website collection. No publication.

## Industry testing acceptance criteria before integration

For Kent State require the same program, explicit staff work for industry, a named characterization technique, and separate industry rates for the service and staff. Exclude general equipment and preparation tools. Group overlapping instrument configurations. For regional providers require a named service within the host's own catalog, with an exact method code where stated. Preserve variants and restrictions. Attach a request link only where the same page invites quotes for the service. Keep the Chemsultants exception at three.

Require an unchanged prefix on both tables, exact source replay and rejected substitutions, release parity and searches through the private buyer views. Do not infer location, certification, current pricing or availability. Production leads stay separate because the four service listings do not identify a specific operating plant.

## Industry testing results

Added 45 offers across four PIC-18 hosts and 38 method definitions. LTO-000060 through LTO-000104 and TST-000125 through TST-000162 follow the previous high IDs. Both original CSVs remain exact prefixes. The SQLite and CSV releases match all four lab tables. The 104 listed services cover 91 distinct method IDs at 11 hosts. Across the whole local build, 62 services state paid access and 45 carry request links. The separate 155 scope entries and 88 equipment records do not count as services.

- Kent State added nine services. The [facility page](https://www.kent.edu/amlci/characterization-facility) explicitly offers staff work to industry and links to [rates](https://www.kent.edu/amlci/rates). The replay checks both industry columns on 16 priced rows. Ten configurations support nine services, grouping basic and high-resolution AFM with the tip requirement. The remaining six rows cover the high-speed camera, combined EBL/HR-SEM and four sample preparation tools. No new service depends on those rows.
- The [NSL polymer catalog](https://www.nslanalytical.com/testing-services/organic-polymer-lab-services) added 20 uncoded services with a direct request link. The section ends before the equipment list. No specific ASTM code follows from NSL's general reference to standards.
- [ACE Laboratories](https://ace-laboratories.com/laboratory-testing-services/analytical-testing/) added four analytical services. [Chemsultants](https://www.chemsultants.com/adhesive-testing) added 12 coded services. Only the three earlier Chemsultants rows retain the separately approved form link.

The checks above passed, including 215 focused tests and normal and optimized replay of 33 pinned originals. Missing industry rates, relabelled columns, removed staff language and missing services failed replay. Browser checks used emulated widths of 390 and 1366 in Chrome and WebKit. All prior buyer entries survived. Validation did not replay the unrelated historical website corpus. This work is local only.

### 2026-12-19 · Akron provider

Require exact operator and address on the dated scope, verify the host lists each service independently, hold withdrawn methods, preserve all earlier records and compare release and preview to the tables. Show scope limits and field testing. Keep service location, quote and fee blank or unspecified. Leave the site's warehouse label and coordinates unchanged.

The [host page](https://www.ccsi-inc.com/materials-testing/) supports ozone testing to D470, D1149 and D1171 and abrasion to D3389. Its contact invitation concerns calibration. The [two-page A2LA document](https://www.ccsi-inc.com/wp-content/uploads/2025/11/1424-02-11-30-2027.pdf) identifies the host at 1868 Akron-Peninsula Rd., Akron, OH 44313. Its corporate name matches the name printed on the host website, with the ampersand in a different position in Atlas. The date on scope page 1 is November 21, 2025. The certificate prints November 30, 2027 as expiry. Check current standing separately.

- Added TST-000163–164, LTO-000105–108, LAC-000006 and LSM-000156–160. D3884 appears only in the scope. Every new scope row retains the material restriction and field testing statement. The three ozone rows retain the printed 0 to 100 pphm limit. The scope marks D518 and D3395 withdrawn. Both stay out of both lists.
- Source replay from the root with the rebuilt database and store mounted passed with 35 documents. The four tables contain 164 methods, 108 service offers, six certificate records and 160 dated scope listings. All 45 request links remain. HTML search accepts host initials when the website domain supports them. No Atlas name or trade name changed.

```sh
python3 -IB tasks/lab-finder-2026-12-19/check.py --store "$ATLAS_STORE"
```

### 2026-12-19 · Rotational molding lab

Require the provider’s service list to identify the lab and name the actual tests. Use uncoded methods only. Keep the ambiguous flow test out. Preserve every existing row, the host’s site records and the scope and quote tables. Confirm the method searches, no false ASTM matches, release parity and shortlist.

[Tymex Plastics](https://tymexplastics.com/our-services) lists material testing among its services. The rotational molding lab names melt index, density and sieve analysis. Reused TST-000012 and TST-000139 with blank standard codes and added TST-000165 for sieve analysis. Added LTO-000109 through LTO-000111. Flow test alone does not identify a separate method. The same page describes grinding but does not establish toll terms. No site assignment, fee, request link, scope or standard inferred.

The rebuilt local database and release tables agree on 165 methods, 111 services across 13 hosts, six certificates and 160 scope entries. The source replay above passed with 36 originals, including the new private service page. The validator passed with its existing V-69 historical corpus warning.

### 2026-12-20 · Weathering

Check each offered service against an operator listing and retain printed limitations. Keep scope-only methods separate. A multi-location scope must name the exact site and explicitly mark each eligible method. Keep a request route only with its own service invitation. Do not carry over a site or a standard from a different test. Retain prior records and verify both releases, search and exact site links. Check UV spectroscopy and withdrawn listings as negatives.

The local build gained 20 service listings across five hosts. ARDL lists four fluorescent UV, seven xenon arc and five carbon arc tests with quote invitations. ALTTRAN and Chemsultants list QUV without a method number. Auto Technology lists ASTM D5894. Its scheduling destination returned HTTP 404, so the request field stays blank.

Q-Lab lists natural outdoor exposure in Westlake. The August 24, 2026 edition of A2LA scope 0859.01 names the Westlake facility in footnote 3 on page 13. Only six selected methods on pages 6 and 8 carry that marker here. The location applies to northern outdoor exposure. No accelerated exposure at that address or current accreditation status follows from the Florida heading.

The local CSV and SQLite releases agree on 188 methods, 131 services, seven certificate records and 166 scope entries. The named store replay passed on 44 originals. All four previous tables remain intact. The validator passed with the existing V-69 warning. Search now includes the method family, so weathering also finds earlier ozone and heat aging records.

### 2026-12-20 · Regional lab census

Keep exact method codes, original scope pages, material limits and dated locations. Hold contextual references. Require separate operator evidence for any service or instrument and a published basis for access. Compare all prior rows, exports and search results before updating the private preview.

Added 24 ACE and 21 ARDL scope entries plus 43 method definitions. D750 and D6746 reuse earlier definitions. The four SDLE chambers, five Walsh instruments and three PolyInsight instruments carry separate access evidence. No service, request, certificate or site changed. The local release has 231 methods, 211 scope entries, 100 instruments, 131 offers and seven certificate records.

The named check passed against 47 originals under ordinary and optimized Python. The checker rejected the wrong program for SDLE and the wrong scope page for D4798 in a scratch database. All five CSV exports reconcile with SQLite. Validation passed with the existing V-69 web corpus warning. The literal row-loss check against 12cb960f and 298 lab, site and validation tests passed.

### 2026-12-20 · Remaining scope references

Check the 91 remaining certificate and ASTM pairs against the original pages. Keep earlier holds. Require independent listings with a named property or test, exact code, material, limits and applicable site. Keep references to other methods, specifications without a named test, and ambiguous restrictions out of search. Use directories for leads only. Check previous records, exports, site routing, controls and mobile filters. No service, address or certificate status changes.

Check that each new standard finds the correct code with its authority, both joined and spaced. Reject lookalike numeric and wrong-authority results. The compact Finder must keep both Smithers certificates separate under filtering, with each result linked to its original page.

Of the 91 remaining references, 30 support new scope rows at ARDL, ACE and ICS. Hold 61 for part or edition checks, contextual references, specification limits, site attribution or table interpretation. All 11 previous holds remain. The seven earlier certificate rows remain intact.

Three additional A2LA documents support 91 more scope rows. Smithers 0363.02 adds 66 mechanical entries at the Akron site shared with 0363.01. Avient 0962.01 adds 13 at Norwalk, with no effect on Avon Lake or production claims. Auto Technology 2563.02 adds 12 at Strongsville. The PDF lists D5894 under UV exposure and separately references a dated edition in salt spray. This pass includes only the undated UV exposure entry and its parameters. No certificate alone establishes that the lab takes outside work.

The named store replay passed against 50 originals under normal and optimized Python, including the wrong Smithers certificate and wrong Avient site controls. The literal row-loss check against 12cb960f, validation with the pre-existing V-69 warning and 184 lab and site tests passed. The five CSV exports and SQLite agree on 280 method definitions, 131 offers, 10 certificates, 332 scope listings and 100 equipment rows.

### Regional directory search · 20 December 2026

Local pass limited to 87 explicit scope entries on five certificates. Verify operator, exact premises, material, edition and test limits. Preserve all service and site rows. Keep supplier access unknown for scope-only records. Compare the previous exports and replay the five originals against the recorded addresses. Test misassignment to a nearby plant and loss of the method restriction.

The Ohio search on A2LA returned 202 directory rows. ANAB returned 123, of which 118 carried an Ohio address. These totals include calibration and other fields. Town searches covered all 18 counties. A town hit alone cannot assign a county or demonstrate testing.

Added 26 composite entries in Ashtabula (1280.01), 13 rubber entries in Burton (0121.01), 17 pressure-sensitive tape entries at 250 Chester Street, Building 6 in Painesville (L2154), one plastic film thickness entry in Streetsboro (AT-2706, ASTM F963-23 section 8.22 only), and 30 chemical entries in Akron (0255.02). The first two use the scope's address. The Ashtabula record already names the laboratory, certificate and street. EVD-424305 independently places HEXPOL at the Burton street. Both structured streets remain blank. Preserve the sibling sites, all other records and 11 earlier exclusions.

Excluded Smithers 6550.01 reference specifications because the document limits accreditation to listed properties. Do not transfer the Ravenna scope to Akron. Keep the Barberton location, Radici entity suffix and Brecksville street conflicts open. A scope listing alone gives no basis for a request link or outside access.

The named check passed twice against 55 original documents, including under optimized Python. Validation passed with the existing corpus warning. The literal loss check passed against 12cb960f. All 184 focused tests passed. The five local CSV and SQLite exports agree on 331 methods, 131 services, 15 certificates, 419 scope entries and 100 pieces of equipment. No public release.

### Commercial access and flexible packaging · 20 December 2026

Require an A2LA detail page for the exact certificate and premises. Keep availability on the certificate. Only a provider can establish a test offer or supply a request link. Check an advertised technique against its name and section before using an existing uncoded method. Preserve every earlier ID. Require the filtered view to agree with SQLite and reopen from its URL.

Nine directory documents match 11 of 15 certificates. Eight C1 certificates cover 249 scope entries at six sites. One C2 covers 26 and two C3 cover 26. Four have unknown availability across 118 entries. Three use another accreditor. The A2LA listing associated with Florida cannot establish commercial access in Westlake.

[Flex-Pack Engineering](https://www.flexpackeng.com/astm-iso-testing-services/) invites customer quotes by phone and names five analytical services recorded in LTO-000132 through LTO-000136. The company offers DSC, TGA, DMA, transmission FTIR and UV-Vis spectrophotometry. No method standard, certificate, service location or online request link follows. Its Uniontown office remains a separate fact.

The material filter matches selected words in the recorded material, including plurals. A distance filter uses approximate straight-line miles from a mapped lab and excludes unlocated services. ASTM D412, rubber, C1 and 25 miles from ARDL returned LSM-000002 and LSM-000019 after reload in Chrome and WebKit at widths of 320, 390 and 1366 pixels.

Local verification passed on the five tables. Run from the repository root with the shared store mounted.

```sh
python3 -B scripts/build_sqlite.py
python3 -IB tasks/lab-finder-2026-12-19/check.py --store "$ATLAS_STORE"
python3 -IBO tasks/lab-finder-2026-12-19/check.py --store "$ATLAS_STORE"
(cd scripts && python3 -B -m unittest test_lab_finder test_build_site)
python3 -B scripts/validate.py
python3 -B scripts/check_row_loss.py --base 12cb960f --literal
```

The replay checked 65 originals, rejected a changed commercial code, missing offer text and a different host, and checked withdrawal. All 186 focused tests passed. The general validator retained its unrelated V-69 historical corpus warning. Local SQLite and CSV releases match 331 methods, 136 offers, 15 certificates, 419 scope entries and 100 instruments. No public release.

## December 20 · Swagelok Center industry access

The [Case Western user information and rates](https://engineering.case.edu/research/centers/swagelok-surface-analysis-materials/user-information) name Thermo Apreo SEM, XRD and Keyence VHX-5000 Optical Microscope. The table lists an industry rate for each. External users need an agreement. EQP-000166 through EQP-000168 link to the university only. Its other lab programs and their addresses do not establish this lab’s location. No tests, certifications or quote links added. Replay the named check above with the extended input manifest. The check now also rejects a table with the industry header replaced.

## December 20 · Remaining named instruments on the Swagelok Center rate sheet

The [industry column](https://engineering.case.edu/research/centers/swagelok-surface-analysis-materials/user-information) supports nine more fee-for-service listings at Case Western, EQP-000169 through EQP-000177. The instrument name and hourly industry entry must share the same table row. Daily and weekly terms for the portable XRF describe the same device. No price or new test, program or site is inferred. The AFM remains one existing listing. Staff time, generic preparation and analysis charges do not identify instruments.

Section 3.7 supplies the fallback class. Consider specific terms for XPS, optical profilometry, portable XRF, sputter coating and sample polishing. Each fallback record names its device in its note. PHI TOF-SIMS uses mass spectrometry, the Helios uses SEM and the nanoindenter uses the hardness tester class.

## December 20 · University equipment

The [Kent State rates](https://www.kent.edu/amlci/rates) support two equipment listings for existing services. Neither creates another test. The [Walsh page](https://www.walsh.edu/cse.html) repeats the same IR microscope name. Count one listing and keep the stated IR designation. Flag light scattering, goniometry and infrared microscopy for vocabulary review under §3.7. The [Akron equipment list](https://www.uakron.edu/npic/testing/) names a nanoindenter and nanoscratch system. Leave its access terms open. These four program records, EQP-000178 through EQP-000181, add no site or accreditation.

## December 20 · Corrosion and weathering

Auto Technology certificate 2563.02 adds nine scope entries for Strongsville. The cyclic corrosion group on PDF page 2 explicitly includes GMW14872. The existing G85 service and its new scope listing remain separate. This pass cites the acetic acid salt spray listing only. It does not extend the service terms to every test on the certificate.

ACE certificate AT-2601 adds two Ravenna entries. Use PDF pages 12 and 13 for printed pages 11 and 12 because the certificate has a cover sheet. ISO 188 is limited to Method D. ISO 1431-1 lists static and dynamic strain testing. Keep the ambiguous Q-Lab textile code out.

LSM-000420 through LSM-000430 reuse three methods and add TST-000332 through TST-000339. The same two source PDFs remain in the manifest. No new offer, fee, request link or certificate follows from these entries. Compare the five tables to the saved sources with the named check. Confirm a printed page number in place of the ACE PDF page fails.

## December 20 · Manufacturer and other test standards

Compared the 15 saved scopes with the lab and code pairs in the local build. Added LSM-000431 through LSM-000523 against seven existing certificates. ARDL gained 41 entries on 0255.01 and six on 0255.02. Auto Technology and Smithers gained 16 each, ACE nine, Avient three and Avery Dennison two. The 93 entries cover 85 distinct codes. They reuse eight earlier definitions and add TST-000340 through TST-000416. No new offer, price, site, access claim or certificate.

The GMW scan found 31 distinct certificate and code pairs. One was already present and 17 were added. Ten Q-Lab references lack a Westlake designation. Two ARDL references appear in the material specification list that the scope explicitly excludes. Strongsville places GMW3235 Method A under salt spray while ARDL describes fogging. Leave the Strongsville entry open pending confirmation. Preserve the distinct named test groups on GMW3044, GMW4700 and GMW16443. ISO 9227 links to PDF page 1 and also cites the salt fog listing on page 4. The replay checks both pages. The certificate alone does not establish a service offer.

The named check above passed in both Python modes against 66 originals. The page substitution control failed as expected. Validation, keyed loss and 187 focused tests passed. The release database and CSVs agree on 416 method definitions, 523 scope entries, 136 offers, 15 certificates and 116 instruments. The saved codes do not cover every reference on the certificates.

## December 20 · Remaining scope references and Mentor weathering

Of 49 remaining certificate and code references, 17 directly identified a test at the named site. Added LSM-000524 through LSM-000540 at six existing certificates. Preserved the printed limits, including the two JIS salt spray section sets, the ACE discontinuous procedure and the ARDL water absorption annex. Left 32 references unresolved, including product specifications, mismatched test headings, withdrawn editions and truncated identifiers.

A2LA 4191.01 and its directory entry agree on Avery Dennison Corporation, 8080 Norton Parkway, Mentor, OH 44060. This is SITE-001318. The May 26 scope lists tests for adhesives and pressure sensitive films and labels. LAC-000016 and LSM-000541 through LSM-000560 cover selected ageing, exposure and environmental tests. The scope prints D1183 under heat and humidity. It counts once. C3 means normally unavailable. Painesville L2154, the Mentor site role, all service records and all request links stay unchanged.

The store check passed twice, including optimized Python, against 68 originals. The wrong page and wrong Avery location controls failed as intended. Validation, literal row loss against 12cb960f and 187 focused tests passed. The release CSVs and database agreed on 437 method definitions, 560 scope entries, 16 certificates at 14 sites, 136 service listings and 116 instruments. The usual V-69 website corpus check remains separate. Local build only.

## December 20 · Database release

The release uses the public Lab Finder pilot at 12cb960f as its baseline. The five input tables match the initial research baseline byte for byte. The release adds 412 method definitions, 121 service listings, 14 certificates, 542 scope entries and 28 equipment rows. It preserves all prior IDs. The new fields store 61 service request links and 12 dated commercial codes on certificates. The site build uses these records directly. The separate design comparison, conference pilot and click tracking stay outside this release.

To repeat the source check, run `python3 -B scripts/build_sqlite.py` and then `python3 -IB tasks/lab-finder-2026-12-19/check.py --store "$ATLAS_STORE"` with access to the pinned originals. Use `python3 -B scripts/build_pages.py` for the production rendering.

### December 20 · Certificate limits after production review

The first release candidate reproduced seven incorrect searches in both Chrome and WebKit on phone and desktop layouts. The ACE offer calls ASTM D7984 thermal conductivity. Certificate AT-2601 page 10 calls it thermal effusivity and specifies the C-Therm TCi instrument. LTO-000090 keeps the provider’s wording. LSM-000230 uses a separate method definition, TST-000438. The two sources disagree on the property. Confirm it with ACE before ordering.

Page 1 of certificate 1280.01 limits all 27 entries to fiber-reinforced thermoset composites, including ISO 527-1 on page 2. Page 1 of 0962.01 limits all 16 entries to plastics. LSM-000434 through LSM-000436 now carry that limit. The Erichsen and interior material restrictions remain. The check reads both headings and rejects the five prior assignments independently of the CSV hashes. The new definition brings the total to 438. There are still 394 distinct nonblank codes.
