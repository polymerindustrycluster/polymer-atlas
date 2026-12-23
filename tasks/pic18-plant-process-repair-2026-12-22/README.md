# Repair: take coating formulation off the ValenSil Avon plant · December 22, 2026

Built by: Claude Code (Anthropic)

ATLAS-33. This repairs one of the 18 values #690 added. The audit of #690 found it; the owner chose "Small repair first".

**What was wrong.** #690 recorded `coating_formulation` at SITE-001570, ValenSil's plant at 34910 Commerce Way, Avon. The rule in
that batch's [SPEC](../pic18-plant-process-2026-12-22/SPEC.md) says a second plant on the company's own pages ends a plant value.
ValenSil's [expansion page](https://valensil.com/2023-expansion.html) describes one: a 20,000 square foot plant on Pin Oak Parkway,
Avon Lake, in production since September 2023, with the Avon plant still running. Both readers and the builder missed that page.

**What changes.** The plant's process goes back to blank. The evidence row EVD-484640, its archive link and its value-basis row go
too. [REMOVALS.csv](REMOVALS.csv) declares the first two, `check.py` covers all three, and [withdrawn.csv](withdrawn.csv) keeps
the evidence row and the reason. The plant's rows are
again as they were before #690. EVD-484640 stays unused.

**What stays.** ValenSil's company record, ORG-001506, already held `coating_formulation` on the same sentence (EVD-170030). The other
17 values of #690 stay.

**Lead, not acted on.** The Atlas has no record for the Avon Lake plant.

## Replay

```sh
python3 -IB tasks/pic18-plant-process-repair-2026-12-22/check.py
python3 -B scripts/check_row_loss.py --base origin/main
python3 -B scripts/validate.py
```
