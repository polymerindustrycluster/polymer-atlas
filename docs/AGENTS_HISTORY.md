# AGENTS.md revision notes

Moved verbatim from AGENTS.md on 2026-12-02 (owner ruling 18:20), in file order. Each note follows the section named above it. The rules stay in AGENTS.md.

From §2:

*Revision note — 2026-10-30: §2 rule 10 added (derived-frame discipline),
after the F1 class-map correction. No other section is amended by this
revision.*

From §2:

*Revision note — 2026-10-29 (owner ruling C2): §2 amended to formalize the
campaign mode under which integration passes 4–11, the schema v1.1+v1.2
implementation, the network-layer application, and the schema v1.3
micro-pass were pushed directly to `main` — 19 logged pushes, each with
per-push owner approval, local validation, and read-back verification.
The branch/PR rule is unchanged for outside harnesses and non-campaign
contributions. No other section is amended by this revision.*

From §2a:

*Revision note — 2026-11-22 (owner adoption, working rules): §2a added with
the seven working rules; "Start here" gains the where-things-live paragraph
and states that `tasks/QUEUE.md` is the claim ledger and the board is the
tracker. Rules 1, 4 and 7 are practice, with no mechanical check; rule 4 is
tiered by risk (two families for a PR touching `data/`, one for any other);
rules 5 and 6 are checked by `pr-rules`; rules 2 and 3 are partly checked by
the structured-row gate. The freeze joins rule 5 as owner policy. No data
file is changed by this revision.*

From §2a:

*Revision note — 2026-11-23 (owner ruling, round 15): §2a rule 5 allows
the prior batch's audit record to be added by the next data PR.*

From §2a:

*Revision note — 2026-11-23 (owner ruling, "make this a durable rule
change"): §2a gains rule 8 (fan-outs priced and piloted, audits lean, spend
measured while work runs). It is practice in this repo. The controller's
harness refuses a directly inspected spawn whose brief has no budget line, and, without the
owner's tag, spawns from a script or loop and spawns at its live-thread cap.
It turns its outcome line RED above a spend line. Recorded in `DECISIONS.md`.
No data file is changed by this revision.*

From §2a:

*Revision note — 2026-11-24 (owner ruling, "One family for mechanical"):
§2a rule 4 lets a mechanical data PR (a written rule applied by script, no
reading or judgment, no new evidence row, a deterministic check with planted
defects) merge on one review record, from Codex. Recorded in `DECISIONS.md` with the
same day's rulings "Publish only what's stated" and "PIC-18 only". No data
file is changed by this revision.*

From §2a:

*Revision note — 2026-11-24 (owner ruling 10:29, multiple choice, all four
options as recommended): §2a rule 3 admits two routes through the binding
gate, a map-listing street for a blank site street (two held sources must
agree, by script) and a filing name variant added to `trade_names`
(second-family check). SCHEMA v1.20.0 §4.13 states the conditions; the
gate implementation follows in a later PR. Recorded in `DECISIONS.md`. No
other rule is amended and no data file is changed by this revision.*

From §2a:

*Revision note — 2026-11-25 (owner ruling 2026-11-25 18:25, multiple choice,
all four options): §2a rule 4 gains the gate-scope freeze. A PR that adds or
changes a gate or tool plants the defect it exists to catch and shows the
check catching it; once it does, scope freezes, and later edge cases are
FOLLOW-UP unless they corrupt data, publish personal data or let the gate
pass what it cannot inspect (these stay BLOCKING, as rule 4 already defines).
Recorded in `DECISIONS.md`. No other rule is amended and no data file is
changed by this revision.*

From §2a:

*Revision note — 2026-11-25 (owner ruling 2026-11-25 19:21, multiple choice,
"Adopt, same PR"; extends the note above): §2a rule 4 also gains the review-round
discipline. Reviewers' criteria are set before round 1; the builder fixes every
BLOCKING finding of a round in one push, each with a planted test; later rounds
are a regression check on those tests and the diff; the two-round cap counts
rounds on the same evidence; and a new kind of finding raised in round 2 or
later is FOLLOW-UP unless it corrupts data, publishes personal data or lets a
check pass what it could not inspect. Recorded in `DECISIONS.md`. No other rule
is amended and no data file is changed by this revision.*

From §2a:

*Revision note — 2026-11-26 (correction, no rule amended): §2a rule 3 said the
binding gate implemented neither the map-listing street route nor the filing
name-variant route. Both were implemented in PR #549 (2026-11-24), and the
street route ran in PR #552 (1 of 153 blank PIC-18 streets filled). The text
now says so. No rule is amended and no data file is changed by this revision.
Recorded in `DECISIONS.md`.*

From §2a:

*Revision note — 2026-12-01 (correction, no rule amended; owner answer 2026-12-01 12:11 EST):
§2a rule 5 records the outcomes of the PIC-18 size sprint and live-site trial.
Recorded in `DECISIONS.md`. No data file is changed by this revision.*

From §2a:

*Revision note — 2026-12-02 (owner ruling 07:33, “Extend + docs rounds”):
§2a rule 4 gives a docs-only PR one more regression round with the refusing
family at the two-round cap, through 2026-12-31. Recorded in `DECISIONS.md`.
No other rule is amended and no data file is changed by this revision.*

