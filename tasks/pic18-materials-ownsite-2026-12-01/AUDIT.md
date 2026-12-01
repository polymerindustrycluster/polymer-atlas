# Census audit of the PIC-18 own-site materials values

Label: codex pic18-materials-ownsite-2026-12-01
Result: PASS
Sample: Census of all 10 evidence rows carrying this label in data/evidence_organizations_OH.csv at merge e1946744 (EVD-483343 to EVD-483352). Each row's pinned Wayback id_ capture was fetched by the check itself and its quote replayed.
Reviewers: atlas-p1-controller-3, Claude Opus 5.5 (Anthropic). Codex GPT-6.2 Sol (OpenAI) built the batch; Claude Opus (two rounds) and Gemini 4 Hydrogen reviewed PR #588.

The `data/` tree at merge e1946744 has the same Git tree ID (3bc78077) as the reviewed head 466e07e9. Against parent da752b09 the batch added 10 `materials` values on 9 PIC-18 organizations (one with a `materials_other_note`), their 10 evidence rows and 10 archive links. The number of PIC-18 ring 1, 2 and 4 owners of active tier A to C sites with no materials value fell from 198 to 189 of 601.

On a fresh checkout of 466e07e9, `python3 -I tasks/pic18-materials-ownsite-2026-12-01/check.py --base da752b09 --held-root <held corpus> --fetch --binding-gate` exited 0. It fetched and hash-verified the 9 distinct pinned id_ copies and replayed every quote. It caught 6 of 6 planted defects (non-replaying quote, one reader, out-of-vocabulary token, wrong-domain page, heading-only material, fetched-archive SHA-256 mismatch), and the binding gate judged the 10 rows PASS (web_proof_replayed). Before that, the controller fetched the same 9 URLs separately and matched every pin. At the merge, `python3 scripts/check_evidence_binding.py --all` reported all 10 rows READ_REQUIRED, the verdict the full-tree run gives every own-site web row, which only a PR-mode replay can lift.

## What this audit is not

It covers the 10 merged materials claims and their pinned captures. It does not cover whether each page still says the same thing today, or the 34 held pairs (HELD.csv in the task folder).
