# Ohio shipment and manufacturing context replay

The owner chose “Publish as docs PR” on 2026-12-01 at 13:31 EST.
The held measurement preregistration
is `persist/value-chain-context-2026-12-01/PREREG.md` in the controller's
workspace. Its recorded SHA-256 is `2434497756f12ac555a66466c882409a2da2dc2f66158471f0b56035771837bf`.
The builder adapts the Ohio-origin CFS and Economic Census calculations from
that packet's `measure.py`.

Acceptance checks compare all cells with the held-source replay, reconcile
the Ohio-origin estimates and Ohio manufacturing cells with the held packet,
and reject a changed estimate and a filled-in suppressed cell. Both tables
belong under `docs/denominators/`.

## Check results

- `python3 -I -B tasks/valuechain-context-2026-12-01/check.py --raw-dir <atlas-store/raw>` passed. The builder reproduced 14 Ohio-origin SCTG 24 CFS estimates and nine Ohio Economic Census industry-measure cells byte for byte. The Census cells were all published. Both planted defects failed comparison and a missing raw archive returned nonzero.
- `python3 scripts/validate.py` exited zero with “OK — validation passed.”
- `python3 -I tasks/docs-truth-2026-12-01/check.py --store <atlas-store>` passed.
