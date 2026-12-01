# Census audit of the PIC-18 trademark-lead market values

Label: codex pic18-tm-market-ownsite-2026-12-01
Result: PASS
Sample: Census of all 10 evidence rows carrying this label in data/evidence_organizations_OH.csv at merge 27943d93 (EVD-483297 to EVD-483299 and EVD-483302 to EVD-483308; EVD-483300 and EVD-483301 were withdrawn before merge and are unused gaps). Each row's quote was replayed against its pinned Wayback capture.
Reviewers: atlas-p1-controller-3, Claude Opus 5.5 (Anthropic). Codex GPT-6.2 Sol (OpenAI) built the batch; Gemini 4 Hydrogen and Claude Opus reviewed both rounds of PR #581.

The `data/` tree at merge 27943d93 has the same Git tree ID (87669fac) as the reviewed head 6579105. Against parent deefece0 the batch added 10 `markets_served` values on 5 PIC-18 organizations, their 10 evidence rows, 10 archive links and 10 `stated` value-basis rows. The number of PIC-18 owners of active tier A to C sites with no market fell from 301 to 296.

On a fresh checkout of 6579105, `python3 tasks/pic18-tm-market-ownsite-2026-12-01/check.py --fetch --binding-gate` exited 0. It fetched the pinned captures, replayed every quote, caught 5 of 5 planted defects (heading-only market, bad quote, one reader, unknown tag, foreign domain), and the binding gate judged the 10 rows PASS (web_proof_replayed), with 0 FAIL, HELD, READ_REQUIRED or UNINSPECTABLE. At the merge, `python3 scripts/check_evidence_binding.py --all` reported all 10 rows with clear mechanics (READ_REQUIRED, the verdict the full-tree run gives every own-site web row, which only a PR-mode replay can lift).

## What this audit is not

It covers the 10 merged market claims and their pinned captures. Whether each page still says the same thing today, and the markets of other organizations, were outside its scope. The two withdrawn heading-only values are recorded in the task folder's HELD.csv.
