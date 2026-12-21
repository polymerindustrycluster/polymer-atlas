# Preceding Lab Finder release

Label: codex lab-finder-2026-12-19
Result: PASS
Sample: All five tables in #685 at 91e50cde. The pre-pass replay checked 68 originals, 12 directory codes, 61 request links, 121 added offers, 542 added scope entries, 28 added instruments, 11 holds, withdrawal and SQLite parity.
Reviewers: Codex and Gemini Helium reviewed #685 at 9648f579524ac4aa6692818b6ebc3caa2a7cfb0f. The integrator reran the previous packet against its merged tree before the new additions.

Run on that revision with a matching SQLite build.

```sh
python3 -IB tasks/lab-finder-2026-12-19/check.py --store "$ATLAS_STORE"
```

The review separated ACE conductivity from effusivity and checked the material limits
on 43 affected entries. This record covers the previous release only.