From §5:

*Revision note — 2026-12-05 (owner rulings 2026-12-04 and 2026-12-05): §5 gains
the library-directory exception. A business directory read through
public-library access may fill a blank site size band under SCHEMA §1 R13
source 5 and §4.13, never overwrite one, with the directory named; nothing
else from it enters the repo. Streets stay parked. Recorded in
`DECISIONS.md`. No data file is changed by this revision.*

From the end of the file, after §8:

*Revision note — 2026-10-30 (swim-lanes amendment): the Start-here
block is added (amendment item 11); §1 gains the derived-fields
rule; §2 gains rules 7–9 (packet lanes and the single integrator of
record, the verdict grammar with its effort cap and Form 5500 gate,
and the bar on self-ruled scope questions); §3 gains the ID-allocation
rule, the status-change evidence standard, and the foreign-site hold;
§4 gains the ISO-date rule, the evidence contract, the relationships
parity rule, and the registry phantom rule; §6 gains the
event-participation grain. The owner confirmed the same day that
§2 rule 3 stands for all non-orchestrator harnesses: branch/PR only,
with no campaign-mode grant. No data file is changed by this
revision.*

From the end of the file, after §8:

*Revision note — 2026-10-31 (people-scope extension): §6's
people-records passage is extended under the owner's ruling of the
same day — research staff at federal laboratories with real polymer
programs are recordable alongside professors, under the same
public-facts discipline (SCHEMA v1.7.3, §4.9). No data file is
changed by this revision.*

From the end of the file, after §8:

*Revision note — 2026-11-03 (owner battery 2026-11-03, item B-CAMP):
§2 rule 2's campaign mode is retired now that `validate` runs on every
PR and push; rule 3 binds every harness. Recorded in
`tasks/OWNER_BATTERY_2026-11-03.md`. No data file is changed by this
revision.*

From the end of the file, after §8:

*Revision note — 2026-11-01 (owner battery 2026-11-01, SCHEMA v1.7.6):
§4's date rule gains the `members.member_since` year-field exception,
and §5.1 extends the CRM bar to every fact in every public row
(validator V-50). The owner ruled the battery "all as recommended".
No data file is changed by this revision.*

From the end of the file, after §8:

*Revision note — 2026-11-03 (owner ruling, PIC-18): §8 replaces PIC-12 with PIC-18 for cluster reporting. PIC-18 is the
NEO-SMART 18-county region, which equals the JobsOhio Team NEO (14) and Lake to River (4) regions together. PIC-12 is kept
as the historical definition for earlier reports, and the 19-county GAC proposal is superseded. No data file is changed by
this revision.*

From the end of the file, after §8:

*Revision note — 2026-11-06 (owner instruction in session): §3 gains
step 5, a site-name search, after the 2026-11-06 IFS Coatings case
(PR #243), where a site named for its operator sat under another
organization because no step searched site names. The tool support
landed in PR #244. No data file is changed by this revision.*

From the end of the file, after §8:

*Revision note — 2026-11-22 (owner ruling in session): §6 gains the
evidence-quote exception and scopes the existing sentence to record
fields. A company switchboard number or role address that a verbatim
evidence quote incidentally shows may stay; an individual's contact
detail may not, and the narrower bars of SCHEMA §4.6, §4.12 and §4.19
stand. Recorded in `DECISIONS.md`. No data file is changed by this
revision.*

From §2a:

*Revision note — 2026-12-25 (owner ruling, multiple choice, "Yes, block merges"):
§2 rule 6 and §2a rule 4 are now checked by `pr-rules`: the claim, the sources,
the row counts and the review records at the current head. This replaces item 4
of the 2026-11-22 ruling, which kept review as practice. No data file is changed
by this revision.*

*Revision note — 2026-12-26 (owner rulings, multiple choice): §2a rule 4. "Require
approvals even at the cap": no waiver releases a pull request. "Yes, refresh every
required approval": a change to reviewed content needs a new approval from every
required family. This replaces the sentence that sent a later round only to the
family that refused, unless the fix added a file or changed more than 30 lines.*

From the end of the file, after §8:

*Revision note — 2026-12-25 (owner ruling in session): in §2 item 8, a Form 5500 no longer blocks a closure when the
evidence puts the closing after its plan year ended. §3 lets a dated news report that a plant has closed count, under that
test. A WARN notice alone still settles nothing. Recorded in `DECISIONS.md`. No data file is changed by this revision.*

*Revision note — 2026-12-29 (owner rulings, multiple choice, "Approve all five (Recommended)"): §1 says that processes, materials,
markets and certificates live in `data/facts/`; §3 that a fact takes no number; §4 that the order of values means nothing, that
words off the list go in the notes, that every fact says how it is proven, and that taking one out needs a reason. The full
form is SCHEMA §4.26. Recorded in `DECISIONS.md`.*

*Revision note — 2026-12-29 (owner rulings, multiple choice, "Yes, but daily" and "Yes, that rule (Recommended)"): §2a rules 2 and 3
say that the daily release, not the merge check, reads the archived page of a new fact. The full rule is SCHEMA §4.26. Recorded in
`DECISIONS.md`.*
