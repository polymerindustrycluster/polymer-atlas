# Tubing at two PIC-18 plants · 2026-12-12

## Pass journal

Base 398c55d57a96a0776b6d0283c88ae24b6e62dca8. Before application the integrator
saved the queue and capability files and checked three public disclosures
against the two named sites. The scope under §§3.6 and 4.15 is four
company disclosures observed December 12. No new site, tag, evidence row,
registry link, status, tier, parent or inclusion decision.

All 602 prior IDs and keys stay reserved, including 41 review holds.
The allocator found a maximum of CAP-002014, no higher retired ID or
dangling reference and no duplicates. The earlier 001000–001999 range
stays reserved. Append CAP-002015 through CAP-002018 only.

## Readings

Offsets below start at zero in normalized main text and exclude the end
position. Each address evidence ID in the packet identifies the plant.
The company pages in CAPTURES.csv supply the capabilities.

- **SITE-001396 · ORG-000176 · tier B.** The Mogadore facility page
  identifies the plant before “Manufacturing of extruded tubing” in
  [0,83). This supports process `extrusion` and product form `tubing`.
  Its title identifies Kent Elastomer Products. The printed address,
  3890 Mogadore Industrial Parkway, Mogadore, Ohio 44260, agrees with
  EVD-399507. Both title and address sit outside the extracted main text.
  The map link names the same street with Tallmadge, OH 44278. We did
  not follow it, use it as evidence or resolve the locality discrepancy.
- **Same plant.** The TPE page [3472,3575) puts “We produce” and
  “TPE materials at our extrusion facility in Mogadore, Ohio” in the
  same sentence. The material family covers this TPE disclosure. It
  does not establish TPU or a medical product at this plant. No claims
  extend to Kent or Winesburg.
- **SITE-000117 · ORG-000118 · tier A.** GSH locates extrusion “at our
  Strongsville, Ohio plant” and describes the lines in the next paragraph.
  It includes “medical fluid transfer lines” in the range for which
  “we fabricate tubing” and then returns to the Strongsville engineering
  staff [601,1305). The actor and plant stay the same throughout. EVD-360016
  names the operator at the only held Strongsville site for this operator.
  The device example specifies “tubing for diagnostic fluid transfer”
  [1451,1532). The production statement and device example together
  meet §3.6's medical disclosure test for this one application. A market
  list or the device example alone would fail. Retain general tubing
  CAP-000478 separately. No grade, certification, other product or
  customer claim follows.

These are dated statements. They establish neither current capacity
nor an offer of supply.

## Replay

From this revision with the base Git object available, run
`python3 -BI tasks/pic18-tubing-capabilities-2026-12-12/check.py`.
It reads the three exact public URLs directly. Redirects and missing or
changed text fail. Live markup can vary, so the check reports HTML byte
agreement separately and requires the exact normalized text, proof spans
outside headings and the Mogadore identity panel. A failure calls for a
new reading. It cannot establish withdrawal.

For the original responses, append `--saved-dir DIR` with files named
`kent-m`, `kent-tpe` and `gsh-tube`. This mode makes no requests and also
requires each original byte digest in CAPTURES.csv. Those digests and UTC
read times document the first readings. No archive or raw pages accompany
the packet. INPUTS.sha256 pins the packet, capture receipts, claim list
and reused checkers. Optimized Python must refuse the run.

## Effects and reversal

The national comparison gains one site–program pair, 2,623 to 2,624.
Only Mogadore gains PROG-000300, through TPE. The Ohio site–Ohio
program comparison retains all 432 pairs. All earlier match evidence
stays identical. A match indicates topical overlap only.

Both release formats go from 561 to 565 available capability rows.
Organization, type and term groups rise from 310 to 314. National exact
term counts in capability search move from 19 to 20 for extrusion,
2 to 3 for tubing, 3 to 4 for the TPE family and 0 to 1 for medical
tubing. The checker compares old and new temporary builds, checks CLI
results, and rejects a simulated leak of a held row. Removing the four
appended lines in memory recovers the exact prior file. Simulating a
hold or withdrawal of the additions restores the prior matcher results.
All historical rows stay in the canonical table.
