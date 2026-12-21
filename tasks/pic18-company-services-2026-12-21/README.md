# Enterprise Rubber and Aetna Plastics Fabrication · December 21, 2026

Built by: Codex (OpenAI)

ATLAS-33. Claim `atlas-company-services-1221`. John at PIC and regional buyers can look
up the companies by process or material. Check use on December 28.

## Pass journal

The integrator backed up the four affected data tables and queue before the change.
Start at 85e82a6e7df1342d15dd585f6008b0776eeb5175. Require the same words in an ordinary
paragraph of the live and dated archived page, a separate reading, an empty field at the
organization and across its sites, plus a matching evidence row for each value. Leave
addresses, activity dates, tier, status, methods and every site unchanged.

- [Enterprise Rubber](https://enterpriserubber.com/blogs/news/nitrile-properties-key-features-and-benefits)
  says it manufactures custom molded nitrile parts. It also describes molding to
  customer specifications. EVD-483537 records rubber molding without a specific
  process type. No plant, molding technique or tolling claim follows.
- [Aetna Plastics Fabrication](https://www.aetnaplastics.com/custom-fabrication/)
  names the materials it uses to fabricate ventilation parts. EVD-483538 and
  EVD-483539 cover polypropylene and PVC. The same paragraph supports both.
  Keep CPVC distinct and leave the SITE-000229 hold intact.

Claude Opus 5.6 (Anthropic) read both pages and the archived versions on December 21.
The Enterprise quote uses a paragraph that identifies the material and manufacturing
claim together. The reader separately confirmed this passage. Original bytes and
retrieval receipts are in the private store. The two archive URLs, offsets and hashes
are in BINDING_PROOF.csv. The last previous evidence ID is EVD-483536.

## Replay

```sh
python3 -IB tasks/pic18-company-services-2026-12-21/check.py --store "$ATLAS_STORE"
python3 -IB tasks/pic18-company-services-2026-12-21/check.py --public
python3 -B scripts/validate.py
python3 -B scripts/check_row_loss.py --literal --base 85e82a6e7df1342d15dd585f6008b0776eeb5175
```

Saved mode checks all nine input files. Public mode requests each live page and
its archived copy once. Both require the exact archived bytes and the reviewed
passage in context. Live layout can change. Review any change to the passage.
One stated basis row belongs to the process. Materials are outside §4.24.
The four data tables must match the base with only the enumerated additions.
Any later correction must preserve the evidence history and IDs.
