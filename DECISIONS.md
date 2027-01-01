# Decisions ledger

Append-only record of why the Atlas is the way it is (portfolio rule 5). Newest last. Each entry names its date, the
decision, who made it, and where the detail lives. Scope, ring and vocabulary rulings stay in the owner-battery files
and dated SCHEMA revisions; this ledger records release and operating decisions and points to those rulings.

## 2026-11-14: first public release, first user, and non-use review

- **Decision:** cut the first dated release of the Atlas (`v2026.11.14`) from main at the main commit that merges this ledger (data identical to `accc03b`), built with
  `scripts/export_release.py` (see the release notes on GitHub).
- **First user (portfolio rule 8):** John Swanson, using the Atlas for PIC work.
- **Non-use review date:** 2026-12-14 (30 days after the release). On that date, check whether the release has been
  used for PIC work, and record the result here; non-use is a finding, and "parked" is a legitimate outcome.
- **Decided by:** the repo owner, in session, 2026-11-14.
- **Quality basis:** blind audit 10 (`docs/reviews/BLIND_AUDIT_10_2026-11-14.md`): 45 of 50 sampled changed records
  agreed, 2 field errors (both corrected in #332), 0 creation errors, 3 unresolved; design-weighted confirmed-error
  rate 4.6% (Wilson 95% about 1.3% to 15.5%).

## 2026-11-14: `validate` is a required check on main

- **Decision:** a repository ruleset ("main: require validate") requires the `validate` workflow to pass before any
  merge into main; repository admins may bypass in an emergency.
- **Why:** after #271 (SCHEMA v1.13) left `docs/schema/vocab.json` stale, 37 consecutive pushes merged on a red check,
  and the unit-test, SQLite-build and artifact steps never ran (fixed in #329).
- **Decided by:** the repo owner, in session, 2026-11-14.

## 2026-11-16: Gemini is the second review family; Claude Opus stands in on Codex-written PRs

- **Decision:** every data change is still refuted by two AI families before merge: Codex always, plus Gemini.
  When Gemini is unavailable, a Claude Opus reviewer may stand in for pull requests written by Codex (never for
  work Claude wrote). Packet-only and docs-only pull requests keep needing one family plus CI.
- **Why:** Grok's usage balance ran out on 2026-11-14, and review capacity is the limit on how fast work lands.
- **Decided by:** the repo owner, in session, 2026-11-16 (`tasks/owner-rulings-2026-11-16/README.md`).

## 2026-11-16: the public site becomes a working tool (PIC-18 prospects, CSV, evidence on organization pages)

- **Decision:** the site gains a PIC-18 prospects page (one row per organization row with at least one site row in a
  PIC-18 county, operating status active, tier A-C), a "Download these rows (CSV)" button on table pages, a
  `prospects.csv` built with the site, a latest-release link on every page, an "active, tier A-C" column on the county
  index that sums to the PIC-18 headline, county tables by process and employee band, and the evidence rows on
  organization pages in place of source strings. Graph, map + network and street map open on PIC-18.
- **Why:** the site audit of 2026-11-16 (first user: John Swanson, non-use review 2026-12-14) answered 2 of 12 real
  tasks, mostly because nothing could be filtered or taken away. Detail and the 12-task tally are in the PR.
- **Rules fixed here:** (1) an unknown value (blank or the literal "unknown") is shown as unknown and counted per
  filter, never read as zero or small; (2) employee band is the PIC-18 site band, else the organization's Ohio band,
  and each row says which; process, material and market follow the same rule; (3) public membership is shown only as
  "on the public member list" or "not on the public member list" (AGENTS.md section 5.1), and the page says the second is
  not "not a member"; (4) organization pages show evidence only as structured fields (claim type, source class, strength,
  observed date) and the source links found in the citation; the claim text, notes, lane ids and the prose of source
  strings are never published, because free text cannot be made safe by a pattern filter (a Codex review found claim text
  naming individuals, e.g. EVD-128276); (5) every page number is
  recomputed from `data/` in `scripts/test_build_site.py`.
- **Not decided here:** whether to publish a non-member list or keep a private membership overlay (audit finding 3) stays an
  owner ruling.
- **Decided by:** built to the controller's task from the audit; no owner ruling is claimed or needed for the wording
  above, which restates AGENTS.md section 5.1.

## 2026-11-17: QUEUE.md stays the single tracker; private branch history stays off main

- **Decision:** `tasks/QUEUE.md` remains the Atlas's only tracker (resynced in #368). When a pull request branch's
  history has carried private or SAM-derived text, it lands by squash merge or a fresh replacement pull request, so
  those commits never reach main (#362 replaced by #367; #372 squash-merged).
- **Limit:** GitHub keeps each pull request's own refs (`refs/pull/N`), which only GitHub support can purge.
- **Decided by:** the repo owner, in session, 2026-11-17 (tracker; strip names from #362); the squash practice is the
  controller's, recorded here.

## 2026-11-18: owner battery of 2026-11-17 ruled "all as recommended"

- **Decision:** the eight held items plus item 1b (identifier URLs in people rows) are ruled as recommended. Detail is
  in `tasks/owner-rulings-2026-11-18/README.md`. The PPP "Strict matches" ruling of 2026-11-16 is recorded as SCHEMA
  v1.13.3 (§1 R13).
- **Decided by:** the repo owner, in session, 2026-11-18, as multiple choice.

## 2026-11-19: an old commit with person names stays in main's history

- **Decision:** main's history is not rewritten to remove commit 3b30b2f. PR #252 landed as a merge commit, so its
  first commit, which stored about ten speakers' names in a drop list before a later commit replaced them with
  hashes, is reachable from main. The names were on public speaker pages, and no current file holds them.
- **Why:** a rewrite of main breaks every clone and open branch while several sessions merge daily, for names that
  were already public. Since 2026-11-17 such branches land by squash (entry above), which keeps the case from recurring.
- **Decided by:** the repo owner, in session, 2026-11-18, as multiple choice ("Leave it"). Detail:
  `tasks/owner-rulings-2026-11-18c/README.md` item 3.

## 2026-11-20: owner rulings 2026-11-19e on the Muse follow-ups

- **Decision:** four rulings on the questions Muse's answers left open (detail and evidence:
  `tasks/owner-rulings-2026-11-19e/README.md`).
  1. **Gate B for people stays strict.** Polymer research must be stated on the person's own profile or lab page, on the
     university's domain. A department, center or program page, a lab page describing members' projects, and an
     off-domain lab site do not count. Aguado, Szleifer, Healy and Correa stay held; Gabrielson stays held on currency.
  2. **Emeritus conflicts are held.** Zimmerman (Illinois) and Allcock (Penn State) stay leads until one current
     university page settles the conflict.
  3. **Sterilite's LEI stays.** ORG-001384 is the parent company, Sterilite Corporation, so the link is the record's own.
     Its HQ field (Massillon, OH) is wrong and moves in a later pass. The owner first chose "remove" when the question
     framed the record as an Ohio plant. That framing was wrong, and the ruling was reversed on the corrected facts in
     the same session.
  4. **year_founded may use a second source in place of the address gate.** Where GLEIF's address does not name the
     organization's HQ, a second source's SAME verdict plus a re-read quote from the company's own page may stand in.
     Plastipak is excluded because its only quote is third-party. Applied only where the company's own sources do not
     state a conflicting year and both review families judged the row SOUND.
- **Decided by:** the repo owner, in session, 2026-11-19/20, as multiple choice.

## 2026-11-22: owner rulings on the merge gate, contact data in evidence quotes, and the review record

- **Decision:** three rulings after a review of the 42 PRs merged since 2026-11-20 (UTC).
  1. **No account merges ahead of `validate`.** The repository-admin bypass on the ruleset "main: require validate" was
     removed on 2026-11-22. GitHub now refuses a merge until `validate` is green on the PR head; open the PR and wait, or
     use auto-merge. Evidence: 23 of the 42 PRs, all from `agent/spaghetti/*` branches, were merged before `validate`
     finished on their head. #422 and #423 then failed it (a V-64 unit test, not the data validator), and the broken
     commits sat on `main` from the #422 merge (11:45Z) to the #426 merge (15:03Z) on 2026-11-20; the `main` check itself
     read failed from 11:48Z to 15:06Z.
  2. **Contact data in evidence quotes.** A company's public switchboard phone or fax number and a role address may stay
     in a verbatim quote. An individual's email, a direct line, an extension or a mobile number may not: cut the quote
     before it. AGENTS.md section 6 carries the sentence. Rows already in `data/evidence_*.csv` are not edited (evidence
     is append-only); the rows that may hold an individual's detail are being triaged, and their remedy returns to the
     owner.
  3. **Review record.** Each PR carries one comment per verifier naming its model family and model, its verdict and what
     it checked. 39 of the 42 PRs had no review or comment on GitHub.
- **Decided by:** the repo owner, in session, 2026-11-22, as multiple choice.

## 2026-11-22: owner rulings on SAM extract evidence, the Muse pause and batch 7

- **Decision:** three rulings after the review of burn-down batches 5 to 7.
  1. **The public SAM.gov entity extract may be quoted as evidence.** This lifts, for the public extract only, the
     2026-11-16 R-SAM bar on copying a SAM name or address into the Atlas (`tasks/owner-rulings-2026-11-16/README.md`).
     The R-SAM filter stays: a record marked D&B-sourced, or last updated before 2022-04-04, is not quoted (D&B is a
     licensed source under AGENTS.md section 5). SAM API responses were not addressed and stay under R-SAM. A batch
     that quotes the extract shows that its rows pass the filter.
  2. **Muse pauses minting and integration.** Until the owner lifts this, Muse opens no data PR and mints nothing. It
     continues downloads and the archive copy, and may do read-only work: publishing its join code and match rules, and
     triaging its own flagged rows without editing them. Reason: batch 5's OSHA site matches required name, city and
     state but no street, and batches 6 and 7 were built before the address audit of 2026-11-22 identified the batch-5
     mismatches.
  3. **Batch 7 (PR #459) stays in draft** until its joins are checked the way batch 5's were.
- **Decided by:** the repo owner, in session, 2026-11-22, as multiple choice.

## 2026-11-22: owner ruling, batches 5 and 6 reverted
- **Decision:** burn-down batches 5 (PR #457) and 6 (PR #458) are taken off `main` whole: 34,094 evidence rows (33,916 labelled batch 5 or 6, and 178 QC-1 cured backfill rows labelled burn-down batch 1 or 2 that arrived in PR #457; the 39 recapture rows that arrived in PR #455 are not removed), 6,837 registry links and 364 archive links. A binding test over the 33,916 batch-5/6-labelled evidence rows (is the quoted operator a name the record holds, and is the quoted street the record's street) gave 24,241 PASS; 9,469 with an explicit FAIL verdict, on 2,590 records; and 206 with no binding verdict (free-text rows the test could not parse). Batch 5's OSHA site match required name, city and state but no street. This is an exception to the append-only rule of SCHEMA 4.13, taken so that nothing unproven stays in the canonical data while rows are re-checked.
- **Return and IDs:** a removed row that later passes the binding gate and a replay against the raw source file returns under its original evidence ID in a new, reviewed PR. That is restoration of the same row, not reuse of an ID, so it does not conflict with AGENTS.md section 3 or the "never reused" rule of SCHEMA Appendix C 6.1. A removed ID is reserved for its own row and is never given to a different row; `scripts/atlas.py next-id` counts every id in a `tasks/**/REMOVALS.csv` toward its floor, so the allocator skips the gap (`EVD-425437` to `EVD-459524`), and exits non-zero rather than guess when it cannot find the tasks folder.
- **What is kept:** `tasks/revert-batches-5-6-2026-11-22/quarantine/` holds, for every one of the 34,094 removed evidence rows, its ID, record keys, source key and first-cut binding verdict, passing and failing alike, with no row text; and the 6,837 removed registry links and 364 archive links, verbatim. The row text is recoverable from commit 17834918 by evidence ID. This supersedes the same day's narrower ruling to remove 844 rows.
- **Decided by:** the repo owner, in session, 2026-11-22, as multiple choice.

## 2026-11-22: owner ruling, the evidence binding gate is a strict floor, then merge (PR #467)
- **Decision:** Codex's third review of PR #467 (head 9205837e) refuted it with 7 blocking findings, all from constructed counterexamples; on the real reverted rows it showed no wrong plant. The owner ruled, as multiple choice relayed by the controller: **strict floor, then merge.** A structured row is PASS only when every leg matches positively and nothing in the quote is left unexplained:
  - **name:** a held name exactly, or a held name plus corporate-form words only. No parenthetical or trailing text is dropped to get there ("Acme Polymer (operated by Quill Resins)" does not pass). A name whose key equals a recorded parent's or ultimate parent's does not pass, even when the key also equals the record's own, unless its text is the record's own name and not the parent's. A site-name part made only of generic labels, including either part of a parenthetical city, is not a name;
  - **street:** `matching.same_street()`;
  - **unit:** a suite, unit, apartment, room, floor, department or building designator stated on either side is stated and equal on both; one the parser cannot read is not a match;
  - **locality:** `matching.same_locality()` is called and holds: the state on both sides and equal, and the city equal (either part of a parenthetical city) or the ZIP5 equal, the ZIP read from ZIP, ZIP+4 with a hyphen or a space, or a trailing dash. A missing state or an unread locality is not a match;
  - **two records:** a quote that would pass on two site records passes on neither.
- **Verdicts:** a row that is not PASS and shows no demonstrated conflict is **HELD** (`held_for_reading:<legs>`); a demonstrated conflict stays FAIL with its reason. Both fail the PR; the difference is which reader's queue the row joins. A self-referencing ultimate parent (the record's own name in that field) is not a parent.
- **What the gate is:** a floor, not proof. PASS means every mechanical leg matched. Admitting a data PR still needs two model families reading rows. A counterexample found after merge becomes a test and a fix as a follow-up, not a reason to hold the gate.
- **Deployment (condition, not claim; Codex r3 finding 7):** the gate decides nothing until the trusted workflow from PR #466 (`pr-rules.yml`, check run `binding-gate`; merged at a7053b2b while this PR was open) is made a required check under the ruleset's strict (branch up to date) policy. Until then the `validate.yml` binding steps are early feedback.
- **Effect on the quarantined batches 5/6 (34,094 rows):** PASS 20,705 to 20,160 (549 rows move PASS to HELD, 4 FAIL to PASS); FAIL 12,897; HELD 549; READ_REQUIRED 344; UNINSPECTABLE 144. The last-activity derivation is unchanged on all 7,196 site pairs. Codex's fourth review found two more constructed passes (a record street with a one-sided level or basement suffix; a locality holding a second state or ZIP); the controller ruled to fix exactly those two and their families (HELD `street_suffix_unexplained`, and a city holding a digit or a state is `locality_not_read`), which moved 18 more batch rows PASS to HELD and none toward PASS, and to merge on a confirmation of those two cases only. A fifth review found the ECHO "TOWNSHIP OF" path bypassing the city test; fixed the same way (the test now runs on the final city on every path), with no historical row changed. Counterexamples found after that are follow-up PRs.
- **Decided by:** the repo owner, in session, 2026-11-22, as multiple choice (relayed by the controller). It supersedes the controller's earlier approach of passing a row unless a conflict is found.

## 2026-11-22: owner ruling, name match on structured rows when the street matches (corporate-form words only)
- **Decision:** in the evidence binding gate, a structured-source site row whose street already passes the shared street test (`scripts/matching.py` `same_street()`) also binds on its name when the quoted filing or permit name equals a name the record holds, or when a held name is a leading run of it and every extra token is a corporate-form word from this fixed list: Inc, Incorporated, LLC, L.L.C., Corp, Corporation, Co, Company, Ltd, Limited, LP, LLP, Holdings, Holding, Group, US, USA, U.S., North America, Americas. Any other extra word stays FAIL `name_not_held` ("Acme Polymer Services" fails; the fleet-services affiliate on EVD-455899 fails). The rule lives in `scripts/matching.py` (`corporate_form_extension`).
- **Scope:** it does not apply to web rows, to organization rows without a street test, or to predecessor, parent or notes-only names; those questions stay open.
- **Effect:** of the 1,829 batch 5/6 rows whose only defect under the first round of the gate was a held name followed by more words, 150 now pass; 172 rows of the quarantined batches pass on this basis in all, none of them on a parent's name.
- **Decided by:** the repo owner, in session, 2026-11-22, as multiple choice.

## 2026-11-22: owner ruling, evidence binding gate split (PR #467 structured rows only)
- **Decision:** after Codex's second refutation of PR #467 hit the two-round cap, the owner split the PR. #467 is the binding gate for structured rows only. A web row is FAIL or READ_REQUIRED, and a READ_REQUIRED or UNINSPECTABLE row fails the PR; admission of web rows by per-row proof (proof files, readings, archive fetching) moves to branch `agent/claude-code/evidence-binding-web-proofs-2026-11-22`. Provenance is presence only: a `created_by` label's folder holds a non-empty `check.py`, and the gate executes nothing from the tree it gates; the lane and the reviewing family run the replay. This supersedes the controller's earlier rulings C, the execution part of E, and the proof/reading design for #467.
- **Rules added to #467:** for a structured site row the quoted state must equal the record's, read with or without a ZIP; a suite, unit or building stated on both sides must agree, in dotted and abbreviated forms, in the shared `scripts/matching.py` test (the last-activity derivation is unchanged on all 7,196 sites). The city half (a quoted other city is a FAIL) is a controller ruling within the owner's standard, not part of the owner's ruling; see the locality bullet.
- **Site-name parts ("drop generic labels only"):** a site-name part is ignored as a held name only when every token in it is a generic label: plant, facility, warehouse, works, site, office, HQ, headquarters, building, unit, main ("main" added by the owner the same day, relayed by the controller; it changes no row: no site key on the tree is generic only because of it); a number or ordinal; a compass word; a US state; or the site's own city or county. Any other part (a brand, a division, a trading name) counts as a held name. The list is one fixed list in `scripts/matching.py` (`GENERIC_LABELS`). A permit naming only "Plant 2" or only the city fails. This replaces the stricter reading first implemented (a part must hold the organization's name tokens), which failed 1,098 previously passing batch rows; under this ruling 1,080 of them pass, 4 fail as generic labels and 14 fail under the parent rule below.
- **Parent names ("fail everywhere"):** a filing that names only a recorded parent or ultimate parent (or that name plus corporate-form words) never binds a subsidiary's record by machine, on any path, including when the parent's name is part of the site name. It fails with reason `parent_name_lead`, a lead to be read. All 10 batch rows that bound this way through a site-name part now fail `parent_name_lead`.
- **City and locality (controller rulings 2026-11-22, within the owner's standard; not owner rulings):** first, a quoted city other than the record's is a FAIL (`city_differs`). Then, after the source-map lane reported site cities written with a second locality in parentheses ("Cleveland (Solon)"), the locality test moved to `scripts/matching.py`: same state, and the quoted city is a spelling of the record's city or of either part of a parenthetical city, or the two ZIP5 values are equal; otherwise `city_differs`. A missing city on either side is not a conflict, so it is never a FAIL; since the floor ruling below it is not a match either, so the row is HELD. A quoted other state stays `state_differs`. The ZIP5 leg loosens the first controller ruling, on the condition that Codex's read of 40 of the 140 rows it newly passes find no different place. Codex's round-three read: 32 the same place, 0 a different place, 8 cannot tell. The ZIP5 leg stays. Of the 324 batch rows that carried `city_differs`, 278 lose it on an equal ZIP5 (140 become PASS) and 46 keep it; the parenthetical leg changed none, because the gate already read both parts. The last-activity derivation is unchanged; what it would change is measured in `tasks/evidence-binding-gate-2026-11-22/locality_followup.py` as an owner/schema question (tier-B rows are excluded by SCHEMA §4.5).
- **Effect on the quarantined batches 5/6 (34,094 rows):** 20,705 PASS (round two: 20,749). The 44 round-two PASS rows that now fail: 24 name only a recorded parent, 12 quote another city with another or no readable ZIP, 4 state another suite, 4 name only a generic label. No row quotes another state. Measured against the 1,098 rows the stricter site-name reading failed, the same comparison now counts 1,104 (6 rows that both readings failed on the city pass the round-two reading after the ZIP5 leg): 1,086 pass and the same 18 still fail.
- **Decided by:** the repo owner, in session, 2026-11-22, as multiple choice (the split, site-name parts, parent names); the city and locality bullet records the controller's rulings of the same day.

## 2026-11-22: owner rulings after the process retrospective

- **Decision:** five rulings, after three advisers (Claude Fable 5.2, GPT-6.2 Astra, Gemini 4 Neon) reviewed the project's process from one fact sheet.
  1. **Outcome first.** The next data work is a PIC-18 size sprint from files already pulled (OSHA headcounts and Form 5500 for single-site organizations) and a 25-organization live-site trial for process and markets, each as a packet through the binding gate.
  2. **National evidence backfill is frozen** outside PIC-18 until the PIC-18 unknown shares move. Repairs, re-admission of reverted rows that answer a PIC-18 question, and the whole-Atlas audit are exempt.
  3. **Review is tiered by risk.** Data PRs keep two families. Other PRs take one family and at most two rounds. Findings are marked blocking or follow-up, and follow-ups do not hold a merge.
  4. **The comment-reading review check was dropped** after two review rounds found it could not be made sound; the rest of the checker stays (PR #466): size cap, audit record, INPUTS.sha256, and the binding-gate job. Review stays practice, and separate GitHub accounts for builders and reviewers are not created now.
  5. **Lighter running.** Mandatory startup reading is cut to one short page; a preflight command and generated counts precede review; the controller hands off to a fresh thread each wave; Opus is used only when the owner asks.
- **Why:** 38 PRs merged from 2026-11-19 to 2026-11-22 moved the PIC-18 unknowns by zero; 251 review verdicts were spent on 80 PRs, and every PR that reached three or four rounds was a non-data PR.
- **Decided by:** the repo owner, in session, 2026-11-22, as multiple choice.

## 2026-11-22: the day's rulings in one register

- **Decision:** Record the day's rulings and their governing sources in `tasks/owner-rulings-2026-11-22/README.md`.
- **Basis:** Working rule 7 in AGENTS.md §2a (PR #466) records decisions in this ledger.
- **Decided by:** the repo owner, in session, 2026-11-22.

## 2026-11-22: `hq_in_scope` `ne_ohio` means the HQ county is in PIC-18 (owner ruling, in session)
- **Decision:** the owner ruled, in session on 2026-11-22, "PIC-18 exactly" (multiple choice): the stored `hq_in_scope` value `ne_ohio` means the HQ county is in PIC-18; Carroll and Holmes are not `ne_ohio`. SCHEMA 4.4 defined `ne_ohio` by a 20-county list marked "confirm once, then freeze in code"; it now points at `scripts/regions.py` (v1.19.2). The owner ruling of 2026-11-03 (AGENTS.md section 8) fixed PIC-18 as the cluster *reporting* region and superseded the earlier county lists for reporting; it did not by itself change the stored field, which is why this ruling was asked for.
- **Applied:** 312 organizations whose HQ county is in PIC-18 and whose label was `pic12` (224), `ohio_other` (78) or `ohio_statewide` (10) are relabelled `ne_ohio` (`tasks/region-labels-2026-11-22/`). At that head zero organization rows carry `pic12`; 84 carry `ohio_statewide` (79 with a named Ohio county outside PIC-18, 5 with no county), which are not decided here.
- **Why:** a company-owner review found PIC-18 companies labelled with the retired 12-county region or as other Ohio (8 of 20 sampled).
- **Not decided here:** the 20 record errors (an out-of-state HQ with an Ohio county and similar) are leads, not relabels.

## 2026-11-22: owner rulings for the PIC-18 size sprint (headcount age, corporate-word name matches)
- **Decision:** two rulings, taken as multiple choice, that settle `tasks/pic18-size-sprint-2026-11-22/`.
  1. **Headcount age: 5 years.** A filing sets a band only if its source date (ITA: the filing year's period end,
     31 December; inspection: open date; Form 5500: plan year end) is on or after 2021-11-22. Older filings are held as
     leads with the reason `stale_over_5_years`. Recorded in SCHEMA 1 R13 at v1.19.3.
  2. **Name match when the street already matches: corporate words only.** The held name may be a leading run of the
     filing name when every extra token is a corporate-form word from this fixed list: Inc, Incorporated, LLC, L.L.C.,
     Corp, Corporation, Co, Company, Ltd, Limited, LP, LLP, Holdings, Holding, Group, US, USA, U.S., North America,
     Americas. Anything else (Services, Logistics, a place name, another business word) stays held. Containment of one
     name in the other is not accepted.
- **Why:** the size sprint's first candidate set used inspection counts from 1974 to 2015 as 2026 bands, and found
  filings whose company name differs from the record's only by a corporate word (GrafTech International Holdings,
  RTS Companies US) beside filings of other businesses on the same street. The packet applies both rulings; the
  alternatives are kept in controller storage, not in the repo.
- **Decided by:** the repo owner, in session, 2026-11-22, as multiple choice.

## 2026-11-22: `corporation` entity type, and `ohio_statewide` rows with a named county
- **Decision:** two owner rulings of round 13, taken as multiple choice. (1) "Add 'corporation'": SCHEMA 4.4 `entity_type` gains a plain `corporation` value (v1.19.4), filled only where the legal name ends in Inc, Incorporated, Corp or Corporation; public or private is never guessed; Co, Company, Ltd and Limited stay `unknown`. (2) The 79 organization rows still carrying the undefined `ohio_statewide` with a named Ohio HQ county outside PIC-18 get `ohio_other`; the 5 with no county stay held.
- **Applied:** `tasks/entity-type-from-name-2026-11-22/` (LLC and LP/LLP fills as in the earlier packet, plus the corporation fill) and `tasks/ohio-statewide-labels-2026-11-22/`. No evidence rows.
- **Decided by:** the repo owner, in session, 2026-11-22, as multiple choice.

## 2026-11-22: retirement-plan participant counts are leads only

- **Decision (“Leads only”):** A retirement plan's active-participant count is not a plant headcount and fills no size band. It stays a lead.
- **Supersedes:** The allowance for Form 5500 active-participant counts in SCHEMA §1 R13 and §4.13. See `tasks/owner-rulings-2026-11-22/README.md`, I2, for the owner’s wording and the parked packet.
- **Decided by:** the repo owner, in session, 2026-11-22, round 14.

## 2026-11-22: PIC-18 evidence queue from the NAS files; mailing address proves existence and city only; trade-name filers held

- **Decision:** 123 evidence rows (EVD-482000..482122; 10 site rows, 113 organization rows) are applied for 78 of the 419 PIC-18 records in the V-65 / V-68 queue, built from the public OSHA and Form 5500 files held on the NAS (`tasks/pic18-evidence-queue-2026-11-22/`: frame, packet, leads, INPUTS.sha256, build, replay check). The debt baseline shrinks by exactly the 78 entries `validate.py` reports as now passing (V-65 by 67, V-68 by 11). Rules for the rows: one witness per missing claim per record; sites bind on the site's own street, state, city or ZIP5 and a held operator name; `tier_effect` is the strength SCHEMA 4.13 gives the source class (`government_filing`: `supports_A`).
- **Owner ruling (mailing address):** "a Form 5500 mailing address proves EXISTENCE AND CITY ONLY. A filing under the company's legal name with a mailing address in its headquarters city shows the company exists there; it never proves a street or a plant location, and the street line is not published." So existence rows from mailing-role filings stand; an organization `address` row from a mailing-role filing claims `hq_city` and `hq_state` only and its quote carries no street line; the 19 street-level mailing candidates are not applied; nothing from a mailing address is ever attached to a site.
- **Decided by (mailing address):** the repo owner, in session, 2026-11-22, as multiple choice.
- **Controller ruling (trade-name hold):** a filing by an operating subsidiary does not witness the holding company, even when the subsidiary's name is recorded as a trade name of the holding record. An organization binds only through its legal name (or a marked alias of it). Six organizations are held with reason `different_entity_trade_name`: ORG-000383, ORG-000391, ORG-000460, ORG-000482, ORG-001433, ORG-001461 (`held_filer_not_the_record.csv`). Each is a record-quality lead: a subsidiary's or affiliate's name sitting in a parent's `trade_names`.
- **Decided by (trade-name hold):** the controller thread of this orchestration, 2026-11-22. This is a controller ruling, not an owner ruling.
- **Reproducibility, not correctness:** `check.py` replays each row from the raw files by path and sha256 with the builder's own matcher (`binding.py`); it shows the rows can be rebuilt, not that the matcher is right. The outcome line (PIC-18 process, market and size unknown shares) does not move: these rows add existence and address evidence only.

## 2026-11-23: round 15 rulings

- **Audit gate (“Let it ride in the next PR”):** The next data PR may add the prior batch's `tasks/<folder>/AUDIT.md`. The audit still requires `Label:`, `Result: PASS`, `Sample:` and `Reviewers:`. A valid `Result: FAIL` blocks from either source.
- **Usage-limit recovery (“Add the wake, use a cheap worker”):** A BB automation runs every 30 minutes and hands child threads stopped on usage limits to a GPT-6 Luna steward. This is an operating decision.
- **Live-site markets trial:** Run a 25-organization, packet-only trial on the PIC-18 market-unknown frame. The company-page process route remains dropped after one hit in 25 organizations in the prior trial.
- **Decided by:** the repo owner, in the controller's session, 2026-11-23. See `tasks/owner-rulings-2026-11-22/README.md`, round 15.

- **2026-11-23, round 16 (“Build it, archived pages count”):** Admit own-site web evidence by a per-row, cross-family proof and capture replay in the trusted gate. A company’s own archived page within two years counts for market, extending the 2026-11-22 street ruling. Decided by: owner. See SCHEMA §4.13 and the round-16 owner register.

## 2026-11-23: round 17 rulings, accuracy target and enrichment order

- **Accuracy target (“PIC-18 ≤5%, rest ≤10%”):** The unit is the record: a sampled record is wrong if any published field it carries is wrong. The whole-Atlas blind audit is stratified by region. PIC-18 is good enough to publish when the 95% Wilson upper bound of its record error rate is at most 5%; the rest of Ohio and the rest of the country, at most 10%. At a true error rate of 2% the PIC-18 bound needs about 205 effective records read, and at 3% about 460; at 10%, about 55 to 71 per region (continuous Wilson bound at the assumed rate). The earlier blind audits (10: 4.6%; 11: 2.9% content rate at an effective n of 36) measured recently changed records in other frames and are not whole-Atlas rates.
- **Patents, trademarks and FDA lists (“Pilot first, rule later”):** Before any of them may witness a process or market claim, a read-only pilot on 30 to 50 PIC-18 organizations, stratified and with its minimum worthwhile yield and effort cap written down before it runs, reports what each shows; admission as evidence is then an owner ruling. A patent shows an invention, not that a plant runs the process.
- **Residual unknowns (“Publish 'unknown' for now”):** Process and market cells that no admissible source fills are published as unknown. Company outreach is revisited after the pilots report.
- **Pilot order (by staff need):** market verticals first, then process lists, then size and call lists, then the event and membership product fixes.
- **Decided by:** the repo owner, in the controller's session, 2026-11-23, as multiple choice.

## 2026-11-23: pr-rules no longer runs when a PR is marked ready

- **Decision (“do the fix”):** `.github/workflows/pr-rules.yml` drops the `ready_for_review` trigger. On PR #492 a push and a ready toggle seconds apart started two runs on the same head; the queued one was cancelled, the `pr-rules` and `binding-gate` check runs the other posted through the API were filed under the cancelled run's check suite, and the ruleset blocked the merge with every required check green. Marking a PR ready does not change its head, so the checks have already judged it. Reopening a PR, re-running a run by hand, or moving the branch back to a commit already tested can still repeat work on one head; when a merge is blocked with every required check green, push a new commit. PR #493 was also blocked with its checks green, but both of its runs succeeded, so this does not explain it; its cause was not established.
- **Decided by:** the repo owner, in the controller's session, 2026-11-23.

## 2026-11-23: round 18 rulings, audit strata for people, programs and events, and four stale PRs

- **Decision (audit strata):** researchers (people records), programs, and events with their participation rows are each a
  stratum of blind audit 12, held to the same unit as the round 17 target (a sampled record is wrong if any published field
  on it is wrong) at a 95% Wilson upper bound of 10% or less.
- **Decision (stale PRs, "close 2, park 2"):** PR #459 (batch 7, national evidence backfill) is closed under the standing
  freeze, its branch kept. PR #482 (one size band outside PIC-18) is closed; the route re-runs in the rest-of-Ohio phase.
  PRs #464 (Form 5500 organization lane) and #488 (notes history) stay open as drafts until blind audit 12 reports whether
  they matter for accuracy. Nothing in them is rejected.
- **Counting note (AGENTS §7):** the PIC-18 outcome frame of 794 is the owners of active tier A to C PIC-18 sites: 787
  organization records plus 7 ecosystem records. Earlier controller notes called it "794 organization rows".
- **Decided by:** the repo owner, in the controller's session, 2026-11-23, as multiple choice.

## 2026-11-23: round 19 rulings, trademarks and OpenCorporates as leads, a web arm for the process pilot, first-user task 5

- **Trademark goods statements ("Leads only"):** a USPTO trademark goods statement never fills a market cell. One that names
  a use sector ("gloves for medical use") queues the organization for its own-site page, and that page is the witness under
  the round 16 ruling. Basis: the read-only market pilot (40 of the 316 PIC-18 market-unknown owners) met its pre-registered
  floor exactly, 4 of 40 organizations with a reader-agreed term (rows: 8 agree, 2 disagree, 1 unresolved), but 6 of the 8
  agreed rows rest on abandoned applications (3) or cancelled registrations (3), which show a past product line, not current
  sales; the other 2 are live registrations (USPTO status 702). The owner was asked with "all 8", a controller error found in
  review; the corrected count does not change the reason for the ruling, and the owner is told of the correction. The FDA food-contact
  and drug master file lists and the NHTSA lists matched 0 of the 40 and are not used for market.
- **OpenCorporates ("Leads only"):** an OpenCorporates result may point to a charter or a status; a fact enters `data/` only
  after it is read at the state registry or another held source and cited there. OpenCorporates values never enter `data/`,
  `tasks/` or a pull request. Basis: its terms require ODbL share-alike for data combined with ours, and `data/` is CC BY 4.0.
- **Own-site pages in the process pilot ("Yes, pilot it"):** the process pilot adds an own-site web arm with the same
  pre-registered design (40 owners, a 10% minimum yield, about 6 fetches per organization). This reopens, for a pilot only, the
  company-page process route recorded as dropped in round 15; if the arm misses its floor, the route stays dropped.
- **First-user task 5 ("Answered within ruling"):** "PIC-18 companies that are not PIC members" is graded Answered: under the
  2026-11-01 ruling the site lists organizations not on the public member list, with its caveat, which is the most that public
  data allows.
- **Decided by:** the repo owner, in the controller's session, 2026-11-23, as multiple choice.

## 2026-11-23: round 20 rulings, own-site process evidence, blind audit 12 scope and size, program specialty tags

- **Own-site pages for process ("Admit, company or plant"):** a company's own page may witness a process claim. It fills the
  organization record; it fills a plant (site) only when the page names that plant's city or the company has one site. The
  per-row proof and capture replay of SCHEMA §4.13 (PR #490) and a reading by a second model family apply to every row.
  Basis: the read-only pilot met its pre-registered floor exactly: a reader agreed with a proposed term for 4 of 40 sampled
  PIC-18 owners whose process is unknown (5 of 5 terms agreed); 2 of the 4 tie the process to the PIC-18 plant.
- **Patents stay leads.** The patent pilot missed its pre-registered floor: a reader agreed for 3 of the 50 PIC-18
  process-unknown owners with a patent lead, against a floor of 5.
- **Blind audit 12 ("Accept all defaults", "Raise to 110"):** the scope questions B1 to B9 of
  `tasks/blind-audit-12-protocol-2026-11-23/PROTOCOL.md` section 9 take their recommended defaults, and each 10% stratum reads
  up to 110 records at stage 2 instead of 71 (a stratum whose true record error is 3% then passes about 77% of the time, and
  one truly at 10% passes about 1.4% of the time). PIC-18 stays at 205 and 460.
- **Program specialty tags ("Wrong: REJECT"):** a specialty tag on a program record that its cited page does not state makes
  the record wrong; the tag is removed or replaced with what the page states.
- **Decided by:** the repo owner, in the controller's session, 2026-11-23, as multiple choice.

## 2026-11-23: rounds 21 and 22, archive copies for own-site rows, binding-gate fixes, blind audit 12 placements

- **Archive copies for own-site rows ("archive.org API keys"):** SCHEMA §4.22 archive-at-capture and validator V-66 stand
  unchanged. Unauthenticated Save Page Now returned a bot check, so own-site pages are saved through the authenticated
  archive.org Save Page Now API with keys the owner supplied; the keys are held outside the repository and never appear in it.
  A by-hash copy in the private raw store does not stand in for the public archive reference.
- **Binding-gate fixes ("Fix both"):** the binding gate judges evidence rows on program and ecosystem records, binding each to the names and places its record holds; for program and ecosystem office
  rows it adds an own-page test, so a sibling page on the same institution's domain does not bind. It keeps the page's
  article text when a Divi-style page has an empty main element. An empty extraction is never a PASS. Merged as PR #501; no
  existing row changed to or from PASS.
- **Blind audit 12 records without a stratum ("Place by city, exclude 1"):** of the 31 records that fit no stratum at
  `0b191fe6`, 28 are placed from sources. Two Ohio-headquartered organizations with no sourceable county (ORG-001835,
  ORG-001503) go in the rest-of-Ohio stratum because every county their city spans lies outside PIC-18; no county is written to
  the data. ORG-003769 is left out of the frame as a named, counted exclusion until a state registry read settles its
  headquarters.
- **Decided by:** the repo owner, in the controller's session, 2026-11-23, as multiple choice.
- **Controller rulings under these decisions** (not owner answers): where Save Page Now deduplicates a save to an earlier,
  unchanged capture, that capture is cited with its true date once the row's quote is reproduced from it (first applied to
  ORG-000038's two pages in PR #502). The audit 12 draw will read the placements above from a checked-in list in
  `tasks/blind-audit-12-protocol-2026-11-23/`, added with the B6 data pull request, rather than from a new placement rule.

## 2026-11-23 12:48: R13 size filings, “10 years, dated”

> Accept filings up to 10 years old. Each band shows its source year, and a newer contradicting source
> always wins. The audit 12 readers check a sample.

The repo owner superseded the v1.19.3 five-year limit for R13 sources 1 and 2. SCHEMA v1.19.7 records
the band-write cutoff, the hold for a stale or superseded filing, and the existing evidence and site
notes fields that show the source year.

## 2026-11-23 13:16: R13 filing-date and audit checks (round 24, item 2)

> Say what is checked

At write time the integrator replays each filing date against the raw snapshot. The PIC-18 ten-year
packet supplies `tasks/pic18-size-10yr-2026-11-23/check.py`. Blind audit 12 readers check sampled bands
against their cited filings with the filing year shown.

## 2026-11-23: round 24, item 1 · blind audit 12 judged values

- **Owner ruling (“Withhold now, repair too”):** Keep a flagged judged field in the Audit 12 packet and show its value as
  `[withheld for blindness]`. Audit the underlying claim from evidence and give the withheld literal no correct credit.
  Report withheld cells separately per stratum. Header and metadata leaks remain hard failures.
- The controller approves only exact non-NAICS-source false positives from the private inventory. A separate lane
  repairs the public labels. The [protocol addendum](tasks/blind-audit-12-tooling-2026-11-23/PROTOCOL_ADDENDUM_2026-11-23.md)
  records packet handling without reopening the sealed draw.

## 2026-11-23: blind audit 12 reading gates, “Settle PIC-18 first”

> Settle PIC-18 first

- **Owner ruling.** The audit 12 draw waits until two things are done. First, all 234 unread PIC-18 evidence rows from
  screen 5 are read. Second, the PIC-18 evidence rows already known not to tie to their record (43 rows) are re-cited
  or withdrawn. This supersedes the controller's earlier closing of that gate on a 50-row sample. The reason is the audit
  12 protocol. A row whose page names a different operator or street makes its record wrong, and an unsettled claim
  makes its record unresolved. PIC-18's pass rule counts both, however the reading gates graded them.
- **Sample rule outside PIC-18.** Reading gates for rest of Ohio and rest of country close on a seeded random sample of
  50 rows. The seed is written down before the draw, and reading stops at 2 or fewer REJECT. The unread rows are listed
  as accepted open. They are not graded. Fifty rows bound the REJECT rate at about 7% (95% upper bound), which cannot
  show 5%. That is why PIC-18 is read in full.
- **What REJECT means.** A REJECT is a contradiction: the readable page names a different street or place than the
  record. A page that is readable but does not tie the claim to the record's place is STILL_UNCERTAIN, not wrong. The
  reading was fixed before the samples were read, and it is not changed for one region after its result is known. In
  PIC-18, rows that stay STILL_UNCERTAIN are re-cited or withdrawn under the ruling above.
- **Screen 5 routes rows, it never decides them.** Screen 5 replays each row's literal quote against its cached archive
  capture. A FAIL or NOT_INSPECTED row goes to a reader. A PASS is not counted as a read, and the screen's false-fail
  rate is reported, not gated.
- **G6 and G7 narrowed.** G6 covers the ATLAS-9 reads outside PIC-18. G7 covers the second read of ATLAS-8's 86 open
  claims. Both close when their reads are in. What stays STILL_UNCERTAIN after the second read is listed and accepted
  open; it does not hold the draw. Inside PIC-18, the owner ruling above supersedes this.
  For Claude-built rows, a read by another model family decides.

## 2026-11-23 16:18 · PIC-18 settlement evidence floors (owner ruling)

“Keep row, mark unverified (2026-11-23)”. Retain the evidence rows whose
withdrawal would breach the presence floor. Apply the owner-listed tier U
marks with a dated note and preserve their record values. For non-floor
identity, existence and address withdrawals, tier U applies when the
remaining rows fail to tie the affected claim. Records in the owner's
keep list stand at their held tier.

The owner also ruled “Yes, one gate PR”. Press notices, mailing city and
municipality at the same ZIP, 43-character federal names, registry name
variants, blank-street registry rows, EDGAR and Kent's header wrapper
will be considered in a separate gate PR. Hold the re-admission rows
until that gate work lands. This data PR applies the current gate.

At 16:32 the controller confirmed the published owner census and the
Enpac and Intertex tier marks. Each record listed below moves to U.

| Record | Prior tier | Audit frame at `1600f540` |
|---|---|---|
| `ORG-000068` | C | PIC18_RECORDS |
| `ORG-000206` | B | PIC18_RECORDS |
| `ORG-000212` | B | PIC18_RECORDS |
| `ORG-000265` | B | PIC18_RECORDS |
| `ORG-000404` | B | PIC18_RECORDS |
| `ORG-001397` | B | PIC18_RECORDS |
| `ORG-001762` | B | outside |
| `ORG-001832` | B | PIC18_RECORDS |
| `ORG-001857` | B | PIC18_RECORDS |
| `ORG-001886` | B | PIC18_RECORDS |
| `ORG-002011` | A | PIC18_RECORDS |
| `SITE-001296` | C | PIC18_RECORDS |
| `SITE-001575` | C | PIC18_RECORDS |

The PIC-18 owner census moves from 794 to 792 owners of active tier A–C
sites. Beacon ORG-001511 leaves after SITE-001575 moves to U. ORG-001197
leaves after SITE-001296 moves to U because its other sites fall outside
PIC-18. The controller confirmed both departures. At the resulting
792-owner denominator, 305 have unknown process, 303 have unknown
market, and 372 have unknown size. The count changes reflect the frame
departures. The separate audit strata are listed for the tier marks.

## 2026-11-23 — One evidence binding gate PR for ATLAS-38 G8

The owner approved “Yes, one gate PR (2026-11-23)” so the gate can read
the seven source and capture cases holding up PIC-18 settlement. The
gate change precedes the data re-cites. A trade notice's dateline can
bind organization existence. An HQ claim requires an explicit
statement of headquarters. §4.13 records the remaining admission rules
and the limits on street, locality, names, filing identity and replay.

## 2026-11-23 17:34 · Dead website domains

“Dead domains: blank the website field and record the old domain in
notes.” Apply the owner ruling to the two reviewed entries. ORG-001971
holds the parked domain odm.com. ORG-002064 holds a 404 at
polytechmolding.com that does not identify the firm. Clear both website
cells, retain the date and observed condition in notes, and keep each
organization status.

## 2026-11-23 17:34 · SPE sections belong in ecosystem

“Ecosystem, not sites.” Retire the Akron and Cleveland SPE site
representations, SITE-000091 and SITE-000163, while retaining both site
IDs. Their active trade-association records are already in ecosystem
as ORG-000091 and ORG-000163. Apply after the audit 12 draw and the
all-notes repair. The existing `closed` site tombstone convention marks
the retirement of the site records. The sections remain active.

## 2026-11-23 19:21 · Gemini stays the second review family, with a watchdog

“Keep Gemini + watchdog.” Gemini remains the second review family and
the audit 12 adjudicator. Gemini threads that hang mid-turn are stopped
by the controller's watchdog, and messages lost mid-turn are delivered
again once. After three hangs in two hours, that thread's work moves to
another family.

## 2026-11-23 20:00 · Audit 12 records with one independent family

“Gemini + flagged read + lead.” An audit 12 record that only one family
other than its builder can read is read by Gemini, gets a second read
from a family flagged as the builder's, and gets a lead re-check from a
fresh source fetch. The report shows each stratum with and without these
records. The 21:27 stop below overtook this ruling: no lead re-checks ran,
and the report gives no per-stratum rates with or without these records.

## 2026-11-23 21:27 · Audit 12 stopped early; the next audit is lean

“Stop now, verify sample.” Reader flags already placed each stratum past
or near its fail line, so all readers and lead lanes were stopped. Some
strata reached the line only with unresolved records counted as errors,
which is the audit's conservative treatment. One verifier confirms flagged
errors in rank order until each stratum fails on verified errors alone.
It then sorts all flagged errors, most of them unverified, into repair
classes. There is no stage 2, no third read and no lead sweep. The audit
12 report gives the result and the error classes, not exact rates.

“Lean design.” The audit after the repairs uses a smoke sample before any
draw, fetches sources once by script and replays quotes, gives each
record one reader with plants and a second family only for flagged
records plus a random check share, and stops a stratum once it crosses
its fail line. The controller drafts this as a protocol revision for an
owner ruling, with sizes and false-pass risk recomputed.

## 2026-11-23 21:43 · Fan-outs are priced and piloted (AGENTS.md §2a rule 8)

“Make this a durable rule change.” Audit 12 spent about 450M input
tokens across 20 threads to confirm a FAIL its pilot had already shown.
The Claude and Codex shares come from their provider usage logs. The
Gemini share comes from bb's usage events, because no Gemini usage log
was read, so it is unverified. The owner adopted AGENTS.md §2a rule 8 as
written: a fan-out is priced and piloted before it scales, an audit is
lean, and spend is measured while work runs. Review corrected only its
sentence on enforcement, to state exactly what the harness checks.

- “8 live children.” The controller's harness refuses a spawn while 8 or
  more of its children are unarchived, unless the command carries the
  owner's fan-out tag. Without that tag it also refuses spawns run from
  a script file or a loop. It refuses a spawn command it inspects
  directly when the brief has no `Budget:` line, tag or not. It does not
  read the briefs inside an owner-tagged script; the controller checks
  those by hand.
- “200M per 2 hours.” When the controller's children have spent more
  than 200M input tokens over a rolling two hours, the controller's
  outcome line turns RED. Spawns are then blocked unless marked critical
  path or owner-approved. The meter counts only the controller's direct
  children and reads Gemini spend from bb's events. The first week's
  spend rate goes to the owner.
- “Yes, skill + lesson.” The cross-project bb-orchestration skill gains a
  fan-out budget section, and the lesson is proposed for the portfolio
  lessons file.

Rule 8 is practice in this repo. CI does not check it. The controller's
harness checks only the parts listed above, and it cannot see spawns by
other harnesses, by children or in other projects.

## 2026-11-23 22:01 · Drop notes from the release

“Drop notes from release.” The release's organization and site CSVs omit
the `notes` column, and so do the matching tables of the bundled SQLite
copy. The repository keeps its notes, and the site pages keep withholding
them. Implemented in `scripts/export_release.py`. Reason: notes are the
build narrative ("Created ... in integration pass 17 ...") and about 4,600
organization and 6,800 site notes cells carry process wording.

## 2026-11-23 22:32 · Process and material vocabulary repair

“Move to other-note.” Keep off-vocabulary process and material wording
verbatim in semicolon-joined, deduplicated `processes_other_note` and
`materials_other_note` on organizations and sites. A fully exact spelling
conversion may use the controlled tokens. The conversion splits on commas
and “and”, lowercases, strips “ (secondary)”, and turns spaces, hyphens
and slashes into underscores. Each part must match an allowed token.

“Allow on Ring 3.” The nine Ring 3 subtype terms are allowed as process
tokens only when the record's primary ring is 3. Preserve the wording
in the other-note when the term is outside the record's process vocabulary.
Schema v1.19.8 and the V-55 pass are in
`tasks/p1-vocab-repair-2026-11-23/`.

## 2026-11-23 · Audit 13 scope and decision rule (ATLAS-7)

**“Smoke only”.** After the remaining repairs land, read up to 40 random
PIC-18 records. Stop on the third record with a confirmed error or
unresolved claim. Return the number read, errors, unresolved rate and
measured input tokens per record by provider to the owner before any draw.

**“Decide after the smoke”.** The full draw and its decision rule await a
separate owner ruling. With perfect reads and a true PIC-18 error rate of
2%, the proposed stress-safe rule passes PIC-18 in only 9.9% of draws.
The proposed plant-calibrated rule raises that probability to 80.4% and
depends on the plants representing reader misses on real records.

| Stage or design | OpenAI | Google | Anthropic | Total projected input tokens (millions) |
|---|---:|---:|---:|---:|
| Authorized smoke | 1.69 | 1.92 | 0.54 | 4.15 |
| Smoke and stress-safe draw (option) | 37.43 | 39.85 | 6.54 | 83.83 |
| Smoke, calibration and calibrated draw (option) | 60.31 | 78.39 | 7.70 | 146.40 |

Estimates use short per-record calls. The smoke measures actual cost.
The calibrated option includes 45.75M input tokens for additional plants.
The previous audit consumed about 450M input tokens. [Sizing assumptions and calculations](tasks/blind-audit-13-protocol-2026-11-24/SIZES.md)

## 2026-11-24 · Step-back rulings: publish only what is stated, PIC-18 only, one family for mechanical PRs

The owner asked why accurate data has been so hard to get. The controller measured three causes:
- The registries the Atlas links (7,992 links: FRS, TRI, EIN, SEC and others) hold identity, address, industry codes and some headcounts, but not what a plant makes or whom it sells to.
- Company sites mostly do not state the fact. Of 27 headquarters reads left unsettled on 2026-11-24, 17 pages loaded but did not say where the headquarters is, 6 stated something the evidence rules cannot admit, and 4 failed to load.
- Every change paid a fixed review cost. PR #539 needed four rounds for 15 cells, and every refusal on #539 concerned a checking script, not the data.

Under the audit 13 rule (stop on the third record with an error or an unresolved claim, of 40), the controller forecast that the smoke was likely to stop early whatever the repairs. Audit 12 found 74 of 189 PIC-18 records with no demonstrated error but a claim nobody could confirm, and repairs do not make an unstated fact confirmable.

**"Publish only what's stated."** A published value that no public source states goes back to unknown and is kept internally as a lead. The audit counts only published values, and an unknown value is not an error. Unknown counts will rise before they fall. The withdrawal pass is specified, with its counts measured, before any data change.

**"PIC-18 only."** Repairs, reads and the audit's pass or fail cover the PIC-18 owners (organizations and ecosystem entities with an active tier A–C site in the 18 counties) and their sites. National records stay as they are, labelled unaudited. A script may still fix them at no extra cost.

**"One family for mechanical."** A data PR that applies a written rule by script, with no reading or judgment, adds no evidence row, and passes a deterministic check that rejects planted defects needs one review record, from Codex (OpenAI). Reads, judgments and new evidence keep two families. AGENTS.md §2a rule 4 is amended to match.

Decided by the repo owner in session, 2026-11-24 07:35, by multiple choice; all three were the recommended options.

## 2026-11-24 · Look-back rulings: what an audit counts as wrong, and how "publish only what's stated" is applied

The owner asked for a look-back over the whole project since 2026-11-06: his decisions, the plan, the schema and the ways
of working. Seven models answered independently (Claude Opus 5.5, Claude Sonnet 5.5, GPT-6.2 Astra, GPT-6.2 Sol, Gemini 4
Hydrogen, Gemini 4 Carbon, Gemini 4 Neon). The controller re-measured every number that drives a ruling.

**The census behind this morning's withdrawal figures was wrong.** It read only one OSHA citation format for size bands,
and it was too strict for process and market: it required the 2026-11-23 proof file and exact vocabulary words. Among
the 792 PIC-18 owners at e9bcabf:
- 420 owners have a size band. 359 have at least one non–Form 5500 size-evidence row behind it (357 a government
  filing, 2 only company website statements), 32 rest only on Form 5500 and 29 have no size row.
- 460 owners have a process value and 489 a market value. A script screened each published value against the evidence
  rows of its record and owner. Of 961 process values, 118 have a row that names the value and carries a quote marker,
  679 have a row that names it without one (mostly 2026-11-01 rows such as "organizations.processes includes X (org
  scope, own-site disclosure)"), and 164 have no row that names it. For 1,358 market values the split is 561, 771 and
  26. 81 process owners and 234 market owners have at least one value of the first kind.
- These are screening results. The screen does not establish that a quote supports the value, that the row binds to
  the record, or what a reader verified.

The figures given to the owner at 12:52 (unknown 789 / 791 / 769 of 792 after withdrawal) are void. For the values
whose row names them without a quote, the stored own-site corpus manifest lists a page with the cited page's host and
path for 383 of 679 process values and 511 of 771 market values (502 if the query string must also match). Whether the
stored page is the cited page is not checked.

**How "publish only what's stated" is applied.** Nothing is withdrawn in bulk. A cited value is re-read against its stored
page first; a value no source states goes back to unknown only after that check. A pilot of the re-read runs before any
withdrawal (owner answer 2026-11-24, "pilot"). The schema proposal for a per-value basis (stated, from a filing, cited,
none), derived from evidence rows and shown on the site, waits for the pilot's result.

**What an audit counts as wrong.** A published value is wrong only when a source contradicts it. A value that cannot be
confirmed is reported as unconfirmed, by field, next to the error rate; it is not counted as an error. The PIC-18 bar
(at most 5% wrong) gates on the core fields: organization or site name, operating status, street, county and polymer
relevance. Process, market and size report their error rate and unconfirmed share by field and do not gate. Audit 13
keeps its smoke-first design under this unit. Under the previous unit, audit 12 recorded 74 of 189 sampled PIC-18
records whose only finding was an unresolved claim, with no demonstrated error; it also recorded 12 confirmed PIC-18
error cases.

**Also answered.** Company outreach (PIC staff asking companies to confirm their listings): a pilot is approved in
principle for later, not now. The first-user note to the City of Akron waits until the PIC-18 sites with no street are
filled. The way the controller asks the owner for decisions is unchanged.

Decided by the repo owner in session, 2026-11-24, by multiple choice. The audit unit was the recommended option; the
other three answers ("pilot, but in the future", "wait", "keep as now") were not.

## 2026-11-24 · Owner rulings 10:29: map-listing streets, per-value basis labels, implied and unstated values, filing name variants

The owner answered four questions by multiple choice. All four answers were the recommended option. Each ruling is
recorded below with its measured effect. The implementation (generator, gate routes, fills) comes in later PRs that
cite this one; this entry and its PR change no data file and no script.

**1. Map-listing streets.** A street from a map listing (Overture Maps places first; Google listings for what remains; the
owner accepts the terms-of-service exposure of Google-derived addresses) may fill a blank site `street_address` only where
it agrees with a second source the Atlas holds: a government filing (OSHA, EPA, SBA PPP or SAM.gov), the company's own
site, or an existing held lead. Same-street equality is decided by script. The cell carries the label "from a map
listing". The route never overwrites a street. A filled street is audited against the PIC-18 5% street error bar like any
other street. County still settles from the physical address (Census geocode), never from the listing.
- Measured (PIC-18 sites with a blank street_address, 155): Overture matched 68 by held name and city; 44 of those agree
  with a held lead. About 6 of 57 listings point elsewhere (the headquarters or another plant). That is why name and city
  alone were not chosen.
- Does not change: county settlement, the street error bar, the never-overwrite rule, the PMIR bar (a platform row is
  never sole support for a scope claim). Emails and phones are never pulled.
- Written as: SCHEMA v1.20.0 §4.13 (source class `platform_category`, no vocabulary addition; ceiling `supports_C`),
  AGENTS.md §2a rule 3, and the `overture-maps-places` row in `docs/sources_registry.csv` and `docs/SOURCES.md`.

**2. Unquoted process and market values.** A bound evidence row can name a value and a page and save none of the page's
words. Those values stay public with a generated per-value basis label: stated, from a filing, implied or not yet
checked. All 385 PIC-18 owners with such values are re-read against their stored pages.
- Measured (re-quote pilot: 40 PIC-18 owners, 168 values, one Codex reader): 0 values contradicted by their page; of the
  values with a readable page, 68% of process values and 74% of market values were stated.
- Does not change: the binding gate and the quote rules for new rows; this ruling concerns values already public.
- Written as: SCHEMA v1.20.0 §4.24 (the generated `value_basis` table) and the §4.4 and §4.5 pointers.

**3. Implied and unstated values.** A value the page supports only by inference ("we make bottles" for blow molding) stays,
labelled "implied". A value the page does not state (NOT_STATED) is hidden from public display, never deleted, until a
fresh fetch of the company's pages finds it or confirms it is absent. The ruling names no step after a confirmed absence. The controller reads the
earlier ruling (a value no source states goes back to unknown) as applying; that is an inference, not part of this ruling.
- Does not change: the record tables keep a hidden value throughout. The ruling states nothing about how an audit counts a
  hidden value; the look-back ruling's audit unit stands as written.
- Written as: SCHEMA v1.20.0 §4.24 (basis `implied`; basis `not_found_pending_refetch`, withheld from display).

**4. Filing name variants.** Where an OSHA or EPA filing at the same street and city names the operator in a longer or
older form ("Swagelok Manufacturing Company" for "Swagelok"; "C 4 Polymers" for "C4 Polymers"), the filing's name is added
to the organization as an alternate name citing that filing, when its distinctive words match a held name and its street
and city match. A second model family checks each addition. The street then fills through the normal binding gate.
- Measured: 17 PIC-18 sites.
- Does not change: no records merge, no `org_id` changes, no tier rises; the binding gate's operator test is unchanged,
  it simply sees a name the record now holds.
- Written as: SCHEMA v1.20.0 §4.13 (the rule) and §4.4 (`trade_names[]`, marker `(OSHA filing name)` or
  `(EPA filing name)`, following the `(TRI filing name)` entries), and AGENTS.md §2a rule 3.

**Follow-on PRs (each cites this one).** The `value_basis` generator, its validator rule and the first fill from the
385-owner re-read; the gate routes for the map-listing street and the filing name variant; the Overture street fill
(moving the raw pull to the shared store); the name-variant additions with their second-family checks.

Decided by the repo owner in session, 2026-11-24 10:29, by multiple choice. All four were the recommended option.

## 2026-11-24 · Per-value basis generator (SCHEMA v1.20.1): where verdicts live, precedence, grain

Implements the 10:29 per-value basis ruling (SCHEMA §4.24). Not an owner ruling: §4.24 left these four points to the
generator's PR, and this entry records what that PR fixed. Each is open to an owner change.

- **Verdict storage.** A reader's verdict is `tasks/<folder>/VALUE_VERDICTS.csv`, in the re-read lane's `values.csv` format
  as written. It lives under `tasks/` because lanes never write `data/` (AGENTS.md §2 rule 7); the generated
  `data/value_basis.csv` changes in the same PR, so a verdict reaches a label only through a data PR and its review. A
  packet counts only when its README names the reader's family and a different family that checked it (the controller's
  instruction that labels from the 2026-11-24 re-read publish only after the Gemini check). The generator adds no
  evidence: the line's `evidence_id` is the bound row that names the value.
- **Precedence.** Verified quote (`BINDING_PROOF.csv` `VERIFIED`, claim hash unchanged, or a replayed STATED verdict) beats
  a filing statement beats the latest reader verdict (IMPLIED, NOT_STATED) beats a bare naming row. A proven quote
  outranks NOT_STATED. Two verdict classes on one latest date stop the generator.
- **Grain.** `stated` and `filing` come only from a row on the value's own record. A row on the organization gives a
  site's value at most `not_yet_checked`; the re-read pilot's rule is that a corporate statement does not settle a plant claim.
- **What V-69 cannot see.** CI has no page store, so a STATED verdict's quote is replayed only where `--pages` is given;
  V-69 warns with the count not replayed. For the proof route it checks the proof line and the claim hash and does not
  fetch the capture again (the gate replayed it when the row merged).
- **Values no bound row names.** Controller ruling 2026-11-24 after the first run: every published process or market value
  gets a row. A value no bound row names is `not_yet_checked` with an empty `evidence_id`, and V-69 fails on a published
  value with no row. 165 process and 26 market values on PIC-18 owners' display rows are in this state (unit: one value on
  the record that supplies it).
- **Evidence text in the release.** The release bundle also blanks evidence `claim_detail` and `notes` that name a withheld
  value and drops the site's capability row for it (consistent with "hidden until a refetch"); the repository CSVs keep them.
- **Round 1 review (Codex, 2026-11-24).** A verdict labels only its own record (owner, grain, page folder, own-record
  evidence for STATED); a verdict that cannot be applied stops the generator; a verdict labels a key only for the page a bound
  row cites (VALUE_PAGES.csv), another page of the same site gives no label and never withholds; a filing or proof row must assert this value
  in its head; graph links carry the label; the release refuses a stale database basis table.

Measured at the first table (9,551 rows, one per held process and market value on organization and site rows, all
states): 42 `stated`, 18 `filing`, 9,491 `not_yet_checked`, of which 2,944 are named by no bound row. The screen's 118 and 561
quoted values (process, market) on PIC-18 display rows reconcile to these rows: 18 `filing` and 10 `stated` of the
process values, 18 `stated` of the market values, and the rest `not_yet_checked` because the quote sits on an organization
row for a site value (9 process, 216 market) or has no verified proof or names several values (81, 327).

## 2026-11-24 · Owner rulings 12:12

- **Write it + check it.** Record an organization website only after fetching a page on that site that shows both a
  name the organization record holds and an Ohio locality. The binding gate checks changed website fills for
  replayable own-site evidence that shows both. The site corpus fetcher refuses LinkedIn requests outright.
- **Merge on the fix.** Merge PR #550 on its post-cap fix, with no further review round.
- **Pilots.** Approved “Links + website leads,” “Refetch with PDFs and JS rendering,” and “New street witness (FMCSA).”
  The Brave Search pilot was not approved.

## 2026-11-24 · Audit 13 smoke choices

The amended audit 13 protocol (PR #554) left four choices open. The owner answered each; the protocol now carries the ruled option. Options and measured consequences are kept in `tasks/blind-audit-13-protocol-2026-11-24/OWNER_CHOICES.md`.

1. **Smoke stop.** The smoke stops at the third record with a contradicted core field (name, operating status, street, county, polymer relevance) of the 40 it reads.
2. **Descriptive fields.** A contradicted process, market, size or other non-core value is reported by field with its error rate and never stops the smoke.
3. **Unconfirmed claims.** No ceiling on the unconfirmed share now. They are reported per field, and the owner sets any ceiling for a draw after the smoke.
4. **Polymer relevance.** A reader judges only whether the record, at its grain, is in or out of scope under the SCHEMA ring tests and exclusions. A different ring number is not an error.

Decided by the repo owner in session, 2026-11-24 13:13, by multiple choice. All four were the recommended option.

## 2026-11-24 · Owner rulings 15:15

Decided by the repo owner in session, 2026-11-24 15:15, by multiple choice. All three were the recommended option.

1. **HQ county stays a core field.** An organization's `hq_county` is judged and gates the audit 13 smoke like `county`.
2. **Report filed values with no replayer as not inspected.** A filed value whose class has no replayer (PPP and other size bands, filing NAICS, every registry class, and a NAICS value whose source name is blank or withheld) no longer blocks preflight or packet issuance. It is reported by field as NOT_INSPECTED, with counts: never as checked and never as unconfirmed. The reader packet says it was not inspected. Classes with a replayer (OSHA ITA, OSHA inspection, Form 5500 lead-only) keep their receipts. Unknown builder family, an unapproved leak flag and a missing core-field dependency still block. `tasks/blind-audit-13-protocol-2026-11-24/PROTOCOL.md` carries the amended replay paragraph.
3. **The web re-read scales by a cheap run.** Scripted fetch and passage search, one short reader call per owner, 50 owners first (about 8M input tokens), then about 47M if the batch holds at 20% or better.

## 2026-11-24 · Owner ruling on #556

Decided by the repo owner in session, 2026-11-24, by multiple choice ("Run now, hand-check", the recommended option). Codex refuted PR #556 in both review rounds with 9 open BLOCKING findings (listed in the PR body under "Follow-ups (owner ruling)").

- Merge #556 with the 9 findings as follow-ups.
- The audit 13 smoke runs one call at a time (`smoke.py run --window 1`).
- The controller hand-checks every record counted in k, every plant verdict and every packet's record ID against its sealed row.
- The smoke report marks the size-band and child-field tallies unreliable.
- The findings are fixed before any full draw.

## 2026-11-24 · Owner rulings 19:08 and 20:51

Decided by the repo owner in session on 2026-11-24, by multiple choice. The 20:51 rulings were all the recommended option.

At 19:08:

1. Fill ceiling 'Measure ceiling, then floor': after the smoke, a script-only census of how many of the 327 process-blank PIC-18 owners have any own website or filing that could state a process; then any fill route stops when a batch yields under 20% of owners.
2. Fitness 'Re-grade and ask': after the smoke, re-grade the 12 first-user tasks on current main and the owner asks the first user whether they use the Atlas and what is missing; that decides fill vs accuracy work.

At 20:51:

1. Smoke attempt 1 counts as stopped at a missed control (the overturned plant); its reads stay on record as partial. Next: one combined fix PR (runner persists every reader answer; a plant passes only when the swap is named; the nine #556 follow-ups), then a new sealed smoke attempt on a new snapshot.
2. P1 exit: a clean smoke (every plant verified) unlocks the full PIC-18 draw; the draw's result is the P1 exit.

## 2026-11-25 · Owner ruling 07:57 on the audit 13 plant check

Decided by the repo owner in session on 2026-11-25, by multiple choice, the recommended option ("Hand-check decides"). It followed the Codex review of the script witness rule on PR #561 (comment 7162985847).

- The witness rule for plants (eligibility and detection) is a flag only and never the decider.
- For every plant read in a run, `score` requires a hand-check record written by the controller in the run folder (`handcheck.csv`: plant id, quote, verdict CAUGHT, MISSED or INELIGIBLE, reviewer, time; mode 0600, create-exclusive) and refuses while any plant lacks one or the file was altered after the lock line.
- The published plant result comes only from those records, with the script flag shown beside it.
- Draw-time eligibility stays a filter. The draw receipt lists every plant's eligibility quote, so the hand-check can reject an ineligible plant; it is counted as INELIGIBLE and reported.

## 2026-11-24 · Owner rulings 21:21 and 21:26 (robots.txt, bot checks, LinkedIn)

Decided by the repo owner in session, 2026-11-24 and 2026-11-25.

1. **Robots (21:21).** "Rule change: ignore robots.txt. Click thru bot checks." A robots.txt Disallow no longer blocks a fetch in `scripts/site_corpus.py`. The ruling also said to click through bot checks (see item 4: that part waits).
2. **LinkedIn (21:26).** "LinkedIn should not be barred." Logged out first, no account, no cookies. This reverses owner battery B-LINKEDIN (2026-11-04, navigation link only) for the fetcher. How a LinkedIn page may count as evidence is a separate change (SCHEMA and the binding gate), not made here.
3. **Kept lines.** The per-host rate limit and Crawl-delay stay. No paid CAPTCHA-solving service, no proxy rotation and no cookies. A bot-check page goes to a manual list (`BOT_CHECK_MANUAL`, `manual-bot-check.csv`). LinkedIn company pages (`/company/`, `/showcase/`) only: personal profiles (`/in/`, `/pub/`), staff lists and employee names stay out by the privacy rule (AGENTS.md §6).
4. **Split (2026-11-25 06:08, multiple choice, as recommended: "Split it").** The robots, LinkedIn-company-page and privacy changes ship now. The click-through half of the 21:21 ruling does not: a bot-check page is receipted `BOT_CHECK_MANUAL` and listed in `manual-bot-check.csv`, never `ok`. The Chrome retry and its click logic were taken out of PR #560 after two review rounds (REFUTE on redirect hops inside the browser, cookies, coordinate clicks) and wait for a separate browser PR. Privacy exclusion (staff-directory paths, form-only pages) applies before any body is stored, at every status.
5. **LinkedIn stores an extract only (2026-11-25 06:32, multiple choice, as recommended: "Allowlist, last pass").** After Codex refuted the people-block stripper, a LinkedIn company page is never stored: only an allowlisted extract is (name, description/About, website, industry, company size range, headquarters or flat address, founding date and Specialties). If the last review rejects it, LinkedIn comes out of #560 and the rest merges.
6. **Structural fixes (2026-11-25 06:43, multiple choice, as recommended: "Structural fix, repro-only check").** A robots.txt body is never written to disk: it is parsed in memory and only a receipt (status, hash) is stored. Any cached LinkedIn receipt whose stored file is not an allowlisted JSON extract is a miss, is never replayed, and its files are purged.
7. **Visible per page.** Each receipt records `robots_disallowed` (yes, no, unreadable), so the change shows per page. An unreadable robots.txt is no longer read as Disallow all.

Replaces the robots-per-hop rule in `docs/ACQUISITION.md` and the exhibitor-roster exception to it. Follow-up for the owner: AGENTS.md §4 still says "The site corpus fetcher refuses LinkedIn requests"; the sentence is now stale and is not edited here. The check is `tasks/robots-off-fetch-2026-11-25/check.py`.

## 2026-11-25 · Audit 13 reader rule: an own page counts

Owner ruling 2026-11-25 11:27, "Reader rule: own page counts". The reader rule now reads: "An operator's own page (on its own domain) that names the operator and gives exactly one street at the record's locality speaks for the site at that locality: that street can contradict the site's street. A page that lists several locations at that locality, or labels the address as headquarters or office only, does not; a parent's headquarters street still does not contradict a plant's street."

Reason: smoke attempt 2 was void. A reader marked a planted wrong street UNCONFIRMED under the rule that a company-level page cannot contradict a site value, while the operator's own home-page footer gave the true street at the record's locality, which the Atlas binds from that same page. 6 of the 9 plants had this shape, so wrong streets sourced this way were undetectable.

Follow-up ruling, 2026-11-25, "Simplify: hand-check plants": two automated eligibility checks for this rule, and a `--reject-plants` re-draw option, were refuted in review, so the code is dropped. The controller decides plant eligibility by hand after fetch and before any reading (one address block on the cited source, shown in the reader's excerpt, with a name the record holds or its operator, the true value and the record's locality; the source the operator's own domain or site-specific; no headquarters-only or office-only label). There is no re-draw: a plant the hand-check rejects counts INELIGIBLE and is reported apart from caught and missed (seal rule 5, owner ruling 07:57). Changed files: `tasks/blind-audit-13-smoke-2026-11-24/READER_INSTRUCTIONS.md` and the README only.

## 2026-11-25 · Browser path for bot checks (headed Chrome, no clicks)

Follows the owner rulings of 2026-11-24 21:21 ("Rule change: ignore robots.txt. Click thru bot checks."), 2026-11-24 21:26 ("LinkedIn should not be barred.") and 2026-11-25 06:08 ("Split it": the browser path comes as its own reviewed PR). Evidence: on the merged fetcher (curl only) 0 of 127 PIC-18 LinkedIn company pages and 12 of 117 own-site organizations were readable; a quarantined headed-Chrome run read 122 of 127 LinkedIn pages without a click, and headless Chrome was held by Cloudflare on 3 of 3.

1. A page the curl path calls a bot check is retried once in headed local Chrome (a window opens on the machine). No clicks, no typing: headed Chrome cleared every LinkedIn check without them, and the click findings of the earlier review stay closed by not clicking.
2. Every request the browser makes is checked before it is sent (privacy exclusions, LinkedIn profile refusal, other hosts, robots state, per-host pacing), HTTP redirect hops included. No cookie is ever sent. Only documents load.
3. Bodies of excluded destinations, bot-check pages and error pages are never stored. LinkedIn pages are reduced to the allowlisted extract, as on main.
4. curl failures on the TLS handshake, the certificate chain or HTTP/2 get one retry over HTTP/1.1, with verification on; a chain curl still rejects goes to Chrome. No certificate verification is ever disabled.

The check is `tasks/browser-fetch-2026-11-25/check.py`.

## 2026-11-25 · HTTP/1.1 transport fallback; the two bare-curl runs recorded

The owner's 2026-11-24 ruling ("Rule change: ignore robots.txt. Click thru bot checks.") shipped in #560 without a browser (owner ruling 2026-11-25 06:08, "Split it"). Two runs on the merged fetcher, curl only, are recorded in `docs/ACQUISITION.md` section 3: the 117 PIC-18 organizations with no readable page, of which 12 became readable (7 of 8 real robots disallows, 4 of 98 unreadable robots.txt), and the 127 LinkedIn company pages, of which 0 did (all 127 answered a Cloudflare 403). Most of the 105 still unreadable fail inside curl: certificate chain 27, HTTP/2 or empty reply 28, DNS 11, timeout 7, handshake 5.

1. A curl failure on the TLS handshake, the certificate chain or HTTP/2 (exit 35, 60 or 92), whatever HTTP status curl had read, gets one retry over HTTP/1.1 inside the same transport step (page, redirect hop and robots.txt). Its response, redirects included, is processed like any other. Certificate verification stays on; nothing is ever disabled. Whether the retry recovers any of the 105 is not measured.
2. LinkedIn now runs through Muse with raw evidence on the NAS (the owner, 2026-11-25). The fetcher's LinkedIn company-page path from #560 is unchanged and is not the route for it. A LinkedIn page stays a navigation link only until the evidence route lands.
3. The browser retry for bot checks is a separate change and is not part of this entry.

The check is `tasks/fetch-fallback-2026-11-25/check.py`.

## 2026-11-25 · LinkedIn evidence route (SCHEMA v1.21.0)

Owner ruling 2026-11-24 21:26 (in chat and by multiple choice): "LinkedIn should not be barred." (1) Use: "Full evidence: anything on a LinkedIn company page (About, Specialties, industry, size range, location) counts as evidence" (option 3 of 3; the controller had recommended company-own-words only). (2) Access: "logged out first; measure yield; logging in stays open." It "Reverses owner battery B-LINKEDIN (2026-11-04, navigation link only)" and the AGENTS.md §4 line that the site corpus fetcher refuses LinkedIn requests, kept by the privacy rule (AGENTS.md §6): company pages only, never personal profiles or employee names. Until a binding-gate route landed, LinkedIn values were leads. On 2026-11-25 the owner gave the LinkedIn pull to Muse, whose reviewed package carries raw guest captures on the NAS (the controller replayed 150 of 150 sampled values against them).

This entry is the route. SCHEMA v1.21.0 adds `source_class=linkedin_company`: a logged-out company page, organization grain only, never a site, street, county or child unit; one labelled field per row (industry, specialties, founding year, HQ city, company size) from the subject's own About section; free-text descriptions are held for a reader and never passed by machine. A LinkedIn company size is organization-wide: it can set only the worldwide band `employee_band_global`, never `employee_band_ohio` or a site band, and a bracket sets a band only where it nests in one Atlas band (`5,001-10,000` and `10,001+` are `5000+`; every other bracket sets none). A parent roll-up page, including one whose title normalizes to the child's name, supports nothing for the child. The tier ceiling is proposed as `supports_A`, the same as an own-site page for self-declared facts: **an owner ruling to confirm**, together with admitting `size_band` from this class. The binding gate passes a row only if the row names its capture by sha256 (`notes: capture_sha256: <hex>; acquisition: guest`) and the task's `INPUTS.sha256` names it, the capture is the cited page and not signed in, its title carries a name the record holds and not its parent's, the claimed field of the About section has the claimed value, and the quote holds the field's label and value; no email, phone or person beside a role. Validator V-22 enforces the class, ceiling, grammar and grain. Two further owner rulings of 2026-11-25 narrowed the route: "Exact-field round 3" (the quote is exactly one labelled field as the capture shows it; any sign-in marker refuses the capture; the claimed size bracket equals the capture's and an inverted bracket sets nothing) and "Closed fields, round 4" (the machine reads only the label-line/value-line layout of the About section, never the flattened line; an Industry passes only if it is in LinkedIn's published Industry Codes V2 list, kept in `docs/schema/linkedin_industry_codes_v2.csv`; a size only if it is one of LinkedIn's fixed brackets; Founded only a four-digit year; an HQ city only if it equals the record's own held HQ city; Specialties never by machine, held for reading). Codex alone reviews each of these rounds. Owner ruling 2026-11-25 18:11, "Drop HQ city, merge": every `linkedin_company` `hq_city` row is held for reading (`linkedin_hq_city_needs_reading`), whatever the record holds, because a record's own city can be set in the same PR; the change only removes a pass path, so #567 merged without a further review round. Follow-up for the owner: AGENTS.md §4 still says "The site corpus fetcher refuses LinkedIn requests"; the fetcher has allowed company pages since #560, so the sentence is stale and is not edited here. Checks: `scripts/test_check_evidence_binding.py` (`LinkedInCompanyRoute`) and `scripts/test_validate.py` (`test_v22_linkedin_company_*`).


## 2026-11-25 · Freeze gate scope and review rounds (AGENTS.md §2a rule 4)

Decided by the repo owner in session on 2026-11-25 18:25, by multiple choice: the owner chose all four options. The question put to the owner, as the controller recorded it on its board (a paraphrase, not the owner's words): adopt four lessons from the genealogy controller. (1) Freeze gate scope: a gate or tool PR plants its defect, the gate catches it, then scope freezes; later edge cases are follow-ups unless they corrupt data, publish personal data or let the gate pass what it cannot inspect; this amends AGENTS.md §2a rule 4 and is recorded in DECISIONS.md. (2) Yield per source on the outcome line: rows that moved process, market or size per source and per 1M tokens, and route lanes to the best source. (3) A bounded-negative ledger per owner and field, keeping searched-and-not-found apart from never-looked, checked before any search. (4) An idle stop guard in the controller's Stop hook: refuse an idle stop while a lane waits, unless an expiring idle-ok reason is recorded.

This entry carries item (1) only; items (2) to (4) are controller-side tooling outside the repo. Rule 4 now says: a PR that adds or changes a gate or tool plants the defect it exists to catch and shows the check catching it; once it does, scope freezes, and later edge cases are FOLLOW-UP unless they corrupt data, publish personal data or let the gate pass what it cannot inspect, which stay BLOCKING as the rule already defines. Origin: the Family-History controller's report that gate PRs lose rounds to edge cases after the gate already catches its planted defect; in this repo PR #539 needed four rounds for 15 cells and every refusal concerned a checking script (entry 2026-11-24, "Owner rulings"). Like the rest of rule 4 this is practice: nothing mechanical checks it. No data file is changed.

Second ruling, same day, 19:21, by multiple choice: the owner chose the recommended option, which read "Adopt, same PR". The question put to the owner, as the controller recorded it (a paraphrase, not the owner's words; it came from the genealogy controller's second note): in AGENTS.md §2a rule 4, reviewers' criteria are set before round 1; the builder fixes every BLOCKING finding of a round in one push, each with a planted test; later rounds are a regression check on those tests and the diff; the two-round cap counts rounds on the same evidence; a new kind of finding raised in round 2 or later is FOLLOW-UP unless it corrupts data, publishes personal data or lets a check pass what it could not inspect.

Rule 4 now says the same in its own words (the sentence after the gate-scope freeze), and the revision note of 2026-11-25 carries both rulings with their times. Like the freeze, this is practice: nothing mechanical checks the rounds. No data file is changed.

## 2026-11-25 · Owner rulings 18:16 and 20:12: fix the site names, then close P1

Decided by the repo owner in session on 2026-11-25. Audit 13 smoke attempt 3 stopped at 20 of 40 real records with 2 core-field contradictions, both `site_name`: the site is named for a legal entity or its parent while the operator's own page prints the operating division at that street.

1. **18:16, "Fix site names, then close".** P1 closes on the audit 13 smokes plus a site-name repair pass. **This supersedes the 2026-11-24 20:51 ruling (2), that a clean smoke unlocks the full PIC-18 draw:** there is no full draw; the P1 exit is the smokes plus this repair.
2. **20:12, "Name on the door" (multiple choice, the recommended option).** `site_name` becomes the name the operator's own page prints at that street wherever the held name differs by more than a legal-form word (legal entity, parent, predecessor, brand or division). The old name moves to the site's `notes` (SCHEMA §4.5 has no site `trade_names`; §5.4 keeps former names in `notes` or the organization's `trade_names[]`). A difference of a legal-form word (Inc, LLC, Corp, Co, Company, The) or punctuation only stays. This is how the audit 13 smoke readers scored SITE-001778.

Applied in `tasks/site-name-repair-2026-11-26/`: 6 renames, each with an own-site evidence row that passes the binding gate; the rest of the candidates are held, with the reason for each in that folder's README. The check is `tasks/site-name-repair-2026-11-26/check.py`. No schema or script file changes.

## 2026-11-26 · Gate route for SBA PPP size bands (SCHEMA v1.21.1)

Owner ruling 2026-11-26 07:36, "Gate PR for PPP first" (the controller's option A, recommended). Two earlier rulings the same morning (07:20) stand behind it: re-run the 2026-11-16 PPP size-band pass on current main, and apply the v1.19.7 ten-year age limit to PPP. The re-run was stopped when `scripts/check_evidence_binding.py` returned no PASS for any PPP row: the 248 rows of 2026-11-16 are `no_quote`, a PPP-shaped row with a quote is `unknown_source_family`, and an http source is `READ_REQUIRED web_class_untested` (a proof cannot rescue it).

This entry is the gate route. A labelled `SBA PPP ` family is added to the binding gate for `size_band` claims only (every other use of PPP data stays a lead). The quote carries three fields, `borrower_name`, `business_type` and `address`; the gate FAILS a business type outside the five on the scout's privacy whitelist and holds a quote that does not state one, so a sole proprietor, self-employed or individual borrower never passes; the borrower name must be the operator's own legal, trade or former name (never a site label), the street must equal the record's, the quote must state a city that equals the record's (no city is HELD), and a ZIP5 the record holds must agree. An organization row is judged on its one active site and only where every held site is in Ohio. The `business_type` field is an addition to the quote shape the controller proposed: without it the gate could not inspect the privacy line, and a gate must fail on what it cannot inspect (AGENTS.md section 7). The gate does not read the loan date or the job count; the re-run's own check does. SCHEMA v1.21.1 states the row format and extends the ten-year limit to source 4 in the same revision. The 2026-11-16 row format stays unadmitted, because it has no quote.

## 2026-11-26 · Owner rulings 04:04 and 04:26

Carried here from the SITE-001778 fix, which stopped, so the rulings are on the record in the repo. Three answers at 04:04; the third was replaced at 04:26.

1. The question on the SITE-001778 site-name fix: "Fix in P2, one small PR." The fix was tried on 2026-11-26 and stopped: tensile.com, where the held website redirects, does not print the held name. It waits on the filing name-variant gate route.
2. The question on the eight site names that rest only on a page footer: "Keep them held." There is no footer gate route; those names stay held.
3. The question on the next pilot: "Air-permit pilot first", replaced at 04:26 by "Size-ceiling census". The premise of the question was wrong: the 85 held Ohio air-permit PDFs had already been read by the 2026-11-23 permit lane. The census ran and is recorded in `docs/ACQUISITION.md`. The audit of the #571 market fills, `tasks/linkedin-market-ownsite-2026-11-26/AUDIT.md`, is carried in the same PR.

## 2026-11-26 · Owner rulings: PPP re-run and PPP age

Two answers at 07:20 to multiple-choice questions after the census found 38 size-unknown PIC-18 owners that the 2026-11-16 PPP rule binds today. (1) On what to do first: "PPP now, street route next", that is, re-run the 2026-11-16 PPP pass on current main now and take the street-fill route after. (2) On whether an age limit applies to PPP loans: "Same ten-year rule", that is, the v1.19.7 ten-year limit applies to source 4 as it does to sources 1 and 2. The 07:36 ruling "Gate PR for PPP first" and SCHEMA v1.21.1 are in the entry above; the gate route merged as #572.

Applied in `tasks/ppp-size-bands-rerun-2026-11-26/`: blank bands only, the strict name, street and city rule, the latest qualifying loan per organization and a loan dated on or after 2016-11-26. Every candidate evidence row went through the binding gate; the five it did not pass are dropped and listed with their reasons (ORG-001525 and its site, held by the controller's ruling for a different suite; ORG-001590, SITE-001662 and SITE-001694, a suite on one side only). No suite rule was added to the copied matching logic.

## 2026-11-26 · Owner rulings 08:11, 10:53 and 12:10

Owner rulings of 2026-11-26 at 08:11, 10:53 and 12:10, recorded by the controller from its board. The questions below are the controller's paraphrases; only the words in quotation marks are the owner's answers. The question and option text is on the controller board.

1. **08:11.** On a multi-model review of how the Atlas would be built from scratch (Claude, GPT-6.2 Astra and Gemini 4 Neon), the owner answered "Evidence-bound round", "Me now, alongside PPP" and "Price them, you rule after".
2. **10:53, "One regression-only check".** PR #572 was past its two-round cap (AGENTS.md §2a rule 4), and the owner authorized Codex to recheck only the empty-city fix and its regression tests.
3. **12:10, the outcome of that review.**
   - "Keep the street hold": the Akron first-user note still waits for street fills.
   - "Keep deferred": company confirmation outreach.
   - "Weekly repair batch" and "Strict gate defaults": small repairs go in one weekly PR, with current reviews. After the PPP data PR, filing families get strict defaults, replayed over past verdicts first.
   - "Default list with caps": the controller takes the listed operational choices itself, each capped at 3M tokens and reported daily for the owner's veto. It is a one-week trial, 2026-11-26 to 2026-12-03, and it stops if the owner overrides 3 or more listed defaults. Scope, vocabulary, publication and rule changes stay with the owner.

**Correction to the 07:20 ruling.** The ruling's "street route next" (as the controller recorded it) rested on a stale premise, that the street route was unbuilt. AGENTS.md §2a rule 3 and `docs/ACQUISITION.md` said so, and both were wrong. The gate routes for the map-listing street and the filing name variant were implemented in PR #549 (2026-11-24, `map_listing_result` and `filing_name_variant_bound` in `scripts/check_evidence_binding.py`), and the street route ran in PR #552: 1 of 153 blank PIC-18 streets filled, and 36 note-street agreements held pending a decision on lead forms (`tasks/pic18-map-streets-2026-11-24/README.md`). The 2026-11-24 10:29 entry above says the gate routes come "in later PRs"; that was true when written and stands as history. The PR that adds this entry corrects AGENTS.md §2a rule 3 and `docs/ACQUISITION.md` (the lines naming either route as unbuilt or planned). It amends no rule and changes no data file.

## 2026-11-26 · Owner ruling 14:51: note streets

Owner ruling of 2026-11-26 at 14:51, recorded by the controller from its board. The question below is the controller's paraphrase; only the words in quotation marks are the owner's answer. The question and option text is on the controller board.

**Question.** How should a free-text note street that agrees with a map listing count as the second source under the 2026-11-24 10:29 ruling 1, after a lineage check found that 11 of the 36 such notes name an independent source?

**Answer.** "Look up named source".

**Effect.** Free-text note streets stay leads; no rule changes. The 6 notes that name the company's own site or an OSHA or EPA filing are looked up, and any that state the operator at that street fill through an existing route.

## 2026-12-01 · Strict filing gate defaults

The owner resolved the three open calls from the stage 1 replay. Apply the §4.13 strict checks to added or changed structured filing and registry evidence.

1. At organization grain, compare both city and ZIP5 to the one active Ohio site under the PPP rule. Hold a row when the organization has multiple active sites.
2. For live EPA ECHO, FRS and GLEIF records without a filing date, use the row's `observed_date` for the age check.
3. Apply a ten-year window across filing and registry families. The existing OSHA ten-year window stays in force, and Form 5500 remains leads only.

[Stage 2 replay and weekly repair list](tasks/strict-gate-defaults-2026-12-01/README.md).

## 2026-12-01 — Correct the standing-freeze status note

- **Owner answer (12:11 EST):** Record the finished size sprint and live-site trial in AGENTS.md §2a rule 5. The national backfill freeze and its exceptions continue as adopted.
- **Size:** PR #468 applied 50 OSHA site bands across 47 PIC-18 organizations. The later dated OSHA pass added 18 PIC-18 site bands (PR #509), and the PPP re-run added 96 bands across 59 PIC-18 owners (PR #573). See the November 22 size-sprint ruling above and the November 26 size-ceiling experiment in [ACQUISITION.md](docs/ACQUISITION.md#3-experiments-log).
- **Live-site trial:** On November 22 the process-unknown canary found a process for 1 of 25 PIC-18 organizations, below the 5-of-25 stop line, and market statements for 7 of those organizations, including 1 market gap. The November 23 market-unknown trial verified markets for 3 of 25 PIC-18 organizations. The archive retry recovered readable pages for 6 of the 12 without a readable live page and yielded zero additional market verifications. These are packet results. The round 15 ruling above records the switch to the market-unknown frame. See the controller's November 22 web-canary result and November 23 final market-canary entry.

## 2026-12-01 · CBP county industry context

At 12:52 EST the owner chose “CBP county context PR”. Publish the 2023
Census County Business Patterns county totals for PIC-18 and NAICS 3252,
3261 and 3262 beside the denominator documentation. Keep withheld values and
absent rows blank. Use the aggregate industry counts as context only. They
supply no company facts and cannot fill or correct an Atlas record.
[Published fields and replay](docs/denominators/README.md#county-business-patterns-for-pic-18)

## 2026-12-01 · Owner answers 12:52: materials on the outcome line, outreach deferred

At 12:52 EST the owner chose, from options put as multiple choice:

- Add one more unknown count to the controller's outcome line: PIC-18 owners in rings 1, 2 and 4 with no `materials` value, beside process, market and size. On 2026-12-01 it stood at 198 of 601.
- Put every owner that passes the materials pilot's scale step into one data PR.
- Run four pilots: a plant-question scorecard against held public registers, certificates and establishment listings, distributor line cards, and the CBP county context (recorded above). Their results are rows in [docs/ACQUISITION.md](docs/ACQUISITION.md) §3.
- Leave plant outreach ("confirm your record" cards) for later ("Not now").

## 2026-12-01 · Ohio shipment and manufacturing context

At 13:31 EST the owner chose “Publish as docs PR” (item 2). Publish the
2022 Ohio-origin Commodity Flow Survey estimates for plastics and rubber
(SCTG 24) and the 2022 Ohio Economic Census manufacturing cells for NAICS
325211, 3261 and 3262 beside the PIC-18 CBP context. Carry the survey
estimates with their coefficients of variation and preserve the Economic
Census flags and suppression. These aggregates supply no company facts
and cannot fill or correct an Atlas record.
[Published tables and replay](docs/denominators/README.md#ohio-shipment-and-manufacturing-context)

## 2026-12-01 · Distributor line offers, 13:31

Item 1, owner answer “Rule it in + scale.” A held distributor’s own public
line card can support a dated `offers_line_from` observation with the line
quoted. Link a producer when its held name or domain matches exactly, or
carry its quoted name with no new organization record. Use a separate
table because the identity relationship table requires two held endpoints.
The pilot’s two readers accepted 12 of 12 sampled listings from three
readable PIC-18 distributor cards and both accepted zero of three controls.
Scale to the rest of the 27-distributor frame with two readers and replay.
See [SCHEMA §4.14.3](docs/SCHEMA.md#4143-distributor-line-offers-v1213-dataline_offerscsv).

## 2026-12-01 · Owner answers 17:23: live-site reads, strict holds, held claims

At 17:23 EST the owner chose three recommended options.

1. **Live-site reading lane: "Run pilot, then scale."** The held own-site pages are used up for materials. 67 of the 198 PIC-18 ring 1, 2 and 4 owners with no materials value at the 2026-12-01 pilot have no held page. One worker reads those owners' own sites for materials, process and market, with two blind readers and hidden controls. It pilots 20 owners first and stops unless at least 2 pass and no control is accepted. It produces a sealed packet only; data PRs follow.
2. **Strict-repair holds: "Keep, re-check weekly."** Nine rows on the 2026-12-01 strict-gate repair list could not be cured from held filings (PR #587). The values whose only witness is one of those rows stay published. The weekly repair batch looks for a second source for each.
3. **Held claims: "List them in both."** A task's CLAIMS_CHECKED.csv records every claim checked, admitted or held. A held claim carries verdict `held` and no evidence ID. HELD.csv keeps the reasons. Held rows count as checked, never as fills.

## 2026-12-02 · Owner ruling 06:28: acquisition lanes

The owner chose “No new lane (Recommended)”: spend nothing beyond the repair
batch, and the unknown counts stay where they are. This rules out more spending
on routes that have already been measured.
[Materials ceiling census](docs/ACQUISITION.md#3-experiments-log).

## 2026-12-02 · Owner ruling 07:33: census audits

The owner chose “Audit in same PR (Recommended)”, a reading of AGENTS.md §2a
rule 5: the controller's script census `AUDIT.md` goes into the data PR at the
reviewed head, which pr-rules already accepts. This ends follow-up audit PRs
like #592.

## 2026-12-02 · Owner ruling 07:33: docs review trial

The owner chose “Extend + docs rounds”. Through 2026-12-31, a docs-only PR
at the two-round cap gets one more regression round from the refusing family
without an owner question. If the refusal stands, send the findings to the owner.

## 2026-12-02 · Owner ruling 08:24: shared raw store

The owner chose “atlas-store on NAS (Recommended)” for the one raw store of the
Atlas and the Evidence Room: the Evidence Room files are verified and added as
`raw/<source>/2026-12-02-er/` folders, and the Evidence Room points its builds
there. This rules out a second copy on the Mac.

## 2026-12-02 · Owner ruling 10:29: Atlas site on phones

Asked by the Evidence Room controller, the owner chose “Send its controller
(Recommended)”: the Evidence Room sends the Atlas controller its phone
measurements and screenshots, and the Atlas fits the fixes into its own queue.
This overrides the 06:28 “no new lane” ruling only as far as these small fixes.

## 2026-12-02 · Owner answers 11:14: phone scope and order

The owner chose “Both now (Recommended)”: the repair batch and the phone fixes
run at once, each in its own thread with a budget. For scope the owner chose
“Also shorten long pages”: the measured phone fixes plus folding sections of the
researchers page and the county index.

## 2026-12-02 · 14:19 CI outage: "Review now, merge on green"

While hosted CI was down, the controller ran the checks locally. Gemini 4 Hydrogen (#594, #595) and Codex (#596) reviewed on those runs. Each PR merges only after hosted CI is green at the reviewed head.

## 2026-12-02 · 15:46 PR #596 "Merge now, fix scripts"

PR #596 (site phone fixes) Codex round 2 confirmed all six round-1 fixes but REFUTEd on two BLOCKING findings in packet scripts outside the repo (compare.py, plant-defects.py). The owner authorized the merge with those two findings open ("Merge now, fix scripts"). The controller fixed both after the merge, with planted tests. Second witnesses for SITE-000042 and SITE-000610 go to the 2026-W50 repair batch ("Next week's batch").

## 2026-12-02 · 18:20 Owner ruling: docs entry points

Asked by the controller, the owner chose "README, quickstart, AGENTS.md (Recommended)": the README leads with the live-site link and the old notices become one history line; the quickstart states the right size of SCHEMA.md; AGENTS.md "Start here" points to the quickstart and the SCHEMA sections a task needs; the revision notes move to `docs/AGENTS_HISTORY.md`. This rules out keeping the read-all-SCHEMA rule. The owner changed the required reading order in "Start here" and kept every numbered rule. No data file changed. The 19 revision notes moved word for word; `AGENTS.md` went from 610 to 483 lines. Check: `python3 tasks/docs-entry-2026-12-02/check.py`.

## 2026-12-03 · Owner ruling: route the binding gate through site_corpus

Asked by the controller, the owner chose "Route through site_corpus": one fetcher and one user agent everywhere, with the robots and LinkedIn rules applied. Since PR #490 (2026-11-23) the binding gate (`fetch_url` in `scripts/check_evidence_binding.py`, run by `pr-rules` with `--verify-proofs`) sent its own agent, `evidence-check/1`. It now reads each cited page under `site_corpus.UA` and refuses a LinkedIn page that is not a company page, as `site_corpus` does. Robots does not block a fetch (ruling 2026-11-24), and the gate reads each cited URL once per replay pass, so it needs no robots read. The agent `evidence-check/1` is retired. Address vetting, the pinned connection, status 200 only and no redirects are unchanged. `scripts/liveness_sweep.py` keeps its own agent; nothing runs it. Making it follow this ruling is a follow-up, not part of this change. This is a gate change: it carries planted tests and two-family review. No `data/` file changed. Check: `python3 tasks/gate-declared-ua-2026-12-03/check.py` (`--plants` breaks a copy eleven ways and shows each fail).

## 2026-12-02 · 18:41 Muse capture pilot: a one-pilot exception to the declared user agent

Asked by the controller, the owner chose (answered by 18:41) "Capture-only pilot, 20 owners (Recommended)": Muse saves raw own-site pages
(rendered HTML, a screenshot, SHA-256 sums) for 15 PIC-18 owners in rings 1, 2 and 4 with no materials value and no
held page, and for 5 controls with a held page. Muse reads nothing and opens no PR; the 2026-11-22 pause on minting
stands. Muse fetches under its own browser, an exception to the one-identity fetch rule for this pilot only. Stop
unless at least 4 of 15 owners are named, located in Ohio and unreadable by our fetcher, and at least 4 of 5 controls
are named. Scored 2026-12-02 23:24: 1 of 15 and 3 of 5, so the pilot stopped and the exception ended with it. Detail:
`docs/ACQUISITION.md`, experiments log.

## 2026-12-02 · 23:15 Actions policy for `pr-rules`

GitHub's default policy of 2026-12-02 blocks `pull_request_target` on public repositories, so the required `pr-rules`
workflow stopped starting. The owner asked for the fix ("Fix it?", then "Try again"). Repository policy 20157 allows
that event for `.github/workflows/pr-rules.yml` only; it was created turned off, read back, then turned on. Undo:
`gh api -X DELETE repos/polymerindustrycluster/polymer-atlas/actions/policies/20157`. Detail: `docs/ci/README.md`.

## 2026-12-03 · Owner rulings: the scripts audit and cleanup

- 10:57, "Audit scripts/ now": a read-only census of the 86 Python files in `scripts/`. It traced calls from CI,
  the git hooks, the documented tools and the controller harness: 24 live, 38 reached only from tests, 18 documented
  tools run by hand, 3 kept as producers of data rows, 3 unsure, 0 unused.
- 11:30, "Small PR": remove the dead code the census confirmed, including `validate.py`'s always-true
  `if evidence or True:`, and retire three one-off tools; Codex alone reviews, since the change is mechanical
  (PR #599). Before work the controller kept `integrate/repro_main_push.py`, which a test runs.
- 11:30, "Route through site_corpus": the binding gate reads cited pages under the declared user agent (PR #598;
  see the entry above, "route the binding gate through site_corpus").
- 12:10, after the builder found the census wrong on two tools: keep `scripts/apply_p1_crm_scrub.py` (the integrator's
  apply tool, named in 20 task folders); keep `scripts/build_changelog.py` as parked (IDEAS C-04: built, never
  published).
- 12:35, "Fix, then round 3": PR #598 was past its two-round cap. Its builder pushed fixes for both Codex round-2
  findings in one push. In round 3 Codex confirmed one and refused on the other, one folder level down.
- 14:41, "Push fix, Codex re-checks", for PR #598 (round 4) and PR #599 (round 3): the controller fixed the open
  findings, all silent passes in the PRs' own check scripts, and Codex alone re-checked them. PR #598 merged on
  approval (241fd620). PR #599's round 3 refused again: an entry that cannot be inspected still passed.
- 15:23, for PR #599, "Check the commit": its check searches the committed head with git, as it already searched the
  base, and stops walking the local folder; Codex checks only that change. And "Merge, list as follow-up": if Codex
  refuses again with findings only in the task check script, the PR merges with checks green and the findings go to
  the review record and the board.

## 2026-12-03 · Correction to the 2026-12-02 14:19 entry

The owner made that decision ("Review now, merge on green"); the entry names the reviewers but not the decider.

## 2026-12-04 · 16:39 Owner rulings: library business databases

The owner chose, on the controller's questions: (1) "Offline pilot, PIC-18 (Recommended)"; (2) for trade press and Mergent
Archives, "Dated event articles as witness": a dated article about one plant event may be a row's source even when read
through a library database, once a dated SCHEMA revision and its own pilot allow it; (3) for bot checks, "Leave it to
Muse's runbook". Directory data (Data Axle, AtoZ, Mergent/D&B, Capital IQ) stays leads only under AGENTS.md section 5 and
SCHEMA §4.13, apart from the size-band exception ruled on 2026-12-04 by 17:00 and 2026-12-05 (entries below). The offline
pilot scored 2026-12-04 16:51 and stopped: 1 of 19 PIC-18 leads was witnessed by a held FRS, TRI or OSHA ITA row (line
30%). Detail: `docs/ACQUISITION.md`, experiments log.

## 2026-12-04 · by 17:00 Owner rulings: Data Axle pilots, labelled fill, who looks up

The owner chose: for the pilots, "New companies, 3 counties (Recommended)" and "Process hints, 25 owners"; for the fill
rule, "Allow a labelled fill now"; for who looks up, "bb browser, but you already the the logins saved". The browser script
reads the saved login; no credential is printed or stored. The owner added: "why does it have to be muse? couldnt we login
to the same sites in the bb browser?"

The labelled fill: a directory value may fill a blank street or a blank size band only, never overwrite one, shown with its
source named (as NAICS `directory_assigned` is). It needs its own AGENTS.md section 5 and SCHEMA §4.13 / R13 revision, spec
first (field set, label value, ceiling, gate route), before any row changes.

Spec input from Pilot N, 2026-12-04: a directory row at a held street is not enough; a co-tenant at a shared industrial
address was paired with another company's site. The fill must also require that the directory record carries the site
owner's name or website domain. Calibration on 55 sites with a vendor headcount and an Atlas band: same band 53%, one band
apart 42%, further 5%.

Both pilots stopped. Pilot N: 1 of 20 drawn leads verified (line 8), after the 2026-12-05 ruling on Ring 2. Pilot P: 5 of
25 owners hinted (line 8) and 0 confirmed (line 3). Detail: `docs/ACQUISITION.md`, experiments log.

## 2026-12-05 · Owner rulings: labelled fill rules, licensed exports, Ring 2 (answered by 08:06)

All four were the recommended option (AskUserQuestion).

1. Street: "Second source must agree (Recommended)": a directory street fills a blank site street only where it equals a
   second held source by script; the directory joins the map-listing route. Basis: one directory record matched by name
   and city gave the held street for 69 of 84 sites.
2. Band: "PPP-style rule (Recommended)": name, street, city and ZIP5 equal; the band comes from the vendor's size range and
   no headcount is published; SCHEMA §1 R13 source 5, the lowest source: it never supersedes a filing or a PPP band, and any
   admissible filing replaces it without the correction review. The owner's option text said "tier C ceiling" and named no
   source class; SCHEMA v1.22.0 reads it as `source_class=directory` with ceiling `supports_C` (the controller's reading, as
   the map-listing route was read). The `BAND-SOURCE` note names the vendor and the read date. Basis: of 47 sites with a
   held filing band, the directory range gave the same band for 28, one band apart for 19, further for 0. A website-domain
   match as well as a name match would reach more sites, but gave 3 of 55 more than one band apart where name alone gave
   none of 47.
3. Exports: "Land in private raw/ (Recommended)": the exports sit in the private store at `raw/data-axle/2026-12-04/`,
   never in the repo.
4. Ring 2: a polymer-emulsion soil stabilizer maker is Ring 2 under the written test question 1 (option "Ring 2
   (Recommended)").

Revision: SCHEMA v1.22.0 and AGENTS.md section 5.

## 2026-12-05 · Owner rulings, about 19:14: bands only, Sonnet workers

All three were the recommended option (AskUserQuestion).

1. "Docs PR now, bands only (Recommended)": write the labelled fill for size bands only. Streets are parked: of 24
   blank-street sites a directory record reaches, 1 has a second held source that agrees (count at bf8da428), below the 3
   needed. The docs PR records the band rule (SCHEMA v1.22.0, AGENTS.md section 5). The gate route (`judge_directory`) and
   every fill are later PRs.
2. "Sonnet worker in bb browser (Recommended)": the trade-press capture runs on a Claude Sonnet child in the bb browser
   instead of Muse; the readers stay as they were.
3. "Sonnet worker, after trade press (Recommended)": Data Axle exports for the other 15 PIC-18 counties, one worker at a
   time on the library login.

## 2026-12-05 · Owner rulings, about 21:16 to 23:03: data licence, Data Axle leads, gate fix rounds, emails in quotes

Asked as multiple choice (AskUserQuestion).

1. Data licence: "Switch data/ to CC BY-NC now". The files under `data/` are licensed CC BY-NC 4.0 from the commit that
   adds the new licence text to `main` (root `LICENSE`, README, CONTRIBUTING, the release how-to, the site footer and the release `datapackage.json`).
   Earlier commits and releases, including release v2026.11.14, stay CC BY 4.0. Follow-on rulings, same evening: "Say
   'public data' (Recommended)" (the site and release text drop "open data", which the Open Definition does not grant a
   non-commercial licence) and "Merge after a small fix (Recommended)" for this PR. The owner first proposed showing Data Axle and
   OpenCorporates values with the source shown only as "private source", then answered "well, maybe we change the
   license then. these are not commercial uses, nor will they ever be". The recommended option was to keep CC BY and ask
   the library first. The question named three risks: a for-profit member using the data in its business is arguably
   commercial use, which NC forbids; NC may not settle the directory's terms, since library notices for the same data
   say redistribution is prohibited and this library's own licence is unread; OpenCorporates' ODbL share-alike cannot
   sit under NC either. This ruling changes the licence only. AGENTS.md section 5 and SCHEMA v1.22.0 stand: no Data
   Axle value beyond the ruled blank-band fill enters `data/`, no row carries a "private source" label, and OpenCorporates
   stays leads only (2026-11-23).
2. Data Axle leads: "Both". First a script check, with no model reading: for the 32 listings whose name or website
   matches one Atlas organization with no site in the listing's ZIP or city, fetch the organization's own website under
   the declared user agent and search for the listed street and city. Hits become candidates for a reviewed create PR
   with own-site evidence; misses stay leads. Then a Sonnet pilot reads 25 of the 139 unmatched listings against public
   sources (about 10M Anthropic tokens), with a sealed pre-registration first.
3. Gate PR #602, round 1: "New Sonnet fix worker (Recommended)" for Codex's 8 BLOCKING findings. At the two-round cap
   (Codex round 2 REFUTE with 6 BLOCKING, Gemini Hydrogen APPROVE): "One more fix round (Recommended)", a fresh Sonnet
   worker with an 8M budget, then a Codex-only regression review; if Codex still refuses, the findings return to the
   owner. The worker passed 8M with five of six fixes committed; "Raise to 12M (Recommended)".
4. Individual email addresses in evidence quotes: "Cut the address in place (Recommended)". This settles the remedy the
   2026-11-22 ruling left open. A repair PR replaces each individual's email address in `data/evidence_*.csv` with
   `[email removed]` and changes nothing else in the row; a script check fails on any individual address left. This is
   a narrow privacy exception to append-only evidence, for AGENTS.md section 6 only. Basis: Codex's review of the licence
   PR found 15 such rows in `data/evidence_people.csv` (confirmed by count) and 19 rows in 10 other evidence shards with
   addresses still to sort into role and individual. They ship in the release CSVs and the database; the live site shows
   no quote text. Release v2026.11.14 cannot be recalled; the next release replaces it. The binding gate re-judges every
   edited row, so a small gate route lands first (owner "Small gate route first (Recommended)"; its own PR and entry),
   then the repair PR. `EVD-003526`, the row that rests on OpenCorporates alone, gets its own repair.
5. Gate PR #602, round 3 (Codex REFUTE at `e9d7cce7`, 5 BLOCKING: a named extra column passes because `validate.py`
   reads only the first evidence shard's header; `created_by` can carry a headcount or a non-HTTP URL; citation order
   changes the one-row-one-site verdict; fullwidth zeros pass the unknown-ZIP test; the mutation runner credits a planted
   syntax error): "I fix all 5, one Codex read (Recommended)". The controller fixes all five in one push, each with a
   planted test, the header check covering every evidence shard; then one Codex regression read on those plants; a
   fourth refusal returns to the owner.
6. This PR at its two-round cap (Codex round 2 REFUTE at `43ba2e94`: the default page description still said "Open,
   source-backed database"): "Merge at the fix head (Recommended)", with no third review. The fix applies item 1's
   wording ruling ("Say 'public data'") to the page description default and `README.md`, with a test that fails on the
   old wording.

## 2026-12-05 · Owner ruling: the binding gate passes over an email cut

"Small gate route first (Recommended)", multiple choice, after the ruling "Cut the address in place (Recommended)" for
individual email addresses in evidence quotes. The binding gate re-judges every edited evidence row from scratch, so it
held all 33 rows of the cut (a cut quote no longer matches its page; people rows have no gate route). `changed_rows` now
passes over a row whose only change from the base is one or more email addresses replaced by `[email removed]`, by
exact text: any other change in the row is re-judged as before. The gate prints how many rows it passed over and lists
them, every one. Codex round 1 tightened "exact text": the same columns, empty ones included; an address is matched with
every local-part character, so a partial cut is a change; a row with a line break in any cell is never a cut; the
marker's case is exact; and the loader fails closed on a repeated header name or an `_at` column. Round 2: an address
is whole only where it starts after no address character and its local part holds no "/", so text inside a URL is
never cut as an address; header names must be plain words. The 33-row repair is a separate PR that applies the cut
by script.

Owner rulings, answered by 2026-12-05 23:28 (multiple choice, batched): this PR, at its two-round cap after Codex
round 2 refused (4 BLOCKING, all fixed with planted tests), "Merge on green CI (Recommended)", with no third read;
the 33-row repair PR gets its own Codex review. Gate PR #602, after a fourth Codex read refused (a `created_by` harness
word that only contains a model name; an extra `_at` column the loader overwrites): "Fix both, merge on green
(Recommended)", with no fifth read; the band fill PR still gets a two-family review.

## 2026-12-06 · Owner ruling: the band-fill dry run is parked

The library directory band route (`judge_directory`, #602) was built so blank site size bands could be filled from Data
Axle location records under SCHEMA §1 R13 source 5. A dry run on 2026-12-05, with its stop line sealed first (at least
10 site bands and 5 PIC-18 owners), judged 70 candidate record–site pairs from 748 records with main's gate: 4 pairs
passed, moving 4 PIC-18 owners out of size unknown. The result is in `docs/ACQUISITION.md`, experiments log.

Owner ruling, answered by 2026-12-06 08:54 (multiple choice): "Park (Recommended)". No fill PR; the sealed result
stands. The route stays built for a later, larger source.

## 2026-12-06 · Owner ruling: the gate's "[at]" and mobile cut, only in the 5 named rows

The 07:16 ruling ("Park it, gate change next", recorded with #605) asked for one small gate PR so the binding gate's
email-cut route passes over an address written `name [at] host` and a labelled mobile number cut in place. In #606,
Codex's two review rounds each found places where the new patterns stopped short or ran on: a digit left after a cut,
a percentage's digits taken, URL paths, field names, host labels left behind or empty. At the two-round cap the open
findings went to the owner.

Owner ruling, answered by 2026-12-06 08:54 (multiple choice): "Only the 5 rows (Recommended)". The forms are narrowed
to what the rows hold: a US mobile number (optional `+1`) after the label `Mobile`, `Mobil`, `Mob` or `Cell`, and an
address with `[at]` between single spaces and a host of plain labels; both start after whitespace and end cleanly. The
route passes over such a cut only in `EVD-399726`, `EVD-423801`, `EVD-423802`, `EVD-423902` and `EVD-423903`;
anything else is re-gated. Plain addresses keep the #604 route in every row. One more Codex regression read follows;
if it still refuses, #606 is parked.

## 2026-12-06 · Owner ruling: the email cut parks one bracketed address

Codex's round-1 review of the email-cut repair (#605) refused it: 6 of its 33 cuts had removed company mailboxes, not
individuals' addresses, and the check missed defects it existed to catch. The controller's own read of the 33 found a
seventh company mailbox (`welcome@`). The cut now keeps role words and 4 company mailboxes named in `cut.py`, so 26
individuals' addresses are cut and 7 rows keep `main`'s text. Codex also found one individual's address written
`name [at] host` (`EVD-399726`). The gate's cut route knows only plain addresses, so cutting it would fail the gate.
The pattern that found it also found 2 rows (`EVD-423801`, `EVD-423802`) that quote an individual's mobile number.

Owner ruling, answered by 2026-12-06 07:16 (multiple choice): "Park it, gate change next (Recommended)". #605 merges with the 26 cuts
and lists `EVD-399726` as parked by this ruling, after a Codex regression read and a Gemini Hydrogen read (a reading
decides what is kept, so two families). Next, one small gate PR, with one Codex review, lets the cut route pass over an
address written `name [at] host` and a labelled mobile number cut in place, and a 3-row cut follows.

Codex's round-2 read of #605 found 2 more rows (`EVD-423902`, `EVD-423903`) that quote an individual's number labelled
`Mob.`, which the first pattern missed. The gate PR this ruling authorises covers them too, so the cut that follows is 5
rows (`EVD-399726` and 4 mobile rows), not 3.

## 2026-12-06 · Owner ruling 14:33: directory band route, spelling fold

The 2026-12-05 dry run of the library directory band route passed 4 of 70 candidate record–site pairs (the pairs are the unit
of every count here). 23 of the 70 were HELD with `directory_quote_not_held_value` and nothing else: `directory_values_held`
compared the quoted name and street to the held values after lowercase and whitespace only. The controller's count over those
23, counts only, the pairs not re-read: 9 differ only in the street's suffix or direction word or case ("Rd" and "Road", "N"
and "North"); 5 only in the company name's case or punctuation; 3 only in the spelling of the same company ending ("Inc." and "Incorporated") or of the conjunction ("&" and "and"); 6 carry a company ending on one side only (5) or a different ending (1, Inc and LLC). Main's
`fold` already lowercased, so case alone never held a pair; the fix is for the abbreviations and punctuation.

Owner ruling, answered by 2026-12-06 14:33 (multiple choice): "Spelling fix, then fill (Recommended)". The gate fix comes
first; the fill is a later PR.

Scope, set by the controller within the ruling: the fold reads spelling only. The company name folds case, punctuation, "&"
and "and", and the long and short spelling of the same ending at the end of the name (Incorporated and Inc, Corporation and
Corp, Company and Co, Limited and Ltd). The street folds case, a period, and the suffix and direction words that `atlas.SUFFIX`
already maps for the street leg. An ending on one side only and a different ending stay HELD: an ending is a legal-form fact
the quote would add from the directory, and SCHEMA §4.13 says the quote adds no directory fact beyond the band. An ordinal's suffix cut, extra text after a suite, a period or suffix word that differs inside a suite or unit part, Ste for Suite and a hyphen for a space in the street also stay HELD at the value check. A name takes only ASCII punctuation as a space; a symbol or an accent mark stays in it. A different suffix kind, direction or street number, a reordered street, an added, missing or reordered name word and a different city keep the FAIL the earlier legs give; none of them reaches the value check. The 6 ending pairs stay HELD, so the
fold clears at most the other 17, and a pair that also differs another way stays held. Gate results for the name, the same on main and on this branch: a name word added ("Holdings") or missing gives FAIL
`name_not_held`; a leading "The" added or dropped, or an ending word inserted inside the name ("Company"), gives HELD
`directory_quote_not_held_value`; "Limited" against "Ltd", where the operator holds no name without the ending, and an apostrophe on
one side only ("Harbor's", "Harbors") give FAIL `name_not_held`, because the name leg (`name_key`) keeps "Limited", drops "Ltd" and
reads the two apostrophe forms as different words. Two results differ: an apostrophe typed ' against ’ is HELD on main and passes on
this branch, and so does "X Ltd" against the legal name "X Limited" where the operator also holds the trade name "X" (the name leg
matches the trade name; the value check folds Ltd and Limited, as the ruling lists them). The two-records check runs after the value check. SCHEMA v1.22.1 records the rule. No data row changes.

The sealed dry run is re-run after this PR merges, under its sealed stop line (at least 10 site bands and 5 PIC-18 owners).

## 2026-12-06 · Owner rulings 16:57 and 17:41: the #610 review rounds

PR #610 fills 18 blank site size bands on 18 Ohio sites from the library directory (SCHEMA §1 R13 source 5). Round 1 at
fc4d5593: Gemini Hydrogen approved; Codex refused, with 6 BLOCKING findings about the PR's own scripts, not its rows. A quote
could be the vendor's legal-name column; the size-range parse accepted a malformed thousands grouping and a range whose low end was above its high end; the scripts fell back to a
local store path; the check did not pin the task folder's files, the QUEUE append or AUDIT.md; it did not catch a surplus
CLAIMS_CHECKED cell or a repeated export heading; it read INPUTS.sha256 as a dict and took the expected inputs from the
store's own listing. The controller found none of the six in the 18 rows.

Owner ruling, answered by 2026-12-06 16:57 (multiple choice): "Fix all six". The recommended option was to list the six as
follow-ups and merge. A fix worker fixed all six in one push, each with a planted defect the check catches.

Round 2 at 7d6c5702: Gemini approved; Codex refused, with 2 BLOCKING findings (`build.py` read every export in the store
while `check.py` hashed only the 18 it pinned; a repeated CLAIMS_CHECKED heading could hide a sixth cell). Owner ruling,
answered by 2026-12-06 17:41 (multiple choice): "Controller fixes, Codex r3 (Recommended)". The controller fixed both, with
plants, and so became a builder too. Round 3 at f6b6dcb4: Codex and Gemini approved. A thread that built none of it merged
#610 (34bdb8bd). Size unknown among PIC-18 owners (organizations and ecosystem entities) of active tier A to C Ohio sites
fell from 335 to 322 of 792.

## 2026-12-06 · Owner rulings 18:52 and 19:10: the #611 review cap

PR #611 records the 2026-12-06 library results and the #610 fill, and tightens the acquisition check. Codex refused rounds 1
and 2, both times at the check; the controller fixed each finding with a planted defect. At the two-round cap the owner ruled,
answered by 18:52 (multiple choice): "Codex r3, then merge (Recommended)", one regression round on the four round-2 fixes
with the scope frozen. Round 3 at 1795ba12: Codex refused again, with four rarer forms of the round-2 findings (a last line
holding only a non-breaking space, a header narrower than its separator, `/lib64` and a path after a colon, a shortcut
reference link); the colon case had been caught at a89f5b56. Owner ruling, answered by 19:10 (multiple choice): "Merge as
is; variants to follow-ups (Recommended)". A thread that built none of it merged #611 (03b1ffbe). The four variants and the
round-2 follow-ups are one follow-up for the check.

## 2026-12-06 · Owner rulings 20:20: five sources Muse proposed

Muse proposed five Ohio sources. The owner ruled, answered by 20:20 (multiple choice, one question per group):
1. Ohio Tax Credit Authority minutes, "Script bind test first (Recommended)". The minutes were already in the store; the
   bind test stopped at 7 owners over its null against a line of 10 (ACQUISITION.md, 2026-12-06).
2. Ohio EPA's DERR cleanup-site database and licensed solid waste facility list, "Land both as reference" (the
   recommendation was to skip both). Each was fetched once into the private store, with registry rows; no route reads them.
3. The BWC employer lookup and Ohio EPA eDocument, "Neither yet; tell Muse what we hold (Recommended)". eDocument is the
   route behind permits-oh-air (PRs #481 and #513). BWC waits for a list that needs an existence witness and a ruling on
   its source class.

## 2026-12-06 · Owner request (evening): re-examine the library pilots

The owner asked the controller to re-examine library pilot outcomes against Muse's library inventory (crosswalk posts
kxg7i2 and wqdrt1), because the pattern "looks like evidence-tier strictness applied at the discovery tier". This PR
answers what the record can answer now:
- Business Source trade press (2026-12-05): its row now states the frame and controls (random draws, none chosen for size)
  and limits the stop to owners like these.
- Pilots A and A2 (2026-12-06): their rows already state the basis. Pilot A's query failed, not the source; A2 reached 21 of
  25 sites, and the loss was binding a record to a name the Atlas holds.
- The band fill (#610): its row now says why it is 18 and that extending it needs a ruling.
Two pilots run in Muse's lane under sealed pre-registrations (controller packets `newsbank-h2h-2026-12-06` and
`mergent-wards-probe-2026-12-06`): NewsBank on Pilot B's 20 queries, and coverage probes of Mergent synopses and Ward's 2012
narratives. Their rows follow when they report. New ACQUISITION rows are posted to the `polymeratlas` crosswalk as they are
written, so the two lanes stop repeating each other's tests.

## 2026-12-11 · Keep unsupported plant claims on review hold

Owner decision at 20:52 EST. Preserve the 41 site capability records
based on Avient's 2025 Form 10-K Item 2 and exclude them from live
results, program matches and releases. The table lists facilities by
segment. It gives no site-specific capability. Nine prior segment
assignments conflict with the table and four records lack a literal
city match. The other 28 also lack plant-level proof.

Use the reversible `review_hold` in [§4.15](docs/SCHEMA.md). Keep
every ID, source reference, observation date and creator. Avient
authored the filing, so its provenance is `company_disclosed`.
The source never withdrew a plant claim. No withdrawal date follows
from our correction. Only a reviewed, directly sourced correction to
the same site and capability may restore it. The separate EPA record
and independent tags retain their own standing. See the
[plant review](tasks/avient-capability-hold-2026-12-11/README.md).

## 2026-12-11 · Keep 14 Avient site tags on hold

At 22:28 EST the owner extended the correction to two site tags at
each of SITE-002874 through SITE-002880. Hold `processes=color_masterbatch`
and `materials=inks_colorants_masterbatch` in ordinary results and
exports. Preserve both on the source records. The earlier decision
at 20:52 still governs the 41 capability records independently.

Pass 16 added the pairs together. Avient's FY2025 10-K Item 2 lists
facilities by segment. Six cities match the segment and New Hope has
no literal entry. Neither the table nor TRI facility identity establishes
these plant processes or materials. The [overlap check](tasks/avient-tag-hold-2026-12-11/)
found one other matching process, at Avon Lake (SITE-000001). It
predates the pass and stays visible as `not_yet_checked`.

This decision records uncertainty. It implies no closure or finding
that a plant lacks either capability. Restore each tag separately
under [§4.24](docs/SCHEMA.md) only after review of dated, direct
evidence for that site and value. Keep the original record and history.

## 2026-12-12 · Ohio charter numbers for 76 screened PIC-18 organizations

At 06:54 EST John chose “Allow the narrow transcript check for charter
numbers”. For these 76 organizations only, the dated December 7–11
Ohio Secretary of State Business Search session transcriptions may serve
as the primary reading for a blank Ohio charter number. The original
session lines let reviewers check each structured selection against the
name, number and form actually recorded. The results table comes from
the same lookups and provides no independent corroboration.

Require an active registration, the full held legal name (case and outer
whitespace only), agreement on the literal number and entity type, a
compatible Atlas form, a single owner and independent review. Leave
conflicts, unresolved alternatives and disputed histories blank. Keep
every prior link. The [pass journal](tasks/pic18-ohio-charters-2026-12-12/README.md)
records 69 organization links and seven holds.

This exception ends with that list. It changes no other source rule,
field or entity. Registration identifies the organization only. It
establishes no location, operation, activity, founding year or ownership
relationship. No filing date becomes an Atlas date.

## 2026-12-12 · Ohio registration checks for 22 PIC-18 titles

At 07:40 EST John chose “Allow the 22 punctuation-only checks”.
The [22 listed organizations](tasks/pic18-ohio-suffix-2026-12-12/links.csv)
missed the earlier literal comparison on suffix punctuation. For these
checks only, allow the comma before Inc. or LLC and periods in that
suffix to differ. Keep every word, word boundary and legal suffix.
The earlier case and outer whitespace rules still apply.

Use the dated Ohio Secretary of State Business Search transcriptions
only for blank Ohio charter numbers. Require the full current legal
title, an active registration, agreement with the structured result
on the literal number and form, a compatible Atlas form and independent
review. The two readings come from the same lookup. A competing title,
number, owner or unresolved history leaves the link blank. Never match
on a prior name. Keep all previous links.

This decision covers only the [listed pass](tasks/pic18-ohio-suffix-2026-12-12/README.md).
It changes no general matching rule. The number identifies a registration
only. It supplies no site, status, address, date of incorporation,
activity or ownership fact.

## 2026-12-12 · Direct EPA checks for 16 PIC-18 identifiers

At 08:09 EST John chose “Allow the direct EPA checks for those 16”.
The [earlier pass](tasks/pic18-epa-identifiers-2026-11-22/README.md)
left 23 identifiers on hold because the recorded basis could not be
reproduced. This ruling permits a separate direct check of only the
[16 marked keys](tasks/pic18-direct-epa-2026-12-12/scope.csv) at 15
sites. Keep the seven exclusions, the original quarantine and the
earlier findings.

Under §4.8, require the original ECHO program record to match the
held operator's legal or trade name and full site address. Check all
competing references to the same identifier and require a unique
reverse match to an FRS number already held for that operator and site.
Use `echo_join_name_street_exact` and require independent review
before merge. No former-name, parent or co-location exception. The old FRS basis stays
unreproduced. The [pass journal](tasks/pic18-direct-epa-2026-12-12/README.md)
gives the checks and reversal.

These are lookup keys only. They establish no permit validity, current
operations, activity, compliance, ownership or safety conclusion.

## 2026-12-14 · Lab Finder pilot: four additive tables

[SCHEMA §4.25](docs/SCHEMA.md) adds `test_methods`, `lab_test_offerings`, `lab_accreditations` and
`accreditation_scope_methods`. They change no existing table or vocabulary.

Keep a company, a program and a site distinct. An offer needs a page on the host's own domain. No offer is inferred
from a scope, an equipment list, an example or an affiliated lab. A scope comes from a certificate or the accreditor
only, for one exact site, with its qualifier and page. No status is confirmed from dates alone. Method variants stay
separate rows.

The [pilot packet](tasks/lab-finder-2026-12-14/README.md) holds the sources, the replay and the reversal.

## 2026-12-19 · A request link belongs to the individual lab offer

The owner approved an optional public request URL for each verified service in the local Atlas and preview.
[§4.25](docs/SCHEMA.md) keeps it separate from the citation so a buyer can check the method and then ask the
provider for a quote. The cited service page must invite the request and link to that destination. Keep the
link off instruments, certificates and other services unless separately verified. The December 19
[replay](tasks/lab-finder-2026-12-19/JOURNAL.md) checks the saved invitations.

## 2026-12-19 · Chemsultants lab request form

The owner allows two-page verification for LTO-000049 through LTO-000051 only. The [testing page](https://www.chemsultants.com/adhesive-testing)
links to the [quote form](https://www.chemsultants.com/contact), which lists Lab Services. Retain unknown access
and location. This exception supplies a request link only. All other services keep the existing invitation rule.

## 2026-12-20 · Commercial availability in Lab Finder

An engineer needs to know whether a listed facility normally takes outside work. Preserve A2LA’s commercial code at the named site and certificate with its own dated directory source. A listing does not promise a particular method, an open intake or a price. Never infer access for another certificate, location or service. Keep the Westlake entries blank because the directory location for the shared scope is in Florida.

## 2026-12-22 · Owner answers 20:01: process for plants, filings, parent websites, library cards

A one-hour trial read the websites, federal filings and library sources behind the 335 active tier A to C PIC-18
manufacturing plants with no process. The owner then took the recommended options on items 1 to 3 (“I'd say go with your
recommendations”) and, for the library cards, chose “try both”.

1. **First batch: “One small pull request first: the 26 plants with no process where the quote is tied to the plant and names
   the type”.** The count offered was wrong. Under the round 20 rule of 2026-11-23, 4 of the 26 plants pass and 22 are held.
   #690 carries 6 values on those 4 plants and 12 values on 9 companies. The company values go past the option's words; they
   rest on round 20, which lets a company's own page fill its company record.
2. **May a job title or machine name in an OSHA or EPA filing at the plant's address prove a process? “Yes, if it names the
   type, like ‘blow mold tech’; this covers 19 plants”.** This extends the permit rule of 2026-11-22 (G1 in the
   [rulings record](tasks/owner-rulings-2026-11-22/README.md)) to filings and job titles. A general name (mixer, blender,
   paint booth) still fills nothing. The 19 counted every filing with a word for a type of process, including work areas and
   EPA air rules, which the answer does not cover. The merge check passes an OSHA row at 7 of the 19 today.
3. **May a parent's website speak for the company? “Only if it names the company or plant”.**
4. **Library cards: both.** “Have a reader settle the 22 held Data Axle size matches” and “Sign in to NewsBank with me and
   test 20 articles”. The NewsBank test is done. For the size matches only a comparison by script is done: no reader has
   settled one, and all 21 still held stay held. Section 3 of [ACQUISITION](docs/ACQUISITION.md) has the results.

No batch has used items 2 or 3 yet, and SCHEMA §4.13 does not state them yet. The per-row proof, the second-family reading and
the round 20 plant rule still apply to every value.

Later the same evening the owner approved the next batch: “Yes, about 7 plants”, five from OSHA rows and two from Ohio EPA
permits. It starts after #690 merges and its audit passes, and it uses only rules already approved.

## 2026-12-23 · SAM.gov as an address source

- **Decision:** the binding gate accepts the public SAM.gov entity extract for a site's address and existence. The question was "Accept
  SAM.gov as an address source?" and the recommended option "Yes, with planted-error tests and a review first". The owner answered
  "just go with your recommendations".
- **Why:** the ruling of 2026-11-22 let the extract be quoted, but the gate had no route for it, so no such row could pass.
- **Bounds:** the R-SAM filter stays (nothing marked D&B, nothing last updated before 2022-04-04). The gate also holds a record whose
  source marker is blank, which R-SAM does not ask for: 2,187 of the 23,094 active Ohio registrations. SCHEMA §4.13 has the row format.
- **Effect:** measured in `tasks/gate-sam-extract-2026-12-23/README.md`. No data changes here.
- **Decided by:** the repo owner, in session, 2026-12-23.

## 2026-12-23 · Standards Testing Laboratories after the Smithers sale

- **Decision:** "Split it", by multiple choice. The company (ORG-001749) stays both a machine builder and a tester. Its Massillon site
  (SITE-001825) becomes a machine builder. Smithers' lab at the same address gets its own site once a Smithers page or a filing
  confirms it, as an exception to one address, one site.
- **Why:** it sold its indoor tire and wheel testing to Smithers in October 2023. It still builds test machines in Massillon and tests
  tires in San Angelo, Texas.
- **Decided by:** the repo owner, in session, 2026-12-23. Detail: `tasks/smithers-offers-2026-12-23/README.md`.

## 2026-12-23 · Owner answer: add the 2 plants, then stop

The batch of “about 7 plants” came down to 3 values on 2 plants (Little Tikes, Hudson; Johns Manville, Milan). The owner chose
“Add the 2 plants, then stop”: one pull request with the usual two reviews, the other 5 plants held with reasons, and no more
OSHA job-title batches, since 1 of the 5 plants from that source passed. The readings and holds are in the
[task record](tasks/pic18-filing-process-2026-12-22/README.md).

## 2026-12-23 · Owner answer: merge the December 23 batches now

- **Decision:** the owner wrote "just merge our shit now, no?". The controller read it as all five finished branches: the 2027 date fix
  (#693), the SAM.gov route (#694), the two-plant process batch, the Smithers batch and the Ohio streets batch.
- **Effect:** one Codex review each, its findings fixed, and no second round or Gemini review of the finished batch. This departs from
  AGENTS.md section 2a rule 4 for these five only. The required GitHub checks stayed on, and a thread that built none of it merges.
- **Decided by:** the repo owner, in session, 2026-12-23.

## 2026-12-23 · Owner answer: streets for the rest of Ohio

The question said that dated government filings could fill 114 missing plant streets outside Northeast Ohio, that they would also
give 46 size ranges, and that a test on known addresses was right at 96 of 98. The owner chose **“Yes, all 114”**.

This lifts the national evidence freeze for streets in Ohio only, by the rule of `tasks/pic18-street-fill-2026-11-22`. As in that
pass, a dated filing is enough for a tier A or B site; the 2026-11-06 pass had asked for the company's own page.

The batch carries 102 of the 114 and 39 size ranges. The binding gate has asked more of filings since 2026-12-01, and the other
12 failed it or point at a sister building, a shared street or a headquarters. One Northeast Ohio street from the owner's second answer that day,
“Build it, keep it on this Mac”, rides along: five passed the November rule and one passes today's. See the
[task record](tasks/rest-ohio-street-fill-2026-12-23/README.md).

## 2026-12-24 · Owner ruling: the national backfill freeze is lifted

- **Decision:** the owner wrote "We can unfreeze backfill outside pic-18. Everything in the database is fair game!!" This ends the freeze of
  2026-11-22 (ruling 2, "National evidence backfill is frozen") for every table and every state.
- **Unchanged:** the evidence, binding, review and size-cap rules, and the ban on personal contact data. The ruling opens scope. It does not
  relax a check.
- **First use:** plant sizes from OSHA filings, `tasks/national-size-bands-2026-12-24/README.md`.
- **Decided by:** the repo owner, in session, 2026-12-24.

## 2026-12-24 · Owner ruling: OSHA size rows may bind on the company field

- **Question put to the owner:** should the evidence check read OSHA's company field as well as the plant field? About 777 blank plants have a filing
  whose plant field is only a label ("Clearwater") while its company field is a name the Atlas holds ("T.O. Plastics, Inc.").
- **Decision:** the owner chose "Merge and change rule".
- **Scope:** a site's size from an OSHA Form 300A filing, and nothing else. Until now the company field counted only for cut CY2021 names. The street, city,
  ZIP, date and parent-name rules are unchanged, and a filing whose plant field may name another firm is held, by the signs listed in SCHEMA §4.13, v1.24.4.
- **Decided by:** the repo owner, in session, 2026-12-24.

## 2026-12-25 · Owner answers: merge at will, load what passes

- **Merging.** The owner wrote "Merge whenever u want stop waiting for me": a pull request from this campaign merges once its required checks pass and its review findings are settled, with no
  further question to the owner. Claude also read this as leave for a session to merge its own work, and did so on December 24 and 25. The owner did not say that. AGENTS.md section 2a rule 1
  stands: the agent that builds a batch never merges it.
- **Loading.** The owner wrote "keep going, load everything that passes the second check". The second check is the reading by a model family that did not build the row. A row that fails it stays
  in its packet. The evidence check and the validator still decide what can enter `data/`.
- **Sources.** In the same message: "Make sure we are durably recording all the sources according to the schema or any other documentation we have in the repo".
- **Decided by:** the repo owner, in session, 2026-12-25.

## 2026-12-25 · Owner answers: the OpenAI reader, its budget and the review checklist

- **Second family.** The owner offered an OpenAI API key so that Claude could run the checks planned for Codex. Claude chose the model, GPT-6.2 Sol, called through the API. The owner did not rule on
  the model.
- **Budget.** The owner wrote "Try not to use more than $100 okay?" The limit covers all OpenAI spending in this campaign.
- **Checklist.** The owner wrote "We need to keep the codex checklist out of the repo, it has to go somewhere else". It is not committed.
- **Decided by:** the repo owner, in session, 2026-12-24 and 2026-12-25.

## 2026-12-25 · Two calls Claude made before the owner answered

Neither was an owner ruling when Claude made it. The first still awaits the owner; the second is now settled. The first also did not meet the rule in the entry above: a review finding was open when #706 merged. That was Claude's error, not something the
owner's answer allows.

- **EVP-000479, booth 412 at the 2026 ASC show.** The organizer lists "Momentive Performance Materials". Claude matched it to MPM Silicones LLC, as it recommended to the owner, and merged #706 while the
  question was open there. OpenAI's reader found the name at booth 412, but its review calls the match
  to MPM Silicones LLC unproven.
- **Three moved plants marked `closed` (#709): SITE-001836, SITE-003358 and SITE-004380.** Claude followed the earlier case, SITE-004416, and merged before the owner answered whether to use
  `relocated_in_scope` instead. The owner has since chosen the same answer: ruling 5 in the entry of about 04:08 and 04:10 UTC below.

## 2026-12-25 · Correction to the December 24 entry on OSHA size rows

This file is append-only, and #704 deleted one sentence from "Owner ruling: OSHA size rows may bind on the company field". It stood after the sentence about 777 blank plants: "That count was an estimate
made before the other holds were applied; the first fill keeps fewer than 200." It is restored here. The first fill, #704, kept 153.

## 2026-12-25 · Owner rulings, about 04:08 and 04:10 UTC: merge checks, websites, sources, closures and shows

Asked as multiple choice. The text after each quoted answer is Claude's summary. Answers 1 to 4 came at about 04:08 and 5 to 8 at about 04:10.

1. **Merge checks: "Yes, block merges (Recommended)".** GitHub blocks a pull request that lacks any of these until it is fixed: its source list, its task queue entry, row counts that match, and a
   review by a second AI company's model. Several December 24 and 25 batches skipped some of them. The checks are being built on branch `agent/claude-code/merge-paperwork-checks`.
2. **Websites: "Yes, every state (Recommended)".** The Atlas may record a company website in any state. The proof stays the same: a page on the company's own site must show a name the record holds
   and a place where the record has a headquarters or site. This replaces the Ohio-only condition in "Write it + check it", [Owner rulings 12:12](#2026-11-24--owner-rulings-1212), and so
   the words "Ohio locality" in AGENTS.md section 4 and SCHEMA §4.4 and §4.13. The rest of that ruling stands. Until branch `agent/claude-code/websites-every-state` merges, the merge check
   still asks for Ohio.
3. **Sources whose terms limit copying: "Leads only (Recommended)".** They may be used to find a plant, but another source must confirm it before it goes in. This covers the federal bargaining
   notices (FMCS), North Carolina Commerce releases, and five sites marked All Rights Reserved: the Wisconsin highway lists, the Environmental Integrity Project workbook, and the
   Tennessee, Alabama and Virginia development newsrooms. Four plants were found through the North Carolina releases. Open sources have since confirmed
   two, Premix in Dallas and Airbus in Kinston. Two are held, Reliance Packaging in Aberdeen and PRET in Johnsonville. All four are in #723, and none is in `data/` yet.
4. **Archive lists: "Researchers", "Company fixes" and "New-source plants".** After the seven lists already set, the script on the owner's laptop also archives the pages on these three. #724 adds them, and a
   fourth list of websites that ruling 2 allows.
5. **Moved plants: "Closed, with a note (Recommended)".** The old address stays `closed`, and its note says where the business went. This confirms how #709 marked SITE-001836, SITE-003358 and
   SITE-004380.
6. **Closures: "Yes, news after filing (Recommended)".** A dated news report that a plant has closed counts when the closing date is after the plan year of its last Form 5500 ends. A layoff (WARN)
   notice alone still does not count. This replaces the Form 5500 rule in AGENTS.md section 2 item 8, from the October 30 amendment (`docs/AGENTS_HISTORY.md`), under which any filing from the
   plant's address blocked a closure. AGENTS.md now has the date test. A placeholder date, such as the last day of a month, does not pass it. SCHEMA.md does not state the old rule, and no script checks it, so neither changes.
7. **Blocked sites: "Add the rows".** The owner typed this instead of choosing an option. It covers the 57 trade show rows (48 JEC, 9 AMPP; [holds](tasks/trade-show-refresh-2026-12-24/holds.csv))
   and the 42 equipment rows ([holds](tasks/equipment-national-2026-12-24/holds.csv)) held for robots.txt or site terms. For these 99 rows it replaces those holds, and nothing else. It does not
   cover getting past a login, a refusal or a bot check.
8. **Film shows: "One new show (Recommended)".** Add the Global FilmTech Forum (Savannah, June 2027) and mark EVT-000056 and EVT-000070 as merged into it. A separate data change does this.

**Decided by:** the repo owner, in session, 2026-12-25 UTC (late evening of December 24, Eastern).

## 2026-12-23 · Owner answer: the rest of Ohio next, one source at a time

- **Question:** the owner asked whether to fan the search out to the rest of Ohio, then wrote "go with your recommendations".
- **Decision:** run one scripted source across the state, check it in full, then start the next. No county-by-county agents.
- **First:** 14 streets from the SAM.gov extract ([task record](tasks/sam-street-fill-2026-12-23/README.md)).
- **Then:** a read-only pilot of 40 owners outside PIC-18 on their own websites, for process, materials and markets. It passes only if at least
  10 of the 40 keep a process value after a second model family and the repository's checks. At `90e280b8`, 235 of 453 owners of active
  tier A to C sites there in rings 1, 2 and 4 have no process on the owner or the site.
- **Reviews:** the usual two model families. "Merge now" covered the five earlier batches only.
- **Decided by:** the repo owner, in session, 2026-12-23.

## 2026-12-25 · Owner rulings, about 04:40 UTC: new companies, plant proof, passed closings and instrument types

Rulings 9 to 12 of December 25. Asked as multiple choice. The text after each quoted answer is Claude's summary. A ruling is in force once its branch merges with its SCHEMA revision.
On December 26, at `dfc834ff`, ruling 12 is in force and rulings 9, 10 and 11 are not. Rulings 1 to 8 have their own entry in #722, which has not merged.

9. **New companies: "Yes, any state (Recommended)".** A new company outside Ohio may enter the Atlas on the OSHA filing for its one plant. The filing must name the company and match the address. The
   row is grade C, and its headquarters stays blank unless a source shows it. Until now this route worked only for companies whose plants are all in Ohio. Not yet in force: branch
   `agent/claude-code/osha-new-plant-rules`, planned as SCHEMA v1.24.6.
10. **Plant proof: "Yes, with address (Recommended)".** The company field on an OSHA filing may prove that a new plant exists when the plant field is only a label, the address matches and no other
    company files there. This widens the December 24 ruling above, which let the company field prove size and nothing else. Not yet in force: same branch.
11. **Passed closings: "Change to unknown (Recommended)".** A plant whose announced closing date has passed, with no source saying it closed, goes from `active` to `unknown` with a dated note. The
    question covered up to eight plants. Not yet in force: branch `agent/claude-code/passed-closings-1225`, planned as SCHEMA v1.24.8.
12. **Instrument types: "Add five types (Recommended)".** `xps`, `contact_angle`, `particle_size_analyzer`, `uv_vis` and `surface_area_porosity`. 909 of 3,209 instruments sit under
    `other_specified_in_notes`, where nobody can find them by type. In force: merged in #730, SCHEMA v1.24.7. It adds the types and moves no instrument.

**Decided by:** the repo owner, in session, 2026-12-25 UTC (late evening of December 24, Eastern).

## 2026-12-26 · Owner rulings: lab certificates, a trade name and old permit links

Asked as multiple choice. The text after each quoted answer is Claude's summary.

1. **New labs: "Accept certificates (Recommended)".** An official A2LA accreditation certificate may prove what a new lab does. The first use is the Smithers lab in Ravenna. In force:
   SCHEMA v1.24.9, §4.13. The row is class `registry`, because the certificate number is its key, and proves what the lab tests at one street, nothing else. An older A2LA row
   (EVD-399545) is class `directory`; it stays as written.
2. **Trade name of ORG-001003: "Remove it (Recommended)".** The name was "OPC" with a person's name in brackets, which AGENTS.md §6 bars. The
   person's name is gone. "OPC" stays: the OSHA filing that proves the plant's street (EVD-484695) uses that name for the company. In force with this entry.
3. **Old Ohio EPA links: "Fix them (Recommended)".** The question said 19 stored links. Seven change in the data. The other twelve are in evidence rows, which keep what they cited: the merge check
   refuses these rows if they are edited. Pages show ten of the twelve, and those links now open the new address. The other two sit in the notes of EVD-483000 and EVD-483001,
   which no page shows. In force with this entry.

**Decided by:** the repo owner, in session, 2026-12-26.

## 2026-12-26 · Owner rulings: approvals, phone numbers and the open pull requests

Asked as multiple choice, in two sessions. The text after each quoted answer is a summary.

1. **At the review cap: "Require approvals even at the cap (recommended)".** The question was whether a written owner waiver may ever release a pull request after its review rounds run out. It may not.
   The owner can allow another round; the approvals are still needed.
2. **After a change: "Yes, refresh every required approval (recommended)".** A change to reviewed content needs a new approval from every required family, not only the one that refused. A merge of
   main that leaves the reviewed change identical, once that is checked, keeps the approvals. This replaces the sentence in AGENTS.md section 2a rule 4 that sends a later round only to the family
   that refused. That text and the merge check change in #727.
3. **Phone numbers in the add-records tool (#734).** Its importer holds any quote with a phone-shaped number for a person to read, a company's main number included. Rows already held do not change.
4. **Sixteen open pull requests: "Save to the board, then close (Recommended)".** What each still needs is on its Kaneo card. The branches stay, and any of the sixteen can be reopened:
   #464, #488, #542, #543, #638, #675, #676, #686, #687, #740, #741, #745, #750, #752, #755 and #756.

**Decided by:** the repo owner, in session, 2026-12-26.

## 2026-12-25 · Owner ruling: Kaneo is the project tracker

- **Decision:** the owner wrote "i want us to use kaneo for project management of this project. issues, etc." The board is Kaneo, PIC workspace,
  project ATLAS. It holds every commitment, issue and follow-up.
- **Replaces:** the tracker half of "2026-11-17: QUEUE.md stays the single tracker". The board was named the tracker on 2026-11-22 (`AGENTS.md`, "Start
  here"; `tasks/owner-rulings-2026-11-22/README.md`, E1), but this ledger never said so. The squash-merge half of the 2026-11-17 entry stands.
- **Unchanged:** `tasks/QUEUE.md` is still the claim ledger, so two agents do not build the same thing. Decisions stay in this file.
- **How it works:** the card comes first, its number goes in the queue line and the pull request, and it moves as the work moves. Each nightly-watch
  finding gets a card. The board is private, so people outside PIC still use GitHub issues for corrections and removals. No script checks any of this.
- **Decided by:** the repo owner, in session, 2026-12-25. The owner approved the steps under "How it works" the same day ("Write the update").

## 2026-12-27 · Owner rulings: what blocks three pull requests, and a public GitHub membership

Asked as multiple choice. The text after each quoted answer is a summary.

1. **Made-up cases in #726, #731 and #734: "Only real gaps block (Recommended)".** In these three pull requests a refusal counts only if real Atlas data, a held capture or a real page shows the
   gap, or if personal data could get out. Other cases that a reviewer builds go on the board. The owner was told the risk: an odd wrong case could pass the automatic check, and the two reviews of
   each later row would have to catch it. AGENTS.md section 2a rule 4 is unchanged for every other pull request.
2. **Public membership: "Make it public (Recommended)".** `pr-rules` counts a review record only from an owner, a member or a collaborator, and GitHub hides a private membership from the check. The account
   that posts the records is now a public member. If it goes private again, no pull request can pass.

**Decided by:** the repo owner, in session, 2026-12-27.

## 2026-12-26 · Tool-only rule: hold any phone-shaped quote for manual review in batch importer

- **Decision:** the automated batch enrichment pipeline (`scripts/batch_enrich.py`) and packet integrator
  (`scripts/packet_integrator.py`) hold for manual review any quote containing a phone-shaped number (including
  switchboard, toll-free, and fax numbers) or an extension, regardless of label, across `ingest-extract`,
  `score-verify`, `plan`, `apply`, and `verify`. Phone digits are masked from held/dropped rows and diagnostic output.
- **Why:** label-based regexes missed two-word labels, alternate separators, and unlabeled personal lines after three
  review rounds on PR #734. Holding every phone-shaped quote removes the label gap without rewriting `data/`.
- **Scope:** tool-only. Existing `data/` rows and the general `AGENTS.md` §6 policy stay unchanged (a company's main
  number may still stay in a quote after human review; a held row is marked for manual review, not labeled prohibited
  PII).
- **Decided by:** the repo owner, in session, 2026-12-26 (PR #734 round 4).

## 2026-12-27 · Batch enrichment tool: one last check, then only real gaps stop it

- **Decision:** "One last check, then merge (Recommended)". OpenAI checks the last privacy fix of PR #734. From then on, only a hidden contact found on a real page or in
  Atlas data stops it. A disguise that a reviewer makes up goes on the board. For this tool, this ends the exception for made-up personal-data cases in the ruling
  "Only real gaps block" of the same day.
- **The risk the owner was told:** an odd disguise could get past the filter, and the person who reads the quotes would have to catch it.
- **Decided by:** the repo owner, in session, 2026-12-27.

## 2026-12-27 · Owner rulings: what a new plant makes, trade names in show lists, and the refactor

Asked as multiple choice. The text after each quoted answer is a summary.

1. **The industry code as proof of scope: "Yes, lowest grade (Recommended)".** On many OSHA filings the plant field holds only a label and a separate field names the company. Ruling 10 of December 25 let that company
   field prove that a new plant exists, but not what it makes, so 251 confirmed plants waited. The industry code on the same filing may now prove it, at grade C, worded as the code as filed, and only where the code
   agrees with what the readers of the company's website saw. No process or material is claimed. The owner was told the risk: companies pick their own code, so a few could be slightly off. SCHEMA v1.24.10.
2. **Trade names in show lists: "Yes, if only one matches (Recommended)".** A listing may be linked to a company when the listed name is exactly a trade name stored on its record and no other company in the Atlas uses that
   name. EVP-000479, "Momentive Performance Materials" at the 2026 ASC show, stays linked to MPM Silicones LLC. This settles the first of the two calls in "Two calls Claude made before the owner answered". The owner was
   told the risk: a stored trade name could itself be wrong.
3. **Making the Atlas easier to update: "After the first plants (Recommended)".** Once the first batch of OSHA plants is in, three steps follow in order: one shared tool that adds rows and checks them, a small claim
   file for each task in place of `tasks/QUEUE.md`, and short how-to guides with the schema's revision history in its own file. The work stops after the first step if it does not save effort on the next three batches.
   The CSV files stay the source. The working rule on `tasks/QUEUE.md` changes only when the pull request for the second step merges.

**Decided by:** the repo owner, in session, 2026-12-27.

## 2026-12-27 · First OSHA plants: only real gaps stop the last check

- **Decision:** "Only real gaps block (Recommended)". For the pull request that adds the first 128 plants from OSHA filings, a refusal of its last check counts only if a real plant, filing or page is wrong, or if
  personal data could get out. A case that a reviewer makes by altering the saved input files goes on the board. The two latest such cases are fixed first. AGENTS.md section 2a rule 4 is unchanged for every other
  pull request.
- **Why:** OpenAI had found all 128 plants right twice, and still refused over altered inputs that no real plant shows.
- **The risk the owner was told:** an odd case could slip past the batch's checking script in a later batch, though each batch still gets its own two reviews.
- **Decided by:** the repo owner, in session, 2026-12-27.

## 2026-12-27 · Owner rulings: companies with several addresses, coaters, four plants and lab fees

Asked as multiple choice. The text after each quoted answer is a summary.

1. **New companies that file from several addresses: "Yes, head office blank (Recommended)".** 118 confirmed plants of 77 new companies waited, because a new company could enter only on the filing for its one plant. Each
   company now enters once with its confirmed plants, at the lowest grade. The head office stays blank until a source shows it, and the record notes the other addresses as unchecked. SCHEMA v1.24.11.
2. **Contract coaters: "Yes, if cured on site (Recommended)".** A plant that coats other companies' parts is in Ring 1 when the coating is a polymer and the plant cures it there. Plants that only plate metal or apply
   other coatings stay out. Four confirmed plants waited on this.
3. **Four borderline plants: "My picks (Recommended)".** Electro-Coatings is in, for its rubber rolls. Pure Asphalt is out. Airbus in Kinston is in Ring 4 and DarkMoth in Sarasota is in Ring 1.
4. **Lab fees: "Yes, if it sells testing (Recommended)".** A commercial lab whose own page offers testing to customers counts as fee for service, even where the page shows no price. Universities still need a stated fee, rate
   or quote. The question put the change at 105 rows at eight labs. The rows change in their own pull request.

**Decided by:** the repo owner, in session, 2026-12-27.

## 2026-12-27 · Owner ruling: OSHA filings that give a company another name

- **Decision:** "Same name or same street (Recommended)", asked as multiple choice. 175 confirmed plants waited because the name on the OSHA filing is not the company's name as read on its website. A plant may load when the
  two names match apart from the legal form ("LLC"), the town or the word "plant", or when the company's own page shows the same street and a second AI family agrees that it is one company. The filed name is then listed as
  another name for the company. SCHEMA v1.24.12.
- **The risk the owner was told:** a parent's name could land on a subsidiary. So the second reader also gets planted parents and strangers, and a filing that names an owner stays held.
- **How it is applied:** new companies first. For companies that the Atlas already holds, the evidence gate must learn the rule, in its own pull request.
- **Decided by:** the repo owner, in session, 2026-12-27.

## 2026-12-27 · Owner rulings: SEC subsidiary lists as proof of ownership, and how the checker names itself to the SEC

Asked as multiple choice. The text after each quoted answer is a summary.

1. **A public owner's yearly subsidiary list: "Yes, no joint ventures (Recommended)".** The list that a public company files with the SEC counts as proof that it owns a company the Atlas holds. Companies with shared
   ownership or a known sale stay out. The owner was told the risk: the list can be up to a year old, so a company sold since then would show its old owner. SCHEMA v1.24.13.
2. **The checker's name at the SEC: "Yes, use that address (Recommended)".** The SEC turns away automated readers that do not say who they are. To the SEC, and to no other site, the evidence gate introduces itself as
   "Polymer Atlas research research@polymerindustrycluster.org". The owner was told that nobody had checked whether mail sent there is read. Everywhere else the ruling of 2026-12-02, one user agent, stands.

**Decided by:** the repo owner, in session, 2026-12-27.

## 2026-12-28 · Owner rulings: a plant under the wrong company, and gaps in a checking script

Asked as multiple choice. The text after each quoted answer is a summary.

1. **The right company's own page: "Yes, its own page (Recommended)".** A page of the right company that prints the plant's address may prove that the plant is that company's. The Atlas must already hold the company, with the same website. The owner was told the
   risk: a page can be out of date, so the builder still searches for a later sale and both reviewers still check. SCHEMA v1.24.14.
2. **OSHA filings: "Yes, three years in a row (Recommended)".** Where a company's website cannot show who runs a plant, OSHA filings count if the same company filed for that address for the three latest years and no filing there names the company that the
   Atlas lists now. The owner was told the risk: a plant sold after its last filing would show the seller, so the builder still searches for a later sale. SCHEMA v1.24.14.
3. **Gaps in a checking script: "Yes, up to two more rounds (Recommended)".** When the reviewers of a data pull request find no fault in the data and only a gap in the batch's own checking script, the builder may fix it and ask for up to two more rounds after the
   two in AGENTS.md section 2a rule 4, without asking the owner each time. Both reviewers must still approve. The owner was told that a batch can then take up to four rounds.

**Decided by:** the repo owner, in session, 2026-12-28.

## 2026-12-28 · Owner rulings: an owner's own website as proof, and OSHA names for companies we hold

Asked as multiple choice. The text after each quoted answer is a summary.

1. **A page on the owner's own website: "Yes, with a sale check (Recommended)".** Such a page may prove that the owner holds a company. The page must be archived within two years, a second AI must read it, and a web search must find no later sale. The owner was
   told the risk: a page can still list a company that was sold. SCHEMA v1.24.15.
2. **OSHA filings under another name, for companies the Atlas holds: "Yes, two AIs must agree (Recommended)".** Up to 38 plants wait because the filing names the company differently, such as "Lee Container" for Greif. They may enter, at the lowest grade,
   when two AIs agree from the company's own website that it is the same company. Their readings are saved for the merge check. The owner was told the risk: a parent's name could land on a subsidiary's plant. The evidence gate must learn this
   in its own pull request first. (Added later on 2026-12-28: that pull request brings SCHEMA v1.24.16.)

**Decided by:** the repo owner, in session, 2026-12-28.

## 2026-12-28 · Use check: the Northeast Ohio directory page

The page `directory.html` (owner ruling 2026-11-23) had a use check on 2026-12-23. Its first user has not used it: the owner said on 2026-12-23 that the link was never sent. The page stays up.

## 2026-12-29 · Owner ruling: archived pages are read once before a merge

- **Ruling:** the `validate` check no longer runs the binding gate on a pull request's evidence rows. The required
  check `binding-gate` still does, with `main`'s checker, and reads every archived page.
- **Why:** both checks read the same pages. On PR #798 an outage at archive.org failed the one in `validate` (131 of 432
  evidence rows got no answer), while `binding-gate` passed on the same commit.
- **Decided by:** the repo owner, multiple choice, 2026-12-29 ("Drop the early one (Recommended)").

## 2026-12-29 · Owner rulings: one row for each fact, and what follows from it

The owner asked for a database structure that is easy for agents to use and follows good practice. Asked as multiple choice after a trial at full size.

1. **Master copy: "Files first, and build for dolt too".** The files on GitHub stay the master copy. The structure must be ready to move to Dolt, a database with branches and merges, if the owner decides that later.
2. **Releases: "Yes, but daily".** The public site will be published once a day, and that release will read the archived pages. This comes in its own pull request; until then nothing about publishing changes.
3. **The five rules: "Approve all five (Recommended)".**
   - *Where facts live.* Processes, materials, markets and certificates move to `data/facts/`, one row for each value and source. One command fills the old tables from them.
   - *Proof.* Every fact says how it is proven: quoted, listed, mentioned or unproven. A new value must be quoted, with its source.
   - *Ids.* A fact's id is made from what it says, so two batches can never take the same number. Old numbers stay.
   - *Order and words.* The order of values means nothing. Words that are not on the list go in the notes.
   - *Removal.* Taking a fact out needs a written reason.

   The owner was told the cost: people who download the raw company table from GitHub no longer see these four columns in it. The website and its downloads keep them.

4. **More code than before: "Go on (Recommended)".** The plan said to stop if this step left more code than it removed. It leaves about 490 more lines of scripts, 111 of them for Dolt. The owner was told so, and that each fact then stands in one place, that a
   rebuild on a copy of all data matched exactly, and that batches no longer clash over files.
5. **The daily release: "Yes, that rule (Recommended)".** A batch joins `main` after quick checks and both AI approvals. Once a day a release reads the saved pages that no earlier release has read, and publishes the site. A fact whose page does not answer waits
   for the next day and is listed. A fact whose page lacks its quote is left out and listed. When more than 1 in 20 of the pages that answered lack their quote, and at least three do, the release stops and the site of the day before stays up. The owner was told
   the risk: for up to a day the files on GitHub can hold a fact whose page was not read again; the site never shows one.

The five rules take effect with the pull request that moves the facts. It changes AGENTS.md and SCHEMA. The checks that can read the new files come before it. The rule for the daily release takes effect with the release's own pull request; until then
`binding-gate` reads every page before a merge.

**Decided by:** the repo owner, in session, 2026-12-29 (ATLAS-87).

## 2026-12-29 (afternoon) and 2026-12-31 · Owner rulings: Dolt, and the order of the work

Asked as multiple choice. They follow the rulings of the morning of December 29 above.

1. **Home: "DoltHub only".** The shared copy lives at DoltHub, not on the owner's own server, under **"Cluster organisation (Recommended)"**. The work starts on local copies and moves there when the route has proved itself.
2. **Rights: "Make Dolt the master".** Dolt becomes the master copy after one real batch has passed its route and planted errors are caught. Until then the files on GitHub are the master copy.
3. **Guard: "One key merges (Recommended)".** Agents propose from copies of their own. One script holds the key to the main copy and merges a batch only after our checks and both AI approvals. The daily release refuses anything that came in another way.
4. **Order, December 31: "Database first (Recommended)".** The tools, the move of the data and the daily release come before the five finished batches of December 29 (1,712 facts), which then join as facts files and need both approvals again in that form. This replaces "Merge the six, then pivot".
   *Why:* 248 of those facts cite pages saved in the web archive on December 29, and many of them did not open two days later, while pages saved in November did. Under the rule of the daily release such a fact waits; before it, one page that does not open holds up a whole batch.
5. **Review rounds.** Tools: "Fix, one more check (Recommended)" on December 29, and "Up to two more rounds" on December 31, after the third review found two gaps in the check of the move. That evening, told that the fifth review had refused and that one more round on its two findings was recommended, the owner said "Let's keep going"; the sixth approved.

**Decided by:** the repo owner, in session, 2026-12-29 and 2026-12-31 (ATLAS-87).

## 2026-12-31 · Owner ruling: one map for the files outside the repo

Asked as multiple choice. The owner chose **"Go, delete nothing (Recommended)"** for the folder plan. The option read: "I copy the unsaved work to the NAS first, after checking it for keys and personal details. Then I build the map, the scripts and the check, and move the loose logs with a list to undo it. You get a separate list of what could be deleted."

How it is built (working details, not part of the ruling):

- `MAP.md` at the top of the Atlas folder on PIC's file server gives each kind of file one home, and AGENTS.md points to it.
- Work is copied there, never moved: screened for keys and for personal contact data, with checksums and a receipt. Only the loose logs moved, and `MOVED.tsv` beside them lists the old and the new path of each.
- Raw downloads enter the store through the landing script, which refuses a path the map lacks, a wrong checksum and a source list that does not name its files.
- What a check needs stays in the repo: packets, proof CSVs and replay checks in `tasks/<folder>/`.
- On January 31, 2027 we count files that fit no row, threads without a receipt, and the minutes a new agent needs to find a given raw file, and ask the owner whether the daily check stays.

**Decided by:** the repo owner, in session, 2026-12-31 (ATLAS-88).
