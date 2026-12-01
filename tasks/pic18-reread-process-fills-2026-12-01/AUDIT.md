# Census audit of the re-read process fills

Label: codex pic18-reread-process-fills-2026-12-01
Result: PASS
Sample: Census of both evidence rows carrying this label in data/evidence_organizations_OH.csv at merge 032bcbd7 (EVD-483309 and EVD-483311; EVD-483310 was allocated to the held Novex molding pair and is an unused gap). Each row's quote was replayed against its pinned Wayback capture.
Reviewers: atlas-p1-controller-3, Claude Opus 5.5 (Anthropic). Codex GPT-6.2 Sol (OpenAI) built the batch; Gemini 4 Hydrogen and Claude Opus reviewed PR #583.

The `data/` tree at merge 032bcbd7 has the same Git tree ID (a91df4ac) as the head c10dd306, which is the reviewed head 881f04cb with main merged in (tasks/QUEUE.md conflict only; the data and task-folder patch ID d6b8a8af is unchanged). Against its base the batch added 2 `processes` values on 2 PIC-18 organizations (ORG-000081 hose_belting_manufacturing, ORG-000407 fabrication_unspecified), their 2 evidence rows, 2 archive links and 2 `stated` value-basis rows. The number of PIC-18 ring 1, 2 and 4 owners of active tier A to C sites with no process fell from 208 to 206 of 601.

On a fresh checkout of 881f04cb, `python3 -I tasks/pic18-reread-process-fills-2026-12-01/check.py` exited 0. It fetched the pinned captures, replayed both quotes, caught 5 of 5 planted defects (quote not replaying, one reader, value outside PROCESSES, page outside the owner's domain, heading-only quote), and the binding gate judged both rows PASS (web_proof_replayed). At the merge, `python3 scripts/check_evidence_binding.py --all` reported both rows READ_REQUIRED, the verdict the full-tree run gives every own-site web row, which only a PR-mode replay can lift.

## What this audit is not

It covers the 2 merged process claims and their pinned captures. Whether each page still says the same thing today was outside its scope. The held Novex molding pair is recorded in the task folder's HELD.csv.
