# Historical SBA band audit, 2026-12-12

Label: codex pic18-ppp-bands-2026-12-12
Result: PASS
Sample: All 12 blank cells considered, all six dated fills, six holds and all six new evidence rows.
Reviewers: Codex, integrator self-check. Independent review remains separate.

The Newbury site passed the strict binding check first. Replacing its
borrower, unit, city or business type failed. All six selected rows then
passed the same gate at the write date. A wrong city injected on read
into EVD-483453 failed the new-row check with ppp_city_differs.

The two source digests, release lengths, row totals and earlier
extracts reconciled. Controls rejected missing, ambiguous, later,
stale and altered loans, a changed witness, a filled target and loss
of the last row in each rebuilt file. Running with optimization stops
before source access.

EVD-483453 through EVD-483458 follow the highest issued ID after
checking removal reservations. The replay preserves all 47,983 prior
evidence rows, all existing bands and all fields outside the six
bands and their dated notes. Each retained site band agrees with
the new organization band. No new inclusion decision.
